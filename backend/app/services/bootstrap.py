from __future__ import annotations

import logging
from datetime import timedelta

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.models.alerts import AnomalyThreshold
from app.models.settings import ApplicationSetting, CloudConfiguration
from app.models.telemetry import Telemetry
from app.models.users import User
from app.parameters import parameters
from app.utils.security import hash_password
from app.utils.timeutil import utcnow

log = logging.getLogger("stp.bootstrap")


def init_db() -> None:
    import app.models  # noqa: F401
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        settings = get_settings()
        if db.query(User).count() == 0 and settings.admin_password:
            db.add(User(
                username=settings.admin_username,
                password_hash=hash_password(settings.admin_password),
                role="admin",
                created_at=utcnow(),
            ))
            log.info("Created initial administrator %s", settings.admin_username)
        elif db.query(User).count() == 0:
            log.warning("No users exist and ADMIN_PASSWORD is empty. Login is unavailable until a password is configured.")
        if db.query(AnomalyThreshold).count() == 0:
            for item in parameters():
                limits = item["thresholds"]
                enabled = any(limits[key] is not None for key in limits)
                db.add(AnomalyThreshold(
                    parameter_key=item["key"],
                    enabled=enabled,
                    warning_min=limits["warningMin"],
                    warning_max=limits["warningMax"],
                    critical_min=limits["criticalMin"],
                    critical_max=limits["criticalMax"],
                ))
        if db.query(ApplicationSetting).count() == 0:
            db.add(ApplicationSetting(
                plant_name=settings.plant_name,
                plant_location=settings.plant_location,
                plant_code=settings.plant_code,
                timezone=settings.timezone,
            ))
        if db.query(CloudConfiguration).count() == 0:
            db.add(CloudConfiguration(
                public_url=settings.public_url,
                ftp_host=settings.ftp_host,
                ftp_username=settings.ftp_username,
                db_host=settings.db_host,
                db_port=settings.db_port,
                db_name=settings.db_name,
                db_user=settings.db_user,
                sslmode=settings.db_sslmode,
                updated_at=utcnow(),
            ))
        plant = db.query(ApplicationSetting).first()
        if plant is not None:
            cutoff = utcnow() - timedelta(days=plant.retention_days or 365)
            db.query(Telemetry).filter(Telemetry.timestamp < cutoff).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()
