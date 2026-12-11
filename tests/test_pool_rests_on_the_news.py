"""A story waiting in the pool rests on the news until its day. On 2026-12-11 t1020, the fire station's second
engine, went to the pool until Saturday at 07:32 and still led 14 bulletins that day (3 mentions to 32)."""
import time
from datetime import date, timedelta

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
