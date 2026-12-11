"""A weekday said with a date it doesn't fall on. On Friday 11 December 2026 the phone-in said "costing due in print
by Friday the thirteenth" 34 times, from a story's November title (13 November was a Friday; 13 December a Sunday),
and a guest had the Harbour of Lights on "Saturday twentieth"."""
from datetime import date
from types import SimpleNamespace as NS

from newsroom import writers

FRI = date(2026, 12, 11)


def _script(*texts, headline="Second engine"):
    return NS(headline=headline, lower_third="Have Your Say", lines=[NS(speaker="host_b", text=t) for t in texts])


def test_the_stale_friday_is_caught():
    slips = writers.calendar_slips(_script("The costing is due in print by Friday the thirteenth."), FRI)
    assert slips == ['"Friday the thirteenth": the 13th is a Sunday']


def test_digits_and_months_and_words_are_read():
    s = _script("The lights go up on Saturday twentieth.", "See you Saturday 19th.", "Back on Sunday, 13 December.",
                "That was Friday the 13th of November.")
    assert len(writers.calendar_slips(s, FRI)) == 1                     # only the twentieth is wrong
    assert "20th is a Sunday" in writers.calendar_slips(s, FRI)[0]


def test_right_days_and_plain_words_pass():
    s = _script("Tonight is Friday the eleventh.", "Thursday the seventeenth, at the chamber.",
                "On Friday the market opens at eight.", "Twenty-first of December is the shortest day.",
                "Christmas Eve is Thursday the twenty-fourth.")
    assert writers.calendar_slips(s, FRI) == []


def test_the_weekday_is_dropped_when_asked_twice():
    s = _script("Costing due by Friday the thirteenth.", "Lights on Saturday 20th.", "Sunday, 13 December is fine.",
                headline="Costing by Friday the Thirteenth")
    assert writers.mend_calendar_slips(s, FRI) == 3
    assert [l.text for l in s.lines] == ["Costing due by the thirteenth.", "Lights on the 20th.",
                                         "Sunday, 13 December is fine."]
    assert s.headline == "Costing by the Thirteenth"
    assert writers.calendar_slips(s, FRI) == []


def test_a_kick_off_time_or_a_temperature_is_no_date():
    s = _script("Away at Stannock, Saturday 14:30.", "Up to Saturday 14 degrees, they say.", "Kick-off Saturday 3.00.")
    assert writers.calendar_slips(s, FRI) == []
    assert writers.mend_calendar_slips(s, FRI) == 0


def test_an_ordinal_that_isnt_a_date_is_left():
    s = _script("On Saturday the first boat goes at six.", "Thursday, first the council, then the lights.",
                "Saturday, second place for the Tides.")
    assert writers.calendar_slips(s, FRI) == []
    assert writers.calendar_slips(_script("See you Saturday the twelfth at noon."), FRI) == []      # right, and read
    assert writers.calendar_slips(_script("See you Sunday the twelfth at noon."), FRI)


def test_a_date_further_on_is_read_as_the_next_one():
    """Read as the nearest, "Thursday the seventeenth" said on 2 December was 17 November (a Tuesday) and flagged
    eight times; and "Friday the first" said in mid-December is New Year's Day."""
    dec2 = date(2026, 12, 2)
    assert writers.calendar_slips(_script("The chamber sits on Thursday the seventeenth."), dec2) == []
    assert writers.calendar_slips(_script("Fireworks on Friday the first, New Year's Day."), FRI) == []
    assert writers.calendar_slips(_script("Costing due by Friday the thirteenth."), dec2)
    assert writers.calendar_slips(_script("It was Thursday the third, a week ago."), date(2026, 12, 10)) == []


def test_a_headline_ordinal_that_isnt_a_date():
    assert writers.calendar_slips(_script("x", headline="Bin Rule Starts Monday First Week"), FRI) == []
