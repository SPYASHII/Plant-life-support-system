
from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
import sys
import threading
import webbrowser
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageDraw
import pystray

from api import router as api_router
from db import DB_PATH, async_session, get_setting, init_db
from device_manager import manager
from security import configure_jwt_secret, decode_access_token
from telegram_bot import poll_loop as telegram_poll_loop

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

HOST = "0.0.0.0"

def _configured_port() -> int:
    try:
        conn = sqlite3.connect(str(DB_PATH))
        cur = conn.execute("SELECT value FROM settings WHERE key='server_port'")
        row = cur.fetchone()
        conn.close()
        if row:
            return int(row[0])
    except (sqlite3.Error, ValueError):
        pass
    return 8000

def _configured_ui_language() -> str:
    try:
        conn = sqlite3.connect(str(DB_PATH))
        cur = conn.execute("SELECT value FROM settings WHERE key='ui_language'")
        row = cur.fetchone()
        conn.close()
        if row and row[0] in ("en", "uk"):
            return row[0]
    except sqlite3.Error:
        pass
    return "en"

TRAY_LABELS = {
    "en": {"open": "Open Dashboard", "exit": "Exit"},
    "uk": {"open": "Відкрити панель", "exit": "Вихід"},
}

PORT = _configured_port()
DASHBOARD_URL = f"http://127.0.0.1:{PORT}"

client_connections: set[WebSocket] = set()

_uvicorn_server: uvicorn.Server | None = None
_tray_icon: pystray.Icon | None = None

def _resolve_static_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "static"
    return Path(__file__).resolve().parent.parent / "frontend" / "out"

async def broadcast_to_clients(message: dict[str, Any]) -> None:
    dead: set[WebSocket] = set()
    payload = json.dumps(message)
    for ws in set(client_connections):
        try:
            await ws.send_text(payload)
        except Exception:
            dead.add(ws)
    client_connections.difference_update(dead)

@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    async with async_session() as session:
        secret = await get_setting(session, "jwt_secret")
    if secret:
        configure_jwt_secret(secret)
    manager.broadcast = broadcast_to_clients
    await manager.mark_all_offline_on_startup()
    monitor_task = asyncio.create_task(manager.monitor_loop())
    telegram_task = asyncio.create_task(telegram_poll_loop())
    logger.info("Database initialized; device monitor started")
    try:
        yield
    finally:
        monitor_task.cancel()
        telegram_task.cancel()

app = FastAPI(
    title="Smart Agriculture Platform API",
    description="Distributed IoT platform for automated plant monitoring",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)

@app.websocket("/ws/device")
async def ws_device(websocket: WebSocket):
    await websocket.accept()
    ip = websocket.client.host if websocket.client else "unknown"

    try:
        raw = await websocket.receive_text()
        handshake = json.loads(raw)
    except (WebSocketDisconnect, json.JSONDecodeError):
        await websocket.close(code=4400)
        return

    token = handshake.get("token", "")
    name = (handshake.get("name") or "").strip()
    if decode_access_token(token) is None:
        await websocket.send_text(json.dumps({"type": "auth_error", "message": "Invalid token"}))
        await websocket.close(code=4401)
        return
    if not name:
        await websocket.close(code=4400)
        return

    conn = await manager.register(websocket, name, ip)
    await websocket.send_text(
        json.dumps({"type": "registered", "device_id": conn.device_id, "name": conn.name})
    )

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                continue
            await manager.handle_telemetry(conn.device_id, data)
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.error("Device WebSocket error: %s", exc)
    finally:
        await manager.unregister(conn.device_id, websocket)

@app.websocket("/ws/client")
async def ws_client(websocket: WebSocket):
    await websocket.accept()
    client_connections.add(websocket)
    logger.info("Dashboard client connected (%d total)", len(client_connections))

    await websocket.send_text(json.dumps({"type": "devices", "devices": manager.snapshot()}))

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        client_connections.discard(websocket)
        logger.info("Dashboard client disconnected (%d remaining)", len(client_connections))

def _mount_static_frontend() -> None:
    static_dir = _resolve_static_dir()
    if not static_dir.is_dir():
        logger.warning(
            "Static frontend not found at %s — run `npm run build` in frontend/",
            static_dir,
        )
        return
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")
    logger.info("Serving static frontend from %s", static_dir)

_mount_static_frontend()

def _ensure_stdio() -> None:
    import os

    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")

def _setup_frozen_logging() -> None:
    if not getattr(sys, "frozen", False):
        return
    log_path = Path(sys.executable).parent / "plant_monitor.log"
    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )
    logging.getLogger().addHandler(file_handler)
    logger.info("Logging to %s", log_path)

def _resolve_tray_icon_path() -> Path | None:
    if getattr(sys, "frozen", False):
        path = Path(sys._MEIPASS) / "assets" / "server.ico"
    else:
        path = Path(__file__).resolve().parent.parent / "assets" / "icons" / "server.ico"
    return path if path.is_file() else None

def _create_tray_image() -> Image.Image:
    icon_path = _resolve_tray_icon_path()
    if icon_path is not None:
        with Image.open(icon_path) as icon:
            img = icon.convert("RGBA")
            if img.size != (64, 64):
                img = img.resize((64, 64), Image.Resampling.LANCZOS)
            return img

    size = 64
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((4, 4, size - 4, size - 4), radius=12, fill=(17, 25, 22, 255))
    draw.ellipse((18, 14, 46, 42), fill=(34, 197, 94, 255))
    return image

def _open_dashboard(_icon: pystray.Icon | None = None, _item: pystray.MenuItem | None = None) -> None:
    webbrowser.open(DASHBOARD_URL)

def _exit_app(_icon: pystray.Icon, _item: pystray.MenuItem) -> None:
    global _uvicorn_server, _tray_icon
    logger.info("Shutting down Smart Agriculture server")
    if _uvicorn_server is not None:
        _uvicorn_server.should_exit = True
    if _tray_icon is not None:
        _tray_icon.stop()

def _run_uvicorn() -> None:
    global _uvicorn_server
    try:
        _ensure_stdio()
        config = uvicorn.Config(
            app, host=HOST, port=PORT, log_level="info", log_config=None
        )
        _uvicorn_server = uvicorn.Server(config)
        asyncio.run(_uvicorn_server.serve())
    except Exception:
        logger.exception("Uvicorn failed to start")

def run_desktop_app() -> None:
    global _tray_icon

    _ensure_stdio()
    _setup_frozen_logging()

    server_thread = threading.Thread(target=_run_uvicorn, daemon=True, name="uvicorn")
    server_thread.start()

    lang = _configured_ui_language()
    labels = TRAY_LABELS.get(lang, TRAY_LABELS["en"])
    menu = pystray.Menu(
        pystray.MenuItem(labels["open"], _open_dashboard),
        pystray.MenuItem(labels["exit"], _exit_app),
    )
    _tray_icon = pystray.Icon(
        "smart-agriculture",
        _create_tray_image(),
        f"Smart Agriculture Server (:{PORT})",
        menu=menu,
        default_action=_open_dashboard,
    )
    logger.info("Server binding %s:%s — dashboard at %s", HOST, PORT, DASHBOARD_URL)
    _tray_icon.run()

if __name__ == "__main__":
    run_desktop_app()
