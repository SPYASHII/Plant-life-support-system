
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field
from typing import Any

class LoginRequest(BaseModel):
    username: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str

class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=3)

class PlantProfileBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    target_moisture: float = Field(ge=0, le=100)
    target_light: float = Field(ge=0)
    target_uv: float = Field(ge=0)

class PlantProfileCreate(PlantProfileBase):
    pass

class PlantProfileUpdate(PlantProfileBase):
    pass

class PlantProfileOut(PlantProfileBase):
    model_config = ConfigDict(from_attributes=True)
    id: int

class DeviceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    ip_address: str
    status: str
    last_seen: datetime
    assigned_profile_id: int | None = None
    group_id: int | None = None

class AssignProfileRequest(BaseModel):
    profile_id: int | None = None

class AssignGroupRequest(BaseModel):
    group_id: int | None = None

class DeviceGroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    parent_id: int | None = None

class DeviceGroupUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=120)

class DeviceGroupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    parent_id: int | None = None
    assigned_profile_id: int | None = None

class DeviceGroupTreeNode(DeviceGroupOut):
    children: list["DeviceGroupTreeNode"] = []
    devices: list[DeviceOut] = []

DeviceGroupTreeNode.model_rebuild()

class DeviceCommandRequest(BaseModel):
    action: str
    state: bool | None = None

class SensorPointOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    timestamp: datetime
    moisture: float | None = None
    light: float | None = None
    uv: float | None = None

class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    timestamp: datetime
    device_id: int | None = None
    level: str
    message: str
    message_key: str | None = None
    message_params: dict[str, Any] | None = None
    device_name: str | None = None

class SettingsOut(BaseModel):
    server_port: int
    ui_language: str = "en"
    telegram_enabled: bool = False
    telegram_linked: bool = False
    telegram_pairing_code: str | None = None
    telegram_bot_configured: bool = False
    telegram_language: str = "en"
    critical_log_cooldown_sec: int = 120
    critical_telegram_cooldown_sec: int = 120

class SettingsUpdate(BaseModel):
    server_port: int | None = Field(default=None, ge=1, le=65535)
    ui_language: str | None = None
    telegram_enabled: bool | None = None
    telegram_language: str | None = None
    critical_log_cooldown_sec: int | None = Field(default=None, ge=0, le=86400)
    critical_telegram_cooldown_sec: int | None = Field(default=None, ge=0, le=86400)

class AttentionItemOut(BaseModel):
    device_id: int
    name: str
    level: str
    reason: str
    metric: str | None = None
    value: float | None = None
    target: float | None = None

class ActuatorSummaryOut(BaseModel):
    pumps_on: int
    lamps_on: int
    uv_lamps_on: int

class GroupSummaryOut(BaseModel):
    group_id: int
    name: str
    total_devices: int
    online_devices: int
    avg_moisture: float | None = None
    avg_light: float | None = None
    avg_uv: float | None = None
    profile_name: str | None = None
    worst_device: dict[str, Any] | None = None

class DashboardDeviceOut(BaseModel):
    device_id: int
    name: str
    ip_address: str
    pump_on: bool
    lamp_on: bool
    lamp_brightness: float
    uv_lamp_on: bool
    uv_lamp_percent: float
    stale: bool
    latest: dict[str, Any] | None = None
    target_moisture: float
    target_light: float
    target_uv: float
    profile_name: str | None = None
    group_name: str | None = None
    health: float | None = None
    online: bool

class DashboardOut(BaseModel):
    total_devices: int
    online_devices: int
    offline_devices: int
    avg_moisture: float | None = None
    avg_light: float | None = None
    avg_uv: float | None = None
    health_score: float
    status_level: str
    actuator_summary: ActuatorSummaryOut
    attention_items: list[AttentionItemOut]
    group_summaries: list[GroupSummaryOut]
    devices: list[DashboardDeviceOut]
    recent_alerts: list[AlertOut]
