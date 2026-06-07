
from __future__ import annotations

import asyncio
import json
import logging
import math
import random
import sys
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime

import customtkinter as ctk
import websockets
from tkinter import filedialog, messagebox

from i18n import t as i18n_t

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [EMULATOR] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000
DEFAULT_TELEMETRY_INTERVAL = 2.0
UV_LAMP_MAX_OUTPUT = 14.0
LAMP_MAX_LUX = 2000.0

@dataclass
class EmulatorConfig:
    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    username: str = "admin"
    password: str = "admin"
    device_name: str = "Plant 1"
    locale: str = "en"

    @property
    def login_url(self) -> str:
        return f"http://{self.host}:{self.port}/api/auth/login"

    @property
    def device_ws_url(self) -> str:
        return f"ws://{self.host}:{self.port}/ws/device"

    def to_dict(self) -> dict[str, str | int]:
        return {
            "host": self.host,
            "port": self.port,
            "username": self.username,
            "password": self.password,
            "device_name": self.device_name,
            "locale": self.locale,
        }

    @classmethod
    def from_dict(cls, data: dict) -> EmulatorConfig:
        return cls(
            host=str(data.get("host", DEFAULT_HOST)),
            port=int(data.get("port", DEFAULT_PORT)),
            username=str(data.get("username", "admin")),
            password=str(data.get("password", "admin")),
            device_name=str(data.get("device_name", "Plant 1")),
            locale=str(data.get("locale", "en")),
        )

class PlantEnvironment:

    def __init__(self) -> None:
        self.soil_moisture: float = 65.0
        self.light_level: float = 0.0
        self.uv_index: float = 0.0
        self._start_time = datetime.now()

        self.pump_on: bool = False
        self.lamp_brightness: float = 0.0
        self.uv_lamp_percent: float = 0.0

        self.failure_active: bool = False

        self.moisture_decay_min: float = 0.3
        self.moisture_decay_max: float = 1.2
        self.max_light_lux: float = 1200.0
        self.max_uv: float = 5.0
        self.cycle_duration: float = 300.0
        self.telemetry_interval: float = DEFAULT_TELEMETRY_INTERVAL

    def shutdown_actuators(self) -> None:
        self.pump_on = False
        self.lamp_brightness = 0.0
        self.uv_lamp_percent = 0.0

    def uv_lamp_output_uv(self) -> float:
        return (self.uv_lamp_percent / 100.0) * UV_LAMP_MAX_OUTPUT

    def _seconds_since_start(self) -> float:
        return (datetime.now() - self._start_time).total_seconds()

    def _update_day_night_cycle(self) -> None:
        t = self._seconds_since_start()
        cycle = math.sin(2 * math.pi * t / self.cycle_duration)
        ambient = max(0.0, (cycle + 1) / 2 * self.max_light_lux)
        ambient_uv = max(0.0, (cycle + 1) / 2 * self.max_uv)

        self.light_level = ambient + self.lamp_brightness
        self.uv_index = ambient_uv + self.uv_lamp_output_uv()

    def _update_soil_moisture(self) -> None:
        decay = random.uniform(self.moisture_decay_min, self.moisture_decay_max)
        self.soil_moisture = max(0.0, self.soil_moisture - decay)

        if self.pump_on:
            self.soil_moisture = min(100.0, self.soil_moisture + 4.0)

    def tick(self) -> None:
        self._update_day_night_cycle()
        self._update_soil_moisture()

    def telemetry(self) -> dict[str, float | None]:
        if self.failure_active:

            return {"moisture": None, "light": 999999.0, "uv": 99.0}
        return {
            "moisture": round(self.soil_moisture, 1),
            "light": round(self.light_level, 1),
            "uv": round(self.uv_index, 2),
        }

class ConnectionTracker:

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._status_key = "disconnected"
        self._connected = False

    @property
    def connected(self) -> bool:
        with self._lock:
            return self._connected

    @property
    def status_key(self) -> str:
        with self._lock:
            return self._status_key

    def set(self, *, connected: bool, status_key: str) -> None:
        with self._lock:
            self._connected = connected
            self._status_key = status_key

def _login_blocking(config: EmulatorConfig) -> str | None:
    body = json.dumps(
        {"username": config.username, "password": config.password}
    ).encode("utf-8")
    req = urllib.request.Request(
        config.login_url, data=body, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("access_token")
    except (urllib.error.URLError, urllib.error.HTTPError, ValueError, OSError) as exc:
        logger.warning("Login failed: %s", exc)
        return None

async def handle_command(env: PlantEnvironment, raw: str) -> None:
    try:
        cmd = json.loads(raw)
    except json.JSONDecodeError:
        return
    action = cmd.get("action")
    state = bool(cmd.get("state"))
    if action == "pump" or action == "water":
        env.pump_on = state if action == "pump" else True
        logger.info("Pump → %s", "ON" if env.pump_on else "OFF")
    elif action == "lamp":

        brightness = cmd.get("brightness")
        if brightness is None:
            brightness = 600.0 if state else 0.0
        env.lamp_brightness = min(LAMP_MAX_LUX, max(0.0, float(brightness)))
        logger.info("Regular lamp → %.0f lux", env.lamp_brightness)
    elif action == "uv_lamp":
        percent = cmd.get("percent")
        if percent is None:
            legacy_uv = cmd.get("intensity")
            if legacy_uv is None:
                legacy_uv = 21.4 if state else 0.0
            else:
                legacy_uv = float(legacy_uv)
                if legacy_uv <= UV_LAMP_MAX_OUTPUT:
                    legacy_uv = (legacy_uv / UV_LAMP_MAX_OUTPUT) * 100.0
            percent = legacy_uv
        env.uv_lamp_percent = min(100.0, max(0.0, float(percent)))
        logger.info(
            "UV lamp → %.0f%% (%.2f UV)",
            env.uv_lamp_percent,
            env.uv_lamp_output_uv(),
        )
    elif action == "toggle_light":
        env.lamp_brightness = 0.0 if env.lamp_brightness > 0 else min(600.0, LAMP_MAX_LUX)

async def listen_for_commands(ws, env: PlantEnvironment) -> None:
    try:
        async for message in ws:
            await handle_command(env, message)
    except websockets.ConnectionClosed:
        pass

async def run_emulator(
    env: PlantEnvironment, connection: ConnectionTracker, config: EmulatorConfig
) -> None:
    retry_delay = 3
    loop = asyncio.get_running_loop()

    def set_disconnected(status_key: str) -> None:
        env.shutdown_actuators()
        connection.set(connected=False, status_key=status_key)

    while True:
        set_disconnected("status_authenticating")
        token = await loop.run_in_executor(None, _login_blocking, config)
        if token is None:
            set_disconnected("status_auth_failed")
            await asyncio.sleep(retry_delay)
            continue

        try:
            set_disconnected("status_connecting")
            async with websockets.connect(config.device_ws_url) as ws:
                await ws.send(
                    json.dumps({"token": token, "name": config.device_name})
                )
                ack = json.loads(await ws.recv())
                if ack.get("type") != "registered":
                    set_disconnected("status_registration_rejected")
                    await asyncio.sleep(retry_delay)
                    continue

                connection.set(connected=True, status_key="connected")
                logger.info("Registered as device id=%s", ack.get("device_id"))
                listener = asyncio.create_task(listen_for_commands(ws, env))
                try:
                    while True:
                        env.tick()
                        await ws.send(json.dumps(env.telemetry()))
                        await asyncio.sleep(env.telemetry_interval)
                finally:
                    listener.cancel()
                    set_disconnected("disconnected")

        except (websockets.ConnectionClosed, ConnectionRefusedError, OSError) as exc:
            set_disconnected("status_connection_lost")
            logger.warning("Connection lost (%s). Retrying in %ds …", exc, retry_delay)
            await asyncio.sleep(retry_delay)
        except asyncio.CancelledError:
            set_disconnected("status_stopped")
            raise

class EmulatorController:

    def __init__(
        self, env: PlantEnvironment, connection: ConnectionTracker, config: EmulatorConfig
    ) -> None:
        self.env = env
        self.connection = connection
        self.config = config
        self._thread: threading.Thread | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._task: asyncio.Task | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._run, daemon=True, name="emulator-ws")
        self._thread.start()

    def _run(self) -> None:
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        self._task = self._loop.create_task(
            run_emulator(self.env, self.connection, self.config)
        )
        try:
            self._loop.run_until_complete(self._task)
        except asyncio.CancelledError:
            pass
        finally:
            self._loop.close()
            self._loop = None
            self._thread = None

    def stop(self) -> None:
        self.env.shutdown_actuators()
        self.connection.set(connected=False, status_key="disconnected")
        if self._loop and self._task and not self._task.done():
            self._loop.call_soon_threadsafe(self._task.cancel)

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

class EmulatorApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.env = PlantEnvironment()
        self.connection = ConnectionTracker()
        self.config = EmulatorConfig()
        self.controller = EmulatorController(self.env, self.connection, self.config)
        self._text_widgets: dict[str, ctk.CTkBaseClass] = {}
        self._label_widgets: dict[str, ctk.CTkLabel] = {}
        self._connect_btn: ctk.CTkButton | None = None
        self._lang_btn: ctk.CTkButton | None = None
        self._failure_btn: ctk.CTkButton | None = None

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("green")
        self._apply_window_title()
        self.geometry("560x820")
        self.minsize(520, 720)

        self._build_layout()
        self._schedule_ui_refresh()

    def _loc(self) -> str:
        return self.config.locale if self.config.locale in ("en", "uk") else "en"

    def _txt(self, key: str, **params: object) -> str:
        return i18n_t(self._loc(), key, **params)

    def _apply_window_title(self) -> None:
        self.title(self._txt("title"))

    def _apply_locale_ui(self) -> None:
        self._apply_window_title()
        for key, widget in self._label_widgets.items():
            widget.configure(text=self._txt(key))
        self._title_label.configure(text=self._txt("title"))
        self._subtitle_label.configure(text=self._txt("subtitle"))
        connect_key = "disconnect" if self.controller.running else "connect"
        if self._connect_btn is not None:
            self._connect_btn.configure(text=self._txt(connect_key))
        for key in ("import_btn", "export_btn"):
            widget = self._text_widgets.get(key)
            if widget is not None:
                widget.configure(text=self._txt("load_config" if key == "import_btn" else "export_config"))
        if self._lang_btn is not None:
            self._lang_btn.configure(text="EN" if self._loc() == "en" else "UK")
        if self._failure_btn is not None:
            if self.env.failure_active:
                self._failure_btn.configure(text=self._txt("failure_active"))
            else:
                self._failure_btn.configure(text=self._txt("simulate_failure"))

    def _toggle_locale(self) -> None:
        self.config.locale = "uk" if self._loc() == "en" else "en"
        self._apply_locale_ui()

    def _section_label(self, parent, key: str) -> None:
        lbl = ctk.CTkLabel(
            parent, text=self._txt(key), font=ctk.CTkFont(size=15, weight="bold")
        )
        lbl.pack(anchor="w", padx=16, pady=(12, 8))
        self._label_widgets[key] = lbl

    def _build_layout(self) -> None:
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(8, 0))
        self._lang_btn = ctk.CTkButton(
            top,
            text="EN" if self._loc() == "en" else "UK",
            width=44,
            height=28,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=("gray75", "gray25"),
            hover_color=("gray65", "gray35"),
            command=self._toggle_locale,
        )
        self._lang_btn.pack(side="right")

        self._title_label = ctk.CTkLabel(
            self, text=self._txt("title"),
            font=ctk.CTkFont(size=22, weight="bold"),
        )
        self._title_label.pack(pady=(8, 2))
        self._subtitle_label = ctk.CTkLabel(
            self, text=self._txt("subtitle"),
            font=ctk.CTkFont(size=12), text_color="gray70",
        )
        self._subtitle_label.pack(pady=(0, 10))

        body = ctk.CTkScrollableFrame(self)
        body.pack(fill="both", expand=True, padx=16, pady=(0, 12))

        self._build_connection(body)
        self._build_telemetry(body)
        self._build_actuators(body)
        self._build_failure(body)
        self._build_params(body)

    def _build_connection(self, parent) -> None:
        frame = ctk.CTkFrame(parent)
        frame.pack(fill="x", pady=(0, 12))
        self._section_label(frame, "connection")

        self._host_entry = self._entry_row(frame, "server_host", self.config.host)
        self._port_entry = self._entry_row(frame, "server_port", str(self.config.port))
        self._name_entry = self._entry_row(frame, "device_name", self.config.device_name)
        self._user_entry = self._entry_row(frame, "admin_username", self.config.username)
        self._pass_entry = self._entry_row(
            frame, "admin_password", self.config.password, show="*"
        )

        self._connect_btn = ctk.CTkButton(
            frame, text=self._txt("connect"), command=self._toggle_connection
        )
        self._connect_btn.pack(fill="x", padx=16, pady=(8, 4))
        self._text_widgets["connect_btn"] = self._connect_btn

        cfg_row = ctk.CTkFrame(frame, fg_color="transparent")
        cfg_row.pack(fill="x", padx=16, pady=(0, 4))
        self._import_btn = ctk.CTkButton(
            cfg_row, text=self._txt("load_config"), command=self._import_config, width=140
        )
        self._import_btn.pack(side="left", padx=(0, 8))
        self._export_btn = ctk.CTkButton(
            cfg_row, text=self._txt("export_config"), command=self._export_config, width=140
        )
        self._export_btn.pack(side="left")
        self._text_widgets["import_btn"] = self._import_btn
        self._text_widgets["export_btn"] = self._export_btn

        self._status_label = ctk.CTkLabel(
            frame, text=self._txt("disconnected"), text_color="#f87171"
        )
        self._status_label.pack(anchor="w", padx=16, pady=(0, 12))

    def _build_telemetry(self, parent) -> None:
        frame = ctk.CTkFrame(parent)
        frame.pack(fill="x", pady=(0, 12))
        self._section_label(frame, "live_telemetry")
        self._moisture_label = self._metric_row(frame, "moisture")
        self._light_label = self._metric_row(frame, "light")
        self._uv_label = self._metric_row(frame, "uv")

    def _build_actuators(self, parent) -> None:
        frame = ctk.CTkFrame(parent)
        frame.pack(fill="x", pady=(0, 12))
        self._section_label(frame, "actuators_title")
        self._pump_label = self._metric_row(frame, "pump")
        self._lamp_label = self._metric_row(frame, "regular_lamp")
        self._uv_lamp_label = self._metric_row(frame, "uv_lamp")

    def _build_failure(self, parent) -> None:
        frame = ctk.CTkFrame(parent)
        frame.pack(fill="x", pady=(0, 12))
        self._section_label(frame, "risk_title")
        risk_desc = ctk.CTkLabel(
            frame,
            text=self._txt("risk_description"),
            font=ctk.CTkFont(size=12), text_color="gray70", wraplength=460, justify="left",
        )
        risk_desc.pack(anchor="w", padx=16, pady=(0, 8))
        self._label_widgets["risk_description"] = risk_desc
        self._failure_btn = ctk.CTkButton(
            frame, text=self._txt("simulate_failure"),
            fg_color="#b91c1c", hover_color="#dc2626",
            command=self._toggle_failure,
        )
        self._failure_btn.pack(fill="x", padx=16, pady=(0, 12))
        self._text_widgets["failure_btn"] = self._failure_btn

    def _build_params(self, parent) -> None:
        frame = ctk.CTkFrame(parent)
        frame.pack(fill="x", pady=(0, 12))
        self._section_label(frame, "sim_params")
        self._param_slider(
            frame, "param_moisture_decay", 0.1, 3.0,
            (self.env.moisture_decay_min + self.env.moisture_decay_max) / 2,
            self._on_decay_change,
        )
        self._param_slider(
            frame, "param_max_light", 200, 2000,
            self.env.max_light_lux, self._on_light_change,
        )
        self._param_slider(
            frame, "param_max_uv", 1, 15,
            self.env.max_uv, self._on_uv_change,
        )
        self._param_slider(
            frame, "param_day_night", 60, 600,
            self.env.cycle_duration, self._on_cycle_change,
        )
        self._param_slider(
            frame, "param_telemetry_interval", 0.5, 5.0,
            self.env.telemetry_interval, self._on_interval_change,
        )

    def _entry_row(self, parent, label_key: str, value: str, show: str | None = None):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=4)
        lbl = ctk.CTkLabel(row, text=self._txt(label_key), width=140, anchor="w")
        lbl.pack(side="left")
        self._label_widgets[label_key] = lbl
        entry = ctk.CTkEntry(row, show=show)
        entry.insert(0, value)
        entry.pack(side="right", fill="x", expand=True)
        return entry

    def _metric_row(self, parent, label_key: str):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=4)
        lbl = ctk.CTkLabel(row, text=self._txt(label_key), width=140, anchor="w")
        lbl.pack(side="left")
        self._label_widgets[label_key] = lbl
        value_label = ctk.CTkLabel(row, text="—", anchor="e")
        value_label.pack(side="right", fill="x", expand=True)
        return value_label

    def _param_slider(self, parent, label_key, from_, to, initial, command):
        block = ctk.CTkFrame(parent, fg_color="transparent")
        block.pack(fill="x", padx=16, pady=(8, 4))
        header = ctk.CTkFrame(block, fg_color="transparent")
        header.pack(fill="x")
        lbl = ctk.CTkLabel(header, text=self._txt(label_key), anchor="w")
        lbl.pack(side="left")
        self._label_widgets[label_key] = lbl
        value_label = ctk.CTkLabel(header, text=f"{initial:.1f}", width=60, anchor="e")
        value_label.pack(side="right")

        def on_slide(value: float) -> None:
            value_label.configure(text=f"{value:.1f}")
            command(value)

        slider = ctk.CTkSlider(block, from_=from_, to=to, command=on_slide)
        slider.set(initial)
        slider.pack(fill="x", pady=(4, 0))
        on_slide(initial)
        return slider

    def _set_entry(self, entry: ctk.CTkEntry, value: str) -> None:
        entry.delete(0, "end")
        entry.insert(0, value)

    def _read_config_from_entries(self) -> None:
        self.config.host = self._host_entry.get().strip() or DEFAULT_HOST
        try:
            self.config.port = int(self._port_entry.get().strip())
        except ValueError:
            self.config.port = DEFAULT_PORT
        self.config.device_name = self._name_entry.get().strip() or "Plant 1"
        self.config.username = self._user_entry.get().strip()
        self.config.password = self._pass_entry.get()

    def _apply_config_to_entries(self) -> None:
        self._set_entry(self._host_entry, self.config.host)
        self._set_entry(self._port_entry, str(self.config.port))
        self._set_entry(self._name_entry, self.config.device_name)
        self._set_entry(self._user_entry, self.config.username)
        self._set_entry(self._pass_entry, self.config.password)

    def _export_config(self) -> None:
        if self.controller.running:
            messagebox.showwarning(
                self._txt("emulator_title"), self._txt("export_disconnect")
            )
            return
        self._read_config_from_entries()
        path = filedialog.asksaveasfilename(
            title=self._txt("export_dialog_title"),
            defaultextension=".json",
            filetypes=[("JSON", "*.json")],
            initialfile="emulator-config.json",
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(self.config.to_dict(), fh, indent=2, ensure_ascii=False)
            logger.info("Config exported to %s", path)
        except OSError as exc:
            messagebox.showerror(
                self._txt("error_title"), self._txt("save_error", error=exc)
            )

    def _import_config(self) -> None:
        if self.controller.running:
            messagebox.showwarning(
                self._txt("emulator_title"), self._txt("import_disconnect")
            )
            return
        path = filedialog.askopenfilename(
            title=self._txt("import_dialog_title"),
            filetypes=[("JSON", "*.json"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
            self.config = EmulatorConfig.from_dict(data)
            self._apply_config_to_entries()
            if self._lang_btn is not None:
                self._lang_btn.configure(text="EN" if self._loc() == "en" else "UK")
            self._apply_locale_ui()
            logger.info("Config loaded from %s", path)
        except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
            messagebox.showerror(
                self._txt("error_title"), self._txt("invalid_config", error=exc)
            )

    def _toggle_connection(self) -> None:
        if self.controller.running:
            self.controller.stop()
            self._connect_btn.configure(text=self._txt("connect"))
            return
        self._read_config_from_entries()
        self.controller.start()
        self._connect_btn.configure(text=self._txt("disconnect"))

    def _toggle_failure(self) -> None:
        self.env.failure_active = not self.env.failure_active
        if self.env.failure_active:
            self._failure_btn.configure(text=self._txt("failure_active"))
        else:
            self._failure_btn.configure(text=self._txt("simulate_failure"))

    def _on_decay_change(self, value: float) -> None:
        spread = 0.4
        self.env.moisture_decay_min = max(0.05, value - spread / 2)
        self.env.moisture_decay_max = value + spread / 2

    def _on_light_change(self, value: float) -> None:
        self.env.max_light_lux = value

    def _on_uv_change(self, value: float) -> None:
        self.env.max_uv = value

    def _on_cycle_change(self, value: float) -> None:
        self.env.cycle_duration = value

    def _on_interval_change(self, value: float) -> None:
        self.env.telemetry_interval = value

    def _refresh(self) -> None:
        data = self.env.telemetry()
        if self.env.failure_active:
            fault = self._txt("fault")
            self._moisture_label.configure(text=fault, text_color="#f87171")
            self._light_label.configure(text=fault, text_color="#f87171")
            self._uv_label.configure(text=fault, text_color="#f87171")
        else:
            self._moisture_label.configure(
                text=f"{data['moisture']:.1f} %", text_color="white"
            )
            self._light_label.configure(
                text=f"{data['light']:.1f} lux", text_color="white"
            )
            self._uv_label.configure(text=f"{data['uv']:.2f}", text_color="white")

        self._pump_label.configure(
            text=self._txt("on") if self.env.pump_on else self._txt("off"),
            text_color="#4ade80" if self.env.pump_on else "gray60",
        )
        lamp_on = self.env.lamp_brightness > 0
        self._lamp_label.configure(
            text=f"{self.env.lamp_brightness:.0f} lux" if lamp_on else self._txt("off"),
            text_color="#fbbf24" if lamp_on else "gray60",
        )
        uv_on = self.env.uv_lamp_percent > 0
        self._uv_lamp_label.configure(
            text=f"{self.env.uv_lamp_percent:.0f}%" if uv_on else self._txt("off"),
            text_color="#c4b5fd" if uv_on else "gray60",
        )

        status = (
            self._txt("connected")
            if self.connection.connected
            else self._txt(self.connection.status_key)
        )
        self._status_label.configure(
            text=status,
            text_color="#4ade80" if self.connection.connected else "#f87171",
        )

    def _schedule_ui_refresh(self) -> None:
        self._refresh()
        self.after(400, self._schedule_ui_refresh)

def run_gui() -> None:
    app = EmulatorApp()
    app.mainloop()

if __name__ == "__main__":
    try:
        run_gui()
    except KeyboardInterrupt:
        logger.info("Emulator stopped.")
        sys.exit(0)
