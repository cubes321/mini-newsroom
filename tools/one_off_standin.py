"""Silent stand-in lines for a one-off, so `preview` can be tried before anything is voiced.

    uv run python tools/one_off_standin.py <one-off folder> <scratch folder>

Copies script.md and special.toml to the scratch folder and writes segments.json there with a silent WAV per line
(about 2.6 words a second) and a made-up mouth envelope. Imports only tools/one_off.py and newsroom.models (no
config), so it reads nothing of the town and writes nothing outside the scratch folder. Then
`uv run python tools/one_off.py preview <scratch folder>` draws a frame a line (2026-11-28).
"""
import json
import math
import shutil
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
import one_off  # noqa: E402

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
dst.mkdir(parents=True, exist_ok=True)
for name in ("script.md", "special.toml"):
    shutil.copy2(src / name, dst / name)
spec, sections = one_off.parse(dst)
wavs = dst / "standin"
wavs.mkdir(exist_ok=True)
out = []
for si, (heading, lines) in enumerate(sections):
    keys, ls = [], []
    for li, (key, text, mood) in enumerate(lines):
        who = spec["cast"][key]
        dur = round(0.5 + len(text.split()) / 2.6, 2)
        path = wavs / f"{si:02d}_{li:02d}.wav"
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000)
            w.writeframes(b"\0\0" * int(24000 * dur))
        env = [round(abs(math.sin(k * 0.9)) * 0.6, 3) for k in range(int(dur / 0.05))]
        keys.append(one_off.line_hash(who, text))
        ls.append({"speaker": who["speaker"], "text": text, "guest_name": who.get("name"),
                   "guest_role": who.get("role"), "mood": mood, "wav_path": str(path), "duration_s": dur,
                   "mouth_env": env})
    out.append({"heading": heading, "keys": keys, "lines": ls})
(dst / "segments.json").write_text(json.dumps({"script": one_off._script_hash(dst), "sections": out}, indent=1),
                                   encoding="utf-8")
total = sum(l["duration_s"] for s in out for l in s["lines"])
print(f"{sum(len(s['lines']) for s in out)} stand-in lines, {total / 60:.1f} minutes, in {dst}")
