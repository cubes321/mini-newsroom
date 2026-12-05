"""What a Channel 8 show has said today, in full, and a sentence said again word for word taken out.

Built for The Coast Road (travelogue.py, 2026-11-16: the meeting at the Crown opened with the arrival's own sentence);
Tideline has it too since 2026-12-05, after a notebook moment on the 4th gave a sequence's sentence back word for word
("Watch the head. It stays low, the eye fixed on the shallow edge...").
"""
from __future__ import annotations

import json
import re

from newsroom.models import SegmentType as T
from newsroom.world import World

MIN_WORDS = 5                     # shorter sentences ("Thank you.", "Right.") may come round


def today(world: World, show: str) -> list[str]:
    """Each item of `show` written today, in order, in full: from its cache entry, since the archive keeps only its
    first 400 characters (and an item's later lines are where a meeting establishes things)."""
    from newsroom.config import CONFIG

    with world.lock:
        entries = [a for a in world.archive if a["date"] == world.last_date and a.get("show") == show
                   and a["type"] != T.ad_break.value]
    out = []
    for a in entries:
        words = ""
        if a.get("hash"):
            try:
                seg = json.loads((CONFIG.paths.cache / f"{a['hash']}.json").read_text(encoding="utf-8"))
                words = " ".join(l.get("text", "") for l in seg.get("lines", []) if l.get("text"))
            except (OSError, ValueError):
                pass
        out.append(words or a.get("text") or "")
    return out


def words_of(sentence: str) -> str:
    return " ".join(re.findall(r"[a-z0-9']+", sentence.lower()))


def sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.!?])\s+", text.strip())


def not_again(world: World, script, show: str) -> int:
    """Take out of `script` every sentence of MIN_WORDS words or more said word for word in an earlier item of `show`
    today, and a line with nothing left. Returns how many sentences went."""
    said = {words_of(x) for text in today(world, show) for x in sentences(text)}
    kept, gone = [], 0
    for l in script.lines:
        parts = sentences(l.text)
        left = [x for x in parts if len(words_of(x).split()) < MIN_WORDS or words_of(x) not in said]
        gone += len(parts) - len(left)
        if left:
            l.text = " ".join(left)
            kept.append(l)
    script.lines = kept
    return gone
