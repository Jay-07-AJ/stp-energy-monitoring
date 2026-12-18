from urllib.parse import quote_plus

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import current_user, get_db, require_admin
from app.api.health import _db_public
from app.config import get_settings
from app.database import make_engine
from app.models.settings import CloudConfiguration
from app.services.bootstrap import init_db
from app.utils.security import encrypt_secret
from app.utils.timeutil import as_utc, utcnow

router = APIRouter(prefix="/api/hosting", tags=["hosting"])


def public_config(row: CloudConfiguration) -> dict:
    active = _db_public()
    return {
        "public_url": row.public_url,
        "ftp_host": row.ftp_host,
        "ftp_username": row.ftp_username,
        "ftp_password_stored": False,
        "db_host": row.db_host,
        "db_port": row.db_port,
        "db_name": row.db_name,
        "db_user": row.db_user,
        "sslmode": row.sslmode,
        "password_configured": bool(row.db_password_enc),
        "last_test_ok": row.last_test_ok,
        "last_test_message": row.last_test_message,
        "last_test_at": as_utc(row.last_test_at).isoformat() if row.last_test_at else None,
        "active_database": active,
        "hosted_database_connected": str(active.get("driver", "")).startswith("postgresql"),
        "note": "ThingSpeak is not used. Telemetry is stored in this application's database. The hosted target is the Site4Now PostgreSQL server. Passwords are write-only and are never returned.",
    }


class DatabaseIn(BaseModel):
    db_host: str = Field(min_length=1, max_length=160)
    db_port: int = Field(ge=1, le=65535)
    db_name: str = Field(min_length=1, max_length=80)
    db_user: str = Field(min_length=1, max_length=80)
    db_password: str = Field(min_length=1, max_length=200)
    sslmode: str = "require"


def _url(body: DatabaseIn) -> str:
    return (
        f"postgresql+psycopg2://{quote_plus(body.db_user)}:{quote_plus(body.db_password)}"
        f"@{body.db_host}:{body.db_port}/{quote_plus(body.db_name)}?sslmode={body.sslmode}"
    )


def _test(url: str) -> None:
    engine = make_engine(url)
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    finally:
        engine.dispose()


@router.get("")
def get_hosting(db: Session = Depends(get_db), _user=Depends(current_user)):
    row = db.query(CloudConfiguration).first()
    return public_config(row)


@router.post("/test")
def test_database(body: DatabaseIn, db: Session = Depends(get_db), _user=Depends(require_admin)):
    if body.sslmode not in {"disable", "allow", "prefer", "require"}:
        raise HTTPException(status_code=400, detail="Unsupported SSL mode")
    row = db.query(CloudConfiguration).first()
    try:
        _test(_url(body))
    except Exception as exc:
        row.last_test_ok = False
        row.last_test_message = f"{exc.__class__.__name__}: the server rejected the connection. The password is not stored in this message."
        row.last_test_at = utcnow()
        db.commit()
        raise HTTPException(status_code=400, detail=row.last_test_message) from exc
    row.last_test_ok = True
    row.last_test_message = "Connection test succeeded. The password was not saved."
    row.last_test_at = utcnow()
    db.commit()
    return {"ok": True, "message": row.last_test_message}


@router.post("/database")
def save_database(body: DatabaseIn, _user=Depends(require_admin)):
    if body.sslmode not in {"disable", "allow", "prefer", "require"}:
        raise HTTPException(status_code=400, detail="Unsupported SSL mode")
    url = _url(body)
    try:
        _test(url)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"{exc.__class__.__name__}: connection was rejected. The password was not saved.") from exc
    from app import database
    database.configure_engine(url)
    init_db()
    db = database.SessionLocal()
    try:
        row = db.query(CloudConfiguration).first()
        row.db_host = body.db_host
        row.db_port = body.db_port
        row.db_name = body.db_name
        row.db_user = body.db_user
        row.sslmode = body.sslmode
        row.db_password_enc = encrypt_secret(body.db_password)
        row.last_test_ok = True
        row.last_test_message = "Connected to hosted PostgreSQL. Password stored encrypted on the server."
        row.last_test_at = utcnow()
        row.updated_at = utcnow()
        db.commit()
        payload = public_config(row)
    finally:
        db.close()
    return payload
