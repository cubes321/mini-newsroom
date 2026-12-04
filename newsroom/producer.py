"""The producer plans the rundown ahead of the clock.

It keeps a cursor: when the next slot it plans is expected to start. On every
tick the cursor is worked out afresh from what is really queued (what is left
of the segment on air, plus the unplayed slots: real lengths once voiced,
targets before), then enough slots are submitted to cover `horizon_s`.
Segments often run shorter or longer than their targets, so a cursor that
only ever added targets would drift away from the clock; one that "corrected"
by each slot's drift double-counted it, and ran an hour ahead in a real run.

Which show a slot belongs to comes from the schedule at the slot's nominal
start (`schedule.show_at(cursor_ts)`), not from the current time, because
planning runs up to the horizon ahead. Each show runs its own pattern; when
the show changes, the new one starts from the top of its pattern, so it
opens on its bumper. The switch lands on a segment boundary near the hour.

A show with a closing (the magazine, the talk show) plans it once when the
time left before the hour is about the closing's length, then signs off: the
next show starts straight after, a little early rather than after a goodbye.
An ad break between a guest's two parts belongs to the guest: the closing
never lands on it, and it counts towards the guest's run.

A show can hand over within its own time (Show.then): once its order up to the loop is planned, the rest of its time
is the other show's, which opens on its bumper and closes as its own. Channel 8's film does it for the late news
when the film is short (entertainment/movie_night.py). With less than THEN_MIN_S left, the first show carries on.
"""
from __future__ import annotations

import logging
import re
import time
from collections.abc import Callable
from dataclasses import replace

from . import schedule
from .buffer import Buffer
from .models import Segment

log = logging.getLogger(__name__)

# A brief about the coming weekend (not "(at the weekend: ...)", which says what to do on one)
_WEEKEND = re.compile(r"(?<!at )\bthe weekend\b", re.I)
THEN_MIN_S = 300.0              # a handover (Show.then) with less of the show's time left than this doesn't happen


class Producer:
    def __init__(self, buffer: Buffer, horizon_s: float, start_ts: float | None = None) -> None:
        self.buffer = buffer
        self.horizon_s = horizon_s
        self.next_slot = 0
        self.cursor_ts = start_ts or schedule.now()
        self.on_air_left: Callable[[float], float] | None = None   # the player: seconds left on air
        self._planned_until = self.cursor_ts
        self._show: str | None = None
        self._on: schedule.Show | None = None    # that show itself: a special night's variant has its id
        self._pos = 0                      # position within the current show's pattern
        self._item_pos: int | None = None   # the last item's place in it (None: a closing item)
        self._ends = 0.0                   # when the current show's time in the schedule is up
        self._closing: list[schedule.Item] = []    # closing items still to plan
        self._closed = False               # the current show has planned its closing
        self._briefs_given: dict = {}      # per type: how many of the show's briefs were handed out
        self._first_part = -1              # the last slot a "cont" part would carry on from
        self._keyed: dict[str, int] = {}   # this show's items by their key (schedule.Item.key): slot ids

    def _show_now(self) -> schedule.Show:
        """The show to plan for. The producer stays with its show until that show's own end, and
        only then asks the schedule what is next, at the later of the cursor and that end:
        the cursor is an estimate that can move back across the hour (a segment ran short), and a
        show once left must stay left."""
        cur = self._on
        if cur is None:
            return schedule.show_at(self.cursor_ts)
        if self._closing:
            return cur
        if (cur.then and not self._closed and self._pos >= cur.loop_from and cur.then in schedule.SHOWS
                and self._ends - self.cursor_ts >= THEN_MIN_S):
            return schedule.SHOWS[cur.then]       # the rest of its time is the other show's
        over = self.cursor_ts >= self._ends
        if over and cur.closing and not self._closed and self._pos >= 2:
            return cur                    # the hour turned during a long item: the goodbye runs a little over
        if over or self._closed:
            return schedule.show_at(max(self.cursor_ts, self._ends))
        return cur

    @staticmethod
    def _closes_from(show: schedule.Show) -> int:
        """The first place in the order where the show may close: after its opening two, or, for a show whose
        whole order must air (a soap's scenes), not before the loop."""
        return max(2, show.loop_from) if show.whole_order else 2

    @staticmethod
    def _continues(show: schedule.Show, pos: int) -> bool:
        """The item at `pos` carries on the one before: a guest's second part, or the break before it."""
        item = show.item(pos)
        return item.part == "cont" or (item.type is schedule.T.ad_break and show.item(pos + 1).part == "cont")

    def _run_s(self, show: schedule.Show) -> float:
        """The next item's length, with the parts that continue it: close now if less than half would fit."""
        pos = self._pos
        run = show.target_for(show.item(pos))
        while self._continues(show, pos + 1):
            pos += 1
            run += show.target_for(show.item(pos))
        return run

    def _next_item(self, show: schedule.Show) -> schedule.Item:
        self._item_pos = None                     # the item's place in the show's order: None for the closing
        if self._closing:
            return self._closing.pop(0)
        if show.closing and not self._closed and self._pos >= self._closes_from(show) and (
                self.cursor_ts >= self._ends or (show.once and self._pos >= len(show.pattern)) or (
                not self._continues(show, self._pos)           # a guest's second part is never cut
                and self.cursor_ts + self._run_s(show) / 2 + show.closing_s >= self._ends)):
            log.info("schedule: %s closing from slot %d", show.id, self.next_slot)
            self._closing = [schedule.as_item(e) for e in show.closing]
            self._closed = True
            return self._closing.pop(0)
        item = show.item(self._pos)
        self._item_pos = self._pos
        self._pos += 1
        angles = show.briefs.get(item.type)
        if angles and not item.brief:
            n = self._briefs_given.get(item.type, 0)
            # Not the weekend from Sunday to Wednesday: Monday's Morning Tide was given "the weekend ahead" and said
            # "the weekend is nearly here" (2026-11-23). The next angle instead.
            early = time.localtime(self.cursor_ts).tm_wday in (6, 0, 1, 2)
            for _ in range(len(angles) if early else 0):
                if not _WEEKEND.search(angles[n % len(angles)]):
                    break
                n += 1
            self._briefs_given[item.type] = n + 1
            item = replace(item, brief=angles[n % len(angles)])
        return item

    def plan_one(self) -> Segment:
        show = self._show_now()
        if show.id != self._show:
            if self._show is not None:
                log.info("schedule: %s -> %s from slot %d", self._show, show.id, self.next_slot)
            if not (self._on and show.id == self._on.then):     # a handover keeps the first show's end: the
                self._ends = schedule.show_end(max(self.cursor_ts, self._ends))    # schedule never names the second
            self._show, self._on, self._pos, self._closing, self._closed = show.id, show, 0, [], False
            self._briefs_given, self._keyed = {}, {}
        item = self._next_item(show)
        seg = Segment(
            slot_id=self.next_slot,
            type=item.type,
            target_s=show.target_for(item),
            nominal_start_ts=self.cursor_ts,
            priority=0,
            show=show.id,
            part=item.part,
            brief=item.brief,
        )
        if self._item_pos is not None:                    # tonight's running order is keyed by it (rundown.py)
            seg.work["order_pos"] = self._item_pos
        if show.location:                                 # a special night: the whole show out there
            seg.work["location"] = show.location
            if show.fireworks:
                seg.work["fireworks"] = list(show.fireworks)
            if show.tod:
                seg.work["tod"] = show.tod
            if show.bonfire:
                seg.work["bonfire"] = True
        if item.key:
            self._keyed[item.key] = seg.slot_id
        if item.after and (first := self._keyed.get(item.after)) is not None:
            seg.work["after"] = first                     # written first (workers._first_part_pending)
        if item.part == "cont":
            seg.work["first_part"] = self._first_part     # the guest's first part, before any break
            if not self._closing and show.item(self._pos).part == "couch":
                seg.work["stays_on"] = True               # no goodbye: they stay on the couch
        elif item.part == "couch":
            seg.work["first_part"] = seg.slot_id - 1      # the guest who stays on: their last part
        # A second part carries on the last interview, whatever came between: The Inquiry has a film
        # and a vox pop before its guest's part two, which on 2026-10-30 was written as a fresh interview.
        if item.type is schedule.T.interview and item.part not in ("cont", "couch"):
            self._first_part = seg.slot_id
            if self._item_pos is not None and self._continues(show, self._pos):
                seg.work["continues"] = True              # part one: they're back after the break
        self.buffer.submit(seg)
        self.next_slot += 1
        self.cursor_ts += seg.target_s
        self._planned_until = self.cursor_ts
        return seg

    def tick(self, now: float | None = None) -> int:
        """Submit slots until the plan covers now + horizon. Returns how many were added."""
        now = now or schedule.now()
        added = 0
        # Plan against seconds of unplayed content, not nominal clock time:
        # segments often run shorter than their targets, and a clock-based
        # horizon would over-plan in a burst after a run of early finishes.
        on_air = self.on_air_left(now) if self.on_air_left else 0.0
        self.cursor_ts = now + on_air + self.buffer.pending_depth_s()
        while self.buffer.pending_depth_s() < self.horizon_s and added < 20:
            self.plan_one()
            added += 1
        if added:
            log.debug("producer planned %d slot(s); next=%d planned_until=+%.0fs",
                      added, self.next_slot, self._planned_until - now)
        return added
