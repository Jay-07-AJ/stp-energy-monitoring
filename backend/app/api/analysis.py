import json

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import current_user, get_db
from app.models.settings import ApplicationSetting
from app.services.analytics import current_report, power_factor_report, power_report, quality_report, voltage_report
from app.services.telemetry_service import IngestError, downsample, resolve_window, rows_between

router = APIRouter(prefix="/api/analysis", tags=["analysis"])


def _load(db, range_key, start, end):
    try:
        start_dt, end_dt = resolve_window(range_key, start, end)
    except IngestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    rows = rows_between(db, start_dt, end_dt)
    plant = db.query(ApplicationSetting).first()
    return rows, plant, start_dt, end_dt


def _pack(rows, start_dt, end_dt, fields, body):
    body["start"] = start_dt.isoformat()
    body["end"] = end_dt.isoformat()
    body["count"] = len(rows)
    body["series"] = downsample(rows, 360, fields)
    return body


@router.get("/voltage")
def voltage(range_key: str | None = Query("24h", alias="range"), start: str | None = None, end: str | None = None, db: Session = Depends(get_db), _user=Depends(current_user)):
    rows, plant, start_dt, end_dt = _load(db, range_key, start, end)
    nominal_ln = plant.nominal_voltage_ln if plant else 230
    nominal_ll = plant.nominal_voltage_ll if plant else 400
    return _pack(rows, start_dt, end_dt, ["v1n", "v2n", "v3n", "v12", "v23", "v31"], voltage_report(rows, nominal_ln, nominal_ll))


@router.get("/current")
def current(range_key: str | None = Query("24h", alias="range"), start: str | None = None, end: str | None = None, db: Session = Depends(get_db), _user=Depends(current_user)):
    rows, _plant, start_dt, end_dt = _load(db, range_key, start, end)
    return _pack(rows, start_dt, end_dt, ["i1", "i2", "i3", "neutral_current"], current_report(rows))


@router.get("/power")
def power(range_key: str | None = Query("24h", alias="range"), start: str | None = None, end: str | None = None, db: Session = Depends(get_db), _user=Depends(current_user)):
    rows, _plant, start_dt, end_dt = _load(db, range_key, start, end)
    return _pack(rows, start_dt, end_dt, ["total_kw", "total_kva", "total_kvar"], power_report(rows))


@router.get("/power-factor")
def power_factor(range_key: str | None = Query("24h", alias="range"), start: str | None = None, end: str | None = None, db: Session = Depends(get_db), _user=Depends(current_user)):
    rows, _plant, start_dt, end_dt = _load(db, range_key, start, end)
    return _pack(rows, start_dt, end_dt, ["average_pf", "pf1", "pf2", "pf3"], power_factor_report(rows))


@router.get("/power-quality")
def power_quality(range_key: str | None = Query("24h", alias="range"), start: str | None = None, end: str | None = None, db: Session = Depends(get_db), _user=Depends(current_user)):
    rows, _plant, start_dt, end_dt = _load(db, range_key, start, end)
    return _pack(rows, start_dt, end_dt, ["average_voltage_thd", "thd_v1n", "thd_v2n", "thd_v3n"], quality_report(rows))
