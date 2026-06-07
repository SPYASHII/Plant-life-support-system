
from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from device_manager import (
    DEFAULT_TARGET_LIGHT,
    DEFAULT_TARGET_MOISTURE,
    DEFAULT_TARGET_UV,
    manager,
)
from models import Alert, Device, DeviceGroup, PlantProfile, SensorHistory

MOISTURE_DEVIATION = 0.15
LIGHT_DEVIATION = 0.20
UV_DEVIATION = 0.5

def _avg(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 1) if values else None

def _device_health(
    moisture: float | None,
    light: float | None,
    uv: float | None,
    target_m: float,
    target_l: float,
    target_u: float,
) -> float | None:
    if moisture is None or light is None or uv is None:
        return None
    dev_m = min(abs(moisture - target_m) / target_m, 1.0) if target_m else 0.0
    dev_l = min(abs(light - target_l) / target_l, 1.0) if target_l else 0.0
    dev_u = min(abs(uv - target_u) / target_u, 1.0) if target_u else 0.0
    return round(100 * (1 - 0.5 * dev_m - 0.3 * dev_l - 0.2 * dev_u), 1)

def _is_sensor_invalid(latest: dict[str, Any] | None) -> bool:
    if not latest:
        return False
    for key in ("moisture", "light", "uv"):
        val = latest.get(key)
        if val is None:
            return True
    return False

def _metric_deviation(
    value: float | None, target: float, threshold_ratio: float
) -> bool:
    if value is None or target <= 0:
        return False
    return abs(value - target) / target > threshold_ratio

async def _load_device_meta(session: AsyncSession) -> dict[int, dict[str, Any]]:
    devices = list(
        await session.scalars(
            select(Device).options(
                selectinload(Device.assigned_profile),
                selectinload(Device.group),
            )
        )
    )
    meta: dict[int, dict[str, Any]] = {}
    for d in devices:
        profile = d.assigned_profile
        meta[d.id] = {
            "name": d.name,
            "ip_address": d.ip_address,
            "status": manager.effective_status(d.id, d.status),
            "target_moisture": profile.target_moisture if profile else DEFAULT_TARGET_MOISTURE,
            "target_light": profile.target_light if profile else DEFAULT_TARGET_LIGHT,
            "target_uv": profile.target_uv if profile else DEFAULT_TARGET_UV,
            "profile_name": profile.name if profile else None,
            "group_name": d.group.name if d.group else None,
            "group_id": d.group_id,
        }
    return meta

def _enrich_snapshot(
    snapshot: list[dict[str, Any]], meta: dict[int, dict[str, Any]]
) -> list[dict[str, Any]]:
    enriched = []
    for item in snapshot:
        m = meta.get(item["device_id"], {})
        targets = {
            "target_moisture": m.get("target_moisture", DEFAULT_TARGET_MOISTURE),
            "target_light": m.get("target_light", DEFAULT_TARGET_LIGHT),
            "target_uv": m.get("target_uv", DEFAULT_TARGET_UV),
        }
        latest = item.get("latest")
        health = None
        if not item.get("stale") and latest and not _is_sensor_invalid(latest):
            health = _device_health(
                latest.get("moisture"),
                latest.get("light"),
                latest.get("uv"),
                targets["target_moisture"],
                targets["target_light"],
                targets["target_uv"],
            )
        enriched.append(
            {
                **item,
                **targets,
                "profile_name": m.get("profile_name"),
                "group_name": m.get("group_name"),
                "health": health,
                "online": not item.get("stale"),
            }
        )
    return enriched

def _offline_snapshots(
    meta: dict[int, dict[str, Any]], online_ids: set[int]
) -> list[dict[str, Any]]:
    offline = []
    for device_id, m in meta.items():
        if device_id in online_ids:
            continue
        offline.append(
            {
                "device_id": device_id,
                "name": m["name"],
                "ip_address": m["ip_address"],
                "pump_on": False,
                "lamp_on": False,
                "lamp_brightness": 0.0,
                "uv_lamp_on": False,
                "uv_lamp_percent": 0.0,
                "stale": True,
                "latest": None,
                "target_moisture": m["target_moisture"],
                "target_light": m["target_light"],
                "target_uv": m["target_uv"],
                "profile_name": m["profile_name"],
                "group_name": m["group_name"],
                "health": 0.0,
                "online": False,
            }
        )
    return offline

def _build_attention(
    devices: list[dict[str, Any]], meta: dict[int, dict[str, Any]]
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for d in devices:
        device_id = d["device_id"]
        name = d["name"]
        if not d.get("online"):
            items.append(
                {
                    "device_id": device_id,
                    "name": name,
                    "level": "high",
                    "reason": "offline",
                }
            )
            continue
        latest = d.get("latest")
        if _is_sensor_invalid(latest):
            items.append(
                {
                    "device_id": device_id,
                    "name": name,
                    "level": "critical",
                    "reason": "sensor_failure",
                }
            )
            continue
        if not latest:
            continue
        tm = d["target_moisture"]
        tl = d["target_light"]
        tu = d["target_uv"]
        m, l, u = latest.get("moisture"), latest.get("light"), latest.get("uv")
        if _metric_deviation(m, tm, MOISTURE_DEVIATION):
            items.append(
                {
                    "device_id": device_id,
                    "name": name,
                    "level": "medium",
                    "reason": "moisture_deviation",
                    "metric": "moisture",
                    "value": m,
                    "target": tm,
                }
            )
        elif _metric_deviation(l, tl, LIGHT_DEVIATION):
            items.append(
                {
                    "device_id": device_id,
                    "name": name,
                    "level": "medium",
                    "reason": "light_deviation",
                    "metric": "light",
                    "value": l,
                    "target": tl,
                }
            )
        elif abs((u or 0) - tu) > UV_DEVIATION:
            items.append(
                {
                    "device_id": device_id,
                    "name": name,
                    "level": "medium",
                    "reason": "uv_deviation",
                    "metric": "uv",
                    "value": u,
                    "target": tu,
                }
            )
    order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    items.sort(key=lambda x: order.get(x["level"], 9))
    return items

def _actuator_summary(devices: list[dict[str, Any]]) -> dict[str, int]:
    pumps = lamps = uv_lamps = 0
    for d in devices:
        if not d.get("online"):
            continue
        if d.get("pump_on"):
            pumps += 1
        if d.get("lamp_on"):
            lamps += 1
        if d.get("uv_lamp_on"):
            uv_lamps += 1
    return {"pumps_on": pumps, "lamps_on": lamps, "uv_lamps_on": uv_lamps}

def _health_score(devices: list[dict[str, Any]]) -> float:
    online = [d for d in devices if d.get("online")]
    if not online:
        return 100.0
    scores = [d["health"] for d in online if d.get("health") is not None]
    if not scores:
        return 0.0
    return round(sum(scores) / len(scores), 1)

def _status_level(
    health_score: float, attention: list[dict[str, Any]], critical_alerts: int
) -> str:
    if critical_alerts > 0 or any(a["level"] == "critical" for a in attention):
        return "critical"
    if health_score < 70 or any(a["level"] == "high" for a in attention):
        return "attention"
    return "healthy"

def _build_group_summaries(
    devices: list[dict[str, Any]],
    groups: list[DeviceGroup],
    all_devices: list[Device],
    profiles: dict[int, PlantProfile],
) -> list[dict[str, Any]]:
    top_level = [g for g in groups if g.parent_id is None]
    by_parent: dict[int | None, list[DeviceGroup]] = defaultdict(list)
    for g in groups:
        by_parent[g.parent_id].append(g)

    def device_ids_in_group(gid: int) -> set[int]:
        ids = {d.id for d in all_devices if d.group_id == gid}
        for child in by_parent.get(gid, []):
            ids |= device_ids_in_group(child.id)
        return ids

    summaries = []
    device_by_id = {d["device_id"]: d for d in devices}

    for group in top_level:
        ids = device_ids_in_group(group.id)
        group_devices = [device_by_id[i] for i in ids if i in device_by_id]
        online = [d for d in group_devices if d.get("online")]
        moistures, lights, uvs = [], [], []
        worst: dict[str, Any] | None = None
        worst_health = 101.0
        for d in online:
            latest = d.get("latest")
            if not latest:
                continue
            if latest.get("moisture") is not None:
                moistures.append(latest["moisture"])
            if latest.get("light") is not None:
                lights.append(latest["light"])
            if latest.get("uv") is not None:
                uvs.append(latest["uv"])
            h = d.get("health")
            if h is not None and h < worst_health:
                worst_health = h
                worst = {"device_id": d["device_id"], "name": d["name"], "health": h}

        profile_name = None
        if group.assigned_profile_id and group.assigned_profile_id in profiles:
            profile_name = profiles[group.assigned_profile_id].name

        summaries.append(
            {
                "group_id": group.id,
                "name": group.name,
                "total_devices": len(group_devices),
                "online_devices": len(online),
                "avg_moisture": _avg(moistures),
                "avg_light": _avg(lights),
                "avg_uv": _avg(uvs),
                "profile_name": profile_name,
                "worst_device": worst,
            }
        )
    return summaries

async def build_dashboard(session: AsyncSession) -> dict[str, Any]:
    total = len(list(await session.scalars(select(Device.id))))
    meta = await _load_device_meta(session)
    snapshot = manager.snapshot()
    online_ids = {d["device_id"] for d in snapshot if not d["stale"]}

    enriched_online = _enrich_snapshot(snapshot, meta)
    enriched_offline = _offline_snapshots(meta, online_ids)
    all_devices = enriched_online + enriched_offline
    all_devices.sort(key=lambda d: d["name"].lower())

    moistures, lights, uvs = [], [], []
    for d in enriched_online:
        if d.get("stale"):
            continue
        latest = d.get("latest")
        if not latest:
            continue
        if latest.get("moisture") is not None:
            moistures.append(latest["moisture"])
        if latest.get("light") is not None:
            lights.append(latest["light"])
        if latest.get("uv") is not None:
            uvs.append(latest["uv"])

    attention = _build_attention(all_devices, meta)
    actuator_summary = _actuator_summary(all_devices)
    health_score = _health_score(all_devices)

    recent_alerts = list(
        await session.scalars(select(Alert).order_by(desc(Alert.id)).limit(20))
    )
    critical_recent = sum(1 for a in recent_alerts if a.level == "critical")
    status_level = _status_level(health_score, attention, critical_recent)

    groups = list(await session.scalars(select(DeviceGroup)))
    db_devices = list(await session.scalars(select(Device)))
    profiles = {
        p.id: p
        for p in await session.scalars(select(PlantProfile))
    }
    group_summaries = _build_group_summaries(all_devices, groups, db_devices, profiles)

    device_names = {d.id: d.name for d in db_devices}

    return {
        "total_devices": total,
        "online_devices": len(online_ids),
        "offline_devices": max(total - len(online_ids), 0),
        "avg_moisture": _avg(moistures),
        "avg_light": _avg(lights),
        "avg_uv": _avg(uvs),
        "health_score": health_score,
        "status_level": status_level,
        "actuator_summary": actuator_summary,
        "attention_items": attention,
        "group_summaries": group_summaries,
        "devices": all_devices,
        "recent_alerts": [_alert_to_dict(a, device_names) for a in recent_alerts[:10]],
    }

def _alert_to_dict(alert: Alert, device_names: dict[int, str]) -> dict[str, Any]:
    params = None
    if alert.message_params:
        try:
            params = json.loads(alert.message_params)
        except json.JSONDecodeError:
            params = None
    return {
        "id": alert.id,
        "timestamp": alert.timestamp.isoformat(),
        "device_id": alert.device_id,
        "device_name": device_names.get(alert.device_id) if alert.device_id else None,
        "level": alert.level,
        "message": alert.message,
        "message_key": alert.message_key,
        "message_params": params,
    }

async def build_fleet_history(session: AsyncSession, limit: int = 300) -> list[dict[str, Any]]:
    rows = list(
        await session.scalars(
            select(SensorHistory).order_by(desc(SensorHistory.id)).limit(limit * 20)
        )
    )
    if not rows:
        return []

    buckets: dict[str, dict[str, list[float]]] = defaultdict(
        lambda: {"moisture": [], "light": [], "uv": []}
    )
    for row in rows:
        ts = row.timestamp
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        bucket_key = ts.replace(second=0, microsecond=0).isoformat()
        if row.moisture is not None:
            buckets[bucket_key]["moisture"].append(row.moisture)
        if row.light is not None:
            buckets[bucket_key]["light"].append(row.light)
        if row.uv is not None:
            buckets[bucket_key]["uv"].append(row.uv)

    points = []
    for bucket_key in sorted(buckets.keys()):
        b = buckets[bucket_key]
        points.append(
            {
                "timestamp": bucket_key,
                "moisture": _avg(b["moisture"]),
                "light": _avg(b["light"]),
                "uv": _avg(b["uv"]),
            }
        )
    return points[-limit:]
