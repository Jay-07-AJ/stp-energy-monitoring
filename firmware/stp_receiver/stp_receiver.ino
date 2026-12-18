#include <Arduino.h>
#include <SPI.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <WiFiClient.h>
#include <WiFiClientSecure.h>
#include <LoRa.h>
#include <ESPmDNS.h>
#include <esp_task_wdt.h>
#include <math.h>
#include <string.h>

// =============================================================================
// STP energy receiver
//
// Flash this on the ESP32-S3 that has the RA-02 module. It does not talk to
// the meter. The transmitter already reads the Selec MFM384-C and sends one
// packed LoRa frame. This board receives that frame and posts it to:
//
//   POST {API_BASE}/api/telemetry/ingest
//   Header: X-Ingest-Key
//
// Fill in the three settings below before upload. Leave the LoRa radio block
// identical to the transmitter, or the frames will not decode.
// =============================================================================

// ----- 1. Wi-Fi and website API (edit these) --------------------------------

const char* WIFI_SSID = "CSBS WIFI";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";

// Address of the computer running the FastAPI backend. No trailing slash.
// Example on the plant network: "http://192.168.1.50:8000"
// A public HTTPS address is required before the Site4Now website can call it.
const char* API_BASE = "http://192.168.52.103:8000";
// After Wi-Fi connects, the receiver looks up stp-energy.local so a new PC address
// still works after a power cut. API_BASE is only the backup.

// Must be exactly the INGEST_API_KEY in the backend environment.
const char* INGEST_KEY = "stp-ingest-dev-key";

// Shown on the dashboard as the meter device. Letters, numbers, . : _ -
const char* DEVICE_ID = "stp-mfm384-01";

// ----- 2. RA-02 pins. Same wiring as the transmitter board. -----------------
// Change this block only if the receiver PCB uses different GPIO.

#define LORA_SCK   12
#define LORA_MISO  13
#define LORA_MOSI  11
#define LORA_SS    10
#define LORA_RST   16
#define LORA_DIO0  15

#define LORA_FREQ  433E6

// ----- 3. Frame layout. Must match the transmitter exactly. -----------------

#define TOTAL_VALUES 25
const uint32_t PACKET_MAGIC = 0x53545031;
const size_t QUEUE_DEPTH = 20;
const uint8_t MAX_POST_ATTEMPTS = 5;

enum Parameter {
  V1N = 0, V2N, V3N,
  V12, V23, V31,
  I1, I2, I3, NEUTRAL_CURRENT,
  TOTAL_KW, TOTAL_KVA, TOTAL_KVAR,
  AVG_PF, PF1, PF2, PF3,
  FREQUENCY,
  TOTAL_KWH, TOTAL_KVAH, TOTAL_KVARH,
  AVG_THD,
  THD_V1N, THD_V2N, THD_V3N
};

// JSON names accepted by POST /api/telemetry/ingest.
// Index 21 (AVG_THD) is not sent. The API calculates
// (THD R + THD Y + THD B) / 3 when all three are present.
const char* JSON_KEYS[TOTAL_VALUES] = {
  "v1n", "v2n", "v3n",
  "v12", "v23", "v31",
  "i1", "i2", "i3", "neutral_current",
  "total_kw", "total_kva", "total_kvar",
  "average_pf", "pf1", "pf2", "pf3",
  "frequency",
  "total_kwh", "total_kvah", "total_kvarh",
  "average_voltage_thd",
  "thd_v1n", "thd_v2n", "thd_v3n"
};

struct __attribute__((packed)) EnergyPacket {
  uint32_t magic;
  uint16_t sequence;
  uint8_t count;
  float data[TOTAL_VALUES];
};

struct QueuedSample {
  uint16_t sequence;
  float data[TOTAL_VALUES];
  int16_t rssi;
  float snr;
  uint8_t attempts;
};

QueueHandle_t sampleQueue;
unsigned long lastWifiAttempt = 0;
char apiBase[80];
bool wifiWasUp = false;

// ----- 4. Publish task. LoRa receive never waits on this. -------------------

void rememberDashboard() {
  IPAddress found;
  if (WiFi.hostByName("stp-energy.local", found)) {
    snprintf(apiBase, sizeof(apiBase), "http://%s:8000", found.toString().c_str());
    Serial.printf("Dashboard found at %s\n", apiBase);
    return;
  }
  strncpy(apiBase, API_BASE, sizeof(apiBase) - 1);
  apiBase[sizeof(apiBase) - 1] = 0;
  Serial.printf("Using backup dashboard %s\n", apiBase);
}

bool wifiReady() {
  if (WiFi.status() == WL_CONNECTED) {
    if (!wifiWasUp) {
      wifiWasUp = true;
      Serial.printf("Wi-Fi is up. Receiver address %s\n", WiFi.localIP().toString().c_str());
      rememberDashboard();
    }
    return true;
  }
  if (wifiWasUp) {
    wifiWasUp = false;
    Serial.println("Wi-Fi dropped. Reconnecting without a PC.");
  }
  unsigned long now = millis();
  if (now - lastWifiAttempt > 5000) {
    lastWifiAttempt = now;
    WiFi.reconnect();
    if (WiFi.status() != WL_CONNECTED) WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  }
  return false;
}

int postSample(const QueuedSample& sample) {
  char url[192];
  if (apiBase[0] == 0) strncpy(apiBase, API_BASE, sizeof(apiBase) - 1);
  snprintf(url, sizeof(url), "%s/api/telemetry/ingest", apiBase);

  char body[1600];
  int used = snprintf(body, sizeof(body),
                      "{\"device_id\":\"%s\",\"sequence_number\":%u",
                      DEVICE_ID, sample.sequence);
  for (int i = 0; i < TOTAL_VALUES && used > 0 && used < (int)sizeof(body); i++) {
    if (i == AVG_THD) continue;
    if (!isfinite(sample.data[i])) {
      used += snprintf(body + used, sizeof(body) - used, ",\"%s\":null", JSON_KEYS[i]);
    } else {
      used += snprintf(body + used, sizeof(body) - used, ",\"%s\":%.4f", JSON_KEYS[i], sample.data[i]);
    }
  }
  used += snprintf(body + used, sizeof(body) - used,
                   ",\"rssi\":%d,\"snr\":%.1f,"
                   "\"meter_online\":\"up\",\"rs485_ok\":\"up\","
                   "\"transmitter_ok\":\"up\",\"lora_ok\":\"up\",\"receiver_ok\":\"up\","
                   "\"communication_status\":\"ok\"}",
                   sample.rssi, sample.snr);
  if (used <= 0 || used >= (int)sizeof(body)) {
    Serial.println("JSON body did not fit.");
    return -1;
  }

  bool https = strncmp(API_BASE, "https://", 8) == 0;
  WiFiClient plain;
  WiFiClientSecure secure;
  HTTPClient http;
  http.setTimeout(2000);
  if (https) {
    secure.setInsecure();
    if (!http.begin(secure, url)) return -1;
  } else if (!http.begin(plain, url)) {
    return -1;
  }
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Ingest-Key", INGEST_KEY);
  int code = http.POST((uint8_t*)body, used);
  String response = http.getString();
  http.end();

  Serial.printf("API POST %d | seq %u | %s\n", code, sample.sequence, response.c_str());
  if (code < 0) {
    Serial.printf("Cannot reach %s. This board is at %s. API POST -1 means the PC refused the connection.\n",
                  url, WiFi.localIP().toString().c_str());
  }
  return code;
}

void publisherTask(void*) {
  QueuedSample sample;
  for (;;) {
    if (xQueueReceive(sampleQueue, &sample, pdMS_TO_TICKS(250)) != pdTRUE) {
      wifiReady();
      continue;
    }
    if (!wifiReady()) {
      sample.attempts++;
      if (sample.attempts < MAX_POST_ATTEMPTS) xQueueSendToFront(sampleQueue, &sample, 0);
      else Serial.printf("Dropped seq %u. Wi-Fi is down.\n", sample.sequence);
      vTaskDelay(pdMS_TO_TICKS(500));
      continue;
    }
    int code = postSample(sample);
    bool stored = code >= 200 && code < 300;
    if (!stored) {
      sample.attempts++;
      if (sample.attempts < MAX_POST_ATTEMPTS) {
        xQueueSendToFront(sampleQueue, &sample, 0);
        vTaskDelay(pdMS_TO_TICKS(1000));
      } else {
        Serial.printf("Dropped seq %u after %u attempts. Last HTTP status %d.\n",
                      sample.sequence, MAX_POST_ATTEMPTS, code);
      }
    }
  }
}

void enqueue(const EnergyPacket& packet, int rssi, float snr) {
  QueuedSample sample;
  sample.sequence = packet.sequence;
  memcpy(sample.data, packet.data, sizeof(sample.data));
  sample.rssi = (int16_t)rssi;
  sample.snr = snr;
  sample.attempts = 0;
  if (xQueueSend(sampleQueue, &sample, 0) == pdTRUE) return;
  QueuedSample discarded;
  xQueueReceive(sampleQueue, &discarded, 0);
  xQueueSend(sampleQueue, &sample, 0);
  Serial.printf("Publish queue full. Dropped oldest seq %u.\n", discarded.sequence);
}

// ----- 5. Serial print, using the dashboard phase names. --------------------

void printPacket(const EnergyPacket& packet, int rssi, float snr) {
  const float* v = packet.data;
  Serial.println();
  Serial.println("==========================================");
  Serial.printf("LORA RX | seq %u | RSSI %d dBm | SNR %.1f dB\n", packet.sequence, rssi, snr);
  Serial.printf("VRN  %8.3f V    VYN  %8.3f V    VBN  %8.3f V\n", v[V1N], v[V2N], v[V3N]);
  Serial.printf("VRY  %8.3f V    VYB  %8.3f V    VBR  %8.3f V\n", v[V12], v[V23], v[V31]);
  Serial.printf("IR   %8.3f A    IY   %8.3f A    IB   %8.3f A    IN %8.3f A\n",
                v[I1], v[I2], v[I3], v[NEUTRAL_CURRENT]);
  Serial.printf("P    %8.3f kW   S    %8.3f kVA  Q    %8.3f kVAr\n", v[TOTAL_KW], v[TOTAL_KVA], v[TOTAL_KVAR]);
  Serial.printf("PF   %8.3f      PFR  %8.3f      PFY  %8.3f      PFB %8.3f\n",
                v[AVG_PF], v[PF1], v[PF2], v[PF3]);
  Serial.printf("F    %8.3f Hz\n", v[FREQUENCY]);
  Serial.printf("kWh  %8.3f      kVAh %8.3f      kVArh %8.3f\n", v[TOTAL_KWH], v[TOTAL_KVAH], v[TOTAL_KVARH]);
  Serial.printf("THD R %7.3f %%   THD Y %7.3f %%   THD B %7.3f %%\n", v[THD_V1N], v[THD_V2N], v[THD_V3N]);
  Serial.println("Average THD is calculated by the website.");
  Serial.println("==========================================");
}

// ----- 6. Setup and receive loop --------------------------------------------

void setup() {
  Serial.begin(115200);
  delay(1500);
  Serial.println();
  Serial.println("STP ENERGY MONITORING RECEIVER");
  Serial.printf("LoRa frame size on this board: %u bytes (transmitter must print the same size).\n",
                (unsigned)sizeof(EnergyPacket));
  Serial.printf("Posting to %s/api/telemetry/ingest as %s\n", API_BASE, DEVICE_ID);

  if (strcmp(WIFI_PASSWORD, "YOUR_WIFI_PASSWORD") == 0) {
    Serial.println("WIFI_PASSWORD is still the placeholder. Type the CSBS WIFI password, then flash again.");
  }

  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.setAutoReconnect(true);
  WiFi.persistent(true);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  lastWifiAttempt = millis();
  Serial.printf("Joining Wi-Fi \"%s\"...\n", WIFI_SSID);
  for (int attempt = 0; attempt < 20 && WiFi.status() != WL_CONNECTED; attempt++) {
    delay(500);
    Serial.print(".");
  }
  Serial.println();
  if (WiFi.status() == WL_CONNECTED) {
    Serial.printf("Wi-Fi connected. Receiver address %s. Posting to %s\n", WiFi.localIP().toString().c_str(), API_BASE);
  } else {
    Serial.println("Wi-Fi did not connect. The website stays offline until this board joins CSBS WIFI.");
  }

  SPI.begin(LORA_SCK, LORA_MISO, LORA_MOSI, LORA_SS);
  LoRa.setPins(LORA_SS, LORA_RST, LORA_DIO0);
  if (!LoRa.begin(LORA_FREQ)) {
    Serial.println("RA-02 initialization failed.");
    while (true) delay(1000);
  }
  LoRa.setSpreadingFactor(7);
  LoRa.setSignalBandwidth(125E3);
  LoRa.setCodingRate4(5);
  LoRa.setSyncWord(0x12);
  LoRa.enableCrc();
  Serial.println("RA-02 listening at 433 MHz, SF7, BW 125 kHz, CR 4/5, sync 0x12.");

  sampleQueue = xQueueCreate(QUEUE_DEPTH, sizeof(QueuedSample));
  xTaskCreatePinnedToCore(publisherTask, "publish", 12288, nullptr, 1, nullptr, 0);

#if ESP_ARDUINO_VERSION >= ESP_ARDUINO_VERSION_VAL(3, 0, 0)
  esp_task_wdt_config_t watchdog = {};
  watchdog.timeout_ms = 20000;
  watchdog.trigger_panic = true;
  esp_task_wdt_reconfigure(&watchdog);
#else
  esp_task_wdt_init(20, true);
#endif
  esp_task_wdt_add(NULL);
  Serial.println("Power-loss recovery is on. Wi-Fi reconnects by itself after supply returns.");
}

void loop() {
  esp_task_wdt_reset();
  int packetSize = LoRa.parsePacket();
  if (packetSize == 0) {
    delay(5);
    return;
  }

  int rssi = LoRa.packetRssi();
  float snr = LoRa.packetSnr();

  if (packetSize != (int)sizeof(EnergyPacket)) {
    while (LoRa.available()) LoRa.read();
    Serial.printf("Ignored LoRa frame of %d bytes. Expected %u.\n", packetSize, (unsigned)sizeof(EnergyPacket));
    return;
  }

  EnergyPacket packet;
  size_t got = LoRa.readBytes((uint8_t*)&packet, sizeof(packet));
  if (got != sizeof(packet) || packet.magic != PACKET_MAGIC || packet.count != TOTAL_VALUES) {
    Serial.println("Ignored frame. Magic or value count does not match the transmitter.");
    return;
  }

  printPacket(packet, rssi, snr);
  enqueue(packet, rssi, snr);
}
