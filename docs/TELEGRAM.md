# Telegram-сповіщення

Сповіщення дублюються в Telegram, якщо:

1. Задано змінну середовища **`TELEGRAM_BOT_TOKEN`**
2. У **Налаштуваннях** сервера увімкнено перемикач Telegram
3. Чат прив'язано через **код pairing**

`TELEGRAM_CHAT_ID` вручну задавати **не потрібно** — chat id зберігається в БД після прив'язки.

---

## Крок 1. Токен бота (один раз)

1. Створіть бота у [@BotFather](https://t.me/BotFather): `/newbot`
2. Скопіюйте token
3. Задайте змінну середовища та **перезапустіть сервер**

**PowerShell (dev):**
```powershell
$env:TELEGRAM_BOT_TOKEN = "7123456789:AAHxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
cd backend
.\venv\Scripts\activate
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

**Windows (постійно):** Параметри системи → Змінні середовища → `TELEGRAM_BOT_TOKEN`

**Exe через bat** поруч із `PlantMonitorServer.exe`:
```bat
set TELEGRAM_BOT_TOKEN=7123456789:AAH...
start "" PlantMonitorServer.exe
```

---

## Крок 2. Прив'язка чату через дашборд

1. Відкрийте **Settings → Telegram Alerts**
2. Оберіть **мову сповіщень** (EN / UK)
3. Увімкніть перемикач **Enable Telegram notifications**
4. З'явиться код на кшталт **`PM-A1B2C3`** (діє 30 хвилин)
5. Відкрийте вашого бота в Telegram
6. Надішліть боту цей код **або** `/start` (бот надішле код повторно)
7. Бот відповість обраною мовою, що чат прив'язано
8. У налаштуваннях з'явиться статус **Chat linked**

Сторінка сама оновить статус через ~2 с після успішної прив'язки.

---

## Відв'язка / зміна чату

- **Unlink chat** — скине прив'язку та покаже новий код (якщо перемикач увімкнено)
- Вимкнення перемикача зупиняє надсилання, але chat id у БД зберігається до відв'язки

---

## Перевірка

1. Прив'яжіть чат (крок 2)
2. В емуляторі: **SIMULATE SENSOR FAILURE** або відключіть пристрій
3. У Telegram надійде, наприклад: `[CRITICAL] Sensor failure on "Plant 1" — ...`
4. У логу сервера: `[TELEGRAM sent]`

---

## Де в коді

| Файл | Призначення |
|------|-------------|
| `backend/telegram_bot.py` | Long-polling, pairing, надсилання |
| `backend/alerts.py` | Виклик Telegram при кожному сповіщенні |
| `frontend/.../SettingsTab.tsx` | Перемикач і код pairing |

---

## Проблеми

| Симптом | Рішення |
|---------|---------|
| Жовте попередження в Settings | Немає `TELEGRAM_BOT_TOKEN` або сервер не перезапущено |
| Invalid or expired pairing code | Увімкніть перемикач знову або **Unlink** → новий код |
| Бот не відповідає | Перевірте token; сервер має бути запущений (polling у фоні) |
| Немає сповіщень після прив'язки | Перемикач увімкнено? Перевірте `[TELEGRAM sent]` у логу |

