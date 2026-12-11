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
