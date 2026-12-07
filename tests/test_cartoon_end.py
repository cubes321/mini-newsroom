"""The end card's sound (2026-12-07): the last scene's bed runs on under the card and fades away, instead of the
film stopping dead at its last cut."""
from __future__ import annotations

import numpy as np
import soundfile as sf

from entertainment import cartoons


def test_the_end_card_carries_the_bed_on_and_fades_it_out(monkeypatch, tmp_path):
    monkeypatch.setattr(cartoons, "ROOT", tmp_path)
    series = cartoons.SERIES["skirting"]
    sr = cartoons.TRACK_SR
    # A score that rises steadily, so the sample where a slice starts says where in the score it is.
    ramp = (np.arange(sr * 20) / (sr * 20)).astype(np.float32) * 0.2
    (tmp_path / series.id / "sound").mkdir(parents=True)
    sf.write(tmp_path / series.id / "sound" / "score.wav", np.stack([ramp, ramp], 1), sr)
    folder = tmp_path / series.id / "ep"
    folder.mkdir()
    scene = cartoons.Scene(place="nowhere", summary="Quiet.", shots=[{"at": 0, "action": "a"}], sounds="", seconds=3.0)
    ep = cartoons.Episode(title="An Ending", logline="It ends.", scenes=[scene, scene])
    for i in (1, 2):
        cartoons.record(series, scene, folder, i, cartoons._start(ep, i, folder))

    path = cartoons.end_track(series, ep, folder)
    last, _ = sf.read(folder / "scene02.dialogue.wav", dtype="float32")
    tail, got = sf.read(path, dtype="float32")
    assert got == sr and abs(len(tail) / sr - cartoons.END_S) < 0.01
    # Seamless: the card starts where the last scene's bed left off (past the 5 ms anti-click ramps).
    k = int(0.006 * sr)
    assert abs(float(tail[k, 0]) - float(last[-k, 0])) < 0.002
    # Held, then faded to silence.
    hold = int(cartoons.END_HOLD_S * sr * 0.9)
    assert abs(float(tail[hold, 0]) - float(tail[k, 0])) < 0.002
    assert abs(float(tail[-1, 0])) < 1e-4 and float(np.abs(tail[-int(0.2 * sr):]).max()) < 0.01 * float(np.abs(tail[k]).max()) + 1e-3


def test_no_bed_means_no_end_track(monkeypatch, tmp_path):
    monkeypatch.setattr(cartoons, "ROOT", tmp_path)
    series = cartoons.SERIES["skirting"]
    folder = tmp_path / series.id / "ep"
    folder.mkdir(parents=True)
    scene = cartoons.Scene(place="nowhere", summary="Quiet.", shots=[{"at": 0, "action": "a"}], sounds="", seconds=3.0)
    ep = cartoons.Episode(title="An Ending", logline="It ends.", scenes=[scene, scene])
    assert cartoons.end_track(series, ep, folder) is None and not (folder / "end.wav").exists()
