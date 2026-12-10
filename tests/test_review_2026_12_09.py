"""What the 2026-12-09 night (Channel 7, 18:59-06:59) got wrong: the 21:49 bulletin "Lifeboat Anniversary Gale Rings
Out Tonight" ("The Mariner's Gale is under way at the Boathouse tonight") went out again at 03:42 on the 10th, the
Gale being the 9th's. "Tonight" wasn't a word that turns at midnight, as a night's weather still holds."""
from __future__ import annotations

from datetime import datetime

from newsroom import workers
from newsroom.models import Line, Segment, SegmentType as T


def _ts(day, h, m):
    return datetime(2026, 12, day, h, m).timestamp()


def _bulletin(headline, *said):
    return Segment(slot_id=1, type=T.bulletin, show="news", headline=headline,
                   lines=[Line(speaker="anchor", text=s) for s in said])


GALE = _bulletin("Lifeboat Anniversary Gale Rings Out Tonight",
                 "The Mariner's Gale is under way at the Boathouse tonight, marking the lifeboat's first great rescue.",
                 "And at Harrow Street, the coffee stall has been out in the fog since dusk.")


def test_tonight_for_the_days_event_is_stale_after_midnight():
    assert "Mariner's Gale" in workers.stale_by_now(GALE, _ts(9, 21, 49), _ts(10, 3, 42))
    assert workers.stale_by_now(GALE, _ts(9, 21, 49), _ts(9, 23, 30)) is None       # still the 9th: right


def test_tonight_in_the_headline_alone_counts():
    seg = _bulletin("Mariner's Gale Rings Out Tonight", "The boathouse bell was rung for the anniversary.")
    assert workers.stale_by_now(seg, _ts(9, 21, 0), _ts(10, 1, 0))


def test_a_nights_weather_tonight_still_holds():
    frost = _bulletin("Frost On Harrow Street", "A clear cold night, and the frost is on the car roofs tonight.")
    assert workers.stale_by_now(frost, _ts(9, 22, 0), _ts(10, 4, 0)) is None
    other_day = _bulletin("Gale Tonight", "The Mariner's Gale is under way at the Boathouse tonight.")
    assert workers.stale_by_now(other_day, _ts(8, 22, 0), _ts(9, 1, 0)) is None     # not the 8th's event
