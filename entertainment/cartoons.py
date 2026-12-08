"""Cartoons for the entertainment channel: written here, rendered offline with H3, kept in the bank.

The user's idea (2026-11-07): animated films made ahead, a series or two of our own, aired in Cartoon Time
from the content bank (newsroom/bank.py). Rendering is GPU work and only happens when the user says
(`render` is never called by the station). One episode, step by step:

    python -m entertainment.cartoons plan --series gully            write an episode, shot by shot
    python -m entertainment.cartoons stills data/cartoons/gully/<ep>   a start still per shot, and a sheet of them
    python -m entertainment.cartoons stills <ep> --redo 5 15           new takes of the stills the user turned down
    python -m entertainment.cartoons draft <ep>                        the stills held over the recorded sound
    python -m entertainment.cartoons render data/cartoons/gully/<ep>   queue its shots on ComfyUI (or Wan2GP)
    python -m entertainment.cartoons assemble data/cartoons/gully/<ep> title card, the shots, the end card
    python -m entertainment.cartoons ingest data/cartoons/gully/<ep>   onto the bank's shelf

Each shot is one H3 render (a Scene of one shot, sceneNN): one camera set-up, framing first, one action, at
most one line, three to eight seconds, stretched to fit its line. The Zip-Chip pilot (2026-11-08) cut fifteen-
second renders of three shots and five lines, and the characters mouthed through the silences after the lines;
the scene-4 probes found that a render per shot puts each line in its shot, that a line's shot must hold only
its speaker (with two speakers in frame H3 guessed whose mouth moved), and that props drift between renders
unless described the same way each time. The writer gives most shots about four seconds, so 44 shots (the
default) make about three minutes; at about two minutes a render, that is about 90 minutes of GPU.
The prompt is built here in H3's six sections from the series' characters and style; the writer only says
what happens. Older episodes of fifteen-second scenes still render and assemble as they were. Each character has reference pictures (a full
figure and a face) and, once a voice is chosen, a voice clip, in data/cartoons/<series>/refs: they come
from the design stage, which the user approves on a sheet.

The engine (the speed test, 2026-11-07, one 5 s two-character scene): ComfyUI's H3 Ref2VA with the 4-step turbo
LoRA took 1.7 min, 20 steps 7.2 min, Wan2GP's FastH3 NVFP4 2.5 min. All three spoke the lines word for word;
the ComfyUI pair painted a storybook town that matches the characters, Wan2GP a semi-real one they sat on top
of, with a second of dead air at the cut. Turbo smears a fast wing, which a dialogue cartoon can live with.
CARTOON_ENGINE=wan2gp keeps the other.

Original characters only, never anyone else's: the inventor pair is in the spirit of a classic double act
(an eccentric and a wiser, wordless companion) with its own names, look and town.
"""
from __future__ import annotations

import json
import logging
import os
import difflib
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel, Field
from pydantic.json_schema import SkipJsonSchema

from newsroom import llm
from newsroom.config import CONFIG
from newsroom.models import SegmentType as T
from newsroom.schedule import Item as I, Show
from entertainment.cutout import at_seconds

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent / "data" / "cartoons"
WAN2GP = Path(os.environ.get("WAN2GP_DIR", "C:/pinokio/api/wan2gp.git/app"))
ENGINE_MODEL = os.environ.get("CARTOON_MODEL", "minimax_h3_fasth3_omni_nvfp4")   # Wan2GP's model, if chosen
ENGINE = os.environ.get("CARTOON_ENGINE", "comfy")           # "comfy" (H3 turbo), "wan2gp", or "cutout" (Blender)
COMFY_DIR = Path(os.environ.get("COMFY_DIR", "C:/stabilitymatrix/Data/Packages/ComfyUI"))
COMFY_API = os.environ.get("COMFY_API", "http://127.0.0.1:8188")
H3 = {"unet": "minimax_h3_ref2va_pruned_int8_convrot.safetensors",
      "turbo": "minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors",
      "clip": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",
      "vae": "minimax_h3_video_vae_int8_convrot.safetensors",
      "audio_vae": "minimax_h3_audio_vae_fp32.safetensors"}
TURBO_STEPS = 4
# The start still (the probes, 2026-11-08). Left to compose a shot from the refs, H3 drew two Gullys, a loose
# bucket and a broad-shouldered Biscuit, and cut to the plate or a face ref as extra shots. A still drawn first by
# Qwen-Image-Edit (about 12 s), approved on a sheet and given to H3 as its only picture, fixed all of it in one take.
QWEN = {"unet": "qwen_image_edit_2511_int8_convrot_learned_rounding.safetensors",
        "lora": "Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors",
        "clip": "qwen_2.5_vl_7b_fp8_scaled.safetensors",
        "vae": "qwen_image_vae.safetensors"}
# The dialogue (the user's idea, 2026-11-07, from the music videos): recorded first, one line at a time in the cast's
# voices, laid on the scene's timeline, and given to H3 as <Audio 1>, which it copies almost sample for sample and
# moves the mouths to. Every voice is the same in every scene, and no line is invented or garbled (H3 speaking for
# itself babbled for three seconds in the pilot's scene 2). "h3" lets H3 voice the lines from the clips instead.
DIALOGUE = os.environ.get("CARTOON_DIALOGUE", "recorded")
TRACK_SR = 44100
POSSESSIVE = {"He": "his", "She": "her", "They": "their", "It": "its"}
# The first line's start, quiet at the end, between lines. A gap over about a second and a half is a pause H3
# fills with moving mouths (the Zip-Chip pilot, 2026-11-08), so spare time beyond 1.2 s goes to the end.
LEAD_S, TAIL_S, GAP_S, MAX_GAP_S = 0.6, 0.8, 0.45, 1.2
# The bed under every scene's track (the copy probes, 2026-11-07): over silent gaps H3 made up speech of its own
# (0.39 match to the track); over a continuous bed it copied the track (0.90). So no scene's track is ever quiet:
# the series' score, sliced so it runs on across the cuts, and the place's ambience, under the lines (whose level
# is Pocket's, 0.085 RMS).
MUSIC_RMS, AMB_RMS = 0.022, 0.014
FPS = 24
SCENE_S = 15.0
MAX_LINES = 5
RESOLUTION = "1152x640"
TASK = "cartoon" if "cartoon" in CONFIG.llm.routes else "senior_editor"     # Sonnet, unless routed otherwise


@dataclass(frozen=True)
class Character:
    key: str                     # speaker id in the scripts, and the refs' file stem
    name: str
    looks: str                   # what H3 keeps: shape, colours, clothes, in the series' style
    voice: str                   # how they sound, for H3; "" = never speaks
    pronoun: str = "He"
    # False: a voice with no body, never in a picture (Wild Wexley's narrator, 2026-12-07). Their lines are
    # always heard off screen, over whoever is in the shot.
    seen: bool = True


@dataclass(frozen=True)
class Series:
    id: str
    title: str
    premise: str
    style: str                   # the medium, named for H3 ("hand-drawn 2D cartoon ...")
    music: str                   # the score under every scene
    cast: tuple[Character, ...]
    places: tuple[str, ...]      # where episodes happen, in Port Wexley
    tone: str = ""
    # The bed's level under the lines (score and ambience together), 1 = MUSIC_RMS and AMB_RMS. Wild Wexley's
    # strings and Rockpool's waltz are busier than Skirting Board's at the same loudness, and the user found the
    # speech too low under them (2026-12-07): 0.6 is about 4 dB down. Watching the animated pilots the same day
    # they asked for it lower again: 0.45, about 7 dB down.
    bed: float = 1.0

    def refs(self) -> Path:
        return ROOT / self.id / "refs"

    def plate(self, place: str) -> Path | None:
        """The place's plate (places/placeN.png, N its number in `places`): an empty painting of it, given to
        H3 so the chip shop is the same chip shop in every scene (the pilot built it three ways)."""
        if place not in self.places:
            return None
        path = ROOT / self.id / "places" / f"place{self.places.index(place) + 1}.png"
        return path if path.exists() else None

    def sound(self, name: str) -> Path | None:
        """A bed in sound/: score.wav (the series' underscore, one continuous piece) or ambN.wav (place N)."""
        path = ROOT / self.id / "sound" / name
        return path if path.exists() else None

    def sfx_path(self, what: str) -> Path:
        return ROOT / self.id / "sound" / "sfx" / (re.sub(r"[^a-z0-9]+", "-", what.lower()).strip("-")[:60] + ".wav")

    def sfx(self, what: str) -> Path | None:
        """A sound effect made before (sound/sfx/<what>.wav), shared by every episode of the series."""
        path = self.sfx_path(what)
        return path if path.exists() else None


STYLE = ("hand-drawn 2D cartoon animation in the style of a classic British children's television cartoon: clean "
         "bold outlines, flat warm colours, simple painted backgrounds of a small Cornish-looking fishing town")

SERIES: dict[str, Series] = {s.id: s for s in (
    Series(
        "gully", "GULLY AND BISCUIT",
        "Gully, a cheeky, greedy, endlessly confident herring gull, and Biscuit, the lifeboat station's ginger-and-"
        "white cat, who has seen it all and is not impressed, share Port Wexley's harbour. Every episode Gully has a "
        "scheme (usually for chips); Biscuit says very little and is usually right.",
        STYLE, "a light, bouncy cartoon score: pizzicato strings, a xylophone and a tin whistle, in a major key",
        (Character("gully", "Gully", "a big white-and-grey herring gull with a yellow beak with a red spot, pink legs and "
                   "bright, mischievous eyes", "a fast, chirpy, slightly squawky young male voice, always mid-scheme"),
         Character("biscuit", "Biscuit", "a plump ginger-and-white tabby cat with white fur on her chest and paws, an "
                   "ordinary four-legged cat, and heavy-lidded, unimpressed eyes",
                   "a slow, dry, low female voice with a West Country burr, few words", "She"),
         # The regulars (2026-11-07): the pilot's chip-shop man was a new man in every scene. Silent until cast;
         # both cast for the Missing Pasty (2026-12-07, Trethewey A, Dot B: refs/<key>_voice.wav).
         Character("trethewey", "Mr Trethewey", "a stout, cheerful man in his fifties who runs the chip shop: round "
                   "red cheeks, a red nose, a bushy brown moustache, a white paper hat, a white short-sleeved shirt and "
                   "a red-and-white striped apron", "a warm, proud, easily wounded middle-aged man's voice with a "
                   "Cornish accent"),
         Character("dot", "Dot Penrose", "the fishmonger, a brisk woman with short dark hair under a navy knitted "
                   "bobble hat, a navy jumper, a long dark green apron, yellow rubber gloves and white wellington boots",
                   "a brisk, plain-spoken woman's voice with a Cornish accent, used to calling across a market",
                   "She"),
         # Rockpool's hermit crab, on Gully's crabbing line in "Gully Catches His Own" (2026-12-08): the same
         # voice as in his own series (refs/wendell_voice.wav is a copy of Rockpool's).
         Character("wendell", "Wendell", "a small orange-red hermit crab with cream speckles in a whelk shell",
                   "a quick, anxious, house-proud young man's voice with a light Cornish accent")),
        ("the harbour wall at low tide", "the lifeboat station slipway", "the chip shop on the quay",
         "the fish market on Harrow Street", "the lighthouse at dusk", "the Saltby ferry's deck"),
        tone="gently slapstick, warm, never cruel; for children and the grown-ups watching with them",
    ),
    Series(
        "inventor", "MORWENNA AND BALLAST",
        "Morwenna Kitto, a cheerful, eccentric retired harbour engineer, builds contraptions in her shed on the quay to "
        "solve small problems in the most complicated way possible. Ballast, her tortoise, never speaks, moves very "
        "slowly and quietly saves the day.",
        STYLE, "a jaunty brass-band-flavoured cartoon score on a tuba, a cornet and a snare, in a major key",
        (Character("morwenna", "Morwenna Kitto", "a tall woman in her sixties with wild grey curls, round goggles pushed "
                   "up on her head, a bright yellow oilskin jacket worn open over faded blue denim dungarees with colourful "
                   "patches on the knees, and green wellington boots", "a warm, excitable older woman's voice "
                   "with a Cornish accent, talking fast when an idea strikes", "She"),
         Character("ballast", "Ballast", "a small brown tortoise with a shiny patterned shell and a calm, wise face",
                   "", "He")),
        ("Morwenna's shed on the quay, full of contraptions", "the harbour wall", "the allotments on the hill",
         "the town hall steps", "the beach at Saltby", "the Harrow Street market"),
        tone="cheerful, inventive slapstick with a kind heart; the contraption always half-works",
    ),
    # Written for the cut-out engine (the user's pick of six premises, 2026-11-14): everything at floor level, so
    # every backdrop is a skirting board inches away (no giants against far buildings), nothing ever on a table
    # (props are held or on the floor), and the spider lives on the rope the engine already draws. The household
    # is only ever heard. Not scheduled on Cartoon Time until it has episodes.
    Series(
        "skirting", "SKIRTING BOARD",
        "Tuppence, a brisk, hungry field mouse, lives behind the kitchen skirting board of a cottage on Chapel Row "
        "in Port Wexley. Every episode she needs one thing off the floor of the house. Mr Lofthouse, a gloomy, "
        "well-read house spider who hangs on his thread above her door, explains why it can't be done; it usually "
        "can, though never the way she planned. The family who live there are never seen, only heard: footsteps, a "
        "kettle, a voice from far above. Everything happens on the floor; nothing is ever up on a table.",
        "hand-drawn 2D cartoon animation in the style of a classic British children's television cartoon: clean "
        "bold outlines, flat warm colours, simple painted backgrounds of a cottage seen from a mouse's height: "
        "skirting boards, floorboards, a doormat, the bottoms of doors and table legs",
        "a light, tiptoeing cartoon score: pizzicato strings, a bassoon and a celesta, in a major key",
        (Character("tuppence", "Tuppence", "a small brown field mouse standing upright on her hind legs, with warm "
                   "brown fur, a cream belly and muzzle, big round pink-lined ears, bright black eyes and a small red "
                   "neckerchief with white spots", "a quick, bright, determined young woman's voice with a light "
                   "Cornish accent, always on her way somewhere", "She"),
         Character("lofthouse", "Mr Lofthouse", "a round, charcoal-grey house spider with a pale grey face, large "
                   "round eyes behind small round spectacles, bushy grey eyebrows and eight thin grey legs; he hangs "
                   "on a single silk thread", "a slow, deep, gloomy older man's voice, well-spoken with a faint West "
                   "Country burr, fond of long words", "He"),
         # The family's first spoken line, from far above (the Christmas episode, 2026-12-08). Heard, never seen;
         # voice A (DramaBox seed 7), the user's pick, refs/child_voice.wav.
         Character("child", "the child upstairs", "", "an excited little girl of about six with a light Cornish "
                   "accent, calling from upstairs", "She", seen=False)),
        ("the kitchen skirting by the dresser", "the hall doormat under the letterbox", "the back step by the cat flap",
         "under the kitchen table", "the pantry floor"),
        tone="gently comic and cosy, two small creatures in a big house; never cruel; for children and the "
             "grown-ups watching with them",
    ),
    # Series 3 and 4 (the user's picks, 2026-12-07), animated in papermotion (E:\programming\paper cartoons),
    # where the cast and places are drawn in code; bibles in data/cartoons/<id>/bible.md. At snail and crab
    # height, every set is near and flat, as with Skirting Board. Not scheduled until they have episodes.
    Series(
        "wexley", "WILD WEXLEY",
        "A hushed narrator is making a serious wildlife film about the common garden snail on the Port Wexley "
        "allotments. The snail she follows, Clement, keeps turning to the camera to put her right: every "
        "episode she announces something grand from the natural world, and his actual day is smaller and more "
        "particular. She can hear him, is flustered by it, and keeps trying to get back to her script. The "
        "allotment holders are only heard, and only their wellington boots are ever seen.",
        "paper cut-out animation of a British children's cartoon, seen from a snail's height: soil, lettuces, "
        "slates and flowerpots close up, the rest of the allotments soft and far behind",
        "an earnest pastoral wildlife-film score: solo oboe, harp and soft strings, in a major key",
        (Character("clement", "Clement", "a plump garden snail with a glossy honey-brown shell banded in dark "
                   "brown spirals, a small white 7 painted on the shell, a soft grey-olive freckled body and two "
                   "long eye stalks", "a mild, precise, slightly pompous middle-aged man's voice with a soft "
                   "Cornish accent; patient, faintly wounded"),
         Character("narrator", "The Narrator", "", "a hushed, warm, earnest older woman, a wildlife-film "
                   "whisper; reverent about everything, flustered when interrupted", "She", seen=False),
         # Norris the slug, the guest in "Territory" (2026-12-08): says he is Clement's cousin who lost his shell.
         Character("norris", "Norris", "a dark, glossy brown-black slug with a ridged mantle, pale freckles and his "
                   "own long eye stalks; no shell", "a cheerful, slightly shifty older man's voice with a Cornish "
                   "accent; a bit of a chancer, all charm")),
        ("under the flowerpot behind the shed", "the lettuce bed on plot 9", "the compost heap",
         "the broken-slate path", "the water butt and the greenhouse step"),
        tone="dry, gentle and cosy; the music and the narrator take it all completely seriously, which is the "
             "joke; never cruel, nothing gets eaten; for children and the grown-ups watching with them",
        bed=0.45,
    ),
    Series(
        "rockpool", "ROCKPOOL",
        "Wendell, an anxious, house-proud hermit crab, lives in a rockpool under Port Wexley's harbour wall. "
        "Every episode starts as the tide goes out and ends when it comes back over the pool; in between, "
        "something is wrong with his shell, and he tries the pool's possibilities one by one. Mabel, a limpet "
        "fixed to her rock who has not moved in forty years, tells him it will all be lovely, dear. It usually "
        "is, though not the way he planned. The children on the rocks are only heard.",
        "paper cut-out animation of a British children's cartoon: a rockpool seen side-on like a tank, rock "
        "walls, sand, floating weed and light shafts from the surface",
        "a light seaside waltz: concertina, double bass and glockenspiel, in a major key",
        (Character("wendell", "Wendell", "a small orange-red hermit crab with cream speckles, one claw bigger "
                   "than the other, short eye stalks with big round eyes, in whatever shell he is living in",
                   "a quick, anxious, house-proud young man's voice with a light Cornish accent"),
         Character("mabel", "Mabel", "a common limpet: a ridged grey-and-cream cone fixed to the rock, two small "
                   "kind eyes and a smile under the rim", "a slow, placid, contented old woman's voice with a "
                   "broad Cornish accent", "She"),
         # Guests in the episodes of 2026-12-08: Gully from Gully and Biscuit, seen only as a shadow and a beak
         # through the surface ("The Thimble"; refs/gully_voice.wav is a copy of his own series'), and Cordelia,
         # the anemone in the next pool over ("Next Pool Over").
         Character("gully", "Gully", "a big white-and-grey herring gull, seen from under the water: a huge shadow "
                   "on the surface and a yellow beak with a red spot", "a fast, chirpy, slightly squawky young male "
                   "voice, always mid-scheme"),
         Character("cordelia", "Cordelia", "a beadlet anemone: a glossy deep-red jelly dome with a ring of blue "
                   "beads and a crown of soft waving tentacles, long-lashed eyes", "a grand, plummy, slightly "
                   "condescending older woman's voice, cut-glass English; superior but never unkind", "She")),
        ("Wendell's corner under the overhang", "Mabel's rock", "the weed forest", "the pool's rim",
         "the crack to the next pool over"),
        tone="gently comic and cosy, a small house-proud creature in a big wet world; never cruel; for children "
             "and the grown-ups watching with them",
        bed=0.45,
    ),
)}

# Cartoon Time: an hour of films from the bank, a series in turn, a bumper between. Nothing is written live.
CARTOON_TIME = Show(
    "cartoons", "CARTOON TIME", "CARTOONS", (230, 90, 60),
    pattern=(T.bumper, I(T.film, brief="gully"), I(T.film, brief="inventor"), T.bumper),
    loop_from=1,
    target_s={T.bumper: 8.0, T.film: 120.0},
    cast=("kids",), lead="kids",
    station="Cartoon Time, on Port Wexley's second channel",
    tone="bright and silly",
    light=True, repeats_overnight=False,
)

# ------------------------------------------------------------------ the writer


class Shot(BaseModel):
    at: float = Field(ge=0, lt=SCENE_S, description="seconds into the scene this shot starts; the first is 0")
    action: str = Field(max_length=300, description="camera and framing, then what happens, in order")


class Said(BaseModel):
    who: str = Field(description="a character key from THE CAST")
    words: str = Field(max_length=160, description="one short line, as said")
    # Heard, not seen: a shout or an "Ouch!" from something happening out of shot (the user's idea for the
    # puppets, 2026-11-09: the action off-screen, a reaction on it). Recorded like any line; no mouth moves.
    offscreen: SkipJsonSchema[bool] = False


class Sfx(BaseModel):
    """A sound effect in a shot: what it is, in a few words (a cached Stable Audio take, sound/sfx/), and when,
    in seconds or against the lines ("line_end+0.2", "line2", "end-0.5"), and how loud against a close hit
    (every take is cut to one peak, so "an oven door shutting far above" came out as loud as a thump at
    the mouse's feet: about 0.4 for far off, 0.6 for in the next room, 1 close)."""
    what: str = Field(max_length=80)
    at: str = "0.5"
    level: float = Field(1.0, ge=0.1, le=1.5)


class Scene(BaseModel):
    """One H3 render. Episodes written from 2026-11-08 have one shot each (the writer's Beat); older ones, like
    the Zip-Chip pilot, two or three shots in fifteen seconds."""
    place: str = Field(max_length=120, description="one of THE PLACES, copied exactly")
    on_screen: list[str] = Field(default_factory=list, max_length=3,
                                 description="the keys of THE CAST who are seen in this scene")
    summary: str = Field(max_length=200, description="the scene in one sentence")
    shots: list[Shot] = Field(min_length=1, max_length=3)
    lines: list[Said] = Field(default_factory=list, max_length=MAX_LINES)
    sounds: str = Field(max_length=200, description="what we hear besides the lines: waves, gulls, a contraption")
    # How long the render runs: a one-shot scene is cut to its action, and stretched to fit its line (record()),
    # so nobody's mouth moves through a long silence (the scene-4 probes, 2026-11-08).
    seconds: SkipJsonSchema[float] = Field(default=SCENE_S, ge=3, le=SCENE_S)
    # The episode's props seen here, each described the same way in every render: left to H3, the probe's
    # rope was green, then striped, then brown from one shot to the next.
    props: SkipJsonSchema[list[str]] = Field(default_factory=list)
    # The start still's picture: one moment, each character once. Drawn from the action ("sets the cone down,
    # then turns back to his fryer"), Qwen drew both moments, and so two Mr Tretheweys (the Chip Lift's stills).
    first_frame: SkipJsonSchema[str] = ""
    sfx: SkipJsonSchema[list[Sfx]] = Field(default_factory=list)


def _start(ep: "Episode", i: int, folder: Path | None = None) -> float:
    """Seconds into the episode scene i starts (from 1): where its slice of the bed begins, so the score and the
    ambience run on across scenes of any length. A scene already recorded counts at its track's length (a line
    can stretch a shot past what the writer asked), any other at the length H3 renders for its `seconds`."""
    import soundfile as sf

    total = 0.0
    for k, s in enumerate(ep.scenes[: i - 1], start=1):
        track = folder / f"scene{k:02d}.dialogue.wav" if folder else None
        total += sf.info(track).duration if track and track.exists() else frames(s.seconds) / FPS
    return total


class Episode(BaseModel):
    title: str = Field(max_length=60)
    logline: str = Field(max_length=200)
    scenes: list[Scene] = Field(min_length=2, max_length=60)
    # An episode's own underscore in the series' sound/ folder, instead of score.wav: Skirting Board's
    # Christmas episode has a Christmas version of the score (score_xmas.wav, the user's pick, 2026-12-08).
    score: str = ""


class Prop(BaseModel):
    name: str = Field(max_length=40, description="what it is, short: 'the rope', 'the lifebuoy ring'")
    looks: str = Field(max_length=160, description="one fixed look, the same in every shot: colour, material, size")


class Beat(BaseModel):
    """One shot of the script, which becomes one render (a Scene with one shot)."""
    place: str = Field(max_length=120, description="one of THE PLACES, copied exactly")
    on_screen: list[str] = Field(default_factory=list, max_length=3, description="the keys of THE CAST seen")
    framing: str = Field(max_length=140, description="the camera first: wide / medium / close-up / low angle, on "
                                                     "whom, and what must be in frame")
    action: str = Field(max_length=220, description="the ONE thing that happens in this shot")
    first_frame: str = Field(default="", max_length=200, description="the shot's first frame as ONE still picture "
                                                                     "for an illustrator: where each character is, "
                                                                     "facing which way, doing what; no 'then'")
    props: list[str] = Field(default_factory=list, max_length=3, description="names from PROPS seen in this shot")
    line: Said | None = Field(default=None, description="at most one short line, said by the one speaker in shot")
    seconds: float = Field(default=4.0, ge=3, le=8, description="how long the shot runs; a line's shot is "
                                                                 "stretched to fit it")
    sounds: str = Field(max_length=160, description="what we hear besides the line: waves, a sizzle, a twang")


class Script(BaseModel):
    title: str = Field(max_length=60)
    logline: str = Field(max_length=200)
    props: list[Prop] = Field(default_factory=list, max_length=6, description="objects seen in more than one shot")
    shots: list[Beat] = Field(min_length=8, max_length=60)


_SYSTEM = """\
You write one episode of {title}, a cartoon on a small-town TV station's second channel, set in the
FICTIONAL fishing town of Port Wexley. {premise} Tone: {tone}.
Write it as about {n} SHOTS, cut together like a classic cartoon: each shot is one camera set-up, three to
eight seconds long, made as its own piece of animation. The episode has a beginning, a turn and a payoff,
and visual comedy that animation can show: things falling, flying, running, a contraption going wrong.
Original jokes only; no famous characters, catchphrases or brands.
- PLACE is one of THE PLACES copied exactly; say the time of day in the action instead.
- FRAMING comes first and decides the shot: wide, medium, close-up or a low or high angle, on whom, and
  what must be in frame ("close-up of Biscuit on the step, the knot above her"). A wide shot of a place
  always shows it from its usual view, so use one to arrive somewhere; play character business in medium
  shots and close-ups.
- ACTION is ONE thing that happens. A second beat ("then...") is the next shot.
- FIRST_FRAME is the shot's opening picture, drawn before it is animated: one frozen moment, framed as
  FRAMING says, with each character in it once, where they are, facing which way, doing what. Never two
  moments ("sets it down and turns away" draws him twice); the action plays out from this picture.
- LINE: at most one short line per shot (about ten words), said by a speaking character of THE CAST who is
  in the shot. A shot with a line shows its speaker, close or medium, and no other SPEAKING character: a
  conversation is cut shot by shot between them, each line its own shot, often with a silent reaction
  shot between. A character who never speaks acts, and that is often the joke. A voice THE CAST says is
  NEVER SEEN is the exception: its line plays over any shot, and it is never in ON_SCREEN.
- ON_SCREEN lists who is seen in the shot (at most three of THE CAST). Only THE CAST are characters: anyone
  else is an unnamed crowd far in the background, never featured, close up or acting.
- PROPS: every object seen in more than one shot, once, with one fixed look (colour, material, size); name
  it in each shot's PROPS where it is seen, and never describe it differently in the action. Give a size in
  plain words ("large", "knee-high"), never by another object: "the size of a suitcase" draws a suitcase.
- No written words anywhere: never ask for lettering on a sign, label, paper or plan.
Return ONLY JSON.
"""


def _episode(script: Script) -> Episode:
    """The script as renders: each shot a Scene of one shot, its framing first in the action, its props'
    fixed looks attached."""
    looks = {p.name.strip().lower(): f"{p.name.strip()}: {p.looks.strip().rstrip('.')}" for p in script.props}
    scenes = []
    for b in script.shots:
        action = f"{b.framing.strip().rstrip('.:')}: {b.action.strip()}"
        scenes.append(Scene(place=b.place, on_screen=b.on_screen, summary=b.action[:200],
                            shots=[Shot(at=0.0, action=action[:300])], lines=[b.line] if b.line else [],
                            sounds=b.sounds, seconds=b.seconds, first_frame=b.first_frame,
                            props=[looks[k] for k in (n.strip().lower() for n in b.props) if k in looks]))
    return Episode(title=script.title, logline=script.logline, scenes=scenes)


def write(series: Series, n: int = 44, idea: str = "") -> Episode:
    cast = "\n".join(f"  - {c.key}: {c.name}, " + (f"{c.looks}; " if c.seen else "NEVER SEEN, a voice heard over any "
                     "shot; ") + (f"speaks: {c.voice}" if c.voice else "NEVER SPEAKS") for c in series.cast)
    user = (f"THE CAST:\n{cast}\n\nTHE PLACES:\n" + "\n".join(f"  - {p}" for p in series.places)
            + (f"\n\nTHIS EPISODE'S IDEA: {idea}" if idea else "")
            + _done(series))
    script = llm.complete_json(TASK, Script, _SYSTEM.format(title=series.title, premise=series.premise,
                                                            tone=series.tone, n=n), user)
    talkers = {c.key for c in series.cast if c.voice}
    keys = [c.key for c in series.cast if c.seen]
    unseen = {c.key for c in series.cast if not c.seen}
    for k, b in enumerate(script.shots, start=1):
        if b.line and b.line.who not in talkers:  # a line for a silent character, or nobody, is dropped
            b.line = None
        if b.place not in series.places:         # a near miss is taken as the place it nearly is
            b.place = (difflib.get_close_matches(b.place, series.places, n=1, cutoff=0.0) or [b.place])[0]
        # The writer often leaves a silent shot's list empty and names the cast in the action instead, and
        # sometimes leaves out someone its framing puts in frame ("beak to nose with Mr Trethewey", the Chip
        # Lift's shot 29): left out, H3 draws a stranger. Whoever the framing names is seen.
        seen = (b.on_screen or _named(series, f"{b.framing} {b.action}")) + _named(series, b.framing)
        if b.line and b.line.who in unseen:      # a voice with no body is heard, never in the shot
            b.line.offscreen = True
        speaker = [b.line.who] if b.line and not b.line.offscreen else []
        b.on_screen = [c for c in dict.fromkeys(seen + speaker) if c in keys][:3]
        if speaker and (others := [c for c in b.on_screen if c in talkers and c != b.line.who]):
            # Not repaired: dropping them would drop their pictures, and H3 would draw a stranger. With two
            # speakers in shot H3 guesses whose mouth moves (probe 3 swapped them), so the review looks here.
            log.warning("cartoons: shot %d has %s on screen while %s speaks", k, ", ".join(others), b.line.who)
    return _episode(script)


def _done(series: Series) -> str:
    made = sorted((ROOT / series.id).glob("*/episode.json"))
    titles = [json.loads(p.read_text(encoding="utf-8"))["title"] for p in made][-12:]
    return ("\n\nEPISODES ALREADY MADE (a new story, not these):\n" + "\n".join(f"  - {t}" for t in titles)) if titles else ""


# ------------------------------------------------------------------ H3's prompt for a scene


@dataclass(frozen=True)
class Cue:
    at: float                    # seconds into the scene the line starts, in the recorded track
    who: str
    words: str


_TITLES = {"mr", "mrs", "ms", "miss", "dr"}
_INITIALS = {"OK", "TV", "UK", "DIY", "RNLI", "BBC"}       # read as letters; any other word in capitals is a shout


def _seen(series: Series, scene: Scene) -> list[Character]:
    """Who is on screen: the writer's list, else anyone named in the summary or shots; never more than four
    (with a plate, nine pictures in all). Nobody named is nobody: a close-up of a chip cone gets no cast (it
    used to get the series' lead, whom H3 would then have drawn into it)."""
    keys = {l.who for l in scene.lines if not l.offscreen}
    keys |= set(scene.on_screen) or set(_named(series, " ".join([scene.summary, *(s.action for s in scene.shots)])))
    return [c for c in series.cast if c.key in keys and c.seen][:4]


def _named(series: Series, text: str) -> list[str]:
    """The cast named in `text` by a word of their name that isn't a title, in cast order."""
    return [c.key for c in series.cast if any(re.search(rf"\b{re.escape(w)}\b", text, re.I)
                                              for w in c.name.split() if w.lower() not in _TITLES)]


def start_still(folder: Path, i: int) -> Path | None:
    """Scene i's approved start still, if it has one (sceneNN.start.png; turned-down takes are sceneNN.start.K.png)."""
    path = folder / f"scene{i:02d}.start.png"
    return path if path.exists() else None


def still_prompt(series: Series, scene: Scene) -> tuple[str, list[Path]]:
    """The start still's prompt for Qwen-Image-Edit, and its pictures: the place's plate, then the faces of up to
    two of the cast on screen (Qwen takes three pictures; a third character is described in words). Faces, not
    full figures: Qwen copied a full figure as drawn and drew the shot's pose too, two Mr Tretheweys or two Dots,
    whenever the pose differed (in the hatch, back turned); from the faces it drew one each, on model. The frame
    is the shot's opening moment, so H3 has the whole shot to play its action out."""
    present = _seen(series, scene)
    plate = series.plate(scene.place)
    pics: list[Path] = [plate] if plate else []
    who = []
    for c in present:
        face = series.refs() / f"{c.key}_face.png"
        if len(pics) < 3 and face.exists():
            pics.append(face)
            who.append(f"{c.name}, with exactly the face, colours and drawing of Picture {len(pics)}: {c.looks}")
        else:
            who.append(f"{c.name}: {c.looks}")
    medium = series.style.split(":")[0]
    text = [f"A single frame of {medium}"
            + (", drawn in exactly the style, outlines and flat colours of Picture 1. The setting is "
               f"{scene.place} in Port Wexley from Picture 1, seen from wherever the shot puts the camera."
               if plate else f". The setting is {scene.place} in Port Wexley, a small Cornish-looking fishing town."),
            f"The frame: {(scene.first_frame or scene.shots[0].action).rstrip('. ')}."]
    if who:
        # The Chip Lift's 37 stills drew five characters twice ("Mr Trethewey's back turned" became a second Mr
        # Trethewey), so the count is spelled out.
        text.append("In it: " + "; ".join(who) + ". Each character is drawn exactly once, and nobody else is in "
                    "the frame: " + ", ".join(f"one {c.name}" for c in present) + ", and no second of anyone, not "
                    "even seen from behind. Every mouth and beak is closed.")
    else:
        text.append("Nobody is in it: no people and no animals.")
    if scene.props:
        text.append("Props, drawn exactly so: " + "; ".join(p.rstrip(". ") for p in scene.props) + ".")
    # "Every sign is blank" drew blank boards on posts into close-ups that had no sign (the Chip Lift's stills).
    text.append("No text and no lettering anywhere, and no added signs, boards or notices.")
    return " ".join(text), pics


def prompt(series: Series, scene: Scene, cues: list[Cue] | None = None,
           bed: bool = False, start: Path | None = None) -> tuple[str, list[Path], list[Path]]:
    """The scene's H3 prompt in its six sections, and its reference pictures and voice clips in the order the
    prompt names them (<Picture N>, <Audio N>). Only the characters on screen are referenced, then the place's
    plate if it has one. With `cues` the sound is recorded (`bed`: the score and the place's ambience under
    it): the caller gives the track as <Audio 1>, and no voice clip is referenced. With a `start` still, it is
    the only picture: given the refs and the plate too, H3 cut to them as shots of their own (the probes)."""
    present = _seen(series, scene)
    pics: list[Path] = [start] if start else []
    voices: list[Path] = []
    defs, keep = [], []
    speakers = {c.key: f"S{i + 1}" for i, c in enumerate(c for c in present if c.voice)}
    for k, c in enumerate(present, start=1):
        if start:
            d = f"<Subject {k}> is {c.name}, {c.looks}, as drawn in <Picture 1>."
        else:
            pics += [series.refs() / f"{c.key}_full.png", series.refs() / f"{c.key}_face.png"]
            d = (f"<Subject {k}> is {c.name}, {c.looks}, from <Picture {len(pics) - 1}> (full figure) and "
                 f"<Picture {len(pics)}> (face).")
        if c.voice and cues is not None:
            d += f" {c.pronoun} speaks ({speakers[c.key]}) in {c.voice}; {POSSESSIVE.get(c.pronoun, 'their')} lines are heard in <Audio 1>."
        elif c.voice:
            clip = series.refs() / f"{c.key}_voice.wav"
            if clip.exists():
                voices.append(clip)
                d += f" {c.pronoun} speaks ({speakers[c.key]}) in {c.voice}, exactly the voice heard in <Audio {len(voices)}>."
            else:
                d += f" {c.pronoun} speaks ({speakers[c.key]}) in {c.voice}."
        else:
            d += f" {c.pronoun} never speaks."
        defs.append(d)
        keep.append(f"<Subject {k}> (appears in every shot): fully_preserved - keep {c.name}'s shape, colours and "
                    f"look in the {series.style.split(':')[0]}")
    shots = " ".join(f"[Shot {i + 1}] " + (f"At 00:{s.at:06.3f}, cut to " if i else "") + f"{s.action.rstrip('. ')}, at "
                     f"{scene.place}." for i, s in enumerate(scene.shots))
    said = " ".join(f"({speakers[l.who]}) <d>[English] {l.words}</d>" for l in scene.lines if l.who in speakers)
    kit = (" Props, drawn exactly the same in every shot: " + "; ".join(p.rstrip(". ") for p in scene.props) + "."
           if scene.props else "")
    plate = series.plate(scene.place)
    if start:
        setting = (f". The setting is {scene.place} in Port Wexley as seen in <Picture 1>. The shot is one "
                   f"continuous take that opens exactly on <Picture 1>, its first frame: the same camera, framing, "
                   f"positions, poses, sizes and drawing, with every character and prop drawn once, as there; the "
                   f"action carries on from it, with no cuts")
    elif plate:
        pics.append(plate)
        # "Retained exactly" also kept the plate's camera: a one-shot render never left its wide view, even for
        # "close on Biscuit" (the scene-4 probe, 2026-11-08). The plate gives the place; each shot gives the framing.
        setting = (f". The setting is {scene.place} in Port Wexley as seen in <Picture {len(pics)}>: its buildings, "
                   f"colours and drawing style, with nobody else in it; the light may change with the time of day. "
                   f"<Picture {len(pics)}> shows the place, not the camera: each shot is framed as its description "
                   f"says, closer in or from another angle, and a close shot shows only the part of the place behind "
                   f"its subject")
    else:
        setting = f". The reference images' background is not retained; the setting is {scene.place} in Port Wexley"
    music = f"non_diegetic_music: {series.music}."
    if cues is not None and not cues and bed:
        sound = (f"overall_soundscape: Everything heard is <Audio 1> reproduced exactly: {scene.sounds.rstrip('. ')}, "
                 f"and the score. Nobody speaks: no speech, no voices, no other sound.")
        music = "non_diegetic_music: the cartoon score heard in <Audio 1>, reproduced exactly."
    elif cues:
        # Plain quotes, never <d> tags: given a written line H3 voices it itself and leaves the recording
        # (the A/B's tea-cosy scene: the right words, its own timing, a 0.02 match to the track). Wan2GP's H3
        # handler says the same; the music videos quote their lyric the same way.
        names = {c.key: c.name.split()[0] for c in present}
        said = "; ".join(f'at 00:{q.at:06.3f} ({speakers[q.who]}) {names[q.who]} says "{q.words}"' for q in cues
                         if q.who in speakers)
        sound = (f"overall_soundscape: Everything heard is <Audio 1> reproduced exactly, in time with it: {said}. Each "
                 f"speaker is visibly speaking with natural lip movements synchronized to <Audio 1>; between the lines and "
                 f"after the last one every mouth and beak is closed and still. Under the "
                 f"dialogue, {scene.sounds.rstrip('. ')}, as heard in <Audio 1>. No other speech, no other sound.")
        if bed:
            music = "non_diegetic_music: the cartoon score heard in <Audio 1>, reproduced exactly."
    else:
        sound = f"overall_soundscape: {scene.sounds.rstrip('. ')}. " + (f"Dialogue: {said} Only the dialogue above." if said else
                                                           "Nobody speaks.")
    text = "\n".join([
        "subject_definitions: " + (" ".join(defs) or "No characters: the shot shows only the place and its props, "
                                                       "with nobody in it."),
        f"summary: [reference generation] {scene.summary}",
        "retention_analysis: " + (". ".join(keep) + setting if keep else setting.removeprefix(". ")) + ".",
        f"detailed_description: The target video is {series.style}, {scene.place}. {shots}{kit}",
        sound,
        music,
    ])
    return text, pics, voices


# ------------------------------------------------------------------ the recorded dialogue


def _speak(series: Series, who: str, words: str):
    """One line in a character's voice: Pocket TTS cloning their voice clip (CPU), as a float array at the TTS
    rate. The engine is this one function, so a GPU voice can take its place."""
    from newsroom import tts

    clip = series.refs() / f"{who}_voice.wav"
    if not clip.exists():
        raise FileNotFoundError(f"no voice for {who} yet: {clip.name} (the casting stage)")
    # A shouted word in capitals reads as letters: "The ferry is MOVING!" came out "emo-ving" (2026-11-08).
    # The exclamation mark carries the shout. Two letters too ("come to ME!", the Chip Lift script); only real
    # initials like "OK" or "TV" stay as they are.
    words = re.sub(r"\b[A-Z]{2,}\b", lambda m: m.group() if m.group() in _INITIALS else m.group().lower(), words)
    # Pocket can run on to its length limit, most often on a line that starts with very short sentences in
    # Mr Lofthouse's voice ("Peas. Then sprouts.", Skirting Board 2026-12-08). It gives the same take every
    # time, so the retry runs those short sentences into the next with a comma: the same words, a shorter pause.
    tries = (words, _soften(words)) if _soften(words) != words else (words,)
    for k, attempt in enumerate(tries):
        try:
            with tts._SYNTH_LOCK:
                return tts._pocket_speak(attempt, clip)
        except tts.RanOn:
            if k == len(tries) - 1:
                raise


def _soften(words: str) -> str:
    """A line with its sentences of three words or fewer ended by a comma instead of a full stop, so the voice
    engine runs them on: "It is gone. It sniffed the star." -> "It is gone, It sniffed the star." """
    parts = re.split(r"(?<=\.)\s+", words.strip())
    short = lambda k, s: (k < len(parts) - 1 and s.endswith(".") and len(s.split()) <= 3
                          and s.split()[-1] not in ("Mr.", "Mrs.", "Dr.", "St."))
    return " ".join(s[:-1] + "," if short(k, s) else s for k, s in enumerate(parts))


def _trim(a, sr: int):
    """A line without the silence the voice engine leaves either side (a 30 ms margin kept)."""
    import numpy as np

    loud = np.flatnonzero(np.abs(a) > 0.02 * (float(np.abs(a).max()) or 1.0))
    if not len(loud):
        return a
    m = int(0.03 * sr)
    return a[max(0, loud[0] - m): loud[-1] + m]


PAUSE_S = 0.6                                      # the longest silence kept inside one line


def _tighten(a, sr: int, most: float = PAUSE_S):
    """A line whose silences inside it are at most `most` seconds. Pocket cloning Skirting Board's slow, gloomy
    spider left 1.4 to 2.6 s of nothing at full stops ("Further, yes. I did say."), so two short lines ran past
    a shot's 15 s (2026-11-14). Silence is under 3% of the line's loudest, in 20 ms steps; each long run keeps
    its first and last `most / 2`, so the words either side still breathe."""
    import numpy as np

    h = max(1, int(0.02 * sr))
    n = len(a) // h
    if n < 3:
        return a
    loud = np.sqrt((a[: n * h].reshape(n, h) ** 2).mean(1))
    quiet = loud < 0.03 * (float(loud.max()) or 1.0)
    keep = int(most / 2 * sr)
    out, at, k = [], 0, 0
    while k < n:
        if not quiet[k]:
            k += 1
            continue
        j = k
        while j < n and quiet[j]:
            j += 1
        s, e = k * h, j * h
        if e - s > 2 * keep and k > 0 and j < n:     # inside the line, not at its ends
            out += [a[at: s + keep]]
            at = e - keep
        k = j
    out.append(a[at:])
    return np.concatenate(out)


def _bed(series: Series, scene: Scene, i: int, n: int, start: float | None = None, score: str = ""):
    """Scene i's bed, `n` samples of stereo at TRACK_SR: the score (the episode's own `score` file if it has
    one, else score.wav) from `start` seconds in (default (i - 1) scenes of this length), so the slices join up
    into one piece across the episode, and the place's ambience; None when the series has neither yet."""
    import numpy as np
    import soundfile as sf

    def level(path: Path, start: float, rms: float):
        a, sr = sf.read(path, dtype="float32", always_2d=True)
        if a.shape[1] == 1:
            a = np.repeat(a, 2, axis=1)
        if sr != TRACK_SR:
            x = np.arange(int(len(a) * TRACK_SR / sr)) * sr / TRACK_SR
            a = np.stack([np.interp(x, np.arange(len(a)), a[:, ch]) for ch in (0, 1)], axis=1).astype(np.float32)
        at = int(start * TRACK_SR) % max(1, len(a))
        out = np.take(a, np.arange(at, at + n), axis=0, mode="wrap")     # a short bed loops
        return out * (rms / (float(np.sqrt((a ** 2).mean())) or 1.0))

    total = n / TRACK_SR
    score = series.sound(score or "score.wav")
    place = series.sound(f"amb{series.places.index(scene.place) + 1}.wav") if scene.place in series.places else None
    if not score and not place:
        return None
    bed = np.zeros((n, 2), dtype=np.float32)
    if score:
        bed += level(score, (i - 1) * total if start is None else start, MUSIC_RMS)
    if place:
        # Runs on like the score: with a shot a render, a stretch per scene jumped at every cut.
        bed += level(place, (i * 7.3) % 20.0 if start is None else start, AMB_RMS)
    bed *= series.bed
    fade = min(n, int(0.005 * TRACK_SR))                                 # no click at either end of a scene
    bed[:fade] *= np.linspace(0, 1, fade)[:, None]
    bed[-fade:] *= np.linspace(1, 0, fade)[:, None]
    return bed


def record(series: Series, scene: Scene, folder: Path, i: int,
           start: float | None = None, score: str = "") -> tuple[Path, list[Cue]] | None:
    """Scene i's sound: each line recorded once (kept in sceneNN/lines, so a retake is one file deleted), laid
    on the scene's timeline with natural gaps, the spare time spread evenly between lines, over the series' bed
    (_bed), written as sceneNN.dialogue.wav (stereo, the scene's exact length: its `seconds`, or longer when
    its lines need it, which render() then follows). A scene nobody speaks in gets the bed alone (cues []).
    None when there is nothing to record: no lines and no bed."""
    import numpy as np
    import soundfile as sf
    from newsroom.config import CONFIG

    talkers = {c.key for c in series.cast if c.voice}
    lines = [l for l in scene.lines if l.who in talkers]
    total = frames(scene.seconds) / FPS
    if not lines:
        n = int(round(total * TRACK_SR))
        bed = _bed(series, scene, i, n, start, score)
        if bed is None and not scene.sfx:
            return None
        path = folder / f"scene{i:02d}.dialogue.wav"
        bed = _effects(series, scene, bed if bed is not None else np.zeros((n, 2), np.float32), [])
        sf.write(path, np.clip(bed, -1, 1), TRACK_SR)
        return path, []
    sr = CONFIG.tts.sample_rate
    store = folder / f"scene{i:02d}" / "lines"
    store.mkdir(parents=True, exist_ok=True)
    clips = []
    for k, l in enumerate(lines, start=1):
        wav = store / f"{k:02d}_{l.who}.wav"
        if not wav.exists():
            sf.write(wav, _tighten(_trim(_speak(series, l.who, l.words), sr), sr), sr)
        a, got = sf.read(wav, dtype="float32")
        clips.append(np.interp(np.arange(int(len(a) * TRACK_SR / got)) * got / TRACK_SR, np.arange(len(a)), a))
    speech = sum(len(c) for c in clips) / TRACK_SR
    total = max(total, frames_at_least(LEAD_S + speech + GAP_S * (len(clips) - 1) + TAIL_S) / FPS)
    n = int(round(total * TRACK_SR))
    bed = _bed(series, scene, i, n, start, score)
    spare = total - LEAD_S - TAIL_S - speech - GAP_S * (len(clips) - 1)
    if spare < 0:
        raise ValueError(f"scene {i}'s lines run {speech:.1f}s: too long for {total:.1f}s")
    gap = GAP_S + (min(MAX_GAP_S - GAP_S, spare / (len(clips) - 1)) if len(clips) > 1 else 0.0)
    lead = LEAD_S + min(0.9, max(0.0, spare - (gap - GAP_S) * (len(clips) - 1)) / 2)
    track = np.zeros(n, dtype=np.float32)
    cues, t = [], lead
    for l, c in zip(lines, clips):
        at = int(round(t * TRACK_SR))
        track[at: at + len(c)] += c[: len(track) - at]
        cues.append(Cue(round(t, 3), l.who, l.words))
        t += len(c) / TRACK_SR + gap
    path = folder / f"scene{i:02d}.dialogue.wav"
    mix = np.stack([track, track], axis=1) + (bed if bed is not None else 0.0)
    spans = [(c.at, c.at + len(clip) / TRACK_SR) for c, clip in zip(cues, clips)]
    mix = _effects(series, scene, mix, spans)
    sf.write(path, np.clip(mix, -1, 1), TRACK_SR)
    return path, cues


# The end card: the last scene's bed runs on under it and fades away, so a film doesn't stop dead at its last cut
# (the user, watching the Wexley and Rockpool pilots, 2026-12-07). It holds full for END_HOLD_S, then fades.
END_S, END_HOLD_S = 4.0, 0.6


def end_track(series: Series, ep: "Episode", folder: Path) -> Path | None:
    """The end card's sound as end.wav: the last scene's score and ambience carried on from exactly where its
    track stops (so the join is seamless), held briefly, then faded out over the card. None with no bed."""
    import numpy as np
    import soundfile as sf

    i = len(ep.scenes) + 1
    n = int(round(END_S * TRACK_SR))
    bed = _bed(series, ep.scenes[-1], i, n, _start(ep, i, folder), ep.score)
    if bed is None:
        return None
    t = np.arange(n) / TRACK_SR
    x = np.clip((t - END_HOLD_S) / (END_S - END_HOLD_S), 0.0, 1.0)
    bed *= (0.5 + 0.5 * np.cos(np.pi * x))[:, None]                    # an S-curve down to silence
    path = folder / "end.wav"
    sf.write(path, np.clip(bed, -1, 1), TRACK_SR)
    return path


SFX_PEAK = 0.4                     # an effect's peak, against Pocket's lines at about 0.085 RMS


def _effects(series: Series, scene: Scene, mix, spans: list[tuple[float, float]]):
    """The shot's sound effects laid on its track, each at its time; one not made yet is left out (logged):
    `sfx <ep>` makes them (Stable Audio, GPU) and records the shots again."""
    import numpy as np
    import soundfile as sf

    total = len(mix) / TRACK_SR
    for e in scene.sfx:
        path = series.sfx(e.what)
        if path is None:
            log.info("cartoons: no sound yet for %r", e.what)
            continue
        a, sr = sf.read(path, dtype="float32", always_2d=True)
        if a.shape[1] == 1:
            a = np.repeat(a, 2, axis=1)
        if sr != TRACK_SR:
            x = np.arange(int(len(a) * TRACK_SR / sr)) * sr / TRACK_SR
            a = np.stack([np.interp(x, np.arange(len(a)), a[:, ch]) for ch in (0, 1)], axis=1).astype(np.float32)
        a *= SFX_PEAK * e.level / (float(np.abs(a).max()) or 1.0)
        at = int(at_seconds(e.at, spans, total) * TRACK_SR)
        end = min(len(mix), at + len(a))
        mix[at:end] += a[: end - at]
    return mix


# ------------------------------------------------------------------ the steps


def plan(series_id: str, n: int = 44, idea: str = "", engine: str | None = None, remake: bool = False) -> Path:
    """Write an episode into a folder of its own: a title already planned gets -2, -3 (re-planning the Chip
    Lift for the puppets would otherwise have written over the H3 episode). Cut-out: written for the puppets,
    with each shot's stage and layout (entertainment/cutout/writer.py)."""
    series = SERIES[series_id]
    cut = (engine or ENGINE) == "cutout"
    if cut:
        from entertainment.cutout import kit as kitmod, writer as puppets

        ep, stages, props = puppets.write(series, kitmod.kits(ROOT / series_id), n, idea, remake)
    else:
        ep = write(series, n, idea)
    slug = re.sub(r"[^a-z0-9]+", "-", ep.title.lower()).strip("-")[:40]
    folder = ROOT / series_id / slug
    k = 1
    while (folder / "episode.json").exists():
        k += 1
        folder = ROOT / series_id / f"{slug}-{k}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "episode.json").write_text(ep.model_dump_json(indent=1), encoding="utf-8")
    if cut:
        puppets.save(folder, stages, props)
        puppets.relayout(folder)
        log.info("cartoons: %s, %d shots for the puppets, in %s", ep.title, len(ep.scenes), folder)
        return folder
    for i, scene in enumerate(ep.scenes, start=1):
        text, pics, voices = prompt(series, scene)
        (folder / f"scene{i:02d}.prompt.txt").write_text(text, encoding="utf-8")
    log.info("cartoons: %s, %d scenes, in %s", ep.title, len(ep.scenes), folder)
    return folder


def frames(seconds: float) -> int:
    """H3's frame counts are 17k+5 at 24 fps: the nearest to `seconds` (124 = 5 s, 362 = 15.08 s, the top)."""
    return max(22, min(362, round((seconds * FPS - 5) / 17) * 17 + 5))


def frames_at_least(seconds: float) -> int:
    """The shortest of H3's frame counts (17k+5) that lasts `seconds`, at most 362."""
    k = max(1, -(-(seconds * FPS - 5) // 17))
    return int(min(362, k * 17 + 5))


def settings(series: Series, scene: Scene, seed: int) -> dict:
    """One Wan2GP task (`wgp.py --process`): the model, the prompt, the references, the length.
    Voice clips go in audio_guide, audio_guide2, audio_guide3 with audio_prompt_type A / AB / ABD (Wan2GP's
    Ref2VA handler), in the prompt's <Audio N> order; 15 s in all, so two voices get 7.5 s each."""
    text, pics, voices = prompt(series, scene)
    missing = [p for p in pics if not p.exists()]
    if missing:
        raise FileNotFoundError(f"no reference pictures yet: {', '.join(p.name for p in missing)} (the design stage)")
    s = {"model_type": ENGINE_MODEL, "prompt": text, "image_refs": [str(p) for p in pics], "video_prompt_type": "I",
         "video_length": frames(scene.seconds), "resolution": RESOLUTION, "seed": seed}
    for key, clip in zip(("audio_guide", "audio_guide2", "audio_guide3"), voices):
        s[key] = str(clip)
    if voices:
        s["audio_prompt_type"] = "ABD"[:len(voices)]                 # A, AB, ABD (zip keeps three at most)
    return s


def comfy_graph(text: str, pics: list[str], voices: list[str], seed: int, length: int, prefix: str,
                steps: int = TURBO_STEPS) -> dict:
    """ComfyUI's H3 Ref2VA template (as the h3-reference-video skill builds it): int8 UNET, the turbo LoRA when
    steps is 4, res_multistep / simple, BasicGuider. `pics` and `voices` are names in ComfyUI's input folder, in
    the prompt's <Picture N> / <Audio N> order."""
    w, h = (int(x) for x in RESOLUTION.split("x"))
    model = ["1", 0]
    g = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": H3["unet"], "weight_dtype": "default"}},
        "3": {"class_type": "CLIPLoader", "inputs": {"clip_name": H3["clip"], "type": "minimax", "device": "default"}},
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": H3["vae"]}},
        "5": {"class_type": "VAELoader", "inputs": {"vae_name": H3["audio_vae"]}},
        "9": {"class_type": "MiniMaxH3ReferenceToVideo", "inputs": {
            "clip": ["3", 0], "vae": ["4", 0], "audio_vae": ["5", 0], "prompt": text, "width": w, "height": h,
            "length": length, "ref_image_size": "match"}},
        "10": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "11": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "res_multistep"}},
        "15": {"class_type": "VAEDecode", "inputs": {"samples": ["14", 0], "vae": ["4", 0]}},
        "16": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["14", 0], "vae": ["5", 0]}},
        "17": {"class_type": "CreateVideo", "inputs": {"images": ["15", 0], "audio": ["16", 0], "fps": float(FPS)}},
        "18": {"class_type": "SaveVideo", "inputs": {"video": ["17", 0], "filename_prefix": f"cartoons/{prefix}",
                                                       "format": "auto", "format.codec": "auto"}},
    }
    for i, name in enumerate(pics):
        g[str(100 + i)] = {"class_type": "LoadImage", "inputs": {"image": name}}
        g["9"]["inputs"][f"ref_images.ref_image_{i}"] = [str(100 + i), 0]
    for i, name in enumerate(voices):
        g[str(200 + i)] = {"class_type": "LoadAudio", "inputs": {"audio": name}}
        g["9"]["inputs"][f"ref_audios.ref_audio_{i}"] = [str(200 + i), 0]
    if steps == TURBO_STEPS:
        g["2"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": model, "lora_name": H3["turbo"],
                                                                 "strength_model": 1.0}}
        model = ["2", 0]
    g["12"] = {"class_type": "BasicScheduler", "inputs": {"model": model, "scheduler": "simple", "steps": steps,
                                                          "denoise": 1.0}}
    g["13"] = {"class_type": "BasicGuider", "inputs": {"model": model, "conditioning": ["9", 0]}}
    g["14"] = {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["10", 0], "guider": ["13", 0],
                                                                 "sampler": ["11", 0], "sigmas": ["12", 0],
                                                                 "latent_image": ["9", 1]}}
    return g


def still_graph(text: str, pics: list[str], seed: int, prefix: str) -> dict:
    """Qwen-Image-Edit 2511 with the 4-step Lightning LoRA (the backdrops' recipe), the pictures as its image1-3,
    drawn fresh at the renders' size (an empty latent: the plate gives the place, not the camera)."""
    w, h = (int(x) for x in RESOLUTION.split("x"))
    g = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": QWEN["unet"], "weight_dtype": "default"}},
        "2": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": QWEN["lora"],
                                                              "strength_model": 1.0}},
        "3": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["2", 0], "shift": 3.0}},
        "4": {"class_type": "CLIPLoader", "inputs": {"clip_name": QWEN["clip"], "type": "qwen_image",
                                                     "device": "default"}},
        "5": {"class_type": "VAELoader", "inputs": {"vae_name": QWEN["vae"]}},
        "6": {"class_type": "TextEncodeQwenImageEditPlus", "inputs": {"clip": ["4", 0], "prompt": text,
                                                                      "vae": ["5", 0]}},
        "7": {"class_type": "TextEncodeQwenImageEditPlus", "inputs": {"clip": ["4", 0], "prompt": "",
                                                                      "vae": ["5", 0]}},
        "8": {"class_type": "EmptySD3LatentImage", "inputs": {"width": w, "height": h, "batch_size": 1}},
        "9": {"class_type": "KSampler", "inputs": {"model": ["3", 0], "positive": ["6", 0], "negative": ["7", 0],
                                                   "latent_image": ["8", 0], "seed": seed, "steps": 4, "cfg": 1.0,
                                                   "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}},
        "10": {"class_type": "VAEDecode", "inputs": {"samples": ["9", 0], "vae": ["5", 0]}},
        "11": {"class_type": "SaveImage", "inputs": {"images": ["10", 0], "filename_prefix": f"cartoons/{prefix}"}},
    }
    for k, name in enumerate(pics[:3], start=1):
        g[str(20 + k)] = {"class_type": "LoadImage", "inputs": {"image": name}}
        g["6"]["inputs"][f"image{k}"] = g["7"]["inputs"][f"image{k}"] = [str(20 + k), 0]
    return g


class _Frames(BaseModel):
    frames: list[str]


_FRAMES = """\
You prepare a cartoon's shots for its illustrator, who draws each shot's FIRST FRAME as one still picture before
it is animated. For each numbered shot write that picture in one sentence (at most 200 characters): framed as
the shot's framing says, with each character in it once, where they are, facing which way, doing what. It is one
frozen moment at the very start of the shot, before its action happens: never two moments, never "then", never a
character in two places ("sets it down and turns away" draws him twice). A character seen from behind is still
the same one character. Name only the characters the shot lists. Return ONLY JSON: {"frames": [one per shot,
in order]}.
"""


def first_frames(series: Series, ep: Episode) -> int:
    """Fill in the first frame of every one-shot scene that has none (episodes written before the field): one
    call to the writer's model for the lot. Returns how many were filled."""
    todo = [s for s in ep.scenes if len(s.shots) == 1 and not s.first_frame]
    if not todo:
        return 0
    names = {c.key: c.name for c in series.cast}
    user = "\n".join(f"{k}. at {s.place}; on screen: {', '.join(names.get(c.key, c.key) for c in _seen(series, s)) or 'nobody'}"
                     f"; {s.shots[0].action}" for k, s in enumerate(todo, start=1))
    reply = llm.complete_json(TASK, _Frames, _FRAMES, user)
    if len(reply.frames) != len(todo):
        raise ValueError(f"asked for {len(todo)} first frames, got {len(reply.frames)}")
    for s, f in zip(todo, reply.frames):
        s.first_frame = f.strip()[:200]
    return len(todo)


def stills(folder: Path, redo: tuple[int, ...] = (), dry_run: bool = False,
           engine: str | None = None) -> Path | None:
    """A start still for every one-shot scene without one, and a new take of each scene in `redo` (the old take
    kept as sceneNN.start.K.png, each take on its own seed), then the sheet for the user. GPU: only when the
    user says. A still newer than its scene's video makes `render` take that scene again. Cut-out: frame 1 of
    every laid-out shot, drawn by Blender from its layout (no GPU, seconds)."""
    import shutil
    import time

    if (engine or ENGINE) == "cutout":
        from entertainment.cutout import engine as cutout

        if not dry_run:
            cutout.stills(folder)
        return sheet(folder)

    series = SERIES[folder.parent.name]
    ep = Episode.model_validate_json((folder / "episode.json").read_text(encoding="utf-8"))
    if first_frames(series, ep):                         # an episode written before the field
        (folder / "episode.json").write_text(ep.model_dump_json(indent=1), encoding="utf-8")
    jobs: list[tuple[int, str]] = []
    for i, scene in enumerate(ep.scenes, start=1):
        if len(scene.shots) != 1:                        # an old three-shot scene keeps its cuts
            continue
        path = folder / f"scene{i:02d}.start.png"
        if i in redo and path.exists():
            path.rename(folder / f"scene{i:02d}.start.{len(list(folder.glob(f'scene{i:02d}.start.*.png'))) + 1}.png")
        if path.exists():
            continue
        text, pics = still_prompt(series, scene)
        (folder / f"scene{i:02d}.still.txt").write_text(text, encoding="utf-8")
        if dry_run:
            continue
        take = len(list(folder.glob(f"scene{i:02d}.start.*.png")))
        g = still_graph(text, [_to_comfy(series, p) for p in pics], seed=1000 + i + 100 * take,
                        prefix=f"{series.id}_{folder.name}_scene{i:02d}_start")
        r = _comfy("/prompt", {"prompt": g, "client_id": "cartoons"})
        if r.get("node_errors"):
            raise RuntimeError(f"ComfyUI refused still {i}: {json.dumps(r['node_errors'])[:1500]}")
        jobs.append((i, r["prompt_id"]))
    for i, pid in jobs:
        while not (h := _comfy(f"/history/{pid}").get(pid)):
            time.sleep(3)
        if h["status"].get("status_str") != "success":
            raise RuntimeError(f"still {i} failed on ComfyUI: {json.dumps(h['status'].get('messages', [])[-1:])[:1500]}")
        for o in h["outputs"].values():
            for f in o.get("images", []):
                if f.get("type") == "output":
                    shutil.copy2(COMFY_DIR / "output" / f["subfolder"] / f["filename"], folder / f"scene{i:02d}.start.png")
        log.info("cartoons: still %d drawn", i)
    if jobs:
        _comfy("/free", {"unload_models": True, "free_memory": True})    # the card is H3's next
    return sheet(folder)


def sheet(folder: Path, cols: int = 4) -> Path | None:
    """Every start still on one page, numbered by shot (with "line" where the shot has one), for approval."""
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    import pygame

    ep = Episode.model_validate_json((folder / "episode.json").read_text(encoding="utf-8"))
    shown = [(i, p) for i in range(1, len(ep.scenes) + 1) if (p := start_still(folder, i))]
    if not shown:
        return None
    pygame.font.init()
    w, h = 384, 213
    page = pygame.Surface((cols * w, -(-len(shown) // cols) * h))
    font = pygame.font.SysFont("arial", 22, bold=True)
    for k, (i, p) in enumerate(shown):
        x, y = k % cols * w, k // cols * h
        page.blit(pygame.transform.smoothscale(pygame.image.load(str(p)), (w, h)), (x, y))
        page.blit(font.render(f" {i}{'  line' if ep.scenes[i - 1].lines else ''} ", True, (255, 225, 0), (0, 0, 0)),
                  (x, y))
    out = folder / "stills.png"
    pygame.image.save(page, str(out))
    return out


def _comfy(path: str, body: dict | None = None) -> dict:
    import urllib.request

    req = urllib.request.Request(COMFY_API + path, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
    return json.loads(raw) if raw else {}


def _to_comfy(series: Series, path: Path, as_name: str | None = None) -> str:
    """A reference into ComfyUI's input folder, under a name that says whose it is (copied when changed)."""
    import shutil

    name = f"cartoon_{series.id}_{as_name or path.name}"
    dst = COMFY_DIR / "input" / name
    if not dst.exists() or dst.stat().st_mtime < path.stat().st_mtime or dst.stat().st_size != path.stat().st_size:
        shutil.copy2(path, dst)
    return name


def _rendered(folder: Path, i: int) -> Path | None:
    """The scene's newest video, whichever engine made it (by name, H3's takes sorted after cutout.mp4)."""
    return max((folder / f"scene{i:02d}").glob("*.mp4"), key=lambda p: p.stat().st_mtime, default=None)


def render(folder: Path, dry_run: bool = False, engine: str | None = None) -> list[Path]:
    """Every scene not yet rendered (GPU: only when the user says). ComfyUI: the whole episode is queued at once
    (its queue runs in order), then each scene is collected as it finishes; a scene with a video is kept, so a
    stopped night resumes. Wan2GP: one headless run each. Cut-out: every laid-out shot whose video is missing
    or stale, in Blender (entertainment/cutout)."""
    if (engine or ENGINE) == "cutout":
        from entertainment.cutout import engine as cutout

        return [] if dry_run else cutout.render(folder)
    if (engine or ENGINE) == "comfy":
        return _render_comfy(folder, dry_run)
    series = SERIES[folder.parent.name]
    ep = Episode.model_validate_json((folder / "episode.json").read_text(encoding="utf-8"))
    out = []
    for i, scene in enumerate(ep.scenes, start=1):
        task = folder / f"scene{i:02d}.wan2gp.json"
        task.write_text(json.dumps(settings(series, scene, seed=1000 + i), indent=1), encoding="utf-8")
        cmd = [str(WAN2GP / "env" / "Scripts" / "python.exe"), "wgp.py", "--process", str(task),
               "--output-dir", str(folder / f"scene{i:02d}")] + (["--dry-run"] if dry_run else [])
        log.info("cartoons: scene %d of %d on Wan2GP%s", i, len(ep.scenes), " (dry run)" if dry_run else "")
        subprocess.run(cmd, cwd=WAN2GP, check=True)
        out += sorted((folder / f"scene{i:02d}").glob("*.mp4"))[-1:]
    return out


def _render_comfy(folder: Path, dry_run: bool) -> list[Path]:
    import shutil
    import time

    series = SERIES[folder.parent.name]
    ep = Episode.model_validate_json((folder / "episode.json").read_text(encoding="utf-8"))
    jobs: list[tuple[int, str]] = []
    for i, scene in enumerate(ep.scenes, start=1):
        start = start_still(folder, i)
        done = _rendered(folder, i)
        if done and not (start and start.stat().st_mtime > done.stat().st_mtime):
            log.info("cartoons: scene %d already rendered", i)
            continue                                     # a still newer than the video is a retake
        rec = record(series, scene, folder, i, _start(ep, i, folder), ep.score) if DIALOGUE == "recorded" else None
        length = frames(scene.seconds)
        if rec:                                          # the track's length, which a line may have stretched
            import soundfile as sf
            length = round(sf.info(rec[0]).duration * FPS)
        text, pics, voices = prompt(series, scene, rec[1] if rec else None,
                                    bed=_bed(series, scene, i, 1) is not None, start=start)
        missing = [p for p in pics if not p.exists()]
        if missing:
            raise FileNotFoundError(f"no reference pictures yet: {', '.join(p.name for p in missing)} (the design stage)")
        names = [p.name if dry_run else _to_comfy(series, p, f"{folder.name}_{p.name}" if p == start else None)
                 for p in pics]
        audio = [v.name if dry_run else _to_comfy(series, v) for v in voices]
        if rec:                                          # the recorded dialogue is <Audio 1>, the only audio
            audio = [rec[0].name if dry_run else _to_comfy(series, rec[0], f"{folder.name}_{rec[0].name}")]
        graph = comfy_graph(text, names, audio, seed=1000 + i, length=length,
                            prefix=f"{series.id}_{folder.name}_scene{i:02d}")
        (folder / f"scene{i:02d}.comfy.json").write_text(json.dumps(graph, indent=1), encoding="utf-8")
        if dry_run:
            continue
        r = _comfy("/prompt", {"prompt": graph, "client_id": "cartoons"})
        if r.get("node_errors"):
            raise RuntimeError(f"ComfyUI refused scene {i}: {json.dumps(r['node_errors'])[:1500]}")
        jobs.append((i, r["prompt_id"]))
        log.info("cartoons: scene %d of %d queued on ComfyUI", i, len(ep.scenes))
    for i, pid in jobs:
        t0 = time.monotonic()
        while not (h := _comfy(f"/history/{pid}").get(pid)):
            time.sleep(20)
        if h["status"].get("status_str") != "success":
            raise RuntimeError(f"scene {i} failed on ComfyUI: {json.dumps(h['status'].get('messages', [])[-1:])[:1500]}")
        out = folder / f"scene{i:02d}"
        out.mkdir(exist_ok=True)
        for o in h["outputs"].values():
            for f in o.get("images", []):
                if f.get("type") == "output":
                    shutil.copy2(COMFY_DIR / "output" / f["subfolder"] / f["filename"], out / f["filename"])
        log.info("cartoons: scene %d rendered (%.1f min since the last)", i, (time.monotonic() - t0) / 60)
    return [p for i in range(1, len(ep.scenes) + 1) if (p := _rendered(folder, i))]


# The end card's line under the series' name: the company that makes them (WTV runs both channels), so the card
# is right on Channel 7, Channel 8 and YouTube alike (the user's wording, 2026-12-07; it said "on channel seven").
END_LINE = "by Wexley Television"


def cards(series: Series, ep: "Episode", folder: Path) -> tuple[Path, Path]:
    """The episode's title card (series and episode) and end card (series and END_LINE), as title.png and end.png."""
    return (_card([series.title, ep.title], folder / "title.png"),
            _card([series.title, END_LINE], folder / "end.png"))


def _card(text: list[str], path: Path, size=(1152, 640)) -> Path:
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    import pygame

    pygame.font.init()
    s = pygame.Surface(size)
    s.fill((30, 60, 90))
    big, small = pygame.font.SysFont("arial", 72, bold=True), pygame.font.SysFont("arial", 34)
    for k, line in enumerate(text):
        f = big if k == 0 else small
        img = f.render(line, True, (250, 240, 200))
        s.blit(img, img.get_rect(center=(size[0] // 2, size[1] // 2 - 40 + k * 70)))
    pygame.image.save(s, str(path))
    return path


def assemble(folder: Path, draft: bool = False) -> Path:
    """The title card, every scene in order, the end card: one film, at the scenes' size, 24 fps. With `draft`,
    the draft (draft.mp4) is made before any video (the user's idea, 2026-11-08): each shot is its start still
    held for its recorded track, so the cut, the timing and the lines can be judged for nothing."""
    series = SERIES[folder.parent.name]
    ep = Episode.model_validate_json((folder / "episode.json").read_text(encoding="utf-8"))
    n = len(ep.scenes)
    if draft:
        clips = [start_still(folder, i) for i in range(1, n + 1)]
        if missing := [i for i, c in enumerate(clips, start=1) if c is None]:
            raise FileNotFoundError(f"no start still yet for shots {missing} (run stills)")
    else:
        clips = [_rendered(folder, i) for i in range(1, n + 1)]
        if missing := [i for i, c in enumerate(clips, start=1) if c is None]:
            raise FileNotFoundError(f"no video yet for shots {missing} (run render)")
    title, end = cards(series, ep, folder)
    tail = end_track(series, ep, folder)
    w, h = (int(x) for x in RESOLUTION.split("x"))
    args, parts, i = [], [], 0          # i: the next input's index (a card is two inputs, a scene one)
    for k, (src, still) in enumerate([(title, True), *((c, False) for c in clips), (end, True)]):
        if still or draft:
            track = folder / f"scene{k:02d}.dialogue.wav"
            if still:
                hold = END_S if src == end and tail else 3.0
            elif track.exists():
                import soundfile as sf
                hold = sf.info(str(track)).duration
            else:
                hold = frames(ep.scenes[k - 1].seconds) / FPS
            args += ["-loop", "1", "-t", f"{hold:.3f}", "-i", str(src)]
            args += (["-i", str(track)] if not still and track.exists() else
                     ["-i", str(tail)] if src == end and tail else
                     ["-f", "lavfi", "-t", f"{hold:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"])
            v, a, i = i, i + 1, i + 2
        elif (track := folder / f"scene{k:02d}.dialogue.wav").exists():   # our sound, not H3's copy of it
            args += ["-i", str(src), "-i", str(track)]
            v, a, i = i, i + 1, i + 2
        else:
            args += ["-i", str(src)]
            v, a, i = i, i, i + 1
        parts.append(f"[{v}:v]scale={w}:{h},fps={FPS},setsar=1[v{k}];[{a}:a]aresample=44100,"
                     f"aformat=channel_layouts=stereo[a{k}]")
    n = len(parts)
    graph = ";".join(parts) + ";" + "".join(f"[v{k}][a{k}]" for k in range(n)) + f"concat=n={n}:v=1:a=1[v][a]"
    film = folder / ("draft.mp4" if draft else "episode.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args, "-filter_complex", graph, "-map", "[v]",
                    "-map", "[a]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(film)], check=True)
    return film


def ingest(folder: Path):
    from newsroom import bank

    ep = Episode.model_validate_json((folder / "episode.json").read_text(encoding="utf-8"))
    return bank.ingest(folder / "episode.mp4", "cartoons", folder.parent.name, ep.title)


def _cli() -> int:
    import argparse

    p = argparse.ArgumentParser(prog="python -m entertainment.cartoons")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("plan")
    a.add_argument("--series", choices=sorted(SERIES), required=True)
    a.add_argument("--shots", type=int, default=44, help="about how many shots (one render each)")
    a.add_argument("--idea", default="")
    a.add_argument("--engine", choices=("comfy", "wan2gp", "cutout"), default=None)
    a.add_argument("--remake", action="store_true", help="retell an episode made before (the idea says which)")
    pr = sub.add_parser("props", help="draw the kit of every prop a cut-out episode names (GPU), then restage")
    pr.add_argument("folder", type=Path)
    rs = sub.add_parser("restage", help="stage a cut-out episode's shots again (the talk and its sound are kept)")
    rs.add_argument("folder", type=Path)
    lk = sub.add_parser("look", help="play a few frames of each cut-out shot and say what looks wrong against "
                                     "its script (Blender, and the model); changes nothing without --fix")
    lk.add_argument("folder", type=Path)
    lk.add_argument("--fix", action="store_true", help="send each faulty shot back to the stager once; a new "
                                                       "staging is kept only if it then shows fewer faults")
    lk.add_argument("--shots", type=int, nargs="*", default=[], help="only these shots")
    fx = sub.add_parser("sfx", help="make the episode's sound effects (Stable Audio, GPU) and record its shots again")
    fx.add_argument("folder", type=Path)
    fx.add_argument("--url", default="http://127.0.0.1:7860")
    fx.add_argument("--tidy", action="store_true", help="cut the effects made before to their moment too")
    for cmd in ("stills", "draft", "render", "assemble", "ingest"):
        b = sub.add_parser(cmd)
        b.add_argument("folder", type=Path)
        if cmd in ("stills", "render"):
            b.add_argument("--dry-run", action="store_true")
            b.add_argument("--engine", choices=("comfy", "wan2gp", "cutout"), default=None)
        if cmd == "stills":
            b.add_argument("--redo", type=int, nargs="+", default=[], help="shot numbers to draw again")
    k = sub.add_parser("kit", help="a puppet's variants (Qwen, GPU) and its paper pieces")
    k.add_argument("series", choices=sorted(SERIES))
    k.add_argument("who")
    k.add_argument("--draw", action="store_true", help="draw the variants not yet drawn (GPU)")
    k.add_argument("--redo", nargs="+", default=[], help="variants to draw again")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if args.cmd == "plan":
        print(plan(args.series, args.shots, args.idea, args.engine, args.remake))
    elif args.cmd == "sfx":
        from entertainment import sfx

        for path in sfx.make(args.folder.resolve(), args.url, args.tidy):
            print(path)
    elif args.cmd == "props":
        from entertainment.cutout import kit as puppets, writer

        for path in puppets.props(args.folder.resolve()):
            print(path)
        print(writer.relayout(args.folder.resolve()), "shots restaged")
    elif args.cmd == "restage":
        from entertainment.cutout import writer

        print(writer.restage(args.folder.resolve()), "shots restaged")
    elif args.cmd == "look":
        from entertainment.cutout import writer

        report = writer.look(args.folder.resolve(), args.fix, tuple(args.shots))
        for i, r in sorted(report.items()):
            if not r["looked"]:
                print(f"shot {i}: NOT LOOKED AT ({r.get('why', 'no answer')})")
            for f in r["faults"]:
                print(f"shot {i}: {f}")
            if r.get("mended"):
                print(f"shot {i}: -> {r['mended']}")
                for f in r.get("left", []):
                    print(f"shot {i}:    still: {f}")
        seen = [r for r in report.values() if r["looked"]]
        print(f"{len(seen)} of {len(report)} shots looked at, {sum(1 for r in seen if r['faults'])} with faults; "
              f"report: {args.folder.resolve() / 'look' / 'report.json'}")
    elif args.cmd == "kit":
        from entertainment.cutout import kit as puppets

        if args.draw or args.redo:
            puppets.draw(ROOT / args.series, args.who, tuple(args.redo))
        print(len(puppets.build(ROOT / args.series, args.who)), "pieces; sheet:",
              ROOT / args.series / "puppets" / args.who / "sheet.png")
    elif args.cmd == "stills":
        print(stills(args.folder, tuple(args.redo), args.dry_run, args.engine))
    elif args.cmd == "render":
        print(render(args.folder, args.dry_run, args.engine))
    elif args.cmd == "draft":
        print(assemble(args.folder, draft=True))
    elif args.cmd == "assemble":
        print(assemble(args.folder))
    else:
        print(ingest(args.folder))
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
