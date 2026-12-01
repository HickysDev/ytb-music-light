"""Ponto de entrada do executável (PyInstaller)."""
import sys

if "--login" in sys.argv:  # subprocesso de login (no .exe não existe `python -m`)
    from ytmusic_leve.login import main
else:
    from ytmusic_leve.app import main

main()
