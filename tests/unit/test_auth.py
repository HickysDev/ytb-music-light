import json

import pytest

from ytmusic_leve import auth


def test_dpapi_roundtrip_and_file_is_encrypted():
    data = {"headers": {"cookie": "SAPISID=segredo123"}, "cookies": []}
    auth.save(data)
    raw = (auth.data_dir() / auth.AUTH_FILE_NAME).read_bytes()
    assert b"segredo123" not in raw
    assert auth.load() == data
    auth.clear()
    assert auth.load() is None


def test_corrupted_file_is_ignored():
    (auth.data_dir() / auth.AUTH_FILE_NAME).write_bytes(b"lixo")
    assert auth.load() is None
    auth.clear()


COOKIES = [
    {"name": "SAPISID", "value": "abc", "domain": ".youtube.com"},
    {"name": "__Secure-3PAPISID", "value": "xyz", "domain": ".youtube.com"},
    {"name": "SID", "value": "s1", "domain": ".google.com"},  # não vai para o YouTube
    {"name": "PREF", "value": "p", "domain": "music.youtube.com"},
]


def test_headers_from_cookies():
    h = auth.headers_from_cookies(COOKIES)
    assert "__Secure-3PAPISID=xyz" in h["cookie"] and "PREF=p" in h["cookie"]
    assert "SID=s1" not in h["cookie"]
    assert h["x-goog-authuser"] == "0" and "SAPISIDHASH" in h["authorization"]


def test_headers_without_session_raise():
    with pytest.raises(ValueError):
        auth.headers_from_cookies([{"name": "PREF", "value": "p", "domain": ".youtube.com"}])


def test_ytmusicapi_accepts_headers_as_browser_auth():
    from ytmusicapi import YTMusic
    from ytmusicapi.auth.types import AuthType
    yt = YTMusic(auth=auth.headers_from_cookies(COOKIES))
    assert yt.auth_type == AuthType.BROWSER


def test_parse_login_line():
    payload = {"cookies": COOKIES, "user_agent": "UA"}
    line = auth.LOGIN_PREFIX + json.dumps(payload)
    assert auth.parse_login_line(line)["user_agent"] == "UA"
    assert auth.parse_login_line("qt.webengine: algum aviso") is None
    assert auth.parse_login_line(auth.LOGIN_PREFIX + "{quebrado") is None
    assert auth.parse_login_line(auth.LOGIN_PREFIX + '{"sem":"cookies"}') is None
