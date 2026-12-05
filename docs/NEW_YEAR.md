# New Year's Eve and New Year's Day: the plan (agreed with the user 2026-12-04)

New Year's Eve 2026 is a Thursday, New Year's Day a Friday. The station is on air around the clock from 18 December
(LAUNCH.md), so whatever is built has to be on air by a restart before the 31st: build in the week of 14 December,
rehearse on scratch towns with `--clock "2026-12-31 21:40"` and `--clock "2027-01-01 07:40"`.

Already in place: **The Year in Port Wexley** at 21:00 on the 31st (`review.py`, Hugh, from the annals); no council
meeting on New Year's Eve (`council.cancelled`); the quay shut on New Year's Day (`quay.NO_MARKET`); the calendar's
**New Year's Day Dip** at eleven; the fireworks drawn in code (`scenes.draw_fireworks`); special days by the calendar
(`schedule.SPECIAL_DAYS`, as `christmas.py` does them).

## What the Christmas runs taught (2026-12-04), as rules for these two days

1. **Budget the laps before writing a show.** Haiku writes items at about half their targets, so a loop turns twice
   as fast as planned. For each slot: laps = (slot - order) / loop, at 50%. A loop that goes round more than about
   six times needs more subjects or a shorter slot.
2. **A named person or a one-off moment comes once, before the loop.** The loop holds open subjects ("someone who
   ..."), five to eight a list, and the programme remembers its day (`Show.remembers`).
3. **Nothing tied to the clock rides on a lap.** The countdown, "midnight has come", "the year's last hour": by the
   clock, the closing, or a pinned item (below).
4. **A programme shorter than its slot airs once** (`Show.once`) and the next one starts early.

## The one piece of engine: an item pinned to the clock

The producer only changes item at a segment boundary, and the buffer runs ten minutes ahead, so nothing today lands
on a given second. Midnight has to: the countdown, the Town Hall clock striking twelve, the fireworks.

- A **pinned item** (`Item(at="23:59:50")`): the producer plans it at that time whatever the items before it ran;
  the player, reaching it early, **holds** on a live shot (the crowd, the clock face counting down on screen, crowd
  sound), and if the item before is still playing at the mark it is **faded out** there.
- **The countdown** is built in code, not by the model: ten numbers one second apart in the presenter's voice (each
  voiced once and cached), then the twelve strokes of the Town Hall clock (a sound by ear), then the fireworks
  (`draw_fireworks`, from 00:00 for twenty minutes) and the band's midnight number.
- The same piece puts **Christmas Eve's bells** on the stroke of midnight in Midnight on the Quay, where today a link
  only says so when it happens to fall after twelve.

## New Year's Eve (Thursday 31 December)

| When | What | Notes |
|---|---|---|
| to 19:00 | the ordinary day | the news says what's on tonight |
| 19:00 | Coastwide: New Year's Eve | a version: the town getting ready, resolutions, the year's best moments from viewers |
| 20:00 | The Inquiry, 20:30 The Panel | ordinary (no council: it's cancelled); The Panel could be the year's panel |
| 21:00 | The Year in Port Wexley | built; Hugh |
| 22:00 | The Last Ferry: New Year's Eve | Vincent, the house band; to 23:30 (not 00:30: see below) |
| 23:30 | Midnight at the Harbour Wall | new: Dana and Miles on the harbour wall; the countdown pinned; fireworks; to 00:30 |
| 00:30 | overnight | the test card and repeats; no repeat says "tonight" of the old year |

**The Last Ferry: New Year's Eve**, 22:00 to 23:30: a monologue on the year; *Port Wexley's Year*, Dana's look back
at the most covered stories (from the annals, like the review: no new facts); guests from the year back (each once,
before the loop: the people the year's biggest stories were about, booked from the annals); Gordon's forecast for
the fireworks; the band. Laps: order about 35 minutes, loop of a guest, a letter and a vox pop, about four laps at
50%.

**Midnight at the Harbour Wall**, 23:30 to 00:30: like Midnight on the Quay, with the lessons in: the lifeboat crew on
call, the harbourmaster on the fireworks barge (once each); a loop of open subjects (who people came with, their
resolutions, the year they're glad to see the back of); the countdown pinned at 23:59:50; after midnight the first
people of the new year, then home. About eight laps of a short loop at 50%: so five-strong lists and the memory.

## New Year's Day (Friday 1 January 2027)

A gentler day than Christmas Day: the ordinary grid with versions, the Dip and one new programme.

| When | What | Notes |
|---|---|---|
| 00:30 | overnight | as above |
| 08:00 | Morning Tide: New Year's morning | a late start; the hosts' resolutions, who saw midnight in, a quiet town |
| 10:00 | Have Your Say | ordinary? or the news: a phone-in on resolutions |
| 11:00 | The New Year's Day Dip | the swim show's version (as the Boxing Day Dip): costumes, the plunge, the lifeboat |
| 12:00 | the news | |
| 13:00 | The Year Ahead | new, in Quayside's half hour (the quay is shut): Dana and Howard on 2027 from code |
| 13:30 | the ordinary afternoon | Out and About, Rock Pool (a New Year version), the news |
| 19:00 | Coastwide | a New Year's Day version |
| 20:00 | the ordinary evening | |

**The Year Ahead**, 30 minutes, written from code like the review: the calendar's 2027 (the council elections on
Thursday 6 May, the festivals), the council's promises still owed (`promises.py`), the stories the desk carries into
the year, the clubs' fixtures. Once through, no loop (`Show.once`); the news after it if it runs short.

## Decided (the user, 2026-12-04)

1. **New Year's Eve's late shape:** The Last Ferry to 23:30, then Midnight at the Harbour Wall to 00:30.
2. **The pinned countdown:** built, and Christmas Eve's bells go on it too; the strokes and the band's midnight
   number chosen by ear on a listening page.
3. **New Year's Day:** the light touch: versions of the ordinary day, the Dip at eleven and *The Year Ahead*.
4. **Small canon:** the Dip moves to the seafront (the calendar's "off the harbour beach" changes); the ferry runs
   as normal on New Year's Day.

## Order of work

1. The pinned item and the countdown, on a scratch town with `--clock "2026-12-31 23:50"` (and Christmas Eve's
   bells on it). **Built 2026-12-04** (docs/ENGINE.md, "Items pinned to the clock"): the bells on Christmas Eve, and
   `writers.countdown_script` waiting for Midnight at the Harbour Wall's `pinned=(Item(T.links, key="countdown",
   at="23:59:50", beat_s=1.0),)`. Still to do: the strokes, the fireworks from the mark, the hold's shot.
2. The two days' grids and versions in a `newyear.py` beside `christmas.py`, with the laps budget printed for every
   slot (the check used on 2026-12-04), and the topics shown to the user before commit. **Begun 2026-12-05:**
   `newsroom/newyear.py` has both grids (the 31st's late news gone, the 1st opening with the harbour wall's last
   half hour), **Midnight at the Harbour Wall** with its countdown pinned and the fireworks from midnight
   (`Show.fireworks`), the calendar's "New Year's Eve" and "New Year's Day" events, and the laps budget
   (`uv run python -m newsroom.newyear`). The harbour wall first went round 26 times in its hour at half targets
   (each subject four times); with a second set of links, questions and guests, 13 laps, each subject about twice.
   Two engine fixes on the way: a programme across midnight remembers its half hour before it (`writers._its_days`;
   Midnight on the Quay had the same gap), and the writers are told midnight's fireworks are still to come at 23:45
   (`schedule.on_location` compared "23:45" with "00:00" as strings). Still to do here: Coastwide's and The Last
   Ferry's New Year's Eve, Morning Tide's New Year's morning and the Dip (the seafront: the calendar's line still
   says the harbour beach).
3. The Year Ahead from code.
4. Two scratch runs (the evening of the 31st through 00:40, and New Year's morning to 14:00); then the listening
   page for the strokes and the band, and the idents.
