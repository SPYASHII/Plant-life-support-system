
from __future__ import annotations

from typing import Any

Locale = str

STRINGS: dict[Locale, dict[str, str]] = {
    "en": {
        "level.warning": "WARNING",
        "level.critical": "CRITICAL",
        "alerts.device_offline": "Device '{name}' went offline",
        "alerts.sensor_failure": "Sensor failure on '{name}' — safety shutdown",
        "alerts.telemetry_timeout": "Device '{name}' stopped reporting telemetry",
        "bot.disabled": (
            "Telegram alerts are disabled in Plant Monitor Settings. "
            "Enable them first, then send the pairing code."
        ),
        "bot.pairing_prompt": "Plant Monitor pairing\n\nSend this code to link alerts to this chat:\n\n{code}",
        "bot.already_linked": "This server is already linked. Alerts will arrive in this chat.",
        "bot.invalid_code": "Invalid or expired pairing code. Generate a new code in Settings and try again.",
        "bot.linked_ok": "Chat linked successfully. You will receive plant monitor alerts here.",
    },
    "uk": {
        "level.warning": "ПОПЕРЕДЖЕННЯ",
        "level.critical": "КРИТИЧНО",
        "alerts.device_offline": "Пристрій «{name}» відключився",
        "alerts.sensor_failure": "Збій датчиків на «{name}» — аварійне вимкнення",
        "alerts.telemetry_timeout": "Пристрій «{name}» перестав надсилати телеметрію",
        "bot.disabled": (
            "Telegram-сповіщення вимкнено в налаштуваннях Plant Monitor. "
            "Увімкніть їх і надішліть код прив'язки."
        ),
        "bot.pairing_prompt": "Прив'язка Plant Monitor\n\nНадішліть цей код, щоб отримувати сповіщення в цьому чаті:\n\n{code}",
        "bot.already_linked": "Сервер вже прив'язано. Сповіщення надходитимуть у цей чат.",
        "bot.invalid_code": "Невірний або прострочений код. Згенеруйте новий у налаштуваннях і спробуйте знову.",
        "bot.linked_ok": "Чат прив'язано. Сюди надходитимуть сповіщення Plant Monitor.",
    },
}

def normalize_locale(value: str | None) -> Locale:
    return "uk" if value == "uk" else "en"

def t(locale: Locale, key: str, **params: Any) -> str:
    lang = normalize_locale(locale)
    table = STRINGS.get(lang, STRINGS["en"])
    template = table.get(key, STRINGS["en"].get(key, key))
    if params:
        safe = {k: "" if v is None else str(v) for k, v in params.items()}
        return template.format(**safe)
    return template

def format_alert_message(
    locale: Locale,
    *,
    level: str,
    message: str,
    message_key: str | None = None,
    message_params: dict | None = None,
) -> str:
    lang = normalize_locale(locale)
    body = message
    if message_key:
        key = f"alerts.{message_key}"
        params = message_params or {}
        translated = t(lang, key, **params)
        if translated != key:
            body = translated
    level_key = "level.critical" if level == "critical" else "level.warning"
    prefix = t(lang, level_key)
    return f"[{prefix}] {body}"
