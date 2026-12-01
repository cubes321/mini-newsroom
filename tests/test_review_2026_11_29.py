"""What the 2026-11-29 evening (Channel 7, 20:57-00:03) got wrong: frost led 26 of the 23:00 news's 30 bulletins, each
frost headline opening a thread of its own; Eileen Dray's part two on The Last Ferry was part one again; "This is a
links piece" said on air; and a special written at 17:05 the day before opened "It is just after five past five".
The model is stubbed: no network."""
from __future__ import annotations

import time
from types import SimpleNamespace as NS

from newsroom import llm, schedule, special, world as world_mod, writers
from newsroom.models import BulletinScript, Segment, SegmentType as T


def _bulletin(headline, thread_id=None):
    return BulletinScript.model_validate({"headline": headline, "lower_third": "Port Wexley News",
                                          "thread_id": thread_id,
                                          "lines": [{"speaker": "anchor", "text": f"{headline}, and more tonight."}]})


def _aired(w, headline, show="news", kind="bulletin", thread=None):
    w.record_aired(kind, headline, thread, headline + ".", show=show)


def test_the_weather_is_known_by_its_words():
    for h in ("Frost Settles On Port Wexley Harbour Again", "Ice keeps the Saltby ferry in harbour",
              "Fog on the Estuary as the Saltby Ferry Stays Put", "Forecast Clears, Heron Watch Set For Tuesday",
              "Harrow Street Coffee Queue Grows as the Cold Holds", "Cold Night Ahead as Quay Lane Grit Bin Nears Empty",
              "Angling Chief Warns Of Frozen Seafront Rails", "Tides Win Away And Frost Returns Tonight",
              "Harrow Street Lights Switched On Under Clear Skies", "Gritters Out as Sleet Looms for Remembrance Parade"):
        assert writers.weather_led(h), h
    for h in ("Sail Stitched On Harbour Row As Sunday Winds Down", "Hannah Penrose-Lowe Cuts Four Minutes Off Cold Swim",
              "Eileen Dray On The Foghorn That Sounded Like A Cold", "Year 8 Rain Gauge Goes To The Radiator Test",
              "Night nurse Nora Ellison on her widower's boat and cold tea", "Fish quay wakes up before the sun",
              "Tides Four Nil At Polgrey, Second In The League", ""):
        assert not writers.weather_led(h), h


def test_two_weather_items_in_the_last_ten_rest_the_weather():
    w = world_mod.seed()
    news, now = schedule.get("news"), time.time()
    _aired(w, "Frost Settles On The Harbour As The Tide Turns")
    assert writers._weather_had_its_turn(w, news, now) is None                  # one may lead on it
    _aired(w, "Gannet Back In The Water After Three Winters")
    _aired(w, "Seafront Frost Holds Through The Night", kind="field_report")
    assert writers._weather_had_its_turn(w, news, now) == (2, "Seafront Frost Holds Through The Night")
    assert writers._weather_had_its_turn(w, schedule.get("late"), now) is None  # the news's rule, not the chat show's
    for i in range(writers.WEATHER_WINDOW - 1):                                 # out of the window again
        _aired(w, f"Lifeboat Fund Chalked Up, Night {i}")
    assert writers._weather_had_its_turn(w, news, now) is None


def test_a_storm_that_has_just_broken_may_lead():
    w = world_mod.seed()
    news, now = schedule.get("news"), time.time()
    storm = w.update_thread(None, "Fog Strands The Saltby Ferry Mid-Estuary", "breaking")
    w.mark_breaking(storm, now - 600)
    _aired(w, "Fog Strands The Saltby Ferry Mid-Estuary", thread=storm)
    _aired(w, "Fog Holds The Ferry As Crew Wait", thread=storm)
    assert writers._weather_had_its_turn(w, news, now, storm) is None
    assert writers._weather_had_its_turn(w, news, now) is None          # before there is a thread, too
    assert writers._weather_had_its_turn(w, news, now + writers.BREAKING_LEAD_S) is not None   # two hours on


def test_other_breaking_news_leaves_the_weather_rested():
    w = world_mod.seed()
    news, now = schedule.get("news"), time.time()
    w.mark_breaking(w.update_thread(None, "Trawler Aground Off Wexley Point", "breaking"), now - 600)
    _aired(w, "Frost Settles On The Harbour As The Tide Turns")
    _aired(w, "Frost Holds On The Seafront Through The Night")
    assert writers._weather_had_its_turn(w, news, now) is not None


def test_during_a_storm_the_prompt_is_not_told_to_leave_the_weather(monkeypatch):
    w = world_mod.seed()
    w.mark_breaking(w.update_thread(None, "Storm Shuts The Saltby Ferry", "breaking"), time.time() - 600)
    _aired(w, "Storm Shuts The Saltby Ferry As Gales Rise")
    _aired(w, "Fog And Rain Follow The Storm Up The Estuary")
    _aired(w, "Heavy Rain Floods Quay Lane")
    asked = []
    monkeypatch.setattr(llm, "complete_json",
                        lambda task, schema, system, user: asked.append(user) or _bulletin("Heavy Rain Holds The Ferry"))
    writers.script_segment(Segment(slot_id=62, type=T.bulletin, show="news", target_s=35), w)
    assert len(asked) == 1 and "NOT THE WEATHER" not in asked[0]


def test_a_weather_headline_opens_no_story_but_follows_one_up():
    w = world_mod.seed()
    w.threads = []
    seg = Segment(slot_id=5, type=T.bulletin, show="news")
    writers._apply_to_world(seg, _bulletin("Frost Back On The Seafront Tonight"), w)
    assert seg.thread_id is None and w.threads == []
    wall = w.update_thread(None, "Frost Hardens the Coast Road Wall", "two coping stones down")
    seg = Segment(slot_id=6, type=T.bulletin, show="news")
    writers._apply_to_world(seg, _bulletin("Frost Opens Wider Gaps In Coast Road Wall"), w)
    assert seg.thread_id == wall                                                 # by its words, as before
    seg = Segment(slot_id=7, type=T.bulletin, show="news")
    writers._apply_to_world(seg, _bulletin("Harbour Wall Mooring Rings Working Loose, Says Boatman"), w)
    assert seg.thread_id not in (None, wall)                                     # a new story still opens one


def test_the_weather_rested_is_said_up_front_and_a_weather_reply_is_asked_again(monkeypatch):
    w = world_mod.seed()
    _aired(w, "Frost Settles On The Harbour As The Tide Turns")
    _aired(w, "Frost Holds On The Seafront Through The Night")
    asked = []

    def write(task, schema, system, user):
        asked.append(user)
        return _bulletin("Frost Grips The Harbour Front Tonight" if len(asked) == 1 else
                         "Gannet Back On The Water Under Her Owner")
    monkeypatch.setattr(llm, "complete_json", write)
    seg = Segment(slot_id=60, type=T.bulletin, show="news", target_s=35)
    writers.script_segment(seg, w)
    assert len(asked) == 2 and "NOT THE WEATHER" in asked[0]
    assert "NOT \"Frost Grips The Harbour Front Tonight\"" in asked[1]
    assert seg.headline == "Gannet Back On The Water Under Her Owner"


def test_the_weather_is_not_asked_about_while_it_has_room(monkeypatch):
    w = world_mod.seed()
    _aired(w, "Frost Settles On The Harbour As The Tide Turns")
    asked = []
    monkeypatch.setattr(llm, "complete_json",
                        lambda task, schema, system, user: asked.append(user) or _bulletin("Frost Holds The Quay"))
    writers.script_segment(Segment(slot_id=61, type=T.bulletin, show="news", target_s=35), w)
    assert len(asked) == 1 and "NOT THE WEATHER" not in asked[0]


PART_ONE = ("  late_host: Eileen Dray, welcome back to The Last Ferry. You were with us a week ago talking about the lamp.\n"
            "  guest: Oh, the foghorn. I still think about that night, Vincent, the way it sounded thick and wrong.\n"
            "  late_host: Tell me what happened when you climbed up to the horn house that morning in March.\n"
            "  guest: I found a starling's nest packed in the trumpet, and the whole thing coughed like a cold.\n")


def _lines(*texts):
    return NS(lines=[NS(text=t) for t in texts])


def test_part_two_that_is_part_one_again_is_counted():
    again = _lines("Eileen Dray, welcome back to The Last Ferry. You were with us a week ago talking about the lamp.",
                   "Oh, the foghorn. I still think about that night, Vincent, the way it sounded thick and wrong.",
                   "I found a starling's nest packed in the trumpet, and the whole thing coughed like a cold.",
                   "Welcome back.")
    assert writers.copied_lines(again, PART_ONE) == 3
    fresh = _lines("Welcome back. Eileen, before the break you had a starling's nest in the trumpet.",
                   "Who cleaned it out, in the end?", "My nephew, with a coat hanger and a lot of language.")
    assert writers.copied_lines(fresh, PART_ONE) == 0
    assert writers.copied_lines(again, "") == 0


def test_the_programmes_working_words_are_caught():
    leaks = ("This is a links piece, so here's the sea and the sky, short and sweet.",
             "Lower third to follow: the lighthouse rises on Friday.",
             "Thanks, Miles, that's your lot for this item.",
             "Five volunteers are out, and this item is about a different corner of town.")
    assert len(writers.production_words(_lines(*leaks))) == 4
    said = ("A man of leisure, Rosie. Put that in the lower third.",
            "The public gallery has a right to be heard on this item.",
            "Clear tonight, and the ferry runs till a quarter past eleven.")
    assert writers.production_words(_lines(*said)) == []


def test_working_words_said_aloud_are_asked_for_again(monkeypatch):
    w = world_mod.seed()
    asked = []

    def write(task, schema, system, user):
        asked.append(user)
        return BulletinScript.model_validate({
            "headline": "Ferry Times And The Tide On A Quiet Sunday Night", "lower_third": "Port Wexley News",
            "lines": [{"speaker": "anchor", "text": "This is a links piece, so here's the sea and the sky."
                       if len(asked) == 1 else "The tide is making, and the ferry runs till a quarter past eleven."}]})
    monkeypatch.setattr(llm, "complete_json", write)
    seg = Segment(slot_id=63, type=T.bulletin, show="news", target_s=35)
    writers.script_segment(seg, w)
    assert len(asked) == 2 and "SAID ALOUD BY MISTAKE" in asked[1] and "links piece" in asked[1]
    assert seg.lines[0].text.startswith("The tide is making")


def test_part_two_written_as_part_one_again_is_asked_for_again(monkeypatch):
    from newsroom.models import InterviewScript
    w = world_mod.seed()
    monkeypatch.setitem(writers._last_interview, "late", {"slot": 70, "name": "Eileen Dray",
                                                          "role": "former lighthouse keeper", "asked": PART_ONE})
    old = [l.split(": ", 1) for l in PART_ONE.strip().splitlines()]
    asked = []

    def write(task, schema, system, user):
        asked.append(user)
        lines = ([{"speaker": s.strip(), "text": t} for s, t in old] if len(asked) == 1 else
                 [{"speaker": "late_host", "text": "Welcome back. Eileen, who cleaned the starling's nest out in the end?"},
                  {"speaker": "guest", "text": "My nephew, Vincent, with a coat hanger and a great deal of language."}])
        return InterviewScript.model_validate({"headline": "Eileen Dray On The Foghorn's Spring Clean",
                                               "lower_third": "Former lighthouse keeper", "guest_name": "Eileen Dray",
                                               "guest_role": "former lighthouse keeper", "guest_gender": "f",
                                               "lines": lines})
    monkeypatch.setattr(llm, "complete_json", write)
    seg = Segment(slot_id=72, type=T.interview, show="late", part="cont", target_s=90, work={"first_part": 70})
    writers.script_segment(seg, w)
    assert len(asked) == 2 and "NOT PART ONE AGAIN" in asked[1]
    assert "coat hanger" in seg.lines[-1].text


def test_a_special_is_told_the_hour_but_says_no_time():
    seg = Segment(slot_id=special.SPECIAL_SLOT_BASE + 1, type=T.documentary, show="news")
    line = special.airs_at(seg)
    assert "on the broadcast clock" in line and "nobody says the time of day" in line
    assert "if anyone gives the time" not in line
    assert "if anyone gives the time" in schedule.clock_line(time.time())        # the news still may
