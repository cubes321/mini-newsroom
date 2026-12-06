"""The sound of the place on screen, under the voices out on location: the harbour's water and gulls, the wind
on the coast road, the waves on the beach, the town's traffic, birds out of town, the darts pub's murmur, the
council chamber's quiet. Rendered in code, like the bed and the idents (no Stable Audio on air: its licence needs
registration for commercial use, 2026-11-08), one loop a place; a room's talk is cut from residents' own lines
in the cache (a code imitation of talk sounded like nobody talking, 2026-12-06).

The loops are seamless by construction, not by a crossfade (station_audio.loop's linear one dips in noise):
- every noise is shaped in the frequency domain over the whole loop, which is circular;
- every slow swell has a whole number of cycles in the loop;
- every event (a gull, a lap at the wall, a glass) that runs past the end wraps round to the start.
Each place has its own seed, so a render is the same file every time, except where there is talk in it: the
cache changes. So the WAV approved on the listening page is the one installed, never a re-render.

    uv run python -m newsroom.ambience --audition data/voice-samples/ambience-pilot harbour coast_road pub

writes each loop alone and under a cached line from that place (data/cache), at the level proposed for air;

    uv run python -m newsroom.ambience --install data/voice-samples/ambience-pilot harbour coast_road pub

puts approved ones on air (assets/ambience/<loop>.ogg). The player (player.Player.ambience) plays the loop that
place_for() picks from each frame's View on a mixer channel of its own, fading between them. `[broadcast]
ambience` turns it off; --no-ambience for one run.
"""
from __future__ import annotations

import argparse
import json
import logging
import re
from collections.abc import Callable
from pathlib import Path

import numpy as np

log = logging.getLogger(__name__)

SR = 44100                         # the mixer's rate (assets.MUSIC_SR)
HOP = 1024                         # the wind's frames: half a window
WIN = 2 * HOP
N = round(40.0 * SR / HOP) * HOP   # a loop: 40 s, a whole number of frames
RMS = 0.06                         # every loop is written at this level (a gull or a glass peaks ~13x it); its
#                                    place's dB under the voices sets it on air
VOICE_RMS = 0.085                  # Pocket's lines, about (cartoons.SFX_PEAK's note)


# --------------------------------------------------------------------------- tools

def _gain(f: np.ndarray, lo: float | None, hi: float | None, order: int = 2) -> np.ndarray:
    g = np.ones_like(f)
    if hi:
        g /= np.sqrt(1 + (f / hi) ** (2 * order))
    if lo:
        g /= np.sqrt(1 + (lo / (f + 1e-9)) ** (2 * order))
    return g


def _filt(x: np.ndarray, lo: float | None = None, hi: float | None = None, order: int = 2) -> np.ndarray:
    """A band filter over the whole buffer (circular, so a loop stays a loop); mono or stereo."""
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = _gain(f, lo, hi, order)
    return np.fft.irfft(np.fft.rfft(x, axis=0) * (g[:, None] if x.ndim == 2 else g), len(x), axis=0)


def _noise(rng: np.random.Generator, n: int = N, lo: float | None = None, hi: float | None = None,
           order: int = 2, stereo: bool = True) -> np.ndarray:
    x = rng.standard_normal((n, 2) if stereo else n)
    return _filt(x, lo, hi, order)


def _slow(rng: np.random.Generator, m: int, cycles: range | tuple, tilt: float = 1.0) -> np.ndarray:
    """A slow swell over the loop, 0 to 1, at m points: sines of a whole number of cycles each, so it loops."""
    j = np.arange(m) / m
    s = sum(rng.uniform(0.5, 1.0) / c ** tilt * np.cos(2 * np.pi * c * j + rng.uniform(0, 2 * np.pi))
            for c in cycles)
    return (s - s.min()) / (np.ptp(s) or 1.0)


def _pan(p: float) -> tuple[float, float]:
    th = (np.clip(p, -1, 1) + 1) * np.pi / 4
    return float(np.cos(th)), float(np.sin(th))


def _add(buf: np.ndarray, ev: np.ndarray, at: int, pan: float = 0.0, gain: float = 1.0) -> None:
    """A mono event into the stereo loop at sample `at`, wrapping round the end."""
    idx = (at + np.arange(len(ev))) % len(buf)
    gl, gr = _pan(pan)
    buf[idx, 0] += ev * gain * gl
    buf[idx, 1] += ev * gain * gr


def _times(rng: np.random.Generator, gap: tuple[float, float], n: int = N) -> list[int]:
    """Event times through the loop, `gap` seconds apart (uniform); the last never crowds the first."""
    out, t = [], rng.uniform(0, gap[1])
    end = n / SR - gap[0] * 0.5
    while t < end:
        out.append(int(t * SR))
        t += rng.uniform(*gap)
    return out


def _reverb(x: np.ndarray, rng: np.random.Generator, seconds: float, mix: float, hi: float = 5000) -> np.ndarray:
    """A noise-tail room, circular like everything else; a tail of its own on each side."""
    r = int(seconds * SR)
    t = np.arange(r) / SR
    out = x.copy()
    for ch in (0, 1):
        ir = _filt(rng.standard_normal(r) * np.exp(-6.9 * t / seconds), hi=hi)
        ir /= np.sqrt((ir ** 2).sum()) or 1.0
        wet = np.fft.irfft(np.fft.rfft(x[:, ch]) * np.fft.rfft(ir, len(x)), len(x))
        out[:, ch] = x[:, ch] * (1 - mix) + wet * mix
    return out


def _env(n: int, attack: float, decay: float) -> np.ndarray:
    t = np.arange(n) / SR
    return np.minimum(1.0, t / max(attack, 1e-4)) * np.exp(-np.maximum(0, t - attack) / max(decay, 1e-4))


def _frames(rng: np.random.Generator, mag: Callable[[np.ndarray, np.ndarray], np.ndarray]) -> np.ndarray:
    """Noise whose spectrum moves: `mag(freqs, frame times)` -> (frames, bins); random-phase frames overlap-added
    under a sine window (its squares sum to one at half a window, so the level never ripples), round the loop."""
    k = N // HOP
    f = np.fft.rfftfreq(WIN, 1 / SR)
    m = mag(f, np.arange(k) * HOP / SR)
    w = np.sin(np.pi * (np.arange(WIN) + 0.5) / WIN)
    out = np.empty((N, 2))
    for ch in (0, 1):
        spec = m * (rng.standard_normal(m.shape) + 1j * rng.standard_normal(m.shape))
        fr = np.fft.irfft(spec, WIN, axis=1) * w
        out[:, ch] = (fr[:, :HOP] + np.roll(fr[:, HOP:], 1, axis=0)).reshape(-1)
    return out


def _norm(x: np.ndarray, rms: float = 1.0) -> np.ndarray:
    return x * (rms / (float(np.sqrt((x ** 2).mean())) or 1.0))


# --------------------------------------------------------------------------- sounds

def gull(rng: np.random.Generator, notes: int | None = None) -> np.ndarray:
    """A herring gull: a long rising 'kyow', then a run of short laughing notes falling away."""
    notes = notes if notes is not None else int(rng.integers(1, 7))
    fp = rng.uniform(950, 1300)
    out = []
    for i in range(notes):
        long = i == 0
        dur = rng.uniform(0.3, 0.42) if long else rng.uniform(0.11, 0.16)
        peak = fp * (1.0 if long else 0.97 ** i * rng.uniform(0.92, 1.0))
        n = int(dur * SR)
        x = np.arange(n) / n
        knots = [0.55, 1.0, 0.93, 0.6] if long else [0.8, 1.0, 0.85, 0.7]
        f0 = peak * np.interp(x, [0, 0.22, 0.55, 1], knots) * (1 + 0.012 * np.sin(2 * np.pi * 31 * x * dur))
        ph = 2 * np.pi * np.cumsum(f0) / SR
        sig = np.zeros(n)
        for h in range(1, 10):
            fh = h * f0
            a = (1 / h ** 0.6) * (1 + 2.2 * np.exp(-((fh - 2600) / 900) ** 2)) * (fh < 9000)
            sig += a * np.sin(h * ph)
        sig *= 1 + 0.45 * np.sin(ph / 2)                  # the rasp: a subharmonic in it
        sig += 0.25 * _filt(rng.standard_normal(n), lo=1500, hi=4000) * np.abs(sig).max()
        env = np.minimum(1, x / 0.08) * np.minimum(1, (1 - x) / 0.35) ** 1.5
        out.append(sig * env)
        out.append(np.zeros(int(rng.uniform(0.05, 0.11) * SR) if not long else int(rng.uniform(0.12, 0.25) * SR)))
    g = np.concatenate(out)
    return g / (np.abs(g).max() or 1.0)


def lap_gurgle(rng: np.random.Generator, n: int) -> np.ndarray:
    """What makes a slap water: a few bubbles in it, each a short blip rising in pitch."""
    out = np.zeros(n)
    for _ in range(int(rng.integers(2, 7))):
        m = int(rng.uniform(0.015, 0.045) * SR)
        t = np.arange(m) / SR
        f = rng.uniform(250, 800) * (1 + t * rng.uniform(8, 25))
        b = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * rng.uniform(60, 140))
        at = int(rng.uniform(0.0, 0.35) * n)
        out[at:at + m] += b[: n - at] * rng.uniform(0.4, 1.0)
    return out * 0.35


def tink(rng: np.random.Generator) -> np.ndarray:
    """A halyard against an aluminium mast: a bright, short, inharmonic ring."""
    n = int(0.5 * SR)
    t = np.arange(n) / SR
    base = rng.uniform(1900, 2600)
    x = sum(a * np.sin(2 * np.pi * base * r * t) * np.exp(-t * d)
            for r, a, d in ((1, 1, 9), (1.71, 0.6, 12), (2.83, 0.4, 16), (4.1, 0.2, 22)))
    return x * np.minimum(1, t / 0.001)


def glass(rng: np.random.Generator) -> np.ndarray:
    """Two pint glasses meeting: a clink higher and quicker than a tink."""
    n = int(0.35 * SR)
    t = np.arange(n) / SR
    base = rng.uniform(2600, 3600)
    x = sum(a * np.sin(2 * np.pi * base * r * t) * np.exp(-t * d)
            for r, a, d in ((1, 1, 18), (1.53, 0.7, 22), (2.37, 0.4, 30)))
    return x * np.minimum(1, t / 0.0007)


def dart(rng: np.random.Generator) -> np.ndarray:
    """A dart into the board: a dry thock with a little body under it."""
    n = int(0.12 * SR)
    t = np.arange(n) / SR
    click = _filt(rng.standard_normal(n), lo=900, hi=3500) * np.exp(-t * 220)
    body = np.sin(2 * np.pi * rng.uniform(170, 220) * t) * np.exp(-t * 55) * 0.6
    x = click + body
    return x / (np.abs(x).max() or 1.0)


# --------------------------------------------------------------------------- places

def harbour(cache: Path) -> np.ndarray:
    """Water slapping the harbour wall and the boats' hulls, a low wash behind, a halyard on a mast now and
    then, and gulls: some near, most across the water."""
    rng = np.random.default_rng(101)
    wash = _noise(rng, lo=40, hi=320) * (0.55 + 0.45 * _slow(rng, N, range(3, 9)))[:, None]
    laps = np.zeros((N, 2))
    for at in _times(rng, (0.35, 2.6)):         # irregular, and they overlap: a regular hiss is tape, not water
        n = int(rng.uniform(0.7, 1.4) * SR)
        ev = _filt(rng.standard_normal(n), lo=rng.uniform(90, 180), hi=rng.uniform(380, 850), order=4) \
            * _env(n, rng.uniform(0.04, 0.12), rng.uniform(0.15, 0.45))
        ev += lap_gurgle(rng, n) * rng.uniform(0.3, 0.8)
        _add(laps, ev, at, pan=rng.uniform(-0.7, 0.7), gain=rng.uniform(0.25, 1.0) ** 1.5)
    tinks = np.zeros((N, 2))
    for at in _times(rng, (5.0, 11.0)):
        p = rng.uniform(-0.8, 0.8)
        for j in range(int(rng.integers(1, 4))):
            _add(tinks, tink(rng), at + int(j * rng.uniform(0.35, 0.6) * SR), pan=p, gain=rng.uniform(0.5, 1.0))
    gulls = np.zeros((N, 2))
    for at in _times(rng, (4.0, 9.0)):
        near = rng.random() < 0.25
        g = gull(rng)
        g = _filt(g, hi=7000 if near else 3200)
        _add(gulls, g, at, pan=rng.uniform(-0.9, 0.9), gain=1.0 if near else rng.uniform(0.25, 0.5))
    gulls = _reverb(gulls, rng, 1.4, 0.35)
    tinks = _reverb(tinks, rng, 0.9, 0.3)
    mix = (_norm(wash) * 0.6 + _norm(_filt(laps, hi=1800)) * 0.7 + _norm(tinks) * 0.12
           + _norm(gulls) * 0.32)
    return _norm(mix, RMS)


def coast_road(cache: Path) -> np.ndarray:
    """On the cliff top: wind in gusts, opening up and whistling in the stone wall as it rises, and the sea a
    long way below."""
    rng = np.random.default_rng(202)
    k = N // HOP
    gust = _slow(rng, k, range(2, 26), tilt=0.6) ** 1.6            # (frames,) 0..1, peaky
    whistle = 520 + 520 * _slow(rng, k, range(1, 7))                 # its pitch wanders
    whistle2 = whistle * 1.47

    def mag(f, t):
        g = gust[:, None]
        broad = 1 / np.sqrt(1 + (f[None, :] / (250 + 900 * g)) ** 4) * (0.25 + 0.75 * g)
        res = (np.exp(-((f[None, :] - whistle[:, None]) / (40 + 60 * g)) ** 2)
               + 0.5 * np.exp(-((f[None, :] - whistle2[:, None]) / 60) ** 2)) * g ** 2 * 1.4
        rumble = 1 / np.sqrt(1 + (f[None, :] / 90) ** 4) * (0.4 + 0.6 * g) * 1.6
        return (broad + res + rumble) * (f[None, :] > 25)

    wind = _frames(rng, mag)
    sea = np.zeros((N, 2))
    for at in _times(rng, (6.5, 10.5)):
        n = int(rng.uniform(5.0, 7.0) * SR)
        t = np.arange(n) / n
        env = np.where(t < 0.3, (t / 0.3) ** 2, np.exp(-(t - 0.3) * 4.5))
        ev = _filt(rng.standard_normal(n), lo=60, hi=rng.uniform(450, 700)) * env
        _add(sea, ev, at, pan=rng.uniform(-0.4, 0.4))
    sea = _reverb(sea, rng, 2.0, 0.4, hi=1200)
    return _norm(_norm(wind) * 0.8 + _norm(sea) * 0.45, RMS)


def _residents(cache: Path, want: int, rng: np.random.Generator) -> list[np.ndarray]:
    """Talk for a room: residents' lines from the vox pops in the cache, one a person, each at SR. Real speech
    from the station's own voices (a code imitation of it sounded like nobody talking, 2026-12-06); at a distance
    and over each other, no word of it carries."""
    import soundfile as sf

    by_name: dict[str, Path] = {}
    for js in sorted(cache.glob("*.json")):
        text = js.read_text(encoding="utf-8", errors="replace")
        if '"vox_pop"' not in text:
            continue
        seg = json.loads(text)
        if seg.get("type") != "vox_pop":
            continue
        for l in seg.get("lines", []):
            if l.get("speaker") == "guest" and l.get("wav_path") and 4 <= (l.get("duration_s") or 0) <= 12:
                by_name.setdefault(l.get("guest_name") or "", Path(l["wav_path"]))
        if len(by_name) >= want * 4:
            break
    names = sorted(n for n, p in by_name.items() if p.exists())
    out = []
    for name in rng.permutation(names)[:want]:
        a, sr = sf.read(by_name[name], dtype="float32", always_2d=True)
        a = a[:, 0]
        if sr != SR:
            a = np.interp(np.arange(int(len(a) * SR / sr)) * sr / SR, np.arange(len(a)), a)
        out.append(a)
    return out


def pub(cache: Path) -> np.ndarray:
    """Darts night: a room of people talking (none of them close), glasses, and three darts into the board."""
    rng = np.random.default_rng(303)
    room = np.zeros((N, 2))
    talk = _residents(cache, 40, rng)
    if not talk:
        raise RuntimeError(f"no vox pop lines in {cache} to make the pub's talk from")
    for i, v in enumerate(talk):
        near = i % 6 == 0                                  # a table or two nearer; the rest across the room
        v = _filt(v, lo=150, hi=rng.uniform(2800, 3600) if near else rng.uniform(1500, 2300))
        at = int((i / len(talk) + rng.uniform(-0.01, 0.01)) * N) % N     # spread evenly, so the room never empties
        _add(room, _norm(v), at, pan=rng.uniform(-0.9, 0.9), gain=rng.uniform(0.6, 0.9) if near else rng.uniform(0.3, 0.6))
    glasses = np.zeros((N, 2))
    for at in _times(rng, (3.0, 8.0)):
        p = rng.uniform(-0.9, 0.9)
        for j in range(int(rng.integers(1, 3))):
            _add(glasses, glass(rng), at + int(j * rng.uniform(0.08, 0.2) * SR), pan=p, gain=rng.uniform(0.4, 1.0))
    darts = np.zeros((N, 2))
    for at in _times(rng, (14.0, 22.0)):
        p = rng.uniform(-0.3, 0.3)
        for j in range(3):
            _add(darts, dart(rng), at + int(j * rng.uniform(1.4, 2.4) * SR), pan=p, gain=rng.uniform(0.7, 1.0))
    tone = _noise(rng, lo=30, hi=160)
    wet = _reverb(_norm(room), rng, 1.0, 0.5, hi=3500)
    mix = (wet + _norm(_reverb(glasses, rng, 0.7, 0.35)) * 0.12 + _norm(_reverb(darts, rng, 0.5, 0.25)) * 0.22
           + _norm(tone) * 0.15)
    return _norm(mix, RMS)


# ---- more pieces

def _add2(buf: np.ndarray, ev: np.ndarray, at: int, gain: float = 1.0) -> None:
    """A stereo event into the loop, wrapping round the end."""
    idx = (at + np.arange(len(ev))) % len(buf)
    buf[idx] += ev * gain


def _partials(rng: np.random.Generator, seconds: float, base: float, parts, attack: float = 0.0008) -> np.ndarray:
    """A struck thing: (ratio, level, decay per second) partials over `base`."""
    t = np.arange(int(seconds * SR)) / SR
    x = sum(a * np.sin(2 * np.pi * base * r * t + rng.uniform(0, 6.3)) * np.exp(-t * d) for r, a, d in parts)
    return x * np.minimum(1, t / attack)


def china(rng: np.random.Generator) -> np.ndarray:
    """A cup set down on its saucer."""
    return _partials(rng, 0.25, rng.uniform(3600, 5000), ((1, 1, 35), (1.38, 0.6, 45), (2.1, 0.35, 60)))


def clank(rng: np.random.Generator) -> np.ndarray:
    """Steel on steel, somewhere in a big unit."""
    x = _partials(rng, 1.2, rng.uniform(180, 420), ((1, 1, 6), (2.41, 0.7, 8), (3.93, 0.5, 11), (5.3, 0.3, 14)))
    n = int(0.02 * SR)
    x[:n] += _filt(rng.standard_normal(n), lo=1000) * 0.6
    return x / (np.abs(x).max() or 1.0)


def step(rng: np.random.Generator, hard: bool = True) -> np.ndarray:
    """One footstep: a heel on stone (hard) or a duller one on boards."""
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    x = _filt(rng.standard_normal(n), lo=250 if hard else 120, hi=3500 if hard else 1400) * np.exp(-t * (90 if hard else 60))
    x += np.sin(2 * np.pi * rng.uniform(90, 130) * t) * np.exp(-t * 70) * 0.5
    return x / (np.abs(x).max() or 1.0)


def steps(rng: np.random.Generator, hard: bool = True) -> np.ndarray:
    """Someone walking past: a few steps at a walker's pace, louder in the middle."""
    k = int(rng.integers(4, 10))
    pace = rng.uniform(0.48, 0.6)
    out = np.zeros(int((k * pace + 0.2) * SR))
    for i in range(k):
        s = step(rng, hard) * np.sin(np.pi * (i + 0.5) / k) * rng.uniform(0.7, 1.0)
        at = int((i * pace + rng.uniform(-0.02, 0.02)) * SR) if i else 0
        out[at:at + len(s)] += s[: len(out) - at]
    return out


def creak(rng: np.random.Generator) -> np.ndarray:
    """Old wood taking a weight: stick-slip ticks, uneven and gliding in rate, each one ringing the wood's own
    resonances (1 to 3.5 kHz) for a few milliseconds. A steady low buzz through a low band, the first try,
    sounded like a fart (the user, 2026-12-06)."""
    n = int(rng.uniform(0.25, 0.7) * SR)
    x = np.arange(n) / n
    rate = rng.uniform(60, 160) * np.interp(x, [0, 1], [1.0, rng.uniform(0.6, 1.6)])     # "eeerk": it glides
    t, ticks = 0.0, np.zeros(n)
    while t < n / SR:
        i = int(t * SR)
        if rng.random() > 0.12:                         # now and then it holds, then slips again
            ticks[i] = rng.lognormal(0, 0.6)
        t += 1 / (rate[min(i, n - 1)] * rng.uniform(0.7, 1.3))
    m = int(0.02 * SR)
    tt = np.arange(m) / SR
    body = sum(np.sin(2 * np.pi * rng.uniform(lo, hi) * tt + rng.uniform(0, 6.3)) * np.exp(-tt * rng.uniform(150, 300))
               for lo, hi in ((900, 1300), (1700, 2300), (2800, 3600)))
    y = _filt(np.convolve(ticks, body)[:n], lo=500) * np.sin(np.pi * x) ** 0.6
    return y / (np.abs(y).max() or 1.0)


def rustle(rng: np.random.Generator) -> np.ndarray:
    """Papers turned over: crinkly bursts of bright noise."""
    n = int(rng.uniform(0.3, 0.9) * SR)
    grain = (rng.random(n) < 0.004).astype(float) * rng.uniform(0.2, 1.0, n)
    grain = np.convolve(grain, np.exp(-np.arange(int(0.004 * SR)) / (0.0012 * SR)), mode="same")
    y = _filt(rng.standard_normal(n) * 0.15 + grain * rng.standard_normal(n), lo=1500, hi=7000)
    y *= np.sin(np.pi * np.arange(n) / n)
    return y / (np.abs(y).max() or 1.0)


def car(rng: np.random.Generator) -> np.ndarray:
    """A car going by, left to right or back: tyres on tarmac and an engine whose note drops as it passes."""
    dur = rng.uniform(5.0, 7.0)
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = (t - dur / 2) / rng.uniform(0.7, 1.1)
    amp = 1 / (1 + x ** 2)
    tyres = _filt(rng.standard_normal(n), lo=150, hi=1800) * amp
    f0 = rng.uniform(32, 48) * (1 - 0.035 * np.tanh(x * 2))
    ph = 2 * np.pi * np.cumsum(f0) / SR
    engine = sum(np.sin(h * ph) / h for h in range(1, 9)) * amp ** 1.3
    mono = tyres + 0.35 * _filt(engine, hi=500)
    d = rng.choice((-1, 1))
    th = (np.tanh(x * 1.5) * 0.9 * d + 1) * np.pi / 4
    return np.stack([mono * np.cos(th), mono * np.sin(th)], axis=1)


def _whistle(f: np.ndarray, harm: float = 0.08) -> np.ndarray:
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) + harm * np.sin(2 * ph)


def blackbird(rng: np.random.Generator) -> np.ndarray:
    """A blackbird's phrase: a few fluting notes, gliding, then a quick twitter at the end."""
    parts = []
    for _ in range(int(rng.integers(3, 6))):
        n = int(rng.uniform(0.12, 0.3) * SR)
        x = np.arange(n) / n
        a, b = rng.uniform(1400, 3000, 2)
        f = a + (b - a) * (x if rng.random() < 0.5 else np.sin(np.pi * x / 2))
        parts += [_whistle(f) * np.sin(np.pi * x) ** 0.7, np.zeros(int(rng.uniform(0.03, 0.12) * SR))]
    for _ in range(int(rng.integers(2, 7))):
        n = int(rng.uniform(0.03, 0.06) * SR)
        x = np.arange(n) / n
        f = rng.uniform(3500, 6000) * (1 - 0.3 * x)
        parts += [_whistle(f, 0.02) * np.sin(np.pi * x) * 0.6, np.zeros(int(0.025 * SR))]
    return np.concatenate(parts)


def chirps(rng: np.random.Generator) -> np.ndarray:
    """A small bird in a hedge: a run of short, high chips."""
    parts = []
    for _ in range(int(rng.integers(3, 12))):
        n = int(rng.uniform(0.025, 0.07) * SR)
        x = np.arange(n) / n
        f0 = rng.uniform(3000, 6500)
        f = f0 * (1 + rng.uniform(-0.35, 0.35) * x)
        parts += [_whistle(f, 0.05) * np.sin(np.pi * x), np.zeros(int(rng.uniform(0.03, 0.09) * SR))]
    return np.concatenate(parts)


def pigeon(rng: np.random.Generator) -> np.ndarray:
    """A wood pigeon far off: coo-COO-coo, coo-coo."""
    f0 = rng.uniform(380, 460)
    parts = []
    for dur, gap, lvl in ((0.32, 0.12, 0.7), (0.55, 0.14, 1.0), (0.3, 0.35, 0.8), (0.28, 0.1, 0.75), (0.34, 0.0, 0.7)):
        n = int(dur * SR)
        x = np.arange(n) / n
        f = f0 * (1 + 0.06 * np.sin(np.pi * x))
        parts += [_whistle(f, 0.25) * np.sin(np.pi * x) ** 1.5 * lvl, np.zeros(int(gap * SR))]
    return _filt(np.concatenate(parts), hi=1200)


def curlew(rng: np.random.Generator) -> np.ndarray:
    """A curlew over the mud: 'cur-lee', or the long bubbling call rising."""
    if rng.random() < 0.6:
        parts = []
        for _ in range(int(rng.integers(1, 4))):
            for dur, a, b in ((0.22, 1500, 1800), (0.42, 1700, 2500)):
                n = int(dur * SR)
                x = np.arange(n) / n
                parts += [_whistle(a + (b - a) * x ** 1.5, 0.05) * np.sin(np.pi * x) ** 0.6, np.zeros(int(0.06 * SR))]
            parts.append(np.zeros(int(0.35 * SR)))
        return np.concatenate(parts)
    n = int(rng.uniform(1.6, 2.4) * SR)
    x = np.arange(n) / n
    f = 1500 + 1100 * x ** 0.8
    trill = 0.55 + 0.45 * np.sin(2 * np.pi * np.cumsum(np.full(n, 22.0)) / SR) * np.minimum(1, x * 3)
    return _whistle(f, 0.05) * trill * np.sin(np.pi * x) ** 0.5


def piping(rng: np.random.Generator) -> np.ndarray:
    """Waders on the tideline: thin, quick peeps from a flock."""
    out = np.zeros(int(1.6 * SR))
    for _ in range(int(rng.integers(5, 16))):
        n = int(rng.uniform(0.03, 0.06) * SR)
        x = np.arange(n) / n
        p = _whistle(rng.uniform(3200, 4200) * (1 + 0.1 * x), 0.03) * np.sin(np.pi * x)
        at = int(rng.uniform(0, 1.5) * SR)
        out[at:at + n] += p[: len(out) - at] * rng.uniform(0.4, 1.0)
    return out


def wave(rng: np.random.Generator) -> np.ndarray:
    """A wave on the beach: the rumble of it building, the break, then the wash running back over the shingle."""
    n = int(rng.uniform(6.0, 8.0) * SR)
    t = np.arange(n) / SR
    brk = rng.uniform(1.0, 1.6)
    build = _filt(rng.standard_normal(n), lo=40, hi=400) * np.clip(t / brk, 0, 1) ** 2 * np.exp(-np.maximum(0, t - brk) * 2)
    crash = _filt(rng.standard_normal(n), lo=80, hi=2800) * np.clip((t - brk + 0.3) / 0.45, 0, 1) ** 2 \
        * np.exp(-np.maximum(0, t - brk - 0.15) * 1.4)               # it swells into the break: never a switch
    rattle = (rng.random(n) < 0.02) * rng.standard_normal(n)
    wash = _filt(rng.standard_normal(n) * 0.5 + rattle * 3, lo=1200, hi=6000) \
        * np.clip((t - brk - 0.4) / 0.8, 0, 1) * np.exp(-np.maximum(0, t - brk - 1.2) * 0.9)
    x = build * 0.9 + crash + wash * 0.35
    return x / (np.abs(x).max() or 1.0)


def beeper(rng: np.random.Generator) -> np.ndarray:
    """A forklift reversing across the yard."""
    k = int(rng.integers(6, 12))
    out = []
    for _ in range(k):
        n = int(0.45 * SR)
        t = np.arange(n) / SR
        out += [np.tanh(3 * np.sin(2 * np.pi * 1030 * t)) * np.minimum(1, t / 0.005) * np.minimum(1, (0.45 - t) / 0.005),
                np.zeros(int(0.45 * SR))]
    return _filt(np.concatenate(out), hi=3000)


def _talk(rng: np.random.Generator, cache: Path, want: int, near_every: int = 6,
          far_hi: tuple[float, float] = (1500, 2300), near_hi: tuple[float, float] = (2800, 3600),
          far_gain: tuple[float, float] = (0.3, 0.6), near_gain: tuple[float, float] = (0.6, 0.9)) -> np.ndarray:
    """A room's talk from residents' lines (_residents), spread evenly round the loop so it never empties."""
    room = np.zeros((N, 2))
    talk = _residents(cache, want, rng)
    if not talk:
        raise RuntimeError(f"no vox pop lines in {cache} to make talk from")
    for i, v in enumerate(talk):
        near = near_every and i % near_every == 0
        v = _filt(v, lo=150, hi=rng.uniform(*near_hi) if near else rng.uniform(*far_hi))
        at = int((i / len(talk) + rng.uniform(-0.01, 0.01)) * N) % N
        _add(room, _norm(v), at, pan=rng.uniform(-0.9, 0.9), gain=rng.uniform(*near_gain) if near else rng.uniform(*far_gain))
    return room


def _scatter(rng: np.random.Generator, make: Callable[[np.random.Generator], np.ndarray], gap: tuple[float, float],
             pan: float = 0.9, gain: tuple[float, float] = (0.5, 1.0)) -> np.ndarray:
    buf = np.zeros((N, 2))
    for at in _times(rng, gap):
        _add(buf, make(rng), at, pan=rng.uniform(-pan, pan), gain=rng.uniform(*gain))
    return buf


def _breeze(rng: np.random.Generator, lo: float, hi: float, depth: float = 0.7, cycles: range = range(2, 20)) -> np.ndarray:
    """Air moving: noise in a band that swells and brightens with the gusts (the wind's frames, gentler)."""
    k = N // HOP
    g = _slow(rng, k, cycles, tilt=0.7)

    def mag(f, t):
        gg = (1 - depth + depth * g)[:, None]
        top = hi * (0.6 + 0.4 * gg)
        return gg / np.sqrt(1 + (f[None, :] / top) ** 4) / np.sqrt(1 + (lo / (f[None, :] + 1)) ** 4)

    return _frames(rng, mag)


# ---- more places

def seafront(cache: Path) -> np.ndarray:
    """The promenade: waves breaking on the beach and running back over the shingle, a breeze, gulls."""
    rng = np.random.default_rng(404)
    waves = _scatter(rng, wave, (5.5, 9.5), pan=0.5, gain=(0.6, 1.0))
    swell = _noise(rng, lo=30, hi=250) * (0.6 + 0.4 * _slow(rng, N, range(3, 8)))[:, None]
    gulls = _reverb(_filt(_scatter(rng, gull, (7.0, 14.0), gain=(0.25, 0.6)), hi=3500), rng, 1.0, 0.3)
    air = _breeze(rng, 200, 2500, depth=0.5)
    return _norm(_norm(waves) * 0.8 + _norm(swell) * 0.4 + _norm(gulls) * 0.22 + _norm(air) * 0.2, RMS)


def street(cache: Path) -> np.ndarray:
    """A town street by day: cars going by, people walking past, talk along the pavement, a sparrow."""
    rng = np.random.default_rng(505)
    cars = np.zeros((N, 2))
    for at in _times(rng, (4.0, 11.0)):
        _add2(cars, car(rng), at, gain=rng.uniform(0.35, 1.0))
    hum = _noise(rng, lo=40, hi=450) * (0.7 + 0.3 * _slow(rng, N, range(2, 7)))[:, None]
    feet = _scatter(rng, lambda r: steps(r, True), (5.0, 11.0), pan=0.8, gain=(0.4, 0.9))
    talk = _talk(rng, cache, 10, near_every=0, far_hi=(1600, 2400), far_gain=(0.3, 0.7))
    birds = _scatter(rng, chirps, (6.0, 13.0), gain=(0.2, 0.5))
    mix = (_norm(cars) * 0.6 + _norm(hum) * 0.35 + _norm(_reverb(feet, rng, 0.6, 0.25)) * 0.18
           + _norm(_reverb(talk, rng, 0.7, 0.3)) * 0.3 + _norm(birds) * 0.08)
    return _norm(mix, RMS)


def country(cache: Path) -> np.ndarray:
    """Out of town: a breeze in the leaves, a blackbird, small birds in the hedges, a wood pigeon a field away."""
    rng = np.random.default_rng(606)
    leaves = _breeze(rng, 700, 7000, depth=0.75)
    bb = _reverb(_filt(_scatter(rng, blackbird, (4.0, 9.0), gain=(0.5, 1.0)), hi=7000), rng, 0.8, 0.25)
    small = _reverb(_scatter(rng, chirps, (2.0, 5.0), gain=(0.2, 0.6)), rng, 0.6, 0.2)
    pig = _reverb(_scatter(rng, pigeon, (11.0, 19.0), pan=0.6, gain=(0.5, 0.8)), rng, 1.0, 0.3)
    low = _noise(rng, lo=30, hi=200)
    return _norm(_norm(leaves) * 0.5 + _norm(bb) * 0.28 + _norm(small) * 0.14 + _norm(pig) * 0.2
                 + _norm(low) * 0.15, RMS)


def estuary(cache: Path) -> np.ndarray:
    """The mudflats: an open wind, water creeping over the mud, curlews calling across it, waders piping."""
    rng = np.random.default_rng(707)
    air = _breeze(rng, 100, 1800, depth=0.6, cycles=range(1, 14))
    mud = np.zeros((N, 2))
    for at in _times(rng, (0.5, 2.0)):
        n = int(0.8 * SR)
        _add(mud, lap_gurgle(rng, n) + _filt(rng.standard_normal(n), lo=200, hi=900, order=4) * _env(n, 0.05, 0.2) * 0.3,
             at, pan=rng.uniform(-0.6, 0.6), gain=rng.uniform(0.2, 0.7))
    curl = _reverb(_filt(_scatter(rng, curlew, (6.0, 12.0), gain=(0.4, 0.9)), hi=5000), rng, 1.8, 0.4)
    pipe = _reverb(_scatter(rng, piping, (8.0, 15.0), gain=(0.3, 0.6)), rng, 0.8, 0.3)
    return _norm(_norm(air) * 0.55 + _norm(mud) * 0.25 + _norm(curl) * 0.28 + _norm(pipe) * 0.12, RMS)


def chamber(cache: Path) -> np.ndarray:
    """The council chamber: its own quiet, papers turned over, a chair creaking, a murmur at the back, someone
    crossing the floor."""
    rng = np.random.default_rng(808)
    tone = _noise(rng, lo=30, hi=350)
    papers = _filt(_scatter(rng, rustle, (3.5, 8.0), gain=(0.3, 0.9)), hi=3500, order=4)
    chairs = _scatter(rng, creak, (5.0, 11.0), gain=(0.3, 0.8))
    feet = _scatter(rng, lambda r: steps(r, False), (12.0, 20.0), pan=0.6, gain=(0.4, 0.7))
    talk = _talk(rng, cache, 6, near_every=0, far_hi=(1200, 1800), far_gain=(0.2, 0.45))
    room = _reverb(_norm(papers) * 0.15 + _norm(chairs) * 0.22 + _norm(feet) * 0.4 + _norm(talk) * 0.4, rng, 1.3, 0.45, hi=4000)
    return _norm(_norm(tone) * 0.35 + _norm(room), RMS)


def hall(cache: Path) -> np.ndarray:
    """A big room with people in it (the market shed, the village hall): talk all round, feet on boards, a
    chair pulled out."""
    rng = np.random.default_rng(909)
    talk = _talk(rng, cache, 30, near_every=8, far_hi=(1400, 2200), far_gain=(0.3, 0.6))
    feet = _scatter(rng, lambda r: steps(r, False), (3.0, 7.0), pan=0.8, gain=(0.3, 0.7))
    chairs = _scatter(rng, creak, (6.0, 12.0), gain=(0.3, 0.7))
    tone = _noise(rng, lo=30, hi=200)
    wet = _reverb(_norm(talk) + _norm(feet) * 0.2 + _norm(chairs) * 0.12, rng, 1.6, 0.5, hi=3500)
    return _norm(wet + _norm(tone) * 0.12, RMS)


def cafe(cache: Path) -> np.ndarray:
    """A tea room or a dining room: a few tables talking, cups and saucers, a spoon in a cup."""
    rng = np.random.default_rng(1010)
    talk = _talk(rng, cache, 12, near_every=4, far_hi=(1800, 2600), near_hi=(2600, 3400), far_gain=(0.3, 0.55),
                 near_gain=(0.45, 0.7))
    cups = _scatter(rng, china, (1.5, 4.5), gain=(0.3, 1.0))
    stir = np.zeros((N, 2))
    for at in _times(rng, (9.0, 16.0)):
        p = rng.uniform(-0.8, 0.8)
        for j in range(int(rng.integers(4, 9))):
            _add(stir, china(rng) * 0.4, at + int(j * rng.uniform(0.16, 0.22) * SR), pan=p, gain=rng.uniform(0.5, 1.0))
    tone = _noise(rng, lo=30, hi=180)
    wet = _reverb(_norm(talk) + _norm(cups) * 0.16 + _norm(stir) * 0.08, rng, 0.7, 0.35, hi=5000)
    return _norm(wet + _norm(tone) * 0.12, RMS)


def church(cache: Path) -> np.ndarray:
    """St Brannoc's inside: a big, still quiet; a pew creaks, a step on the stone floor rings round the roof."""
    rng = np.random.default_rng(1111)
    tone = _noise(rng, lo=25, hi=220) * (0.8 + 0.2 * _slow(rng, N, range(1, 5)))[:, None]
    pews = _scatter(rng, creak, (8.0, 15.0), gain=(0.3, 0.7))
    feet = _scatter(rng, lambda r: steps(r, True), (12.0, 22.0), pan=0.6, gain=(0.3, 0.6))
    room = _reverb(_norm(pews) * 0.5 + _norm(feet) * 0.6, rng, 3.5, 0.65, hi=3000)   # no pages: a whoosh in this roof
    return _norm(_norm(tone) * 0.5 + _norm(room), RMS)


def crowd(cache: Path) -> np.ndarray:
    """A crowd in the open (the stadium, the Quarry Field): a lot of people talking, none near."""
    rng = np.random.default_rng(1212)
    talk = _talk(rng, cache, 60, near_every=0, far_hi=(1200, 2000), far_gain=(0.3, 0.7))
    air = _breeze(rng, 80, 1500, depth=0.4)
    wet = _reverb(_norm(talk), rng, 1.2, 0.3, hi=3000)
    return _norm(wet + _norm(air) * 0.18, RMS)


def industrial(cache: Path) -> np.ndarray:
    """The industrial estate: a unit's machinery humming and thumping, steel clanking, a forklift reversing."""
    rng = np.random.default_rng(1313)
    t = np.arange(N) / SR
    hum = sum(np.sin(2 * np.pi * 50 * h * t) / h for h in (1, 2, 3, 4, 6))
    fans = _noise(rng, lo=60, hi=1800)
    beat = np.zeros(N)
    period = N // 64                                   # a press, every 0.625 s: a whole number of them in the loop
    n = int(0.15 * SR)
    th = np.arange(n) / SR
    thump = (np.sin(2 * np.pi * 70 * th) * np.exp(-th * 30) + _filt(rng.standard_normal(n), lo=200, hi=1500) * np.exp(-th * 60) * 0.3)
    for i in range(64):
        idx = (i * period + np.arange(n)) % N
        beat[idx] += thump * (0.8 + 0.2 * rng.random())
    clanks = _scatter(rng, clank, (3.0, 8.0), gain=(0.3, 0.9))
    beep = np.zeros((N, 2))
    _add(beep, beeper(rng), int(rng.uniform(0, N)), pan=rng.uniform(-0.6, 0.6))
    unit = _reverb(np.stack([beat, beat], 1) * 0.6 + _norm(clanks) * 0.5 + _norm(beep) * 0.12, rng, 1.6, 0.5, hi=4000)
    mix = _norm(np.stack([hum, hum], 1)) * 0.12 + _norm(fans) * 0.4 + _norm(unit) * 0.7
    return _norm(_filt(mix, hi=6000), RMS)


# How each place is heard, and how far under the voices (dB of RMS below a line).
PLACES: dict[str, tuple[Callable[[Path], np.ndarray], float]] = {
    "harbour": (harbour, -16.0),
    "coast_road": (coast_road, -17.0),
    "pub": (pub, -14.0),
    "seafront": (seafront, -16.0),
    "street": (street, -18.0),
    "country": (country, -18.0),
    "estuary": (estuary, -17.0),
    "chamber": (chamber, -22.0),
    "hall": (hall, -15.0),
    "cafe": (cafe, -17.0),
    "church": (church, -24.0),
    "crowd": (crowd, -14.0),
    "industrial": (industrial, -18.0),
}

# Which loop is heard at each backdrop (locations.LOCATIONS). A backdrop not here is silent.
BACKDROPS: dict[str, str] = {
    **dict.fromkeys(("harbour", "fish_quay", "slipway", "loading_dock", "cannery", "lifeboat_station"), "harbour"),
    **dict.fromkeys(("coast_road", "lighthouse"), "coast_road"),
    "seafront": "seafront",
    "pub": "pub",
    **dict.fromkeys(("main_street", "market", "town_hall", "residential_street", "school", "police_station",
                     "fire_station"), "street"),
    **dict.fromkeys(("park", "woods", "farm", "village"), "country"),
    "estuary": "estuary",
    **dict.fromkeys(("council_chamber", "chamber_press"), "chamber"),
    **dict.fromkeys(("market_shed", "village_hall"), "hall"),
    **dict.fromkeys(("tea_room", "dining_room"), "cafe"),
    "church": "church",
    **dict.fromkeys(("stadium", "quarry_field"), "crowd"),
    "factory": "industrial",
}


def render(place: str, cache: Path = Path("data/cache")) -> np.ndarray:
    """A place's loop. The pub's talk is cut from the cache's vox pops, so it alone differs as the cache does:
    the approved file is the one kept."""
    a = PLACES[place][0](cache)
    peak = float(np.abs(a).max())
    if peak > 0.95:
        a *= 0.95 / peak
        log.warning("%s: peak %.2f, turned down to 0.95 (its RMS is now under %.2f)", place, peak, RMS)
    return a.astype(np.float32)


# --------------------------------------------------------------------------- audition

def _lines_at(cache: Path, place: str, want: int = 3) -> list[Path]:
    """A few cached lines spoken out on location at a backdrop this loop is heard at: a reporter's or a guest's."""
    ids = [b for b, p in BACKDROPS.items() if p == place] or [place]
    pat = re.compile(r'"backdrop":\s*"(?:' + "|".join(map(re.escape, ids)) + ')"')
    for js in sorted(cache.glob("*.json")):
        text = js.read_text(encoding="utf-8", errors="replace")
        if not pat.search(text):
            continue
        seg = json.loads(text)
        wavs = [Path(l["wav_path"]) for l in seg.get("lines", [])
                if l.get("speaker") in ("reporter", "sport_rep", "travel", "guest") and l.get("wav_path")]
        wavs = [w for w in wavs if w.exists()]
        if len(wavs) >= want:
            return wavs[:want]
    return []


def _voice(paths: list[Path]) -> np.ndarray:
    import soundfile as sf

    parts = []
    for p in paths:
        a, sr = sf.read(p, dtype="float32", always_2d=True)
        a = a[:, 0]
        if sr != SR:
            a = np.interp(np.arange(int(len(a) * SR / sr)) * sr / SR, np.arange(len(a)), a)
        parts += [a, np.zeros(int(0.45 * SR))]
    return np.concatenate(parts)


def under(amb: np.ndarray, voice: np.ndarray, db: float, lead_s: float = 2.5, tail_s: float = 2.0) -> np.ndarray:
    """The loop under the lines, `db` below them, as it would be on air: in alone, the lines, out."""
    loud = voice[np.abs(voice) > 0.01]
    v_rms = float(np.sqrt((loud ** 2).mean())) if len(loud) else VOICE_RMS
    n = len(voice) + int((lead_s + tail_s) * SR)
    bed = np.resize(amb, (n, 2)) if n > len(amb) else amb[:n].copy()
    a_rms = float(np.sqrt((amb ** 2).mean())) or RMS
    bed = bed * (v_rms * 10 ** (db / 20) / a_rms)
    fade = int(1.0 * SR)
    bed[:fade] *= np.linspace(0, 1, fade)[:, None]
    bed[-fade:] *= np.linspace(1, 0, fade)[:, None]
    at = int(lead_s * SR)
    bed[at:at + len(voice)] += voice[:, None]
    return np.clip(bed, -1, 1).astype(np.float32)


PAGE = """<!doctype html><meta charset="utf-8"><title>Station ambience</title>
<style>body{{background:#16181d;color:#ddd;font:15px/1.5 system-ui;max-width:980px;margin:2em auto}}
table{{border-collapse:collapse;width:100%}}td,th{{padding:.5em .6em;border-bottom:1px solid #333;vertical-align:top}}
th{{text-align:left;color:#9ab}}small{{color:#889}}audio{{width:260px}}</style>
<h1>Station ambience</h1>
<p>Code renders, one 40-second loop a place, seamless by construction. Under a line: the loop at the level proposed
for air, then the same 6 dB louder. Listen on headphones and on speakers.</p>
<table><tr><th>Place</th><th>Alone</th><th>Under a line (proposed)</th><th>6 dB louder</th></tr>
{rows}</table>
"""


def audition(out: Path, places: list[str], cache: Path) -> Path:
    import soundfile as sf

    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for place in places:
        amb = render(place, cache)
        sf.write(out / f"{place}.wav", amb, SR, subtype="PCM_16")
        lines = _lines_at(cache, place) or _lines_at(cache, "street")     # nobody reported from there yet
        cells = [f'<audio controls preload=none src="{place}.wav"></audio>']
        if lines:
            v = _voice(lines)
            db = PLACES[place][1]
            for tag, d in (("under", db), ("louder", db + 6)):
                sf.write(out / f"{place}_{tag}.wav", under(amb, v, d), SR, subtype="PCM_16")
                cells.append(f'<audio controls preload=none src="{place}_{tag}.wav"></audio><br><small>{d:+.0f} dB</small>')
        else:
            cells += ["<small>no cached line at this place</small>"] * 2
        doc = (PLACES[place][0].__doc__ or "").strip().replace("\n    ", " ")
        rows.append(f"<tr><td><b>{place}</b><br><small>{doc}</small></td>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
        log.info("%s: %d lines under it", place, len(lines))
    page = out / "index.html"
    page.write_text(PAGE.format(rows="\n".join(rows)), encoding="utf-8")
    return page


# --------------------------------------------------------------------------- on air

DIR = Path(__file__).resolve().parent.parent / "assets" / "ambience"     # <loop>.ogg, installed by --install
FADE_IN_S = 1.0
FADE_OUT_S = 0.6


def path(place: str) -> Path:
    return DIR / f"{place}.ogg"


def enabled() -> bool:
    """`[broadcast] ambience`, unless NEWSROOM_AMBIENCE says otherwise for this run (--no-ambience: 0)."""
    import os

    forced = os.environ.get("NEWSROOM_AMBIENCE", "")
    if forced in ("0", "1"):
        return forced == "1"
    from .config import CONFIG

    return CONFIG.broadcast.ambience


def place_for(v) -> str | None:
    """The loop the picture on screen calls for (a player.View): out on location, or a documentary's place,
    the backdrop's; on the interview set, the place a drama's scene is set, or the council chamber on The Chamber.
    The studio, the wall's picture of a place, idents, cards and films are dry."""
    if v.mode in ("field", "special"):
        return BACKDROPS.get(v.backdrop or "")
    if v.mode == "studio" and v.set == "interview":
        if v.set_id:
            return BACKDROPS.get(v.set_id)
        if v.show == "chamber":
            return "chamber"
    return None


def gain(place: str, rms: float) -> float:
    """The channel's volume that puts a loop measured at `rms` its place's dB under a line."""
    return min(1.0, VOICE_RMS * 10 ** (PLACES[place][1] / 20) / (rms or RMS))


class Fader:
    """Which loop is in the channel and how far up it is (0 to 1). A loop faded out keeps running, silent, so
    coming back to the same place picks it up where it was instead of from its first seconds again; the
    channel takes a different loop only once the last is all the way down."""

    def __init__(self) -> None:
        self.place: str | None = None
        self.level = 0.0

    def step(self, want: str | None, dt: float) -> bool:
        """Move on `dt` seconds towards `want`; True when the channel should start `want`'s loop now."""
        if want == self.place:
            if want is not None:
                self.level = min(1.0, self.level + dt / FADE_IN_S)
            return False
        self.level = max(0.0, self.level - dt / FADE_OUT_S)
        if self.level == 0.0 and want is not None:
            self.place = want
            return True
        return False


def install(src: Path, places: list[str]) -> list[Path]:
    """The auditioned WAVs (the approved files: the pub's talk would not re-render the same) into DIR as Ogg
    Vorbis, about a megabyte each, checked after decoding: the same length, and no step at the seam."""
    import soundfile as sf

    DIR.mkdir(parents=True, exist_ok=True)
    done = []
    for place in places:
        a, sr = sf.read(src / f"{place}.wav", dtype="float32", always_2d=True)
        out = path(place)
        with sf.SoundFile(out, "w", sr, a.shape[1], format="OGG", subtype="VORBIS") as f:
            for i in range(0, len(a), 32768):        # in blocks: libsndfile 1.2.2's Vorbis writer dies on a whole loop
                f.write(a[i:i + 32768])
        b, _ = sf.read(out, dtype="float32", always_2d=True)
        step = float(np.median(np.abs(np.diff(b[:, 0]))))
        seam = abs(float(b[0, 0] - b[-1, 0]))
        if len(b) != len(a) or seam > 6 * step + 1e-3:
            raise RuntimeError(f"{out.name}: {len(b)} frames from {len(a)}, seam {seam:.4f} (a step is {step:.4f})")
        log.info("%s: %.0f KB, seam %.4f (a step %.4f)", out.name, out.stat().st_size / 1024, seam, step)
        done.append(out)
    return done


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--audition", type=Path, help="render into this folder, with a listening page")
    ap.add_argument("--install", type=Path, help="put these auditioned (approved) WAVs on air, in assets/ambience")
    ap.add_argument("--cache", type=Path, default=Path("data/cache"), help="where the cached lines are (read only)")
    ap.add_argument("places", nargs="*", default=list(PLACES))
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if args.install:
        install(args.install, args.places)
    elif args.audition:
        print(audition(args.audition, args.places, args.cache))
    else:
        ap.error("--audition DIR or --install DIR")


if __name__ == "__main__":
    main()
