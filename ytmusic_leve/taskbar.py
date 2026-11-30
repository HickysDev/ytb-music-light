"""Barra de tarefas do Windows: ao FIXAR a janela em execução, o atalho criado precisa saber abrir o app.

Sem isto o Windows fixa o "pythonw.exe" pelado: aparece o ícone do Python e o clique não abre o app (falta o
`-m ytmusic_leve`). Aqui a janela recebe as propriedades de "relançamento" (comando, ícone e nome) e o mesmo
AppUserModelID do processo, e o Windows usa isso ao fixar.
"""
from __future__ import annotations

import ctypes
import logging
import os
import sys
from ctypes import wintypes as wt
from pathlib import Path

log = logging.getLogger(__name__)

APP_ID = "YouTubeMusicLeve.App"
NAME = "YouTube Music Light"
_FMTID = "{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}"   # System.AppUserModel.*
PID_RELAUNCH_COMMAND, PID_RELAUNCH_ICON, PID_RELAUNCH_NAME, PID_ID = 2, 3, 4, 5


class _GUID(ctypes.Structure):
    _fields_ = [("Data1", wt.DWORD), ("Data2", wt.WORD), ("Data3", wt.WORD), ("Data4", ctypes.c_ubyte * 8)]

    @classmethod
    def parse(cls, text: str) -> "_GUID":
        g = cls()
        ole32 = ctypes.windll.ole32
        ole32.CLSIDFromString.argtypes = [wt.LPCWSTR, ctypes.POINTER(_GUID)]
        ole32.CLSIDFromString(text, ctypes.byref(g))
        return g


class _PropKey(ctypes.Structure):
    _fields_ = [("fmtid", _GUID), ("pid", wt.DWORD)]


class _PropVariant(ctypes.Structure):
    _fields_ = [("data", ctypes.c_ubyte * 24)]       # sizeof(PROPVARIANT) em 64 bits


VT_LPWSTR = 31


def _string_variant(ole32, text: str) -> _PropVariant:
    """PROPVARIANT do tipo VT_LPWSTR (a string fica em memória do COM; PropVariantClear libera)."""
    raw = (text + chr(0)).encode("utf-16-le")
    mem = ole32.CoTaskMemAlloc(len(raw))
    ctypes.memmove(mem, raw, len(raw))
    pv = _PropVariant()
    pv.data[0:2] = list(VT_LPWSTR.to_bytes(2, "little"))
    pv.data[8:16] = list(int(mem).to_bytes(8, "little"))
    return pv


def relaunch_command() -> str:
    """Linha de comando que reabre o app (a janela normal, sem --hidden), de qualquer pasta."""
    if getattr(sys, "frozen", False):  # executável (PyInstaller)
        return f'"{sys.executable}"'
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")
    exe = pyw if pyw.exists() else exe
    root = str(Path(__file__).resolve().parents[1])
    code = f"import os,sys;os.chdir(r'{root}');sys.path.insert(0,r'{root}');from ytmusic_leve.app import main;main()"
    return f'"{exe}" -c "{code}"'


def icon_resource() -> str:
    return f"{Path(__file__).resolve().parents[1] / 'assets' / 'app.ico'},0"


def set_window_properties(hwnd: int, props: dict[int, str] | None = None) -> bool:
    """Grava as propriedades na janela (hwnd). Falha em silêncio fora do Windows. Devolve se deu certo."""
    if os.name != "nt":
        return False
    props = props or {PID_ID: APP_ID, PID_RELAUNCH_COMMAND: relaunch_command(), PID_RELAUNCH_ICON: icon_resource(),
                      PID_RELAUNCH_NAME: NAME}
    try:
        shell32, ole32 = ctypes.windll.shell32, ctypes.windll.ole32
        iid = _GUID.parse("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}")   # IID_IPropertyStore
        store = ctypes.c_void_p()
        shell32.SHGetPropertyStoreForWindow.argtypes = [wt.HWND, ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p)]
        hr = shell32.SHGetPropertyStoreForWindow(hwnd, ctypes.byref(iid), ctypes.byref(store))
        if hr != 0 or not store:
            log.warning("SHGetPropertyStoreForWindow falhou: 0x%08X", hr & 0xFFFFFFFF)
            return False
        vtbl = ctypes.cast(store, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        set_value = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(_PropKey),
                                       ctypes.POINTER(_PropVariant))(vtbl[6])
        commit = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(vtbl[7])
        release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])
        ole32.PropVariantClear.argtypes = [ctypes.POINTER(_PropVariant)]
        ole32.CoTaskMemAlloc.restype = ctypes.c_void_p
        ole32.CoTaskMemAlloc.argtypes = [ctypes.c_size_t]
        fmtid = _GUID.parse(_FMTID)
        ok = True
        for pid, text in props.items():
            pv = _string_variant(ole32, text)
            key = _PropKey(fmtid, pid)
            hr = set_value(store, ctypes.byref(key), ctypes.byref(pv))
            ole32.PropVariantClear(ctypes.byref(pv))
            if hr != 0:
                log.info("SetValue(%d) falhou: 0x%08X", pid, hr & 0xFFFFFFFF)
                ok = False
        commit(store)
        release(store)
        return ok
    except (AttributeError, OSError) as e:
        log.info("propriedades da janela na barra de tarefas: %s", e)
        return False
