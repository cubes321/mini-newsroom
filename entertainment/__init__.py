"""Channel 8, Port Wexley's second channel: entertainment, sharing the town, its world.json and its people with
Channel 7 (docs/ENGINE.md); both are WTV's, Wexley Television's (the user named them, 2026-11-13).
`python -m newsroom --channel entertainment` puts it out instead.

The engine is newsroom/'s; this package brings the channel's own day and shows and plugs them in
through the engine's registries (writers.SHOW_SYSTEMS and the hooks beside it, workers.IDLE_JOBS,
scenes.SHOW_SETS, player.SEATS), so newsroom/ never imports it. The evening is The Kettle's On at 19:00
(kettle.py) and Wexley Wits at 20:00 (wits.py, quiz.py); then the closedown: the announcer's goodnight once and
the test card until seven the next evening, as small channels did, with no repeats and no SEVENTEXT
(those are Channel 7's). New shows take hours from it as they are built. Agreed with the user 2026-11-13:
the soap, Marina Row (soap.py, marina_row.py), at 20:20 after Wits; Cartoon Time was to come back at 18:30 once the
bank had films, but good cartoons are hard to render, and The Slipway, the teen magazine (slipway.py), has the half
hour since 2026-11-19 (the user), and High Water, the gameshow (highwater.py, highwater_show.py), the half hour
before it. Open Mic at the Harbour Lights, the stand-up (openmic.py; the user, 2026-12-14), from
22:30 to the closedown at 23:00. Tideline, the wildlife series (wildlife.py; docs/FACTUAL.md,
planned with the user 2026-11-14), at 20:40, in turn with The Coast Road, the travelogue (travelogue.py), through
schedule.ROTATIONS. The TV movie, from 21:00 to 22:30 (movie_night.py; the user, 2026-11-23): a film from the bank,
written and voiced ahead, with The Late News after a short one (late_news.py, 2026-11-24); then the closedown, or the
closedown at 21:00 on a night with no film fit to air.
"""
from __future__ import annotations

import random

from newsroom.channel import Channel
from newsroom.models import SegmentType as T
from newsroom.schedule import Show

CHANNEL_8 = Channel(number="8", name="Channel 8", said="channel eight", wordmark="CHANNEL 8 · PORT WEXLEY")

# The closedown, one show from 23:00 (22:30 until Open Mic, 2026-12-14) to six the next evening (one id, so the test card's "programmes resume at" is
# 18:00, not midnight): the goodnight once, then the card on a loop.
CLOSEDOWN = Show(
    "closedown", "GOODNIGHT", "CHANNEL 8", (52, 56, 118),
    pattern=(T.bumper, T.testcard), loop_from=1,
    target_s={T.bumper: 14.0, T.testcard: 300.0},
)
CLOSEDOWN_TEXT = ("That's the end of tonight's programmes on Channel 8. We're back tomorrow at six, with High "
                  "Water. From all of us at WTV, goodnight.")

# The channel's day: (start, show id), as schedule.SCHEDULE. One episode a night: two Wits slots back
# to back would run as one show (schedule.show_end looks for a different id).
SCHEDULE: tuple[tuple[int | str, str], ...] = (
    (0, "closedown"),
    (18, "highwater"),          # High Water, the gameshow (highwater_show.py): half an hour (the user, 2026-11-19)
    ("18:30", "slipway"),       # The Slipway, the teen magazine (slipway.py): half an hour, in Cartoon Time's place (2026-11-19)
    (19, "kettle"),             # The Kettle's On (kettle.py): the hour
    (20, "wits"),
    ("20:20", "marina"),        # Wits: twenty minutes (the user, 2026-11-07): seven rounds came to 14, chat filled the rest
    ("20:40", "tideline"),      # Marina Row, the soap (soap.py): twenty minutes after Wits (the user, 2026-11-13)
    ("21:00", "movie"),         # Tideline, the wildlife series (wildlife.py): twenty minutes (the user, 2026-11-14)
    ("22:30", "openmic"),       # the TV movie (movie_night.py): an hour and a half (2026-11-23)
    ("23:00", "closedown"),     # Open Mic, the stand-up (openmic.py, 2026-12-14): half an hour; the late drama next
)

# The continuity announcer's lines over Channel 8's ident (continuity.IDENT_LINES): Cartoon Time and the
# closedown take Wexley Wits' (the first), until they have tunes of their own.
IDENT_LINES = {"wits": ["This is Channel 8.", "Channel 8, for Port Wexley and the Greymouth coast."]}


def attend():
    """Give Channel 8's creative editor its seat at the editors' daily meeting (newsroom/meeting.py), and nothing
    else: the launcher calls this on a Channel 7 night, when the channel itself is off the air. Returns an undo."""
    from . import creative

    return creative.attend()


def use():
    """Put out the entertainment channel instead of Channel 7, from now. Returns an undo (for the tests)."""
    from newsroom import assets, channel, continuity, locations, player, scenes, schedule, workers, writers

    from . import creative, highwater_show, kettle, movie_night, oche, openmic, quiz, slipway, soap, travelogue, wildlife, wits
    from .marina_row import MARINA_ROW
    from .cartoons import CARTOON_TIME

    saved = (schedule.SCHEDULE, dict(schedule.SHOWS), dict(locations.MARKS), dict(assets.IDENTS),
             list(workers.IDLE_JOBS), dict(writers._PLACE), dict(assets.IDENT_MUSIC), dict(assets.IDENT_VOICES),
             channel.use(CHANNEL_8), (continuity.SHOWS, continuity.IDENT_LINES, continuity.FOLDER))
    # Channel 8's continuity has a folder of its own: Channel 7's pool says "This is Channel 7" over its idents.
    continuity.SHOWS, continuity.IDENT_LINES = tuple(IDENT_LINES), IDENT_LINES
    continuity.FOLDER = assets.CONFIG.paths.continuity / "channel8"
    continuity._pool = None                                    # opened afresh on the new folder
    schedule.SCHEDULE = SCHEDULE
    schedule.SHOWS[quiz.SHOW] = wits.SHOW
    schedule.SHOWS[CARTOON_TIME.id] = CARTOON_TIME             # off the schedule until the bank has films
    schedule.SHOWS[kettle.SHOW] = kettle.SHOW_DEF
    schedule.SHOWS[slipway.SHOW] = slipway.SHOW_DEF
    schedule.SHOWS[highwater_show.SHOW] = highwater_show.SHOW_DEF
    schedule.SHOWS[CLOSEDOWN.id] = CLOSEDOWN
    # A new file: bumper_cartoons.wav says "channel seven", and a bumper is only rebaked for new music.
    assets.IDENTS[CARTOON_TIME.id] = (assets.CONFIG.paths.assets / "bumper_cartoons_8.wav",
                                      "It's Cartoon Time, on channel eight!")
    assets.IDENT_MUSIC[CARTOON_TIME.id] = "rockpool"          # until Cartoon Time has music of its own
    # A new file for new words (bumper_closedown.wav says "with Cartoon Time", bumper_closedown_kettle.wav "at seven,
    # with The Kettle's On"; a bumper is only rebaked for new music).
    assets.IDENTS[CLOSEDOWN.id] = (assets.CONFIG.paths.assets / "bumper_closedown_highwater.wav", CLOSEDOWN_TEXT)
    assets.IDENT_MUSIC[CLOSEDOWN.id] = quiz.SHOW
    assets.IDENT_VOICES[CLOSEDOWN.id] = continuity.VOICE      # the continuity announcer says goodnight
    locations.MARKS[wits.SET] = wits.MARKS
    scenes.SHOW_SETS[quiz.SHOW] = wits.SET
    player.SEATS[quiz.SHOW] = 4
    assets.IDENTS[quiz.SHOW] = (assets.CONFIG.paths.assets / "bumper_wits.wav", wits.IDENT)
    workers.IDLE_JOBS.append((quiz.should_commission, quiz.commission))
    _kettle(kettle)
    _slipway(slipway)
    _highwater(highwater_show)
    undo_soap = soap.register(MARINA_ROW)
    undo_wildlife = wildlife.register()
    undo_travelogue = travelogue.register()
    undo_movie = movie_night.register()
    undo_openmic = openmic.register()       # after the film's: its 22:30 follows the 21:00
    writers.SHOW_SYSTEMS[quiz.SHOW] = wits.SYSTEMS
    writers._PLACE.update(wits.PLACE)
    writers.BRIEF_HOOKS[quiz.SHOW] = quiz.brief_for
    writers.PROMPT_HOOKS[quiz.SHOW] = quiz.for_prompt
    writers.SEAT_HOOKS[quiz.SHOW] = quiz.seats
    writers.CAPTION_HOOKS[quiz.SHOW] = quiz.caption
    writers.TEMPLATE_HOOKS[quiz.SHOW] = template
    writers.CHECK_HOOKS[quiz.SHOW] = quiz.check
    # Six questions with bonuses came to 25 lines, the twelve darts to 34: the debate's 24 failed three items
    # of five twice over on the scratch run (2026-11-07), and code's own rounds stood in.
    writers.LINE_CAPS[quiz.SHOW] = 40
    writers.AFTER_HOOKS[quiz.SHOW] = quiz.after
    player.OVERLAY_HOOKS[quiz.SHOW] = oche.overlay
    scenes.OVERLAYS[quiz.SHOW] = oche.draw
    player.VIEW_HOOKS[quiz.SHOW] = quiz.view                   # the set's scoreboard: the score, as Clive reads it
    player.TICKER_AFTER.add(quiz.SHOW)                         # a round's headline is its result: on after the round
    scenes.DRESSINGS[quiz.SHOW] = wits.draw_board
    writers.BOOKED_SHOWS.add(quiz.SHOW)
    writers.DEBATE_SHOWS.add(quiz.SHOW)
    writers.UNFILED_SHOWS.add(quiz.SHOW)
    # The creative editor (creative.py): the soap, Tideline and The Coast Road enrolled themselves above; the two
    # light shows here. Its idle jobs go in last, so its catch-up is ahead of every booking and its reviews behind.
    undo_enrolled = (kettle.enrol(), quiz.enrol(), slipway.enrol(), highwater_show.enrol())
    undo_creative = creative.install()
    undo_seat = attend()

    def undo() -> None:
        undo_seat()
        undo_creative()
        for un in undo_enrolled:
            un()
        undo_openmic()
        undo_movie()
        undo_travelogue()
        undo_wildlife()
        undo_soap()
        schedule.SCHEDULE = saved[0]
        schedule.SHOWS.clear(), schedule.SHOWS.update(saved[1])
        locations.MARKS.clear(), locations.MARKS.update(saved[2])
        locations.BY_ID.pop(kettle.SET, None)                  # The Kettle's On's set, registered by _kettle
        locations.BY_ID.pop(slipway.SET, None)                 # The Slipway's, by _slipway
        locations.BY_ID.pop(highwater_show.SET, None)          # High Water's, by _highwater
        assets.IDENTS.clear(), assets.IDENTS.update(saved[3])
        workers.IDLE_JOBS[:] = saved[4]
        writers._PLACE.clear(), writers._PLACE.update(saved[5])
        assets.IDENT_MUSIC.clear(), assets.IDENT_MUSIC.update(saved[6])
        assets.IDENT_VOICES.clear(), assets.IDENT_VOICES.update(saved[7])
        channel.use(saved[8])
        continuity.SHOWS, continuity.IDENT_LINES, continuity.FOLDER = saved[9]
        continuity._pool = None
        for reg in (scenes.SHOW_SETS, player.SEATS, writers.SHOW_SYSTEMS, writers.BRIEF_HOOKS, writers.PROMPT_HOOKS,
                    writers.SEAT_HOOKS, writers.CAPTION_HOOKS, writers.TEMPLATE_HOOKS, writers.CHECK_HOOKS,
                    writers.AFTER_HOOKS, writers.LINE_CAPS, player.OVERLAY_HOOKS, scenes.OVERLAYS,
                    player.VIEW_HOOKS, scenes.DRESSINGS, writers.STUDIO_HOOKS, writers.CALLED, player.AIRED_HOOKS,
                    player.BANNER_S):
            reg.pop(quiz.SHOW, None)
            reg.pop(kettle.SHOW, None)
            reg.pop(slipway.SHOW, None)
            reg.pop(highwater_show.SHOW, None)
        for reg in (writers.BOOKED_SHOWS, writers.DEBATE_SHOWS, writers.UNFILED_SHOWS, player.TICKER_AFTER):
            reg.discard(quiz.SHOW)
            reg.discard(kettle.SHOW)
            reg.discard(slipway.SHOW)
            reg.discard(highwater_show.SHOW)
    return undo


def _kettle(kettle) -> None:
    """The Kettle's On's registrations (undone with Wits' by use()'s undo)."""
    from newsroom import assets, locations, player, scenes, workers, writers
    from newsroom.config import CONFIG

    assets.IDENTS[kettle.SHOW] = (assets.CONFIG.paths.assets / "bumper_kettle.wav", kettle.IDENT)
    assets.IDENT_MUSIC[kettle.SHOW] = "outabout"               # folk, until it has music of its own (by ear)
    assets.IDENT_VOICES[kettle.SHOW] = CONFIG.tts.voices.get("kettle_a", "bf_truscott")
    # Its own set, for this run only: in BY_ID and MARKS, never in locations.LOCATIONS (use()'s undo takes it out).
    locations.BY_ID[kettle.SET] = locations.Location(kettle.SET, kettle.SET_NAME, kettle.SET_BLURB, "studio",
                                                     *kettle.SET_COLOURS)
    locations.MARKS[kettle.SET] = dict(kettle.MARKS)
    scenes.SHOW_SETS[kettle.SHOW] = kettle.SET
    player.SEATS[kettle.SHOW] = 1                              # one guest at a time: the cook, the sofa, the expert
    workers.IDLE_JOBS.append((kettle.should_commission, kettle.commission))
    writers.SHOW_SYSTEMS[kettle.SHOW] = kettle.SYSTEMS
    writers._PLACE.update(kettle.PLACE)
    writers.BRIEF_HOOKS[kettle.SHOW] = kettle.brief_for
    writers.PROMPT_HOOKS[kettle.SHOW] = kettle.for_prompt
    writers.CAPTION_HOOKS[kettle.SHOW] = kettle.caption
    writers.STUDIO_HOOKS[kettle.SHOW] = kettle.studio            # the expert answers the calls
    player.AIRED_HOOKS[kettle.SHOW] = kettle.aired               # the dish and the sofa, stamped for the town's talk
    writers.CALLED[kettle.SHOW] = kettle.CALLED
    writers.TEMPLATE_HOOKS[kettle.SHOW] = kettle.template
    writers.CHECK_HOOKS[kettle.SHOW] = kettle.check             # an item's guest is the one it books
    writers.BOOKED_SHOWS.add(kettle.SHOW)                      # its guests are booked: no loose ends on the sofa
    writers.UNFILED_SHOWS.add(kettle.SHOW)                     # never news


def _slipway(slipway) -> None:
    """The Slipway's registrations (undone with the others by use()'s undo)."""
    from newsroom import assets, locations, player, scenes, workers, writers
    from newsroom.config import CONFIG

    assets.IDENTS[slipway.SHOW] = (assets.CONFIG.paths.assets / "bumper_slipway.wav", slipway.IDENT)
    assets.IDENT_MUSIC[slipway.SHOW] = "sport"                 # Full Time's drive: chosen by ear 2026-11-20
    # Tegan says it, in her own voice (bf_trevenna.b.wav, 2026-11-20); delete the file to bake it again.
    assets.IDENT_VOICES[slipway.SHOW] = CONFIG.tts.voices.get("slip_a", "bf_trevenna")
    # Its own set, for this run only: in BY_ID and MARKS, never in locations.LOCATIONS (use()'s undo takes it out).
    locations.BY_ID[slipway.SET] = locations.Location(slipway.SET, slipway.SET_NAME, slipway.SET_BLURB, "studio",
                                                      *slipway.SET_COLOURS)
    locations.MARKS[slipway.SET] = dict(slipway.MARKS)
    scenes.SHOW_SETS[slipway.SHOW] = slipway.SET
    player.SEATS[slipway.SHOW] = 1                             # one guest at a time
    workers.IDLE_JOBS.append((slipway.should_commission, slipway.commission))
    writers.SHOW_SYSTEMS[slipway.SHOW] = slipway.SYSTEMS
    writers._PLACE.update(slipway.PLACE)
    writers.BRIEF_HOOKS[slipway.SHOW] = slipway.brief_for
    writers.PROMPT_HOOKS[slipway.SHOW] = slipway.for_prompt
    writers.CAPTION_HOOKS[slipway.SHOW] = slipway.caption
    writers.TEMPLATE_HOOKS[slipway.SHOW] = slipway.template
    writers.CHECK_HOOKS[slipway.SHOW] = slipway.check           # an item's guest is the one it books
    # Tegan and Elis's back-and-forth bits came to 13 and 14 lines against links' 12, and one went to the stand-in's
    # four lines (2026-11-20). Its interviews' own cap was 16 too, about 150 s against targets of 220, 200 and 160 s:
    # on 2026-11-21 the how-to came back at 21 lines twice and aired as a template, and eight bits filled the gap.
    writers.LINE_CAPS[slipway.SHOW] = {T.links: 16, T.interview: 28}
    writers.BOOKED_SHOWS.add(slipway.SHOW)                     # its guests are booked: no loose ends
    writers.UNFILED_SHOWS.add(slipway.SHOW)                    # never news


def _highwater(show) -> None:
    """High Water's registrations (undone with the others by use()'s undo)."""
    from newsroom import assets, locations, player, scenes, workers, writers
    from newsroom.config import CONFIG

    assets.IDENTS[show.SHOW] = (assets.CONFIG.paths.assets / "bumper_highwater.wav", show.IDENT)
    assets.IDENT_MUSIC[show.SHOW] = "phonein"                  # Have Your Say's bright: chosen by ear 2026-11-20
    # Des says it, in his own voice (bm_kneebone.b.wav, 2026-11-20); delete the file to bake it again.
    assets.IDENT_VOICES[show.SHOW] = CONFIG.tts.voices.get(show.HOST, "bm_kneebone")
    # Its own set, for this run only: in BY_ID and MARKS, never in locations.LOCATIONS (use()'s undo takes it out).
    # A studio set though it's outdoors: the art is painted at dusk, so it is never graded or rained on.
    locations.BY_ID[show.SET] = locations.Location(show.SET, show.SET_NAME, show.SET_BLURB, "studio", *show.SET_COLOURS)
    locations.MARKS[show.SET] = dict(show.MARKS)
    scenes.SHOW_SETS[show.SHOW] = show.SET
    player.SEATS[show.SHOW] = 2                                # both climbers beside Des all show
    workers.IDLE_JOBS.append((show.should_commission, show.commission))
    writers.SHOW_SYSTEMS[show.SHOW] = show.SYSTEMS
    writers._PLACE.update(show.PLACE)
    writers.BRIEF_HOOKS[show.SHOW] = show.brief_for
    writers.PROMPT_HOOKS[show.SHOW] = show.for_prompt
    writers.SEAT_HOOKS[show.SHOW] = show.seats
    writers.CAPTION_HOOKS[show.SHOW] = show.caption
    writers.TEMPLATE_HOOKS[show.SHOW] = show.template
    writers.CHECK_HOOKS[show.SHOW] = show.check                # every question asked, in order
    player.AIRED_HOOKS[show.SHOW] = show.aired                 # the result, stamped for the town's talk
    from . import tidegauge                                    # the gauge on the set, moving on Des's lines
    writers.AFTER_HOOKS[show.SHOW] = tidegauge.after
    player.VIEW_HOOKS[show.SHOW] = tidegauge.view
    scenes.DRESSINGS[show.SHOW] = tidegauge.draw
    player.TICKER_AFTER.add(show.SHOW)                         # a round's headline is how it went: never ahead of it
    player.BANNER_S[show.SHOW] = show.BANNER_S                 # the banner clears, so the gauge's lower steps show
    writers.LINE_CAPS[show.SHOW] = 40                          # a round: eight turns, the tide and the summing up
    writers.BOOKED_SHOWS.add(show.SHOW)
    writers.DEBATE_SHOWS.add(show.SHOW)                        # two climbers, each line naming its speaker
    writers.UNFILED_SHOWS.add(show.SHOW)                       # never news


_RIGHT = ("That's right!", "Correct!", "Yes! Two points.", "Spot on.")
_WRONG = ("Ooh, no, I'm afraid not.", "Not quite.", "Sorry, no.")


def template(seg_type, world, rng: random.Random, part: str, work: dict, brief: str):
    """Wexley Wits with no model: still tonight's questions, answers and score, from the booking."""
    from newsroom.models import BulletinScript, LiveLine, PanelLine, PanelScript, SegmentType as T

    from . import quiz

    q = quiz.booked(world)
    teams = q["teams"]
    if seg_type is T.links:
        return BulletinScript(lines=[
            LiveLine(speaker="mag_b", text=f"Good evening, and welcome to Wexley Wits, live from {q['venue']}!"),
            LiveLine(speaker="mag_b", text=f"Tonight {teams[0]['name']}, {' and '.join(teams[0]['members'])}, "
                                           f"take on {teams[1]['name']}, {' and '.join(teams[1]['members'])}."),
            LiveLine(speaker="mag_b", text="Two points for your own question, one for a bonus. Let's play!")],
            headline=f"Wexley Wits: {teams[0]['name']} against {teams[1]['name']}", lower_third="Wexley Wits")
    if seg_type is not T.interview:
        return None
    n = next((int(k[1]) - 1 for k in ("r1", "r2", "r3", "r4", "r5", "r6", "r7") if "{" + k + "}" in brief), None)
    lines: list = []
    if n is not None and q["rounds"][n]["kind"] in quiz.DARTS_ROUNDS:
        from .oche import PER_PLAYER, words

        r = q["rounds"][n]
        lines.append(PanelLine(speaker="mag_b", text=f"Round {n + 1}, {r['title']}. Three darts each, at the oche."))
        for k in range(0, len(r["throws"]), PER_PLAYER):
            mine = r["throws"][k:k + PER_PLAYER]
            lines.append(PanelLine(speaker="mag_b", text=f"{mine[0]['who']}, for {teams[mine[0]['to']]['name']}."))
            lines += [PanelLine(speaker="mag_b", text=d["call"]) for d in mine]
            lines.append(PanelLine(speaker="mag_b", text=f"That's {words(sum(d['points'] for d in mine))}."))
        s = r["scores_after"]
        lines.append(PanelLine(speaker="mag_b", text=f"Totals: {teams[0]['name']} {r['totals'][0]}, "
                                                    f"{teams[1]['name']} {r['totals'][1]}. So after round {n + 1}: "
                                                    f"{teams[0]['name']} {s[0]}, {teams[1]['name']} {s[1]}."))
        head = r["title"].capitalize()
    elif n is not None:
        r = q["rounds"][n]
        said = f"Round {n + 1}: {r['title']}."         # Clive's verdict shares a line with what he says next
        for x in r["questions"]:
            lines.append(PanelLine(speaker="mag_b", text=f"{said} {teams[x['to']]['name']}: {x['q']}"))
            wrong = x.get("wrong") or []
            lines.append(PanelLine(speaker="guest", guest_name=x["who"],
                                   text=x["a"].capitalize() + "?" if x["right"] else
                                   (f"{wrong[0]}?" if wrong else "I'll have to guess. Pass.")))
            if not x["right"] and x["stolen"]:
                lines.append(PanelLine(speaker="guest", guest_name=x["bonus_who"], text=x["a"].capitalize() + "!"))
            said = rng.choice(_RIGHT) if x["right"] or x["stolen"] else f"{rng.choice(_WRONG)} It was {x['a']}."
        s = r["scores_after"]
        lines.append(PanelLine(speaker="mag_b", text=f"{said} So after round {n + 1}: {teams[0]['name']} {s[0]}, "
                                                    f"{teams[1]['name']} {s[1]}."))
        head = f"Round {n + 1}: {r['title']}"
    elif part == "close":
        s = q["final"]
        w = teams[q["winner"]]
        lines = [PanelLine(speaker="mag_b", text=f"And the final score: {teams[0]['name']} {s[0]}, "
                                                 f"{teams[1]['name']} {s[1]}. {w['name']} win!"),
                 PanelLine(speaker="guest", guest_name=w["members"][0], text="Drinks are on us. Well, on him."),
                 PanelLine(speaker="guest", guest_name=w["members"][1], text="Steady on."),
                 PanelLine(speaker="mag_b", text="That's Wexley Wits. Goodnight!")]
        head = f"{w['name']} win Wexley Wits"
    else:
        t = teams[rng.randrange(2)]
        lines = [PanelLine(speaker="mag_b", text=f"Before the result, a word with {t['members'][0]}. How's the season?"),
                 PanelLine(speaker="guest", guest_name=t["members"][0], text="Up and down, Clive. Like the darts."),
                 PanelLine(speaker="guest", guest_name=t["members"][1], text="Mostly down."),
                 PanelLine(speaker="mag_b", text="Honest, at least!")]
        head = f"A word with {t['name']}"
    return PanelScript(lines=lines[:24], headline=head, lower_third="Wexley Wits",
                       guest_name=next((l.guest_name for l in lines if l.speaker == "guest"), None))
