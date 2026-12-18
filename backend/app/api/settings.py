import json
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import current_user, get_db, require_admin
from app.models.settings import ApplicationSetting

router = APIRouter(prefix="/api/settings", tags=["settings"])


class ShiftIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    start: str = Field(pattern=r"^\d{2}:\d{2}$")
    end: str = Field(pattern=r"^\d{2}:\d{2}$")


class SettingsIn(BaseModel):
    plant_name: str = Field(min_length=1, max_length=160)
    plant_location: str = Field(min_length=1, max_length=240)
    plant_code: str = Field(min_length=1, max_length=64)
    timezone: str
    date_format: str = "DD MMM YYYY HH:mm"
    refresh_seconds: int = Field(ge=2, le=120)
    stale_seconds: int = Field(ge=10, le=3600)
    retention_days: int = Field(ge=7, le=3650)
    nominal_voltage_ln: float = Field(gt=0, lt=1000)
    nominal_voltage_ll: float = Field(gt=0, lt=1500)
    ml_model: str
    forecast_horizon: str
    animation_enabled: bool = True
    theme: str
    shifts: list[ShiftIn] = []
    shifts_configured: bool = False
    report_period: str = "daily"
    csv_delimiter: str = ","
    expected_sample_seconds: int = Field(ge=1, le=3600)


def settings_out(row: ApplicationSetting) -> dict:
    return {
        "plant_name": row.plant_name,
        "plant_location": row.plant_location,
        "plant_code": row.plant_code,
        "timezone": row.timezone,
        "date_format": row.date_format,
        "refresh_seconds": row.refresh_seconds,
        "stale_seconds": row.stale_seconds,
        "retention_days": row.retention_days,
        "nominal_voltage_ln": row.nominal_voltage_ln,
        "nominal_voltage_ll": row.nominal_voltage_ll,
        "ml_model": row.ml_model,
        "forecast_horizon": row.forecast_horizon,
        "animation_enabled": row.animation_enabled,
        "theme": row.theme,
        "shifts": json.loads(row.shifts_json or "[]"),
        "shifts_configured": row.shifts_configured,
        "report_period": row.report_period,
        "csv_delimiter": row.csv_delimiter,
        "expected_sample_seconds": row.expected_sample_seconds,
    }


@router.get("")
def get_settings_row(db: Session = Depends(get_db), _user=Depends(current_user)):
    row = db.query(ApplicationSetting).first()
    return settings_out(row)


@router.put("")
def update_settings(body: SettingsIn, db: Session = Depends(get_db), _user=Depends(require_admin)):
    try:
        ZoneInfo(body.timezone)
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Unknown timezone") from exc
    if body.ml_model not in {"linear", "random_forest", "gradient_boosting"}:
        raise HTTPException(status_code=400, detail="Unknown model")
    if body.forecast_horizon not in {"1h", "6h", "24h", "7d"}:
        raise HTTPException(status_code=400, detail="Unknown horizon")
    if body.theme not in {"light", "dark"}:
        raise HTTPException(status_code=400, detail="Unknown theme")
    if body.report_period not in {"daily", "weekly", "monthly"}:
        raise HTTPException(status_code=400, detail="Unknown report period")
    if body.csv_delimiter not in {",", ";", "\t"}:
        raise HTTPException(status_code=400, detail="Delimiter must be comma, semicolon or tab")
    row = db.query(ApplicationSetting).first()
    for field in (
        "plant_name", "plant_location", "plant_code", "timezone", "date_format", "refresh_seconds",
        "stale_seconds", "retention_days", "nominal_voltage_ln", "nominal_voltage_ll", "ml_model",
        "forecast_horizon", "animation_enabled", "theme", "report_period", "csv_delimiter", "expected_sample_seconds",
    ):
        setattr(row, field, getattr(body, field))
    row.shifts_json = json.dumps([item.model_dump() for item in body.shifts])
    row.shifts_configured = bool(body.shifts_configured and body.shifts)
    db.commit()
    return settings_out(row)
