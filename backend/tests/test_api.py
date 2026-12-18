import os
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite:///./data/pytest_stp.db"
os.environ["DEMO_MODE"] = "false"
os.environ["JWT_SECRET"] = "test-secret-key-please-change"
os.environ["ADMIN_USERNAME"] = "admin"
os.environ["ADMIN_PASSWORD"] = "TestAdmin#2026"
os.environ["INGEST_API_KEY"] = "ingest-test-key"
os.environ["LOG_LEVEL"] = "WARNING"

db_path = Path(__file__).resolve().parents[1] / "data" / "pytest_stp.db"
if db_path.exists():
    db_path.unlink()

from fastapi.testclient import TestClient
from app.main import app
from app.services.telemetry_service import prepare_packet

client = TestClient(app)
client.__enter__()


def auth():
    response = client.post("/api/auth/login", json={"username": "admin", "password": "TestAdmin#2026"})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["database"] == "up"


def test_missing_is_not_zero():
    packet = prepare_packet({"device_id": "meter-1", "sequence_number": 1, "v1n": 230.2, "total_kw": 0}, "meter")
    assert packet["values"]["v1n"] == 230.2
    assert packet["values"]["total_kw"] == 0.0
    assert packet["values"]["v2n"] is None
    assert packet["quality"] == "partial"


def test_calculated_thd_requires_three_phases():
    partial = prepare_packet({"device_id": "meter-1", "sequence_number": 2, "thd_v1n": 3, "thd_v2n": 6}, "meter")
    assert partial["values"]["average_voltage_thd"] is None
    full = prepare_packet({"device_id": "meter-1", "sequence_number": 3, "thd_v1n": 3, "thd_v2n": 6, "thd_v3n": 9}, "meter")
    assert full["values"]["average_voltage_thd"] == 6
    assert full["sources"]["average_voltage_thd"] == "calculated"


def test_ingest_duplicate_and_history():
    headers = auth()
    body = {"device_id": "meter-1", "sequence_number": 10, "v1n": 231.5, "v2n": 229.4, "v3n": 230.1, "total_kw": 12.5, "frequency": 50.01}
    first = client.post("/api/telemetry/ingest", json=body, headers={"X-Ingest-Key": "ingest-test-key"})
    assert first.status_code == 200, first.text
    assert first.json()["accepted"] is True
    second = client.post("/api/telemetry/ingest", json=body, headers={"X-Ingest-Key": "ingest-test-key"})
    assert second.json()["duplicate"] is True
    latest = client.get("/api/telemetry/latest", headers=headers)
    reading = latest.json()["reading"]
    assert reading["values"]["v1n"] == 231.5
    assert reading["values"]["i1"] is None
    assert reading["data_quality_status"] in {"partial", "live", "stale"}
    overview = client.get("/api/dashboard/overview", headers=headers)
    assert overview.status_code == 200
    assert overview.json()["mode"] in {"live", "partial", "stale"}
