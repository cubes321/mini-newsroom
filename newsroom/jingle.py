"""Channel 7's sonic logo: a few notes written down here, rendered in numpy.

The notes are the station's tune, so they live in code rather than in a generated file:
every show's ident, the breaking sting and the music bed are arrangements of the same
motif, and the logo animation (logo.py) keys its reveal off `onsets()`.

- `MOTIFS`: candidate tunes as (MIDI note, beats) pairs; None is a rest. The last note is
  the held one, and `chord` is the chord under it.
- `render(name, voicing)`: 44.1 kHz stereo float32. Voicings: news (vibes and Rhodes),
  breakfast (glockenspiel and marimba, a third up), magazine (strings and funk bass),
  late (lounge piano, slower), sport (a tone up and faster, over a drum kit), breaking (the
  opening notes in minor, urgent).
- `python -m newsroom.jingle --audition DIR` writes every candidate in every voicing.

The synthesis is deliberately simple (FM brass, additive partials, FFT filters and a
noise reverb); Stable Audio 3 restyles these renders in tools/station_audio.py.
"""
from __future__ import annotations

import argparse
import subprocess
from functools import lru_cache
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

SR = 44100
RNG = np.random.default_rng(7)


@dataclass(frozen=True)
class Motif:
    title: str
    notes: list[tuple[int | None, float]]
    chord: list[int]                       # the chord under the held last note
    bpm: float = 128.0
    minor: dict[int, int] = field(default_factory=lambda: {64: 63, 76: 75, 88: 87, 69: 68, 81: 80})


# All in C, so they compare like for like; arrangements transpose.
MOTIFS: dict[str, Motif] = {
    "beacon": Motif("Beacon", [(72, .5), (67, .5), (72, .5), (76, .5), (79, 2.5)],
                    [48, 55, 60, 64, 67], bpm=112),
    "turn": Motif("The Turn", [(67, .5), (72, .75), (71, .25), (72, .5), (79, 2.5)],
                  [48, 55, 60, 64, 67], bpm=112),
    "seven": Motif("Seven Notes", [(72, .25), (74, .25), (76, .25), (79, .75), (76, .25), (79, .25), (84, 2.5)],
                   [48, 55, 60, 64, 67], bpm=104),
    "sixth": Motif("Seaside Sixth", [(72, .75), (76, .25), (79, .5), (81, 1.0), (79, 2.5)],
                   [48, 55, 60, 64, 69], bpm=112),
}
DEFAULT = "beacon"

# How each show plays the tune: transpose (semitones), tempo factor.
VOICINGS: dict[str, tuple[int, float]] = {
    "news": (0, 1.0),
    "breakfast": (4, 1.08),
    "magazine": (-3, 1.0),
    "late": (-5, 0.78),
    "sport": (2, 1.15),
    "breaking": (0, 1.35),
    # The shows built since 2026-10-29, each with two styles for the listening page (SHOW_STYLES)
    "quayside": (2, 1.05),
    "phonein": (5, 1.1),
    "outabout": (-5, 0.95),
    "rockpool": (7, 1.2),
    "panel": (-2, 0.95),
    "chamber": (-4, 0.85),
    "inquiry": (-7, 0.82),       # in the minor: the one serious show of the evening
    "wits": (3, 1.12),           # Wexley Wits, and Channel 8's idents and closedown (entertainment/)
}
MINOR_VOICINGS = ("breaking", "inquiry")


def _hz(n: float) -> float:
    return 440.0 * 2 ** ((n - 69) / 12)


def _t(dur: float) -> np.ndarray:
    return np.arange(int(SR * dur)) / SR


def _filter(x: np.ndarray, lo: float | None = None, hi: float | None = None, order: int = 2) -> np.ndarray:
    """Smooth FFT band filter: `hi` is a low-pass corner, `lo` a high-pass one."""
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR) + 1e-9
    gain = np.ones_like(f)
    if hi:
        gain /= np.sqrt(1 + (f / hi) ** (2 * order))
    if lo:
        gain /= np.sqrt(1 + (lo / f) ** (2 * order))
    return np.fft.irfft(spec * gain, len(x))


def _env(n: int, a: float, r: float, hold_s: float, decay: float = 0.0) -> np.ndarray:
    t = np.arange(n) / SR
    env = np.minimum(1.0, t / max(a, 1e-4)) * np.exp(-decay * t)
    rel = np.clip(1 - (t - hold_s) / max(r, 1e-4), 0, 1)
    return env * np.where(t > hold_s, rel, 1.0)


# --- instruments: each returns a mono note of `dur` (plus its own release) ---

def brass(f: float, dur: float, vel: float = 1.0) -> np.ndarray:
    t = _t(dur + 0.25)
    amp = _env(len(t), 0.05, 0.2, dur) * (1 - 0.15 * np.minimum(1, t / 0.3))
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5.5 * t) * np.minimum(1, t / 0.4)
    phi = 2 * np.pi * np.cumsum(f * vib) / SR
    y = np.sin(phi + (0.6 + 3.2 * amp) * np.sin(phi))
    return y * amp * vel


def section(f: float, dur: float, vel: float = 1.0) -> np.ndarray:
    """Three detuned brass players and one an octave down, as one mono line."""
    out = sum(brass(f * 2 ** (c / 1200), dur, vel) for c in (-7, 0, 6)) / 3
    return out + 0.45 * brass(f / 2, dur, vel)


def timpani(f: float, vel: float = 1.0) -> np.ndarray:
    t = _t(2.2)
    sweep = f * (1 + 0.03 * np.exp(-t * 20))
    phi = 2 * np.pi * np.cumsum(sweep) / SR
    y = np.sin(phi) + 0.5 * np.sin(1.5 * phi) * np.exp(-t * 4) + 0.3 * np.sin(1.99 * phi) * np.exp(-t * 6)
    thud = _filter(RNG.standard_normal(len(t)), hi=300) * np.exp(-t * 30) * 0.6
    return (y * np.exp(-t * 2.2) + thud) * vel * 0.9


def cymbal_swell(dur: float, vel: float = 1.0) -> np.ndarray:
    """Noise that rises over `dur` and rings on after it."""
    n = int(SR * (dur + 2.0))
    t = np.arange(n) / SR
    noise = _filter(RNG.standard_normal(n), lo=3000)
    env = np.where(t < dur, (t / dur) ** 2, np.exp(-(t - dur) * 2.5))
    return noise * env * 0.12 * vel


def glock(f: float, dur: float, vel: float = 1.0) -> np.ndarray:
    t = _t(max(dur, 1.6))
    parts = [(1, 1, 2.2), (2.76, .35, 6), (5.4, .18, 11), (8.93, .08, 16)]
    return sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-d * t) for r, a, d in parts) * vel * 0.6


def marimba(f: float, dur: float, vel: float = 1.0) -> np.ndarray:
    t = _t(max(dur, 1.0))
    parts = [(1, 1, 5), (4.0, .3, 16), (9.2, .1, 30)]
    return sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-d * t) for r, a, d in parts) * vel * 0.7


def _saw(f: float, t: np.ndarray) -> np.ndarray:
    k = np.arange(1, int(min(40, (SR / 2) / f)) + 1)
    return (np.sin(2 * np.pi * f * np.outer(t, k)) / k).sum(axis=1)


def strings(f: float, dur: float, vel: float = 1.0) -> np.ndarray:
    t = _t(dur + 0.5)
    y = sum(_saw(f * 2 ** (c / 1200), t) for c in (-9, 0, 8)) / 3
    y = _filter(y, hi=2600)
    return y * _env(len(t), 0.12, 0.45, dur) * vel * 0.5


def bass(f: float, dur: float, vel: float = 1.0) -> np.ndarray:
    t = _t(dur + 0.05)
    y = _filter(_saw(f, t), hi=900)
    return y * _env(len(t), 0.005, 0.05, dur, decay=3.0) * vel * 0.8


def piano(f: float, dur: float, vel: float = 1.0) -> np.ndarray:
    t = _t(max(dur, 0.6) + 1.2)
    y = np.zeros_like(t)
    for k in range(1, 11):
        fk = f * k * np.sqrt(1 + 0.0004 * k * k)
        if fk > SR / 2:
            break
        y += np.sin(2 * np.pi * fk * t) / k ** 1.3 * np.exp(-(1.2 + 0.7 * k) * t)
    damp = np.where(t > dur + 0.6, np.exp(-(t - dur - 0.6) * 8), 1.0)
    hammer = _filter(RNG.standard_normal(len(t)), lo=1500) * np.exp(-t * 80) * 0.05
    return (y * damp + hammer) * vel * 0.55


def analog(f: float, dur: float, vel: float = 1.0) -> np.ndarray:
    """A 70s mono-synth lead: two detuned saws and a square sub, with a filter that opens on each note."""
    t = _t(dur + 0.3)
    raw = _saw(f * 2 ** (-6 / 1200), t) + _saw(f * 2 ** (6 / 1200), t) + 0.5 * np.sign(np.sin(np.pi * f * t))
    dark, bright = _filter(raw, hi=700), _filter(raw, hi=5000)
    sweep = np.exp(-t * 5)
    return (dark + sweep * (bright - dark)) * _env(len(t), 0.01, 0.25, dur) * vel * 0.35


def synth_pad(f: float, dur: float, vel: float = 1.0) -> np.ndarray:
    """An ARP string-ensemble pad: detuned saws with a slow chorus wobble."""
    t = _t(dur + 0.8)
    y = sum(_saw(f * 2 ** (c / 1200), t) for c in (-12, 0, 11))
    wob = 1 + 0.15 * np.sin(2 * np.pi * 0.6 * t)
    return _filter(y, hi=1800) * wob * _env(len(t), 0.25, 0.8, dur) * vel * 0.25


def vibes(f: float, dur: float, vel: float = 1.0) -> np.ndarray:
    t = _t(max(dur, 1.2) + 1.0)
    trem = 1 + 0.35 * np.sin(2 * np.pi * 5.0 * t)
    y = np.sin(2 * np.pi * f * t) * np.exp(-t * 1.2) + 0.25 * np.sin(2 * np.pi * f * 4 * t) * np.exp(-t * 8)
    return y * trem * vel * 0.6


def rhodes(f: float, dur: float, vel: float = 1.0) -> np.ndarray:
    """An electric piano: soft FM bell with a tine at fourteen times the pitch."""
    t = _t(max(dur, 0.5) + 1.0)
    idx = 1.2 * np.exp(-t * 3)
    y = np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * t))
    tine = 0.15 * np.sin(2 * np.pi * f * 14 * t) * np.exp(-t * 25)
    damp = np.where(t > dur + 0.3, np.exp(-(t - dur - 0.3) * 6), 1.0)
    return (y * np.exp(-t * 0.9) + tine) * damp * vel * 0.5


def harp(f: float, vel: float = 1.0) -> np.ndarray:
    t = _t(1.6)
    y = sum(np.sin(2 * np.pi * f * k * t) / k ** 1.6 * np.exp(-(2.0 + k) * t) for k in range(1, 7))
    return y * np.minimum(1, t / 0.003) * vel * 0.5


def tick(vel: float = 1.0) -> np.ndarray:
    t = _t(0.06)
    return _filter(RNG.standard_normal(len(t)), lo=7000) * np.exp(-t * 90) * 0.25 * vel


def kick(vel: float = 1.0) -> np.ndarray:
    t = _t(0.4)
    phi = 2 * np.pi * np.cumsum(45 + 80 * np.exp(-t * 35)) / SR
    click = _filter(RNG.standard_normal(len(t)), lo=2000) * np.exp(-t * 300) * 0.15
    return (np.sin(phi) * np.exp(-t * 9) + click) * vel * 0.9


def clap(vel: float = 1.0) -> np.ndarray:
    """Hands together: three quick bursts of band-passed noise and a short tail."""
    t = _t(0.3)
    noise = _filter(RNG.standard_normal(len(t)), lo=900, hi=5000)
    env = sum(np.where(t >= d, np.exp(-(t - d) * 250), 0.0) for d in (0.0, 0.011, 0.022))
    env = env + np.where(t >= 0.03, 0.6 * np.exp(-(t - 0.03) * 20), 0.0)
    return noise * env * 0.35 * vel


def clav(f: float, dur: float, vel: float = 1.0) -> np.ndarray:
    """A clavinet: a bright, nasal pluck, damped as soon as the key comes up."""
    t = _t(dur + 0.08)
    y = _filter(_saw(f, t) - 0.6 * _saw(f * 2, t), lo=350, hi=4500)
    return y * _env(len(t), 0.002, 0.05, dur * 0.7, decay=5.0) * vel * 0.5


# --- arranging ---

class _Mix:
    def __init__(self, seconds: float):
        self.buf = np.zeros((int(SR * seconds), 2), dtype=np.float64)

    def add(self, at_s: float, mono: np.ndarray, gain: float = 1.0, pan: float = 0.0) -> None:
        i = int(at_s * SR)
        if i >= len(self.buf):
            return
        seg = mono[: len(self.buf) - i] * gain
        self.buf[i:i + len(seg), 0] += seg * np.sqrt((1 - pan) / 2)
        self.buf[i:i + len(seg), 1] += seg * np.sqrt((1 + pan) / 2)


def _kit(mix: _Mix, beat: float, until: float, four: bool = False, sixteenths: bool = False) -> None:
    """A drum kit up to `until`: kick on one and three (every beat if `four`), claps on two and
    four, hats on the eighths (or sixteenths)."""
    per = 4 if sixteenths else 2
    k = 0
    while k * beat / per < until - 1e-6:
        at = k * beat / per
        if k % per == 0:
            b = k // per
            if four or b % 2 == 0:
                mix.add(at, kick(), 0.7)
            if b % 2 == 1:
                mix.add(at, clap(), 0.6, pan=-0.15)
        mix.add(at, tick(1.0 if k % 2 else 0.5), 0.9, pan=0.35)
        k += 1


def _reverb(buf: np.ndarray, seconds: float, mix: float) -> np.ndarray:
    n = int(SR * seconds)
    t = np.arange(n) / SR
    out = buf.copy()
    for ch in (0, 1):
        ir = RNG.standard_normal(n) * np.exp(-6.9 * t / seconds)
        ir = _filter(ir, hi=6000) * 0.02
        size = len(buf) + n
        wet = np.fft.irfft(np.fft.rfft(buf[:, ch], size) * np.fft.rfft(ir, size), size)[: len(buf)]
        out[:, ch] = buf[:, ch] * (1 - mix) + wet * mix * 3
    return out


def _events(m: Motif, transpose: int, tempo: float, minor: bool) -> list[tuple[float, float, int]]:
    """(start_s, dur_s, midi) for each sounding note."""
    beat = 60.0 / (m.bpm * tempo)
    out, at = [], 0.0
    for note, beats in m.notes:
        if note is not None:
            n = m.minor.get(note, note) if minor else note
            out.append((at, beats * beat, n + transpose))
        at += beats * beat
    return out


# A show's ident to a tune of its own, not the station's in a voicing (Marina Row's theme, 2026-12-15): its note
# times, for the logo's five pieces and the spoken ident after the last, by its music's name (assets.IDENT_MUSIC).
ONSETS: dict[str, list[float]] = {}


def has_voicing(name: str) -> bool:
    return name in VOICINGS or name in ONSETS


def onsets(name: str = DEFAULT, voicing: str = "news") -> list[float]:
    """When each note of the tune starts, in seconds: the logo reveals one piece per onset."""
    if voicing in ONSETS:
        return list(ONSETS[voicing])
    transpose, tempo = VOICINGS[voicing]
    return [s for s, _, _ in _events(MOTIFS[name], transpose, tempo, voicing in MINOR_VOICINGS)]


# The sound of the voicings that have more than one; the others are kept for auditions.
NEWS_STYLES = ("brass", "synth", "vibes", "strings")
NEWS_STYLE = "vibes"            # chosen by ear 2026-10-27 (code render, vibes-A)
SPORT_STYLES = ("funk", "drive", "disco")
SPORT_STYLE = "drive"           # chosen by ear 2026-10-29 (Full Time: synth lead, four on the floor)
BREAKING_STYLES = ("brass", "vibes", "synth", "strings")
BREAKING_STYLE = "vibes"        # chosen by ear 2026-10-29, replacing the brass kept "for now"
STYLES = {"news": NEWS_STYLE, "sport": SPORT_STYLE, "breaking": BREAKING_STYLE}
# The newer shows' two styles each, heard side by side on a listening page; SHOW_STYLE is the one chosen.
SHOW_STYLES: dict[str, tuple[str, str]] = {
    "quayside": ("ticker", "rhodes"),
    "phonein": ("bright", "piano"),
    "outabout": ("folk", "flute"),
    "rockpool": ("xylo", "toy"),
    "panel": ("piano", "synth"),
    "chamber": ("organ", "strings"),
    "inquiry": ("piano", "cello"),
    "wits": ("gameshow", "honkytonk"),
}
SHOW_STYLE = {                  # chosen by ear 2026-11-04
    "quayside": "ticker", "phonein": "bright", "outabout": "folk", "rockpool": "toy", "panel": "synth",
    "chamber": "organ", "inquiry": "cello",
    "wits": "gameshow",         # chosen by ear 2026-11-13 over honkytonk: also Channel 8's ident and closedown
}
STYLES.update(SHOW_STYLE)


def render(name: str = DEFAULT, voicing: str = "news", tail_s: float = 1.8, style: str | None = None) -> np.ndarray:
    """The tune in a show's arrangement, 44.1 kHz stereo float32. Cached: don't change the array."""
    return _render(name, voicing, tail_s, style or STYLES.get(voicing, ""))


@lru_cache(maxsize=16)
def _render(name: str, voicing: str, tail_s: float, style: str) -> np.ndarray:
    m = MOTIFS[name]
    transpose, tempo = VOICINGS[voicing]
    minor = voicing in MINOR_VOICINGS
    ev = _events(m, transpose, tempo, minor)
    if voicing == "breaking":
        ev = ev[:3]
    last_at, last_dur, _ = ev[-1]
    end = last_at + last_dur
    mix = _Mix(end + tail_s + 0.5)
    chord = [(m.minor.get(c, c) if minor else c) + transpose for c in m.chord]
    root = chord[0]
    beat = 60.0 / (m.bpm * tempo)

    if voicing == "sport":
        lead = {"funk": clav, "drive": analog, "disco": strings}[style]
        for at, dur, n in ev:
            mix.add(at, lead(_hz(n), dur * 0.9), 0.5, pan=0.15)
            if style == "funk":
                mix.add(at, strings(_hz(n + 12), dur * 0.95, 0.6), 0.16, pan=-0.25)
            else:
                mix.add(at + 0.01, lead(_hz(n + 12), dur * 0.9, 0.5), 0.22, pan=-0.3)
        for k in range(int(round(last_at / (beat / 2)))):      # the bass line under the tune
            if style == "disco":
                f = root - 12 + (12 if k % 2 else 0)          # octaves
            elif style == "drive":
                f = root - 12                                 # a pulse on the root
            else:
                f = root - 12 + (12 if k % 4 == 3 else 0) + (10 if k % 8 == 6 else 0)
            mix.add(k * beat / 2, bass(_hz(f), beat / 2 * 0.7), 0.5)
        _kit(mix, beat, end, four=style != "funk", sixteenths=style == "disco")   # on under the held note
        for at in (last_at, end):
            mix.add(at, kick(), 0.8)
            mix.add(at, cymbal_swell(0.02, 0.8), 1.0, pan=0.3)
        mix.add(last_at, bass(_hz(root - 12), end - last_at + 0.4), 0.5)
        if style == "disco":
            gliss = [c + o for o in (0, 12) for c in chord[1:]]
            for k, c in enumerate(gliss):
                mix.add(max(0.0, last_at - 0.03 * (len(gliss) - k)), harp(_hz(c), 0.8), 0.3,
                        pan=-0.6 + 1.2 * k / len(gliss))
        pad = synth_pad if style == "drive" else strings
        for j, c in enumerate(chord[1:]):
            mix.add(last_at, pad(_hz(c), end - last_at + 0.8, 0.8), 0.2, pan=(-0.5, -0.2, 0.2, 0.5)[j % 4])
        if style == "funk":
            for c in chord[1:]:
                mix.add(last_at, clav(_hz(c), 0.12), 0.25)
        out = _reverb(mix.buf, 1.3, 0.2)
    elif voicing == "breaking" and style == "vibes":
        for at, dur, n in ev:
            mix.add(at, vibes(_hz(n), dur), 0.5, pan=0.2)
            mix.add(at, rhodes(_hz(n - 12), dur * 0.9), 0.35, pan=-0.2)
        for j, c in enumerate(chord):
            mix.add(last_at + 0.02 * j, rhodes(_hz(c - 12), end - last_at + 1.2, 0.8), 0.25, pan=-0.3 + 0.15 * j)
        for o in (24, 12):
            mix.add(last_at, piano(_hz(root - o), 1.6, 0.9), 0.5)
        k = 0
        while k * beat / 2 < end + tail_s:                    # a clock that keeps ticking under the chord
            mix.add(k * beat / 2, tick(1.0 if k % 2 == 0 else 0.6), 1.2, pan=0.3)
            k += 1
        out = _reverb(mix.buf, 1.6, 0.25)
    elif voicing == "breaking" and style == "synth":
        k = 0
        while k * beat / 4 < end + 1.0:                       # a sixteenth pulse on the root, fading out
            at = k * beat / 4
            mix.add(at, bass(_hz(root - 12), beat / 4 * 0.6), 0.45 * min(1.0, max(0.0, 1 - (at - end))))
            k += 1
        for at, dur, n in ev:
            mix.add(at, analog(_hz(n), dur * 0.9), 0.5)
            mix.add(at + 0.01, analog(_hz(n + 12), dur * 0.9, 0.5), 0.22, pan=0.4)
        for j, c in enumerate(chord[1:]):
            mix.add(last_at, synth_pad(_hz(c), end - last_at + 1.2), 0.35, pan=(-0.5, -0.2, 0.2, 0.5)[j % 4])
        mix.add(0.0, kick(), 0.8)
        mix.add(last_at, kick(), 0.9)
        mix.add(max(0.0, last_at - 0.4), cymbal_swell(min(0.4, last_at)), 0.8)
        out = _reverb(mix.buf, 1.5, 0.25)
    elif voicing == "breaking" and style == "strings":
        for at, dur, n in ev:
            mix.add(at, strings(_hz(n), dur * 0.6), 0.45, pan=-0.15)
            mix.add(at, strings(_hz(n + 12), dur * 0.6, 0.7), 0.25, pan=0.15)
        for j, c in enumerate(chord):
            y = strings(_hz(c), end - last_at + 1.2, 0.8)
            y = y * (0.5 + 0.5 * np.abs(np.sin(np.pi * 7.5 * np.arange(len(y)) / SR + j)))   # tremolo
            mix.add(last_at, y, 0.25, pan=(-0.6, -0.3, 0, 0.3, 0.6)[j % 5])
        for at in (0.0, last_at):
            for o in (24, 12):
                mix.add(at, piano(_hz(root - o), 1.4, 1.0), 0.45)
        mix.add(max(0.0, last_at - 0.4), cymbal_swell(min(0.4, last_at)), 0.8)
        out = _reverb(mix.buf, 2.0, 0.3)
    elif voicing == "news" and style == "synth":
        for at, dur, n in ev:
            mix.add(at, analog(_hz(n), dur * 0.95), 0.55)
            mix.add(at + 0.012, analog(_hz(n + 12), dur * 0.95, 0.4), 0.2, pan=0.4)
        for j, c in enumerate(chord[1:]):
            mix.add(last_at, synth_pad(_hz(c), end - last_at + 1.0), 0.35, pan=(-0.5, -0.2, 0.2, 0.5)[j % 4])
        mix.add(last_at, analog(_hz(root - 12), end - last_at + 0.6, 0.8), 0.35)
        mix.add(max(0.0, last_at - 1.0), cymbal_swell(min(1.0, last_at), 0.6), 0.6)
        out = _reverb(mix.buf, 1.6, 0.25)
    elif voicing == "news" and style == "vibes":
        for at, dur, n in ev:
            mix.add(at, vibes(_hz(n), dur), 0.5, pan=0.2)
            mix.add(at, rhodes(_hz(n - 12), dur * 0.9), 0.35, pan=-0.2)
        for j, c in enumerate(chord):
            mix.add(last_at + 0.03 * j, rhodes(_hz(c), end - last_at + 0.8, 0.7), 0.25, pan=-0.3 + 0.15 * j)
        mix.add(last_at, bass(_hz(root - 12), end - last_at + 0.5, 0.7), 0.35)
        out = _reverb(mix.buf, 1.6, 0.25)
    elif voicing == "news" and style == "strings":
        for at, dur, n in ev:
            mix.add(at, strings(_hz(n), dur * 0.98), 0.4, pan=-0.15)
            mix.add(at, strings(_hz(n + 12), dur * 0.98, 0.7), 0.22, pan=0.15)
        gliss = [c + o for o in (0, 12, 24) for c in chord[1:]]
        step = min(0.045, max(0.02, (last_at - 0.1) / len(gliss)))
        for k, c in enumerate(gliss):
            mix.add(max(0.0, last_at - step * (len(gliss) - k)), harp(_hz(c), 0.8), 0.3, pan=-0.6 + 1.2 * k / len(gliss))
        for j, c in enumerate(chord):
            mix.add(last_at, strings(_hz(c), end - last_at + 1.0, 0.8), 0.2, pan=(-0.6, -0.3, 0, 0.3, 0.6)[j % 5])
        mix.add(last_at, harp(_hz(chord[-1] + 12)), 0.4)
        out = _reverb(mix.buf, 2.0, 0.3)
    elif voicing in ("news", "breaking"):
        for i, (at, dur, n) in enumerate(ev):
            mix.add(at, section(_hz(n), dur * 0.92), 0.5)
        hold = end - last_at + (0.4 if minor else 1.0)
        for j, c in enumerate(chord[1:]):
            mix.add(last_at, section(_hz(c), hold, 0.7), 0.22, pan=(-0.6, -0.2, 0.2, 0.6)[j % 4])
        mix.add(0.0, timpani(_hz(root - 12)), 0.7)
        mix.add(last_at, timpani(_hz(root - 12)), 0.9)
        if minor:
            for k in range(6):
                mix.add(k * beat / 2, timpani(_hz(root - 12), 0.5), 0.35)
        mix.add(max(0.0, last_at - 1.2), cymbal_swell(min(1.2, last_at)), 0.9)
        out = _reverb(mix.buf, 1.8, 0.25)
    elif voicing == "breakfast":
        for at, dur, n in ev:
            mix.add(at, glock(_hz(n + 12), dur), 0.45, pan=0.25)
            mix.add(at, marimba(_hz(n), dur), 0.5, pan=-0.25)
        for j, c in enumerate(chord[1:]):
            mix.add(last_at + j * 0.07, glock(_hz(c + 12), 1.4, 0.6), 0.2, pan=(-0.5, 0.5)[j % 2])
            mix.add(last_at, strings(_hz(c), end - last_at + 0.8, 0.6), 0.12)
        out = _reverb(mix.buf, 1.2, 0.2)
    elif voicing == "magazine":
        for at, dur, n in ev:
            mix.add(at, strings(_hz(n), dur * 0.95), 0.35, pan=-0.2)
            mix.add(at, strings(_hz(n + 12), dur * 0.95, 0.6), 0.2, pan=0.2)
        steps = int((end + 0.5) / (beat / 2))
        for k in range(steps):
            at = k * beat / 2
            mix.add(at, tick(1.0 if k % 2 else 0.6), 1.0, pan=0.4)
            if at < last_at:
                f = _hz(root - 12 + (12 if k % 4 == 3 else 0) + (7 if k % 8 == 6 else 0))
                mix.add(at, bass(f, beat / 2 * 0.8), 0.45)
        mix.add(last_at, bass(_hz(root - 12), end - last_at), 0.5)
        for j, c in enumerate(chord[1:]):
            mix.add(last_at, strings(_hz(c), end - last_at + 0.6, 0.7), 0.16, pan=(-0.5, 0.5)[j % 2])
        mix.add(last_at, section(_hz(chord[-1]), 0.18), 0.25)
        out = _reverb(mix.buf, 1.4, 0.2)
    elif voicing == "late":
        for at, dur, n in ev:
            mix.add(at, piano(_hz(n), dur), 0.6, pan=0.1)
        lush = chord + [chord[2] + 11, chord[2] + 14]          # add the major seventh and ninth
        for j, c in enumerate(lush):
            mix.add(last_at + 0.05 * j, piano(_hz(c), end - last_at + 0.8, 0.55), 0.3, pan=-0.3 + 0.12 * j)
        mix.add(last_at, bass(_hz(root - 12), end - last_at + 0.6, 0.7), 0.4)
        mix.add(max(0.0, last_at - 0.8), cymbal_swell(min(0.8, last_at), 0.5), 0.6)
        out = _reverb(mix.buf, 2.4, 0.3)
    elif voicing in SHOW_ARRANGEMENTS:
        out = SHOW_ARRANGEMENTS[voicing](_Ctx(mix, ev, chord, root, beat, end, last_at, transpose), style)
    else:
        raise ValueError(f"unknown voicing {voicing!r}")

    peak = np.max(np.abs(out)) or 1.0
    return (out / peak * 0.89).astype(np.float32)


# --- The Last Ferry's house band: a jazz trio (piano, upright bass, brushes) swinging the tune ---

def brush(dur: float = 0.18, vel: float = 1.0) -> np.ndarray:
    """A brush swept across the snare: soft noise that swells and fades."""
    t = _t(dur + 0.15)
    noise = _filter(RNG.standard_normal(len(t)), lo=1800, hi=8000)
    env = np.minimum(1.0, t / (dur * 0.5)) * np.exp(-np.maximum(0.0, t - dur * 0.5) * 18)
    return noise * env * 0.18 * vel


def ride(vel: float = 1.0) -> np.ndarray:
    t = _t(0.7)
    wash = _filter(RNG.standard_normal(len(t)), lo=5000) * np.exp(-t * 9) * 0.12
    bell = sum(np.sin(2 * np.pi * f * t) for f in (3150, 4270, 5610)) / 3 * np.exp(-t * 14) * 0.05
    return (wash + bell) * vel


def upright(f: float, dur: float, vel: float = 1.0) -> np.ndarray:
    """A plucked upright bass: a round low tone with a thump and a fast decay."""
    t = _t(dur + 0.15)
    y = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t) * np.exp(-t * 6)
    thump = _filter(RNG.standard_normal(len(t)), hi=400) * np.exp(-t * 60) * 0.4
    return (y * _env(len(t), 0.004, 0.08, dur, decay=2.5) + thump) * vel * 0.8


BAND_STYLES = ("walkon", "button", "lounge")
BAND_STYLE = "walkon"           # the house band's sting on The Last Ferry


def band(style: str = BAND_STYLE, name: str = DEFAULT) -> np.ndarray:
    """The house band's sting, 44.1 kHz stereo float32. walkon: the tune swung, about three
    seconds, playing a guest on; button: just the end of it, a quick flourish into the chord;
    lounge: walkon on Rhodes and vibes instead of the piano."""
    m = MOTIFS[name]
    transpose = VOICINGS["late"][0]
    beat = 60.0 / (m.bpm * 1.12)
    swing = (0.0, beat * 2 / 3)                        # long-short eighths
    notes = [(n + transpose, b) for n, b in m.notes if n is not None]
    if style == "button":
        notes = notes[-3:]
    ev, at, k = [], beat * 0.5, 0                      # a brush pickup before the first note
    for n, b in notes:
        ev.append((at, n, b))
        if b == 0.5:
            at += swing[1] if k % 2 == 0 else beat - swing[1]
            k += 1
        else:
            at += b * beat
    last_at, last_n, _ = ev[-1]
    hold = beat * 1.5
    mix = _Mix(last_at + hold + 1.2)
    chord = [c + transpose for c in m.chord]
    root = chord[0]
    lush = chord + [chord[2] + 11, chord[2] + 14]      # the major seventh and ninth, as the late ident

    mix.add(0.0, brush(beat * 0.5), 0.9, pan=-0.3)
    for at, n, _ in ev[:-1]:
        if style == "lounge":
            mix.add(at, vibes(_hz(n), beat * 0.6), 0.45, pan=0.25)
            mix.add(at, rhodes(_hz(n - 12), beat * 0.5), 0.35, pan=-0.2)
        else:
            mix.add(at, piano(_hz(n), beat * 0.5), 0.5, pan=0.15)
            mix.add(at, piano(_hz(n - 12), beat * 0.5, 0.6), 0.3, pan=0.05)
    walk = [root - 12, root - 12 + 4, root - 12 + 7, root - 12 + 9]   # a walking line up to the chord
    b0 = ev[0][0]
    for j in range(int((last_at - b0) / beat + 0.5)):
        mix.add(b0 + j * beat, upright(_hz(walk[j % 4]), beat * 0.9), 0.55)
    t, j = b0, 0
    while t < last_at:                                 # ride on the swung eighths, brushes on two and four
        mix.add(t, ride(1.0 if j % 2 == 0 else 0.6), 0.6, pan=0.4)
        if j % 4 == 2:
            mix.add(t, brush(), 0.7, pan=-0.3)
        t += swing[1] if j % 2 == 0 else beat - swing[1]
        j += 1
    inst = rhodes if style == "lounge" else piano
    for i, c in enumerate(lush):                        # the last note lands on the full chord, rolled
        mix.add(last_at + 0.025 * i, inst(_hz(c), hold, 0.6), 0.28, pan=-0.3 + 0.12 * i)
    mix.add(last_at, inst(_hz(last_n + 12), hold, 0.8), 0.35, pan=0.2)
    mix.add(last_at, upright(_hz(root - 12), hold), 0.7)
    mix.add(last_at, cymbal_swell(0.02, 0.7), 1.0, pan=0.4)
    out = _reverb(mix.buf, 1.6, 0.22)
    peak = np.max(np.abs(out)) or 1.0
    return (out / peak * 0.89).astype(np.float32)


# --- the newer shows (2026-11-04): instruments, then two arrangements each ---

def guitar(f: float, dur: float, vel: float = 1.0, at: float = 0.18, ring: float = 1.0) -> np.ndarray:
    """A plucked steel string: harmonics set by where it is plucked (`at`), the high ones dying first."""
    t = _t(max(dur, 0.3) + 1.2 * ring)
    y = np.zeros_like(t)
    for k in range(1, 17):
        if f * k > SR / 2:
            break
        y += np.sin(np.pi * k * at) / k * np.sin(2 * np.pi * f * k * t) * np.exp(-(1.6 + 0.8 * k) / ring * t)
    damp = np.where(t > dur + 0.25 * ring, np.exp(-(t - dur - 0.25 * ring) * 10), 1.0)
    pick = _filter(RNG.standard_normal(len(t)), lo=2500) * np.exp(-t * 200) * 0.06
    return (y * damp + pick) * vel * 0.6


def uke(f: float, dur: float, vel: float = 1.0) -> np.ndarray:
    return guitar(f, dur, vel, at=0.3, ring=0.45)


def pizz(f: float, dur: float = 0.3, vel: float = 1.0) -> np.ndarray:
    return _filter(guitar(f, dur, vel, at=0.45, ring=0.4), hi=1500)


def fiddle(f: float, dur: float, vel: float = 1.0) -> np.ndarray:
    """One bowed string: a bright saw with vibrato that comes in after the bow has bitten."""
    t = _t(dur + 0.3)
    vib = 1 + 0.006 * np.sin(2 * np.pi * 5.6 * t) * np.minimum(1, t / 0.3)
    phi = 2 * np.pi * np.cumsum(f * vib) / SR
    y = sum(np.sin(k * phi) / k for k in range(1, 18) if f * k < SR / 2)
    y = _filter(y, lo=250, hi=4200)
    bow = _filter(RNG.standard_normal(len(t)), lo=2000, hi=7000) * 0.04
    return (y + bow) * _env(len(t), 0.06, 0.2, dur) * vel * 0.35


def cello(f: float, dur: float, vel: float = 1.0) -> np.ndarray:
    return _filter(fiddle(f, dur, vel), hi=1400) * 1.4


def flute(f: float, dur: float, vel: float = 1.0) -> np.ndarray:
    t = _t(dur + 0.2)
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5.0 * t) * np.minimum(1, t / 0.35)
    phi = 2 * np.pi * np.cumsum(f * vib) / SR
    y = np.sin(phi) + 0.18 * np.sin(2 * phi) + 0.05 * np.sin(3 * phi)
    breath = _filter(RNG.standard_normal(len(t)), lo=1800, hi=8000) * 0.06
    return (y + breath) * _env(len(t), 0.05, 0.15, dur) * vel * 0.45


def organ(f: float, dur: float, vel: float = 1.0) -> np.ndarray:
    """A church organ: drawbars at the sub-octave, unison, octave, twelfth and fifteenth, gently swelling."""
    t = _t(dur + 0.4)
    y = sum(a * np.sin(2 * np.pi * f * r * t) for r, a in ((0.5, 0.5), (1, 1), (2, 0.6), (3, 0.28), (4, 0.22))
            if f * r < SR / 2)
    return y * _env(len(t), 0.04, 0.35, dur) * vel * 0.3


def xylo(f: float, dur: float, vel: float = 1.0) -> np.ndarray:
    t = _t(0.7)
    parts = [(1, 1, 9), (3.0, .45, 22), (6.2, .15, 45)]
    y = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-d * t) for r, a, d in parts if f * r < SR / 2)
    click = _filter(RNG.standard_normal(len(t)), lo=3000) * np.exp(-t * 400) * 0.1
    return (y + click) * vel * 0.6


def toy_piano(f: float, dur: float, vel: float = 1.0) -> np.ndarray:
    """Struck metal rods: a clangy, slightly out-of-tune bell."""
    t = _t(1.4)
    parts = [(1, 1, 3.5), (2.02, .35, 7), (5.4, .3, 12), (8.1, .12, 20)]
    return sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-d * t) for r, a, d in parts if f * r < SR / 2) * vel * 0.5


def shaker(vel: float = 1.0) -> np.ndarray:
    t = _t(0.09)
    noise = _filter(RNG.standard_normal(len(t)), lo=5000, hi=11000)
    return noise * np.minimum(1, t / 0.02) * np.exp(-t * 45) * 0.2 * vel


def slide_up(f: float, dur: float = 0.5, vel: float = 1.0) -> np.ndarray:
    """A swanee whistle sliding up an octave to `f`."""
    t = _t(dur)
    phi = 2 * np.pi * np.cumsum(f / 2 * 2 ** (t / dur)) / SR
    return np.sin(phi) * _env(len(t), 0.03, 0.08, dur - 0.08) * vel * 0.3


@dataclass
class _Ctx:
    """What every arrangement needs: the mix, the tune's notes, the closing chord and the timing."""
    mix: _Mix
    ev: list[tuple[float, float, int]]
    chord: list[int]
    root: int
    beat: float
    end: float
    last_at: float
    transpose: int

    def hold(self, extra: float = 0.8) -> float:
        return self.end - self.last_at + extra

    def harmony(self, n: int) -> list[int]:
        """A triad under a tune note: the dominant under the fifth, the tonic under the rest."""
        tonic = self.chord[2:5]
        dominant = [tonic[0] + 7 - 12, tonic[0] + 11 - 12, tonic[0] + 14 - 12]
        return dominant if (n - tonic[0]) % 12 == 7 else tonic

    def eighths(self, until: float | None = None):
        k = 0
        while k * self.beat / 2 < (self.last_at if until is None else until) - 1e-6:
            yield k, k * self.beat / 2
            k += 1


def _strum(mix: _Mix, at: float, notes: list[int], inst, dur: float, gain: float, gap: float = 0.014,
           down: bool = True) -> None:
    for i, n in enumerate(notes if down else notes[::-1]):
        mix.add(at + i * gap, inst(_hz(n), dur, 0.8), gain, pan=-0.3 + 0.6 * i / max(1, len(notes) - 1))


def _quayside(c: _Ctx, style: str) -> np.ndarray:
    """Quayside, the afternoon money show: brisk and businesslike."""
    m = c.mix
    if style == "ticker":                       # marimba and muted guitar over a shaker, like a ticker running
        for at, dur, n in c.ev:
            m.add(at, marimba(_hz(n), dur), 0.5, pan=0.2)
            m.add(at, guitar(_hz(n - 12), dur * 0.4, 0.8, ring=0.3), 0.35, pan=-0.25)
        for k, at in c.eighths(c.end):
            m.add(at, shaker(1.0 if k % 2 else 0.6), 0.9, pan=0.4)
            if at < c.last_at:
                m.add(at, bass(_hz(c.root - 12 + (12 if k % 4 == 3 else 0)), c.beat / 2 * 0.7), 0.45)
        for j, n in enumerate(c.chord[1:]):
            m.add(c.last_at + 0.03 * j, vibes(_hz(n), c.hold()), 0.22, pan=-0.4 + 0.25 * j)
        m.add(c.last_at, bass(_hz(c.root - 12), c.hold(0.3)), 0.5)
        return _reverb(m.buf, 1.2, 0.18)
    for at, dur, n in c.ev:                     # rhodes: Rhodes and clavinet, a light kit
        m.add(at, rhodes(_hz(n), dur), 0.5, pan=0.15)
        m.add(at, clav(_hz(n - 12), dur * 0.5), 0.3, pan=-0.3)
    for k, at in c.eighths():
        m.add(at, bass(_hz(c.root - 12 + (7 if k % 4 == 2 else 0) + (12 if k % 8 == 7 else 0)), c.beat / 2 * 0.75), 0.45)
    _kit(m, c.beat, c.last_at)
    for j, n in enumerate(c.chord):
        m.add(c.last_at + 0.02 * j, rhodes(_hz(n), c.hold(), 0.7), 0.25, pan=-0.3 + 0.15 * j)
    m.add(c.last_at, kick(), 0.7)
    m.add(c.last_at, cymbal_swell(0.02, 0.6), 1.0, pan=0.3)
    m.add(c.last_at, bass(_hz(c.root - 12), c.hold(0.3)), 0.5)
    return _reverb(m.buf, 1.3, 0.2)


def _phonein(c: _Ctx, style: str) -> np.ndarray:
    """Have Your Say, the morning phone-in: bright, open lines."""
    m = c.mix
    if style == "bright":                       # Rhodes and glockenspiel, claps on two and four
        for at, dur, n in c.ev:
            m.add(at, rhodes(_hz(n), dur), 0.45, pan=-0.15)
            m.add(at, glock(_hz(n + 12), dur, 0.7), 0.3, pan=0.3)
        for k, at in c.eighths():
            if k % 4 == 2:
                m.add(at, clap(), 0.5, pan=-0.1)
            m.add(at, tick(1.0 if k % 2 else 0.5), 0.7, pan=0.35)
        up = [n + 12 for n in c.chord[1:]]
        for j, n in enumerate(up):
            m.add(c.last_at + 0.06 * j, glock(_hz(n), 1.4, 0.6), 0.22, pan=-0.4 + 0.25 * j)
        for j, n in enumerate(c.chord):
            m.add(c.last_at, rhodes(_hz(n), c.hold(), 0.7), 0.22, pan=-0.3 + 0.15 * j)
        m.add(c.last_at, bass(_hz(c.root - 12), c.hold(0.3)), 0.45)
        return _reverb(m.buf, 1.2, 0.2)
    for at, dur, n in c.ev:                     # piano: piano in octaves, strings, a kick and handclaps
        m.add(at, piano(_hz(n), dur), 0.5, pan=0.1)
        m.add(at, piano(_hz(n - 12), dur, 0.6), 0.3, pan=-0.1)
    for k, at in c.eighths():
        if k % 4 == 0:
            m.add(at, kick(), 0.6)
        if k % 4 == 2:
            m.add(at, clap(), 0.55)
    for j, n in enumerate(c.chord[1:]):
        m.add(c.last_at, strings(_hz(n), c.hold(), 0.7), 0.2, pan=(-0.5, -0.2, 0.2, 0.5)[j % 4])
        m.add(c.last_at + 0.03 * j, piano(_hz(n), c.hold(), 0.6), 0.25)
    m.add(c.last_at, kick(), 0.8)
    m.add(c.last_at, bass(_hz(c.root - 12), c.hold(0.3)), 0.45)
    return _reverb(m.buf, 1.4, 0.22)


def _outabout(c: _Ctx, style: str) -> np.ndarray:
    """Out and About, days out on the coast: acoustic and outdoors."""
    m = c.mix
    if style == "folk":                         # a strummed guitar and a fiddle on the tune
        for at, dur, n in c.ev:
            m.add(at, fiddle(_hz(n), dur * 0.95), 0.5, pan=0.2)
        for k, at in c.eighths():
            if k % 2 == 0:
                _strum(m, at, [c.root - 12, *c.harmony(c.ev[0][2])], guitar, c.beat * 0.8, 0.22, down=k % 4 == 0)
            m.add(at, upright(_hz(c.root - 12 + (7 if k % 4 == 2 else 0)), c.beat * 0.4), 0.0 if k % 2 else 0.45)
        _strum(m, c.last_at, [c.root - 12, *c.chord[1:]], guitar, c.hold(), 0.3, gap=0.03)
        m.add(c.last_at, upright(_hz(c.root - 12), c.hold(0.2)), 0.6)
        return _reverb(m.buf, 1.3, 0.2)
    pattern = [0, 2, 1, 2]                      # flute: a flute on the tune over a fingerpicked guitar
    tones = [c.root - 12, *c.chord[2:5]]
    for at, dur, n in c.ev:
        m.add(at, flute(_hz(n), dur * 0.95), 0.55, pan=0.2)
    for k, at in c.eighths():
        m.add(at, guitar(_hz(tones[pattern[k % 4] + (1 if k % 8 >= 4 else 0)]), c.beat), 0.3, pan=-0.25)
    _strum(m, c.last_at, [c.root - 12, *c.chord[1:]], guitar, c.hold(), 0.28, gap=0.05)
    return _reverb(m.buf, 1.6, 0.25)


def _rockpool(c: _Ctx, style: str) -> np.ndarray:
    """Rock Pool, for children at teatime: bouncy and a little daft."""
    m = c.mix
    if style == "xylo":                         # xylophone and ukulele
        for at, dur, n in c.ev:
            m.add(at, xylo(_hz(n), dur), 0.55, pan=0.2)
        for k, at in c.eighths():
            _strum(m, at, c.chord[2:5], uke, c.beat * 0.4, 0.2, gap=0.01, down=k % 2 == 0)
            if k % 2 == 0:
                m.add(at, kick(0.6), 0.5)
        for j, n in enumerate([*c.chord[2:5], *(x + 12 for x in c.chord[2:5])]):
            m.add(c.last_at + 0.05 * j, xylo(_hz(n), 0.3), 0.3, pan=-0.5 + 0.2 * j)
        _strum(m, c.last_at + 0.3, c.chord[2:5], uke, c.hold(), 0.3, gap=0.02)
        return _reverb(m.buf, 1.0, 0.15)
    for at, dur, n in c.ev:                     # toy: toy piano, a bouncing bass, claps, a swanee whistle
        m.add(at, toy_piano(_hz(n), dur), 0.55, pan=0.15)
    for k, at in c.eighths():
        m.add(at, pizz(_hz(c.root - 12 + (12 if k % 2 else 0)), c.beat * 0.3), 0.6)
        if k % 4 == 2:
            m.add(at, clap(), 0.5)
    m.add(max(0.0, c.last_at - 0.5), slide_up(_hz(c.chord[-1] + 12)), 0.5, pan=0.3)
    for j, n in enumerate(c.chord[1:]):
        m.add(c.last_at + 0.04 * j, toy_piano(_hz(n), 1.0, 0.7), 0.3, pan=-0.4 + 0.25 * j)
    m.add(c.last_at, pizz(_hz(c.root - 12), 0.5), 0.7)
    return _reverb(m.buf, 1.0, 0.15)


def _panel(c: _Ctx, style: str) -> np.ndarray:
    """The Panel, the evening debate: measured and grown-up."""
    m = c.mix
    if style == "piano":                        # piano over low strings and a quiet pulse
        for at, dur, n in c.ev:
            m.add(at, piano(_hz(n), dur), 0.55, pan=0.1)
            m.add(at, piano(_hz(n - 12), dur, 0.5), 0.25, pan=-0.1)
        m.add(0.0, strings(_hz(c.root - 12), c.last_at + 0.2, 0.6), 0.25)
        for k, at in c.eighths():
            m.add(at, tick(0.8 if k % 2 == 0 else 0.4), 0.8, pan=0.3)
        for j, n in enumerate(c.chord[1:]):
            m.add(c.last_at, strings(_hz(n), c.hold(1.0), 0.8), 0.22, pan=(-0.5, -0.2, 0.2, 0.5)[j % 4])
            m.add(c.last_at + 0.04 * j, piano(_hz(n), c.hold(), 0.6), 0.25)
        m.add(c.last_at, piano(_hz(c.root - 24), c.hold(), 0.9), 0.4)
        return _reverb(m.buf, 1.8, 0.25)
    k = 0                                       # synth: a sixteenth pulse under a 70s synth lead and a pad
    while k * c.beat / 4 < c.end + 0.6:
        at = k * c.beat / 4
        m.add(at, bass(_hz(c.root - 12), c.beat / 4 * 0.6), 0.4 * min(1.0, max(0.0, 1 - (at - c.end))))
        k += 1
    for at, dur, n in c.ev:
        m.add(at, analog(_hz(n), dur * 0.9), 0.5)
    for j, n in enumerate(c.chord[1:]):
        m.add(c.last_at, synth_pad(_hz(n), c.hold(1.0)), 0.35, pan=(-0.5, -0.2, 0.2, 0.5)[j % 4])
    m.add(c.last_at, kick(), 0.8)
    return _reverb(m.buf, 1.5, 0.22)


def _chamber(c: _Ctx, style: str) -> np.ndarray:
    """The Chamber, the council live: civic and stately, a chorale."""
    m = c.mix
    inst = organ if style == "organ" else strings
    for at, dur, n in c.ev:                     # each note of the tune harmonised, like a hymn
        m.add(at, inst(_hz(n), dur * 0.97), 0.45, pan=0.1)
        for j, h in enumerate(c.harmony(n)):
            m.add(at, inst(_hz(h - 12), dur * 0.97, 0.7), 0.2, pan=(-0.4, -0.1, 0.25)[j])
        if style == "strings":
            m.add(at, pizz(_hz(c.root - 12 if (n - c.chord[2]) % 12 != 7 else c.root - 5), 0.4), 0.5)
        else:
            m.add(at, organ(_hz(c.root - 24 if (n - c.chord[2]) % 12 != 7 else c.root - 17), dur), 0.25)
    for j, n in enumerate(c.chord[1:]):
        m.add(c.last_at, inst(_hz(n), c.hold(1.0), 0.8), 0.2, pan=(-0.5, -0.2, 0.2, 0.5)[j % 4])
    if style == "strings":
        gliss = [n + o for o in (0, 12) for n in c.chord[1:]]
        for k, n in enumerate(gliss):
            m.add(max(0.0, c.last_at - 0.035 * (len(gliss) - k)), harp(_hz(n), 0.7), 0.25, pan=-0.6 + 1.2 * k / len(gliss))
    else:
        m.add(c.last_at, organ(_hz(c.root - 24), c.hold(1.0)), 0.35)
    return _reverb(m.buf, 2.6, 0.32)


def _inquiry(c: _Ctx, style: str) -> np.ndarray:
    """The Inquiry, in the minor: the evening's one serious half hour."""
    m = c.mix
    if style == "piano":                        # a low piano over a held cello, quiet and searching
        m.add(0.0, cello(_hz(c.root - 12), c.end + 0.6, 0.7), 0.3)
        for at, dur, n in c.ev:
            m.add(at, piano(_hz(n), dur), 0.55, pan=0.1)
            m.add(at, piano(_hz(n + 12), dur, 0.35), 0.15, pan=0.3)
        for j, n in enumerate(c.chord):
            m.add(c.last_at + 0.07 * j, piano(_hz(n), c.hold(1.2), 0.6), 0.25, pan=-0.3 + 0.15 * j)
        m.add(c.last_at, piano(_hz(c.root - 24), c.hold(1.2), 0.9), 0.4)
        return _reverb(m.buf, 2.4, 0.3)
    for at, dur, n in c.ev:                     # cello: the tune on the cello over a pulsing low piano
        m.add(at, cello(_hz(n - 12), dur * 0.97), 0.55)
    for k, at in c.eighths(c.end):
        m.add(at, piano(_hz(c.root - 12), c.beat / 2 * 0.8, 0.6 if k % 2 else 0.9), 0.3)
    for j, n in enumerate(c.chord[1:]):
        m.add(c.last_at, strings(_hz(n - 12), c.hold(1.2), 0.8), 0.22, pan=(-0.5, -0.2, 0.2, 0.5)[j % 4])
    m.add(c.last_at, piano(_hz(c.root - 24), c.hold(1.2), 1.0), 0.45)
    return _reverb(m.buf, 2.0, 0.28)


def bell(f: float = 1568.0, vel: float = 1.0) -> np.ndarray:
    """A quiz bell's ding: a struck bell's inharmonic partials, ringing on."""
    t = _t(1.8)
    parts = [(1, 1, 2.5), (2.0, .5, 4), (2.76, .35, 6), (5.4, .2, 9)]
    return sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-d * t) for r, a, d in parts) * np.minimum(1, t / 0.002) \
        * vel * 0.4


def _wits(c: _Ctx, style: str) -> np.ndarray:
    """Wexley Wits, the pub quiz, and Channel 8's tune: cheerful, a bit cheeky, a bell at the end."""
    m = c.mix
    if style == "gameshow":                     # 70s game show: Rhodes and clavinet, funk bass, claps, the bell
        for at, dur, n in c.ev:
            m.add(at, rhodes(_hz(n), dur), 0.5, pan=0.15)
            m.add(at, clav(_hz(n), dur * 0.5), 0.3, pan=-0.3)
            m.add(at + 0.01, analog(_hz(n + 12), dur * 0.8, 0.5), 0.12, pan=0.35)
        for k, at in c.eighths():
            m.add(at, bass(_hz(c.root - 12 + (12 if k % 4 == 3 else 0) + (7 if k % 8 == 5 else 0)),
                           c.beat / 2 * 0.7), 0.45)
            if k % 4 == 2:
                m.add(at, clap(), 0.8, pan=0.2)
        _kit(m, c.beat, c.last_at, four=True)
        for j, n in enumerate(c.chord):
            m.add(c.last_at + 0.02 * j, rhodes(_hz(n), c.hold(), 0.7), 0.25, pan=-0.3 + 0.15 * j)
        m.add(c.last_at, kick(), 0.8)
        m.add(c.last_at, bass(_hz(c.root - 12), c.hold(0.3)), 0.5)
        m.add(c.last_at + 0.05, bell(_hz(c.chord[-1] + 12)), 0.45, pan=0.3)
        return _reverb(m.buf, 1.3, 0.2)
    # honkytonk: the pub's upright, two strings a note a little apart, an oompah bass, a tambourine, and
    # the landlord's bell twice at the end, like last orders
    for at, dur, n in c.ev:
        m.add(at, piano(_hz(n), dur), 0.45, pan=0.1)
        m.add(at + 0.006, piano(_hz(n) * 1.007, dur, 0.8), 0.3, pan=-0.1)
    for k, at in c.eighths():
        if k % 2 == 0:
            m.add(at, piano(_hz(c.root - 24 + (7 if k % 4 == 2 else 0)), c.beat * 0.4, 0.9), 0.35)
        else:
            for j, n in enumerate(c.chord[1:4]):
                m.add(at + 0.004 * j, piano(_hz(n - 12), c.beat * 0.3, 0.6), 0.12)
        m.add(at, shaker(1.0 if k % 2 else 0.5), 0.9, pan=0.4)
    for j, n in enumerate(c.chord):
        m.add(c.last_at + 0.03 * j, piano(_hz(n), c.hold(), 0.65), 0.22, pan=-0.3 + 0.15 * j)
    m.add(c.last_at, piano(_hz(c.root - 24), c.hold(), 0.9), 0.4)
    for d in (0.1, 0.45):
        m.add(c.last_at + d, bell(_hz(c.chord[-1] + 12)), 0.4, pan=0.3)
    return _reverb(m.buf, 1.4, 0.22)


SHOW_ARRANGEMENTS = {"quayside": _quayside, "phonein": _phonein, "outabout": _outabout, "rockpool": _rockpool,
                     "panel": _panel, "chamber": _chamber, "inquiry": _inquiry, "wits": _wits}


# --- the music bed: a seamless loop under the cards, the test card and SEVENTEXT, and quietly under speech ---
#
# Replaces the Stable Audio 3 bed (2026-11-08): the station's music is all code now. Eight bars in C, played
# through a few times with the tune quoted in them, then the reverb tail folded back onto the start so the
# loop has no seam. It plays at 6% under voices, so the comping stays soft and the melody sparse.

# (bass, voicing) per bar: Cmaj9 | Am7 | Dm9 | G7sus | Cmaj9 | Fmaj7 | Dm9 | G7
BED_CHORDS: list[tuple[int, list[int]]] = [
    (36, [52, 55, 59, 62]), (45, [52, 55, 57, 60]), (38, [53, 57, 60, 64]), (43, [53, 55, 60, 62]),
    (36, [52, 55, 59, 62]), (41, [52, 57, 60, 64]), (38, [53, 57, 60, 64]), (43, [53, 55, 59, 62]),
]
# Melodies as (bar, beat, midi, beats). BEACON_QUOTE is the station tune (C G C E, then the held G) in quarters.
BEACON_QUOTE = [(0, 0, 72, 1), (0, 1, 67, 1), (0, 2, 72, 1), (0, 3, 76, 1), (1, 0, 79, 3.5)]
_ANSWER = [(4, 0, 81, 1), (4, 1, 79, 1), (4, 2, 76, 1.5), (5, 0, 77, 1), (5, 1, 76, 1), (5, 2, 72, 2),
           (6, 0, 74, 1), (6, 1, 76, 1), (6, 2, 77, 1), (6, 3, 81, 1), (7, 0, 79, 3)]
_RUN = [(0, 0, 76, 1.5), (0, 2.5, 79, 1.5), (1, 0, 81, 1), (1, 1, 79, 2.5), (2, 0, 77, 1), (2, 1, 76, 1),
        (2, 2, 74, 2), (3, 0, 72, 1), (3, 1, 74, 1), (3, 2, 79, 2)]
BED_STYLES = ("vibes", "lounge", "strings")
BED_STYLE = "vibes"             # chosen by ear 2026-11-08 over lounge and strings
BED_TEMPO = {"vibes": (96, 4), "lounge": (76, 3), "strings": (88, 4)}    # bpm, times through the eight bars


def _tremolo(x: np.ndarray, hz: float, depth: float) -> np.ndarray:
    t = np.arange(len(x)) / SR
    lfo = 1 - depth * (0.5 + 0.5 * np.sin(2 * np.pi * hz * t))
    return x * (lfo[:, None] if x.ndim == 2 else lfo)


def bed(style: str = BED_STYLE, passes: int | None = None) -> np.ndarray:
    """The music bed, 44.1 kHz stereo float32, a loop with no seam. vibes: Rhodes comping, vibraphone on
    the tune, upright bass and brushes, 96 BPM; lounge: slower, held Rhodes with tremolo and the vibes
    alone, no drums; strings: a string pad, harp arpeggios and the tune on the glockenspiel."""
    bpm, default_passes = BED_TEMPO[style]
    passes = passes or default_passes
    beat = 60.0 / bpm
    bar = 4 * beat
    loop_s = passes * len(BED_CHORDS) * bar
    tail_s = 4.0
    mix = _Mix(loop_s + tail_s)
    keys = _Mix(loop_s + tail_s)                       # the Rhodes on their own, for the lounge's tremolo
    # Which melody each pass carries: the tune first, a breather, and the tune again leading back round.
    tunes = {"vibes": [BEACON_QUOTE + _ANSWER, _RUN + _ANSWER, [], BEACON_QUOTE + _RUN[4:]],
             "lounge": [BEACON_QUOTE, _ANSWER, BEACON_QUOTE + _ANSWER],
             "strings": [[], BEACON_QUOTE + _ANSWER, _RUN, BEACON_QUOTE]}[style]

    for p in range(passes):
        p0 = p * len(BED_CHORDS) * bar
        sparse = style == "vibes" and p == 2           # the vibes take drops to held chords for a pass
        for b, (root, voicing) in enumerate(BED_CHORDS):
            at = p0 + b * bar
            if style == "vibes":
                hits = [(0.0, 1.4), (1.5, 0.4), (2.5, 1.4)] if not sparse else [(0.0, 3.8)]
                for h, d in hits:
                    for j, n in enumerate(voicing):
                        keys.add(at + h * beat + 0.012 * j, rhodes(_hz(n), d * beat, 0.55), 0.22,
                                 pan=-0.35 + 0.2 * j)
                bass_line = [(0, root, 1.8), (2, root + 7, 1.8)] if not sparse else [(0, root, 3.8)]
                for h, n, d in bass_line:
                    mix.add(at + h * beat, upright(_hz(n), d * beat, 0.8), 0.5)
                if not sparse:
                    for k in range(8):
                        mix.add(at + k * beat / 2, shaker(0.5 if k % 2 else 0.3), 0.35, pan=0.45)
                    for h in (1, 3):
                        mix.add(at + h * beat, brush(0.2, 0.6), 0.55, pan=-0.35)
            elif style == "lounge":
                for j, n in enumerate(voicing + [voicing[-1] + 12]):
                    keys.add(at + 0.03 * j, rhodes(_hz(n), bar * 0.95, 0.5), 0.2, pan=-0.4 + 0.2 * j)
                mix.add(at, upright(_hz(root), bar * 0.9, 0.7), 0.5)
                mix.add(at + 2.5 * beat, upright(_hz(root + 7), beat * 1.3, 0.5), 0.3)
            else:                                     # strings
                for j, n in enumerate(voicing):
                    mix.add(at, strings(_hz(n), bar * 0.98, 0.6), 0.16, pan=(-0.5, -0.2, 0.2, 0.5)[j])
                arp = [voicing[0], voicing[1], voicing[2], voicing[3], voicing[2] + 12, voicing[3], voicing[2],
                       voicing[1]]
                for k, n in enumerate(arp):
                    mix.add(at + k * beat / 2, harp(_hz(n + 12), 0.45), 0.16, pan=-0.5 + 0.12 * k)
                mix.add(at, pizz(_hz(root), 0.5, 0.8), 0.45)
                mix.add(at + 2 * beat, pizz(_hz(root + 7), 0.4, 0.6), 0.3)
        for b, beat_at, n, beats in tunes[p]:
            at = p0 + b * bar + beat_at * beat
            if style == "strings":
                mix.add(at, glock(_hz(n), beats * beat, 0.6), 0.22, pan=0.25)
            else:
                mix.add(at, vibes(_hz(n), beats * beat, 0.7), 0.3, pan=0.2)

    keys_buf = _tremolo(keys.buf, 4.5, 0.35) if style == "lounge" else keys.buf
    out = _reverb(mix.buf + keys_buf, 2.2, 0.28)
    n = int(loop_s * SR)
    out[: len(out) - n] += out[n:]                     # fold the tail over the start: the loop rings on
    out = out[:n]
    peak = np.max(np.abs(out)) or 1.0
    return (out / peak * 0.89).astype(np.float32)


def _write(path: Path, audio: np.ndarray, sr: int = SR) -> None:
    import soundfile as sf

    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, audio, sr, subtype="PCM_16")


def _mp3(wav: Path) -> Path | None:
    mp3 = wav.with_suffix(".mp3")
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-b:a", "160k", str(mp3)], check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return mp3


def audition(out: Path, names: list[str] | None = None) -> list[Path]:
    """Every candidate in the news voicing, plus a four-show medley of each."""
    written = []
    gap = np.zeros((int(SR * 0.7), 2), dtype=np.float32)
    for name in names or list(MOTIFS):
        news = render(name, "news")
        p = out / f"{name}_news.wav"
        _write(p, news)
        written.append(p)
        medley = np.concatenate([x for v in ("news", "breakfast", "magazine", "late", "breaking")
                                 for x in (render(name, v), gap)])
        p = out / f"{name}_medley.wav"
        _write(p, medley)
        written.append(p)
    for p in written:
        _mp3(p)
    return written


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--audition", type=Path, help="write every candidate to this folder")
    ap.add_argument("--motif", choices=list(MOTIFS), help="only this one")
    args = ap.parse_args()
    if args.audition:
        for p in audition(args.audition, [args.motif] if args.motif else None):
            print(p)
    else:
        for name, m in MOTIFS.items():
            print(f"{name:8} {m.title:16} onsets {[round(s, 2) for s in onsets(name)]}")


if __name__ == "__main__":
    main()
