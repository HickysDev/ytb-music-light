"""Lançador usado pelo "Iniciar com o Windows": começa só na bandeja."""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
if "--hidden" not in sys.argv:
    sys.argv.append("--hidden")

from ytmusic_leve.app import main  # noqa: E402

main()
