"""What the 2026-12-05 night (Channel 7, Saturday 21:05 to Sunday 09:05) got wrong: the day's football result led about
25 of the news's bulletins, one every lap; the overnight repeats counted six copies of one bulletin as six pieces and
aired "at home today" on Sunday; Tobias Penrose's caption kept the job the log said it had taken off; and on Morning
Tide a re-ask over words said aloud brought back a chat from 07:20. The model is stubbed: no network."""
from __future__ import annotations

import dataclasses
import os
import random
import time
from datetime import datetime
from types import SimpleNamespace

import pytest

from newsroom import llm, schedule, workers, world as world_mod, writers
from newsroom.config import CONFIG
from newsroom.models import BulletinScript, Line, Segment, SegmentState, SofaScript, SegmentType as T


@pytest.fixture
def tmp_cache(tmp_path, monkeypatch):
    old = CONFIG.paths
    object.__setattr__(CONFIG, "paths", dataclasses.replace(old, cache=tmp_path, world=tmp_path / "world.json"))
    monkeypatch.setattr(world_mod, "save", lambda *a, **k: None)
    workers._recent_repeats.clear()
    yield tmp_path
    workers._recent_repeats.clear()
    object.__setattr__(CONFIG, "paths", old)


def _ts(day, h, m):
    return datetime(2026, 12, day, h, m).timestamp()


def _bulletin(headline, text="And there's more on that later."):
    return BulletinScript.model_validate({"headline": headline, "lower_third": "Port Wexley News",
                                          "lines": [{"speaker": "anchor", "text": text}]})


# ------------------------------------------------------------------ the day's result, rested like the weather


def test_a_result_is_known_by_a_club_and_a_result_word():
    for h in ("Tides Beat Stannock Three Nil At Home", "Tides Win Three Nil and Boathook Returns",
              "Wreckers Fall Short Against Greymouth", "Tides Keep A Clean Sheet On The Harbour Front",
              "Wreckers Thrash Lowmoor 38-22 at Home", "Tides Hold Second After Three Nil Win"):
        assert writers.result_led(h), h
    for h in ("Big Spring Tides Fill the Harbour at First Light", "Tide Tables Change on the Fish Quay",
              "Tides Away at Polgrey, Wreckers Off to Saltby", "A Quick Quiz on the Tides, the Wreckers and the Council",
              "Ferryman Win Wexley Wits, 124 Chalked Up", "Ferry trip, neap tides and a weekend walk to try",
              "Comedian Felix Quarry brings Lost at Sea Level to the Tidewater"):
        assert not writers.result_led(h), h


def test_after_two_results_the_news_is_told_and_asked_away_from_a_third(monkeypatch):
    """21:38 to 21:59: the Tides' result led each lap's bulletin, and later came back as "Tides Win Three Nil and
    <the story asked for>"."""
    w = world_mod.seed()
    for h in ("Tides Beat Stannock Three Nil At Home", "Lifeboat Crew Set For Slipway Return Monday",
              "Tides Win Three Nil, Wreckers Fall Short"):
        w.record_aired("bulletin", h, None, h, show="news")
    replies = iter([_bulletin("Tides Win Three Nil and Boathook Returns"), _bulletin("The Boathook Comes Back Spliced")])
    asked = []
    monkeypatch.setattr(llm, "complete_json", lambda task, schema, system, user: asked.append(user) or next(replies))
    seg = Segment(slot_id=216, type=T.bulletin, show="news", target_s=35)
    writers.script_segment(seg, w)
    assert "NOT THE SPORT" in asked[0]
    assert seg.headline == "The Boathook Comes Back Spliced"


def test_one_result_is_still_news(monkeypatch):
    w = world_mod.seed()
    w.record_aired("bulletin", "Tides Beat Stannock Three Nil At Home", None, "The Tides won.", show="news")
    # Three other items since: a result straight after one rests since the 12-06 night (test_review_2026_12_06).
    for h in ("Coast Road Frost Warning Stands", "Bell Practice Still Short of Ringers", "Sailmaker Waits On Cupboards"):
        w.record_aired("bulletin", h, None, h, show="news")
    asked = []
    monkeypatch.setattr(llm, "complete_json", lambda task, schema, system, user:
                        asked.append(user) or _bulletin("Tides Win Three Nil, Wreckers Fall Short"))
    seg = Segment(slot_id=48, type=T.bulletin, show="news", target_s=35)
    writers.script_segment(seg, w)
    assert "NOT THE SPORT" not in asked[0] and seg.headline == "Tides Win Three Nil, Wreckers Fall Short"


# ------------------------------------------------------------------ the overnight repeats


def _cached(tmp_cache, key, headline, text, written):
    wav = tmp_cache / f"{key}_00.wav"
    wav.write_bytes(b"")
    workers._save_cached(Segment(slot_id=1, type=T.bulletin, show="news", state=SegmentState.ready,
                                 headline=headline, lines=[Line(speaker="anchor", text=text, wav_path=wav)]), key)
    os.utime(tmp_cache / f"{key}.json", (written, written))


def test_copies_of_one_bulletin_are_one_repeat_and_its_near_twin_waits_too(tmp_cache, monkeypatch):
    """Six copies of "Tides Beat Stannock Three Nil At Home" were six candidates, each new to the recent list."""
    now = _ts(6, 3, 0)
    shift = now - time.time()
    monkeypatch.setattr(schedule, "now", lambda: now)
    for i in range(6):
        _cached(tmp_cache, f"tides{i}", "Tides Beat Stannock Three Nil At Home",
                "The Tides beat Stannock Town three nil at home.", _ts(5, 21, 30 + i) - shift)
    _cached(tmp_cache, "twin", "Tides Beat Stannock Three Nil", "The Tides beat Stannock Town 3-0.",
            _ts(5, 21, 50) - shift)
    _cached(tmp_cache, "sail", "Sailmaker Stitches By Hand", "Bernard Moss has sewn the sail.", _ts(5, 22, 0) - shift)
    for seed in range(8):
        random.seed(seed)
        workers._recent_repeats.clear()
        heads = [workers.repeat_segment(Segment(slot_id=9, type=T.repeat, show="overnight")).headline for _ in range(2)]
        assert sum(h.startswith("Tides") for h in heads) == 1, heads


def test_today_said_before_midnight_is_stale_after_it():
    seg = Segment(slot_id=1, type=T.bulletin, show="news", headline="Tides Win Three Nil, Wreckers Fall Short",
                  lines=[Line(speaker="anchor", text="The Tides beat Stannock Town three nil at home today.")])
    assert "today" in workers.stale_by_now(seg, _ts(5, 21, 30), _ts(6, 3, 0)).lower()
    assert workers.stale_by_now(seg, _ts(6, 0, 30), _ts(6, 3, 0)) is None             # written after midnight


# ------------------------------------------------------------------ a caption kept to the record


def test_a_drifted_job_in_the_caption_is_put_back_to_the_record():
    """22:44: "Tobias Penrose, Boathouse Keeper" aired though the log said his record's job was kept on screen."""
    script = SimpleNamespace(lower_third="Tobias Penrose, Boathouse Keeper")
    writers._keep_to_record(script, ("Tobias Penrose", "boathouse keeper, Penrose boathouse",
                                     "harbour hand, Port Wexley harbour office"), True)
    assert script.lower_third == "Tobias Penrose, harbour hand, Port Wexley harbour office"
    other = SimpleNamespace(lower_third="Tobias Penrose on the Mariner's Gale")
    writers._keep_to_record(other, ("Tobias Penrose", "boathouse keeper", "harbour hand"), True)
    assert other.lower_third == "Tobias Penrose on the Mariner's Gale"      # names him, and no job to put right


# ------------------------------------------------------------------ a later re-ask that brings a chat back


def _sofa(headline, text):
    return SofaScript.model_validate({"headline": headline, "lower_third": "Morning Tide",
                                      "lines": [{"speaker": "host_a", "text": text},
                                                {"speaker": "host_b", "text": "Go on then, Rosie."}]})


def test_a_re_ask_over_words_said_aloud_that_brings_back_a_chat_is_not_taken(monkeypatch):
    """Slot 642, 07:53: asked again over "so what's on the ..." words, the sofa gave 07:20's Academy books again."""
    w = world_mod.seed()
    w.record_aired("sofa", "Greymouth Academy Pupils Raise Money for New Books", None, "Books.", show="breakfast")
    replies = iter([_sofa("Free Hot Chocolate at the Lifeboat Shed Slipway",
                          "In this item, the lifeboat crew are handing out hot chocolate on the slipway."),
                    _sofa("Greymouth Academy Pupils Raise Money for New Books", "The Academy pupils are at it again.")])
    monkeypatch.setattr(llm, "complete_json", lambda task, schema, system, user: next(replies))
    seg = Segment(slot_id=642, type=T.sofa, show="breakfast", target_s=40)
    writers.script_segment(seg, w)
    assert seg.headline == "Free Hot Chocolate at the Lifeboat Shed Slipway"
