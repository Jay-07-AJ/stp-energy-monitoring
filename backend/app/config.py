"""Environment configuration. Secrets come only from the environment."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]
SHARED = ROOT / "shared" / "parameters.json"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(ROOT / ".env"), str(ROOT / "backend" / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "STP Wireless Energy Monitoring"
    version: str = "1.0.0"
    environment: str = "development"
    demo_mode: bool = False
    log_level: str = "INFO"

    database_url: str = "sqlite:///./data/stp_energy.db"
    jwt_secret: str = "change-this-secret"
    jwt_expire_minutes: int = 720
    ingest_api_key: str = ""
    admin_username: str = "admin"
    admin_password: str = ""
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "https://stpenergymonitoring.hitachi.stvincentngp.edu.in"
    )

    public_url: str = "https://stpenergymonitoring.hitachi.stvincentngp.edu.in"
    ftp_host: str = "win5212.site4now.net"
    ftp_username: str = "stpenergy"
    db_host: str = "pg8001.site4now.net"
    db_port: int = 6432
    db_name: str = "a2df89_stpen"
    db_user: str = "a2df89_stpen"
    db_sslmode: str = "require"

    plant_name: str = "Sewage Treatment Plant"
    plant_location: str = "St. Vincent Pallotti College of Engineering & Technology, Nagpur"
    plant_code: str = "STP-MFM384-01"
    timezone: str = "Asia/Kolkata"

    @property
    def cors_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def using_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")


@lru_cache
def get_settings() -> Settings:
    return Settings()
