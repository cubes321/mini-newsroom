"""Persistent state of the fictional town: the story bible.

The world is the newsroom's memory and its cast list. Every LLM call is
stateless; continuity comes from the briefings built here:

- `summary_for_prompt()`: what a segment writer needs (capped, ~600 tokens).
- `summary_for_editor()`: the fuller view the editor and story desk use.

What lives here:
- Characters: the station's presenters (fixed voices).
- People: public figures seeded with the town (mayor, police, fire, MP,
  harbourmaster...) and residents promoted from special-report guests, each
  with a stable voice, speaking speed and look so they can come back.
- Threads: story lines with a phase, the beats aired so far, the people
  involved and a planned next development that follow-ups should deliver.
- Archive: every segment aired, for "as we reported" callbacks and, later,
  for documentary research over the town's own history.

Threads: the workers write the world and the player reads it every frame (and
writes it when a special airs), so every World method that reads or changes
shared state holds `World.lock`, an RLock, and `save()` holds it to take its
snapshot. Code outside this module that changes a Thread or Person it was
handed (the story desk) takes the lock itself. Model calls and TTS never run
under it, so the player waits milliseconds at most.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Collection, Sequence
import json
import logging
import random
import re
import sys
import functools
import threading
import time
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

from . import calendar, council, forecast, quay, schedule, sport, talk, townlock
from .config import CONFIG
from .llm import CACHE_BREAK

log = logging.getLogger(__name__)

MAX_THREADS_IN_PROMPT = 5
WAITING_IN_PROMPT = 6          # running stories in the pool the writers are shown, the soonest due first
MAX_HEADLINES_IN_PROMPT = 10
MAX_ARCHIVE = 1000
UNAIRED_KEEP_S = 3600.0         # a written segment not on air within the hour never will be (the buffer is ten minutes)
MAX_THREADS = 120               # closed, then faded, threads beyond this are dropped; open ones never are
THREAD_PEOPLE = 4               # a thread's people, as the desk lists them; appended to, t220 reached 22 (2026-10-31)
RECENT_ITEMS = 150              # today's last items that rested_line counts people and traits in: about two hours
OFTEN_TODAY = 6                 # of those, the items naming a resident before the writers are told to rest them
RESTED = 8                      # the most named at once
OFFICIAL_TODAY = 12             # a public figure is rested later: stories need them, but Ivy Marchetti, the
                                # Harbourmaster, was in 26 news items on 2026-11-22 and never rested
SAME_FIRST_NAME = 3             # different people today with one first name before it is rested
TOWN_FIRST_NAME = 40            # residents with one first name before nobody new is given it: on 2026-11-28 the town
                                # had 101 Ruths of 1,649 (the model's favourite), the next names about 35 each
TIC_TODAY = 3                   # times today a presenter's trait has been said aloud before it is rested
# A presenter's trait that the writers say aloud, as (how it is put to them, what finds it said in an item's text).
TICS = {"always slightly out of breath": ("out of breath", r"out of breath|breathless|puffed|run the length|"
                                                         r"ran all the way|catch(?:es|ing)? his breath")}
# not "been running": "Dolores Finch has been running this" (an appeal) in the replay of 2026-11-22
# A story that broke is kept on the board this long whatever the cap (writers.BREAKING_LEAD_S).
_BREAKING_KEEP_S = 2 * 3600
STALE_WARNING_S = 6 * 3600     # the desk is told a thread is going quiet this long before it fades
LOOKING_BACK = {"documentary", "special"}   # pieces about a story that don't move it on (World._story_piece)
# The specials and documentaries the editors are told of, by day, not the last ten: at five or six a night the last
# ten were two days, and on 2026-11-25 four subjects came round again, each made three or four days before and just
# out of view (the lifeboat fund for the third time in six days).
SPECIALS_SHOWN_DAYS = 14
SPECIALS_REST_DAYS = 7          # a story with a special or documentary this recently is given no other (special, documentary)
SPECIALS_KEPT_DAYS = 60
HISTORY_DOCS = 5                # the documentaries the desk and editors are shown in full,
HISTORY_PER_DOC = 4             # with this many background facts each;
HISTORY_FACTS = 6               # the writers, this many of the newest background facts
GUEST_MEMORIES = 4              # what a guest said on air, the last few appearances
QUOTE_CHARS = 130               # a line kept in their own words (quotable): Who Said That? reads it after its question
QUOTE_WORDS = (6, 28)
_NOT_QUOTES = ("thanks", "thank you", "cheers", "yes", "no", "oh", "well", "right", "hello", "morning",
               "good morning", "good afternoon", "good evening", "evening", "afternoon", "hi")
RETURN_RIPE_S = 12 * 3600       # a loose end waits this long (air time) before the guest is offered back
RETURN_EXPIRE_S = 7 * 86400     # and is forgotten after this

# "faded" is the code's, not the desk's: a thread that stopped moving on air (fade_threads).
PHASES = ("emerging", "developing", "peak", "resolving", "closed", "faded")
# A new story's headline joins an open or faded thread whose title shares this many words, and
# this share of the shorter title's words, beyond the common ones. Tried on the 160 threads of
# 2026-10-27: 38 joined, near enough all the same story (twelve threads were the fire engine).
SAME_STORY_WORDS = 3
SAME_STORY_SHARE = 0.6
RESTING_COPY_WORDS, RESTING_COPY_TITLE, RESTING_COPY_SHARE = 3, 2, 0.6     # World.resting_copy
SAME_STORY_SHARE_FADED = 0.75   # fire, station, engine of four came back; boat, crew, wait of five didn't
_STORY_STOP = frozenset("""a an the and or but of to in on at by for with from as is are was were be been it its his
her their this that these those after before over under up down out into off again still now new old more than
about says say said gets get got make makes made back takes take set sets keeps keep could would will may might
tonight today tomorrow morning evening night week weekend first last one two second here there what who
port wexley town harbour harbor local""".split())

# Voices for residents who are not seeded officials; chosen by name so a
# guest sounds the same if they come back. Officials have explicit voices.
# bf_isabella is the continuity announcer's alone, af_jessica Fran's, am_santa Hugh's, af_bella Poppy's. af_sarah,
# am_echo and af_river were Tamsin's, Howard's and Meg's until they got DramaBox voices (2026-11-01) and are Kokoro
# stand-ins for them now. Gully's "bm_fable@puppet" is Fable raised a third (tts.py), so Fable stays here.
# Since 2026-11-01 every one is a DramaBox clip (assets/voices, voices.toml gives its gender and age); the second
# half of each list has no Kokoro original.
GUEST_VOICES_F = ["af_nicole", "bf_emma", "af_kore", "af_aoede", "af_nova", "af_sky", "af_alloy",
                  "bf_wenna", "bf_tamara", "bf_jenifer", "bf_elowen", "bf_morwen"]
GUEST_VOICES_M = ["am_puck", "bm_daniel", "am_fenrir", "bm_lewis", "bm_fable", "am_adam",
                  "bm_jowan", "bm_kit", "bm_hedley", "bm_ross", "bm_jory", "bm_bernard"]
GUEST_VOICES = GUEST_VOICES_F + GUEST_VOICES_M
OLD_VOICES_M: list[str] = []    # extra voices for old men only (am_santa was one, until Hugh took it)
# Visitors from away (accent "american"): Kokoro's American voices that no presenter has, as reference clips
# Pocket clones (assets/voices/<key>.a.wav, chosen by ear 2026-11-07). Until then the 121 in town spoke a local's
# key with no American clip, so Kokoro voiced them, and none sounded like a visitor.
VISITOR_VOICES_F = ["af_us_nicole", "af_us_kore", "af_us_aoede", "af_us_nova", "af_us_sky", "af_us_alloy",
                    "af_us_river", "af_us_sarah"]
VISITOR_VOICES_M = ["am_us_puck", "am_us_echo", "am_us_fenrir", "am_us_adam"]
VISITOR_VOICES = VISITOR_VOICES_F + VISITOR_VOICES_M
GUEST_CAST = "2026-11-01"       # the town's guests spread over the voices by gender, age and name (_recast_guests)
# A name pinned to a voice from outside (entertainment/): a soap character speaks with their actor's voice, never one
# hashed from the name: name -> (voice, speed, Kokoro's pronunciation). Checked before anyone in the town, so a
# resident who happens to share a surname can't take the line.
PINNED_VOICES: dict[str, tuple[str, float, str]] = {}


def _pinned(name: str | None) -> tuple[str, float, str] | None:
    return PINNED_VOICES.get((name or "").strip()) if PINNED_VOICES else None
# A guest's speaking speed: the old a little slower, the young a little quicker.
SPEEDS = {"young": [1.0, 1.04, 1.08], "middle": [0.95, 0.98, 1.0, 1.03], "old": [0.88, 0.92, 0.95],
          "": [0.92, 0.97, 1.0, 1.04, 1.08]}
# Two clips are teenagers' (voices.toml age "teen"): only a guest whose role says so gets one. Cast as just
# "young", a market stall repairer and the woman who runs a stitch club spoke as a sixteen-year-old (2026-11-03).
TEEN_ROLE = re.compile(r"\b(pupil|teen\w*|school ?(girl|boy|kid)s?|sixth[- ]?form\w*)\b", re.I)


def is_teen(role: str | None) -> bool:
    return bool(TEEN_ROLE.search(role or ""))


@dataclass
class Character:
    id: str
    name: str
    role: str
    voice: str
    traits: list[str]
    speed: float = 1.0              # speaking speed: Hugh, in his sixties, takes his time
    lang: str = ""                  # Kokoro's pronunciation: "b" British; "" the station's own


@dataclass
class Person:
    """Someone who can be quoted or interviewed. kind: official | worthy | resident."""
    id: str
    name: str
    role: str
    kind: str
    voice: str
    speed: float = 1.0
    traits: list[str] = field(default_factory=list)
    notes: str = ""                 # current stance / what they are known for
    first_seen: str = ""
    appearances: int = 0
    age: str = ""                   # young | middle | old, from the script that booked them (their look)
    accent: str = ""                # british | american: british may voice them with British pronunciation
    # What they said on air, the last few ({date, show, said}), and anything left to ask them next
    # time ({ts, date, show, ask}, broadcast clock): a chat show may book them back for it.
    memories: list[dict] = field(default_factory=list)
    loose_ends: list[dict] = field(default_factory=list)


@dataclass
class Thread:
    id: str
    title: str
    status: str
    opened: str          # ISO date
    updated: str         # ISO date
    mentions: int = 0
    phase: str = "emerging"
    next_development: str = ""      # what should happen next (the story desk plans this)
    people: list[str] = field(default_factory=list)      # person ids
    beats: list[dict] = field(default_factory=list)      # {date, day, headline, status}
    breaking: str = ""              # ISO date it broke as breaking news (the light shows lead with it)
    breaking_ts: float = 0.0        # when it broke, on the broadcast clock (bulletins lead with it for a while)
    planned_ts: float = 0.0         # when the story desk last planned it (it plans a batch per call)
    planned_seen: str = ""          # what the desk had in front of it then (desk.seen): planned again when that changes
    next_mentions: int = -1         # how often it had been covered when the desk last wrote its NEXT (desk._held)
    moved_ts: float = 0.0           # when it last moved on air, on the broadcast clock (it fades when quiet)
    faded_ts: float = 0.0           # when it faded, on the broadcast clock
    merged_into: str = ""           # closed as a duplicate: a follow-up of it goes to this thread
    waits_until: str = ""           # ISO date: in the running-stories pool until its NEXT is due (pool_threads)
    closes_on: str = ""             # ISO date: closed with its ending still to come, held till then (desk._held)
    covered_ts: float = 0.0         # when a piece on it was last written, on the broadcast clock (desk._held)


def quotable(words: Sequence[str], name: str, about: str = "") -> str | None:
    """One sentence a guest said on air, as they said it, for Who Said That? (entertainment/quiz.py): whole, of
    QUOTE_WORDS words and at most QUOTE_CHARS, not a greeting or a question, and never naming them. The one
    nearest what the writer noted of the visit (`about`), then the longest. None if no sentence will do: the
    quiz used the writer's note itself until 2026-12-05, and the creative editor heard summaries read out as
    sayings ("Shows both the harbour log ... on the title card")."""
    own = {w.lower() for w in re.findall(r"[A-Za-z]+", name) if len(w) > 2}
    topic = {w for w in re.findall(r"[a-z']{4,}", about.lower())}
    best, key = None, None
    for text in words:
        # "Mrs. Pell" and "3.5" aren't sentence ends: held as a middle dot while the sentences are cut
        text = re.sub(r"\b(Mr|Mrs|Ms|Dr|St)\.", "\\1\u00b7", (text or "").replace("\n", " "))
        text = re.sub(r"(\d)\.(\d)", "\\1\u00b7\\2", text)
        for s in re.findall(r"[^.!?]+[.!?]+", text):
            s = s.strip().replace("\u00b7", ".")
            ws = re.findall(r"[A-Za-z0-9']+", s)
            low = s.lower()
            if (not QUOTE_WORDS[0] <= len(ws) <= QUOTE_WORDS[1] or len(s) > QUOTE_CHARS or s.endswith("?")
                    or any(low == o or low.startswith((o + " ", o + ",", o + ".", o + "!")) for o in _NOT_QUOTES)
                    or own & {w.lower() for w in re.findall(r"[A-Za-z]+", s)}):     # "Tessa's" names Tessa
                continue
            k = (len(topic & {w.lower() for w in ws}), len(ws))
            if key is None or k > key:
                best, key = s, k
    return best


def named_in(people, text: str) -> list[str]:
    """The ids of the people a script names in full. Until 2026-11-29 a first name and a surname anywhere in it
    would do, and 181 of the 11-28 replay's 402 names were no one's: "Maud Carrick" in a script that said "Ruth"
    was Ruth Carrick too, so the day counted nine Ruths for four (first_names_today), and the wrong people joined
    the stories' threads."""
    return [p.id for p in people if p.name and p.name in text
            and re.search(rf"(?<!\w){re.escape(p.name)}(?!\w)", text)]


def _locked(method):
    """Run a World method under the world's lock (an RLock: methods call each other)."""
    @functools.wraps(method)
    def run(self, *a, **k):
        with self.lock:
            return method(self, *a, **k)
    return run


@dataclass
class World:
    town: str
    region: str
    population: int
    founded: int
    characters: list[Character]
    threads: list[Thread] = field(default_factory=list)
    headlines: list[str] = field(default_factory=list)
    last_weather: dict = field(default_factory=dict)
    forecasts: dict = field(default_factory=dict)     # ISO date: {low, high, sky}, made by forecast.day
    broadcast_day: int = 1
    last_date: str = field(default_factory=lambda: date.today().isoformat())
    landmarks: list[str] = field(default_factory=list)
    specials: list[dict] = field(default_factory=list)     # {title, thread_id, date}
    last_special_ts: float = 0.0
    last_editor_check_ts: float = 0.0
    people: list[Person] = field(default_factory=list)
    archive: list[dict] = field(default_factory=list)      # {date, day, type, headline, thread_id, people, text}
    last_story_plan_ts: float = 0.0
    desk_breaking: list[str] = field(default_factory=list)   # dates the story desk broke a story itself
    # What the story desk did each round ({at, planned, new, merges, note}, the last dozen), for the
    # senior editor, whose latest memo the desk then reads (senior.py).
    desk_notes: list[dict] = field(default_factory=list)
    senior_memo: str = ""
    senior_memo_at: str = ""                 # broadcast date and clock it was written
    last_senior_ts: float = 0.0
    # How far the town had got when the senior editor last left a memo ({date, pieces}): it reviews again only
    # once the town has moved on from there (senior.moved), not every two hours through a night of repeats.
    senior_seen: dict = field(default_factory=dict)
    story_pieces: int = 0                    # news pieces that have gone out on the town's stories, ever (_story_piece)
    seeded: list[str] = field(default_factory=list)   # the date of each story the desk or senior editor seeded
    inquiries: list[dict] = field(default_factory=list)   # The Inquiry's subjects: {date, thread_id, title, angle, questions, guest}
    panels: list[dict] = field(default_factory=list)      # The Panel's lineups: {date, questions, panellists}
    rundowns: list[dict] = field(default_factory=list)    # planned running orders (rundown.py): {date, show, title, theme, slots}
    chambers: list[dict] = field(default_factory=list)    # The Chamber's agendas: {date, motions (votes, result, applied)}
    promises: list[dict] = field(default_factory=list)    # what full council voted would happen (promises.py): {id, made, thread_id, text, due, state}
    quizzes: list[dict] = field(default_factory=list)     # Wexley Wits (entertainment/quiz.py): {date, teams, rounds, scores}
    kettles: list[dict] = field(default_factory=list)     # The Kettle's On (entertainment/kettle.py): {date, dish, sofa, expert, ...}
    slipways: list[dict] = field(default_factory=list)    # The Slipway (entertainment/slipway.py): {date, feature, howto, pupil, ...}
    highwaters: list[dict] = field(default_factory=list)  # High Water (entertainment/highwater_show.py): {date, climbers, game, prizes, ...}
    openmics: list[dict] = field(default_factory=list)    # Open Mic (entertainment/openmic.py): {date, acts, des, ...}
    # Channel 8's dramas (entertainment/soap.py), by series id: {arc, episodes}. Fiction: no reader of the town's
    # news looks here; talk.py takes a cliffhanger from an episode once it has aired.
    soaps: dict[str, dict] = field(default_factory=dict)
    # Channel 8's wildlife series (entertainment/wildlife.py): {episodes: [{date, sight, count, aired, ...}]}. Canon:
    # an episode's sight and count are stamped aired as the item that gives them goes out (player.AIRED_HOOKS).
    wildlife: dict = field(default_factory=dict)
    # Channel 8's travelogue (entertainment/travelogue.py): {series: [{host, made, title, why, legs}], legs: [{date,
    # made, n, aired}]}. Canon: the residents met remember it.
    travelogue: dict = field(default_factory=dict)
    bank_aired: dict[str, list[str]] = field(default_factory=dict)   # content bank item -> the days it aired (bank.py)
    # Channel 8's creative editor (entertainment/creative.py): {notes, ledger, log, vets, tried}. Its own business:
    # no reader of the town's news looks here (a drama's ledger is fiction).
    creative: dict = field(default_factory=dict)
    # The editors' daily meetings (meeting.py), the last fortnight: {date, at, turns, minutes, done, ...}. The desk
    # and Channel 8's planners read the standing minutes' actions.
    meetings: list[dict] = field(default_factory=list)
    guest_cast: str = ""                                  # GUEST_CAST once the town's guests were spread by it
    phone_ins: list[dict] = field(default_factory=list)   # Have Your Say's bookings: {date, thread_id, question, guest, ...}
    reviews: list[dict] = field(default_factory=list)     # Out and About's verdicts: {date, place, kind, where, stars, verdict, owner}
    # The nightly documentary: what each one established (its research timeline and sections), so the
    # canon it invents outlives the 400 characters the archive keeps; and the day markers.
    documentaries: list[dict] = field(default_factory=list)
    # The town's lore as it grows (lore.py): {year, fact, added, source}; the approved seed is newsroom/lore.toml.
    lore: list[dict] = field(default_factory=list)
    lore_grown: str = ""                     # the day lore.grow last read a week of the annals
    last_documentary_date: str = ""          # the broadcast day one was last commissioned
    last_documentary_aired: str = ""         # the day one last aired
    last_documentary_hash: str = ""          # the last one to air (its cache key), for the overnight repeat,
    last_documentary_aired_ts: float = 0.0   # when it aired (broadcast clock),
    last_documentary_repeated: str = ""      # and the last one repeated
    guest_returns: dict[str, str] = field(default_factory=dict)   # show id -> the day a guest last came back to it
    # The business directory's records (directory.py), by lower-case name: the businesses the advert writer invented,
    # and for every business what its adverts established (a landlord, a tagline), their last lines, when last tried.
    directory: dict[str, dict] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.lock = threading.RLock()        # not a field: asdict() and the JSON leave it out

    # ------------------------------------------------------------ prompt views

    def _people_lines(self, kinds: tuple[str, ...], limit: int) -> str:
        # The councillors have their own line (_council_line), so they don't push the figures off this one.
        seats = {name for name, *_ in council.COUNCILLORS}
        rows = [p for p in self.people if p.kind in kinds and p.name not in seats]
        rows.sort(key=lambda p: (-p.appearances, p.name))
        # The most seen make the list, in a fixed order: re-sorting by appearances after every segment
        # would change the cached head of the briefing (see llm.CACHE_BREAK).
        rows = sorted(rows[:limit], key=lambda p: p.name)
        return "\n".join(f"  - {p.name}, {p.role}" + (f"; {p.notes}" if p.notes else "") for p in rows) or "  (none yet)"

    @staticmethod
    def _council_line() -> str:
        """The town council in a fixed line, for the cached head of the briefings."""
        return (f"Town council: {council.CHAIR} (the mayor) chairs; the councillors are "
                + "; ".join(f"{name} ({role.removeprefix('Councillor, ')})" for name, role, *_ in council.COUNCILLORS)
                + ".\n")

    def _council_calendar(self, sitting: bool = False) -> str:
        """Council's calendar line (council.calendar_line): from eight on a council night the meeting is over
        and its votes are given, for everyone but The Chamber itself (`sitting`)."""
        meeting = next((c for c in reversed(self.chambers) if c.get("date") == self.last_date), None)
        return council.calendar_line(date.fromisoformat(self.last_date), None if sitting else schedule.now(), meeting)

    def _history(self, *, full: bool) -> str:
        """What the documentaries established, so later pieces keep to it: the invented background
        especially (the town's founding in 1871), which nothing else on record holds. In full for
        the desk and the editors: each recent documentary's standfirst and its background. In brief
        for the writers: the newest few background facts. Empty before the first documentary.
        It changes once a day, so it sits in the cached head of the briefing."""
        docs = self.documentaries[-HISTORY_DOCS:]
        if not docs:
            return ""
        if full:
            rows = []
            for d in docs:
                rows.append(f"  - {d['date']}: {d['title']}: {d.get('standfirst', '')}")
                rows += [f"      established: {e.get('date', '')}: {e['event'][:160]}"
                         for e in d.get("timeline", []) if not e.get("on_record")][:HISTORY_PER_DOC]
            return ("Documentaries made (their history is canon: plan nothing that contradicts it):\n"
                    + "\n".join(rows) + "\n")
        # Each fact once: three documentaries gave the founding, and the briefing listed "1871: Background: Port
        # Wexley is founded..." three times (2026-11-22), with "the cannery" in one and "the old cannery" in two.
        # A fact is known by its date and its first six words; the label the model put in front goes.
        facts, seen = [], set()
        for d in reversed(docs):
            for e in d.get("timeline", []):
                if e.get("on_record") or not _before(e.get("date", ""), d["date"]):
                    continue
                event = re.sub(r"^(?:background|context|history)\s*:\s*", "", e["event"], flags=re.I)
                key = (e.get("date", ""), " ".join(re.findall(r"[a-z']+", event.lower())[:6]))
                if key not in seen:
                    seen.add(key)
                    facts.append(f"  - {e.get('date', '')}: {event[:140]}")
        facts = facts[:HISTORY_FACTS]
        return ("Town history our documentaries have told (keep to it; never contradict it):\n"
                + "\n".join(facts) + "\n") if facts else ""

    def _thread_line(self, t: Thread, *, full: bool = False) -> str:
        last = t.beats[-1] if t.beats else None
        last_s = f"; last covered {last['date']}: {last['headline']}" if last else ""
        people = ", ".join(self.person(pid).name for pid in t.people if self.person(pid)) or "nobody named yet"
        # The desk and the editors plan the NEXT, so they see it bare; the writers see whether it is due yet.
        nxt = (f"; NEXT: {t.next_development}" if t.next_development else "") if full else said_next(t)
        # A title that names the planned step ("Year 9 Chess Club Sets Up Boards in the Academy Hall at Lunch", due
        # Friday): the replay of 2026-11-23 had the boards "already set up" on Sunday from it.
        if not full and tells_next_as_done(t.title, t):
            nxt += "; its title names that planned step, which has NOT happened yet"
        extra =f" (opened {t.opened}, covered {t.mentions}x)" if full else f" (opened {t.opened})"
        if full and self.waiting(t):
            nxt += (f"; WAITING in the running-stories pool until {said_date(t.waits_until)}, "
                    "off the bulletins till then; it keeps its history (not stalled: don't close it for being quiet)")
        elif full and t.moved_ts and t.phase != "faded":
            left = fade_after_s(t) - (schedule.now() - t.moved_ts)
            if left < STALE_WARNING_S:
                nxt += f"; GOING QUIET: fades off the air in about {max(1, round(left / 3600))}h unless it moves"
        return f"  - [{t.id}] {t.title} — {t.phase}{extra}{last_s}; people: {people}{nxt}"

    def _waiting_line(self) -> str:
        """The pool, for the writers: so a waiting story isn't reported early, nor reborn as a new one."""
        rows = [f"  - [{t.id}] {t.title}: next on {said_date(t.waits_until)}"
                for t in self.waiting_threads()[:WAITING_IN_PROMPT]]
        return ("Running stories waiting for their day (do NOT report them as news before it; a passing mention "
                "is fine, and a follow-up keeps its id):\n" + "\n".join(rows) + "\n") if rows else ""

    @_locked
    def summary_for_prompt(self, cast: tuple[str, ...] | None = None, auction: bool = True,
                           sitting: bool = False, booked: frozenset[str] | None = frozenset(),
                           at: float | None = None) -> str:
        """The town briefing. `cast` limits the presenters to one show's (see schedule.py); `auction`
        False leaves the quay's latest auction out (the news, once it has reported it: writers.py);
        `sitting` is The Chamber's own items, for which tonight's meeting is never over. `booked`: the people
        this item has booked, never told to rest (rested_line); None leaves that line out."""
        chars = "\n".join(
            f"  - {c.id}: {c.name}, {c.role}; {', '.join(c.traits)}"
            for c in self.characters if cast is None or c.id in cast
        )
        threads = "\n".join(self._thread_line(t) for t in self.briefing_threads(auction)) or "  (none yet)"
        heads = "\n".join(f"  - {h}" for h in self.headlines[-MAX_HEADLINES_IN_PROMPT:]) or "  (none yet)"
        return (
            f"Town: {self.town}, {self.region}. Population about {self.population:,}. "
            f"Founded {self.founded}. Landmarks: {', '.join(self.landmarks)}.\n"
            f"TODAY IS {self.last_date} ({datetime.fromisoformat(self.last_date):%A}), broadcast day {self.broadcast_day}. "
            f"Use these dates; do not invent how much time has passed.\n"
            f"Presenters (the ONLY allowed speaker ids in live segments):\n{chars}\n"
            f"Public figures who may be quoted or interviewed (by name, in the text):\n"
            f"{self._people_lines(('official', 'worthy'), 10)}\n{self._council_line()}"
            f"{self._history(full=False)}"
            # The sport, the auction and the council's calendar change once a day at most (a result, the
            # hammer, a meeting), so they sit in the cached head with the town. Until 2026-11-09 they came
            # after the break: some 350 tokens at full price on every call (the 11-07 night: 44% of the
            # live writers' input read from the cache, 52% paid in full).
            # As it is when the piece airs, like the weather below: written at ten to five for five past, the news
            # had the Tides "still playing" ten minutes after their final whistle (2026-11-28).
            f"Sport: {sport.briefing(datetime.fromtimestamp(at or schedule.now()))}\n"
            + (f"{QUAY_LABEL}{q}\n" if auction and (q := quay.summary(datetime.fromtimestamp(schedule.now())))
               else "") +
            f"{self._council_calendar(sitting)}\n{CACHE_BREAK}"
            f"Residents we have met before:\n{self._people_lines(('resident',), 6)}\n"
            f"{self.rested_line(booked) if booked is not None else ''}"
            # As it is when the piece airs (`at`): a writer works ten minutes ahead, and Gordon's figures are the airing's.
            f"Weather (the station's forecast; give no other temperatures): {forecast.brief(self, at)}\n"
            f"{talk.line(self, date.fromisoformat(self.last_date))}"
            f"Open story threads (follow up by id; a follow-up delivers the NEXT development once it is due, or a "
            f"step towards it; a NEXT marked NOT YET has not happened and is never reported as done):\n{threads}\n"
            f"{self._waiting_line()}"
            f"Recent headlines (do NOT repeat these):\n{heads}"
        )

    @_locked
    def rested_names(self, booked: frozenset[str] = frozenset()) -> list[tuple[Person, int]]:
        """The people on a lot today, the most named first, with their items: residents and worthies from
        OFTEN_TODAY items, public figures from OFFICIAL_TODAY. Not whoever this item has booked (`booked`)."""
        today = [e for e in self.archive if e.get("date") == self.last_date and not e.get("fiction")]
        recent = today[-RECENT_ITEMS:]                 # the last couple of hours: the morning's don't rest anyone
        counts: dict[str, int] = {}
        for e in recent:
            for pid in set(e.get("people") or []):
                counts[pid] = counts.get(pid, 0) + 1
        # Not "except a story's people": naming someone in a filed item puts them on its thread (record_aired), so
        # Dolores Finch, the most named of all, would be let off. An item about them may still have them.
        # Nor whoever this item has booked: The Panel names its three panellists every round, and by the third its
        # prompt would have rested the people it requires to speak.
        spare = {n.lower() for n in booked if n}
        bar = {"resident": OFTEN_TODAY, "worthy": OFTEN_TODAY, "official": OFFICIAL_TODAY}
        return sorted(((p, n) for pid, n in counts.items()
                       if (p := self.person(pid)) and p.kind in bar and n >= bar[p.kind]
                       and p.name.lower() not in spare), key=lambda x: -x[1])[:RESTED]

    @_locked
    def first_names_today(self) -> dict[str, set[str]]:
        """Each first name worn on air today, with the people (full names) who wore it."""
        firsts: dict[str, set] = {}
        for pid in {pid for e in self.archive if e.get("date") == self.last_date and not e.get("fiction")
                    for pid in e.get("people") or []}:
            if (p := self.person(pid)) and p.name:
                firsts.setdefault(p.name.split()[0], set()).add(p.name)
        return firsts

    def first_names_worn(self) -> dict[str, int]:
        """Each first name worn today by SAME_FIRST_NAME or more different people, with how many."""
        return {f: len(s) for f, s in sorted(self.first_names_today().items()) if len(s) >= SAME_FIRST_NAME}

    @_locked
    def first_names_overused(self) -> dict[str, int]:
        """Each first name TOWN_FIRST_NAME or more residents have, with how many: nobody new is given it."""
        counts = Counter(p.name.split()[0] for p in self.people if p.name and p.name.split())
        return {f: n for f, n in sorted(counts.items()) if n >= TOWN_FIRST_NAME}

    def rested_line(self, booked: frozenset[str] = frozenset()) -> str:
        """Who and what has been on a lot today, for the writers to rest: on the 2026-11-21 night Dolores Finch was
        in about 28 of the evening news's items and Marjorie Pell in 18 scripts on four shows, seven Coastwide
        guests were called Ruth, and Miles was "out of breath" 22 times (his trait in the briefing, said aloud). The
        briefing's residents are the most seen, so the same few were offered all night; this comes after the cache
        break, as it changes with every item. Public figures are rested later (`rested_names`): stories need them."""
        today = [e for e in self.archive if e.get("date") == self.last_date and not e.get("fiction")]
        recent = today[-RECENT_ITEMS:]
        seen = self.rested_names(booked)
        names = sorted(self.first_names_worn().items())
        tics = [(c.name.split()[0], what, n) for c in self.characters for trait in c.traits
                if (pat := TICS.get(trait)) and (what := pat[0])
                and (n := sum(1 for e in recent if re.search(pat[1], e.get("text") or "", re.I))) >= TIC_TODAY]
        out = []
        if seen:
            out.append("ON A LOT LATELY (give someone else a turn: none of these unless the item is about them): "
                       + ", ".join(f"{p.name} ({n} items)" for p, n in seen))
        # Not just anyone new: on 2026-11-28 five of the afternoon's seven Ruths were residents the town knew,
        # booked again by name, and the line let them through.
        if names:
            out.append("FIRST NAMES ALREADY WORN BY SEVERAL PEOPLE TODAY (nobody else with one of these today, new or "
                       "a resident, unless this item has booked them): " + ", ".join(f"{f} ({n})" for f, n in names))
        # No count and no "half the town": the model said it aloud ("There are a hundred and one Ruths in this
        # town", "Ruth has 101 relatives") and named passers-by Ruth for the joke. On 40 replayed prompts that drew a
        # Ruth, this wording gave 6 scripts with one against 26 as logged, and 10 with no line at all (2026-12-04).
        if common := self.first_names_overused():
            out.append(f"NEW PEOPLE'S FIRST NAMES: anyone new is never called {', '.join(common)}.")
        if tics:
            out.append("SAID ENOUGH TODAY (leave it out of this item): "
                       + "; ".join(f"{who} {what} ({n} times)" for who, what, n in tics))
        return "".join(f"{line}\n" for line in out)

    @_locked
    def briefing_threads(self, auction: bool = True) -> list[Thread]:
        """The open threads the writers' briefing lists. Threads updated the same day tie on the
        date; the one followed up least often today goes first, so each follow-up moves a story
        down a place instead of keeping it on top. `auction` False leaves out a thread made of the
        auction itself: on 2026-11-05 the desk opened t431 "Eleven boats out and steady prices at the
        quay", and with the quay figures gone from its briefing the news led on that instead."""
        board = [t for t in self.board_threads() if auction or not quay.about_the_auction(t.title)]
        live = sorted(board, reverse=True,
                      key=lambda t: (t.updated, -sum(b.get("date") == self.last_date for b in t.beats)))
        return live[:MAX_THREADS_IN_PROMPT]

    def _pool_lines(self, full: Collection[str]) -> str:
        """The pool for the back office: one short line a day, each story with its id, title and coverage, and in
        full only the ids in `full` (those within the desk's reach this round). Until 2026-11-26 every waiting
        story was told in full: the pool filled from 12 to 48 after the memos could move stories into it
        (2026-11-15), and the desk's briefing came to 39,000 characters of threads, 29,000 of them plans it could
        not touch till their day. The deep-dive shows build their own rows from `open_threads`, in full."""
        waiting = self.waiting_threads()
        if not waiting:
            return ""
        days: dict[str, list[str]] = {}
        for t in waiting:
            if t.id not in full:
                days.setdefault(t.waits_until, []).append(f"[{t.id}] {t.title} ({t.mentions}x)")
        rows = [f"  {said_date(d)}: " + "; ".join(ts) for d, ts in days.items()]
        rows += [self._thread_line(t, full=True) for t in waiting if t.id in full]
        return (f"Waiting in the running-stories pool ({len(waiting)}; off the bulletins until their day, which is set; "
                "each keeps its history, is not stalled and comes back in full on its day):\n"
                + "\n".join(rows) + "\n")

    @_locked
    def summary_for_editor(self, pool_full: bool | Collection[str] = ()) -> str:
        """Fuller view for the editor and story desk. `pool_full`: the stories waiting in the pool told in full,
        True for all of them (the senior editor, who judges the pool) or the ids within the desk's reach this
        round; the rest are one line each, by day (`_pool_lines`)."""
        if pool_full is True:
            threads = "\n".join(self._thread_line(t, full=True) for t in self.open_threads()) or "  (none)"
            pool = ""
        else:
            threads = "\n".join(self._thread_line(t, full=True) for t in self.board_threads()) or "  (none)"
            pool = self._pool_lines(frozenset(pool_full or ()))
        faded = "\n".join(self._thread_line(t, full=True) for t in self.recently_faded()) or "  (none)"
        done = self._specials_lines()
        heads = "\n".join(f"  - {h}" for h in self.headlines[-20:]) or "  (none)"
        return (
            f"Town: {self.town}, {self.region}. TODAY IS {self.last_date}, broadcast day {self.broadcast_day}.\n"
            f"{self._council_calendar()}\n"
            f"{calendar.for_editor(date.fromisoformat(self.last_date))}\n"
            # The editors had no sport at all, and planned a match's score themselves (2026-11-21: "it ends one
            # apiece", against the sports desk's 3-1).
            f"Sport, worked out by the sports desk (an editor NEVER writes a score, a scorer or who wins: once a "
            f"game is played its result is here): {sport.briefing(datetime.fromtimestamp(schedule.now()))}\n"
            f"Public figures:\n{self._people_lines(('official', 'worthy'), 20)}\n{self._council_line()}{CACHE_BREAK}"
            f"Residents met so far:\n{self._people_lines(('resident',), 12)}\n"
            f"Open threads:\n{threads}\n{pool}"
            f"Recently faded off the air (revive one only if something new would really happen):\n{faded}\n"
            f"Specials and documentaries made in the last {SPECIALS_SHOWN_DAYS} days (do not repeat these subjects; "
            f"a story has no other within {SPECIALS_REST_DAYS} days of its last):\n{done}\n"
            f"{self._history(full=True)}"
            f"Recent headlines:\n{heads}"
        )

    # ---------------------------------------------------------------- lookups

    @_locked
    def open_threads(self) -> list[Thread]:
        """Every live story, the waiting ones in the pool too: the deep-dive shows (The Inquiry, The Panel,
        The Chamber, the phone-in, the documentaries) take long stories in depth. The writers' board and
        the desk's rounds use `board_threads`."""
        return sorted((t for t in self.threads if t.phase not in ("closed", "faded")), key=lambda t: t.updated,
                      reverse=True)

    def waiting(self, t: Thread) -> bool:
        return bool(t.waits_until) and t.waits_until > self.last_date

    @_locked
    def board_threads(self) -> list[Thread]:
        """The open stories not waiting in the pool: the writers' board, the desk's rounds and the live count."""
        return [t for t in self.open_threads() if not self.waiting(t)]

    @_locked
    def waiting_threads(self) -> list[Thread]:
        """The pool, the soonest due first."""
        return sorted((t for t in self.open_threads() if self.waiting(t)), key=lambda t: t.waits_until)

    @_locked
    def pool_threads(self, now: float | None = None) -> None:
        """The running-stories pool. A long story (open `pool_after_days` or covered `pool_after_mentions`
        times) whose NEXT names a later day waits for it: off the writers' board and the desk's rounds, not
        counted as live, never faded for being quiet. On its day it is back, with its history. Until
        2026-11-04 such a story was reported daily with nothing new until the senior editor had it closed
        as stalled, and it came back under a new id: the harbour wall, t220 (117x), then t372. A story already
        waiting is left alone here: the desk moves its day when the senior editor's memo names it (desk.reach)."""
        now = now or schedule.now()
        today = date.fromisoformat(self.last_date)
        s = CONFIG.story
        for t in self.open_threads():
            if t.waits_until and not self.waiting(t):
                log.info("thread %s back from the pool, due today: %s", t.id, t.title[:60])
                t.waits_until, t.moved_ts = "", now           # a fresh start on the fade timer
            if t.waits_until or not s.pool or t.phase == "peak" or t.breaking == self.last_date:
                continue
            long = ((today - date.fromisoformat(t.opened)).days >= s.pool_after_days
                    or t.mentions >= s.pool_after_mentions)
            due = due_date(t.next_development, today)
            if long and due and due > today:
                t.waits_until = due.isoformat()
                log.info("thread %s to the pool until %s (covered %dx): %s", t.id, said_date(due),
                         t.mentions, t.title[:60])

    @_locked
    def recently_faded(self, now: float | None = None, limit: int = 5) -> list[Thread]:
        """Threads that faded in the last three days, the most recent first: the desk may revive one."""
        now = now or schedule.now()
        faded = [t for t in self.threads if t.phase == "faded" and 0 <= now - t.faded_ts < 3 * 86400]
        return sorted(faded, key=lambda t: -t.faded_ts)[:limit]

    @_locked
    def thread(self, thread_id: str | None) -> Thread | None:
        return next((t for t in self.threads if t.id == thread_id), None)

    @_locked
    def same_story(self, headline: str) -> tuple[Thread, set[str]] | None:
        """The open or faded thread a new story's headline already is, by its title's words, and the
        words they share. The writers often leave thread_id empty for a story already running.
        Titles only: a thread's people and beats gather whatever its follow-ups mentioned.

        A faded thread, quiet for a day or more, comes back only on three-quarters of the shorter title
        (an open one on SAME_STORY_SHARE), and an open thread wins a tie: on 2026-10-28 "Lifeboat crew asks small boats to wait for
        daylight" revived "Harbour Boats Lashed Down as Crews Wait on Divers" on boat, crew and wait
        (the desk then merged it into the harbour wall), and a fire-crew piece went to a faded
        duplicate instead of the live second-engine thread."""
        new = _story_words(headline)
        best = None
        for t in self.threads:
            if t.phase == "closed":
                continue
            old = _story_words(t.title)
            shared = new & old
            share = SAME_STORY_SHARE_FADED if t.phase == "faded" else SAME_STORY_SHARE
            if len(shared) >= SAME_STORY_WORDS and len(shared) >= share * min(len(new), len(old)):
                rank = (len(shared), t.phase != "faded", t.moved_ts)
                if best is None or rank > best[2]:
                    best = (t, shared, rank)
        return best[:2] if best else None

    @_locked
    def resting_copy(self, headline: str) -> Thread | None:
        """The pooled thread a headline is a copy of, by a looser rule than same_story: two words of its title and
        three of its title, status and next step together, most of the headline's own words. In the 2026-12-11 short
        replay resting stories came back under new threads the pool rule couldn't see ("Academy Waits on Cannery
        Plaque Wording" opened t1026 beside the resting t942, "Three Words on the Cannery Loft Plaque"), or by
        reviving a faded one (t969, the fire station's signatures, beside the resting t1020); only the senior
        editor's merge, hours on, joined them. Against the news of 28 Nov to 11 Dec it tied 12 of 545 headlines, most
        of them copies too (the town hall clock, the harbour lights, the wall survey). For steering a writer off a
        story, not for filing: a wrong tie costs one ask."""
        new = _story_words(headline)
        if len(new) < RESTING_COPY_WORDS:
            return None
        best = None
        for t in self.waiting_threads():
            title = _story_words(t.title)
            told = new & (title | _story_words(t.status) | _story_words(t.next_development))
            if (len(new & title) >= RESTING_COPY_TITLE and len(told) >= RESTING_COPY_WORDS
                    and len(told) >= RESTING_COPY_SHARE * len(new)):
                if best is None or len(told) > best[1]:
                    best = (t, len(told))
        return best[0] if best else None

    @_locked
    def person(self, person_id: str | None) -> Person | None:
        return next((p for p in self.people if p.id == person_id), None)

    @_locked
    def person_by_name(self, name: str | None) -> Person | None:
        if not name:
            return None
        key = name.strip().lower()
        for p in self.people:
            pk = p.name.lower()
            if pk == key or pk.split()[-1] == key.split()[-1] and key.split()[0] in pk:
                return p
        return None

    @_locked
    def character(self, speaker: str) -> Character | None:
        return next((c for c in self.characters if c.id == speaker), None)

    @_locked
    def presenter_named(self, name: str | None) -> Character | None:
        """A presenter booked as a guest (Gordon on his ghost tours) is still themselves."""
        key = (name or "").strip().lower()
        return next((c for c in self.characters if c.name.lower() == key), None) if key else None

    @_locked
    def voice_for(self, speaker: str, guest_name: str | None = None) -> str:
        if speaker == "guest":
            if pin := _pinned(guest_name):
                return pin[0]
            c = self.presenter_named(guest_name)
            if c:
                return c.voice
            p = self.person_by_name(guest_name)
            if p:
                return p.voice
            return GUEST_VOICES[_name_hash(guest_name) % len(GUEST_VOICES)]
        for c in self.characters:
            if c.id == speaker:
                return c.voice
        return CONFIG.tts.voices.get(speaker, "af_heart")

    @_locked
    def speed_for(self, speaker: str, guest_name: str | None = None) -> float:
        if speaker == "guest":
            if pin := _pinned(guest_name):
                return pin[1]
            if self.presenter_named(guest_name):
                return 1.0
            p = self.person_by_name(guest_name)
            if p:
                return p.speed
            return [0.92, 0.97, 1.0, 1.04, 1.08][_name_hash(guest_name) % 5]
        c = self.character(speaker)
        return c.speed if c else 1.0

    @_locked
    def age_for(self, speaker: str, guest_name: str | None = None) -> str | None:
        """A guest's age as cast ("young", "middle", "old"), for a voice that has an age of its own (Pocket's
        clips, `tts.clip_for`); None for a presenter or someone not yet cast."""
        if speaker != "guest" or _pinned(guest_name) or self.presenter_named(guest_name):
            return None
        p = self.person_by_name(guest_name)
        return (p.age or None) if p else None

    @_locked
    def lang_for(self, speaker: str, guest_name: str | None = None) -> str | None:
        """Kokoro's pronunciation for a line: British for a guest cast with a British accent when
        [tts] british_guests is on, or a presenter cast that way (Hugh); otherwise None, the station's own."""
        if speaker != "guest":
            c = self.character(speaker)
            return (c.lang or None) if c else None
        if pin := _pinned(guest_name):
            return pin[2]
        if CONFIG.tts.british_guests and not self.presenter_named(guest_name):
            # A local is British: only "american" (a visitor from away) isn't. 97 residents cast before the accent
            # was kept (Marjorie Pell, Ivy Marchetti, Brenda Fisk) have it blank, and until 2026-11-28 they found no
            # `.a` clip and Kokoro voiced them in American: 144 lines on the 27th's night.
            p = self.person_by_name(guest_name)
            if p and p.accent != "american":
                return "b"
        return None

    # ---------------------------------------------------------------- updates

    @_locked
    def record_headline(self, headline: str) -> None:
        headline = headline.strip()
        if headline and headline not in self.headlines:
            self.headlines.append(headline)
            self.headlines = self.headlines[-50:]

    @_locked
    def record_weather(self, map_state: str, temp_c: int, headline: str) -> None:
        self.last_weather = {"map_state": map_state, "temp_c": temp_c, "headline": headline, "ts": schedule.now()}

    @_locked
    def record_aired(self, seg_type: str, headline: str | None, thread_id: str | None, text: str,
                     show: str = "", brief: str = "", content_hash: str = "", aired: bool = True,
                     guest: str = "", fiction: bool = False, caption: str = "") -> None:
        """Archive entry for a scripted segment, with its named guest if it had one (`guests_today`);
        also counts appearances of named people. The
        writers make it when the script is written (`aired=False`), as the next writers have to
        see what is about to air; it becomes history when the player says it went out
        (confirm_aired), and one that never does is dropped (drop_unaired). A `fiction` entry (a drama on the
        other channel: writers.FICTION_SHOWS) keeps only that it aired, never its words or anyone in them, so no
        reader that doesn't filter by show (the documentary's search, the annals) takes a soap scene for news."""
        if fiction:
            text, guest = "", ""
        named = named_in(self.people, text)
        if aired:
            self._count_appearances(named)
        t = self.thread(thread_id)
        if t:                         # fills a short list; the desk decides who stays on a full one
            for pid in named:
                if pid not in t.people and len(t.people) < THREAD_PEOPLE:
                    t.people.append(pid)
        entry = {
            "date": self.last_date, "day": self.broadcast_day, "type": seg_type,
            "headline": headline or "", "thread_id": thread_id, "people": named, "text": text[:400],
            "show": show, "brief": brief, "hash": content_hash,   # its cache entry: the documentary's footage
        }
        if not aired:                 # an entry without the key aired (all of them before 2026-11-03)
            entry.update(aired=False, ts=schedule.now())
        if guest:
            entry["guest"] = guest
        if caption and not fiction:   # Coastwide's links: the same caption four times on 2026-11-22 (writers)
            entry["caption"] = caption[:60]
        if fiction:
            entry["fiction"] = True
        else:
            self._story_piece(entry)
        self.archive.append(entry)
        self.archive = self.archive[-MAX_ARCHIVE:]

    def _story_piece(self, entry: dict) -> None:
        """Count a news piece that has gone out on one of the town's stories: the measure of how far the town
        has moved (senior.moved). Not a documentary or a special, which look back at a story (seven aired in
        the small hours of 2026-11-15, among the repeats, and moved nothing); not one still waiting to air.
        A count of its own because the archive can't say: it is capped, its entries carry no time once aired,
        and a merge moves a story's `mentions` to another."""
        if entry.get("aired", True) and entry.get("thread_id") and entry["type"] not in LOOKING_BACK:
            self.story_pieces += 1

    def guests_today(self, show: str) -> list[str]:
        """The named guests on `show` today, aired or about to, once each. Coastwide booked the mayor three
        times in an hour (2026-11-03): the writers' list of the last eight guests had forgotten her each time."""
        seen: dict[str, str] = {}
        for e in self.archive:
            if e.get("guest") and e["date"] == self.last_date and e.get("show") == show:
                seen.setdefault(e["guest"].lower(), e["guest"])
        return list(seen.values())

    def _count_appearances(self, named: list[str]) -> None:
        for pid in named:
            p = self.person(pid)
            if p is None:
                continue
            p.appearances += 1
            if not p.first_seen:
                p.first_seen = self.last_date

    @_locked
    def confirm_aired(self, seg_type: str, headline: str | None, thread_id: str | None, text: str,
                      show: str = "", brief: str = "", content_hash: str = "", fiction: bool = False) -> None:
        """The player's word that a written segment went out: its waiting entry becomes history
        and its people's appearances count. One with no entry waiting (from the cache after a
        restart) gets one now, unless the archive has it already; `fiction` as record_aired's, or a soap scene
        picked up from the cache would enter the archive with its words, as if it were news."""
        self.drop_unaired(older_than_s=UNAIRED_KEEP_S)
        for e in reversed(self.archive) if content_hash else ():
            if e.get("hash") == content_hash:
                if e.get("aired", True):
                    return
                del e["aired"], e["ts"]
                self._count_appearances(e.get("people", []))
                if not e.get("fiction"):
                    self._story_piece(e)
                return
        self.record_aired(seg_type, headline, thread_id, text, show=show, brief=brief, content_hash=content_hash,
                          fiction=fiction)

    @_locked
    def drop_unaired(self, older_than_s: float | None = None, now: float | None = None) -> int:
        """Drop the entries of segments written but never aired (a voice that failed, a slot
        skipped, the buffer at shutdown): those older than `older_than_s`, or all of them (at load,
        whatever clock the last run kept)."""
        now = now or schedule.now()
        keep = [e for e in self.archive if e.get("aired", True)
                or (older_than_s is not None and 0 <= now - e.get("ts", 0.0) < older_than_s)]
        n, self.archive = len(self.archive) - len(keep), keep
        return n

    @_locked
    def aired_archive(self) -> list[dict]:
        """The archive as history: what went out, without what is written and waiting to air."""
        return [e for e in self.archive if e.get("aired", True)]

    @_locked
    def aired_today(self, seg_type: str, show: str) -> list[dict]:
        """Today's archive entries of one type on one show, oldest first (entries from before
        the show was recorded don't count)."""
        return [e for e in self.archive
                if e["date"] == self.last_date and e["type"] == seg_type and e.get("show") == show]

    @_locked
    def update_thread(self, thread_id: str | None, title: str, status: str | None, now: float | None = None) -> str:
        """Follow up an existing thread or open a new one. Returns the thread id. A follow-up of a
        faded thread brings it back; one of a merged duplicate goes to the thread it joined."""
        today = self.last_date
        now = now or schedule.now()
        for _ in range(4):
            dup = self.thread(thread_id)
            if dup is None or not dup.merged_into:
                break
            thread_id = dup.merged_into
        if thread_id:
            for t in self.threads:
                if t.id == thread_id:
                    if t.phase == "faded":
                        t.phase = "developing"
                        log.info("thread %s back from faded: %s", t.id, title[:60])
                    t.status = status or t.status
                    t.updated = today
                    t.moved_ts = t.covered_ts = now
                    t.mentions += 1
                    t.beats.append({"date": today, "day": self.broadcast_day, "headline": title[:90], "status": t.status})
                    t.beats = t.beats[-12:]
                    if t.phase == "emerging":
                        t.phase = "developing"
                    return t.id
        new_id = self._new_thread_id()
        self.threads.append(Thread(new_id, title[:80], status or "developing", today, today, 1,
                                   moved_ts=now, covered_ts=now,
                                   beats=[{"date": today, "day": self.broadcast_day, "headline": title[:90], "status": status or ""}]))
        self._cap_threads()
        return new_id

    @_locked
    def merge_thread(self, dup_id: str, keep_id: str) -> bool:
        """Fold a duplicate into the thread that is the same story: its beats, coverage and people
        join it, its archive entries and specials point at it, and it closes, redirecting any later
        follow-up. False (nothing done) unless both are live threads and different."""
        dup, keep = self.thread(dup_id), self.thread(keep_id)
        if (dup is None or keep is None or dup is keep or "closed" in (dup.phase, keep.phase)
                or dup.merged_into or keep.merged_into):
            return False
        keep.beats = sorted(keep.beats + dup.beats, key=lambda b: b.get("day", 0))[-12:]
        keep.mentions += dup.mentions
        keep.people = (keep.people + [pid for pid in dup.people if pid not in keep.people])[:THREAD_PEOPLE]
        keep.next_development = keep.next_development or dup.next_development
        if dup.moved_ts > keep.moved_ts:              # the latest word on it
            keep.status = dup.status or keep.status
        if keep.phase == "faded" and dup.phase != "faded":
            keep.phase = dup.phase                      # a live duplicate brings the story back
        if keep.phase == "emerging":
            keep.phase = "developing"                   # covered under two titles, it has moved
        keep.updated, keep.moved_ts = max(keep.updated, dup.updated), max(keep.moved_ts, dup.moved_ts)
        keep.covered_ts = max(keep.covered_ts, dup.covered_ts)
        if dup.breaking_ts > keep.breaking_ts:
            keep.breaking, keep.breaking_ts = dup.breaking, dup.breaking_ts
        for e in self.archive + self.specials:
            if e.get("thread_id") == dup.id:
                e["thread_id"] = keep.id
        dup.phase, dup.merged_into, dup.updated = "closed", keep.id, self.last_date
        return True

    def _cap_threads(self) -> None:
        """Keep at most MAX_THREADS: drop closed threads first, the least recently updated
        first, then faded ones, the longest faded first. Never drop an open thread (a plain
        [-40:] once evicted live stories); if every thread is open the list grows past the cap.
        fade_threads keeps the open ones in check."""
        excess = len(self.threads) - MAX_THREADS
        if excess <= 0:
            return
        gone = (sorted((t for t in self.threads if t.phase == "closed"), key=lambda t: t.updated)
                # faded together (the pool's cap fades many at once), the least covered go first
                + sorted((t for t in self.threads if t.phase == "faded"), key=lambda t: (t.faded_ts, t.mentions)))
        drop = {t.id for t in gone[:excess]}
        self.threads = [t for t in self.threads if t.id not in drop]
        if len(self.threads) > MAX_THREADS:
            log.warning("%d threads, all open; keeping them all past the cap of %d",
                        len(self.threads), MAX_THREADS)

    @_locked
    def fade_threads(self, now: float | None = None) -> list[Thread]:
        """Threads that haven't moved on air for their window fade (`fade_after_s`): off the
        writers' and the desk's boards, kept for the desk to revive and for the documentary.
        Then, past `[story] max_live_threads` open, the stalest fade too, never a story at its
        peak or one that broke in the last two hours. On 2026-10-28 every guest chat and field
        report had opened a thread and nothing retired them: 108 open, the cap ignored."""
        now = now or schedule.now()
        self.pool_threads(now)                # a story waiting in the pool neither fades nor counts as live
        live = self.board_threads()
        quiet = [t for t in live if t.moved_ts and now - t.moved_ts >= fade_after_s(t)]
        live = [t for t in live if t not in quiet]
        excess = len(live) - CONFIG.story.max_live_threads
        capped = []
        if excess > 0:
            spare = [t for t in live if t.phase != "peak"
                     and not (t.breaking_ts and 0 <= now - t.breaking_ts < _BREAKING_KEEP_S)]
            capped = sorted(spare, key=lambda t: (t.moved_ts, t.mentions))[:excess]
        # The pool has a cap of its own. Nothing else retires a waiting story: each time its day came it named a later
        # one and waited again, so the pool grew from about 50 (2026-11-28) to 95 on 2026-12-17, the list went past
        # MAX_THREADS with every thread open, and _cap_threads dropped every faded and closed thread to make room
        # (nothing left for the desk to revive, no merged_into to redirect a follow-up). The ones the town has
        # talked about least lately fade: the darts thriller had not moved in 29 days, the allotment squash in 26.
        pool = self.waiting_threads()
        spill = sorted(pool, key=lambda t: (t.moved_ts, t.mentions))[:max(0, len(pool) - CONFIG.story.max_pool_threads)]
        # "over the cap" in the log is how a night shows whether max_live_threads is too low:
        # quiet fades are stories that stopped; cap fades are live ones squeezed out.
        for t, why in ([(t, "quiet") for t in quiet] + [(t, "over the cap") for t in capped]
                       + [(t, f"pool over its cap, waiting for {t.waits_until}") for t in spill]):
            log.info("thread %s faded, %s (%s, %.0fh since it moved, covered %dx): %s", t.id, why, t.phase,
                     (now - t.moved_ts) / 3600, t.mentions, t.title[:60])
            t.phase, t.updated, t.faded_ts = "faded", self.last_date, now
            t.waits_until = ""      # revived, it starts afresh (pool_threads may pool it again), not back in the pool
        return quiet + capped + spill

    def _new_thread_id(self) -> str:
        """One past the highest id ever used. Not the list's length: the list is capped at 40,
        so once full every new thread got the same id, and follow-ups landed on the wrong story."""
        used = [t.id for t in self.threads] + [a.get("thread_id") or "" for a in self.archive]
        return f"t{max((int(i[1:]) for i in used if i[1:].isdigit()), default=0) + 1:03d}"

    def _new_person_id(self) -> str:
        """One past the highest id used, as for threads: people can be removed (drop_presenter_people)."""
        return f"p{max((int(p.id[1:]) for p in self.people if p.id[1:].isdigit()), default=0) + 1:03d}"

    @_locked
    def drop_presenter_people(self) -> None:
        """Remove person entries that duplicate a presenter, and their ids in threads and the archive."""
        dupes = {p.id for p in self.people if self.presenter_named(p.name)}
        if not dupes:
            return
        log.warning("removing people who are presenters: %s", ", ".join(
            f"{p.id} {p.name}" for p in self.people if p.id in dupes))
        self.people = [p for p in self.people if p.id not in dupes]
        for t in self.threads:
            t.people = [pid for pid in t.people if pid not in dupes]
        for e in self.archive:
            e["people"] = [pid for pid in e.get("people", []) if pid not in dupes]

    @_locked
    def remember_guest(self, name: str, show: str, said: str | None, ask: str | None,
                       now: float | None = None, words: Sequence[str] = ()) -> None:
        """Keep what a guest said on air and anything to ask them next time. A guest chat is not
        news: this is where it goes instead of a thread. `said` is the writer's note of it; `words`, the guest's
        own lines, give the memory one sentence as they said it (quotable), for Who Said That?."""
        p = self.person_by_name(name)
        if p is None:
            return
        now = now or schedule.now()
        if said and said.strip():
            memory = {"date": self.last_date, "show": show, "said": said.strip()}
            if line := quotable(words, name, said):
                memory["line"] = line
            p.memories = (p.memories + [memory])[-GUEST_MEMORIES:]
        if ask and ask.strip():
            keep = [e for e in p.loose_ends if now - e["ts"] < RETURN_EXPIRE_S][-1:]
            p.loose_ends = keep + [{"ts": now, "date": self.last_date, "show": show, "ask": ask.strip()}]

    @_locked
    def return_guests(self, now: float | None = None, exclude: set[str] = frozenset(),
                      limit: int = 1) -> list[Person]:
        """Guests with something to be asked: a loose end at least RETURN_RIPE_S old and not yet
        forgotten. The longest waiting first; nobody in `exclude` (names, the recent guests)."""
        now = now or schedule.now()
        # Nor anyone on a lot today: Marjorie Pell was offered to The Last Ferry's running order on 2026-11-22
        # while the same prompt rested her (10 items).
        skip = {n.lower() for n in exclude} | {p.name.lower() for p, _ in self.rested_names()}
        ripe = []
        for p in self.people:
            waiting = [e["ts"] for e in p.loose_ends if RETURN_RIPE_S <= now - e["ts"] < RETURN_EXPIRE_S]
            if waiting and p.name.lower() not in skip and not self.presenter_named(p.name):
                ripe.append((min(waiting), p))
        return [p for _, p in sorted(ripe, key=lambda r: r[0])][:limit]

    @_locked
    def asked_back(self, name: str, show_id: str) -> None:
        """A guest came back for their loose ends: they've been asked, and the show has had its
        return visit today."""
        self.loose_ends_taken(name)
        self.guest_returns[show_id] = self.last_date

    @_locked
    def loose_ends_taken(self, name: str) -> Person | None:
        """A guest's loose ends are spoken for (asked on air, or become a news story)."""
        p = self.person_by_name(name)
        if p is not None:
            p.loose_ends = []
        return p

    @_locked
    def fresh_loose_ends(self, now: float | None = None, limit: int = 5) -> list[tuple[Person, dict]]:
        """The newest loose ends guests have left, one per guest, for the story desk: a few may be news."""
        now = now or schedule.now()
        ends = [(p, p.loose_ends[-1]) for p in self.people
                if p.loose_ends and 0 <= now - p.loose_ends[-1]["ts"] < RETURN_EXPIRE_S]
        return sorted(ends, key=lambda pe: -pe[1]["ts"])[:limit]

    @_locked
    def mark_breaking(self, thread_id: str | None, ts: float) -> None:
        t = self.thread(thread_id)
        if t is not None:
            t.phase, t.breaking, t.breaking_ts, t.moved_ts = "peak", self.last_date, ts, ts

    @_locked
    def seed_thread(self, title: str, status: str, next_development: str, people: list[str]) -> Thread:
        """A story the desk wants to exist before anyone has covered it."""
        t = Thread(self._new_thread_id(), title[:80], status[:160], self.last_date, self.last_date, 0,
                   phase="emerging", next_development=next_development[:200], people=people,
                   moved_ts=schedule.now())
        self.threads.append(t)
        self.seeded = (self.seeded + [self.last_date])[-50:]
        self._cap_threads()
        return t

    @_locked
    def seeds_left(self, now: float | None = None) -> int:
        """How many more stories the desk and the senior editor may seed now: none before `[story] seeds_from`,
        then the day's allowance released evenly over `seeds_over_h`, on the broadcast clock."""
        s = CONFIG.story
        t = datetime.fromtimestamp(now or schedule.now())
        h, m = (int(x) for x in s.seeds_from.split(":"))
        start = t.replace(hour=h, minute=m, second=0, microsecond=0)
        if t < start:
            return 0
        every_s = s.seeds_over_h * 3600 / s.seeds_per_day
        released = min(s.seeds_per_day, 1 + int((t - start).total_seconds() // every_s))
        return max(0, released - self.seeded.count(self.last_date))

    @_locked
    def ensure_person(self, name: str, role: str | None, kind: str = "resident", gender: str | None = None,
                      age: str | None = None, accent: str | None = None) -> Person | None:
        """Return the known person, or promote a new guest to the recurring cast. None for a
        presenter: they are cast already, and a second Gordon Pell as a resident took the credit
        for every mention of the weatherman. The script's hints cast them: gender and age pick
        the voice and its speed, the accent its pronunciation (`lang_for`). Someone already
        cast keeps their voice; a missing age is filled in, for their look."""
        if self.presenter_named(name):
            return None
        p = self.person_by_name(name)
        if p:
            if role and role != "resident" and p.role in ("", "resident"):
                p.role = role                       # met in a vox pop, now we know what they do
            if age and not p.age:
                p.age = age
            return p
        h = _name_hash(name)
        pool = visitor_pool(gender, age) if accent == "american" else guest_pool(gender, age, role)
        speeds = SPEEDS.get(age or "", SPEEDS[""])
        p = Person(
            id=self._new_person_id(), name=name.strip()[:40], role=(role or "resident")[:50], kind=kind,
            voice=pool[h % len(pool)], speed=speeds[(h >> 8) % len(speeds)],
            first_seen=self.last_date, age=age or "", accent=accent or "",
        )
        self.people.append(p)
        log.info("new %s in the cast: %s, %s", kind, p.name, p.role)
        return p

    @_locked
    def record_special(self, title: str, thread_id: str | None, *, cooldown: bool = True) -> None:
        """A finished special or documentary: neither repeats the other's subject. Only a special
        starts the editor's cooldown; the documentary has its own slot."""
        self.specials.append({"title": title, "thread_id": thread_id, "date": self.last_date})
        kept = self._days_back(SPECIALS_KEPT_DAYS)
        self.specials = [s for s in self.specials if (s.get("date") or "") > kept]
        if cooldown:
            self.last_special_ts = time.time()

    def _days_back(self, days: int) -> str:
        """The ISO day `days` before today: entries dated after it are within `days` days."""
        return (date.fromisoformat(self.last_date) - timedelta(days=days)).isoformat()

    def recent_specials(self, days: int = SPECIALS_SHOWN_DAYS) -> list[dict]:
        """The specials and documentaries made in the last `days` days, oldest first."""
        since = self._days_back(days)
        return [s for s in self.specials if (s.get("date") or "") > since]

    def recent_special(self, thread_id: str | None, days: int = SPECIALS_REST_DAYS) -> dict | None:
        """The latest special or documentary on this story in the last `days` days, or None."""
        if not thread_id:
            return None
        return next((s for s in reversed(self.recent_specials(days)) if s.get("thread_id") == thread_id), None)

    def _specials_lines(self) -> str:
        """The recent specials for the editors' briefing, one line a story (the latest, and the days of any before)."""
        by_story: dict[str, list[dict]] = {}
        for s in self.recent_specials():
            tid = s.get("thread_id")
            by_story.setdefault(tid if tid and tid != "None" else f"title:{s.get('title')}", []).append(s)
        lines = []
        for made in sorted(by_story.values(), key=lambda m: m[-1].get("date") or ""):
            last, tid = made[-1], made[-1].get("thread_id")
            also = f"; also made {', '.join(s['date'] for s in reversed(made[:-1]))}" if len(made) > 1 else ""
            story = f"thread {tid}" if tid and tid != "None" else "no thread"
            lines.append(f"  - {last['date']}: {last['title']} ({story}{also})")
        return "\n".join(lines) or "  (none)"

    @_locked
    def record_documentary(self, entry: dict) -> None:
        self.documentaries.append(entry)
        self.documentaries = self.documentaries[-30:]

    @_locked
    def roll_day_if_needed(self) -> None:
        today = date.fromtimestamp(schedule.now()).isoformat()     # the broadcast clock's day (--clock)
        if today > self.last_date:
            self.last_date = today
            self.broadcast_day += 1
        elif today < self.last_date:
            # The clock was ahead (a --clock run on this world) and has been put back. The date follows it,
            # or the town would sit in the future until the calendar caught up; but that is no new day.
            # Until 2026-11-09 each such run counted two: there and back.
            log.warning("the broadcast clock is behind the world's last day (%s, now %s): the date goes back, "
                        "broadcast day stays %d", self.last_date, today, self.broadcast_day)
            self.last_date = today

    @_locked
    def search_archive(self, query: str, limit: int = 12) -> list[dict]:
        """Keyword search over past coverage (for documentary research)."""
        words = [w for w in query.lower().split() if len(w) > 3]
        scored = []
        for e in self.aired_archive():
            if e.get("fiction"):                  # a soap scene is no record of the town
                continue
            blob = f"{e['headline']} {e['text']}".lower()
            score = sum(blob.count(w) for w in words)
            if score:
                scored.append((score, e))
        scored.sort(key=lambda s: -s[0])
        return [e for _, e in scored[:limit]]


def _story_words(title: str) -> set[str]:
    """A headline's telling words: lower case, plural s off, the common and the town's own words out."""
    words = re.findall(r"[a-z]+", title.lower().replace("'s", ""))
    return {w[:-1] if w.endswith("s") and not w.endswith("ss") and len(w) > 4 else w
            for w in words if w not in _STORY_STOP and len(w) > 2}


def same_story_words(a: str, b: str, least: int = SAME_STORY_WORDS) -> bool:
    """Do two headlines tell the same story, by the rule same_story files a headline under an open thread? `least`
    lowers the words needed where the story is known to be in play (the phone-in's own)."""
    wa, wb = _story_words(a), _story_words(b)
    shared = wa & wb
    return len(shared) >= least and len(shared) >= SAME_STORY_SHARE * min(len(wa), len(wb))


def _before(when: str, day: str) -> bool:
    """Is a timeline date ("1871", "March 1953", "Thursday 2026-10-29") history by `day` (ISO)? A
    documentary's background also holds what it expected to happen ("Scheduled: ... on Thursday"),
    which would go stale in every writer's briefing. Undated entries aren't history either."""
    if m := re.search(r"\d{4}-\d{2}-\d{2}", when):
        return m.group() < day
    if m := re.search(r"\b(1[0-9]{3}|20[0-9]{2})\b", when):
        return int(m.group()) < int(day[:4])
    return False


_MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
           "november", "december")
_DAY_MONTH = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(" + "|".join(_MONTHS) + r")\b", re.I)
_THE_NTH = re.compile(r"\bthe\s+(\d{1,2})(?:st|nd|rd|th)\b", re.I)


def said_date(d: date | str) -> str:
    """"Thursday 5 November", as a presenter would say it."""
    d = date.fromisoformat(d) if isinstance(d, str) else d
    return f"{d:%A} {d.day} {d:%B}"


def due_date(text: str, today: date, looking_back: bool = False) -> date | None:
    """The first day a story desk's NEXT names ("On Thursday 12 November Dolores Finch...", "on the 19th");
    None if it names none. A day and month take the year that puts them nearest after today (a date
    just gone is a stale NEXT, not next year's); "the 19th" is this month's, or next month's if gone.
    `looking_back` is for a story's closing words, which tell what happened: there "the 3rd", on the 4th,
    was yesterday, not a month away."""
    try:
        if m := _DAY_MONTH.search(text or ""):
            day, month = int(m.group(1)), _MONTHS.index(m.group(2).lower()) + 1
            d = date(today.year, month, day)
            return d if d >= today - timedelta(days=60) else date(today.year + 1, month, day)
        if m := _THE_NTH.search(text or ""):
            day, year, month = int(m.group(1)), today.year, today.month
            if day < today.day and not looking_back:
                year, month = (year + 1, 1) if month == 12 else (year, month + 1)
            return date(year, month, day)
    except ValueError:                                    # "31 November"
        return None
    return None


_HOURS = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")
_HOUR = "(" + "|".join(_HOURS) + ")"
_PAST_TO = re.compile(r"\b(?:a\s+)?(five|ten|quarter|twenty|twenty-five|twenty five|half)\s+(past|to)\s+" + _HOUR
                      + r"\b", re.I)
_O_CLOCK = re.compile(r"\b" + _HOUR + r"\s+o'?clock", re.I)
# "at three", "by ten": an hour after a word for when, and not a count of something ("by two goals", "at one
# point", "after three days"). "One" alone is too often a count; "one o'clock" and "ten past one" still read.
_AT_HOUR = re.compile(r"\b(?:at|by|from|until|till|before|after)\s+" + _HOUR
                      + r"\b(?!-|\s+(?:point|stage|end|side|time|of|more|another|"
                        r"(?!this\b|is\b|was\b|as\b|has\b)[a-z]+s\b))", re.I)
_DIGITS = re.compile(r"(?<![\d£$.:-])(\d{1,2})(?:[:.](\d{2}))?\s?(am|pm|a\.m\.|p\.m\.)(?![a-z])"
                     r"|(?<![\d£$.:-])([01]?\d|2[0-3]):([0-5]\d)(?![\d:])", re.I)
_NOON = re.compile(r"\b(?:noon|midday|lunchtime)\b", re.I)
_LATE = re.compile(r"\b(?:evening|tonight|pm|p\.m\.)\b", re.I)
_PARTS = ((re.compile(r"\bafternoon\b", re.I), (12, 0)), (re.compile(r"\b(?:evening|tonight)\b", re.I), (18, 0)))


def due_time(text: str) -> tuple[int, int] | None:
    """The latest time of day a story desk's NEXT names, as (hour, minute); None if it names none. "Ten past four",
    "kick off at three", "for three o'clock", "by ten", "16:10", "4pm"; "this afternoon" is midday and "this evening"
    or "tonight" six, when no clock time is said. The prose has no am or pm, so a spoken hour is the town's day:
    one to six in the afternoon, seven to eleven in the morning unless the evening or "tonight" comes right after,
    twelve midday. Counts are not times: "twelve hours and three minutes", "268 names", "7-2", "the number twelve
    bus", "at half-time". The 2026-11-20 night's t506 was closed at 07:58 on its morning previews, with the finish
    "at ten past four" written as done."""
    text = text or ""
    found: list[tuple[int, int]] = []

    def spoken(h: int, m: int, end: int) -> tuple[int, int]:
        if 1 <= h <= 6 or (7 <= h <= 11 and _LATE.search(text[end:end + 30])):
            h += 12
        return h % 24, m

    for x in _PAST_TO.finditer(text):
        mins = {"five": 5, "ten": 10, "quarter": 15, "twenty": 20, "twenty-five": 25, "twenty five": 25,
                "half": 30}[x.group(1).lower()]
        h = _HOURS.index(x.group(3).lower()) + 1
        h, m = (h, mins) if x.group(2).lower() == "past" else (h - 1 or 12, 60 - mins)
        found.append(spoken(h, m, x.end()))
    for rx in (_O_CLOCK, _AT_HOUR):
        for x in rx.finditer(text):
            found.append(spoken(_HOURS.index(x.group(1).lower()) + 1, 0, x.end()))
    for x in _DIGITS.finditer(text):
        if x.group(3):
            h, m = int(x.group(1)) % 12, int(x.group(2) or 0)
            found.append((h + 12 if x.group(3).lower().startswith("p") else h, m))
        else:
            found.append((int(x.group(4)), int(x.group(5))))
    if _NOON.search(text):
        found.append((12, 0))
    if not found:
        found = [hm for rx, hm in _PARTS if rx.search(text)]
    return max(found) if found else None


def said_next(t: Thread, now: float | None = None) -> str:
    """A thread's NEXT for the writers, marked NOT YET while its day, or its time later today, hasn't come. The
    briefing said "a follow-up must deliver the NEXT development", and only long stories wait in the pool
    (`pool_threads`): on the 2026-11-22 night the news told seven newer stories' NEXTs as done days early, the
    bottled ship too tall for the sill (due Friday 27) and the oak chips half short (Tuesday 24) on Sunday night,
    and Morning Tide had Brenda copy the stamp ("by noon") at 06:02. With no day named, it is the writers' to judge."""
    if not t.next_development:
        return ""
    at = datetime.fromtimestamp(now or schedule.now())
    due = due_date(t.next_development, at.date())
    if due and due > at.date():
        when = f"tomorrow, {said_date(due)}" if due == at.date() + timedelta(days=1) else f"on {said_date(due)}"
        return (f"; NEXT, NOT YET (due {when}; it has NOT happened: for now it is only ahead, so build up to it "
                f"at most, never report it as done): {t.next_development}")
    if due == at.date() and (hm := due_time(t.next_development)) and hm > (at.hour, at.minute):
        return (f"; NEXT, NOT YET (due later today, at about {schedule.said_clock(*hm)}; it has NOT happened "
                f"yet: build up to it at most): {t.next_development}")
    return f"; NEXT: {t.next_development}"


_STATUS_STOP = set("the a an and of to in on at for with her his their its is are was were be by from as it that "
                   "this up out into has have had".split())
# A status that says when ("on Tuesday", "Friday's carols", "due", "ahead of", "still") tells the step as to come.
_STILL_AHEAD = re.compile(r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|tomorrow|tonight|due|will|"
                          r"ahead|before|until|waits?|waiting|still|expected|plans?|planned|set to|going to|next)\b", re.I)


def status_words(s: str) -> set[str]:
    return {x for x in re.findall(r"[a-z]+", (s or "").lower()) if len(x) > 3 and x not in _STATUS_STOP}


def tells_next_as_done(status: str, t: Thread, now: float | None = None) -> bool:
    """True if `status` is the thread's NEXT, not yet due, told as having happened: half or more of its words are
    the NEXT's and it says nothing of when. On the 2026-11-22 night an item that told a step early filed it as the
    story's status ("Blue cannery float carried to the museum store", due Monday 30), and every later prompt read
    it as done; before that night 11 of the board's 22 statuses shared most of their words with a later NEXT."""
    if not status or "NOT YET" not in said_next(t, now):
        return False
    words = status_words(status)
    return bool(words) and len(words & status_words(t.next_development)) / len(words) >= 0.5 \
        and not _STILL_AHEAD.search(status)


def said_status(t: Thread, now: float | None = None) -> str:
    """A thread's status for the writers: one that tells its not-yet NEXT as done is not passed on as fact."""
    if tells_next_as_done(t.status, t, now):
        return "nothing new yet: its planned step (NEXT) is still ahead"
    return t.status


def fade_after_s(t: Thread) -> float:
    """How long a thread may go without moving on air before it fades: a story at its peak
    longest, a one-off (covered once or twice) soonest, one that is resolving soon after."""
    s = CONFIG.story
    h = (s.fade_peak_h if t.phase == "peak" else s.fade_resolving_h if t.phase == "resolving"
         else s.fade_oneoff_h if t.mentions <= 2 else s.fade_quiet_h)
    return h * 3600


# The morning's auction is the same all day: offered to every writer as news, it led every bulletin (a
# scratch run on 2026-10-30 had the same "up 62 percent" headline six bulletins out of nine).
# At the weekend the latest is Friday's, so not "this morning's".
QUAY_LABEL = ("Quay, the latest auction (BACKGROUND, the same until the next one: a figure to drop into a money, "
              "harbour or fishing item, never a bulletin's lead or a headline of its own): ")


def _name_hash(name: str | None) -> int:
    return sum(map(ord, (name or "guest").strip().lower()))


# ------------------------------------------------------------------- storage

_LOCK = threading.Lock()
_SAVE_LOCK = threading.Lock()
_WORLD: World | None = None


def seed_people() -> list[Person]:
    """Port Wexley's public figures and local worthies. Specific on purpose."""
    today = date.today().isoformat()
    rows = [
        ("Helen Strand", "Mayor of Port Wexley", "official", "bf_strand", 1.0,
         ["brisk", "never misses a ribbon-cutting"], "running for a third term next spring"),
        ("Raymond Doyle", "Chief Inspector, Port Wexley police", "official", "bm_daniel", 0.95,
         ["weary", "precise"], "dislikes being asked about the cannery"),
        ("Bea Kowalczyk", "Station Officer, Port Wexley fire station", "official", "af_kore", 1.02,
         ["practical", "dry"], "campaigning for a second engine"),
        ("Oliver Fenwick-Hale", "Member of Parliament for Greymouth Coast", "official", "bm_fable", 0.98,
         ["rarely in town", "fond of a photo opportunity"], "promised money for the harbour wall"),
        ("Ivy Marchetti", "Harbourmaster", "official", "bf_emma", 1.0,
         ["territorial about the harbour", "knows every boat"], ""),
        ("Samuel Achebe", "Head teacher, Greymouth Academy", "worthy", "am_fenrir", 0.97,
         ["earnest", "quotes poetry"], ""),
        ("Tam Buchanan", "Lifeboat coxswain", "worthy", "bm_lewis", 0.93,
         ["laconic", "a local hero who hates the word"], ""),
        ("Marjorie Pell", "Chair, Wexley Historical Society; Gordon Pell's aunt", "worthy", "af_aoede", 0.95,
         ["formidable", "corrects dates"], "writing a history of the cannery"),
        ("Dev Ramachandran", "Baker, Harrow Street market", "resident", "am_puck", 1.05,
         ["cheerful", "renames his bakes after the news"], ""),
    ]
    return [Person(f"p{i + 1:03d}", n, r, k, v, s, tr, notes, today, 0) for i, (n, r, k, v, s, tr, notes) in enumerate(rows)]


def seed() -> World:
    """A fresh town. Deliberately specific so the model has hooks to riff on."""
    rng = random.Random(42)
    w = World(
        town="Port Wexley",
        region="on the Greymouth coast",
        population=rng.randint(18_000, 24_000),
        founded=1871,
        landmarks=[
            "the old cannery on the harbour", "Wexley Town Hall clock",
            "the Greymouth lighthouse", "Harrow Street market", "the Tidewater Stadium",
        ],
        characters=seed_characters(),
        people=seed_people(),
    )
    _seat_council(w)
    w.guest_cast = GUEST_CAST            # cast by gender and age from the start
    return w


def _seat_council(w: World) -> None:
    """The six councillors (council.py), as officials with their wards and leanings: added to a town saved
    before The Chamber, and Gerald Thorne, whom the desk made up as a resident, promoted. They and the
    mayor speak in their own voices (`council.VOICES`), British, whatever they were first cast with."""
    for name, role, gender, age, leaning in council.COUNCILLORS:
        p = w.ensure_person(name, role, kind="official", gender=gender, age=age, accent="british")
        if p and (p.kind, p.role, p.notes) != ("official", role[:50], leaning):
            p.kind, p.role, p.notes = "official", role[:50], leaning
    for name, voice in council.VOICES.items():
        p = w.person_by_name(name)
        if p and (p.voice, p.accent) != (voice, "british"):
            p.voice, p.accent = voice, "british"


def seed_characters() -> list[Character]:
    """The station's presenters. Each show's cast is a subset of them (schedule.py)."""
    return [
        # Not "evening news anchor": the rolling news runs all day, and that role had her open morning field
        # reports with "Good evening" (26 times on 2026-11-02 and 11-03) whatever the brief said.
        Character("anchor", "Dana Ferris", "news anchor, at the news desk from morning to night",
                  CONFIG.tts.voices.get("anchor", "af_heart"),
                  ["dry", "unflappable", "fond of the town"]),
        Character("weather", "Gordon Pell", "weather presenter", CONFIG.tts.voices.get("weather", "bm_george"),
                  ["cheerful", "over-explains fronts", "sailing enthusiast"]),
        Character("reporter", "Miles Okafor", "field reporter", CONFIG.tts.voices.get("reporter", "am_michael"),
                  ["earnest", "always slightly out of breath", "talks to everyone"]),
        Character("host_a", "Rosie Treloar", "breakfast presenter, Morning Tide",
                  CONFIG.tts.voices.get("host_a", "bf_lily"),
                  ["bright", "up since four and proud of it", "keeps the diary of what's on"]),
        Character("host_b", "Jonah Pike", "breakfast co-presenter (Morning Tide), and the phone-in at 10:00 (Have Your Say)",
                  CONFIG.tts.voices.get("host_b", "am_eric"),
                  ["laid-back", "a weakness for puns", "a former local-radio DJ"]),
        Character("mag_a", "Pat Holloway", "presenter, Coastwide (the early-evening magazine)",
                  CONFIG.tts.voices.get("mag_a", "bf_alice"),
                  ["warm", "a former consumer champion", "never lets a vague answer go"]),
        Character("mag_b", "Clive Ashdown", "presenter, Coastwide (the early-evening magazine)",
                  CONFIG.tts.voices.get("mag_b", "am_liam"),
                  ["excitable about local oddities", "collects facts nobody asked for", "Pat's foil"]),
        Character("late_host", "Vincent Marr", "host, The Last Ferry (late-night talk show)",
                  CONFIG.tts.voices.get("late_host", "am_onyx"),
                  ["raconteur", "a former foreign correspondent who came home", "lets guests talk"]),
        Character("sport", "Fran Kellaway", "sports presenter (the news, and Full Time at 18:45)",
                  CONFIG.tts.voices.get("sport", "af_jessica"),
                  ["quick and keen", "played for the county until her knee went", "knows everyone at the club"]),
        # Full Time's reporter at the grounds and the pubs, so Miles isn't on three shows an evening.
        Character("sport_reporter", "Tamsin Jago", "sports reporter (Full Time: the grounds, the clubs and the pubs)",
                  CONFIG.tts.voices.get("sport_reporter", "bf_jago"),
                  ["twenty-five and Port Wexley born", "played for the Tides' women's side",
                   "knows everyone at the Quarry Field and every darts pub", "a bit cheeky with Fran"], lang="b"),
        # Quayside's presenter at 13:00: the town's money, the quay's prices, its firms and jobs.
        Character("business", "Howard Lanyon", "business presenter (Quayside at 13:00)",
                  CONFIG.tts.voices.get("business", "bm_lanyon"),
                  ["ran the Harrow Street bank branch for thirty years", "knows who owes whom",
                   "dry wit", "reads the figures like tea leaves"], speed=0.95, lang="b"),
        # Out and About's presenter at 15:00: days out along the coast, the town's culture, and food.
        Character("travel", "Meg Trethewey", "presenter, Out and About at 15:00 (days out, culture and food)",
                  CONFIG.tts.voices.get("travel", "bf_trethewey"),
                  ["twenty years a ranger on the Greymouth coast path", "knows every stile, tide table and tea room",
                   "practical and honest: is it worth the walk?", "laughs at the weather"], lang="b"),
        # Rock Pool's presenter at 16:00, and Gully, the herring-gull puppet on her arm, who speaks for himself.
        Character("kids", "Poppy Tregenza", "presenter, Rock Pool at 16:00 (children's television)",
                  CONFIG.tts.voices.get("kids", "af_bella"),
                  ["taught Year Two at Saltby primary for six years", "patient, bright and kind",
                   "makes anything out of an egg box", "Gully's long-suffering friend"], lang="b"),
        Character("gully", "Gully", "a herring-gull puppet on Rock Pool (Poppy's arm)",
                  CONFIG.tts.voices.get("gully", "bm_fable@puppet"),
                  ["a herring gull with opinions", "thinks every chip is his", "sure he knows best",
                   "secretly very fond of Poppy"], lang="b"),
        # Shared with the entertainment channel planned in E:\programming\mini-TVChannel (same town).
        Character("historian", "Hugh Tremayne", "local-history presenter (the history documentaries)",
                  CONFIG.tts.voices.get("historian", "am_santa"),
                  ["a former history teacher at Greymouth Academy", "knows a story about every street",
                   "tells it with a twinkle"], speed=0.92, lang="b"),
        # Channel 8's teatime double act (entertainment/kettle.py), 19:00: DramaBox voices and looks chosen
        # 2026-11-13.
        Character("kettle_a", "Maggie Truscott", "presenter, The Kettle's On (Channel 8's teatime magazine)",
                  CONFIG.tts.voices.get("kettle_a", "bf_truscott"),
                  ["ran the Cannery café's kitchen for thirty years", "measures nothing, feeds everyone",
                   "generous and chaotic", "laughs at her own disasters"], lang="b"),
        Character("kettle_b", "Nigel Spargo", "presenter, The Kettle's On (Channel 8's teatime magazine)",
                  CONFIG.tts.voices.get("kettle_b", "bm_spargo"),
                  ["a retired chemistry teacher from Greymouth Academy", "weighs everything to the gram",
                   "frets about oven temperatures", "secretly can't cook"], lang="b"),
        # Channel 8's teen magazine, The Slipway (entertainment/slipway.py), 18:30, from 2026-11-19. Voices of their own,
        # DramaBox designs chosen by ear 2026-11-20 (voices.toml). Never a guest pool voice: every resident sharing it
        # would be recast (_recast_presenter_voices).
        Character("slip_a", "Tegan Trevenna", "presenter, The Slipway (Channel 8's teen magazine)",
                  CONFIG.tts.voices.get("slip_a", "bf_trevenna"),
                  ["twenty-one, born in Port Wexley", "throws herself into everything and finishes nothing",
                   "never reads the instructions", "laughs at herself"], speed=1.04, lang="b"),
        Character("slip_b", "Elis Pengilly", "presenter, The Slipway (Channel 8's teen magazine)",
                  CONFIG.tts.voices.get("slip_b", "bm_pengilly"),
                  ["twenty-two, a planner", "makes lists and reads the rules out", "worries about safety",
                   "secretly the more competitive"], speed=1.0, lang="b"),
        # Channel 8's gameshow, High Water (entertainment/highwater_show.py), 18:00, from 2026-11-19: a voice of his own,
        # a DramaBox design chosen by ear 2026-11-20, as The Slipway's pair.
        Character("hw_host", "Des Kneebone", "host, High Water (Channel 8's gameshow)",
                  CONFIG.tts.voices.get("hw_host", "bm_kneebone"),
                  ["thirty summers at the Saltby pier theatre", "a bow tie and a catchphrase for everything",
                   "terrible puns", "soft on a losing contestant"], speed=0.98, lang="b"),
        # The Chamber's pundit in the press seats beside Dana, from 2026-12-04: a voice of his own (voices.toml, never a
        # guest pool voice), look chosen on a contact sheet that day (A of three).
        Character("pundit", "Bertram Ladner", "retired town clerk, beside Dana in The Chamber's press seats",
                  CONFIG.tts.voices.get("pundit", "bm_ladner"),
                  ["town clerk of Port Wexley for thirty-two years, retired in 2021",
                   "knows every standing order by its number and most councillors since they were at school",
                   "dry and exact, quietly scathing about procedure done badly",
                   "scrupulously fair to people: never says how he would have voted"], speed=0.95, lang="b"),
        # Channel 8's wildlife series, Tideline (entertainment/wildlife.py), 20:40: look and voice chosen 2026-11-14.
        Character("naturalist", "Rowan Polglase", "presenter, Tideline (Channel 8's wildlife series)",
                  CONFIG.tts.voices.get("naturalist", "bm_polglase"),
                  ["warden of the Salting reserve for thirty years, retired in 2021", "knows every counter by name",
                   "unhurried, speaks low so as not to disturb the birds", "quietly delighted by everything"],
                  lang="b"),
    ]


def _to_dict(w: World) -> dict:
    return asdict(w)


def _from_dict(d: dict) -> World:
    d = dict(d)
    d["characters"] = [Character(**c) for c in d.get("characters", [])]
    d["threads"] = [Thread(**t) for t in d.get("threads", [])]
    d["people"] = [Person(**p) for p in d.get("people", [])]
    w = World(**d)
    now = schedule.now()
    for t in w.threads:                    # saved before threads faded: a full window from now
        if not t.moved_ts and t.phase not in ("closed", "faded"):
            t.moved_ts = now
    if not w.people:                       # migrate a world saved before the cast existed
        w.people = seed_people()
        log.info("world migrated: seeded %d public figures", len(w.people))
    have = {c.id: c for c in w.characters}
    for c in seed_characters():            # presenters added since the world was saved
        if c.id not in have:
            w.characters.append(c)
            log.info("world migrated: new presenter %s (%s)", c.name, c.id)
        else:
            if have[c.id].role != c.role:  # a presenter who took on another show (Jonah, Have Your Say)
                have[c.id].role = c.role
            if have[c.id].voice != c.voice:   # recast by ear in config.toml (Tamsin, Howard, Meg on 2026-11-01)
                log.info("world migrated: %s's voice %s -> %s", c.name, have[c.id].voice, c.voice)
                have[c.id].voice = c.voice
    _seat_council(w)
    _recast_guests(w)
    _recast_visitors(w)
    _recast_teen_voices(w)
    _recast_presenter_voices(w)
    return w


@functools.cache
def _voice_ages() -> dict[str, str]:
    """Each guest voice's age, as its clip was designed (voices.toml)."""
    import tomllib

    f = CONFIG.paths.assets / "voices" / "voices.toml"
    cast = tomllib.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    return {v: c["age"] for v, c in cast.items() if c.get("age")}


def guest_pool(gender: str | None, age: str | None, role: str | None = None) -> list[str]:
    """The voices a new guest is cast from: their gender's, narrowed to their age (four of each since 2026-11-01;
    three young and one teen since 2026-11-04). A teenager's clip only for a young guest whose role says so."""
    pool = {"f": GUEST_VOICES_F, "m": GUEST_VOICES_M}.get(gender or "", GUEST_VOICES)
    if gender == "m" and age == "old":
        pool = pool + OLD_VOICES_M
    ages = _voice_ages()
    if age in (None, "", "young") and is_teen(role):
        age = "teen"
    grown = [v for v in pool if ages.get(v) != "teen"]
    return ([v for v in pool if ages.get(v) == age] or grown) if age else grown


def visitor_pool(gender: str | None, age: str | None) -> list[str]:
    """The voices a visitor from away is cast from: their gender's, narrowed to their age when two or more fit
    (the clips are young and middle-aged, and one young man's voice for every young man would be too few)."""
    pool = {"f": VISITOR_VOICES_F, "m": VISITOR_VOICES_M}.get(gender or "", VISITOR_VOICES)
    ages = _voice_ages()
    fit = [v for v in pool if ages.get(v) == age]
    return fit if len(fit) >= 2 else pool


def _recast_visitors(w: World) -> None:
    """Visitors from away on a local's voice move to a visitor's, by gender, age and name, as a newcomer is
    cast now. Nothing to do once they have moved."""
    keep, n = {p.name for p in seed_people()} | set(council.VOICES), 0
    for p in w.people:
        if p.accent != "american" or p.name in keep or p.voice in VISITOR_VOICES or p.voice[1:2] not in ("f", "m"):
            continue
        pool = visitor_pool(p.voice[1:2], p.age or None)
        p.voice, n = pool[_name_hash(p.name) % len(pool)], n + 1
    if n:
        log.info("world migrated: %d visitors from away moved to visitors' voices", n)


def _recast_guests(w: World) -> None:
    """A town cast before GUEST_CAST had 528 people on thirteen voices, by gender alone: spread them over the
    pool by gender, age and name, as `ensure_person` casts a newcomer now. Once; the seeded figures keep theirs.
    Every local voice changed that day anyway (the clips became British), so nobody is heard to change twice."""
    if w.guest_cast == GUEST_CAST:
        return
    keep, n = {p.name for p in seed_people()} | set(council.VOICES), 0
    for p in w.people:                     # bf_isabella's nine residents too, cast before she was the announcer's
        if p.name in keep or p.voice[1:2] not in ("f", "m"):
            continue
        pool = guest_pool(p.voice[1:2], p.age or None, p.role)
        voice = pool[_name_hash(p.name) % len(pool)]
        if voice != p.voice:
            p.voice, n = voice, n + 1
    w.guest_cast = GUEST_CAST
    log.info("world migrated: %d guests recast over %d voices by gender and age", n, len(GUEST_VOICES))


def _recast_teen_voices(w: World) -> None:
    """Grown-ups on a teenager's clip move to a voice of their gender and age, by name, as a newcomer is cast
    now: 53 people were on af_sky and bm_jowan on 2026-11-04. Nothing to do once they have moved."""
    ages, n = _voice_ages(), 0
    keep = {p.name for p in seed_people()} | set(council.VOICES)
    for p in w.people:
        if p.name in keep or ages.get(p.voice) != "teen" or is_teen(p.role):
            continue
        pool = guest_pool(p.voice[1:2], p.age or None, p.role)
        p.voice, n = pool[_name_hash(p.name) % len(pool)], n + 1
    if n:
        log.info("world migrated: %d grown-ups moved off the teenagers' voices", n)


def _recast_presenter_voices(w: World) -> None:
    """Nobody in the town shares a presenter's voice: a guest cast before a presenter joined
    (Maureen Tapp, before Fran took af_jessica) gets another from their pool, by name as ever."""
    taken = {c.voice for c in w.characters}
    for p in w.people:
        if p.voice in taken:
            pool = GUEST_VOICES_F if p.voice[1:2] == "f" else GUEST_VOICES_M
            old, p.voice = p.voice, pool[_name_hash(p.name) % len(pool)]
            log.info("world migrated: %s shared %s with a presenter; now %s", p.name, old, p.voice)


def current() -> World | None:
    """The world this process loaded, if it has: for what can't be handed one (schedule.ROTATIONS reads it)."""
    return _WORLD


def load(path: Path | None = None) -> World:
    """Load the world (seeding it on first run). Cached process-wide."""
    global _WORLD
    with _LOCK:
        if _WORLD is None:
            path = path or CONFIG.paths.world
            if path.exists():
                try:
                    raw = json.loads(path.read_text(encoding="utf-8"))
                except ValueError as e:        # cut short or corrupted: say where the last good town is
                    kept = backups(path)
                    raise RuntimeError(
                        f"{path} can't be read ({e}). " + (
                            f"The newest backup is {kept[-1]}: copy it over {path.name} to go back to it."
                            if kept else "There is no backup of it.")) from e
                _WORLD = _from_dict(raw)
                _WORLD.drop_presenter_people()
                if n := _WORLD.drop_unaired():         # the buffer they waited in went with the last run
                    log.info("dropped %d archive entries written but never aired", n)
                log.info("world loaded from %s (day %d, %d threads, %d people, %d archived)",
                         path.name, _WORLD.broadcast_day, len(_WORLD.threads), len(_WORLD.people), len(_WORLD.archive))
            else:
                _WORLD = seed()
                save(_WORLD, path)
                log.info("world seeded: %s", _WORLD.town)
            _WORLD.roll_day_if_needed()
        return _WORLD


def save(w: World | None = None, path: Path | None = None) -> None:
    w = w or _WORLD
    if w is None:
        return
    path = path or CONFIG.paths.world
    # One process to a town (townlock.py): a station claimed it at start, so this is a dict lookup; a module's
    # CLI run beside a station on the same world raises TownTaken here instead of writing over its town.
    townlock.claim(path, f"a save from {Path(sys.argv[0]).stem or 'python'}", wait_s=0)
    # The snapshot is taken inside the save lock: taken outside it, two savers could snapshot in one
    # order and write in the other, leaving the older town on disk (PROJECT_REVIEW.md, 2026-11-02).
    with _SAVE_LOCK:                          # two workers saving at once would share the .tmp file too
        with w.lock:                          # a consistent snapshot; the disk write is outside it
            text = json.dumps(_to_dict(w), indent=2, ensure_ascii=False)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(text, encoding="utf-8")
        backup(path)                          # the day's first save keeps the town as it stood before it
        replace_file(tmp, path)


REPLACE_TRIES = 8                             # about 1.4 s of waiting in all before a save gives up


def replace_file(tmp: Path, dest: Path) -> None:
    """`tmp.replace(dest)`, tried again for a moment if another program has `dest` open. On Windows a replace
    fails with PermissionError while any reader holds the file, however it opened it (tried 2026-11-18 with
    tools/story_browser.py: FILE_SHARE_DELETE doesn't help). That save was lost, and when it was the one in
    workers.generate just after a script was written, the exception failed the item and its slot fell back.
    A reader holds the file for milliseconds, so the first retry nearly always gets through."""
    for n in range(REPLACE_TRIES):
        try:
            tmp.replace(dest)
            return
        except PermissionError:
            if n == REPLACE_TRIES - 1:
                raise
            log.info("%s is open elsewhere; trying the save again", dest.name)
            time.sleep(0.05 * (n + 1))


# ------------------------------------------------------------------- backups
#
# The town is one file, rewritten after nearly every script, and everything the station knows is in it:
# sixteen days of stories, a thousand people, the council's votes. Until 2026-11-09 there was one copy.
# Now data/backups keeps the file as it stood at the first save of each calendar day (so, the end of the
# day before) for `[backups] keep` days, and as it stood when each of the last few runs started.

STARTS_KEPT = 3
_backed_up: dict[str, str] = {}               # world file -> the day its daily copy was last looked at


def backup_dir(path: Path | None = None) -> Path:
    return (path or CONFIG.paths.world).parent / "backups"


def backups(path: Path | None = None) -> list[Path]:
    """Every backup of the world file, the oldest first."""
    path = path or CONFIG.paths.world
    return sorted(backup_dir(path).glob(f"{path.stem}-*.json"), key=lambda f: (f.stat().st_mtime, f.name))


def backup(path: Path | None = None, *, start: bool = False) -> Path | None:
    """Copy the world file into data/backups: once a calendar day (the real one: --clock doesn't count),
    or with `start` as a run begins. Returns the copy if one was made. Never raises: a backup that
    can't be written is logged, and the save it rides on goes ahead."""
    path = path or CONFIG.paths.world
    keep = CONFIG.backups.keep
    today = date.today().isoformat()
    if keep <= 0 or (not start and _backed_up.get(str(path)) == today):
        return None
    try:
        if not start:
            _backed_up[str(path)] = today
        if not path.exists():
            return None
        folder = backup_dir(path)
        dest = folder / (f"{path.stem}-{datetime.now():%Y-%m-%d-%H%M}-start.json" if start
                         else f"{path.stem}-{today}.json")
        if dest.exists():
            return None
        folder.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(".tmp")
        tmp.write_bytes(path.read_bytes())
        tmp.replace(dest)
        starts = sorted(folder.glob(f"{path.stem}-*-start.json"))
        days = sorted(f for f in folder.glob(f"{path.stem}-*.json") if f not in starts)
        for old in starts[:-STARTS_KEPT] + days[:-keep]:
            old.unlink(missing_ok=True)
        log.info("world backed up to %s", dest.name)
        return dest
    except OSError as e:
        log.warning("world backup failed: %s", e)
        return None


def _fade_backlog(w: World, *, dry: bool) -> int:
    """`python -m newsroom.world fade [--dry]`: retire a world saved before threads faded. Never
    while the station is running: it saves the world too. Threads without `moved_ts` get one from
    their last day (noon, at most now); threads a light show opened fade, as they'd no longer open;
    then the normal fade pass and the cap."""
    raw = json.loads(CONFIG.paths.world.read_text(encoding="utf-8"))
    undated = {t["id"] for t in raw.get("threads", []) if not t.get("moved_ts")}
    now = schedule.now()
    with w.lock:
        before = len(w.open_threads())
        for t in w.open_threads():
            if t.id in undated:
                noon = datetime.fromisoformat(t.updated).replace(hour=12).timestamp()
                t.moved_ts = min(noon, now)
        first = {}
        for e in w.archive:
            if e.get("thread_id"):
                first.setdefault(e["thread_id"], e)
        light = [t for t in w.open_threads() if (e := first.get(t.id)) and e.get("type") != "breaking"
                 and e.get("show") in schedule.SHOWS and schedule.SHOWS[e["show"]].light]
        for t in light:
            log.info("thread %s opened by %s (%s): fades: %s", t.id, first[t.id]["show"], first[t.id]["type"],
                     t.title[:60])
            t.phase, t.updated, t.faded_ts = "faded", w.last_date, now
        faded = w.fade_threads(now)
        print(f"{before} open before; {len(light)} opened by light shows and {len(faded)} more faded; "
              f"{len(w.open_threads())} open now:")
        for t in w.open_threads():
            print(f"  [{t.id}] {t.phase:<10} {t.mentions:>2}x  {t.title}")
    if dry:
        print("(dry run: nothing saved)")
    else:
        save(w)
    return 0


def _cli() -> int:
    import sys

    logging.basicConfig(level=logging.INFO, format="%(levelname)-5s %(name)s: %(message)s")
    w = load()
    if len(sys.argv) > 1 and sys.argv[1] == "editor":
        text = w.summary_for_editor()
    elif len(sys.argv) > 1 and sys.argv[1] == "archive":
        for e in w.archive[-20:]:
            print(f"{e['date']} d{e['day']} {e['type']:<13} {e['headline']}  [{e['thread_id']}]")
        return 0
    elif len(sys.argv) > 1 and sys.argv[1] == "fade":
        return _fade_backlog(w, dry="--dry" in sys.argv)
    else:
        text = w.summary_for_prompt()
    text = text.replace(CACHE_BREAK, "")
    print(text)
    print(f"\n--- {len(text)} chars, ~{len(text) // 4} tokens")
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
