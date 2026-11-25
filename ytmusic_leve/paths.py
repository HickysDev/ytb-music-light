"""Pastas de dados do usuário."""
import os
from pathlib import Path


def data_dir() -> Path:
    base = os.environ.get("YTML_DATA_DIR") or os.path.join(
        os.environ.get("APPDATA", str(Path.home())), "ytmusic-leve")
    p = Path(base)
    p.mkdir(parents=True, exist_ok=True)
    return p


def sub_dir(name: str) -> Path:
    p = data_dir() / name
    p.mkdir(parents=True, exist_ok=True)
    return p
