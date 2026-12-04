"""The council's promises (promises.py): a carried motion's what-follows is kept, the story desk gives the
verdict, The Chamber and SEVENTEXT show them. The model is stubbed: no network."""
from __future__ import annotations

from datetime import date, datetime

from newsroom import chamber, council, desk, promises, teletext, world as world_mod
from newsroom.models import ChamberAgenda, CouncilVote, Motion, PromiseVerdict, StoryPlan, ThreadUpdate

NAMES = [name for name, *_ in council.COUNCILLORS]
MEETING = date(2026, 11, 5)                                     # a Thursday, full council


def _town():
    w = world_mod.seed()
    w.threads, w.last_date = [], MEETING.isoformat()
    for title in ("Harbour wall tender", "Second fire engine", "Christmas lights cherry-picker", "Market winter timetable"):
        w.thread(w.update_thread(None, title, "so far")).next_development = "Full council decides on Thursday"
    return w


def _motion(tid, ayes, then):
    votes = [CouncilVote(councillor=n, vote="for" if i < ayes else "against", why="because") for i, n in enumerate(NAMES)]
    return Motion(thread_id=tid, motion=f"That the council settles {tid}", mover=NAMES[0], votes=votes,
                  if_carried=then, if_lost="It goes back to committee.", public="")


def _meeting(w, monkeypatch):
    """Four motions booked, the first three carried, and every vote taken."""
    ids = [t.id for t in chamber.candidates(w)]
    agenda = ChamberAgenda(motions=[
        _motion(ids[0], 5, "The tender is awarded by Friday 13 November."),
        _motion(ids[1], 4, "The budget committee names a date by the 28th."),
        _motion(ids[2], 6, "Officers will look into hiring one."),
        _motion(ids[3], 1, "The later hours start on Monday.")])
    monkeypatch.setattr(chamber.llm, "complete_json", lambda *a, **k: agenda)
    chamber.commission(w)
    for i in range(4):
        chamber.settle(w, i)
    return ids


def test_a_promise_falls_due_on_the_day_its_own_words_give():
    for said, due in (("The tender is awarded by Friday 13 November.", date(2026, 11, 13)),
                      ("Officers report back to full council on Thursday 19 November.", date(2026, 11, 19)),
                      ("The committee names a date by the 28th.", date(2026, 11, 28)),
                      ("The barriers go up on the 3rd.", date(2026, 12, 3)),
                      ("The later hours start on Monday.", date(2026, 11, 9)),
                      ("Work begins on Thursday.", date(2026, 11, 12)),            # the next one, not today
                      ("It is settled on 4 January.", date(2027, 1, 4)),
                      ("Officers will look into hiring one.", date(2026, 11, 19)),  # undated: the next full council
                      ("It is done on 30 February.", date(2026, 11, 19))):
        assert promises.due_date(said, MEETING) == due, said


def test_a_carried_motion_leaves_a_promise_and_a_lost_one_doesnt(monkeypatch):
    w = _town()
    ids = _meeting(w, monkeypatch)
    ps = promises.open_(w)
    assert [(p["thread_id"], p["due"]) for p in ps] == [
        (ids[0], "2026-11-13"), (ids[2], "2026-11-19"), (ids[1], "2026-11-28")]         # the soonest due first
    assert ps[0]["text"] == "The tender is awarded by Friday 13 November." and ps[0]["made"] == "2026-11-05"
    assert promises.tally(w) == {"open": 3, "kept": 0, "broken": 0, "lapsed": 0}
    chamber.settle(w, 0)                                         # a vote is filed once
    assert len(promises.open_(w)) == 3
    back = world_mod._from_dict(world_mod._to_dict(w))           # and they are saved with the town
    assert [p["id"] for p in promises.open_(back)] == [p["id"] for p in ps]


def test_the_desk_sees_this_rounds_promises_and_gives_the_verdict(monkeypatch):
    w = _town()
    ids = _meeting(w, monkeypatch)
    w.last_date = "2026-11-15"                                   # two days past the tender's day
    todo = desk.batch(w)
    mine = {p["thread_id"]: p for p in promises.open_(w)}
    seen = []

    def complete_json(task, schema, system, user, **kw):
        seen.append(user)
        return StoryPlan(updates=[ThreadUpdate(thread_id=t.id, phase="developing", next_development="On.") for t in todo],
                         promises=[PromiseVerdict(id=mine[ids[0]]["id"], state="broken", note="No tender: the bids came in over."),
                                   PromiseVerdict(id="p999", state="kept")])
    monkeypatch.setattr(desk.llm, "complete_json", complete_json)
    assert desk.plan(w) is not None
    assert "COUNCIL PROMISES" in seen[0] and "OVERDUE by 2 days (was due Friday 13 November)" in seen[0]
    assert f"[{mine[ids[2]]['id']}]" in seen[0] and "due Thursday 19 November" in seen[0]
    # The fire engine's story waits in the running-stories pool for its day, the 28th: its promise comes
    # up with it, when the desk plans it again.
    assert f"[{mine[ids[1]]['id']}]" not in seen[0]
    done = next(p for p in w.promises if p["id"] == mine[ids[0]]["id"])
    assert (done["state"], done["settled"], done["note"]) == ("broken", "2026-11-15", "No tender: the bids came in over.")
    assert promises.tally(w) == {"open": 2, "kept": 0, "broken": 1, "lapsed": 0}


def test_a_verdict_on_a_story_not_planned_this_round_waits(monkeypatch):
    w = _town()
    ids = _meeting(w, monkeypatch)
    p = next(p for p in promises.open_(w) if p["thread_id"] == ids[0])
    plan = StoryPlan(promises=[PromiseVerdict(id=p["id"], state="kept", note="Awarded.")])
    desk.apply(w, plan, only={ids[1]})
    assert p["state"] == "open"
    assert "COUNCIL PROMISES" not in promises.for_desk(w, MEETING, only={"t-none"})
    desk.apply(w, plan, only={ids[0]})
    # its story's NEXT is still to come (Friday 13 November), so the verdict waits for that day to pass
    assert p["state"] == "open" and promises.pending(p)["state"] == "kept"
    promises.ripen(w, date(2026, 11, 14))
    assert p["state"] == "kept" and p["note"] == "Awarded."


def test_a_promise_follows_a_merged_story_and_lapses_with_a_closed_one(monkeypatch):
    w = _town()
    ids = _meeting(w, monkeypatch)
    by = {p["thread_id"]: p for p in promises.open_(w)}
    assert w.merge_thread(ids[0], ids[1])                         # the tender's story folds into the fire engine's
    w.thread(ids[2]).phase = "closed"
    assert promises.lapse(w, date(2026, 11, 10)) == 1
    assert by[ids[0]]["thread_id"] == ids[1] and by[ids[0]]["state"] == "open"
    assert by[ids[2]]["state"] == "lapsed" and by[ids[2]]["note"] == "the story ended without it"
    assert promises.lapse(w, date(2026, 12, 30)) == 2             # a month past their days, and nobody asked
    assert promises.open_(w) == []


def test_the_chamber_is_told_what_it_still_owes(monkeypatch):
    w = _town()
    _meeting(w, monkeypatch)
    w.last_date = "2026-11-19"                                    # the next full council
    seen = []
    monkeypatch.setattr(chamber.llm, "complete_json",
                        lambda task, schema, system, user, **kw: seen.append(user) or (_ for _ in ()).throw(chamber.llm.LLMError("down")))
    chamber.commission(w)
    assert "PROMISES THE COUNCIL HAS MADE AND NOT YET KEPT" in seen[0] and "OVERDUE by 6 days" in seen[0]
    assert "due TODAY" in seen[0] and "PROMISES THE COUNCIL HAS MADE" in chamber.for_prompt(w)


def test_seventext_has_a_council_watch_page(monkeypatch):
    w = _town()
    ids = _meeting(w, monkeypatch)
    first = next(p for p in promises.open_(w) if p["thread_id"] == ids[0])
    promises.settle(w, next(p for p in promises.open_(w) if p["thread_id"] == ids[2])["id"], "kept", "Hired.")
    page = next(p for p in teletext.pages(w, datetime(2026, 11, 15, 2, 14)) if p["num"] == 175)
    said = [r.get("t", "") for r in page["rows"]]
    assert "Promised at full council: 1 kept," in said and "0 broken, 2 still to come." in said
    assert said.index("OVERDUE since Fri 13 Nov") < said.index("DUE Sat 28 Nov") < said.index("KEPT")
    assert first["text"][:30] in " ".join(said)
    assert teletext.height(page["rows"]) <= len(teletext.BODY)
    empty = next(p for p in teletext.pages(world_mod.seed(), datetime(2026, 11, 15, 2, 14)) if p["num"] == 175)
    assert any("Nothing promised yet" in r.get("t", "") for r in empty["rows"])


def test_a_voted_story_is_not_closed_or_put_off_past_its_promise(monkeypatch):
    """On the council night of 2026-11-19 the senior editor's memo, an hour after the votes, had t476 closed (its
    promise lapsed, "the story ended without it") and t447 moved to the day after its promise fell due."""
    w = _town()
    ids = _meeting(w, monkeypatch)
    tender, engine = w.thread(ids[0]), w.thread(ids[1])              # due Friday 13 and Saturday 28 November
    by = {p["thread_id"]: p for p in promises.open_(w)}
    was = (tender.phase, tender.next_development)

    def plan(tid, phase, nxt, **kw):
        desk.apply(w, StoryPlan(updates=[ThreadUpdate(thread_id=tid, phase=phase, next_development=nxt)], **kw), only=set(ids))

    plan(ids[0], "closed", "Closed: folded into the winter works.")
    assert (tender.phase, tender.next_development) == was and by[ids[0]]["state"] == "open"
    assert promises.lapse(w, MEETING) == 0                            # nothing ended without its promise
    plan(ids[0], "resolving", "On Monday 16 November the bids are opened again.")       # past Friday the 13th
    assert tender.next_development == was[1]
    plan(ids[0], "resolving", "On Tuesday 10 November the clerk posts the three bids.")  # a step before the day
    assert tender.next_development == "On Tuesday 10 November the clerk posts the three bids."
    plan(ids[0], "developing", "The surveyor walks the wall again.")                     # no day: nothing put off
    assert tender.next_development == "The surveyor walks the wall again."
    # with its verdict in the same plan, the close goes through
    plan(ids[0], "closed", "Closed: the tender went to Pascoe's on Friday 13 November.",
         promises=[PromiseVerdict(id=by[ids[0]]["id"], state="kept", note="Awarded to Pascoe's.")])
    # the verdict is given for its day, and the close waits for that day as any close does (desk._held)
    assert promises.pending(by[ids[0]])["state"] == "kept" and promises.pending(by[ids[0]])["on"] == "2026-11-13"
    assert (tender.phase, tender.closes_on) == ("resolving", "2026-11-13")
    assert promises.lapse(w, date(2026, 11, 14)) == 0 and by[ids[0]]["state"] == "kept"
    # an overdue promise no longer holds its story: it is a story in itself
    w.last_date = "2026-11-30"
    plan(ids[1], "closed", "Closed: the committee never named a date.")
    assert engine.phase == "closed"


def test_the_senior_editor_is_told_the_promises_it_must_leave_standing(monkeypatch):
    from newsroom import senior
    from newsroom.models import SeniorMemo

    w = _town()
    seen = []

    def complete_json(task, schema, system, user, **kw):
        seen.append(user)
        return SeniorMemo(memo="1) Hold the board as it is.", merges=[], new_thread=None)
    monkeypatch.setattr(senior.llm, "complete_json", complete_json)
    senior.review(w, dry=True)
    assert "COUNCIL PROMISES STILL OPEN" not in seen[0]               # before any vote: nothing to say
    ids = _meeting(w, monkeypatch)
    monkeypatch.setattr(senior.llm, "complete_json", complete_json)
    senior.review(w, dry=True)
    told = seen[1].split("COUNCIL PROMISES STILL OPEN")[1].split("Write the memo")[0]
    assert all(f"on [{tid}]" in told for tid in ids[:3]) and f"on [{ids[3]}]" not in told      # the lost motion: none
    assert "Do not ask the desk to close one" in told and "due Friday 13 November" in told
    assert "not put off past the promise's day" in promises.for_desk(w, MEETING)


def test_a_verdict_the_desk_wont_give_doesnt_let_the_close_through(monkeypatch):
    """A story the memo brings within reach settles no promise (desk.apply's `only`): on 2026-11-19 t447 and t476
    both came to the desk that way. A close with a verdict that is then skipped would lapse the promise as before."""
    w = _town()
    ids = _meeting(w, monkeypatch)
    by = {p["thread_id"]: p for p in promises.open_(w)}
    engine = w.thread(ids[1])
    plan = StoryPlan(updates=[ThreadUpdate(thread_id=ids[1], phase="closed", next_development="Closed: no date was named.")],
                     promises=[PromiseVerdict(id=by[ids[1]]["id"], state="broken", note="No date.")])
    desk.apply(w, plan, only={ids[0]}, reach={ids[1]})                 # within reach, not this round's
    assert engine.phase != "closed" and by[ids[1]]["state"] == "open"
    # and a promise that came with a story folded in holds the story it joined
    assert w.merge_thread(ids[0], ids[2])                              # the tender folds into the lights
    lights = w.thread(ids[2])
    desk.apply(w, StoryPlan(updates=[ThreadUpdate(thread_id=ids[2], phase="closed", next_development="Closed.")]),
               only=set(ids))
    assert lights.phase != "closed" and by[ids[0]]["state"] == "open"


def test_a_verdict_waits_for_the_day_its_story_step_happens(monkeypatch):
    """At 01:22 on 2026-12-04 the desk gave p007 "kept: the letter went out on 4 December" while its story's NEXT was
    still "On Friday 4 December the letter goes out"; breakfast then said it goes out this morning."""
    w = _town()
    ids = _meeting(w, monkeypatch)
    p = next(p for p in promises.open_(w) if p["thread_id"] == ids[0])
    w.last_date = "2026-11-13"                                          # the promise's own day, before dawn
    nxt = "On Friday 13 November the clerk posts the award to Pascoe's."
    desk.apply(w, StoryPlan(updates=[ThreadUpdate(thread_id=ids[0], phase="developing", next_development=nxt)],
                            promises=[PromiseVerdict(id=p["id"], state="kept", note="Awarded.")]), only={ids[0]})
    assert p["state"] == "open" and promises.pending(p) == {"state": "kept", "note": "Awarded.", "on": "2026-11-13"}
    row = promises.for_desk(w, date(2026, 11, 13), only={ids[0]})
    assert "VERDICT ALREADY GIVEN (KEPT" in row and "nobody says it is before then" in row
    # its verdict given, the story may move on past the promise's day
    later = "On Thursday 3 December full council hears the contract signed."
    desk.apply(w, StoryPlan(updates=[ThreadUpdate(thread_id=ids[0], phase="developing", next_development=later)]),
               only={ids[0]})
    assert w.thread(ids[0]).next_development == later
    assert promises.ripen(w, date(2026, 11, 13)) == 0 and p["state"] == "open"      # not on the day itself
    assert promises.lapse(w, date(2026, 11, 14)) == 0 and p["state"] == "kept" and p["settled"] == "2026-11-13"


def test_a_pending_verdict_stands_when_its_story_ends_and_an_undated_one_at_once(monkeypatch):
    w = _town()
    ids = _meeting(w, monkeypatch)
    by = {p["thread_id"]: p for p in promises.open_(w)}
    assert promises.settle(w, by[ids[0]]["id"], "broken", "Never awarded.", on=MEETING)
    w.thread(ids[0]).phase = "closed"                                   # closed in the round that gave it
    assert promises.lapse(w, MEETING) == 0 and by[ids[0]]["state"] == "broken"     # not "ended without it"
    assert promises.settle(w, by[ids[1]]["id"], "kept", "Bought.", on=None)
    assert by[ids[1]]["state"] == "kept"
