"""The town's lore: Port Wexley's past, as a bank of one-line facts the programmes draw on.

The seed is newsroom/lore.toml, written to agree with the town's canon and approved by the user on 2026-12-05 (Wexley
Wits' local round had two facts from before the station to ask about, and went round the clubs and the landmarks).
The bank grows as the town goes on (the user, the same day), kept in the world (`World.lore`):

- **from the documentaries**: the background a documentary established from before the station's year (its
  timeline's entries that aren't on record), when it is made: it is canon from then, and the desk already sees it;
- **from the week**: once a week, with the annals, one back-office call reads the week's pages and keeps at most
  WEEKLY facts worth remembering years on: a first, a record, a tradition begun, a story's ending. Never a story
  still running, nothing still to come, nothing private.

Each addition is dated and says where it came from; `python -m newsroom.lore` lists the bank, and `--drop N` takes an
addition out (refused while a station holds the town). Wexley Wits' local round and High Water's Harbourmaster's
round draw a handful each night (`draw`).
"""
from __future__ import annotations

import logging
import random
import re
import sys
import tomllib
from datetime import date, timedelta
from pathlib import Path

from pydantic import BaseModel, Field

from . import llm
from .config import CONFIG
from .world import World

log = logging.getLogger(__name__)

SEED = Path(__file__).with_name("lore.toml")
WEEKLY = 3                         # facts a week's pass may keep
EVERY_DAYS = 7
KEPT = 400                         # additions kept, the oldest dropped first past this
TASK = "lore" if "lore" in CONFIG.llm.routes else "story_desk"


def seed() -> list[dict]:
    """The approved seed, as {year, fact, source: "seed"}."""
    try:
        rows = tomllib.loads(SEED.read_text(encoding="utf-8")).get("lore", [])
    except (OSError, tomllib.TOMLDecodeError):
        log.exception("lore: the seed can't be read")
        return []
    return [{"year": str(r.get("year", "")), "fact": r["fact"].strip(), "source": "seed"} for r in rows if r.get("fact")]


def facts(world: World) -> list[dict]:
    """The whole bank: the seed, then what the town has added."""
    with world.lock:
        return seed() + [dict(f) for f in world.lore]


def _key(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9']+", text.lower())[:8])


_STOP = frozenset("the a an and of to in on at for with its it is was were be by from as that this their they up "
                  "into out over has had have".split())
SAME_ANY_YEAR = 0.6                # of a new fact's words in one already kept: the same fact
SAME_YEAR = 0.4                    # ... when the two are of the same year (the founding told another way)


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z']+", text.lower()) if len(w) > 3 and w not in _STOP}


def known(fact: str, year: str, bank: list[dict]) -> bool:
    """The bank has this fact already: its first eight words, or most of its words in one fact (fewer if the same
    year). It catches a documentary's paraphrase of the seed's founding, and a week's pass contradicting the seed."""
    new, key = _words(fact), _key(fact)
    for f in bank:
        if _key(f["fact"]) == key:
            return True
        if not new:
            continue
        share = len(new & _words(f["fact"])) / len(new)
        if share >= (SAME_YEAR if year and f.get("year") == year else SAME_ANY_YEAR):
            return True
    return False


def line(f: dict) -> str:
    return f"{f['year']}: {f['fact']}" if f.get("year") else f["fact"]


def draw(world: World, n: int, salt: str = "") -> list[str]:
    """`n` facts for tonight, a draw seeded on the date (and `salt`, so two programmes draw differently)."""
    bank = facts(world)
    rng = random.Random(f"lore-{world.last_date}-{salt}")
    return [line(f) for f in rng.sample(bank, min(n, len(bank)))]


def add(world: World, fact: str, year: str, source: str) -> bool:
    """Keep one more fact, unless the bank has it already (its first eight words). True if kept."""
    fact = re.sub(r"^(?:in|by)\s+(?:\w+\s+)?\d{4},?\s+", "", fact.strip(), flags=re.I)   # "In 2026, ..." beside its year
    fact = fact[:1].upper() + fact[1:]
    if len(fact) < 12:
        return False
    if known(fact, year.strip(), facts(world)):
        return False
    with world.lock:
        world.lore.append({"year": year.strip(), "fact": fact[:200], "added": world.last_date, "source": source})
        world.lore = world.lore[-KEPT:]
    log.info("lore: kept from %s: %s", source, line({"year": year, "fact": fact})[:160])
    return True


ON_AIR_YEAR = "2026"               # the town's first broadcast (October 2026): from then on, it is the news, not lore
_ABOUT_ITSELF = re.compile(r"\b(?:documentar\w*|archive|briefing|framing|corroborat\w*|on record|thread)\b", re.I)


def from_documentary(world: World, entry: dict) -> int:
    """The background a documentary established from before the town came on air: kept as lore. The count kept.
    Not an entry about the documentary or the archive itself ("the documentary's framing dates ..."), and not one
    the bank has already (every documentary restates the founding)."""
    kept = 0
    for e in entry.get("timeline", []):
        when = re.search(r"(?<!\d)(\d{4})(?!\d)", e.get("date") or "")     # "1871", "about 1871", "14 March 1871"
        if e.get("on_record") or not when or when.group(1) >= ON_AIR_YEAR or _ABOUT_ITSELF.search(e.get("event", "")):
            continue
        event = re.sub(r"^(?:background|context|history)\s*:\s*", "", e.get("event", ""), flags=re.I).strip()
        event = re.sub(r"\s*(?:Background only|per the town history)[^.]*\.?\s*$", "", event, flags=re.I).strip()
        kept += add(world, event, when.group(1), f"documentary {entry.get('date', '')}: {entry.get('title', '')}"[:120])
    return kept


# ------------------------------------------------------------------ the weekly pass

class Find(BaseModel):
    year: str = Field(max_length=4, description="the year it belongs to")
    fact: str = Field(min_length=12, max_length=180, description="one sentence, as the town would remember it")


class Finds(BaseModel):
    """What the week leaves the town's lore (newsroom/lore.py)."""
    facts: list[Find] = Field(default_factory=list, max_length=WEEKLY)


_SYSTEM = f"""\
You keep the lore of the FICTIONAL town of Port Wexley: one-line facts about its past that a pub quiz could ask about
years from now. Read THE WEEK below (the stories the station covered, day by day, and how each stood) and keep at most
{WEEKLY} things the town will still talk about in ten years: a first, a record, a tradition begun, something built,
opened or lost, a long story's end. The test: would a pub quiz ask it in 2036? One sentence each, in the past tense,
the place and the thing named so it stands on its own; the year goes in "year", not in the sentence.
Not: a story still running, anything planned or still to come, a vote or a promise not yet settled, a routine
sign-off, trial, inspection, meeting or sale, sport results in general (a record or a first only), the weather, or
anything private about a person. Nothing already in THE LORE. None is the usual answer: most weeks leave nothing.
Return ONLY JSON."""


def due(world: World) -> bool:
    """A week since the last pass, and a page of the annals in that week."""
    if world.lore_grown and (date.fromisoformat(world.last_date) - date.fromisoformat(world.lore_grown)).days < EVERY_DAYS:
        return False
    return bool(_week(world))


def _week(world: World) -> list[dict]:
    from . import annals

    today = date.fromisoformat(world.last_date)
    return [p for p in annals.span(today - timedelta(days=EVERY_DAYS), today - timedelta(days=1)) if p.get("stories")]


def _week_text(pages: list[dict]) -> str:
    rows = []
    for p in pages:
        rows.append(f"{p.get('weekday', '')} {p['date']}:")
        for s in p.get("stories", []):
            rows.append(f"  - {s['title']} ({s.get('phase', '')}): {s.get('status', '')[:200]}")
    return "\n".join(rows)


def grow(world: World) -> int:
    """The weekly pass: one call; what it keeps. The day is marked done whatever the model says, so a failure
    waits a week rather than trying at every idle moment."""
    pages = _week(world)
    with world.lock:
        world.lore_grown = world.last_date
    if not pages:
        return 0
    user = (f"THE WEEK, to {world.last_date}:\n{_week_text(pages)}\n\nTHE LORE (already kept):\n"
            + "\n".join(f"  - {line(f)}" for f in facts(world)))
    try:
        got = llm.complete_json(TASK, Finds, _SYSTEM, user)
    except llm.LLMError as e:
        log.warning("lore: no weekly pass (%s)", e)
        return 0
    kept = sum(add(world, f.fact, f.year, f"the week to {world.last_date}") for f in got.facts[:WEEKLY])
    log.info("lore: the week to %s kept %d of %d", world.last_date, kept, len(got.facts))
    return kept


# ------------------------------------------------------------------ the command line

def main(argv: list[str] | None = None) -> int:
    """python -m newsroom.lore [--world PATH] [--drop N]: the bank, the town's additions numbered; --drop takes one
    out (refused while a station holds the town)."""
    import argparse

    from . import townlock, world as world_mod

    ap = argparse.ArgumentParser(prog="python -m newsroom.lore")
    ap.add_argument("--world", type=Path, default=CONFIG.paths.world)
    ap.add_argument("--drop", type=int, help="the number of a town's addition to take out")
    a = ap.parse_args(argv)
    if a.drop is not None:
        try:
            townlock.claim(a.world, "lore --drop", wait_s=0)
        except townlock.TownTaken as e:
            print(e)
            return 3
    import json

    # Read the named file itself: world.load keeps one town a process, which needn't be this one.
    w = world_mod._from_dict(json.loads(a.world.read_text(encoding="utf-8")))
    if a.drop is not None:
        if not 1 <= a.drop <= len(w.lore):
            print(f"no addition {a.drop}: there are {len(w.lore)}")
            return 2
        gone = w.lore.pop(a.drop - 1)
        world_mod.save(w, a.world)
        print(f"dropped: {line(gone)}")
        return 0
    s = seed()
    print(f"THE SEED ({SEED.name}, {len(s)} facts)")
    for f in s:
        print(f"  {line(f)}")
    print(f"\nTHE TOWN'S ADDITIONS ({len(w.lore)}; the last weekly pass: {w.lore_grown or 'none yet'})")
    for i, f in enumerate(w.lore, 1):
        print(f"  {i:>3}. {line(f)}  [{f.get('added', '')}, {f.get('source', '')}]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
