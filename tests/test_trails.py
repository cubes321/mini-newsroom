"""A show's trails (schedule.Show.trails, 2026-12-05): Channel 8's shows went round stock items past their plans, and
those repeated themselves and made up the town (the creative editor on the 2026-12-04 night). A show with trails airs
its order once; the time left before its closing is one break of the channel's cards and adverts, sized as it airs so
the closing ends on the hour. Producer, buffer and player on a fake clock, as tests/test_pinned_items.py has them."""
from __future__ import annotations

import time
from dataclasses import replace
from datetime import date

import pytest

from newsroom import continuity, schedule, world as world_mod
from newsroom.buffer import Buffer
from newsroom.models import Line, Segment, SegmentState, SegmentType as T
from newsroom.player import Player
from newsroom.producer import TRAILS_MAX_S, TRAILS_MIN_S, Producer
from newsroom.schedule import Item as I, Show

DAY = date(2026, 12, 7)


def _at(h: int, m: int = 0, s: int = 0) -> float:
    return time.mktime((DAY.year, DAY.month, DAY.day, h, m, s, 0, 0, -1))


START, END = _at(20, 40), _at(21, 0)

SHOW = Show("trial", "TRIAL", "TRIAL", (10, 20, 30),
            pattern=(T.bumper, I(T.links, "open", target_s=40.0), *(I(T.links, brief=f"item {k}") for k in range(8))),
            target_s={T.bumper: 10.0, T.links: 90.0, T.ad_break: 60.0},
            closing=(I(T.links, "close", brief="close", target_s=45.0),), trails=True)
AFTER = Show("after", "AFTER", "AFTER", (30, 20, 10), pattern=(T.bumper, T.links), target_s={T.bumper: 10.0, T.links: 60.0})


@pytest.fixture
def on_air(monkeypatch):
    """TRIAL from 20:40 to 21:00, AFTER from then; schedule.TONIGHT as it stands, cleared after."""
    shows = {"trial": SHOW, "after": AFTER}
    monkeypatch.setattr(schedule, "show_at", lambda ts: shows["trial"] if START <= ts < END else shows["after"])
    monkeypatch.setattr(schedule, "show_end", lambda ts: END if ts < END else END + 3600)
    monkeypatch.setattr(schedule, "TONIGHT", {})
    return shows


def _plan(start: float = START, until: float = END + 60) -> list[Segment]:
    p = Producer(Buffer(), 600, start_ts=start)
    out = []
    while p.cursor_ts < until:
        out.append(p.plan_one())
    return out


def test_the_order_airs_once_then_trails_sized_to_the_closing_then_the_closing(on_air):
    """10 + 40 + 8 x 90 = 770 s of order in a 1,200 s slot: 385 s are left after it, less the closing's 45, at most
    TRAILS_MAX_S of trails; then the closing, and AFTER early, as after any closing."""
    segs = _plan()
    trial = [s for s in segs if s.show == "trial"]
    assert [s.brief for s in trial if s.type is T.links][:9] == ["", *(f"item {k}" for k in range(8))]
    trails = [s for s in trial if s.part == "trails"]
    assert len(trails) == 1 and trails[0].type is T.ad_break
    assert trails[0].target_s == min(TRAILS_MAX_S, 1200 - 770 - 45)
    assert trails[0].work["fill_to"] == END and not trails[0].work.get("after_closing")
    assert trial[-1].part == "close" and trial[-2] is trails[0]
    assert not [s for s in trial if s.brief == "item 0" and s.slot_id > trails[0].slot_id]     # never round again
    assert segs[len(trial)].show == "after"


def test_a_full_order_goes_straight_to_its_closing(on_air):
    on_air["trial"] = replace(SHOW, pattern=SHOW.pattern + tuple(I(T.links, brief=f"more {k}") for k in range(4)))
    trial = [s for s in _plan() if s.show == "trial"]
    assert not [s for s in trial if s.part == "trails"]
    assert trial[-1].part == "close"
    assert sum(s.target_s for s in trial) <= 1200 + 90          # the closing cut the last item, as always


def test_too_little_time_for_trails_is_none(on_air):
    """The order ends within TRAILS_MIN_S of the closing: no break of a few seconds."""
    n = int((1200 - 50 - 45 - TRAILS_MIN_S + 30) // 90)
    on_air["trial"] = replace(SHOW, pattern=SHOW.pattern[:2] + tuple(I(T.links, brief=f"item {k}") for k in range(n)))
    trial = [s for s in _plan() if s.show == "trial"]
    assert not [s for s in trial if s.part == "trails"] and trial[-1].part == "close"


def test_trails_last_puts_the_break_after_the_closing_filled_to_the_shows_end(on_air):
    """Show.trails_last (Marina Row, 2026-12-15): the order, the closing, then the trails, sized to the end of the slot
    with nothing of the show after them; then AFTER at the hour, not early."""
    on_air["trial"] = replace(SHOW, trails_last=True)
    segs = _plan()
    trial = [s for s in segs if s.show == "trial"]
    assert [s.brief for s in trial if s.type is T.links][-1] == "close"
    assert trial[-1].part == "trails" and trial[-2].part == "close"
    assert trial[-1].target_s == min(TRAILS_MAX_S, 1200 - 770 - 45)
    assert trial[-1].work["fill_to"] == END and trial[-1].work["after_closing"]
    assert len([s for s in trial if s.part == "trails"]) == 1
    assert segs[len(trial)].show == "after"


def test_trails_last_with_too_little_time_left_goes_straight_on(on_air):
    n = int((1200 - 50 - 45 - TRAILS_MIN_S + 30) // 90)
    on_air["trial"] = replace(SHOW, trails_last=True,
                              pattern=SHOW.pattern[:2] + tuple(I(T.links, brief=f"item {k}") for k in range(n)))
    segs = _plan()
    trial = [s for s in segs if s.show == "trial"]
    assert not [s for s in trial if s.part == "trails"] and trial[-1].part == "close"
    assert segs[len(trial)].show == "after"


def test_tonights_order_comes_from_the_hook_as_the_show_starts(on_air, monkeypatch):
    asked = []

    def tonight(show):
        asked.append(show.id)
        return replace(show, pattern=show.pattern[:4])            # two of the eight items booked tonight

    monkeypatch.setitem(schedule.TONIGHT, "trial", tonight)
    trial = [s for s in _plan() if s.show == "trial"]
    assert asked and set(asked) == {"trial"}
    assert [s.brief for s in trial if s.type is T.links and not s.part] == ["item 0", "item 1"]
    assert trial[-2].part == "trails" and trial[-1].part == "close"


def test_a_booking_made_after_the_show_started_still_counts(on_air, monkeypatch):
    """Marina Row's episode is booked by a Sonnet call that can land after the producer has started the show: the
    hook is asked again as each item is planned, and from then on the order is tonight's."""
    booked = {"n": None}

    def tonight(show):
        return show if booked["n"] is None else replace(show, pattern=show.pattern[:booked["n"]])

    monkeypatch.setitem(schedule.TONIGHT, "trial", tonight)
    p = Producer(Buffer(), 600, start_ts=START)
    first = [p.plan_one() for _ in range(3)]                    # bumper, open, item 0: not booked yet
    booked["n"] = 5                                             # booked now: three items tonight
    rest = []
    while p.cursor_ts < END + 60:
        rest.append(p.plan_one())
    trial = [s for s in first + rest if s.show == "trial"]
    assert [s.brief for s in trial if s.brief.startswith("item")] == ["item 0", "item 1", "item 2"]
    assert trial[-2].part == "trails"


def test_a_failing_hook_leaves_the_show_as_it_stands(on_air, monkeypatch):
    monkeypatch.setitem(schedule.TONIGHT, "trial", lambda show: 1 / 0)
    trial = [s for s in _plan() if s.show == "trial"]
    assert len([s for s in trial if s.brief.startswith("item ")]) == 8


# ------------------------------------------------------------------ the break itself

def _piece(kind: str, name: str, s: float) -> Segment:
    if kind == "advert":
        return Segment(slot_id=-1, type=T.advert, state=SegmentState.ready,
                       lines=[Line(speaker="voiceover", text=name, duration_s=s)], work={"advert": {"business": name}})
    return Segment(slot_id=-1, type=T.continuity, state=SegmentState.ready,
                   lines=[Line(speaker="voiceover", text=name, duration_s=s)],
                   work={"continuity": {"kind": kind, "title": name, "lines": [name]}})


class _Ads:
    def __init__(self, lengths=(22.0, 18.0, 30.0, 15.0)):
        self.n, self.lengths = 0, lengths

    def pick(self, now=None):
        self.n += 1
        return _piece("advert", f"ad {self.n}", self.lengths[self.n % len(self.lengths)])


class _Cards:
    def __init__(self, programmes=True, ident=True):
        self.programmes, self.ident, self.n = programmes, ident, 0

    def pick(self, kind, show, now=None):
        if kind == "ident":
            return _piece("ident", "Channel 8", 6.0) if self.ident else None
        if kind == "programmes":
            return _piece("programmes", "Later on Channel 8", 14.0) if self.programmes else None
        self.n += 1
        return _piece("notice", f"notice {self.n}", 12.0)


def _kinds(seg: Segment) -> list[str]:
    return [("card:" + c.payload["card"]["kind"]) if "card" in c.payload else "ad"
            for c in seg.cues if c.kind == "advert"]


@pytest.mark.parametrize("length", [45.0, 120.0, 240.0])
def test_the_break_opens_on_the_ident_then_the_programme_card_and_lands_near_its_length(length):
    """After a show's closing (Show.trails_last) the ident first, as a gap opens: straight from Marina Row's end to
    the programme card was abrupt (the user, 2026-12-15)."""
    seg = continuity.trails_break(Segment(slot_id=9, type=T.ad_break, part="trails", show="trial",
                                          work={"after_closing": True}), length, _Ads(), _Cards())
    kinds = _kinds(seg)
    assert kinds[:2] == ["card:ident", "card:programmes"]
    assert abs(seg.duration_s - length) <= continuity.TRAILS_OVER_S
    assert "ad" in kinds
    for i in range(len(kinds) - continuity.TRAILS_EVERY):         # never more than TRAILS_EVERY adverts running
        assert "card:notice" in kinds[i:i + continuity.TRAILS_EVERY + 1] or "card:programmes" in kinds[i:i + 3]
    assert seg.work["programmes"] and seg.work["ads"] == kinds.count("ad")
    assert seg.state is SegmentState.ready


def test_a_break_too_short_for_anything_is_empty():
    seg = continuity.trails_break(Segment(slot_id=9, type=T.ad_break, part="trails", show="trial"), 10.0,
                                  _Ads(), _Cards())
    assert not seg.lines


def test_with_no_programme_card_it_starts_on_an_advert():
    seg = continuity.trails_break(Segment(slot_id=9, type=T.ad_break, part="trails", show="trial"), 90.0,
                                  _Ads(), _Cards(programmes=False, ident=False))
    assert _kinds(seg)[0] == "ad"


def test_with_no_ident_it_starts_on_the_programme_card():
    seg = continuity.trails_break(Segment(slot_id=9, type=T.ad_break, part="trails", show="trial",
                                          work={"after_closing": True}), 90.0, _Ads(), _Cards(ident=False))
    assert _kinds(seg)[:2] == ["card:programmes", "ad"]


def test_trails_before_a_closing_have_no_ident():
    """Inside the show, the presenter's goodbye still to come (Wexley Wits, The Kettle's On): no ident there."""
    seg = continuity.trails_break(Segment(slot_id=9, type=T.ad_break, part="trails", show="trial"), 90.0,
                                  _Ads(), _Cards())
    assert _kinds(seg)[:2] == ["card:programmes", "ad"]


def test_the_player_fills_it_to_the_shows_end_less_its_closing_and_shows_the_card(on_air):
    buf = Buffer()
    prod = Producer(buf, 600, start_ts=START)
    pl = Player(buf, world_mod.seed(), prod, audio=False, ads=_Ads(), cont=_Cards())
    trails = closing = None
    while closing is None:
        seg = prod.plan_one()
        if seg.part == "trails":
            trails = seg
        elif trails is not None:
            closing = seg
    closing.lines = [Line(speaker="anchor", text="Goodbye.", duration_s=50.0)]
    buf.mark(closing, SegmentState.ready)
    now = END - 400.0
    assert pl._trails_s(trails, now) == min(TRAILS_MAX_S, 400.0 - 50.0)
    now = END - 200.0
    assert pl._trails_s(trails, now) == 150.0
    filled = continuity.trails_break(trails, pl._trails_s(trails, now), pl.ads, pl.cont, now)
    pl.current, pl.line_idx, pl.seg_start, pl.line_start = filled, 0, now, now
    v = pl.view(now + 1.0)
    assert v.mode == "notice" and v.continuity["kind"] == "programmes" and v.advert is None
