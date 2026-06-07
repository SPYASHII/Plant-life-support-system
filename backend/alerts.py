
from __future__ import annotations

import json
import logging
import time

from db import async_session, get_setting
from models import Alert
from telegram_bot import send_telegram_message, telegram_notifications_active
from telegram_i18n import format_alert_message, normalize_locale

logger = logging.getLogger("alerts")

DEFAULT_CRITICAL_LOG_COOLDOWN_SEC = 120
DEFAULT_CRITICAL_TELEGRAM_COOLDOWN_SEC = 120

_last_critical_log: dict[str, float] = {}
_last_critical_telegram: dict[str, float] = {}

def _critical_dedupe_key(
    device_id: int | None, message_key: str | None, message: str
) -> str:
    if message_key:
        return f"{device_id}:{message_key}"
    return f"{device_id}:{message}"

def _parse_cooldown_sec(raw: str | None, default: int) -> float:
    try:
        return max(0.0, float(raw if raw is not None else default))
    except (TypeError, ValueError):
        return float(default)

async def read_critical_cooldowns(session) -> tuple[float, float]:
    log_raw = await get_setting(
        session, "critical_log_cooldown_sec", str(DEFAULT_CRITICAL_LOG_COOLDOWN_SEC)
    )
    tg_raw = await get_setting(
        session,
        "critical_telegram_cooldown_sec",
        str(DEFAULT_CRITICAL_TELEGRAM_COOLDOWN_SEC),
    )
    return _parse_cooldown_sec(log_raw, DEFAULT_CRITICAL_LOG_COOLDOWN_SEC), _parse_cooldown_sec(
        tg_raw, DEFAULT_CRITICAL_TELEGRAM_COOLDOWN_SEC
    )

def _cooldown_active(store: dict[str, float], key: str, cooldown_sec: float) -> bool:
    if cooldown_sec <= 0:
        return False
    last = store.get(key)
    if last is None:
        return False
    return (time.monotonic() - last) < cooldown_sec

def _mark_sent(store: dict[str, float], key: str, cooldown_sec: float) -> None:
    if cooldown_sec > 0:
        store[key] = time.monotonic()

async def _send_telegram(
    *,
    level: str,
    message: str,
    message_key: str | None = None,
    message_params: dict | None = None,
) -> None:
    active, chat_id = await telegram_notifications_active()
    if not active or not chat_id:
        logger.info("[TELEGRAM disabled] %s", message)
        return
    async with async_session() as session:
        lang = normalize_locale(await get_setting(session, "telegram_language", "en"))
    text = format_alert_message(
        lang,
        level=level,
        message=message,
        message_key=message_key,
        message_params=message_params,
    )
    try:
        await send_telegram_message(chat_id, text)
        logger.info("[TELEGRAM sent] %s", text[:120])
    except Exception as exc:
        logger.warning("[TELEGRAM failed] %s — %s", exc, text[:120])

async def _persist_alert(
    *,
    message: str,
    level: str,
    device_id: int | None,
    message_key: str | None,
    message_params: dict | None,
) -> dict:
    params_json = json.dumps(message_params) if message_params else None
    async with async_session() as session:
        alert = Alert(
            message=message,
            level=level,
            device_id=device_id,
            message_key=message_key,
            message_params=params_json,
        )
        session.add(alert)
        await session.commit()
        await session.refresh(alert)
        return {
            "id": alert.id,
            "timestamp": alert.timestamp.isoformat(),
            "device_id": alert.device_id,
            "level": alert.level,
            "message": alert.message,
            "message_key": alert.message_key,
            "message_params": message_params,
        }

async def raise_alert(
    message: str,
    *,
    level: str = "warning",
    device_id: int | None = None,
    message_key: str | None = None,
    message_params: dict | None = None,
) -> dict | None:
    async with async_session() as session:
        log_cd, tg_cd = await read_critical_cooldowns(session)

    if level == "critical":
        dedupe_key = _critical_dedupe_key(device_id, message_key, message)
        log_blocked = _cooldown_active(_last_critical_log, dedupe_key, log_cd)
        tg_blocked = _cooldown_active(_last_critical_telegram, dedupe_key, tg_cd)
        if log_blocked and tg_blocked:
            return None

        payload: dict | None = None
        if not log_blocked:
            _mark_sent(_last_critical_log, dedupe_key, log_cd)
            logger.warning("ALERT (%s) device=%s: %s", level, device_id, message)
            payload = await _persist_alert(
                message=message,
                level=level,
                device_id=device_id,
                message_key=message_key,
                message_params=message_params,
            )

        if not tg_blocked:
            _mark_sent(_last_critical_telegram, dedupe_key, tg_cd)
            await _send_telegram(
                level=level,
                message=message,
                message_key=message_key,
                message_params=message_params,
            )
        return payload

    logger.warning("ALERT (%s) device=%s: %s", level, device_id, message)
    payload = await _persist_alert(
        message=message,
        level=level,
        device_id=device_id,
        message_key=message_key,
        message_params=message_params,
    )
    await _send_telegram(
        level=level,
        message=message,
        message_key=message_key,
        message_params=message_params,
    )
    return payload
