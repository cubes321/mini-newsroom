"""Wexley Wits: the pub quiz, booked in the back office and scored here, like The Chamber's votes.

Two pubs from the darts league (newsroom/darts.py) send their two regulars, the captain first, and the
home pub is the venue. In idle time from BOOK_FROM (or when the first item needs it), one call sets four
rounds of six questions (a fifth, the darts round, is thrown in oche.py): general knowledge, Port Wexley from the briefing and the town's past, the
week's news from its headlines, and pot luck, each question rated 1 to 3, and a tiebreak with a number for an answer.
Then this module plays the quiz: which team each question goes to and who answers, whether they get it
(a seeded draw on the question's difficulty and the pub's darts strength, with a small home-town edge
on the local round), and, when they don't, whether the other team takes the bonus. Two points for a
question of your own, one for a bonus; a tie goes to the tiebreak, nearest guess wins.

The live writer is given all of it, item by item ("{r2}" in a brief is round two, every question, who
answers, right or wrong, and the score Clive reads out), so the script is written towards a result
already decided and the score always adds up. If the call fails, a stand-in quiz from a small bank
and the town's own facts takes the night, so the programme always has questions.

Fictional, like the town: the pubs and their regulars are the darts league's.
"""
from __future__ import annotations

import logging
import random
import re
from datetime import date, datetime, timedelta

from pydantic import BaseModel, Field

from newsroom import darts, llm, schedule, sport

from . import creative, oche
from newsroom.config import CONFIG
from newsroom.models import SegmentType
from newsroom import world as world_mod
from newsroom.world import World

log = logging.getLogger(__name__)

SHOW = "wits"
AIRS_AT = "20:00"
BOOK_FROM = "18:00"
PER_ROUND = 6                          # four made rounds of 85 s on 2026-11-07's scratch run: chat filled the rest
# The darts round (oche.py) has no questions: three darts each, thrown in code.
# Who Said That? (the week's guests, from what the town remembers of them) and the doubles are the user's, to fill
# the half hour: the quiz was over eight minutes in on 2026-11-07's second scratch run.
ROUNDS = (("general", "general knowledge"), ("local", "Port Wexley and the coast"), ("darts", "the darts round"),
          ("news", "the week's news"), ("quotes", "who said that"), ("potluck", "pot luck"),
          ("doubles", "darts doubles"))
DARTS_ROUNDS = ("darts", "doubles")
OWN_POINTS, BONUS_POINTS = 2, 1
RIGHT = {1: 0.8, 2: 0.6, 3: 0.4}       # the chance a pub of strength 1.0 gets its own question, by difficulty
BONUS = 0.6                            # a bonus is harder: the first team's guess is out, the clock is on
LOCAL_EDGE = 1.1                       # regulars know their own town
REST_PAIRS = 5                         # a pairing doesn't come back within this many quizzes
HEADLINES = 30
# Flash thought through its whole 16,000 and replied with nothing in one of four replays of the booking (2026-12-05)
BOOK_TOKENS = 32000
PAST_STORIES = 15                      # stories closed before this week, for the local round, a draw each night
PAST_FACTS = 20                        # and the documentaries' background facts
TOLD_CHARS = 220                       # what was said with each of the week's headlines
TOKEN = re.compile(r"\{(open|r[1-7]|close|chat[12])\}")

# The darts regulars' genders, for their voices and looks (darts.PUBS names them, nothing more).
GENDER = {"Shirley Vosper": "f", "Dennis Rowe": "m", "Gav Polglase": "m", "Tracy Hendy": "f",
          "Kev Moyle": "m", "Bev Carne": "f", "Alan Treweek": "m", "Sue Blewett": "f", "Mick Jewell": "m",
          "Lorraine Oates": "f", "Terry Bawden": "m", "Jan Couch": "f", "Rob Kneebone": "m",
          "Dawn Sleeman": "f", "Craig Uren": "m", "Mel Tamblyn": "f", "Ray Prowse": "m",
          "Pauline Hocking": "f", "Darren Rodda": "m", "Kath Bunt": "f"}

# The booking's route: its own, or The Chamber's (config.toml is the user's; a booking is a booking).
TASK = "quiz" if "quiz" in CONFIG.llm.routes else "chamber"


class Question(BaseModel):
    question: str = Field(min_length=8, max_length=220, description="as Clive asks it aloud, short")
    answer: str = Field(min_length=1, max_length=80, description="the answer, a few words")
    difficulty: int = Field(ge=1, le=3, description="1 easy, 2 middling, 3 hard")
    # Booked, so the second team never repeats the first's: both said "the Thames" for the longest river in the
    # United Kingdom on the seven-round scratch run (2026-11-07), told only "another wrong answer".
    wrong: list[str] = Field(default_factory=list, max_length=3,
                             description="two plausible wrong answers a pub regular might give, different from "
                                         "each other and from the answer")


class Tiebreak(BaseModel):
    question: str = Field(min_length=8, max_length=220)
    answer: int = Field(description="a whole number")
    unit: str = Field(default="", max_length=30, description="metres, people, the year ... or empty")


class QuizBooking(BaseModel):
    """Tonight's questions for Wexley Wits (entertainment/quiz.py)."""
    general: list[Question] = Field(min_length=PER_ROUND, max_length=PER_ROUND + 2)
    local: list[Question] = Field(min_length=PER_ROUND, max_length=PER_ROUND + 2)
    news: list[Question] = Field(min_length=PER_ROUND, max_length=PER_ROUND + 2)
    potluck: list[Question] = Field(min_length=PER_ROUND, max_length=PER_ROUND + 2)
    tiebreak: Tiebreak


_SYSTEM = """\
You set the questions for WEXLEY WITS, a pub quiz on a small-town TV station's second channel, in the
FICTIONAL town in the briefing. Clive Ashdown asks them in a darts pub; two pub teams answer. Four
rounds of SIX questions each:
- general: general knowledge with a strange, true fact behind the answer, for Clive to add once it is
  answered: well known enough to get, but not the pub-quiz staples everyone has heard (capital cities,
  who wrote the famous novel, the largest ocean, chemical symbols, collective nouns, famous battles'
  dates). Settled facts with one short, unambiguous answer. Nothing about living people's private
  lives, no politics, nothing after 2020.
- local: Port Wexley and the coast themselves, from THE TOWN'S PAST below and the briefing's standing
  facts (its founding, landmarks, clubs and their nicknames, anniversaries in the calendar, the
  lighthouse, the harbour). NOT this week's stories, open stories, councillors' wards or the league
  tables: those are news, and the news round's. The answer must be stated there.
- news: this week's Port Wexley stories, from THIS WEEK'S HEADLINES. Every question names the place,
  the people and the thing, so it makes sense to a viewer at eight in the evening who missed the
  bulletins: never 'this morning', 'closed for a re-pour', 'heading for the stage' with nothing to say
  what, where or whose. The question gives the story; the answer is one fact of it that the question
  doesn't give away, stated in that headline or what was said with it. Never from the briefing's open
  stories or their NEXT: those haven't happened on air. One story to one question.
- potluck: lighter general knowledge to finish: food and drink, animals, the sea and ships, sport,
  words and sayings. Same rules as general, none the same as it.
Rate each 1 (easy), 2 or 3 (hard), and mix them in every round. Give each two plausible wrong answers, the
kind a pub regular would say with confidence, different from each other and from the answer. Then a TIEBREAK,
always: a question whose answer is a whole number (a year, a height, a count), general or from the town's
facts, with its unit.
Questions as Clive would ask them aloud, short; no multiple choice; no question that gives away another's
answer; no question from RECENT QUIZZES again, nor in general or pot luck any of their answers (the
local round may come back to a place, with a new question). Never name where a fact came from ("according to
the town's past", "in the briefing"): Clive just asks.
THE CREATIVE EDITOR'S NOTES, at the end, are what went wrong with the last quiz: follow every one that
touches the questions, before the rules above where they differ. Return ONLY JSON.
"""


def _at(hhmm: str, now: float) -> float:
    h, m = (int(x) for x in hhmm.split(":"))
    return datetime.fromtimestamp(now).replace(hour=h, minute=m, second=0, microsecond=0).timestamp()


def tonight(world: World) -> dict | None:
    return next((q for q in reversed(world.quizzes) if q.get("date") == world.last_date), None)


def should_commission(world: World, now: float | None = None) -> bool:
    now = now or schedule.now()
    return (tonight(world) is None and _at(BOOK_FROM, now) <= now < _at(AIRS_AT, now) + 30 * 60
            and schedule.show_at(_at(AIRS_AT, now)).id == SHOW)


def _title(pub: str) -> str:
    return pub[0].upper() + pub[1:]


def teams(world: World) -> list[dict]:
    """Tonight's two pubs, home first: a seeded draw on the date among pairings not met in the last
    REST_PAIRS quizzes. Each with its two regulars, captain first, and its darts strength."""
    met = {frozenset(t["pub"] for t in q["teams"]) for q in world.quizzes[-REST_PAIRS:] if q.get("date") != world.last_date}
    rng = random.Random(f"wits-{world.last_date}")
    pairs = [(a, b) for i, a in enumerate(darts.PUBS) for b in darts.PUBS[i + 1:]
             if frozenset((a[0], b[0])) not in met]
    a, b = rng.choice(pairs)
    if rng.random() < 0.5:
        a, b = b, a
    return [{"pub": pub, "name": _title(pub), "members": list(regulars), "strength": strength}
            for pub, strength, regulars in (a, b)]


def _cast(world: World, ts: list[dict]) -> None:
    """The regulars join the town's people (their voices and looks stay theirs)."""
    for t in ts:
        for i, name in enumerate(t["members"]):
            world.ensure_person(name, f"{'captain, ' if i == 0 else ''}{t['name']} quiz team", "resident",
                                gender=GENDER.get(name), accent="british")


def _told(text: str) -> str:
    """The start of what a piece said on air, at a sentence end, without the hand-over ("Thanks, Dana.")."""
    text = re.sub(r"^\s*(?:thanks|thank you)\b[^.!?]*[.!?]\s*", "", text or "", flags=re.I)
    if len(text) <= TOLD_CHARS:
        return text.strip()
    head = text[:TOLD_CHARS]
    ends = [m.end() for m in re.finditer(r"[.!?](?=\s)", head)]
    return (head[:ends[-1]] if ends else head.rsplit(" ", 1)[0] + " ...").strip()


def _week(world: World) -> list[str]:
    """This week's headlines, each with the start of what was said with it on air: the news round's answers come
    from these. With the headlines alone it asked headlines with a hole in them; told to use the story in the
    briefing, it took answers from stories' plans that hadn't happened (a replay, 2026-12-05: the juggling club
    from a NEXT, a third mitten from a story not yet covered)."""
    since = (date.fromisoformat(world.last_date) - timedelta(days=7)).isoformat()
    with world.lock:
        pieces = [(e["headline"], e.get("text", "")) for e in world.archive if e["date"] >= since
                  and e.get("headline") and e["type"] in ("bulletin", "field_report", "breaking")]
    out: dict[str, str] = {}
    for head, text in reversed(pieces):
        if head not in out:
            out[head] = _told(text)
    return [f"{h}: {t}" if t else h for h, t in list(out.items())[:HEADLINES]]


def _past(world: World) -> list[str]:
    """The town's past for the local round: its founding and landmarks, its clubs, the history the documentaries
    told, and a draw (seeded on the date) of stories closed before this week. Until 2026-12-05 it was the last
    fifteen stories to close, which were this week's news: the local round asked about councillors' wards and
    the Tides' league place, and the creative editor's "keep to the town's places and past" went unheeded twice."""
    since = (date.fromisoformat(world.last_date) - timedelta(days=7)).isoformat()
    rows = [f"{world.town} was founded in {world.founded}"] + [f"landmark: {l}" for l in world.landmarks]
    rows += [f"{sport.CLUB} are {sport.NICK}; they play at {sport.GROUND}; manager {sport.MANAGER}, captain "
             f"{sport.SQUAD[0][0]}", f"other sport: {sport.OTHER_SPORT}",
             f"the darts league is the {darts.LEAGUE}; its pubs: " + ", ".join(p[0] for p in darts.PUBS)]
    facts, seen = [], set()
    for d in world.documentaries:
        for e in d.get("timeline", []):
            event = re.sub(r"^(?:background|context|history)\s*:\s*", "", e.get("event", ""), flags=re.I)
            key = " ".join(re.findall(r"[a-z']+", event.lower())[:6])
            year = re.match(r"\D*(\d{4})", e.get("date") or "")     # history from before the station's day only:
            if (event and not e.get("on_record") and key not in seen   # not "2026-10-30: Thread t250 opens"
                    and year and year.group(1) < d["date"][:4]):
                seen.add(key)
                facts.append(f"{e.get('date', '')}: {event[:160]}")
    rows += facts[-PAST_FACTS:]
    done = [t for t in world.threads if t.phase in ("resolving", "closed", "faded") and not t.merged_into
            and (t.updated or "") < since]
    rng = random.Random(f"wits-past-{world.last_date}")
    return rows + [f"{t.title}: {t.status}" for t in rng.sample(done, min(PAST_STORIES, len(done)))]


def commission(world: World) -> dict:
    """Book tonight's quiz: the questions (the model, or the stand-in if it fails), then play it here."""
    ts = teams(world)
    # With their answers: the questions alone hid that a new one asked the same thing (the 12-04 plan's capital city)
    asked = [f"{q['q']} ({q['a']})" for quiz in world.quizzes[-6:] for r in quiz["rounds"]
             if r.get("kind") != "quotes" for q in r.get("questions", [])]
    user = (f"BRIEFING\n{world.summary_for_editor()}\n\nTHIS WEEK'S HEADLINES:\n"
            + "\n".join(f"  - {h}" for h in _week(world))
            + "\n\nTHE TOWN'S PAST:\n" + ("\n".join(f"  - {p}" for p in _past(world)) or "  (nothing yet)")
            + f"\n\nTONIGHT: {ts[0]['name']} against {ts[1]['name']}, at {ts[0]['name']}."
            + ("\n\nRECENT QUIZZES (don't ask these again):\n" + "\n".join(f"  - {q}" for q in asked) if asked else "")
            + creative.for_planner(world, SHOW))
    try:
        booking = llm.complete_json(TASK, QuizBooking, _SYSTEM, user, max_tokens=BOOK_TOKENS)
    except llm.LLMError as e:
        log.warning("quiz: no questions (%s); the stand-in quiz takes tonight", e)
        booking = None
    return _record(world, ts, booking)


def digest(world: World, day: str) -> str:
    """The quiz booked for `day`, as the creative editor reads it after it has aired; "" for none or the stand-in."""
    q = next((x for x in world.quizzes if x.get("date") == day), None)
    if not q or q.get("stand_in"):
        return ""
    ts, final = q["teams"], q["final"]
    rows = [f"At {q['venue']}: {ts[0]['name']} {final[0]}, {ts[1]['name']} {final[1]} (the result is played in code)."]
    for r in q["rounds"]:
        if r.get("kind") == "quotes":
            qs = r.get("questions", [])
            real = sum(x["q"].startswith("Who said this") for x in qs)
            rows.append(f"  {r['title']} (picked in code, not by the planner: {real} of {len(qs)} from the guests' "
                        f"own lines on air, the rest the code's bank when the week had too few): "
                        + " / ".join(f"{x['q']} ({x['a']})" for x in qs))
        elif r.get("questions"):
            rows.append(f"  {r['title']}: " + " / ".join(f"{x['q']} ({x['a']})" for x in r["questions"]))
        else:
            rows.append(f"  {r['title']}: thrown in code")
    tb = q.get("booked_tiebreak") or q.get("tiebreak")
    if tb:
        rows.append(f"  tiebreak (booked; {'asked' if q.get('tiebreak') else 'not needed'}): {tb['q']} "
                    f"({tb['a']}{' ' + tb['unit'] if tb.get('unit') else ''})")
    return "\n".join(rows)


def enrol():
    """Enrol the quiz with the creative editor: notes after air, for the next set of questions. Returns an undo."""
    return creative.register(
        SHOW, "Wexley Wits", kind="light", airs_at=AIRS_AT,
        brief=("A pub quiz in a darts pub, twenty minutes: Clive Ashdown, excitable, a collector of facts nobody asked "
               "for, asks two pub teams seven rounds, two of them darts. Who answers, who is right and the score are "
               "played in code before a word is written; the writers give the teams their chat."),
        decides=("the questions of the four asked rounds (general, local, the week's news, pot luck), each with its "
                 "answer and two wrong answers, and the tiebreak. Not the teams, the result, the darts or the chat, "
                 "nor Who Said That?, whose lines are picked in code from what the week's guests said on air"),
        digest=digest, books=should_commission)


def _stand_in(world: World) -> QuizBooking:
    """A quiz with no call: a small bank for the general rounds, the town's own facts for the local one."""
    rng = random.Random(f"wits-bank-{world.last_date}")
    bank = rng.sample(BANK, 3 * PER_ROUND)
    local = [Question(question=f"In what year was {world.town} founded?", answer=str(world.founded), difficulty=2),
             Question(question=f"Who is the mayor of {world.town}?", answer="Helen Strand", difficulty=1),
             Question(question="What is Tidewater Town Football Club's nickname?", answer="the Tides", difficulty=1),
             Question(question=f"What do they call {world.town}'s rugby club?", answer="the Wreckers", difficulty=2),
             Question(question="Where do the Tides play their home games?", answer="Tidewater Stadium", difficulty=1),
             Question(question="What is the name of the town's darts league?", answer=darts.LEAGUE, difficulty=3)]
    return QuizBooking(general=bank[:PER_ROUND], local=local, news=bank[PER_ROUND:2 * PER_ROUND],
                       potluck=bank[2 * PER_ROUND:],
                       tiebreak=Tiebreak(question=f"To the nearest thousand, how many people live in {world.town}?",
                                         answer=round(world.population, -3), unit="people"))


def _play(booking: QuizBooking, ts: list[dict], seed: str, quotes: list | None = None
          ) -> tuple[list[dict], list[int], dict | None]:
    """Every question's outcome and the scores after each round; the tiebreak if the scores are level."""
    rng = random.Random(seed)
    score = [0, 0]
    rounds = []
    for r, (kind, title) in enumerate(ROUNDS):
        if kind in DARTS_ROUNDS:
            throws, totals = oche.play(rng, ts, oche.DOUBLE_AIM if kind == "doubles" else oche.AIM)
            entry = {"kind": kind, "title": title, "throws": throws, "totals": totals}
            if kind == "doubles":            # more doubles hit; level, the higher total; level again, a point each
                hits = [sum(1 for d in throws if d["to"] == t and d["call"].startswith(("Double", "Bullseye")))
                        for t in (0, 1)]
                key = hits if hits[0] != hits[1] else totals
                entry |= {"doubles": hits, "won": None if key[0] == key[1] else (0 if key[0] > key[1] else 1)}
                won = entry["won"]
            else:
                won = None if totals[0] == totals[1] else (0 if totals[0] > totals[1] else 1)
            if won is None:
                score[0] += 1
                score[1] += 1
            else:
                score[won] += oche.POINTS
            rounds.append(entry | {"scores_after": list(score)})
            continue
        qs = (quotes or [])[:PER_ROUND] if kind == "quotes" else getattr(booking, kind)[:PER_ROUND]
        out = []
        for i, q in enumerate(qs):
            to = (i + r) % 2                   # the teams take turns, and the other one starts the next round
            other = 1 - to
            who = ts[to]["members"][(i // 2 + r) % 2]
            p = min(0.95, RIGHT[q.difficulty] * ts[to]["strength"] * (LOCAL_EDGE if kind == "local" else 1.0))
            right = rng.random() < p
            stolen = False
            if right:
                score[to] += OWN_POINTS
            else:
                p2 = min(0.9, RIGHT[q.difficulty] * BONUS * ts[other]["strength"])
                stolen = rng.random() < p2
                if stolen:
                    score[other] += BONUS_POINTS
            wrong = [w for w in q.wrong if w.strip().lower() != q.answer.strip().lower()][:2]
            out.append({"q": q.question, "a": q.answer, "difficulty": q.difficulty, "to": to, "who": who,
                        "wrong": wrong,
                        "right": right, "stolen": stolen,
                        "bonus_who": ts[other]["members"][i % 2] if not right else None})
        rounds.append({"kind": kind, "title": title, "questions": out, "scores_after": list(score)})
    tie = None
    if score[0] == score[1]:
        a = booking.tiebreak.answer
        guesses = [round(a * (1 + rng.gauss(0, 0.2 / t["strength"]))) for t in ts]
        while abs(guesses[1] - a) == abs(guesses[0] - a):          # one of them has to be nearer
            guesses[1] += max(1, abs(a) // 50)
        winner = min((0, 1), key=lambda i: abs(guesses[i] - a))
        score[winner] += 1
        tie = {"q": booking.tiebreak.question, "a": a, "unit": booking.tiebreak.unit, "guesses": guesses,
               "winner": winner}
    return rounds, score, tie


QUOTE_CHARS = world_mod.QUOTE_CHARS
QUOTE_REACH = (7, 14, 28)          # days back Who Said That? looks for its lines, the week first


def _finished(said: str) -> str | None:
    """A memory as Clive can read it: whole sentences only. One the town stored clipped ("this wee…", as went out
    on 2026-11-19) or too long keeps the sentences that end before the cut; with none, it isn't a clue."""
    said = said.strip()
    if not said.endswith("…") and len(said) <= QUOTE_CHARS:
        return said.rstrip(".")
    head = said[:QUOTE_CHARS].rstrip("…")
    ends = [m.end() for m in re.finditer(r"[.!?](?=\s)", head)]
    return head[:ends[-1]].rstrip(".") if ends and ends[-1] >= 12 else None     # not a bare "Yes."


def _quotes(world: World, ts: list[dict], booking: QuizBooking) -> list[Question]:
    """Who Said That?: six lines the week's guests said on channel 7, in their own words (a memory's `line`,
    world.quotable), six different people, none of tonight's contestants, and never a line that names its speaker.
    Never the writer's note of the visit (`said`): read out as a saying, "Shows both the harbour log ... on the
    title card" was a summary (the creative editor, 2026-11-24 and 2026-12-04). A public
    figure is easy, a resident heard twice middling, a once-heard caller hard. A thin week reaches back a fortnight,
    then a month, before the bank tops it up: the creative editor heard "prune" and "smallest prime" in Who Said That?
    at the 2026-11-16 rehearsal, where four of the week's lines were all it found ("find six real quotes")."""
    playing = {m for t in ts for m in t["members"]}
    today = date.fromisoformat(world.last_date)
    lines = []
    for back in QUOTE_REACH:
        since = (today - timedelta(days=back)).isoformat()
        lines = []
        for p in world.people:
            if p.name in playing:
                continue
            words = {w.lower() for w in re.findall(r"[A-Za-z']+", p.name) if len(w) > 2}
            mine = [(m, said) for m in p.memories if m.get("date", "") >= since and m.get("line")
                    and not words & {w.lower() for w in re.findall(r"[A-Za-z]+", m["line"])}
                    and (said := _finished(m["line"]))]
            if mine:
                m, said = mine[-1]
                said += "" if said.endswith(("!", "?")) else "."
                level = 1 if p.kind == "official" else 2 if len(p.memories) > 1 else 3
                when = date.fromisoformat(m["date"])
                day = when.strftime("%A") if (today - when).days < 7 else f"{when:%A} {when.day} {when:%B}"
                lines.append(Question(question=f"Who said this on {m['show']} on {day}: \"{said}\"",
                                      answer=(f"{p.name}, {p.role}" if p.role and p.role != "resident" else p.name)[:80],
                                      difficulty=level))
        if len(lines) >= PER_ROUND:
            break
    rng = random.Random(f"wits-quotes-{world.last_date}")
    picked = rng.sample(lines, min(PER_ROUND, len(lines)))
    names = [q.answer.split(",")[0] for q in lines]
    for q in picked:                 # the wrong guesses are other people heard this week
        others = [n for n in names if n != q.answer.split(",")[0]]
        q.wrong = rng.sample(others, min(2, len(others)))
    used = {q.question for k in ("general", "news", "potluck") for q in getattr(booking, k)}
    spare = [q for q in BANK if q.question not in used]
    return picked + rng.sample(spare, PER_ROUND - len(picked))


def _record(world: World, ts: list[dict], booking: QuizBooking | None) -> dict:
    stand_in = booking is None
    booking = booking or _stand_in(world)
    rounds, final, tie = _play(booking, ts, f"wits-play-{world.last_date}-{ts[0]['pub']}-{ts[1]['pub']}",
                               _quotes(world, ts, booking))
    # The booked tiebreak, asked or not: "tiebreak" is None when it wasn't needed, and the creative editor, shown
    # only that, told the planner twice to book one it had booked (2026-11-24, 2026-12-04).
    entry = {"date": world.last_date, "venue": ts[0]["name"], "teams": ts, "rounds": rounds, "tiebreak": tie,
             "booked_tiebreak": {"q": booking.tiebreak.question, "a": booking.tiebreak.answer,
                                 "unit": booking.tiebreak.unit},
             "final": final, "winner": 0 if final[0] > final[1] else 1, "stand_in": stand_in}
    _cast(world, ts)
    with world.lock:
        world.quizzes = [q for q in world.quizzes if q.get("date") != world.last_date] + [entry]
        world.quizzes = world.quizzes[-30:]
    log.info("quiz: tonight %s %d, %s %d%s%s", ts[0]["name"], final[0], ts[1]["name"], final[1],
             " (after the tiebreak)" if tie else "", " (stand-in)" if stand_in else "")
    return entry


def booked(world: World) -> dict:
    """Tonight's quiz; the first item to need it books it, if idle time hasn't."""
    return tonight(world) or commission(world)


def seats(world: World) -> list[str]:
    q = booked(world)
    return [*q["teams"][0]["members"], *q["teams"][1]["members"]]


def darts_round(world: World, brief: str) -> dict | None:
    """The darts round, if this item's brief is it."""
    m = re.search(r"\{r([1-9])\}", brief or "")      # every round: at [1-5] the doubles (round 7) went unchecked
    q = tonight(world)
    r = q["rounds"][int(m.group(1)) - 1] if m and q else None
    return r if r and r["kind"] in DARTS_ROUNDS else None


# A title that says who took a round, or who leads. Three of the ten round titles of 2026-11-16 and 24 named the wrong
# pub: "Round two on the coast goes to The Crown at Saltby" (4-4), "Pot Luck round goes to The Crown at Saltby" (The
# Ferryman's, 6-4), "Who Said That: The Anchor and Bell Edge Round Five" (The Lugger's, 4-3; the Anchor led 18-16).
_LEADS = re.compile(r"\b(leads?|leading|ahead|in front|on top|tops?|clear|pull away|pulls? away|stretch|stretches)\b")
_TAKES = re.compile(r"\b(goes to|go to|edges?|edged|wins?|won|takes?|took|claims?|claimed|snatch(es)?|snatched|"
                    r"steals?|stole|grabs?|grabbed|sweeps?|swept|scoops?|scooped|seals?|sealed|clinch(es)?|clinched|"
                    r"beats?|bests?|nicks?|nicked)\b")


def _pub(name: str) -> str:
    """How a title names a pub: "The Crown at Saltby" as "crown", "The Anchor and Bell" as "anchor and bell"."""
    return name.lower().removeprefix("the ").split(" at ")[0]


def _ahead(s: list[int]) -> int | None:
    return None if s[0] == s[1] else (0 if s[0] > s[1] else 1)


def mend_title(seg, script, world: World) -> str | None:
    """Put right a round's or the result's title that gives a round, the lead or the quiz to the wrong pub (or to one
    pub when it was level): the code knows each round's points, so it says it rather than ask again and risk the
    round. The title it had, if it was changed."""
    q, title = tonight(world), getattr(script, "headline", "") or ""
    m = re.search(r"\{r([1-9])\}", seg.brief or "")
    if not q or not q.get("rounds") or not (m or "{close}" in (seg.brief or "")):
        return None
    said = title.lower()
    named = [i for i, t in enumerate(q["teams"]) if _pub(t["name"]) in said]
    leads, takes = bool(_LEADS.search(said)), bool(_TAKES.search(said) or (len(named) == 1 and re.search(
        rf"\bto (the )?{re.escape(_pub(q['teams'][named[0]]['name']))}", said)))
    if len(named) != 1 or not (leads or takes):
        return None
    names = [t["name"] for t in q["teams"]]
    if m:
        n = int(m.group(1)) - 1
        before = q["rounds"][n - 1]["scores_after"] if n else [0, 0]
        after = q["rounds"][n]["scores_after"]
        got = [after[0] - before[0], after[1] - before[1]]
        word = oche.words(n + 1)
        if leads:
            want, s = _ahead(after), after
            fixed = (f"{names[want]} lead after round {word}, {oche.words(max(s))} to {oche.words(min(s))}"
                     if want is not None else f"All square after round {word}, {oche.words(s[0])} each")
        else:
            want, s = _ahead(got), got
            fixed = (f"Round {word} to {names[want]}, {oche.words(max(s))} points to {oche.words(min(s))}"
                     if want is not None else f"Round {word} shared, {oche.words(s[0])} points each")
    else:
        s = q["final"]
        want = _ahead(s)
        fixed = (f"{names[want]} win Wexley Wits, {oche.words(max(s))} to {oche.words(min(s))}"
                 if want is not None else f"Wexley Wits ends level, {oche.words(s[0])} each")
    if named[0] == want:
        return None
    script.headline = fixed[0].upper() + fixed[1:]
    log.info("wits: title %r gave it to the wrong pub; now %r", title, script.headline)
    return title


def check(seg, script, world: World) -> None:
    """A title that gives a round, the lead or the quiz to the wrong pub is put right in code (mend_title). A darts
    round's script must call every dart, in order, each in a line of Clive's (oche.calls_in). One that misses a call
    is asked for once more, told the first one missing, before the code's own round stands in."""
    mend_title(seg, script, world)
    r = darts_round(world, seg.brief)
    if not r:
        return
    found = oche.calls_found(script.lines, r["throws"])
    if (k := next((k for k, f in enumerate(found) if f is None), None)) is not None:
        d = r["throws"][k]
        n = sum(t["who"] == d["who"] for t in r["throws"][:k]) + 1
        raise llm.AskAgain(f"every dart is called, in order, by a line of Clive's that starts with its call word for "
                           f"word, after he names who is throwing; {d['who']}'s dart {n} (\"{d['call']}\") wasn't")


def after(seg, world: World) -> None:
    """Tie each dart to the line that calls it, for the window (oche.overlay), and the score to the line where
    Clive reads it, for the set's scoreboard (wits.draw_board)."""
    seg.work.pop("darts", None)
    r = darts_round(world, seg.brief)
    found = oche.calls_in(seg.lines, r["throws"]) if r else None
    if found:
        seg.work["darts"] = sorted(({**d, "line": i} for d, i in zip(r["throws"], found)), key=lambda d: d["line"])
    seg.work.pop("board", None)
    if b := board(seg, world):
        seg.work["board"] = b


_NOUGHT = ("0", "zero", "nil", "nothing", "none", "no points", "nought")


def _read_out(lines, score: list[int], host: str = "mag_b") -> int:
    """The line where the quizmaster reads this score out: the last of his closing three lines to give both
    figures, in words or digits; his last line if none does (he read it another way: "six points each")."""
    hosts = [i for i, l in enumerate(lines) if l.speaker == host]
    if not hosts:
        return max(0, len(lines) - 1)
    for i in reversed(hosts[-3:]):
        said = " " + " ".join(re.sub(r"[^a-z0-9 ]", " ", lines[i].text.lower().replace("-", " ")).split()) + " "
        forms = [(str(n), oche.words(n).replace("-", " ")) if n else _NOUGHT for n in score]
        if all(any(f" {f} " in said for f in fs) for fs in forms):
            return i
    return hosts[-1]


def _key(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", text.lower()).split()[:5])


def _answers(lines, r: dict, before: list[int], host: str = "mag_b") -> list[list]:
    """[line, score] for each answer of a question round that scores: the score goes up on Clive's next line
    after it, his verdict, so the board is never ahead of him. Each question is looked for after the last (by its
    own words, where Clive asks it as written: Who Said That is put in his), then its answerer's line, and the
    other team's when it is offered over. Stops at the first answer it cannot place: the read-out at the end of
    the round puts the board right whatever was missed."""
    score, out, pos = list(before), [], 0
    qs = r.get("questions") or []

    def said_by(name: str, end: int | None = None) -> int | None:
        return next((i for i in range(pos, len(lines) if end is None else end)
                     if lines[i].speaker == "guest" and getattr(lines[i], "guest_name", None) == name), None)

    def asked_at(x: dict) -> int | None:
        return next((i for i in range(pos, len(lines)) if lines[i].speaker == host and _key(x["q"])
                     and _key(x["q"]) in " ".join(re.sub(r"[^a-z0-9 ]", " ", lines[i].text.lower()).split())), None)

    for n, x in enumerate(qs):
        asked = asked_at(x)
        if asked is not None:
            pos = asked + 1
        a = said_by(x["who"])
        if a is None:
            break
        pos = a + 1
        if x["right"]:
            team, points = x["to"], OWN_POINTS
        else:
            # The other team's go comes before the next question: one not taken up, and its player's answer to the
            # next question was read as the bonus, and the board stopped there (the code's own round, 2026-11-19).
            nxt = asked_at(qs[n + 1]) if n + 1 < len(qs) else None
            b = said_by(x["bonus_who"], nxt) if x.get("bonus_who") else None
            if b is not None:
                a, pos = b, b + 1
            if not x.get("stolen"):
                continue                                     # nobody scores
            if b is None:
                break
            team, points = 1 - x["to"], BONUS_POINTS
        verdict = next((i for i in range(a + 1, len(lines)) if lines[i].speaker == host), None)
        if verdict is None:
            break
        score[team] += points
        out.append([verdict, list(score)])
    return out


def board(seg, world: World) -> dict | None:
    """What the set's scoreboard shows during this item: the score it comes in with ("start") and each change
    ("steps": [line, score], in order). In a question round the score goes up answer by answer, on Clive's verdict
    (the user, 2026-11-14: it first changed only at the end of the round); the darts rounds' points go up as he
    reads the totals. The last step is always the score as Clive reads it out, so the board ends every round right.
    An item with no round (the opening, the chats) keeps the score it came in with."""
    q = tonight(world)
    if not q or not q.get("rounds"):
        return None
    brief = seg.brief or ""
    last = q["rounds"][-1]["scores_after"]
    steps: list[list] = []
    m = re.search(r"\{r([1-9])\}", brief)
    if m and int(m.group(1)) <= len(q["rounds"]):
        n = int(m.group(1)) - 1
        before, now = (q["rounds"][n - 1]["scores_after"] if n else [0, 0]), q["rounds"][n]["scores_after"]
        if q["rounds"][n]["kind"] not in DARTS_ROUNDS:
            steps = _answers(seg.lines, q["rounds"][n], before)
    elif "{open}" in brief:
        before = now = [0, 0]
    elif "{close}" in brief:
        before, now = last, q["final"]
    else:
        before = now = last                                  # the chats: the rounds are over
    before, now = list(before), list(now)
    read = _read_out(seg.lines, now)
    steps = [s for s in steps if s[0] <= read]               # nothing after the read-out: that is the round's score
    if (steps[-1][1] if steps else before) != now:
        steps.append([read, now])
    return {"teams": [t["name"] for t in q["teams"]], "start": before, "steps": steps}


def view(seg, v, line_idx: int) -> None:
    """player.VIEW_HOOKS: the scoreboard at this line; lit on the line where the score has just gone up."""
    b = seg.work.get("board")
    if not b or "steps" not in b:
        return
    now, lit = b["start"], False
    for line, score in b["steps"]:
        if line <= line_idx:
            now, lit = score, line == line_idx
    v.scene = {"board": now, "teams": b["teams"], "lit": lit}


def caption(world: World, name: str) -> str | None:
    q = tonight(world)
    for t in (q or {}).get("teams", []):
        if name in t["members"]:
            return f"{t['name']}{', captain' if name == t['members'][0] else ''}"
    return None


def _team(q: dict, i: int) -> str:
    t = q["teams"][i]
    return f"{t['name'].upper()} ({' and '.join(t['members'])}, {t['members'][0]} the captain)"


def _score(q: dict, s: list[int]) -> str:
    return f"{q['teams'][0]['name']} {s[0]}, {q['teams'][1]['name']} {s[1]}"


def _round(q: dict, n: int) -> str:
    r = q["rounds"][n]
    if r["kind"] in DARTS_ROUNDS:
        return oche.brief(q, r, n, _score(q, r["scores_after"]))
    rows = []
    for i, x in enumerate(r["questions"]):
        team, other = q["teams"][x["to"]]["name"], q["teams"][1 - x["to"]]["name"]
        row = f"{i + 1}. To {team.upper()}: \"{x['q']}\" (the answer: {x['a']}). {x['who']} answers: "
        wrong = x.get("wrong") or []
        first = f"WRONG, saying \"{wrong[0]}\"" if wrong else "WRONG (a wrong answer a pub regular might give)"
        second = (f"WRONG too, saying \"{wrong[1]}\"" if len(wrong) > 1 else
                  "WRONG too, with a DIFFERENT wrong answer from the first team's")
        if x["right"]:
            row += f"RIGHT, {OWN_POINTS} points."
        else:
            row += (f"{first}; Clive offers it over to {other}, and {x['bonus_who']} answers: "
                    + (f"RIGHT, a bonus point." if x["stolen"] else f"{second}; Clive gives the answer."))
        rows.append(row)
    how = ("Clive puts each line in his own words, as something someone said on channel 7 this week (never "
           "saying who: that is the question), and asks who said it" if r["kind"] == "quotes"
           else "Clive asks these in this order, word for word")
    return (f"ROUND {n + 1}: {r['title'].upper()}. {how}, and each goes exactly as given:\n" + "\n".join(rows)
            + f"\nTHE SCORE AFTER ROUND {n + 1}, for Clive to read out: {_score(q, r['scores_after'])}.")


def brief_for(world: World, brief: str) -> str:
    """An item's brief with its part of the quiz in full: "{r2}" becomes round two, "{close}" the result."""
    q = booked(world)

    def part(m: re.Match) -> str:
        k = m.group(1)
        if k == "open":
            return (f"tonight's quiz, at {q['venue']}: {_team(q, 0)}, at home, against {_team(q, 1)}. "
                    f"{oche.words(len(ROUNDS)).capitalize()} rounds: {', '.join(t for _, t in ROUNDS)}; "
                    f"{OWN_POINTS} points for a question of your own, {BONUS_POINTS} for a bonus when it's offered "
                    f"over, and {oche.POINTS} for the pair with the higher total at the darts")
        if k.startswith("r"):
            return _round(q, int(k[1]) - 1)
        if k.startswith("chat"):
            return _team(q, int(k[4]) - 1)
        before = q["rounds"][-1]["scores_after"]
        out = f"after all {oche.words(len(ROUNDS))} rounds: {_score(q, before)}. "
        if q["tiebreak"]:
            t = q["tiebreak"]
            unit = f" {t['unit']}" if t["unit"] else ""
            out += (f"LEVEL, so THE TIEBREAK: Clive asks \"{t['q']}\"; nearest wins. "
                    f"{q['teams'][0]['members'][0]} says {t['guesses'][0]}{unit}, "
                    f"{q['teams'][1]['members'][0]} says {t['guesses'][1]}{unit}; the answer is {t['a']}{unit}, "
                    f"so {q['teams'][t['winner']]['name']} take it. ")
        w = q["teams"][q["winner"]]["name"]
        return out + f"THE FINAL SCORE, for Clive to read out: {_score(q, q['final'])}. {w} win."
    return TOKEN.sub(part, brief)


def for_prompt(world: World) -> str:
    """The quiz for every item: the teams, the venue, and what has happened so far tonight."""
    q = booked(world)
    with world.lock:
        aired = [e for e in world.archive if e["date"] == world.last_date and e.get("show") == SHOW
                 and e["type"] != SegmentType.ad_break.value]
    done = ("\nSO FAR TONIGHT (don't do these again):\n" + "\n".join(
        f"  - {e['type'].replace('_', ' ')}: {e['headline']}" for e in aired)) if aired else ""
    return (f"THE QUIZ: Wexley Wits, live from {q['venue']}, a darts pub in the "
            f"{darts.LEAGUE}. THE TEAMS (each contestant speaks as speaker \"guest\" with guest_name their exact "
            f"name): {_team(q, 0)}, at home; {_team(q, 1)}. The questions, who answers, right or wrong, and the "
            f"scores are fixed: keep to them exactly.{done}")


# The stand-in's general rounds: well-known, settled answers.
BANK = [
    Question(question="What is the capital city of Australia?", answer="Canberra", difficulty=2),
    Question(question="How many sides does a hexagon have?", answer="six", difficulty=1),
    Question(question="Which planet is known as the Red Planet?", answer="Mars", difficulty=1),
    Question(question="What is the chemical symbol for gold?", answer="Au", difficulty=2),
    Question(question="Who wrote Pride and Prejudice?", answer="Jane Austen", difficulty=2),
    Question(question="What is the largest ocean on Earth?", answer="the Pacific", difficulty=1),
    Question(question="How many players are there in a rugby union side?", answer="fifteen", difficulty=2),
    Question(question="In darts, what is the highest checkout with three darts?", answer="170", difficulty=2),
    Question(question="What is the longest river in the United Kingdom?", answer="the Severn", difficulty=2),
    Question(question="How many pints are there in a gallon?", answer="eight", difficulty=2),
    Question(question="Which element has the chemical symbol Fe?", answer="iron", difficulty=2),
    Question(question="In what year was the Battle of Hastings?", answer="1066", difficulty=1),
    Question(question="Who painted the Mona Lisa?", answer="Leonardo da Vinci", difficulty=1),
    Question(question="What is the smallest prime number?", answer="two", difficulty=2),
    Question(question="Which sea creature has three hearts?", answer="the octopus", difficulty=3),
    Question(question="How many minutes are there in a full day?", answer="1,440", difficulty=3),
    Question(question="What is a baby kangaroo called?", answer="a joey", difficulty=1),
    Question(question="How many legs does a spider have?", answer="eight", difficulty=1),
    Question(question="Which vegetable is the main ingredient of a traditional borscht?", answer="beetroot",
             difficulty=2),
    Question(question="What is the front of a ship called?", answer="the bow", difficulty=1),
    Question(question="In cricket, how many balls are there in an over?", answer="six", difficulty=1),
    Question(question="What is the largest mammal in the world?", answer="the blue whale", difficulty=1),
    Question(question="Which fruit is a prune when it is dried?", answer="the plum", difficulty=2),
    Question(question="What colour is the black box on an aeroplane?", answer="orange", difficulty=3),
    Question(question="How many strings does a standard violin have?", answer="four", difficulty=2),
    Question(question="Which gas do plants take in from the air?", answer="carbon dioxide", difficulty=2),
]
