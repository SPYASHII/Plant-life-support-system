# Distributed IoT Platform for Smart Agriculture

Diploma project: **FastAPI** server, **plant emulators**, **Next.js** admin dashboard (static export), SQLite, LAN automation.

**Release v1.0** — production-ready for demonstration and `.exe` deployment.

## Features

| Area | Summary |
|------|---------|
| Platform | Multi-device, groups/subgroups, profiles, JWT |
| Automation | Pump, lamp (lux), UV lamp (0–100% → 0–14 UV) |
| Dashboard | Health, attention, live WS, fleet chart, alerts |
| i18n | English + Ukrainian (UI, emulator, Telegram) |
| Telegram | Optional; pairing in Settings — [`docs/TELEGRAM.md`](docs/TELEGRAM.md) |
| Desktop | `PlantMonitorServer.exe`, `PlantMonitorEmulator.exe` (emerald icons) |

## Dev

```bash
cd backend && venv\Scripts\activate && uvicorn main:app --reload --host 0.0.0.0 --port 8000
cd emulator && venv\Scripts\activate && python emulator.py
cd frontend && npm install && npm run dev
```

## Release build

```bash
python assets/icons/generate_icons.py
cd frontend && npm run build
cd backend && python build.py
cd emulator && python build.py
```

Outputs: `backend/dist/PlantMonitorServer.exe`, `emulator/dist/PlantMonitorEmulator.exe`.

## License

Academic / diploma project.
