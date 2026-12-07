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


def test_on_the_news_a_story_rests_a_few_items_and_after_two_of_its_last_eight():
    """Since the 12-06 night (test_review_2026_12_06): two of the last four let a story come back one item on."""
    w = _morning(LETTER, "Gannet Back On The Water", show="news")
    news = schedule.SHOWS["news"]
    assert writers._resting_stories(w, news, T.bulletin, schedule.now()) == [f'"{LETTER}"']     # one item on
    for h in ("Bell Practice Still Short of Ringers", "Sailmaker Waits On Cupboards"):
        w.record_aired("bulletin", h, None, h + ".", show="news")
    assert f'"{LETTER}"' not in writers._resting_stories(w, news, T.bulletin, schedule.now())   # three items on
    w.record_aired("bulletin", LETTER, None, "Again.", show="news")
    for h in ("Coast Road Frost Warning Stands", "Quay Steps Tide Rising", "Lantern Darts Night Set"):
        w.record_aired("bulletin", h, None, h + ".", show="news")
    assert f'"{LETTER}"' in writers._resting_stories(w, news, T.bulletin, schedule.now())       # two of eight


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


# ------------------------------------------------------------------ the council's votes, after the sitting

from datetime import datetime  # noqa: E402

from newsroom import chamber, council  # noqa: E402

MOTIONS = {  # the night's four, as booked
    "pool": "That the council receive the officers' costed options on the pool petition, enter Nora Ellison's "
            "thousand-name sheet as an appendix, and refer the options to the 17 December meeting with no figure promised.",
    "engine": "That the council take the second-engine paper line by line, read the running-cost column into the "
              "record, and refer the paper to the 17 December meeting with no purchase and no figure promised.",
    "wall": "That the council note the department's unsigned harbour wall money, record that Oliver Fenwick-Hale's "
            "signature is still missing, and direct the mayor to seek a signed confirmation before any contractor "
            "start date is given.",
    "slipway": "That the council note the harbourmaster's closure of the slipway for the re-pour, with the ferry landing "
               "moved to the east stairs until Monday 7 December, and request a further note at the 17 December meeting.",
}
TITLES = {"pool": "Nora Ellison's Pool Petition Nears a Thousand Names",
          "engine": "Second-engine costing due in print by Friday thirteenth",
          "wall": "Mayor Says Harbour Wall Money Still Unsigned Ahead Of Council Budget",
          "slipway": "Slipway Repair Under Way As Frost Gathers"}


def _sat():
    """A world the night of 2026-12-03, its four motions voted: {name: thread id}."""
    w = world_mod.seed()
    ids = {k: w.seed_thread(TITLES[k], "on the agenda", "", []).id for k in MOTIONS}
    w.chambers = [{"date": "2026-12-03", "motions": [
        {"thread_id": ids[k], "motion": MOTIONS[k], "title": TITLES[k], "for": 4, "against": 2, "abstain": 0,
         "carried": k != "slipway", "applied": True} for k in MOTIONS]}]
    return w, ids


def _at(day, h, m=0):
    return datetime(2026, 12, day, h, m).timestamp()


def test_a_vote_with_no_thread_files_under_its_motions_story():
    w, ids = _sat()
    assert chamber.voted_story(w, "Four Votes Settled, Wall Money Still Unsigned", _at(3, 21))[0] == ids["wall"]
    assert chamber.voted_story(w, "Council Refers Fire Engine Paper To December Seventeenth", _at(3, 23))[0] == ids["engine"]
    assert chamber.voted_story(w, "Four Votes Settled, Ferry Stays On The East Stairs", _at(4, 1))[0] == ids["slipway"]


def test_a_recap_of_the_votes_that_names_no_motion_opens_nothing():
    w, _ = _sat()
    assert chamber.voted_story(w, "Council Carries Papers To Seventeenth Without Figures", _at(3, 23, 36)) == (None, [])
    assert chamber.voted_story(w, "Council Carries Votes Ahead Of Seventeenth", _at(3, 21, 47)) == (None, [])


def test_what_is_not_the_councils_vote_is_left_to_the_usual_rule():
    w, _ = _sat()
    assert chamber.voted_story(w, "Councillor Wants Gully Costed Before Seventeenth", _at(3, 23)) is None
    assert chamber.voted_story(w, "Tides Fans Vote For Player Of The Month", _at(3, 22)) is None
    assert chamber.voted_story(w, "Lifeboat Crew Ready For East Stairs Landing", _at(3, 23)) is None


def test_only_from_the_sitting_to_noon_the_next_day():
    w, ids = _sat()
    head = "Four Votes Settled, Wall Money Still Unsigned"
    assert chamber.voted_story(w, head, _at(3, 19, 59)) is None
    assert chamber.voted_story(w, head, _at(4, 11, 59))[0] == ids["wall"]
    assert chamber.voted_story(w, head, _at(4, 12, 1)) is None


def test_the_news_files_a_vote_under_its_story_and_opens_none(monkeypatch):
    w, ids = _sat()
    monkeypatch.setattr(schedule, "now", lambda: _at(3, 21, 18))
    before = len(w.threads)
    _replies(monkeypatch, _bulletin("Council Carries Two Votes, Wall Money Still Unsigned"))
    seg = Segment(slot_id=165, type=T.bulletin, show="news", target_s=35, nominal_start_ts=_at(3, 21, 18))
    writers.script_segment(seg, w)
    assert seg.thread_id == ids["wall"] and len(w.threads) == before


def test_the_briefing_after_the_sitting_gives_a_vote_its_id():
    line = council.calendar_line(datetime(2026, 12, 3).date(), _at(3, 21),
                                 {"motions": [{"thread_id": "t847", "motion": MOTIONS["wall"], "carried": True,
                                               "for": 4, "against": 1, "applied": True}]})
    assert "its thread_id is the id in brackets" in line


# ------------------------------------------------------------------ The Chamber's hour: halves, votes, the corridor

import sys  # noqa: E402

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from test_chamber import NAMES, _motion, _stub, _town  # noqa: E402

from newsroom.models import ChamberAgenda, PanelScript  # noqa: E402


def _booked_town(monkeypatch, ayes=(5, 3, 4, 2)):
    w = _town()
    pool = chamber.candidates(w)[:4]
    _stub(monkeypatch, ChamberAgenda(motions=[_motion(t.id, n) for t, n in zip(pool, ayes)]))
    chamber.commission(w)
    return w, [t.id for t in pool]


def _debate(*said):
    return PanelScript.model_validate({"headline": "The Wall Tender Is Moved", "lower_third": "Full council",
                                       "thread_id": None, "lines": [{"speaker": "guest", "guest_name": who, "text": t}
                                                                    for who, t in said]})


def test_the_first_half_takes_no_vote_and_the_second_carries_on_from_it(monkeypatch):
    w, ids = _booked_town(monkeypatch)
    first = chamber.brief_for(w, "the FIRST motion, {m1a}")
    assert "NO vote is taken" in first and "CARRIED" not in first and "WHERE THEY STAND" in first
    seg = Segment(slot_id=4, type=T.interview, show="chamber", target_s=180, brief="the FIRST motion, {m1a}")
    script = _debate(("Helen Strand", "Item one."), (NAMES[0], "I move the tender."),
                     (NAMES[1], "I second it."), (NAMES[5], "It costs too much."))
    seg.lines = [writers.Line(speaker="guest", guest_name=l.guest_name, text=l.text) for l in script.lines]
    writers._apply_to_world(seg, script, w)
    assert seg.thread_id is None                                      # the vote moves the story, not the first half
    assert not chamber.tonight(w)["motions"][0]["applied"]
    second = chamber.brief_for(w, "the FIRST motion, {m1}")
    assert "THE FIRST HALF, AS IT AIRED" in second and "I move the tender." in second
    assert "NOT to say" in second and "do NOT say them here" in second


def test_each_half_of_a_debate_has_its_own_speakers(monkeypatch):
    """4 Dec scratch: told only that 'the first speakers reply', the first half heard all six councillors and the
    mover's reply, and the second half said their speeches again. Code now names who speaks in each half."""
    w, ids = _booked_town(monkeypatch, ayes=(3, 3, 4, 2))        # NAMES[0] moves; the first three vote for
    m = chamber.tonight(w)["motions"][0]
    first, rest = chamber.speakers(m)
    assert first == [NAMES[0], NAMES[1], NAMES[3]]                    # mover, a seconder for, the first against
    assert rest == [NAMES[2], NAMES[4], NAMES[5]] and not set(first) & set(rest)
    opening = chamber.brief_for(w, "the FIRST motion, {m1a}")
    assert f"ONLY THESE COUNCILLORS SPEAK IN THIS HALF: {', '.join(first)}" in opening
    assert f"{NAMES[1]} seconds it" in opening and "right of reply" in opening
    chamber.keep_first_half(w, 0, [writers.Line(speaker="guest", guest_name=NAMES[0], text="I move it.")])
    second = chamber.brief_for(w, "the FIRST motion, {m1}")
    assert f"{', '.join(rest)}, who haven't spoken yet" in second and f"{NAMES[0]}'s right of reply" in second
    every = {**m, "votes": [{**v, "vote": "for"} for v in m["votes"]]}      # nobody against: the next for replies
    assert chamber.speakers(every)[0] == [NAMES[0], NAMES[1], NAMES[2]]
    split = {**m, "votes": [{**v, "vote": ("for", "for", "abstain", "for", "against", "for")[k]}
                            for k, v in enumerate(m["votes"])]}            # an opponent answers before an abstainer
    assert chamber.speakers(split)[0] == [NAMES[0], NAMES[1], NAMES[4]]


def test_the_recorded_vote_is_read_by_the_chair_with_no_model(monkeypatch):
    w, ids = _booked_town(monkeypatch)
    monkeypatch.setattr(llm, "complete_json", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no model")))
    seg = Segment(slot_id=6, type=T.interview, show="chamber", target_s=40,
                  brief="the recorded vote on the FIRST motion, {d1}")
    writers.script_segment(seg, w)
    said = " ".join(l.text for l in seg.lines)
    assert {l.guest_name for l in seg.lines} == {"Helen Strand"} and len(seg.lines) == 4
    assert f"Councillor {NAMES[0]}" in said and "five for and one against. The motion is carried." in said
    assert seg.headline == "Recorded Vote On The First Motion: Carried 5-1" and seg.thread_id is None
    assert any(e.get("brief") == seg.brief for e in w.archive)        # on tonight's record, for SO FAR


def test_a_tie_falls_on_the_chairs_casting_vote():
    m = {"votes": [{"councillor": n, "vote": "for" if i < 3 else "against"} for i, n in enumerate(NAMES)],
         **chamber.count([{"vote": "for"}] * 3 + [{"vote": "against"}] * 3)}
    assert "casting vote" in chamber.division_lines(m)[-1][1] and "falls" in chamber.division_lines(m)[-1][1]


def test_miles_catches_the_mover_then_someone_who_lost(monkeypatch):
    w, _ = _booked_town(monkeypatch)
    first, second = chamber.brief_for(w, "{l1}"), chamber.brief_for(w, "{l2}")
    assert f"Miles catches {NAMES[0]}, who moved it (carried)" in first
    # The second is 3-3, lost on the chair's casting vote: the losing side voted for it (the mover aside).
    assert f"Miles catches {NAMES[1]}, who voted for and lost" in second


def test_the_agendas_own_items_are_not_sent_back_as_loop_repeats(monkeypatch):
    w, _ = _booked_town(monkeypatch)
    w.record_aired("interview", "Wall Tender Carried Five To One", None, ".", show="chamber",
                   brief="the FIRST motion, {m1}")
    chamber_show = schedule.SHOWS["chamber"]
    assert not writers._repeated("Wall Tender Carried, Says Its Mover", w, chamber_show, T.vox_pop,
                                 "Miles in the corridor outside the chamber, just after the FIRST vote: {l1}")
    assert writers._repeated("Wall Tender Carried Five To One Again", w, chamber_show, T.interview,
                             "any other business")


def test_a_second_half_waits_while_its_first_half_is_unwritten():
    from newsroom.buffer import Buffer
    from newsroom.models import SegmentState
    from newsroom.workers import WorkerPool
    buf = Buffer()
    first = Segment(slot_id=4, type=T.interview, show="chamber", target_s=180, brief="{m1a}")
    second = Segment(slot_id=5, type=T.interview, show="chamber", target_s=180, brief="{m1}")
    second.work["after"] = 4
    buf.submit(first)
    buf.submit(second)
    pool = WorkerPool(buf, world_mod.seed(), n=2)
    assert pool._first_part_pending(second)
    buf.mark(first, SegmentState.scripted)
    assert not pool._first_part_pending(second)


# ------------------------------------------------------------------ amendments


def _amended(m, mover, ayes):
    from newsroom.models import CouncilVote
    return m.model_copy(update={
        "amendment": "To add: and that officers bring a second quote to the 17 December meeting",
        "amendment_mover": mover,
        "amendment_votes": [CouncilVote(councillor=n, vote="for" if i < ayes else "against", why="a second quote")
                            for i, n in enumerate(NAMES)]})


def test_an_amendment_is_counted_and_moved_in_the_second_half(monkeypatch):
    w = _town()
    pool = chamber.candidates(w)[:4]
    motions = [_motion(t.id, 5) for t in pool]
    motions[0] = _amended(motions[0], NAMES[2], 4)
    motions[1] = _amended(motions[1], NAMES[0], 4)                      # the motion's own mover: left out
    _stub(monkeypatch, ChamberAgenda(motions=motions))
    entry = chamber.commission(w)
    a = entry["motions"][0]["amendment"]
    assert a["mover"] == NAMES[2] and a["carried"] and (a["for"], a["against"]) == (4, 2)
    assert "amendment" not in entry["motions"][1]
    assert entry["motions"][0]["motion"] == motions[0].motion           # the motion's own wording is untouched
    second = chamber.brief_for(w, "the FIRST motion, {m1}")
    assert f"AN AMENDMENT is moved in this half" in second and "the motion as amended is debated" in second
    assert "AN AMENDMENT" not in chamber.brief_for(w, "the FIRST motion, {m1a}")
    assert "on the motion as amended" in chamber.division_lines(entry["motions"][0])[0][1]
    assert "on the motion," in chamber.division_lines(entry["motions"][2])[0][1]


def _amended_town(monkeypatch):
    w = _town()
    pool = chamber.candidates(w)[:4]
    motions = [_motion(t.id, 5) for t in pool]
    motions[0] = _amended(motions[0], NAMES[2], 4)
    _stub(monkeypatch, ChamberAgenda(motions=motions))
    chamber.commission(w)
    chamber.keep_first_half(w, 0, [writers.Line(speaker="guest", guest_name=NAMES[0], text=(
        "The paper is a fair piece of work but a fire engine is not a sum you can write on a napkin."))])
    return w


def _said(*said):
    """A half's lines as plain objects: these checks look at lines, not at a whole valid script."""
    from types import SimpleNamespace
    return SimpleNamespace(lines=[SimpleNamespace(speaker="guest", guest_name=who, text=t) for who, t in said])


def test_the_amendment_is_the_first_step_of_the_second_half(monkeypatch):
    """4 Dec scratch: with the amendment told apart from the half's running order, both booked amendments were left
    out, and the debate spoke of "the motion as amended" with none moved."""
    w = _amended_town(monkeypatch)
    second = chamber.brief_for(w, "the FIRST motion, {m1}")
    assert f"IN THIS ORDER: (1) {NAMES[2]} moves the amendment" in second
    assert "(4) Helen Strand puts the motion as amended" in second and "naming nobody's vote" in second
    assert second.index("(1)") < second.index("(2)") < second.index("(3)") < second.index("(4)")


def test_a_half_that_strays_from_its_running_order_is_asked_again(monkeypatch):
    w = _amended_town(monkeypatch)
    m = chamber.tonight(w)["motions"][0]
    first, rest = chamber.speakers(m)
    opening = _said(("Helen Strand", "Item one."), (first[0], "I move it."), (rest[0], "And I have views."))
    assert any(rest[0] in f for f in chamber.half_faults(w, "{m1a}", opening))
    assert not chamber.half_faults(w, "{m1a}", _said(("Helen Strand", "Item one."), (first[0], "I move it.")))
    skipped = _said((rest[0], "I am for it."), (first[0], "Again: a fire engine is not a sum you can write on a "
                                                            "napkin, as I said."), ("Helen Strand", "I put it."))
    faults = chamber.half_faults(w, "{m1}", skipped)
    assert any("the amendment is not taken" in f for f in faults) and any("say again" in f for f in faults)
    courteous = _said((NAMES[2], "I move the amendment."), ("Helen Strand", "The amendment is carried."),
                      (NAMES[0], "Thank you, Madam Mayor. Gerald Thorne, Harbour ward. Something else entirely now."))
    chamber.keep_first_half(w, 0, [writers.Line(speaker="guest", guest_name=NAMES[0], text=(
        "Thank you, Madam Mayor. Gerald Thorne, Harbour ward. The paper is a fair piece of work."))])
    assert not chamber.half_faults(w, "{m1}", courteous)          # how every speech opens is not a repeat
    taken = _said((NAMES[2], "I move the amendment."), ("Helen Strand", "The amendment is carried."),
                    (rest[0], "I am for it, and here is something new to say about it all."))
    assert not chamber.half_faults(w, "{m1}", taken)


def test_an_amendment_still_missing_is_moved_and_taken_in_code(monkeypatch):
    """4 Dec bench: 1 second half in 3 still had no amendment after the ask again."""
    w = _amended_town(monkeypatch)
    script = _debate((NAMES[3], "I'll be brief on the amendment, it's sensible."), (NAMES[4], "I am for it."),
                     (NAMES[0], "My reply."), ("Helen Strand", "I put the motion as amended."))
    assert chamber.mend_amendment(w, "the FIRST motion, {m1}", script)
    who = [l.guest_name for l in script.lines]
    assert who[:3] == [NAMES[2], NAMES[0], "Helen Strand"] and len(who) == 7
    assert "I move an amendment. To add: and that officers" in script.lines[0].text
    assert script.lines[2].text.endswith("That is four for and two against. The amendment is carried.")
    assert not chamber.mend_amendment(w, "the FIRST motion, {m1}", script)          # once only
    taken = _said((NAMES[2], "I move it, Madam Mayor."), ("Helen Strand", "On the amendment: hands up. Carried."))
    assert chamber.amendment_taken(chamber.tonight(w)["motions"][0]["amendment"],
                                   [(l.guest_name, l.text) for l in taken.lines])


def test_a_put_that_reads_the_roll_is_put_again_in_code(monkeypatch):
    """4 Dec scratch: Helen's put named four councillors for and two against, before the recorded vote read them."""
    w = _amended_town(monkeypatch)
    roll = _said((NAMES[1], "I am for it."), ("Helen Strand", f"{NAMES[0]}, {NAMES[1]}, {NAMES[2]}, for. "
                                                               f"{NAMES[5]}, against."))
    assert chamber.mend_put(w, "{m1}", roll)
    assert roll.lines[-1].text == "I put the motion as amended. A recorded vote, please, clerk."
    plain = _said(("Helen Strand", "That is carried four to two."))
    assert chamber.mend_put(w, "{m2}", plain) and plain.lines[-1].text.startswith("The question is that the council")
    fine = _said(("Helen Strand", "I put the motion. A recorded vote, please."))
    assert not chamber.mend_put(w, "{m2}", fine) and fine.lines[-1].text == "I put the motion. A recorded vote, please."


def test_nobody_is_caught_in_the_corridor_twice_while_another_will_do(monkeypatch):
    """4 Dec scratch: the mover of three motions was caught after two of them and said the same thing twice."""
    w, _ = _booked_town(monkeypatch, ayes=(6, 6, 6, 6))               # NAMES[0] moves all four, nobody loses
    motions = chamber.tonight(w)["motions"]
    picks = [chamber.corridor_for(motions, i)[0] for i in range(4)]
    assert picks[0] == NAMES[0] and len(set(picks)) == 4
    assert chamber.corridor_for(motions, 1)[1] == "voted for and won"


def test_an_agenda_with_no_amendments_still_books():
    from newsroom.models import Motion
    m = Motion.model_validate({"thread_id": "t1", "motion": "That the council settles it", "mover": NAMES[0],
                               "votes": [{"councillor": n, "vote": "for", "why": "yes"} for n in NAMES],
                               "if_carried": "Done Monday.", "if_lost": "Spring."})
    assert m.amendment == "" and m.amendment_votes == []


# ------------------------------------------------------------------ Bertram Ladner beside Dana


def test_dana_and_bertram_share_the_press_bench(monkeypatch):
    from newsroom import locations, scenes
    from newsroom.player import View
    v = View(mode="studio", show="chamber", set="interview", people=[("anchor", None), ("pundit", None)])
    assert scenes._interview_set(v) == "chamber_press"
    marks = [m for _, _, m in scenes._interview_marks(v)]
    assert marks == [locations.MARKS["chamber_press"]["host"], locations.MARKS["chamber_press"]["guest"]]
    v.people = [("anchor", None), ("guest", "Gerald Thorne")]
    assert scenes._interview_set(v) == "council_chamber"


def test_bertram_joins_a_saved_town_and_the_chambers_links(monkeypatch):
    from newsroom.world import _from_dict, _to_dict
    w = world_mod.seed()
    d = _to_dict(w)
    d["characters"] = [c for c in d["characters"] if c["id"] != "pundit"]
    back = _from_dict(d)
    assert any(c.id == "pundit" and c.name == "Bertram Ladner" for c in back.characters)
    assert schedule.SHOWS["chamber"].cast_for(T.links) == ("anchor", "pundit")


# ------------------------------------------------------------------ The Chamber's loop links


def test_the_loop_links_each_have_a_subject_and_none_recaps_the_votes(monkeypatch):
    """4 Dec scratch: four of the loop's five links told the four results and "nothing spent, nothing promised"
    again. Now none of the loop's links is a recap, and code gives each its subject in turn."""
    links = schedule.SHOWS["chamber"].briefs[T.links]
    assert len(links) == 4 and all(schedule._NOT_THE_VOTES in b for b in links)
    assert not any("the votes so far" in b or "tonight's votes mean" in b for b in links)
    w, _ = _booked_town(monkeypatch)
    rule = next(b for b in links if "{rule}" in b)
    first = chamber.brief_for(w, rule)
    assert chamber.RULES[0] in first and "{rule}" not in first
    w.record_aired("links", "The Recorded Vote Explained", None, ".", show="chamber", brief=rule)
    assert chamber.RULES[1] in chamber.brief_for(w, rule)              # the next piece of procedure, not the same
    last = next(b for b in links if "{last}" in b)
    w.record_aired("interview", "Salting Row Footpath Added to Works List", None, ".", show="chamber",
                   brief="any other business: {who} raises something small")
    w.record_aired("interview", "Recorded Vote On The First Motion", None, ".", show="chamber", brief="{d1}")
    assert '"Salting Row Footpath Added to Works List"' in chamber.brief_for(w, last)   # the loop's, not the vote



# ------------------------------------------------------------------ the chair to herself


def test_the_chair_never_says_her_own_name_or_title():
    """4 Dec scratch hours: 5 of Helen Strand's 180 lines spoke to her ("Thank you, Helen.", "Before we go further,
    Madam Mayor, ..."), all aired; the vocative comes out in code. Lines about her, and anyone else's, stay."""
    script = _said(("Helen Strand", "Thank you, Helen. We move on to the agenda now."),
                   ("Helen Strand", "Before we go further, Madam Mayor, I'd like to hear from the gallery."),
                   ("Helen Strand", "Item five. Madam Mayor, a resident has asked to come up."),
                   ("Helen Strand", "Thank you, Councillor Okoye. Helen, thank you."),
                   ("Helen Strand", "Helen Strand will take questions after the vote."),
                   (NAMES[0], "Thank you, Madam Mayor."))
    assert chamber.mend_chair(script) == 4
    assert [l.text for l in script.lines] == [
        "Thank you. We move on to the agenda now.", "Before we go further, I'd like to hear from the gallery.",
        "Item five. A resident has asked to come up.", "Thank you, Councillor Okoye. Thank you.",
        "Helen Strand will take questions after the vote.", "Thank you, Madam Mayor."]


def test_the_chair_given_a_residents_own_words_is_asked_again(monkeypatch):
    """4 Dec scratch, aired: "Madam Mayor, my name is Ruth Ashdown and I live on Quay Lane ..." under Helen Strand."""
    w, _ = _booked_town(monkeypatch)
    script = _said(("Helen Strand", "Madam Mayor, my name is Peggy Holm and I live on Quay Lane."),
                   ("Helen Strand", "Thank you, Ms Holm."))
    faults = chamber.half_faults(w, "public question time: a resident asks", script)
    assert len(faults) == 1 and "my name is Peggy Holm" in faults[0]
    assert not chamber.half_faults(w, "public question time", _said(("Peggy Holm", "My name is Peggy Holm."),
                                                                     ("Helen Strand", "Thank you, Ms Holm.")))
