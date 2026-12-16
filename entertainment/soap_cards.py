"""A soap's own titles, breaks, sting and end credits (entertainment/soap.py; Marina Row the first). Asked for by the
user on 2026-12-15: the episode opened on a six-second bumper, cut from a scene straight into the adverts, and ended
with no credits, so it seemed to end abruptly.

- Opening titles, after the bumper: the street's four sets, empty, one after another, then the title in the logo's
  lettering over the Row, then tonight's episode under it ("Episode 5", its title), to the theme.
- Each break inside the episode opens on "End of Part One" (the theme's cadence) and closes on "Part Two" (its first
  bar), cards of the break itself (player.BREAK_HOOKS), so the closing can never come between a card and its break.
- The sting: a chord and a cymbal on the cliffhanger's last line, on the held shot (workers.VOICED_HOOKS), as a soap
  ends; then the end credits over the last scene's set, darkened: tonight's characters and the residents who play
  them, the writers, the music, and Channel 8's card. The channel's trails come after (Show.trails_last).

The theme is code-rendered (newsroom/jingle.py's instruments), an original tune of its own, in three arrangements to
choose from by ear (STYLES; `python -m entertainment.soap_cards audition <folder>`). Rendered once, into
data/soap/_theme, beside the town's data and out of the cache the station prunes."""
from __future__ import annotations

import logging
from datetime import date
from pathlib import Path

import numpy as np

log = logging.getLogger(__name__)

TITLES_MODE, CREDITS_MODE, PART_MODE = "soap_titles", "soap_credits", "soap_part"
PART_KIND = "soap_part"                    # a part card's kind among a break's cards (player.MUSIC_CARDS)
STYLES = ("piano", "fiddle", "flute")
THEME_STYLE = "piano"                      # chosen by ear 2026-12-15, over fiddle and flute
VERSION = 1                                # a change to the tune or its arrangements: bump, and it renders again
BPM = 88
KEY = 2                                    # the tune is written in C and played in D
PIECES = ("titles", "credits", "sting", "part_out", "part_in")
WORDS = ("One", "Two", "Three", "Four", "Five")

# ------------------------------------------------------------------ the tune

# Each bar: its chords, (beat, name), and its tune, (beat, midi, beats), in C.
CHORDS = {"C": [48, 60, 64, 67], "Am": [45, 57, 60, 64], "F": [41, 57, 60, 65], "G": [43, 59, 62, 67],
          "Em": [40, 59, 64, 67], "Dm": [38, 57, 62, 65]}
INTRO = [([(0, "C")], [])]
A = [([(0, "C")], [(0, 67, 1), (1, 72, 1.5), (2.5, 74, .5), (3, 76, 1)]),
     ([(0, "Am")], [(0, 76, 1.5), (1.5, 74, .5), (2, 72, 1), (3, 69, 1)]),
     ([(0, "F")], [(0, 72, 1), (1, 77, 2), (3, 76, 1)]),
     ([(0, "G")], [(0, 74, 3), (3, 67, 1)]),
     ([(0, "C")], [(0, 72, 1), (1, 76, 1.5), (2.5, 79, .5), (3, 81, 1)]),
     ([(0, "Em")], [(0, 79, 1.5), (1.5, 76, .5), (2, 74, 1), (3, 72, 1)]),
     ([(0, "F"), (2, "G")], [(0, 74, 1), (1, 77, 1), (2, 76, 1), (3, 74, 1)]),
     ([(0, "C")], [(0, 72, 4)])]
B = [([(0, "Am")], [(0, 76, 1), (1, 81, 2), (3, 79, 1)]),
     ([(0, "F")], [(0, 77, 1.5), (1.5, 76, .5), (2, 72, 2)]),
     ([(0, "Dm")], [(0, 74, 1), (1, 77, 1), (2, 81, 1), (3, 79, 1)]),
     ([(0, "G")], [(0, 79, 3), (3, 67, 1)])]
SCORES = {
    "titles": INTRO + A,                   # about 25 s
    "credits": B + A,                      # about 33 s, the tune's middle first, then the whole tune home
    "part_out": A[6:],                     # the cadence: about 6.5 s
    "part_in": A[:1],                      # the first bar: about 3.7 s
}
TAILS = {"part_out": 1.2, "part_in": 1.0}  # the rest ring on 2.5 s


IDENT_BARS = A[:2]                         # the bumper's music: the tune's first two bars, ringing on
# Its notes, for the logo's five pieces (logo.draw_ident) and the spoken ident after the last: bar one's four and
# bar two's downbeat.
IDENT_ONSETS = [b * 60.0 / BPM for b in (0, 1, 2.5, 3, 4)]


def _hz(n: float) -> float:
    return 440.0 * 2 ** ((n + KEY - 69) / 12)


def _arrange(bars: list, style: str, tail_s: float = 2.5) -> np.ndarray:
    from newsroom import jingle as j

    beat = 60.0 / BPM
    bar = 4 * beat
    mix = j._Mix(len(bars) * bar + tail_s)
    lead = {"piano": lambda f, d: j.piano(f, d, 0.75), "fiddle": lambda f, d: j.fiddle(f, d * 0.95, 0.8),
            "flute": lambda f, d: j.flute(f, d * 0.95, 0.8)}[style]
    lead_gain = {"piano": 0.42, "fiddle": 0.5, "flute": 0.55}[style]
    for i, (chords, tune) in enumerate(bars):
        at0 = i * bar
        for k, (cb, name) in enumerate(chords):
            span = (chords[k + 1][0] if k + 1 < len(chords) else 4) - cb
            at, (root, *upper) = at0 + cb * beat, CHORDS[name]
            if style in ("piano", "flute"):                              # a string pad, held
                for p, n in enumerate(upper):
                    mix.add(at, j.strings(_hz(n), span * beat * 0.98, 0.5), 0.09 if style == "piano" else 0.07,
                            pan=(-0.4, 0.0, 0.4)[p])
            if style == "piano":
                mix.add(at, j.cello(_hz(root), span * beat * 0.95, 0.7), 0.32, pan=-0.2)
                arp = [upper[0], upper[1], upper[2], upper[1]] * 2
                for e in range(int(span * 2)):                           # the harp, broken chords in eighths
                    mix.add(at + e * beat / 2, j.harp(_hz(arp[e % len(arp)] + 12), 0.4), 0.08, pan=0.35)
            elif style == "fiddle":
                notes = [root + 12, *upper, upper[0] + 12]
                for h in (0, 1.5, 2.5) if span >= 4 else (0, 1):
                    j._strum(mix, at + h * beat, notes, j.guitar, beat * 1.2, 0.09, down=h == 0)
                mix.add(at, j.upright(_hz(root), beat * 1.8, 0.8), 0.45)
                if span >= 4:
                    mix.add(at + 2 * beat, j.upright(_hz(root + 7), beat * 1.8, 0.7), 0.4)
            else:                                                        # flute: harp arpeggios, pizzicato bass
                arp = [upper[0], upper[1], upper[2], upper[0] + 12, upper[2], upper[1], upper[0], upper[1]]
                for e in range(int(span * 2)):
                    mix.add(at + e * beat / 2, j.harp(_hz(arp[e % len(arp)] + 12), 0.5), 0.13,
                            pan=-0.5 + 0.12 * (e % 8))
                mix.add(at, j.pizz(_hz(root), 0.5, 0.8), 0.45)
                if span >= 4:
                    mix.add(at + 2 * beat, j.pizz(_hz(root + 7), 0.4, 0.6), 0.3)
        for b, n, d in tune:
            mix.add(at0 + b * beat, lead(_hz(n), d * beat), lead_gain, pan=0.15)
    return _finish(mix.buf, tail_s)


def _sting(style: str) -> np.ndarray:
    """The soap's ending: a cymbal rising into a low chord in the relative minor, which rings on (about 4.5 s)."""
    from newsroom import jingle as j

    hit = 1.3
    mix = j._Mix(hit + 3.6)
    mix.add(0.0, j.cymbal_swell(hit, 0.9), 0.5)
    for n in (33, 45):                                                   # A, low, on the piano, both octaves
        mix.add(hit, j.piano(_hz(n), 2.6, 1.0), 0.55)
    mix.add(hit, j.cello(_hz(45), 2.6, 0.9), 0.5)
    for p, n in enumerate((57, 60, 64)):
        mix.add(hit, j.strings(_hz(n), 2.8, 0.7), 0.13, pan=(-0.4, 0.0, 0.4)[p])
    if style != "piano":                                                 # the lead's own voice, high and held
        lead = j.fiddle if style == "fiddle" else j.flute
        mix.add(hit, lead(_hz(76), 2.4, 0.7), 0.3, pan=0.15)
    return _finish(mix.buf, 1.2)


def _finish(buf: np.ndarray, fade_s: float) -> np.ndarray:
    from newsroom import jingle as j

    out = j._reverb(buf, 2.0, 0.25)
    n = min(len(out) // 2, int(fade_s * j.SR))
    out[-n:] *= np.linspace(1, 0, n)[:, None]
    peak = np.max(np.abs(out)) or 1.0
    return (out / peak * 0.89).astype(np.float32)


def render(style: str = THEME_STYLE) -> dict[str, np.ndarray]:
    """Every piece in one arrangement: titles, credits, sting, part_out, part_in."""
    out = {name: _arrange(bars, style, TAILS.get(name, 2.5)) for name, bars in SCORES.items()}
    out["sting"] = _sting(style)
    return out


def ident_stem(series_id: str, style: str = THEME_STYLE) -> Path:
    """assets/music/ident_<series>.wav: the bumper's music (assets.ensure_bumper mixes the spoken ident over its tail
    and bakes it again when this is newer). Committed art, chosen by ear, so written only by hand:
    `python -m entertainment.soap_cards ident marina`."""
    import soundfile as sf

    from newsroom import assets, jingle as j

    path = assets.MUSIC / f"ident_{series_id}.wav"
    sf.write(path, _arrange(IDENT_BARS, style, 2.5), j.SR, subtype="PCM_16")
    return path


def theme_dir() -> Path:
    import os

    from newsroom.config import CONFIG

    return Path(os.environ.get("NEWSROOM_SOAP_THEME") or CONFIG.paths.data / "soap" / "_theme")


def ensure_music(style: str = THEME_STYLE, folder: Path | None = None, render_now: bool = True) -> dict[str, Path] | None:
    """The pieces as files, rendered once and kept: piece -> path. Rendering takes about 20 s, so it is done on a
    worker's thread, for the titles; the player's (a break's part cards) passes render_now=False and gets None if they
    aren't there yet."""
    import soundfile as sf

    from newsroom import jingle as j

    folder = folder or theme_dir()
    paths = {p: folder / f"{p}_{style}_v{VERSION}.wav" for p in PIECES}
    if not all(p.exists() for p in paths.values()):
        if not render_now:
            return None
        folder.mkdir(parents=True, exist_ok=True)
        for name, audio in render(style).items():                    # whole files only: a half-written one never
            part = paths[name].with_suffix(".part.wav")                # counts as there (the player's thread checks)
            sf.write(part, audio, j.SR, subtype="PCM_16")
            part.replace(paths[name])
        log.info("soap: theme rendered (%s) in %s", style, folder)
    return paths


# ------------------------------------------------------------------ the items

def _seconds(wav: Path) -> float:
    import soundfile as sf

    info = sf.info(str(wav))
    return info.frames / info.samplerate


def _line(wav: Path, speaker: str = "guest", name: str | None = None):
    from newsroom.models import Line

    return Line(speaker=speaker, guest_name=name, text="", wav_path=wav, duration_s=_seconds(wav), mouth_env=[])


def _card_segment(seg, wav: Path, card: dict):
    """A bumper of the soap's own (so the station's bed stays silent under the theme), drawn by its card."""
    from newsroom.models import SegmentState

    line = _line(wav)
    card["duration_s"] = line.duration_s
    seg.lines, seg.headline = [line], f"{card.get('title', '')}: {card['card']}"
    seg.work = {**seg.work, "card": card}
    seg.state = SegmentState.ready
    return seg


def titles(seg, series, ep: dict | None, music: dict[str, Path]):
    """`ep`: tonight's episode, or None (not booked yet): the title alone."""
    sets = list(series.sets)
    row = next((s for s in sets if s.endswith("_row")), sets[-1])
    order = [s for s in sets if s != row] + [row]                       # the street last: the title goes over it
    card = {"card": "titles", "title": series.title, "sets": order, "colour": list(series.colour)}
    return _card_segment(seg, music["titles"], rebook(card, series, ep))


def cast_tonight(series, ep: dict | None) -> list[list[str]]:
    """[character, actor] for those in tonight's scenes and side scenes, in the order they first appear; the whole
    cast with no episode."""
    seen: list[str] = []
    for sc in ((ep or {}).get("scenes") or []) + ((ep or {}).get("spares") or []):
        for who in sc.get("characters", []):
            if who in series.characters and who not in seen:
                seen.append(who)
    names = seen or [p.character for p in series.cast]
    return [[c, series.characters[c].actor] for c in names]


def credits(seg, series, ep: dict | None, music: dict[str, Path]):
    """Over the last scene's set (the cliffhanger's), darkened."""
    return _card_segment(seg, music["credits"], rebook({"card": "credits", "title": series.title}, series, ep))


def rebook(card: dict, series, ep: dict | None) -> dict:
    """The card's part that comes from tonight's episode, and "booked" if it did. The titles can be made before the
    episode is booked: a scratch night on 2026-12-15 booked it four minutes after, and they aired with no "Episode 6"
    under the title. So the view asks again as they play (entertainment/soap.py, view)."""
    if card.get("card") == "titles":
        if ep:
            card |= {"episode": ep.get("number"), "episode_title": ep.get("title", "")}
    else:
        last = ((ep or {}).get("scenes") or [{}])[-1].get("set") or next(iter(series.sets))
        card |= {"set": last, "cast": cast_tonight(series, ep),
                 "year": date.fromisoformat(ep["date"]).year if ep and ep.get("date") else date.today().year}
    card["booked"] = bool(ep)
    return card


def part_cards(seg, series, part: int, music: dict[str, Path]):
    """A break inside the episode, filled: "End of Part <n>" first, "Part <n+1>" last, as cards of the break (cues of
    kind "advert" with a card, as a show's trails have them)."""
    from newsroom.models import VisualCue

    word = lambda n: WORDS[n - 1] if 0 < n <= len(WORDS) else str(n)    # noqa: E731
    out, back = _line(music["part_out"], "voiceover"), _line(music["part_in"], "voiceover")
    base = {"kind": PART_KIND, "title": series.title, "colour": list(series.colour)}
    at_back = out.duration_s + sum(l.duration_s or 0.0 for l in seg.lines)
    cues = [VisualCue(at_s=0.0, kind="advert", payload={"card": {**base, "text": f"End of Part {word(part)}"}})]
    cues += [c.model_copy(update={"at_s": c.at_s + out.duration_s}) for c in seg.cues]
    cues.append(VisualCue(at_s=at_back, kind="advert", payload={"card": {**base, "text": f"Part {word(part + 1)}"}}))
    seg.lines, seg.cues = [out, *seg.lines, back], cues
    return seg


def sting_line(wav: Path, after):
    """The sting as a line of the scene's own, after its last: the speaker's mouth shut, the shot held."""
    return _line(wav, after.speaker, after.guest_name)


# ------------------------------------------------------------------ drawing

def _ramp(t: float, start: float, length: float) -> float:
    return max(0.0, min(1.0, (t - start) / length))


def _black(canvas, alpha: float) -> None:
    from .movie_cards import _black as black

    black(canvas, alpha)


SET_S, FADE_S = 3.2, 0.8                                               # each set in the titles, and the dissolve


def draw_titles(canvas, v, t: float) -> None:
    import pygame

    from newsroom import backdrops, logo, scenes

    from .movie_cards import CREAM_TEXT, GOLD, _dim, _title_lines

    c = v.scene or {}
    w, h = canvas.get_size()
    e = scenes._elapsed(v, t)
    dur = c.get("duration_s") or 25.0
    sets = c.get("sets") or []
    if not sets:
        canvas.fill((0, 0, 0))
        return
    i = min(int(e // SET_S), len(sets) - 1)                             # the street last, held to the end
    backdrops.draw(canvas, sets[i], "day", None, t)
    if i + 1 < len(sets) and e > (i + 1) * SET_S - FADE_S:             # dissolving into the next
        nxt = pygame.Surface((w, h))
        backdrops.draw(nxt, sets[i + 1], "day", None, t)
        nxt.set_alpha(int(255 * _ramp(e, (i + 1) * SET_S - FADE_S, FADE_S)))
        canvas.blit(nxt, (0, 0))
    title_at = len(sets) * SET_S - FADE_S + 0.6
    lines, scale = _title_lines(c.get("title", ""))
    line_h = 9 * scale
    top = h // 2 - (line_h * len(lines)) // 2 - 14
    band = _ramp(e, title_at - 0.6, 0.8)
    if band:
        s = pygame.Surface((w, line_h * len(lines) + 46), pygame.SRCALPHA)
        s.fill((0, 0, 0, int(140 * band)))
        canvas.blit(s, (0, top - 12))
    for k, ln in enumerate(lines):
        logo.draw_text(canvas, ln, w // 2, top + k * line_h, scale, logo.CREAM, center=True, shadow=(20, 30, 44),
                       reveal=_ramp(e, title_at + 0.25 * k, 1.2))
    ep_at = title_at + 3.2
    if c.get("episode") and e > ep_at:
        k = _ramp(e, ep_at, 0.8)
        y = top + line_h * len(lines) + 6
        scenes.text(canvas, f"Episode {c['episode']}", w // 2, y, 8, _dim(GOLD, k), center=True)
        if c.get("episode_title"):
            scenes.text(canvas, c["episode_title"], w // 2, y + 12, 10, _dim(CREAM_TEXT, k), center=True, maxw=w - 40)
    _black(canvas, 255 * max(1 - _ramp(e, 0.0, 1.2), _ramp(e, dur - 2.2, 2.0)))


def draw_part(canvas, v, t: float) -> None:
    """End of Part One, Part Two: the title on the series' colour, the part under it in gold."""
    from newsroom import logo, scenes

    from .movie_cards import GOLD, _dim, _title_lines

    c = v.scene or v.continuity or {}
    w, h = canvas.get_size()
    col = tuple(c.get("colour") or (40, 90, 120))
    canvas.fill(_dim(col, 0.55))
    for y in range(0, h, 4):                                            # a quiet stripe, as the ticker's box has
        canvas.fill(_dim(col, 0.62), (0, y, w, 1))
    lines, scale = _title_lines(c.get("title", ""))
    line_h = 9 * scale
    top = h // 2 - (line_h * len(lines)) // 2 - 10
    for k, ln in enumerate(lines):
        logo.draw_text(canvas, ln, w // 2, top + k * line_h, scale, logo.CREAM, center=True, shadow=_dim(col, 0.3))
    scenes.text(canvas, c.get("text", ""), w // 2, top + line_h * len(lines) + 10, 10, _dim(GOLD, 1.0), center=True)


def _credit_rows(c: dict) -> tuple[list[tuple[str, int, tuple, int]], int]:
    """(text, size, colour, y) in crawl order, and the y of the last card's middle, held centred."""
    from newsroom import channel

    from .movie_cards import CREAM_TEXT, GOLD, GREY

    rows, y = [], 0

    def add(s: str, size: int, col, gap: int) -> None:
        nonlocal y
        rows.append((s, size, col, y))
        y += gap

    n = channel.CURRENT.number
    add(c.get("title", ""), 14, CREAM_TEXT, 40)
    for character, actor in c.get("cast", []):
        add(character, 8, GREY, 11)
        add(actor, 10, CREAM_TEXT, 18)
    y += 14
    add("WRITTEN BY", 8, GOLD, 12)
    add(f"the {c.get('title', '')} writing team", 8, GREY, 22)
    add("THEME MUSIC", 8, GOLD, 12)
    add(f"the Channel {n} orchestra", 8, GREY, 22)
    add("RECORDED AT", 8, GOLD, 12)
    add(f"the Channel {n} studios, Port Wexley", 8, GREY, 120)          # off the top when the last card holds
    last = y
    add(f"CHANNEL {n}", 14, CREAM_TEXT, 22)
    add("A Wexley Television production", 8, GREY, 12)
    add(f"© WTV {c.get('year', date.today().year)}", 8, GREY, 12)
    return rows, last + 22


HOLD_S = 7.0                                                            # the last card, still, before the fade


def draw_credits(canvas, v, t: float) -> None:
    from newsroom import backdrops, scenes

    from .movie_cards import _dim

    c = v.scene or {}
    w, h = canvas.get_size()
    e = scenes._elapsed(v, t)
    dur = c.get("duration_s") or 33.0
    backdrops.draw(canvas, c.get("set"), "day", None, t)
    _black(canvas, 190 * _ramp(e, 0.0, 2.5))                            # the set, darkening under the names
    rows, mid = _credit_rows(c)
    stop = max(4.0, dur - HOLD_S)
    speed = (h + 4 + mid - h / 2) / (stop - 1.0)
    off = h + 4 - speed * min(max(e - 1.0, 0.0), stop - 1.0)
    k = 1 - _ramp(e, dur - 2.6, 2.4)
    for s, size, col, y in rows:
        at = y + off
        if -20 < at < h + 2:
            f = scenes.font(size)
            scenes.queue_text(s, size, _dim(col, k), (w / 2 - f.size(s)[0] / 2, at))
    _black(canvas, 255 * _ramp(e, dur - 2.6, 2.4))


def view(seg, v) -> bool:
    """player.VIEW_HOOKS, the soap's part: the titles and the credits by their card, a part card in a break by its
    kind. True if it set the view."""
    card = seg.work.get("card")
    if card and card.get("card") in ("titles", "credits"):
        v.mode, v.scene, v.speaker = TITLES_MODE if card["card"] == "titles" else CREDITS_MODE, card, None
        return True
    if (v.continuity or {}).get("kind") == PART_KIND:
        v.mode, v.scene, v.speaker = PART_MODE, v.continuity, None
        return True
    return False


# ------------------------------------------------------------------ audition and the contact sheet

def audition(out: Path) -> list[Path]:
    """Each arrangement as its pieces and as one run-through (titles, part out, part in, sting, credits), with a page
    to listen on (open it in the browser: the app's pane can't play local sound)."""
    import soundfile as sf

    from newsroom import jingle as j

    out.mkdir(parents=True, exist_ok=True)
    gap = np.zeros((int(j.SR * 1.0), 2), dtype=np.float32)
    rows, written = [], []
    for style in STYLES:
        pieces = render(style)
        for name, audio in pieces.items():
            p = out / f"{style}_{name}.wav"
            sf.write(p, audio, j.SR, subtype="PCM_16")
            written.append(p)
        whole = np.concatenate([x for n in ("titles", "part_out", "part_in", "sting", "credits") for x in (pieces[n], gap)])
        p = out / f"{style}_all.wav"
        sf.write(p, whole, j.SR, subtype="PCM_16")
        written.append(p)
        cells = "".join(f'<td>{n}<br><audio controls src="{style}_{n}.wav"></audio></td>'
                        for n in ("titles", "part_out", "part_in", "sting", "credits"))
        rows.append(f'<tr><th>{style}</th><td>all<br><audio controls src="{style}_all.wav"></audio></td>{cells}</tr>')
    page = out / "listen.html"
    page.write_text("<!DOCTYPE html><meta charset=utf-8><title>Marina Row theme</title>"
                    "<style>body{font-family:sans-serif}td,th{padding:6px;vertical-align:top}</style>"
                    f"<h1>Marina Row: theme, three arrangements</h1><table>{''.join(rows)}</table>", encoding="utf-8")
    return [page, *written]


def main() -> None:
    import argparse

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("audition", help="write every arrangement and a listening page to a folder")
    a.add_argument("out", type=Path)
    i = sub.add_parser("ident", help="write a series' bumper music to assets/music/ident_<series>.wav")
    i.add_argument("series")
    args = ap.parse_args()
    if args.cmd == "audition":
        for p in audition(args.out):
            print(p)
    elif args.cmd == "ident":
        print(ident_stem(args.series))


if __name__ == "__main__":
    main()
