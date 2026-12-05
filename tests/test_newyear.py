"""New Year's Eve and New Year's Day: days of their own, chosen by the calendar (newyear.py, docs/NEW_YEAR.md).
The model is off (conftest): the stand-in scripts show each item is wired; nothing goes to the network."""
from __future__ import annotations

import re
import time
from datetime import date

import pytest

from newsroom import assets, calendar, newyear, schedule, writers, world as world_mod
from newsroom.buffer import Buffer
from newsroom.models import Segment, SegmentType as T
from newsroom.producer import Producer

EVE, DAY, BEFORE, AFTER = date(2026, 12, 31), date(2027, 1, 1), date(2026, 12, 30), date(2027, 1, 2)
WALL = newyear.HARBOUR_WALL


def _at(d: date, h: int, m: int = 0, s: int = 0) -> float:
    return time.mktime((d.year, d.month, d.day, h, m, s, 0, 0, -1))


MIDNIGHT = _at(DAY, 0)


@pytest.fixture
def by_calendar(monkeypatch):
    monkeypatch.delenv("NEWSROOM_SPECIAL_DAY", raising=False)     # the calendar decides, as on air


def test_the_two_days_follow_the_calendar(by_calendar):
    sid = lambda d, h, m=0: schedule.show_at(_at(d, h, m)).id
    assert [sid(EVE, h, m) for h, m in ((21, 30), (22, 30), (23, 10), (23, 45))] == ["news", "late", "late", WALL.id]
    assert sid(DAY, 0, 15) == WALL.id and sid(DAY, 1) == "overnight" and sid(DAY, 6, 30) == "breakfast"
    assert schedule.show_end(_at(EVE, 23, 45)) == _at(DAY, 0, 30)          # one programme across midnight
    assert schedule.next_start(WALL.id, _at(DAY, 0, 10)) == "00:30"
    assert sid(BEFORE, 23, 10) == "news" and sid(AFTER, 0, 15) == "overnight"   # the days either side are ordinary
    names = lambda d: {o.event.name for o in calendar.events_on(d)}
    assert {newyear.EVE} <= names(EVE) and {newyear.DAY, "New Year's Day Dip"} <= names(DAY)


def test_midnight_at_the_harbour_wall_carries_on_through_midnight_with_one_countdown(by_calendar):
    """The same programme in both days' grids: one opening, one countdown at 23:59:50, and the rest after it."""
    p = Producer(Buffer(), 600, start_ts=_at(EVE, 23, 25))
    segs = []
    while p.cursor_ts < _at(DAY, 0, 35):
        segs.append(p.plan_one())
    wall = [s for s in segs if s.show == WALL.id]
    assert sum(s.type is T.bumper for s in wall) == 1 and sum(s.part == "open" for s in wall) == 1
    pins = [s for s in wall if s.work.get("pin") == "countdown"]
    assert len(pins) == 1 and pins[0].nominal_start_ts == pins[0].work["at_ts"] == MIDNIGHT - 10
    assert pins[0].work["beat_s"] == 1.0
    assert any(s.part == "close" for s in wall) and segs[-1].show == "overnight"
    assert any(s.nominal_start_ts > MIDNIGHT and s.part != "close" for s in wall)    # it goes on into 2027


def test_the_fireworks_are_still_to_come_before_midnight_and_going_up_after(by_calendar):
    assert "The fireworks go up at midnight: not yet." in schedule.on_location(WALL, _at(EVE, 23, 45))
    assert "GOING UP OVERHEAD RIGHT NOW" in schedule.on_location(WALL, _at(DAY, 0, 5))
    assert "The fireworks are over" in schedule.on_location(WALL, _at(DAY, 0, 25))
    assert "After the programme, at 00:30" in schedule.on_location(WALL, _at(EVE, 23, 45))


def test_the_programme_remembers_its_half_hour_before_midnight(monkeypatch):
    """The day rolls when an item is written past twelve: Midnight on the Quay and the harbour wall forgot their
    first half hour, and their guests could come round again."""
    w = world_mod.seed()
    w.last_date = "2026-12-31"
    w.record_aired("interview", "Seventy New Years on the Wall", None, "...", show=WALL.id, brief="b")
    w.last_date = "2027-01-01"
    monkeypatch.setattr(schedule, "now", lambda: _at(DAY, 0, 10))
    assert "Seventy New Years on the Wall" in writers._show_so_far(w, WALL, T.interview, "")
    monkeypatch.setattr(schedule, "now", lambda: _at(DAY, 1, 10))
    assert writers._show_so_far(w, WALL, T.interview, "") == ""


def test_every_item_has_a_prompt_and_a_stand_in_in_its_cast(by_calendar):
    w = world_mod.seed()
    for show in newyear.NEW_SHOWS:
        for e in show.pattern + show.closing:
            item = schedule.as_item(e)
            if item.type in (T.bumper, T.ad_break):
                continue
            assert "THE YEAR: it is New Year's Eve 2026" in writers.SHOW_SYSTEMS[show.id][item.type]
            assert writers._PLACE[(show.id, item.type)]
            brief = item.brief if isinstance(item.brief, str) else item.brief[0]
            seg = Segment(slot_id=1, type=item.type, show=show.id, part=item.part, brief=brief, target_s=60,
                          nominal_start_ts=_at(EVE, 23, 40))
            writers.script_segment(seg, w)
            assert seg.lines and {l.speaker for l in seg.lines} <= set(show.cast_for(item.type)) | {"guest"}, (
                show.id, item.type, {l.speaker for l in seg.lines})


def test_the_new_programmes_have_idents_on_a_shows_music():
    for show in newyear.NEW_SHOWS:
        assert show.id in assets.IDENTS and assets.IDENT_MUSIC[show.id] in assets.IDENTS
        assert show.id in calendar.NEWYEAR and show.id in schedule.SHOWS


def test_the_loop_reads_right_on_both_sides_of_midnight_and_goes_round_each_subject_about_twice():
    """No "this year", "next year", "tonight" or "tomorrow" in a lap: the hour runs into 2027. The laps budget at
    half the targets (Haiku's), as docs/NEW_YEAR.md asks of every slot."""
    for e in WALL.pattern[WALL.loop_from:]:
        for brief in e.brief:
            assert not re.search(r"\b(this|next|last) year\b|\btonight\b|\btomorrow\b", brief, re.I), brief
    budget = newyear.laps(WALL, 3600)
    assert budget["laps"] / budget["fewest"] <= 2.5
    assert [(day, s.id, slot) for day, s, slot in newyear._slots()] == [(newyear.EVE, WALL.id, 3600.0)]
