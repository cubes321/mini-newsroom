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

A pinned item (Show.pinned, Item.at) is planned where the next item would run past its mark, with the mark as its
nominal start, and the cursor never goes back before the pin's end while it waits: what follows is written as after
it. The player puts it on at that second (player.py): it cuts what overran, or holds on the shot until then.

A show can hand over within its own time (Show.then): once its order up to the loop is planned, the rest of its time
is the other show's, which opens on its bumper and closes as its own. Channel 8's film does it for the late news
when the film is short (entertainment/movie_night.py). With less than THEN_MIN_S left, the first show carries on.

A show with trails (Show.trails) airs its order once. When the order is planned, the time left before its closing is
one break, an `ad_break` item of part "trails" sized to it (at least TRAILS_MIN_S, at most TRAILS_MAX_S), which the
player fills as it airs with the channel's cards and adverts up to the show's end, less what is left of the show after
it (`work["fill_to"]`); then the closing. With Show.trails_last the break comes after the closing instead, filled to
the show's end: a drama whose closing is its last scene and its credits runs whole, and the channel's break follows
it. A show whose order depends on tonight's booking is asked for it as it starts (schedule.TONIGHT).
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
PIN_LATE_S = 30.0               # a pinned item (Show.pinned) whose mark is further gone than this is left out
TRAILS_MIN_S = 40.0             # less time than this after a show's order (Show.trails): straight to its closing
TRAILS_MAX_S = 300.0            # the most of it a break takes; past that the closing airs early and the next show starts
                                # early, as any show's does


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
        self._tail = False                 # the current show (Show.trails) has planned its break after its order
        self._base: schedule.Show | None = None    # the current show as the schedule has it, before schedule.TONIGHT
        self._briefs_given: dict = {}      # per type: how many of the show's briefs were handed out
        self._first_part = -1              # the last slot a "cont" part would carry on from
        self._keyed: dict[str, int] = {}   # this show's items by their key (schedule.Item.key): slot ids
        self._pinned: set[float] = set()   # the marks of the pinned items planned (or passed)
        self._pin_floor = 0.0              # the last pinned item's nominal end: the cursor's floor until it airs
        self._tick_at: tuple[float, float] | None = None   # in a tick: (now + what is left on air, now)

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
        if cur.trails_last and self._closed and not self._tail and self._ends - self.cursor_ts >= TRAILS_MIN_S:
            return cur                    # its trails, after its closing (Show.trails_last)
        if over or self._closed:
            return schedule.show_at(max(self.cursor_ts, self._ends))
        return cur

    @staticmethod
    def _tonight(show: schedule.Show) -> schedule.Show:
        """Tonight's order for `show`, from tonight's booking (schedule.TONIGHT), or the show as it stands."""
        if hook := schedule.TONIGHT.get(show.id):
            try:
                return hook(show)
            except Exception:                                     # the show as it stands rather than none
                log.exception("schedule: %s's order for tonight failed; its order as it stands", show.id)
        return show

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
        if show.trails_last and self._closed and not self._tail:          # _show_now: there is room for them
            self._tail = True
            left = min(TRAILS_MAX_S, self._ends - self.cursor_ts)
            log.info("schedule: %s has closed; %d s of trails from slot %d", show.id, left, self.next_slot)
            return schedule.Item(schedule.T.ad_break, part="trails", brief="trails", target_s=round(left))
        done = (show.once or show.trails) and self._pos >= len(show.pattern)     # its order airs once, and it has
        if show.trails and not show.trails_last and done and show.closing and not self._closed and not self._tail:
            self._tail = True
            left = min(TRAILS_MAX_S, self._ends - self.cursor_ts - show.closing_s)
            if left >= TRAILS_MIN_S:
                log.info("schedule: %s has planned its order; %d s of trails from slot %d", show.id, left,
                         self.next_slot)
                return schedule.Item(schedule.T.ad_break, part="trails", brief="trails", target_s=round(left))
        if show.closing and not self._closed and self._pos >= self._closes_from(show) and (
                self.cursor_ts >= self._ends or done or (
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

    def _pin_due(self, show: schedule.Show) -> tuple[schedule.Item, float] | None:
        """The show's pinned item to plan now, with its mark: when the next item would run past the mark (half its
        length, as the closing's test has it). Lengths as they will air (buffer.expected_depth_s): what is planned
        but unwritten at the share of its target the show's written items reach, not the targets the cursor goes by,
        or the pin is placed minutes before the items in front of it end. Never between a guest's two parts. Placed
        late, after items that will run past the mark, it is still placed: the player cuts to it on the second. Left
        out only when its mark has gone by the clock (not by a guess), or it falls after the show's end."""
        if self._closing or not show.pinned or (self._pos and self._continues(show, self._pos)):
            return None
        ahead, ratio, now = self.cursor_ts, 1.0, self.cursor_ts
        if self._tick_at is not None:
            depth, ratio = self.buffer.expected_depth_s(show.id)
            ahead, now = self._tick_at[0] + depth, self._tick_at[1]
        for item in show.pinned:
            mark = schedule.mark_ts(item.at, self.cursor_ts)
            if mark in self._pinned or mark >= self._ends:
                continue
            if mark < now - PIN_LATE_S:
                self._pinned.add(mark)
                log.warning("schedule: %s's pinned %s at %s has gone by; left out", show.id, item.key or "item", item.at)
                continue
            if ahead + self._run_s(show) * ratio / 2 >= mark:
                self._pinned.add(mark)
                return item, mark
        return None

    def plan_one(self) -> Segment:
        show = self._show_now()
        if show.id != self._show:
            if self._show is not None:
                log.info("schedule: %s -> %s from slot %d", self._show, show.id, self.next_slot)
            if not (self._on and show.id == self._on.then):     # a handover keeps the first show's end: the
                self._ends = schedule.show_end(max(self.cursor_ts, self._ends))    # schedule never names the second
            self._base = show
            show = self._tonight(show)
            self._show, self._on, self._pos, self._closing, self._closed = show.id, show, 0, [], False
            self._tail = False
        elif show is self._on and not self._closed and show.id in schedule.TONIGHT:
            show = self._on = self._tonight(self._base)            # a booking made since the show started counts
            self._briefs_given, self._keyed = {}, {}
        pinned = self._pin_due(show)
        if pinned:
            item, self._item_pos = pinned[0], None
            self.cursor_ts = pinned[1]
        else:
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
        if item.part == "trails":
            seg.work["fill_to"] = self._ends              # the player fills it to the show's end, less its closing
            if show.trails_last:
                seg.work["after_closing"] = True          # the show is over: the break opens on the channel's ident
        if show.location:                                 # a special night: the whole show out there
            seg.work["location"] = show.location
            if show.fireworks:
                seg.work["fireworks"] = list(show.fireworks)
            if show.tod:
                seg.work["tod"] = show.tod
            if show.bonfire:
                seg.work["bonfire"] = True
        if pinned:
            seg.work["at_ts"], seg.work["pin"] = pinned[1], item.key
            if item.beat_s:
                seg.work["beat_s"] = item.beat_s
            self._pin_floor = pinned[1] + seg.target_s
            log.info("schedule: %s pins slot %d (%s) at %s", show.id, seg.slot_id, item.key or item.type.value,
                     time.strftime("%H:%M:%S", time.localtime(pinned[1])))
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
        # A pinned item waiting for its mark: what follows it starts after it, however early the rest runs.
        self.cursor_ts = max(now + on_air + self.buffer.pending_depth_s(), self._pin_floor)
        self._tick_at = (now + on_air, now)
        try:
            while self.buffer.pending_depth_s() < self.horizon_s and added < 20:
                self.plan_one()
                added += 1
        finally:
            self._tick_at = None
        if added:
            log.debug("producer planned %d slot(s); next=%d planned_until=+%.0fs",
                      added, self.next_slot, self._planned_until - now)
        return added
