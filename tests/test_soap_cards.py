"""A soap's titles, part cards, sting and credits (entertainment/soap_cards.py, 2026-12-15): Marina Row opened on a
six-second bumper, cut from a scene straight into the adverts and ended with no credits. The theme's real render takes
about 20 s, so these tests use short silent pieces in its place."""
from __future__ import annotations

import numpy as np
import pygame
import pytest
import soundfile as sf

import entertainment
from entertainment import marina_row, soap, soap_cards
from newsroom import player, scenes, schedule, workers, world as world_mod
from newsroom.models import Line, Segment, SegmentState, SegmentType as T, VisualCue

M = marina_row.MARINA_ROW
LENGTHS = {"titles": 2.0, "credits": 3.0, "sting": 1.5, "part_out": 1.0, "part_in": 0.5}


@pytest.fixture
def channel():
    undo = entertainment.use()
    yield
    undo()


@pytest.fixture
def music(tmp_path, monkeypatch):
    paths = {}
    for name, s in LENGTHS.items():
        paths[name] = tmp_path / f"{name}.wav"
        sf.write(paths[name], np.zeros((int(44100 * s), 2), dtype=np.float32), 44100)
    monkeypatch.setattr(soap_cards, "ensure_music", lambda *a, **k: paths)
    return paths


def _booked(w, monkeypatch):
    from tests.test_soap import _stub

    _stub(monkeypatch)
    soap.commission(w, M)
    return soap.booked(w, M)


def test_the_titles_and_credits_are_made_from_tonights_episode(channel, music, monkeypatch):
    w = world_mod.seed()
    ep = _booked(w, monkeypatch)
    hook = workers.READY_HOOKS[M.id]
    titles = hook(Segment(slot_id=1, type=T.bumper, show=M.id, brief="titles"), w)
    card = titles.work["card"]
    assert titles.state is SegmentState.ready and titles.lines[0].wav_path == music["titles"]
    assert card["card"] == "titles" and card["episode"] == ep["number"] and card["episode_title"] == ep["title"]
    assert card["sets"][-1] == "marina_row" and sorted(card["sets"]) == sorted(M.sets)       # the street last
    credits = hook(Segment(slot_id=2, type=T.bumper, show=M.id, brief="credits"), w)
    c = credits.work["card"]
    assert c["set"] == ep["scenes"][-1]["set"] and abs(c["duration_s"] - LENGTHS["credits"]) < 0.01
    in_it = {who for sc in ep["scenes"] + ep["spares"] for who in sc["characters"]}
    assert [ch for ch, _ in c["cast"]] and {ch for ch, _ in c["cast"]} == in_it
    assert all(actor == M.characters[ch].actor for ch, actor in c["cast"])
    # the ident bumper and the scenes are the station's to make
    assert hook(Segment(slot_id=0, type=T.bumper, show=M.id, brief=""), w) is None
    assert hook(Segment(slot_id=3, type=T.interview, show=M.id, brief="{s1}"), w) is None


def test_with_no_episode_booked_the_titles_have_no_episode_and_the_credits_the_whole_cast(channel, music):
    w = world_mod.seed()
    titles = workers.READY_HOOKS[M.id](Segment(slot_id=1, type=T.bumper, show=M.id, brief="titles"), w)
    assert "episode" not in titles.work["card"]
    credits = workers.READY_HOOKS[M.id](Segment(slot_id=2, type=T.bumper, show=M.id, brief="credits"), w)
    assert [ch for ch, _ in credits.work["card"]["cast"]] == [p.character for p in M.cast]


def _break(pos: int) -> Segment:
    ad = Line(speaker="voiceover", text="Buy fish.", duration_s=20.0)
    return Segment(slot_id=40, type=T.ad_break, show=M.id, state=SegmentState.ready, lines=[ad, ad],
                   cues=[VisualCue(at_s=0.0, kind="advert", payload={"business": "Fish"}),
                         VisualCue(at_s=20.0, kind="advert", payload={"business": "Fish"})],
                   work={"order_pos": pos})


def test_a_break_inside_the_episode_ends_one_part_and_starts_the_next(channel, music):
    sh = schedule.SHOWS[M.id]
    breaks = [k for k, e in enumerate(sh.pattern) if schedule.as_item(e).type is T.ad_break]
    first = player.BREAK_HOOKS[M.id](_break(breaks[0]))
    cards = [(c.at_s, c.payload["card"]["text"]) for c in first.cues if "card" in c.payload]
    assert cards == [(0.0, "End of Part One"), (LENGTHS["part_out"] + 40.0, "Part Two")]
    assert [c.at_s for c in first.cues if "business" in c.payload] == [1.0, 21.0]           # the adverts moved on
    assert first.lines[0].wav_path == music["part_out"] and first.lines[-1].wav_path == music["part_in"]
    second = player.BREAK_HOOKS[M.id](_break(breaks[1]))
    assert [c.payload["card"]["text"] for c in second.cues if "card" in c.payload] == ["End of Part Two", "Part Three"]


def test_the_trails_after_the_credits_have_no_part_cards(channel, music):
    seg = _break(30)
    seg.part = "trails"
    assert len(player.BREAK_HOOKS[M.id](seg).lines) == 2


def test_an_empty_break_gets_no_cards(channel, music):
    """No adverts voiced yet: the player passes the break over, never "End of Part One" straight into "Part Two"."""
    seg = _break(20)
    seg.lines, seg.cues = [], []
    assert not player.BREAK_HOOKS[M.id](seg).lines


def test_with_the_theme_not_rendered_yet_a_break_is_left_as_it_is(channel, monkeypatch):
    """The player's thread never waits on a render."""
    monkeypatch.setattr(soap_cards, "ensure_music", lambda *a, render_now=True, **k: None if not render_now else 1 / 0)
    assert len(player.BREAK_HOOKS[M.id](_break(20)).lines) == 2


def test_the_sting_follows_the_cliffhangers_last_line_and_no_other_scene(channel, music):
    w = world_mod.seed()
    said = Line(speaker="guest", guest_name="Queenie Kernick", text="Not a penny less.", duration_s=2.0)
    last = Segment(slot_id=50, type=T.interview, show=M.id, brief="{s%d}" % soap.SCENES, lines=[said])
    workers.VOICED_HOOKS[M.id](last, w)
    assert len(last.lines) == 2 and last.lines[1].wav_path == music["sting"]
    assert last.lines[1].guest_name == "Queenie Kernick" and not last.lines[1].mouth_env and not last.lines[1].text
    other = Segment(slot_id=49, type=T.interview, show=M.id, brief="{s3}", lines=[said])
    workers.VOICED_HOOKS[M.id](other, w)
    assert len(other.lines) == 1


def test_the_views_and_the_bed(channel, music):
    w = world_mod.seed()
    titles = workers.READY_HOOKS[M.id](Segment(slot_id=1, type=T.bumper, show=M.id, brief="titles"), w)
    v = scenes.View(show=M.id)
    assert soap_cards.view(titles, v) and v.mode == soap_cards.TITLES_MODE and v.scene["card"] == "titles"
    v = scenes.View(show=M.id)
    v.continuity = {"kind": soap_cards.PART_KIND, "text": "Part Two", "title": "Marina Row"}
    assert soap_cards.view(_break(20), v) and v.mode == soap_cards.PART_MODE
    assert soap_cards.PART_KIND in player.MUSIC_CARDS                                     # the bed silent under it
    for mode in (soap_cards.TITLES_MODE, soap_cards.CREDITS_MODE, soap_cards.PART_MODE):
        assert mode in scenes.SCENES and mode in scenes.NO_CLOCK


def test_the_player_finds_the_card_on_now_in_a_break(channel, music):
    seg = player.BREAK_HOOKS[M.id](_break(20))
    p = player.Player.__new__(player.Player)
    p.current = seg
    kinds = []
    for i in range(len(seg.lines)):
        p.line_idx = i
        kinds.append(p._card_kind())
    assert kinds == [soap_cards.PART_KIND, "", "", soap_cards.PART_KIND]


@pytest.mark.parametrize("mode,card", [
    (soap_cards.TITLES_MODE, {"card": "titles", "title": "Marina Row", "sets": list(M.sets), "episode": 5,
                              "episode_title": "Tamsin Has a Cold", "duration_s": 27.0}),
    (soap_cards.CREDITS_MODE, {"card": "credits", "title": "Marina Row", "set": "marina_kitchen", "year": 2026,
                               "cast": [["Queenie Kernick", "Margery Trethowan"]], "duration_s": 35.0}),
    (soap_cards.PART_MODE, {"kind": soap_cards.PART_KIND, "title": "Marina Row", "text": "End of Part One",
                            "colour": [46, 96, 128]}),
])
def test_each_card_draws(channel, mode, card):
    pygame.init()
    canvas = pygame.Surface((320, 180))
    v = scenes.View(show=M.id)
    v.mode, v.scene, v.slot_id = mode, card, 7
    for t in (0.0, 5.0, 14.0, 20.0, 26.0):
        scenes.SCENES[mode](canvas, v, t)


def test_the_bumper_is_the_themes_first_bars_and_the_logo_lands_on_its_notes(channel):
    """Until 2026-12-15 the bumper borrowed The Inquiry's minor cello; now the theme's own first bars
    (assets/music/ident_marina.wav), and the logo's five pieces land on their notes."""
    from newsroom import assets, jingle

    assert assets.IDENT_MUSIC[M.id] == M.id and (assets.MUSIC / f"ident_{M.id}.wav").exists()
    assert scenes.ident_onsets(M.id) == soap_cards.IDENT_ONSETS and len(soap_cards.IDENT_ONSETS) == 5
    assert jingle.has_voicing(M.id)
    assert scenes.ident_onsets("wits") == jingle.onsets(voicing="wits")             # the others as they were
    assert scenes.ident_onsets("openmic") == jingle.onsets(voicing="news")


def test_undo_takes_the_soaps_onsets_away():
    from newsroom import jingle

    undo = entertainment.use()
    undo()
    assert M.id not in jingle.ONSETS and M.id not in workers.READY_HOOKS and M.id not in player.BREAK_HOOKS
    assert soap_cards.TITLES_MODE not in scenes.SCENES


def test_titles_made_before_the_booking_take_it_up_as_they_play(channel, music, monkeypatch):
    """A scratch night (2026-12-15) booked the episode four minutes after its titles were made: they aired with no
    "Episode 6" under the title."""
    w = world_mod.seed()
    monkeypatch.setattr(world_mod, "_WORLD", w)
    hook = workers.READY_HOOKS[M.id]
    titles = hook(Segment(slot_id=1, type=T.bumper, show=M.id, brief="titles"), w)
    credits = hook(Segment(slot_id=2, type=T.bumper, show=M.id, brief="credits"), w)
    v = scenes.View(show=M.id)
    player.VIEW_HOOKS[M.id](titles, v, 0)
    assert "episode" not in v.scene and v.scene["booked"] is False                       # not booked: no episode
    ep = _booked(w, monkeypatch)
    player.VIEW_HOOKS[M.id](titles, v, 0)
    assert v.scene["episode"] == ep["number"] and v.scene["episode_title"] == ep["title"] and v.scene["booked"]
    player.VIEW_HOOKS[M.id](credits, v, 0)
    assert v.scene["set"] == ep["scenes"][-1]["set"]
    assert {ch for ch, _ in v.scene["cast"]} == {who for sc in ep["scenes"] + ep["spares"] for who in sc["characters"]}
