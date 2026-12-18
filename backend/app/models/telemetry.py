from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Telemetry(Base):
    __tablename__ = "telemetry"
    __table_args__ = (
        Index("ix_telemetry_device_time", "device_id", "timestamp"),
        Index("ix_telemetry_device_seq", "device_id", "sequence_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    device_id: Mapped[str] = mapped_column(String(64), nullable=False)
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    v1n: Mapped[float | None] = mapped_column(Float)
    v2n: Mapped[float | None] = mapped_column(Float)
    v3n: Mapped[float | None] = mapped_column(Float)
    v12: Mapped[float | None] = mapped_column(Float)
    v23: Mapped[float | None] = mapped_column(Float)
    v31: Mapped[float | None] = mapped_column(Float)
    i1: Mapped[float | None] = mapped_column(Float)
    i2: Mapped[float | None] = mapped_column(Float)
    i3: Mapped[float | None] = mapped_column(Float)
    neutral_current: Mapped[float | None] = mapped_column(Float)
    total_kw: Mapped[float | None] = mapped_column(Float)
    total_kva: Mapped[float | None] = mapped_column(Float)
    total_kvar: Mapped[float | None] = mapped_column(Float)
    average_pf: Mapped[float | None] = mapped_column(Float)
    pf1: Mapped[float | None] = mapped_column(Float)
    pf2: Mapped[float | None] = mapped_column(Float)
    pf3: Mapped[float | None] = mapped_column(Float)
    frequency: Mapped[float | None] = mapped_column(Float)
    total_kwh: Mapped[float | None] = mapped_column(Float)
    total_kvah: Mapped[float | None] = mapped_column(Float)
    total_kvarh: Mapped[float | None] = mapped_column(Float)
    average_voltage_thd: Mapped[float | None] = mapped_column(Float)
    thd_v1n: Mapped[float | None] = mapped_column(Float)
    thd_v2n: Mapped[float | None] = mapped_column(Float)
    thd_v3n: Mapped[float | None] = mapped_column(Float)
    rssi: Mapped[float | None] = mapped_column(Float)
    snr: Mapped[float | None] = mapped_column(Float)
    communication_status: Mapped[str] = mapped_column(String(32), default="unknown")
    data_quality_status: Mapped[str] = mapped_column(String(32), default="live")
    origin: Mapped[str] = mapped_column(String(16), default="meter")
    meter_online: Mapped[str | None] = mapped_column(String(16))
    rs485_ok: Mapped[str | None] = mapped_column(String(16))
    transmitter_ok: Mapped[str | None] = mapped_column(String(16))
    lora_ok: Mapped[str | None] = mapped_column(String(16))
    receiver_ok: Mapped[str | None] = mapped_column(String(16))
    field_sources: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
