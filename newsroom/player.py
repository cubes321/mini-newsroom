"""Playout: consume ready segments on the wall clock, never block.

Rules:
- Slot N+1 starts when slot N's last line finishes playing, not at a hard
  nominal time; audio is never cut mid-sentence.
- If the next slot is not ready, continuity and local adverts cover the gap in turn
  (continuity.GAP_PATTERN: an ident, an advert, the programme card or a notice...),
  adverts up to `[adverts] max_in_a_row`; then filler (music bed + card),
  and after a while with nothing new, a replay of the last weather segment so
  the screen isn't dead air. An advert, like a special, uses no slot number.
- A ready special airs at a break, between loops of the rundown, without
  consuming a slot number, and only in a show that airs specials: after a
  bumper in the news, after the test card overnight. One made during
  breakfast or the evening shows waits for the news.
- Breaking news cuts in at the next line boundary (the overnight test card at
  once): the segment on air is set aside with its place and elapsed time, the
  breaking segment plays, then the programme resumes from the next line. A
  replay is dropped rather than resumed. Breaking news, like a special, uses
  no slot number and doesn't move the rundown on.
- A failed slot is skipped.
- Cues are applied by elapsed time within the segment, so a five-minute
  special can change backdrop and captions as it goes.
- With audio=False (headless) line ends are simulated from durations so the
  same logic can be soak-tested without a sound device.
"""
from __future__ import annotations

import logging
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime

from . import (adverts, ambience, channel, continuity, control, council, documentary, forecast, locator, schedule,
               teletext, travelboard)
from .buffer import Buffer
from .config import CONFIG
from .locations import time_of_day
from .models import FIELD_REPORTERS, Segment, SegmentState, SegmentType
from .producer import Producer
from .tts import ENV_WINDOW_S
from .world import World

log = logging.getLogger(__name__)

REPLAY_AFTER_S = 25.0      # filler this long -> replay last weather
LET_FINISH_S = 12.0        # breaking news waits for a segment with less than this left
# A pinned item (schedule.Show.pinned) put on at its second: held on its shot for up to this long before it, and given
# up if it is still not ready this long after (a countdown late is worse than none). docs/NEW_YEAR.md, 2026-12-04.
PIN_HOLD_S = 120.0
PIN_LATE_S = 30.0
PIN_LOOK_AHEAD = 40        # slots ahead of the next one looked through for a pinned item
# A weather headline leaves the ticker when the next weather airs, or this long after its own: the 06:04 breakfast
# ticker still read the evening's "Calm Evening, Clear Spells Overnight" (the 2026-11-15 night), nothing having replaced it.
TICKER_WEATHER_S = 3 * 3600.0

# How many guests a show from outside this package seats on its set (entertainment/ fills it).
SEATS: dict[str, int] = {}
# Shows played bare, as a drama is: no lower thirds, no ticker, no clock, and their headlines never join the ticker
# of the shows after them (entertainment/: Channel 8's soap).
BARE_SHOWS: set[str] = set()
# Shows whose headlines give the result away, as a quiz round's does ("Pot Luck round goes to The Crown at Saltby",
# on the ticker as the round began, 2026-11-16): each joins the ticker once its item has finished, and never goes in the
# banner, which carries the item's own tag instead (on from its first line, 2026-11-20) (entertainment/: Wits, High Water).
# The Chamber's own: a motion's headline is the vote ("Pool Petition Motion Carried", on the ticker from Helen's first
# line, 2026-11-19; the banner names whoever is speaking, always a councillor there).
TICKER_AFTER: set[str] = {"chamber"}
# Shows whose banner is on only for the first seconds of each item, by show id, as a gameshow's captions are: the set
# has something of its own under it (High Water's tide gauge: its bottom four steps were hidden all night, 2026-11-20).
BANNER_S: dict[str, float] = {}
# Its box over the set, by show id: (segment, line index) -> the box's data for scenes.OVERLAYS, or None.
OVERLAY_HOOKS: dict = {}
# A show's own say over the view, by show id: (segment, view, line index) -> None, after the engine has set it (Channel 8's
# wildlife films: the hide view, filmed by day). scenes.SCENES draws a mode a show adds.
VIEW_HOOKS: dict = {}
# A show's own cards round each of its ad breaks, by show id: hook(seg) -> seg, the break as filled with its adverts
# (entertainment/soap.py: "End of Part One" and "Part Two", 2026-12-15).
BREAK_HOOKS: dict = {}
# The kinds of card in a break whose sound is music of their own, so the bed stays silent under them.
MUSIC_CARDS: set[str] = {"ident"}
# A show's word that one of its segments went out, by show id: (segment, world) -> None. For records that must
# outlive the archive (MAX_ARCHIVE is about a night): the wildlife log's sightings.
AIRED_HOOKS: dict = {}

# Segments shot on the interview set, and outside pieces with their wall caption at the handover.
INTERVIEW_SET = (SegmentType.interview, SegmentType.consumer, SegmentType.links, SegmentType.monologue,
                 SegmentType.sport, SegmentType.call)
WAVE_WINDOWS = 24          # the caller's waveform: this many envelope windows, the newest on the right
OUTSIDE = {SegmentType.field_report: "LIVE", SegmentType.feature: "REPORT", SegmentType.vox_pop: "VOX POP"}
FORGET_BEHIND = 6          # drop finished slots this far behind the head
_BREAKS = (SegmentType.bumper, SegmentType.testcard)   # a ready special may air after these
CARDS = (SegmentType.testcard, SegmentType.teletext)   # overnight's silent screens: the bed is the sound,
                                                       # and breaking news cuts in at once
GAP = (SegmentType.advert, SegmentType.continuity)    # cover a gap: outside the rundown, nothing to resume


@dataclass
class View:
    """Everything scenes.py needs to paint a frame. Plain data, no pygame."""
    mode: str = "testcard"               # testcard | filler | bumper | studio | weather | field | special
    show: str = "news"                   # schedule.SHOWS id: picks the set and the branding
    set: str = ""                        # "interview" on the interview set, "sports" at the sports corner
    set_id: str = ""                     # an item's own set (seg.work["set"]): a drama's scene, wherever it is
    bare: bool = False                   # a BARE_SHOWS show: no lower third, ticker or clock
    people: list = field(default_factory=list)   # who is on that set: [(speaker id, guest name or None)]
    presenter: str = "anchor"            # who stands at the big-picture wall
    reporter: str = "reporter"           # who is out on location: Miles, or Tamsin on Full Time
    tag: str = ""                        # field scenes: LIVE, VOX POP, or nothing for a filmed piece
    resume_at: str = ""                  # overnight card: when programmes start again
    held: bool = False                   # off air by the kill switch (control.py): "back shortly"
    speaker: str | None = None
    guest_name: str | None = None
    guests: dict = field(default_factory=dict)   # every guest in shot: name -> (voice, role, age), for their look
    mouth: float = 0.0
    talking: bool = False
    mood: str = ""                       # the line's (models.MOOD_NAMES): the speaker's face, and the listeners'
    lower_third: tuple[str, str] | None = None
    ticker: list[str] = field(default_factory=list)
    map_state: str | None = None
    temp_c: int | None = None
    backdrop: str | None = None
    tod: str = "day"                     # day | golden | dusk | night, from the broadcast clock
    weather: str | None = None           # last weather report's map_state; grades exteriors
    shot: str = "wide"                   # studio framing: wide | close | wall
    wall_label: str = ""                 # caption on the big-picture wall's side panel
    board: str = ""                      # what the wall's screen shows instead of a place: "travel" (travelboard.py)
    strand: str = ""                     # a documentary's strand name, for its letterbox label
    archive: str = ""                    # archive footage on screen: its caption (black and white)
    chapter: dict | None = None          # {number, total, heading, title, standfirst}
    chapter_age_s: float = 0.0
    clock: str = ""
    slot_id: int | None = None
    buffer_depth_s: float = 0.0
    status: str = ""
    replay: bool = False
    repeat: bool = False                 # an earlier segment aired again overnight
    breaking: bool = False               # breaking news: red captions, and the BREAKING card over the sting
    advert: dict | None = None           # an advert's end card: business, tagline, where, owner, colour
    continuity: dict | None = None       # an ident, the programme card or a notice: kind, title, lines
    teletext: dict | None = None         # SEVENTEXT: the page up, the one before, how long it's been up, the clock
    caller: tuple[str, str] | None = None   # a phone-in caller on the line: (name, where from)
    wave: list[float] = field(default_factory=list)   # their voice's recent envelope while they speak
    verdict: dict | None = None          # a review's card on its last line: {place, stars, verdict}
    overlay: dict | None = None          # a show's own box over the set (OVERLAY_HOOKS; scenes.OVERLAYS draws it)
    scene: dict | None = None            # a show's own view's details (VIEW_HOOKS): the hide's creature and spot
    film: tuple[str, float] | None = None   # a film from the bank on air: (its video, seconds into it)
    bonfire: bool = False                # a special night out on location (schedule.SPECIAL_NIGHTS): a bonfire
    fireworks: bool = False              # and fireworks overhead, in their window on the clock
    locator: str | None = None           # a news item's place on the town's map, while its locator is up (locator.py)


class Player:
    def __init__(self, buffer: Buffer, world: World, producer: Producer, *, audio: bool = True,
                 ads: adverts.AdPool | None = None, cont: continuity.Pool | None = None) -> None:
        self.buffer, self.world, self.producer, self.audio = buffer, world, producer, audio
        self.ads = ads if ads is not None else adverts.pool()
        self.cont = cont if cont is not None else continuity.pool()
        self.ads_in_row = 0                  # adverts since the last real segment
        self.gap_n = 0                       # how far through continuity.GAP_PATTERN this gap is
        self.programmes_at = 0.0             # when "Later on Channel 7" last aired, in a gap or before a bumper
        self.ads_played = 0
        self.next_slot = 0
        self.current: Segment | None = None
        self.line_idx = 0
        self.line_start = 0.0
        self.seg_start = 0.0
        self.filler_since: float | None = None
        self.replaying = False
        self.last_weather: Segment | None = None
        self.last_type: SegmentType | None = None
        self.ticker: deque[tuple[str, str]] = deque(maxlen=6)    # (show, headline)
        self.weather_head: tuple[tuple[str, str], float] | None = None   # its ticker entry, and when it aired
        self.played = 0
        self.specials_played = 0
        self.breaking_played = 0
        self.stash: tuple[Segment, int, float] | None = None   # set aside by breaking news: (segment, next line, elapsed)
        self.filler_total_s = 0.0
        self._voice = None
        self._unheard = False                # the line on air has no audio to wait for: its length times it
        self._cast_of: tuple[str, list] = ("", [])     # (segment id, people on set), worked out once
        self._resume_of: tuple[str, str] = ("", "")    # (test card's id, when programmes resume), likewise
        self._locator_of: tuple[str, str | None] = ("", None)   # (segment id, its place on the map), likewise
        self.holding = False                 # held on the test card by the kill switch (control.py)
        self.wait_until: float | None = None   # a pinned item on, silent on its shot, until its mark
        self._pin_seen = 0.0                 # when the buffer was last looked through for a pinned item
        self._amb = None                     # the place's sound (ambience.py), on a channel of its own
        self._amb_fader = ambience.Fader()
        self._amb_sounds: dict[str, tuple] = {}      # loop -> (pygame Sound, its volume), loaded in the background
        self._amb_t = time.monotonic()
        self._amb_want: str | None = None
        if audio:
            import pygame

            pygame.mixer.set_reserved(2)     # the voice, and the ambience: a line never steals either
            self._voice = pygame.mixer.Channel(0)
            if ambience.enabled():
                self._amb = pygame.mixer.Channel(1)
                import threading

                threading.Thread(target=self._load_ambience, name="ambience", daemon=True).start()
            self._start_music()

    # -------------------------------------------------------------- audio

    def _start_music(self) -> None:
        import pygame

        from .assets import ensure_music_bed

        try:
            pygame.mixer.music.load(str(ensure_music_bed()))
            pygame.mixer.music.set_volume(0.0)
            pygame.mixer.music.play(loops=-1)
        except Exception as e:  # noqa: BLE001
            log.warning("music bed unavailable: %s", e)

    def _load_ambience(self) -> None:
        """Every installed loop into memory (half a minute of a loop decodes in a few frames' time, too long at a
        cut), each with the volume that sets it its place's dB under a line, from its own measured level."""
        import numpy as np
        import pygame
        import soundfile as sf

        for place in ambience.PLACES:
            p = ambience.path(place)
            if not p.exists():
                continue
            try:
                a, _ = sf.read(p, dtype="float32")
                self._amb_sounds[place] = (pygame.mixer.Sound(str(p)),
                                           ambience.gain(place, float(np.sqrt((a ** 2).mean()))))
            except Exception as e:  # noqa: BLE001
                log.warning("ambience: %s unavailable: %s", p.name, e)
        log.info("ambience: %d loops ready (%s)", len(self._amb_sounds), ", ".join(self._amb_sounds))

    def ambience(self, v: View) -> None:
        """Each frame: fade towards the loop the picture calls for (ambience.place_for), or out to silence."""
        if self._amb is None:
            return
        now = time.monotonic()
        dt, self._amb_t = min(0.25, now - self._amb_t), now
        want = None if v.held else ambience.place_for(v)
        if want not in self._amb_sounds:
            want = None                      # not installed (or not loaded yet): silence
        if want != self._amb_want:
            self._amb_want = want
            log.info("ambience: %s", want or "off")
        try:
            if self._amb_fader.step(want, dt):
                self._amb.play(self._amb_sounds[want][0], loops=-1)
            place = self._amb_fader.place
            self._amb.set_volume(self._amb_fader.level * self._amb_sounds[place][1] if place else 0.0)
        except Exception as e:  # noqa: BLE001  (the sound of a place is never worth the air)
            log.warning("ambience: %s; off for this run", e)
            self._amb = None

    def _set_music(self, vol: float) -> None:
        if self.audio:
            import pygame

            pygame.mixer.music.set_volume(vol)

    def _play_line(self, now: float) -> None:
        line = self.current.lines[self.line_idx]
        self.line_start, self._unheard = now, False
        if self.audio and line.wav_path:
            import pygame

            try:
                self._voice.play(pygame.mixer.Sound(str(line.wav_path)))
            except (FileNotFoundError, pygame.error) as e:      # a line's audio gone: silence, not a crash
                # Timed by the clock instead (_line_done): the channel isn't busy, and until 2026-11-09 that
                # ended the line in a frame, so a segment with its audio gone flashed past.
                self._unheard = True
                log.warning("slot %d line %d: no audio (%s); the picture runs on", self.current.slot_id,
                            self.line_idx + 1, e)
        if (self.current.type is SegmentType.bumper or self._kind() == "ident"
                or self._card_kind() in MUSIC_CARDS):
            self._set_music(0.0)            # the tune is the sound
        elif self.current.type in CARDS:
            self._set_music(0.25)       # the card's line is silence; the bed is the sound
        elif self.current.type in (SegmentType.documentary, SegmentType.advert, SegmentType.ad_break,
                                   SegmentType.continuity):
            self._set_music(0.10)       # a bed under the special, or the adverts
        else:
            self._set_music(0.06)

    def _kind(self) -> str:
        return (self.current.work.get("continuity") or {}).get("kind", "") if self.current else ""

    def _card_kind(self) -> str:
        """The kind of the card on now in a break of cards and adverts (a show's trails, a soap's parts): the last
        card cue at or before the line playing."""
        if not self.current or self.current.type is not SegmentType.ad_break:
            return ""
        at = sum(l.duration_s or 0.0 for l in self.current.lines[:self.line_idx]) + 0.01
        cues = [c for c in self.current.cues if c.kind == "advert" and c.at_s <= at]
        return ((max(cues, key=lambda c: c.at_s).payload.get("card") or {}).get("kind", "")) if cues else ""

    def _line_done(self, now: float) -> bool:
        line = self.current.lines[self.line_idx]
        if beat := self.current.work.get("beat_s"):     # the countdown: a number a second from its mark, however
            start = self.current.work.get("at_ts") or self.seg_start       # quickly each is said, never drifting
            if now < start + (self.line_idx + 1) * beat:
                return False
        if self.audio and self._voice is not None and not self._unheard:
            return not self._voice.get_busy()
        return now - self.line_start >= (line.duration_s or 0.0)

    # ------------------------------------------------------------ control

    def _start(self, seg: Segment, now: float, *, replay: bool = False) -> None:
        self.current, self.line_idx, self.seg_start, self.replaying = seg, 0, now, replay
        self.wait_until = None
        if seg.type not in GAP:
            self.ads_in_row = self.gap_n = 0
        if (seg.work.get("continuity") or {}).get("kind") == "programmes" or seg.work.get("programmes"):
            self.programmes_at = now                     # a show's trails open on the programme card
        if not replay and seg.type not in GAP:
            self.buffer.mark(seg, SegmentState.playing)
            if (seg.headline and seg.show not in BARE_SHOWS and seg.show not in TICKER_AFTER
                    and seg.work.get("at_ts", 0.0) <= now):          # a pin held on: its headline at its mark
                entry = (seg.show, seg.headline)
                if seg.type is SegmentType.weather:          # the last weather's headline gives way to this one
                    if self.weather_head and self.weather_head[0] in self.ticker:
                        self.ticker.remove(self.weather_head[0])
                    self.weather_head = (entry, now)
                self.ticker.append(entry)
            if seg.type is SegmentType.weather:
                self.last_weather = seg
        if self.filler_since is not None:
            self.filler_total_s += now - self.filler_since
            self.filler_since = None
        if seg.lines and (at := seg.work.get("at_ts", 0.0)) > now:
            self.wait_until, self.line_start = at, at      # on its shot, nobody speaking, until the mark
            log.info("holding %.0fs on pinned slot %d for %s", at - now, seg.slot_id,
                     time.strftime("%H:%M:%S", time.localtime(at)))
        elif seg.lines:
            self._play_line(now)
        log.info("%s slot %d %s (%.1fs, %d lines) [%s]%s", "replaying" if replay else "playing",
                 seg.slot_id, seg.type.value, seg.duration_s, len(seg.lines), seg.show or "-",
                 f" — {seg.headline!r}" if seg.headline else "")      # [show]: obs.py reads it

    def time_left(self, now: float) -> float:
        """Seconds left of the segment on air (the producer plans from the end of it)."""
        if self.current is None or self.replaying:
            return 0.0
        return max(0.0, self.seg_start + self.current.duration_s - now)

    def _breaking_due(self) -> bool:
        """At a line boundary: cut in now? Not into a bumper or another breaking segment, and not
        when only a tag is left ("Thanks, Miles"): that finishes first, then breaking news airs."""
        seg = self.current
        left = sum(l.duration_s or 0.0 for l in seg.lines[self.line_idx:])
        return (self.stash is None and seg.type not in (SegmentType.breaking, SegmentType.bumper)
                and (left >= LET_FINISH_S or seg.type in CARDS) and self.buffer.breaking_ready())

    def _interrupt(self, now: float) -> None:
        """Set the segment on air aside (or end it: a replay, the test card) and air breaking news."""
        seg = self.current
        if self.audio and self._voice is not None:
            self._voice.stop()
        if seg.type in CARDS:
            self._finish(now)                    # the card just ends early
        elif self.replaying or seg.type in GAP:     # nothing to come back to
            self.current, self.replaying = None, False
        else:
            self.stash = (seg, self.line_idx, now - self.seg_start)
            self.current = None
            log.info("breaking news interrupts slot %d %s at line %d/%d",
                     seg.slot_id, seg.type.value, self.line_idx + 1, len(seg.lines))
        self._start(self.buffer.pop_breaking(), now)

    def _resume(self, now: float) -> None:
        seg, idx, elapsed = self.stash
        self.stash = None
        # Back-date the start so the segment's cues carry on where they were.
        self.current, self.line_idx, self.seg_start, self.replaying = seg, idx, now - elapsed, False
        self._play_line(now)
        log.info("resuming slot %d %s at line %d/%d", seg.slot_id, seg.type.value, idx + 1, len(seg.lines))

    def _finish(self, now: float) -> None:
        seg = self.current
        if seg.type is SegmentType.breaking:
            # Outside the rundown: no slot advance, and last_type stays as it was,
            # so a special can still follow the bumper before it.
            self._confirm_aired(seg)
            self.buffer.mark(seg, SegmentState.done)
            self.buffer.forget(seg.slot_id)
            self.breaking_played += 1
            self.current = None
            self._set_music(0.25)
            return
        if seg.type in GAP:
            # Outside the rundown too: nothing to mark in the buffer, no slot advance.
            if seg.type is SegmentType.advert:
                self.ads_in_row += 1
                self.ads_played += 1
            self.current = None
            self._set_music(0.25)
            return
        if not self.replaying:
            self.buffer.mark(seg, SegmentState.done)
            if seg.type is SegmentType.documentary:
                from .special import mark_aired

                self.specials_played += 1
                if not seg.repeat:                # a repeat is no new airing (it would block tonight's)
                    mark_aired(seg, self.world)
                self.buffer.forget(seg.slot_id)
            else:
                self._confirm_aired(seg)
                if seg.headline and seg.show in TICKER_AFTER and seg.show not in BARE_SHOWS:
                    self.ticker.append((seg.show, seg.headline))       # now it has happened
                self.buffer.forget(seg.slot_id - FORGET_BEHIND)
                self.next_slot = seg.slot_id + 1
                self.played += 1
            if seg.type is SegmentType.ad_break:
                # Its adverts count towards the gap limit: a slow slot after a break gets the card sooner.
                self.ads_in_row = seg.work.get("ads", 0)
                self.ads_played += self.ads_in_row
            self.last_type = seg.type
        self.current = None
        self.replaying = False
        self._set_music(0.25)

    def _confirm_aired(self, seg: Segment) -> None:
        """A written segment has gone out: its archive entry is history now. A repeat is no new
        airing; a bumper, a card or an ad break has no entry."""
        from .models import SCRIPT_SCHEMAS

        if self.world is not None and seg.type in SCRIPT_SCHEMAS and not seg.repeat and seg.lines:
            from .writers import FICTION_SHOWS

            self.world.confirm_aired(seg.type.value, seg.headline, seg.thread_id,
                                     " ".join(l.text for l in seg.lines if l.text), show=seg.show,
                                     brief=seg.brief, content_hash=seg.content_hash,
                                     fiction=seg.show in FICTION_SHOWS)
        if seg.type in SCRIPT_SCHEMAS and not seg.repeat:
            from .workers import mark_aired

            mark_aired(seg.content_hash)             # a restart today writes this slot afresh
        if self.world is not None and seg.show in AIRED_HOOKS and not seg.repeat:
            try:
                AIRED_HOOKS[seg.show](seg, self.world)
            except Exception:                        # a show's own record must never take the station off air
                log.exception("aired hook for %s failed", seg.show)

    def _drop(self) -> Segment | None:
        """Take what is on air off for good, and with it anything breaking news had set aside. Returns
        what was on air.

        Each is marked done in the buffer, or it stays "playing" there for ever: a documentary left so
        blocked every later special (buffer.special_pending), and a programme set aside by breaking news
        was still the next ready slot, so it started again from the top. A special gets its marker but no
        place in the town's history (special.mark_dropped). The rundown carries on with the slot after."""
        from .special import mark_dropped

        seg = self.current
        if self.audio and self._voice is not None:
            self._voice.stop()
        gone = [] if seg is None or self.replaying or seg.type in GAP else [seg]
        if self.stash is not None:
            gone.append(self.stash[0])
        for s in gone:
            self.buffer.mark(s, SegmentState.done)
            if s.type is SegmentType.documentary:
                if not s.repeat:
                    mark_dropped(s, self.world)
                self.buffer.forget(s.slot_id)
            elif s.type is SegmentType.breaking:
                self.buffer.forget(s.slot_id)
            else:
                self.next_slot = max(self.next_slot, s.slot_id + 1)
            if s.type is not SegmentType.documentary and not s.repeat:
                from .workers import mark_aired

                mark_aired(s.content_hash)           # taken off air: a restart mustn't read it out again
        self.current, self.stash, self.replaying, self.wait_until = None, None, False, None
        return seg

    def drop(self, now: float, why: str, *, or_skip: bool = False) -> None:
        """A fault's way out (__main__.Guard): the segment the station is stuck on is dropped. With
        nothing on air and `or_skip`, it is the next slot that won't start, so that one is failed and
        update() skips it."""
        line = self.line_idx + 1
        seg = self._drop()
        if seg is not None:
            log.error("dropped slot %d %s at line %d: %s", seg.slot_id, seg.type.value, line, why)
        elif or_skip and (nxt := self.buffer.segment(self.next_slot)) is not None:
            self.buffer.mark(nxt, SegmentState.failed, why)
        self._set_music(0.25)

    def _hold(self, now: float) -> None:
        """The kill switch: off air at once. What was playing is dropped, never resumed (it may be
        why), the ticker is cleared, and view() shows the test card with the bed under it."""
        line = self.line_idx + 1
        seg = self._drop()                   # back on air, the slot after it
        log.warning("KILL SWITCH: off air to the test card%s",
                    f" (dropped slot {seg.slot_id} {seg.type.value} at line {line})" if seg else "")
        self.filler_since = None
        self.ticker.clear()
        self.holding = True
        self._set_music(0.25)

    def _pin_ahead(self) -> Segment | None:
        """The next pinned item still to air, ready or not, among the next slots."""
        for slot in range(self.next_slot, self.next_slot + PIN_LOOK_AHEAD):
            seg = self.buffer.segment(slot)
            if seg is None:
                return None
            if (seg.work.get("at_ts") and seg is not self.current
                    and seg.state not in (SegmentState.done, SegmentState.failed)):
                return seg
        return None

    def _pin_due(self, now: float) -> Segment | None:
        """A pinned item whose mark has come, ready and not yet on. One still not ready PIN_LATE_S after its mark is
        left out: a countdown late is worse than none."""
        if now - self._pin_seen < 0.2:
            return None
        self._pin_seen = now
        pin = self._pin_ahead()
        if pin is None or (at := pin.work["at_ts"]) > now:
            return None
        if now - at > PIN_LATE_S:
            log.error("pinned slot %d missed its mark (%s) by %.0fs: left out", pin.slot_id,
                      time.strftime("%H:%M:%S", time.localtime(at)), now - at)
            self.buffer.mark(pin, SegmentState.failed, "missed its mark")
            return None
        return pin if pin.state is SegmentState.ready else None

    def _pin_within(self, now: float, secs: float) -> Segment | None:
        """A ready pinned item whose mark comes within `secs`: a line that long isn't started, it would be cut."""
        pin = self._pin_ahead()
        if pin is not None and pin.state is SegmentState.ready and now < pin.work["at_ts"] < now + secs:
            return pin
        return None

    def _cut_to(self, pin: Segment, now: float) -> None:
        """The mark has come: what is on is cut, what is queued before the pin is left out, and the pin goes on."""
        cut = self.current
        line = self.line_idx + 1
        self._drop()
        skipped = 0
        for slot in range(self.next_slot, pin.slot_id):
            seg = self.buffer.segment(slot)
            if seg is not None and seg.state not in (SegmentState.done, SegmentState.failed):
                self.buffer.mark(seg, SegmentState.done)
                skipped += 1
        self.next_slot = pin.slot_id
        log.info("pinned slot %d on at its mark%s%s", pin.slot_id,
                 f"; cut slot {cut.slot_id} {cut.type.value} at line {line}" if cut is not None else "",
                 f"; left out {skipped} slot(s) before it" if skipped else "")
        self._start(pin, now)

    def update(self, now: float | None = None) -> None:
        now = now or schedule.now()
        if control.held():
            if not self.holding:
                self._hold(now)
            return
        if self.holding:
            self.holding = False
            log.warning("KILL SWITCH: back on air with slot %d", self.next_slot)
        if self.wait_until is not None and self.current is not None:
            if now < self.wait_until:
                return                       # on the pinned item's shot, until its second
            self.wait_until, self.seg_start = None, now
            if self.current.headline and self.current.show not in BARE_SHOWS | TICKER_AFTER:
                self.ticker.append((self.current.show, self.current.headline))     # "Happy Christmas", not before
            self._play_line(now)
            return
        if (pin := self._pin_due(now)) is not None:
            self._cut_to(pin, now)
            return
        if self.current is not None:
            if not self.current.lines:
                self._finish(now)
            elif self._line_done(now):
                self.line_idx += 1
                if self.line_idx < len(self.current.lines) and self._breaking_due():
                    self._interrupt(now)
                elif self.line_idx < len(self.current.lines):
                    if (pin := self._pin_within(now, self.current.lines[self.line_idx].duration_s or 0.0)) is not None:
                        self._cut_to(pin, now)               # its next line would run into the mark: on to the pin
                        return
                    self._play_line(now)
                else:
                    self._finish(now)
            elif self.current.type in CARDS and self._breaking_due():
                self._interrupt(now)
            if self.current is not None:
                return
            # It just ended: what follows starts in this same tick, or view() would show the test
            # card for a frame at every join.

        # Breaking news first, then whatever it interrupted.
        if self.buffer.breaking_ready():
            self._start(self.buffer.pop_breaking(), now)
            return
        if self.stash is not None:
            self._resume(now)
            return

        # The documentary has its own slot: the first news bumper from airs_at, within the window.
        if (self.last_type is SegmentType.bumper and schedule.show_at(now).airs_specials
                and documentary.due(self.world, now)):
            doc = self.buffer.pop_special("documentary")
            if doc is not None:
                self._start(doc, now)
                return

        # The night's documentary again, overnight: after the first test card from repeat_at.
        if self.last_type is SegmentType.testcard and documentary.repeat_due(self.world, now):
            rep = documentary.load_repeat(self.world)
            if rep is not None:
                self._start(rep, now)
                return

        # A finished special is aired at a break (a bumper, or overnight the test
        # card), between loops, in a show that airs specials, from the hour it was given.
        if self.last_type in _BREAKS and schedule.show_at(now).airs_specials:
            special = self.buffer.pop_special("special", now)
            if special is not None:
                self._start(special, now)
                return

        # Nothing playing: is the next slot ready?
        state = self.buffer.state_of(self.next_slot)
        if state is SegmentState.failed:
            log.warning("skipping failed slot %d", self.next_slot)
            self.next_slot += 1
            return
        seg = self.buffer.get_ready(self.next_slot)
        if seg is not None and seg.work.get("at_ts", 0.0) - now > PIN_HOLD_S:
            seg = None                       # a pinned item, too long before its mark to hold on it: the gap
        if seg is not None:
            # "Later on Channel 7" once an hour in the news, ahead of a bumper: only in a gap, it was
            # baked twenty times on 2026-10-31 and never aired, the buffer never ran dry.
            if (seg.type is SegmentType.bumper and seg.show == "news"
                    and now - self.programmes_at >= continuity.PROGRAMMES_EVERY_S):
                card = self.cont.pick("programmes", "news", now)
                if card is not None:
                    self._start(card, now)
                    return
            if seg.type is SegmentType.ad_break and not seg.lines and seg.part == "trails":
                seg = continuity.trails_break(seg, self._trails_s(seg, now), self.ads, self.cont, now)
            elif seg.type is SegmentType.ad_break and not seg.lines:
                seg = adverts.break_segment(seg, self.ads)     # its adverts are picked as it airs
                if seg.show in BREAK_HOOKS:                    # the show's own cards round them (a soap's parts)
                    seg = BREAK_HOOKS[seg.show](seg)
            if (not seg.work.get("at_ts") and seg.lines
                    and (pin := self._pin_within(now, seg.lines[0].duration_s or 0.0)) is not None):
                self._cut_to(pin, now)               # its first line would run into the mark: left out
                return
            self._start(seg, now)
            if not seg.lines:                    # an empty ad break (no adverts voiced yet): straight on
                self._finish(now)
                self.update(now)
            return

        # A gap: idents, cards and adverts in turn, then the filler card.
        item = self._gap_item(now)
        if item is not None:
            what = (item.work.get("advert", {}).get("business") if item.type is SegmentType.advert
                    else item.work.get("continuity", {}).get("kind"))
            log.info("gap: slot %d is %s; %s %r", self.next_slot, state.value if state else "unknown",
                     item.type.value, what)
            self._start(item, now)
            return

        # Filler.
        if self.filler_since is None:
            self.filler_since = now
            self._set_music(0.25)
            log.info("filler: slot %d is %s", self.next_slot, state.value if state else "unknown")
        elif now - self.filler_since > REPLAY_AFTER_S and self.last_weather is not None:
            self._start(self.last_weather, now, replay=True)

    def _trails_s(self, seg: Segment, now: float) -> float:
        """How long a show's trails (Show.trails) run, worked out as they come on: to the show's end, less what is
        left of the show after them (its closing), so the closing ends on the hour however the items before ran;
        at most producer.TRAILS_MAX_S."""
        from .producer import TRAILS_MAX_S

        fill_to = seg.work.get("fill_to")
        if not fill_to:
            return seg.target_s
        return min(TRAILS_MAX_S, fill_to - now - self.buffer.after_s(seg.slot_id, seg.show))

    def _gap_item(self, now: float) -> Segment | None:
        """The next thing in continuity.GAP_PATTERN that there is one of: an advert (while under
        max_in_a_row), an ident in this show's tune (never straight after a bumper), or a card."""
        show = schedule.show_at(now).id
        pattern = continuity.GAP_PATTERN
        for k in range(self.gap_n, len(pattern)):
            kind = pattern[k]
            if kind == "advert":
                seg = self.ads.pick() if self.ads_in_row < CONFIG.adverts.max_in_a_row else None
            elif kind == "ident" and k == 0 and self.last_type is SegmentType.bumper:
                seg = None
            else:
                seg = self.cont.pick(kind, show, now)
            if seg is not None:
                self.gap_n = k + 1
                return seg
        self.gap_n = len(pattern)
        return None

    # --------------------------------------------------------------- view

    def _active_cues(self, elapsed: float) -> tuple[dict[str, dict], float]:
        """Latest payload per cue kind at `elapsed`, plus age of the current chapter cue."""
        active: dict[str, dict] = {}
        chapter_at = 0.0
        for c in self.current.cues:            # cues are few; a linear pass per frame is fine
            if c.at_s <= elapsed + 1e-6:
                active[c.kind] = c.payload
                if c.kind == "chapter":
                    chapter_at = c.at_s
        return active, elapsed - chapter_at

    def _locator(self, seg: Segment, v: View, elapsed: float) -> str | None:
        """Where the news item is on the town's map (locator.py), while it is up: the whole of the wall's
        handover, and the first SHOW_S seconds out on location. Worked out once an item."""
        if not locator.wanted(seg, v.reporter):
            return None
        if self._locator_of[0] != seg.id:
            th = self.world.thread(seg.thread_id)
            self._locator_of = (seg.id, locator.place_of(seg, f"{th.title}. {th.status}" if th else "", v.backdrop))
        pid = self._locator_of[1]
        if pid is None:
            return None
        if v.mode == "studio" and v.shot == "wall":
            return pid
        if v.mode == "field":
            first = next((i for i, l in enumerate(seg.lines) if l.speaker in (*FIELD_REPORTERS, "guest")), 0)
            out_there = sum(l.duration_s or 0.0 for l in seg.lines[:first])
            return pid if 0 <= elapsed - out_there < locator.SHOW_S else None
        return None

    @staticmethod
    def _on_location(seg: Segment, v: View) -> None:
        """A special night's show, all of it out on location (Coastwide at the Bonfire): every link, guest
        and film at the one place, the presenters there instead of the studio, the fireworks in their window."""
        v.mode, v.backdrop, v.bonfire = "field", seg.work["location"], bool(seg.work.get("bonfire"))
        v.tod = seg.work.get("tod") or v.tod
        if not any(l.speaker in FIELD_REPORTERS for l in seg.lines):
            v.reporter = schedule.get(seg.show).lead             # Pat holds the mic; Clive comes and goes
        if seg.type not in (SegmentType.feature, SegmentType.vox_pop, SegmentType.review):
            v.tag = v.tag or "LIVE"
        start, end = seg.work.get("fireworks") or ("", "")
        v.fireworks = bool(start) and start <= v.clock < end

    def _studio_shot(self, seg: Segment, v: View) -> None:
        """Pick the studio framing for the current line.

        - Handing over to a field report: the anchor stands at the big wall with
          the location on it, until the reporter first speaks.
        - Introducing a special: the same, showing its first location.
        - Bulletins cut between the wide desk shot and a close-up, line by line.
        """
        handing_over = all(l.speaker not in (*FIELD_REPORTERS, "guest") for l in seg.lines[:self.line_idx + 1])
        if travelboard.is_travel(seg.brief) and seg.type is SegmentType.links:
            # The travel: whoever reads it stands at the wall, with the bus, the ferry and the tide on its screen.
            v.shot, v.wall_label, v.board = "wall", "TRAVEL", "travel"
            # Whoever reads it, between their lines too: the view's own presenter is the anchor, who isn't here.
            v.presenter = next((l.speaker for l in seg.lines if l.speaker != "guest"), v.presenter)
        elif seg.type in OUTSIDE and handing_over and v.backdrop and seg.show != "chamber":   # Dana stays in the room
            v.shot, v.wall_label = "wall", OUTSIDE[seg.type]
            v.presenter = v.speaker or v.presenter
        elif seg.type is SegmentType.documentary and self.line_idx == 0:
            first = next((c.payload.get("backdrop") for c in seg.cues if c.kind == "backdrop"), None)
            if first:
                v.shot, v.wall_label, v.backdrop = "wall", seg.work.get("strand") or "SPECIAL REPORT", first
        elif seg.type is SegmentType.bulletin and self.line_idx % 2 == 1 and v.speaker == "anchor":
            v.shot = "close"            # the close-up is of the anchor: never someone else's voice
        elif seg.type is SegmentType.sofa and self.line_idx % 3 == 2:
            v.shot = "close"            # the sofa holds the two-shot longer, then cuts in
        elif seg.type in INTERVIEW_SET and self.line_idx > 0 and self.line_idx % 4 != 0:
            v.shot = "close"            # an interview: open wide, then singles on whoever speaks

    def _people(self, seg: Segment) -> list:
        """Who sits on the interview set: the presenters who speak, then the guest (on the late
        couch, the new guest and then the one who stayed on and moved down). On the phone-in, the
        studio guest sits at the desk all hour, and a caller is on the phone, not on the set."""
        if self._cast_of[0] != seg.id:
            hosts: list = []
            guests: list = [g for g in (seg.work.get("studio_guest"),) if g]
            for l in seg.lines:
                if l.speaker == "guest" and seg.work.get("caller") and l.guest_name == seg.work["caller"]:
                    continue
                c = self.world.presenter_named(l.guest_name) if l.speaker == "guest" else None
                if c and (c.id, None) not in hosts:
                    hosts.append((c.id, None))       # a presenter as a guest sits in the guest chair
                elif l.speaker == "guest" and not c:
                    if l.guest_name not in guests:
                        guests.append(l.guest_name)
                elif l.speaker not in (*FIELD_REPORTERS, "weather") and (l.speaker, None) not in hosts:
                    hosts.append((l.speaker, None))
            # The show's own presenters keep their seats, in the order of its cast, whoever speaks first: seated by
            # first speaker, Nigel took Maggie's seat in six of The Kettle's On's items and Elis Tegan's once
            # (2026-11-24). A presenter sitting in as a guest, and anyone outside the cast, follows in speaking order.
            cast = schedule.get(seg.show).cast
            as_guest = {c for c, _ in hosts if c not in {l.speaker for l in seg.lines}}
            hosts.sort(key=lambda h: cast.index(h[0]) if h[0] in cast and h[0] not in as_guest else len(cast))
            stayed = seg.work.get("couch")
            if seg.work.get("seats"):         # booked to sit on the set all show (a quiz's teams), in order
                guests = list(seg.work["seats"]) + [g for g in guests if g not in seg.work["seats"]]
            if seg.show == "chamber":         # the mayor in her chair first, then up to three at the horseshoe
                guests = sorted(guests, key=lambda g: g != council.CHAIR)
            guests = (sorted(guests[:2], key=lambda g: g == stayed) if stayed
                      else guests[:4] if seg.show == "chamber" else guests[:3] if seg.show == "panel"
                      else guests[:SEATS[seg.show]] if seg.show in SEATS else guests[:1])
            if seg.show == "rockpool":       # Gully is always on Poppy's arm; Hugh or a visitor takes the third seat
                hosts = [("kids", None), ("gully", None)] + [h for h in hosts if h[0] not in ("kids", "gully")]
                self._cast_of = (seg.id, (hosts + [("guest", g) for g in guests])[:3])
                return self._cast_of[1]
            self._cast_of = (seg.id, hosts[:2] + [("guest", g) for g in guests])
        return self._cast_of[1]

    def view(self, now: float | None = None) -> View:
        now = now or schedule.now()
        local = time.localtime(now)
        gone = self.weather_head[0] if self.weather_head and now - self.weather_head[1] > TICKER_WEATHER_S else None
        v = View(clock=time.strftime("%H:%M", local), ticker=[h for e in self.ticker if e != gone for h in e[1:]],
                 buffer_depth_s=self.buffer.ready_depth_s(), slot_id=self.next_slot,
                 tod=time_of_day(now),               # by the sun (sun.py); the sky, the forecast's (forecast.py)
                 weather=forecast.sky_at(self.world, datetime.fromtimestamp(now)))
        on_air = schedule.show_at(now)
        v.show = on_air.id
        v.bare = v.show in BARE_SHOWS
        seg = self.current
        v.held = self.holding
        if seg is None:
            v.mode = "filler" if self.filler_since is not None else "testcard"
            waited = now - self.filler_since if self.filler_since else 0.0
            v.status = f"slot {self.next_slot}: {self.buffer.state_of(self.next_slot) or 'not planned'} ({waited:.0f}s)"
            if self.last_weather:
                mp = next((c.payload for c in self.last_weather.cues if c.kind == "map_state"), {})
                v.map_state, v.temp_c = mp.get("state"), mp.get("temp_c")
            return v

        elapsed = now - self.seg_start
        cues, v.chapter_age_s = self._active_cues(elapsed)
        line = seg.lines[self.line_idx] if self.line_idx < len(seg.lines) else None
        v.speaker = line.speaker if line else None
        v.mood = (line.mood or "") if line else ""
        v.reporter = next((l.speaker for l in seg.lines if l.speaker in FIELD_REPORTERS), "reporter")
        v.guest_name = line.guest_name if line else None
        as_presenter = self.world.presenter_named(v.guest_name) if v.speaker == "guest" else None
        if as_presenter:                     # a presenter as a guest is drawn as themselves,
            v.speaker, v.guest_name = as_presenter.id, None             # captioned as the script has them
            v.lower_third = (as_presenter.name, (line.guest_role if line else None) or as_presenter.role)
        v.replay = self.replaying
        v.repeat = seg.repeat
        v.show = seg.show
        v.bare = v.show in BARE_SHOWS           # what is playing, if it started before its slot
        v.breaking = seg.type is SegmentType.breaking
        if seg.show == "rockpool":           # no news on the children's ticker: their own items, or the title
            v.ticker = [h for s, h in self.ticker if s == "rockpool"]
        if line and line.mouth_env:
            i = int((now - self.line_start) / ENV_WINDOW_S)
            v.mouth = line.mouth_env[i] if 0 <= i < len(line.mouth_env) else 0.0
            v.talking = v.mouth > 0.08
        lt = cues.get("lower_third")
        if lt and seg.show in TICKER_AFTER and seg.headline and lt.get("title") == seg.headline:
            lt = {"title": lt.get("subtitle") or "", "subtitle": channel.CURRENT.name}    # the tag, never the result
        if not as_presenter:
            v.lower_third = (lt.get("title", ""), lt.get("subtitle", "")) if lt else None
        if self.wait_until is not None:      # a pinned item held on: its caption at its mark (the 12-04 bells said
            v.lower_third = None             # "Happy Christmas" under a silent Dana at 23:59)
        mp = cues.get("map_state", {})
        v.map_state, v.temp_c = mp.get("state"), mp.get("temp_c")
        v.backdrop = cues.get("backdrop", {}).get("backdrop")
        v.chapter = cues.get("chapter")
        if seg.type is SegmentType.documentary:
            v.mode = "studio" if v.speaker == "anchor" else "special"
            if v.mode == "special":
                v.presenter = documentary.presenter(seg)
            v.strand = seg.work.get("strand", "")
            v.archive = (line.archive or "") if line else ""
        elif v.breaking and self.line_idx == 0:
            v.mode, v.speaker = "breaking", None             # the sting, under the BREAKING NEWS card
        elif seg.type is SegmentType.testcard:
            v.mode, v.speaker = "testcard", None
            if self._resume_of[0] != seg.id:         # once a card, not thirty times a second
                self._resume_of = (seg.id, schedule.next_start(on_air.id, now))
            v.show, v.resume_at = on_air.id, self._resume_of[1]
        elif seg.type is SegmentType.film and seg.work.get("film"):
            v.mode, v.speaker, v.show = "film", None, on_air.id
            v.film = (seg.work["film"], elapsed)
        elif seg.type is SegmentType.teletext:
            page, prev, since = teletext.on_screen(seg.work.get("teletext") or {}, elapsed)
            v.mode, v.speaker, v.show = "teletext", None, on_air.id
            v.teletext = {"page": page, "prev": prev, "since": since, "now": now}
        else:
            v.mode = {
                SegmentType.bumper: "bumper",
                SegmentType.weather: "weather",
                SegmentType.bulletin: "studio",
                SegmentType.sofa: "studio",
                SegmentType.field_report: "field" if v.speaker in FIELD_REPORTERS else "studio",
                SegmentType.advert: "advert",
                SegmentType.ad_break: "advert",
                SegmentType.continuity: "ident" if self._kind() == "ident" else "notice",
            }.get(seg.type, "studio")
            if seg.type in (SegmentType.feature, SegmentType.vox_pop, SegmentType.review):
                v.mode = "field" if line and line.speaker in (*FIELD_REPORTERS, "guest") else "studio"
        if seg.type in INTERVIEW_SET or (v.mode == "studio" and seg.show in ("magazine", "late", "sport", "inquiry", "quayside", "panel",
                                                                             "chamber")):
            sports = seg.type is SegmentType.sport or seg.show == "sport"
            v.set, v.people = "sports" if sports else "interview", self._people(seg)
            v.set_id = seg.work.get("set", "")
            if seg.type not in INTERVIEW_SET:            # back from a film: the presenters, not its resident
                v.people = [p for p in v.people if p[0] != "guest"]
            v.presenter = next((p for p, _ in v.people if p != "guest"), v.presenter)
        v.tag = {SegmentType.field_report: "LIVE", SegmentType.vox_pop: "VOX POP", SegmentType.review: "REVIEW"}.get(
            seg.type, "")
        if seg.show == "outabout" and seg.type is SegmentType.field_report:
            v.tag = ""                       # Meg's pieces to camera are filmed, not live
        megs = [i for i, l in enumerate(seg.lines) if l.speaker == "travel"]
        if (seg.type is SegmentType.review and seg.work.get("review") and megs and self.line_idx >= megs[-1]
                and v.speaker == "travel"):
            v.verdict = seg.work["review"]   # the stars go up as she gives them, never over the owner's head
        if seg.show == "outabout" and v.mode == "studio":
            v.mode = "field"                 # no studio on Out and About, even between lines
        if seg.work.get("location") and v.mode in ("studio", "field"):
            self._on_location(seg, v)
        if seg.type is SegmentType.continuity:
            v.continuity = dict(seg.work.get("continuity") or {})
        if seg.type is SegmentType.ad_break and (cues.get("advert") or {}).get("card"):
            v.continuity = dict(cues["advert"]["card"])        # a show's trails: the card on now, as in a gap
            v.mode = "ident" if v.continuity.get("kind") == "ident" else "notice"
        elif seg.type in (SegmentType.advert, SegmentType.ad_break):
            v.advert = dict(cues.get("advert") or seg.work.get("advert", {}))     # a break: the advert airing now
            owner = self.world.presenter_named(v.advert.get("owner"))
            v.advert["owner_id"] = owner.id if owner else "guest"     # Gordon's ghost tours: Gordon
        if seg.show in OVERLAY_HOOKS:          # a show from outside this package: its box, at this line
            v.overlay = OVERLAY_HOOKS[seg.show](seg, self.line_idx)
        if seg.show in VIEW_HOOKS:             # and its own say over the view
            VIEW_HOOKS[seg.show](seg, v, self.line_idx)
        if seg.type is SegmentType.call and seg.work.get("caller"):
            v.caller = (seg.work["caller"], seg.work.get("caller_from", ""))
            if line and line.guest_name == v.caller[0] and line.mouth_env:
                i = int((now - self.line_start) / ENV_WINDOW_S)
                v.wave = line.mouth_env[max(0, i + 1 - WAVE_WINDOWS):max(0, i + 1)]
        for name in {v.guest_name, (v.advert or {}).get("owner"), *(n for w, n in v.people if w == "guest")} - {None}:
            p = self.world.person_by_name(name)
            v.guests[name] = (self.world.voice_for("guest", name), p.role if p else "", p.age if p else "")
        if as_presenter is None and v.speaker == "guest" and v.guest_name and seg.type is not SegmentType.documentary:
            p = self.world.person_by_name(v.guest_name)
            v.lower_third = (v.guest_name, line.guest_role or (p.role if p else "Port Wexley"))
        if seg.show in BANNER_S and elapsed > BANNER_S[seg.show]:
            v.lower_third = None                 # on at the item's start, then clear: the set has something to show
        if (seg.type in OUTSIDE and v.mode == "studio" and not as_presenter
                and any(l.speaker in (*FIELD_REPORTERS, "guest") for l in seg.lines[:self.line_idx])):
            v.lower_third = None                 # back in the studio after the piece: the caption was the reporter's
            #                                      ("Miles Okafor, live from the fish quay" over Howard, 2026-11-28)
        if v.mode == "studio":
            self._studio_shot(seg, v)
        v.slot_id = seg.slot_id
        v.locator = self._locator(seg, v, elapsed)
        label = {SegmentType.documentary: "DOCUMENTARY" if documentary.is_documentary(seg) else "SPECIAL",
                 SegmentType.breaking: "BREAKING",
                 SegmentType.advert: "ADVERT", SegmentType.continuity: "CONTINUITY",
                 SegmentType.ad_break: f"BREAK slot {seg.slot_id}"}.get(
                     seg.type, f"slot {seg.slot_id}")
        v.status = f"{label} " \
                   f"{seg.type.value} line {self.line_idx + 1}/{len(seg.lines)}"
        return v
