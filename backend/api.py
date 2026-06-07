
from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import OperationalError
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import delete, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from db import get_session, get_setting, set_setting
from device_manager import manager
from dashboard_service import build_dashboard, build_fleet_history, _alert_to_dict
from group_service import apply_group_profile, build_group_tree, device_to_out
from models import Admin, Alert, Device, DeviceGroup, PlantProfile, SensorHistory
from schemas import (
    AlertOut,
    AssignGroupRequest,
    AssignProfileRequest,
    ChangePasswordRequest,
    DashboardOut,
    DeviceCommandRequest,
    DeviceGroupCreate,
    DeviceGroupOut,
    DeviceGroupTreeNode,
    DeviceGroupUpdate,
    DeviceOut,
    LoginRequest,
    PlantProfileCreate,
    PlantProfileOut,
    PlantProfileUpdate,
    SensorPointOut,
    SettingsOut,
    SettingsUpdate,
    TokenResponse,
)
from alerts import read_critical_cooldowns
from telegram_bot import read_telegram_settings, set_telegram_enabled, unlink_chat
from security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/api")
_bearer = HTTPBearer(auto_error=False)

async def get_current_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    session: AsyncSession = Depends(get_session),
) -> Admin:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing bearer token")
    payload = decode_access_token(credentials.credentials)
    if payload is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
    admin = await session.scalar(
        select(Admin).where(Admin.username == payload.get("sub"))
    )
    if admin is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unknown account")
    return admin

@router.post("/auth/login", response_model=TokenResponse)
async def login(body: LoginRequest, session: AsyncSession = Depends(get_session)):
    admin = await session.scalar(select(Admin).where(Admin.username == body.username))
    if admin is None or not verify_password(body.password, admin.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials")
    token = create_access_token(admin.username)
    return TokenResponse(access_token=token, username=admin.username)

@router.get("/auth/me")
async def me(admin: Admin = Depends(get_current_admin)):
    return {"username": admin.username}

@router.post("/auth/change-password")
async def change_password(
    body: ChangePasswordRequest,
    admin: Admin = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
):
    if not verify_password(body.current_password, admin.hashed_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is incorrect")
    admin.hashed_password = hash_password(body.new_password)
    await session.commit()
    return {"success": True}

@router.get("/profiles", response_model=list[PlantProfileOut])
async def list_profiles(
    _: Admin = Depends(get_current_admin), session: AsyncSession = Depends(get_session)
):
    rows = await session.scalars(select(PlantProfile).order_by(PlantProfile.name))
    return list(rows)

@router.post("/profiles", response_model=PlantProfileOut, status_code=201)
async def create_profile(
    body: PlantProfileCreate,
    _: Admin = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
):
    if await session.scalar(select(PlantProfile).where(PlantProfile.name == body.name)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Profile name already exists")
    profile = PlantProfile(**body.model_dump())
    session.add(profile)
    await session.commit()
    await session.refresh(profile)
    return profile

@router.put("/profiles/{profile_id}", response_model=PlantProfileOut)
async def update_profile(
    profile_id: int,
    body: PlantProfileUpdate,
    _: Admin = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
):
    profile = await session.get(PlantProfile, profile_id)
    if profile is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found")
    for key, value in body.model_dump().items():
        setattr(profile, key, value)
    await session.commit()
    await session.refresh(profile)

    devices = await session.scalars(
        select(Device.id).where(Device.assigned_profile_id == profile_id)
    )
    for device_id in devices:
        await manager.refresh_profile(device_id)
    return profile

@router.delete("/profiles/{profile_id}")
async def delete_profile(
    profile_id: int,
    _: Admin = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
):
    profile = await session.get(PlantProfile, profile_id)
    if profile is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found")
    await session.delete(profile)
    await session.commit()
    return {"success": True}

@router.get("/devices", response_model=list[DeviceOut])
async def list_devices(
    _: Admin = Depends(get_current_admin), session: AsyncSession = Depends(get_session)
):
    rows = await session.scalars(select(Device).order_by(Device.name))
    devices = list(rows)
    for device in devices:
        device.status = manager.effective_status(device.id, device.status)
    return devices

@router.get("/devices/{device_id}", response_model=DeviceOut)
async def get_device(
    device_id: int,
    _: Admin = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
):
    device = await session.get(Device, device_id)
    if device is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Device not found")
    device.status = manager.effective_status(device.id, device.status)
    return device

@router.post("/devices/{device_id}/disconnect")
async def disconnect_device(
    device_id: int,
    _: Admin = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
):
    device = await session.get(Device, device_id)
    if device is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Device not found")
    await manager.force_disconnect(device_id)
    device.status = "offline"
    await session.commit()
    return {"success": True, "device_id": device_id}

@router.delete("/devices/{device_id}")
async def delete_device(
    device_id: int,
    _: Admin = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
):
    device = await session.get(Device, device_id)
    if device is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Device not found")
    if manager.is_online(device_id):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Device is currently online — disconnect it before deleting",
        )
    last_exc: Exception | None = None
    for attempt in range(5):
        try:
            await session.execute(
                delete(SensorHistory).where(SensorHistory.device_id == device_id)
            )
            await session.delete(device)
            await session.commit()
            return {"success": True}
        except OperationalError as exc:
            last_exc = exc
            await session.rollback()
            await asyncio.sleep(0.05 * (2**attempt))
        except Exception:
            await session.rollback()
            raise
    raise HTTPException(
        status.HTTP_503_SERVICE_UNAVAILABLE,
        "Database busy — retry delete",
    ) from last_exc

@router.post("/devices/{device_id}/assign-profile", response_model=DeviceOut)
async def assign_profile(
    device_id: int,
    body: AssignProfileRequest,
    _: Admin = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
):
    device = await session.get(Device, device_id)
    if device is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Device not found")
    if body.profile_id is not None and await session.get(PlantProfile, body.profile_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found")
    device.assigned_profile_id = body.profile_id
    await session.commit()
    await session.refresh(device)
    await manager.refresh_profile(device_id)
    return device

@router.post("/devices/{device_id}/assign-group", response_model=DeviceOut)
async def assign_device_group(
    device_id: int,
    body: AssignGroupRequest,
    _: Admin = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
):
    device = await session.get(Device, device_id)
    if device is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Device not found")
    if body.group_id is not None:
        group = await session.get(DeviceGroup, body.group_id)
        if group is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Group not found")
        if group.assigned_profile_id is not None:
            device.assigned_profile_id = group.assigned_profile_id
    device.group_id = body.group_id
    await session.commit()
    await session.refresh(device)
    if device.assigned_profile_id is not None:
        await manager.refresh_profile(device_id)
    device.status = manager.effective_status(device.id, device.status)
    return device

@router.post("/devices/{device_id}/command")
async def device_command(
    device_id: int,
    body: DeviceCommandRequest,
    _: Admin = Depends(get_current_admin),
):
    if body.action not in ("water", "toggle_light", "pump", "lamp"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid action")
    sent = await manager.send_command(
        device_id, {"action": body.action, "state": body.state}
    )
    return {"success": sent}

@router.get("/devices/{device_id}/history", response_model=list[SensorPointOut])
async def device_history(
    device_id: int,
    limit: int = 200,
    _: Admin = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
):
    rows = await session.scalars(
        select(SensorHistory)
        .where(SensorHistory.device_id == device_id)
        .order_by(desc(SensorHistory.id))
        .limit(limit)
    )
    return list(reversed(list(rows)))

@router.get("/groups/tree", response_model=list[DeviceGroupTreeNode])
async def groups_tree(
    _: Admin = Depends(get_current_admin), session: AsyncSession = Depends(get_session)
):
    return await build_group_tree(session)

@router.post("/groups", response_model=DeviceGroupOut, status_code=201)
async def create_group(
    body: DeviceGroupCreate,
    _: Admin = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
):
    if body.parent_id is not None:
        parent = await session.get(DeviceGroup, body.parent_id)
        if parent is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Parent group not found")
        if parent.parent_id is not None:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, "Subgroups cannot contain nested subgroups"
            )
    group = DeviceGroup(name=body.name, parent_id=body.parent_id)
    session.add(group)
    await session.commit()
    await session.refresh(group)
    return group

@router.put("/groups/{group_id}", response_model=DeviceGroupOut)
async def update_group(
    group_id: int,
    body: DeviceGroupUpdate,
    _: Admin = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
):
    group = await session.get(DeviceGroup, group_id)
    if group is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Group not found")
    group.name = body.name
    await session.commit()
    await session.refresh(group)
    return group

@router.delete("/groups/{group_id}")
async def delete_group(
    group_id: int,
    _: Admin = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
):
    group = await session.get(DeviceGroup, group_id)
    if group is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Group not found")
    await session.delete(group)
    await session.commit()
    return {"success": True}

@router.post("/groups/{group_id}/assign-profile", response_model=DeviceGroupOut)
async def assign_group_profile(
    group_id: int,
    body: AssignProfileRequest,
    _: Admin = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
):
    group = await session.get(DeviceGroup, group_id)
    if group is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Group not found")
    if body.profile_id is not None and await session.get(PlantProfile, body.profile_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profile not found")
    await apply_group_profile(session, group_id, body.profile_id)
    await session.commit()
    await session.refresh(group)
    return group

@router.get("/alerts", response_model=list[AlertOut])
async def list_alerts(
    limit: int = 50,
    _: Admin = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
):
    rows = await session.scalars(
        select(Alert).order_by(desc(Alert.id)).limit(limit)
    )
    alerts = list(rows)
    device_ids = {a.device_id for a in alerts if a.device_id is not None}
    device_names: dict[int, str] = {}
    if device_ids:
        devices = await session.scalars(select(Device).where(Device.id.in_(device_ids)))
        device_names = {d.id: d.name for d in devices}
    return [_alert_to_dict(a, device_names) for a in alerts]

@router.get("/dashboard", response_model=DashboardOut)
async def dashboard(
    _: Admin = Depends(get_current_admin), session: AsyncSession = Depends(get_session)
):
    return await build_dashboard(session)

@router.get("/dashboard/history", response_model=list[SensorPointOut])
async def dashboard_history(
    limit: int = 300,
    _: Admin = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
):
    return await build_fleet_history(session, limit=min(limit, 500))

async def _settings_response(session: AsyncSession) -> SettingsOut:
    port = await get_setting(session, "server_port", "8000")
    lang = await get_setting(session, "ui_language", "en")
    tg = await read_telegram_settings(session)
    log_cd, tg_cd = await read_critical_cooldowns(session)
    return SettingsOut(
        server_port=int(port),
        ui_language=lang or "en",
        critical_log_cooldown_sec=int(log_cd),
        critical_telegram_cooldown_sec=int(tg_cd),
        **tg,
    )

@router.get("/settings", response_model=SettingsOut)
async def get_settings(
    _: Admin = Depends(get_current_admin), session: AsyncSession = Depends(get_session)
):
    return await _settings_response(session)

@router.put("/settings", response_model=SettingsOut)
async def update_settings(
    body: SettingsUpdate,
    _: Admin = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
):
    if body.server_port is not None:
        await set_setting(session, "server_port", str(body.server_port))
    if body.ui_language is not None and body.ui_language in ("en", "uk"):
        await set_setting(session, "ui_language", body.ui_language)
    if body.telegram_enabled is not None:
        await set_telegram_enabled(session, body.telegram_enabled)
    if body.telegram_language is not None and body.telegram_language in ("en", "uk"):
        await set_setting(session, "telegram_language", body.telegram_language)
    if body.critical_log_cooldown_sec is not None:
        await set_setting(
            session, "critical_log_cooldown_sec", str(body.critical_log_cooldown_sec)
        )
    if body.critical_telegram_cooldown_sec is not None:
        await set_setting(
            session,
            "critical_telegram_cooldown_sec",
            str(body.critical_telegram_cooldown_sec),
        )
    return await _settings_response(session)

@router.post("/settings/telegram/unlink", response_model=SettingsOut)
async def telegram_unlink(
    _: Admin = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
):
    await unlink_chat(session)
    return await _settings_response(session)
