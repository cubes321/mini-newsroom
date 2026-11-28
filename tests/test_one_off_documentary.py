"""tools/one_off.py's documentary format: the script's staging marks, who is in each shot, the segments' cues, and
the view and the picture they make. Silent stand-in lines; nothing is voiced."""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame  # noqa: E402
import pytest  # noqa: E402

from newsroom import locations, player as player_mod, scenes, world as world_mod  # noqa: E402
from newsroom.buffer import Buffer  # noqa: E402
from newsroom.models import SegmentType  # noqa: E402
from newsroom.player import Player  # noqa: E402

_spec = importlib.util.spec_from_file_location("one_off",
                                               Path(__file__).resolve().parent.parent / "tools" / "one_off.py")
one_off = importlib.util.module_from_spec(_spec)
sys.modules["one_off"] = one_off
_spec.loader.exec_module(one_off)

SPEC = """
programme = "The Test Story"
headline = "The Test Story"
presenter = "Hugh Tremayne"
show = "news"
format = "documentary"
bumper = false
strand = "WTV DOCUMENTARY"
standfirst = "How it began"
[cast.HUGH]
speaker = "historian"
caption = "Historian"
[cast.DANA]
speaker = "anchor"
set = "studio_interview"
caption = "Co-founder"
[cast.CLIVE]
speaker = "mag_b"
set = "studio_interview"
caption = "Co-founder"
[cast.VINCENT]
speaker = "late_host"
set = "studio_late"
"""

SCRIPT = """# The Test Story

## Notes

Not read: no spoken lines here.

## Intro

[archive: Wexley Sound · 2009]
@ studio_phonein

DANA: Good evening.

CLIVE (happy): Twelve.

[now]
@ harbour

HUGH: That was the first broadcast.

[title]
HUGH: This is the story.

## 1. The cuts

@ seafront (dusk)

HUGH: Four thousand miles west.

DANA: News Six at Six.

CLIVE: Clive's Curiosities.

HUGH: Then it was sold.

DANA: By email.

[archive: The storm · 2010]
@ harbour (night)

VINCENT: On the harbour wall.

[now]

VINCENT: Everyone I knew.

## Outro

HUGH: Goodnight.

---

HUGH: not read, after the checks line.
"""


@pytest.fixture
def folder(tmp_path):
    (tmp_path / "special.toml").write_text(SPEC, encoding="utf-8")
    (tmp_path / "script.md").write_text(SCRIPT, encoding="utf-8")
    return tmp_path


def _stage(folder):
    spec, _ = one_off.parse(folder)
    return spec, one_off.staging(folder, spec)


def test_staging_lines_up_with_the_spoken_lines(folder):
    spec, sections = one_off.parse(folder)
    stage = one_off.staging(folder, spec)
    assert [len(s) for s in stage] == [len(lines) for _, lines in sections] == [4, 7, 1]
    assert [e["who"] for e in stage[1]] == [k for k, _, _ in sections[1][1]]


def test_the_presenter_is_where_the_last_mark_says_and_the_interviewees_on_their_sets(folder):
    _, stage = _stage(folder)
    intro, cuts, outro = stage
    assert [(e["place"], e["tod"]) for e in intro[2:]] == [("harbour", "day")] * 2
    assert [(e["who"], e["place"], e["tod"]) for e in cuts[:3]] == [
        ("HUGH", "seafront", "dusk"), ("DANA", "studio_interview", "day"), ("CLIVE", "studio_interview", "day")]
    assert cuts[6]["place"] == "studio_late"                     # back from the archive: Vincent's own set
    assert (outro[0]["place"], outro[0]["tod"]) == ("seafront", "dusk")    # Hugh stays where he was


def test_an_archive_passage_is_shot_where_its_own_mark_says_and_ends_at_now(folder):
    _, stage = _stage(folder)
    intro, cuts, _ = stage
    assert [(e["place"], e["archive"]) for e in intro[:2]] == [("studio_phonein", "Wexley Sound · 2009")] * 2
    assert intro[2]["archive"] == ""
    assert (cuts[5]["place"], cuts[5]["tod"], cuts[5]["archive"]) == ("harbour", "night", "The storm · 2010")
    assert cuts[6]["archive"] == ""
    assert [e["title"] for e in intro] == [False, False, False, True]


def test_a_line_with_nowhere_to_be_is_refused(tmp_path):
    (tmp_path / "special.toml").write_text(SPEC, encoding="utf-8")
    (tmp_path / "script.md").write_text("## Intro\n\nHUGH: Hello.\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="no `@ <place>`"):
        _stage(tmp_path)


def test_a_set_shows_the_run_of_speakers_on_it_and_a_place_only_the_speaker(folder):
    _, stage = _stage(folder)
    one_off.shots(stage, {**locations.MARKS, **one_off.DOC_MARKS})
    intro, cuts, _ = stage
    assert [e["people"] for e in intro[:2]] == [["anchor", "mag_b"]] * 2      # the two at the desk
    assert intro[2]["people"] == ["historian"]
    # Dana then Clive on the interview set: a two-shot; Dana alone after Hugh: her alone
    assert [e["people"] for e in cuts[1:3]] == [["anchor", "mag_b"]] * 2
    assert cuts[4]["people"] == ["anchor"]
    assert cuts[5]["people"] == ["late_host"]                    # the harbour has no marks: the speaker alone


def test_a_pair_keep_their_chairs_whoever_speaks_first(folder):
    _, stage = _stage(folder)
    stage[1][1], stage[1][2] = stage[1][2], stage[1][1]          # Clive first this time
    one_off.shots(stage, {**locations.MARKS, **one_off.DOC_MARKS}, ["HUGH", "DANA", "CLIVE", "VINCENT"])
    assert stage[1][1]["people"] == ["anchor", "mag_b"]          # Dana still at the host mark


def _voiced(folder, spec):
    """segments.json's shape, with a silent stand-in length for each line."""
    _, sections = one_off.parse(folder)
    return {"sections": [{"heading": h, "lines": [
        {"speaker": spec["cast"][k]["speaker"], "text": t, "mood": m, "duration_s": 2.0} for k, t, m in lines]}
        for h, lines in sections]}


def test_the_segments_carry_the_cards_the_captions_and_the_archive(folder):
    spec, _ = one_off.parse(folder)
    segs = one_off.doc_segments(folder, spec, _voiced(folder, spec), 0)
    assert [s.type for s in segs] == [SegmentType.interview] * 3     # aired in slot order, not at 21:00
    assert [s.slot_id for s in segs] == [0, 1, 2]
    intro, cuts, outro = segs
    assert [l.archive for l in intro.lines] == ["Wexley Sound · 2009"] * 2 + [None] * 2

    def cues(seg, kind):
        return [(c.at_s, c.payload) for c in seg.cues if c.kind == kind]

    # the title card on the line after [title]; a PART card on the numbered section only
    assert cues(intro, "chapter") == [(6.0, {"card": True, "number": 0, "kicker": "A WEXLEY TELEVISION DOCUMENTARY",
                                              "title": "The Test Story", "standfirst": "How it began"})]
    assert cues(cuts, "chapter") == [(0.0, {"number": 1, "total": 1, "heading": "The cuts", "card": False})]
    assert cues(outro, "chapter") == []
    # the archive captioned as it starts; each person's caption once, never on an archive line
    lts = [(t, p.get("title"), p.get("subtitle")) for t, p in cues(intro, "lower_third")]
    assert lts == [(0.0, "Wexley Sound · 2009", "Archive"), (4.0, "Hugh Tremayne", "Historian"), (10.0, None, None)]
    names = [p.get("title") for _, p in cues(cuts, "lower_third") if p]
    assert names == ["Dana Ferris", "Clive Ashdown", "The storm · 2010"]
    assert not [p for _, p in cues(outro, "lower_third") if p]           # Hugh was captioned in the Intro
    assert set(cuts.work["doc"]) == {one_off.line_key(l.speaker, l.text) for l in cuts.lines}


def test_a_caption_comes_down_unless_the_next_comes_sooner(folder):
    spec, _ = one_off.parse(folder)
    intro = one_off.doc_segments(folder, spec, _voiced(folder, spec), 0)[0]
    times = [(c.at_s, bool(c.payload)) for c in intro.cues if c.kind == "lower_third"]
    assert times == [(0.0, True), (4.0, True), (10.0, False)]   # the archive's gives way to Hugh's at 4 s


def test_the_view_and_the_picture_follow_the_staging(folder, monkeypatch):
    spec, _ = one_off.parse(folder)
    monkeypatch.setattr(player_mod, "VIEW_HOOKS", dict(player_mod.VIEW_HOOKS))
    monkeypatch.setattr(scenes, "SPECIAL_SHOTS", dict(scenes.SPECIAL_SHOTS))
    monkeypatch.setattr(locations, "MARKS", dict(locations.MARKS))
    one_off.register_documentary(spec)
    segs = one_off.doc_segments(folder, spec, _voiced(folder, spec), 0)
    pygame.init()
    pygame.display.set_mode((1, 1))
    p = Player(Buffer(), world_mod.load(), None, audio=False)
    canvas = pygame.Surface(scenes.CANVAS)
    seen = {}
    for seg in segs:
        p.current, p.seg_start = seg, 1000.0
        for i in range(len(seg.lines)):
            p.line_idx, p.line_start = i, 1000.0 + 2.0 * i
            v = p.view(1000.0 + 2.0 * i + 1.0)
            assert v.mode == "special"                   # Dana too: never the news desk's studio
            assert v.backdrop == v.scene["place"]
            scenes.render(canvas, v, 1.0)
            seen[(seg.part, i)] = (v.backdrop, v.tod, v.archive, v.speaker)
    assert seen[("Intro", 0)] == ("studio_phonein", "day", "Wexley Sound · 2009", "anchor")
    assert seen[("The cuts", 5)] == ("harbour", "night", "The storm · 2010", "late_host")
    assert seen[("The cuts", 0)][:2] == ("seafront", "dusk")
    # a show's other segments are left to whatever hook it had
    assert one_off.is_documentary(spec) and scenes.SPECIAL_SHOTS["news"] is one_off.draw_doc_shot


def test_the_player_airs_every_section_in_order(folder):
    """A documentary-type segment would wait for the nightly documentary's slot and never air (2026-11-28)."""
    from newsroom.models import SegmentState

    spec, _ = one_off.parse(folder)
    segs = one_off.doc_segments(folder, spec, _voiced(folder, spec), 0)
    buffer = Buffer()
    for s in segs:
        buffer.mark(s, SegmentState.ready)
    p = Player(buffer, world_mod.load(), None, audio=False)
    p._gap_item = lambda now: None                  # as air() has it: nothing between the sections
    aired, now = [], 1000.0
    while now < 1000.0 + 60.0 and not (p.current is None and p.next_slot > segs[-1].slot_id):
        p.update(now)
        if p.current is not None and (not aired or aired[-1] != p.current.slot_id):
            aired.append(p.current.slot_id)
        now += 0.25
    assert aired == [0, 1, 2]


def test_the_two_who_say_most_share_the_shot(folder):
    """The complaint: Pat three lines, Dana one, Clive one, all on the interview set in a row."""
    run = [{"who": w, "speaker": sp, "place": "studio_interview", "archive": ""}
           for w, sp in [("PAT", "mag_a"), ("DANA", "anchor"), ("PAT", "mag_a"), ("PAT", "mag_a"), ("CLIVE", "mag_b")]]
    one_off.shots([run], dict(locations.MARKS), ["HUGH", "DANA", "CLIVE", "PAT"])
    assert [e["people"] for e in run] == [["anchor", "mag_a"]] * 4 + [["mag_b"]]
