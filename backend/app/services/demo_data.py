from __future__ import annotations

import math
import random
from datetime import timedelta

from sqlalchemy.orm import Session

from app.models.telemetry import Telemetry
from app.services.anomaly_service import threshold_alerts
from app.services.telemetry_service import insert_packet, latest_row
from app.utils.timeutil import utcnow

DEVICE = "stp-mfm384-demo"


def _packet(ts, sequence, rng, kwh, kvah, kvarh, anomaly=None):
    hour = ts.hour + ts.minute / 60
    shape = 8 + 7 * math.sin((hour - 7) / 24 * 2 * math.pi)
    kw = max(4.0, shape) + rng.uniform(-0.25, 0.25)
    pf = min(0.99, max(0.9, 0.93 + rng.uniform(-0.015, 0.015)))
    v1, v2, v3 = 230.2 + rng.uniform(-1.2, 1.2), 229.4 + rng.uniform(-1.2, 1.2), 230.8 + rng.uniform(-1.2, 1.2)
    thd = [2.3 + rng.uniform(0, 0.4), 2.5 + rng.uniform(0, 0.4), 2.2 + rng.uniform(0, 0.4)]
    if anomaly == "voltage":
        v1 = 282.0
    if anomaly == "pf":
        pf = 0.62
    if anomaly == "thd":
        thd = [9.6, 9.2, 9.8]
    if anomaly == "energy":
        kwh += 42.0
    kva = kw / max(pf, 0.2)
    kvar = math.sqrt(max(kva * kva - kw * kw, 0))
    current = kw * 1000 / (math.sqrt(3) * 400 * max(pf, 0.2))
    i1 = current * (1 + rng.uniform(-0.03, 0.03))
    i2 = current * (1 + rng.uniform(-0.03, 0.03))
    i3 = current * (1 + rng.uniform(-0.03, 0.03))
    return {
        "device_id": DEVICE,
        "sequence_number": sequence,
        "timestamp": ts.isoformat(),
        "v1n": round(v1, 2), "v2n": round(v2, 2), "v3n": round(v3, 2),
        "v12": round(v1 * math.sqrt(3) * 0.998, 2),
        "v23": round(v2 * math.sqrt(3) * 1.001, 2),
        "v31": round(v3 * math.sqrt(3) * 0.999, 2),
        "i1": round(i1, 3), "i2": round(i2, 3), "i3": round(i3, 3),
        "neutral_current": round(abs(i1 - i2) * 0.15 + 0.25, 3),
        "total_kw": round(kw, 3), "total_kva": round(kva, 3), "total_kvar": round(kvar, 3),
        "average_pf": round(pf, 3), "pf1": round(pf - 0.005, 3), "pf2": round(pf, 3), "pf3": round(pf + 0.004, 3),
        "frequency": round(50 + rng.uniform(-0.04, 0.04), 2),
        "total_kwh": round(kwh, 3), "total_kvah": round(kvah, 3), "total_kvarh": round(kvarh, 3),
        "thd_v1n": round(thd[0], 2), "thd_v2n": round(thd[1], 2), "thd_v3n": round(thd[2], 2),
        "rssi": round(-78 + rng.uniform(-4, 4), 1), "snr": round(8 + rng.uniform(-1, 1), 1),
        "communication_status": "ok",
        "meter_online": "up", "rs485_ok": "up", "transmitter_ok": "up", "lora_ok": "up", "receiver_ok": "up",
        "_kw": kw, "_kva": kva, "_kvar": kvar,
    }


def seed_history(db: Session) -> int:
    if db.query(Telemetry).filter(Telemetry.origin == "simulator").count() >= 200:
        return 0
    rng = random.Random(7)
    start = utcnow() - timedelta(days=14)
    kwh, kvah, kvarh = 12540.0, 13880.0, 2140.0
    anomalies = {80: "voltage", 160: "pf", 240: "thd", 300: "energy"}
    created = 0
    for index in range(336):
        ts = start + timedelta(hours=index)
        if index == 335:
            ts = utcnow() - timedelta(seconds=20)
        packet = _packet(ts, index + 1, rng, kwh, kvah, kvarh, anomalies.get(index))
        kw, kva, kvar = packet.pop("_kw"), packet.pop("_kva"), packet.pop("_kvar")
        row, duplicate = insert_packet(db, packet, origin="simulator")
        if row is not None:
            created += 1
            if index in anomalies and anomalies[index] != "energy":
                threshold_alerts(db, row)
                db.commit()
        kwh += max(kw, 0)
        kvah += kva
        kvarh += kvar * 0.2
    return created


def generate_live(db: Session):
    rng = random.Random()
    last = latest_row(db)
    sequence = 1 if last is None else int(last.sequence_number) + 1
    if sequence > 4294967295:
        sequence = 1
    kwh = 12540.0 if last is None or last.total_kwh is None else last.total_kwh
    kvah = 13880.0 if last is None or last.total_kvah is None else last.total_kvah
    kvarh = 2140.0 if last is None or last.total_kvarh is None else last.total_kvarh
    anomaly = "voltage" if rng.random() < 0.03 else None
    packet = _packet(utcnow(), sequence, rng, kwh, kvah, kvarh, anomaly)
    kw, kva, kvar = packet.pop("_kw"), packet.pop("_kva"), packet.pop("_kvar")
    packet["total_kwh"] = round(kwh + max(kw, 0) * 5 / 3600, 3)
    packet["total_kvah"] = round(kvah + kva * 5 / 3600, 3)
    packet["total_kvarh"] = round(kvarh + kvar * 0.2 * 5 / 3600, 3)
    row, duplicate = insert_packet(db, packet, origin="simulator")
    if row is not None and anomaly:
        threshold_alerts(db, row)
        db.commit()
    return row
