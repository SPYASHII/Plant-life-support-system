
from __future__ import annotations

import asyncio
import json
import logging
import os
import secrets
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

from db import async_session, get_setting, set_setting
from telegram_i18n import normalize_locale, t as tg_t

logger = logging.getLogger("telegram")

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()

PAIRING_TTL_MINUTES = 30
POLL_TIMEOUT_SEC = 25

def bot_token_configured() -> bool:
    return bool(TELEGRAM_BOT_TOKEN)

def generate_pairing_code() -> str:
    return f"PM-{secrets.token_hex(3).upper()}"

def _api_request(method: str, payload: dict | None = None, *, query: dict | None = None) -> dict:
    if not TELEGRAM_BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN not set")
    base = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/{method}"
    if query:
        base = f"{base}?{urllib.parse.urlencode(query)}"
    data = None
    headers: dict[str, str] = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(base, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=POLL_TIMEOUT_SEC + 10) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    if not body.get("ok"):
        desc = body.get("description", "Telegram API error")
        raise RuntimeError(desc)
    return body

def _get_updates_sync(offset: int) -> list[dict]:
    body = _api_request(
        "getUpdates",
        query={"offset": offset, "timeout": POLL_TIMEOUT_SEC, "allowed_updates": json.dumps(["message"])},
    )
    return body.get("result", [])

def _send_message_sync(chat_id: str, text: str) -> None:
    _api_request(
        "sendMessage",
        {"chat_id": chat_id, "text": text, "disable_web_page_preview": True},
    )

async def send_telegram_message(chat_id: str, text: str) -> None:
    if not bot_token_configured():
        return
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, _send_message_sync, chat_id, text)

async def telegram_notifications_active() -> tuple[bool, str | None]:
    if not bot_token_configured():
        return False, None
    async with async_session() as session:
        enabled = (await get_setting(session, "telegram_enabled", "false")) == "true"
        chat_id = (await get_setting(session, "telegram_chat_id", "")) or ""
        if enabled and chat_id.strip():
            return True, chat_id.strip()
    return False, None

async def _pairing_code_valid(session, code: str) -> bool:
    stored = await get_setting(session, "telegram_pairing_code")
    if not stored or stored.upper() != code.upper():
        return False
    expires = await get_setting(session, "telegram_pairing_expires")
    if expires:
        try:
            exp = datetime.fromisoformat(expires)
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc) > exp:
                return False
        except ValueError:
            return False
    return True

async def ensure_pairing_code(session) -> str:
    code = await get_setting(session, "telegram_pairing_code")
    expires = await get_setting(session, "telegram_pairing_expires")
    if code and expires:
        try:
            exp = datetime.fromisoformat(expires)
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc) <= exp:
                return code
        except ValueError:
            pass
    code = generate_pairing_code()
    exp = datetime.now(timezone.utc) + timedelta(minutes=PAIRING_TTL_MINUTES)
    await set_setting(session, "telegram_pairing_code", code)
    await set_setting(session, "telegram_pairing_expires", exp.isoformat())
    return code

async def clear_pairing(session) -> None:
    await set_setting(session, "telegram_pairing_code", "")
    await set_setting(session, "telegram_pairing_expires", "")

async def unlink_chat(session) -> None:
    await set_setting(session, "telegram_chat_id", "")
    enabled = (await get_setting(session, "telegram_enabled", "false")) == "true"
    if enabled:
        await ensure_pairing_code(session)
    else:
        await clear_pairing(session)

async def get_telegram_language(session) -> str:
    return normalize_locale(await get_setting(session, "telegram_language", "en"))

async def read_telegram_settings(session) -> dict:
    enabled = (await get_setting(session, "telegram_enabled", "false")) == "true"
    chat_id = (await get_setting(session, "telegram_chat_id", "")) or ""
    linked = bool(chat_id.strip())
    pairing_code: str | None = None
    if enabled and not linked:
        pairing_code = await ensure_pairing_code(session)
    return {
        "telegram_enabled": enabled,
        "telegram_linked": linked,
        "telegram_pairing_code": pairing_code,
        "telegram_bot_configured": bot_token_configured(),
        "telegram_language": await get_telegram_language(session),
    }

async def set_telegram_enabled(session, enabled: bool) -> dict:
    await set_setting(session, "telegram_enabled", "true" if enabled else "false")
    if enabled:
        chat_id = await get_setting(session, "telegram_chat_id", "")
        if not (chat_id or "").strip():
            await ensure_pairing_code(session)
    else:
        await clear_pairing(session)
    return await read_telegram_settings(session)

async def _handle_message(chat_id: int, text: str) -> None:
    normalized = text.strip().upper()
    if not normalized:
        return

    async with async_session() as session:
        lang = await get_telegram_language(session)
        enabled = (await get_setting(session, "telegram_enabled", "false")) == "true"
        if not enabled:
            await send_telegram_message(str(chat_id), tg_t(lang, "bot.disabled"))
            return

        linked = bool((await get_setting(session, "telegram_chat_id", "")) or "")
        if linked and normalized not in ("/START", "START"):
            return

        if normalized in ("/START", "START"):
            code = await get_setting(session, "telegram_pairing_code")
            if code:
                await send_telegram_message(
                    str(chat_id),
                    tg_t(lang, "bot.pairing_prompt", code=code),
                )
            else:
                await send_telegram_message(str(chat_id), tg_t(lang, "bot.already_linked"))
            return

        candidate = normalized
        if candidate.startswith("/"):
            parts = candidate.split()
            candidate = parts[-1] if len(parts) > 1 else candidate

        if not await _pairing_code_valid(session, candidate):
            await send_telegram_message(str(chat_id), tg_t(lang, "bot.invalid_code"))
            return

        await set_setting(session, "telegram_chat_id", str(chat_id))
        await clear_pairing(session)
        logger.info("Telegram chat linked: %s", chat_id)
        await send_telegram_message(str(chat_id), tg_t(lang, "bot.linked_ok"))

async def _process_updates(updates: list[dict]) -> int:
    max_id = 0
    for item in updates:
        update_id = int(item.get("update_id", 0))
        max_id = max(max_id, update_id)
        message = item.get("message") or {}
        chat = message.get("chat") or {}
        chat_id = chat.get("id")
        text = message.get("text")
        if chat_id is None or not text:
            continue
        try:
            await _handle_message(int(chat_id), str(text))
        except Exception as exc:
            logger.warning("Telegram message handler error: %s", exc)
    return max_id

async def poll_loop() -> None:
    logger.info("Telegram poll loop started (token configured=%s)", bot_token_configured())
    while True:
        if not bot_token_configured():
            await asyncio.sleep(10)
            continue
        try:
            async with async_session() as session:
                offset_raw = await get_setting(session, "telegram_update_offset", "0")
            offset = int(offset_raw or "0")
            loop = asyncio.get_running_loop()
            updates = await loop.run_in_executor(None, _get_updates_sync, offset)
            if updates:
                last_id = await _process_updates(updates)
                if last_id:
                    async with async_session() as session:
                        await set_setting(session, "telegram_update_offset", str(last_id + 1))
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Telegram poll error: %s", exc)
            await asyncio.sleep(5)
