"""What the 2026-12-06 night (Channel 7, Sunday 19:01 to 23:10, when the machine went off) got wrong: in the 21:00 news
the Tides' result was stacked. Two bulletins led on "Tides Beat Stannock Three Nil At Home" with a report between
them and the sport's own slot straight after (21:10, 21:12, 21:12:26); at 21:47 a bulletin on it, the sport, and a
bulletin on it again. The 12-05 rest (2 of the last 20) allowed both pairs: the sport's slot wasn't counted and
nothing kept results apart. The model is stubbed: no network."""
from __future__ import annotations

from newsroom import llm, schedule, world as world_mod, writers
from newsroom.models import BulletinScript, Segment, SegmentType as T

RESULT = "Tides Beat Stannock Three Nil At Home"
SPORT = "Tides Win Three Nil, Wreckers Fall Short"
OTHER = "Lifeboat Crew Greases Ramp Ahead of Winter"
NEWS = schedule.SHOWS["news"]
BEFORE_SPORT = [i for i, e in enumerate(NEWS.pattern) if schedule.as_item(e).type is T.sport][0] - 1


def _bulletin(headline):
    return BulletinScript.model_validate({"headline": headline, "lower_third": "Port Wexley News",
                                          "lines": [{"speaker": "anchor", "text": "And there's more on that later."}]})


def _news(*items):
    """A town whose news has just run `items`, (type, headline) in the order written."""
    w = world_mod.seed()
    for kind, headline in items:
        w.record_aired(kind, headline, None, headline, show="news")
    return w


def _write(w, monkeypatch, *replies, pos=None):
    asked, it = [], iter(replies)
    monkeypatch.setattr(llm, "complete_json", lambda task, schema, system, user: asked.append(user) or _bulletin(next(it)))
    seg = Segment(slot_id=180, type=T.bulletin, show="news", target_s=35)
    if pos is not None:
        seg.work["order_pos"] = pos
    writers.script_segment(seg, w)
    return seg, asked


def test_the_news_order_puts_a_bulletin_straight_before_the_sport():
    assert NEWS.item(BEFORE_SPORT).type is T.bulletin
    assert writers._sport_ahead(NEWS, BEFORE_SPORT)
    assert not writers._sport_ahead(NEWS, 0)            # the first lap's bulletin: the sport is a long way off
    assert not writers._sport_ahead(NEWS, None)         # a closing or pinned item has no place to look on from


def test_a_result_just_told_rests_for_the_next_bulletin(monkeypatch):
    """21:10 then 21:12: a bulletin on the result, a report, a bulletin on the result again."""
    w = _news(("bulletin", "Slipway Repair Under Way As Frost Gathers"), ("bulletin", RESULT),
              ("field_report", "Quay Steps Tide Rising Under Watchful Eye"))
    seg, asked = _write(w, monkeypatch, OTHER)
    assert "NOT THE SPORT" in asked[0] and "only a moment ago" in asked[0]
    assert seg.headline == OTHER


def test_the_sport_counts_as_the_result_told(monkeypatch):
    """21:48 then 21:49: the sport's slot on the result, and a bulletin straight after leading on it again."""
    w = _news(("bulletin", "Harbour Lamps Wait On Friday's Quay Walk"), ("sport", SPORT))
    seg, asked = _write(w, monkeypatch, "Tides Win Three Nil; Wreckers Fall Short", OTHER)
    assert "NOT THE SPORT" in asked[0]
    assert seg.headline == OTHER


def test_the_bulletin_before_the_sport_leaves_the_result_to_it(monkeypatch):
    """21:47: the result was on earlier (out of the last few items), and the bulletin before the sport led on it."""
    w = _news(("sport", SPORT), ("bulletin", "Ada Penhallow's Photograph Comes Out of the Tin"),
              ("field_report", "Coast Road Frost Warning Stands"), ("bulletin", "Bell Practice Still Short of Ringers"),
              ("interview", "Sailmaker Waits On Cannery Cupboards"))
    seg, asked = _write(w, monkeypatch, RESULT, OTHER, pos=BEFORE_SPORT)
    assert "NOT THE SPORT" in asked[0] and "comes in a moment" in asked[0]
    assert seg.headline == OTHER


def test_the_first_result_of_the_day_still_waits_for_the_sport(monkeypatch):
    """Nothing on the result yet today: the bulletin before the sport isn't told beforehand, but leading on it, it is
    asked once for another story."""
    w = _news(("bulletin", "Bell Practice Still Short of Ringers"), ("field_report", "Coast Road Frost Warning Stands"))
    seg, asked = _write(w, monkeypatch, RESULT, OTHER, pos=BEFORE_SPORT)
    assert "NOT THE SPORT" not in asked[0] and "NOT THE SPORT" in asked[1]
    assert seg.headline == OTHER


def test_an_ordinary_bulletin_before_the_sport_is_left_alone(monkeypatch):
    w = _news(("bulletin", "Bell Practice Still Short of Ringers"), ("field_report", "Coast Road Frost Warning Stands"))
    seg, asked = _write(w, monkeypatch, OTHER, pos=BEFORE_SPORT)
    assert len(asked) == 1 and "NOT THE SPORT" not in asked[0]
    assert seg.headline == OTHER


def test_a_result_a_few_items_back_is_still_news(monkeypatch):
    w = _news(("bulletin", RESULT), ("field_report", "Coast Road Frost Warning Stands"),
              ("bulletin", "Bell Practice Still Short of Ringers"), ("interview", "Sailmaker Waits On Cannery Cupboards"))
    seg, asked = _write(w, monkeypatch, SPORT, pos=0)
    assert len(asked) == 1 and "NOT THE SPORT" not in asked[0]
    assert seg.headline == SPORT
