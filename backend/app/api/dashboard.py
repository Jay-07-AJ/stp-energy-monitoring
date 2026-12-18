from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import current_user, get_db
from app.models.alerts import Alert
from app.models.settings import ApplicationSetting
from app.parameters import keys
from app.services.telemetry_service import IngestError, downsample, latest_row, resolve_window, rows_between, serialize
from app.api.health import system_payload

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])
KPI = ["total_kw", "total_kva", "total_kvar", "total_kwh", "average_pf", "frequency"]


@router.get("/overview")
def overview(db: Session = Depends(get_db), _user=Depends(current_user)):
    plant = db.query(ApplicationSetting).first()
    stale = plant.stale_seconds if plant else 60
    row = latest_row(db)
    reading = serialize(row, stale) if row else None
    if reading is None:
        mode = "unavailable"
    elif reading["origin"] == "simulator" or reading["stored_quality"] == "simulated":
        mode = "simulated"
    elif reading["origin"] == "meter" and not reading["stale"] and reading["links"].get("meter") != "down" and reading["links"].get("lora") != "down":
        mode = "live"
    elif reading["stale"] or reading["links"].get("meter") == "down" or reading["links"].get("lora") == "down":
        mode = "offline"
    elif reading["data_quality_status"] in {"partial", "invalid"}:
        mode = reading["data_quality_status"]
    else:
        mode = "live"
    alerts = db.query(Alert).order_by(Alert.timestamp.desc()).limit(8).all()
    from app.api.anomalies import alert_out
    return {
        "mode": mode,
        "plant": {
            "name": plant.plant_name if plant else "",
            "location": plant.plant_location if plant else "",
            "code": plant.plant_code if plant else "",
            "timezone": plant.timezone if plant else "Asia/Kolkata",
        },
        "reading": reading,
        "kpis": [{"key": key, "value": None if reading is None else reading["values"].get(key)} for key in KPI],
        "alerts": [alert_out(item) for item in alerts],
        "system": system_payload(db),
    }


@router.get("/kpis")
def kpis(db: Session = Depends(get_db), _user=Depends(current_user)):
    return overview(db=db, _user=_user)["kpis"]


@router.get("/trends")
def trends(
    db: Session = Depends(get_db),
    _user=Depends(current_user),
    range_key: str | None = Query("24h", alias="range"),
    start: str | None = None,
    end: str | None = None,
    parameters: str | None = None,
    max_points: int = Query(360, ge=20, le=1000),
):
    selected = [item for item in (parameters.split(",") if parameters else keys()) if item]
    unknown = [item for item in selected if item not in keys()]
    if unknown:
        raise HTTPException(status_code=400, detail=f"Unknown parameters: {', '.join(unknown)}")
    try:
        start_dt, end_dt = resolve_window(range_key, start, end)
    except IngestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    rows = rows_between(db, start_dt, end_dt)
    from app.services.telemetry_service import field_stats
    return {
        "start": start_dt.isoformat(),
        "end": end_dt.isoformat(),
        "count": len(rows),
        "truncated": len(rows) >= 20000,
        "points": downsample(rows, max_points, selected),
        "stats": field_stats(rows, selected),
    }
