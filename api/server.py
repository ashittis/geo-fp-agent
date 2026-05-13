"""
GEO False Positive Agent — FastAPI Server

Exposes REST and WebSocket endpoints for the frontend dashboard.
Starts the AddressChangeMonitor in a background thread on startup.
"""

import asyncio
import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from api.websocket.manager import ws_manager
from api.routes import stats, alerts, reviews, simulate, monitor as monitor_route

app = FastAPI(title="GEO False Positive Agent API", version="2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(stats.router, prefix="/api")
app.include_router(alerts.router, prefix="/api")
app.include_router(reviews.router, prefix="/api")
app.include_router(simulate.router, prefix="/api")
app.include_router(monitor_route.router, prefix="/api")


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            # Keep connection alive — client sends pings
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)


def _start_monitor_thread(loop: asyncio.AbstractEventLoop):
    """Run AddressChangeMonitor in a background thread."""
    try:
        from agents.geo_agent import GeoAgent
        from ows.engine import OWSEngine
        from services.monitor import AddressChangeMonitor

        ws_manager.set_loop(loop)

        geo_agent = GeoAgent(use_db=True)
        ows_engine = OWSEngine()
        ows_engine.init_from_db()

        mon = AddressChangeMonitor(
            ows_engine=ows_engine,
            geo_agent=geo_agent,
            poll_interval=5.0,
            ws_manager=ws_manager,
        )
        monitor_route.set_monitor_running(True)
        ws_manager.broadcast_sync({"type": "monitor_status", "running": True, "poll_interval": 5.0})
        mon.start()
    except Exception as e:
        print(f"[API] Monitor thread error: {e}")
        import traceback
        traceback.print_exc()
        monitor_route.set_monitor_running(False)


@app.on_event("startup")
async def startup():
    loop = asyncio.get_running_loop()
    t = threading.Thread(target=_start_monitor_thread, args=(loop,), daemon=True)
    t.start()
