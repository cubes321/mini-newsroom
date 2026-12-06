"""The sound of the place on screen (newsroom/ambience.py): which loop each picture calls for, the fader, and
that the loops on air are there and wrap round without a step."""
from types import SimpleNamespace

import numpy as np
import pytest

from newsroom import ambience, locations
from newsroom.player import View


def test_every_backdrop_is_a_real_place_with_a_loop():
    ids = {loc.id for loc in locations.LOCATIONS}
    assert set(ambience.BACKDROPS) <= ids
    assert set(ambience.BACKDROPS.values()) <= set(ambience.PLACES)
    outside = {loc.id for loc in locations.LOCATIONS if loc.kind != "studio"}
    assert outside <= set(ambience.BACKDROPS), outside - set(ambience.BACKDROPS)   # a new place needs its sound


@pytest.mark.parametrize("view, want", [
    (View(mode="field", backdrop="fish_quay"), "harbour"),
    (View(mode="field", backdrop="tea_room"), "cafe"),
    (View(mode="special", backdrop="lighthouse"), "coast_road"),
    (View(mode="field", backdrop=None), None),
    (View(mode="studio", shot="wall", backdrop="harbour"), None),       # the wall's picture of it: the studio is dry
    (View(mode="studio", set="interview", show="chamber"), "chamber"),
    (View(mode="studio", set="interview", show="late"), None),
    (View(mode="studio", set="interview", set_id="pub"), "pub"),        # a drama's scene in the pub
    (View(mode="studio", set="interview", set_id="studio_late"), None),
    (View(mode="bumper", backdrop="harbour"), None),
    (View(mode="film"), None),
])
def test_place_for(view, want):
    assert ambience.place_for(view) == want


def test_fader_fades_in_out_and_keeps_a_loop_it_comes_back_to():
    f = ambience.Fader()
    assert f.step("harbour", 0.1) is True and f.place == "harbour" and f.level == 0.0
    for _ in range(20):
        f.step("harbour", 0.1)
    assert f.level == 1.0
    f.step(None, 0.3)
    assert f.place == "harbour" and 0 < f.level < 1
    assert f.step("harbour", 0.1) is False          # back before it was down: the same loop carries on
    for _ in range(20):
        f.step(None, 0.1)
    assert f.level == 0.0 and f.place == "harbour"  # down, but still running, silent
    assert f.step("harbour", 0.1) is False and f.level > 0
    for _ in range(20):
        f.step("harbour", 0.1)
    assert f.step("pub", 0.1) is False              # another place: down first...
    for _ in range(10):
        started = f.step("pub", 0.1)
        if started:
            break
    assert started and f.place == "pub" and f.level == 0.0     # ...then the new loop, from silence


def test_gain_puts_the_loop_its_dB_under_a_line():
    rms = 0.05
    g = ambience.gain("harbour", rms)
    assert 20 * np.log10(g * rms / ambience.VOICE_RMS) == pytest.approx(ambience.PLACES["harbour"][1])


def test_an_event_past_the_end_wraps_round():
    buf = np.zeros((100, 2))
    ambience._add(buf, np.ones(10), 95)
    assert buf[95:, 0].all() and buf[:5, 0].all() and not buf[5:95].any()


@pytest.mark.parametrize("place", sorted({p.stem for p in ambience.DIR.glob("*.ogg")}))
def test_installed_loops_are_whole_and_seamless(place):
    sf = pytest.importorskip("soundfile")
    a, sr = sf.read(ambience.path(place), dtype="float32", always_2d=True)
    assert place in ambience.PLACES
    assert sr == ambience.SR and a.shape == (ambience.N, 2)
    step = np.median(np.abs(np.diff(a[:, 0])))
    assert abs(a[0, 0] - a[-1, 0]) < 6 * step + 1e-3


def test_the_three_approved_loops_are_installed():
    for place in ("harbour", "coast_road", "pub"):
        assert ambience.path(place).exists(), place


def test_held_or_not_installed_is_silence(monkeypatch):
    from newsroom.player import Player

    p = Player.__new__(Player)              # just the ambience part: no buffer, world or pygame
    calls = []
    p._amb = SimpleNamespace(play=lambda s, loops: calls.append(("play", s)),
                             set_volume=lambda v: calls.append(("vol", v)))
    p._amb_fader, p._amb_sounds, p._amb_t, p._amb_want = ambience.Fader(), {"harbour": ("SND", 0.3)}, 0.0, None
    p.ambience(View(mode="field", backdrop="pub"))           # pub not loaded
    assert ("play", "SND") not in calls
    p.ambience(View(mode="field", backdrop="harbour"))
    assert ("play", "SND") in calls
    p.ambience(View(mode="field", backdrop="harbour", held=True))
    assert p._amb_want is None
