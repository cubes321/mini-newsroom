"""Continuity: what the channel puts out between programmes when the next one isn't ready.

Four kinds, all voiced by the continuity announcer:
- ident: the logo builds to the station tune (the show's arrangement), then a line from the
  announcer ("This is Channel 7."). Rebuilt when the show's tune stem changes.
- programmes: "Later on Channel 7" (the channel on air, channel.py): the next shows and their times, valid until the next one starts.
  It also airs ahead of a news bumper once an hour (`PROGRAMMES_EVERY_S`), gap or not.
- notice: a 70s information slide read out. The daily tides and the Saltby ferry from
  tides.py (rebuilt each day), a few hand-written ones from the town, and community notices the
  model writes from the day's open stories (`[continuity] notice_every_s`, valid until midnight).
- trail: a finished special or tonight's documentary, by title and time, valid until it airs.
  The time and title are read from code; the model writes the pitch (the standfirst without one).

The first two kinds and the hand-written notices are baked by `bake_one` without the model, before
anything else in idle time; trails and community notices by `make`, when the buffer is healthy.

They are segments of type `continuity` with `work["continuity"] = {"kind", "title", "lines", ...}`,
outside the rundown like adverts. The player mixes them with adverts in a gap (`GAP_PATTERN`).
Items live in [paths] continuity (data/continuity/) as <id>.json plus their WAVs.

    python -m newsroom.continuity          # list the pool
    python -m newsroom.continuity --bake   # bake everything due now
"""
from __future__ import annotations

import argparse
import glob
import logging
import random
import re
import threading
import time
from datetime import date, datetime
from pathlib import Path

import numpy as np
import soundfile as sf
from pydantic import BaseModel

from . import assets, channel, safety, schedule, tides, tts
from .config import CONFIG
from .models import Line, Segment, SegmentState, SegmentType

log = logging.getLogger(__name__)

VOICE = "bf_isabella"           # the continuity announcer: nobody else on the station uses her
SHOWS = ("news", "breakfast", "magazine", "late", "sport")    # whose idents are baked; the first stands in for the rest
# Another channel brings its own idents and folder (entertainment.use()), so Channel 8 never says "This is Channel 7".
FOLDER: Path | None = None      # the pool's folder; None: [paths] continuity

# In a gap: ident, advert, a card (programmes, a trail or a notice), advert, advert, ident... then the filler card.
GAP_PATTERN = ("ident", "advert", "card", "advert", "advert", "ident", "card")
CARDS = ("programmes", "trail", "notice")       # a "card" in the gap, first first when none has aired
PROGRAMMES_EVERY_S = 3600.0     # the programme card also airs ahead of a news bumper this often (player.py)
RETIRE_S = 900.0                # a removed item's audio outlives a reading of it already on air
_OWNER = re.compile(r"(?:_vo|_\d\d)$")    # "tides_20261109_00" (a line's audio) -> its item's id

IDENT_LINES = {
    "news": ["This is Channel 7.", "Channel 7, for Port Wexley and the Greymouth coast."],
    "breakfast": ["Good morning. This is Channel 7.", "Channel 7. Good morning, Port Wexley."],
    "magazine": ["Channel 7, this evening.", "This is Channel 7, for the Greymouth coast."],
    "late": ["Channel 7, late.", "You're still with Channel 7."],
    "sport": ["Channel 7 sport.", "This is Channel 7, with the sport."],
}

NOTICES: dict[str, tuple[str, list[str]]] = {          # each line a whole sentence or two: a block on the slide
    "lost_property": ("HARBOUR OFFICE", [
        "Lost property handed in this week: a child's red wellington, keys on a lifeboat fob and a folding umbrella.",
        "Collect them from the Harbour Office on the quay, nine till four."]),
    "recycling": ("COUNCIL NOTICE", [
        "Port Wexley Town Council reminds residents that glass and tins go out on Tuesdays.",
        "Bins on the seafront are emptied twice a day until the end of the month."]),
    "library": ("PORT WEXLEY LIBRARY", [
        "The library on Market Street is open late on Thursdays, until eight.",
        "The local history room has the cannery ledgers and the old harbour photographs."]),
    "lifeboat": ("RNLI PORT WEXLEY", [
        "The lifeboat crew thank everyone who gave to Saturday's collection on the quay.",
        "The boathouse is open to visitors on Sunday afternoons."]),
    "reception": ("{channel}", [
        "Viewers in Saltby and the upper valley may see a weaker picture during high winds.",
        "Engineers are aware. Please don't adjust your sets."]),
}


class Item(BaseModel):
    id: str
    kind: str                        # ident | programmes | notice
    show: str = ""                   # an ident: whose tune
    valid_from: float = 0.0          # 0 = always
    valid_until: float = 0.0         # 0 = never expires
    source_mtime: float = 0.0        # an ident: its tune stem's time, so a new stem rebuilds it
    segment: Segment


class Pool:
    """Continuity items on disk; the player picks on the main thread, the worker bakes."""

    def __init__(self, folder: Path) -> None:
        self.dir = folder
        self._lock = threading.Lock()
        self._items: dict[str, Item] = {}
        self._aired: dict[str, float] = {}
        self._retired: dict[str, float] = {}     # removed while it may be on air: when its audio can go
        self._rng = random.Random()
        self.load()

    def load(self) -> None:
        items = {}
        for meta in sorted(self.dir.glob("*.json")) if self.dir.exists() else []:
            try:
                it = Item.model_validate_json(meta.read_text(encoding="utf-8"))
            except Exception as e:  # noqa: BLE001
                log.warning("continuity %s unreadable (%s); skipping", meta.name, e)
                continue
            if all(l.wav_path and Path(l.wav_path).exists() for l in it.segment.lines):
                items[it.id] = it
        with self._lock:
            self._items = items
        # Audio left by an item retired in a run that ended before its sweep: nothing owns it now.
        for f in self.dir.glob("*.wav") if self.dir.exists() else []:
            owners = {f.stem, _OWNER.sub("", f.stem)}     # an ident's mix has its item's own name
            try:
                owned = any(o in items or (self.dir / f"{o}.json").exists() for o in owners)
                if not owned and time.time() - f.stat().st_mtime > RETIRE_S:
                    f.unlink(missing_ok=True)
            except OSError:
                pass

    def __len__(self) -> int:
        with self._lock:
            return len(self._items)

    def get(self, item_id: str) -> Item | None:
        with self._lock:
            return self._items.get(item_id)

    def items(self) -> list[Item]:
        with self._lock:
            return list(self._items.values())

    def add(self, it: Item) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        meta = self.dir / f"{it.id}.json"
        tmp = meta.with_suffix(".json.tmp")
        tmp.write_text(it.model_dump_json(indent=1), encoding="utf-8")
        tmp.replace(meta)
        with self._lock:
            self._items[it.id] = it

    def _files(self, item_id: str) -> list[Path]:
        """The item's own files: its entry, and its audio (`<id>.wav`, `<id>_vo.wav`, `<id>_00.wav`...).
        Never by prefix: until 2026-11-09 removing `community_..._1` took `_10` to `_19` with it."""
        mine = re.compile(re.escape(item_id) + r"(?:\.json(?:\.tmp)?|(?:_vo|_\d\d)?\.wav)")
        return [f for f in self.dir.glob(f"{glob.escape(item_id)}*") if mine.fullmatch(f.name)]

    def remove(self, item_id: str, now: float | None = None) -> None:
        """Out of the pool at once, so it is never picked again. Its audio goes now if it hasn't aired
        lately, else after RETIRE_S (sweep): the player may be part-way through reading it."""
        now = time.time() if now is None else now
        with self._lock:
            self._items.pop(item_id, None)
            on_air = now - self._aired.get(item_id, -RETIRE_S) < RETIRE_S
            if on_air:
                self._retired[item_id] = self._aired[item_id] + RETIRE_S
        for f in self._files(item_id):
            if not on_air or f.suffix != ".wav":
                f.unlink(missing_ok=True)

    def sweep(self, now: float | None = None) -> None:
        """Delete the audio of items retired long enough ago."""
        now = time.time() if now is None else now
        with self._lock:
            due = [i for i, at in self._retired.items() if at <= now and i not in self._items]
            for i in due:
                del self._retired[i]
        for item_id in due:
            for f in self._files(item_id):
                f.unlink(missing_ok=True)

    def pick(self, kind: str, show: str, now: float | None = None) -> Segment | None:
        """The least recently aired item of `kind` that is valid now; an ident in this show's
        tune, a "card" is the programme card or a notice. A copy, ready to play."""
        now = now or schedule.now()
        kinds = CARDS if kind == "card" else (kind,)
        with self._lock:
            ok = [it for it in self._items.values() if it.kind in kinds
                  and (not it.valid_from or it.valid_from <= now) and (not it.valid_until or now < it.valid_until)
                  and (it.kind != "ident" or it.show == (show if show in SHOWS else SHOWS[0]))]
            if not ok:
                return None
            it = min(ok, key=lambda i: (self._aired.get(i.id, 0.0), CARDS.index(i.kind) if i.kind in CARDS else 0,
                                        self._rng.random()))
            self._aired[it.id] = time.time()
            seg = it.segment.model_copy(deep=True)
        seg.slot_id, seg.state, seg.show = -1, SegmentState.ready, show
        return seg


_pool: Pool | None = None
_pool_lock = threading.Lock()


def pool() -> Pool:
    global _pool
    with _pool_lock:
        if _pool is None:
            _pool = Pool(FOLDER or CONFIG.paths.continuity)
        return _pool


# ------------------------------------------------------------------- baking


def _voice(text: str, out: Path) -> tuple[np.ndarray, Line]:
    res = tts.synthesize(text, VOICE, out, speed=0.95)
    audio, _ = sf.read(str(res.wav_path), dtype="float32")
    return audio, Line(speaker="voiceover", text=text, wav_path=res.wav_path, duration_s=res.duration_s,
                       mouth_env=res.mouth_env)


def _segment(kind: str, voiced: list[Line], show: str, **card) -> Segment:
    seg = Segment(slot_id=-1, type=SegmentType.continuity, state=SegmentState.ready, show=show, lines=voiced,
                  work={"continuity": {"kind": kind, **card}})
    seg.target_s = seg.duration_s
    return seg


def bake_ident(show: str, n: int) -> Item:
    from . import jingle

    p = pool()
    item_id = f"ident_{show}_{n}"
    stem = assets.MUSIC / f"ident_{show}.wav"
    voicing = show if show in jingle.VOICINGS else "news"
    if stem.exists():
        music = assets._load(stem)
    else:
        music = assets._load_array(jingle.render(voicing=voicing), jingle.SR)
    text = IDENT_LINES[show][n]
    voice, line = _voice(text, p.dir / f"{item_id}_vo.wav")
    mix = assets._ident_mix(music, voice, jingle.onsets(voicing=voicing)[-1] + assets.VOICE_AFTER_S)
    wav = p.dir / f"{item_id}.wav"
    assets._write(wav, mix)
    line = line.model_copy(update={"wav_path": wav, "duration_s": len(mix) / assets.MUSIC_SR, "mouth_env": []})
    return Item(id=item_id, kind="ident", show=show, source_mtime=stem.stat().st_mtime if stem.exists() else 0.0,
                segment=_segment("ident", [line], show))


def _read_card(item_id: str, kind: str, title: str, shown: list[str], spoken: list[str] | None = None,
               show: str = "news") -> Segment:
    """A slide with `shown` on it, the announcer reading `spoken` (the slide's own lines by default)."""
    safety.require([title, *shown], f"the slide of {item_id}")     # shown, never voiced: tts never sees it
    folder = pool().dir
    voiced = [_voice(t, folder / f"{item_id}_{i:02d}.wav")[1] for i, t in enumerate(spoken or shown)]
    return _segment(kind, voiced, show, title=title, lines=shown)


def _at(day: date, hour: int) -> float:
    return datetime.combine(day, datetime.min.time()).replace(hour=hour).timestamp()


def upcoming(now: float, n: int = 3) -> list[tuple[float, str]]:
    """The next `n` show changes after `now`: (start, show id), over midnight if need be."""
    out, prev = [], schedule.show_at(now).id
    for ts, _ in schedule.starts(now):
        sid = schedule.show_at(ts).id
        if ts > now and sid != prev:
            out.append((ts, sid))
            prev = sid
    return out[:n]


def _spoken_time(ts: float) -> str:
    """'seven o'clock', 'a quarter to seven', 'half past ten': how the announcer says a start."""
    lt = time.localtime(ts)
    words = "midnight one two three four five six seven eight nine ten eleven twelve".split()

    def hour(h: int) -> str:
        return "midnight" if h % 24 == 0 else words[h % 12 or 12]

    h, m = lt.tm_hour, lt.tm_min
    if m == 0:
        return "midnight" if h == 0 else f"{hour(h)} o'clock"
    return {15: f"a quarter past {hour(h)}", 30: f"half past {hour(h)}",
            45: f"a quarter to {hour(h + 1)}"}.get(m, time.strftime("%H:%M", lt))


def bake_programmes(now: float, world=None) -> Item:
    """'Later on Channel 7' (or the channel on air): the next shows with their times, and tonight's documentary if it is
    still to come. Valid until the first of them starts, so it never says something stale."""
    from . import documentary

    ups = upcoming(now, 4)
    entries = [(ts, schedule.get(sid).title) for ts, sid in ups[:3]]
    airs = documentary._today_at(CONFIG.documentary.airs_at, now)
    # Only where documentaries air: on Channel 8 (no specials) the card named Channel 7's, and since it then began
    # earlier than the next show it was never current, so it was baked again every idle tick until nine (2026-11-13).
    if world is not None and now < airs and schedule.specials_air() and documentary.due(world, airs):
        # The documentary opens the news hour it airs in: it takes that line (21:00 has been a news
        # start since The Panel took 20:30), or goes between the shows if it falls inside one.
        from . import review

        # On a Sunday the slot is the week in review, on New Year's Eve the year's (review.py).
        nine = review.strand_tonight(world, datetime.fromtimestamp(now).date())
        at = next((i for i, (ts, sid) in enumerate(ups[:3]) if ts == airs and sid == "news"), None)
        if at is not None:
            entries[at] = (airs, nine)
            entries += [(ts, schedule.get(sid).title) for ts, sid in ups[3:4]]
        elif airs < entries[-1][0]:
            entries.append((airs, nine))
    entries.sort()
    item_id = f"programmes_{datetime.fromtimestamp(now):%Y%m%d}_{time.strftime('%H%M', time.localtime(entries[0][0]))}"
    shown = [f"{time.strftime('%H:%M', time.localtime(ts))}  {title}" for ts, title in entries]
    said = [f"at {_spoken_time(ts)}, {title.title()}" for ts, title in entries]
    name = channel.CURRENT.name
    spoken = [f"Later on {name}: " + ", ".join(said[:-1]) + (", and " if len(said) > 1 else "") + said[-1] + "."]
    seg = _read_card(item_id, "programmes", f"LATER ON {name.upper()}", shown, spoken, schedule.show_at(now).id)
    return Item(id=item_id, kind="programmes", valid_from=now, valid_until=entries[0][0], segment=seg)


def bake_tides(day: date) -> Item:
    item_id = f"tides_{day:%Y%m%d}"
    tt = tides.tides(day)
    f = tides.ferry(day)
    high = " and ".join(f"{t:%H:%M}" for t, k, _ in tt if k == "high")
    low = " and ".join(f"{t:%H:%M}" for t, k, _ in tt if k == "low")
    shown = [f"High water  {high}", f"Low water   {low}"]
    spoken = [f"Today's tides at Port Wexley. High water at {high.replace(':', ' ')}; low water at {low.replace(':', ' ')}."]
    if f["sailings"]:
        last = f["sailings"][-1]
        gaps = ", ".join(f"{a:%H:%M}-{b:%H:%M}" for a, b in f["gaps"])
        shown.append(f"Saltby ferry every 30 min, last {last:%H:%M}")
        if gaps:
            shown.append(f"No crossings {gaps}")
        spoken.append(f"The Saltby foot ferry runs every half hour; the last one leaves at {last:%H:%M}"
                      + (f", with no crossings around low water, {gaps.replace('-', ' to ')}." if gaps else "."))
    seg = _read_card(item_id, "notice", "TIDES AND FERRY", shown, spoken)
    return Item(id=item_id, kind="notice", valid_from=_at(day, 0), valid_until=_at(day, 0) + 86400, segment=seg)


def bake_notice(key: str) -> Item:
    title, lines = NOTICES[key]
    title = title.format(channel=channel.CURRENT.name.upper())
    return Item(id=f"notice_{key}", kind="notice", segment=_read_card(f"notice_{key}", "notice", title, lines))


# Items with a line the content check refused (safety.py), by the key bake_one tried them under: not tried
# again this run. Their words are the station's own, so a second try would be refused the same way, and
# bake_one runs ahead of the desk and the editors in the idle work: on a scratch test (2026-11-16) one
# notice was retried every second and nothing after it in the idle work ever ran.
_refused: set[str] = set()


def bake_one(world=None, now: float | None = None) -> bool:
    """Bake the one most-needed item, if any (one per idle tick: each is a few TTS lines).
    Order: this show's idents, the programme card, today's tides, then the notices."""
    now = now or schedule.now()
    p = pool()
    show = schedule.show_at(now).id
    order = [show] + [s for s in SHOWS if s != show]
    for s in order:
        if s not in SHOWS:
            continue
        stem = assets.MUSIC / f"ident_{s}.wav"
        mtime = stem.stat().st_mtime if stem.exists() else 0.0
        for n in range(len(IDENT_LINES[s])):
            it = p.get(f"ident_{s}_{n}")
            if (it is None or it.source_mtime != mtime) and f"ident_{s}_{n}" not in _refused:
                return _add(p, lambda: bake_ident(s, n), f"ident_{s}_{n}")
    nxt = upcoming(now)
    card = f"programmes_until_{nxt[0][0]:.0f}" if nxt else ""
    if nxt and card not in _refused and not any(it.kind == "programmes" and it.valid_until == nxt[0][0]
                                                for it in p.items()):
        _expire(p, now)
        return _add(p, lambda: bake_programmes(now, world), card)
    today = datetime.fromtimestamp(now).date()
    if p.get(f"tides_{today:%Y%m%d}") is None and f"tides_{today:%Y%m%d}" not in _refused:
        _expire(p, now)
        return _add(p, lambda: bake_tides(today), f"tides_{today:%Y%m%d}")
    for key in NOTICES:
        if p.get(f"notice_{key}") is None and f"notice_{key}" not in _refused:
            return _add(p, lambda: bake_notice(key), f"notice_{key}")
    return False


# ------------------------------------------------------- a show's trails

TRAILS_OVER_S = 15.0            # a piece that would take the break past its length by more than this is left out
TRAILS_EVERY = 2                # adverts between two cards


def trails_break(seg: Segment, length_s: float, ads_pool, cont_pool: Pool | None = None,
                 now: float | None = None) -> Segment:
    """Fill a show's trails (Show.trails, producer.py) to about `length_s`: the programme card ("Later on Channel 8")
    first (after the channel's ident, for trails after the show's closing), then adverts, TRAILS_EVERY at a time, with a card (a trail, a notice, the tides) between, as a gap has them
    (GAP_PATTERN) but joined into one segment like an ad break. A piece that would run it past `length_s` by more than
    TRAILS_OVER_S is left out, so the closing comes on time; a break shorter than that has nothing in it, and the
    player passes it straight over. Each piece is a cue: an advert's card as an ad break has it, a card's slide as
    {"card": ...}."""
    from .models import VisualCue

    p, now = cont_pool or pool(), now or schedule.now()
    pieces: list[Segment] = []
    total, n = 0.0, 0
    # After a show's closing (Show.trails_last) the channel's ident first, as a gap opens (GAP_PATTERN): straight from
    # Marina Row's credits to the programme card was abrupt (the user, 2026-12-15). Trails before a closing are
    # inside the show, the presenter's goodbye still to come, so none there.
    ident = p.pick("ident", seg.show, now) if seg.work.get("after_closing") else None
    lead = [x for x in (ident, p.pick("programmes", seg.show, now)) if x is not None]
    card = None
    while total < length_s - TRAILS_OVER_S and n < 40:
        n += 1
        if lead:
            piece = lead.pop(0)
        else:
            piece = card if card is not None else ads_pool.pick(now)
            card = None
        if piece is None:
            piece = p.pick("card", seg.show, now)            # no advert to be had: a card
            if piece is None:
                break
        if total + piece.duration_s > length_s + TRAILS_OVER_S:
            continue                                         # a shorter piece may fit
        pieces.append(piece)
        total += piece.duration_s
        ads_since = 0
        for x in reversed(pieces):
            if x.type is not SegmentType.advert:
                break
            ads_since += 1
        if ads_since >= TRAILS_EVERY:
            card = p.pick("card", seg.show, now)
    lines, cues, at = [], [], 0.0
    for piece in pieces:
        if piece.type is SegmentType.advert:
            cues += [c.model_copy(update={"at_s": c.at_s + at}) for c in piece.cues]
            cues.append(VisualCue(at_s=at, kind="advert", payload=piece.work.get("advert", {})))
        else:
            cues.append(VisualCue(at_s=at, kind="advert", payload={"card": piece.work.get("continuity", {})}))
        lines += piece.lines
        at += piece.duration_s
    kinds = [x.work.get("continuity", {}).get("kind") or x.work.get("advert", {}).get("business", "?") for x in pieces]
    seg.lines, seg.cues = lines, cues
    seg.work = {**seg.work, "ads": sum(x.type is SegmentType.advert for x in pieces),
                "programmes": any(x.work.get("continuity", {}).get("kind") == "programmes" for x in pieces)}
    seg.state = SegmentState.ready
    log.info("slot %d trails (%.0f s of %.0f): %s", seg.slot_id, at, length_s, ", ".join(kinds) or "nothing")
    return seg


# ------------------------------------------------------- promos (the model)

TRAIL_LEAD_S = 600.0            # not worth a trail for something on in less than this
_tried_notice = 0.0             # the last community notice attempt, so a dead model isn't asked every tick

_TRAIL_SYSTEM = """\
You write continuity trails for {said} in the FICTIONAL town in the briefing: what the
announcer says over a slide so viewers stay for a programme later today. The time and title are
read out just before your words, so don't repeat them. Say what the piece is about and why it
matters to the town, from the facts given only: 20 to 40 words, warm and plain, no hype, no
questions to the viewer. The slide lines are two or three short teasers under the title (which is
already on the slide: don't repeat it). Return ONLY JSON.
"""

_NOTICE_SYSTEM = """\
You write public-information slides for {said} in the FICTIONAL town in the briefing, shown
between programmes like an old regional TV notice board. Take ONE open story from the briefing and
write the practical notice a local body would put out about it, addressed to the public: what people
can go to, do, avoid or bring (a road or path closed, a meeting and where, a collection point, changed
opening hours, a reminder, a thank-you). Never a named person's private plans. The issuer is a
local body or group (the town council, the harbour office, a school, a club, a church), in capitals
and under 28 characters. One or two plain sentences about that one thing, each under 130 characters,
with definite times and places. Keep to what the story says; nothing alarming; it is a notice, not a news report.
Return ONLY JSON.
"""


def _airs(seg: Segment, now: float) -> float | None:
    """When a waiting special or documentary goes out, if that is still to come."""
    from . import documentary

    at = (documentary._today_at(CONFIG.documentary.airs_at, now) if documentary.is_documentary(seg)
          else seg.work.get("airs_from", 0.0))
    return at if at > now else None


def _trail_id(seg: Segment) -> str:
    return f"trail_{seg.content_hash or seg.id}"


def trails_due(buffer, now: float) -> list[tuple[Segment, float]]:
    """Finished pieces still to air, far enough off to trail, that have no trail yet."""
    out = []
    for seg in buffer.specials_waiting() if buffer is not None else []:
        at = _airs(seg, now)
        if at and at - now >= TRAIL_LEAD_S and pool().get(_trail_id(seg)) is None:
            out.append((seg, at))
    return out


def _community(day: date) -> list[Item]:
    return [it for it in pool().items() if it.id.startswith(f"community_{day:%Y%m%d}_")]


def should_make(world, buffer, now: float | None = None) -> bool:
    """A trail as soon as a piece is finished; a community notice every notice_every_s, a few a day."""
    now = now or schedule.now()
    if trails_due(buffer, now):
        return True
    done = _community(datetime.fromtimestamp(now).date())
    last = max([_tried_notice] + [it.valid_from for it in done])
    return len(done) < CONFIG.continuity.notices_per_day and now - last >= CONFIG.continuity.notice_every_s


def make(world, buffer, now: float | None = None) -> Item | None:
    """Write and voice one trail (first) or community notice, and add it to the pool."""
    global _tried_notice
    now = now or schedule.now()
    p = pool()
    due = trails_due(buffer, now)
    if due:
        seg, at = min(due, key=lambda d: d[1])
        it = bake_trail(world, seg, at, now)
    else:
        _tried_notice = now
        it = bake_community(world, now)
        if it is None:
            return None
    _expire(p, now)
    _add(p, lambda: it)
    return it


def _when(ts: float) -> tuple[str, str]:
    """('Tonight at nine o'clock', 'TONIGHT AT 21:00') for a time later today."""
    h = time.localtime(ts).tm_hour
    day = "Tonight" if h >= 18 or h == 0 else "This afternoon" if h >= 12 else "This morning"
    return f"{day} at {_spoken_time(ts)}", f"{day.upper()} AT {time.strftime('%H:%M', time.localtime(ts))}"


def bake_trail(world, seg: Segment, airs: float, now: float) -> Item:
    from . import documentary, llm
    from .models import TrailScript
    from .writers import _keys_hint

    outline = seg.work.get("outline") or {}
    title = outline.get("title") or seg.headline or "a special report"
    standfirst = outline.get("standfirst", "")
    strand = (documentary.strand_name(seg.work.get("strand") or CONFIG.documentary.title)
              if documentary.is_documentary(seg) else "a special report")
    said_when, header = _when(airs)
    lead = f"{said_when} on {channel.CURRENT.name}: {strand}, {title}" + ("" if title[-1:] in ".?!" else ".")
    thread = world.thread(seg.thread_id) if seg.thread_id else None
    facts = [f"Programme: {strand}, \"{title}\"", f"Standfirst: {standfirst}",
             f"Introduction: {outline.get('intro', '')}",
             "Sections: " + "; ".join(s.get("heading", "") for s in outline.get("sections", []))]
    if thread:
        facts.append(f"The story: {thread.title}. Where it stands: {thread.status}")
    user = (f"TOWN BRIEFING\n{world.summary_for_prompt()}\n\nTHE PROGRAMME\n" + "\n".join(facts)
            + f"\n\nRead out just before your words: \"{lead}\"" + _keys_hint(TrailScript))
    try:
        script = llm.complete_json("promo", TrailScript, _TRAIL_SYSTEM.format(said=channel.CURRENT.said), user)
        if bad := safety.check(safety.strings(script)):
            raise llm.LLMError(f"the trail failed the content check ({bad!r})")
        shown = [s for s in script.shown if s.strip().lower() != title.lower()]   # the title is on the slide
        pitch = script.spoken.strip()
    except llm.LLMError as e:
        log.info("trail for %r from its standfirst (%s)", title, e)
        shown, pitch = [standfirst] if standfirst else [], standfirst
    item_id = _trail_id(seg)
    card = _read_card(item_id, "trail", header, [title] + shown, [lead] + ([pitch] if pitch else []),
                      schedule.show_at(now).id)
    return Item(id=item_id, kind="trail", valid_from=now, valid_until=airs, segment=card)


def bake_community(world, now: float) -> Item | None:
    """A notice from one of the day's open stories, or None if the model is unavailable."""
    from . import llm
    from .models import CommunityNotice
    from .writers import _keys_hint

    day = datetime.fromtimestamp(now).date()
    done = _community(day)
    up = "\n".join(f"  - [{(it.segment.work.get('continuity') or {}).get('thread_id') or '-'}] "
                   f"{(it.segment.work.get('continuity') or {}).get('title', '')}: "
                   + " ".join((it.segment.work.get("continuity") or {}).get("lines", [])) for it in done)
    user = (f"TOWN BRIEFING\n{world.summary_for_prompt()}\n\nToday is {day:%A %d %B}.\n\n"
            f"NOTICES ALREADY UP TODAY (take another story):\n{up or '  none yet'}" + _keys_hint(CommunityNotice))
    try:
        n = llm.complete_json("promo", CommunityNotice, _NOTICE_SYSTEM.format(said=channel.CURRENT.said), user)
    except llm.LLMError as e:
        log.info("no community notice: %s", e)
        return None
    if bad := safety.check(safety.strings(n)):
        log.warning("community notice has %r in it; none this time", bad)
        return None
    item_id = f"community_{day:%Y%m%d}_{len(done)}"
    card = _read_card(item_id, "notice", n.issuer.upper(), list(n.lines))
    card.work["continuity"]["thread_id"] = n.thread_id
    return Item(id=item_id, kind="notice", valid_from=now, valid_until=_at(day, 0) + 86400, segment=card)


def _add(p: Pool, bake, refuse_as: str = "") -> bool:
    """Bake and add one item. Given `refuse_as`, an item the content check refuses is noted under that key
    and never tried again this run (True all the same: the idle tick was spent on it)."""
    t0 = time.perf_counter()
    try:
        it = bake()
    except safety.Unsafe as e:
        if not refuse_as:
            raise
        _refused.add(refuse_as)
        log.warning("continuity %s not made, and not tried again this run: %s", refuse_as, e)
        return True
    p.add(it)
    log.info("continuity %s baked (%d in the pool, %.1fs)", it.id, len(p), time.perf_counter() - t0)
    return True


def _expire(p: Pool, now: float) -> None:
    for it in p.items():
        if it.valid_until and it.valid_until <= now:
            p.remove(it.id)
    p.sweep()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--bake", action="store_true", help="bake everything due now")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if args.bake:
        while bake_one():
            pass
    for it in sorted(pool().items(), key=lambda i: i.id):
        until = time.strftime("%H:%M", time.localtime(it.valid_until)) if it.valid_until else "-"
        print(f"{it.id:28} {it.kind:10} {it.segment.duration_s:5.1f}s  until {until}")


if __name__ == "__main__":
    main()
