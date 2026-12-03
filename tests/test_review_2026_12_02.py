"""What the 2026-12-02 night (Channel 7, 19:00-07:00) got wrong: the overnight repeats aired yesterday evening's tide,
ferry and "tomorrow" (high water "at ten to two tomorrow morning" at 04:45; "the last ferry leaves at quarter past
eleven, so there's still a bit of time" at 05:27), and on Morning Tide a ferry re-ask brought back the pool petition
the story check had just asked away from, two bulletins running. The model is stubbed: no network."""
from __future__ import annotations

import dataclasses
import os
import time
from datetime import datetime

import pytest

from newsroom import llm, schedule, tides, workers, world as world_mod, writers
from newsroom.config import CONFIG
from newsroom.models import BulletinScript, Line, Segment, SegmentState, SegmentType as T


@pytest.fixture
def tmp_cache(tmp_path, monkeypatch):
    old = CONFIG.paths
    object.__setattr__(CONFIG, "paths", dataclasses.replace(old, cache=tmp_path, world=tmp_path / "world.json"))
    monkeypatch.setattr(world_mod, "save", lambda *a, **k: None)
    yield tmp_path
    object.__setattr__(CONFIG, "paths", old)


def _seg(text, headline="Quay Steps At Night"):
    return Segment(slot_id=1, type=T.vox_pop, show="late", headline=headline, lines=[Line(speaker="guest", text=text)])


def _ts(day, h, m):
    return datetime(2026, 12, day, h, m).timestamp()


# ------------------------------------------------------------------ the overnight repeats


def test_a_tide_or_ferry_time_gone_since_it_was_written_is_stale():
    last = "The last ferry leaves at quarter past eleven, so there's still a bit of time."
    assert tides.passed_since([last], datetime(2026, 12, 2, 22, 30), datetime(2026, 12, 3, 5, 27)) == ["quarter past eleven"]
    assert tides.passed_since([last], datetime(2026, 12, 2, 22, 30), datetime(2026, 12, 2, 22, 50)) == []
    # Not about the tide or the ferry: the Tides' kick-off, the council's hour.
    assert tides.passed_since(["The Tides are at home to Stannock Town on Saturday at three o'clock."],
                              datetime(2026, 12, 2, 22, 0), datetime(2026, 12, 3, 4, 0)) == []
    assert workers.stale_by_now(_seg(last), _ts(2, 22, 30), _ts(3, 5, 27))


def test_the_tide_told_against_the_clock_as_it_now_is_is_stale():
    """High water at 01:50 was "tomorrow morning" at 22:00 and gone by 04:45."""
    said = "Ten to two tomorrow morning is the high water, so I'd mind those steps, Kieran."
    assert workers.stale_by_now(_seg(said), _ts(2, 22, 0), _ts(3, 4, 45))


def test_tomorrow_said_before_midnight_is_stale_after_it():
    sunny = _seg("Tomorrow is sunny with a high of eleven degrees, so wrap up for the frost tonight.",
                 "Slipway Repair Pressed On Before Friday Re-pour")
    assert "tomorrow" in workers.stale_by_now(sunny, _ts(2, 22, 0), _ts(3, 0, 49)).lower()
    assert workers.stale_by_now(sunny, _ts(3, 0, 10), _ts(3, 3, 0)) is None          # written after midnight: right
    for said in ("Dolores was carrying the halyard down to the quay this evening.",
                 "The darts went six-three yesterday at the Anchor and Bell."):
        assert workers.stale_by_now(_seg(said), _ts(2, 21, 0), _ts(3, 1, 0)), said


def test_what_still_holds_at_night_is_not_stale():
    for said in ("The ferry runs every half hour from seven, with a gap round low water.",
                 "The Tides are at home to Stannock Town on Saturday at three o'clock.",
                 "Full council meets on Thursday at eight.",
                 "A clear cold night, and the frost is on the car roofs on Harrow Street tonight."):
        assert workers.stale_by_now(_seg(said), _ts(2, 22, 0), _ts(3, 4, 0)) is None, said


def test_the_overnight_repeats_leave_out_what_has_gone_stale(tmp_cache, monkeypatch):
    now = _ts(3, 5, 27)
    shift = now - time.time()
    monkeypatch.setattr(schedule, "now", lambda: now)
    for key, headline, text in (
            ("ferry", "Late Crowd On The Quay Steps", "The last ferry leaves at quarter past eleven, so there's time."),
            ("tomorrow", "Clear Skies Tonight", "Tomorrow is sunny with a high of eleven degrees."),
            ("fine", "Sailmaker Stitches By Hand", "Bernard Moss has sewn the sail over a fortnight.")):
        wav = tmp_cache / f"{key}_00.wav"
        wav.write_bytes(b"")
        workers._save_cached(Segment(slot_id=1, type=T.bulletin, show="news", state=SegmentState.ready,
                                     headline=headline, lines=[Line(speaker="anchor", text=text, wav_path=wav)]), key)
        t = _ts(2, 22, 30) - shift
        os.utime(tmp_cache / f"{key}.json", (t, t))
    heads = {workers.repeat_segment(Segment(slot_id=9, type=T.repeat, show="overnight")).headline for _ in range(30)}
    assert heads == {"Sailmaker Stitches By Hand"}


# ------------------------------------------------------------------ the story check, kept through later asks


def _bulletin(headline, text="And more on that this morning."):
    return BulletinScript.model_validate({"headline": headline, "lower_third": "Morning Tide",
                                          "lines": [{"speaker": "anchor", "text": text}]})


def _with_tides(monkeypatch):
    """Every prompt carries the tides, so the tide check runs; a slip is any line about the lamps."""
    build = writers.build_prompt

    def built(*a, **k):
        system, user = build(*a, **k)
        return system, user + "\n\nTIDES AT PORT WEXLEY. It is 06:46."
    monkeypatch.setattr(writers, "build_prompt", built)
    monkeypatch.setattr(writers.tides, "tense_slips",
                        lambda said, now, sky=None: ["the ferry"] if any("lamps" in s.lower() for s in said) else [])


def test_a_tide_re_ask_that_goes_back_to_a_story_just_covered_is_not_taken(monkeypatch):
    """Slot 646, 2026-12-03 06:46: told NOT the pool petition (on Morning Tide two items before), the writer gave the
    Quay Steps lamps with a ferry slip; asked again over the ferry, it gave the pool petition again, and that aired."""
    _with_tides(monkeypatch)
    w = world_mod.seed()
    w.record_aired("bulletin", "Pool Petition Nears A Thousand Names", None, "Pool petition.", show="breakfast")
    replies = iter([_bulletin("Pool Petition Nears A Thousand Names"),
                    _bulletin("Quay Steps Lamps Still Dark", "The lamps are dark and the ferry is not running."),
                    _bulletin("Pool Petition Nears A Thousand Names")])
    asked = []
    monkeypatch.setattr(llm, "complete_json", lambda task, schema, system, user: asked.append(user) or next(replies))
    seg = Segment(slot_id=646, type=T.bulletin, show="breakfast", target_s=35)
    writers.script_segment(seg, w)
    assert len(asked) == 3
    assert seg.headline == "Quay Steps Lamps Still Dark"


def test_a_tide_re_ask_on_another_story_is_still_taken(monkeypatch):
    _with_tides(monkeypatch)
    w = world_mod.seed()
    w.record_aired("bulletin", "Pool Petition Nears A Thousand Names", None, "Pool petition.", show="breakfast")
    replies = iter([_bulletin("Pool Petition Nears A Thousand Names"),
                    _bulletin("Quay Steps Lamps Still Dark", "The lamps are dark and the ferry is not running."),
                    _bulletin("Gannet Back On The Water")])
    monkeypatch.setattr(llm, "complete_json", lambda task, schema, system, user: next(replies))
    seg = Segment(slot_id=647, type=T.bulletin, show="breakfast", target_s=35)
    writers.script_segment(seg, w)
    assert seg.headline == "Gannet Back On The Water"


def test_a_story_still_just_covered_at_the_end_is_said_in_the_log(monkeypatch, caplog):
    w = world_mod.seed()
    w.record_aired("bulletin", "Pool Petition Nears A Thousand Names", None, "Pool petition.", show="breakfast")
    monkeypatch.setattr(llm, "complete_json",
                        lambda task, schema, system, user: _bulletin("Pool Petition Nears A Thousand Names"))
    with caplog.at_level("WARNING", logger="newsroom.writers"):
        writers.script_segment(Segment(slot_id=648, type=T.bulletin, show="breakfast", target_s=35), w)
    assert "still a story just covered" in caplog.text
