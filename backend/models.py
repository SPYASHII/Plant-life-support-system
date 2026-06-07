
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

def _utcnow() -> datetime:
    return datetime.now(timezone.utc)

class Base(DeclarativeBase):
    pass
class Setting(Base):

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)

class Admin(Base):

    __tablename__ = "admins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(256), nullable=False)

class PlantProfile(Base):

    __tablename__ = "plant_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    target_moisture: Mapped[float] = mapped_column(Float, nullable=False, default=50.0)
    target_light: Mapped[float] = mapped_column(Float, nullable=False, default=600.0)
    target_uv: Mapped[float] = mapped_column(Float, nullable=False, default=3.0)

    devices: Mapped[list["Device"]] = relationship(
        back_populates="assigned_profile"
    )
    groups: Mapped[list["DeviceGroup"]] = relationship(
        back_populates="assigned_profile"
    )

class DeviceGroup(Base):

    __tablename__ = "device_groups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("device_groups.id", ondelete="CASCADE"), nullable=True
    )
    assigned_profile_id: Mapped[int | None] = mapped_column(
        ForeignKey("plant_profiles.id", ondelete="SET NULL"), nullable=True
    )

    parent: Mapped["DeviceGroup | None"] = relationship(
        back_populates="children", remote_side="DeviceGroup.id"
    )
    children: Mapped[list["DeviceGroup"]] = relationship(
        back_populates="parent", cascade="all, delete-orphan"
    )
    assigned_profile: Mapped[PlantProfile | None] = relationship(
        back_populates="groups"
    )
    devices: Mapped[list["Device"]] = relationship(back_populates="group")

class Device(Base):

    __tablename__ = "devices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    ip_address: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="offline")
    last_seen: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )

    assigned_profile_id: Mapped[int | None] = mapped_column(
        ForeignKey("plant_profiles.id", ondelete="SET NULL"), nullable=True
    )
    assigned_profile: Mapped[PlantProfile | None] = relationship(
        back_populates="devices"
    )
    group_id: Mapped[int | None] = mapped_column(
        ForeignKey("device_groups.id", ondelete="SET NULL"), nullable=True
    )
    group: Mapped[DeviceGroup | None] = relationship(back_populates="devices")

    history: Mapped[list["SensorHistory"]] = relationship(
        back_populates="device", cascade="all, delete-orphan"
    )

class SensorHistory(Base):

    __tablename__ = "sensor_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[int] = mapped_column(
        ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, index=True
    )
    moisture: Mapped[float | None] = mapped_column(Float, nullable=True)
    light: Mapped[float | None] = mapped_column(Float, nullable=True)
    uv: Mapped[float | None] = mapped_column(Float, nullable=True)

    device: Mapped[Device] = relationship(back_populates="history")

class Alert(Base):

    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, index=True
    )
    device_id: Mapped[int | None] = mapped_column(
        ForeignKey("devices.id", ondelete="SET NULL"), nullable=True
    )
    level: Mapped[str] = mapped_column(String(16), nullable=False, default="warning")
    message: Mapped[str] = mapped_column(Text, nullable=False)
    message_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    message_params: Mapped[str | None] = mapped_column(Text, nullable=True)
