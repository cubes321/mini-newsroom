"""Local adverts: an evergreen pool of voiced ads that covers the gaps.

When the next segment isn't ready (the model is slow, a script failed and is
being retried), the player airs an advert from this pool instead of a bare
filler card. Those adverts sit outside the rundown, like specials: no slot
number, nothing for the producer to plan around. The light shows also have
planned breaks in their running orders (`ad_break` items): as one comes on
air, the player fills it with BREAK_ADS adverts from the same pool, joined
into one segment.

The pool lives in data/ads (one JSON per ad, a WAV per line) and outlasts the
day-keyed segment cache. It is never empty for long: a hand-written set of
SEEDS is voiced on the worker's first idle ticks, whatever the buffer and
whether or not a model is available. In idle time, when the live buffer is
healthy, the model writes a new one every `[adverts] make_every_s`, up to
`pool_size` (the oldest model-written ones go first). What it advertises is chosen in code from the town's
business directory (directory.py): mostly a business we know, with a fresh advert, now and then a new one.

An owner who speaks in their own advert joins the town's cast, so their voice
and look are the same wherever they turn up next.

    python -m newsroom.adverts            # list the pool
    python -m newsroom.adverts --make     # write and voice one now (uses the model)
    python -m newsroom.adverts --make --known   # ... for a business the directory knows (--new: invent one)
"""
from __future__ import annotations

from collections.abc import Collection
import logging
import os
import random
import threading
import time
import zlib
from datetime import date
from pathlib import Path

from pydantic import BaseModel

from . import directory, llm, safety, tts
from .config import CONFIG
from .locations import locations_for_prompt
from .models import AdLine, AdvertScript, Line, Segment, SegmentState, SegmentType, VisualCue
from .world import World

log = logging.getLogger(__name__)

# Voiceovers come from the guest voices (every Kokoro voice on disk is in use), a different
# one per advert, as local adverts often are. Never the owner's own voice.
VO_VOICES = ["bm_lewis", "af_nicole", "bm_daniel", "af_kore", "bf_emma", "am_puck"]
MAX_S = 32.0                         # a model-written advert voiced longer than this is dropped
BREAK_ADS = 2                        # adverts in a planned break (about a minute), the fewest
BREAK_S_PER_AD = 30.0                # a break planned longer takes one more advert for each of these (High Water's two-
                                     # minute breaks, 2026-11-19: four); a minute's break is still two
LONG_BREAK_S = 100.0                 # a break planned this long or longer is filled to its seconds (_fill): the film's
OVER_S = 10.0                        # an advert may take it this far past its target
MIN_LEFT_S = 10.0                    # and with less than this left, it's full
MAX_BREAK_ADS = 14
COLOURS = [(200, 60, 60), (40, 130, 150), (210, 150, 40), (90, 140, 70), (130, 70, 150), (220, 110, 50),
           (50, 90, 160), (170, 60, 110)]


def _ad(business, tagline, where, backdrop, lines, owner=None, role=None, gender=None) -> AdvertScript:
    return AdvertScript(business=business, tagline=tagline, where=where, backdrop=backdrop, owner_name=owner,
                        owner_role=role, owner_gender=gender,
                        lines=[AdLine(speaker=s, text=t) for s, t in lines])


# The hand-written set: always on hand, with or without a model.
SEEDS: dict[str, AdvertScript] = {
    "seed_bakery": _ad(
        "Ramachandran's Bakery", "Baked before the boats go out", "Harrow Street market, from six", "market_shed",
        [("voiceover", "Up before the gulls, every morning, at Harrow Street market."),
         ("owner", "Mackerel pasties, proper sourdough, and a treacle tart I name after whatever's in the news. "
                   "This week it's the Thirteen O'Clock Tart."),
         ("voiceover", "Ramachandran's Bakery. Baked before the boats go out.")],
        "Dev Ramachandran", "baker, Harrow Street market", "m"),
    "seed_ferry": _ad(
        "The Saltby Foot Ferry", "Across the Grey in eight minutes", "Harbour steps, half-hourly from seven",
        "estuary",
        [("voiceover", "Why drive the long way round the estuary?"),
         ("voiceover", "The Saltby foot ferry crosses the Grey every half hour from seven in the morning, tides "
                       "permitting, and the last ferry leaves at a quarter past eleven."),
         ("voiceover", "Dogs, bikes and shopping welcome. The Saltby Foot Ferry. Across the Grey in eight minutes.")]),
    "seed_ghosts": _ad(
        "Pell's Cannery Ghost Tours", "Bring a torch. Bring a friend.", "The old cannery, nightly at eight", "cannery",
        [("voiceover", "Port Wexley's old cannery has stood empty since nineteen eighty-one."),
         ("owner", "Empty? Not quite. Join me after dark and I'll introduce you to the night foreman "
                   "who never clocked off."),
         ("voiceover", "Pell's Cannery Ghost Tours, nightly at eight. Bring a torch. Bring a friend.")],
        "Gordon Pell", "ghost tour guide, the old cannery", "m"),
    "seed_market": _ad(
        "Harrow Street Market", "Fresh off the boat, the farm and the oven", "Harrow Street, Saturdays from eight",
        "market",
        [("voiceover", "Crab from the Greymouth Maid. Cheese from Saltby. Honey from the hives above Wexley Woods."),
         ("voiceover", "Every Saturday from eight, Harrow Street fills with stalls, and you won't find any of it "
                       "in a supermarket."),
         ("voiceover", "Harrow Street Market. Fresh off the boat, the farm and the oven.")]),
    "seed_football": _ad(
        "Tidewater Town FC", "Come on you Tides!", "Tidewater Stadium, Saturday at three", "stadium",
        [("voiceover", "This Saturday at Tidewater Stadium: the Tides take on Saltby Rovers in the Greymouth "
                       "Coast derby."),
         ("voiceover", "Kick-off three o'clock. Adults six pounds, under-sixteens free, and the pies are "
                       "Ramachandran's."),
         ("voiceover", "Tidewater Town Football Club. Come on you Tides!")]),
    "seed_hardware": _ad(
        "Fowle & Sons Hardware", "If it's broken, we've got the bit", "The high street, by the post office",
        "main_street",
        [("owner", "Dripping tap? Wobbly gate? Gutter full of gull? I've seen it, I've fixed it, and I've got the bit."),
         ("voiceover", "Fowle and Sons Hardware, on the high street since nineteen fifty-four. Nails by the "
                       "handful, advice for free."),
         ("owner", "If it's broken, we've got the bit.")],
        "Jasper Fowle", "owner, Fowle & Sons Hardware", "m"),
    "seed_taxis": _ad(
        "Okonkwo's Taxis", "Missed the last ferry? We haven't.", "Ring Port Wexley four-four-one",
        "residential_street",
        [("voiceover", "Missed the last ferry? Stranded on the wrong side of the estuary?"),
         ("owner", "Don't worry. I'll have you home before your tea's gone cold. Saltby, the station, the "
                   "lighthouse, anywhere."),
         ("voiceover", "Okonkwo's Taxis. Missed the last ferry? We haven't.")],
        "Kenji Okonkwo", "taxi driver, Okonkwo's Taxis", "m"),
    "seed_cafe": _ad(
        "The Lighthouse Café", "Tea with the best view on the coast", "Greymouth Point, daily from ten", "lighthouse",
        [("voiceover", "At the end of Greymouth Point, under the lighthouse, there's a café with a view all the "
                       "way to Saltby."),
         ("owner", "Scones warm from the oven, crab sandwiches, and a pot of tea big enough for two walkers "
                   "and a dog."),
         ("voiceover", "The Lighthouse Café. Tea with the best view on the coast.")],
        "Nuala Brennan", "owner, the Lighthouse Café", "f"),
}


class Advert(BaseModel):
    id: str
    script: AdvertScript
    seed: bool = False
    made: str = ""                       # the date it was written
    made_ts: float = 0.0                 # and when: the pool drops the oldest first, not the lowest id of the day
    voice: str = ""                      # the voiceover's Kokoro voice
    segment: Segment


# ------------------------------------------------------------------- the pool


RETIRE_S = 3600.0      # a dropped advert's audio outlives any ad break already in the buffer


class AdPool:
    """The voiced adverts on disk. The player picks from it on the main thread; the worker
    adds to it on its own, so everything goes through one lock."""

    def __init__(self, folder: Path) -> None:
        self.dir = folder
        self._lock = threading.Lock()
        self._ads: dict[str, Advert] = {}
        self._aired: dict[str, float] = {}           # this run's airings: id -> when
        self._stamp = 0.0                            # the last airing's: each later than it, however quick
        self._last_business = ""
        self._rng = random.Random()
        self.load()

    def load(self) -> None:
        ads = {}
        for meta in sorted(self.dir.glob("*.json")) if self.dir.exists() else []:
            try:
                ad = Advert.model_validate_json(meta.read_text(encoding="utf-8"))
            except Exception as e:  # noqa: BLE001
                log.warning("advert %s unreadable (%s); skipping", meta.name, e)
                continue
            if all(l.wav_path and Path(l.wav_path).exists() for l in ad.segment.lines):
                ads[ad.id] = ad
        with self._lock:
            self._ads = ads
        if ads:
            log.info("advert pool: %d ready in %s", len(ads), self.dir)

    def __len__(self) -> int:
        with self._lock:
            return len(self._ads)

    def __contains__(self, ad_id: str) -> bool:
        with self._lock:
            return ad_id in self._ads

    def businesses(self) -> list[str]:
        with self._lock:
            return [a.script.business for a in self._ads.values()]

    def newest_made_ts(self) -> float:
        """When the model last wrote one (file time of the newest non-seed advert), 0 if never."""
        with self._lock:
            ids = [a.id for a in self._ads.values() if not a.seed]
        return max(((self.dir / f"{i}.json").stat().st_mtime for i in ids if (self.dir / f"{i}.json").exists()),
                   default=0.0)

    def add(self, ad: Advert) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        meta = self.dir / f"{ad.id}.json"
        tmp = meta.with_suffix(".json.tmp")
        tmp.write_text(ad.model_dump_json(indent=1), encoding="utf-8")
        tmp.replace(meta)
        with self._lock:
            self._ads[ad.id] = ad
            # By the time it was written: by (day, id) alone, a day's adverts went in the order of their hashed ids,
            # and one just written could be the next dropped (2026-11-27, a gym invented and gone in a minute).
            spare = sorted((a for a in self._ads.values() if not a.seed), key=lambda a: (a.made, a.made_ts, a.id))
            drop = spare[:max(0, len(self._ads) - CONFIG.adverts.pool_size)]
            for old in drop:
                del self._ads[old.id]
        for old in drop:                      # its JSON now, so nothing picks it again; its WAVs later
            (self.dir / f"{old.id}.json").unlink(missing_ok=True)
            for f in self.dir.glob(f"{old.id}_*.wav"):
                try:                          # sweep() counts its hour from the WAV's time: from now, not when it was voiced
                    os.utime(f)
                except OSError:
                    pass
            log.info("advert pool full: dropped %s (%s)", old.id, old.script.business)
        self.sweep()

    def sweep(self, now: float | None = None) -> None:
        """Delete the line WAVs of dropped adverts once they're an hour old. A dropped advert may
        already be in an ad break waiting in the buffer (up to ten minutes ahead): deleting its
        audio at once crashed the 2026-10-30 night when that break came on air."""
        now = now or time.time()
        with self._lock:
            live = set(self._ads)
        for f in self.dir.glob("ad_*.wav") if self.dir.exists() else []:
            ad_id = f.stem.rsplit("_", 1)[0]
            if ad_id not in live and not (self.dir / f"{ad_id}.json").exists():
                try:
                    if now - f.stat().st_mtime > RETIRE_S:
                        f.unlink(missing_ok=True)
                except OSError:
                    pass

    def pick(self, now: float | None = None, max_s: float | None = None, skip: Collection[str] = ()) -> Segment | None:
        """The advert aired least recently (never-aired first, in a random order), never the
        same business twice running, no longer than `max_s` if given, and none whose segment id is in `skip` (the
        break's own). None if none will do. A copy, ready to play."""
        now = now or time.time()
        with self._lock:
            # Each airing later than the last: time.time() moves every 15 ms or so on Windows, so the picks of one break
            # shared a time, the tie went to chance, and an advert could come round twice in a break (2026-12-05).
            now = self._stamp = max(now, self._stamp + 1e-6)
            fit = [a for a in self._ads.values() if (max_s is None or a.segment.duration_s <= max_s)
                   and a.segment.id not in skip]
            ads = [a for a in fit if a.script.business != self._last_business] or fit
            if not ads:
                return None
            ad = min(ads, key=lambda a: (self._aired.get(a.id, 0.0), self._rng.random()))
            self._aired[ad.id] = now
            self._last_business = ad.script.business
            seg = ad.segment.model_copy(deep=True)
        seg.slot_id, seg.state = -1, SegmentState.ready
        return seg


def _fill(p: AdPool, target: float) -> list[Segment]:
    """A long break filled to its seconds: adverts while one still fits within OVER_S of the target, BREAK_ADS at the
    least. By count (one for each BREAK_S_PER_AD), the film's breaks ran three quarters of what they were planned at,
    the adverts being 20-odd seconds: 182-187 s of 240 on 2026-11-24, 80-95 of 120 on 2026-12-04, and what they left
    stacked up after the credits as minute breaks back to back."""
    ads: list[Segment] = []
    total = 0.0
    most = min(MAX_BREAK_ADS, len(p)) if hasattr(p, "__len__") else MAX_BREAK_ADS     # no advert twice in a break
    while len(ads) < max(most, BREAK_ADS):
        left = target - total
        if len(ads) >= BREAK_ADS and left < MIN_LEFT_S:
            break
        ad = p.pick(max_s=None if len(ads) < BREAK_ADS else left + OVER_S, skip={a.id for a in ads})
        if ad is None:
            break
        ads.append(ad)
        total += ad.duration_s
    return ads


def break_segment(seg: Segment, ads_pool: AdPool | None = None) -> Segment:
    """Fill a planned ad break: BREAK_ADS adverts from the pool, one after another, each with its
    own backdrop and end card from where it starts. An empty pool makes an empty break, which
    the player passes straight over."""
    p = ads_pool or pool()
    target = seg.target_s or 0
    if target >= LONG_BREAK_S:
        ads = _fill(p, target)
    else:
        n = max(BREAK_ADS, round(target / BREAK_S_PER_AD))
        ads = []
        for _ in range(n):
            if (ad := p.pick(skip={a.id for a in ads})) is not None:
                ads.append(ad)
    lines, cues, at = [], [], 0.0
    for ad in ads:
        cues += [c.model_copy(update={"at_s": c.at_s + at}) for c in ad.cues]
        cues.append(VisualCue(at_s=at, kind="advert", payload=ad.work.get("advert", {})))
        lines += ad.lines
        at += ad.duration_s
    seg.lines, seg.cues, seg.work = lines, cues, {**seg.work, "ads": len(ads)}
    seg.state = SegmentState.ready
    log.info("slot %d ad break: %s", seg.slot_id,
             ", ".join(ad.work.get("advert", {}).get("business", "?") for ad in ads) or "no adverts yet")
    return seg


_pool: AdPool | None = None
_pool_lock = threading.Lock()


def pool() -> AdPool:
    """The station's pool, in [paths] ads (data/ads)."""
    global _pool
    with _pool_lock:
        if _pool is None:
            _pool = AdPool(CONFIG.paths.ads)
        return _pool


# ----------------------------------------------------------------- making ads


def build(ad_id: str, script: AdvertScript, world: World, *, seed: bool = False) -> Advert:
    """Script -> voiced Advert. The owner joins the cast first, so they are voiced as themselves."""
    owner = (script.owner_name or "").strip() or None
    if owner:
        world.ensure_person(owner, script.owner_role, gender=script.owner_gender, age=script.owner_age,
                            accent=script.owner_accent)
    h = zlib.crc32(script.business.lower().encode("utf-8"))
    owner_voice = world.voice_for("guest", owner) if owner else ""
    vo = next(v for v in VO_VOICES[h % len(VO_VOICES):] + VO_VOICES if v != owner_voice)
    folder = pool().dir
    folder.mkdir(parents=True, exist_ok=True)
    lines = []
    for i, al in enumerate(script.lines):
        if al.speaker == "owner":
            line = Line(speaker="guest", text=al.text.strip(), guest_name=owner, guest_role=script.owner_role)
            voice, speed, lang = owner_voice, world.speed_for("guest", owner), world.lang_for("guest", owner)
        else:
            line = Line(speaker="voiceover", text=al.text.strip())
            voice, speed, lang = vo, 0.97, None
        res = tts.synthesize(line.text, voice, folder / f"{ad_id}_{i:02d}.wav", speed=speed, lang=lang)
        line.wav_path, line.duration_s, line.mouth_env = res.wav_path, res.duration_s, res.mouth_env
        lines.append(line)
    card = {"business": script.business, "tagline": script.tagline, "where": script.where, "owner": owner,
            "colour": COLOURS[h % len(COLOURS)]}
    seg = Segment(slot_id=-1, type=SegmentType.advert, state=SegmentState.ready, lines=lines,
                  cues=[VisualCue(at_s=0, kind="backdrop", payload={"backdrop": script.backdrop})],
                  work={"advert": card})
    seg.target_s = seg.duration_s
    return Advert(id=ad_id, script=script, seed=seed, made=date.today().isoformat(), made_ts=time.time(), voice=vo,
                  segment=seg)


# Seeds with a line the content check refused: not tried again this run, or the idle work would retry
# the same words every tick and never reach anything after it (as continuity.bake_one once did).
_refused: set[str] = set()


def seed_one(world: World) -> bool:
    """Voice one hand-written advert the pool doesn't have yet. False when they are all there."""
    p = pool()
    for ad_id, script in SEEDS.items():
        if ad_id not in p and ad_id not in _refused:
            # The whole script, before build casts its owner: the card's words are shown, never voiced.
            if bad := safety.check(safety.strings(script)):
                _refused.add(ad_id)
                log.warning("advert %s has %r in it; not voiced, and not tried again this run", ad_id, bad)
                return True
            t0 = time.perf_counter()
            p.add(build(ad_id, script, world, seed=True))
            log.info("advert %s voiced in %.1fs (%d in the pool)", ad_id, time.perf_counter() - t0, len(p))
            return True
    return False


# After an attempt that adds nothing (a business already on air, an advert too long, no model), wait
# this long before the next. Only a new advert moved the clock, so on 2026-11-05 the idle workers asked
# again every few seconds: 20 calls in two minutes, each one a business already in the pool.
RETRY_AFTER_S = 300.0
_last_try = 0.0


def should_make(now: float | None = None) -> bool:
    now = now or time.time()
    return (now - pool().newest_made_ts() >= CONFIG.adverts.make_every_s
            and now - _last_try >= RETRY_AFTER_S)


_SYSTEM = """\
You write local TV adverts for channel seven in the FICTIONAL town in the briefing: its shops, cafés,
trades, clubs, events and services. Each one runs 15 to 30 seconds: 40 to 55 words in all, in two to
four short lines. A voiceover ("voiceover") and, if it suits, the owner speaking for themselves
("owner"). Warm and a little homemade, like real local adverts: what it is, one detail that makes it
this town's, a gentle joke if it fits, then the tagline. You are told which business to advertise, or
what kind of new one to invent. Never a real brand, a real person or a real place outside the town;
everything is fiction. Return ONLY JSON.
"""


def _brief(choice: directory.Choice, on_air: list[str], world: World) -> str:
    """What to advertise: a business the town knows, as it is, or a new one of the trade the code chose."""
    b = choice.known
    if b is not None:
        owner = (f"Owner: {b.owner}, {b.owner_role or 'the owner'}; if anyone speaks for it, they do.\n" if b.owner else
                 f"No owner we know of: voiceover only, or the owner (or landlord) as {directory.names_line(world)}; "
                 f"never anyone in the briefing.\n")
        last = ("Its last advert said: " + " / ".join(choice.last_lines) +
                "\nSay something different this time: another detail, the season, an offer, a little of the "
                "town's news if it fits.\n") if choice.last_lines else ""
        return (f"THE BUSINESS TO ADVERTISE, one the town already knows (keep its name, owner and place as given):\n"
                f"Name: {b.name}\nWhat it is: {b.kind}\nWhere: {b.where or 'choose'}\n{owner}"
                + (f"About it: {b.note}\n" if b.note else "")
                + (f"Tagline (end on it, word for word): {b.tagline}\n" if b.tagline else "")
                + last)
    known = ", ".join(x.name for x in directory.businesses(world, seeds=True))
    return (f"INVENT A NEW LOCAL BUSINESS. What it is: {choice.trade}. Give it a name of its own, as a real one on a "
            f"high street would have (the owner's name, a local word, a pun); never \"Wexley something & "
            f"something\". Its owner, if they speak, is {directory.names_line(world)}.\n"
            f"The town already has these (invent none of them, and nothing close): {known}\n"
            # The old pool's "Wexley X & Y" names left out: shown them, Haiku wrote another (2026-11-27). The
            # check in make() still keeps a name already on air off it.
            f"On air now: {', '.join(n for n in on_air if not directory.formulaic(n)) or 'none'}\n")


def write_script(world: World, choice: directory.Choice | None = None) -> AdvertScript:
    from .writers import _keys_hint

    on_air = pool().businesses()
    choice = choice or directory.choose(world, on_air)
    user = (f"TOWN BRIEFING\n{world.summary_for_prompt()}\n\n"
            f"LOCATIONS (choose the backdrop id where the advert is set):\n{locations_for_prompt()}\n\n"
            f"{_brief(choice, on_air, world)}"
            + _keys_hint(AdvertScript))
    return llm.complete_json("advert", AdvertScript, _SYSTEM, user)


def _settle(script: AdvertScript, choice: directory.Choice, world: World) -> str | None:
    """Hold a known business to what the town knows of it (name, place, owner, tagline: set here, not trusted to
    the model), and check an invented one. The reason it can't air, or None."""
    b = choice.known
    if b is not None:
        script.business = b.name
        script.where = b.where or script.where
        script.backdrop = b.backdrop or script.backdrop
        script.tagline = b.tagline or script.tagline
        if b.owner:
            script.owner_name, script.owner_role, script.owner_gender = b.owner, b.owner_role, b.owner_gender
    else:
        if directory.formulaic(script.business):
            return "a Wexley-this-and-that name"
        if near := directory.clash(world, script.business):
            return f"too like {near}, which the town has"
    named = (script.owner_name or "").strip()
    if named and not (b and b.owner) and (world.person_by_name(named) or world.presenter_named(named)
                                          or named.lower() in directory.owners(world)):
        return f"its owner {named} is someone the town knows already"      # residents keep the trades they have
    return None


def make(world: World, mode: str | None = None) -> Advert | None:
    """Have the model write a new advert, voice it and add it to the pool: for a business the directory knows,
    or (now and then, or with `mode` "new") a new one, which joins the directory. None if the model was
    unavailable or the advert couldn't air; either way the next try waits RETRY_AFTER_S."""
    global _last_try
    _last_try = time.time()
    choice = directory.choose(world, pool().businesses(), mode=mode)
    if choice.known:
        directory.tried(world, choice.known.name)         # a business whose advert keeps failing doesn't jam the rest
        log.info("advert: a new one for %s", choice.known.name)
    else:
        log.info("advert: a new business (%s)", choice.trade)
    try:
        script = write_script(world, choice)
    except llm.LLMError as e:
        log.warning("advert not written: %s", e)
        return None
    if why := _settle(script, choice, world):
        log.info("advert for %r dropped: %s", script.business, why)
        return None
    if bad := safety.check(safety.strings(script)):
        log.warning("advert for %r has %r in it; dropped", script.business, bad)
        return None
    if script.business.strip().lower() in {b.lower() for b in pool().businesses()}:
        log.info("advert for %r is already on air; skipping", script.business)
        return None
    # The time in the id, not the day: a business advertised again the same day mustn't reuse the WAV names of
    # its last advert, which may still be in an ad break in the buffer.
    ad = build(f"ad_{zlib.crc32(f'{script.business}{time.time()}'.encode()):08x}", script, world)
    if ad.segment.duration_s > MAX_S:            # a gap filler that outstays the gap
        for line in ad.segment.lines:
            Path(line.wav_path).unlink(missing_ok=True)
        log.info("advert for %r ran %.0fs; dropped", script.business, ad.segment.duration_s)
        return None
    pool().add(ad)
    directory.advertised(world, script, choice)
    log.info("new advert: %s, %r (%.0fs; %d in the pool)", script.business, script.tagline,
             ad.segment.duration_s, len(pool()))
    return ad


def _cli(argv: list[str]) -> int:
    import argparse

    from . import world as world_mod

    ap = argparse.ArgumentParser(prog="python -m newsroom.adverts")
    ap.add_argument("--make", action="store_true", help="write and voice one advert now (calls the model)")
    kind = ap.add_mutually_exclusive_group()
    kind.add_argument("--known", action="store_const", const="known", dest="mode",
                      help="with --make: for a business the directory knows")
    kind.add_argument("--new", action="store_const", const="new", dest="mode", help="with --make: invent one")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-5s %(name)s: %(message)s", datefmt="%H:%M:%S")
    if a.make:
        w = world_mod.load()
        while seed_one(w):
            pass
        if make(w, a.mode):
            world_mod.save(w)
    with pool()._lock:
        ads = sorted(pool()._ads.values(), key=lambda x: (not x.seed, x.made, x.id))
    for ad in ads:
        print(f"{ad.id:<16} {ad.segment.duration_s:5.1f}s  {ad.script.business}: {ad.script.tagline}"
              f"{'  (seed)' if ad.seed else ''}")
    return 0


if __name__ == "__main__":
    import sys

    raise SystemExit(_cli(sys.argv[1:]))
