"""Open Mic at the Harbour Lights: Channel 8's stand-up night, 22:30 to 23:00 (docs/ENGINE.md, "Channel 8's evening":
the comedy's first kind, a stand-up night on the monologue's footing; chosen by the user 2026-12-14 from
docs/CHANNEL8_PROPOSALS.md).

Des Kneebone ("hw_host", High Water's host: thirty summers at the Saltby pier theatre) comperes in the back room of the
Harbour Lights, the pub at the top of Harbour Row. Four acts a night: three locals having a go, drawn in code (grown-up
residents with a job, not busy on Channel 7, not on Channel 8 lately, not on the mic in the last REST_DAYS), and a
visiting headliner from out of town, whom the booking invents and the town never meets again. One back-office call
(Sonnet, as the soap's) books each act's persona and bits (a set-up, a punchline and a tag each) and a closer, and
Des's own lines; the live writer performs them, Des bringing each act on and seeing them off. Des never speaks in the
middle of a set (`mend_speakers`, in the check and again before the voicing, after writers.wrong_mouths). A word at the
bar with the headliner is a backup, past the order, for time to spare.

Fiction inside the town (writers.FICTION_SHOWS, as Marina Row): a set is a performance, so nothing said in it becomes
a memory, a quotable line or the news. Only that it aired is kept. An act names nobody from the town (`check`).

The laughs come from the booking (`heard`): a laugh after the line that says a booked punchline, a bigger one after
its tag, applause as an act comes on and after their closer. The writer may also end a line with [laugh], [big laugh]
or [applause] (its rules amend writers._COMMON_RULES' "no brackets" for this), the stronger counting where both do;
Haiku left those off two sets in three in the rehearsals. Before the voicing (workers.PRE_VOICE_HOOKS) the marks come
off and where the room reacts is noted; after it (workers.VOICED_HOOKS) each reaction goes in as a line of its own,
the speaker's mouth shut, as The Last Ferry's house band does. The reactions are recordings in assets/laughs/, to be
made with the Stable Audio 3 app in Pinokio (`python -m entertainment.openmic laughs`, GPU): the user's suggestion
2026-12-14, Stable Audio having been kept off air for its licence (12-06), so theirs to confirm. With none there the
show airs without them, and says so in the log once.
"""
from __future__ import annotations

import logging
import random
import re
import zlib
from datetime import date, datetime
from pathlib import Path

from pydantic import BaseModel, Field

from newsroom import llm, schedule
from newsroom.config import CONFIG
from newsroom.models import Line, SegmentType as T
from newsroom.schedule import Item as I, Show
from newsroom.world import World
from newsroom.writers import _COMMON_RULES, _MIDDLE

from . import creative

log = logging.getLogger(__name__)

SHOW = "openmic"
TITLE = "Open Mic at the Harbour Lights"
SHORT = "Open Mic"
AIRS_AT = "22:30"
BOOK_FROM = "19:00"                     # well clear of the film at 21:00, whose breaks keep the workers busy
TASK = "openmic" if "openmic" in CONFIG.llm.routes else "senior_editor"     # Sonnet, as the soap's plan
HOST, HOST_NAME = "hw_host", "Des Kneebone"
REST_DAYS = 60                          # a local doesn't take the mic again within this
CHANNEL8_DAYS = 14                      # nor if they were on Channel 8 in another show this lately
LOCALS = 3                              # then the headliner: two filled 17 minutes of the half hour (rehearsed 12-14)
BITS = (7, 9)                           # bits an act books, fewest and most: five, said a line each, ran 100 s
SET_LINES = 16                          # an act's lines below which the set is asked again, once (then it stands)
TOKEN = re.compile(r"\{(open|act[1-4]|spot|bar|close)\}")

SET = "set_openmic"
SET_NAME = "the Harbour Lights' back room"
SET_BLURB = ("the back room of the Harbour Lights on comedy night: a mic stand in a spotlight, a brick wall behind, "
             "a few tables, the bar's light through the door")
SET_COLOURS = ((92, 52, 48), (58, 40, 44))          # the brick and the dark floor, for a placeholder until there is art
MARKS = {"host": (96, 150, 2, 1), "panel_1": (200, 150, 2, -1), "panel_2": (272, 150, 2, -1)}

# The room's reactions, by the mark the writer gives (assets/laughs/<kind>_<n>.wav). What each is asked of the model.
LAUGHS_DIR = CONFIG.paths.assets / "laughs"
MARK = re.compile(r"\s*\[(laugh|big laugh|applause)\]", re.I)
ANY_MARK = re.compile(r"\s*\[[^\]]{1,30}\]")                       # any other stage mark: never voiced
KINDS = {"laugh": "laugh", "big laugh": "big", "applause": "applause"}
STRENGTH = ("laugh", "big", "applause")
# Each take its own room (2026-12-14): one prompt with four seeds gave four takes of a kind the user heard as "very
# similar", and measured so (tone colour 0.97-0.99 alike within a kind, against 0.87-0.93 between kinds).
PROMPTS = {
    "laugh": (3, (
        "a small pub audience chuckling warmly at a joke, a ripple of laughter that fades, twenty people",
        "scattered laughter in a small room, a few people laughing, one man's deep chuckle, then quiet",
        "a pub back room audience giving a short surprised burst of laughter, women and men, close",
        "a soft titter of laughter from a small seated audience, a couple of snorts and giggles",
    )),
    "big": (4, (
        "a pub comedy audience roaring with laughter, belly laughs, a man wheezing, a hand slapping a table",
        "a small comedy club crowd bursting into big laughter with a whoop and a few claps",
        "forty people in helpless laughter in a small room, a woman shrieking with laughter, laughter rolling on",
        "a pub audience groaning then breaking into loud laughter, a couple of claps",
    )),
    "applause": (5, (
        "a small pub audience clapping and cheering a comedian, whistles, warm",
        "enthusiastic applause from forty people in a small room, a few whoops, the clapping fading",
        "polite steady applause from a seated pub audience, no cheering",
        "a pub crowd clapping hard and stamping their feet, cheering",
    )),
}
TAKES = 4                               # recordings of each kind, drawn in turn so a laugh isn't the same one twice
LAUGH_RMS = 0.05                        # under the voices (ambience.VOICE_RMS is 0.085)
# Not sfx.py's cartoon settings: those add "cartoon sound effect" to the prompt, steer away from any voice (a laugh
# IS voices) and cut every take to 2 s, which would have made a 5 s round of applause 2 s of something else.
ROOM = "recorded live in the room, natural, no music"
ROOM_NEGATIVE = "music, melody, singing, speech, words, talking, microphone feedback"


# ------------------------------------------------------------------ the booking

class Bit(BaseModel):
    premise: str = Field(min_length=8, max_length=220, description="the set-up, as the act would start it")
    punch: str = Field(min_length=3, max_length=220, description="the punchline, word for word")
    tag: str = Field(min_length=3, max_length=220, description="the tag: a second, quicker laugh off the same joke, "
                                                               "said after the room has laughed")


class Act(BaseModel):
    name: str = Field(min_length=3, max_length=40, description="exactly as given; the headliner's, invented")
    persona: str = Field(min_length=10, max_length=200, description="their manner on stage, in a line")
    bits: list[Bit] = Field(min_length=BITS[0], max_length=BITS[1])
    closer: str = Field(min_length=8, max_length=240, description="the last line: a callback to an earlier bit")


class Headliner(Act):
    home: str = Field(min_length=3, max_length=40, description="the town or city they come from, not Port Wexley's "
                                                               "coast")


class OpenMicBooking(BaseModel):
    """Tonight's acts and Des's lines for Open Mic at the Harbour Lights (entertainment/openmic.py)."""
    locals: list[Act] = Field(min_length=LOCALS, max_length=LOCALS)
    headliner: Headliner
    des: list[str] = Field(min_length=3, max_length=6,
                           description="Des's own one-liners for the night: old pier-theatre gags, gentle")


_SYSTEM = """\
You book OPEN MIC AT THE HARBOUR LIGHTS, a stand-up night on a small-town TV station's second channel, in the FICTIONAL
seaside town in the briefing. Des Kneebone comperes: sixties, thirty summers at the Saltby pier theatre, a bow tie,
terrible puns, kind to every act. Book:
- locals: for each of TONIGHT'S LOCALS, in order, having a go at stand-up for the first time or nearly: their manner
  on stage in a line, then {bits_min} to {bits_max} BITS from their own life and work as THEIR RECORD gives it,
  played for laughs (a set-up, a punchline and a tag, word for word), and a closer that calls back to an earlier bit. A
  local is funny about themselves: nervous, deadpan, or over-prepared.
- headliner: a visiting comic from somewhere else in Britain (a name you invent, of the GENDER given, and their home
  town), a seasoned club act, with {bits_min} to {bits_max} bits about their own life, touring, and being a visitor at
  the seaside, each with its tag, and a closer that calls back.
- des: three to six of Des's own one-liners for between the acts.
The jokes must be JOKES: a real turn at the end, a surprise, a specific detail; no puns that are only puns (Des has
those), no "what's the deal with", no explaining the joke. Gentle, for half past ten on a local channel: no swearing,
nothing cruel, no jokes about any group of people, politics or religion. An act names NOBODY from the town but
themselves: no resident, presenter, councillor or business by name (an aunt, a boss, a neighbour, unnamed). Nothing
here is news or fact about the town. Never a bit from RECENT SETS again. Return ONLY JSON.
"""


def _at(hhmm: str, now: float) -> float:
    h, m = (int(x) for x in hhmm.split(":"))
    return datetime.fromtimestamp(now).replace(hour=h, minute=m, second=0, microsecond=0).timestamp()


def tonight(world: World) -> dict | None:
    return next((k for k in reversed(world.openmics) if k.get("date") == world.last_date), None)


def should_commission(world: World, now: float | None = None) -> bool:
    now = now or schedule.now()
    return (tonight(world) is None and _at(BOOK_FROM, now) <= now < _at(AIRS_AT, now) + 20 * 60
            and schedule.show_at(_at(AIRS_AT, now)).id == SHOW)


def rotation(day: date) -> str:
    """schedule.ROTATIONS for 22:30: the stand-up after a film, the closedown on a night with none (movie_night's
    21:00 is the closedown then, and the comedy would come back on after the test card)."""
    from . import movie_night

    return SHOW if movie_night.tonight(day) else "closedown"


def _since(world: World, days: int) -> str:
    return date.fromordinal(date.fromisoformat(world.last_date).toordinal() - days).isoformat()


def _off_the_mic(world: World) -> set[str]:
    """Locals who were on the mic lately, or on Channel 8 in another show lately."""
    from .highwater_show import _lately_on_channel8

    since = _since(world, REST_DAYS)
    return _lately_on_channel8(world) | {a["name"] for k in world.openmics
                                         if k.get("date", "") >= since and k.get("date") != world.last_date
                                         for a in k["acts"] if a.get("local")}


# A child's role, as the town writes them: world.is_teen is for casting teenage voices and says nothing of a child,
# so both scratch runs of 2026-12-15 booked "Child, guy competition entrant" for 22:30 in a pub. Never "children's"
# (a party entertainer, a choir leader), and "boy"/"girl" only leading the role (an author of The Post Boat Girl).
CHILD_ROLE = re.compile(r"\b(child|kids?|toddler|baby|infant)\b|\bage(d)? ([1-9]|1[0-7])\b|^\s*(boy|girl)\b", re.I)


def locals_(world: World) -> list[dict]:
    """Tonight's locals: a seeded draw on the date among grown-up residents with a job, not busy on Channel 7
    (unless that leaves fewer than two) and not on the mic or Channel 8 lately."""
    from newsroom import world as world_mod

    resting = _off_the_mic(world)

    def drawn(kinds: tuple[str, ...], out: set[str]) -> list:
        return sorted((p for p in world.people if p.kind in kinds and not world_mod.is_teen(p.role)
                       and not CHILD_ROLE.search(p.role or "") and p.name not in out and p.role and p.role != "resident"
                       and not world.presenter_named(p.name)), key=lambda p: p.name)
    pool = drawn(("resident",), resting)
    if len(pool) < LOCALS:                             # a new town: its worthies too, never its officials
        pool = drawn(("resident", "worthy"), resting)
    if len(pool) < LOCALS:                             # and on its second night, last week's comics again
        log.warning("openmic: %d locals not resting; the draw is from those who are too", len(pool))
        pool = drawn(("resident", "worthy"), set())
    busy = creative.busy(world)
    free = [p for p in pool if p.name not in busy]
    if len(free) >= LOCALS:
        pool = free
    else:
        log.warning("openmic: %d locals not busy on Channel 7; the draw is from all %d", len(free), len(pool))
    picked = random.Random(f"openmic-{world.last_date}").sample(pool, LOCALS)
    return [{"name": p.name, "role": p.role, "local": True} for p in picked]


def _gender(world: World) -> str:
    return random.Random(f"openmic-headliner-{world.last_date}").choice("fm")


def _voice(name: str, gender: str) -> str:
    from newsroom.world import GUEST_VOICES_F, GUEST_VOICES_M

    pool = GUEST_VOICES_F if gender == "f" else GUEST_VOICES_M
    return pool[zlib.crc32(name.encode()) % len(pool)]


_pins: set[str] = set()                 # the headliners pinned to a voice in this process (register's undo clears)


def _pin(k: dict) -> None:
    """The headliner speaks in a voice of their gender: they are nobody in the town, so their name alone would hash
    to any guest voice. Pinned for the run (world.PINNED_VOICES), as the soap's characters are."""
    from newsroom import world as world_mod

    h = next((a for a in k["acts"] if not a.get("local")), None)
    if h and h.get("voice") and h["name"] not in world_mod.PINNED_VOICES:
        world_mod.PINNED_VOICES[h["name"]] = (h["voice"], 1.0, "b")
        _pins.add(h["name"])


def _record_of(world: World, name: str) -> str:
    p = world.person_by_name(name)
    if p is None:
        return "nothing yet"
    said = [m["said"] for m in p.memories[-3:] if m.get("said")]
    return "; ".join([p.role or "resident", *said])


def _recent(world: World) -> list[str]:
    return [b["premise"] for k in world.openmics[-6:] if k.get("date") != world.last_date
            for a in k["acts"] for b in a["bits"]]


def commission(world: World) -> dict:
    """Book tonight's night: the locals here, then their material, the headliner's and Des's by the model."""
    ls, g = locals_(world), _gender(world)
    recent = _recent(world)
    user = (f"TONIGHT'S LOCALS, in order:\n" + "\n".join(f"  - {x['name']}, {x['role']}" for x in ls)
            + "\nTHEIR RECORD (what the town knows of them: their material starts here):\n"
            + "\n".join(f"  - {x['name']}: {_record_of(world, x['name'])}" for x in ls)
            + f"\n\nTHE HEADLINER'S GENDER: {'a woman' if g == 'f' else 'a man'}"
            + ("\n\nRECENT SETS (never these again):\n" + "\n".join(f"  - {p}" for p in recent) if recent else "")
            + creative.for_planner(world, SHOW))
    system = _SYSTEM.replace("{bits_min}", str(BITS[0])).replace("{bits_max}", str(BITS[1]))
    try:
        b = llm.complete_json(TASK, OpenMicBooking, system, user)
        if b.headliner.name.strip().lower() in {p.name.lower() for p in world.people}:
            raise llm.LLMError(f"the headliner {b.headliner.name!r} is someone in the town")
    except llm.LLMError as e:
        log.warning("openmic: no booking (%s); the stand-in's acts take tonight", e)
        b = None
    return _record(world, ls, g, b)


def _record(world: World, ls: list[dict], g: str, b: OpenMicBooking | None) -> dict:
    stand_in = b is None
    b = b or _stand_in(ls, g)
    acts = []
    for x, a in zip(ls, b.locals):                         # the locals as drawn, whatever names the reply gave
        acts.append({**x, "persona": a.persona, "bits": [bit.model_dump() for bit in a.bits], "closer": a.closer})
    h = b.headliner
    acts.append({"name": h.name.strip(), "role": f"comedian, from {h.home.strip()}", "local": False, "gender": g,
                 "voice": _voice(h.name.strip(), g), "home": h.home.strip(), "persona": h.persona,
                 "bits": [bit.model_dump() for bit in h.bits], "closer": h.closer})
    entry = {"date": world.last_date, "stand_in": stand_in, "acts": acts, "des": list(b.des)}
    with world.lock:
        world.openmics = [k for k in world.openmics if k.get("date") != world.last_date] + [entry]
        world.openmics = world.openmics[-30:]
    _pin(entry)
    log.info("openmic: tonight %s%s", "; ".join(f"{a['name']} ({a['role']})" for a in acts),
             " (stand-in)" if stand_in else "")
    return entry


def booked(world: World) -> dict:
    """Tonight's night; the first item to need it books it, if idle time hasn't."""
    k = tonight(world) or commission(world)
    _pin(k)                                                # a restart reads the booking back from the world
    return k


# ------------------------------------------------------------------ the briefs

def _act(k: dict, i: int) -> str:
    a = k["acts"][i]
    bits = "\n".join(f"  {n + 1}. {b['premise']} / {b['punch']} / then the tag: {b.get('tag', '')}"
                     for n, b in enumerate(a["bits"]))
    who = (f"a local having a go, {a['role']} in Port Wexley" if a["local"] else
           f"tonight's headliner, a visiting comic from {a['home']}")
    nxt = ("Des's own spot comes next" if i == LOCALS - 1 else "Des closes the night next" if not a["local"]
           else "the next act")
    return (f"ACT {i + 1}: {a['name']}, {who}. On stage: {a['persona']}.\nDes brings them on in a line or two, with "
            f"[applause]. Then THEIR SET, nearly all of the item, every line theirs (speaker \"guest\"; THE GUEST, "
            f"guest_name, is \"{a['name']}\"): each bit in order, in their own voice, a line or two of set-up and the punchline as "
            f"given (or sharper) and [laugh], then the tag as given, and [laugh] or [big laugh]; a small aside to the room "
            f"between bits; at least {SET_LINES} lines of theirs. Then the closer:\n{bits}\n"
            f"  The closer: {a['closer']}\nDes sees them off in one line, with [applause] ({nxt})")


def _open(k: dict) -> str:
    acts = "; ".join(f"{a['name']}" + (f" from {a['home']}" if not a["local"] else "") for a in k["acts"])
    return (f"Des opens the night in the back room of the Harbour Lights: a showman's good evening, the house rules "
            f"(be kind, it's some of them's first time), one or two of his own gags ({'; '.join(k['des'][:2])}), "
            f"tonight's acts in passing ({acts}, the headliner last), and he says the first act is coming up")


def _spot(k: dict) -> str:
    h = k["acts"][-1]
    return (f"Des's own spot between the acts, to the room: his gags ({'; '.join(k['des'][2:] or k['des'])}), a "
            f"word about the locals, and he builds up tonight's headliner, {h['name']} from {h['home']}, "
            "without bringing them on yet")


def _bar(k: dict) -> str:
    h = k["acts"][-1]
    return (f"A BACKUP, after the sets: Des and tonight's headliner, {h['name']} from {h['home']}, at the bar for a "
            "word: life on the road, the best and worst rooms they've played, what they made of tonight's. A chat, "
            "not a set: no jokes from their act again, and nobody from the town named")


def _close(k: dict) -> str:
    return ("Des closes the night: thanks to the four acts by name, a last gag, the Harbour Lights for having us, and "
            "goodnight: that's Channel 8 for tonight")


def brief_for(world: World, brief: str) -> str:
    k = booked(world)

    def part(m: re.Match) -> str:
        tok = m.group(1)
        if tok == "open":
            return _open(k)
        if tok.startswith("act"):
            return _act(k, int(tok[3]) - 1)
        if tok == "spot":
            return _spot(k)
        if tok == "bar":
            return _bar(k)
        return _close(k)
    return TOKEN.sub(part, brief or "")


def for_prompt(world: World) -> str:
    k = booked(world)
    with world.lock:
        aired = [e for e in world.archive if e["date"] == world.last_date and e.get("show") == SHOW
                 and e["type"] != T.ad_break.value]
    done = ("\nSO FAR TONIGHT (don't do these again):\n" + "\n".join(
        f"  - {e['type'].replace('_', ' ')}: {e['headline']}" for e in aired)) if aired else ""
    return ("TONIGHT'S ACTS: " + "; ".join(f"{a['name']}, {a['role']}" for a in k["acts"])
            + ". Each act's material is booked: keep to it." + done)


def caption(world: World, name: str) -> str | None:
    a = next((a for a in (tonight(world) or {}).get("acts", []) if a["name"] == name), None)
    if not a:
        return None
    return (f"Having a go: {a['role']}" if a["local"] else f"Headlining tonight, from {a['home']}")[:60]


# ------------------------------------------------------------------ the checks

def _act_in(brief: str) -> int | None:
    m = re.search(r"ACT ([1-4]): |\{act([1-4])\}", brief or "")       # expanded, or the raw token (the template's)
    return int(m.group(1) or m.group(2)) - 1 if m else None


def _names(world: World, k: dict) -> list[str]:
    """The town's people an act must not name: everyone known, bar tonight's acts and Des."""
    mine = {a["name"].lower() for a in k["acts"]} | {HOST_NAME.lower()}
    return [p.name for p in world.people if p.name.lower() not in mine and len(p.name.split()) >= 2]


def mend_speakers(lines) -> int:
    """Des brings an act on and sees them off and never speaks in the middle of the set: a line of his between the
    act's first and last is theirs (the rehearsal of 2026-12-14 gave him the headliner's joke about their mum).
    Returns how many were put right."""
    theirs = [i for i, l in enumerate(lines) if l.speaker == "guest"]
    if not theirs:
        return 0
    name = getattr(lines[theirs[0]], "guest_name", None)          # a script's lines have none; seg.lines do
    wrong = [l for l in lines[theirs[0]:theirs[-1]] if l.speaker != "guest"]
    for l in wrong:
        l.speaker = "guest"
        if hasattr(l, "guest_name"):
            l.guest_name = name
    return len(wrong)


def check(seg, script, world: World) -> None:
    """writers.CHECK_HOOKS: an act's item is that act's set (theirs the guest, most of the lines theirs), and no item
    names anyone from the town but tonight's acts: a set is fiction, and a named resident would be a fact about them.
    Asked once more; then the code's own item stands in."""
    k = booked(world)
    said = []
    i = _act_in(seg.brief or "")
    if seg.type is T.interview and i is not None:
        a = k["acts"][i]
        if (getattr(script, "guest_name", None) or "").strip().lower() != a["name"].lower():
            said.append(f"this item is {a['name']}'s set: they are THE GUEST, guest_name \"{a['name']}\"")
        mended = mend_speakers(script.lines)
        if mended:
            log.info("openmic slot %s: %d line(s) in %s's set were Des's; put right in code", seg.slot_id, mended,
                     a["name"])
        theirs = sum(1 for l in script.lines if l.speaker == "guest")
        if theirs < SET_LINES and not seg.work.get("set_asked"):
            seg.work["set_asked"] = True                   # once: a set asked twice would go to the shorter template
            said.append(f"the set is short ({theirs} lines of theirs): each bit in two to four lines, the set-up, "
                        f"the punchline, then the tag, at least {SET_LINES} lines of theirs")
        if theirs < 0.6 * len(script.lines):
            said.append(f"it is {a['name']}'s set: nearly every line is theirs, Des only brings them on and off")
    text = " ".join(l.text for l in script.lines).lower()
    named = [n for n in _names(world, k) if n.lower() in text]
    if named:
        said.append("nobody from the town is named in a comedy set; these were: " + ", ".join(named[:4])
                    + ". Say 'my neighbour', 'a bloke at work' instead")
    if said:
        raise llm.AskAgain(". ".join(said))


# ------------------------------------------------------------------ the laughs

def _reaction(text: str) -> tuple[str, str | None]:
    """A line's words with its marks off, and the strongest reaction it marked (or None)."""
    kinds = [KINDS[m.lower()] for m in MARK.findall(text)]
    clean = ANY_MARK.sub("", MARK.sub("", text)).strip()
    return clean, max(kinds, key=STRENGTH.index) if kinds else None


def _stronger(a: str | None, b: str) -> str:
    return b if a is None else max(a, b, key=STRENGTH.index)


_WORD = re.compile(r"[a-z0-9']+")
# Too common to tell one line from another: "I said yes. It said, 'Really?'" was heard in "My doctor said I should".
_COMMON = {"said", "says", "that", "this", "with", "have", "just", "what", "about", "there", "they", "then", "when",
           "your", "were", "been", "from", "into", "like", "said,", "will", "would", "could", "know", "it's", "i've",
           "i'm", "don't", "didn't", "even", "very", "only", "some", "more", "than", "them", "their", "here"}


def says(line: str, booked: str) -> bool:
    """Does a line say a booked punchline or tag, near enough? Most of its telling words (its longer, uncommon ones,
    if it has two; else all of them), whatever the writer did to the order or the small words."""
    have = set(_WORD.findall(line.lower()))
    want = set(_WORD.findall(MARK.sub("", booked).lower()))
    key = {x for x in want if len(x) > 3 and x not in _COMMON}
    key = key if len(key) >= 2 else want
    return bool(key) and sum(x in have for x in key) >= 0.6 * len(key)


def heard(lines, act: dict) -> list[tuple[int, str]]:
    """Where the room reacts, from the booking (the writer's marks aside: Haiku left them off two sets in three,
    asked or not, in the rehearsals of 2026-12-14): a laugh after the line that says a punchline, a bigger one after
    its tag, applause as Des brings the act on and after their closer."""
    theirs = [i for i, l in enumerate(lines) if l.speaker == "guest"]
    if not theirs:
        return []
    out = []
    for i in theirs:
        for b in act["bits"]:
            if says(lines[i].text, b["punch"]):
                out.append((i, "laugh"))
            if b.get("tag") and says(lines[i].text, b["tag"]):
                out.append((i, "big"))
    on = [i for i in range(theirs[0]) if lines[i].speaker != "guest"]
    if on:
        out.append((on[-1], "applause"))
    out.append((theirs[-1], "applause"))
    return out


def strip_marks(seg, world: World | None) -> None:
    """workers.PRE_VOICE_HOOKS: the marks off the script's lines, and where the room reacts noted as
    seg.work["laughs"] = [[i, kind], ...] by the line after which it does: the writer's marks, and on an act's set
    the booking's (`heard`), the stronger where both. A line that was only a mark goes, its reaction to the line
    before it. On an act's set, first, a line writers.wrong_mouths gave Des goes back to the act."""
    i = _act_in(seg.brief or "")
    if i is not None and (n := mend_speakers(seg.lines)):
        # writers.wrong_mouths gives a line naming the act to Des, after the check: a comic quoting someone
        # ("They said, Gwendolyn, it's beautiful") is still the comic (the rehearsal of 2026-12-14).
        log.info("openmic slot %s: %d line(s) in the set given back to the act", seg.slot_id, n)
    kept, laughs = [], {}
    for line in seg.lines:
        clean, kind = _reaction(line.text)
        if clean:
            line.text = clean
            kept.append(line)
        if kind and kept:
            laughs[len(kept) - 1] = _stronger(laughs.get(len(kept) - 1), kind)
    seg.lines = kept
    k = tonight(world) if world is not None and i is not None else None
    if k:
        for at, kind in heard(kept, k["acts"][i]):
            laughs[at] = _stronger(laughs.get(at), kind)
    seg.work["laughs"] = [[at, kind] for at, kind in sorted(laughs.items())]


def takes(kind: str) -> list[Path]:
    return sorted(LAUGHS_DIR.glob(f"{kind}_*.wav"))


_warned: set[str] = set()


def add_laughs(seg, world: World) -> None:
    """workers.VOICED_HOOKS: the room's reaction after each marked line, as a line of its own with the speaker's mouth
    shut. With no recording of a kind, none of that kind (logged once a run)."""
    import soundfile as sf

    for i, kind in sorted(seg.work.get("laughs") or [], reverse=True):
        got = takes(kind)
        if not got:
            if kind not in _warned:
                _warned.add(kind)
                log.warning("openmic: no %s recordings in %s; the show airs without them", kind, LAUGHS_DIR)
            continue
        path = got[zlib.crc32(f"{seg.content_hash}-{i}".encode()) % len(got)]
        info = sf.info(str(path))
        after = seg.lines[i]
        seg.lines.insert(i + 1, Line(speaker=after.speaker, guest_name=after.guest_name, text="", wav_path=path,
                                     duration_s=info.frames / info.samplerate, mouth_env=[]))


def make_laughs(url: str = "", takes_n: int = TAKES) -> list[Path]:
    """The room's reactions, made once with the Stable Audio 3 app in Pinokio (entertainment/sfx.py; GPU, and the
    user starts the app), each levelled to LAUGH_RMS. Existing takes are kept: delete one to make it again."""
    import numpy as np
    import soundfile as sf

    from . import sfx

    LAUGHS_DIR.mkdir(parents=True, exist_ok=True)
    made = []
    for kind, (seconds, rooms) in PROMPTS.items():
        for n, what in enumerate(rooms[:takes_n], start=1):
            out = LAUGHS_DIR / f"{kind}_{n}.wav"
            if out.exists():
                continue
            sfx.generate(url or sfx.URL, what, out, seconds=seconds, seed=100 * STRENGTH.index(kind) + n,
                         style=ROOM, negative=ROOM_NEGATIVE, longest=float(seconds))
            data, sr = sf.read(str(out), dtype="float32")
            rms = float(np.sqrt(np.mean(np.square(data)))) or 1.0
            sf.write(str(out), np.clip(data * (LAUGH_RMS / rms), -1.0, 1.0), sr, subtype="PCM_16")   # as the band's
            made.append(out)
            log.info("openmic: made %s", out.name)
    return made


# ------------------------------------------------------------------ the show

SHOW_DEF = Show(
    SHOW, "OPEN MIC", "OPEN MIC", (150, 60, 70),
    pattern=(
        T.bumper,
        I(T.links, "open", brief="{open}", target_s=75.0),
        I(T.interview, brief="{act1}", target_s=240.0),
        I(T.interview, brief="{act2}", target_s=240.0),
        T.ad_break,
        I(T.interview, brief="{act3}", target_s=240.0),
        I(T.links, brief="{spot}", target_s=100.0),
        T.ad_break,
        I(T.interview, brief="{act4}", target_s=330.0),          # the headliner
        # A backup past the order (the loop is never gone round, Show.trails): only with time to spare.
        I(T.interview, brief="{bar}", target_s=150.0),
    ),
    loop_from=9,
    whole_order=True,                   # every act airs: a set cut for time leaves a comic with no closer
    trails=True,                        # then the channel's trails for the minutes left, never a set again
    closing=(I(T.links, "close", brief="{close}", target_s=45.0),),
    target_s={T.bumper: 8.0, T.links: 75.0, T.interview: 240.0, T.ad_break: 120.0},
    cast=(HOST,), lead=HOST,
    cast_by_type={T.links: (HOST,), T.interview: (HOST, "guest")},
    station=f"{TITLE}, the stand-up night on Channel 8, Port Wexley's second channel, with Des Kneebone",
    tone="a comedy club after hours: warm, a bit nervous, laughs that land; Des a showman, kind to every act",
    light=True,
    repeats_overnight=False,
)

_RULES = """
This is part of OPEN MIC AT THE HARBOUR LIGHTS, a stand-up night in the back room of the Harbour Lights. Des Kneebone
("hw_host") comperes: sixties, thirty summers at the Saltby pier theatre, a bow tie, catchphrases ("Steady as she
goes"), terrible puns, kind to every act. The acts and their material are BOOKED: keep to them, sharpen them, never
swap in other jokes. A comedy set is a performance, not news: nobody from the town is named, thread_id is null.
THE ROOM: end a line that gets a laugh with [laugh], a big one with [big laugh], and a line that gets clapped (an
act coming on or going off) with [applause]. One mark at most, at the very end of the line; not every line (a set-up
gets none). Nothing else in square brackets, and no stage directions: only what is said.
"""

# writers._COMMON_RULES bars brackets for every writer; the rehearsal of 2026-12-14 marked no laugh at all under it.
_BRACKETS = "no stage directions, no brackets,"
# Reworded there, this replaces nothing and the marks are barred again: tests/test_openmic.py goes red, not the channel.
_OURS = _COMMON_RULES.replace(_BRACKETS, "no stage directions, no brackets except THE ROOM's marks below,")

SYSTEMS = {
    T.links: _OURS + _RULES + """
These are Des's words to the room and the camera ("hw_host" alone), as THIS ITEM and the PLACE IN THE SHOW say. Short
lines, one thing a line: at least six of them, never a speech in one.
headline = the point in under 12 words. lower_third = "Open Mic" plus a short tag.
""",
    T.interview: _OURS + _RULES + """
This is an act's turn at the mic, as THIS ITEM says: Des brings them on, their set, Des sees them off. Their lines
are speaker "guest", and guest_name is their exact name; short spoken lines, a joke told in two or three, never a
paragraph. Between 20 and 34 lines. headline = the act and their subject, under 12 words. lower_third = their name
and a short tag.
""",
}

PLACE = {
    (SHOW, T.links): {"open": f"PLACE IN THE SHOW: this OPENS {TITLE}: the first words of the programme.",
                      "close": f"PLACE IN THE SHOW: this CLOSES {TITLE}: the last words of the programme, and of "
                               "Channel 8's night.",
                      "": _MIDDLE.format(title=TITLE, extra="")},
    (SHOW, T.interview): {"": _MIDDLE.format(title=TITLE, extra="")},
}

IDENT = "It's Open Mic at the Harbour Lights, on Channel 8!"


# ------------------------------------------------------------------ the creative editor

def digest(world: World, day: str) -> str:
    k = next((x for x in world.openmics if x.get("date") == day), None)
    if not k or k.get("stand_in"):
        return ""
    return "\n".join(f"{a['name']} ({a['role']}): {a['persona']} Bits: "
                     + "; ".join(f"{b['premise']} / {b['punch']}" for b in a["bits"]) + f". Closer: {a['closer']}"
                     for a in k["acts"]) + f"\nDes's lines: {'; '.join(k['des'])}"


def enrol():
    """Enrol the show with the creative editor: notes after air, for the next booking. Returns an undo."""
    return creative.register(
        SHOW, TITLE, kind="light", airs_at=AIRS_AT,
        brief=("Half an hour of stand-up at 22:30 in the Harbour Lights' back room: Des Kneebone, an end-of-pier "
               "showman, comperes three locals having a go and a visiting headliner. The jokes must land and never be "
               "told twice; a set names nobody from the town."),
        decides=("each act's manner, bits and closer, the headliner's name and home town, and Des's one-liners. Not "
                 "who the locals are (drawn in code), nor how the half hour runs"),
        digest=digest, books=should_commission)


# ------------------------------------------------------------------ with no model

_STAND_IN_BITS = (
    ("I've been learning to relax.", "I'm up to level three. Level three is sitting down.", "Level four is a nap."),
    ("My doctor said I should get more exercise.", "So I've started taking the stairs. Down.",
     "Up, I take the lift. I'm not mad."),
    ("I bought one of those clever watches that tells you to stand up.",
     "It tells me every hour. I've started saying no to it.", "We're not speaking now."),
    ("I tried online dating.", "I got one message. It was the website asking if I was sure.",
     "I said yes. It said, 'Really?'"),
    ("I joined a gym in January.", "I've been twice. Once to join, once to ask where it was.",
     "They do a class for people like me. It's called leaving."),
    ("My mother still rings to ask if I've eaten.", "I'm fifty-one.", "I have. Twice. She checks."),
    ("I've started talking to my plants.", "They're doing much better than my friends.",
     "Mind you, the plants don't ask when I'm getting a proper job."),
)


def _stand_in(ls: list[dict], g: str) -> OpenMicBooking:
    bits = [{"premise": p, "punch": q, "tag": t} for p, q, t in _STAND_IN_BITS]
    act = {"persona": "nervous, holds the mic stand with both hands", "bits": bits,
           "closer": "Anyway, I'm off to do level four. Lying down. [applause]"}
    return OpenMicBooking.model_validate({
        "locals": [{"name": x["name"], **act} for x in ls],
        "headliner": {"name": "Morag Pennick" if g == "f" else "Gavin Treloar", "home": "Plymouth",
                      "persona": "seasoned, unhurried, leans on the mic stand", **{k: act[k] for k in ("bits", "closer")}},
        "des": ["I played the Saltby pier for thirty summers. The pier's still there. Just.",
                "My wife says I'm the funniest man she knows. She doesn't get out much.",
                "I told the barman I wanted something tall and cold. He sent his brother-in-law over."]})


def template(seg_type, world, rng: random.Random, part: str, work: dict, brief: str):
    """Open Mic with no model, or an item the writer wouldn't keep to: the booked material, as booked."""
    from newsroom.models import BulletinScript, GuestLine, InterviewScript, LiveLine

    k = booked(world)
    if seg_type is T.links:
        if part == "close":
            words = ["That's your lot, ladies and gentlemen. [laugh]",
                     f"Thank you to {', '.join(a['name'] for a in k['acts'])}! [applause]",
                     "From the Harbour Lights, goodnight!"]
        elif part == "open":
            words = ["Good evening, the Harbour Lights! [applause]", *k["des"][:2],
                     "Be kind tonight: for some of them, it's their first time. [laugh]", "Let's get started!"]
        else:
            words = [*(k["des"][2:] or k["des"]), f"And now, all the way from {k['acts'][-1]['home']}..."]
        return BulletinScript(lines=[LiveLine(speaker=HOST, text=w) for w in words],
                              headline=f"{SHORT} with Des Kneebone", lower_third=SHORT)
    if seg_type is not T.interview:
        return None
    i = _act_in(brief or "")
    if i is None:                                      # the word at the bar
        h = k["acts"][-1]
        said = [(HOST, f"{h['name']}, a drink on the house. How was the room tonight?"),
                ("guest", "Lovely. Small, but they listen. That's rarer than you'd think."),
                (HOST, "Thirty summers on the Saltby pier taught me that."),
                ("guest", "I'll be back. If you'll have me.")]
        return InterviewScript(lines=[GuestLine(speaker=w, text=t) for w, t in said], headline=f"A word with {h['name']}",
                               lower_third=SHORT, guest_name=h["name"], guest_role=h["role"], guest_gender=h.get("gender"))
    a = k["acts"][i]
    lines = [GuestLine(speaker=HOST, text=f"Please welcome {a['name']}! [applause]")]
    for b in a["bits"][:4]:                            # InterviewScript's 16 lines: four bits, tags and all
        lines.append(GuestLine(speaker="guest", text=b["premise"]))
        punch = b["punch"] if MARK.search(b["punch"]) else b["punch"] + " [laugh]"
        lines.append(GuestLine(speaker="guest", text=punch))
        if b.get("tag"):
            lines.append(GuestLine(speaker="guest", text=b["tag"] + " [laugh]"))
    closer = a["closer"] if MARK.search(a["closer"]) else a["closer"] + " [applause]"
    lines.append(GuestLine(speaker="guest", text=closer))
    lines.append(GuestLine(speaker=HOST, text=f"{a['name']}, everybody! [applause]"))
    return InterviewScript(lines=lines, headline=f"{a['name']} at the mic", lower_third=SHORT,
                           guest_name=a["name"], guest_role=a["role"], guest_gender=a.get("gender"))


# ------------------------------------------------------------------ on the channel

def register():
    """Open Mic's registrations on Channel 8 (entertainment.use()). Returns an undo."""
    from newsroom import assets, locations, player, scenes, workers, writers
    from newsroom import world as world_mod

    schedule.SHOWS[SHOW] = SHOW_DEF
    schedule.ROTATIONS[SHOW] = rotation
    assets.IDENTS[SHOW] = (assets.CONFIG.paths.assets / "bumper_openmic.wav", IDENT)
    assets.IDENT_MUSIC[SHOW] = "wits"                  # Channel 8's own ident music, until it has a tune (by ear)
    assets.IDENT_VOICES[SHOW] = CONFIG.tts.voices.get(HOST, "bm_kneebone")
    # Its own set, for this run only: in BY_ID and MARKS, never in locations.LOCATIONS.
    locations.BY_ID[SET] = locations.Location(SET, SET_NAME, SET_BLURB, "studio", *SET_COLOURS)
    locations.MARKS[SET] = dict(MARKS)
    scenes.SHOW_SETS[SHOW] = SET
    player.SEATS[SHOW] = 1                             # the act at the mic, Des beside
    job = (should_commission, commission)
    workers.IDLE_JOBS.append(job)
    workers.PRE_VOICE_HOOKS[SHOW] = strip_marks
    workers.VOICED_HOOKS[SHOW] = add_laughs
    writers.SHOW_SYSTEMS[SHOW] = SYSTEMS
    writers._PLACE.update(PLACE)
    writers.BRIEF_HOOKS[SHOW] = brief_for
    writers.PROMPT_HOOKS[SHOW] = for_prompt
    writers.CAPTION_HOOKS[SHOW] = caption
    writers.TEMPLATE_HOOKS[SHOW] = template
    writers.CHECK_HOOKS[SHOW] = check
    writers.LINE_CAPS[SHOW] = {T.links: 16, T.interview: 34}
    writers.BOOKED_SHOWS.add(SHOW)                     # its acts are booked: no loose ends
    writers.UNFILED_SHOWS.add(SHOW)                    # never news
    writers.FICTION_SHOWS.add(SHOW)                    # a set is a performance: nothing said reaches the town
    undo_enrol = enrol()

    def undo() -> None:
        undo_enrol()
        schedule.SHOWS.pop(SHOW, None)
        schedule.ROTATIONS.pop(SHOW, None)
        for reg in (assets.IDENTS, assets.IDENT_MUSIC, assets.IDENT_VOICES, scenes.SHOW_SETS, player.SEATS,
                    workers.PRE_VOICE_HOOKS, workers.VOICED_HOOKS, writers.SHOW_SYSTEMS, writers.BRIEF_HOOKS,
                    writers.PROMPT_HOOKS, writers.CAPTION_HOOKS, writers.TEMPLATE_HOOKS, writers.CHECK_HOOKS,
                    writers.LINE_CAPS):
            reg.pop(SHOW, None)
        for key in PLACE:
            writers._PLACE.pop(key, None)
        locations.BY_ID.pop(SET, None)
        locations.MARKS.pop(SET, None)
        if job in workers.IDLE_JOBS:
            workers.IDLE_JOBS.remove(job)
        for reg in (writers.BOOKED_SHOWS, writers.UNFILED_SHOWS, writers.FICTION_SHOWS):
            reg.discard(SHOW)
        for name in _pins:
            world_mod.PINNED_VOICES.pop(name, None)
        _pins.clear()
    return undo


def _cli(argv: list[str]) -> int:
    import argparse

    p = argparse.ArgumentParser(prog="python -m entertainment.openmic")
    sub = p.add_subparsers(dest="cmd", required=True)
    lp = sub.add_parser("laughs", help="make the room's reactions with Stable Audio 3 in Pinokio (GPU)")
    lp.add_argument("--url", default="")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO)
    made = make_laughs(a.url)
    print(f"{len(made)} made; {sum(len(takes(k)) for k in STRENGTH)} in {LAUGHS_DIR}")
    return 0


if __name__ == "__main__":
    import sys

    raise SystemExit(_cli(sys.argv[1:]))
