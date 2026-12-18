from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ApplicationSetting(Base):
    __tablename__ = "application_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    plant_name: Mapped[str] = mapped_column(String(160), nullable=False)
    plant_location: Mapped[str] = mapped_column(String(240), nullable=False)
    plant_code: Mapped[str] = mapped_column(String(64), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="Asia/Kolkata")
    date_format: Mapped[str] = mapped_column(String(40), default="DD MMM YYYY HH:mm")
    refresh_seconds: Mapped[int] = mapped_column(Integer, default=10)
    stale_seconds: Mapped[int] = mapped_column(Integer, default=60)
    retention_days: Mapped[int] = mapped_column(Integer, default=365)
    nominal_voltage_ln: Mapped[float] = mapped_column(Float, default=230)
    nominal_voltage_ll: Mapped[float] = mapped_column(Float, default=400)
    ml_model: Mapped[str] = mapped_column(String(32), default="linear")
    forecast_horizon: Mapped[str] = mapped_column(String(16), default="24h")
    animation_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    theme: Mapped[str] = mapped_column(String(16), default="light")
    shifts_json: Mapped[str] = mapped_column(Text, default="[]")
    shifts_configured: Mapped[bool] = mapped_column(Boolean, default=False)
    report_period: Mapped[str] = mapped_column(String(16), default="daily")
    csv_delimiter: Mapped[str] = mapped_column(String(4), default=",")
    expected_sample_seconds: Mapped[int] = mapped_column(Integer, default=10)


class CloudConfiguration(Base):
    __tablename__ = "cloud_configurations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    public_url: Mapped[str] = mapped_column(String(240), nullable=False)
    ftp_host: Mapped[str] = mapped_column(String(160), nullable=False)
    ftp_username: Mapped[str] = mapped_column(String(80), nullable=False)
    db_host: Mapped[str] = mapped_column(String(160), nullable=False)
    db_port: Mapped[int] = mapped_column(Integer, nullable=False)
    db_name: Mapped[str] = mapped_column(String(80), nullable=False)
    db_user: Mapped[str] = mapped_column(String(80), nullable=False)
    db_password_enc: Mapped[str | None] = mapped_column(Text)
    sslmode: Mapped[str] = mapped_column(String(16), default="require")
    last_test_ok: Mapped[bool | None] = mapped_column(Boolean)
    last_test_message: Mapped[str | None] = mapped_column(Text)
    last_test_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
