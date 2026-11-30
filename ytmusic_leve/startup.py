"""Iniciar com o Windows (HKCU\\...\\Run). O estado mostrado é sempre lido do registro."""
from __future__ import annotations

import sys
import winreg
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE = "YouTubeMusicLeve"
LAUNCHER = Path(__file__).resolve().parents[1] / "ytmusic_leve_launcher.pyw"


def command() -> str:
    if getattr(sys, "frozen", False):  # executável (PyInstaller): abre direto, só na bandeja
        return f'"{sys.executable}" --hidden'
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe") if exe.name.lower() == "python.exe" else exe
    return f'"{pythonw}" "{LAUNCHER}"'


def state(key: str | None = None) -> str:
    """'on' (aponta para este lançador), 'stale' (valor de outra pasta/venv) ou 'off'."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key or RUN_KEY) as k:
            val = winreg.QueryValueEx(k, VALUE)[0]
    except OSError:
        return "off"
    return "on" if val == command() else "stale"


def enable(key: str | None = None):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key or RUN_KEY) as k:
        winreg.SetValueEx(k, VALUE, 0, winreg.REG_SZ, command())


def disable(key: str | None = None):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key or RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, VALUE)
    except OSError:
        pass
