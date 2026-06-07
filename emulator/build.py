
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
DIST_NAME = "PlantMonitorEmulator"
ICON = PROJECT / "assets" / "icons" / "emulator.ico"

def build() -> None:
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
        "--collect-all",
        "customtkinter",
        "--hidden-import",
        "customtkinter",
        str(ROOT / "emulator.py"),
    ]

    print("Running:", " ".join(cmd))
    subprocess.check_call(cmd, cwd=ROOT)
    print(f"\nDone. Executable: {ROOT / 'dist' / (DIST_NAME + '.exe')}")

if __name__ == "__main__":
    build()
