"""Channel 8's bookings leave Channel 7's busy people alone (entertainment/creative.busy): on 2026-12-04 the Kettle's
On booked Dev Ramachandran, the cook, while he was in three of Channel 7's stories, and the editors' meeting asked for
him off Channel 8 only after the booking. The model is stubbed: no network."""
from __future__ import annotations

import pytest

from entertainment import creative, highwater_show as hs, kettle, slipway, travelogue, wildlife
from newsroom import llm, meeting, world as world_mod

# The minutes' own words, 2026-12-02 to 2026-12-04.
ACTIONS = {
    "2026-12-02": ["Keep Gerald Thorne, Dolores Finch and Winifred Cobb off Channel 8 this week.",
                   "Leave out the brass bell from the estuary and anything about who is hanging or ringing it."],
    "2026-12-03": ["Keep Bea Kowalczyk, Gerald Thorne, Helen Strand, Nora Ellison and Lucy Hammond off as light guests "
                   "on The Kettle's On, Wexley Wits and the travelogues tonight (Thursday 3 December) and tomorrow "
                   "(Friday 4 December)."],
    "2026-12-04": ["Keep Helen Strand and Brenda Fisk off all light programmes this weekend; the Harrow Street winter "
                   "market and the Tides and Wreckers home games on Saturday 5 December belong to Channel 7.",
                   "Promise no figures or decisions for Bea Kowalczyk, Nora Ellison or Gerald Thorne before full "
                   "council meets live on The Chamber at eight on Thursday 17 December.",
                   "Book Dev Ramachandran on no Channel 8 programme for the rest of this week and all of next, "
                   "through Friday 11 December."],
}


def _town(day="2026-12-04", meetings=("2026-12-04",)):
    w = world_mod.seed()
    w.last_date = day
    for name, role in (("Dolores Finch", "owner, Gull's Rest"), ("Winifred Cobb", "retired cannery worker"),
                       ("Brenda Fisk", "alterations, Main Street"), ("Dev Ramachandran", "baker, Harrow Street"),
                       ("Lucy Hammond", "resident"), ("Nora Ellison", "pool campaigner"),
                       ("Tegan Moyle", "cook at the Gull's Nest tea room"), ("Ivy Penhallow", "knitter")):
        w.ensure_person(name, role, "resident")
    w.meetings = [{"date": d, "minutes": {"actions": [{"to": "channel8", "about": "", "what": a} for a in ACTIONS[d]],
                                          "canon": []}} for d in meetings]
    return w


def test_the_meeting_keep_offs_are_read_and_its_other_actions_are_not():
    got = meeting.kept_off(_town(), "channel8")
    assert set(got) == {"Helen Strand", "Brenda Fisk", "Dev Ramachandran"}       # not "Promise no figures for ..."
    assert got["Dev Ramachandran"] == "kept off by the editors' meeting of 2026-12-04"
    week = meeting.kept_off(_town(meetings=("2026-12-02", "2026-12-03", "2026-12-04")), "channel8")
    assert {"Gerald Thorne", "Dolores Finch", "Winifred Cobb", "Lucy Hammond", "Nora Ellison"} <= set(week)
    assert not meeting.kept_off(_town(day="2026-12-12"), "channel8")              # a week on, it has lapsed
    assert not meeting.kept_off(_town(), "news")


def test_busy_is_channel_7s_stories_and_the_meetings_and_never_breaks_a_booking(monkeypatch):
    w = _town()
    tid = w.update_thread(None, "Winter Market On Harrow Street", "Stalls booked.")
    w.thread(tid).people.append(w.person_by_name("Tegan Moyle").id)
    busy = creative.busy(w)
    assert {"Tegan Moyle", "Dev Ramachandran", "Brenda Fisk"} <= set(busy)
    assert "Ivy Penhallow" not in busy
    line = creative.busy_line(busy)
    assert "BUSY ON CHANNEL 7" in line and "Tegan Moyle" in line and "meeting" not in line   # names, never why
    monkeypatch.setattr(meeting, "news_people", lambda world: 1 / 0)
    assert creative.busy(w) == {}


def _booking(cook="Tegan Moyle", sofa="Ivy Penhallow"):
    return kettle.KettleBooking.model_validate({
        "dish": {"dish": "a crab and samphire tart", "cook": cook, "cook_role": "a cook", "why": "the season"},
        "sofa": {"name": sofa, "role": "knitter", "about": "a jumper for every lifeboat crew member since 1980"},
        "question": "Is it too late to plant garlic?",
        "callers": ["a first-time grower", "someone whose bulbs rot", "an old hand", "someone with a balcony"],
        "notices": ["a jumble sale on Saturday at two", "a talk on Thursday at seven", "a lost spaniel"]})


def _stub(monkeypatch, replies):
    seen = []

    def complete_json(task, schema, system, user, **kw):
        seen.append(user)
        return replies[min(len(seen), len(replies)) - 1]
    monkeypatch.setattr(llm, "complete_json", complete_json)
    return seen


def test_the_kettle_leaves_the_busy_out_of_people_and_names_them(monkeypatch):
    w = _town()
    seen = _stub(monkeypatch, [_booking()])
    k = kettle.commission(w)
    people = seen[0].split("PEOPLE:\n", 1)[1].split("\n\n", 1)[0]
    assert "Dev Ramachandran" not in people and "Brenda Fisk" not in people and "Tegan Moyle" in people
    assert "BUSY ON CHANNEL 7" in seen[0] and "Dev Ramachandran" in seen[0].split("BUSY ON CHANNEL 7", 1)[1]
    assert len(seen) == 1 and k["dish"]["cook"] == "Tegan Moyle"


def test_a_kettle_booking_of_someone_busy_is_asked_once_more_then_the_stand_in(monkeypatch):
    w = _town()
    seen = _stub(monkeypatch, [_booking(cook="Dev Ramachandran"), _booking()])
    k = kettle.commission(w)
    assert len(seen) == 2 and "NOT DEV RAMACHANDRAN: busy on Channel 7" in seen[1]
    assert k["dish"]["cook"] == "Tegan Moyle" and not k["stand_in"]
    w2 = _town()
    seen = _stub(monkeypatch, [_booking(sofa="Brenda Fisk"), _booking(sofa="brenda fisk")])
    k = kettle.commission(w2)
    assert len(seen) == 2 and k["stand_in"] and k["sofa"]["name"] not in creative.busy(w2)


def test_the_other_channel_8_lists_leave_the_busy_out():
    w = _town()
    for p in w.people:
        if p.name in ("Dev Ramachandran", "Tegan Moyle"):
            p.age = "young"
            p.appearances = 99
    busy = creative.busy(w)
    assert "Dev Ramachandran" not in [p.name for p in slipway._people(w, busy)]
    assert "Tegan Moyle" in [p.name for p in slipway._people(w, busy)]
    assert "Dev Ramachandran" not in [p.name for p in travelogue._people(w)]
    from datetime import date
    w.person_by_name("Dev Ramachandran").role = "birdwatcher and baker"
    assert "Dev Ramachandran" not in [p.name for p in wildlife._people(w, date(2026, 12, 4), busy)]
    assert "Dev Ramachandran" in [p.name for p in wildlife._people(w, date(2026, 12, 4))]


def test_high_waters_draw_leaves_the_busy_out_unless_too_few_are_left(monkeypatch):
    w = _town()
    for day in range(4, 11):                                            # the 12-04 meeting stands a week
        w.last_date = f"2026-12-{day:02d}"
        names = {c["name"] for c in hs.climbers(w)}
        assert not names & {"Dev Ramachandran", "Brenda Fisk"}
    every = {p.name for p in w.people}
    monkeypatch.setattr(creative, "busy", lambda world: {n: "busy" for n in every})
    assert len(hs.climbers(w)) == 2                                     # all busy: drawn from everyone, logged
