from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import current_user, get_db, require_admin
from app.models.alerts import Alert, AnomalyThreshold
from app.parameters import by_key
from app.services.anomaly_service import scan
from app.services.telemetry_service import rows_between, resolve_window
from app.utils.timeutil import as_utc, utcnow

router = APIRouter(prefix="/api/anomalies", tags=["anomalies"])


def alert_out(item: Alert) -> dict:
    meta = by_key().get(item.parameter_key, {})
    name = meta.get("name", item.parameter_key)
    unit = meta.get("unit", "")
    message = item.message
    if item.method == "threshold" and item.actual_value is not None and item.threshold_value is not None:
        shown = f"{item.actual_value:.3f}".rstrip("0").rstrip(".")
        limit = f"{item.threshold_value:.3f}".rstrip("0").rstrip(".")
        message = f"{name} is {shown} {unit}, outside the {item.severity} limit of {limit}."
    return {
        "id": item.id,
        "timestamp": as_utc(item.timestamp).isoformat(),
        "parameter_key": item.parameter_key,
        "parameter_name": name,
        "unit": unit,
        "message": message,
        "severity": item.severity,
        "actual_value": item.actual_value,
        "threshold_value": item.threshold_value,
        "method": item.method,
        "acknowledged": item.acknowledged,
        "acknowledged_by": item.acknowledged_by,
        "acknowledged_at": as_utc(item.acknowledged_at).isoformat() if item.acknowledged_at else None,
        "details": item.details,
    }


class ThresholdIn(BaseModel):
    parameter_key: str
    enabled: bool = True
    warning_min: float | None = None
    warning_max: float | None = None
    critical_min: float | None = None
    critical_max: float | None = None


class ThresholdUpdate(BaseModel):
    items: list[ThresholdIn]


@router.get("")
def list_alerts(page: int = 1, page_size: int = 50, severity: str | None = None, db: Session = Depends(get_db), _user=Depends(current_user)):
    query = db.query(Alert)
    if severity:
        query = query.filter(Alert.severity == severity)
    total = query.count()
    rows = query.order_by(Alert.timestamp.desc()).offset((page - 1) * page_size).limit(min(page_size, 200)).all()
    return {"page": page, "page_size": page_size, "total": total, "items": [alert_out(row) for row in rows]}


@router.get("/history")
def history(page: int = 1, page_size: int = 50, db: Session = Depends(get_db), _user=Depends(current_user)):
    return list_alerts(page=page, page_size=page_size, severity=None, db=db, _user=_user)


@router.post("/detect")
def detect(db: Session = Depends(get_db), _user=Depends(current_user)):
    start, end = resolve_window("7d", None, None)
    rows = rows_between(db, start, end, limit=2000)
    result = scan(db, rows)
    return result


@router.put("/thresholds")
def update_thresholds(body: ThresholdUpdate, db: Session = Depends(get_db), user=Depends(require_admin)):
    known = by_key()
    for item in body.items:
        if item.parameter_key not in known:
            raise HTTPException(status_code=400, detail=f"Unknown parameter {item.parameter_key}")
        row = db.query(AnomalyThreshold).filter(AnomalyThreshold.parameter_key == item.parameter_key).first()
        if row is None:
            row = AnomalyThreshold(parameter_key=item.parameter_key)
            db.add(row)
        row.enabled = item.enabled
        row.warning_min = item.warning_min
        row.warning_max = item.warning_max
        row.critical_min = item.critical_min
        row.critical_max = item.critical_max
    db.commit()
    return {"ok": True, "updated_by": user.username}


@router.get("/thresholds")
def get_thresholds(db: Session = Depends(get_db), _user=Depends(current_user)):
    rows = db.query(AnomalyThreshold).order_by(AnomalyThreshold.parameter_key.asc()).all()
    return {"items": [{
        "parameter_key": row.parameter_key,
        "name": by_key()[row.parameter_key]["name"],
        "unit": by_key()[row.parameter_key]["unit"],
        "enabled": row.enabled,
        "warning_min": row.warning_min,
        "warning_max": row.warning_max,
        "critical_min": row.critical_min,
        "critical_max": row.critical_max,
    } for row in rows if row.parameter_key in by_key()]}


@router.put("/{alert_id}/acknowledge")
def acknowledge(alert_id: int, db: Session = Depends(get_db), user=Depends(current_user)):
    row = db.query(Alert).filter(Alert.id == alert_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    row.acknowledged = True
    row.acknowledged_by = user.username
    row.acknowledged_at = utcnow()
    db.commit()
    return alert_out(row)
