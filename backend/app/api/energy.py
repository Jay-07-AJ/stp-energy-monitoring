import json

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import current_user, get_db
from app.models.settings import ApplicationSetting
from app.services.analytics import energy_report
from app.services.telemetry_service import IngestError, downsample, resolve_window, rows_between

router = APIRouter(prefix="/api/energy", tags=["energy"])


def _report(db, range_key, start, end):
    try:
        start_dt, end_dt = resolve_window(range_key, start, end)
    except IngestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    rows = rows_between(db, start_dt, end_dt)
    plant = db.query(ApplicationSetting).first()
    shifts = json.loads(plant.shifts_json or "[]") if plant else []
    body = energy_report(rows, plant.timezone if plant else "Asia/Kolkata", shifts, bool(plant and plant.shifts_configured))
    body["start"] = start_dt.isoformat()
    body["end"] = end_dt.isoformat()
    body["power_series"] = downsample(rows, 360, ["total_kw", "total_kva", "total_kvar"])
    body["register_series"] = downsample(rows, 360, ["total_kwh", "total_kvah", "total_kvarh"])
    previous_span = end_dt - start_dt
    prev_rows = rows_between(db, start_dt - previous_span, start_dt)
    previous = energy_report(prev_rows, plant.timezone if plant else "Asia/Kolkata", shifts, bool(plant and plant.shifts_configured))
    current_kwh = body["registers"]["total_kwh"]["consumption"]
    previous_kwh = previous["registers"]["total_kwh"]["consumption"]
    change = None
    if previous_kwh not in (None, 0):
        change = (current_kwh - previous_kwh) / previous_kwh * 100
    body["comparison"] = {"previous_kwh": previous_kwh, "current_kwh": current_kwh, "change_percent": change}
    return body


@router.get("/summary")
def summary(range_key: str | None = Query("7d", alias="range"), start: str | None = None, end: str | None = None, db: Session = Depends(get_db), _user=Depends(current_user)):
    return _report(db, range_key, start, end)


@router.get("/daily")
def daily(range_key: str | None = Query("30d", alias="range"), start: str | None = None, end: str | None = None, db: Session = Depends(get_db), _user=Depends(current_user)):
    body = _report(db, range_key, start, end)
    return {"daily": body["daily"], "note": body["note"]}


@router.get("/monthly")
def monthly(range_key: str | None = Query("90d", alias="range"), start: str | None = None, end: str | None = None, db: Session = Depends(get_db), _user=Depends(current_user)):
    body = _report(db, range_key, start, end)
    return {"monthly": body["monthly"], "note": body["note"]}


@router.get("/consumption")
def consumption(range_key: str | None = Query("7d", alias="range"), start: str | None = None, end: str | None = None, db: Session = Depends(get_db), _user=Depends(current_user)):
    return _report(db, range_key, start, end)
