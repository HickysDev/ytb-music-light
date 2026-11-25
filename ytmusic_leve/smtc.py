"""Controles de mídia do Windows (overlay de volume, teclas de mídia, tela de bloqueio).

Usa um Windows.Media.Playback.MediaPlayer "vazio" (command_manager desligado) só para obter um
SystemMediaTransportControls ligado ao processo. As referências ficam vivas durante todo o app;
os eventos chegam de threads do WinRT e são repassados à UI por signal (queued).
"""
from __future__ import annotations

import datetime as dt
import logging

from PySide6.QtCore import QObject, Signal

log = logging.getLogger(__name__)


class NullSmtc(QObject):
    button = Signal(str)       # play | pause | next | previous | stop
    seek_requested = Signal(int)  # ms

    available = False

    def set_metadata(self, title: str, artist: str, album: str, thumb_url: str | None):
        pass

    def set_status(self, state: str):
        pass

    def set_timeline(self, pos_ms: int, dur_ms: int):
        pass

    def set_nav(self, can_prev: bool, can_next: bool):
        pass

    def close(self):
        pass

    def release(self):
        pass


class Smtc(NullSmtc):
    available = True

    def __init__(self, parent=None):
        super().__init__(parent)
        from winrt.windows.media import (MediaPlaybackStatus, MediaPlaybackType,
                                         SystemMediaTransportControlsButton,
                                         SystemMediaTransportControlsTimelineProperties)
        from winrt.windows.media.playback import MediaPlayer
        self._Status = MediaPlaybackStatus
        self._Timeline = SystemMediaTransportControlsTimelineProperties
        self._Btn = SystemMediaTransportControlsButton
        self._mp = MediaPlayer()
        self._mp.command_manager.is_enabled = False
        s = self._s = self._mp.system_media_transport_controls
        s.is_enabled = True
        s.is_play_enabled = True
        s.is_pause_enabled = True
        s.is_stop_enabled = True
        s.is_next_enabled = True
        s.is_previous_enabled = True
        self._du = s.display_updater
        self._du.type = MediaPlaybackType.MUSIC
        self._tok_btn = s.add_button_pressed(self._on_button)
        self._tok_seek = s.add_playback_position_change_requested(self._on_seek)
        self._closed = False

    # eventos (thread do WinRT)
    def _on_button(self, sender, args):
        try:
            B = self._Btn
            name = {B.PLAY: "play", B.PAUSE: "pause", B.NEXT: "next", B.PREVIOUS: "previous",
                    B.STOP: "stop"}.get(args.button)
            if name:
                self.button.emit(name)
        except Exception:  # noqa: BLE001
            log.exception("smtc button")

    def _on_seek(self, sender, args):
        try:
            self.seek_requested.emit(int(args.requested_playback_position.total_seconds() * 1000))
        except Exception:  # noqa: BLE001
            log.exception("smtc seek")

    # atualizações (thread da UI)
    def set_metadata(self, title, artist, album, thumb_url):
        if self._closed:
            return
        try:
            mp = self._du.music_properties
            mp.title = title or ""
            mp.artist = artist or ""
            mp.album_title = album or ""
            if thumb_url:
                from winrt.windows.foundation import Uri
                from winrt.windows.storage.streams import RandomAccessStreamReference
                self._du.thumbnail = RandomAccessStreamReference.create_from_uri(Uri(thumb_url))
            else:
                self._du.thumbnail = None
            self._du.update()
        except Exception:  # noqa: BLE001
            log.exception("smtc metadata")

    def set_status(self, state):
        if self._closed:
            return
        S = self._Status
        try:
            self._s.playback_status = {"playing": S.PLAYING, "paused": S.PAUSED, "loading": S.CHANGING,
                                       "idle": S.STOPPED}.get(state, S.STOPPED)
        except Exception:  # noqa: BLE001
            log.exception("smtc status")

    def set_timeline(self, pos_ms, dur_ms):
        if self._closed:
            return
        try:
            tl = self._Timeline()
            tl.start_time = dt.timedelta(0)
            tl.min_seek_time = dt.timedelta(0)
            end = dt.timedelta(milliseconds=max(0, dur_ms))
            tl.end_time = end
            tl.max_seek_time = end
            tl.position = dt.timedelta(milliseconds=max(0, min(pos_ms, dur_ms or pos_ms)))
            self._s.update_timeline_properties(tl)
        except Exception:  # noqa: BLE001
            log.exception("smtc timeline")

    def set_nav(self, can_prev, can_next):
        if self._closed:
            return
        try:
            self._s.is_previous_enabled = bool(can_prev)
            self._s.is_next_enabled = bool(can_next)
        except Exception:  # noqa: BLE001
            pass

    def release(self):
        """Solta as referências COM/WinRT no thread da UI, antes do encerramento do processo."""
        self._du = None
        self._s = None
        self._mp = None

    def close(self):
        if self._closed:
            return
        self._closed = True
        try:
            self._s.remove_button_pressed(self._tok_btn)
            self._s.remove_playback_position_change_requested(self._tok_seek)
            self._s.playback_status = self._Status.CLOSED
            self._s.is_enabled = False
        except Exception:  # noqa: BLE001
            log.exception("smtc close")


def create(parent=None) -> NullSmtc:
    try:
        return Smtc(parent)
    except Exception:  # noqa: BLE001
        log.exception("controles de mídia do Windows indisponíveis")
        return NullSmtc(parent)
