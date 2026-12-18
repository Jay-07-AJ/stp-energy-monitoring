from __future__ import annotations

import json
import math
import re
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.telemetry import Telemetry
from app.parameters import by_key, keys, measured_keys
from app.services.engineering import finite
from app.utils.timeutil import as_utc, utcnow

DEVICE_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")
DUP_WINDOW = timedelta(hours=12)


class IngestError(ValueError):
    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.status = status


def tri_state(value) -> str:
    if value is True or value == "up":
        return "up"
    if value is False or value == "down":
        return "down"
    if value in ("unknown", None, ""):
        return "unknown"
    return "unknown"


def parse_time(value) -> datetime:
    if value is None or value == "":
        return utcnow()
    if isinstance(value, datetime):
        return as_utc(value)
    text = str(value).replace("Z", "+00:00")
    try:
        return as_utc(datetime.fromisoformat(text))
    except ValueError as exc:
        raise IngestError("Timestamp is not a valid ISO-8601 value") from exc


def prepare_packet(payload: dict, origin: str) -> dict:
    device_id = str(payload.get("device_id") or "").strip()
    if not DEVICE_RE.match(device_id):
        raise IngestError("device_id must be 1-64 characters of letters, numbers, dot, colon, underscore or hyphen")
    try:
        sequence = int(payload.get("sequence_number"))
    except (TypeError, ValueError) as exc:
        raise IngestError("sequence_number is required") from exc
    if sequence < 0 or sequence > 4294967295:
        raise IngestError("sequence_number is out of range")
    timestamp = parse_time(payload.get("timestamp"))
    now = utcnow()
    if timestamp - now > timedelta(minutes=5):
        raise IngestError("Timestamp is too far in the future")

    catalogue = by_key()
    clean = {}
    invalid = False
    missing = False
    for key in measured_keys():
        if key not in payload or payload.get(key) is None or payload.get(key) == "":
            clean[key] = None
            missing = True
            continue
        number = finite(payload.get(key))
        if number is None:
            clean[key] = None
            invalid = True
            continue
        lo, hi = catalogue[key]["valid"]
        if number < lo or number > hi:
            clean[key] = None
            invalid = True
            continue
        clean[key] = number

    sources = {}
    phases = [clean.get("thd_v1n"), clean.get("thd_v2n"), clean.get("thd_v3n")]
    supplied_avg = payload.get("average_voltage_thd")
    if all(v is not None for v in phases):
        clean["average_voltage_thd"] = round(sum(phases) / 3.0, 4)
        sources["average_voltage_thd"] = "calculated"
    else:
        avg = finite(supplied_avg) if supplied_avg not in (None, "") else None
        lo, hi = catalogue["average_voltage_thd"]["valid"]
        if avg is None:
            clean["average_voltage_thd"] = None
        elif avg < lo or avg > hi:
            clean["average_voltage_thd"] = None
            invalid = True
        else:
            clean["average_voltage_thd"] = avg
            sources["average_voltage_thd"] = "device"

    if not any(clean.get(key) is not None for key in measured_keys()):
        raise IngestError("Packet does not contain any valid measurements. Missing values are not stored as zero.")

    if invalid:
        quality = "invalid"
    elif missing:
        quality = "partial"
    else:
        quality = "live"
    if origin == "simulator" and quality != "invalid":
        quality = "simulated"
    elif quality == "live" and (now - timestamp).total_seconds() > 86400:
        quality = "historical"

    rssi = finite(payload.get("rssi"))
    snr = finite(payload.get("snr"))
    if rssi is not None and not -150 <= rssi <= 20:
        rssi = None
    if snr is not None and not -30 <= snr <= 40:
        snr = None

    return {
        "device_id": device_id,
        "sequence_number": sequence,
        "timestamp": timestamp,
        "values": clean,
        "quality": quality,
        "origin": origin,
        "sources": sources,
        "rssi": rssi,
        "snr": snr,
        "communication_status": str(payload.get("communication_status") or "unknown")[:32],
        "meter_online": tri_state(payload.get("meter_online")),
        "rs485_ok": tri_state(payload.get("rs485_ok")),
        "transmitter_ok": tri_state(payload.get("transmitter_ok")),
        "lora_ok": tri_state(payload.get("lora_ok")),
        "receiver_ok": "up" if tri_state(payload.get("receiver_ok")) == "unknown" else tri_state(payload.get("receiver_ok")),
    }


def is_duplicate(db: Session, device_id: str, sequence: int, timestamp: datetime) -> bool:
    existing = (
        db.query(Telemetry)
        .filter(Telemetry.device_id == device_id, Telemetry.sequence_number == sequence)
        .order_by(Telemetry.timestamp.desc())
        .first()
    )
    if existing is None:
        return False
    return abs((as_utc(timestamp) - as_utc(existing.timestamp)).total_seconds()) < DUP_WINDOW.total_seconds()


def insert_packet(db: Session, payload: dict, origin: str = "meter") -> tuple[Telemetry | None, bool]:
    prepared = prepare_packet(payload, origin)
    if is_duplicate(db, prepared["device_id"], prepared["sequence_number"], prepared["timestamp"]):
        return None, True
    row = Telemetry(
        device_id=prepared["device_id"],
        sequence_number=prepared["sequence_number"],
        timestamp=prepared["timestamp"],
        rssi=prepared["rssi"],
        snr=prepared["snr"],
        communication_status=prepared["communication_status"],
        data_quality_status=prepared["quality"],
        origin=prepared["origin"],
        meter_online=prepared["meter_online"],
        rs485_ok=prepared["rs485_ok"],
        transmitter_ok=prepared["transmitter_ok"],
        lora_ok=prepared["lora_ok"],
        receiver_ok=prepared["receiver_ok"],
        field_sources=json.dumps(prepared["sources"]),
        created_at=utcnow(),
    )
    for key, value in prepared["values"].items():
        setattr(row, key, value)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row, False


def serialize(row: Telemetry, stale_seconds: int, now: datetime | None = None) -> dict:
    now = now or utcnow()
    age = max(0.0, (now - as_utc(row.timestamp)).total_seconds())
    limit = 20
    stale = age > limit and row.data_quality_status in {"live", "partial", "simulated", "historical", "offline"}
    quality = row.data_quality_status
    if stale and quality != "simulated":
        quality = "offline"
    try:
        sources = json.loads(row.field_sources or "{}")
    except json.JSONDecodeError:
        sources = {}
    return {
        "id": row.id,
        "device_id": row.device_id,
        "sequence_number": row.sequence_number,
        "timestamp": as_utc(row.timestamp).isoformat(),
        "created_at": as_utc(row.created_at).isoformat(),
        "values": {key: getattr(row, key) for key in keys()},
        "rssi": row.rssi,
        "snr": row.snr,
        "communication_status": row.communication_status,
        "data_quality_status": quality,
        "stored_quality": row.data_quality_status,
        "origin": row.origin,
        "stale": stale,
        "age_seconds": round(age, 1),
        "field_sources": sources,
        "links": {
            "meter": "down" if stale and row.origin == "meter" else (row.meter_online or "unknown"),
            "rs485": "down" if stale and row.origin == "meter" else (row.rs485_ok or "unknown"),
            "transmitter": "down" if stale and row.origin == "meter" else (row.transmitter_ok or "unknown"),
            "lora": "down" if stale and row.origin == "meter" else (row.lora_ok or "unknown"),
            "receiver": "down" if stale and row.origin == "meter" else (row.receiver_ok or "unknown"),
        },
    }


def latest_row(db: Session) -> Telemetry | None:
    return db.query(Telemetry).order_by(Telemetry.timestamp.desc(), Telemetry.id.desc()).first()


def parse_bound(value: str | None) -> datetime | None:
    if not value:
        return None
    return parse_time(value)


def resolve_window(range_key: str | None, start: str | None, end: str | None) -> tuple[datetime, datetime]:
    now = utcnow()
    start_dt = parse_bound(start)
    end_dt = parse_bound(end)
    if start_dt and end_dt:
        if end_dt < start_dt:
            raise IngestError("end must be after start")
        return start_dt, end_dt
    hours = {"1h": 1, "6h": 6, "12h": 12, "24h": 24, "7d": 24 * 7, "30d": 24 * 30, "90d": 24 * 90}.get(range_key or "24h", 24)
    return now - timedelta(hours=hours), now


def rows_between(db: Session, start: datetime, end: datetime, limit: int = 20000) -> list[Telemetry]:
    return (
        db.query(Telemetry)
        .filter(Telemetry.timestamp >= start, Telemetry.timestamp <= end)
        .order_by(Telemetry.timestamp.asc(), Telemetry.id.asc())
        .limit(limit)
        .all()
    )


def downsample(rows: list[Telemetry], max_points: int, fields: list[str]) -> list[dict]:
    if not rows:
        return []
    catalogue = by_key()
    if len(rows) <= max_points:
        chunks = [[row] for row in rows]
    else:
        size = math.ceil(len(rows) / max_points)
        chunks = [rows[i:i + size] for i in range(0, len(rows), size)]
    points = []
    for chunk in chunks:
        values = {}
        for field in fields:
            nums = [getattr(row, field) for row in chunk if getattr(row, field) is not None]
            if not nums:
                values[field] = None
            elif catalogue[field]["cumulative"]:
                values[field] = nums[-1]
            else:
                values[field] = sum(nums) / len(nums)
        points.append({"timestamp": as_utc(chunk[-1].timestamp).isoformat(), "values": values})
    return points


def field_stats(rows: list[Telemetry], fields: list[str]) -> dict:
    from app.services.engineering import stats
    return {field: stats([getattr(row, field) for row in rows]) for field in fields}
