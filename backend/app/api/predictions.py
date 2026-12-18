from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import current_user, get_db
from app.ml.forecasting import forecast
from app.models.records import PredictionHistory
from app.parameters import by_key
from app.services.telemetry_service import resolve_window, rows_between
from app.utils.timeutil import as_utc, utcnow

router = APIRouter(prefix="/api/predict", tags=["predictions"])


class PredictIn(BaseModel):
    target: str = "total_kw"
    model: str = "linear"
    horizon: str = Field(default="24h", pattern="^(1h|6h|24h|7d)$")


def _run(db, body: PredictIn):
    if body.target not in by_key():
        raise HTTPException(status_code=400, detail="Unknown target")
    if body.model not in {"linear", "random_forest", "gradient_boosting"}:
        raise HTTPException(status_code=400, detail="Unknown model")
    start, end = resolve_window("90d", None, None)
    rows = rows_between(db, start, end, limit=20000)
    result = forecast(rows, body.target, body.model, body.horizon)
    metrics = result.get("metrics") or {}
    db.add(PredictionHistory(
        created_at=utcnow(),
        target=body.target,
        model_name=result.get("model") or body.model,
        horizon=body.horizon,
        samples=result.get("samples") or 0,
        mae=metrics.get("mae"),
        rmse=metrics.get("rmse"),
        r2=metrics.get("r2"),
        reliable=bool(result.get("reliable")),
        notes=result.get("message"),
    ))
    db.commit()
    return result


@router.post("/train")
def train(body: PredictIn, db: Session = Depends(get_db), _user=Depends(current_user)):
    result = _run(db, body)
    return {"trained": True, "performance": result.get("metrics"), "model": result.get("model"), "samples": result.get("samples"), "reliable": result.get("reliable"), "message": result.get("message")}


@router.post("")
def predict(body: PredictIn, db: Session = Depends(get_db), _user=Depends(current_user)):
    return _run(db, body)


@router.get("/history")
def history(db: Session = Depends(get_db), _user=Depends(current_user)):
    rows = db.query(PredictionHistory).order_by(PredictionHistory.created_at.desc()).limit(30).all()
    return {"items": [{
        "id": row.id,
        "created_at": as_utc(row.created_at).isoformat(),
        "target": row.target,
        "model": row.model_name,
        "horizon": row.horizon,
        "samples": row.samples,
        "mae": row.mae,
        "rmse": row.rmse,
        "r2": row.r2,
        "reliable": row.reliable,
        "notes": row.notes,
    } for row in rows]}


@router.get("/performance")
def performance(db: Session = Depends(get_db), _user=Depends(current_user)):
    return history(db=db, _user=_user)
