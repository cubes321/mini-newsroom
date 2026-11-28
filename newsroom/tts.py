"""Text-to-speech via Pocket TTS (Kyutai) cloning reference clips, and Kokoro-82M for the rest, on CPU.

Design points:
- With [tts] backend = "pocket", a voice that has a reference clip in assets/voices
  ("<kokoro voice>.<lang>.wav", designed with Qwen3-TTS VoiceDesign) is cloned from it by
  Pocket TTS; every other voice, and any line Pocket fails on, is Kokoro's as before.
  backend = "kokoro" puts everyone back on Kokoro.
- torch/kokoro are imported lazily inside `_pipeline()` so the window can
  appear before the 3-10 s import cost is paid, and so this module can be
  imported by code that never synthesises (tests, the player).
- Output is always 24 kHz mono PCM_16 WAV; the mixer runs at 44.1 kHz stereo and SDL converts on load,
  so playback needs no resampling.
- A mouth envelope (RMS per 50 ms window, 0..1) is computed here, once, at
  generation time. The player indexes it by elapsed time; no live analysis.
- Files are written to a temp name then `os.replace`d so a reader never
  sees a half-written WAV.
"""
from __future__ import annotations

import logging
import os
import re
import sys
import threading
import time
import zlib
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import soundfile as sf

from . import safety
from .config import CONFIG

log = logging.getLogger(__name__)

ENV_WINDOW_S = 0.05
_PIPELINES: dict[str, object] = {}
_PIPE_LOCK = threading.Lock()
_SYNTH_LOCK = threading.Lock()       # one synthesis at a time: workers share the Kokoro pipeline
_POCKET: dict[str, object] = {}      # "model", then one voice state per reference clip
_KOKORO_THREADS: list[int] = []      # torch's thread count before Pocket set it to one, for Kokoro

# Kokoro loads weights from the HF cache; never stall on a network check.
os.environ.setdefault("HF_HUB_OFFLINE", "1")
_ESPEAK_DLL = Path(r"C:\Program Files\eSpeak NG\libespeak-ng.dll")
if _ESPEAK_DLL.exists():
    os.environ.setdefault("PHONEMIZER_ESPEAK_LIBRARY", str(_ESPEAK_DLL))


@dataclass
class SynthResult:
    wav_path: Path
    duration_s: float
    mouth_env: list[float] = field(default_factory=list)


def _pipeline(lang_code: str):
    """Return a cached KPipeline for the language, creating it on first use. A second language
    (British pronunciation for a guest with that accent) shares the first one's model weights."""
    with _PIPE_LOCK:
        if lang_code not in _PIPELINES:
            t0 = time.perf_counter()
            import torch  # noqa: F401  (ensures CPU build is importable before kokoro)
            from kokoro import KPipeline

            model = next((p.model for p in _PIPELINES.values()), True)
            _PIPELINES[lang_code] = KPipeline(
                lang_code=lang_code, repo_id="hexgrad/Kokoro-82M", device=CONFIG.tts.device, model=model
            )
            log.info("kokoro pipeline %r ready in %.1fs", lang_code, time.perf_counter() - t0)
        return _PIPELINES[lang_code]


VOICES_DIR = CONFIG.paths.assets / "voices"
POCKET_RMS = 0.085               # Pocket's level varies with its reference: Kokoro's lines sit at 0.08-0.09
                                 # RMS (speech above a whisper), so Pocket's are brought to the same


def _cast() -> dict[str, dict]:
    """voices.toml: each reference clip's gender and age (and the description it was designed from)."""
    key = f"cast:{VOICES_DIR}"
    if key not in _POCKET:
        import tomllib

        f = VOICES_DIR / "voices.toml"
        _POCKET[key] = tomllib.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    return _POCKET[key]


def _names() -> tuple[dict[str, str], re.Pattern | None]:
    """names.toml's [say] table, written name -> the respelling Pocket says right, with one pattern for them all
    (longest first, so Penhallow is never read as Penhale)."""
    key = f"names:{VOICES_DIR}"
    if key not in _POCKET:
        import tomllib

        f = VOICES_DIR / "names.toml"
        say = tomllib.loads(f.read_text(encoding="utf-8")).get("say", {}) if f.exists() else {}
        alts = "|".join(re.escape(n) for n in sorted(say, key=len, reverse=True))
        _POCKET[key] = (say, re.compile(rf"\b(?:{alts})\b") if say else None)
    return _POCKET[key]


# Words spelled one way and said two (heteronyms) that Pocket says one way whatever the sense. Each rule finds the
# word in a context that settles its sense, as group "w", and names the respelling Pocket says right for that sense,
# or None to keep it as written. The first rule to claim a word wins, so the keep rules go first. Contexts are
# from the station's own scripts (data/llm_calls, 2026-11-08 to 13); respellings chosen by ear on the Two-Way Words
# page (2026-11-14). Heard there and right as written, so left to Pocket: read (I've read), wind (wind up the
# meeting), tear (tear down), bass the fish, a ribbon's bow.
# live: round one's lyve and laiv were wrong everywhere; round two's lighv was right in some lines only, lighve in all.
SAY = {"live": "lighve", "led": "led", "wownd": "wownd", "base": "base", "bough": "bough"}
_GO = (r"go|goes|going|went|gone|come|comes|coming|came|be|being|been|is|are|was|were|am|'s|'re|'m"
       r"|broadcast|broadcasts|broadcasting|air|airs|aired|airing")
_TWO_WAY = [(re.compile(p, re.I), sense) for p, sense in [
    # live on air (rhymes with drive), never "people who live on Mill Lane"
    (r"\b(?:I|we|you|they|who|people|families|folk|to|can|could|would|will|'ll|still|actually)\s+(?P<w>live)\b",
     None),                                                                              # I live on Harbour Row
    (rf"\b(?:{_GO})(?:\s+(?:now|back|still|again|not))?\s+(?P<w>live)\b", "live"),        # goes live, we're live
    (r"\b(?:watch|watched|watching|see|seen|hear|heard|keep|kept|keeps|carried|shown|streamed)(?:\s+(?:it|them))?"
     r"\s+(?P<w>live)\b", "live"),                                                       # watch it live, kept live
    (r"\b(?P<w>live)(?=\s+(?:from\b|on\s+(?:the\s+chamber|channel|air|tv|television|the\s+radio|stage)\b))", "live"),
    (r"\b(?:a|an|the)\s+(?P<w>live)\b", "live"),                                           # a live broadcast
    (r"(?:^|[.!?]\s+)(?P<w>live)(?=[.!?])", "live"),      # a sentence of its own: "...forty minutes. Live." (2026-11-28)
    (r"(?:^|[,;:(—–-]\s*|[.!?]\s+)(?P<w>live)\s+(?:on|from|at)\b", "live"),     # ..., live on The Chamber
    (r"\b(?P<w>live)(?=\s+(?:broadcast|broadcasts|coverage|music|band|feed|link|pictures|report|reports|audience"
     r"|show|event|performance|television|tv|radio|stream|draw|final|bait|wire|crabs?|lobsters?)\b|-(?:stream|action))",
     "live"),
    # lead the metal (led), not a dog's lead or the league's
    (r"\b(?P<w>lead)(?=\s+(?:weights?|flashing|pipes?|piping|roof|roofing|paint|poisoning|shot|sinkers?|crystal|ore"
     r"|mines?|miners?|soldiers?|pencils?)\b|-(?:free|lined))", "led"),
    (r"\b(?:stolen|scrap|sheet|molten|red|white)\s+(?P<w>lead)\b", "led"),
    # wound, as in wound a clock or the parade wound (rhymes with sound), not a wound
    (r"\b(?:a|an|the|his|her|their|my|your|its|our|stab|flesh|head|gunshot|bullet)\s+(?P<w>wound)\b", None),
    (r"\b(?P<w>wound)(?=\s+(?:up|down|off|round|around|its|their|his|her|my|our|your|every|back|away|tight|tightly"
     r"|through|along|from|and\s+set)\b)", "wownd"),
    (r"\b(?:was|were|been|being|is|are|had|have|has|'ve|'d|clock|clocks)\s+(?P<w>wound)\b", "wownd"),
    # bass the singer (rhymes with base); the fish, Quayside's, is Pocket's own reading
    (r"\b(?:singing|sings|sang|sing|double|electric)\s+(?P<w>bass)\b", "base"),
    (r"\b(?P<w>bass)(?=\s+(?:voice|voices|notes?|line|guitar|guitarist|player|drums?|section|singers?|clef|baritone"
     r"|solo|amp|who)\b)", "base"),
    # bow of a boat (rhymes with cow), not a ribbon's or a fiddle's, which Pocket says right as written
    (r"\b(?:red|blue|green|pink|gold|golden|white|black|velvet|silk|satin|ribbon|hair|big|little|fiddle|violin"
     r"|cello)\s+(?P<w>bow)\b", None),
    (r"\b(?P<w>bow)(?=\s+(?:tie|ties|and\s+arrows?|strings?)\b)", None),
    (r"\b(?:the|her|his|its|my|our|their)\s+(?P<w>bow)\b", "bough"),
]]


def _two_way(text: str) -> str:
    """`text` with each heteronym whose sense its context settles respelled the way Pocket says that sense right."""
    claimed: dict[int, tuple[int, str | None]] = {}
    for pattern, sense in _TWO_WAY:
        for m in pattern.finditer(text):
            if m.start("w") not in claimed:
                claimed[m.start("w")] = (m.end("w"), sense)
    out, at = [], 0
    for start in sorted(claimed):
        end, sense = claimed[start]
        if sense is None or not SAY.get(sense):
            continue
        word, say = text[start:end], SAY[sense]
        out += [text[at:start], say.capitalize() if word[0].isupper() else say]
        at = end
    return "".join(out) + text[at:]


def spoken(text: str) -> str:
    """`text` as Pocket should read it: each name it gets wrong swapped for its respelling (names.toml), and each
    two-way word for the sense its context settles (_TWO_WAY), both chosen by ear. Only the audio changes; the
    caption and the script keep the real spelling."""
    say, pattern = _names()
    return _two_way(pattern.sub(lambda m: say[m.group(0)], text) if pattern else text)


def kokoro_voice(voice: str) -> str:
    """The Kokoro voice that speaks for `voice`: itself, or, for a voice designed outside Kokoro (the council, some
    presenters: DramaBox clips with no Kokoro original), the one voices.toml names as its stand-in."""
    return _cast().get(voice, {}).get("kokoro", voice)


def clip_for(voice: str, lang: str, age: str | None = None) -> Path | None:
    """The reference clip Pocket clones `voice` from when it speaks with pronunciation `lang`, if
    Pocket is the backend and the voice has one (the presenters and the local guests do; visitors not yet).
    Kokoro's guest voices were cast without an age, but a designed clip has one: a guest whose own
    clip is the wrong age gets one of their gender and age instead, the same one every time."""
    if CONFIG.tts.backend != "pocket":
        return None
    clip = VOICES_DIR / f"{voice}.{lang}.wav"
    if not clip.exists():
        return None
    cast = _cast()
    own = cast.get(voice, {})
    if age and own.get("age") and own["age"] != age and (own["age"], age) != ("teen", "young"):   # a cast teenager
        like = sorted(v for v, c in cast.items() if c.get("gender") == own.get("gender") and c.get("age") == age
                      and (VOICES_DIR / f"{v}.{lang}.wav").exists())
        if like:
            clip = VOICES_DIR / f"{like[zlib.crc32(voice.encode()) % len(like)]}.{lang}.wav"
    return clip


def _pocket():
    """Pocket TTS's model, loaded once. Importing it sets torch to one thread for the whole process,
    which suits Pocket and starves Kokoro, so the count before is kept and given back per call."""
    with _PIPE_LOCK:
        if "model" not in _POCKET:
            t0 = time.perf_counter()
            import torch

            _KOKORO_THREADS.append(torch.get_num_threads())
            try:
                from pocket_tts import TTSModel

                _POCKET["model"] = TTSModel.load_model()
                log.info("pocket tts ready in %.1fs", time.perf_counter() - t0)
            except Exception:  # noqa: BLE001
                _POCKET["model"] = None             # tried once: Kokoro has every line from now on
                log.exception("pocket tts didn't load (weights gated? `hf auth login`); Kokoro speaks for all")
            torch.set_num_threads(_KOKORO_THREADS[0])
        if _POCKET["model"] is None:
            raise RuntimeError("pocket tts unavailable")
        return _POCKET["model"]


def _pocket_voice(clip: Path):
    model = _pocket()
    key = str(clip)
    if key not in _POCKET:
        _POCKET[key] = model.get_state_for_audio_prompt(key)
    return model, _POCKET[key]


# Pocket voices a line in chunks of up to 50 tokens, and a longer chunk "may skip words" (six warnings
# on 2026-11-01). It splits a long sentence only at a comma, semicolon or colon, so a dash, or a long
# run with no comma ("Dev ... stopped by with a bag of rolls and wanted everyone to know ..."), stayed whole.
POCKET_TOKENS = 46                   # under the 50: joining pieces into a chunk can add a token or three
_DASH = re.compile(r"\s+[—–]\s+|\s*—\s*")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_CLAUSE_END = re.compile(r"(?<=[,;:])\s+")
_JOINS = {"and", "but", "so", "with", "which", "who", "where", "when", "while", "before", "after", "because",
          "until", "since", "though", "then"}


def pocket_text(text: str, count) -> str:
    """`text` with a breath where Pocket can split it: a dash becomes a comma, and a clause still past
    POCKET_TOKENS (by `count`, Pocket's tokenizer) gets a comma before its joining word nearest the middle."""
    return " ".join(_breathe(s, count) for s in _SENTENCE_END.split(_DASH.sub(", ", text.strip())))


def _breathe(sentence: str, count) -> str:
    out = []
    for clause in _CLAUSE_END.split(sentence):
        words = clause.split()
        at = [i for i, w in enumerate(words) if 3 <= i <= len(words) - 3 and w.lower() in _JOINS
              and not words[i - 1].endswith((",", ";", ":"))]
        if count(clause) <= POCKET_TOKENS or not at:
            out.append(clause)
            continue
        i = min(at, key=lambda i: abs(i - len(words) / 2))
        out += [_breathe(" ".join(words[:i]) + ",", count), _breathe(" ".join(words[i:]), count)]
    return " ".join(out)


# Pocket gives each chunk of a line at most its tokens / 3 + 2 seconds. A chunk that reaches that without ending is
# returned as it is, cut off mid-sound or babbling, and Pocket only logs this warning (from its generation thread).
# Eight times in 18 nights to 2026-11-25, each one a line heard running on: Marina Row slot 112 (11-24), The Inquiry
# slot 64 and The Last Ferry slot 193 ("21 words in 17.4 s", 11-25).
RAN_ON = "Maximum generation length reached without EOS"
POCKET_TRIES = 2                     # Pocket samples, so a second take usually ends; then Kokoro takes the line


class RanOn(RuntimeError):
    """Pocket ran a chunk of the line to its length limit without ending."""


class _Watch(logging.Handler):
    """Counts Pocket's run-on warnings while a line is voiced (one line at a time, under _SYNTH_LOCK)."""

    def __init__(self) -> None:
        super().__init__(logging.WARNING)
        self.ran_on = 0

    def emit(self, record: logging.LogRecord) -> None:
        if RAN_ON in record.getMessage():
            self.ran_on += 1


def _pocket_speak(text: str, clip: Path) -> np.ndarray:
    """One line in the voice cloned from `clip`, at the station's rate. Caller holds _SYNTH_LOCK. Raises RanOn
    if a chunk of it ran to Pocket's length limit."""
    import torch

    model, state = _pocket_voice(clip)
    tokenizer = model.flow_lm.conditioner.tokenizer
    text = pocket_text(text, lambda s: len(tokenizer(s)[0]))
    watch, pocket_log = _Watch(), logging.getLogger("pocket_tts")
    pocket_log.addHandler(watch)
    torch.set_num_threads(1)
    try:
        audio = model.generate_audio(state, text).numpy().astype(np.float32)
    finally:
        torch.set_num_threads(_KOKORO_THREADS[0])
        pocket_log.removeHandler(watch)
    if watch.ran_on:
        raise RanOn(f"{watch.ran_on} chunk(s) ran to the length limit")
    if model.sample_rate != CONFIG.tts.sample_rate:
        sr = CONFIG.tts.sample_rate
        n = int(len(audio) * sr / model.sample_rate)
        audio = np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio).astype(np.float32)
    speech = audio[np.abs(audio) > 0.02 * (float(np.abs(audio).max()) or 1.0)]
    rms = float(np.sqrt((speech ** 2).mean())) if len(speech) else 0.0
    return audio * (POCKET_RMS / rms) if rms else audio


def preload() -> None:
    """Load Pocket and every reference clip's voice in the background, so the first guest of the
    night doesn't wait ~15 s for them. Nothing to do on Kokoro alone."""
    if CONFIG.tts.backend != "pocket":
        return

    def run():
        try:
            for clip in sorted(VOICES_DIR.glob("*.wav")):
                with _SYNTH_LOCK:                   # a second at a time, between lines
                    _pocket_voice(clip)
            log.info("pocket voices ready: %d", sum(k.endswith(".wav") for k in _POCKET))
        except Exception:  # noqa: BLE001
            log.exception("pocket preload failed; its voices will fall back to Kokoro")
    threading.Thread(target=run, name="pocket-preload", daemon=True).start()


def mouth_envelope(audio: np.ndarray, sr: int, window_s: float = ENV_WINDOW_S) -> list[float]:
    """RMS per window, normalised to 0..1. Short and cheap; stored on the Line."""
    n = max(1, int(sr * window_s))
    pad = (-len(audio)) % n
    frames = np.pad(audio, (0, pad)).reshape(-1, n)
    rms = np.sqrt((frames.astype(np.float32) ** 2).mean(axis=1))
    peak = float(rms.max()) or 1.0
    return [round(float(v / peak), 3) for v in rms]


PHONE_BAND = (300.0, 3400.0)     # Hz: what a telephone line carries


def telephone(audio: np.ndarray, sr: int) -> np.ndarray:
    """A voice down a phone line: only the telephone band, softly squashed, as a phone-in caller sounds.
    Done in one FFT (no filter design to depend on), with gentle shoulders so the cut doesn't ring."""
    spec = np.fft.rfft(audio)
    f = np.fft.rfftfreq(len(audio), 1 / sr)
    lo, hi = PHONE_BAND
    gain = np.clip((f - lo * 0.7) / (lo * 0.3), 0, 1) * np.clip((hi * 1.15 - f) / (hi * 0.15), 0, 1)
    band = np.fft.irfft(spec * gain, n=len(audio)).astype(np.float32)
    peak = float(np.abs(band).max()) or 1.0
    return (np.tanh(band / peak * 1.8) / np.tanh(1.8) * min(peak * 1.3, 0.9)).astype(np.float32)


PUPPET = 1.33                   # "voice@puppet": raised a third, as Gully was chosen by ear (2026-10-30)


def raise_pitch(audio: np.ndarray, by: float) -> np.ndarray:
    """Play `audio` back `by` times faster: the pitch rises, and speech spoken `by` times slower
    comes back to its own pace. Linear interpolation is plenty for a puppet."""
    n = int(len(audio) / by)
    return np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio).astype(np.float32)


def _kokoro(text: str, voice: str, speed: float, lang: str) -> np.ndarray:
    """One line from Kokoro, its sentences joined with short gaps. Caller holds _SYNTH_LOCK."""
    pipe = _pipeline(lang)
    chunks: list[np.ndarray] = []
    gap = np.zeros(int(CONFIG.tts.sample_rate * 0.12), dtype=np.float32)
    for result in pipe(text, voice=voice, speed=speed):
        audio = result.audio
        if audio is None:
            continue
        if hasattr(audio, "detach"):
            arr = audio.detach().cpu().numpy().astype(np.float32)
        else:
            arr = np.asarray(audio, dtype=np.float32)
        chunks.append(arr)
        chunks.append(gap)
    if not chunks:
        raise RuntimeError(f"kokoro produced no audio for: {text[:60]!r}")
    return np.concatenate(chunks[:-1])  # drop trailing gap


def synthesize(text: str, voice: str, out_path: Path, speed: float = 1.0, lang: str | None = None,
               phone: bool = False, age: str | None = None) -> SynthResult:
    """Render `text` with `voice` to `out_path` (24 kHz mono PCM_16). `lang` is Kokoro's
    pronunciation ("a" American, "b" British); the station's own by default. `phone`: through
    the telephone band, for a caller on the line. `age`: a guest's, for Pocket's clips. A voice
    written "bm_fable@puppet" is that voice raised a third, spoken slower to keep its pace: a puppet's, and nobody else's. A voice with a
    reference clip (`clip_for`) is Pocket's, unless it carries an effect; Kokoro takes the line if
    Pocket fails (a designed voice through its stand-in, `kokoro_voice`), so a bad line costs a voice, never the air."""
    safety.require(text, f"a line for {voice}")   # the last look before anything is spoken
    voice, _, effect = voice.partition("@")
    pitch = PUPPET if effect == "puppet" else 1.0
    speed /= pitch
    sr = CONFIG.tts.sample_rate
    lang = lang or CONFIG.tts.lang_code
    clip = None if effect or _POCKET.get("model", True) is None else clip_for(voice, lang, age)
    t0 = time.perf_counter()

    audio, engine = None, "pocket"
    with _SYNTH_LOCK:
        for attempt in range(1, POCKET_TRIES + 1 if clip else 1):
            try:
                audio = _pocket_speak(spoken(text), clip)
                break
            except RanOn as e:                    # a take that runs on is done again, never aired
                log.warning("pocket ran on (%s, take %d of %d: %s): %r", clip.name, attempt, POCKET_TRIES, e,
                            text[:80])
            except Exception:  # noqa: BLE001
                log.exception("pocket failed on %s; Kokoro takes the line", clip.name)
                break
        if audio is None and clip:
            log.info("kokoro takes the line from pocket (%s)", clip.name)
        if audio is None:
            audio, engine = _kokoro(text, kokoro_voice(voice), speed, lang), "kokoro"
    if pitch != 1.0:
        audio = raise_pitch(audio, pitch)
    if phone:
        audio = telephone(audio, sr)
    audio = np.clip(audio, -1.0, 1.0)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(out_path.suffix + ".tmp")
    sf.write(tmp, audio, sr, format="WAV", subtype="PCM_16")
    os.replace(tmp, out_path)

    duration = len(audio) / sr
    log.debug("tts %5.2fs audio in %.2fs (%s %s.%s, %d chars)",
              duration, time.perf_counter() - t0, engine, voice, lang, len(text))
    return SynthResult(out_path, duration, mouth_envelope(audio, sr))


def duration_of(wav_path: Path) -> float:
    """Duration from file frames, never estimated from text."""
    info = sf.info(str(wav_path))
    return info.frames / info.samplerate


def warmup() -> None:
    """First synth pays import + model-load cost; do it before the buffer needs us."""
    out = CONFIG.paths.cache / "_warmup.wav"
    synthesize("Standing by.", next(iter(CONFIG.tts.voices.values()), "af_heart"), out)


def _cli(argv: list[str]) -> int:
    import argparse

    p = argparse.ArgumentParser(prog="python -m newsroom.tts")
    p.add_argument("text")
    p.add_argument("--voice", default=CONFIG.tts.voices.get("anchor", "af_heart"))
    p.add_argument("--out", type=Path, default=CONFIG.paths.cache / "tts_test.wav")
    p.add_argument("--no-play", action="store_true")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG, format="%(levelname)-5s %(name)s: %(message)s")

    res = synthesize(a.text, a.voice, a.out)
    info = sf.info(str(res.wav_path))
    print(f"wrote {res.wav_path}  {info.samplerate} Hz  ch={info.channels}  {info.subtype}  "
          f"{res.duration_s:.2f}s  env={len(res.mouth_env)} windows")
    if not a.no_play:
        os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
        import pygame

        pygame.mixer.pre_init(CONFIG.tts.sample_rate, -16, 1, 512)
        pygame.mixer.init()
        snd = pygame.mixer.Sound(str(res.wav_path))
        ch = snd.play()
        while ch.get_busy():
            time.sleep(0.05)
        pygame.mixer.quit()
        print("played ok")
    return 0


if __name__ == "__main__":
    sys.exit(_cli(sys.argv[1:]))
