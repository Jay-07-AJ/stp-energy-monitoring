from __future__ import annotations

import asyncio
import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.anomalies import router as anomalies_router
from app.api.analysis import router as analysis_router
from app.api.auth import router as auth_router
from app.api.dashboard import router as dashboard_router
from app.api.energy import router as energy_router
from app.api.hosting import router as hosting_router
from app.api.predictions import router as predictions_router
from app.api.reports import export_router, router as reports_router
from app.api.settings import router as settings_router
from app.api.telemetry import router as telemetry_router
from app.api.health import router as health_router
from app.config import get_settings
from app.database import SessionLocal, active_url
from app.parameters import catalogue
from app.realtime import hub
from app.services.bootstrap import init_db

log = logging.getLogger("stp")


async def demo_loop():
    from app.models.settings import ApplicationSetting
    from app.services.demo_data import generate_live
    from app.services.telemetry_service import serialize
    await asyncio.sleep(1)
    while True:
        if not str(active_url()).startswith("sqlite"):
            await asyncio.sleep(5)
            continue
        db = SessionLocal()
        try:
            row = generate_live(db)
            plant = db.query(ApplicationSetting).first()
            if row is not None:
                payload = serialize(row, plant.stale_seconds if plant else 60)
                await hub.broadcast({"type": "telemetry", "reading": payload})
        except Exception:
            log.exception("Simulated telemetry tick failed")
        finally:
            db.close()
        await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    init_db()
    try:
        from app.mdns_announce import announce
        threading.Thread(target=announce, name="stp-mdns", daemon=True).start()
    except Exception:
        log.exception("The receiver name stp-energy.local was not advertised")
    task = None
    if settings.demo_mode and str(active_url()).startswith("sqlite"):
        from app.services.demo_data import seed_history
        db = SessionLocal()
        try:
            created = seed_history(db)
            log.info("Demo history rows inserted: %s", created)
        finally:
            db.close()
        task = asyncio.create_task(demo_loop())
        log.warning("DEMO_MODE is on and the database is local SQLite. Readings are simulated and labelled. They are not meter data.")
    yield
    if task:
        task.cancel()


app = FastAPI(title="STP Energy Monitoring API", version=get_settings().version, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
for item in (
    health_router, auth_router, telemetry_router, dashboard_router, analysis_router, energy_router,
    predictions_router, anomalies_router, reports_router, export_router, settings_router, hosting_router,
):
    app.include_router(item)


@app.get("/api/parameters")
def parameters():
    return catalogue()


@app.websocket("/ws/telemetry")
async def telemetry_socket(websocket: WebSocket):
    await hub.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        hub.disconnect(websocket)


@app.exception_handler(Exception)
async def unhandled(request, exc):
    log.exception("Unhandled error on %s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
