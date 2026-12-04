"""The Christmas days on scratch towns (2026-12-04, LAUNCH.md week 5): what the first runs with the model found.
The model is off (conftest): nothing goes to the network."""
from __future__ import annotations

import time
from datetime import date, datetime

import pytest

from newsroom import christmas, schedule, tides, writers
from newsroom.buffer import Buffer
from newsroom.models import Segment, SegmentType as T
from newsroom.producer import Producer

DAY, BOXING = date(2026, 12, 25), date(2026, 12, 26)


def _at(d: date, h: int, m: int = 0) -> float:
    return time.mktime((d.year, d.month, d.day, h, m, 0, 0, 0, -1))


@pytest.fixture
def by_calendar(monkeypatch):
    monkeypatch.delenv("NEWSROOM_SPECIAL_DAY", raising=False)


def _plan(start_ts: float, until_show: str, ratio: float = 0.5, most: int = 80) -> list[Segment]:
    """Slots as planned when every item runs `ratio` of its target (about what Haiku wrote on the scratch runs),
    up to and including the first slot of `until_show`."""
    p = Producer(Buffer(), 600, start_ts=start_ts)
    out: list[Segment] = []
    for _ in range(most):
        seg = p.plan_one()
        if seg.type is not T.bumper:
            p.cursor_ts -= seg.target_s * (1 - ratio)
        out.append(seg)
        if seg.show == until_show:
            break
    return out


def test_the_mayors_message_airs_once_and_christmases_past_starts_early(by_calendar):
    """The message came in at 2-3 minutes of its ten, and the show wrapped to the top: bumper, Dana's line and the
    message three times, then 'that was the Mayor's message' (the scratch Christmas Day, 2026-12-04)."""
    slots = _plan(_at(DAY, 15, 0) + 5, "past")
    mayor = [s for s in slots if s.show == "mayor"]
    assert [s.type for s in mayor] == [T.bumper, T.links, T.interview, T.links]
    assert mayor[-1].brief.startswith("Dana: that was the Mayor's message")
    assert slots[-1].show == "past" and slots[-1].nominal_start_ts < _at(DAY, 15, 10)


def test_past_still_runs_to_four_after_starting_early(by_calendar):
    """The handover gives Christmases Past its own end, not the Mayor's: it isn't closed at ten past three."""
    p = Producer(Buffer(), 600, start_ts=_at(DAY, 15, 0) + 5)
    shows = []
    while p.cursor_ts < _at(DAY, 15, 55):
        seg = p.plan_one()
        if seg.type is not T.bumper:
            p.cursor_ts -= seg.target_s / 2
        shows.append((seg.show, seg.part))
    past = [part for show, part in shows if show == "past"]
    assert past[1] == "open" and "close" not in past      # after its bumper


def test_a_show_without_once_still_wraps_to_the_top():
    assert not schedule.SHOWS["news"].once and christmas.MAYOR.once


def test_no_ferry_on_christmas_day_and_back_on_boxing_day():
    f = tides.ferry(DAY)
    assert f["suspended"] == "no crossings on Christmas Day" and not f["sailings"]
    assert "not running at all today" in tides.ferry_now(datetime(2026, 12, 25, 9, 40))
    assert tides.ferry(BOXING)["sailings"] and not tides.ferry(date(2026, 12, 24))["suspended"]


def test_every_christmas_programme_with_a_loop_remembers_its_day(by_calendar):
    """None did: the service interviewed the organist three times by 10:30, as two different people, and the wren
    hunt was told twice in Hugh's hour, under the same title."""
    for show in christmas.NEW_SHOWS:
        assert bool(writers.remembers(show)) is not show.once, show.id
    days = [v for _, versions in christmas.DAYS.values() for v in versions.values()]
    assert all(writers.remembers(v) for v in days if v.id not in ("sport",)), [v.id for v in days if not writers.remembers(v)]
    # Full Time's two Boxing Day editions share the day's memory, so it has none (its 18:45 has the afternoon's
    # results); it goes round about fourteen times in its hour at two, so each item rotates five or six briefs
    full_time = christmas.DAYS[christmas.BOXING][1]["sport"]
    loop = full_time.pattern[full_time.loop_from:]
    assert all(len(schedule.as_item(i).brief) >= 5 for i in loop)
    # Christmas morning remembers; every other morning is as it was
    assert writers.remembers(schedule.get("breakfast", _at(DAY, 7, 30))) and not writers.remembers(schedule.SHOWS["breakfast"])


def test_a_tale_is_told_once_an_hour():
    """Nine tales on lists of six and three: the second list came round from the fourth lap (the wren hunt twice by
    20:20), and the tales ran half their length."""
    first, second = (schedule.as_item(e).brief for e in christmas.TALES.pattern[christmas.TALES.loop_from:][:2])
    assert len(first) == len(second) == 7 and len(set(first) | set(second)) == 14
    assert writers.line_cap("tales", T.links) == 16


def test_no_loop_goes_back_to_an_opening_and_the_service_ends_only_at_its_close():
    for _, versions in christmas.DAYS.values():
        for show in [*versions.values(), *christmas.NEW_SHOWS]:
            assert show.once or not any(schedule.as_item(e).part == "open" for e in show.pattern[show.loop_from:]), show.title
    loop = [b for e in christmas.CAROLS.pattern[christmas.CAROLS.loop_from:]
            for b in (lambda b: b if isinstance(b, tuple) else (b,))(schedule.as_item(e).brief)]
    assert not any("ending" in b or "bells" in b for b in loop)
    assert "bells ring" in christmas.CAROLS.closing[0].brief


def test_the_christmas_programmes_know_what_is_on_at_christmas():
    """Told "nothing on in town for this programme", Dana opened the Mayor's message with "nothing else is on in
    town for the next few days", on Christmas Day."""
    from newsroom import calendar

    for show in christmas.NEW_SHOWS:
        assert "Christmas Day, today" in calendar.for_prompt(show.id, datetime(2026, 12, 25, 15, 1)), show.id
    assert "Christmas Eve, today" in calendar.for_prompt("news", datetime(2026, 12, 24, 21, 0))
    assert "Boxing Day, today" in calendar.for_prompt("sport", datetime(2026, 12, 26, 14, 0))
