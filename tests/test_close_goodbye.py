"""A programme's sign-off: "goodnight" only once it is evening. On 2026-12-11 Quayside closed at 13:28 with
"Goodnight from Quayside", and Out and About at 15:43 the same."""
import time

from newsroom import schedule, world as world_mod, writers
from newsroom.models import SegmentType as T


def _close_at(show_id: str, seg_type: T, hhmm: str) -> str:
    ts = time.mktime(time.strptime(f"2026-12-11 {hhmm}", "%Y-%m-%d %H:%M"))
    _, user = writers.build_prompt(seg_type, world_mod.seed(), target_s=40.0, show=schedule.get(show_id),
                                   part="close", at_ts=ts)
    return user


def test_an_afternoon_close_says_goodbye():
    for show_id, hhmm in (("quayside", "13:28"), ("outabout", "15:43")):
        user = _close_at(show_id, T.links, hhmm)
        assert "a goodbye from" in user and "goodnight" not in user, show_id


def test_an_evening_close_still_says_goodnight():
    assert "a goodnight from" in _close_at("magazine", T.links, "19:44")


def test_breakfast_says_goodbye():
    assert "a goodbye from" in _close_at("breakfast", T.sofa, "08:57")
