"""Drawing. Pure functions of (canvas, View, t); no I/O, no threads.

The whole frame is painted on a 320x180 canvas and scaled to the window
with nearest-neighbour, which is what gives it the pixel-art look for free.
Every scene paints the full canvas; overlays (lower third, ticker, clock)
are drawn on top by `render()`. Text is the exception: `text()` lays it out
on the canvas but draws it at the window's size, in `present()`, because an
8-pixel font scaled up three times breaks up and is hard to read.
"""
from __future__ import annotations

import math
from datetime import datetime
import random
from functools import lru_cache

import pygame

from . import backdrops, channel, film, locations, locator, logo, parallax, schedule, travelboard, weathermap
from .models import FIELD_REPORTERS
from .player import WAVE_WINDOWS as WAVE_BARS, View
from .sprites import REACT, draw_character, draw_mic, guest_look


def _mood(v, speaking: bool) -> str:
    """The speaker's face says the line's mood; whoever is listening takes it (sprites.REACT)."""
    return v.mood if speaking else REACT.get(v.mood, "")

CANVAS = (320, 180)
LOWER_THIRD_Y = 128                             # the banner's top edge; it runs the width of the frame
FAR_Y = LOWER_THIRD_Y + 12                      # a small figure further back in a two-shot: head and
                                                # shoulders stand clear of the banner, the rest behind it

BARS = [(192, 192, 192), (192, 192, 0), (0, 192, 192), (0, 192, 0), (192, 0, 192), (192, 0, 0), (0, 0, 192)]
SKY = {
    "sunny": (120, 180, 240), "cloudy": (150, 160, 175), "rain": (90, 100, 120), "storm": (50, 55, 70),
    "snow": (200, 205, 215), "fog": (170, 170, 170), "wind": (140, 170, 210), None: (110, 140, 200),
}

TEXT_FACE = "bahnschrift,segoeui,dejavusans,arial"     # drawn at full size, so a proper screen face
TEXT_SCALE = 1.0                # the full-size face's size against the canvas size it's laid out at
REF = 3                         # the window is the canvas this many times over (960x540)

_fonts: dict[int, "CanvasFont"] = {}
_full: dict[tuple[int, bool], pygame.font.Font] = {}
_layer: list[tuple[str, int, tuple, tuple[int, int], pygame.Rect | None]] = []   # this frame's text


def _face(px: int, bold: bool) -> pygame.font.Font:
    if (px, bold) not in _full:
        _full[px, bold] = pygame.font.SysFont(TEXT_FACE, px, bold=bold)
    return _full[px, bold]


class CanvasFont:
    """The full-size face, measured in canvas pixels, so layout stays on the 320x180 grid."""

    def __init__(self, size: int):
        self.px, self.bold = size, size >= 10

    def full(self, k: float) -> pygame.font.Font:
        return _face(max(6, round(self.px * k * TEXT_SCALE)), self.bold)

    def size(self, s: str) -> tuple[int, int]:
        w, h = self.full(REF).size(s)
        return math.ceil(w / REF), math.ceil(h / REF)

    def get_height(self) -> int:
        return math.ceil(self.full(REF).get_height() / REF)


def font(size: int) -> CanvasFont:
    if size not in _fonts:
        _fonts[size] = CanvasFont(size)
    return _fonts[size]


def queue_text(s: str, size: int, color, at: tuple[int, int], clip: pygame.Rect | None = None) -> None:
    """Draw `s` at canvas position `at` when the frame is presented, over everything on the canvas."""
    _layer.append((s, size, tuple(color), at, clip))


_pictures: list[tuple[object, object, tuple[int, int]]] = []   # this frame's full-size pictures: (key, make, at)
_made: dict = {}                                               # each made once per key and window size
MADE_MAX = 64


def queue_picture(key, make, at: tuple[int, int]) -> None:
    """Draw make(k), a Surface at the window's size (k = window / canvas), at canvas position `at`
    when the frame is presented, under the text. Made once per `key` and kept: a teletext page is
    a thousand letters, too many to draw every frame."""
    _pictures.append((key, make, at))


class _Layered:
    """A parallax shot on location (parallax.py). The place is drawn at the window's size in present(),
    each person on location on a layer of their own that moves with the ground under their feet, and
    everything else (the weather, the tags, the lower third, the clock) on a clear overlay above them.
    The canvas still gets the whole frame, flat, for anything that reads it rather than the window."""

    def __init__(self) -> None:
        self.overlay = pygame.Surface(CANVAS, pygame.SRCALPHA)
        self._pool: list[pygame.Surface] = []
        self.people: list[tuple[pygame.Surface, float]] = []
        self.scene: parallax.Scene | None = None
        self.s = self.t = self.since = 0.0

    def start(self, scene: parallax.Scene, t: float, fresh: bool) -> pygame.Surface:
        """A frame of the shot. `fresh`: the last frame wasn't in layers (a new shot, or this one's scene
        just finished building), so the drift eases in from still."""
        if fresh:
            self.since = t
        self.scene, self.s, self.t = scene, parallax.swing(t, self.since), t
        self.overlay.fill((0, 0, 0, 0))
        self.people.clear()
        return self.overlay

    def person(self, foot: float) -> pygame.Surface:
        if len(self.people) == len(self._pool):
            self._pool.append(pygame.Surface(CANVAS, pygame.SRCALPHA))
        layer = self._pool[len(self.people)]
        layer.fill((0, 0, 0, 0))
        self.people.append((layer, foot))
        return layer

    def flatten(self, canvas: pygame.Surface, v: View, t: float) -> None:
        backdrops.draw_still(canvas, v.backdrop, v.tod, v.weather, t)
        backdrops.draw_beam(canvas, v.backdrop, v.tod, t)
        for layer, _ in self.people:
            canvas.blit(layer, (0, 0))
        canvas.blit(self.overlay, (0, 0))

    def draw(self, screen: pygame.Surface) -> None:
        sc = self.scene
        k = sc.k
        sc.draw(screen, self.s, self.t)
        for layer, foot in self.people:
            r = layer.get_bounding_rect()
            if r.w:
                screen.blit(pygame.transform.scale(layer.subsurface(r), (r.w * k, r.h * k)),
                            (r.x * k + sc.shift(foot, self.s), r.y * k))
        w, h = CANVAS
        for half in (pygame.Rect(0, 0, w, h // 2), pygame.Rect(0, h // 2, w, h - h // 2)):
            part = self.overlay.subsurface(half)        # the tags and clock up top, the lower third and ticker
            r = part.get_bounding_rect()                # below: scaling only those, not the clear middle
            if r.w:
                screen.blit(pygame.transform.scale(part.subsurface(r), (r.w * k, r.h * k)),
                            ((half.x + r.x) * k, (half.y + r.y) * k))


_layered: _Layered | None = None
_par: _Layered | None = None                    # this frame's, when it is a parallax shot


def _parallax(v: View, t: float) -> _Layered | None:
    """The frame as a parallax shot, when it is one: a field report or vox pop, one of the items that
    drift (parallax.drifts), on a location with layers for this time of day, built and ready (until
    then the shot is flat)."""
    global _layered
    if v.mode != "field" or not parallax.drifts(v.slot_id):
        return None
    sc = parallax.scene(v.backdrop, v.tod, v.weather, parallax.scale())
    if sc is None:
        return None
    _layered = _layered or _Layered()
    _layered.start(sc, t, fresh=_par is None)           # the last frame flat, or not a field shot at all
    return _layered


def _stands(canvas: pygame.Surface, foot: float) -> pygame.Surface:
    """Where to draw someone standing on screen row `foot`: the canvas, or on a parallax shot their own
    layer, which moves with the ground at their feet (held still, they'd slide about 4 px against it)."""
    return _par.person(foot) if _par else canvas


def present(canvas: pygame.Surface, screen: pygame.Surface) -> None:
    """Scale the canvas to `screen` and draw this frame's text on it at full size. A parallax shot draws
    its layers at the window's size instead, when the window is the size they were built for."""
    if _par and screen.get_size() == (CANVAS[0] * _par.scene.k, CANVAS[1] * _par.scene.k):
        _par.draw(screen)
    else:
        pygame.transform.scale(canvas, screen.get_size(), screen)
    if _film_on:                                     # a cartoon from the bank, full size, not through the pixels
        frame = film.frame(_film_on[0], _film_on[1], screen.get_size())
        if frame is not None:
            screen.blit(frame, (0, 0))
    k = screen.get_width() / canvas.get_width()
    for key, make, (x, y) in _pictures:
        n = max(1, round(k))
        if (key, n) not in _made:
            if len(_made) >= MADE_MAX:
                _made.clear()
            _made[key, n] = make(n)
        screen.blit(_made[key, n], (round(x * k), round(y * k)))
    for s, size, color, (x, y), clip in _layer:
        if clip:
            screen.set_clip(pygame.Rect(round(clip.x * k), round(clip.y * k), round(clip.w * k), round(clip.h * k)))
        screen.blit(font(size).full(k).render(s, True, color), (round(x * k), round(y * k)))
        if clip:
            screen.set_clip(None)


def wrap(s: str, size: int, maxw: int, max_lines: int = 3) -> list[str]:
    """Greedy word wrap for the pixel font; last line gets an ellipsis if it still overflows."""
    f = font(size)
    lines, cur = [], ""
    for word in s.split():
        trial = f"{cur} {word}".strip()
        if f.size(trial)[0] <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(".,;") + ("..." if f.bold else "…")     # the bold "…" is a bar (see clip)
    return lines


def fitting(s: str, sizes: tuple[int, ...], maxw: int) -> int:
    """The first of `sizes` (largest first) at which s fits maxw, or the last: it is cut there (clip)."""
    return next((z for z in sizes if font(z).size(s)[0] <= maxw), sizes[-1])


def clip(s: str, f: pygame.font.Font, maxw: int) -> str:
    """Cut s to fit maxw with an ellipsis, at a word break when one leaves most of the line. In bold, three full
    stops: the face's own ellipsis comes out as a bar, and every cut advert name ended "_" (2026-11-24)."""
    dots = "..." if getattr(f, "bold", False) else "…"
    while len(s) > 1 and f.size(s + dots)[0] > maxw:
        s = s[:-1]
    cut = s.rfind(" ")
    if cut > len(s) * 0.6:
        s = s[:cut]
    return s.rstrip(" .,;:-&") + dots


def text(canvas, s: str, x: int, y: int, size: int = 8, color=(240, 240, 240), center=False, maxw: int | None = None):
    f = font(size)
    if maxw and f.size(s)[0] > maxw:
        s = clip(s, f, maxw)
    r = pygame.Rect((0, 0), f.size(s))
    if center:
        r.center = (x, y)
    else:
        r.topleft = (x, y)
    queue_text(s, size, color, r.topleft)
    return r


# -------------------------------------------------------------------- scenes


def draw_test_card(canvas: pygame.Surface, t: float, v: View | None = None) -> None:
    """Start-up card, and the overnight card (with when programmes resume). The channel's
    roundel sits in the middle of the bars, like the circle on a real test card."""
    w, h = canvas.get_size()
    bar_w = w / len(BARS)
    for i, c in enumerate(BARS):
        pygame.draw.rect(canvas, c, (int(i * bar_w), 0, int(bar_w) + 1, int(h * 0.7)))
    pygame.draw.rect(canvas, (20, 20, 24), (0, int(h * 0.7), w, h - int(h * 0.7)))
    show = v.show if v else "news"
    pygame.draw.circle(canvas, (20, 20, 24), (w // 2, int(h * 0.35)), 30)
    logo.draw_mark(canvas, w // 2, int(h * 0.35), show, r=22, t=t)
    overnight = v is not None and v.resume_at
    if v is not None and getattr(v, "held", False):
        logo.draw_wordmark(canvas, w // 2, int(h * 0.76), show)
        text(canvas, "WE'LL BE BACK SHORTLY", w // 2, int(h * 0.91), 8, (200, 200, 60), center=True)
    elif overnight:
        logo.draw_wordmark(canvas, w // 2, int(h * 0.74), show)
        text(canvas, f"PROGRAMMES RESUME AT {v.resume_at}", w // 2, int(h * 0.87), 8, (200, 200, 60), center=True)
        text(canvas, channel.CURRENT.group, w // 2, int(h * 0.95), 6, (150, 150, 160), center=True)
    else:
        text(canvas, "MINI NEWSROOM", w // 2, int(h * 0.8), 14, center=True)
        if int(t * 2) % 2 == 0:
            text(canvas, "STAND BY", w // 2, int(h * 0.91), 8, (200, 200, 60), center=True)
    cx = int(w / 2 + math.cos(t) * w * 0.3)
    pygame.draw.circle(canvas, (255, 255, 255), (cx, int(h * 0.35)), 5, 1)


def draw_filler(canvas: pygame.Surface, v: View, t: float) -> None:
    w, h = canvas.get_size()
    canvas.fill((16, 24, 48))
    for i in range(0, w, 8):
        y = int(h * 0.62 + math.sin(t * 0.8 + i * 0.05) * 6)
        pygame.draw.rect(canvas, (24, 36, 70), (i, y, 8, h - y))
    logo.draw_mark(canvas, w // 2, 42, v.show, r=24, t=t)
    logo.draw_text(canvas, logo.wordmark(), w // 2, 76, 1, gap=2, center=True)
    text(canvas, schedule.get(v.show).title, w // 2, 98, 14, center=True)
    text(canvas, "we'll be right back", w // 2, 116, 8, (180, 190, 220), center=True)
    if v.map_state:
        text(canvas, f"{v.map_state} · {v.temp_c}°C", w // 2, 130, 8, (220, 220, 160), center=True)
    pygame.draw.rect(canvas, (255, 255, 255), (w // 2 - 20 + int(math.sin(t * 3) * 18), 142, 4, 4))


_on_since: tuple[tuple, float] = ((), 0.0)


def _elapsed(v: View, t: float) -> float:
    """Seconds since this segment's picture came up: the View carries no elapsed time of
    its own, so the first frame of each (slot, mode) starts the count."""
    global _on_since
    key = (v.slot_id, v.mode, v.show)
    if _on_since[0] != key:
        _on_since = (key, t)
    return t - _on_since[1]


@lru_cache(maxsize=8)
def ident_onsets(show: str) -> list[float]:
    """The tune's note times in this show's arrangement: the ident lands a piece on each."""
    from . import assets, jingle

    music = assets.IDENT_MUSIC.get(show, show)
    if music in jingle.ONSETS:                       # a tune of its own (Marina Row's theme)
        return jingle.onsets(voicing=music)
    return jingle.onsets(voicing=show if show in jingle.VOICINGS else "news")


def draw_bumper(canvas: pygame.Surface, v: View, t: float) -> None:
    logo.draw_ident(canvas, _elapsed(v, t), v.show, ident_onsets(v.show))


def draw_breaking(canvas: pygame.Surface, v: View, t: float) -> None:
    """The card over the breaking sting: red, flashing, with the story's caption."""
    w, h = canvas.get_size()
    canvas.fill((150, 10, 16))
    for i in range(0, w + h, 24):                                 # diagonal stripes, moving
        x = i - int(t * 40) % 24
        pygame.draw.line(canvas, (175, 20, 26), (x, 0), (x - h, h), 8)
    pygame.draw.rect(canvas, (20, 10, 12), (0, 52, w, 56))
    if int(t * 3) % 2 == 0:
        text(canvas, "BREAKING NEWS", w // 2, 70, 14, center=True)
    else:
        text(canvas, "BREAKING NEWS", w // 2, 70, 14, (255, 210, 80), center=True)
    title = v.lower_third[0] if v.lower_third else ""
    for k, ln in enumerate(wrap(title, 8, w - 40, 2)):
        text(canvas, ln, w // 2, 90 + k * 10, 8, (240, 230, 230), center=True)
    text(canvas, "PORT WEXLEY NEWS", w // 2, 130, 8, (255, 200, 200), center=True)


def _studio_bg(canvas: pygame.Surface, t: float) -> None:
    backdrops.draw(canvas, "studio_wide")
    if not backdrops.has_art("studio_wide"):
        for i in range(6):                                        # the placeholder's back-wall screens
            pygame.draw.rect(canvas, (70, 110, 180), (16 + i * 50, 34 + int(math.sin(t + i) * 2), 32, 20))


CLOSE_CROP = pygame.Rect(50, 45, 160, 90)      # a 2x zoom on the anchor's end of the desk
WALL_SCREEN = pygame.Rect(40, 20, 180, 120)    # the weather wall's big screen
WALL_PANEL = pygame.Rect(234, 20, 76, 124)
_studio_buf: pygame.Surface | None = None


def _studio_close(canvas: pygame.Surface, v: View, t: float) -> None:
    """The desk shot again through a tighter lens: paint wide, crop, scale 2x."""
    global _studio_buf
    if _studio_buf is None:
        _studio_buf = pygame.Surface(CANVAS)
    _studio_bg(_studio_buf, t)
    pygame.transform.scale(_studio_buf.subsurface(CLOSE_CROP), CANVAS, canvas)
    draw_character(canvas, (110 - CLOSE_CROP.x) * 2, (134 - CLOSE_CROP.y) * 2, "anchor", v.mouth, t, scale=4,
                   mood=_mood(v, v.speaker == "anchor"))


def _studio_wall(canvas: pygame.Surface, v: View, t: float) -> None:
    """The anchor at the big wall, the story's location up on the screen."""
    backdrops.draw(canvas, "weather_wall")
    if v.board == "travel":                  # the travel: the bus, the ferry and the tide, not a place (travelboard.py)
        travelboard.draw(canvas, tuple(WALL_SCREEN), datetime.fromtimestamp(schedule.now()), v.weather, t, text,
                         lambda s, size: font(size).size(s))
    else:
        canvas.blit(backdrops.picture(v.backdrop, v.tod, v.weather, WALL_SCREEN.size), WALL_SCREEN)
    pygame.draw.rect(canvas, (20, 20, 30), WALL_PANEL)
    tag = (200, 30, 30) if v.wall_label == "LIVE" else (200, 170, 60)
    pygame.draw.rect(canvas, tag, (WALL_PANEL.x + 4, WALL_PANEL.y + 6, WALL_PANEL.w - 8, 12))
    text(canvas, v.wall_label, WALL_PANEL.centerx, WALL_PANEL.y + 12, 8, center=True, maxw=WALL_PANEL.w - 10)
    y = WALL_PANEL.y + 24
    name = "the Grey, the coast bus and the Saltby ferry" if v.board == "travel" else locations.get(v.backdrop).name
    for ln in wrap(name[:1].upper() + name[1:], 8, WALL_PANEL.w - 8, 3):
        text(canvas, ln, WALL_PANEL.x + 4, y, 8, (220, 220, 230))
        y += 10
    who = v.presenter or "anchor"
    draw_character(canvas, 270, 152, who, v.mouth if v.speaker == who else 0.0, t, scale=2,
                   mood=_mood(v, v.speaker == who))
    draw_locator(canvas, v, t, locator.WALL_RECT)


LATE_LIGHT = (0.86, 0.84, 0.96)                 # the talk show's lights down: a little dimmer and cooler


# A name pinned to a look from outside (entertainment/): a soap character is their actor in costume, whatever the
# name would hash to.
PINNED_LOOKS: dict = {}


def _guest(v: View, name: str | None):
    """A guest's look from their voice and role, as the player found them; by name alone otherwise."""
    if PINNED_LOOKS and (look := PINNED_LOOKS.get((name or "").strip())):
        return look
    return guest_look(name, *v.guests.get(name or "", ("", "", "")))


SET_OVERRIDE: str | None = None     # a one-off's own studio set (registered by tools/one_off.py), or none
SHOW_SETS: dict[str, str] = {}      # a set per show from outside this package (entertainment/), by show id
OVERLAYS: dict = {}                 # and its box over the set: (canvas, view) -> None, drawn when view.overlay
# And what a show draws ON its own set, behind the people: (canvas, view, t) -> None, in pixels and never with
# text() (queued text is laid over the finished frame, so it would not zoom with a close shot). Wexley Wits'
# scoreboard: the set had one painted on, and it stayed blank all night (2026-11-14).
DRESSINGS: dict = {}


PRESS_SEATS = ("anchor", "pundit")      # The Chamber's press bench: Dana, and Bertram Ladner beside her (2026-12-04)


def _interview_set(v: View) -> str:
    """The Last Ferry has its own desk-and-couch set, the sport its corner of the studio; every
    other show uses the armchairs. On The Chamber, Dana talks from the press seats and the
    council debates in the chamber itself. A one-off programme (tools/one_off.py) can bring a set
    of its own, which beats all of these."""
    if SET_OVERRIDE:
        return SET_OVERRIDE
    if getattr(v, "set_id", ""):                                # the item's own: a drama's scene
        return v.set_id
    if v.set == "sports":
        return "studio_sports"
    if v.show == "chamber" and v.people and all(who in PRESS_SEATS for who, _ in v.people):
        return "chamber_press"                                  # Dana and Bertram's: anyone else, the chamber
    return {"late": "studio_late", "panel": "studio_panel", "rockpool": "studio_kids",
            "chamber": "council_chamber", "phonein": "studio_phonein", **SHOW_SETS}.get(v.show, "studio_interview")


def _interview_marks(v: View) -> list[tuple[str, str | None, tuple[int, int, int, int]]]:
    """(who, guest name, mark) for each person on the interview set."""
    marks = locations.MARKS[_interview_set(v)]
    if "gully" in marks:                                        # Rock Pool: Poppy, Gully on her arm, a visitor
        seat = {"kids": "host", "gully": "gully"}
        return [(who, name, marks[seat.get(who, "guest")]) for who, name in v.people[:3]]
    if "a" in marks:                                            # a drama's set: a, b, c in the order they're seated
        return [(who, name, marks[k]) for (who, name), k in zip(v.people, ("a", "b", "c")) if k in marks]
    if len(v.people) == 1:
        who, name = v.people[0]
        if v.show == "late" or v.set == "sports" or _interview_set(v) in ("chamber_press", "studio_phonein"):
            return [(who, name, marks["host"])]     # the monologue, the sports desk, the press bench, Jonah's desk
        return [(who, name, (160, 156, 2, 1))]                  # alone: centre stage, standing
    if len(v.people) >= 2 and "panel_1" in marks:               # The Panel: the chair and up to three
        slots = [marks["host"]] + [marks[k] for k in ("panel_1", "panel_2", "panel_3", "panel_4") if k in marks]
        return [(who, name, slots[i]) for i, (who, name) in enumerate(v.people[:len(slots)])]
    if len(v.people) >= 3 and "guest_far" in marks:             # the late couch: two guests
        slots = [marks["host"], marks["guest_near"], marks["guest_far"]]
        return [(who, name, slots[i]) for i, (who, name) in enumerate(v.people[:3])]
    slots = [marks["host"], marks["guest"]]
    return [(who, name, slots[i]) for i, (who, name) in enumerate(v.people[:2])]


def _speaking(v: View, who: str, name: str | None) -> bool:
    """Is this person the one talking? With two guests on the couch, the name says which."""
    return v.speaker == who and (who != "guest" or not v.guest_name or name == v.guest_name)


def _interview_wide(canvas: pygame.Surface, v: View, t: float) -> None:
    # A drama's scene out of doors (the TV movie on the town's own backdrops) is graded for its time of day, which the
    # scene sets (view.tod); the studio sets ignore it, so every other show is drawn as before.
    backdrops.draw(canvas, _interview_set(v), v.tod if getattr(v, "set_id", "") else "day", t=t)
    if v.show in DRESSINGS and _interview_set(v) == SHOW_SETS.get(v.show):     # on its own set only
        DRESSINGS[v.show](canvas, v, t)
    late = v.show == "late"
    for who, name, (x, y, scale, facing) in _interview_marks(v):
        draw_character(canvas, x, y, who, v.mouth if _speaking(v, who, name) else 0.0, t, scale=scale, facing=facing,
                       look=_guest(v, name) if who == "guest" else None, light=LATE_LIGHT if late else None,
                       mood=_mood(v, _speaking(v, who, name)))


_interview_buf: pygame.Surface | None = None


def draw_interview(canvas: pygame.Surface, v: View, t: float) -> None:
    """The interview set: a presenter and a guest, two presenters, or the talk-show host alone.
    The close shot crops round whoever is speaking, like the sofa's."""
    global _interview_buf
    mark = next((m for who, name, m in _interview_marks(v) if _speaking(v, who, name)), None)
    if v.shot == "close" and mark:
        if _interview_buf is None:
            _interview_buf = pygame.Surface(CANVAS)
        _interview_wide(_interview_buf, v, t)
        x, y = mark[:2]
        crop = pygame.Rect(0, 0, 160, 90)
        crop.midbottom = (x, y + 6)
        crop.clamp_ip(_interview_buf.get_rect())
        pygame.transform.scale(_interview_buf.subsurface(crop), CANVAS, canvas)
    else:
        _interview_wide(canvas, v, t)
    if v.caller:
        _caller_box(canvas, v)
    if v.overlay and v.show in OVERLAYS:
        OVERLAYS[v.show](canvas, v)


CALLER_BOX = pygame.Rect(214, 18, 98, 44)       # top right, under the clock, clear of the studio guest's head
CALLER_WAVE = 5                                 # the waveform's half-height, under where they're ringing from


def _caller_box(canvas: pygame.Surface, v: View) -> None:
    """A phone-in caller: nobody on the set, so a box with their name, where they're ringing from, and
    their voice as a waveform (the envelope that moves a face's mouth), flat while they listen."""
    box = CALLER_BOX
    pygame.draw.rect(canvas, (20, 20, 30), box.inflate(4, 4))
    pygame.draw.rect(canvas, (26, 34, 56), box)
    pygame.draw.rect(canvas, schedule.get(v.show).colour, (box.x, box.y, box.w, 11))
    text(canvas, "ON THE LINE", box.centerx, box.y + 6, 8, center=True)
    name, where = v.caller
    text(canvas, name, box.x + 4, box.y + 14, 8, maxw=box.w - 8)
    text(canvas, where, box.x + 4, box.y + 24, 8, (170, 180, 200), maxw=box.w - 8)
    mid, n = box.bottom - CALLER_WAVE - 2, len(v.wave)
    colour = (120, 220, 160) if any(x > 0.08 for x in v.wave) else (80, 100, 120)
    for k in range(WAVE_BARS):
        x = box.x + 4 + k * (box.w - 8) // WAVE_BARS
        val = v.wave[k - WAVE_BARS + n] if k >= WAVE_BARS - n else 0.0      # the newest on the right
        h = max(1, int(val * CALLER_WAVE))
        pygame.draw.rect(canvas, colour, (x, mid - h, 2, 2 * h))


SOFA = locations.MARKS["studio_sofa"]
SOFA_INSET = pygame.Rect(214, 22, 98, 58)       # the handover box, top right, clear of the clock
_sofa_buf: pygame.Surface | None = None


def _sofa_marks(v: View) -> dict[str, tuple[tuple[int, int, int, int], str | None]]:
    """who -> (mark, guest name): the two hosts, and a guest in the armchair when there is one
    (a presenter booked as a guest sits there as themselves)."""
    marks = {who: (SOFA[who], None) for who in ("host_a", "host_b")}
    for who, name in v.people:
        if who not in marks:
            marks[who] = (SOFA["guest"], name)
            break
    return marks


def _sofa_wide(canvas: pygame.Surface, v: View, t: float) -> None:
    backdrops.draw(canvas, "studio_sofa")
    for who, ((x, y, scale, facing), name) in _sofa_marks(v).items():
        draw_character(canvas, x, y, who, v.mouth if v.speaker == who else 0.0, t, scale=scale, facing=facing,
                       look=_guest(v, name) if who == "guest" else None, mood=_mood(v, v.speaker == who))


def draw_sofa(canvas: pygame.Surface, v: View, t: float) -> None:
    """Morning Tide on the breakfast sofa: two-shot, a close-up on whoever is talking,
    and a box with the location in it while they hand over to a field report."""
    global _sofa_buf
    marks = _sofa_marks(v)
    if v.shot == "close" and v.speaker in marks:
        if _sofa_buf is None:
            _sofa_buf = pygame.Surface(CANVAS)
        _sofa_wide(_sofa_buf, v, t)
        x, y = marks[v.speaker][0][:2]
        crop = pygame.Rect(0, 0, 160, 90)
        crop.midbottom = (x, y + 6)            # head room above, the sofa cushion below
        crop.clamp_ip(_sofa_buf.get_rect())
        pygame.transform.scale(_sofa_buf.subsurface(crop), CANVAS, canvas)
        return
    _sofa_wide(canvas, v, t)
    if v.shot == "wall" and v.backdrop:
        pygame.draw.rect(canvas, (20, 20, 30), SOFA_INSET.inflate(4, 4))
        canvas.blit(backdrops.picture(v.backdrop, v.tod, v.weather, SOFA_INSET.size), SOFA_INSET)
        pygame.draw.rect(canvas, (200, 30, 30), (SOFA_INSET.x + 3, SOFA_INSET.y + 3, 26, 10))
        text(canvas, v.wall_label or "LIVE", SOFA_INSET.x + 16, SOFA_INSET.y + 8, 8, center=True)


def draw_studio(canvas: pygame.Surface, v: View, t: float) -> None:
    if v.show == "breakfast":
        return draw_sofa(canvas, v, t)
    if v.shot == "wall":
        return _studio_wall(canvas, v, t)
    if v.set in ("interview", "sports"):
        return draw_interview(canvas, v, t)
    if v.shot == "close":
        return _studio_close(canvas, v, t)
    _studio_bg(canvas, t)
    draw_character(canvas, 110, 134, "anchor", v.mouth if v.speaker == "anchor" else 0.0, t, scale=2,
                   mood=_mood(v, v.speaker == "anchor"))
    if v.speaker in FIELD_REPORTERS:                              # anchor hands to the reporter box
        pygame.draw.rect(canvas, (20, 20, 20), (190, 40, 110, 80))
        pygame.draw.rect(canvas, (60, 90, 70), (194, 44, 102, 72))
        draw_character(canvas, 245, 112, v.speaker, v.mouth, t, scale=1, mood=v.mood)
        text(canvas, "PHONE" if v.breaking else "LIVE", 198, 46, 8, (255, 80, 80))


def draw_weather(canvas: pygame.Surface, v: View, t: float) -> None:
    backdrops.draw(canvas, "weather_wall")
    pygame.draw.rect(canvas, SKY.get(v.map_state, SKY[None]), (234, 20, 76, 124))   # side panel
    # The town's own map, the sky over it and a temperature at each spot (weathermap.py)
    weathermap.draw(canvas, tuple(WALL_SCREEN), v.map_state, v.temp_c, t, text, lambda s, size: font(size).size(s))
    if v.temp_c is not None:
        pygame.draw.rect(canvas, (20, 20, 30), (236, 24, 70, 40))
        text(canvas, f"{v.temp_c}°C", 271, 44, 14, center=True)
        text(canvas, (v.map_state or "").upper(), 271, 58, 8, (200, 200, 120), center=True)
    draw_character(canvas, 270, 152, "weather", v.mouth if v.speaker == "weather" else 0.0, t, scale=2,
                   mood=_mood(v, v.speaker == "weather"))
    if v.speaker not in (None, "weather"):                       # whoever handed over, small at the left
        draw_character(canvas, 30, FAR_Y, v.speaker, v.mouth, t, scale=1, mood=v.mood)


def draw_field(canvas: pygame.Surface, v: View, t: float) -> None:
    """The reporter on location (Miles, or Tamsin for Full Time); when a resident speaks (a filmed
    piece, a vox pop) they take the frame. On a parallax shot `canvas` is the overlay: the place is
    drawn in present(), and the people on their own layers (`_stands`)."""
    if _par:
        backdrops.draw_effects(canvas, v.backdrop, v.tod, v.weather, t, beam=False)
    else:
        backdrops.draw(canvas, v.backdrop, v.tod, v.weather, t)
    if v.fireworks:
        draw_fireworks(canvas, t)
    if v.bonfire:
        draw_bonfire(canvas, t)
    light = backdrops.person_light(v.backdrop, v.tod, v.weather)
    if v.speaker not in (None, v.reporter):        # a resident, or a presenter interviewed as themselves
        look = _guest(v, v.guest_name) if v.speaker == "guest" else None
        near = _stands(canvas, 156)
        draw_character(near, 215, 156, v.speaker, v.mouth, t, scale=2, facing=-1, look=look, light=light,
                       mood=v.mood)
        draw_character(_stands(canvas, FAR_Y), 62, FAR_Y, v.reporter, 0.0, t, scale=1, light=light,
                       mood=_mood(v, False))
        draw_mic(near, 190, 116)
    else:
        here = _stands(canvas, 160)
        draw_character(here, 90, 160, v.reporter, v.mouth if v.speaker == v.reporter else 0.0, t, scale=2,
                       light=light, mood=_mood(v, v.speaker == v.reporter))
        draw_mic(here, 105, 118)
    if v.tag:
        w = font(8).size(v.tag)[0] + 8
        pygame.draw.rect(canvas, (255, 60, 60) if v.tag == "LIVE" else (40, 140, 150), (8, 8, w, 10))
        text(canvas, v.tag, 8 + w // 2, 13, 8, center=True)
    if v.verdict:
        _verdict_card(canvas, v.verdict)
    draw_locator(canvas, v, t, locator.FIELD_RECT)


def draw_locator(canvas: pygame.Surface, v: View, t: float, rect: tuple[int, int, int, int]) -> None:
    """A news item's place on the town's map, while the player has it up (locator.py): the map at the window's
    size, the spot's ring blinking, the place's name under it."""
    if not v.locator or v.locator not in locator.g.BY_ID:
        return
    x, y, w, h = rect
    lit = int(t * 2) % 2 == 0
    queue_picture(("locator", v.locator, w, h, lit), lambda k, pid=v.locator: locator.picture(pid, (w, h), k, lit),
                  (x, y))
    text(canvas, locator.caption(v.locator), x + w // 2, y + h - locator.CAPTION_H // 2 - 1, 8, center=True,
         maxw=w - 4)


BONFIRE_AT = (150, 104)                          # the far bank of the estuary set, between the presenters
FIREWORK_COLOURS = ((255, 80, 80), (255, 210, 70), (120, 220, 255), (200, 120, 255), (120, 255, 140),
                    (255, 255, 255))
SHELLS, SHELL_S = 4, 2.6                         # shells in the air at once, and each one's life


def draw_bonfire(canvas: pygame.Surface, t: float) -> None:
    """The town bonfire on Bonfire Night, small on the far bank: a glow, the stack and flickering flames."""
    x, y = BONFIRE_AT
    glow = pygame.Surface((72, 40), pygame.SRCALPHA)
    pulse = int(8 * math.sin(t * 7))
    for k in range(6):                                    # soft at the edge, brighter in the middle
        w, h = 72 - k * 11, 40 - k * 6
        pygame.draw.ellipse(glow, (255, 140, 50, 14 + k * 4 + pulse // 2), ((72 - w) // 2, (40 - h) // 2, w, h))
    canvas.blit(glow, (x - 36, y - 28))
    pygame.draw.polygon(canvas, (58, 38, 28), [(x - 11, y), (x + 11, y), (x + 2, y - 7), (x - 2, y - 7)])
    rng = random.Random(int(t * 10))                      # the flames change ten times a second
    for i in range(7):
        h = 5 + rng.randint(0, 9) + (4 if 2 <= i <= 4 else 0)
        fx = x - 9 + i * 3 + rng.randint(-1, 1)
        colour = (255, 200, 60) if h > 11 else (255, 120, 30) if h > 7 else (220, 60, 20)
        pygame.draw.polygon(canvas, colour, [(fx - 2, y - 3), (fx + 2, y - 3), (fx + rng.randint(-1, 1), y - 3 - h)])


def draw_fireworks(canvas: pygame.Surface, t: float) -> None:
    """Fireworks over the location: SHELLS staggered shells, each a rising trail and then a burst of sparks
    that spreads, falls a little and fades. The same `t` always draws the same sky."""
    for k in range(SHELLS):
        phase = (t + k * SHELL_S / SHELLS) / SHELL_S
        n, f = int(phase), phase - int(phase)
        rng = random.Random(f"firework|{k}|{n}")
        cx, cy = rng.randint(24, 296), rng.randint(14, 58)
        colour = rng.choice(FIREWORK_COLOURS)
        if f < 0.22:                                      # the trail going up
            ty = 100 - (100 - cy) * f / 0.22
            pygame.draw.line(canvas, (255, 228, 180), (cx, int(ty)), (cx, int(ty) + 4))
            continue
        g = (f - 0.22) / 0.78
        r, fade, drop = 4 + 24 * math.sqrt(g), 1 - g, 7 * g * g
        c = tuple(int(v * (0.35 + 0.65 * fade)) for v in colour)
        tail = tuple(v // 2 for v in c)
        size = 2 if fade > 0.45 else 1
        for i in range(20):                               # each spark with a short tail back towards the centre
            a = 2 * math.pi * i / 20 + rng.random() * 0.25
            reach = r * (0.75 + 0.25 * ((i * 7) % 4) / 3)
            px, py = cx + reach * math.cos(a), cy + reach * math.sin(a) + drop
            qx, qy = cx + reach * 0.8 * math.cos(a), cy + reach * 0.8 * math.sin(a) + drop * 0.8
            pygame.draw.line(canvas, tail, (int(qx), int(qy)), (int(px), int(py)))
            pygame.draw.rect(canvas, c, (int(px), int(py), size, size))
        if g < 0.3:                                       # the flash at the heart of the burst
            pygame.draw.circle(canvas, (255, 250, 220), (cx, cy), int(3 * (1 - g / 0.3)) + 1)


VERDICT_CARD = pygame.Rect(176, 24, 136, 62)    # top right of the location, clear of the clock and Meg
STAR_GOLD, STAR_EMPTY = (245, 196, 60), (70, 76, 96)


def _star(canvas: pygame.Surface, cx: int, cy: int, r: int, colour) -> None:
    pts = [(cx + (r if k % 2 == 0 else r * 0.45) * math.sin(k * math.pi / 5),
            cy - (r if k % 2 == 0 else r * 0.45) * math.cos(k * math.pi / 5)) for k in range(10)]
    pygame.draw.polygon(canvas, colour, pts)


def _verdict_card(canvas: pygame.Surface, r: dict) -> None:
    """Out and About's review: the place, its stars out of five and the one-line verdict."""
    box = VERDICT_CARD
    pygame.draw.rect(canvas, (20, 20, 30), box.inflate(4, 4))
    pygame.draw.rect(canvas, (30, 40, 34), box)
    pygame.draw.rect(canvas, schedule.get("outabout").colour, (box.x, box.y, box.w, 12))
    text(canvas, r["place"], box.centerx, box.y + 6, 8, center=True, maxw=box.w - 6)
    for k in range(5):
        _star(canvas, box.x + 24 + k * 22, box.y + 24, 7, STAR_GOLD if k < r["stars"] else STAR_EMPTY)
    for i, ln in enumerate(wrap(r["verdict"], 8, box.w - 8, 2)):
        text(canvas, ln, box.centerx, box.y + 40 + i * 10, 8, (225, 230, 225), center=True)


def _title_card(v: View) -> bool:
    """A special's opening title card is up: the first chapter's first seconds, or a chapter that says it is
    one ("card", a one-off's title after its cold open)."""
    return bool(v.chapter) and v.chapter.get("card", v.chapter.get("number") == 1) and v.chapter_age_s < 7.0


# A show's own shot in the documentary look: (canvas, view, t) -> None, drawn instead of the presenter on location;
# the letterbox, the archive grade and the chapter cards go over it as over any special. tools/one_off.py registers
# one for a hand-written documentary, for its own run only.
SPECIAL_SHOTS: dict = {}


def draw_special(canvas: pygame.Surface, v: View, t: float) -> None:
    """Documentary look: letterboxed location, presenter or guest, chapter cards."""
    (SPECIAL_SHOTS.get(v.show) or _special_shot)(canvas, v, t)
    documentary_frame(canvas, v)


def _special_shot(canvas: pygame.Surface, v: View, t: float) -> None:
    """The documentary's own picture: Miles or Hugh on location, or a guest with the presenter beyond."""
    w, h = canvas.get_size()
    backdrops.draw(canvas, v.backdrop, v.tod, v.weather, t)
    # Slightly desaturated, moodier grade: a translucent dark wash.
    wash = pygame.Surface((w, h), pygame.SRCALPHA)
    wash.fill((10, 10, 30, 70))
    canvas.blit(wash, (0, 0))
    light = backdrops.person_light(v.backdrop, v.tod, v.weather)
    # Miles or Hugh presents; an archive clip of Miles in a history piece shows Miles.
    host = v.presenter if v.presenter in ("reporter", "historian") else "reporter"
    who = v.speaker if v.speaker in ("reporter", "historian") else host
    if v.speaker == "guest":
        draw_character(canvas, 215, 152, "guest", v.mouth, t, scale=2, facing=-1, look=_guest(v, v.guest_name),
                       light=light, mood=v.mood)
        draw_character(canvas, 62, FAR_Y, host, 0.0, t, scale=1, light=light, mood=_mood(v, False))
        draw_mic(canvas, 72, FAR_Y - 26)
    else:
        draw_character(canvas, 90, 152, who, v.mouth if v.speaker == who else 0.0, t, scale=2, light=light,
                       mood=_mood(v, v.speaker == who))
        draw_mic(canvas, 105, 110)


def documentary_frame(canvas: pygame.Surface, v: View) -> None:
    """Over a documentary's picture: the archive grade, the letterbox, the strand label and the chapter cards."""
    w, h = canvas.get_size()
    if v.archive:                                    # archive footage: black and white with a warm cast
        canvas.blit(pygame.transform.grayscale(canvas), (0, 0))
        tint = pygame.Surface((w, h), pygame.SRCALPHA)
        tint.fill((120, 90, 40, 40))
        canvas.blit(tint, (0, 0))
    # Letterbox bars
    pygame.draw.rect(canvas, (0, 0, 0), (0, 0, w, 14))
    pygame.draw.rect(canvas, (0, 0, 0), (0, h - 28, w, 14))
    label = v.strand or "SPECIAL REPORT"
    lw = max(70, len(label) * 5 + 10)                 # the strand name can be longer than "SPECIAL REPORT"
    pygame.draw.rect(canvas, (200, 170, 60), (8, 3, lw, 9))
    text(canvas, label, 8 + lw // 2, 7, 8, (20, 20, 20), center=True)
    if v.archive:                                    # beside the label: at the top right the clock covered it
        pygame.draw.rect(canvas, (230, 230, 230), (8 + lw + 4, 3, 44, 9))
        text(canvas, "ARCHIVE", 8 + lw + 26, 7, 8, (20, 20, 20), center=True)

    ch = v.chapter
    if ch:
        if _title_card(v):
            # Title card over the opening seconds
            card = pygame.Surface((w, h), pygame.SRCALPHA)
            card.fill((5, 5, 15, 225))
            canvas.blit(card, (0, 0))
            _layer.clear()                          # the card covers the strand label's words as well
            text(canvas, ch.get("kicker", "A PORT WEXLEY NEWS SPECIAL"), w // 2, 46, 8, (200, 170, 60), center=True)
            y = 66
            for ln in wrap(ch.get("title", ""), 14, w - 24, 2):
                text(canvas, ln, w // 2, y, 14, center=True)
                y += 18
            y += 6
            for ln in wrap(ch.get("standfirst", ""), 8, w - 40, 3):
                text(canvas, ln, w // 2, y, 8, (200, 200, 210), center=True)
                y += 11
        elif v.chapter_age_s < 6.0:
            slide = min(1.0, v.chapter_age_s / 0.4)
            x = int(-120 + 128 * slide)
            pygame.draw.rect(canvas, (200, 170, 60), (x, 22, 120, 18))
            text(canvas, f"PART {ch.get('number')}", x + 6, 25, 8, (20, 20, 20))
            text(canvas, ch.get("heading", ""), x + 6, 33, 8, (20, 20, 20), maxw=110)


def draw_advert(canvas: pygame.Surface, v: View, t: float) -> None:
    """A local advert: the business's own place, the owner if they're in it, and the end card.
    No lower third or ticker: it's an advert, not the news."""
    a = v.advert or {}
    backdrops.draw(canvas, v.backdrop, v.tod, v.weather, t)
    owner = a.get("owner")
    if owner:                                       # on screen throughout, talking on their own lines
        who = a.get("owner_id", "guest")
        draw_character(canvas, 250, 150, who, v.mouth if v.speaker in (who, "guest") else 0.0, t, scale=2,
                       facing=-1, look=_guest(v, owner) if who == "guest" else None,
                       light=backdrops.person_light(v.backdrop, v.tod, v.weather))
    accent = tuple(a.get("colour", (200, 60, 60)))
    card = pygame.Rect(10, 116, 196 if owner else 252, 46)
    pygame.draw.rect(canvas, (14, 16, 26), card)
    pygame.draw.rect(canvas, accent, (card.x, card.y, 5, card.h))
    pygame.draw.rect(canvas, accent, (card.x, card.bottom - 13, card.w, 13))
    # A long name drops a size before it's cut: at 14, nineteen of the 32 adverts' names were (2026-11-24).
    name, maxw = a.get("business", ""), card.w - 16
    size = next((s for s in (14, 12) if font(s).size(name)[0] <= maxw), 10)
    text(canvas, name, card.x + 11, card.y + {14: 4, 12: 5, 10: 6}[size], size, maxw=maxw)
    for s, y, colour in ((a.get("tagline", ""), card.y + 21, (215, 215, 225)),
                         (a.get("where", ""), card.bottom - 12, (16, 16, 22))):
        size = fitting(s, (8, 7), maxw)
        text(canvas, s, card.x + 11, y if size == 8 else y + 1, size, colour, maxw=maxw)
    pygame.draw.rect(canvas, (235, 235, 235), (8, 8, 70, 10))
    text(canvas, "ADVERTISEMENT", 43, 13, 8, (30, 30, 36), center=True)


def draw_notice(canvas: pygame.Surface, v: View, t: float) -> None:
    """Continuity's information slide: the programme card or a notice, read by the announcer."""
    c = v.continuity or {}
    w, h = canvas.get_size()
    col = logo.colour(v.show)
    canvas.fill((14, 18, 30))
    for i in range(0, w, 8):                        # the slow sea along the foot of the slide
        y = int(h - 22 + math.sin(t * 0.7 + i * 0.06) * 3)
        pygame.draw.rect(canvas, (22, 30, 52), (i, y, 8, h - y))
    pygame.draw.rect(canvas, col, (0, 0, w, 24))
    logo.draw_mark(canvas, 16, 12, v.show, r=9, t=t)
    logo.draw_text(canvas, logo.wordmark(), 32, 8, 1, gap=1)
    text(canvas, c.get("title", ""), w // 2, 40, 14, center=True, maxw=w - 20)
    pygame.draw.rect(canvas, col, (w // 2 - 40, 52, 80, 2))
    y = 62
    for line in c.get("lines", []):
        for row in wrap(line, 8, w - 40, 3):
            if y > h - 30:
                break
            text(canvas, row, 20, y, 8, (225, 225, 235))
            y += 11
        y += 4


# ------------------------------------------------------------------ overlays


def draw_lower_third(canvas: pygame.Surface, v: View) -> None:
    if not v.lower_third:
        return
    title, sub = v.lower_third
    w, y = canvas.get_width(), LOWER_THIRD_Y
    pygame.draw.rect(canvas, (200, 30, 30), (8, y, 6, 26))
    pygame.draw.rect(canvas, (170, 16, 22) if v.breaking else (20, 20, 30), (14, y, w - 60, 16))
    pygame.draw.rect(canvas, (240, 240, 240), (14, y + 16, w - 60, 10))
    # A long line drops a size or two before it's cut: at 8, the vox pop's question "What's been the best thing in
    # Port Wexley this week, or where's the…" went out (2026-11-28); at 7 it fits, and still reads.
    size = fitting(title, (10, 8, 7), w - 70)
    text(canvas, title, 18, {10: y + 3, 8: y + 4, 7: y + 5}[size], size, maxw=w - 70)
    small = fitting(sub, (8, 7), w - 70)
    text(canvas, sub, 18, y + 17 if small == 8 else y + 18, small, (20, 20, 30), maxw=w - 70)


def draw_ticker(canvas: pygame.Surface, v: View, t: float) -> None:
    w, h = canvas.get_size()
    pygame.draw.rect(canvas, (10, 10, 16), (0, h - 14, w, 14))
    show = schedule.get(v.show)
    if v.breaking and int(t * 2) % 2 == 0:
        pygame.draw.rect(canvas, (230, 40, 40), (0, h - 14, 44, 14))
    else:
        pygame.draw.rect(canvas, show.colour, (0, h - 14, 44, 14))
    label = "BREAKING" if v.breaking else show.ticker
    size = next((n for n in (8, 7) if font(n).size(label)[0] <= 42), 6)      # COASTWIDE is a long word
    text(canvas, label, 22, h - 7, size, center=True, maxw=42)
    items = v.ticker or [f"{show.title.title()}, {channel.CURRENT.said}"]
    s = "   •   ".join(items) + "   •   "
    f = font(8)
    tw = f.size(s)[0] or 1
    x = 48 - int((t * 30) % tw)
    band = pygame.Rect(46, h - 14, w - 46, 14)
    while x < w:
        queue_text(s, 8, (230, 230, 230), (x, h - 7 - f.get_height() // 2), band)
        x += tw


def draw_clock(canvas: pygame.Surface, v: View) -> None:
    w = canvas.get_width()
    pygame.draw.rect(canvas, (10, 10, 16), (w - 44, 4, 40, 12))
    text(canvas, v.clock, w - 24, 10, 8, center=True)
    if v.replay or v.repeat:
        text(canvas, "REPEAT" if v.repeat else "REPLAY", w - 24, 22, 8, (255, 200, 80), center=True)


def draw_teletext(canvas: pygame.Surface, v: View, t: float) -> None:
    """SEVENTEXT overnight (teletext.py): the page up now, its letters at the window's size."""
    from datetime import datetime

    from . import teletext

    tt = v.teletext or {}
    teletext.draw(canvas, tt.get("page") or {}, tt.get("prev", 100), tt.get("since", 99.0),
                  datetime.fromtimestamp(tt.get("now") or schedule.now()), queue_picture)


SCENES = {"filler": draw_filler, "bumper": draw_bumper, "studio": draw_studio, "weather": draw_weather,
          "field": draw_field, "special": draw_special, "breaking": draw_breaking,
          "advert": draw_advert, "ident": draw_bumper, "notice": draw_notice, "teletext": draw_teletext}


PROGRAMMES = ("studio", "weather", "field", "special")
NO_CLOCK: set[str] = set()      # a show's own whole-frame cards, registered from outside (a film's titles, its credits)


def shows_bug(v: View) -> bool:
    """The corner logo is up during programmes: not on idents, breaking news, the test card,
    the filler, adverts, or a special's title card."""
    return v.mode in PROGRAMMES and not v.breaking and not (v.mode == "special" and _title_card(v))


_film_on: tuple[str, float] | None = None   # the film present() draws over the window this frame


def render(canvas: pygame.Surface, v: View, t: float, *, debug: str | None = None, overlays: bool = True) -> None:
    """One frame of `v` on the canvas. overlays=False leaves off the station's own captions (the lower third,
    ticker and clock), for a clip that carries its own (tools/shorts.py)."""
    global _par, _film_on
    _layer.clear()
    _pictures.clear()
    _film_on = v.film if v.mode == "film" else None
    if _film_on is None:
        film.stop()
    _par = _parallax(v, t)
    flat, canvas = canvas, (_par.overlay if _par else canvas)
    if v.mode == "testcard":
        draw_test_card(canvas, t, v)
        if v.resume_at and overlays:
            draw_clock(canvas, v)
    elif v.mode == "teletext":
        draw_teletext(canvas, v, t)                  # the page is the whole screen, its own clock included
    elif v.mode == "film":
        canvas.fill((0, 0, 0))                       # the film is drawn at the window's size (present)
    else:
        SCENES.get(v.mode, draw_studio)(canvas, v, t)
        if overlays and not getattr(v, "bare", False) and v.mode not in ("bumper", "breaking", "advert", "ident", "notice"):
            draw_lower_third(canvas, v)
            draw_ticker(canvas, v, t)
        if shows_bug(v):
            logo.draw_bug(canvas)
        if overlays and not (getattr(v, "bare", False) and v.mode == "studio") and v.mode not in NO_CLOCK:
            draw_clock(canvas, v)
    if debug:
        # Bottom-left, between the lower third and the ticker, clear of scene tags.
        text(canvas, debug, 2, canvas.get_height() - 24, 8, (255, 255, 120))
    if _par:
        _par.flatten(flat, v, t)


# The Christmas programmes' sets, where they have no location of their own (christmas.py).
from . import christmas as _christmas  # noqa: E402

SHOW_SETS.update(_christmas.SETS)
backdrops.DRESSED.update(_christmas.DRESSED)        # the harbour church, dressed from Christmas Eve to Twelfth Night
