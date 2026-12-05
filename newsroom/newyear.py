"""New Year on channel 7: New Year's Eve and New Year's Day, each a day of its own (docs/NEW_YEAR.md, 2026-12-04).

As christmas.py does Christmas: a special day has its own grid and its own versions of the regular shows, chosen by
the calendar's event for the day (schedule.special_day); new programmes have ids of their own and bring their
prompts here.

Built so far (2026-12-05):

- **Midnight at the Harbour Wall**, 23:30 on New Year's Eve to 00:30: Dana on the harbour wall and Miles in the
  crowd, the lifeboat crew on call and the harbourmaster on the fireworks barge (once each, before the loop), a loop
  of open subjects, the countdown pinned at 23:59:50 (writers.countdown_script, in code), and the fireworks from
  midnight for twenty minutes. The same show id in both days' grids, so it carries on through midnight.
- **The two grids**: New Year's Eve is the ordinary day with The Last Ferry to 23:30 and no late news; New Year's
  Day opens with the last half hour of Midnight at the Harbour Wall, then the overnight.

Still to come (docs/NEW_YEAR.md): Coastwide's and The Last Ferry's New Year's Eve, Morning Tide's New Year's
morning, the Dip, The Year Ahead, the clock's strokes and the held shot before the countdown.

`python -m newsroom.newyear` prints the laps budget for every new programme and version: how many times each loop
goes round in its slot at half its targets (what Haiku writes) and at the full ones.
"""
from __future__ import annotations

import sys
from dataclasses import replace

from .models import SegmentType as T
from .schedule import SCHEDULE, SHOWS, SPECIAL_DAYS, I, Show

EVE, DAY = "New Year's Eve", "New Year's Day"

# ------------------------------------------------------------------ new programmes

HARBOUR_WALL = Show(
    "harbourwall", "MIDNIGHT AT THE HARBOUR WALL", "NEW YEAR", (30, 40, 100),
    # New Year's Eve into New Year's Day: the town on the harbour wall for the fireworks. Like Midnight on the Quay,
    # with the Christmas lessons in: named people once, before the loop; the loop's people open ("someone who ...");
    # nothing tied to the clock in a lap (the countdown is pinned, the fireworks by the clock); the programme
    # remembers its night, across midnight too (writers._its_days).
    pattern=(
        T.bumper,
        I(T.links, "open", brief="Dana on the harbour wall with half an hour of the year to go: the crowd coming "
                                 "along the wall, the boats' lights, the fireworks barge out in the harbour, the "
                                 "cold", target_s=45.0),
        I(T.interview, brief="the lifeboat coxswain, on call tonight: who has the pager as the year turns, and the "
                             "boat ready below the wall"),
        I(T.interview, brief="the harbourmaster, by radio from the fireworks barge: what the town is about to see, "
                             "and keeping the boats clear of it"),
        I(T.vox_pop, brief="Miles along the wall: one question: who did you come down with tonight"),
        # the order wraps back to here. Every brief reads right on either side of midnight: no "this year", "next
        # year", "tonight" or "tomorrow" in a lap, as the hour runs into 2027. Seven to eight a list: a lap at half
        # its targets is about four minutes, so the loop goes round about thirteen times (main()).
        I(T.links, brief=("Dana and the clock: before midnight, how long is left of 2026 and a message from a "
                          "viewer to someone they will see in the new year; once it has struck, happy New Year "
                          "from the harbour wall and the fireworks over the water",
                          "Dana on the wall as it is now: the crowd, the boats, the cold; before midnight the wait, "
                          "after it the first people heading home along the front",
                          "Dana reads a viewer's message to someone away from Port Wexley this New Year",
                          "Dana: what 2026 was for the town, in a line or two, as the briefing has it; once it has "
                          "struck, what 2027 has in store as the briefing has it",
                          "Dana reads out viewers' New Year wishes for the town, and the time",
                          "Dana on the weather over the harbour for the fireworks, and what to wrap up in",
                          "Dana on New Year's Eves on the harbour wall in years past, as the town tells it")),
        I(T.vox_pop, brief=("Miles: one question: your resolution for 2027",
                            "Miles: one question: the best thing that happened to you in 2026",
                            "Miles: one question: the thing from 2026 you are glad to see the back of",
                            "Miles: one question: who are you thinking of at midnight",
                            "Miles: one question: what do you wish the town for 2027",
                            "Miles: one question: the best New Year's Eve you remember",
                            "Miles: one question: how will you spend the first day of 2027")),
        I(T.interview, brief=("someone who has seen the year in from the harbour wall every New Year's Eve for "
                              "decades",
                              "a family down for the fireworks for the first time",
                              "someone working as the year turns: a nurse, a taxi driver, a barman",
                              "a skipper whose boat is in for New Year, strung with lights below the wall",
                              "someone who moved to Port Wexley in 2026, at their first New Year in the town",
                              "someone with a New Year custom of their own: first-footing, a coin, a wish on the tide",
                              "someone who had a hard 2026 and is glad to see it go",
                              "a couple who met on a New Year's Eve")),
        # A second set: with one, a lap was two minutes at half the targets and each subject came round four times
        # in the hour (main(), 2026-12-05). With two, about twice, the programme remembering who it has had.
        I(T.links, brief=("Dana on the boats below the wall, strung with lights at their moorings, and who is aboard",
                          "Dana on the town behind her: the pubs spilling out onto the front, the lights along "
                          "the harbour",
                          "Dana reads a message from a viewer watching at home, and who they are watching with",
                          "Dana reads messages from people working through the turn of the year",
                          "Dana on what the crowd is wearing, drinking and eating to keep out the cold",
                          "Dana: a word for anyone seeing the year turn on their own, wherever they are",
                          "Dana on the lifeboat below the wall: ready, as on every night of the year")),
        I(T.vox_pop, brief=("Miles: one question: the best day of 2026 for you",
                            "Miles: one question: who would you most like to see the year turn with",
                            "Miles: one question: what will you do differently in 2027",
                            "Miles: one question: the first thing you will do in 2027",
                            "Miles: one question: what song would you see the year in to",
                            "Miles: one question: how late are you staying out",
                            "Miles: one question: what did 2026 teach you")),
        I(T.interview, brief=("a swimmer going into the sea at the New Year's Day Dip at eleven",
                              "a volunteer from the lifeboat's shore crew, keeping the crowd back from the edge",
                              "someone home in Port Wexley for New Year from far away",
                              "a fisherman who will be back at sea in the first week of 2027",
                              "a young person seeing the year in on the wall for the first time without their parents",
                              "a grandparent who remembers New Years on the harbour long ago",
                              "someone who made a resolution on the wall as 2026 began, and kept it",
                              "someone selling hot drinks along the wall")),
    ),
    loop_from=5,
    pinned=(I(T.links, key="countdown", at="23:59:50", beat_s=1.0),),   # the last ten seconds (countdown_script)
    closing=(I(T.links, "close", brief="Dana's goodnight from the harbour wall, and a happy New Year from all on "
                                       "channel 7", target_s=30.0),),
    target_s={T.bumper: 8.0, T.links: 45.0, T.interview: 150.0, T.vox_pop: 60.0},
    cast=("anchor", "reporter"), lead="anchor",
    cast_by_type={T.links: ("anchor",), T.interview: ("anchor", "guest"),
                  T.vox_pop: ("anchor", "reporter", "guest")},
    remembers="MIDNIGHT AT THE HARBOUR WALL",
    station="Midnight at the Harbour Wall, channel 7 live from the harbour wall in Port Wexley as 2026 turns to "
            "2027, with the fireworks at midnight",
    tone="merry, warm and a little moved; a town out in the cold to see the year in, gently funny where people are",
    light=True, repeats_overnight=False, location="harbour", tod="night",
    fireworks=("00:00", "00:20"),
)

NEW_SHOWS = (HARBOUR_WALL,)

# ------------------------------------------------------------------ the days

_REGULAR = dict(SCHEDULE)


def _grid(changes: dict, drop: tuple = ()) -> tuple:
    """The regular day with these slots changed or added, and those dropped, in time order."""
    from .schedule import hour_min

    rows = {k: v for k, v in _REGULAR.items() if k not in drop}
    rows.update(changes)
    return tuple(sorted(rows.items(), key=lambda kv: hour_min(kv[0])))


DAYS: dict[str, tuple[tuple, dict[str, Show]]] = {
    # The Last Ferry to half past eleven, and no late news: the harbour wall has the last half hour of the year.
    EVE: (_grid({"23:30": HARBOUR_WALL.id}, drop=(23,)), {}),
    # Midnight at the Harbour Wall's last half hour, then the overnight; the rest of the day ordinary for now.
    DAY: (_grid({0: HARBOUR_WALL.id, "00:30": "overnight"}), {}),
}

# ------------------------------------------------------------------ the writers' prompts for the new programmes


def systems(common: str, guest_rules: str) -> dict[str, dict[T, str]]:
    """Each new programme's prompts, per item type (writers.SHOW_SYSTEMS)."""
    when = ("THE YEAR: it is New Year's Eve 2026, turning to New Year's Day 2027 at midnight. Say 2026 and 2027 by "
            "name, never \"this year\" or \"next year\", and go by the clock in the PLACE IN THE SHOW: before "
            "midnight the year is still to turn; after it, it has. Nobody counts down: the countdown is its own "
            "item, on the second.\n")
    to_camera = ("These are Dana's words TO CAMERA (\"anchor\" alone), on the harbour wall, as THIS ITEM and the "
                 "PLACE IN THE SHOW say. Nobody else speaks. Do not open a news story; thread_id is null.\n"
                 "headline = the point in under 12 words. lower_third = \"Midnight at the Harbour Wall\" plus a short "
                 "tag.\n")
    vox = ("This is a VOX POP: Dana (\"anchor\") hands over in a line; Miles (\"reporter\") asks THIS ITEM's "
           "question; three or four people on the wall answer in a line or two each, each speaker \"guest\" with "
           "their own guest_name (first name and surname), guest_gender and guest_age. question = the question as a "
           "caption. Backdrop: the harbour (ON LOCATION gives it); location is the place in words. thread_id is "
           "null.\n")
    guest = (guest_rules + "This is Dana (\"anchor\") with ONE GUEST on the harbour wall, as THIS ITEM says: their "
             "own words, specific and warm, a story or two; short questions. Do not open a news story; thread_id is "
             "null.\nheadline = what the guest said, under 12 words. lower_third = a short caption.\n")
    return {HARBOUR_WALL.id: {T.links: common + when + to_camera, T.interview: common + when + guest,
                              T.vox_pop: common + when + vox}}


# Each new programme's spoken ident, and the show whose music it borrows (assets.IDENTS, IDENT_MUSIC).
IDENTS = {HARBOUR_WALL.id: ("Midnight at the Harbour Wall, on channel seven.", "news")}


def places(middle: str) -> dict:
    """Where an item is in its programme (writers._PLACE): the middle of it, unless THIS ITEM opens or closes it."""
    from . import writers

    return {(s.id, t): {"": middle.format(title=writers._title(s), extra="")}
            for s in NEW_SHOWS for t in {e if isinstance(e, T) else e.type for e in s.pattern}
            if t not in (T.bumper, T.ad_break)}


def template(show_id: str, seg_type, world, rng, part: str, work: dict, brief: str):
    """A stand-in when the model is down: the stock one, with any presenter not in the programme spoken by its
    lead."""
    from . import writers

    show = SHOWS[show_id]
    script = writers._template(seg_type, world, rng, show, part, work)
    cast = set(show.cast_for(seg_type)) | {"guest"}
    for line in script.lines:
        if line.speaker not in cast:
            line.speaker = show.lead
    return script


# On the air: the new programmes join the shows, and the days the special days (schedule.special_day).
SHOWS.update({s.id: s for s in NEW_SHOWS})
SPECIAL_DAYS.update(DAYS)

# ------------------------------------------------------------------ the laps budget

HAIKU_SHARE = 0.5          # Haiku writes items at about half their targets (the Christmas runs, 2026-12-04)
MOST_LAPS = 6              # past this, a list's subjects come round too often: more of them, or a shorter slot


def _len(show: Show, e) -> float:
    t = e if isinstance(e, T) else e.type
    return (e.target_s if isinstance(e, I) and e.target_s else 0.0) or show.target_s.get(t, 60.0)


def laps(show: Show, slot_s: float, share: float = HAIKU_SHARE) -> dict:
    """How the show fills `slot_s` with its items at `share` of their targets: the order's length before the loop,
    a lap's, the laps, and the fewest subjects any list in the loop has (the bumper is a fixed length)."""
    def run(e) -> float:
        return _len(show, e) if (e if isinstance(e, T) else e.type) in (T.bumper, T.ad_break) else _len(show, e) * share

    head = sum(run(e) for e in show.pattern[:show.loop_from])
    lap = sum(run(e) for e in show.pattern[show.loop_from:]) or 1.0
    tail = sum(run(e) for e in show.closing)
    lists = [len(e.brief) for e in show.pattern[show.loop_from:] if isinstance(e, I) and isinstance(e.brief, tuple)]
    return {"head_s": head, "lap_s": lap, "laps": max(0.0, slot_s - head - tail) / lap,
            "fewest": min(lists, default=0)}


def _slots() -> list[tuple[str, Show, float]]:
    """(day, show, seconds) for every new programme and version in the two days' grids."""
    from .schedule import hour_min

    out, days = [], list(DAYS.items())
    for k, (day, (grid, versions)) in enumerate(days):
        rows = [(hour_min(x), v) for x, v in grid]
        after = [(hour_min(x), v) for x, v in days[k + 1][1][0]] if k + 1 < len(days) else []
        for n, ((h, m), sid) in enumerate(rows):
            show = versions.get(sid) or (SHOWS[sid] if sid in {s.id for s in NEW_SHOWS} else None)
            if show is None or (k and n == 0 and days[k - 1][1][0][-1][1] == sid):
                continue                      # the end of a programme that began before midnight: counted there
            nh, nm = rows[n + 1][0] if n + 1 < len(rows) else (24, 0)
            mins = nh * 60 + nm - h * 60 - m
            if n + 1 == len(rows) and len(after) > 1 and after[0][1] == sid:
                mins += after[1][0][0] * 60 + after[1][0][1]        # it runs on past midnight, to the next entry
            out.append((day, show, mins * 60.0))
    return out


def main() -> int:
    print(f"The laps budget (docs/NEW_YEAR.md): at {HAIKU_SHARE:.0%} of the targets, and at the full ones. "
          f"More than {MOST_LAPS} laps of a list needs more subjects or a shorter slot.")
    for day, show, slot_s in _slots():
        half, full = laps(show, slot_s), laps(show, slot_s, 1.0)
        per = half["laps"] / half["fewest"] if half["fewest"] else 0.0
        print(f"  {day:<15} {show.title:<32} {slot_s / 60:>3.0f} min: order {half['head_s'] / 60:4.1f} min, "
              f"a lap {half['lap_s'] / 60:4.1f} min, {half['laps']:4.1f} laps ({full['laps']:4.1f} at full); "
              f"fewest subjects {half['fewest']}, each {per:.1f} times")
    return 0


if __name__ == "__main__":
    sys.exit(main())
