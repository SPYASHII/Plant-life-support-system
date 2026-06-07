
from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

from fastapi import WebSocket
from sqlalchemy import select

from actuator_limits import LAMP_MAX_LUX, LAMP_MIN_LUX
from alerts import raise_alert
from db import async_session
from models import Device, PlantProfile, SensorHistory

logger = logging.getLogger("devices")

MOISTURE_RANGE = (0.0, 100.0)
LIGHT_RANGE = (0.0, 100_000.0)
UV_RANGE = (0.0, 20.0)

DEFAULT_TARGET_MOISTURE = 30.0
DEFAULT_TARGET_LIGHT = 300.0
DEFAULT_TARGET_UV = 3.0

LAMP_STEP_THRESHOLD = 10.0

UV_LAMP_MAX_OUTPUT = 14.0
UV_LAMP_MAX_PERCENT = 100.0
UV_LAMP_STEP_THRESHOLD_PERCENT = 1.0

STALE_AFTER_SECONDS = 12.0

def _uv_lamp_output_uv(percent: float) -> float:
    return (percent / UV_LAMP_MAX_PERCENT) * UV_LAMP_MAX_OUTPUT

def _uv_lamp_percent_for_output(uv: float) -> float:
    if UV_LAMP_MAX_OUTPUT <= 0:
        return 0.0
    return min(UV_LAMP_MAX_PERCENT, max(0.0, (uv / UV_LAMP_MAX_OUTPUT) * UV_LAMP_MAX_PERCENT))

@dataclass
class ProfileTargets:
    moisture: float = DEFAULT_TARGET_MOISTURE
    light: float = DEFAULT_TARGET_LIGHT
    uv: float = DEFAULT_TARGET_UV

@dataclass
class DeviceConnection:
    device_id: int
    name: str
    websocket: WebSocket
    ip_address: str
    targets: ProfileTargets = field(default_factory=ProfileTargets)
    latest: dict[str, Any] | None = None
    pump_on: bool = False
    lamp_brightness: float = 0.0
    uv_lamp_percent: float = 0.0
    last_telemetry: float = field(default_factory=time.monotonic)
    stale: bool = False

    @property
    def lamp_on(self) -> bool:
        return self.lamp_brightness > 0

    @property
    def uv_lamp_on(self) -> bool:
        return self.uv_lamp_percent > 0

class DeviceManager:
    def __init__(self) -> None:
        self._connections: dict[int, DeviceConnection] = {}
        self._lock = asyncio.Lock()
        self.broadcast: Callable[[dict], Awaitable[None]] | None = None

    async def register(self, websocket: WebSocket, name: str, ip: str) -> DeviceConnection:
        async with async_session() as session:
            device = await session.scalar(select(Device).where(Device.name == name))
            if device is None:
                device = Device(name=name, ip_address=ip, status="online")
                session.add(device)
            else:
                device.ip_address = ip
                device.status = "online"
            device.last_seen = datetime.now(timezone.utc)
            await session.commit()
            await session.refresh(device)
            targets = await self._load_targets(session, device.assigned_profile_id)
            device_id = device.id
            device_name = device.name

        conn = DeviceConnection(
            device_id=device_id, name=device_name, websocket=websocket, ip_address=ip,
            targets=targets,
        )
        async with self._lock:
            old = self._connections.get(device_id)
            if old is not None and old.websocket is not websocket:
                try:
                    await old.websocket.close(code=4001, reason="Replaced by new connection")
                except Exception:
                    pass
            self._connections[device_id] = conn

        logger.info("Device '%s' (id=%s) registered from %s", device_name, device_id, ip)
        await self._notify_clients_devices()
        return conn

    async def mark_all_offline_on_startup(self) -> None:
        async with async_session() as session:
            devices = await session.scalars(select(Device))
            rows = list(devices)
            for device in rows:
                device.status = "offline"
            await session.commit()
            names = [(d.id, d.name, d.status) for d in rows]
        logger.info("Marked %d device(s) offline on startup", len(names))

    async def force_disconnect(self, device_id: int) -> bool:
        conn = self._connections.get(device_id)
        if conn is None:
            await self._mark_status(device_id, "offline")
            await self._notify_clients_devices()
            return True
        try:
            await conn.websocket.close(code=4000, reason="Disconnected by admin")
        except Exception:
            pass
        await self.unregister(device_id, conn.websocket)
        return True

    async def unregister(self, device_id: int, websocket: WebSocket | None = None) -> None:
        async with self._lock:
            conn = self._connections.get(device_id)
            if conn is None:
                return
            if websocket is not None and conn.websocket is not websocket:
                return
            conn = self._connections.pop(device_id, None)
        await self._mark_status(device_id, "offline")
        logger.info("Device '%s' (id=%s) disconnected", conn.name, device_id)
        await self._raise_and_broadcast(
            f"Device '{conn.name}' went offline",
            level="warning",
            device_id=device_id,
            message_key="device_offline",
            message_params={"name": conn.name},
        )
        await self._notify_clients_devices()

    async def handle_telemetry(self, device_id: int, data: dict[str, Any]) -> None:
        conn = self._connections.get(device_id)
        if conn is None:
            return

        conn.last_telemetry = time.monotonic()
        if conn.stale:
            conn.stale = False
            await self._mark_status(device_id, "online")

        moisture = _coerce(data.get("moisture"))
        light = _coerce(data.get("light"))
        uv = _coerce(data.get("uv"))

        failure = (
            moisture is None
            or light is None
            or uv is None
            or not _in_range(moisture, MOISTURE_RANGE)
            or not _in_range(light, LIGHT_RANGE)
            or not _in_range(uv, UV_RANGE)
        )

        if failure:
            await self._handle_failure(conn, moisture, light, uv)
        else:
            await self._log_history(device_id, moisture, light, uv)
            await self._apply_control(conn, moisture, light, uv)

        conn.latest = {
            "moisture": moisture,
            "light": light,
            "uv": uv,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        await self._notify_clients_telemetry(conn, failure)

    async def _apply_control(
        self, conn: DeviceConnection, moisture: float, light: float, uv: float
    ) -> None:

        pump_target = moisture < conn.targets.moisture
        if pump_target != conn.pump_on:
            conn.pump_on = pump_target
            await self._send(conn, {"action": "pump", "state": pump_target})
            if pump_target:
                await self._broadcast_event(
                    f"'{conn.name}': pump ON (moisture {moisture:.0f}% < {conn.targets.moisture:.0f}%)"
                )

        gap = conn.targets.light - light
        desired = min(LAMP_MAX_LUX, max(LAMP_MIN_LUX, conn.lamp_brightness + gap))
        if abs(desired - conn.lamp_brightness) > LAMP_STEP_THRESHOLD:
            was_off = conn.lamp_brightness <= 0
            conn.lamp_brightness = desired
            await self._send(conn, {"action": "lamp", "brightness": round(desired, 1)})
            if was_off and desired > 0:
                await self._broadcast_event(
                    f"'{conn.name}': lamp ON at {desired:.0f} lux "
                    f"(reading {light:.0f} < target {conn.targets.light:.0f})"
                )

        lamp_uv = _uv_lamp_output_uv(conn.uv_lamp_percent)
        ambient_uv = uv - lamp_uv
        desired_uv = min(max(conn.targets.uv - ambient_uv, 0.0), UV_LAMP_MAX_OUTPUT)
        desired_percent = _uv_lamp_percent_for_output(desired_uv)
        if abs(desired_percent - conn.uv_lamp_percent) > UV_LAMP_STEP_THRESHOLD_PERCENT:
            was_off = conn.uv_lamp_percent <= 0
            conn.uv_lamp_percent = desired_percent
            await self._send(
                conn, {"action": "uv_lamp", "percent": round(desired_percent, 1)}
            )
            if was_off and desired_percent > 0:
                await self._broadcast_event(
                    f"'{conn.name}': UV lamp ON at {desired_percent:.0f}% "
                    f"({_uv_lamp_output_uv(desired_percent):.1f} UV, "
                    f"ambient {ambient_uv:.1f} < {conn.targets.uv:.1f})"
                )

    async def _handle_failure(
        self, conn: DeviceConnection, moisture, light, uv
    ) -> None:
        if conn.pump_on:
            conn.pump_on = False
            await self._send(conn, {"action": "pump", "state": False})
        if conn.lamp_brightness > 0:
            conn.lamp_brightness = 0.0
            await self._send(conn, {"action": "lamp", "brightness": 0.0})
        if conn.uv_lamp_percent > 0:
            conn.uv_lamp_percent = 0.0
            await self._send(conn, {"action": "uv_lamp", "percent": 0.0})
        await self._raise_and_broadcast(
            f"Sensor failure on '{conn.name}' (moisture={moisture}, light={light}, uv={uv}) "
            f"— pump forced OFF (safety shutdown)",
            level="critical",
            device_id=conn.device_id,
            message_key="sensor_failure",
            message_params={
                "name": conn.name,
                "moisture": moisture,
                "light": light,
                "uv": uv,
            },
        )

    async def send_command(self, device_id: int, command: dict[str, Any]) -> bool:
        conn = self._connections.get(device_id)
        if conn is None:
            return False

        action = command.get("action")
        if action == "water":
            command = {"action": "pump", "state": True}
            conn.pump_on = True
        elif action == "toggle_light":
            conn.lamp_brightness = 0.0 if conn.lamp_brightness > 0 else 600.0
            command = {"action": "lamp", "brightness": conn.lamp_brightness}
        elif action == "pump":
            conn.pump_on = bool(command.get("state"))
        elif action == "lamp":
            brightness = command.get("brightness")
            if brightness is None:
                brightness = 600.0 if command.get("state") else 0.0
            conn.lamp_brightness = min(max(float(brightness), 0.0), LAMP_MAX_LUX)
            command = {"action": "lamp", "brightness": conn.lamp_brightness}
        elif action == "uv_lamp":
            percent = command.get("percent")
            if percent is None:

                legacy_uv = command.get("intensity")
                if legacy_uv is None:
                    legacy_uv = 3.0 if command.get("state") else 0.0
                percent = _uv_lamp_percent_for_output(float(legacy_uv))
            conn.uv_lamp_percent = min(
                max(float(percent), 0.0), UV_LAMP_MAX_PERCENT
            )
            command = {"action": "uv_lamp", "percent": conn.uv_lamp_percent}
        return await self._send(conn, command)

    async def refresh_profile(self, device_id: int) -> None:
        conn = self._connections.get(device_id)
        if conn is None:
            return
        async with async_session() as session:
            device = await session.get(Device, device_id)
            if device is None:
                return
            conn.targets = await self._load_targets(session, device.assigned_profile_id)

    async def monitor_loop(self) -> None:
        while True:
            await asyncio.sleep(STALE_AFTER_SECONDS / 2)
            now = time.monotonic()
            stale_ids: list[int] = []
            for device_id, conn in list(self._connections.items()):
                age = now - conn.last_telemetry
                if not conn.stale and age > STALE_AFTER_SECONDS:
                    stale_ids.append(device_id)
            for device_id in stale_ids:
                conn = self._connections.get(device_id)
                if conn is None:
                    continue
                conn.stale = True
                logger.info(
                    "Device '%s' (id=%s) stale — no telemetry for %.0fs",
                    conn.name,
                    device_id,
                    now - conn.last_telemetry,
                )
                await self._raise_and_broadcast(
                    f"Device '{conn.name}' stopped reporting telemetry",
                    level="warning",
                    device_id=device_id,
                    message_key="telemetry_timeout",
                    message_params={"name": conn.name},
                )
                try:
                    await conn.websocket.close(code=4001, reason="Telemetry timeout")
                except Exception:
                    await self.unregister(device_id, conn.websocket)

    def snapshot(self) -> list[dict[str, Any]]:
        result = []
        for conn in self._connections.values():
            result.append(
                {
                    "device_id": conn.device_id,
                    "name": conn.name,
                    "ip_address": conn.ip_address,
                    "pump_on": conn.pump_on,
                    "lamp_on": conn.lamp_on,
                    "lamp_brightness": round(conn.lamp_brightness, 1),
                    "uv_lamp_on": conn.uv_lamp_on,
                    "uv_lamp_percent": round(conn.uv_lamp_percent, 1),
                    "stale": conn.stale,
                    "latest": conn.latest,
                }
            )
        return result

    def is_online(self, device_id: int) -> bool:
        conn = self._connections.get(device_id)
        return conn is not None and not conn.stale

    def effective_status(self, device_id: int, db_status: str) -> str:
        if self.is_online(device_id):
            return "online"
        return "offline"

    def is_connected(self, device_id: int) -> bool:
        return device_id in self._connections

    async def _load_targets(self, session, profile_id: int | None) -> ProfileTargets:
        if profile_id is None:
            return ProfileTargets()
        profile = await session.get(PlantProfile, profile_id)
        if profile is None:
            return ProfileTargets()
        return ProfileTargets(
            moisture=profile.target_moisture,
            light=profile.target_light,
            uv=profile.target_uv,
        )

    async def _log_history(self, device_id, moisture, light, uv) -> None:
        async with async_session() as session:
            session.add(
                SensorHistory(
                    device_id=device_id, moisture=moisture, light=light, uv=uv
                )
            )
            device = await session.get(Device, device_id)
            if device is not None:
                device.last_seen = datetime.now(timezone.utc)
            await session.commit()

    async def _mark_status(self, device_id: int, status: str) -> None:
        async with async_session() as session:
            device = await session.get(Device, device_id)
            if device is not None:
                device.status = status
                device.last_seen = datetime.now(timezone.utc)
                await session.commit()

    async def _send(self, conn: DeviceConnection, command: dict[str, Any]) -> bool:
        try:
            await conn.websocket.send_text(json.dumps(command))
            return True
        except Exception as exc:
            logger.error("Failed to send command to '%s': %s", conn.name, exc)
            return False

    async def _notify_clients_telemetry(self, conn: DeviceConnection, failure: bool) -> None:
        if self.broadcast is None:
            return
        await self.broadcast(
            {
                "type": "telemetry",
                "device_id": conn.device_id,
                "name": conn.name,
                "pump_on": conn.pump_on,
                "lamp_on": conn.lamp_on,
                "lamp_brightness": round(conn.lamp_brightness, 1),
                "uv_lamp_on": conn.uv_lamp_on,
                "uv_lamp_percent": round(conn.uv_lamp_percent, 1),
                "failure": failure,
                **(conn.latest or {}),
            }
        )

    async def _notify_clients_devices(self) -> None:
        if self.broadcast is None:
            return
        await self.broadcast({"type": "devices", "devices": self.snapshot()})

    async def _broadcast_event(self, message: str) -> None:
        if self.broadcast is None:
            return
        await self.broadcast({"type": "event", "message": message})

    async def _raise_and_broadcast(
        self,
        message: str,
        *,
        level: str,
        device_id: int | None,
        message_key: str | None = None,
        message_params: dict | None = None,
    ) -> None:
        payload = await raise_alert(
            message,
            level=level,
            device_id=device_id,
            message_key=message_key,
            message_params=message_params,
        )
        if payload is None:
            return
        if self.broadcast is not None:
            await self.broadcast({"type": "alert", **payload})

def _coerce(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None

def _in_range(value: float, bounds: tuple[float, float]) -> bool:
    return bounds[0] <= value <= bounds[1]

manager = DeviceManager()
