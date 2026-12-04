"""Items pinned to the clock (schedule.Show.pinned, docs/NEW_YEAR.md, 2026-12-04): the bells at midnight on Christmas
Eve, on the second. Producer, buffer and player on a fake clock, with a fake writer that writes every item at a share
of its target, one at a time, the way Haiku's came in on the scratch runs. The model is off (conftest)."""
from __future__ import annotations

import time
from dataclasses import replace
from datetime import date

import pytest

from newsroom import christmas, schedule, world as world_mod, writers
from newsroom.buffer import Buffer
from newsroom.models import Line, Segment, SegmentState, SegmentType as T
from newsroom.player import PIN_HOLD_S, Player
from newsroom.producer import Producer

EVE = date(2026, 12, 24)


def _at(d: date, h: int, m: int = 0, s: int = 0) -> float:
    return time.mktime((d.year, d.month, d.day, h, m, s, 0, 0, -1))


MIDNIGHT = _at(date(2026, 12, 25), 0)


@pytest.fixture
def by_calendar(monkeypatch):
    monkeypatch.delenv("NEWSROOM_SPECIAL_DAY", raising=False)


class _Nothing:
    def pick(self, *a, **k):
        return None


def _lines(total: float, each: float = 8.0) -> list[LiveLine]:
    n = max(1, round(total / each))
    return [Line(speaker="anchor", text=f"line {i}", duration_s=total / n) for i in range(n)]


def _run(start: float, until: float, ratio: float, write_s: float = 15.0):
    """Air from `start` to `until`. The writer takes `write_s` an item, in slot order; an item runs `ratio` of its
    target (a bumper its whole target, the pin two lines of six seconds)."""
    buf = Buffer()
    prod = Producer(buf, 600, start_ts=start)
    pl = Player(buf, world_mod.seed(), prod, audio=False, ads=_Nothing(), cont=_Nothing())
    prod.on_air_left = pl.time_left
    started, lines, cuts = [], [], []
    real_start, real_play, real_cut = pl._start, pl._play_line, pl._cut_to

    def start_(seg, now, **k):
        started.append((now, seg.slot_id, seg.work.get("pin")))
        real_start(seg, now, **k)

    def play_(now):
        lines.append((now, pl.current.slot_id, pl.line_idx))
        real_play(now)

    def cut_(pin, now):
        cuts.append((now, pl.current.slot_id if pl.current else None, pin.slot_id))
        real_cut(pin, now)

    pl._start, pl._play_line, pl._cut_to = start_, play_, cut_
    now, next_tick, next_write, writing = start, start, start + write_s, 0
    while now < until:
        if now >= next_tick:
            prod.tick(now)
            next_tick += 1.0
        if now >= next_write:
            seg = buf.segment(writing)
            if seg is not None:
                if seg.state is SegmentState.planned:
                    total = (12.0 if seg.work.get("pin") else seg.target_s if seg.type is T.bumper
                             else seg.target_s * ratio)
                    seg.lines = _lines(total, 6.0 if seg.work.get("pin") else 8.0)
                    buf.mark(seg, SegmentState.ready)
                writing += 1
            next_write += write_s
        pl.update(now)
        now += 0.25
    return started, lines, cuts


@pytest.mark.parametrize("ratio", [0.3, 0.5, 1.0])
def test_the_bells_ring_on_the_stroke_of_midnight(by_calendar, ratio):
    """Whatever share of their targets the items before them run to, the bells' first line is said at midnight,
    the wait for them is short, nothing planned after them airs before them, and at most one item is cut."""
    started, lines, cuts = _run(_at(EVE, 23, 35), MIDNIGHT + 120, ratio)
    pins = [(t, slot) for t, slot, pin in started if pin == "bells"]
    assert len(pins) == 1, started
    held_from, pin_slot = pins[0]
    first = next(t for t, slot, i in lines if slot == pin_slot and i == 0)
    assert abs(first - MIDNIGHT) <= 0.5
    assert MIDNIGHT - held_from <= PIN_HOLD_S
    assert not [s for t, s, _ in started if s > pin_slot and t < MIDNIGHT]
    assert len(cuts) <= 1


@pytest.mark.parametrize("ratio", [0.3, 0.5, 1.0])
def test_a_cold_start_near_midnight_still_rings_the_bells(by_calendar, ratio):
    """The worst case: the station starts at ten to twelve with nothing written, so the pin is placed while every
    item before it is a guess. At whole targets the guess (half) jumped past midnight between two plannings and the
    bells were left out as gone by (2026-12-04): only the clock may leave a pin out."""
    started, lines, cuts = _run(_at(EVE, 23, 50), MIDNIGHT + 60, ratio)
    pin_slot = next(slot for t, slot, pin in started if pin == "bells")
    first = next(t for t, slot, i in lines if slot == pin_slot and i == 0)
    assert abs(first - MIDNIGHT) <= 0.5


def test_the_pin_is_planned_once_with_its_mark_and_what_follows_is_after_it(by_calendar):
    p = Producer(Buffer(), 600, start_ts=_at(EVE, 23, 40))
    segs = []
    while p.cursor_ts < MIDNIGHT + 300:
        segs.append(p.plan_one())
    pins = [s for s in segs if s.work.get("pin") == "bells"]
    assert len(pins) == 1
    pin = pins[0]
    assert pin.nominal_start_ts == pin.work["at_ts"] == MIDNIGHT
    assert all(s.nominal_start_ts >= MIDNIGHT for s in segs if s.slot_id > pin.slot_id)


def test_the_bells_are_written_in_code(by_calendar):
    """No model: the pin's script comes from christmas.bells_script, said by Dana, and names the church."""
    world = world_mod.seed()
    seg = Segment(slot_id=1, type=T.links, show="midnight", target_s=12.0,
                  work={"pin": "bells", "at_ts": MIDNIGHT})
    script = writers.PINNED["bells"](world, seg, writers.SCRIPT_SCHEMAS[T.links])
    assert [l.speaker for l in script.lines] == ["anchor", "anchor"]
    assert "St Brannoc's" in script.lines[0].text and "Happy Christmas" in script.lines[1].text


def test_mark_ts_takes_the_nearest_day():
    assert schedule.mark_ts("00:00:00", _at(EVE, 23, 40)) == MIDNIGHT
    assert schedule.mark_ts("00:00", MIDNIGHT + 600) == MIDNIGHT
    assert schedule.mark_ts("23:59:50", _at(EVE, 23, 30)) == _at(EVE, 23, 59, 50)


def test_christmas_eve_midnight_has_the_bells_pinned():
    assert [(i.key, i.at) for i in christmas.MIDNIGHT.pinned] == [("bells", "00:00:00")]


def test_the_countdown_is_written_in_code_and_said_a_number_a_second():
    """Eleven lines (past a link's ten), pinned at 23:59:50 with a beat of a second: 'Happy New Year' on midnight,
    however quickly each number is said."""
    world = world_mod.seed()
    seg = Segment(slot_id=1, type=T.links, show="midnight", target_s=12.0,
                  work={"pin": "countdown", "at_ts": MIDNIGHT - 10, "beat_s": 1.0})
    script = writers.PINNED["countdown"](world, seg, writers.SCRIPT_SCHEMAS[T.links])
    texts = [l.text for l in script.lines]
    assert texts[0] == "Ten." and texts[9] == "One." and texts[10].startswith("Happy New Year")
    seg.lines = [Line(speaker="anchor", text=t, duration_s=0.4) for t in texts]
    seg.state = SegmentState.ready
    buf = Buffer()
    pl = Player(buf, world, Producer(buf, 600), audio=False, ads=_Nothing(), cont=_Nothing())
    said = []
    real = pl._play_line
    pl._play_line = lambda now: (said.append((now, pl.line_idx)), real(now))
    now = MIDNIGHT - 30
    pl._start(seg, now)
    while now < MIDNIGHT + 5:
        pl.update(now)
        now += 0.05
    assert [i for _, i in said] == list(range(11))
    assert all(abs(t - (MIDNIGHT - 10 + i)) < 0.06 for t, i in said)


def test_a_pinned_items_beat_comes_from_its_item(by_calendar, monkeypatch):
    """The beat is the item's (schedule.Item.beat_s), set by the producer: a script from the cache never runs the
    builder, so a beat set there would be lost."""
    show = replace(christmas.MIDNIGHT, pinned=(schedule.Item(T.links, key="countdown", at="23:59:50", beat_s=1.0,
                                                              target_s=12.0),))
    monkeypatch.setattr(schedule, "show_at", lambda ts: show)
    monkeypatch.setattr(schedule, "get", lambda sid, ts=None: show)
    p = Producer(Buffer(), 600, start_ts=_at(EVE, 23, 50))
    segs = []
    while p.cursor_ts < MIDNIGHT + 120:
        segs.append(p.plan_one())
    pin = next(s for s in segs if s.work.get("pin") == "countdown")
    assert pin.work["beat_s"] == 1.0 and pin.nominal_start_ts == MIDNIGHT - 10


def test_a_held_pin_shows_its_caption_and_headline_only_at_its_mark():
    """On the 12-04 scratch run the bells' "Happy Christmas" caption went up under a silent Dana at 23:59."""
    world = world_mod.seed()
    seg = Segment(slot_id=1, type=T.links, show="midnight", target_s=12.0, headline="Midnight On The Quay: Happy Christmas",
                  work={"pin": "bells", "at_ts": MIDNIGHT},
                  lines=[Line(speaker="anchor", text="And there it is.", duration_s=4.0)])
    from newsroom.models import VisualCue
    seg.cues = [VisualCue(at_s=0.0, kind="lower_third", payload={"title": seg.headline, "subtitle": "Midnight on the quay"})]
    seg.state = SegmentState.ready
    buf = Buffer()
    pl = Player(buf, world, Producer(buf, 600), audio=False, ads=_Nothing(), cont=_Nothing())
    pl._start(seg, MIDNIGHT - 14)
    pl.update(MIDNIGHT - 10)
    v = pl.view(MIDNIGHT - 10)
    assert v.lower_third is None and seg.headline not in v.ticker
    pl.update(MIDNIGHT + 0.1)
    v = pl.view(MIDNIGHT + 0.2)
    assert v.lower_third and v.lower_third[0] == seg.headline and seg.headline in v.ticker
