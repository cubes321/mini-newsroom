"""A resting story back on the news under another thread. In the 2026-12-11 short replay the pool rule held its own
threads off the news, but "Academy Waits on Cannery Plaque Wording" opened t1026 beside the resting t942, and a
fire-station item revived the faded t969 beside the resting t1020; the senior editor merged them hours later."""
import time
from datetime import date, timedelta

from newsroom import schedule, world as world_mod, writers
from newsroom.models import SegmentType as T


def _plaque():
    w = world_mod.seed()
    plaque = w.update_thread(None, "Three Words on the Cannery Loft Plaque",
                             "Plaque wording still open; lettering measured, answer due Sunday")
    w.thread(plaque).waits_until = (date.fromisoformat(w.last_date) + timedelta(days=2)).isoformat()
    assert w.waiting(w.thread(plaque))
    return w, plaque


class _Item:
    def __init__(self, headline, thread_id=None, guest_name=None):
        self.headline, self.thread_id, self.guest_name = headline, thread_id, guest_name


def test_a_copy_of_a_resting_story_is_found_by_its_words():
    w, plaque = _plaque()
    assert w.resting_copy("Academy Waits on Cannery Plaque Wording").id == plaque
    assert w.resting_copy("Cannery Plaque Wording Still Unsettled").id == plaque
    assert w.resting_copy("Harbour Lights Go Up Early") is None
    assert w.resting_copy("Cannery Plaque") is None                 # too few words to tell
    w.thread(plaque).waits_until = ""                               # back on its day: nothing to rest
    assert w.resting_copy("Academy Waits on Cannery Plaque Wording") is None


def test_a_new_or_young_thread_rests_with_it_but_an_old_one_keeps_its_own():
    w, plaque = _plaque()
    assert writers._story_to_rest(_Item("Academy Waits on Cannery Plaque Wording"), w) == plaque
    young = w.update_thread(None, "Academy Waits on Cannery Plaque Wording", "so far")
    assert writers._story_to_rest(_Item("Cannery Plaque Wording Still Unsettled", young), w) == plaque
    w.thread(young).opened = (date.fromisoformat(w.last_date) - timedelta(days=5)).isoformat()
    assert writers._story_to_rest(_Item("Cannery Plaque Wording Still Unsettled", young), w) == young


def test_a_faded_thread_on_the_resting_story_tells_it_by_its_title():
    w = world_mod.seed()
    engine = w.update_thread(None, "Fire Station Makes Its Case for a Second Engine",
                             "Coffee meeting with the Harrow Street traders set for Friday")
    w.thread(engine).next_development = "On Saturday the second-engine signature sheet goes up on the counter"
    w.thread(engine).waits_until = (date.fromisoformat(w.last_date) + timedelta(days=1)).isoformat()
    old = w.update_thread(None, "Fire Station Campaign Gathers Signatures", "so far")
    w.thread(old).phase = "faded"
    w.thread(old).opened = (date.fromisoformat(w.last_date) - timedelta(days=20)).isoformat()
    item = _Item("Fire Station Campaign Heads for Town Hall", old)     # its own words don't tie; its thread's do
    assert w.resting_copy(item.headline) is None
    assert writers._story_to_rest(item, w) == engine
    assert writers._same_story_again(writers._story_to_rest(item, w), w, schedule.get("news"), T.bulletin,
                                     time.time(), item.headline) == engine


def test_once_revived_its_next_items_are_still_told_from_the_resting_story():
    """s42 stood and revived t969; s55 and s72 then filed under a live 20-day-old thread."""
    w = world_mod.seed()
    engine = w.update_thread(None, "Fire Station Makes Its Case for a Second Engine",
                             "Coffee meeting with the Harrow Street traders set for Friday")
    w.thread(engine).next_development = "On Saturday the second-engine signature sheet goes up on the counter"
    w.thread(engine).waits_until = (date.fromisoformat(w.last_date) + timedelta(days=1)).isoformat()
    old = w.update_thread(None, "Fire Station Campaign Gathers Signatures", "so far")
    w.thread(old).opened = (date.fromisoformat(w.last_date) - timedelta(days=20)).isoformat()
    w.thread(old).phase, w.thread(old).faded_ts = "faded", time.time() - 86400
    w.update_thread(old, "Fire Station Campaign Gathers First Signatures", "so far")      # s42 stands
    assert w.thread(old).phase == "developing"
    assert writers._story_to_rest(_Item("Fire Station Campaign Heads for Town Hall", old), w) == engine
    w.thread(old).faded_ts = time.time() - 10 * 86400                                    # revived long ago
    assert writers._story_to_rest(_Item("Fire Station Campaign Heads for Town Hall", old), w) == old


def test_a_copy_opened_yesterday_is_still_a_copy():
    w, plaque = _plaque()
    copy = w.update_thread(None, "Academy Waits on Cannery Plaque Wording", "so far")
    w.thread(copy).opened = (date.fromisoformat(w.last_date) - timedelta(days=1)).isoformat()
    assert writers._story_to_rest(_Item("Cannery Plaque Wording Still Unsettled", copy), w) == plaque


def test_the_writer_is_asked_off_the_copy(monkeypatch):
    from newsroom import llm
    from newsroom.models import Segment
    w, plaque = _plaque()
    asked = []
    heads = ["Academy Waits on Cannery Plaque Wording", "Harbour Lights Go Up Early"]

    def write(task, schema, system, user, **_):
        asked.append(user)
        head = heads[min(len(asked), len(heads)) - 1]
        return schema.model_validate({"headline": head, "lower_third": head[:40], "thread_id": None,
                                      "lines": [{"speaker": "anchor", "text": f"{head}. More soon."}]})
    monkeypatch.setattr(llm, "complete_json", write)
    seg = Segment(slot_id=5, type=T.bulletin, show="news", target_s=30)
    writers.script_segment(seg, w)
    assert len(asked) == 2 and f"NOT [{plaque}]" in asked[1] and "that story is resting until" in asked[1]
    assert seg.headline == "Harbour Lights Go Up Early"


def _lights():
    """t967 as it went to the pool at 19:49 on 2026-12-14, until Friday."""
    w = world_mod.seed()
    lights = w.update_thread(None, "Boats Try Their Strings of Lights Ahead of the Harbour of Lights",
                             "Strings of lights to be tried again on Saturday before the Harbour of Lights.")
    w.thread(lights).next_development = ("On Friday 18 December the two boats are tried one at a time at the fish "
                                         "quay, both strings lit before the Harbour of Lights")
    w.thread(lights).waits_until = (date.fromisoformat(w.last_date) + timedelta(days=4)).isoformat()
    assert w.waiting(w.thread(lights))
    return w, lights


def test_the_desk_seeds_no_copy_of_a_resting_story():
    """21:50 on 2026-12-14: t1093 seeded beside the resting t967, then 28 pool asks in the late news."""
    from newsroom import desk
    from newsroom.models import NewThread
    w, lights = _lights()
    before = len(w.threads)
    who = w.people[0]
    got = desk.seed(w, NewThread(title="Quay String Lights Still in Their Box Before the Parade",
                                 status="The lights for the quay are still boxed.",
                                 next_development="On Wednesday 16 December the lights are strung on the quay.",
                                 people=[who.name]))
    assert got.id == lights and len(w.threads) == before
    assert who.id in w.thread(lights).people                         # their part joins the resting story
    other = desk.seed(w, NewThread(title="Wexley Gulls Cast About for a Keeper Before the New Year",
                                   status="The Gulls need a keeper.", next_development="On Tuesday a trial."))
    assert other.id != lights and len(w.threads) == before + 1      # anything else still opens
    w.thread(lights).waits_until = ""                                # back on its day: a new thread may open
    again = desk.seed(w, NewThread(title="Quay String Lights Still in Their Box Before the Parade",
                                   status="Still boxed.", next_development="On Wednesday they go up."))
    assert again.id != lights


def _engine(w):
    """t1020 as it rested from 20:50 on 2026-12-14, with Bea Kowalczyk, the station officer, on it."""
    bea = w.ensure_person("Bea Kowalczyk", "station officer")
    engine = w.update_thread(None, "Fire Station Makes Its Case for a Second Engine",
                             "Fire station presents its figures for a second engine at the open day.")
    w.thread(engine).people = [bea.id]
    w.thread(engine).waits_until = (date.fromisoformat(w.last_date) + timedelta(days=2)).isoformat()
    return engine


def test_a_returning_guest_brings_their_resting_story():
    """22:59 on 2026-12-14: Bea Kowalczyk, asked again with what she said before, gave the resting second engine
    under no thread (two words, too few for resting_copy); it opened t1096 and aired four times in 18 minutes."""
    w = world_mod.seed()
    engine = _engine(w)
    item = _Item("Station Officer Says Second Engine Needed Before Winter", None, "Bea Kowalczyk")
    assert w.resting_copy(item.headline) is None
    assert writers._story_to_rest(item, w) == engine
    assert writers._story_to_rest(item, w, guests=False) is None         # steering only, never for filing
    assert writers._story_to_rest(_Item(item.headline), w) is None       # nobody on the story
    assert writers._story_to_rest(_Item("Bea Kowalczyk Hangs the Station's Christmas Wreath", None,
                                        "Bea Kowalczyk"), w) is None    # her, but another story
    w.thread(engine).waits_until = ""                                   # back on its day
    assert writers._story_to_rest(item, w) is None


def test_an_item_that_stands_files_under_the_story_it_was_told_off(monkeypatch):
    """23:46 on 2026-12-14: Gerald Thorne's item stood on the resting t847 and opened t1099 beside it."""
    from newsroom import llm
    from newsroom.models import Segment
    w, plaque = _plaque()
    status = w.thread(plaque).status
    asked = []

    def write(task, schema, system, user, **_):
        asked.append(user)
        head = "Academy Waits on Cannery Plaque Wording"
        return schema.model_validate({"headline": head, "lower_third": head[:40], "thread_id": None,
                                      "thread_status": "Wording agreed at last",
                                      "lines": [{"speaker": "anchor", "text": f"{head}. More soon."}]})
    monkeypatch.setattr(llm, "complete_json", write)
    before = len(w.threads)
    seg = Segment(slot_id=5, type=T.bulletin, show="news", target_s=30)
    writers.script_segment(seg, w)
    assert len(asked) >= 2 and seg.headline == "Academy Waits on Cannery Plaque Wording"     # it stood
    assert seg.thread_id == plaque and len(w.threads) == before
    assert w.thread(plaque).status == status                             # not the story so far
