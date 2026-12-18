"""The Chamber: full council, live, from 20:00 to 21:00 on council nights (docs/SHOWS.md, council.py).

From `[chamber] commission_from`, in idle time, the back office books tonight's agenda: four motions
from the stories due at council, who moves each, and how every councillor votes and why, by their
leanings. The result is counted here (a tie goes to the mayor's casting vote, against the motion by
convention), so a debate is written towards a vote already cast and never contradicts the councillors'
positions. When a motion's debate is written its thread takes the result: the vote as its latest
status, what happens next as its NEXT development, and resolving if carried. Until then the desk
leaves the agenda's threads alone, so a motion still matches its story when it comes up.

Helen Strand chairs; the councillors are council.py's. Dana is in the press seats and Miles in the
public gallery. If nothing was booked by 20:00, a stand-in agenda notes the four most-covered stories
and asks for a report back, so the hour always has business. A booked motion that can't stand (a story
that isn't open, one twice, a blocked word) gives way to one such stand-in motion, and the rest are kept.
"""
from __future__ import annotations

import logging
import re
from datetime import date, datetime

from . import council, llm, promises, safety, schedule
from .config import CONFIG
from .models import ChamberAgenda, Motion, SegmentType
from .world import Thread, World

log = logging.getLogger(__name__)

SHOW = "chamber"
MOTIONS = 4
CANDIDATES = 8
SO_FAR_CHARS = 220
_DUE = re.compile(r"council|committee|councillor|vote|mayor|planning|budget|tender|consultation|by-?law", re.I)
_SLOT = re.compile(r"\{m(\d)\}")       # a motion's debate, its second half: the one with the vote
_OPENS = re.compile(r"\{m(\d)a\}")     # its first half: moved, seconded, the first replies, no vote
_DIVISION = re.compile(r"\{d(\d)\}")   # its recorded vote, read by the chair: written here, no model
_LOBBY = re.compile(r"\{l(\d)\}")      # a word in the corridor after it with one councillor

_SYSTEM = """\
You book THE CHAMBER: full council, live, on a small-town TV station in the FICTIONAL town in the
briefing. Helen Strand, the mayor, chairs; the six councillors in THE COUNCIL vote. Choose FOUR motions
from the STORIES, the ones the council would really decide on tonight (money, a contract, a closure, a
by-law, a date fixed, a report accepted), each written as the clerk reads it ("That the council ...").
For each, the councillor who moves it, and EVERY councillor's vote (for, against or abstain) with a
one-line reason, true to their ward and leaning: they don't all agree, and a motion may be lost. Then
what happens next if it is carried and if it is lost, each a dated step, and a member of the public who
would speak on it. On ONE or TWO of the four, where a councillor would really try to change it, an
amendment: its wording, who moves it (not the motion's mover) and every councillor's vote on it; the
motion's own votes are on it as it finally stands, the amendment carried or not. Leave the others'
amendment empty. Small-town scale; nobody accused of anything the record doesn't show. Everything is
fiction. Return ONLY JSON.
"""


def _at(hhmm: str, now: float) -> float:
    h, m = (int(x) for x in hhmm.split(":"))
    return datetime.fromtimestamp(now).replace(hour=h, minute=m, second=0, microsecond=0).timestamp()


def tonight(world: World) -> dict | None:
    return next((c for c in reversed(world.chambers) if c.get("date") == world.last_date), None)


def should_commission(world: World, now: float | None = None) -> bool:
    """Only when The Chamber is what airs at eight on the channel that's on: Channel 8 runs on a council night
    too, and on 2026-11-19 it booked an agenda, votes and all, for a sitting it had no hour for."""
    now = now or schedule.now()
    return (council.council_night(date.fromtimestamp(now)) and tonight(world) is None
            and _at(CONFIG.chamber.commission_from, now) <= now < _at(CONFIG.chamber.airs_at, now)
            and schedule.show_at(_at(CONFIG.chamber.airs_at, now)).id == SHOW)


def candidates(world: World) -> list[Thread]:
    """Open stories, those heading for the council first (their NEXT or status says so), then by coverage."""
    def due(t: Thread) -> bool:
        return bool(_DUE.search(f"{t.next_development} {t.status} {t.title}"))
    return sorted(world.open_threads(), key=lambda t: (not due(t), -t.mentions))[:CANDIDATES]


def on_agenda(world: World) -> set[str]:
    """Tonight's motions' threads whose votes haven't been taken: the desk leaves them be until then."""
    c = tonight(world)
    return {m["thread_id"] for m in c["motions"] if not m.get("applied")} if c else set()


def _row(world: World, t: Thread) -> str:
    people = ", ".join(p.name for pid in t.people if (p := world.person(pid))) or "nobody named yet"
    return (f"  - [{t.id}] {t.title} ({t.phase}, covered {t.mentions}x): {t.status}"
            + (f" Planned next: {t.next_development}" if t.next_development else "") + f" People: {people}.")


def _council_rows(world: World) -> str:
    rows = [f"  - {p.name}, {p.role}: {p.notes}" for p in council.who(world)]
    return f"  - {council.CHAIR}, Mayor, in the chair (the casting vote on a tie)\n" + "\n".join(rows)


def commission(world: World) -> dict:
    """Book tonight's agenda and votes (the model, or the stand-in if it fails) and record them."""
    pool = candidates(world)
    if not pool:
        return _record(world, None)
    user = (f"BRIEFING\n{world.summary_for_editor()}\n\nTHE COUNCIL:\n{_council_rows(world)}\n\nSTORIES:\n"
            + "\n".join(_row(world, t) for t in pool)
            + ("\n" + said if (said := promises.for_chamber(world, date.fromisoformat(world.last_date))) else ""))
    try:
        agenda = llm.complete_json("chamber", ChamberAgenda, _SYSTEM, user)
    except llm.LLMError as e:
        log.warning("chamber: no agenda (%s); the stand-in takes tonight", e)
        return _record(world, None)
    return _record(world, _checked(world, agenda))


def _checked(world: World, agenda: ChamberAgenda) -> list[Motion | None]:
    """The agenda's motions, each one that can't stand as None for a stand-in motion to take its place.

    Any open story will do, not only the STORIES list: the briefing shows the model every open story, and on
    2026-11-19 a good agenda was thrown away whole because one motion took the harbour wall survey, open and
    covered 26 times but not among the eight candidates. A made-up or finished story, a story twice, or a
    blocked word (a motion's wording becomes its story's status, read on teletext) loses just that motion."""
    live, taken, out = {t.id for t in world.open_threads()}, set(), []
    for i, m in enumerate(agenda.motions, 1):
        if m.thread_id not in live:
            why = "isn't an open story"
        elif m.thread_id in taken:
            why = "is on the agenda twice"
        elif bad := safety.check(safety.strings(m)):
            why = f"has {bad!r} in it"
        else:
            out.append(m)
            taken.add(m.thread_id)
            continue
        log.warning("chamber: motion %d's story %s %s; a stand-in motion takes its place", i, m.thread_id, why)
        out.append(None)
    return out


def count(votes: list[dict]) -> dict:
    """The result: carried on more for than against; a tie goes to the chair's casting vote, against."""
    n = {k: sum(1 for v in votes if v["vote"] == k) for k in ("for", "against", "abstain")}
    return {**n, "carried": n["for"] > n["against"], "casting": n["for"] == n["against"]}


def _votes(world: World, cast: list) -> list[dict]:
    """One vote per councillor, in council order: a name the model got wrong is dropped, a councillor
    it left out abstains."""
    by = {}
    for v in cast:
        p = world.person_by_name(v.councillor)
        if p and p.name not in by:
            by[p.name] = {"councillor": p.name, "vote": v.vote, "why": v.why}
    return [by.get(name, {"councillor": name, "vote": "abstain", "why": "did not speak to it"})
            for name, *_ in council.COUNCILLORS]


def _stand_in_motion(world: World, t: Thread, i: int, names: list[str]) -> dict:
    """A motion that notes the story and asks for a report back: business for the hour without a model."""
    nxt = council.next_meetings(date.fromisoformat(world.last_date), 2)[-1]
    return {"thread_id": t.id, "motion": f"That the council notes the latest on {t.title.rstrip('.')} "
                                         "and asks officers to report back to the next meeting",
            "mover": names[i % len(names)],
            "votes": [{"councillor": n, "vote": "abstain" if j == (i + 1) % len(names) else "for",
                       "why": "wants the full report first" if j == (i + 1) % len(names) else "it needs a report"}
                      for j, n in enumerate(names)],
            "if_carried": f"Officers report back to full council on {nxt:%A} {nxt.day} {nxt:%B}.",
            "if_lost": "It goes back to committee.", "public": "", "stand_in": True}


def _record(world: World, booked: list[Motion | None] | None) -> dict:
    """Tonight's sitting: the model's motions in its order, a stand-in motion wherever one is None (all four
    with no booking), from the candidates not already on the agenda."""
    names = [name for name, *_ in council.COUNCILLORS]
    booked = booked if booked is not None else [None] * MOTIONS
    pool = candidates(world) or sorted(world.open_threads(), key=lambda t: -t.mentions)
    spare = iter([t for t in pool if t.id not in {m.thread_id for m in booked if m}])
    motions = []
    for i, m in enumerate(booked):
        if m is None:
            if t := next(spare, None):
                motions.append(_stand_in_motion(world, t, i, names))
            continue
        mover = world.person_by_name(m.mover)
        motions.append({"thread_id": m.thread_id, "motion": m.motion,
                        "mover": mover.name if mover and mover.name in names else names[0],
                        "votes": _votes(world, m.votes), "if_carried": m.if_carried, "if_lost": m.if_lost,
                        "public": m.public})
        if amended := _amendment(world, m, motions[-1]["mover"]):
            motions[-1]["amendment"] = amended
    entry = {"date": world.last_date, "motions": motions}
    if all(m.get("stand_in") for m in motions):
        entry["stand_in"] = True
    for m in entry["motions"]:
        t = world.thread(m["thread_id"])
        m["title"] = t.title if t else ""
        m.update(count(m["votes"]))
        m["applied"] = False
    with world.lock:
        world.chambers = (world.chambers + [entry])[-30:]
    log.info("chamber: tonight %s%s", " | ".join(
        f"{m['thread_id']} {m['for']}-{m['against']}-{m['abstain']} {'carried' if m['carried'] else 'lost'}"
        + (f" (amendment {'carried' if a['carried'] else 'lost'} {a['for']}-{a['against']})"
           if (a := m.get("amendment")) else "")
        + (" (stand-in)" if m.get("stand_in") and not entry.get("stand_in") else "")
        for m in entry["motions"]), " (stand-in)" if entry.get("stand_in") else "")
    return entry


def _amendment(world: World, m: Motion, mover: str) -> dict | None:
    """The amendment to a booked motion, counted, or None: none asked for, or one moved by nobody on the council
    or by the motion's own mover, or with fewer than three votes cast on it."""
    if not m.amendment.strip():
        return None
    by = world.person_by_name(m.amendment_mover)
    names = {name for name, *_ in council.COUNCILLORS}
    if not by or by.name not in names or by.name == mover or len(m.amendment_votes) < 3:
        log.info("chamber: the amendment to %s left out (moved by %r, %d votes)", m.thread_id, m.amendment_mover,
                 len(m.amendment_votes))
        return None
    votes = _votes(world, m.amendment_votes)
    return {"text": m.amendment, "mover": by.name, "votes": votes, **count(votes)}


def _booked(world: World) -> dict:
    return tonight(world) or _record(world, None)    # nothing booked by 20:00: the stand-in, recorded once, no call


def motion_in(brief: str) -> int | None:
    """Which motion an item's brief puts to the vote: "{m2}" is the second (its index, from 0)."""
    m = _SLOT.search(brief or "")
    return int(m.group(1)) - 1 if m else None


def _mark(rx: re.Pattern, brief: str) -> int | None:
    m = rx.search(brief or "")
    return int(m.group(1)) - 1 if m else None


def opens_in(brief: str) -> int | None:
    """The motion whose debate an item's brief opens ("{m2a}"): no vote in it, and no story filed."""
    return _mark(_OPENS, brief)


def division_in(brief: str) -> int | None:
    """The motion whose recorded vote an item is ("{d2}")."""
    return _mark(_DIVISION, brief)


def lobby_in(brief: str) -> int | None:
    """The motion a word in the corridor follows ("{l2}")."""
    return _mark(_LOBBY, brief)


def fixed(brief: str) -> bool:
    """An item of the agenda's own, not the loop after it: a debate's half, a recorded vote, a word in the corridor."""
    return any(rx.search(brief or "") for rx in (_SLOT, _OPENS, _DIVISION, _LOBBY))


def _result(m: dict) -> str:
    names = {k: [v["councillor"] for v in m["votes"] if v["vote"] == k] for k in ("for", "against", "abstain")}
    tally = "; ".join(f"{len(names[k])} {k if k != 'abstain' else 'abstaining'}"
                      + (f" ({', '.join(names[k])})" if names[k] else "") for k in ("for", "against", "abstain"))
    how = (" — a tie: Helen Strand's casting vote goes against, by convention, so it is LOST" if m["casting"]
           else ": CARRIED" if m["carried"] else ": LOST")
    return tally + how


def brief_for(world: World, brief: str) -> str:
    """An item's brief with its motion in full. "{m2a}" is the first half of the second motion's debate: the
    motion, who moves it, where every councillor stands and why, and the member of the public, with no vote.
    "{m2}" is its second half: the same, the first half as it aired, and the result, which the recorded vote
    ("{d2}", written here) reads out after it. "{l2}" is the councillor Miles catches in the corridor after it."""
    motions = _booked(world)["motions"]

    def stands(m: dict) -> str:
        whys = "; ".join(f"{v['councillor']}: {v['vote']}, {v['why']}" for v in m["votes"])
        return (f"\"{m['motion']}\" on [{m['thread_id']}] {m['title']}, moved by {m['mover']}. WHERE THEY STAND: {whys}"
                + (f". From the public: {m['public'].rstrip('.')}" if m.get("public") else ""))

    def opening(mt: re.Match) -> str:
        i = int(mt.group(1)) - 1
        if i >= len(motions):
            return "any other business (no vote is taken)"
        m = motions[i]
        first, rest = speakers(m)
        mover, seconder, reply = (first + first[-1:] * 2)[:3]
        return (f"{stands(m)}. THIS IS THE FIRST HALF OF ITS DEBATE: Helen Strand calls the item, the motion is read "
                f"and moved, {mover} makes the case, {seconder} seconds it, and {reply} replies"
                + (", and the member of the public is heard" if m.get("public") else "")
                + f". ONLY THESE COUNCILLORS SPEAK IN THIS HALF: {', '.join(first)}. "
                + (f"{', '.join(rest)} wait for the second half, and so does the mover's right of reply. " if rest else
                   "The mover's right of reply waits for the second half. ")
                + "NO vote is taken in this half and nobody says how it will go: Helen Strand breaks off with the "
                "debate still running, saying nothing of halves or breaks")

    def motion(mt: re.Match) -> str:
        i = int(mt.group(1)) - 1
        if i >= len(motions):
            return "any other business (no vote is taken)"
        m = motions[i]
        first = m.get("first_half")
        a = m.get("amendment")
        amended = (f"AN AMENDMENT is moved in this half, before the motion is put: {a['mover']} moves \"{a['text']}\". "
                   "It is seconded and debated briefly, then Helen Strand takes it on a show of hands and says the "
                   f"result: {_result(a)}. Then the motion{' as amended' if a['carried'] else ''} is debated to its "
                   "end. " if a else "")
        if not first:
            return (f"{stands(m)}. {amended}Helen Strand puts the motion and calls a recorded vote, her line the "
                    "last; the roll and the result are read in the next item: do NOT say them here. "
                    f"THE RESULT, for you to write towards and NOT to say: {_result(m)}. What follows: "
                    + (m['if_carried'] if m['carried'] else m['if_lost']).rstrip('.'))
        # The amendment is a step of the half's running order: told apart from it (4 Dec), both amendments were
        # left out, and the debate spoke of "the motion as amended" with none moved.
        as_amended = " as amended" if a and a["carried"] else ""
        rest = speakers(m)[1]
        steps = ([f"{a['mover']} moves the amendment \"{a['text']}\", someone seconds it in a line, and Helen Strand "
                  f"takes it on a show of hands and says the result: {_result(a)}"] if a else []) + [
            (f"{', '.join(rest)}, who haven't spoken yet, make their cases on the motion{as_amended}" if rest else
             f"the debate on the motion{as_amended} goes on")
            + "; anyone may answer a point made in the first half with something new, but nobody says again what "
              "they said there",
            f"{m['mover']}'s right of reply",
            f"Helen Strand puts the motion{as_amended} and calls a recorded vote, her line the last, naming nobody's "
            "vote: the roll and the result are read in the next item, so do NOT say them here"]
        return (f"{stands(m)}. THIS IS THE SECOND HALF OF ITS DEBATE, carrying on from the first, which aired just "
                "before. IN THIS ORDER: " + " ".join(f"({k}) {s};" for k, s in enumerate(steps, 1))
                + f" THE FIRST HALF, AS IT AIRED (carry on from it; nobody repeats a speech):\n{first}\n"
                + f"THE RESULT, for you to write towards and NOT to say: {_result(m)}. What follows: "
                + (m['if_carried'] if m['carried'] else m['if_lost']).rstrip('.'))

    def lobby(mt: re.Match) -> str:
        i = int(mt.group(1)) - 1
        if i >= len(motions):
            return "one councillor on the night so far"
        m, (name, did) = motions[i], corridor_for(motions, i)
        return (f"the vote on [{m['thread_id']}] {m['title']}, {'carried' if m['carried'] else 'lost'} "
                f"{m['for']}-{m['against']}. Miles catches {name}, who {did}, for a quick word: how it went and what "
                "happens next. That councillor and Miles only (Dana is not in it), a few short lines")

    if lobby_in(brief) is not None:
        return _LOBBY.sub(lobby, brief)
    if opens_in(brief) is not None:
        return _OPENS.sub(opening, brief)
    return _in_turn(world, brief, motions) if motion_in(brief) is None else _SLOT.sub(motion, brief)


def speakers(m: dict) -> tuple[list[str], list[str]]:
    """Who speaks in each half of a motion's debate: the mover, a seconder from their side and the first voice
    against (or abstaining) open it, and the others wait for the second half. Named here because, left to the
    model, a first half heard every councillor and the mover's reply, and its second half had only repeats left."""
    names = [v["councillor"] for v in m["votes"] if v["councillor"] != m["mover"]]
    way = {v["councillor"]: v["vote"] for v in m["votes"]}
    side = way.get(m["mover"], "for")
    seconder = next((n for n in names if way[n] == side), names[0] if names else m["mover"])
    other = "against" if side == "for" else "for"
    reply = (next((n for n in names if way[n] == other), None) or next((n for n in names if way[n] != side), None)
             or next((n for n in names if n != seconder), seconder))
    first = list(dict.fromkeys([m["mover"], seconder, reply]))
    return first, [n for n in names if n not in first]


def corridor_for(motions: list[dict], i: int) -> tuple[str, str]:
    """Who Miles catches after motion `i`'s vote, and what they did: the mover after the first and third, someone
    on the losing side after the others (the mover where nobody lost), and nobody caught twice in a night while
    another will do (on 4 Dec Gerald Thorne, mover of three, was caught after two and said the same twice)."""
    taken: set[str] = set()
    name, m, lost = "", motions[i], "against"
    for j, m in enumerate(motions[:i + 1]):
        lost = "for" if not m["carried"] else "against"
        losers = [v["councillor"] for v in m["votes"] if v["vote"] == lost and v["councillor"] != m["mover"]]
        order = [m["mover"], *losers] if j % 2 == 0 or not losers else [*losers, m["mover"]]
        order += [v["councillor"] for v in m["votes"] if v["councillor"] not in order]
        name = next((n for n in order if n not in taken), order[0])
        taken.add(name)
    if name == m["mover"]:
        return name, f"moved it ({'carried' if m['carried'] else 'lost'})"
    way = next((v["vote"] for v in m["votes"] if v["councillor"] == name), lost)
    return name, (f"voted {lost} and lost" if way == lost else "abstained" if way == "abstain" else
                  f"voted {way} and won")


_NUMBERS = ("no", "one", "two", "three", "four", "five", "six", "seven")


def _roll(names: list[str]) -> str:
    said = [f"Councillor {n}" for n in names]
    return said[0] if len(said) == 1 else ", ".join(said[:-1]) + " and " + said[-1]


def division_lines(m: dict) -> list[tuple[str, str]]:
    """The recorded vote as the chair reads it: (speaker's name, line). Helen Strand alone: the chamber's set
    seats her and three councillors, and a roll answered by all six would put three of them off it."""
    names = {k: [v["councillor"] for v in m["votes"] if v["vote"] == k] for k in ("for", "against", "abstain")}
    n = {k: _NUMBERS[min(len(v), len(_NUMBERS) - 1)] for k, v in names.items()}
    against = f"Against: {_roll(names['against'])}." if names["against"] else "Against: none."
    abstain = (f" Abstaining: {_roll(names['abstain'])}." if names["abstain"] else " No abstentions.")
    if m["casting"]:
        result = (f"That is {n['for']} for and {n['against']} against. As chair I have the casting vote, and by "
                  "convention I cast it against. The motion falls.")
    else:
        result = (f"That is {n['for']} for and {n['against']} against. The motion is "
                  f"{'carried' if m['carried'] else 'lost'}.")
    put = "the motion as amended" if (m.get("amendment") or {}).get("carried") else "the motion"
    return [(council.CHAIR, f"A recorded vote on {put}, then. The clerk has the names, and I'll read them."),
            (council.CHAIR, f"Those voting for: {_roll(names['for'])}." if names["for"] else "Voting for: none."),
            (council.CHAIR, against + abstain),
            (council.CHAIR, result)]


def division_script(world: World, brief: str, schema):
    """The recorded vote's script, written here (no model), or None if the brief isn't one: `schema` is the
    debate's, so it goes on air as any other item of the show."""
    i = division_in(brief)
    motions = _booked(world)["motions"]
    if i is None or i >= len(motions):
        return None
    m = motions[i]
    tally = f"{'carried' if m['carried'] else 'lost'} {m['for']}-{m['against']}"
    chair = world.person_by_name(council.CHAIR)
    return schema.model_validate({
        "lines": [{"speaker": "guest", "guest_name": who, "text": text} for who, text in division_lines(m)],
        "headline": f"Recorded Vote On The {_ORDINALS[i].title()} Motion: {tally.title()}",
        "lower_third": f"Recorded vote: {tally}",
        "guest_name": council.CHAIR, "guest_role": chair.role if chair else "Mayor of Port Wexley",
        "thread_id": None})


def keep_first_half(world: World, i: int, lines: list) -> None:
    """The first half of motion `i`'s debate as it will air, for the second half to carry on from."""
    c = tonight(world)
    if c and i < len(c["motions"]):
        with world.lock:
            c["motions"][i]["first_half"] = "\n".join(
                f"  {l.guest_name or l.speaker}: {l.text}" for l in lines)[:FIRST_HALF_CHARS]


REPEAT_WORDS = 8       # a run this long from the first half, said again in the second, is a speech said twice


def _run_words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower())


# How a councillor opens any speech ("Thank you, Madam Mayor. Gerald Thorne, Harbour ward."): said every time,
# so not a speech said twice (it sent a good second half back in the 4 Dec bench).
_OPENER = re.compile(r"^\s*(?:(?i:thank you|thanks)\b[^.]{0,40}\.\s*)?(?:[A-Z][\w'-]+ [A-Z][\w'-]+,[^.]{0,40}"
                     r"\bward\b[^.]*\.\s*)?")


def _runs(text: str) -> set[tuple[str, ...]]:
    w = _run_words(_OPENER.sub("", text, count=1))
    return {tuple(w[k:k + REPEAT_WORDS]) for k in range(len(w) - REPEAT_WORDS + 1)}


_INTRODUCES = re.compile(r"\bmy name is\b|\bI live (?:on|in|at|up|down)\b", re.I)
# The chair's own name or title said to herself ("Thank you, Helen.", "Before we go further, Madam Mayor, I'd like
# to hear from the gallery."): 5 of her 180 lines in the two 4 Dec scratch hours, all aired.
_HER = r"(?:Madam Mayor|Madam Chair|Mayor Strand|Mrs Strand|Ms Strand|Helen Strand|Helen|Mayor)"


def mend_chair(script) -> int:
    """Takes the chair's own name or title out of her lines where she says it to herself, in code: how many lines
    changed. A line under her name that opens "Madam Mayor, my name is ..." is someone else's (half_faults)."""
    n = 0
    for l in getattr(script, "lines", []):
        who = getattr(l, "guest_name", None) or (getattr(script, "guest_name", None) if l.speaker == "guest" else None)
        if who != council.CHAIR:
            continue
        text = re.sub(rf",\s*{_HER}\s*(?=[.!?])", "", l.text)                 # "Thank you, Helen." -> "Thank you."
        text = re.sub(rf",\s*{_HER}\s*,", ",", text)                            # ", Madam Mayor, I'd" -> ", I'd"
        text = re.sub(rf"(^|[.!?]\s+){_HER}\s*,\s*(\w)",                       # "Madam Mayor, a resident" -> "A resident"
                      lambda m: m.group(1) + m.group(2).upper(), text)
        if text != l.text and text.strip():
            l.text, n = text, n + 1
    return n


def half_faults(world: World, brief: str, script) -> list[str]:
    """What a half of a motion's debate got wrong against its brief, for one more ask (the 4 Dec scratch hour):
    a first half that hears a councillor the second half is waiting for; a second half that leaves out the
    booked amendment, or says a first-half speech again. And in any item, the chair speaking a member of the
    public's piece from the lectern (4 Dec: "Madam Mayor, my name is Ruth Ashdown ..." under Helen Strand, aired)."""
    motions = (tonight(world) or {}).get("motions") or []
    said = [(l.guest_name or l.speaker, l.text) for l in getattr(script, "lines", [])]
    out = []
    public = [t for who, t in said if who == council.CHAIR and _INTRODUCES.search(t)]
    if public:
        out.append("Helen Strand, in the chair, is given a member of the public's own words (they introduce "
                   "themselves; those lines are the resident's, under their own name): "
                   + "; ".join(f"\"{t[:90]}\"" for t in public))
    if (i := opens_in(brief)) is not None and i < len(motions):
        first, rest = speakers(motions[i])
        early = [n for n in dict.fromkeys(who for who, _ in said) if n in rest]
        if early:
            out.append(f"{', '.join(early)} spoke in the first half, but only {', '.join(first)} speak in it")
    elif (i := motion_in(brief)) is not None and i < len(motions):
        m = motions[i]
        if (a := m.get("amendment")) and not amendment_taken(a, said):
            out.append(f"the amendment is not taken: {a['mover']} moves it (\"{a['text']}\") and Helen Strand "
                       f"takes it on a show of hands, {_result(a)}, before the other speakers")
        before = set().union(*(_runs(l.split(": ", 1)[-1]) for l in (m.get("first_half") or "").splitlines())) if m.get(
            "first_half") else set()
        again = [f"{who}: \"{t[:80]}\"" for who, t in said if who != council.CHAIR and _runs(t) & before]
        if again:
            out.append("these say again what was said in the first half: " + "; ".join(again))
    return out


_RESULT_SAID = re.compile(r"\b(?:carried|lost|falls|defeated)\b|\b(?:one|two|three|four|five|six|\d)\s+"
                          r"(?:votes?\s+)?(?:to|against)\s+(?:none|nil|one|two|three|four|five|six|\d)\b", re.I)
_HANDS = re.compile(r"\bhands?\b|\bin favour\b|\bcarried\b|\bfalls\b|\blost\b", re.I)


def amendment_taken(a: dict, said: list[tuple[str, str]]) -> bool:
    """Whether a second half moves its amendment (its mover's "I move it", or a line naming it) and the chair
    takes it (a line of hers naming it, with a show of hands or its result)."""
    return (any(who == a["mover"] and re.search(r"\bmove|amend", t, re.I) for who, t in said)
            and any(who == council.CHAIR and "amend" in t.lower() and _HANDS.search(t) for who, t in said))


def mend_amendment(world: World, brief: str, script) -> bool:
    """A second half still without its amendment after one more ask (1 in 3 in the 4 Dec bench): the amendment is
    moved, seconded and taken at its start in code, as the recorded vote is read. True if it was."""
    motions = (tonight(world) or {}).get("motions") or []
    lines = getattr(script, "lines", [])
    if (i := motion_in(brief)) is None or i >= len(motions) or not lines or not (a := motions[i].get("amendment")):
        return False
    if amendment_taken(a, [(l.guest_name or l.speaker, l.text) for l in lines]):
        return False
    seconder = next((v["councillor"] for v in a["votes"] if v["vote"] == "for" and v["councillor"] != a["mover"]),
                    None)
    n = {k: _NUMBERS[min(a[k], len(_NUMBERS) - 1)] for k in ("for", "against")}
    abstain = sum(v["vote"] == "abstain" for v in a["votes"])
    result = (f"That is {n['for']} each way. As chair I cast against, by convention, and the amendment falls."
              if a["casting"] else
              f"That is {n['for']} for and {n['against']} against"
              + (f", {_NUMBERS[min(abstain, len(_NUMBERS) - 1)]} abstaining" if abstain else "")
              + f". The amendment is {'carried' if a['carried'] else 'lost'}.")
    said = [(a["mover"], f"Madam Mayor, before we go on, I move an amendment. {a['text'].strip()}"),
            *([(seconder, "Seconded, Madam Mayor.")] if seconder else []),
            (council.CHAIR, f"The amendment is moved{' and seconded' if seconder else ''}. On a show of hands, then. "
                            + result)]
    lines[:0] = [lines[0].model_copy(update={"speaker": "guest", "guest_name": who, "text": text, "mood": None})
                 if hasattr(lines[0], "model_copy") else type(lines[0])(speaker="guest", guest_name=who, text=text)
                 for who, text in said]
    return True


def mend_put(world: World, brief: str, script) -> bool:
    """A second half whose last line, the chair putting the motion, reads the roll or the result (4 Dec: "Councillor
    Thorne, ... for. Councillor Tregarthen, Councillor Hammond, against"), which the recorded vote reads next:
    that line is put again in code. True if it was."""
    motions = (tonight(world) or {}).get("motions") or []
    lines = getattr(script, "lines", [])
    if (i := motion_in(brief)) is None or i >= len(motions) or not lines or lines[-1].guest_name != council.CHAIR:
        return False
    m, text = motions[i], lines[-1].text
    named = sum(1 for v in m["votes"] if v["councillor"].split()[-1] in text)
    if named < 3 and not _RESULT_SAID.search(text):
        return False
    question = re.sub(r"^That\s+", "", m["motion"].strip().rstrip("."))
    lines[-1].text = ("I put the motion as amended. A recorded vote, please, clerk."
                      if (m.get("amendment") or {}).get("carried") else
                      f"The question is that {question}. A recorded vote, please, clerk.")
    return True


FIRST_HALF_CHARS = 4000


# The council's procedure, one piece each time "{rule}" comes round for Bertram to explain.
RULES = ("the recorded vote: why the chair reads every councillor's name into the minutes",
         "an amendment: how it is moved and seconded, and why it is voted on before the motion",
         "the chair's casting vote on a tie, and the convention that she casts it against",
         "the mover's right of reply, and why the mover speaks last",
         "public question time: who may come to the lectern, and what the council owes them",
         "a petition: what happens to it once it is handed in, and which committee takes it",
         "standing orders, and what a point of order is (and isn't)")


# The officers' reports the council receives without a vote, one each time "{report}" comes round.
REPORTS = ("the harbour office's report on the quay, the moorings and its winter works",
           "the town clerk's report on the council's correspondence and its committees' dates",
           "the treasurer's report on the town's accounts for the quarter")
_ORDINALS = ("first", "second", "third", "fourth", "fifth", "sixth")


def _tonights(world: World) -> list[dict]:
    """What tonight's Chamber has written so far (filed as each item is written, aired or not yet)."""
    with world.lock:
        return [e for e in world.archive if e["date"] == world.last_date and e.get("show") == SHOW
                and e["type"] != SegmentType.ad_break.value]


def _ward(role: str) -> str:
    return role.removeprefix("Councillor, ").split(";")[0]


def _public(world: World, aired: list[dict]) -> list[str]:
    """Who has spoken from the public tonight: the people in tonight's items who don't sit on the council."""
    seats = {council.CHAIR, *(name for name, *_ in council.COUNCILLORS)}
    return list(dict.fromkeys(
        p.name for e in aired for pid in e.get("people", []) if (p := world.person(pid)) and p.name not in seats))


def turns(world: World, brief: str, motions: list[dict] | None = None) -> dict:
    """Whose turn a loop brief's marks are, as _in_turn says them to the writer and turn_faults holds the item to:
    "who" (and "who_ward") the next councillor round the table, "ward" the next ward to bring a petition (round the
    other way), "vote" the index of the next of tonight's motions put. Each is counted from the items already written
    with that mark. Only the marks the brief has."""
    out: dict = {}
    if not any(mark in (brief or "") for mark in ("{who}", "{ward}", "{vote}")):
        return out
    motions = _booked(world)["motions"] if motions is None else motions
    aired = _tonights(world)
    turn = lambda mark: sum(1 for e in aired if mark in (e.get("brief") or ""))  # noqa: E731
    if "{who}" in brief:
        name, role, *_ = council.COUNCILLORS[turn("{who}") % len(council.COUNCILLORS)]
        out["who"], out["who_ward"] = name, _ward(role)
    if "{ward}" in brief:
        wards = [_ward(role) for _, role, *_ in reversed(council.COUNCILLORS)]
        out["ward"] = wards[turn("{ward}") % len(wards)]
    if "{vote}" in brief and (put := [i for i, m in enumerate(motions) if m.get("applied")]):
        out["vote"] = put[turn("{vote}") % len(put)]
    return out


# The loop after the agenda, by what each item is about. On 2026-12-17 any other business on the Salting Lane lamps and
# stile (20:32) came back as "Salting Steps Lamp and Stile Rail Costed for Officers" (20:50), and a petition on the
# Salting path (20:42) as a public question with the same ninety-two names (20:45). Their headlines share too few
# words for writers._repeated (a third: "path" and "footpath", "lamps" and "lamp"), so this reads what each is about,
# as Out and About's features are read. Over the four sittings logged (11-05 to 12-17, 47 items with their re-asks),
# two words in common caught every retelling and nothing else, once dates and the council's own words were left out:
# also the second engine's decision, the harbour report and the Remembrance route on 11-05, the Saltby ferry rail, the
# harbour office accounts and the pool costings on 11-19, the Harbour Row gully on 12-03 and the moorings report 12-17.
LOOP_SHARED = 2
_LOOP_WORDS = frozenset("""a an and at by for from her his in into its of on our the their to with who what this that
    sent send officer officers question questions asked asks ask petition petitions raised raises raise council councils
    councillor councillors chamber mayor tonight agenda heads head goes go report reports received noted costed costing
    costings put back seek seeks sought wants want over after before due still new about gets get call calls review
    reply answer answered committee committees highways set sets item items business member members public
    port wexley harbour quay town street road lane
    monday tuesday wednesday thursday friday saturday sunday january february march april may june july august
    september october november december first second third fourth fifth sixth seventh eighth ninth tenth eleventh
    twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth twenty thirtieth
    thirty""".split())


def _loop_subject(headline: str) -> set[str]:
    """What a loop item's headline is about: its words, plurals folded, the council's own words and dates left out."""
    out = set()
    for w in re.findall(r"[a-z]+(?:'[a-z]+)?", (headline or "").lower()):
        w = w.removesuffix("'s")
        if w in _LOOP_WORDS:
            continue
        if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        if len(w) > 2 and w not in _LOOP_WORDS:
            out.add(w)
    return out


def _shared(a: set[str], b: set[str]) -> list[str]:
    """The words two subjects have in common, a word and its compound counted as one ("path" and "footpath")."""
    return sorted({x for x in a for y in b
                   if x == y or (min(len(x), len(y)) >= 4 and (x.endswith(y) or y.endswith(x)))})


def on_its_motion(world: World, headline: str, brief: str) -> bool:
    """A public question on one of tonight's votes ("{vote}") that is about a motion: it shares the motion's words by
    rights, and asked for "a different subject" it left the fire engine vote for the Cannery plaque (2026-11-21)."""
    if "{vote}" not in (brief or ""):
        return False
    motions = (tonight(world) or {}).get("motions") or []
    new = _loop_subject(headline)                # two of a motion's words, as voted_story files the news: one ("date")
    return any(len(_shared(new, _loop_subject(f"{m.get('title', '')} {m.get('motion', '')}"))) >= MOTION_WORDS
               for m in motions)                 # tied the correspondence report to the lifeboat door's start date


def same_business(world: World, headline: str, brief: str) -> tuple[str, list[str]] | None:
    """An item of the loop after the agenda (or the business before it) that this interview tells again: (its
    headline, the words in common), or None. Not the agenda's own items, nor a question on a vote about its motion."""
    if fixed(brief) or on_its_motion(world, headline, brief):
        return None
    new = _loop_subject(headline)
    earlier = [e["headline"] for e in _tonights(world) if e["type"] == SegmentType.interview.value
               and e.get("headline") and not fixed(e.get("brief") or "")
               and not on_its_motion(world, e["headline"], e.get("brief") or "")]
    for head in reversed(earlier):
        if len(shared := _shared(new, _loop_subject(head))) >= LOOP_SHARED:
            return head, shared
    return None


def turn_faults(world: World, brief: str, script, mine: dict | None) -> list[str]:
    """Where a loop item isn't whose turn the brief said (`mine`, from turns()): on 2026-12-17 it was Sandra Okoye's
    turn for any other business and Alan Penhaligon raised his Salting lamps again; the petition from Saltby ward had
    Penhaligon speak for it; and the public question on the second engine vote was the Salting petition again."""
    if not mine or fixed(brief):
        return []
    seats = {name for name, *_ in council.COUNCILLORS}
    first = next((n for line in getattr(script, "lines", []) if (n := getattr(line, "guest_name", None)) in seats), None)
    out = []
    if (who := mine.get("who")) and first != who:
        out.append(f"it is {who}'s turn ({mine.get('who_ward')}): {who} raises it, the first councillor to speak"
                   + (f", not {first}" if first else ""))
    if (ward := mine.get("ward")) and (member := next((n for n, role, *_ in council.COUNCILLORS if _ward(role) == ward),
                                                      None)) and first != member:
        out.append(f"the petition comes from {ward}, so its own councillor, {member}, is the first to speak for it"
                   + (f", not {first}" if first else ""))
    motions = (tonight(world) or {}).get("motions") or []
    if (i := mine.get("vote")) is not None and i < len(motions):
        m = motions[i]
        if not _shared(_loop_subject(getattr(script, "headline", "")),
                       _loop_subject(f"{m.get('title', '')} {m.get('motion', '')}")):
            out.append(f"the question is about tonight's {_ORDINALS[i]} vote, on [{m['thread_id']}] {m['title']}, and "
                       "this one's headline is about something else")
    return out


def _in_turn(world: World, brief: str, motions: list[dict]) -> str:
    """A brief from the loop after the agenda, with whose turn it is. The six angles come round two or three
    times in the hour, and word for word the same brief got the same item: on 2026-11-19 Lucy Hammond asked
    about the Cannery shed twice (and a resident a third time), the harbour office accounts were noted twice,
    Jean Corran brought the pool petition three times, and "do NOT do any of these again" stopped none of it.
    So the code takes the turns: "{who}" is the next councillor round the table, "{vote}" the next of
    tonight's motions, "{report}" the next officer's report, "{ward}" the next ward to bring a petition,
    "{story}" the next of the week's stories off the agenda, each counted from the items already written
    with that mark; "{resident}" is somebody who hasn't spoken; and a brief that has been round before is
    told what it made then."""
    aired = _tonights(world)
    turn = lambda mark: sum(1 for e in aired if mark in (e.get("brief") or ""))  # noqa: E731
    mine = turns(world, brief, motions)
    out = brief
    if "{who}" in out:
        out = out.replace("{who}", f"{mine['who']} ({mine['who_ward']})")
    if "{vote}" in out:
        if "vote" in mine:
            i = mine["vote"]
            m = motions[i]
            out = out.replace("{vote}", f"tonight's {_ORDINALS[i]} vote, on [{m['thread_id']}] {m['title']} "
                                        f"({'carried' if m['carried'] else 'lost'} {m['for']}-{m['against']}, moved "
                                        f"by {m['mover']})")
        else:
            out = out.replace("{vote}", "one of tonight's motions")
    if "{report}" in out:
        out = out.replace("{report}", REPORTS[turn("{report}") % len(REPORTS)])
    if "{rule}" in out:
        out = out.replace("{rule}", RULES[turn("{rule}") % len(RULES)])
    if "{last}" in out:                        # the loop's latest item: the ward business a link follows
        heard = [e for e in aired if e.get("type") in ("interview", "vox_pop") and e.get("headline")
                 and not fixed(e.get("brief") or "")]
        out = out.replace("{last}", f"\"{heard[-1]['headline']}\"" if heard else "the latest item")
    if "{ward}" in out:
        out = out.replace("{ward}", mine["ward"])
    if "{story}" in out:                       # a story of the week's that the agenda doesn't have, a new one each time
        agenda = {m["thread_id"] for m in motions}
        pool = sorted((t for t in world.briefing_threads() if t.id not in agenda), key=lambda t: t.id)
        t = pool[turn("{story}") % len(pool)] if pool else None
        out = out.replace("{story}", f"[{t.id}] {t.title}" if t else "one of the week's stories")
    if "{resident}" in out:
        spoke = _public(world, aired)
        out = out.replace("{resident}", "a resident who has not been at the lectern tonight"
                          + (f" (NOT {', '.join(spoke)}, who have spoken)" if spoke else ""))
    before = [e["headline"] for e in aired if e.get("brief") == brief and e.get("headline")]
    if before:
        out += (". This kind of item has come round before tonight, as " + "; ".join(f"\"{h}\"" for h in before)
                + ": do NOT write that again. Something new this time: other people, another subject and its own "
                  "headline, or what has happened in the chamber since")
    return out


def for_prompt(world: World) -> str:
    """The council in session for every item in the show: the members, the agenda, what has happened so far."""
    c = _booked(world)
    # Each motion with where it stands: on 2026-11-19 the links said "three votes settled, bowling green left"
    # three times after the fourth was carried, from an agenda with no results on it and an earlier link to copy.
    voted = [m for m in c["motions"] if m.get("applied")]
    agenda = "\n".join(
        f"  {i + 1}. \"{m['motion']}\" (moved by {m['mover']}) — "
        + (f"VOTED: {'CARRIED' if m['carried'] else 'LOST'} {m['for']}-{m['against']}" if m.get("applied")
           else "not yet voted on")
        for i, m in enumerate(c["motions"]))
    if voted:
        agenda += ("\n  ALL of the agenda has been voted on: no motion is left to come, and nobody says one is."
                   if len(voted) == len(c["motions"]) else
                   f"\n  {len(voted)} of {len(c['motions'])} voted on so far.")
    aired = _tonights(world)
    public = _public(world, aired)
    spoke = ("\nFROM THE PUBLIC ALREADY TONIGHT (anyone new at the lectern or in the gallery is somebody else, from "
             f"another street): {', '.join(public)}" if public else "")
    # "Don't repeat it" wasn't enough: on 2026-11-01 the loop came round three times with the same
    # Gull's Rest debate, the same Christmas-lights petition and the same three vox pops.
    done = ("\nSO FAR TONIGHT (do NOT do any of these again, even when this kind of item comes round: no motion "
            "debated twice (its two halves are one debate, the second carrying on from the first), and a different "
            "question, petition, report, speaker and subject; a callback is fine):\n"
            + "\n".join(
        f"  - {e['type'].replace('_', ' ')}: {e['headline']}: {e['text'][:SO_FAR_CHARS]}" for e in aired)) if aired else ""
    return (f"FULL COUNCIL IN SESSION, live from the council chamber.\nTHE COUNCIL (speak as speaker \"guest\" with "
            f"guest_name their exact name):\n{_council_rows(world)}\nTONIGHT'S AGENDA, in this order:\n{agenda}"
            f"{promises.for_chamber(world, date.fromisoformat(world.last_date))}{spoke}{done}")


def settle(world: World, i: int) -> str | None:
    """Motion `i`'s vote goes to its story, once: what follows is its NEXT development, and a carried
    motion starts it resolving (the caller files the beat, with `status_of`). Returns the thread id, or
    None if there is nothing to settle."""
    c = tonight(world)
    if not c or i >= len(c["motions"]) or c["motions"][i].get("applied"):
        return None
    m = c["motions"][i]
    t = world.thread(m["thread_id"])
    if t is None:
        return None
    with world.lock:
        t.next_development = (m["if_carried"] if m["carried"] else m["if_lost"])[:200]
        if m["carried"] and t.phase in ("emerging", "developing", "peak"):
            t.phase = "resolving"
        m["applied"] = True
    if m["carried"]:                           # what the council voted would follow is now a promise to keep
        promises.record(world, date.fromisoformat(c["date"]), t, m["if_carried"])
    log.info("chamber: motion %d on %s %s %d-%d; next: %s", i + 1, t.id, "carried" if m["carried"] else "lost",
             m["for"], m["against"], t.next_development[:80])
    return t.id


# The night after a sitting, a news item on the council's business files under the motion it is about (voted_story).
# On 2026-12-03 the motions' stories had their next step dated 17 December, so the news's briefing listed them as
# waiting for their day; the writers told the votes with no thread_id, and as headlines like "Four Votes Settled, Wall
# Money Still Unsigned" share too few words with the stories' old titles ("Mayor Says Harbour Wall Money Still Unsigned
# Ahead Of Council Budget"), each opened a story of its own: t901, t902, t906, t907, t913, t917 and t922, folded back
# by the editors at 21:00, 23:00 and 01:00 while a council headline led nearly every bulletin.
FILES_FOR_H = 16                   # from the sitting to noon the next day
MOTION_WORDS = 2                   # of a motion's own words, to file an item under it
_COUNCIL_WORDS = frozenset("council councils councillor councillors chamber vote votes voted motion motions".split())
_COUNCIL_NAMED = frozenset("council councils councillor councillors chamber".split())
_VOTED_WORDS = frozenset("vote votes voted motion motions carried carries carry lost refer refers referred settled "
                         "passed backed rejected".split())


def _words(text: str) -> set[str]:
    from .world import _story_words
    return _story_words(text)


def voted_story(world: World, headline: str, now: float) -> tuple[str | None, list[str]] | None:
    """For a news item with no story of its own, after a sitting: (the thread of the motion its headline is about, by
    MOTION_WORDS of its own words, and those words), or (None, []) for a recap of the votes that names none of them,
    which opens no story (the council voted on these and nothing else), or None where the rule has no say (no sitting
    in the last FILES_FOR_H hours, or not the council's business). A motion is known by its own words, those no other
    motion tonight shares: "refer ... to the 17 December meeting with no figure promised" was in three of them."""
    c = world.chambers[-1] if world.chambers else None
    if not c or not c.get("motions"):
        return None
    sat = council.sits_at(date.fromisoformat(c["date"]))
    said = set(re.findall(r"[a-z]+", (headline or "").lower()))
    if not (sat <= now < sat + FILES_FOR_H * 3600) or not said & _COUNCIL_WORDS:
        return None
    own = [_words(f"{m.get('title', '')} {m['motion']}") for m in c["motions"]]
    new = _words(headline) - _words(" ".join(_COUNCIL_WORDS | _VOTED_WORDS))   # in their folded forms ("carrie")
    best, why = None, []
    for i, words in enumerate(own):
        mine = words - set().union(*(w for j, w in enumerate(own) if j != i))
        if len(shared := sorted(new & mine)) > len(why) and world.thread(c["motions"][i]["thread_id"]):
            best, why = c["motions"][i]["thread_id"], shared
    # Two of a motion's own words: one filed "Council Carries Votes Ahead Of Seventeenth" under the wall (its title's
    # "ahead") and a ward member's gully under the pool ("costed") in the replay of the night. Only a headline that
    # names the council is a recap turned away: "fans vote for the player of the month" is not.
    if best and len(why) >= MOTION_WORDS:
        return best, why
    return (None, []) if said & _COUNCIL_NAMED and said & _VOTED_WORDS else None


def status_of(world: World, i: int) -> str:
    """The thread's status line for motion `i`'s vote, before it is settled."""
    m = (tonight(world) or {}).get("motions", [])[i]
    return (f"Full council voted {m['for']}-{m['against']}, motion {'carried' if m['carried'] else 'lost'}: "
            f"{m['motion']}")[:160]
