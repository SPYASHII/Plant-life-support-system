
from __future__ import annotations

import logging
import secrets
import sys
from pathlib import Path

from sqlalchemy import event, select, text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from models import Admin, Base, Device, Setting
from security import hash_password

logger = logging.getLogger(__name__)

DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_PASSWORD = "admin"
DEFAULT_PORT = 8000

def _resolve_db_path() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent / "plant_monitor.db"
    return Path(__file__).parent / "plant_monitor.db"

DB_PATH = _resolve_db_path()
DB_URL = f"sqlite+aiosqlite:///{DB_PATH}"

engine = create_async_engine(
    DB_URL,
    echo=False,
    future=True,
    connect_args={"timeout": 30},
)

@event.listens_for(engine.sync_engine, "connect")
def _sqlite_pragmas(dbapi_connection, connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=30000")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.close()

async_session = async_sessionmaker(engine, expire_on_commit=False)

async def get_session() -> AsyncSession:
    async with async_session() as session:
        yield session

async def get_setting(session: AsyncSession, key: str, default: str | None = None) -> str | None:
    row = await session.get(Setting, key)
    return row.value if row is not None else default

async def set_setting(session: AsyncSession, key: str, value: str) -> None:
    row = await session.get(Setting, key)
    if row is None:
        session.add(Setting(key=key, value=value))
    else:
        row.value = value
    await session.commit()

async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as session:
        await _seed_admin(session)
        await _seed_settings(session)
        await _seed_demo_profiles(session)
        await session.commit()

    await _migrate_schema()
    await _migrate_legacy_telemetry()

async def _migrate_schema() -> None:
    async with engine.begin() as conn:
        result = await conn.execute(text("PRAGMA table_info(devices)"))
        device_cols = {row[1] for row in result.fetchall()}
        if "group_id" not in device_cols:
            await conn.execute(
                text(
                    "ALTER TABLE devices ADD COLUMN group_id INTEGER "
                    "REFERENCES device_groups(id) ON DELETE SET NULL"
                )
            )
            logger.info("Added devices.group_id column")

        result = await conn.execute(text("PRAGMA table_info(alerts)"))
        alert_cols = {row[1] for row in result.fetchall()}
        if "message_key" not in alert_cols:
            await conn.execute(text("ALTER TABLE alerts ADD COLUMN message_key VARCHAR(64)"))
            logger.info("Added alerts.message_key column")
        if "message_params" not in alert_cols:
            await conn.execute(text("ALTER TABLE alerts ADD COLUMN message_params TEXT"))
            logger.info("Added alerts.message_params column")

async def _seed_admin(session: AsyncSession) -> None:
    existing = await session.scalar(select(Admin).limit(1))
    if existing is None:
        session.add(
            Admin(
                username=DEFAULT_ADMIN_USERNAME,
                hashed_password=hash_password(DEFAULT_ADMIN_PASSWORD),
            )
        )
        logger.warning(
            "Seeded default admin account '%s' / '%s' — change the password!",
            DEFAULT_ADMIN_USERNAME,
            DEFAULT_ADMIN_PASSWORD,
        )

async def _seed_settings(session: AsyncSession) -> None:
    if await session.get(Setting, "server_port") is None:
        session.add(Setting(key="server_port", value=str(DEFAULT_PORT)))
    if await session.get(Setting, "jwt_secret") is None:
        session.add(Setting(key="jwt_secret", value=secrets.token_hex(32)))
    if await session.get(Setting, "ui_language") is None:
        session.add(Setting(key="ui_language", value="en"))
    if await session.get(Setting, "telegram_enabled") is None:
        session.add(Setting(key="telegram_enabled", value="false"))
    if await session.get(Setting, "telegram_chat_id") is None:
        session.add(Setting(key="telegram_chat_id", value=""))
    if await session.get(Setting, "telegram_language") is None:
        session.add(Setting(key="telegram_language", value="en"))
    if await session.get(Setting, "critical_log_cooldown_sec") is None:
        session.add(Setting(key="critical_log_cooldown_sec", value="120"))
    if await session.get(Setting, "critical_telegram_cooldown_sec") is None:
        session.add(Setting(key="critical_telegram_cooldown_sec", value="120"))

async def _seed_demo_profiles(session: AsyncSession) -> None:
    from models import PlantProfile

    existing = await session.scalar(select(PlantProfile).limit(1))
    if existing is not None:
        return
    session.add_all(
        [
            PlantProfile(name="Tropical (Monstera)", target_moisture=60, target_light=700, target_uv=3),
            PlantProfile(name="Succulent (Cactus)", target_moisture=25, target_light=1000, target_uv=6),
            PlantProfile(name="Herb (Basil)", target_moisture=55, target_light=850, target_uv=4),
        ]
    )

async def _migrate_legacy_telemetry() -> None:
    from models import SensorHistory

    async with async_session() as session:
        has_legacy = await session.scalar(
            text("SELECT name FROM sqlite_master WHERE type='table' AND name='telemetry'")
        )
        if not has_legacy:
            return

        already = await session.scalar(select(SensorHistory.id).limit(1))
        if already is not None:
            return

        count = await session.scalar(text("SELECT COUNT(*) FROM telemetry"))
        if not count:
            return

        legacy_device = await session.scalar(
            select(Device).where(Device.name == "Legacy Device")
        )
        if legacy_device is None:
            legacy_device = Device(name="Legacy Device", ip_address="", status="offline")
            session.add(legacy_device)
            await session.flush()

        rows = (
            await session.execute(
                text("SELECT timestamp, moisture, light, uv FROM telemetry ORDER BY id ASC")
            )
        ).all()

        from datetime import datetime

        for ts, moisture, light, uv in rows:
            try:
                parsed = datetime.fromisoformat(ts)
            except (ValueError, TypeError):
                parsed = datetime.now()
            session.add(
                SensorHistory(
                    device_id=legacy_device.id,
                    timestamp=parsed,
                    moisture=moisture,
                    light=light,
                    uv=uv,
                )
            )
        await session.commit()
        logger.info("Migrated %d legacy telemetry rows into SensorHistory", len(rows))
