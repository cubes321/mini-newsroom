"""What the 2026-12-03 night (Channel 7, 18:45-06:45, a council night) got wrong on Morning Tide: told NOT the story it
had come back to, the bulletin writer went to the other story the programme had just covered (the Quay Steps lamps and
the harbour wall letter in turn, the letter five times in 25 minutes), and the sofa retold its own chats ("Port Wexley
Founded In 1871" at 06:14 and 06:42, the red glove and then the red mitten). The model is stubbed: no network."""
from __future__ import annotations

from newsroom import llm, schedule, world as world_mod, writers
from newsroom.models import BulletinScript, Segment, SofaScript, SegmentType as T

LAMPS = "Quay Steps Lights Due For A Fix Today"
LETTER = "Harbour Wall Letter Goes Out This Morning"


def _bulletin(headline, text="And more on that this morning."):
    return BulletinScript.model_validate({"headline": headline, "lower_third": "Morning Tide",
                                          "lines": [{"speaker": "host_a", "text": text}]})


def _sofa(headline):
    return SofaScript.model_validate({"headline": headline, "lower_third": "Morning Tide",
                                      "lines": [{"speaker": "host_a", "text": "Now then."},
                                                {"speaker": "host_b", "text": "Go on."}]})


def _morning(*heads, show="breakfast", kind="bulletin"):
    w = world_mod.seed()
    for h in heads:
        w.record_aired(kind, h, None, h + ".", show=show)
    return w


def _replies(monkeypatch, *scripts):
    it, asked = iter(scripts), []
    monkeypatch.setattr(llm, "complete_json", lambda task, schema, system, user: asked.append(user) or next(it))
    return asked


# ------------------------------------------------------------------ the bulletins


def test_the_stories_just_covered_are_told_before_the_first_ask(monkeypatch):
    w = _morning(LAMPS, LETTER)
    asked = _replies(monkeypatch, _bulletin("Gannet Back On The Water"))
    seg = Segment(slot_id=650, type=T.bulletin, show="breakfast", target_s=35)
    writers.script_segment(seg, w)
    assert len(asked) == 1 and seg.headline == "Gannet Back On The Water"
    note = asked[0][asked[0].index("JUST COVERED ON MORNING TIDE"):]
    assert f'"{LAMPS}"' in note and f'"{LETTER}"' in note


def test_the_re_ask_names_every_story_just_covered_not_only_the_one_it_came_back_to(monkeypatch):
    """Slot 650, 06:09: told NOT the lamps, the writer gave the letter, covered at 06:03."""
    w = _morning(LETTER, LAMPS)
    asked = _replies(monkeypatch, _bulletin(LAMPS), _bulletin("Gannet Back On The Water"))
    seg = Segment(slot_id=650, type=T.bulletin, show="breakfast", target_s=35)
    writers.script_segment(seg, w)
    assert len(asked) == 2 and seg.headline == "Gannet Back On The Water"
    re_ask = asked[1][asked[1].rindex("\n\nNOT "):]
    assert LAMPS in re_ask and f'NOT "{LETTER}"' in re_ask


def test_a_thread_is_named_by_its_id_and_listed_once(monkeypatch):
    w = world_mod.seed()
    t = w.seed_thread("Mayor Says Harbour Wall Money Still Unsigned", "unsigned", "the letter goes out", [])
    w.record_aired("bulletin", "Harbour Wall Money Chased As Council Budget Nears", t.id, "Chased.", show="breakfast")
    w.record_aired("field_report", LETTER, t.id, "The letter.", show="breakfast")
    said = writers._resting_stories(w, schedule.SHOWS["breakfast"], T.bulletin, schedule.now())
    assert said == [f'[{t.id}] ("{LETTER}")']


def test_on_the_news_a_story_rests_only_after_two_of_the_last_four():
    w = _morning(LETTER, "Gannet Back On The Water", show="news")
    news = schedule.SHOWS["news"]
    assert writers._resting_stories(w, news, T.bulletin, schedule.now()) == []
    w.record_aired("bulletin", LETTER, None, "Again.", show="news")
    assert writers._resting_stories(w, news, T.bulletin, schedule.now()) == [f'"{LETTER}"']


def test_no_note_off_the_news_programmes(monkeypatch):
    w = _morning(LETTER, show="magazine", kind="feature")
    assert writers._resting_stories(w, schedule.SHOWS["magazine"], T.feature, schedule.now()) == []


# ------------------------------------------------------------------ the sofa


def test_a_sofa_chat_that_retells_this_mornings_is_asked_again(monkeypatch):
    w = _morning("Port Wexley Founded In 1871", kind="sofa")
    asked = _replies(monkeypatch, _sofa("Port Wexley Founded In 1871"), _sofa("The Lifeboat's First Shout"))
    seg = Segment(slot_id=676, type=T.sofa, show="breakfast", target_s=60)
    writers.script_segment(seg, w)
    assert len(asked) == 2 and seg.headline == "The Lifeboat's First Shout"
    assert 'NOT "Port Wexley Founded In 1871"' in asked[1]


def test_the_sofa_pairs_of_the_night_are_repeats_and_other_chats_are_not():
    w = _morning("Mystery Red Glove Keeps Turning Up On Harbour Row",
                 "Biscuit the Bakery Cat Keeps Harrow Street Hours", kind="sofa")
    tide = schedule.SHOWS["breakfast"]
    assert writers._repeated("Mystery Red Mitten Keeps Turning Up On Harbour Row", w, tide, T.sofa)
    assert writers._repeated("Dolly The Hen Keeps Harrow Street Bakery Hours", w, tide, T.sofa)
    assert not writers._repeated("Harrow Street Traders Plan A Winter Market", w, tide, T.sofa)
    assert not writers._repeated("Ruth Carbis Turns One Hundred And One", w, tide, T.sofa)


def test_the_sofa_goodbye_is_not_sent_back(monkeypatch):
    w = _morning("Port Wexley Founded In 1871", kind="sofa")
    asked = _replies(monkeypatch, _sofa("Port Wexley Founded In 1871"))
    seg = Segment(slot_id=700, type=T.sofa, show="breakfast", target_s=60, part="close")
    writers.script_segment(seg, w)
    assert len(asked) == 1
