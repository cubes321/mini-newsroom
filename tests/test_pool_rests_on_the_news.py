"""A story waiting in the pool rests on the news until its day. On 2026-12-11 t1020, the fire station's second
engine, went to the pool until Saturday at 07:32 and still led 14 bulletins that day (3 mentions to 32)."""
import time
from datetime import date, datetime, timedelta

from newsroom import schedule, world as world_mod, writers
from newsroom.models import SegmentType as T


def _pooled():
    w = world_mod.seed()
    fire = w.update_thread(None, "Fire Station Makes Its Case for a Second Engine", "so far")
    w.thread(fire).waits_until = (date.fromisoformat(w.last_date) + timedelta(days=1)).isoformat()
    assert w.waiting(w.thread(fire))
    return w, fire


def test_a_pooled_story_rests_on_the_news_and_breakfast_however_little_it_has_aired():
    w, fire = _pooled()
    for show in ("news", "breakfast"):
        for kind in (T.bulletin, T.field_report, T.interview):
            assert writers._same_story_again(fire, w, schedule.get(show), kind, time.time(),
                                             "Fire Station Makes Its Case for a Second Engine") == fire


def test_the_phone_in_still_takes_it():
    w, fire = _pooled()
    assert writers._same_story_again(fire, w, schedule.get("phonein"), T.interview, time.time(), "x") is None


def test_back_on_its_day():
    w, fire = _pooled()
    w.thread(fire).waits_until = ""
    assert writers._same_story_again(fire, w, schedule.get("news"), T.bulletin, time.time(),
                                     "Fire Station Makes Its Case for a Second Engine") is None


def test_the_re_ask_says_it_is_resting(monkeypatch):
    from newsroom import llm
    from newsroom.models import Segment
    w, fire = _pooled()
    asked = []

    def write(task, schema, system, user, **_):
        asked.append(user)
        head = "Fire Station Makes Its Case for a Second Engine" if len(asked) == 1 else "Harbour Lights Go Up Early"
        return schema.model_validate({"headline": head, "lower_third": head[:40], "thread_id": None,
                                      "lines": [{"speaker": "anchor", "text": f"{head}. More soon."}]})
    monkeypatch.setattr(llm, "complete_json", write)
    seg = Segment(slot_id=5, type=T.bulletin, show="news", target_s=30)
    writers.script_segment(seg, w)
    assert len(asked) >= 2 and "that story is resting until" in asked[1]
    assert seg.headline == "Harbour Lights Go Up Early"


def _write(asked, heads, tids=None):
    def write(task, schema, system, user, **_):
        asked.append(user)
        i = min(len(asked), len(heads)) - 1
        return schema.model_validate({"headline": heads[i], "lower_third": heads[i][:40],
                                      "thread_id": (tids or [None] * len(heads))[i],
                                      "lines": [{"speaker": "anchor", "text": f"{heads[i]}. More soon."}]})
    return write


def test_told_not_one_resting_story_and_given_another_it_asks_once_more(monkeypatch):
    """The 2026-12-11 replay, s229: told NOT t893 (resting), it gave t941 (resting too), and that stood."""
    from newsroom import llm
    from newsroom.models import Segment
    w, fire = _pooled()
    tin = w.update_thread(None, "Gull's Rest Puts a Tin on the Counter for Lifeboat", "so far")
    w.thread(tin).waits_until = w.thread(fire).waits_until
    asked = []
    monkeypatch.setattr(llm, "complete_json", _write(asked, [
        "Fire Station Makes Its Case for a Second Engine", "Gull's Rest Puts a Tin on the Counter for Lifeboat",
        "Harbour Lights Go Up Early"], [fire, tin, None]))
    seg = Segment(slot_id=5, type=T.bulletin, show="news", target_s=30)
    writers.script_segment(seg, w)
    assert len(asked) == 3 and f"STILL NOT [{tin}]" in asked[2]
    assert seg.headline == "Harbour Lights Go Up Early"


def test_a_clean_reply_needs_no_last_ask(monkeypatch):
    from newsroom import llm
    from newsroom.models import Segment
    w, fire = _pooled()
    asked = []
    monkeypatch.setattr(llm, "complete_json", _write(asked, ["Harbour Lights Go Up Early"]))
    writers.script_segment(Segment(slot_id=5, type=T.bulletin, show="news", target_s=30), w)
    assert len(asked) == 1


def test_the_phone_in_files_its_own_story_under_its_topic():
    """The 2026-12-11 replay: the phone-in's "Harbour Row Slip Takes On Water Again" opened t1034 beside its topic,
    the resting t893, and the news followed the new thread until the senior editor merged it."""
    from newsroom.models import Segment
    w = world_mod.seed()
    slip = w.update_thread(None, "Harbour Row Water Creeps Up Slipway", "so far")
    w.thread(slip).waits_until = (date.fromisoformat(w.last_date) + timedelta(days=1)).isoformat()
    w.phone_ins = [{"date": w.last_date, "thread_id": slip, "question": "Boards or wall money?", "guest": "",
                    "guest_stance": "", "callers": []}]
    before = len(w.threads)
    head = "Harbour Row Slip Takes On Water Again"
    script = writers.BulletinScript.model_validate({"headline": head, "lower_third": head, "thread_id": None,
                                                    "lines": [{"speaker": "anchor", "text": "Water again."}]})
    writers._apply_to_world(Segment(slot_id=9, type=T.bulletin, show="phonein", target_s=30), script, w)
    assert len(w.threads) == before and w.thread(slip).mentions >= 1


def test_the_last_ask_is_not_taken_if_it_brings_a_slip_back(monkeypatch):
    """The last ask's reply comes after the other checks: off the resting story but with the ferry leaving on a fog
    day, the script before stands."""
    from newsroom import forecast, llm
    from newsroom.models import Segment
    w, fire = _pooled()
    tin = w.update_thread(None, "Gull's Rest Puts a Tin on the Counter for Lifeboat", "so far")
    w.thread(tin).waits_until = w.thread(fire).waits_until
    monkeypatch.setattr(forecast, "sky_at", lambda world, t: "fog")
    asked = []
    monkeypatch.setattr(llm, "complete_json", _write(asked, [
        "Fire Station Makes Its Case for a Second Engine", "Gull's Rest Puts a Tin on the Counter for Lifeboat",
        "The Ferry Is About To Leave For Saltby"], [fire, tin, None]))
    seg = Segment(slot_id=5, type=T.bulletin, show="news", target_s=30,
                  nominal_start_ts=datetime(2026, 12, 11, 9, 7).timestamp())
    writers.script_segment(seg, w)
    assert any("STILL NOT" in u for u in asked)
    assert seg.headline != "The Ferry Is About To Leave For Saltby"


def test_the_phone_in_takes_its_hour_from_the_board_not_the_pool():
    from newsroom import phonein
    w, fire = _pooled()
    other = w.update_thread(None, "Harbour Lights Go Up Early", "so far")
    w.thread(fire).updated, w.thread(fire).mentions = w.last_date, 99
    assert other in {t.id for t in phonein._stories(w)}
    assert fire not in {t.id for t in phonein._stories(w)}
