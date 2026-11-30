"""Fixar na barra de tarefas: o comando de relançamento tem de abrir o app (e com o ícone certo)."""
import os
import sys

import pytest

from ytmusic_leve import taskbar


def test_relaunch_command_opens_the_app_from_anywhere():
    cmd = taskbar.relaunch_command()
    assert cmd.startswith('"') and "pythonw.exe" in cmd.lower() or sys.executable.lower() in cmd.lower()
    assert "from ytmusic_leve.app import main;main()" in cmd and "--hidden" not in cmd
    assert "os.chdir(" in cmd                          # funciona de qualquer pasta (o atalho fixado não tem pasta)
    assert taskbar.icon_resource().endswith("app.ico,0") and os.path.exists(taskbar.icon_resource()[:-2])


@pytest.mark.skipif(os.name != "nt" or os.environ.get("QT_QPA_PLATFORM") == "offscreen",
                    reason="precisa de janela real do Windows (rodado à mão com QT_QPA_PLATFORM=windows)")
def test_window_properties_are_written_and_readable(qtbot):
    import ctypes
    from ctypes import wintypes as wt

    from PySide6.QtWidgets import QWidget
    w = QWidget()
    qtbot.addWidget(w)
    w.show()
    assert taskbar.set_window_properties(int(w.winId()))
    iid = taskbar._GUID.parse("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}")
    store = ctypes.c_void_p()
    ctypes.windll.shell32.SHGetPropertyStoreForWindow.argtypes = [wt.HWND, ctypes.POINTER(taskbar._GUID),
                                                                  ctypes.POINTER(ctypes.c_void_p)]
    ctypes.windll.shell32.SHGetPropertyStoreForWindow(int(w.winId()), ctypes.byref(iid), ctypes.byref(store))
    vtbl = ctypes.cast(store, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    get = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(taskbar._PropKey),
                             ctypes.POINTER(taskbar._PropVariant))(vtbl[5])
    fmt = taskbar._GUID.parse(taskbar._FMTID)

    def read(pid):
        pv = taskbar._PropVariant()
        get(store, ctypes.byref(taskbar._PropKey(fmt, pid)), ctypes.byref(pv))
        return ctypes.wstring_at(int.from_bytes(bytes(pv.data[8:16]), "little"))
    assert read(taskbar.PID_RELAUNCH_COMMAND) == taskbar.relaunch_command()
    assert read(taskbar.PID_RELAUNCH_NAME) == taskbar.NAME and read(taskbar.PID_ID) == taskbar.APP_ID
