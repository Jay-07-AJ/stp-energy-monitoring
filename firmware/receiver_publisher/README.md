# Receiver

Upload `firmware/stp_receiver/stp_receiver.ino` to the ESP32-S3 receiver. It decodes the transmitter's LoRa frame and posts it to `POST /api/telemetry/ingest`. Do not change the frame layout.

The fragment below is the queue behaviour already built into that sketch.

```cpp
// Call after a packet is parsed and printed. Do not call from inside a long HTTP wait.
void queueTelemetry(const String& jsonPacket) {
  if (txQueue.size() >= 20) txQueue.pop();
  txQueue.push(jsonPacket);
}

void publisherTask(void*) {
  for (;;) {
    if (WiFi.status() == WL_CONNECTED && !txQueue.empty()) {
      HTTPClient http;
      http.setTimeout(2000);
      http.begin(backendUrl + "/api/telemetry/ingest");
      http.addHeader("Content-Type", "application/json");
      http.addHeader("X-Ingest-Key", ingestKey);
      String body = txQueue.front();
      int code = http.POST(body);
      http.end();
      if (code >= 200 && code < 300) txQueue.pop();
      else Serial.printf("Backend post failed: %d\n", code);
    }
    vTaskDelay(pdMS_TO_TICKS(50));
  }
}
```

`backendUrl`, `ingestKey` and the Wi-Fi credentials stay in the receiver configuration. The serial log of each decoded meter packet should remain in the receive task.
