"""Credenciais da conta: guardadas cifradas com DPAPI (só o usuário do Windows consegue ler).

Formato guardado: {"headers": {...cabeçalhos browser-auth do ytmusicapi...}, "cookies": [...]}.
Os cookies dão acesso à sessão Google inteira: nunca vão para log nem para mensagens de erro.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import logging

from .paths import data_dir

log = logging.getLogger(__name__)
AUTH_FILE_NAME = "auth.bin"
ORIGIN = "https://music.youtube.com"
LOGIN_PREFIX = "YTML-AUTH:"
CHROME_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
             "Chrome/142.0.0.0 Safari/537.36")


class _Blob(ctypes.Structure):
    _fields_ = [("cbData", wt.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _blob(data: bytes) -> _Blob:
    buf = ctypes.create_string_buffer(data, len(data))
    b = _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    b._buf = buf  # mantém o buffer vivo
    return b


def _crypt(data: bytes, protect: bool) -> bytes:
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    src, out = _blob(data), _Blob()
    fn = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
    ok = fn(ctypes.byref(src), None, None, None, None, 0x1, ctypes.byref(out))  # UI_FORBIDDEN
    if not ok:
        raise OSError("DPAPI falhou")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        kernel32.LocalFree(out.pbData)


def protect(data: bytes) -> bytes:
    return _crypt(data, True)


def unprotect(data: bytes) -> bytes:
    return _crypt(data, False)


# ------------------------------------------------------------------ persistência


def save(auth: dict):
    (data_dir() / AUTH_FILE_NAME).write_bytes(protect(json.dumps(auth).encode("utf-8")))


def load() -> dict | None:
    p = data_dir() / AUTH_FILE_NAME
    if not p.exists():
        return None
    try:
        auth = json.loads(unprotect(p.read_bytes()).decode("utf-8"))
        return auth if isinstance(auth, dict) and isinstance(auth.get("headers"), dict) else None
    except Exception:  # noqa: BLE001 - arquivo corrompido ou de outro usuário
        log.warning("credenciais salvas ilegíveis; ignorando")
        return None


def clear():
    p = data_dir() / AUTH_FILE_NAME
    if p.exists():
        p.unlink()


# ------------------------------------------------------------------ montagem dos cabeçalhos


def headers_from_cookies(cookies: list[dict], user_agent: str = CHROME_UA, authuser: str = "0") -> dict:
    """Cabeçalhos no formato browser-auth do ytmusicapi a partir dos cookies do .youtube.com."""
    yt = {}
    for c in cookies:
        dom = (c.get("domain") or "").lstrip(".")
        if dom == "youtube.com" or dom.endswith(".youtube.com"):
            # cookie de domínio mais específico prevalece (music.youtube.com sobre youtube.com)
            if c["name"] not in yt or dom != "youtube.com":
                yt[c["name"]] = c["value"]
    if "__Secure-3PAPISID" not in yt and "SAPISID" not in yt:
        raise ValueError("login incompleto: cookie de sessão do YouTube ausente")
    if "__Secure-3PAPISID" not in yt:
        yt["__Secure-3PAPISID"] = yt["SAPISID"]
    cookie = "; ".join(f"{k}={v}" for k, v in yt.items())
    return {
        "user-agent": user_agent,
        "accept": "*/*",
        "accept-language": "pt-BR,pt;q=0.9,en;q=0.8",
        "content-type": "application/json",
        "x-goog-authuser": str(authuser),
        "x-origin": ORIGIN,
        "origin": ORIGIN,
        "authorization": "SAPISIDHASH 0_0",  # o ytmusicapi recalcula a cada requisição
        "cookie": cookie,
    }


def headers_from_raw(text: str) -> dict:
    """Plano B: cabeçalhos colados das ferramentas de desenvolvedor do navegador."""
    from ytmusicapi import setup_browser
    return json.loads(setup_browser(filepath=None, headers_raw=text))


def parse_login_line(line: str) -> dict | None:
    """Lê a linha `YTML-AUTH:<json>` emitida pelo subprocesso de login."""
    line = line.strip()
    if not line.startswith(LOGIN_PREFIX):
        return None
    try:
        data = json.loads(line[len(LOGIN_PREFIX):])
    except ValueError:
        return None
    return data if isinstance(data, dict) and isinstance(data.get("cookies"), list) else None
