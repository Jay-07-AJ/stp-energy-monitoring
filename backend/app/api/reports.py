import csv
import io
import json

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import current_user, get_db
from app.models.alerts import Alert
from app.models.records import ReportHistory
from app.models.settings import ApplicationSetting
from app.parameters import by_key, keys
from app.services.analytics import (
    current_report, energy_report, power_factor_report, power_report, quality_report,
    recommendations, voltage_report,
)
from app.services.telemetry_service import IngestError, resolve_window, rows_between, serialize
from app.utils.timeutil import as_utc, utcnow

router = APIRouter(prefix="/api/reports", tags=["reports"])
export_router = APIRouter(prefix="/api/export", tags=["export"])


class ReportIn(BaseModel):
    period: str = "daily"
    start: str | None = None
    end: str | None = None


def _build(db, period, start, end):
    preset = {"daily": "24h", "weekly": "7d", "monthly": "30d"}.get(period, "24h")
    try:
        start_dt, end_dt = resolve_window(None if start and end else preset, start, end)
    except IngestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    rows = rows_between(db, start_dt, end_dt)
    plant = db.query(ApplicationSetting).first()
    shifts = json.loads(plant.shifts_json or "[]") if plant else []
    voltage = voltage_report(rows, plant.nominal_voltage_ln if plant else 230, plant.nominal_voltage_ll if plant else 400)
    current = current_report(rows)
    power = power_report(rows)
    factor = power_factor_report(rows)
    quality = quality_report(rows)
    energy = energy_report(rows, plant.timezone if plant else "Asia/Kolkata", shifts, bool(plant and plant.shifts_configured))
    alerts = db.query(Alert).filter(Alert.timestamp >= start_dt, Alert.timestamp <= end_dt).all()
    summary = {
        "period": period,
        "start": start_dt.isoformat(),
        "end": end_dt.isoformat(),
        "generated_at": utcnow().isoformat(),
        "plant": {"name": plant.plant_name, "location": plant.plant_location, "code": plant.plant_code, "timezone": plant.timezone} if plant else {},
        "system": "STP Wireless Energy Monitoring & Electrical Parameter Analysis",
        "sample_count": len(rows),
        "voltage": voltage,
        "current": current,
        "power": power,
        "power_factor": factor,
        "quality": quality,
        "energy": {key: value for key, value in energy.items() if key not in {"power_series", "register_series"}},
        "alerts": {"total": len(alerts), "critical": sum(1 for a in alerts if a.severity == "critical"), "warning": sum(1 for a in alerts if a.severity == "warning")},
        "recommendations": recommendations(voltage, current, factor, quality, energy),
        "conclusion": "Values in this report come from stored telemetry for the selected period. Simulated rows are labelled by origin and must not be treated as meter readings.",
    }
    return summary


@router.post("/generate")
def generate(body: ReportIn, db: Session = Depends(get_db), user=Depends(current_user)):
    if body.period not in {"daily", "weekly", "monthly"}:
        raise HTTPException(status_code=400, detail="Period must be daily, weekly or monthly")
    summary = _build(db, body.period, body.start, body.end)
    db.add(ReportHistory(
        created_at=utcnow(),
        period=body.period,
        period_start=as_utc(summary["start"]) if False else __import__("datetime").datetime.fromisoformat(summary["start"]),
        period_end=__import__("datetime").datetime.fromisoformat(summary["end"]),
        generated_by=user.username,
        summary_json=json.dumps(summary),
    ))
    db.commit()
    return summary


@router.get("/history")
def history(db: Session = Depends(get_db), _user=Depends(current_user)):
    rows = db.query(ReportHistory).order_by(ReportHistory.created_at.desc()).limit(20).all()
    return {"items": [{"id": row.id, "created_at": as_utc(row.created_at).isoformat(), "period": row.period, "generated_by": row.generated_by, "start": as_utc(row.period_start).isoformat(), "end": as_utc(row.period_end).isoformat()} for row in rows]}


def _rows(db, start, end, range_key):
    try:
        start_dt, end_dt = resolve_window(range_key, start, end)
    except IngestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    plant = db.query(ApplicationSetting).first()
    rows = rows_between(db, start_dt, end_dt)
    stale = plant.stale_seconds if plant else 60
    return [serialize(row, stale) for row in rows], plant


@export_router.get("/csv")
def export_csv(
    range_key: str | None = Query("24h", alias="range"),
    start: str | None = None,
    end: str | None = None,
    parameters: str | None = None,
    db: Session = Depends(get_db),
    _user=Depends(current_user),
):
    selected = [item for item in (parameters.split(",") if parameters else keys()) if item in keys()]
    items, plant = _rows(db, start, end, range_key)
    delimiter = plant.csv_delimiter if plant and plant.csv_delimiter else ","
    if delimiter == "\\t":
        delimiter = "\t"

    def generate():
        buffer = io.StringIO()
        writer = csv.writer(buffer, delimiter=delimiter)
        header = ["timestamp_utc", "device_id", "sequence_number", "data_quality_status", "origin", "stale"] + [f"{key}_{by_key()[key]['unit'] or 'value'}" for key in selected]
        writer.writerow(header)
        yield buffer.getvalue()
        buffer.seek(0)
        buffer.truncate(0)
        for item in items:
            writer.writerow([
                item["timestamp"], item["device_id"], item["sequence_number"], item["data_quality_status"], item["origin"], item["stale"],
                *[item["values"].get(key) if item["values"].get(key) is not None else "" for key in selected],
            ])
            yield buffer.getvalue()
            buffer.seek(0)
            buffer.truncate(0)

    return StreamingResponse(generate(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=stp-telemetry.csv"})


@export_router.get("/json")
def export_json(
    range_key: str | None = Query("24h", alias="range"),
    start: str | None = None,
    end: str | None = None,
    parameters: str | None = None,
    db: Session = Depends(get_db),
    _user=Depends(current_user),
):
    selected = [item for item in (parameters.split(",") if parameters else keys()) if item in keys()]
    items, _plant = _rows(db, start, end, range_key)
    trimmed = []
    for item in items:
        copy = dict(item)
        copy["values"] = {key: item["values"].get(key) for key in selected}
        trimmed.append(copy)
    return {"count": len(trimmed), "parameters": [{**by_key()[key]} for key in selected], "items": trimmed}
