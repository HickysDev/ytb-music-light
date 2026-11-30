"""Espectro para as barras da tela cheia: a FFT acha a frequência certa e o objeto não quebra sem player Qt."""
import math

from ytmusic_leve import spectrum as sp


def sine(hz, rate=48000):
    eff = rate / sp.DECIM
    return [math.sin(2 * math.pi * hz * i / eff) for i in range(sp.WIN)]


def test_sine_lands_in_matching_band():
    s = sp.Spectrum(object())
    s._edges, s._edges_rate = sp.band_edges(48000), 48000
    for hz in (100, 1000, 4000):
        lv = s.analyze(sine(hz))
        top = max(range(sp.N_BANDS), key=lv.__getitem__)
        centre = sp.F_LOW * (sp.F_HIGH / sp.F_LOW) ** ((top + 0.5) / sp.N_BANDS)
        assert abs(math.log(centre / hz)) < 0.25, (hz, top, centre)
        assert len(lv) == sp.N_BANDS and max(lv) <= 1.0


def test_silence_stays_flat_and_fake_backend_is_ignored():
    s = sp.Spectrum(object())          # backend de teste: sem player Qt -> nada a ligar
    s.enable(True)
    s.enable(False)
    s._edges, s._edges_rate = sp.band_edges(48000), 48000
    assert max(s.analyze([0.0] * sp.WIN)) < 0.2
