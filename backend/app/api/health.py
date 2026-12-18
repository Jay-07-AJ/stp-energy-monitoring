from fastapi import APIRouter, Depends
from sqlalchemy.engine.url import make_url
from sqlalchemy.orm import Session

from app.api.deps import current_user, get_db
from app.config import get_settings
from app.database import active_url, ping
from app.models.settings import ApplicationSetting
from app.services.telemetry_service import latest_row, serialize
from app.utils.timeutil import as_utc, utcnow

router = APIRouter(tags=["health"])


def _db_public():
    url = make_url(active_url())
    return {
        "driver": url.drivername,
        "host": url.host,
        "port": url.port,
        "database": url.database,
        "username": url.username,
    }


def system_payload(db: Session) -> dict:
    settings = get_settings()
    plant = db.query(ApplicationSetting).first()
    stale_seconds = plant.stale_seconds if plant else 60
    database_ok = False
    database_error = None
    try:
        database_ok = ping()
    except Exception as exc:
        database_error = exc.__class__.__name__
    target = _db_public()
    hosted = str(target["driver"]).startswith("postgresql")
    row = latest_row(db) if database_ok else None
    reading = serialize(row, stale_seconds) if row else None
    simulated = bool(reading and (reading["origin"] == "simulator" or reading["stored_quality"] == "simulated"))
    fresh = bool(reading and not reading["stale"])

    def link(name, key, detail):
        if reading is None:
            state = "unknown"
        elif not fresh:
            state = "down"
        else:
            state = reading["links"].get(key, "unknown")
        return {"name": name, "state": state, "simulated": simulated and fresh, "detail": detail}

    layers = [
        link("Energy meter", "meter", "Selec MFM384-C link flag supplied by the receiver packet."),
        link("RS-485 Modbus", "rs485", "Modbus RTU link flag supplied by the receiver packet."),
        link("RS-485 to TTL", "rs485", "No separate TTL status bit is provided. This follows the RS-485 flag."),
        link("ESP32-S3 transmitter", "transmitter", "Transmitter heartbeat flag supplied by the receiver packet."),
        link("RA-02 LoRa", "lora", "LoRa link flag. RSSI and SNR are shown when the packet includes them."),
        link("ESP32-S3 receiver", "receiver", "Receiver publish reached this backend over Wi-Fi HTTP."),
        link("Wi-Fi HTTP", "receiver", "Inferred from a fresh ingest. There is no separate modem reading."),
        {"name": "FastAPI backend", "state": "up", "simulated": False, "detail": "This process answered the status request."},
        {"name": "Database", "state": "up" if database_ok else "down", "simulated": False, "detail": database_error or target["driver"]},
        {"name": "Hosted PostgreSQL", "state": "up" if hosted and database_ok else ("down" if hosted else "not_configured"), "simulated": False, "detail": "Site4Now PostgreSQL is the active database." if hosted else "The active database is local. Hosted PostgreSQL is not connected."},
    ]
    if reading is None:
        mode = "unavailable"
    elif simulated and fresh:
        mode = "simulated"
    elif not fresh:
        mode = "offline"
    else:
        mode = "live"
    return {
        "version": settings.version,
        "mode": mode,
        "demo_mode_enabled": settings.demo_mode,
        "database": target,
        "database_ok": database_ok,
        "hosted_database_connected": hosted and database_ok,
        "public_url": settings.public_url,
        "last_reading_at": reading["timestamp"] if reading else None,
        "last_reading_age_seconds": reading["age_seconds"] if reading else None,
        "server_time": utcnow().isoformat(),
        "timezone": plant.timezone if plant else settings.timezone,
        "layers": layers,
        "reading": reading,
    }


@router.get("/api/health")
def health():
    settings = get_settings()
    ok = False
    try:
        ok = ping()
    except Exception:
        ok = False
    return {"status": "ok" if ok else "degraded", "version": settings.version, "database": "up" if ok else "down", "demo_mode": settings.demo_mode, "time": utcnow().isoformat()}


@router.get("/api/system/status")
def status(db: Session = Depends(get_db), _user=Depends(current_user)):
    return system_payload(db)


@router.get("/api/system/communications")
def communications(db: Session = Depends(get_db), _user=Depends(current_user)):
    payload = system_payload(db)
    return {"mode": payload["mode"], "layers": payload["layers"], "last_reading_at": payload["last_reading_at"]}
