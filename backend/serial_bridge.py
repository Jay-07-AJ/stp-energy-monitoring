"""Read the ESP32 receiver or transmitter serial log and store each packet."""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request

import serial
from serial.tools import list_ports

INGEST = "http://127.0.0.1:8000/api/telemetry/ingest"
KEY = "stp-ingest-dev-key"
BAUD = 115200

FIELDS = {
    "VRN": "v1n", "V1N": "v1n",
    "VYN": "v2n", "V2N": "v2n",
    "VBN": "v3n", "V3N": "v3n",
    "VRY": "v12", "V12": "v12",
    "VYB": "v23", "V23": "v23",
    "VBR": "v31", "V31": "v31",
    "IR": "i1", "I1": "i1",
    "IY": "i2", "I2": "i2",
    "IB": "i3", "I3": "i3",
    "IN": "neutral_current",
    "P": "total_kw",
    "S": "total_kva",
    "Q": "total_kvar",
    "PF": "average_pf",
    "PFR": "pf1", "PF1": "pf1",
    "PFY": "pf2", "PF2": "pf2",
    "PFB": "pf3", "PF3": "pf3",
    "F": "frequency",
    "KWH": "total_kwh",
    "KVAH": "total_kvah",
    "KVARH": "total_kvarh",
}


def esp_ports() -> list[str]:
    found = []
    for port in list_ports.comports():
        hwid = f"{port.hwid or ''} {port.description or ''}".upper()
        if "303A" in hwid or "USB SERIAL" in hwid or "CP210" in hwid or "CH340" in hwid or "CH343" in hwid:
            found.append(port.device)
    return found


def numbers(line: str) -> dict[str, float]:
    values = {}
    for match in re.finditer(r"\b([A-Za-z][A-Za-z0-9]{0,5})\s*:?\s+(-?\d+(?:\.\d+)?)", line):
        key = FIELDS.get(match.group(1).upper())
        if key:
            values[key] = float(match.group(2))
    neutral = re.search(r"Neutral Current:\s+(-?\d+(?:\.\d+)?)", line)
    if neutral:
        values["neutral_current"] = float(neutral.group(1))
    for label, key in (("Total kW", "total_kw"), ("Total kVA", "total_kva"), ("Total kVAr", "total_kvar"), ("Average PF", "average_pf"), ("Frequency", "frequency"), ("Total kWh", "total_kwh"), ("Total kVAh", "total_kvah"), ("Total kVArh", "total_kvarh")):
        match = re.search(rf"{label}:\s+(-?\d+(?:\.\d+)?)", line)
        if match:
            values[key] = float(match.group(1))
    for label, key in (("THD R", "thd_v1n"), ("THD Y", "thd_v2n"), ("THD B", "thd_v3n"), ("THD V1N", "thd_v1n"), ("THD V2N", "thd_v2n"), ("THD V3N", "thd_v3n")):
        match = re.search(rf"{label}:?\s+(-?\d+(?:\.\d+)?)", line)
        if match:
            values[key] = float(match.group(1))
    return values


def post(body: dict) -> None:
    request = urllib.request.Request(
        INGEST,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "X-Ingest-Key": KEY},
    )
    try:
        with urllib.request.urlopen(request, timeout=3) as response:
            print(response.read().decode(), flush=True)
    except urllib.error.HTTPError as exc:
        print(f"ingest {exc.code} {exc.read().decode()}", flush=True)


def publish(packet: dict, meter_down: bool) -> None:
    if not packet.get("values"):
        return
    body = {
        "device_id": "stp-mfm384-01",
        "sequence_number": int(packet.get("sequence") or time.time()),
        "rssi": packet.get("rssi"),
        "snr": packet.get("snr"),
        "meter_online": "down" if meter_down else "up",
        "rs485_ok": "down" if meter_down else "up",
        "transmitter_ok": "up",
        "lora_ok": "down" if packet.get("lora_down") else "up",
        "receiver_ok": "up",
        "communication_status": "meter_off" if meter_down else "ok",
    }
    body.update(packet["values"])
    post(body)


def follow(port_name: str) -> None:
    port = serial.Serial(port_name, BAUD, timeout=0.4)
    print(f"Reading {port_name}. Dashboard follows this link.", flush=True)
    packet = {"values": {}}
    sequence = int(time.time())
    try:
        while True:
            raw = port.readline()
            if not raw:
                continue
            line = raw.decode("utf-8", "replace").strip()
            if not line:
                continue
            print(line, flush=True)
            header = re.search(r"LORA RX \| seq (\d+) \| RSSI (-?\d+) dBm \| SNR (-?[\d.]+)", line)
            if header:
                if packet["values"]:
                    publish(packet, False)
                sequence = int(header.group(1))
                packet = {"sequence": sequence, "rssi": int(header.group(2)), "snr": float(header.group(3)), "values": {}}
                continue
            if "METER READ FAILED" in line or "METER DATA READ" in line and "FAILED" in line:
                publish({"sequence": sequence + 1, "values": packet.get("values") or {"frequency": 50.0}, "lora_down": False}, True)
                sequence += 1
                continue
            if "LORA TX SUCCESS" in line and packet["values"]:
                packet["sequence"] = sequence
                publish(packet, False)
                sequence += 1
                packet = {"values": {}}
                continue
            found = numbers(line)
            if found:
                packet.setdefault("values", {}).update(found)
                packet["sequence"] = packet.get("sequence") or sequence
            if "Average THD is calculated" in line or line.startswith("====") and packet.get("values") and "v1n" in packet["values"] and "frequency" in packet["values"]:
                publish(packet, False)
                sequence = int(packet.get("sequence") or sequence) + 1
                packet = {"values": {}}
    finally:
        port.close()


def main() -> None:
    while True:
        ports = esp_ports()
        if not ports:
            print("No ESP32 is plugged into this PC. The dashboard stays offline until the receiver USB or a Wi-Fi post arrives.", flush=True)
            time.sleep(3)
            continue
        for name in ports:
            try:
                follow(name)
            except serial.SerialException as exc:
                print(f"{name} is busy ({exc}). Close the Arduino Serial Monitor.", flush=True)
            except Exception as exc:
                print(f"{name} stopped: {exc}", flush=True)
        time.sleep(3)


if __name__ == "__main__":
    main()
