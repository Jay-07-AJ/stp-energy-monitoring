# ESP32-S3 receiver to backend

Keep the existing Modbus register map and LoRa packet format. Add a separate publisher that runs after a packet has already been parsed and printed on the Serial Monitor.

## Behaviour

- Wi-Fi SSID, password and backend URL come from firmware configuration, not from the dashboard source.
- Post JSON to `POST /api/telemetry/ingest` with header `X-Ingest-Key`.
- Use a short HTTP timeout (about 2 seconds) and a bounded queue (about 20 packets).
- If the queue is full, drop the oldest packet and keep receiving LoRa.
- Retry a failed post a limited number of times. A response of `{ "duplicate": true }` means the packet was already stored; do not retry it.
- Do not block the LoRa receive loop while waiting for Wi-Fi or the backend.
- Continue printing the current Serial Monitor line so hardware validation still works offline.

## JSON fields

Required: `device_id`, `sequence_number`.

Optional timestamp in UTC ISO-8601. If omitted, the server time is used.

Measurement keys, any of which may be omitted: `v1n`, `v2n`, `v3n`, `v12`, `v23`, `v31`, `i1`, `i2`, `i3`, `neutral_current`, `total_kw`, `total_kva`, `total_kvar`, `average_pf`, `pf1`, `pf2`, `pf3`, `frequency`, `total_kwh`, `total_kvah`, `total_kvarh`, `thd_v1n`, `thd_v2n`, `thd_v3n`.

Do not send `0` in place of a register that was not read. Omit the field or send `null`.

Link flags use `"up"`, `"down"` or `"unknown"`: `meter_online`, `rs485_ok`, `transmitter_ok`, `lora_ok`, `receiver_ok`. Also send `rssi`, `snr` and `communication_status` when known.

`average_voltage_thd` is calculated by the backend when all three phase THD values are present.

## Sequence numbers

The backend treats the same `device_id` and `sequence_number` inside 12 hours as a retransmission and ignores the second copy. A repeated sequence after that window is accepted as a rollover.

## Example

```json
{
  "device_id": "stp-mfm384-01",
  "sequence_number": 1204,
  "timestamp": "2026-12-16T12:30:00Z",
  "v1n": 230.2,
  "v2n": 229.4,
  "v3n": 231.0,
  "total_kw": 12.4,
  "frequency": 50.01,
  "meter_online": "up",
  "rs485_ok": "up",
  "transmitter_ok": "up",
  "lora_ok": "up",
  "rssi": -81,
  "snr": 7.5,
  "communication_status": "ok"
}
```

A sketch of the non-blocking post is in `firmware/receiver_publisher/README.md`.
