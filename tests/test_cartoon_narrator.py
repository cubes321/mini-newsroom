"""A cast member who is a voice with no body (Wild Wexley's narrator): the writer lets their lines play over any
shot, off screen, and never puts them in a picture; the recorder records them like anyone else."""
from __future__ import annotations

import numpy as np
import soundfile as sf

from entertainment import cartoons


def _script(*beats):
    return cartoons.Script(title="The Great Migration", logline="A snail goes to a party.", shots=[
        cartoons.Beat(place="the broken-slate path", on_screen=on, framing=framing, action="He glides on.",
                      line=cartoons.Said(who=who, words=words), sounds="birdsong")
        for on, framing, who, words in beats] + [
        cartoons.Beat(place="the compost heap", framing="wide on the heap", action="Nothing.", sounds="")] * 6)


def test_the_narrator_is_heard_over_a_shot_and_never_seen(monkeypatch):
    series = cartoons.SERIES["wexley"]
    seen_by_writer = {}

    def complete_json(task, model, system, user):
        seen_by_writer["user"], seen_by_writer["system"] = user, system
        return _script(
            (["clement"], "close-up of Clement", "narrator", "He must cross this vast distance."),
            (["clement", "narrator"], "medium on Clement, the narrator watching", "clement", "Three metres."),
            ([], "wide on the slates, the narrator's voice over", "narrator", "The open ground."),
        )

    monkeypatch.setattr(cartoons.llm, "complete_json", complete_json)
    ep = cartoons.write(series, n=9)
    assert "narrator: The Narrator, NEVER SEEN" in seen_by_writer["user"]
    assert "NEVER SEEN is the exception" in seen_by_writer["system"]
    over, clement, wide = ep.scenes[:3]
    # Her line is kept, marked off screen, and the shot shows only Clement.
    assert over.lines[0].who == "narrator" and over.lines[0].offscreen and over.on_screen == ["clement"]
    # Named in a shot's list or its framing, she is still not put in it.
    assert clement.on_screen == ["clement"] and not clement.lines[0].offscreen
    assert wide.on_screen == [] and wide.lines[0].offscreen
    # Nor does she get a picture in the render's references.
    assert [c.key for c in cartoons._seen(series, over)] == ["clement"]
    assert cartoons._seen(series, wide) == []


def test_an_offscreen_line_is_recorded_like_any_other(monkeypatch, tmp_path):
    monkeypatch.setattr(cartoons, "ROOT", tmp_path)
    series = cartoons.SERIES["wexley"]
    said = []

    def speak(series, who, words):
        said.append(who)
        return (0.3 * np.sin(np.arange(24000) / 24000 * 2 * np.pi * 220)).astype(np.float32)

    monkeypatch.setattr(cartoons, "_speak", speak)
    scene = cartoons.Scene(place="the broken-slate path", on_screen=["clement"], summary="He glides.",
                           shots=[{"at": 0, "action": "a"}], sounds="", seconds=4.0,
                           lines=[cartoons.Said(who="narrator", words="Remarkable.", offscreen=True),
                                  cartoons.Said(who="clement", words="Three metres.")])
    folder = tmp_path / "wexley" / "ep"
    folder.mkdir(parents=True)
    path, cues = cartoons.record(series, scene, folder, 1)
    assert said == ["narrator", "clement"] and [c.who for c in cues] == ["narrator", "clement"]
    assert sf.info(path).duration >= 2.0


def test_a_series_can_set_its_bed_lower_under_the_lines(monkeypatch, tmp_path):
    import dataclasses

    monkeypatch.setattr(cartoons, "ROOT", tmp_path)
    base = cartoons.SERIES["skirting"]
    score = 0.2 * np.sin(np.arange(44100 * 4) / 44100 * 2 * np.pi * 330)
    (tmp_path / base.id / "sound").mkdir(parents=True)
    sf.write(tmp_path / base.id / "sound" / "score.wav", np.stack([score, score], 1), 44100)
    scene = cartoons.Scene(place="nowhere", summary="Quiet.", shots=[{"at": 0, "action": "a"}], sounds="", seconds=3.0)
    rms = {}
    for level in (1.0, 0.5):
        series = dataclasses.replace(base, bed=level)
        bed = cartoons._bed(series, scene, 1, 44100)
        rms[level] = float(np.sqrt((bed[1000:-1000] ** 2).mean()))
    assert abs(rms[1.0] - cartoons.MUSIC_RMS) < 0.002 and abs(rms[0.5] / rms[1.0] - 0.5) < 0.01
    assert cartoons.SERIES["wexley"].bed == cartoons.SERIES["rockpool"].bed == 0.45 and base.bed == 1.0
