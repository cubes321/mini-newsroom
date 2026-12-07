"""What the 2026-12-06 night (Channel 7, Sunday 19:01 to 23:10, when the machine went off) got wrong: in the 21:00 news
the Tides' result was stacked. Two bulletins led on "Tides Beat Stannock Three Nil At Home" with a report between
them and the sport's own slot straight after (21:10, 21:12, 21:12:26); at 21:47 a bulletin on it, the sport, and a
bulletin on it again. The 12-05 rest (2 of the last 20) allowed both pairs: the sport's slot wasn't counted and
nothing kept results apart. Any story did the same: "Lifeboat Ramp Greased Ahead Of Winter Launches" either side of
the 22:56 sport, and a bulletin, Miles's report and a bulletin on one story 22 times in the archive; the user's rule
(2026-12-07): an ordinary story told twice like that is a repeat, a big breaking story gets more, told new ways. And at
22:15 The Last Ferry had "the Saltby ferry has stopped for the night" in its low-water gap, with a last boat to come.
The model is stubbed: no network."""
from __future__ import annotations

from datetime import datetime

from newsroom import llm, schedule, tides, world as world_mod, writers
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


# ------------------------------------------------------------------ any story: told once in a while, a big one more


RAMP = "Lifeboat Ramp Greased Ahead Of Winter Launches"
LAMPS = "Harbour Lamps Wait On Friday's Quay Walk"


def _town(*items, broke_h=None):
    """A town whose news has just run `items`, (type, headline or None for the ramp) in the order written; with
    `broke_h`, the ramp broke as breaking news that many hours ago today."""
    w = world_mod.seed()
    ramp = w.update_thread(None, RAMP, "greased for the winter")
    for kind, headline in items:
        w.record_aired(kind, headline or RAMP, ramp if headline is None else None, headline or RAMP, show="news")
    if broke_h is not None:
        t = w.thread(ramp)
        t.breaking, t.breaking_ts = w.last_date, schedule.now() - broke_h * 3600
    return w, ramp


def _again(w, ramp, kind):
    return writers._same_story_again(ramp, w, NEWS, kind, schedule.now(), RAMP)


def test_the_anchor_doesnt_tell_a_story_again_one_item_on():
    """A bulletin on the ramp, Miles's report on something else, a bulletin on the ramp: 22 times in the archive."""
    w, ramp = _town(("bulletin", None), ("field_report", "Quay Steps Tide Rising Under Watchful Eye"))
    assert _again(w, ramp, T.bulletin) == ramp


def test_the_sport_is_an_item_between_not_a_gap_in_the_news():
    """22:56 and 22:58: a bulletin on the ramp, the sport, a bulletin on the ramp."""
    w, ramp = _town(("bulletin", LAMPS), ("bulletin", None), ("sport", SPORT))
    assert _again(w, ramp, T.bulletin) == ramp
    w, ramp = _town(("bulletin", None), ("sport", SPORT), ("bulletin", LAMPS), ("field_report", "Coast Road Frost"))
    assert _again(w, ramp, T.bulletin) is None              # three items on, with the sport among them


def test_a_bulletin_and_its_report_are_one_package_and_then_it_rests():
    w, ramp = _town(("bulletin", None))
    assert _again(w, ramp, T.field_report) is None and _again(w, ramp, T.interview) is None
    assert _again(w, ramp, T.bulletin) == ramp
    w.record_aired("field_report", RAMP, ramp, "Miles at the ramp.", show="news")
    assert _again(w, ramp, T.bulletin) == ramp              # a report then its bulletin: told already
    for h in ("Bell Practice Still Short of Ringers", "Coast Road Frost Warning Stands", "Sailmaker Waits On Cupboards"):
        w.record_aired("bulletin", h, None, h, show="news")
    assert _again(w, ramp, T.bulletin) == ramp              # two of the last eight


def test_an_ordinary_story_comes_back_after_a_few_items():
    w, ramp = _town(("bulletin", None), ("field_report", "Quay Steps Tide Rising Under Watchful Eye"),
                    ("bulletin", LAMPS), ("interview", "Sailmaker Waits On Cannery Cupboards"))
    assert _again(w, ramp, T.bulletin) is None


def test_a_story_that_broke_today_comes_back_told_another_way():
    """The user, 2026-12-07: a big breaking event gets much more coverage. After its first two hours it may come
    back with one item between, each time another kind of item, up to three of the last six."""
    w, ramp = _town(("bulletin", None), ("field_report", "Quay Steps Tide Rising Under Watchful Eye"), broke_h=3)
    assert _again(w, ramp, T.bulletin) == ramp              # the anchor again: told the same way
    assert _again(w, ramp, T.interview) is None             # a guest on it: told another way
    w.record_aired("interview", RAMP, ramp, "The coxswain.", show="news")
    assert _again(w, ramp, T.field_report) == ramp          # straight after, and not the package
    w.record_aired("bulletin", LAMPS, None, LAMPS, show="news")
    assert _again(w, ramp, T.field_report) is None          # one item on, a third kind
    w.record_aired("field_report", RAMP, ramp, "Miles.", show="news")
    w.record_aired("bulletin", "Bell Practice Still Short of Ringers", None, "Bells.", show="news")
    assert _again(w, ramp, T.bulletin) == ramp              # three of the last six


def test_a_big_story_told_the_same_way_comes_back_once_the_rest_is_over():
    w, ramp = _town(("bulletin", None), ("field_report", "Quay Steps Tide Rising Under Watchful Eye"),
                    ("bulletin", LAMPS), ("interview", "Sailmaker Waits On Cannery Cupboards"), broke_h=3)
    assert _again(w, ramp, T.bulletin) is None


def test_the_council_s_votes_are_the_big_story_the_night_it_sat():
    """3 December replay: 15 of the 25 items the ordinary rest asked away were the council's votes."""
    w, ramp = _town(("bulletin", None), ("field_report", "Quay Steps Tide Rising Under Watchful Eye"))
    assert _again(w, ramp, T.interview) == ramp
    w.chambers.append({"date": w.last_date, "motions": [{"thread_id": ramp, "title": RAMP, "motion": "grease it"}]})
    assert _again(w, ramp, T.interview) is None and _again(w, ramp, T.bulletin) == ramp


def test_in_its_first_two_hours_a_breaking_story_leads_as_it_likes():
    w, ramp = _town(("bulletin", None), ("sport", SPORT), ("bulletin", None), broke_h=0.5)
    assert _again(w, ramp, T.bulletin) is None


def test_a_story_that_broke_yesterday_is_an_ordinary_one_today():
    w, ramp = _town(("bulletin", None), ("field_report", "Quay Steps Tide Rising Under Watchful Eye"), broke_h=3)
    w.thread(ramp).breaking = "2026-12-05"
    assert _again(w, ramp, T.interview) == ramp


def test_the_ramp_bulletin_after_the_sport_is_asked_for_another_story(monkeypatch):
    w, ramp = _town(("bulletin", LAMPS), ("bulletin", None), ("sport", SPORT))
    asked, it = [], iter([RAMP, "Bell Practice Still Short of Ringers"])
    monkeypatch.setattr(llm, "complete_json", lambda task, schema, system, user: asked.append(user) or _bulletin(next(it)))
    seg = Segment(slot_id=261, type=T.bulletin, show="news", target_s=35)
    writers.script_segment(seg, w)
    assert "JUST COVERED" in asked[0] and RAMP in asked[0]
    assert seg.headline == "Bell Practice Still Short of Ringers"


# ------------------------------------------------------------------ the ferry's low-water gap isn't its night's end


def test_the_gap_before_the_last_boat_is_told_as_a_pause_not_the_night_over():
    in_gap = tides.ferry_now(datetime(2026, 12, 6, 22, 15))
    assert "NOT for the night" in in_gap and "one more crossing to come, at ten to twelve tonight (23:50)" in in_gap
    before = tides.ferry_now(datetime(2026, 12, 6, 22, 5))
    assert "a pause for the low water, not the end of the night" in before
    assert "pause" not in tides.ferry_now(datetime(2026, 12, 6, 9, 0))     # the morning gap has boats after it
