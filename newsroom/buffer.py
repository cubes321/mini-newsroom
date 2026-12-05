"""The buffer between generation and playout.

Two halves:
- Intake: a PriorityQueue of jobs ordered by (deadline, priority). Workers
  pull from it. A documentary job has priority 9 and a far deadline, so it
  only runs when nothing live is waiting.
- Ready side: a dict keyed by slot id. The player asks "is slot N ready?"
  rather than "give me the next thing", so one slow segment never hides a
  finished one behind it.
- Side pockets for what airs outside the rundown: specials (after a bumper)
  and breaking news (at the next line boundary, see player.py).

Everything here is thread-safe; nothing here blocks for long.
"""
from __future__ import annotations

import logging
import queue
import threading
import time
from collections import deque
from dataclasses import dataclass, field

from .models import Segment, SegmentState, SegmentType

log = logging.getLogger(__name__)

TRANSITIONS_KEPT = 5000           # about two nights of state changes


@dataclass(order=True)
class Job:
    deadline: float
    priority: int
    segment: Segment = field(compare=False)


def seg_format(seg: Segment) -> str:
    """'special' (five minutes, at a break) or 'documentary' (fifteen, in the nightly slot)."""
    return seg.work.get("format", "special")


class Buffer:
    def __init__(self) -> None:
        self._q: queue.PriorityQueue[Job] = queue.PriorityQueue()
        self._lock = threading.Lock()
        self._segments: dict[int, Segment] = {}      # every slot we know about
        self._ready: dict[int, Segment] = {}         # subset in state ready
        self._specials_ready: list[Segment] = []     # side pocket: specials waiting for a bumper boundary
        self._breaking_ready: list[Segment] = []     # side pocket: breaking news waiting for a line boundary
        self._breaking_n = 0
        # (ts, slot, state) for logs/soak: the recent ones only, as forget() never trimmed it
        self.transitions: deque[tuple[float, int, str]] = deque(maxlen=TRANSITIONS_KEPT)

    # ------------------------------------------------------------- intake

    def submit(self, seg: Segment) -> None:
        with self._lock:
            if seg.slot_id in self._segments:
                return
            seg.state = SegmentState.planned
            self._segments[seg.slot_id] = seg
            self.transitions.append((time.time(), seg.slot_id, seg.state))
        self._q.put(Job(seg.nominal_start_ts, seg.priority, seg))
        log.debug("submitted slot %d %s due %.0fs", seg.slot_id, seg.type.value, seg.nominal_start_ts - time.time())

    def submit_special(self, seg: Segment) -> None:
        """A commissioned special: lowest priority, far deadline, outside the rundown."""
        with self._lock:
            seg.state = SegmentState.planned
            self._segments[seg.slot_id] = seg
            self.transitions.append((time.time(), seg.slot_id, seg.state))
        self._q.put(Job(seg.nominal_start_ts, seg.priority, seg))
        log.info("special commissioned: %r", seg.headline)

    def submit_breaking(self, seg: Segment) -> None:
        """Breaking news: ahead of every planned slot, even overdue ones (their deadlines are
        timestamps, these are small counters), and in the order the tips came in."""
        with self._lock:
            seg.state = SegmentState.planned
            self._segments[seg.slot_id] = seg
            self.transitions.append((time.time(), seg.slot_id, seg.state))
            self._breaking_n += 1
            n = self._breaking_n
        self._q.put(Job(float(n), -1, seg))
        log.info("breaking news commissioned: %r", seg.work.get("tip", "")[:80])

    def breaking_ready(self) -> bool:
        with self._lock:
            return bool(self._breaking_ready)

    def pop_breaking(self) -> Segment | None:
        with self._lock:
            return self._breaking_ready.pop(0) if self._breaking_ready else None

    def requeue(self, seg: Segment) -> None:
        """Put a multi-stage job back for its next stage; live jobs get served in between."""
        self._q.put(Job(seg.nominal_start_ts, seg.priority, seg))

    def special_pending(self, fmt: str | None = None) -> bool:
        """True while a special or documentary (or only one `fmt`) is being made or waiting to air."""
        with self._lock:
            return any(s.type is SegmentType.documentary and s.state not in (SegmentState.done, SegmentState.failed)
                       and (fmt is None or seg_format(s) == fmt) for s in self._segments.values())

    def specials_waiting(self) -> list[Segment]:
        """Finished specials and documentaries not yet aired (continuity trails them)."""
        with self._lock:
            return list(self._specials_ready)

    def pop_special(self, fmt: str = "special", now: float | None = None) -> Segment | None:
        """The first ready piece of one format: specials air at breaks from their `airs_from`
        (schedule.special_slot), documentaries in their slot."""
        with self._lock:
            for i, s in enumerate(self._specials_ready):
                if seg_format(s) == fmt and (now is None or s.work.get("airs_from", 0.0) <= now):
                    return self._specials_ready.pop(i)
            return None

    def next_job(self, timeout: float = 0.5) -> Segment | None:
        try:
            return self._q.get(timeout=timeout).segment
        except queue.Empty:
            return None

    # -------------------------------------------------------------- state

    def mark(self, seg: Segment, state: SegmentState, error: str | None = None) -> None:
        with self._lock:
            seg.state = state
            seg.error = error
            self._segments[seg.slot_id] = seg
            if state is SegmentState.ready and seg.type is SegmentType.documentary:
                self._specials_ready.append(seg)
            elif state is SegmentState.ready and seg.type is SegmentType.breaking:
                self._breaking_ready.append(seg)
            elif state is SegmentState.ready:
                self._ready[seg.slot_id] = seg
            elif seg.slot_id in self._ready and state not in (SegmentState.playing,):
                self._ready.pop(seg.slot_id, None)
            self.transitions.append((time.time(), seg.slot_id, state))
        lvl = logging.WARNING if state is SegmentState.failed else logging.INFO
        log.log(lvl, "slot %d %s -> %s%s", seg.slot_id, seg.type.value, state.value, f" ({error})" if error else "")

    def get_ready(self, slot_id: int) -> Segment | None:
        with self._lock:
            return self._ready.get(slot_id)

    def state_of(self, slot_id: int) -> SegmentState | None:
        with self._lock:
            seg = self._segments.get(slot_id)
            return seg.state if seg else None

    def segment(self, slot_id: int) -> Segment | None:
        with self._lock:
            return self._segments.get(slot_id)

    def forget(self, slot_id: int) -> None:
        """Drop a finished slot so memory doesn't grow over a long run."""
        with self._lock:
            self._segments.pop(slot_id, None)
            self._ready.pop(slot_id, None)

    # ------------------------------------------------------------ metrics

    def ready_depth_s(self) -> float:
        """Seconds of finished audio waiting to play. The segment on air stays in `_ready` (mark())
        but isn't waiting: counted, it made a short queue look healthy."""
        with self._lock:
            return sum(s.duration_s for s in self._ready.values() if s.state is not SegmentState.playing)

    def pending_depth_s(self) -> float:
        """Seconds of content not yet played: real duration when ready, target otherwise.

        This is what the producer plans against, so a burst of early-finishing
        segments cannot make it over-plan.
        """
        unplayed = (SegmentState.planned, SegmentState.scripted, SegmentState.voiced, SegmentState.ready)
        with self._lock:
            return sum(
                # An ad break is ready before it has lines (they are picked as it airs): its target.
                s.duration_s if s.state is SegmentState.ready and s.lines else s.target_s
                for s in self._segments.values()
                if s.state in unplayed and s.type not in (SegmentType.documentary, SegmentType.breaking)
            )

    def after_s(self, slot_id: int, show: str) -> float:
        """Seconds of `show` still to play after `slot_id`, as pending_depth_s counts them: what follows a show's
        trails (its closing), so the player fills the break to just that much before the show's end."""
        unplayed = (SegmentState.planned, SegmentState.scripted, SegmentState.voiced, SegmentState.ready)
        with self._lock:
            return sum(s.duration_s if s.state is SegmentState.ready and s.lines else s.target_s
                       for s in self._segments.values()
                       if s.slot_id > slot_id and s.show == show and s.state in unplayed)

    def expected_depth_s(self, show: str) -> tuple[float, float]:
        """(pending_depth_s as it will air, the share of its target the show's written items run to). Unwritten items
        count at that share, not their whole target: Haiku writes about half (2026-12-04), and a pinned item placed by
        targets came minutes early (producer.py). 0.5 until the show has two minutes written."""
        unplayed = (SegmentState.planned, SegmentState.scripted, SegmentState.voiced, SegmentState.ready)
        fixed = (SegmentType.ad_break, SegmentType.bumper)
        with self._lock:
            segs = [s for s in self._segments.values() if s.type not in (SegmentType.documentary, SegmentType.breaking)]
            written = [s for s in segs if s.show == show and s.lines and s.type not in fixed and s.state in
                       (SegmentState.voiced, SegmentState.ready, SegmentState.playing, SegmentState.done)]
            target = sum(s.target_s for s in written)
            ratio = min(1.0, max(0.25, sum(s.duration_s for s in written) / target)) if target >= 120 else 0.5
            depth = sum(s.duration_s if s.lines and s.state in (SegmentState.voiced, SegmentState.ready)
                        else s.target_s if s.type in fixed else s.target_s * ratio
                        for s in segs if s.state in unplayed)
        return depth, ratio

    def counts(self) -> dict[str, int]:
        with self._lock:
            out: dict[str, int] = {}
            for s in self._segments.values():
                out[s.state.value] = out.get(s.state.value, 0) + 1
            return out

    def last_ready_slot(self) -> int | None:
        with self._lock:
            return max(self._ready) if self._ready else None
