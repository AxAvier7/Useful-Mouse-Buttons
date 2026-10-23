from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "UsefulMouseButtons"
APP_DISPLAY_NAME = "Botones Extra del Mouse"


def app_data_dir() -> Path:
    base = os.environ.get("APPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Roaming"
    directory = root / APP_NAME
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def config_path() -> Path:
    return app_data_dir() / "config.json"


def runtime_path() -> Path:
    return app_data_dir() / "runtime.json"


def log_path() -> Path:
    return app_data_dir() / "app.log"


def resource_path(relative: str) -> Path:
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    else:
        base = Path(__file__).resolve().parent.parent
    return base / relative


def icon_path() -> Path:
    return resource_path(os.path.join("assets", "icon.ico"))
