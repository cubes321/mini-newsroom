"""Generation workers: planned Segment -> scripted -> voiced -> ready.

A worker thread pulls jobs from the buffer and runs `generate()` on each.
Every job is wrapped in try/except: a failure marks the slot `failed` and
the thread keeps going. A silently dead worker is the number one way a
system like this stalls, so a watchdog restarts any thread that dies.

There can be more than one worker (`--workers N`): the world has its own lock
(world.py), one worker at a time reads the tip-line and does the idle work,
TTS runs one line at a time, and a guest's second part waits until the first
part is written. What they gain is model calls in parallel.

Caching: segment JSON and per-line WAVs are stored under data/cache keyed
by (type, date, slot, town, broadcast day). Restarting during development
replays the same slots without calling the LLM or TTS.
"""
from __future__ import annotations

import hashlib
import json
import logging
import random
import re
import threading
import time
from collections import deque
from datetime import date, datetime, timedelta
from pathlib import Path

from . import calendar, council, pictures, schedule, tts, world as world_mod, writers
from .buffer import Buffer
from .config import CONFIG
from .models import Line, Segment, SegmentState, SegmentType
from .world import World

log = logging.getLogger(__name__)


# ------------------------------------------------------------------- cache


def content_hash(seg: Segment, world: World) -> str:
    # The provider is part of the key so template content generated with
    # NEWSROOM_LLM=off never replays once a real model is available.
    from .llm import provider_for

    # The show is in the key too: slot numbers restart at 0 on every run, so an
    # evening restart must not replay a breakfast script. News keeps the old key
    # so the existing cache stays valid.
    show = "" if seg.show == "news" else f"|{seg.show}"
    # A running order's part and brief too: a slot planned differently must not replay
    # another plan's script (a "cont" picking up an interview with someone else).
    plan = f"|{seg.part}|{seg.brief}" if seg.part or seg.brief else ""
    key = (f"{seg.type.value}|{date.fromtimestamp(schedule.now()).isoformat()}|{seg.slot_id}|{world.town}|"
           f"{world.broadcast_day}|{provider_for(seg.type.value)}{show}{plan}")
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def _cache_paths(h: str) -> tuple[Path, Path]:
    return CONFIG.paths.cache / f"{h}.json", CONFIG.paths.cache


def aired_path(h: str) -> Path:
    return CONFIG.paths.cache / f"{h}.aired"


def mark_aired(h: str) -> None:
    """An empty marker next to a cache entry: it has been on air (or was taken off part-way), so a
    restart writes that slot afresh. Slot numbers start at 0 on every run and are in the key: until
    2026-11-09 a station restarted the same day read its earlier news again, word for word. The
    overnight repeats read the cache themselves and take no notice of the marker."""
    if h:
        try:
            aired_path(h).touch()
        except OSError as e:
            log.warning("could not mark %s aired: %s", h, e)


def _load_cached(seg: Segment, h: str) -> Segment | None:
    meta, _ = _cache_paths(h)
    if not meta.exists() or aired_path(h).exists():      # made and never aired: a restart picks it up
        return None
    try:
        cached = Segment.model_validate_json(meta.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        log.warning("cache %s unreadable (%s); regenerating", h, e)
        return None
    if not all(l.wav_path and Path(l.wav_path).exists() for l in cached.lines):
        return None
    if cached.fallback:              # written while the model was unreachable: ask it again
        return None
    # Keep the planned slot's scheduling fields; take content from the cache.
    cached.slot_id, cached.priority = seg.slot_id, seg.priority
    cached.nominal_start_ts, cached.target_s = seg.nominal_start_ts, seg.target_s
    cached.state, cached.error = SegmentState.planned, None
    return cached


def _save_cached(seg: Segment, h: str) -> None:
    meta, _ = _cache_paths(h)
    tmp = meta.with_suffix(".json.tmp")
    tmp.write_text(seg.model_dump_json(indent=1), encoding="utf-8")
    tmp.replace(meta)
    aired_path(h).unlink(missing_ok=True)                # written afresh under an old key: not aired yet


# ----------------------------------------------------------------- repeats

# Not the weather or the sofa: both belong to their hour. On 2026-11-28 the repeats aired "your Friday weather, coming
# up to ten o'clock" at two in the morning, and 22 of the night's 190 repeats were weathers.
REPEATABLE = (SegmentType.bulletin, SegmentType.field_report, SegmentType.interview, SegmentType.feature,
              SegmentType.vox_pop, SegmentType.consumer)
_HOUR = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|midnight|noon|midday)"
# A greeting, the time it is now, or the day's own morning or afternoon: wrong in the small hours. 62 of the 28th's
# 190 repeats said one ("Good morning, Dana" at 04:06; "two degrees right now, just after eleven o'clock" at 03:16).
_OF_ITS_HOUR = re.compile(
    r"\bgood (?:morning|afternoon|evening)\b"
    r"|\b(?:coming up to|just after|just gone|just before|it's gone|it is gone|it's just gone)\s+"
    rf"(?:(?:a )?quarter (?:past|to) |half past |[\w-]+ (?:minutes )?(?:past|to) )?{_HOUR}\b"
    r"|\b(?:this morning|this afternoon|right now)\b", re.I)


def of_its_hour(c: Segment) -> bool:
    """Does the piece greet the viewer, give the time it is, or speak of this morning or afternoon? Then it is tied
    to the hour it was made for, and never repeated overnight."""
    return bool(_OF_ITS_HOUR.search(" ".join(l.text for l in c.lines)))
REPEAT_WINDOW_S = 48 * 3600         # how long a finished special keeps (special.py)
REPEAT_DAY_STARTS_H = 6             # the overnight repeats come from the day that began at six
_recent_repeats: deque[str] = deque(maxlen=12)


# Bookings from outside this package (entertainment/): (due(world), book(world)), one per idle tick,
# after Channel 7's own.
IDLE_JOBS: list[tuple] = []
# A show whose items are made ahead (entertainment/movie_night.py: a film voiced before it airs): hook(seg, world)
# fills the planned segment and returns it, ready, or returns None for the station to make that one as usual.
READY_HOOKS: dict = {}
# A show's own touches round the voicing, by show id (entertainment/openmic.py, 2026-12-14): hook(seg, world).
# PRE_VOICE_HOOKS run on the finished script's lines before they are voiced (the comedy's [laugh] marks come
# off, noted in seg.work); VOICED_HOOKS after, before the cache (the laughs go in as lines of their own, as The
# Last Ferry's band does), so a cached segment comes back with them.
PRE_VOICE_HOOKS: dict = {}
VOICED_HOOKS: dict = {}
# The editors' meeting goes ahead of those bookings while the next programme is further off than this: its five
# calls take a few minutes, and the bookings then hear what it agreed (_idle_work).
MEETING_LEAD_S = 30 * 60


def repeatable(c: Segment) -> bool:
    """A cached segment that suits the overnight repeats: a repeatable type, from a show whose
    scripts aren't tied to its own hours (no breakfast sofa during the test-card block). Not a
    canned fallback: on 2026-10-28 one written in a six-minute outage aired seven times. Not another channel's:
    both channels share the cache, and a show this one doesn't know (Channel 8's quiz, magazine or soap on a
    Channel 7 night) would otherwise pass as the news, which repeats. An old entry with no show is the news."""
    return (c.type in REPEATABLE and (not c.show or c.show in schedule.SHOWS) and schedule.get(c.show).repeats_overnight
            and not c.fallback)


def repeat_since(now: float) -> float:
    """When the day the overnight belongs to began, on the broadcast clock: at three in the morning on
    the 6th, six in the morning on the 5th. On 2026-11-06 a 48-hour window replayed the 4th's
    "Quay auction dips as harbour clears for Bonfire Night" at three in the morning, the day after."""
    d = (datetime.fromtimestamp(now) - timedelta(hours=REPEAT_DAY_STARTS_H)).date()
    return datetime(d.year, d.month, d.day, REPEAT_DAY_STARTS_H).timestamp()


_COUNCIL = re.compile(r"council|the chamber", re.I)


def before_council_sat(c: Segment, written: float, now: float) -> bool:
    """A piece about the council written before tonight's meeting began, once it has: it has full council
    still to sit. On 2026-11-19 "Frost locks the harbour boats as council sits tonight" went out again at
    02:10 and 02:57. `written` and `now` are on the broadcast clock."""
    day = datetime.fromtimestamp(repeat_since(now)).date()
    sat = council.sits_at(day)
    return (council.meets_on(day) and written < sat <= now
            and bool(_COUNCIL.search(" ".join([c.headline or "", *(l.text for l in c.lines)]))))


def before_event_began(c: Segment, written: float, now: float) -> bool:
    """A piece naming one of the day's timed town events (calendar.begun), written before it began, once it has:
    it has the event still to come. On 2026-11-28 the afternoon's "Harrow Street Lights Go On at Six Tonight"
    went out again fourteen times between 00:21 and 04:43. And one written after, that still has it to come: the
    18:29 "Harrow Street Lights Due at Six" went out again at 00:54 and 04:30. `written` and `now` are on the
    broadcast clock."""
    day, at = datetime.fromtimestamp(repeat_since(now)).date(), datetime.fromtimestamp(now)
    said = [c.headline or "", *(l.text for l in c.lines)]
    return (any(written < start.timestamp() and calendar.mentions(e, " ".join(said)) for e, start in calendar.begun(day, at))
            or bool(calendar.tense_slips(said, at, day)))


# Words for a day that turn over at midnight: written before it and aired after, they mean another day. On 2026-12-03
# "Tomorrow is sunny with a high of eleven" went out three times from 00:49, Thursday being today by then.
# And "today": on 2026-12-06 "the Tides beat Stannock Town three nil at home today" went out again in Sunday's small hours.
_DAY_TURNS = re.compile(r"\b(?:today|tomorrow|yesterday|this evening|earlier this evening|later this evening)\b", re.I)
# "Tonight" only for a town event of the day written, as a night's weather ("frost on the car roofs tonight") still holds
# in the small hours: on 2026-12-10 the 21:49 "The Mariner's Gale is under way at the Boathouse tonight" (headline
# "Lifeboat Anniversary Gale Rings Out Tonight") went out again at 03:42, the Gale being the 9th's.
_TONIGHT = re.compile(r"\btonight\b", re.I)


def _tonight_for_a_past_event(texts: list[str], then: datetime) -> str | None:
    gone = [o.event for o in calendar.events_on(then.date()) if o.last == then.date()]
    for text in texts:
        for sentence in re.split(r"(?<=[.!?])\s+", text or ""):
            if _TONIGHT.search(sentence) and (e := next((e for e in gone if calendar.mentions(e, sentence)), None)):
                return f'"tonight" for {e.name}, said before midnight'
    return None


def stale_by_now(c: Segment, written: float, now: float) -> str | None:
    """Why a piece written at `written` is wrong to air again at `now` (both on the broadcast clock), or None:
    - the tide or the ferry told against the clock as it now is (tides' own checks, as a writer is asked again over
      them): "high water at ten to two tomorrow morning" went out at 02:00 and 04:45 on 2026-12-03;
    - a tide or ferry time that was to come and has gone since it was written (tides.passed_since): "the last ferry
      leaves at quarter past eleven, so there's still a bit of time" at 05:27;
    - "today", "tomorrow", "yesterday" or "this evening" once midnight has come between."""
    from . import tides

    then, at = datetime.fromtimestamp(written), datetime.fromtimestamp(now)
    said = [writers.clock_read_out(l.text) for l in c.lines]
    if slips := (tides.clock_slips(said, at) + tides.tense_slips(said, at) + tides.state_slips(said, at)
                 + [f'"{w}" has come and gone' for w in tides.passed_since(said, then, at)]):
        return slips[0]
    if at.date() > then.date() and (m := _DAY_TURNS.search(" ".join([c.headline or "", *said]))):
        return f'"{m.group(0)}", said before midnight'
    if at.date() > then.date():
        return _tonight_for_a_past_event([c.headline or "", *said], then)
    return None


def _headline_key(c: Segment) -> str:
    """A repeat's headline, for telling its copies apart: the news writes the same bulletin under one headline many
    times in an evening, and on the 2026-12-05 night six copies of "Tides Beat Stannock Three Nil At Home", each a
    candidate of its own and each new to the recent list, went out fourteen times between midnight and six. Whatever
    the type: the bulletin, the report and the interview "Lifeboat Crew Set For Slipway Return Monday" are one story
    to the viewer. Replayed on that night's cache: 55 pieces, no headline over six airings, none twice running."""
    return _headline_key_of(c.headline or "") or f"{c.type.value}:{c.id}"


def _headline_key_of(headline: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", headline.lower()))


def repeat_segment(seg: Segment) -> Segment:
    """Overnight: fill the slot with an earlier segment from the cache, aired again.

    No model call, no world update, nothing written back to the cache. The
    copy keeps its original show so it is drawn on its own set. With nothing
    to repeat, the slot becomes the test card.
    """
    from .assets import testcard_segment

    now = schedule.now()
    shift = now - time.time()                             # files carry real times; --clock shifts the broadcast
    cutoff = repeat_since(now) - shift
    candidates: dict[str, tuple[float, Segment]] = {}     # one copy a headline: the latest written
    for meta in CONFIG.paths.cache.glob("*.json"):
        if (written := meta.stat().st_mtime) < cutoff:
            continue
        try:
            c = Segment.model_validate_json(meta.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if (repeatable(c) and c.lines and not before_council_sat(c, written + shift, now)
                and not before_event_began(c, written + shift, now) and not of_its_hour(c)
                and not stale_by_now(c, written + shift, now)
                and all(l.wav_path and Path(l.wav_path).exists() for l in c.lines)):
            key = _headline_key(c)
            if key not in candidates or written > candidates[key][0]:
                candidates[key] = (written, c)
    if not candidates:
        log.info("slot %d: nothing to repeat; test card", seg.slot_id)
        seg.type = SegmentType.testcard
        return testcard_segment(seg)
    # Prefer what hasn't aired lately, by its headline's words; with a small cache, fall back to anything.
    pool = [c for _, c in candidates.values()]
    fresh = [c for c in pool if not any(_headline_key(c) == _headline_key_of(h)
                                        or world_mod.same_story_words(c.headline or "", h) for h in _recent_repeats)]
    rep = random.choice(fresh or pool)
    _recent_repeats.append(rep.headline or "")
    rep.slot_id, rep.priority, rep.nominal_start_ts = seg.slot_id, seg.priority, seg.nominal_start_ts
    rep.target_s, rep.repeat, rep.error = rep.duration_s, True, None
    rep.state = SegmentState.ready
    log.info("slot %d: repeating %s %r", seg.slot_id, rep.type.value, rep.headline)
    return rep


# --------------------------------------------------------------- pipeline


def voice_line(line: Line, i: int, world: World, h: str, phone: bool = False) -> None:
    """Synthesize one line to `<hash>_<i>.wav`; fill its duration and mouth envelope. `phone`: a
    caller on the line, through a telephone's narrow band."""
    out = CONFIG.paths.cache / f"{h}_{i:02d}.wav"
    res = tts.synthesize(line.text, world.voice_for(line.speaker, line.guest_name), out,
                         speed=world.speed_for(line.speaker, line.guest_name),
                         lang=world.lang_for(line.speaker, line.guest_name), phone=phone,
                         age=world.age_for(line.speaker, line.guest_name))
    line.wav_path, line.duration_s, line.mouth_env = res.wav_path, res.duration_s, res.mouth_env


def voice_segment(seg: Segment, world: World, h: str) -> Segment:
    """Synthesize every line to its own WAV; fill duration and mouth envelope."""
    caller = seg.work.get("caller") if seg.type is SegmentType.call else None
    for i, line in enumerate(seg.lines):
        voice_line(line, i, world, h, phone=bool(caller) and line.speaker == "guest" and line.guest_name == caller)
    seg.state = SegmentState.voiced
    return seg


def generate(seg: Segment, world: World, buffer: Buffer | None = None) -> Segment:
    """Full pipeline for one segment. Returns the ready Segment."""
    t0 = time.perf_counter()
    world.roll_day_if_needed()                # an always-on station crosses midnight
    world.fade_threads()                      # stories that stopped moving leave the board

    if seg.show in READY_HOOKS:                   # made ahead: nothing to write, voice or cache
        ready = READY_HOOKS[seg.show](seg, world)
        if ready is not None:
            if buffer:
                buffer.mark(ready, SegmentState.ready)
            return ready

    # Specials and breaking news key their own cache, before the slot-keyed hash below is
    # stamped: their slot numbers restart every run, so a slot key would hand a new special
    # an old one's cache entry.
    if seg.type is SegmentType.breaking:
        from .breaking import make

        return make(seg, world, buffer)
    if seg.type is SegmentType.documentary:
        from .special import advance, generate_special

        # On the worker, one stage per turn so live slots interleave; the CLI runs them all.
        return advance(seg, world, buffer) if buffer is not None else generate_special(seg, world)

    h = content_hash(seg, world)
    seg.content_hash = h

    if seg.type is SegmentType.teletext:
        from .teletext import segment as teletext_segment

        ready = teletext_segment(seg, world)          # pages from the world, made fresh each time: no cache
        if buffer:
            buffer.mark(ready, SegmentState.ready)
        return ready

    if seg.type is SegmentType.film:
        from . import bank

        ready = bank.segment(seg, world)               # from the shelf, or the test card if it's empty
        world_mod.save(world)                          # its airing, so a restart doesn't pick it again
        if buffer:
            buffer.mark(ready, SegmentState.ready)
        return ready

    if seg.type is SegmentType.ad_break:
        # Filled from the advert pool as it airs (player.py): built now, up to the planning horizon
        # ahead, it could find the pool still empty at startup, and the gap adverts would lose
        # track of what aired when.
        seg.state = SegmentState.ready
        if buffer:
            buffer.mark(seg, SegmentState.ready)
        return seg

    if seg.type in (SegmentType.bumper, SegmentType.testcard, SegmentType.repeat):
        from .assets import bumper_segment, testcard_segment

        maker = {SegmentType.bumper: bumper_segment, SegmentType.testcard: testcard_segment,
                 SegmentType.repeat: repeat_segment}[seg.type]
        ready = maker(seg)
        if buffer:
            buffer.mark(ready, SegmentState.ready)
        return ready

    cached = _load_cached(seg, h)
    if cached is not None:
        log.info("slot %d %s: cache hit %s", seg.slot_id, seg.type.value, h)
        cached.state = SegmentState.ready
        if buffer:
            buffer.mark(cached, SegmentState.ready)
        return cached

    writers.script_segment(seg, world)
    if buffer:
        buffer.mark(seg, SegmentState.scripted)
    world_mod.save(world)
    pictures.offer(seg, world)                    # shadow mode: queued, never waited on (pictures.py)

    if seg.show in PRE_VOICE_HOOKS:
        PRE_VOICE_HOOKS[seg.show](seg, world)
    voice_segment(seg, world, h)
    if buffer:
        buffer.mark(seg, SegmentState.voiced)
    if seg.show == "late" and seg.type is SegmentType.interview:
        from .assets import band_line

        seg.lines.insert(0, band_line("button" if seg.part == "cont" else "walkon"))
    if seg.show in VOICED_HOOKS:
        VOICED_HOOKS[seg.show](seg, world)

    seg.state = SegmentState.ready
    _save_cached(seg, h)
    if buffer:
        buffer.mark(seg, SegmentState.ready)
    log.info("slot %d %s ready: %.1fs of audio in %.1fs wall", seg.slot_id, seg.type.value,
             seg.duration_s, time.perf_counter() - t0)
    return seg


# ----------------------------------------------------------------- threads

SPECIAL_RETRIES = 1                 # a failed special stage is tried again this many times before it is dropped
SHUTDOWN_WAIT_S = 30.0              # how long exit waits for the workers to finish their jobs


class WorkerPool:
    def __init__(self, buffer: Buffer, world: World, n: int = 1) -> None:
        self.buffer, self.world, self.n = buffer, world, n
        self.stop = threading.Event()
        self._threads: list[threading.Thread] = []
        self.jobs_done = 0
        self.jobs_failed = 0
        self._tipline_lock = threading.Lock()      # one worker reads the tip-line at a time
        self._idle_lock = threading.Lock()         # one does the desk, the editor and the adverts

    def start(self) -> None:
        from .special import resume_partials, resume_ready

        resume_partials(self.buffer)
        resume_ready(self.buffer)
        for i in range(self.n):
            self._spawn(i)
        threading.Thread(target=self._watchdog, name="worker-watchdog", daemon=True).start()

    def _spawn(self, i: int) -> None:
        t = threading.Thread(target=self._loop, name=f"worker-{i}", daemon=True)
        t.start()
        if i < len(self._threads):
            self._threads[i] = t
        else:
            self._threads.append(t)

    def _watchdog(self) -> None:
        while not self.stop.wait(10):
            for i, t in enumerate(self._threads):
                if not t.is_alive():
                    log.error("worker-%d died; restarting", i)
                    self._spawn(i)

    def _loop(self) -> None:
        # No explicit warmup: the first slot is an asset-backed bumper that needs
        # no TTS, so it goes out immediately and the first real synth pays the
        # model-load cost while the bumper is on air.
        from . import breaking, tipline

        while not self.stop.is_set():
            if self._tipline_lock.acquire(blocking=False):
                try:                          # the tip-line, read on a worker: world writes stay off the main thread
                    lines, age = tipline.poll()
                    if lines:
                        breaking.intake(lines, age, self.buffer)
                except Exception:  # noqa: BLE001
                    log.exception("tip-line intake failed")
                finally:
                    self._tipline_lock.release()
            seg = self.buffer.next_job(timeout=0.5)
            if seg is None:
                if self._idle_lock.acquire(blocking=False):
                    try:
                        self._idle_work()
                    finally:
                        self._idle_lock.release()
                continue
            if self._first_part_pending(seg):
                self.buffer.requeue(seg)      # another worker is writing the guest's first part
                self.stop.wait(0.2)
                continue
            try:
                generate(seg, self.world, self.buffer)
                self.jobs_done += 1
            except Exception as e:  # noqa: BLE001
                self.jobs_failed += 1
                log.exception("slot %d %s failed", seg.slot_id, seg.type.value)
                self._failed(seg, e)

    def _first_part_pending(self, seg: Segment) -> bool:
        """A guest's second part carries on from the first (writers.py), so it waits while the
        first part is still unwritten; so does the late couch, for the guest who stays on. A
        failed or forgotten first part doesn't hold it up."""
        first = seg.work.get("first_part")
        if (after := seg.work.get("after")) is not None and self.buffer.state_of(after) is SegmentState.planned:
            return True                       # an item written after another of the show's (schedule.Item.after)
        return (seg.part in ("cont", "couch") and first is not None
                and self.buffer.state_of(first) is SegmentState.planned)

    def _failed(self, seg: Segment, e: Exception) -> None:
        where = f"{seg.stage or 'outline'} {seg.work.get('next_section', '')}".strip()   # "sections 3": each its own
        if seg.type is SegmentType.documentary and seg.work.get("retry_stage") != where:
            seg.work["retry_stage"], seg.work["retries"] = where, 0     # a new stage: counted afresh
        if seg.type is SegmentType.documentary and seg.work.get("retries", 0) < SPECIAL_RETRIES:
            # A commission is worth one more go (a model timeout, say): the failed stage runs
            # again, from where the last one left off, once the live queue is clear. A go per stage:
            # counted over the whole piece, one timeout in the outline left none for the seven stages after.
            seg.work["retries"] = seg.work.get("retries", 0) + 1
            log.warning("special %r: retrying the %s stage", seg.headline, seg.stage or "outline")
            self.buffer.requeue(seg)
            return
        self.buffer.mark(seg, SegmentState.failed, error=str(e)[:200])

    def _buffer_healthy(self) -> bool:
        need = CONFIG.special.min_buffer_frac * CONFIG.broadcast.horizon_s
        return self.buffer.ready_depth_s() >= need

    def _idle_work(self) -> None:
        """Background work. The hand-written adverts are voiced first, whatever the buffer
        (they are what covers a gap). Then, only when the live buffer is comfortably full:
        the story desk plans developments (and now and then breaks a story itself), every two hours
        the senior editor leaves the desk a memo on the whole board, the day's
        documentary is commissioned, finished pieces get a trail and the day's stories a
        community notice now and then, the model writes a new advert now and then, and the
        editor may commission a special."""
        from . import (adverts, annals, breaking, chamber, continuity, desk, documentary, inquiry, lore, meeting, panel,
                       phonein, prune, review, rundown, senior, special)

        try:
            if annals.tick(self.world):
                return                        # yesterday's page of the annals: disk only, a moment, once a day
            if adverts.seed_one(self.world):
                world_mod.save(self.world)    # their owners joined the cast
                return
            if continuity.bake_one(self.world):
                return                        # an ident, the programme card or a notice: TTS only
            force = special.take_force()
            if not force and not self._buffer_healthy():
                return
            if prune.due() and prune.tick(self.world):
                return                        # [cache] keep_days: a batch of old cache entries went, disk only
            breaking_now = breaking.take_force()
            if breaking_now or desk.should_plan(self.world):
                mode = "now" if breaking_now else "may" if breaking.desk_may_break(self.world) else "no"
                p = desk.plan(self.world, breaking=mode)
                if p is not None and p.breaking:
                    breaking.from_desk(self.world, p.breaking.tip, self.buffer)
                world_mod.save(self.world)
                return                        # one background call per idle tick
            if senior.should_review(self.world):
                senior.review(self.world)     # a memo on the whole board for the desk's next rounds
                world_mod.save(self.world)
                return
            if phonein.should_commission(self.world):
                phonein.commission(self.world)    # Have Your Say's question, studio guest and callers
                world_mod.save(self.world)
                return
            if inquiry.should_commission(self.world):
                inquiry.commission(self.world)    # tonight's story for The Inquiry, its questions and guest
                world_mod.save(self.world)
                return
            if panel.should_commission(self.world):
                panel.commission(self.world)      # The Panel's three questions and three panellists
                world_mod.save(self.world)
                return
            if chamber.should_commission(self.world):
                chamber.commission(self.world)    # a council night: The Chamber's four motions and every vote
                world_mod.save(self.world)
                return
            if sid := rundown.due(self.world):
                rundown.commission(self.world, sid)   # tonight's running order: a theme, a subject per item
                world_mod.save(self.world)
                return
            # The editors' daily meeting, from four: one editor's turn a tick, then the minutes. Ahead of another
            # channel's bookings while the next programme is more than MEETING_LEAD_S away, so they hear what it
            # agreed: a Channel 8 start at 18:15 booked The Kettle's On and Wits first, and the meeting's actions for
            # that night reached only the 18:30 bookings (2026-11-14). Closer to air the bookings go first, so a late
            # start never holds a programme for it; and every one of them books on demand if idle time hasn't.
            now = schedule.now()
            meet_first = schedule.show_end(now) - now > MEETING_LEAD_S
            if meet_first and meeting.due(self.world):
                meeting.step(self.world)
                world_mod.save(self.world)
                return
            for due, book in IDLE_JOBS:           # another channel's bookings (entertainment/)
                if due(self.world):
                    book(self.world)
                    world_mod.save(self.world)
                    return
            if meeting.due(self.world):
                meeting.step(self.world)
                world_mod.save(self.world)
                return
            # After the evening's bookings, which are one call each and due by 20:00: started at 19:40, the
            # documentary's eight stages kept the workers busy until The Chamber opened on its stand-in (2026-11-01).
            specials = schedule.specials_air()          # Channel 8 airs none: no documentary or specials
            if specials and (documentary.take_force() or documentary.should_commission(self.world, self.buffer)):
                if kind := review.tonight(self.world):       # a Sunday, or New Year's Eve: no editor is asked
                    self.buffer.submit_special(review.commission(self.world, kind))
                    world_mod.save(self.world)
                    return
                d = documentary.decide(self.world)
                world_mod.save(self.world)
                if d is not None:
                    self.buffer.submit_special(documentary.commission(self.world, d))
                return
            if continuity.should_make(self.world, self.buffer):
                continuity.make(self.world, self.buffer)   # a trail for a finished piece, or a community notice
                return
            if lore.due(self.world):
                lore.grow(self.world)             # once a week: what the week leaves the town's lore, one call
                world_mod.save(self.world)
                return
            if adverts.should_make():
                adverts.make(self.world)
                world_mod.save(self.world)
                return
            if self.buffer.special_pending("special"):   # a documentary waits for 21:00 all day; not this
                return
            if not specials or (not force and not special.should_check(self.world)):
                return
            decision = special.decide(self.world, force=force)
            world_mod.save(self.world)
            if decision.commission:
                self.buffer.submit_special(special.commission(self.world, decision))
        except Exception:  # noqa: BLE001
            log.exception("idle editorial work failed")

    def shutdown(self, wait_s: float | None = None) -> None:
        """Stop taking jobs and give the workers up to `wait_s` between them to finish the one in
        hand, so the final save comes after their world writes. One still busy after that (a slow
        model call) is a daemon thread, and its job dies with the process."""
        self.stop.set()
        deadline = time.monotonic() + (SHUTDOWN_WAIT_S if wait_s is None else wait_s)
        for t in list(self._threads):
            t.join(max(0.0, deadline - time.monotonic()))
            if t.is_alive():
                log.warning("%s still busy at exit: its job is dropped", t.name)


# --------------------------------------------------------------------- CLI


def _cli(argv: list[str]) -> int:
    import argparse

    p = argparse.ArgumentParser(prog="python -m newsroom.workers")
    p.add_argument("type", choices=[t.value for t in SegmentType
                                    if t not in (SegmentType.filler, SegmentType.documentary, SegmentType.breaking,
                                                 SegmentType.advert, SegmentType.continuity)])     # python -m newsroom.adverts --make
    p.add_argument("--show", default="news", help="schedule show id (news, breakfast, overnight)")
    p.add_argument("--slot", type=int, default=0)
    p.add_argument("--target", type=float, default=45.0)
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-5s %(name)s: %(message)s", datefmt="%H:%M:%S")

    w = world_mod.load()
    seg = Segment(slot_id=a.slot, type=SegmentType(a.type), target_s=a.target, show=a.show)
    out = generate(seg, w)
    print(json.dumps({
        "slot": out.slot_id, "type": out.type.value, "state": out.state.value, "hash": out.content_hash,
        "headline": out.headline, "duration_s": round(out.duration_s, 2),
        "lines": [{"speaker": l.speaker, "dur": round(l.duration_s or 0, 2), "env": len(l.mouth_env),
                   "wav": Path(l.wav_path).name if l.wav_path else None} for l in out.lines],
        "cues": [c.kind for c in out.cues],
    }, indent=1))
    return 0


if __name__ == "__main__":
    import sys

    raise SystemExit(_cli(sys.argv[1:]))
