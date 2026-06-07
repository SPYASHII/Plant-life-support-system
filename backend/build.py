
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
STATIC_SRC = PROJECT / "frontend" / "out"
STATIC_DST = ROOT / "build_static"
DIST_NAME = "PlantMonitorServer"
ICON = PROJECT / "assets" / "icons" / "server.ico"

def prepare_static_files() -> Path:
    if not STATIC_SRC.is_dir():
        raise SystemExit(
            f"Frontend build not found at {STATIC_SRC}\n"
            "Run: cd frontend && npm install && npm run build"
        )

    if STATIC_DST.exists():
        shutil.rmtree(STATIC_DST)
    shutil.copytree(STATIC_SRC, STATIC_DST)
    return STATIC_DST

def build() -> None:
    static_dir = prepare_static_files()

    if not ICON.is_file():
        raise SystemExit(
            f"Icon not found at {ICON}\n"
            "Run: python assets/icons/generate_icons.py"
        )

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--noconsole",
        "--icon",
        str(ICON),
        "--name",
        DIST_NAME,
        "--onefile",
        "--add-data",
        f"{static_dir}{os.pathsep}static",
        "--add-data",
        f"{ICON.resolve()}{os.pathsep}assets",
        "--hidden-import",
        "pystray",
        "--hidden-import",
        "PIL",
        "--hidden-import",
        "PIL._imaging",
        "--hidden-import",
        "PIL.ImageDraw",
        "--hidden-import",
        "jwt",
        "--hidden-import",
        "aiosqlite",
        "--hidden-import",
        "sqlalchemy.dialects.sqlite",
        "--collect-all",
        "pystray",
        "--collect-all",
        "sqlalchemy",
        str(ROOT / "main.py"),
    ]

    print("Running:", " ".join(cmd))
    subprocess.check_call(cmd, cwd=ROOT)
    print(f"\nDone. Executable: {ROOT / 'dist' / (DIST_NAME + '.exe')}")

if __name__ == "__main__":
    build()
