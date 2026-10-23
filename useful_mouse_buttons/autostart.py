from __future__ import annotations

import os
import subprocess
import sys
import winreg
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "UsefulMouseButtons"


def build_command(
    executable: str | Path | None = None,
    script: str | Path | None = None,
    frozen: bool | None = None,
) -> str:
    is_frozen = (
        bool(getattr(sys, "frozen", False))
        if frozen is None
        else frozen
    )
    executable_path = Path(executable or sys.executable)
    if is_frozen:
        parts = [str(executable_path), "--background"]
    else:
        pythonw = executable_path.with_name("pythonw.exe")
        runner = pythonw if pythonw.exists() else executable_path
        script_path = (
            Path(script)
            if script is not None
            else Path(__file__).resolve().parent.parent / "app.py"
        )
        parts = [str(runner), str(script_path), "--background"]
    return subprocess.list2cmdline(parts)


def is_enabled() -> bool:
    _ensure_windows()
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            RUN_KEY,
            0,
            winreg.KEY_READ,
        ) as key:
            winreg.QueryValueEx(key, VALUE_NAME)
            return True
    except FileNotFoundError:
        return False
    except OSError:
        return False


def set_enabled(enabled: bool) -> None:
    _ensure_windows()
    if enabled:
        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER,
            RUN_KEY,
            0,
            winreg.KEY_SET_VALUE,
        ) as key:
            winreg.SetValueEx(
                key,
                VALUE_NAME,
                0,
                winreg.REG_SZ,
                build_command(),
            )
        return
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            RUN_KEY,
            0,
            winreg.KEY_SET_VALUE,
        ) as key:
            winreg.DeleteValue(key, VALUE_NAME)
    except FileNotFoundError:
        return


def _ensure_windows() -> None:
    if os.name != "nt":
        raise RuntimeError(
            "El inicio automático solo está disponible en Windows"
        )
