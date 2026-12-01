"""Foto da playlist: preparo da imagem (recorte quadrado, limites do YouTube) e a seção "Foto" do diálogo."""
import pytest
from PySide6.QtGui import QColor, QImage

from ytmusic_leve.ui import dialogs


def make_img(tmp_path, w, h, name="a.png"):
    img = QImage(w, h, QImage.Format.Format_ARGB32)
    img.fill(QColor(10, 120, 200, 128))  # com transparência: o JPEG não pode quebrar
    p = tmp_path / name
    img.save(str(p))
    return str(p)


def decode(jpeg: bytes) -> QImage:
    img = QImage()
    assert img.loadFromData(jpeg)
    return img


def test_prepare_cover_crops_to_square(qtbot, tmp_path):
    out = decode(dialogs.prepare_cover(make_img(tmp_path, 900, 500)))
    assert out.width() == out.height() == 500


def test_prepare_cover_shrinks_big_images(qtbot, tmp_path):
    out = decode(dialogs.prepare_cover(make_img(tmp_path, 3000, 2400)))
    assert out.width() == out.height() == dialogs.COVER_MAX


def test_prepare_cover_is_jpeg(qtbot, tmp_path):
    assert dialogs.prepare_cover(make_img(tmp_path, 400, 400))[:3] == b"\xff\xd8\xff"


def test_prepare_cover_rejects_small_and_invalid(qtbot, tmp_path):
    with pytest.raises(ValueError, match="360"):
        dialogs.prepare_cover(make_img(tmp_path, 300, 800))
    bad = tmp_path / "x.png"
    bad.write_bytes(b"isto nao e uma imagem")
    with pytest.raises(ValueError, match="abrir"):
        dialogs.prepare_cover(str(bad))


def test_dialog_cover_section_only_when_asked(qtbot):
    new = dialogs.PlaylistDialog(None, "Nova playlist")
    qtbot.addWidget(new)
    assert not hasattr(new, "cover_view")
    d = dialogs.PlaylistDialog(None, "Editar playlist", "x", cover=True)
    qtbot.addWidget(d)
    assert d.cover_bytes is None and not d.cover_reset and hasattr(d, "cover_view")


def test_dialog_choose_and_reset(qtbot, tmp_path, monkeypatch):
    d = dialogs.PlaylistDialog(None, "Editar playlist", "x", cover=True)
    qtbot.addWidget(d)
    monkeypatch.setattr(dialogs.QFileDialog, "getOpenFileName",
                        staticmethod(lambda *a, **k: (make_img(tmp_path, 700, 700), "")))
    d.choose_cover()
    assert d.cover_bytes and not d.cover_reset and not d.cover_err.isVisibleTo(d)
    d.reset_cover()
    assert d.cover_bytes is None and d.cover_reset
    monkeypatch.setattr(dialogs.QFileDialog, "getOpenFileName",
                        staticmethod(lambda *a, **k: (make_img(tmp_path, 100, 100, "p.png"), "")))
    d.choose_cover()  # pequena demais: mostra o erro e mantém o estado anterior
    assert d.cover_err.isVisibleTo(d) and "360" in d.cover_err.text() and d.cover_reset
