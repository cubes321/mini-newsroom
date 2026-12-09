"""The content bank and films on air (bank.py, film.py), and the cartoons' production tool (entertainment/
cartoons.py). A two-second test film is made with ffmpeg; the model is stubbed; nothing is rendered."""
from __future__ import annotations

import json
import logging
import subprocess
import time
from datetime import date, timedelta

import pygame
import pytest

from newsroom import bank, film, world as world_mod
from newsroom.models import Segment, SegmentType as T


def _film(path, seconds=2, colour="red"):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"color=c={colour}:s=320x180:r=24:d={seconds}",
                    "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", "-shortest",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(path)], check=True)
    return path


@pytest.fixture
def shelf(tmp_path, monkeypatch):
    monkeypatch.setenv("NEWSROOM_BANK", str(tmp_path / "bank"))
    return tmp_path


def test_a_film_goes_on_the_shelf_with_its_sound_and_airs_in_turn(shelf):
    w = world_mod.seed()
    a = bank.ingest(_film(shelf / "a.mp4"), "cartoons", "gully", "Gully's Kite")
    b = bank.ingest(_film(shelf / "b.mp4", colour="blue"), "cartoons", "gully", "Gully's Chips")
    assert {i.title for i in bank.items("cartoons")} == {"Gully's Kite", "Gully's Chips"}
    assert abs(a.seconds - 2.0) < 0.2 and bank.path(a, "audio").exists()
    assert bank.ingest(_film(shelf / "a2.mp4"), "cartoons", "gully", "Gully's Kite").id == a.id   # replaced, not doubled
    assert len(bank.items()) == 2
    first = bank.pick(w, "cartoons")
    second = bank.pick(w, "cartoons")
    assert {first.id, second.id} == {a.id, b.id}                   # the other one before a repeat
    assert bank.pick(w, "cartoons", "inventor") is None            # nothing in that series


def test_a_film_slot_airs_from_the_shelf_or_another_series_or_the_test_card(shelf):
    w = world_mod.seed()
    seg = Segment(slot_id=1, type=T.film, show="cartoons", brief="inventor", target_s=120)
    assert bank.segment(seg, w).type is T.testcard                 # the shelf is empty: never dead air
    bank.ingest(_film(shelf / "a.mp4"), "cartoons", "gully", "Gully's Kite")
    seg = Segment(slot_id=2, type=T.film, show="cartoons", brief="inventor", target_s=120)
    ready = bank.segment(seg, w)
    assert ready.type is T.film and ready.headline == "Gully's Kite" and ready.work["film"].endswith(".mp4")
    assert ready.lines[0].wav_path.suffix == ".wav" and abs(ready.lines[0].duration_s - 2.0) < 0.2
    assert list(w.bank_aired.values()) == [[date.fromtimestamp(time.time()).isoformat()]]


def test_the_film_is_decoded_at_the_windows_size(shelf):
    path = str(_film(shelf / "a.mp4"))
    f = None
    for _ in range(200):                                           # the reader thread starts up
        f = film.frame(path, 0.5, (96, 54))
        if f is not None:
            break
        time.sleep(0.01)
    assert f is not None and f.get_size() == (96, 54) and f.get_at((48, 27))[:3][0] > 200   # red
    film.stop()


def _script(cartoons, shots, props=()):
    """A writer's reply: the shots given, padded to the script's minimum with quiet wides of the wall."""
    pad = {"place": "the harbour wall at low tide", "framing": "Wide", "action": "Waves", "sounds": "waves"}
    return cartoons.Script.model_validate({"title": "Gully's Kite", "logline": "Gully flies a chip bag.",
                                           "props": list(props), "shots": shots + [pad] * (8 - len(shots))})


def test_an_episode_is_written_shot_by_shot_with_its_cast_and_props(monkeypatch, tmp_path):
    from entertainment import cartoons
    from newsroom import llm

    monkeypatch.setattr(cartoons, "ROOT", tmp_path)                # no designs on this shelf
    series = cartoons.SERIES["gully"]
    reply = _script(cartoons, [
        {"place": "the harbour wall at low tide", "on_screen": ["gully"], "framing": "Close-up of Gully on the wall, "
         "the chip bag in his beak", "action": "Gully has an idea.", "props": ["The chip bag"],
         "line": {"who": "gully", "words": "Chips. Or the bag of chips. Close enough."}, "seconds": 3,
         "sounds": "waves and gulls"},
        {"place": "the chip shop on the quay", "on_screen": ["biscuit"], "framing": "Medium shot of Biscuit on the sill",
         "action": "Biscuit watches a kite go up and come down.", "line": {"who": "nobody", "words": "Dropped."},
         "seconds": 6, "sounds": "a breeze"}],
        props=[{"name": "the chip bag", "looks": "a small white paper bag with a red stripe, greasy at the corner."}])
    monkeypatch.setattr(llm, "complete_json", lambda *a, **k: reply.model_copy(deep=True))
    ep = cartoons.write(series, 8)
    gully, biscuit = ep.scenes[:2]
    assert len(ep.scenes) == 8 and all(len(s.shots) == 1 and s.shots[0].at == 0 for s in ep.scenes)  # a render a shot
    assert gully.shots[0].action.startswith("Close-up of Gully on the wall") and gully.seconds == 3
    assert [l.who for l in gully.lines] == ["gully"] and biscuit.lines == []          # nobody else speaks
    assert gully.props == ["the chip bag: a small white paper bag with a red stripe, greasy at the corner"]
    text, pics, voices = cartoons.prompt(series, gully)
    for section in ("subject_definitions:", "summary: [reference generation]", "retention_analysis:",
                    "detailed_description: The target video is hand-drawn 2D cartoon", "overall_soundscape:",
                    "non_diegetic_music:"):
        assert section in text
    assert "(S1) <d>[English] Chips." in text and "Only the dialogue above." in text
    assert "Props, drawn exactly the same in every shot: the chip bag: a small white paper bag" in text
    assert "background is not retained" in text and "[Shot 2]" not in text
    assert [p.name for p in pics] == ["gully_full.png", "gully_face.png"]
    biscuit_scene, b_pics, _ = cartoons.prompt(series, biscuit)
    assert "Nobody speaks." in biscuit_scene and "Props" not in biscuit_scene
    assert [p.name for p in b_pics] == ["biscuit_full.png", "biscuit_face.png"]
    assert cartoons.frames(15) == 362 and cartoons.frames(5) == 124 and cartoons.frames(3) == 73
    assert cartoons.frames_at_least(3.85) == 107 and cartoons.frames_at_least(99) == 362
    with pytest.raises(FileNotFoundError, match="design stage"):        # no pictures yet: no render
        cartoons.settings(series, gully, seed=1)


def test_both_voices_reach_wan2gp_in_the_prompts_order(monkeypatch, tmp_path):
    from entertainment import cartoons

    monkeypatch.setattr(cartoons, "ROOT", tmp_path)
    series = cartoons.SERIES["gully"]
    series.refs().mkdir(parents=True)
    for name in ("gully_full.png", "gully_face.png", "biscuit_full.png", "biscuit_face.png", "gully_voice.wav",
                 "biscuit_voice.wav"):
        (series.refs() / name).write_bytes(b"x")
    scene = cartoons.Scene(place="the harbour wall", summary="Gully asks; Biscuit says no.",
                           shots=[{"at": 0, "action": "Gully and Biscuit on the wall"}],
                           lines=[{"who": "gully", "words": "Chips?"}, {"who": "biscuit", "words": "No."}], sounds="waves")
    text, _, voices = cartoons.prompt(series, scene)
    s = cartoons.settings(series, scene, seed=1)
    assert s["audio_prompt_type"] == "AB" and len(s["image_refs"]) == 4
    assert [s["audio_guide"], s["audio_guide2"]] == [str(v) for v in voices]
    assert s["audio_guide"].endswith("gully_voice.wav") and "exactly the voice heard in <Audio 2>" in text


def test_the_comfyui_graph_is_h3_ref2va_with_the_turbo_lora():
    from entertainment import cartoons

    g = cartoons.comfy_graph("the prompt", ["a.png", "b.png"], ["v.wav"], seed=5, length=362, prefix="gully_x_scene01")
    h3 = g["9"]["inputs"]
    assert g["9"]["class_type"] == "MiniMaxH3ReferenceToVideo" and h3["length"] == 362 and h3["prompt"] == "the prompt"
    assert [g[h3[f"ref_images.ref_image_{i}"][0]]["inputs"]["image"] for i in range(2)] == ["a.png", "b.png"]
    assert g[h3["ref_audios.ref_audio_0"][0]]["inputs"]["audio"] == "v.wav"
    assert g["2"]["inputs"]["lora_name"] == cartoons.H3["turbo"] and g["12"]["inputs"]["steps"] == 4
    assert g["12"]["inputs"]["model"] == ["2", 0] and g["13"]["inputs"]["model"] == ["2", 0]
    full = cartoons.comfy_graph("p", ["a.png"], [], seed=5, length=124, prefix="x", steps=20)
    assert "2" not in full and full["12"]["inputs"]["model"] == ["1", 0] and full["12"]["inputs"]["steps"] == 20


def test_a_dry_run_writes_each_scenes_graph_and_a_rendered_scene_is_kept(monkeypatch, tmp_path):
    from entertainment import cartoons

    monkeypatch.setattr(cartoons, "ROOT", tmp_path)
    monkeypatch.setattr(cartoons, "_comfy", lambda *a, **k: pytest.fail("a dry run never calls ComfyUI"))
    monkeypatch.setattr(cartoons, "DIALOGUE", "h3")                  # H3 voices the lines (no voice clips here)
    series = cartoons.SERIES["gully"]
    series.refs().mkdir(parents=True)
    for name in ("gully_full.png", "gully_face.png", "biscuit_full.png", "biscuit_face.png"):
        (series.refs() / name).write_bytes(b"x")
    ep = cartoons.Episode.model_validate({"title": "Gully's Kite", "logline": "A kite.", "scenes": [
        {"place": "the harbour wall", "summary": "Gully finds a bag.", "shots": [{"at": 0, "action": "Gully lands"}],
         "lines": [{"who": "gully", "words": "Chips!"}], "sounds": "waves"},
        {"place": "the quay", "summary": "Biscuit watches.", "shots": [{"at": 0, "action": "Biscuit sits"}],
         "lines": [], "sounds": "a breeze"}]})
    folder = tmp_path / "gully" / "gullys-kite"
    (folder / "scene01").mkdir(parents=True)
    (folder / "episode.json").write_text(ep.model_dump_json(), encoding="utf-8")
    (folder / "scene01" / "done.mp4").write_bytes(b"x")                 # rendered on an earlier night
    assert cartoons.render(folder, dry_run=True, engine="comfy") == [folder / "scene01" / "done.mp4"]
    assert not (folder / "scene01.comfy.json").exists()
    g = json.loads((folder / "scene02.comfy.json").read_text(encoding="utf-8"))
    assert g["9"]["inputs"]["length"] == 362 and g["10"]["inputs"]["noise_seed"] == 1002
    assert g["18"]["inputs"]["filename_prefix"] == "cartoons/gully_gullys-kite_scene02"
    assert "Biscuit" in g["9"]["inputs"]["prompt"] and g["100"]["inputs"]["image"] == "biscuit_full.png"


def test_a_start_still_is_drawn_from_the_plate_and_cast_and_is_h3s_only_picture(monkeypatch, tmp_path):
    import os

    from entertainment import cartoons

    monkeypatch.setattr(cartoons, "ROOT", tmp_path)
    monkeypatch.setattr(cartoons, "_comfy", lambda *a, **k: pytest.fail("a dry run never calls ComfyUI"))
    monkeypatch.setattr(cartoons, "DIALOGUE", "h3")
    series = cartoons.SERIES["gully"]
    series.refs().mkdir(parents=True)
    for name in ("gully_full.png", "gully_face.png", "biscuit_full.png", "biscuit_face.png", "dot_full.png"):
        (series.refs() / name).write_bytes(b"x")
    (tmp_path / "gully" / "places").mkdir()
    (tmp_path / "gully" / "places" / "place1.png").write_bytes(b"x")
    wall = series.places[0]
    trio = cartoons.Scene(place=wall, on_screen=["gully", "biscuit", "dot"], summary="All three.",
                          shots=[{"at": 0, "action": "wide shot of the wall: Gully lands by the crate"}],
                          lines=[], sounds="waves", props=["the red bucket: small red plastic bucket"])
    text, pics = cartoons.still_prompt(series, trio)
    assert [p.name for p in pics] == ["place1.png", "gully_face.png", "biscuit_face.png"]   # Qwen takes three
    assert "face, colours and drawing of Picture 2" in text and "Picture 3" in text and "Dot Penrose:" in text
    assert "The frame: wide shot of the wall: Gully lands by the crate." in text      # no first frame yet
    assert "one Gully, one Biscuit, one Dot Penrose, and no second of anyone" in text
    trio.first_frame = "wide shot of the wall, Gully landing beside the crate, Biscuit asleep, Dot behind"
    assert "The frame: wide shot of the wall, Gully landing beside" in cartoons.still_prompt(series, trio)[0]
    assert "drawn exactly once" in text and "small red plastic bucket" in text and "no added signs" in text
    cone = cartoons.Scene(place="nowhere we have", summary="The cone.", shots=[{"at": 0, "action": "the cone"}],
                          lines=[], sounds="a sizzle")
    text, pics = cartoons.still_prompt(series, cone)
    assert pics == [] and "Nobody is in it" in text and "Picture" not in text

    g = cartoons.still_graph("p", ["a.png", "b.png"], seed=7, prefix="gully_x_scene01_start")
    assert g["6"]["inputs"]["image1"] == g["7"]["inputs"]["image1"] == ["21", 0] and "image3" not in g["6"]["inputs"]
    assert g["8"]["inputs"]["width"] == 1152 and g["9"]["inputs"]["seed"] == 7 and g["9"]["inputs"]["steps"] == 4

    ep = cartoons.Episode.model_validate({"title": "Gully's Kite", "logline": "A kite.", "scenes": [
        {"place": wall, "summary": "Gully finds a bag.", "shots": [{"at": 0, "action": "Gully lands"}],
         "lines": [{"who": "gully", "words": "Chips!"}], "sounds": "waves"},
        {"place": wall, "summary": "Biscuit watches.", "shots": [{"at": 0, "action": "Biscuit sits"}],
         "lines": [], "sounds": "a breeze"}]})
    folder = tmp_path / "gully" / "gullys-kite"
    (folder / "scene01").mkdir(parents=True)
    (folder / "episode.json").write_text(ep.model_dump_json(), encoding="utf-8")
    asked = []

    def frames(task, schema, system, user):
        asked.append(user)
        return schema(frames=["Gully on the wall, wings half open", "Biscuit sitting on the quay"])

    monkeypatch.setattr(cartoons.llm, "complete_json", frames)
    assert cartoons.stills(folder, dry_run=True) is None                     # prompts written, nothing drawn yet
    assert "1. at" in asked[0] and "on screen: Gully; Gully lands" in asked[0] and "2. at" in asked[0]
    assert "The frame: Gully on the wall, wings half open." in (folder / "scene01.still.txt").read_text(encoding="utf-8")
    saved = cartoons.Episode.model_validate_json((folder / "episode.json").read_text(encoding="utf-8"))
    assert saved.scenes[1].first_frame == "Biscuit sitting on the quay"      # kept: asked once, not every run
    cartoons.stills(folder, dry_run=True)
    assert len(asked) == 1
    (folder / "scene01" / "done.mp4").write_bytes(b"x")
    os.utime(folder / "scene01" / "done.mp4", (1000, 1000))
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    import pygame

    for i in (1, 2):                                                     # approved (os.utime: newer than the video)
        pygame.image.save(pygame.Surface((16, 9)), str(folder / f"scene0{i}.start.png"))
    cartoons.render(folder, dry_run=True, engine="comfy")
    g = json.loads((folder / "scene01.comfy.json").read_text(encoding="utf-8"))  # a newer still is a retake
    assert [v["inputs"]["image"] for v in g.values() if v["class_type"] == "LoadImage"] == ["scene01.start.png"]
    p = g["9"]["inputs"]["prompt"]
    assert "as drawn in <Picture 1>" in p and "opens exactly on <Picture 1>" in p and "no cuts" in p
    assert "full figure" not in p and "<Picture 2>" not in p
    assert cartoons.stills(folder, redo=(2,), dry_run=True) == folder / "stills.png"    # the sheet, of shot 1
    assert (folder / "scene02.start.1.png").exists() and not (folder / "scene02.start.png").exists()


def test_the_recorded_dialogue_is_laid_on_the_scene_and_given_to_h3_as_audio_1(monkeypatch, tmp_path):
    import numpy as np
    import soundfile as sf
    from entertainment import cartoons

    monkeypatch.setattr(cartoons, "ROOT", tmp_path)
    said = []

    def speak(series, who, words):                                 # a tone a second long per line, at 24 kHz
        said.append((who, words))
        t = np.arange(24000) / 24000
        return (0.3 * np.sin(2 * np.pi * (220 if who == "gully" else 150) * t)).astype(np.float32)

    monkeypatch.setattr(cartoons, "_speak", speak)
    series = cartoons.SERIES["inventor"]
    scene = cartoons.Scene(place="the shed", summary="Morwenna explains; Ballast waits.",
                           shots=[{"at": 0, "action": "Morwenna at the bench, Ballast on the floor"}],
                           lines=[{"who": "morwenna", "words": "It nearly works!"},
                                  {"who": "morwenna", "words": "Pass the spanner, Ballast."}], sounds="clanks")
    folder = tmp_path / "inventor" / "ep"
    folder.mkdir(parents=True)
    track, cues = cartoons.record(series, scene, folder, 1)
    assert [c.words for c in cues] == ["It nearly works!", "Pass the spanner, Ballast."] and len(said) == 2
    a, sr = sf.read(track)
    assert sr == cartoons.TRACK_SR and a.shape == (round(362 / 24 * sr), 2)    # the scene's exact length, stereo
    first, second = cues
    assert cartoons.LEAD_S <= first.at < 2.0 and second.at - first.at >= 1.0 + cartoons.GAP_S - 0.05
    loud = np.flatnonzero(np.abs(a[:, 0]) > 0.05) / sr
    assert abs(loud[0] - first.at) < 0.05 and loud[-1] < 362 / 24 - cartoons.TAIL_S + 0.05
    cartoons.record(series, scene, folder, 1)
    assert len(said) == 2                                           # recorded once: kept in scene01/lines
    text, pics, voices = cartoons.prompt(series, scene, cues)
    assert voices == [] and "her lines are heard in <Audio 1>" in text and "Ballast" in text
    assert f'at 00:{first.at:06.3f} (S1) Morwenna says "It nearly works!"' in text and "<d>" not in text
    assert "Everything heard is <Audio 1> reproduced exactly, in time with it" in text
    assert "Under the dialogue, clanks, as heard in <Audio 1>. No other speech" in text
    nobody = cartoons.Scene(place="the shed", summary="Ballast crawls.", shots=[{"at": 0, "action": "Ballast"}],
                            lines=[], sounds="ticking")
    assert cartoons.record(series, nobody, folder, 2) is None       # nothing to record: H3 makes the sound


def _gully_shelf(tmp_path, monkeypatch, places=True, sound=True):
    """The Gully series' designs, plates and beds in a temporary folder: pictures are stand-ins, sound is real."""
    import numpy as np
    import soundfile as sf
    from entertainment import cartoons

    monkeypatch.setattr(cartoons, "ROOT", tmp_path)
    series = cartoons.SERIES["gully"]
    series.refs().mkdir(parents=True)
    for c in series.cast:
        for kind in ("full", "face"):
            (series.refs() / f"{c.key}_{kind}.png").write_bytes(b"x")
    if places:
        (tmp_path / "gully" / "places").mkdir()
        for k in range(1, len(series.places) + 1):
            (tmp_path / "gully" / "places" / f"place{k}.png").write_bytes(b"x")
    if sound:
        (tmp_path / "gully" / "sound").mkdir()
        sr = 44100
        ramp = np.linspace(-0.5, 0.5, sr * 60, dtype=np.float32)            # a minute of score: its slices can be told apart
        sf.write(tmp_path / "gully" / "sound" / "score.wav", np.stack([ramp, ramp], axis=1), sr, subtype="FLOAT")
        for k in range(1, len(series.places) + 1):
            noise = np.random.default_rng(k).standard_normal(sr * 34).astype(np.float32) * 0.05
            sf.write(tmp_path / "gully" / "sound" / f"amb{k}.wav", noise, sr)
    return cartoons, series


def test_a_place_with_a_plate_keeps_its_setting_and_the_regulars_are_seen_only_when_on_screen(monkeypatch, tmp_path):
    cartoons, series = _gully_shelf(tmp_path, monkeypatch, sound=False)
    scene = cartoons.Scene(place="the chip shop on the quay", on_screen=["biscuit", "trethewey"],
                           summary="Mr Trethewey gives Biscuit a chip while Gully's bucket swings overhead.",
                           shots=[{"at": 0, "action": "Biscuit sits by the door; Gully's bucket swings above"}],
                           lines=[{"who": "biscuit", "words": "Thank you."}], sounds="the fryer")
    text, pics, _ = cartoons.prompt(series, scene)
    assert [p.name for p in pics] == ["biscuit_full.png", "biscuit_face.png", "trethewey_full.png",
                                      "trethewey_face.png", "place3.png"]           # Gully is only mentioned
    assert "as seen in <Picture 5>" in text and "shows the place, not the camera" in text and "not retained" not in text
    # Cast for the Missing Pasty (18ce0c0): a regular with a voice now speaks, even with no line in this scene;
    # the silent branch is Ballast's (test below).
    assert "Mr Trethewey" in text and "He speaks (S2) in a warm, proud" in text and "never speaks" not in text
    scene.on_screen = []                                                  # an older episode: names in the text
    assert {p.name for p in cartoons.prompt(series, scene)[1]} >= {"trethewey_full.png", "gully_full.png"}
    scene.place = "a beach in Spain"
    assert "not retained" in cartoons.prompt(series, scene)[0]            # no plate for a place not in the series


def test_every_scene_has_a_bed_and_the_score_runs_on_across_the_cuts(monkeypatch, tmp_path):
    import numpy as np
    import soundfile as sf

    cartoons, series = _gully_shelf(tmp_path, monkeypatch)
    monkeypatch.setattr(cartoons, "_speak", lambda series, who, words: np.full(24000, 0.2, dtype=np.float32))
    folder = tmp_path / "gully" / "ep"
    folder.mkdir()
    quiet = cartoons.Scene(place="the lighthouse at dusk", summary="Biscuit watches the sun go down.",
                           shots=[{"at": 0, "action": "Biscuit on the gallery"}], lines=[], sounds="wind")
    track, cues = cartoons.record(series, quiet, folder, 1)
    assert cues == []                                                     # nobody speaks: the bed alone
    bed1, sr = sf.read(track)
    halves = [np.sqrt((bed1[k:k + sr // 2] ** 2).mean()) for k in range(0, len(bed1) - sr // 2, sr // 2)]
    assert min(halves) > 0.01                                             # no quiet half-second for H3 to fill
    n = len(bed1)
    monkeypatch.setattr(series.__class__, "sound", lambda self, name: (tmp_path / "gully" / "sound" / name)
                        if name == "score.wav" else None)                 # the score alone: does it join up?
    a, b = cartoons._bed(series, quiet, 1, n), cartoons._bed(series, quiet, 2, n)
    step = (a[n // 2 + 1000, 0] - a[n // 2, 0]) / 1000                     # the ramp's slope, per sample
    gap = b[1000, 0] - a[-1001, 0]                                         # outside the 20 ms fades
    assert abs(gap - 2001 * step) < 0.02 * abs(2001 * step)              # scene 2 starts where scene 1 stopped
    text, _, _ = cartoons.prompt(series, quiet, cues, bed=True)
    assert "Nobody speaks" in text and "score heard in <Audio 1>, reproduced exactly" in text
    talk = quiet.model_copy(update={"lines": [cartoons.Said(who="biscuit", words="Pretty.")]})
    _, cues = cartoons.record(series, talk, folder, 2)
    assert [q.words for q in cues] == ["Pretty."]


def test_a_short_shot_is_stretched_to_its_line_and_the_bed_runs_on_from_the_tracks(monkeypatch, tmp_path):
    import numpy as np
    import soundfile as sf

    cartoons, series = _gully_shelf(tmp_path, monkeypatch)
    monkeypatch.setattr(cartoons, "_speak", lambda series, who, words: np.full(48000, 0.2, dtype=np.float32))
    folder = tmp_path / "gully" / "ep"
    folder.mkdir()
    wall = dict(place="the harbour wall at low tide", summary="s", shots=[{"at": 0, "action": "a"}], sounds="waves")
    ep = cartoons.Episode(title="T", logline="L", scenes=[
        cartoons.Scene(**wall, seconds=3, lines=[{"who": "gully", "words": "A two-second line."}]),
        cartoons.Scene(**wall, seconds=4)])
    track, cues = cartoons.record(series, ep.scenes[0], folder, 1, cartoons._start(ep, 1, folder))
    want = cartoons.frames_at_least(cartoons.LEAD_S + 2.0 + cartoons.TAIL_S)
    assert sf.info(track).duration == pytest.approx(want / 24, abs=1e-3) and want > cartoons.frames(3)
    assert cartoons._start(ep, 2, folder) == pytest.approx(want / 24, abs=1e-3)   # the stretched track, not 3 s
    assert cartoons._start(ep, 2) == pytest.approx(cartoons.frames(3) / 24)     # unrecorded: the asked length


def test_the_episode_is_assembled_with_our_sound_not_h3s(monkeypatch, tmp_path):
    import numpy as np
    import soundfile as sf
    from entertainment import cartoons

    monkeypatch.setattr(cartoons, "ROOT", tmp_path)
    folder = tmp_path / "gully" / "ep"
    folder.mkdir(parents=True)
    ep = cartoons.Episode.model_validate({"title": "Two Scenes", "logline": "A test.", "scenes": [
        {"place": "the harbour wall at low tide", "summary": "a", "shots": [{"at": 0, "action": "a"}], "sounds": "x"},
        {"place": "the harbour wall at low tide", "summary": "b", "shots": [{"at": 0, "action": "b"}], "sounds": "x"}]})
    (folder / "episode.json").write_text(ep.model_dump_json(), encoding="utf-8")
    for i in (1, 2):
        (folder / f"scene{i:02d}").mkdir()
        _film(folder / f"scene{i:02d}" / "h3.mp4")                      # H3's sound: a 440 Hz tone
        t = np.arange(2 * 44100) / 44100
        tone = (0.3 * np.sin(2 * np.pi * 1000 * t)).astype(np.float32)   # ours: 1 kHz
        sf.write(folder / f"scene{i:02d}.dialogue.wav", np.stack([tone, tone], axis=1), 44100)
    film = cartoons.assemble(folder)
    out = subprocess.run(["ffmpeg", "-v", "error", "-ss", "4", "-t", "1", "-i", str(film), "-ac", "1", "-ar", "8000",
                          "-f", "s16le", "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(out, np.int16).astype(float)
    spec = np.abs(np.fft.rfft(a))
    hz = np.fft.rfftfreq(len(a), 1 / 8000)
    assert abs(hz[spec.argmax()] - 1000) < 20                             # 3 s of title card, then our track

    with pytest.raises(FileNotFoundError, match=r"no start still yet for shots \[1, 2\]"):
        cartoons.assemble(folder, draft=True)
    (folder / "scene02.dialogue.wav").unlink()                            # a silent shot: held for its length
    ep.scenes[1].seconds = 3.0
    (folder / "episode.json").write_text(ep.model_dump_json(), encoding="utf-8")
    for i in (1, 2):
        pygame.image.save(pygame.Surface((64, 36)), str(folder / f"scene{i:02d}.start.png"))
    draft = cartoons.assemble(folder, draft=True)
    assert draft == folder / "draft.mp4" and (folder / "episode.mp4").exists()
    took = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 str(draft)], capture_output=True, text=True, check=True).stdout)
    assert abs(took - (3 + 2 + 73 / 24 + 3)) < 0.15                       # cards, the track, the silent shot


def test_the_writer_keeps_to_the_series_places_and_its_cast(monkeypatch, caplog):
    from entertainment import cartoons
    from newsroom import llm

    reply = _script(cartoons, [
        {"place": "The Chip Shop on the quay at night", "on_screen": ["gully", "fishmonger", "gully"],
         "framing": "Medium", "action": "a", "line": {"who": "biscuit", "words": "No."}, "sounds": "x"}])
    monkeypatch.setattr(llm, "complete_json", lambda *a, **k: reply.model_copy(deep=True))
    with caplog.at_level(logging.WARNING, logger="entertainment.cartoons"):
        ep = cartoons.write(cartoons.SERIES["gully"], 8)
    assert ep.scenes[0].place == "the chip shop on the quay"              # taken as the place it nearly is
    assert ep.scenes[0].on_screen == ["gully", "biscuit"]                 # no strangers, and whoever speaks is seen
    assert "shot 1 has gully on screen while biscuit speaks" in caplog.text   # two speakers: flagged, not repaired


def test_a_shot_with_nobody_named_has_no_cast_and_an_empty_list_is_filled_from_names(monkeypatch, tmp_path):
    from entertainment import cartoons
    from newsroom import llm

    monkeypatch.setattr(cartoons, "ROOT", tmp_path)
    series = cartoons.SERIES["gully"]
    reply = _script(cartoons, [
        {"place": "the chip shop on the quay", "framing": "Close-up of the cone on the sill", "action": "Steam rises.",
         "sounds": "sizzle"},
        {"place": "the chip shop on the quay", "framing": "Medium shot of the hatch",
         "action": "Mr Trethewey turns to the fryer as Gully lands on the sill.", "sounds": "sizzle"},
        {"place": "the chip shop on the quay", "on_screen": ["gully"], "framing": "Close-up of Gully beak to nose "
         "with Mr Trethewey", "action": "Gully grins.", "line": {"who": "gully", "words": "Morning!"}, "sounds": "x"}])
    monkeypatch.setattr(llm, "complete_json", lambda *a, **k: reply.model_copy(deep=True))
    cone, hatch, nose = cartoons.write(series, 8).scenes[:3]
    assert cone.on_screen == [] and cartoons._seen(series, cone) == []          # not the series' lead
    text, pics, _ = cartoons.prompt(series, cone)
    assert pics == [] and "subject_definitions: No characters" in text           # no character pictures at all
    assert "retention_analysis: The reference images' background" in text       # no stray ". " before it
    assert hatch.on_screen == ["gully", "trethewey"]                             # named in the action: seen
    assert nose.on_screen == ["gully", "trethewey"]                              # left out, but in the framing


def test_a_shouted_word_is_spoken_and_real_initials_are_read_as_letters(monkeypatch, tmp_path):
    from entertainment import cartoons
    from newsroom import tts

    monkeypatch.setattr(cartoons, "ROOT", tmp_path)
    series = cartoons.SERIES["gully"]
    series.refs().mkdir(parents=True)
    (series.refs() / "gully_voice.wav").write_bytes(b"x")
    heard = []
    monkeypatch.setattr(tts, "_pocket_speak", lambda words, clip: heard.append(words))
    cartoons._speak(series, "gully", "The chips come to ME! The ferry is MOVING! OK, on TV.")
    assert heard == ["The chips come to me! The ferry is moving! OK, on TV."]


def test_a_series_never_speaks_for_its_silent_partner():
    from entertainment import cartoons

    ballast = next(c for c in cartoons.SERIES["inventor"].cast if c.key == "ballast")
    assert ballast.voice == ""
    scene = cartoons.Scene(place="the harbour wall", summary="Ballast saves the day while Morwenna talks.",
                           shots=[{"at": 0, "action": "Ballast crawls along the wall"}],
                           lines=[{"who": "morwenna", "words": "Nearly there!"}], sounds="seagulls")
    text, pics, _ = cartoons.prompt(cartoons.SERIES["inventor"], scene)
    assert "Ballast" in text and "never speaks" in text and len(pics) == 4


def test_cartoon_time_is_kept_for_films_while_the_kettles_on_has_seven():
    """Cartoon Time airs films from the bank; while the shelf is empty it is off Channel 8's schedule (the user,
    2026-11-13: it comes back at 18:30 once there are films), still registered, and The Kettle's On has 19:00."""
    import entertainment
    from newsroom import schedule

    undo = entertainment.use()
    try:
        lt = time.localtime()
        at = lambda h, m=0: time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, h, m, 0, 0, 0, -1))
        show = schedule.get("cartoons")
        assert {schedule.as_item(e).type for e in show.pattern} == {T.bumper, T.film}
        assert schedule.show_at(at(19, 15)).id == "kettle"
        assert schedule.show_at(at(20, 5)).id == "wits"
    finally:
        undo()


def test_a_closed_film_reader_lets_go_of_its_thread_and_frames(monkeypatch):
    """close() killed ffmpeg, but the reader's thread was waiting to queue a frame nobody would take: it
    stayed for the rest of the run, with a queue of frames, once for every film and every replay."""
    import io
    import time

    from newsroom import film

    class Proc:
        def __init__(self, *a, **k):
            self.stdout, self.killed = self, False

        def read(self, n):                    # frames for ever, until it is killed
            return b"" if self.killed else b"\0" * n

        def kill(self):
            self.killed = True

        def close(self): pass
        def wait(self, timeout=None): return 0

    monkeypatch.setattr(film.subprocess, "Popen", Proc)
    r = film.Reader("a.mp4", (8, 4))
    for _ in range(100):
        if r.q.full():
            break
        time.sleep(0.01)
    assert r.q.full() and r.thread.is_alive()             # decoded ahead, waiting for the picture to catch up
    r.close()
    r.thread.join(2.0)
    assert not r.thread.is_alive() and r.q.empty() and r.done


def test_a_lines_long_silences_are_shortened_but_its_words_and_ends_are_kept():
    import numpy as np

    from entertainment import cartoons

    sr = 1000
    word = np.sin(np.arange(300) * 0.5).astype(np.float32)          # 0.3 s of sound
    gap = np.zeros(2000, np.float32)                                  # 2 s of nothing at a full stop
    short = np.zeros(400, np.float32)                                 # 0.4 s: a breath, kept
    line = np.concatenate([word, gap, word, short, word])
    out = cartoons._tighten(line, sr)
    assert abs(len(out) - (900 + int(cartoons.PAUSE_S * sr) + 400)) <= 40     # only the long gap shrank
    assert np.allclose(out[:300], word) and np.allclose(out[-300:], word)       # the words untouched
    lead = np.concatenate([np.zeros(1500, np.float32), word])                   # silence at an end is _trim's
    assert len(cartoons._tighten(lead, sr)) == len(lead)
