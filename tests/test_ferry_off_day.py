"""The ferry on a day it doesn't sail. On 2026-12-11 (fog: no crossings at all) a report about gulls at the Saltby
slip, not given the ferry, had "the ten-to-five foot ferry is about to leave" at 09:07."""
from datetime import datetime

from newsroom import tides

NINE = datetime(2026, 12, 11, 9, 7)
AIRED = ("I'm at the Saltby slip, where the ten-to-five foot ferry is about to leave, and there's a queue of gulls "
         "on the ticket box.")


def test_the_ferry_about_to_leave_on_a_fog_day_is_caught():
    notes = tides.ferry_off_slips([AIRED], NINE, "fog")
    assert len(notes) == 1 and "there is no ferry today (no crossings today (fog))" in notes[0]


def test_saying_it_is_off_is_fine():
    for line in ["The ferry isn't running today, the fog has it tied up.", "No crossings today: the ferry is back "
                 "tomorrow.", "Will the ferry be sailing tomorrow?", "The crossing is cancelled for the day.",
                 "Morag keeps a tally at the slip by the ferry office."]:
        assert tides.ferry_off_slips([line], NINE, "fog") == [], line


def test_a_day_the_ferry_sails_is_left_to_the_other_checks():
    assert tides.ferry_off_slips([AIRED], NINE, "sun") == []


def test_items_given_the_ferry_hear_it_too():
    assert any("no ferry today" in n for n in tides.tense_slips([AIRED], NINE, "fog"))


def test_another_days_ferry_or_a_maybe_is_left():
    for line in ["On Saturday the first ferry leaves Saltby at seven o'clock in the morning.",
                 "From Monday the first crossing leaves at seven, not half past.",
                 "Gordon Pell has the fog and the tides, and he'll tell us whether the ferry is running."]:
        assert tides.ferry_off_slips([line], NINE, "fog") == [], line
    # today's own weekday is today: "the ferry has been running a full load on the Friday run" was a slip
    assert tides.ferry_off_slips(["The ferry has been running a full load on the Friday run."], NINE, "fog")


def test_the_replays_three_are_caught():
    """The 2026-12-11 replay, fog again: three more ways of having it sail got past."""
    for line in ["Miles Okafor is at the Quay Steps, where the foot ferry for Saltby is getting ready to leave in the fog.",
                 "The first ferry crossing to Saltby has a few locals waiting.",
                 "The first ferry for Saltby was due across at seven, and the next one runs every half hour.",
                 "It's one I've heard from a few people on the ferry this morning.",
                 "Thanks for ringing in from Cliff Road, and safe crossings this morning."]:
        assert tides.ferry_off_slips([line], NINE, "fog"), line
    for line in ["Tomorrow it runs every half hour from seven.", "On Saturday the ferry runs every half hour.",
                 "Sophie on the ferry says the people who use the slip should pay for it."]:
        assert tides.ferry_off_slips([line], NINE, "fog") == [], line


def test_the_short_replays_last_crossings_are_caught():
    """The 2026-12-11 short replay: the gulls that wait at Saltby for the ten-to-five, on a day with none."""
    for line in ["Morag says the count on the slip is close to forty now, with the last crossing still to come.",
                 "The Saltby gulls have finally finished their count, forty of them, before the last crossing.",
                 "The last crossing goes out at ten to five today, but the ferry's tied up for the fog, so the gulls "
                 "can have the slip to themselves now.",
                 "The ferry's tied up, but the last crossing still goes out this afternoon."]:
        assert tides.ferry_off_slips([line], NINE, "fog"), line
    for line in ["Normally the last crossing goes out at ten to five, but today the ferry is tied up.",
                 "The last crossing goes out at ten to five, but not today.",
                 "The gulls usually wait for the last crossing.",
                 "I've been up till the last boat most Sundays since I was a lad.",
                 "They counted forty yesterday, before the last crossing.",
                 "The gulls came in before the last crossing was called off.",
                 "Today's ferry is not running at all, but it is back tomorrow, every half hour from seven.",
                 "The fog is with us all day, but the tide is falling, heading for low water this afternoon."]:
        assert tides.ferry_off_slips([line], NINE, "fog") == [], line


def test_an_item_not_given_the_ferry_is_told_there_is_none(monkeypatch):
    from newsroom import forecast, schedule, world as world_mod, writers
    from newsroom.models import SegmentType as T
    w = world_mod.seed()
    monkeypatch.setattr(forecast, "sky_at", lambda world, t: "fog")
    _, user = writers.build_prompt(T.field_report, w, target_s=60.0, show=schedule.get("news"), at_ts=NINE.timestamp())
    assert "NO FERRY TODAY (no crossings today (fog)): if the foot ferry" in user
    monkeypatch.setattr(forecast, "sky_at", lambda world, t: "sunny")
    _, user = writers.build_prompt(T.field_report, w, target_s=60.0, show=schedule.get("news"), at_ts=NINE.timestamp())
    assert "NO FERRY TODAY" not in user
