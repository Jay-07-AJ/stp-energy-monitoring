import hmac
import logging

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import current_user, get_db
from app.config import get_settings
from app.models.settings import ApplicationSetting
from app.models.telemetry import Telemetry
from app.parameters import keys
from app.realtime import hub
from app.services.anomaly_service import threshold_alerts
from app.services.telemetry_service import IngestError, field_stats, insert_packet, latest_row, resolve_window, rows_between, downsample, serialize

router = APIRouter(prefix="/api/telemetry", tags=["telemetry"])
log = logging.getLogger("stp.telemetry")


class IngestIn(BaseModel):
    device_id: str
    sequence_number: int
    timestamp: str | None = None
    model_config = {"extra": "allow"}


def _stale(db: Session) -> int:
    row = db.query(ApplicationSetting).first()
    return row.stale_seconds if row else 60


def _latest(db: Session):
    row = latest_row(db)
    if row is None:
        return None
    return serialize(row, _stale(db))


@router.post("/ingest")
async def ingest(body: IngestIn, db: Session = Depends(get_db), x_ingest_key: str = Header(default="")):
    expected = get_settings().ingest_api_key
    if not expected or not hmac.compare_digest(x_ingest_key.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Invalid ingest key")
    try:
        row, duplicate = insert_packet(db, body.model_dump(), origin="meter")
    except IngestError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc
    if duplicate:
        log.info("Duplicate packet ignored for %s sequence %s", body.device_id, body.sequence_number)
        return {"accepted": False, "duplicate": True}
    threshold_alerts(db, row)
    db.commit()
    payload = serialize(row, _stale(db))
    await hub.broadcast({"type": "telemetry", "reading": payload})
    return {"accepted": True, "duplicate": False, "id": row.id, "data_quality_status": payload["data_quality_status"]}


@router.get("/latest")
def latest(db: Session = Depends(get_db), _user=Depends(current_user)):
    return {"reading": _latest(db)}


@router.get("/current")
def current(db: Session = Depends(get_db), _user=Depends(current_user)):
    return {"reading": _latest(db)}


@router.get("/history")
def history(
    db: Session = Depends(get_db),
    _user=Depends(current_user),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    start: str | None = None,
    end: str | None = None,
    range_key: str | None = Query(None, alias="range"),
    parameter: str | None = None,
    q: str | None = None,
    sort: str = "timestamp",
    direction: str = "desc",
):
    try:
        start_dt, end_dt = resolve_window(range_key, start, end)
    except IngestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    query = db.query(Telemetry).filter(Telemetry.timestamp >= start_dt, Telemetry.timestamp <= end_dt)
    if parameter:
        if parameter not in keys():
            raise HTTPException(status_code=400, detail="Unknown parameter")
        query = query.filter(getattr(Telemetry, parameter).isnot(None))
    if q:
        query = query.filter(Telemetry.device_id.contains(q[:64]))
    total = query.count()
    columns = {"timestamp": Telemetry.timestamp, "id": Telemetry.id, "sequence_number": Telemetry.sequence_number}
    column = columns.get(sort, Telemetry.timestamp)
    query = query.order_by(column.asc() if direction == "asc" else column.desc())
    rows = query.offset((page - 1) * page_size).limit(page_size).all()
    stale = _stale(db)
    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "start": start_dt.isoformat(),
        "end": end_dt.isoformat(),
        "items": [serialize(row, stale) for row in rows],
    }


@router.get("/summary")
def summary(
    db: Session = Depends(get_db),
    _user=Depends(current_user),
    range_key: str | None = Query("24h", alias="range"),
    start: str | None = None,
    end: str | None = None,
):
    try:
        start_dt, end_dt = resolve_window(range_key, start, end)
    except IngestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    rows = rows_between(db, start_dt, end_dt)
    return {"start": start_dt.isoformat(), "end": end_dt.isoformat(), "count": len(rows), "stats": field_stats(rows, keys()), "truncated": len(rows) >= 20000}


@router.get("/health")
def telemetry_health(db: Session = Depends(get_db), _user=Depends(current_user)):
    reading = _latest(db)
    return {"reading": reading, "receiving": bool(reading and not reading["stale"] and reading["origin"] == "meter")}
