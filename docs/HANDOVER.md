# Handover

## The 12-17 council night reviewed (2026-12-18): clean on air; the Chamber's second half retold itself, fixed

Channel 7 on the real town, Thursday 19:21 to Friday 07:21 (`station-2026-12-17-1921.log`, `--obs`, no pictures;
backup `world.backup-2026-12-17-pre-night.json`). Reviewed from the log, the call log, `silencedetect` on 6 of the 14
recordings and 112 sampled frames (Coastwide, The Chamber, The Last Ferry, Morning Tide). Notes and sheets in
`data/contact-sheets/2026-12-17-night/` (REVIEW.md, sheets.py). **Clean:** 715 segments, 55 adverts, 0 s filler,
worst p99 15.4 ms. Haiku 620 calls, 2 validation fails, both right on the second attempt; Sonnet 5, DeepSeek 82; no
template. No silence of 2.5 s in any file checked. Captions match speakers in the sampled frames. The first night of
the 12-17 day fixes; only the pool cap airs at night.

- **The pool cap held.** 35 waiting stories faded at 19:21. t523, one of them, was revived at 21:28 and started
  afresh. Waiting went 95 -> 60 -> 44 by morning; the live board held 36-39 stories (12-16 night: 20). "Just covered"
  re-asks: 18 of 27 stood (the day: 34 of 57). Have Your Say, Out and About and Rock Pool fixes are still unaired.
- **The Chamber, the first real airing of the hour rebuilt on 12-04.** Booked at 19:30: lifeboat door 5-1 (amended),
  second engine 5-0 (amended, figures due 14 Jan: its fourth deferral), pool 4-2, slipway survey 5-0. The first half
  ran in order, debates, votes and corridor words, done by about 20:28.
- **Its loop after the motions retold the Salting footpath lamps four times** (20:32 any other business from Alan
  Penhaligon; 20:42 a petition, 92 names; 20:45 the same petition as a public question; 20:50 Penhaligon again,
  "Item five, any other business" both times), and two vox pops came back to them. The code had given the right
  turns (Sandra Okoye's any other business, Saltby ward's petition, the question on the second engine vote); the
  writer went back to Penhaligon and the Salting. The headlines shared too few words for `_repeated` ("path" and
  "footpath", "lamps" and "lamp"), and a question on a vote was never checked. **Fixed (`057ca4d`, pushed, unaired):**
  `chamber.same_business` asks again for a loop interview sharing two subject words with an earlier one (plurals and
  compounds folded, dates and the council's own words left out); `chamber.turns`/`turn_faults` ask again when the
  turn-holder doesn't raise it, a petition's own ward councillor doesn't speak first, or a question on a vote is about
  something else (with the repeat in one message when both); a fault left after the last ask is logged as "still not
  as briefed". A `{vote}` question is exempt from the repeat checks only when it names its motion by two words.
  Over the four sittings logged (47 loop items) it catches every retelling and nothing else; replayed on 12-17 it
  flags exactly 20:42, 20:45 and 20:50. Tried live on Haiku with the night's prompts: the 20:50 item 3/3 right; the
  20:45 question 0/3 until the re-ask pointed back at the vote, then 3/3. Vox pops are not covered (the radiators
  line, the same corridor question twice).
- **OBS was killed at 07:00:30** by a Windows restart/shutdown request under the user's account (User32 1073,
  "obs64.exe attempted to veto"); no program named, no scheduled task, no update pending. The shutdown didn't
  complete and the station played on to 07:21. Morning Tide's file stops at 07:00:32 and was never renamed
  (`2026-12-18 06-00-05.mp4`, plays). **Open:** find what asked before the Christmas Eve stream.
- **Open, not fixed:**
  - The 23:00 news led five bulletins with the Mayor's Christmas message ("Our top story tonight..."), fresh copy under
    one headline: 19 same-headline repeats in the hour against the usual 9-13, though it covered 27 stories (12-16:
    27). No re-ask fired; possibly the council-night allowance (its headlines name the chamber), unverified.
  - "Harbour Lights Still Hoping For A Rematch" (a quiz team) was reused as the headline for Harbour of Lights items.
  - Pocket ran on twice on one line of the documentary "The Corner That Came Back" (06:37); it fell to Kokoro. Ready
    but never aired: the run ended first.
- **To watch at the next sitting (Thu 14 Jan):** "not whose turn" and "still not as briefed" in the log, and whether
  the second engine is deferred a fifth time.

## The 12-17 day reviewed (2026-12-17): clean on air, but the pool overflowed and three shows repeated themselves

Channel 7 on the real town, Thursday 07:59 to 18:00 (`data/daytime_channel7.cmd`, which now ends at 18:00, not 19:00;
`station-2026-12-17-0759.log`, `--obs`, no pictures; backup `world.backup-2026-12-17-0759-pre-daytime.json`).
Reviewed from the log, the call log and `silencedetect`; no frames sampled. Notes in
`data/contact-sheets/2026-12-17-daytime/` (REVIEW.md, sound.txt, pool_spill.txt). **Clean:** 827 segments, 39 adverts,
0 s filler, worst p99 13.7 ms. Haiku 1108 calls, 4 validation fails, each right on the second attempt; Sonnet 8,
DeepSeek 56; no template. Every file from Morning Tide to the 18:00 news has sound, none a silence over 2.5 s.
Neither 12-16 fix was exercised: no placeholder came back, and The Inquiry doesn't air by day.

- **The running-stories pool overflowed the thread list.** From 13:10, 35 "N threads, all open; keeping them all past
  the cap of 120", never logged before. Stories waiting for a later day don't count as live and nothing retired them:
  at each one's day it named another and waited again (the darts thriller had not moved in 29 days, the allotment
  squash in 26). Waiting: about 50 on 11-28, 68 this morning, 95 at 18:00; the day ended with 132 threads, all open,
  so `_cap_threads` had dropped every faded and closed thread (faded: 33 on 11-28, 17 this morning, 0). Nothing was
  left for the desk to revive, and the merged threads' `merged_into` redirects went with them. **Fixed (`d4bfbf9`,
  pushed, unaired):** `[story] max_pool_threads = 60`; past it `fade_threads` fades the waiting stories that have gone
  longest without moving (then fewest mentions) and clears their `waits_until`, so a revived one starts afresh. With
  `max_live_threads = 40` that leaves 20 places under 120 for faded stories (a test holds the two to that).
  Stories faded together now leave the list least covered first (`_cap_threads` breaks the `faded_ts` tie by mentions).
  - **What the next real-town run does:** it fades 35 of the 95; the list is still 132, so the first new thread
    deletes 13 of them and each later one another, until the faded fit under 120. `pool_spill.txt` lists the 35 and
    marks the 13 (the library leak, the ice machine, the town hall clock...). The well covered (t524 wall survey 74x,
    t1027 cannery history 24x, t1041 wall hearing 12x) fade but stay longest. What was dropped today isn't restored.
- **Have Your Say's travel, word for word five times in the hour.** Every link from 09:57 began "Right, let's get you
  up to speed on the roads and the tide before we go back to the phones" and read the same ferry times; SAID SO FAR
  showed the last one whole and it was copied (12-11 the same: "Right, let's sort the travel, because the fog has
  everyone guessing" x5). **Fixed (`0e13414`, pushed, unaired):** a link sees the earlier links by headline and first
  eight words; the travel (its brief only, not Jonah's opening or sum-up) is told it is an update, shorter, leading on
  what comes next; `writers.link_echoes` covers the phone-in's links by their opening (not the caption, rightly the
  same each time), and the re-ask is kept only with no more tide or ferry slips, as the tide check has already run.
  On past calls it would have asked again for 2 of 3 on 11-06, 2 of 5 on 12-11 and 4 of 5 today.
- **Out and About went back over its first half.** The cannery-loft painter at 15:03 and 15:37 (Mirela Quoyle, "this
  time it's a studio"), the Harrow Street market cook at 15:07 and 15:42 ("Dev's back with me"), the estuary birds at
  15:14 and 15:34. Ten feature angles for thirteen features, handed out in the same order every afternoon, so the
  eleventh to thirteenth were the first three again (12-11 had the painter's loft twice too). **Fixed (`06a8b40`,
  pushed, unaired):** fifteen angles (a sport or pastime, a shop worth the trip, an outing with animals, the next town
  along, out on the water), and `writers._same_outing` asks again for a feature sharing two subject words with one
  earlier that afternoon. On the four logged afternoons (11-27, 11-28, 12-11, 12-17) two words caught every revisit
  (Kessick Bay twice, Ruth Ferrar's paintings twice, the painter's loft, the estuary) and nothing else; one would
  have taken any two items "above" or at "the cannery".
- **Rock Pool: Gully's beach poem four times in 41 minutes** (16:09, 16:18, "Again" 16:28, "Once More" 16:37). The
  brief put every poem "on the beach" and `_POEM_WORDS` drops "beach", so the titles left nothing to compare.
  **Fixed (`06a8b40`):** the brief asks for one thing from the town or the sea, named in the headline (no examples:
  they come back, as story time's did), and `writers._same_poem` asks again for a poem sharing a subject word with an
  earlier one, or naming none once there has been one. Poems keep their own word list (`_POEM_LITTLE`): the harbour or
  the sea is what a poem is about, where `_FORMAT_WORDS` drops them as places. On the logs: 12-11 2 re-asks, 12-17 3.
- **Open, not fixed:**
  - "Just covered" re-asks: 57, of which 34 stood (60%, the nights' rate), more per hour than a night, probably a
    board narrowed by the pool. Worth counting again once the pool cap has run.
  - 08:28 Fish Quay report: "the first Saltby ferry was running on time at seven". The briefing gives no times for
    this morning's ferry and low water was 07:24, so there was likely none then; the check read "at seven" as the
    18:59 gap instead, and it stood after the second ask.
  - One result-led bulletin stood (12:28, "Wreckers Win Away, Legion Hit One Fifty-Eight").
  - Two of the phone-in's callers were retired town-hall clerks with the same opening (Edith Carver, Dorothy Quiller).
- **To watch on the next run:** "pool over its cap" fades (35 on the first, then few), "begins as an earlier link did"
  on the phone-in, and Out and About's and Rock Pool's "was on ... already today" re-asks, and whether the re-asks
  come back different (the checks fire in tests and on old logs; the model's rewrites are unseen).

## The 12-16 night reviewed (2026-12-17): clean but for a placeholder and The Inquiry's stand-in twice

Channel 7 on the real town, Wednesday 19:34 to 07:34 (`station-2026-12-16-1934.log`, `--obs`, no pictures; started
50 minutes late). Reviewed from the log, the call log and `silencedetect`; no frames sampled. **Clean:** 644
segments, 57 adverts, 0 s filler, 0 errors, worst p99 12.4 ms. Haiku 559 calls, 5 validation fails, each right on the
second attempt; DeepSeek 90 calls, none failed. All 15 OBS files have sound, none a silence over 3 s.

- **On air at 21:30: "Placeholder" over "Placeholder"** (seen by the user). A Haiku bulletin (slot 90, written 21:15)
  came back as one unfinished line, "Good evening. Port Wexley's Sixth Form cookery group has...", under
  `"headline": "Placeholder", "lower_third": "Placeholder"`, from an ordinary prompt with open stories in it; the
  good evening was taken off and 2.9 s went out. **Fixed 12-16 (`a34e624`, unaired):** `Headline` and `Caption`
  (models.py) fail a stub, so the call is made again. Test: `tests/test_placeholder_scripts.py`.
- **On air, 20:20 and 20:22: The Inquiry's template feature twice**, the same "When the Tide Crosses the Chalk Line,
  Who Decides the Slip?: the record so far" two minutes apart. Both feature slots (42, 44, written 20:09 and 20:12)
  booked the night's guest, Alan Penhaligon, three times running ("booked THE GUEST ... again for an item that isn't
  theirs"), so each fell to `TEMPLATE_HOOKS`' Inquiry recap. The re-ask has failed this way before (11-06 4, 11-15 6,
  11-22 2 templates; on 11-15 "...: the questions still open" aired five times). **Fixed 12-17 (unaired):**
  - **Why:** the last ask names someone free to book (`_free_for_the_inquiry`) only for a council brief or from the
    story's own people, and all four of t893's had been on; the model, given no name, booked THE GUEST again. Now a
    film's re-ask says it may go without a guest, an interview's names a free councillor, and a film that still
    books THE GUEST after the last ask gets one more with no "guest" in the schema (`_film_alone`, `_alone_note`).
    Replayed on the night's two last prompts: the wording alone, THE GUEST 4 times in 6; the guest-free ask, 6 clean
    films in 6 (Pat and Miles, 4 to 7 lines). One extra Haiku call, only where it would have been a template.
  - **The stand-in:** `_inquiry_stand_in` takes the record so far, the questions still open and the rest of the
    questions in turn through the night (kept on tonight's `world.inquiries` entry as `stand_ins`), each type's own
    first, so a second failure never airs the first's script.
  - Tests: `tests/test_inquiry_bookings.py`.
- **The 12-15 resting-story fixes, mostly held:**
  - Merges of writer-opened threads: none of the six from interviews after "has been on before" seen on 12-14. One
    interview-opened thread merged (t1136, "Nineteen Boats Entered", 23:43, after a five-ask chain: pool, two guests
    just on, a fourth Ruth), on the live parade story t1118, the editors' call. The rest (t1123, t1126, t1132, t1135,
    t1137) were bulletins and field reports on live stories, not resting ones. No desk seed copied a resting story.
  - "files under" fired once (06:28, slot 584, under t1004).
  - Not lower: "it stands" 16 times (14 on 12-14), rest asks 26 (22). The night's Harbour of Lights week and council
    eve left a narrow pool again.
- **Past midnight held:** the 00:11 special said "later today" for Thursday's council (10 day words in the scripts
  written 00:00 to 05:00, none wrong); no overnight repeat had "tonight" or "today" in its title.
- 108 mid-programme "good evening"s taken off (109 on 12-14): Haiku's habit, mended in code each time.

## Marina Row's titles, parts and credits (2026-12-15): built and tested, not yet aired

Watching the 12-15 Channel 8 evening the user found Marina Row ended abruptly, "about 20:30": the last side scene
cut straight into 5 minutes of trails, and the cliffhanger scene came after them (20:37 on the broadcast clock), then
straight into Tideline. Built the same evening (`entertainment/soap_cards.py`, docs/MARINA_ROW.md "Titles, parts and
credits"):

- **Opening titles** after the bumper (about 27 s): the four sets, empty, dissolving, then the title over the Row and
  "Episode N" with its title. A bumper with brief "titles", filled by `workers.READY_HOOKS` as the film's are.
- **End of Part One / Part Two** cards inside each break of the episode (`player.BREAK_HOOKS`, the cards as cues of
  the break, so the closing never lands between a card and its break; the bed silent under them, `MUSIC_CARDS`).
- **A sting** after the cliffhanger's last line, on the held shot (`workers.VOICED_HOOKS`), then **end credits**
  (about 35 s) over its set: tonight's characters and their actors, the writers, the music, Channel 8's card.
- **Trails after the credits** (`Show.trails_last`, producer.py), opening on the channel's ident (only trails after
  a closing: other shows' trails come before the presenter's goodbye and are unchanged).
- **The theme**: an original tune, code-rendered, piano arrangement chosen by ear 12-15 over fiddle and flute
  (audition in `data/contact-sheets/2026-12-15-marina-row-theme/`); cards approved on
  `data/contact-sheets/2026-12-15-marina-row-titles-credits.png`. Rendered once into data/soap/_theme (done
  12-15, about 20 s; never on the player's thread). The bumper's music is now the theme's first two bars
  (`assets/music/ident_marina.wav`, `jingle.ONSETS` for the logo), in place of The Inquiry's borrowed cello.
- **Open:** `assets/bumper_marina.wav` is re-baked from the new stem on the next run that plans the bumper (or by
  hand once no station is on air). No continuity voice over the credits: "continues tomorrow" would be wrong, as
  Channel 8 isn't nightly. Not yet seen on a running station: a scratch run of the 20:20 slot is the check.

## The 12-14 night reviewed (2026-12-15): clean, and the first real night on DeepSeek Flash 1214

Channel 7 on the real town, Monday 18:43 to 06:43 (`station-2026-12-14-1843.log`, `--obs`, no pictures). Reviewed
from the log, the call log (`data/llm_calls/2026-12-14.jsonl`, `2026-12-15.jsonl`) and `silencedetect`; no frames
sampled. **Clean:** 664 segments, 49 adverts, 0 s filler, 0 errors, worst p99 19.6 ms. Haiku 577 calls, 3 validation
fails, each right on the second attempt. All 14 OBS files have sound, none a silence over 3 s.

- **DeepSeek Flash 1214 (the alias moved on 12-14, see config.toml) held.** 75 calls, one retry (documentary_research:
  a timeline entry over its 300 characters). The replay's "about a quarter more output" is reasoning, not script:
  visible output per call is about 12-09's (special sections 292 tokens vs 273, outlines 1,253 vs 1,128, story desk
  923 vs 768), reasoning about double (sections 2,074 vs 1,050, story desk 5,517 vs 3,329; the editor's fell, 3,521
  vs 5,334). Every NEXT the story desk dated was a real weekday and date; no weekday slips from DeepSeek all night
  (two from Haiku, both dropped in code). The special editor is pickier: 4 specials, the documentary and 1 more
  after midnight, against 9 and the documentary on 12-09, every pass with a reason ("specials within the last seven
  days"). Read in full: "The Pool Figure That Isn't There", consistent and on the council rule (no figure before
  the January papers); two guests both say "January isn't a no". Channel 8 has not yet had a night on 1214.
- **The 12-12 fixes held** on a fog day with no ferry: the ferry was told tied up all night. One false flag: the
  23:05 weather gave *tomorrow's* timetable, `ferry_off_slips` asked again, and the second draft said outright that
  it hadn't run today.
- **Open, low: the rest check stands 14 times.** "is still a story just covered; it stands" 14 times (2 on 12-09),
  of 22 asks; most in the 23:00 rolling news (23:13 to 23:48), when fog and Harbour of Lights week left a thin
  pool. On air no worse than 12-09 (the 23:00 hour: 47 distinct titles in 61 news items, against 49 in 59); each
  costs a Haiku re-ask. Likely the looser tie of 12-12 (`9393a01`) firing where there is nothing else to tell.
  - **Traced and fixed 12-15 (`47133eb`, unaired): mostly one copy seeded by the desk.** At 21:50 the story desk
    seeded t1093 "Quay String Lights Still in Their Box Before the Parade" from Jasper Fowle's loose end, two hours
    after t967 (the boats' strings of lights) went to the pool until Friday. The writers kept taking the open
    t1093, and `_story_to_rest` told them it was t967: 28 of the night's 51 pool asks (none on 12-09, before the
    check), and five of the 14 rest asks that stood went back to it. `desk.seed` (the desk's and the senior editor's
    seeds) now checks `World.resting_copy` first: a copy opens nothing and its people join the resting story.
    Test: `tests/test_resting_copies.py`.
  - **Copies a writer opens itself, traced and steered 12-15 (unaired).** Ground truth from the night's merge
    lines: six writer-opened threads merged away, every one opened by an interview straight after "has been on
    before; asking again with what they said". Four were resting stories back under a new thread, about 12 items
    until merged (30 to 75 min): t1096 Bea Kowalczyk's second engine (t1020), t1091 Marjorie Pell's cannery
    history (t1027), t1090 Oliver Fenwick-Hale's wall money (t847), all unflagged (two words, too few for
    `resting_copy`); and t1099 Gerald Thorne's, flagged on t847, stood, and opened a thread anyway. (t1087 and t1092
    were the pool, a live story from another angle: the editors' call, not a leak.) Two changes, in the writers only:
    - `_guest_resting_story`: a guest on a resting story's people, sharing two words of its title (one was too few:
      "station"), ties a new or fresh item to it, so the rest ask steers it off. Steering only: never for filing,
      nor the desk's seeds (`World.resting_copy` stays as it was). Over the month's 76 news interviews it could tie 23
      against every thread (an upper bound: most were on established threads, which it never judges); the loose ones
      are places ("fire station", "cliff road", "harrow street"), each costing one ask.
    - An item that stands on a story it was told off, with no thread of its own, files under that story (status
      left alone) instead of opening one beside it; not on a guest's tie alone. A later re-ask taken (a
      self-correction, a calendar slip) can still bring back a script with no thread.
    Tests: `tests/test_resting_copies.py`. Next night: look for "files under" and fewer merges of new threads.

## Open Mic and seasonal Marina Row (2026-12-14): the 22:30 stand-up built and rehearsed dry, not yet aired

The user read the assessment of docs/CHANNEL8_PROPOSALS.md (the proposals are theirs; untracked) and chose two:
the stand-up at 22:30 and seasonal soap episodes. The other twelve are parked, each with its verdict, in TODO.md's
Channel 8 section, "to look at again once we've had a few more nights".

**Before its first night (the user):**
1. **The laughs: made, now listen.** Twelve takes are in `assets/laughs/` (made 2026-12-14 once the GPU was free:
   Stable Audio 3, small-sfx, 28 s for all twelve). Listen, and delete any you don't like; `uv run python -m
   entertainment.openmic laughs` makes only what's missing. **The show plays them on air from now on**, so this is
   also the licence decision: Stable Audio was kept off air for its licence on 12-06, and the user suggested it for
   this show on 12-14. To air dry instead, move the folder aside (the show logs it once).
   - Measured, not heard: each is its full length (3, 4, 5 s), levelled, unclipped, starts on cue, swells in the first
     second and tails off, and the four of a kind differ. Laugh to big laugh to applause runs tonal to noisy, as voices
     to clapping should. The short laughs are still going at 3 s and end on the 0.3 s fade: judge that by ear.
   - **Fixed before the first take:** `make_laughs` went through `sfx.generate`'s cartoon settings, which add
     "a single cartoon sound effect" to the prompt, steer away from any voice (the app's own notes say vocal sounds
     come out poorly with that negative) and cut every take to 2 s. `sfx.generate` takes `style`, `negative` and
     `longest` now, the cartoons' as defaults; Open Mic passes a room's. A test pins it (the old call fails it; a
     reworded comment, the control, passes).
   - **Made again, each take its own room.** The user: "each set of laughs sound very similar". One prompt and four
     seeds had made them so, measured as tone colour (40-band mean spectra) 0.967-0.991 alike within a kind, against
     0.87-0.93 between kinds. Each take now has its own description (`PROMPTS`): within-kind 0.944 laugh, 0.864 big,
     0.918 applause, and the big laughs' arcs 0.84 to 0.53 alike. Still closest: applause 2-4 (0.97-0.99, though
     their arcs differ) and laughs 1 and 3 (0.98). The first set is kept outside the repo for comparison only. A test
     pins a different description per take (every take the first room, or one description duplicated, fails it).
2. **By ear and by eye:** the ident's music (Channel 8's Wits music stands in), and the set (`set_openmic`,
   a placeholder painted from two colours) on a contact sheet.
3. `data/night_channel8.ps1` now runs 330 minutes (to about 23:20), for the 23:00 closedown. It is untracked.

**Built** (`entertainment/openmic.py`, docs/ENGINE.md "Open Mic"; tests/test_openmic.py, 23):
- **The night:** Des Kneebone comperes in the Harbour Lights' back room. Three locals and a visiting headliner,
  Des's spot, trails, and the closedown at 23:00.
  - **The locals** are drawn in code: not busy on Channel 7, not on Channel 8 lately, not on the mic for 60 days,
    and never a child (`openmic.CHILD_ROLE`, 2026-12-15, below).
  - **The booking** is one Sonnet call: each act's manner, seven to nine bits (set-up, punchline, tag), a closer,
    the headliner's name and home, and Des's gags.
  - **Fiction** (`writers.FICTION_SHOWS`): no set becomes a memory or the news. An act names nobody from the town.
  - **No film, no comedy:** on a night with no film, the 22:30 is the closedown (`openmic.rotation`).
  - **Through the producer:** every act airs, in order, even after a film that ran over (`Show.whole_order`); a word
    at the bar with the headliner is the backup past `loop_from`. With `loop_from` at the order's end the producer
    divided by zero as it looked one item ahead, which the film tests found first.
- **Engine:**
  - `workers.PRE_VOICE_HOOKS` and `workers.VOICED_HOOKS`.
  - `World.openmics`.
  - High Water's `_lately_on_channel8` counts the comics.
  - **The Late News** no longer ends the evening: its close's own brief said "Nothing follows but the end of Channel
    8's evening" while the generic close said "Open Mic follows at 22:30". It now hands back to Channel 8.
  - Three tests changed on purpose: the film's slot now hands over to Open Mic (`test_movie_night.py`: 22:35,
    The Late News's close, and that test's name), and the editor has one more programme (`test_creative.py`).
- **Seasonal Marina Row** (`soap.SEASONS`, `soap.season`): the episode planner hears of the country's occasions
  near tonight (Christmas from 14 December), never the town's own events. The scene writers hear of it too: their
  TOWN CALENDAR says nothing is on in town and to make up no festival. 3 tests.
  - **Rehearsed once** on a copy of the town: "Tamsin Has the Flu" answers the last cliffhanger and keeps the arc, and
    Christmas colours it from the street's own homes (a hamper to soften Queenie, the Mermaid's raffle prize "a frozen
    turkey, since before he was born", Queenie's card list). No town event came in.
  - Its first attempt hit Sonnet's 32,000 tokens and failed validation, and the second came good. **The before arm
    did the same** (the same copy of the town with no season line: 5,060 in / 32,000 out, then "A Place Laid, Nobody
    Coming"). So it is not the season: **open, found on the way:** tonight's Marina Row plan runs out once before
    it succeeds, a second Sonnet call (about three minutes) a night. The 12-04 and 12-07 nights didn't hit it.
    **2026-12-15: it is thinking, not a long episode.** Sonnet thinks at effort high and that counts against
    max_tokens: the first attempt returned 2,891 characters for 32,000 tokens, the second 10,056 for 23,289.
  - **The `knows` cap threw a good episode away (fixed 2026-12-15).** On the voiced scratch evening the second
    attempt was a whole nine-scene Christmas episode (the pudding stirred, Harriet's hamper), rejected because scene
    9's `knows` ran to 249 characters against 240; the stand-in aired, and only 3 of its 13 scenes touched the
    season. Of 20 plans in the logged calls, 5 failed on `knows`; 8 of 267 ran past 240, the longest 265. `knows`
    now has 320 and is cut at a word past that (`_clip_words`, as `Arc.turning_point`); it is read only by the
    scene's writer. A test pins the real 249-character text whole and a runaway cut; 2 mutations killed (the cap
    back at 240, the clip removed), the comment control surviving. The suite passes: 1,691.
  - **The plan's room grows with the arc (fixed 2026-12-15): `soap.PLAN_TOKENS` 32,000 → 48,000, `PLAN_TIMEOUT_S`
    420 → 540.** Every logged first attempt since 2026-11-14 (same model throughout): 8-15k tokens out at arc
    episodes 1-2, 18-26k at 3-4, and at 5 about 31k of thinking before the JSON began, at 115 tokens a second. The
    prompt didn't double, but thinking more than doubled: what grew is what it must juggle (the last three episodes
    634 → 1,980 characters, the open threads 870 → 2,238; the season line is 414 and the no-season arm above capped
    too). Sonnet 5.5 refuses a separate thinking budget (`budget_tokens` is a 400), so room and effort are the
    only levers. **Measured:** the logged episode-5 call replayed 4 times at each effort, max_tokens 64,000, the
    plans read blind before unblinding. High: 25.0k, 34.5k, 29.9k, 29.5k out, 211-294 s, all inside the new room.
    Medium: 3.7-4.0k (it barely thinks), 33-36 s. Read blind, the three best were all high (each answers who is
    behind the green door, hits the three arc beats and files Queenie's 'just the Loft'); the medium plans were
    middling, and one never answered the cliffhanger and contradicted itself. One high plan seated Sal both behind
    the door and at Queenie's tea at four. **So effort stays high: the thinking buys the continuity.** Episode 6
    may need more; 48,000 leaves about 13k above the highest seen.
  - **`Episode.summary` failed a whole plan past 600 (fixed 2026-12-15)**, as `knows` did. 2 of the 8 replays ran
    over (691 and 603), one of them the best plan read; 1 of 27 logged plans failed on it, and the median is 541.
    It is read by the next episodes' planner (`_previously`) and the creative editor. It now has 800 and is cut at
    a word past that (`_clip_words`). A test pins the real 691-character summary whole and a runaway cut; 2
    mutations killed (the cap back at 600, the clip removed), the comment control surviving. The suite passes:
    1,694.
- **Mutations:** 30 of 30 killed on Open Mic and the Late News, and 5 on the seasons, with the no-op controls
  surviving. The suite passes: 1,688.
- **A child was booked as a stand-up (fixed 2026-12-15).** Both voiced scratch runs booked "Lily Bramwell (Child,
  guy competition entrant)" for 22:30 in a pub. The draw said "grown-up residents" but filtered with
  `world.is_teen`, which is for casting teenage voices and has no "child". `openmic.CHILD_ROLE` now keeps out a
  child, a kid, a toddler, a baby, an infant, "aged 9", and a role that STARTS "boy" or "girl". It matches one of
  the real town's 2,153 people (Lily). "Children's party entertainer" and the author of "The Post Boat Girl" stay
  drawable, and a test pins both halves; 3 mutations killed (the guard removed, widened to `child\w*`, boy/girl
  anywhere), the comment control surviving. Tonight's real draw from a copy of the town: Ada Kinsella, Enid Marsh,
  Ivor Penrose. The suite passes: 1,690 (one of the two new tests is 47133eb's).

**Rehearsed dry, five times** (an in-memory copy of the real town; the real booking and writer; no voices, no
sound, nothing written to data/). The Channel 7 station was on air (12 hours from 18:43, `--obs`), so there was no
voiced scratch run: it would have played into the cable OBS was recording and taken the live station's CPU. What
the rehearsals changed:
- **The writer marked no laugh at all.** `writers._COMMON_RULES` tells every writer "no brackets", the same shape
  as the earlier per-turn prompt conflicts. Open Mic's rules now amend that clause, and a test pins it.
- **The writer still left the marks off two sets in three, asked again or not.** So the laughs come from the booking
  (`openmic.heard`): a laugh after the line that says a booked punchline, a bigger one after its tag, and applause
  as an act comes on and after their closer. The model's own marks still count.
  - On the last rehearsal: 0 marks in either set, and 16 reactions placed in each, every one on a punchline, a tag,
    an act coming on or a closer (read line by line in rehearsals 4 and 5). About 16 canned reactions a set from four
    takes of each kind: judge the density by ear on the first night.
- **`writers.wrong_mouths` gave Des a line of the act's.** "They said, Gwendolyn, it's beautiful" names her, so it
  looked like someone talking to her. The pre-voice hook gives back to the act any Des line between their first and
  last.
- **Too short.** Five bits, said a line each, ran about 100 s. Bits gained tags, and the acts went from two locals to
  three: about 227 s a local and 195 s for the headliner, which the voices' 2.29 words a second puts at about 23
  minutes, plus breaks and trails.
- **The material is good:**
  - Ruth Caddick budgeting six laughs "and a small contingency for pity".
  - The headliner's sea, "a very big puddle with management".
  - A knitted lighthouse that "looked like a very thin barber… I think she's grown it out".
- **Each booking took 52 to 103 s on Sonnet.** Booking opens at 19:00.

**Taken by default** (the questions went unanswered; each is easy to change): Des comperes, so he is on at 18:00
and 22:30; three locals (`LOCALS`), where two were offered; the set is a placeholder; the show is fiction, so the
town never hears of a set.

**Open:** not aired; a voiced scratch run (after the Channel 7 station ends); the laughs made but not yet heard
by the user; the set's art and the ident's music; what the producer does with the real lengths on air.

## The 12-06 night reviewed (2026-12-07): cut short at 23:10, and the result stacked by the sport

Channel 7 on the real town, Sunday from 19:01 (`station-2026-12-06-1901.log`, `--obs`, no pictures: ComfyUI is parked,
so `data/night_channel7.ps1` now has `$pictures = $false`). The machine was switched off by accident at about 23:10, so
the log ends at 23:10:45. **Nothing was damaged:** `world.json` was saved that minute and loads, there was no temp file,
the town lock is the operating system's and went with the process, and all seven recordings were closed (the last at
23:06). Clean until then: 254 segments, 0 s filler, no errors, all from the model; three interview validation fails,
each right on the second attempt.

- **Fixed (tests: `tests/test_review_2026_12_06.py`; all pass): the result stacked in the 21:00 news.** The 12-05
  fix kept the result off most laps, but its 2 of the last 20 still let two bulletins lead on "Tides Beat Stannock
  Three Nil At Home" with a report between them and the sport's own slot straight after (21:10, 21:12, 21:12:26),
  and at 21:47 a bulletin on it, the sport, and a bulletin on it again. The sport's slot didn't count and nothing kept
  results apart. Now (`writers._result_had_its_turn`, `_sport_ahead`) the sport's slot counts towards the 2 of 20; no
  item leads on a result within 3 items of one (the sport's included); and the items up to 3 before the sport (the
  news's order puts it straight after a bulletin) leave the result to it. Replayed over the night's news archive,
  three of its five result bulletins are asked away (four counting 114's real place, two items before the sport),
  leaving one between sport slots. `test_one_result_is_still_news` (12-05) now has three items between its two
  results, as a result straight after one rests on purpose.
- **Fixed 12-07: the ferry's low-water gap told as the night's end.** At 22:15 on The Last Ferry (vox pop slot 210)
  "the Saltby ferry has stopped for the night", in the 22:09-23:49 gap with a last boat at 23:50: asked twice, it
  moved into Miles's intro and stood (once in ten nights since 11-22). `tides.ferry_now` now says, in a gap whose
  next boat is the last, "stopped for the low water only, NOT for the night: one more crossing to come", and before
  such a gap "a pause for the low water, not the end of the night".
- **Fixed 12-07: any story told twice with one item between.** "Lifeboat Ramp Greased Ahead Of Winter Launches" either
  side of the 22:56 sport, and bulletin, report, bulletin on one story 22 times in the last nights' archive: the 2 of
  the last 4 let it, and the sport wasn't counted. The user's balance: an ordinary story told the same way twice is a
  repeat; a big ongoing event gets much more, told new ways. `_same_story_again` on the news now:
  - ordinary story: not within 3 items of its last (the sport's slot counts), bar the report or interview straight
    after its bulletin (the package); at most 2 of the last 8;
  - big story (broke as breaking news today, or the council's business the night it sat, by tonight's motions or
    `chamber.voted_story`): free for 2 h after it broke as before; then back with one item between, as another kind
    of item inside the 3, up to 3 of the last 6. A story at its peak is not big (today's two: a darts score and a
    bandstand session).
  Replayed (`_same_story_again` over each night's news in order): 19 of 110 items asked for another story on 12-03
  (council night keeps about 37 of its 50 council items), 22 of 104 on 12-05, 9 of 62 on 12-06. Morning Tide keeps
  its once-in-8. Tests: `tests/test_review_2026_12_06.py`; three older ones changed on purpose (11-23 rest, 12-03
  rest, the hake report in `test_desk_breaking`, which the story rest now catches first). Unaired.
- **Open:** the 12-05 "today past midnight" fix is still unaired (the night ended before midnight).

## The sound of the place (2026-12-06): ambience under location shots

A report from the quay was a voice over the bed. Now each location backdrop has a loop of its place, played under the
picture: `newsroom/ambience.py`, described in docs/ENGINE.md, "The sound of the place". On by default
(`[broadcast] ambience`; `--no-ambience` for a run). Tests: tests/test_ambience.py.

- **Made in code**, by the user's choice (Stable Audio stays off air for its licence). A room's talk is residents' vox pop
  lines from the cache: the user heard the code imitation of talk as "weird alone".
- **Approved and on air, all 13:** harbour, coast_road, pub (data/voice-samples/ambience-pilot; "all good, carry
  on"), then seafront, street, country, estuary, chamber, hall, cafe, church, crowd, industrial
  (data/voice-samples/ambience-set; "all ten"). The chamber's chairs first creaked "more like a fart": a steady low
  buzz. `creak()` is now uneven stick-slip ticks ringing the wood at 1 to 3.5 kHz (approved alone,
  data/voice-samples/ambience-creak), used by the chamber, hall and church.
- **Encoded seams:** Vorbis noise makes the hall's and the crowd's seams about four ordinary steps, within the noise
  inside the loops (the hall has 0.08% of points rougher), about -55 dB on air.
- **Checked:** a scratch run on templates (Channel 7 news): the harbour loop came in as Miles took over from the wall
  and went at the studio, every slipway report; worst p99 10.6 ms. The on-air level matches the audition (15 real
  lines' gated RMS, median 0.085 = `VOICE_RMS`). Not checked by ear on the cable, nor on Channel 8.
- **The TV movie** (Channel 8, 21:00) gets its scenes' loops too: its sets are the town's backdrop ids
  (`movies.SETS`). Marina Row's own sets and Wits' function room are dry.
- **Open:** rain under exteriors when the forecast says so; the loops at night (the harbour has its gulls at 3 a.m.,
  `v.tod` would gate it); whether the music bed should drop out under a loop.

## The 12-05 night reviewed (2026-12-06): Saturday's result every lap, and four smaller slips

Channel 7 on the real town, Saturday 21:05 to Sunday 09:05 (`station-2026-12-05-2105.log`, `--obs`, no pictures,
`data/night_channel7_nopictures.cmd`). Reviewed from the log, the call log, the cache, silencedetect and contact sheets
(`data/contact-sheets/2026-12-05-channel7-v2`, frames sampled, not watched).

- **Clean:** 708 segments, 0 s filler, every item from the model, one validation retry, worst p99 13.8 ms. The 14
  recordings (about 4 h 50; the news and the overnight repeats aren't recorded, by design) have no gap over 2.5 s,
  about -27 dB. The annals for 12-04 (21:08) and 12-05 (00:06, 8 stories from 171 pieces) were written; the editors'
  meeting kept Cyril Dunmore, Dev Ramachandran and Iris Tregenza off Channel 8. The ad-break fix (`b2a827d`) held: 36
  breaks of 32 to 60 s, no advert twice in one. **The first real lore pass** (21:12, on the story desk's route) read
  28 Nov to 4 Dec and replied `{"facts":[]}`; the next, on Saturday 12th, reads 5 to 11 Dec.
- **Fixed (tests: `tests/test_review_2026_12_05.py`; all 1,555 pass):**
  - **The day's result led the news every lap** (`writers.result_led`, `_result_had_its_turn`). "Tides beat Stannock
    three nil" opened about 25 bulletins from 21:13 to 23:53. A bulletin has no story of its own, the briefing's sport
    line says "(today)", and at one in each lap of about four items the same-story check (2 of 4) never tripped; told
    not to repeat the headline, the writer gave "Tides Win Three Nil and <the story asked for>", filed under that
    story. A result is now one subject, like the weather: once 2 of the programme's last 20 story items led on one,
    the prompt says "NOT THE SPORT" and a result-led reply is asked away from once: about two story items in twenty
    may lead on a result (last night, 27 of the evening's 56 bulletins did). A result is a club by its capitals with a
    result word, in the headline (155 of the 8,490 headlines in the call logs; one of the 56 bulletins led on the
    result without it in the headline). Earlier Saturdays (11-21, 11-28) looked similar from their logs, not counted.
  - **The overnight repeats counted copies** (`workers.repeat_segment`, `_headline_key`). Six cache copies of "Tides
    Beat Stannock Three Nil At Home" were six candidates, each new to the recent list: fourteen airings from midnight
    to six. One copy a headline now (the latest, whatever its type), and the recent list holds headlines, compared by
    their words, so "... Wreckers Fall Short" and "... as Wreckers Fall Short" wait for each other. Replayed on the
    night's cache (181 draws, 00:00 to 06:00): 55 pieces, the most aired six times (the night: 14), none twice
    running, and the fresh list never empty (33 to 55 to choose from).
  - **"Today" after midnight** (`workers._DAY_TURNS`): "beat Stannock Town three nil at home today" aired on Sunday.
  - **A caption kept a drifted job** (`writers._keep_to_record`): the log said Tobias Penrose's record (harbour hand)
    was kept on screen, and "Tobias Penrose, Boathouse Keeper" aired at 22:44: the check looked for "boathouse keeper,
    Penrose boathouse" in the caption. It now looks for the job without its place.
  - **A re-ask over words brought back a chat** (`writers.back_on`, `_unless_back_on`). At 07:53 the sofa, asked again
    over words said aloud, gave 07:20's "Greymouth Academy Pupils Raise Money for New Books", which aired. `back_on`
    now counts a subject the programme had today (as the first asks judge it) as well as a story just covered, and the
    re-asks over words said aloud and a question to nobody keep the script before if their reply goes back (so, rarely,
    that script airs with its working words: the lesser slip). None of the five has yet met the model or aired.
- **Open, not fixed:** Morning Tide's sofa invented the Town Hall clock's 150th birthday, with a plaque at 14:30,
  "from the diary" (the diary was empty: "Port Wexley's Quiet Diary" three times); six "a lone X keeps turning up"
  chats and five quizzes. Morning Tide's window is daylight at 06:16 while its lifeboat inset is night. 127 "good
  evening"s taken off by the code. The overnight pool was 61 items (the night began at 21:05).

## New Year begun: Midnight at the Harbour Wall (2026-12-05)

Step 2 of docs/NEW_YEAR.md's order of work, its first programme end to end (`newsroom/newyear.py`, beside
christmas.py and registered the same way).
- **The grids:** on the 31st The Last Ferry runs to 23:30 and the late news goes; the 1st opens with the harbour
  wall's last half hour, then the overnight. Keyed on the calendar's new "New Year's Eve" and "New Year's Day"
  events (the Dip keeps its own line).
- **Midnight at the Harbour Wall**, 23:30 to 00:30, one show id in both grids so it carries on through midnight:
  - Dana on the wall, Miles in the crowd, on the harbour at night.
  - Once each, before the loop: the lifeboat coxswain on call, and the harbourmaster by radio from the fireworks
    barge.
  - A loop of open subjects in two sets (links, a question, a guest), every brief reading right on both sides of
    midnight. The prompt says 2026 and 2027 by name.
  - The countdown pinned at 23:59:50 (`writers.countdown_script`, built 12-04), and `fireworks=("00:00", "00:20")`.
- **The laps budget:** `uv run python -m newsroom.newyear`. With one set, 26 laps in the hour at half targets, each
  subject four times; with two, 13 laps, each about twice.
- **Two engine fixes:**
  - A programme across midnight remembers its half hour before it, in the memory and the repeat check
    (`writers._its_days`). The day rolls when an item is written past twelve, so Midnight on the Quay forgot its
    first half hour too.
  - At 23:45 the writers were told midnight's fireworks were over: `schedule.on_location` compared "23:45" with
    "00:00" as strings.
- **Not done:** Coastwide's and The Last Ferry's New Year's Eve, New Year's Day's versions (Morning Tide, the Dip on
  the seafront, The Year Ahead), the Town Hall clock's strokes and the held shot before the countdown. The ident
  baked on the scratch run (`assets/bumper_harbourwall.wav`, untracked): choose it by ear.
- **Scratch run** (templates, `--clock "2026-12-31 23:50"`, 17 minutes): the countdown pinned eight minutes ahead,
  held 18 s and said from 23:59:50 on the second; one opening, no restart at midnight; the fireworks over the
  harbour from 00:00; no errors. The countdown's caption reads "Happy New Year" from "Ten".

## Four open decisions taken (2026-12-05)

The user chose all four recommendations.

- **A saved Coast Road route the map turns down is mended, not replaced.**
  - `travelogue._mend` is one call (the route planner's, Sonnet). It is shown the saved route and the map's
    complaints, and told to change as little as it can.
  - The result is checked as a new route is, then kept beside the saved one as `<host>.mended.json` for the user to
    read. If it can't be mended, a new route is planned as before.
  - Tried live on Lorna's saved route, which still fails three legs: the mend left no trouble and kept every leg's
    title and nearly all its people. Leg 1's first two stops swapped so she reaches the ferry last, leg 3 crosses
    back on the ferry first, and three stops' places moved.
- **DeepSeek Flash thinking gets 32,000 tokens for every call** (`config.toml`, from 16,000). The per-booking
  overrides on Wits, The Slipway and Tideline are now no-ops.
- **The Sunday review names the quiet days.**
  - `review.quiet_days` gives the days before tonight with no page in the annals, or one that moved no story.
  - Their names go first in the details, with "Say the week had its quiet days, in a line; don't stretch the other
    days' stories over them". No extra calls.
- **A town lore bank, approved and growing** (`newsroom/lore.py`).
  - **The seed:** `newsroom/lore.toml`, 40 facts that agree with the canon, with nothing about living residents or
    the station. Approved by the user on 12-05; change it only with their say.
  - **What the town adds** is kept in the world (`World.lore`, each dated and sourced):
    - a documentary's timeline entries from before its year that aren't on record, when it is recorded
      (`documentary.record`);
    - once a week, a back-office idle pass (`lore.due`/`grow`, one Flash call on the story_desk route) over the
      week's annals pages, keeping at most 3: a first, a record, a tradition begun, a story's end. `lore_grown`
      is marked before the call, so a failure waits a week.
  - **Who draws on it:** Wits' local round (`quiz._past`, 20 a night) and High Water's Harbourmaster's round (12 a
    night, "THE TOWN'S PAST" in the booking). Each draw is seeded on the date and the programme.
  - **The command line:** `uv run python -m newsroom.lore [--world PATH]` lists the bank; `--drop N` takes the town's
    Nth addition out, and is refused while a station holds the town.
  - **Not kept twice:** a fact is already known if it has a kept fact's first eight words, or 60% of its words in
    one (40% if of the same year). None of the seed's 40 counts as another. A documentary's entries about itself or
    the archive ("the documentary's framing dates ...") are skipped, and so is anything from 2026 on
    (`ON_AIR_YEAR`), so January's documentaries don't make December's news lore. The 16 documentaries made so far
    add nothing: their background is the founding and the cheese wheel, both in the seed.
  - **Live tries** (an in-memory copy of the town, the real annals). The first prompt kept 2 a week, including "Ivy
    Marchetti signed off Bernard Moss's red spinnaker trial" and "2026: In 2026, ...". The prompt now asks "would a
    pub quiz ask it in 2036?", bars routine sign-offs, trials, inspections, meetings and sales, and the year is cut
    from the sentence. The weeks to 21 and 24 Nov then kept nothing; the week to 5 Dec kept "The Saltby Wreck came
    home to the Tidewater in Port Wexley" on one try and nothing on another.
  - **Tonight:** the real town has no `lore_grown`, so the first station run makes the weekly call at its first
    idle moment (one Flash call, about 4k in).

## The film's ad breaks filled to their seconds (2026-12-05)

Quorum's breaks on 12-04 ran 80-95 s of the 120 asked. Dead Reckoning's on 11-24 ran 182-187 s of 240.
- **Why:** `adverts.break_segment` took one advert for each 30 s asked (BREAK_S_PER_AD), but the pool's 40 adverts
  run 15-31 s, 22.5 s on average.
- **Effect:** each film ended early, and the time left over aired after the credits as one-minute breaks back to
  back: five on 11-24, three on 12-04.

**The fix:**
- A break planned at LONG_BREAK_S (100 s) or more is filled to its seconds (`_fill`): adverts keep going in while
  one fits within OVER_S (10 s) of the target, at least two, and none twice. `AdPool.pick(max_s=, skip=)` picks only
  an advert that fits, so none is marked aired and then left out.
- On the real pool: 120 s gives 113-130 s, 180 s gives 184 s, and 240 s gives 243-249 s.
- The minute breaks used everywhere keep their two adverts (about 45-55 s): the station's pacing was tuned to them.
- High Water's and The Slipway's two-minute breaks now run about two minutes instead of about 90 s. Both shows fit
  their closing in code.

**A second fault found on the way:**
- On Windows `time.time()` steps every 15 ms or so, so the adverts of one break were stamped with the same airing
  time, the tie went to chance, and an advert could come round twice in a break.
- Airings are now stamped strictly in order, and a break skips the adverts it already holds.

## Channel 8 books nobody busy on Channel 7 (2026-12-05)

On 12-04 the Kettle's On booked Dev Ramachandran as its cook while he was in three of Channel 7's stories. The
editors' meeting asked for him off Channel 8 only after the booking. The Kettle's PEOPLE was its forty most-seen
residents, which is Channel 7's busiest.

**The busy list.** `creative.busy(world)` gives each name with a reason, and the reason goes to the log only. It
covers:
- the people in Channel 7's open stories, both the board and the pool;
- whoever is booked on Channel 7 tonight (`meeting.news_people`, what the senior editor brings to the meeting);
- whoever a meeting in the last week asked to keep off Channel 8 (`meeting.kept_off`). This is read from the
  actions' words ("Keep … off", "Book … on no Channel 8 programme", "Not … on the sofa"), so "Promise no figures
  for …" doesn't count.

On an error it returns `{}` and the booking goes on.

**Where it applies:**
- The Kettle, The Slipway and Tideline leave the busy out of PEOPLE, and name them (no reasons) as BUSY ON
  CHANNEL 7.
- A Kettle booking of a busy cook or sofa guest is asked once more with the name, then the stand-in takes over.
- The Coast Road leaves them out of PEOPLE only, since a route runs for weeks.
- High Water's draw leaves them out, falling back to everyone (logged) if that leaves fewer than two.
- Wits' teams are the darts pubs' fixed regulars and are left alone. Saved Coast Road routes keep whom they meet.

**On a copy of the real town:** 65 people are busy, and 22 of them came out of the Kettle's top 40 (Dev, Brenda
Fisk, Dolores Finch, Marjorie Pell …). Two cooks were still on the list. One live booking chose Bridie Kellaway,
who cooks at the Crown at Saltby, with Oscar Lindqvist, a harbour-office tide reader, on the sofa. Neither is busy.

## High Water's prizes and climbers (2026-12-05): the game was right, the briefs didn't say why

The creative editor's 12-04 remarks said the tide narration "contradicted the game": Sybil "washed off step five" and
restarted "on step eight", and Sylvie held the step-11 prize, then took home the step-8 one. Played out of
`world.highwaters`, the game had done exactly that.
- A prize in hand is the best one at or below the climber's step, so slipping from 11 to 10 lets the cake go.
- A soaked climber starts on the first dry step, so with the water at 7, Sybil restarted on 8.

The round briefs said neither, and Des's own summaries ("on step ten, with the step-eight coffee and bun prize in
hand") were right.

What changed (`highwater_show.py`):
- `_turn`: a slip below a prize in hand says it is let go and what is in hand now.
- `_round`: a soaking onto a higher step says the water covers the steps below and the wave carried them.
- **The climbers' fact sheet.** The booking now books two to four facts per climber (`Sheet`), from THEIR RECORD
  (`_record_of`: role and memories). The meet items use them, and every item gets them as THEIR FACTS, fixed for
  the show. On 12-04 Sybil's twenty years became eleven. A live booking on a copy of the town gave "Thirty-one
  years at the cobbler's bench on Main Street." and "Known for mending the lifeboat crew's boots for nothing."
- **Climbers.** `climbers` pairs a bold climber with a cautious one where the pool allows. Both were bold on 12-04,
  so every question was hard.
- **Question shapes.** No two questions in a night share a shape.

Not aired yet.

## Wexley Wits and the editor's notes (2026-12-05): the rules said the opposite

The creative editor marked Wits "weak" on 11-24 and again on 12-04: its notes were ignored. The notes reached the
booking, but three other things stopped them working.

- **The prompt contradicted the notes.** General knowledge asked for "the kind every pub quiz asks". The news
  round wanted "the answer in the headline as given", which made each question a headline with a hole in it.
  THE TOWN'S PAST was the last fifteen stories to close, all of them that week's news. The rules are rewritten
  (`quiz._SYSTEM`), and the editor's notes now come before them. THE TOWN'S PAST is now the founding, the
  landmarks, the documentaries' history and stories closed before this week (`_past`). RECENT QUIZZES now
  shows the answers.
- **Who Said That couldn't be fixed by a note.** It is built in code from `memories[].said`, which holds the
  writer's note of a visit ("Shows both the harbour log ... on the title card"). A memory now keeps a `line`:
  one sentence the guest spoke on air. It comes from `world.quotable`, which takes a whole sentence of 6 to 28
  words that isn't a greeting or a question and doesn't name the guest, nearest the note. Callers' lines are
  picked by `writers._own_words`. The quiz reads only `line`. Memories before today have none, so the bank fills
  the round until a week of lines builds up. Run over last week's cached scripts, the picker gives real lines,
  such as "I hire out ladders for a living, I'm not going to climb down one."
- **The editor never saw the tiebreak.** One was booked every night, but it was stored only when it was played.
  It is now kept as `booked_tiebreak` and shown in the digest. The digest and `decides` also say that Who Said
  That is code.

**Replays.** I replayed the booking twice each, with the old prompt and the new one, on a copy of the town
(nothing written).
- The old prompt gave Canberra, Moby-Dick, "Which lights are still dark?" and councillors' wards.
- The new one gave odd-fact general knowledge, news questions that name their place and people, and a local
  round of landmarks.
- But two news answers came from stories that hadn't aired: the juggling club came from a story's NEXT, and a
  third mitten from a story not yet covered.
- One of the four runs used all 16,000 tokens thinking and returned nothing, so the booking now gets 32,000.

**Changes after the first replay:**
- The news round gets the start of what was said on air with each headline (`_week`, `_told`), and is barred
  from the open stories and their NEXT.
- THE TOWN'S PAST adds the clubs, the darts league and its pubs, and the documentaries' history from before the
  station's year. Its old stories are a draw seeded on the date.
- RECENT QUIZZES bars answers only in general knowledge and pot luck.

**Second replay**, a week on, with the first replay's questions as recent: the news answers were all from what
aired (the cable under the Quay Steps, pigeons in the town-hall clock tower). The local round leaned on the
clubs (Wexley Gulls, the rowing club, the Lugger "named after a small sailing boat"), and both runs asked much
the same. The town has only two history facts from before the station (1871, 1890), so the local round will
circle until it has more.

Open:
- The local round's small pool: met by the lore bank (12-05, at the top).
- Who Said That stays bank filler until a week of `line`s is kept. The digest tells the editor how many lines
  were real.
- Watch the next real Wits.

## Channel 8's shows past their plans (2026-12-05): bigger plans, booked backups, then trails

From the 12-04 night's "loops past the plan" (below, What went wrong 2). Read in the log and the call log: Tideline's
plan filled about 15 of its 20 minutes and five notebook moments chosen in code filled the rest (two collided with the
booking: "what it eats" was sequence 2's fishing, "where to watch" a second close; and the planned December sequence
aired as a retelling of sequence 2 with Ruth's line in Rowan's mouth); The Slipway's booked items ran at about 0.6 of
target and seven stock bits filled 10 minutes; Marina Row's plan booked seven side scenes and three stock quiet
moments (the editor's banned weather and photographs) came after. The user chose "bigger plan, then trails".

- **Built** (docs/ENGINE.md "A show's trails"): `Show.trails`, the producer's one break after the order, the player
  filling it to land the closing on time (`continuity.trails_break`: the programme card first, adverts two at a time,
  a card between), `schedule.TONIGHT` for an order from tonight's booking.
- **Tideline**: six sequences, three backups booked with the plan, a break after the third meeting, trails, the close;
  each sequence and backup told what the other items tell; Rowan never "Rowan" in narration (replayed over the two
  logged nights: the one real case); a sentence said word for word earlier goes (`entertainment/said.py`, moved from
  travelogue; on the replay four items lost a sentence, none emptied); booking at 32,000 tokens. Found on the way:
  `WILD_ROLE`'s `\bcounter\b` and `WILD_SAID`'s `\bseals?\b` were backspace characters and never matched; now they do,
  with the hardware shop's "counter assistant" kept out (it newly lets in Ruth Hallam, Eamon Trask, Hannah Doyle and
  a few swimmers who have talked about seals).
- **The Slipway**: more messages and four bits booked, one of each kind (try it, quick-fire, Elis explains, would you
  rather; the last two the backups); Elis's list, the plan, Tegan's week and who won the week gone (they invented the
  town); a missing kind is the stand-in's; booking at 32,000 tokens.
- **Marina Row**: as many side scenes as booked, then trails; a quiet moment only if the order was planned before the
  episode was booked (logged "isn't booked yet").
- **Tests**: tests/test_trails.py and each show's; the whole suite passes.
- **Scratch runs with the model, the same afternoon** (`data/trails_scratch.cmd`, logs in
  `data/trails-scratch/<label>/console.txt`, UTF-16 from PowerShell's Tee-Object: read with `iconv -f UTF-16LE`):
  - The first pair taught little: from 18:22 High Water ran its whole order to 18:39 and The Slipway closed before
    its bits; at 20:40 the real town's rotation gave The Coast Road. **Marina Row** (from 20:08, Wits closing at once,
    so thirty minutes): eight scenes, the six booked side scenes (a break after three), 307 s of trails opening on
    the programme card, the cliffhanger; the episode was booked a few minutes in, and the order followed (logged
    "isn't booked yet").
  - **The Slipway** (clock 18:30): every booked item, more messages and two bits; the two backup bits were cut, no
    trails needed; goodbye 18:59:30. Editor "fair": the try-it's result was wrong (a half-twisted strip cut down the
    middle), a message read twice, a few made-up town details. Flash's booking failed twice on a challenge over 160
    characters (Sonnet booked it).
  - **Tideline** (clock 20:40, on `data/trails-scratch/tideline-world.json`, a copy with The Coast Road's leg 1
    dated 12-04 so it was Tideline's night): every sequence and all three backups, the close at 20:59:13, the film at
    21:00:04, no trails needed after a 1½-minute wait for the booking. No re-ask or word-for-word cut was needed.
    Editor "fair" (12-04: weak): the December sequence aired, but the residents retold the backups' material (the
    plastic-bag pup, the hollows in the shingle, the gale three or four times), and the backups after the dusk
    sequence took the day back to low water.
  - About $3 at list prices for the four runs, against $1.50 estimated: the two false starts, and Sonnet standing in
    for Flash's failed bookings (The Slipway's and The Kettle's On's).
- **Fixed after them** (not yet seen with the model): the backups' subjects are told only to the backups (shown to
  the meetings as things to leave alone, the residents told them); backups are booked out of the day's order, no
  time of day, light or tide; the creative editor is told six sequences and three backups that air only with time to
  spare (it remarked "the format promises five"); The Slipway's try-it and explains bits book the real result and the
  right answer, which the presenters keep to; its challenge may run to 240 characters, cut at a word past that.

## Channel 8's evening of 2026-12-04 on the real town: clean, Quorum whole, High Water's steps wrong on air

The first real Channel 8 night since 2026-11-24. `data/night_channel8.cmd` (clock 17:50, 300 min, `--obs`), started
18:53, exit 23:53. Backup `data/world.backup-2026-12-04-1853-pre-channel8.json`, log
`data/logs/station-2026-12-04-1853.log`. The broadcast clock ran 1 h 03 min 52 s behind the log's times.

- **The running:** 183 segments, 64 adverts, 0 s filler, one `gap:` line (at start-up); worst p99 7.6 ms. Audio into
  CABLE Input all night. OBS saved every programme to its own file in `E:\recordings` (`2026-12-04 18-53 Goodnight`
  to `23-33 Goodnight`, nine files); `silencedetect` (-50 dB, 3 s) finds no silence in any of them.
- **On time (broadcast clock):** High Water 18:00:19, The Slipway 18:28:53, The Kettle's On 18:59:15, Wits 19:59:02,
  Marina Row 20:18:04, Tideline 20:38:38, Quorum 20:59:26, the closedown 22:29:55.
- **Quorum, first time on air:** ident, titles (21.8 s), all 38 scenes (40 written, 2.5 and 3.6 cut for length on
  11-23), breaks after scenes 10, 20 and 30 of 95, 80 and 94 s (11-24's were 182-187), credits 43.6 s at 22:26:43,
  three short breaks, the closedown. The Late News didn't run (a long film), so it still hasn't aired on a real night.
- **Model calls:** Haiku 125 (2 failed), DeepSeek Flash 17 (1 failed), Sonnet 5, other Anthropic 10. 105 items by
  the model, **no templates**. Each failure came good on the second ask: Tideline's booking (Flash hit max_tokens,
  15,913 reasoning), a Kettle call (validation), a Marina Row scene (1 line of the 4 wanted). The Slipway's links
  slot 37 had an August fixture caught as a sport slip and asked again. Marina Row's plan and its rewrite after the
  creative editor's notes took 194 s and 174 s on Sonnet at about 25,600 tokens out each (11-24's was 30,035).
- **The meeting:** the senior editor caught that Dev Ramachandran (tonight's Kettle cook) is in three Channel 7
  stories; the creative editor agreed: the Kettle aired as booked, Dev off Channel 8 for this week and next.

### What went wrong

1. **High Water slot 14 (round 3): the steps on air were wrong.** The first reply skipped Sybil Marr's first
   question (Hokusai), so it was asked again; the re-ask asked every question but put Sylvie's first turn ahead of
   Sybil's and started Sybil on step 4, not 5, then ran one step low all round ("you slip down to step three", "you're
   on step three", "up to step five", then "washed off step five"). `check` asked once more (`steps_asked`) and the
   still-wrong steps stood, as designed (logged at 19:13:16). The re-ask only named the missing question, not the
   steps (Sylvie's turn first is fine: `asked_at` takes two climbers' turns in either order on purpose). The creative
   editor also marked the tide narration as losing track of steps and prizes "as they did last time".
   **Fixed 2026-12-05 (the user):** the check now also reads Des's verdicts ("you slip down to step three", the first
   line of his after a question, not a sentence about the tide or naming the other climber); a re-ask is told where
   each climber starts the round; and a step still wrong after the re-ask is put right in code where only one step is
   right there (`highwater_show.mend_steps`, logged "put right in code"), so tonight's round would have aired 5, 4,
   4, 6, 6, 5. Tests from the night's own round in `tests/test_game_facts.py`. Not yet on air.
2. **Loops past the plan, as in the Christmas runs before `remembers`:** the creative editor's verdicts point at
   unplanned items repeating. Tideline (weak) "swelled to fifteen items", the heron fishing the lip five times, the
   booked December sequence never aired; The Slipway's "unplanned filler" invented town facts and brought back the
   paper boat and the sourdough; Marina Row's unplanned filler brought back banned subjects. Wits (weak): the plan
   ignored last week's notes a second time.
3. **Not tested tonight:** The Coast Road's check (`61b428b`) and Lorna's route (Tideline's week), the Late News.

**Still to do:** 1 on air; look at 2 (no Channel 8 show sets `Show.remembers`; they have only the "SO FAR
TONIGHT" titles in the prompt, which High Water's round had); watch the recordings (High
Water's round 3 at about 19:13 in the log, 9 min into its file; Quorum).

## Items pinned to the clock (2026-12-04): the bells on the stroke of midnight

The first piece of docs/NEW_YEAR.md, built: a show's `pinned` items go on air on their second (docs/ENGINE.md, "Items
pinned to the clock"). Christmas Eve's Midnight on the Quay rings St Brannoc's bells at 00:00:00
(`christmas.bells_script`, two lines of Dana's, written in code); `writers.countdown_script` (ten to one, a number a
second, then "Happy New Year") waits for Midnight at the Harbour Wall.

- **On a scratch town with the model** (`data/xmas_bells.cmd`, clock 23:35, `data/christmas-scratch/bells`): the
  producer planned the bells at 23:49:30, the player held 14 s on Dana, silent on the quay, and her line went out at
  00:00:00 to the second; no cut, no filler, no errors. The run's frame at 23:59 showed the "Happy Christmas" caption
  under the silent Dana: the caption and the ticker's headline now wait for the mark.
- **Simulated** (tests/test_pinned_items.py): items written at 0.3 to 1.0 of their targets, warm (23:35) and cold
  (23:50) starts, the first line on the second every time. Two faults the simulation found: placed by targets, the
  pin came minutes early (a cold start had two minutes of filler, then held 120 s), so the producer now places it by
  the lengths the show's written items run to; and at whole targets a guess jumped past midnight between two plannings
  and the bells were dropped as gone by: only the clock may drop a pin now.
- **Open:** the Town Hall clock's strokes and the fireworks from the mark (New Year's Eve), chosen by ear; the
  midnight ident the run baked (`assets/bumper_midnight.wav`, untracked) with the other Christmas idents.

## The Christmas days on scratch towns (2026-12-04): loops, the Mayor three times, Ruths

LAUNCH.md week 5's check, done early. Seven runs with the model, each on its own `--scratch` copy, sound into CABLE
Input, a frame every 10 s: `data/christmas_scratch.cmd <label> "<YYYY-MM-DD HH:MM>" <minutes>` (wrappers
`data/xmas_*.cmd`, run through explorer.exe). Christmas Eve 19:40-00:40; Christmas Day 06:40-08:10, 09:40-12:20,
11:55-14:05, 14:40-16:15 and 18:40-23:10; Boxing Day 10:40-15:00. Folders, logs, call logs and scripts:
`data/christmas-scratch/` (RUNS.txt lists the temp folders). Every run: 0 templates, 0 errors, no filler to speak of.

- **Fixed (5b3dd7c): the new programmes went round in circles.** Short orders looped through long slots at about half
  their targets, and nothing remembered: the service had the organist three times by 10:30 (two different people)
  and "ended" with the bells from 10:09; Christmas morning did the presents six times in 70 minutes and five chefs;
  Hector visited Rock Pool five times; Christmases Past cycled four films every seven minutes; Hugh told the wren
  hunt and the widow's lantern twice. Now every Christmas programme and version with a loop remembers its day
  (`Show.remembers`, `writers.remembers`); specific people come once before the loop and the loops hold open
  subjects (approved by the user); clock-bound lines go by the clock or the close; Hugh has 14 tales on two lists of
  seven (five new: the pudding that went to sea, the clock at five to twelve, the seal at the carols, the mummers of
  Harrow Street, the pilot's oranges), asked at twice the length; the Christmas programmes get the Christmas events
  from the calendar (Dana had said "nothing else is on in town" on Christmas Day).
- **Fixed (5b3dd7c): the Mayor's message aired three times in its ten minutes** (2-3 minutes each, and the show
  wrapped to the top). `Show.once`: the closing follows the message and Christmases Past starts early.
- **Fixed (aa1e604): the Ruths.** The briefing's "FIRST NAMES HALF THE TOWN HAS: Ruth (101 residents)" was said aloud
  ("a hundred and one Ruths in this town") and passers-by were called Ruth for the joke: 19% of scripts against 8% on
  the 12-03 night. Reworded without the count; on 40 replayed prompts, 6 said a Ruth against 26.
- **The user's decisions (ebfbc62):** no ferry on Christmas Day; the harbour church is St Brannoc's (Hugh's name).
- **Open:** the four idents the runs baked into `assets/` (`bumper_carols`, `_mayor`, `_past`, `_swim`, untracked)
  are the Christmas idents still to choose by ear. Boxing Day's Full Time at 14:00 is all before the three o'clock
  kick-offs (its 18:45 edition has the results). Guests still over-used (Dolores Finch, Ivy Marchetti). The fixes
  have not been seen with the model: a second scratch pass on the service, Christmas morning and Hugh's hour would
  show them.
- **The three long runs to the end** (read 17:25, all on code from before 5b3dd7c): Christmas Eve to 00:40 (367
  airings, 0 s filler), Christmas night to 23:10 (315, 3 s), Boxing Day to 15:00 (347, 0 s); no errors, a validation
  retry or two each. Midnight on the Quay showed the old faults the fixes and the pinned bells answer: "midnight has
  come" on every lap from 23:54, the clock "just struck midnight" at 23:52, the same three questions round and round.
  Two things the current code still has: **Full Time: Boxing Day** went round its loop about fourteen times in the
  hour (a lap every four minutes at half targets); its loop now rotates 4/4/3/3 briefs, but each still comes back
  three to five times, and unlike the other Christmas versions it has no `remembers`. And Midnight on the Quay's
  "what is on the table tomorrow" can be asked after midnight, when tomorrow is Boxing Day. **Fixed:** Full Time's
  loop now rotates 6/6/5/5 briefs (each about twice an hour); still no `remembers`, as the archive keeps the day and
  not the hour, so the 18:45 results edition would be told the afternoon's Tides game was done. Miles asks "what is
  on the table for Christmas dinner". (Also seen, not
  Christmas: a month-old desk thread had the Harrow Street flower stall "sold out for the day" on Christmas night,
  because a scratch copy of today's town is dated three weeks on.)

## The 12-02 night reviewed (2026-12-03): stale repeats and a story re-ask undone

Channel 7 on the real town, 19:00 to 07:00 (`station-2026-12-02-1900.log`, `--obs`, no pictures: the GPU was busy,
`data/night_channel7_nopictures.cmd`, which now starts OBS too). Reviewed from the log, the cached scripts and
silencedetect; no frames sampled.

- **Clean:** 651 segments, 0 s filler, no errors or template fallbacks, 7 validation failures all right on the second
  attempt, worst p99 13 ms. All 16 recordings have sound (about -27 dB, no gap over 2.5 s). Nine fresh specials and
  the documentary's repeat; the editor passed once (04:23).
- **The 12-01 fixes held on their first full night.** The 23:00 news led on the weather in 5 of 30 bulletins (11-29:
  27 of 30); "NOT THE WEATHER" went into 52 prompts and no reply needed a second ask; 8 weather headlines opened no
  story. No special gave a clock time, no part two copied part one, no working words were said.
- **Fixed (tests: `tests/test_review_2026_12_02.py`; all 1,418 pass):**
  - **Overnight repeats with yesterday evening's times** (`workers.stale_by_now`, `tides.passed_since`). 61 of 168
    repeat airings had one: high water "at ten to two tomorrow morning" at 04:45; "the last ferry leaves at quarter
    past eleven, so there's still a bit of time" at 05:27; "Tomorrow is sunny" three times from 00:49. A repeat is now
    left out if tides' own checks fault it at the hour it airs, if a tide or ferry time it gives came and went since it
    was written, or if it says "tomorrow", "yesterday" or "this evening" and midnight has come between. Replayed on the
    night's cache: 123 candidates become about 88; two dropped are innocent ("leave your coats on the flood").
  - **A later re-ask undid the story check** (`writers.script_segment`, `back_on`). At 06:46 slot 646 was told NOT
    the pool petition, then asked again over a ferry slip, and the reply was the petition again: two bulletins
    running on Morning Tide. The asks that choose between two replies (tide, town event, sport, presenter's name,
    first names, job, set) no longer take one that goes back to a story just covered; any other ask that does it is
    logged ("is still a story just covered; it stands").
- **Open, not fixed:**
  - **Darts split across threads, as frost was.** "Lantern 6-3, Dawn Sleeman's 124" is in about 23 scripts over t869,
    t884 and t871, plus the 03:23 special. The senior editor merged three other splits that night, not these.
  - **Guests over-used:** Winifred Cobb on The Inquiry, The Panel, the news and The Last Ferry within three hours, as
    three different jobs; Ivy Marchetti named in 50 of 330 scripts.
  - The Pool Papers special said the petition "passed a thousand names"; breakfast and the thread say "nears". Slot
    232's guest was never named aloud (the caption was patched to Dolores Finch). Breakfast's sofa had six topics twice
    in the hour. Five Ruths were named. Overnight special recordings run on into the repeats (the 00:01 file is 461 s
    for a 293 s special). "Halfway Up the Pole" (05:56) was made and not aired: the day-old-special question.
  - About 2 Haiku calls an interview from the guest checks, as before; 107 "good evening"s taken off by the code.

## The 11-29 evening reviewed (2026-12-01): a frost loop in the 23:00 news

Channel 7 on the real town, 20:57 to 00:03 (`station-2026-11-29-2057.log`, `--obs`, no pictures). This was the first
night on air with the 11-28/29 fixes. The user closed it by hand at 00:03, two minutes into the third special.
Sampled, not watched: frames in `data/contact-sheets/2026-11-29-channel7/` (`make_sheets.py` there). Prompts and
replies are from `data/llm_calls/2026-11-29.jsonl`; the 181 aired scripts are from the cache, by the archive's hashes.

- **Clean:**
  - 250 segments, 0 s filler, no errors, 0 failed calls of 315. The worst frame p99 was 12.6 ms.
  - The five recordings have sound: about -27 dB, with no gap over 2.5 s.
  - OBS records by programme, so only the Panel's tail, the three specials and The Last Ferry (22:00-22:59) are on
    file. The news hours have no recording: the frost finding below rests on the log, the prompts and the scripts.
  - Three specials aired: The Name Over the Door (resumed from an earlier run), The Promise and the Paper (wall
    money) and The Crazed Apron (slipway). The editor passed twice, with reasons.
- **The fixes held on air:**
  - Two Ruths aired, both residents booked for their own stories (Ruth Gull and Ruth Penhaley). No new Ruths.
  - Eight job clashes were re-asked: two went to someone new, and one fell back to the record (below).
  - One tide/ferry slip and one sport slip were caught.
- **The frost loop (fixed below, not yet on air).** Frost led 9 of the 21:00 hour's 29 bulletins and 3 of its 17 field reports. In the
  23:00 hour it led 26 of 30 bulletins and 11 of 17 field reports: "Frost Settles On The Harbour", "... On Port
  Wexley Harbour", "... Again", "Frost Back On The Seafront Tonight", "Frost Returns To The Harbour Slip" and more.
  - **Threads split.** A news item whose headline matches no open thread opens a new one (`writers.py`, `opens` and
    `world.same_story`). Frost headlines share only "frost", so each opened its own (t856, t859, t863, t864, t866
    tonight; t830, t832, t833, t836 on 11-28, one of them a forecast: "Clear Tonight, Frost By Dawn, Cloud And Nine
    Tomorrow"). The story desk folded them together at 21:33, 23:03, 23:33 and 00:03, and more followed each time.
  - **The guards are by thread id, so split threads get past them.** A field report at 23:31 was told not to follow
    Miles's last three reports (t856, t848, t860, all frost) and offered four quiet stories (the sail, the wall
    money, the cannery photograph, the wader tally). It wrote a new frost story, "Frost Grips The Harbour Front
    Tonight". The "in news's last 4 items" check is by thread too.
  - **Items on other stories led on frost as well:** bulletins filed under the sail (t839), the Lugger's oche
    (t845), the darts cup (t855), the stools (t862) and the lifeboat (t852) all had frost headlines. t855's first
    beat is "Frost Tonight, Sunshine Tomorrow". So it is the framing too, with a frosty forecast and frost threads
    at the top of the open list, not only the new threads.
- **Over-exposure (partly the same cause):** Dev Ramachandran was named in full in 34 of the 181 aired items and Ivy
  Marchetti in 32 (the bread-sells-out-in-the-frost story, and the harbourmaster quoted in every harbour frost
  report). Every prompt listed both under "ON A LOT LATELY (give someone else a turn)". Ruth Gull, in 16, is the
  senior editor's new thread at 21:03 (her wader tally), not frost.
- **From the 181 aired scripts** (read by a subagent; each line quoted here was checked in the cache text):
  - **A guest's part two copied part one.** Eileen Dray's two Last Ferry parts are 96% the same text; both open "You
    were with us a week ago talking about the lamp". Part two was a fresh call (slot 130), not a cache hit. No other
    pair tonight was over 30%.
  - **A day-old special.** The Name Over the Door was commissioned in the 11-28 afternoon run (17:06) and aired at
    21:00 on 11-29, still opening "It is just after five past five."
  - **Presenter and guest slips:** the host said "This is a links piece, so here's the sea and the sky"; the anchor
    read a headline out ("Tides Win Away And Frost Returns Tonight, and that frost is the story"); Mabel gave the
    host's thanks to Gwen Pascoe; the host asked "Eileen, is that brave or daft?" and Kit Varley answered.
  - **Monday called Sunday:** "tomorrow turns sunny ... so Sunday is a fine day for a roast", and similar.
  - **Against the record or itself:** "the Crown took the Wexley Wits Cup off the Railway" (the Anchor and Bell took
    it, t855); Ruth Penhaley's walk with Thorne to see the cod became Ruth Gull's at 23:20; the Gannet launched "this
    morning" at 21:00 and "goes back down the slip on the morning tide" later; the sail is finished, then "nearly
    finished", then up; the bread sold out at five different times; "the last ferry has been and gone" at about
    23:02, before the 23:15.
  - **The Last Ferry ran thin:** three night-ferry workers (Gareth Pollard, Harriet Tolley, Owen Penrose) with fog,
    horn and bell stories; two guests introduced as someone's cousin; the two vox pops gave the same answers.
  - **The 23:00 frost hour:** about 12 items had nothing beyond the forecast ("Anyone walking their dog along the
    front should wear the good boots"); earlier an anchor said "Frost on Sunday is hardly news on this coast".
- **Smaller, open:**
  - **A doubtful job clash.** Eileen Marlow was given as "regular walker of the coast road wall", her record "Quay
    Lane resident": a description more than another job. Two re-asks kept it, the third tried Margaret Oakes (record:
    community tea room volunteer, given as a walker) and was turned away too, so the caption fell back to the record
    and her memory wasn't kept. On air she was introduced correctly, as forty years on Quay Lane.
  - **The Bay Window advert at 22:55 showed the tea room in daylight**, blue sea in the bay window. Interiors are lit
    as they are (`backdrops.py`), and the tea room is the one with a window on the sea. It needs a night tea room
    (art, for approval).
  - **A vox pop's caption and set disagreed:** "Vox pop: Quay Lane, by the chip shop" on the fish quay set, whose
    card said "The fish quay".
  - **"Good evening" mid-programme** was written into 113 scripts though the prompt forbids it; the code took it off
    every time, so nothing reached air.
- **Looked at and left:** the special's closing studio has six flat blue screens: `studio_wide.png` as approved on
  10-25, not a regression. A Last Ferry guest has two parts either side of a break by design (`schedule.py`); the
  guest before stays in the sofa shot.
- **Fixed after it (2026-12-01), not yet on air** (tests: `tests/test_review_2026_11_29.py`; all 1,410 pass with the
  model stubbed; how Haiku takes it is in the replay below):
  - **The weather is one subject on the news** (`writers.weather_led`, `WEATHER_WORDS`). On news, breakfast and
    overnight, once 2 of the last 10 story items led on the weather, the next prompt says "NOT THE WEATHER" before
    the first ask, and a reply that still leads on it is asked once more. This is judged on the script the other
    re-asks left (`_weather_had_its_turn`). While a story has broken in the last two hours, its own items, and while
    the weather or a storm has broken (`STORM_WORDS`: storms, gales, floods, which are never rested), every item,
    may lead on it. Miles sent to a breaking scene is never told.
  - **A weather headline opens no story.** Like the auction, it still follows a thread up by its words ("Frost Opens
    Wider Gaps In Coast Road Wall" goes to the wall), but a bare "Frost Back On The Seafront Tonight" files under
    nothing. It is not filed under a running frost story either, which would write a forecast into the slipway
    repair's status.
  - The words were checked over the 10,603 headlines in the call logs and the town's names: cold tea, a cold swim, a
    rain gauge, "before the sun", ice cream, chilli, a rainbow, a raincoat and a snowdrop are not weather. The early-November "Ice keeps the Saltby ferry in harbour" run (about twenty times)
    would have been rested too.
  - **Cost:** replayed over 11-29's aired news, the rule would have re-asked 39 items in the 23:00 hour and 7 in the
    21:00 hour, if the model ignored the up-front note. That is the most extra Haiku calls it could add (about
    7,000 tokens in, 580 out each). In the replay it added 1.
  - **Part two that is part one again** (`copied_lines`): 3 or more of part one's lines in part two get one more ask.
    Over the night's interviews it counts 11 for Eileen Dray's and at most 1 for any other pair.
  - **Working words said aloud** (`production_words`): "links piece", "Lower third ..." to open a sentence, "for/in
    this item", "this item is", get one more ask. It finds 7 lines in the whole cache (3,870 scripts), all real.
  - **A special says no time of day** (`schedule.clock_line(say_time=False)` in `special.airs_at`). It is still told
    the hour, for what is done and what is to come. The cause is confirmed: The Name Over the Door's outline prompt
    said 'if anyone gives the time, they say "just after five past five"'.
- **Replayed (2026-12-01, 18:12-21:18 real time)** on a scratch copy of `data/backups/world-2026-11-29-2057-start.json`,
  clock 20:57 Sun 29 Nov, Haiku live, OBS recording (`data/evening_replay_1129.cmd`; the copy is
  `data/replays/newsroom-scratch-svn_f38a`). 260 segments, 0 s filler, worst p99 12.2 ms, no `audio: no output called`.
  One run only. The 21:00 hour, which the cap barely touched, came out close to the night's, so the replay is a fair
  copy of it. Each aired news item, by broadcast hour, then the night's figure in brackets (`WEATHER_WORDS` over the
  headline, the opening line, and anywhere in the script from the cache):

  | hour, kind | items | headline | opening line | anywhere |
  |---|---|---|---|---|
  | 21:00 bulletins | 32 (29) | 7 (9) | 8 (7) | 13 (17) |
  | 21:00 field reports | 18 (17) | 3 (3) | 3 (1) | 6 (8) |
  | **23:00 bulletins** | 27 (30) | **7 (27)** | **9 (27)** | **12 (30)** |
  | **23:00 field reports** | 16 (16) | **1 (11)** | **2 (8)** | 8 (12) |

  - **The frost left the scripts, not just the headlines.** At 23:00 every bulletin on the night mentioned the
    weather, against 12 of 27 in the replay. In 7 of the replay's field reports the weather is in the script but not
    the headline. Mostly it is one scene-setting clause ("where the frost has come down after them"). One, "Torn
    Canvas Stays Up Tonight", is frost in all 3 lines of a real story (the ferry canopy).
  - **Haiku obeys the up-front note.** 117 prompts carried "NOT THE WEATHER", and 3 replies still led on it. One was
    a field report, asked again and fixed ("Coast Road Wall Rocks In The Frost" became "Station Officer Makes Her
    Case"). The other two were news interviews whose guest checks then asked again anyway. The weather-led items that
    aired came when the cap had room. They come in pairs (174/177, 194/197, 215/221), at about the 2-in-10 it
    allows. Tightening that is a choice, not a bug.
  - **No frost story opened a thread** (three "is the weather; it opens no story"). The night opened at least five
    (t856, t859, t863, t864, t866). Of the replay's 16 new threads, one has frost in the title, t848 "Torn Ferry
    Canopy Stays Down as the Frost Comes", a real story.
  - **Cost: the new checks added 1 Haiku call all evening** (280 Haiku calls in all).
  - **Part two and working words, checked by hand, since those checks log only on a hit.** Two part twos aired, Mayor
    Strand's and Eileen Dray's (the night's offender). Their prompts carried part one, and `copied_lines` counts 0
    for each. `production_words` over all 309 replies finds nothing.
  - **Specials:** the 12 special prompts all said "nobody says the time of day", and no reply gave a clock time. They
    still say "tonight" and "this morning", which is the day-old-special question below.
  - **Seen in the replay, and on the night as well:** the news's interviews take a retry each on average. The model
    picks the guest who was just on, or a fourth Ruth, and the guest checks ask again: 47 retries for 45 interviews in
    the replay, 50 for 44 on 11-29 (slots 72 and 238 took five calls each). That comes before today's fixes, and
    costs more than they do.
- **Still open:**
  - **Fresh scripts with the same headline word for word, within the rules.** In the replay's 23:00 hour, "Harbour
    Wall Money Nearly Settled, MP Says" was written new 4 times and "Second Engine Bid Awaits Costings" (or "Waits
    On") 4 times. Two of them, both "Frost Settles Over Port Wexley Tonight", were written 28 s apart, one straight
    after the other. The archive is written when an item is scripted (`_apply_to_world`), not when it airs, so the
    checks do see them. The weather cap allows 2 in 10 and `_same_story_again` 2 in the last 4. The same-story
    check did fire on the harbour wall money once (slot 217 became the darts), so the rest passed within the rules.
    A rolling hour restating its stories is expected; the same headline word for word is not. Not looked at further.
  - An item filed under another story with a weather headline still writes a weather beat and status onto that
    story's thread, until the cap stops it (t855, the darts cup, got "Frost Tonight, Sunshine Tomorrow"). It happened
    again in the replay: slot 78 "Tides Four Past Polgrey As Frost Settles In" continued t844, and there were slots
    197 "Frost Coming, Treacle Cob Ready Tomorrow" and 244 "Frost Settles In As Halyard Story Builds".
  - Repeats (`workers.repeat_segment`) pick from the cache at random and skip the writers, so the cap doesn't touch
    them: after a frosty evening the overnight repeats would be frosty too. Unchecked.
- **Left for the user:**
  - Whether an older special should still air the next day: "today" and "this evening" in it go stale. The 48-hour
    keep is deliberate (`workers.REPEAT_WINDOW_S`).
  - The night tea room (art).
  - **Seen once, no check built:** a guest giving the host's sign-off (1 real case in the cache), and Monday called
    Sunday (one clear slip in 181 items).
  - **Model facts with no clean check:** the darts cup and the two Ruths' walk.

## The History of Wexley TV (2026-11-28): a hand-written documentary, and one_off.py's documentary format

- **The programme:** `data/one_off/wexley-tv-history/`, about 11 minutes, Hugh presenting. The user approved the
  treatment and the script.
  - **The story:** in 2009 a made-up Ohio station lets Dana and Clive go. Vincent brings them home, and they take over
    Wexley Sound radio, where Jonah was the DJ. Hugh lends them the school camera. Channel 7 goes on air on 13 October
    2009, and the town comes round in the January 2010 storm. Pat joins over a complaint, and Miles comes from Ohio in
    2019.
  - **Why:** it explains why the anchors sound American.
  - **Status:** out of canon for now. It is a launch-shelf upload, public by 20 December. Once it is recorded, a
    station-history fact goes into the briefing, as its own change for the user to approve.
- **Built:** `format = "documentary"` in a one-off's special.toml (the `tools/one_off.py` docstring has it all).
  - **Staging from marks in the script:** `@ place (tod)`, `[archive: caption]` ... `[now]`, `[title]`.
  - **Per cast member:** a `set` and a `caption`.
  - **The look:** a view hook gives each line the documentary look (letterbox, PART cards, title card, black-and-white
    archive) through `scenes.SPECIAL_SHOTS`.
  - **Shots:** one person is a close shot on their set. The two who say most in a run share a two-shot, seated in the
    cast's order. Elsewhere it is the speaker standing on the place.
  - **Slot order:** the sections air as interview segments. A documentary-type segment waits for the 21:00 slot and
    never aired in the first preview. `test_one_off_documentary.py` guards this.
  - **Shorts:** `short` stages the section, drops the cards, names the programme in the header and takes `--out`.
- **Station-wide, small:**
  - `scenes.draw_special` is split into `_special_shot` and `documentary_frame`.
  - The title card takes a "card" flag and a "kicker".
  - **The ARCHIVE tag** moved beside the strand label. At the top right the clock had always covered it, on the nightly
    documentaries too.
  - **Shorts:** a long show title steps down a size to fit.
  - **Pocket:** "Live." as a sentence of its own is said to rhyme with drive (`tts._TWO_WAY`).
- **Checked:**
  - Voiced (74 lines, 10.4 min of speech).
  - Every line was transcribed with faster-whisper small.en (the music harness's venv): no dropped words.
  - Real preview: `preview_sheet.png`.
  - Three Shorts in `E:/recordings/shorts`: about -27 dB, no gaps. They are listed in script.md.
- **Open:**
  - The user is to hear two lines on `listen/index.html` ("been a door", heard as "adored"; Clive's "ferry").
  - Then `air --obs` (check OBS and CABLE Input first), `cards`, and the upload.
  - Captions are timed by summed line lengths, so watch for a name appearing early on the first real air.
  - The script's open questions: the archive look and Channel 8's line.

## The 11-28 afternoon (12:50-17:10): Quayside's first, repeats fixed

Channel 7 on the real town (`station-2026-11-28-1250.log`, `--obs`, no pictures). Checked from the log and the
recordings' sound; no frames sampled.

- **Clean:**
  - 317 segments, 0 s filler, 1 failed call of 424 (an empty headline, the retry was fine).
  - The four recordings have sound: no gap over 2.5 s, about -27 dB.
- **Quayside aired for the first time** (12:58-13:31): 21 items, no subject twice.
- **The checks:**
  - Sport slips were caught 7 times and the ferry/tide slips twice.
  - Rock Pool's subject check fired 11 times.
- **Repeats that got through, fixed in fbd7709 (not yet on air):**
  - **Retries weren't re-checked.** A re-ask was taken as it came: a paper bird became a paper plate, a sock boat
    became a rocket after a rocket, and Out and About's chips vox pop came back as chips again. Now a retry is
    checked too, up to `writers.REPEAT_ASKS` (2).
  - **Rock Pool's job guest had no check** (the fire station twice running). It is `schedule._GUEST`, in
    `SUBJECT_BRIEFS`. Place names and job words ("Harrow Street", "Shows Off", "Helper") are format words now; by
    them a rabbit would have been the pony.
  - **Poems.** Gully's poems are known by their subject, not by "Gully Shares A ... Poem".
  - **Out and About asked two questions** twice each, every afternoon. It has six vox pop angles now.
  - **All three reviews were of places Meg reviewed on 11-27**: The Bay Window, Saltby Players and The Gull's
    Rest, two with the same verdict word for word, though the prompt names them as resting. `outabout.resting` now sends a resting place
    back.
  - **All six reviews got four stars.** The stars are now drawn in code (`outabout.stars_due`, never twice running),
    and the prompt says "THIS VISIT: n stars".
- **The ferry/tide catches:** the weather's was a real slip ("twenty to eleven" for 10:54). Meg's "after half past
  eleven" was a time she worked out herself, which the prompt forbids.
- **A deeper pass** (frames sampled in `data/contact-sheets/2026-11-28-afternoon/`, scripts from the call log):
  - **Fixed in d2b9578 (not yet on air):**
    - **The first live Saturday football on air.** The live line has the ground and says there's no score
      (`sport.live_line`): the news had the Tides at the Tidewater Stadium while they were away at Polgrey, and
      "still level".
    - **A game later today is "today".** Quayside's closing link sent the Tides to Polgrey "tomorrow".
    - **The briefing's sport is as at the item's airtime**, and `sport.slips` (headline included) catches a game
      over that is told as "still playing". "Tides Still Playing" aired at 16:57 and 16:59, after full time at
      16:55, and at 17:08 over the 4-0.
    - **The reporter's caption comes down** once the presenter takes it back in the studio: "Miles Okafor, live
      from the fish quay" stayed up over Howard.
    - **A chip shop is reviewed in the tea room**, not out on the fish quay. A takeaway still keeps the writer's
      pick. A chip-shop set of its own would be new art.
  - **Fixed after, in 19393b4 (not yet on air):**
    - **Seven Ruths.** The town has 101 of 1,649 residents called Ruth (the next first names have about 35), and
      five of the afternoon's seven were residents, whom the first-name check let through. Now `worn_names` counts
      a resident too, unless the item booked them or they've been on today already. Nobody new gets a first name
      40 or more residents have (`TOWN_FIRST_NAME`), and the briefing says so.
    - **Cut captions.** Locations, "where", captions, the vox pop question and taglines are cut where a phrase ends,
      whole (`models._clip_phrase`): "Pennick's Lane, behind Harrow Street", not "... down to the…". On screen a
      long line drops to size 7 before it is cut (`scenes.fitting`). A tagline stored cut, two in the directory,
      is never used or learned again; the next advert writes it afresh.
    - **Caption and set mismatches, in b13e2ec (not yet on air).** `writers.set_mismatch` sends a script
      back once when:
      - its location is inside a room no chosen set shows (a studio, a gallery, a workshop...), as with "Quarry
        Ridge studio" over the harbour front and "Quarry Ridge Gallery" in the market shed;
      - or, on a Quayside or Out and About feature, the guest's record places them on another town street (Brenda
        Fisk's shop on Harrow Street, her record "Main Street"; Bernard Moss, "sailmaker, Harbour Row", making a
        sail at the stadium).

      Replayed over the afternoon's 127 located scripts, it flags 7, all real. "Live from the bottom of the cliff
      path" in the tea room was the caption cut on screen; the full text names the tea room, and size 7 fits it.
    - **The rest, in 5c87d32 (not yet on air):**
      - **Golden hour.** A fourth light step, "golden", runs the hour before the dusk grade
        (`locations.GOLDEN_BEFORE`). It is the daylight art through a gentle colour ramp (`backdrops._golden_grade`,
        dusk's method): warm-blue overhead, gold low down, the sea still blue, the people warmer. No lamps or
        lighthouse beam. Today it starts at 15:24 (sunset 16:24), so Out and About turns golden partway through. Contact sheet:
        `data/contact-sheets/2026-11-28-golden-hour.png`.
      - **A job clash that survives the re-ask** is asked a third time for someone new. If that clashes too, the
        caption keeps to the record, as the close-ups already did (`writers._keep_to_record`). The town still
        doesn't keep what they said.
      - **`test_townlock`'s kill-then-claim tests** wait up to 10 s for Windows to let a killed holder's lock go. Six
        copies at once passed every time.
  - **Nothing from this afternoon is left open.** The golden grade was approved from the contact sheet (11-28).
- **Replayed that night** to test the fixes (`data/afternoon_replay_1128.cmd`: `--scratch` on the 12:50 backup,
  `--clock "2026-11-28 12:50"`, `--obs`; the copy, log and call log are in `data/replays/newsroom-scratch-jt0uj2db/`;
  frames are in `data/contact-sheets/2026-11-28-replay/`).
  - **Clean:** 318 segments, 0 s filler, five recordings with sound, no gap over 2.5 s.
  - **The fixes held on air:**
    - The Rock Pool re-check caught a retry twice in one slot.
    - Reviews gave 4, 2, 4 and 3 stars, and turned away all three places reviewed the day before. All were reviewed
      indoors (tea room, church hall, pub).
    - The Tides were "away at Polgrey", with "no score until full time", and nothing was "still playing" after it.
    - Golden from 15:24.
    - Job clashes went to someone new 7 times, and fell back to the record once.
  - **Fixed after it (2026-11-29):**
    - **Names pieced together from two people's.** `World.record_aired` named anyone whose first name and surname
      were both somewhere in the script. "Maud Carrick" in a script that said "Ruth" made Ruth Carrick, and 181 of
      the day's 402 names were no one's. That inflated the Ruth count (nine on the day for four said in full), and
      added the wrong people to stories' threads. Now only a name said in full counts (`world.named_in`). Threads
      in the real town keep whoever was wrongly added before.
    - **A two-story headline is read story by story** for the sport check (`writers.headline_parts`). "Tides Away
      at Polgrey, Darts Top the Table" had the Tides top of the table, and the bulletin was asked for again 4
      times.
    - **A street named for its studios is outdoors.** "Harrow Street studio row" no longer reads as inside a studio
      (`writers._INDOORS`).
    - Tests: `tests/test_replay_2026_11_28.py`.
  - **Left as they are** (the model's own, once each): "Port Wexley RFC are playing the Wreckers" (the same
    club), Miles at the Tides' home ground for their away game, and the rugby side's opponents called "Saltby
    Rovers".

## The 11-27 night reviewed (2026-11-28): stale Christmas lights, unnamed guests

Channel 7, 18:28 to 06:28 (`station-2026-11-27-1828.log`, `--obs --pictures`). Sampled, not watched: a frame per
segment, in `data/contact-sheets/2026-11-27-channel7/`.

- **Clean:**
  - 700 segments, 0 s filler, no errors, no template fallbacks, 110 shadow pictures, no credit errors.
  - All 16 recordings have sound: no gap over 2.5 s, about -27 dB, through CABLE Input.
- **Stale tense, fixed in 550e527 + a11ebe8:** the Christmas lights went on at six (`last(y, 11, 4)`).
  - **Fresh scripts:** the 18:29 report was "Harrow Street Lights Due at Six", with "It began at 18:00" in its
    prompt; a board thread's NEXT outweighed it. `calendar.tense_slips` now finds a begun event of the day told as
    to come, in a script that names it, and the writers ask once more.
  - **Overnight repeats:** the afternoon's "Lights Go On at Six Tonight" was repeated 14 times between 00:21 and
    04:43. `workers.before_event_began` now holds back such a piece, as `before_council_sat` does for council.
  - **Replayed:** over the night's 578 scripts, only the 18:29 report is flagged. At 02:10, 81 of 347 repeat
    candidates are held, all with the lights still to come.
- **Unnamed guests, fixed in a4aebc9 + a11ebe8:** one interview in five had a caption without the guest's name
  ("Night ferry hand, Saltby crossing"). `writers.caption_names_guest` gives the name and the role. It applies
  only to model-written interviews with the guest rules, not The Panel, The Chamber or the hand-built shows.
  31 of the night's 143 are renamed.
- **A deeper pass (scripts, log, audio) found two more, fixed:**
  - **American voices for 97 locals (c0a435c):** residents cast before the accent was kept have it blank, and
    `lang_for` gave British only to "british", so Kokoro voiced them in American: Marjorie Pell, Ivy Marchetti,
    Brenda Fisk, 144 lines that night. Now only "american" is not British. They will sound different from now on.
  - **Repeats tied to their hour (0aef969):** 62 of 190 repeats greeted the viewer or gave the time ("your Friday
    weather, coming up to ten o'clock" at 02:00). The weather and the sofa no longer repeat, and
    `workers.of_its_hour` keeps out greetings, the time now and "this morning". 171 candidates are left at 02:10.
- **Found and not fixed yet** (design choices):
  - A guest's job that clashes with their record airs after one re-ask: 6 aired, including Sadie Rourke as the
    Railway's landlady, a role Gwen Hollis also claimed.
  - The cannery ledger's state flipped between programmes.
  - The lights took about 40 of 125 live news items (the same-story window is 4 items).
  - Morning Tide had Dev's bread 5 times in 17 minutes.
  - Kokoro lines aren't levelled to Pocket's.
  - Some British guest clips leave 1.2-2.1 s pauses at sentence ends.
  - The Last Ferry overran by 55 s.
  - Pocket reads digits raw, and the tide card says "10 03".
- **Left:**
  - Seventext repeats near-identical lines in EARLIER and in Council Watch.
  - The night weather card still shows SUNNY with a sun; this was already known, and a fix needs art.
  - `test_wits.py::test_a_darts_round_with_a_call_missing...` was failing on the date, not the code: fixed in
    38076ad (it now leaves out a dart whose call its thrower doesn't repeat).
- **Next timed events:** the Mariner's Gale (9 Dec, 12:00) and Christmas. Check the overnight repeats and the
  "town event told as still to come" lines then.

## The business directory (2026-11-27): adverts for businesses the town knows

- **The problem:** every model-written advert was a new business, usually "Wexley X & Y": six sail and rope
  menders, five pie hatches. Residents were given trades that weren't theirs (Brenda Fisk, the tailor, had six
  businesses; a night nurse made pies). Each business aired once or twice and was gone.
- **What changed:** `newsroom/directory.py` holds a hand-written core that the user approved (`CORE`):
  - 16 residents' own businesses;
  - the ten darts pubs;
  - 4 kept from the old pool, renamed;
  - 18 filling gaps (a butcher, a barber, a garage...).

  `World.directory` holds the rest: invented businesses, plus each business's history (a landlord or tagline its
  adverts established, its last lines, when last tried).
- **How it works:** code chooses, not Haiku. About 3 adverts in 4 re-advertise the business advertised longest
  ago and not on air; its name, place, owner and tagline are fixed in code, and the writer hears the last
  advert's lines. The rest invent a trade the town lacks (`TRADES`), with a new owner, never a resident. The
  business joins the directory unless it is a "Wexley X & Y" name or too like one already known. From 80
  businesses, 1 in 10 are invented. The seeds are listed but never chosen.
- **Readers:** the advert writer only; Out and About is the natural next one.
- **Tested** on a copy of the world and ads with real Haiku calls (`python -m newsroom.adverts --make --known` /
  `--new`):
  - Mabey's Greengrocers was advertised, taken off air, and re-advertised: a new angle (frost, parsnips,
    clementines), the same owner and tagline.
  - Tallack's Ropes came out under its kept tagline.
  - One invention was refused: "Wexley Curd & Rind Cheese Shop". The habit is strong.
  - The next invention, Kessick Bingo Hall, joined the directory.
- **Fixed after that first test:**
  - **Invented owners:** left to name an owner, Haiku picked a resident three times in five (Nell Ferrier, Agnes
    Hollis, Lorna Pascoe), and each advert was refused. Now the brief offers four names nobody in the town has
    (`directory.new_names`: first names and surnames worn here, in new pairings). After that, six inventions in
    six went through.
  - **The pool dropped by id within a day:** `AdPool.add` dropped the oldest by `(made, id)`, so a day's adverts
    went in hashed-id order, and a gym invented a minute before was the next one dropped. `Advert.made_ts` now
    orders them. Old adverts have none, so they go first.
  - **Invented businesses jumped the queue:** an invented business is stamped as tried when made.
  - **Pub signs:** the pubs' names are capitalised in the directory ("The Anchor and Bell").
  - **Retested:** Joan Tilly's Walking Tours, invented and then dropped, came back under its own tagline. An advert
    frame was rendered on each set new to adverts (pub, tea_room, village_hall, church), and all draw cleanly.
- **Not yet on air:** today's 32 old adverts age out over about a night and a half, as the user chose.
  `python -m newsroom.directory` lists the directory and each business's advert count.

## The afternoon of 2026-11-27: Channel 7 14:49 to 17:10, Out and About and Rock Pool first aired

The user asked for an afternoon run "to get the programmes we don't test as often": no logged run (since 5 November)
had ever aired Quayside, Out and About or Rock Pool, as every real run started in the evening. Started 14:49 from
`data/afternoon_channel7.cmd` (new: the night launcher's steps, `--minutes 140 --obs`, its own backup
`world.backup-2026-11-27-1449-pre-afternoon.json`), both keys checked on `/v1/models` first, OBS already up.
`station-2026-11-27-1449.log`: 150 segments, 8 adverts, no filler, no ERROR, no template, no Pocket run-on, worst p99
13.6 ms. Three files in `E:\recordings` (the documentary at 14:50, `15-02 Out And About`, `16-00 Rock Pool`; the news
between isn't recorded, by design), each with sound throughout (mean about -27 dB, no silence over 3 s). Haiku 225
calls (1.79 M in, 874 k from the cache, 136 k out), Sonnet 5, DeepSeek Flash 16, two other Anthropic calls.

- **Worked:** the town lock (`town claimed` at the start); no ident baked again (the 23 `.said` records matched); the
  15 weathers all on the forecast at the first try (4 °C and sunny now, 0 tonight, 6 Saturday, 9 Sunday), "clear"
  in the headlines after the 16:19 sunset; Rock Pool's ticker carried only its own items; Out and About's seven
  places each on their own set, in daylight to 15:44. Not seen: a location going to dusk (Rock Pool is a studio,
  and the 15:45 and 16:45 news, which had field reports, isn't recorded).
- **Fixed after (`tides.given`):** the first ferry after a low-water gap ("the next one is at half past four this
  afternoon (16:30)", in the prompt) wasn't among the times the check allows, so four items that said it right
  were asked again, and two weathers' second takes were logged as slips that stood. Now it is (test_tides).
- **Rock Pool repeated itself in 45 minutes.** Hugh told Nettle the gull three times (the Town Hall clock, "Nettle
  and the Clock", "Nettle's Blue Shell") and a lost-and-found twice more (Nell's blue button, then a brass button);
  a hundred-year-old tortoise came twice (Tuppence, then Dumpling); owls were made twice. `writers._repeated` compares
  headline words, and story titles share format words ("Hugh tells the legend of"), not the story: it asked again
  five times (poems and makes) and caught none of these. **Fixed after:** story time, the animal visitor and the make
  (`schedule.SUBJECT_BRIEFS`) are checked by subject too (`writers._same_subject`): one word in common with an
  earlier item on the same brief, its title's format words aside, is asked again once, naming the words ("this one
  has nettle in it too. Nothing with nettle in it"). Replayed over the afternoon's 15 such items: all six repeats
  asked again (Nettle, Nell's button, the clock, the tortoise, the owls, and the egg boxes and loo-roll tubes twice),
  none of the first ones. "A lost thing found" left story time's examples (three of five were one). Not yet aired.
  Out and About's three weekend walks were three different walks under one title, and its vox pop asked the same
  question twice (the brief's own): left as they are.
- Quayside (13:00) is still never aired.

## The night of 2026-11-26: a real Channel 7 night, no pictures

Started 21:04 from `data/night_channel7_nopictures.cmd` (no ComfyUI: another project's `night-imagedoctor` job had
the card), `--minutes 720 --obs`. Restarted at 22:04 on the weather fix below, so it ended 10:04 on the 27th:
744 segments, 73 adverts, no ERROR, no templates, no filler, worst p99 19.1 ms, 15 OBS files to `10-00 Have Your
Say`. Both keys answered `/v1/models` first; OBS was started for it (not streaming); audio into CABLE Input. The
first night for the 2026-11-26 fixes (the pool lines, the specials' 14 days and 7-day rest, the specials reading the
memo, the guest caption from the record): not yet reviewed.

### The weather's consistency, checked (2026-11-27, the user asked on the 26th)

All 56 weathers after the restart (22:49 to 09:47), read from `data/llm_calls/2026-11-2{6,7}.jsonl`, and every other
segment's weather words. **The staircase is gone, but the temperature is now frozen:** -4 in 50 of 56, -3 in six,
from 22:49 through the night and a sunny Morning Tide to 09:47 ("Sunshine and Minus Four Hold for Friday"). No
redraft was asked (no "forecast it keeps to" in the log): every forecast stayed within 2 of its anchor at the first
try. The anchor did reset after the small hours' gap, but the briefing's "Last weather: -4°C" carried it anyway.
Nothing in the station knows a night is colder than an afternoon: there is no forecast to keep to, only the last
figure, so held loosely it walks and held tightly it sticks.

- **The day's shape disagrees between reports.** For Friday afternoon: "warms to about two degrees" (05:50), "minus
  four, and that's where it stays for much of the day" (05:56), "nudges up a touch" (06:46), "a few degrees warmer"
  (06:46), "rising slowly through the day" (07:57), "sits at minus four degrees for the day" (08:09). Meanwhile the
  news had the auction standpipe "the thaw is due mid-morning" (06:51) and "running again as the morning warms up"
  (07:10), while Gordon said "the frost is holding firm" at 09:42.
- **The weekend disagrees:** "a band of cloud is heading our way for the weekend" (09:20) between "no real change on
  the way for the weekend" (09:15) and "sunshine from start to finish" for Saturday (09:42). Cloud "from the west by
  late afternoon" Friday (23:47, 06:40, 08:43) against "not a cloud" and "sunny all day" in most others.
- **"The same as" is a new tic:** 19 of 56 say the figure is the same as the last forecast, before, earlier, last
  time, "exactly where we left it". The prompt's "THE LAST FORECAST ... Keep to it" is said aloud. Four say "the same
  as yesterday", and one "the same as this afternoon": both false (Thursday morning was 7, and there was no
  afternoon weather).
- **Words against the figure:** 09:26 temp_c -4, spoken "Yesterday's four below has eased a touch, so expect minus
  five" (eased, and colder, and not -4).
- **"Sunny" at night:** the map's states have no clear night (`models.py` `map_state`: sunny, cloudy, rain, storm,
  snow, fog, wind), so a clear night is `sunny` and Gordon says it: "a clear, bright one tonight: sunny" (23:41), "the
  map shows sunny skies" after dark (on the 26th at 21:06).
- **Elsewhere:** one field report at 23:29, "Twelve degrees of nothing much for the rest of the night, and a sharp
  frost by morning". The herring "coming in with the thaw" (22:04 monologue, 22:08 links) is the auction story's
  word, not the weather. The sofa (06:29, 06:32) said minus four, right.
- **Tides held** against `tides.py` (Friday 03:00 / 09:13 / 15:25 / 21:38, the ferry gap 14:35-16:15). Small slips:
  low water "just after quarter past three" (06:46, 09:36), Saturday's high "ten past ten" once (06:15; 10:03), "turned
  on the flood" after high water (08:37).

**Fixed (2026-11-27, the user; not yet aired): the station's forecast, `newsroom/forecast.py`** (see ENGINE.md).
A low, a high and a sky for each day in `World.forecasts`, made in code from the day before, seeded by the date;
the first from the last weather on record, so the real town's first day is Friday 27th, -4 to 4, sunny, and
Saturday 0 to 6, sunny, Sunday cloudy, 5 to 9. Gordon is given the figure now, today's high, tonight by its day's
name, tomorrow, the day after and yesterday; more than a degree off or on another sky is asked once more. Every
other writer's briefing has the same figures ("Weather (the station's forecast...)", in place of "Last weather").
The anchor of `15a9f4c` is gone. After dark "sunny" is said as clear (the map still has no clear-night picture).
- **Replayed with Haiku** on a scratch copy of the town (ten weathers from Friday 21:05 to Saturday 09:45, and a
  sofa): all ten on the forecast's figure and sky at the first ask; every one agreed on tonight's zero, Saturday's
  six, Sunday's cloud and nine; no "same as". The first replay showed two things the prompt then fixed: Gordon told
  the viewers the map shows a clear night as sunny "only out of habit" (given a reason, he said it), and before
  dawn "tonight" was taken as the night it was still in (each night is now named by its day).
- **Also:** the briefing's weather line is the airing's (`summary_for_prompt(at=)`), not the writing's ten minutes
  earlier; a station off for days carries on from its last weather (up to 14 days), so the seed holds whenever the
  next night is; the backdrop's grade, the travel board and the teletext weather and ferry pages read the
  forecast's sky, not the last script's (the sky changes at midnight, hours before the first morning weather).
  A third replay after these: all ten again on the figure first time, every "tonight" the right night.
- **The light by the sun (2026-11-27, approved on `data/contact-sheets/2026-11-27-light-by-the-sun.png`):**
  `newsroom/sun.py` gives sunrise and sunset by date, and the art's day/dusk/night, "clear" for "sunny" and the
  forecast's coldest hour all follow it (ENGINE.md "The sun"). Christmas Eve: night until about 07:35, dawn to
  08:40, dusk from 15:50 to 17:10, then night with the lamps lit (it had glowed with sunset until 20:00). Not yet
  aired. Open: no clear-night picture on the map.

**Pocket lines that run on (2026-11-27, TODO):** Pocket's own "Maximum generation length reached without EOS"
warning (once a night or so) is now caught while a line is voiced; the line is done again with Pocket, then
Kokoro's if it runs on twice (`tts.RanOn`, `POCKET_TRIES`). On a real night look for "pocket ran on" in the log:
each one is a take that would have aired cut off or babbling.

**Game facts (2026-11-27, TODO):** a Wits title that gives a round, the lead or the quiz to the wrong pub is put
right in code ("wits: title ... gave it to the wrong pub" in the log; 3 of 14 titles on the 16th and 24th). A High
Water round that puts a climber on the wrong step is asked once more, then stands ("steps still wrong after asking
again"; 2 on the 24th). Neither replayed with the model: watch the next Channel 8 evening.

**The ticker's weather and the idents' words (2026-11-27, TODO):** a weather headline now gives way to the next
weather's on the ticker and leaves it 3 hours after it aired (`player.TICKER_WEATHER_S`), so breakfast no longer
opens under the evening's "Clear Spells Overnight". An ident is baked again when its line's spoken form changes
(a names.toml respelling, a two-way word, its voice or pronunciation), not only its music: the line as voiced is
kept beside it as `assets/bumper_<show>.wav.said` (23 written for the committed idents as they are, nothing
baked). A rebake happens at the station's start, so **a changed `assets/bumper_*.wav` in `git status` after a run
is a new take: listen before committing it**, as for the music.

**One station to a town (2026-11-27, TODO):** a station claims `<world>.lock` (`data/world.json.lock`) before it
touches anything, and holds it until the process ends (`newsroom/townlock.py`, an OS lock, so a crash or a kill
leaves none behind). A second station on the same world logs who holds it ("Channel 7, pid N, since ..."), waits up
to 90 s, then exits with code 3 ("not starting: ... is already on air"); the launcher's window shows "station exited
with code 3". **The restart route still works:** a closed station waits at most 30 s for its workers and then saves,
so a new one started at once waits for that and goes on. Rehearsed headless on a copy: the second waited 16 s and
claimed the town 2 s after the first's `exit:` line (the windowed `--obs` close not rehearsed, but it ends the same
way). A refused launch from the night launcher has still copied `world.json` over that day's pre-night backup (as on
the 26th): harmless, since the town it copied is the one on air, but that backup is then not the night's start.
Channel 8 beside Channel 7 therefore needs `--world` on a copy (or `--scratch`) until one process carries both.
Every `world.save()` claims too, so the modules' CLIs that save (desk, senior, meeting, special, adverts,
workers) fail at their save beside a station on that world; `python -m entertainment.creative review` claims before
its Opus call (`notes` and `--dry` don't save, so they still run). Tried with two `--no-window` stations on one
copy: the second waited 90 s and refused, the first ran on, the real town untouched.
- **To see on a real night:** the weathers' figures across the evening and the morning, the sofa and the news
  saying the same, and the first day's seed from the -4.

**Seen at 22:00 (the user saw -1 then -4): the temperature walks down a degree a report.** 21:04 to 21:48: 4, 3, 1,
0, 0, 0, 0, -1, -2, -3, -4. The 25th the same: 13 at 19:23 to -6 at 23:47, one degree a weather, stopped only by
the small hours' gap; Morning Tide then opened at 6 with "the frost lifting". `forecast_drift` (`writers.py`) holds
each weather within 2 degrees of the *last* one, and `_last_forecast` tells it "(a degree or two lower after dark)",
which Haiku takes every time: every step passes, and nothing stops the sum before the model's -40 floor. Also seen:
21:48's map said -4, Gordon said "minus three".

**Fixed and restarted at 22:04 (the user):** `World.record_weather` keeps `anchor_c`/`anchor_ts`, the first forecast of
the last three hours (`world.WEATHER_HOLD_S`), and `forecast_drift` and `_last_forecast` hold to it, within 2 degrees;
"a degree or two lower after dark" is gone, and the prompt asks for the spoken figure to be temp_c. A world saved
before has no anchor: the last forecast stands in. 1296 tests pass; `15a9f4c`, not pushed. The first run closed its window
cleanly at 22:04:18 (`station-2026-11-26-2104.log`, The Last Ferry saved as `2026-11-26 22-00 The Last Ferry.mp4`),
the second started 22:04 (`station-2026-11-26-2204.log`, The Last Ferry again from 22:04, ends about 10:04). Its
launcher overwrote `world.backup-2026-11-26-pre-night.json` with the 22:04 town; the town before the night is
`world.backup-2026-11-26-2104-pre-night.json`. The anchor started from the last weather of the first run (-4 at
21:48), and held there all night: see the check above.

## The night of 2026-11-25: a real Channel 7 night, no pictures

Started 19:20 from `data/night_channel7_nopictures.cmd` (no ComfyUI, the user), `--minutes 720 --obs`, log
`data/logs/station-2026-11-25-1920.log`. The first try at 19:16 (`station-2026-11-25-1916.log`) ran on templates:
the user's Anthropic key had expired (the API's 401 "invalid x-api-key"; the log says "authentication failed").
Stopped after two segments; a one-minute `2026-11-25 19-16 Coastwide.mp4` in `E:\recordings` is that try. The
world as it stood before either start is `data/world.backup-2026-11-25-1915-before-key-failure.json` (the
launcher's `pre-night` backup was taken again at 19:20, after the first try's save). The first Channel 7 night for
the six fixes below that touch it (the line slack, the advert names).

**The night ran clean** (07:20 exit; 673 segments, 59 adverts, no filler, no templates, 15 OBS files), but its
prompts were the biggest yet: Haiku 4.12 M in (seven-night mean 3.31 M), DeepSeek 920 k (642 k). The back office's
was the running-stories pool: `summary_for_editor` told every waiting story in full, and the pool filled from 12 (14
Nov) to 48 after memos could move stories into it, level since the 22nd; the desk's threads came to 39,000
characters. **Since 2026-11-26** the pool is one line a day for the desk, the editor, the specials and the shows
(`world._pool_lines`: id, title, coverage), in full only for the desk's reach; the senior editor (its review and its
seat at the editors' meeting) still sees it all (`pool_full=True`). On the 25th's town: 52.6k characters to 25.8k.
To watch on the next night: the story desk and editor inputs (about 9k tokens a call, not 16k), and new threads that
repeat a pool story's title. Haiku's growth is new sections (town talk, the town calendar), each with its own limit.

### The night's log, read in full (2026-11-26)

No ERROR, worst p99 14.4 ms, buffer never low after 19:24. Five validation retries, all mended on the second ask (two
empty headlines, fixed by `03201f0`; two guests with no name; two specials outlines with a guest_role over 50
characters). None was over a line cap, so `2229c0d`'s slack wasn't tried. Advert names and seats need frames: not
checked.

- **Specials came round again (fixed, see below).** The editors were shown `specials[-10:]`, about two days at five or
  six a night. Every repeat on record had its earlier one 11 to 15 entries back: last night the Green Ring (as the
  documentary), the lamp logs, the front-row woman and the lifeboat fund (its third in six days); on the 23rd the
  pool, the school ferry and the sealed drawer.
- **The specials editor never sees the senior editor's memo.** The memo held the front-row woman and the second
  engine until 3 December. The Woman in the Front Row aired at 03:20 anyway (one new detail: Marjorie Pell "has a
  candidate"). The Second Engine was ready at 06:54 and never aired. It is marked dropped (`data/cache/75fd33c53e7b41af.aired`),
  so `resume_ready` won't put it out; its specials entry stays, which rests t433 until 3 December. Every memo of the
  night carried the hold, so the latest is enough: **since 2026-11-26** the specials editor, the documentary editor
  and the outline writer (specials and documentaries) read it, with the meeting's actions and canon
  (`meeting.for_specials`).
- **Lorna Pascoe was on eight times** (three interviews, a link, a report, three repeats). Slot 187 kept the job
  "retired schoolteacher and amateur timekeeper" after both asks (her record: sea-swimming club member). Only her
  memory was dropped, so the lower third (`player.py:768`, `line.guest_role`) most likely showed the wrong job at
  22:31 and in the 00:16 repeat. **Since 2026-11-26** a guest still given another job after the second ask is
  captioned with the job on their record (`writers.script_segment`, `role`). What they say about it is unchanged.
- **One tide time stood after two asks**, at 22:14: "high water just after twenty to eight this evening". The table
  said 19:57. 7 asked again, 1 stood (11-22: 2 stood).
- **Two lines hit Pocket's length cap and end still sounding**, for the user's ears: `2026-11-25 19-59 The Inquiry.mp4`
  about 28:37-28:52 (slot 64, line 5, "the word 'yet'"), and `2026-11-25 22-00 The Last Ferry.mp4` about 39:18-39:36
  (slot 193, line 2: 21 words in 17.4 s, probably babble after "slippery").
- **Annals 2026-11-24 have no stories:** a Channel 8 day moves no story, so Tuesday will be thin in Sunday's review.
- **The 19:16 false start** left three template residents in the town (Len Hargreaves, Abi Okoro, Maureen Tate).

**Fixed (2026-11-26, not aired):**
- The editors see every special and documentary of the last 14 days, one line a story with the days of any before
  (`world._specials_lines`), kept 60 days, not the last 30.
- A story with one in the last 7 days gets no other (`world.recent_special`). The specials editor's commission turns
  into a pass. The documentary editor isn't offered the story, is asked once more if it names it, and makes none
  tonight if it names it again.

## Picking up after the review of 2026-11-25: the recordings of the 24th, and six fixes

The 2026-11-24 Channel 8 evening's nine OBS files in `E:\recordings` were sampled: the sound of all of them
(`ffmpeg silencedetect` at -50 dB / 2.5 s found nothing; mean about -27 dB), and one frame per segment, 5 s in, as
contact sheets in `data/contact-sheets/2026-11-24-channel8/` (untracked). Nothing was listened to. Scripts were read
from `data/llm_calls/2026-11-24.jsonl` and the cache. Six fixes, all on `master`, **none pushed**:

| Commit | What | Seen on air? |
| --- | --- | --- |
| `4da4c0d` | Presenters keep their own seats whoever speaks first (`player._people` sorts by the show's cast). Nigel sat in Maggie's seat in six Kettle items, Elis in Tegan's once; the rule dated from 2026-10-25, so likely every night | No |
| `bfdd185` | The Coast Road: meetings ask for the resident's answers in two to four sentences (they kept to 18-22 lines but came to ~375 words of 525, so seven waits filled leg 1); a leg that ends on the crossing (`travelogue.ends_crossing`, by the map) says goodbye on it, on the travel backdrop. Leg 1 never crossed on air, and leg 2 starts at the Saltby slip | No; only the meetings change shows in the current series (its leg 1, the only ferry ending, has aired) |
| `6bb5341` | Advert names drop 14, 12, 10 before they're cut (19 of 32 were cut at 14); a bold cut ends "..." (Bahnschrift's "…" in pygame's bold is a bar, so every cut name ended "_"); name and tagline cut at a word when made. Approved on `data/contact-sheets/2026-11-25-advert-names.png` | No |
| `a990926` | The Slipway's Have a Go: briefed as a lesson with only the guest's name (`{featured}`), the feature's first part in full from the cache (`{first}`), and one that opens on "the feature" or a welcome asked again. Slot 30 had been the feature again | No |
| `9a01fbc` | The TV movie keeps night scenes off sets with no night picture (`movies.by_day_only`, from `backdrops.day_art_at_night`): fish_quay, slipway, coast_road, farm, woods, estuary. Dead Reckoning's scenes 20, 21, 29, 33 and 36 aired as a blue-tinted day | Planner only |
| `2229c0d` | A script may come back a quarter over its line cap (`models.line_slack`; 16 allows 20, 40 allows 50), not two lines: problem 1 below. The user chose this over trimming, which could cut a game's scores | No |

**In its own session:** night pictures for those six sets ("Night pictures for six outdoor sets"), ComfyUI as the
fourteen before, on a contact sheet for the user before anything is committed. Once they're in, `by_day_only()` is
empty by itself and Dead Reckoning would air right.

**Seen, not fixed:**
- Wexley Wits slot 90 was titled "The Anchor and Bell Edge Round Five"; The Lugger won it 4-3 (the board, 16-18, was
  right). The creative editor rated Wits "weak": last week's notes mostly ignored.
- High Water round 4 opened with Doris "on step twelve"; she was on eleven.
- The Kettle's On's callers in one hour: Jo Haskett and Joan Haskett, and three Pascoes.
- Marina Row slot 112: the over-long line is most likely Kerra's last (line 13, "...Can we finish now?"), cut off by
  the length limit at about **13:23** in `2026-11-24 20-37 Marina Row.mp4`; for the user's ears. Davey's lines there
  open on about a second of silence with a two-second gap.
- Dead Reckoning scene 30 was written short (6 lines, from the first draft) and skips Jamal hearing the creak;
  scene 31 names the cannery sign after the break, so the story holds.
- Problems 3 and 4 below are still open (problem 2, The Coast Road's failed check, is fixed in `61b428b`; the saved route the
  map turned down, the Kettle booking's Flash overrun).

**Still to do:** push; a night on air to see the six fixes; the night pictures approved; the Late News on a real
night; the film's titles music and the Late News ident by ear.

## Picking up after the Channel 8 evening of 2026-11-24

Channel 8's whole evening on the real town, its first real night since 2026-11-16 and the first on air for High
Water, The Slipway, the 2026-11-19 lengths and the TV movie. Started 18:09 from `data/night_channel8.cmd`, which now
runs `--clock 17:50 --minutes 300` (it had been 18:50 and 132, which stopped at the old 21:00 closedown). Backup
`data/world.backup-2026-11-24-1808-pre-channel8.json` (a first start that failed on a typo in the launcher made it;
the station never opened the world). Log `data/logs/station-2026-11-24-1809.log`. The times below are the log's;
the broadcast clock ran 19 min 11 s behind them.

### The night's review (2026-11-24, from the log only; the recordings not yet watched)

- **The running:** 192 segments, 84 adverts, no filler and no `gap:` lines but the one at start-up; worst p99 6.6 ms.
  Audio into CABLE Input all night (no `audio: no output called`). OBS saved every programme to its own file.
- **On time:** High Water 18:19:30 (18:00 on the broadcast clock), The Slipway 18:46:46 (18:27), The Kettle's On
  19:18:17 (18:59), Wits 20:18:41 (19:59), Marina Row 20:37:38 (20:18; episode 2, "Tamsin Penrose, Allegedly"),
  The Coast Road 20:57:04 (20:38), Dead Reckoning 21:18:13 (20:59), the closedown 22:48:03 (22:29). Exit 23:09.
- **The TV movie, first time on air:** the draw picked Dead Reckoning (Best in Show is next, for the 25th). All 40
  scenes aired; breaks after scenes 10, 20 and 30 ran 187, 182 and 182 s (the scratch rehearsal's were 81 to 96 s:
  the real town has more adverts to choose from); credits 44 s at 22:43:52; five breaks of about 41 s filled to the
  closedown. No warnings from the titles to the close. The Late News did not run: a long film leaves under
  `producer.THEN_MIN_S`, so it still waits for a short film (The Last Lot) to come up in the draw. Scene 30 is 34 s
  and 6 lines; probably written short, worth a look in the recording.
- **High Water, first time on air:** Lenny Gossard and Doris Penhallow; Doris climbed to eleven and took the star
  prize, Lenny went home. Every item by the model but round 2.
- **Model calls:** Haiku 127 (6 failed), DeepSeek Flash 15 (2 failed), Sonnet 9, other Anthropic 10. 104 items by
  the model, 3 by template.

### What went wrong

1. **A script a few lines over its show's cap is thrown away whole.** Two of the three templates:
   - High Water's round 2 (slot 9): Haiku wrote 44 lines twice, against 42 (`LINE_CAPS` 40 at
     `entertainment/__init__.py:267`, plus slack). The template aired at 18:28, 82 s, 20 lines. Rounds 1 and 3
     came in at 32 and 35.
   - The Slipway's links (slot 36): 22 lines, then 20, against 18 (links 16). The template aired at 19:12, 8.6 s.
   - Both attempts write about the same length, so the second ask rarely helps. To decide: trim to the cap (where
     the lines allow it), raise these caps, or tell the second ask the count it came back with.
2. **The Coast Road: a failed check goes straight to the template.** Slot 132, "Down the Quay Steps": "{x5} should be
   Lorna Quayle alone, not []" (a `CHECK_HOOKS` check, after validation), with no second ask. A 9.9 s template at
   21:15. Slots 133 and 135 failed validation once each and were fine on the second ask.
   **Fixed 2026-11-26 (`61b428b`, not aired):** the call log shows the reply was all Lorna, but every sentence was
   word for word from the waits x2 and x3, so `_not_again` took every line. The check (and Marina Row's scene
   check) now raises `llm.AskAgain`, told why whole lines went. Six waits at one place may be more than the model
   has to say: worth watching.
3. **Lorna Quayle's saved route was turned down** at 18:55 as against the map (leg 1 takes the ferry from the quay rail,
   not the Quay Steps; leg 3 starts on the wrong side of the Grey). Probably the 18 places added to the map on
   2026-11-21; not confirmed. A new route, "The Slow Way Round", was planned and leg 1 of 6 aired, so her old series
   is dropped, not continued. To decide: whether a saved route that the map now rejects should be mended, not
   replaced.
4. **The Kettle's On booking:** DeepSeek Flash hit max_tokens (16,000 out, 15,601 of them reasoning), then wrote a
   question over 120 characters; Sonnet booked it (one call, 22k in, 9.6k out). Dolores Finch's fish pie, Carys
   Lunt on the sofa, Sam Lander on the phones.
5. **Marina Row, slot 112** ("Davey Tests Kerra on Road Signs", aired 20:49:55, 78.2 s, 15 lines): Pocket reached its
   maximum generation length without an end on one line. Listen to it in `2026-11-24 20-37 Marina Row.mp4`.

### Still to do

The recordings watched (High Water, The Slipway and the film first); the fixes above; the Late News on a real night;
the film's titles music and the Late News ident by ear.

## The late news after a short film, built on the morning of 2026-11-24 (rehearsed on a scratch town, never aired)

The user chose: **after the credits, Dana at Channel 7's desk** (not mid-film, not before it). A film too short to fill
21:00 to 22:30 with full breaks now has three-minute breaks, and after its credits the slot hands over to *The Late
News* (`entertainment/late_news.py`) until 22:30. So **The Last Lot is fit to air again**: seven films in the draw.

- **The engine:** `Show.then` (new, off by default): once a show's order up to its loop is planned, the producer gives
  the rest of its time to the named show, keeping the first show's end (the schedule doesn't know the second). Not
  with less than `producer.THEN_MIN_S` (five minutes) left: a short film that starts late gets the adverts and the
  close, as a long one. A film that would need more than 30 minutes of news (`movie_night.NEWS_MAX_S`) is still held
  out; the log line says so.
- **The Late News:** the announcer over Channel 7's news tune ("On Channel 8, the late news from WTV, with Dana
  Ferris": `assets/bumper_latenews_8.wav`, baked by the rehearsal; delete it to bake it again), an opening bulletin
  that greets the viewers staying on after the film, the rolling news's loop (bulletin, interview, report, sport,
  weather; about ten minutes a lap), and a closing bulletin with Dana's goodnight. It files as the town's news (not
  fiction, not unfiled), and shares the news's same-story and auction rules (`writers.SAME_STORY_SHOWS`,
  `writers.NEWS_SHOWS`). The ticker is the station's, as on Channel 7: the evening's headlines, Channel 8's included.
- **The scratch rehearsal** (`data/movies/_rehearsal_news/rehearse.cmd`: models off, clock Wed 25 Nov 20:58, a bank
  holding only The Last Lot in `data/movies_lastlot`, log and snaps beside it). The Last Lot's 32 scenes all aired,
  with breaks after scenes 8, 16 and 24 (about 138 s each: whole adverts, short of the 180 asked). The credits ended at
  22:03, The Late News opened at once (snaps 3920 and 3930: the ident, then Dana at the desk with the news ticker and
  Channel 8's bug), closed at 22:28 and the closedown followed. No `gap:` lines but the two at start-up, before the
  film (the workers warming up; the titles were 8 s late and an advert covered it).
- **Not yet:** the news written by the models (templates only in the rehearsal: their items are short, so it ran 86
  items where a real night has about 16, and the template close has no goodnight), the ident by ear, and a real night.
- **Seen in passing:** `tests/test_highwater_show.py` has two failures on the unchanged HEAD as well
  (`test_nobody_climbs_again_soon_or_after_another_channel_8_show`, `..._a_short_list_is_made_up`); not looked into.

## Channel 8's TV movie, built on the evening of 2026-11-23 (rehearsed on a scratch town, never aired)

Channel 8 now runs **21:00 TV movie, 22:30 closedown** (it was the closedown from 21:00). The slot is
`entertainment/movie_night.py`; the films are written, approved, cast and voiced ahead by `tools/film.py` into
`data/movies/<slug>/` (docs/ENGINE.md "The TV movie").

- **Which film:** `schedule.ROTATIONS["movie"]` gives the night's film show (`movie-<slug>`). It is drawn from the films
  fit to air: approved, finished, voiced for the script and cast as they stand, every clip on disk, and long enough. The
  draw takes the one aired longest ago, with a week's rest. The pick is kept in `world.bank_aired`, so a restart airs the
  same film. With no film fit to air, the slot is the closedown, as before.
- **The order:** the continuity announcer over Channel 8's tune ("Now on Channel 8, tonight's film: ..."), the titles,
  every scene, a break at each act's end, the credits, then adverts until 22:30 and a short closing break. The order is
  whole, so a late start runs over and is never cut. The scenes, titles and credits are made ahead
  (`workers.READY_HOOKS`, new); the station makes the ident and the breaks.
- **Fit to air:** six films. With their cards they run Dead Reckoning 77.0 min, Low Water 83.0, Best in Show 83.3,
  Second Reading 83.7, Last Orders at the Wren 84.5 and Quorum 88.1. **The Last Lot (57.1) is held out as too short**
  until the slot has a filler; the user's thought was news borrowed from Channel 7. Not built: where the filler goes and
  who reads it are still open. The "too short" line is logged once a day.
- **The scratch rehearsal** (`data/movies/_rehearsal/rehearse.cmd`: `--scratch`, models off, clock Wed 25 Nov 20:58,
  log and 553 snaps beside it). The Coast Road closed into Best in Show at 20:59 on the broadcast clock. The ident ran
  6.1 s and the titles 21.8 s. Breaks came after scenes 10, 19 and 26, the act ends after its cuts (2.8; 3.1, 3.6, 3.8;
  4.2), and ran 96, 88 and 81 s. The credits came at 22:26, then the fill and the close, and the closedown at 22:29.
  There were no `gap:` lines during the film. The cast never entered the town: the archive has 35 lines "Best in Show,
  scene N", with no text and no people, marked fiction.
- **Small things seen:** asking about the next night's 21:00 (the producer looks ahead) picks that night's film early.
  That's harmless: it's the same pick it would make at 21:00, and it's kept.
- **Not yet:** a real night on air, the titles and credits music chosen by ear (provisionally the strings bed), and the
  filler for short films (built 2026-11-24, the section above).

## Picking up after the Channel 7 night of 2026-11-22

A real Channel 7 night on the real town, started 18:40 from `data/night_channel7_nopictures.cmd` (no ComfyUI: the card
was in use), with OBS recording from 18:48. It ran the code at `4bfd338`: all the fixes of the 2026-11-21 review
(`1c7b43a..dde4e2c`), not the Saltby weather map (`61d5483`, after). Backup `data/world.backup-2026-11-22-pre-night.json`,
log `data/logs/station-2026-11-22-1840.log`.

### The night's review (2026-11-23 morning)

It ran 18:40 to 06:40 and exited cleanly: 660 segments, 46 adverts, no filler, worst p99 13.9 ms. The one ERROR is OBS
not yet open at 18:40. Sound is in all nine recordings checked (Full Time to Morning Tide, mean -26.7 to -27.3 dB,
Seventext -31.6; no silence of five seconds). Full Time's first nine minutes weren't recorded (OBS came up at 18:48).

- **As intended:** the senior editor reviewed at 18:55, 20:54, 22:54, 00:54 and 06:28 (7 merges), held off at 18:45 and
  02:54; 24 desk rounds; the editors' meeting at 18:45 (two Opus turns); 175 overnight repeats.
- **The weekly review** (The Week to Sunday 22 November, aired as "Frost, a Thousand Names and a Saturday Roar") was
  commissioned at 18:47, aired 21:01 for 13 min 30 s against a 15-minute target, and was repeated at 02:02.
- **Model use:** Haiku 475 calls (7 failed validation once), 3.79M in (1.80M from the cache), 286k out; DeepSeek
  thinking 96 calls, 881k in, 267k out; Sonnet 8; Opus 2.

**What the 2026-11-21 fixes did on air** (log counts, and the scripts as filed in `data/cache`):

| Fault | 2026-11-21 | 2026-11-22 |
|---|---|---|
| Tides/ferry wrong in items given the tables | 13 of 14 news weathers | 2 of 107 items (12 asked again, 2 stood) |
| 24-hour clock read aloud | many | none ("twelve-oh-three" and "Eleven-forty" got through: see below) |
| Presenter thanks themselves | 22 lines | 4 taken off before air, none aired |
| A line in the wrong mouth (two guests) | 4 of 8 Last Ferry second halves | 4 given back before air (the three "Ivy, you'll know…" lines went to the other guest) |
| Miles out of breath | 22 items | 10 |
| Coastwide's links | ten under one caption, trails for things that never came | each its own headline; trails matched what came next; the close is a goodbye |
| The Panel's goodbye | "Back on the third of December, live on The Chamber" | "Back tomorrow at half past eight" (right) |
| Council business invented | committee decisions, minutes | none by a committee; the 5-0 vote of the 19th quoted is real |

### The night's scripts, read closely (2026-11-23)

All 321 scripts first aired that night and the ten documentaries were read, a reader to a group of shows, against the
facts the writers were given (the briefing, and the tide and ferry tables at four times). The readers had the model's
replies, not the filed scripts: every finding a repair could have mended was checked against `data/cache`, and the ones
mended before air are left out. Nothing below is fixed yet.

1. **Open stories' next steps are told as done before their day.** The news delivers a thread's NEXT on the night it is
   given, whatever its date: the bottled ship too tall for the sill (t651, NEXT Friday) at 21:23; the oak chips half
   short (t624, Tuesday) at 21:24; the beeswax labels matching (t623, Monday) at 23:14; the chess ladder chalked (t632,
   Wednesday); the shirt back (t673, Saturday); the mooring rope fitted (t658, Monday) at 21:51 and "on Thursday" at
   21:21. The briefing's line says "a follow-up must deliver the NEXT development or a step towards it" (`world.py:374`),
   and the threads listed there carry NEXTs dated days ahead; only "waiting" threads are held back. The documentary
   "The Eleventh Label" (01:43) and Morning Tide (06:02, the stamp copied) do the same.
   **Fixed 2026-11-23 (`66ce8b0`, not aired).**
   - A NEXT whose day hasn't come, or whose time later today hasn't, reaches the writers marked "NEXT, NOT YET (due
     on Tuesday 24 November; it has NOT happened…)" (`world.said_next`). That covers the briefing, the quiet stories,
     the story Miles is sent to, and the big running story. The desk and the editors still see it bare. On the board
     as it stood before the night, 21 of 22 NEXTs are held at 21:20 on Sunday.
   - A second way in: statuses. An item's `thread_status` becomes the story's status, and before the night 11 of the
     board's 22 statuses shared most of their words with a later NEXT ("Tamsin Rowe's oak-chip sack arrives half
     short", due Tuesday). Three changes:
     - A status that tells a not-yet NEXT as done (half its words are the NEXT's, and nothing says when) is not
       filed (`world.tells_next_as_done`, in `writers.py` where the thread is updated).
     - Such a status already on a thread reaches the writers as "nothing new yet: its planned step is still ahead"
       (`world.said_status`).
     - Both status fields now say a step to come is told as due.
   - **Replayed with Haiku** on the pre-night copy at the night's own times (14 news items, 21:15 to 23:55), against
     yesterday's code in a worktree:
     - Yesterday's code had the grit lorry unloaded "this afternoon" (due Monday morning) and the mooring rope on.
     - With the marking alone, the oak chips and the chess boards were still told as done. Both came in through
       their statuses.
     - With the status check too, the oak chips, chess boards, banjo, ladder, roofs and grit were each built up to,
       not told. One partial slip: Cyril "out with a borrowed tape measure" on the stair the night before his count.
     - Replayed at Monday-evening times on the morning's town, it changed little: only four stories were not yet due.
   - **Not covered:** a thread's title can still name its planned step ("Year 9 Chess Club Sets Up Boards in the
     Academy Hall at Lunch"); a return guest's loose end can still be answered as done (Ivy: the rope "went on
     Thursday"); the documentaries' own research isn't marked (special.py already says "has NOT happened").
2. **The Inquiry fell back to templates three times.** Twice the writer booked THE GUEST, the mayor, for "a councillor or
   board member who will vote on it" (20:08) and "how the town handled something like it before" (20:15), three asks
   each; the code then gave up. The third was a closing line over 900 characters, twice. Five councillors were free.
   It also trailed the mayor four times after both her parts had aired (20:10 to 20:20), and gave Pat Gordon's line
   "Marjorie Pell is my aunt" (20:00).
   **Fixed 2026-11-23 (not aired).**
   - **Booking THE GUEST:** the re-asks after an item books THE GUEST now name someone free
     (`writers._free_for_the_inquiry`, through `_not_the_guest(suggest=True)`). For a brief about the council or a
     vote, that is the first councillor nobody has booked tonight. For any other brief, it is one of the story's own
     people who hasn't been on. If nobody is left, nobody is named.
   - **Trailing the departed guest:** her trails aired although every one of those four prompts said she had LEFT.
     Now an Inquiry script that speaks of THE GUEST as still to come is caught (`writers.trails_gone_guest`: her
     name, surname or office, in a sentence with the programme's own promise: "we will", "next", "here to"…). It
     gets one more ask naming the sentences, and if the second still does it, it stands. Run over the night's filed
     scripts it catches three of the four (the fourth says only "her"). It doesn't flag "who should ask the mayor
     what it will cost".
   - **Overlong lines:** a line over 900 characters is split at its sentences into lines for the same speaker
     (`llm.split_long_lines`, in `llm._parse`), not failed twice and sent to a template. That happened about once
     a night: 14 in the logs since 14 November.
   - **Replayed whole with Haiku:** the night's 23 Inquiry items at their own times, on the pre-night copy with the
     night's commission (the mayor, the same four questions), against yesterday's code in a worktree.
     - Yesterday's code made two templates: an opening link over 900 characters, and the councillor interview after
       the mayor was booked three times. It also trailed the mayor twice after she had left, and put her in a vox pop.
     - The new code made none. The councillor interview booked Alan Penhaligon, as the re-ask named, after one ask.
       Nothing trailed her, so the new check never fired. No line ran long in that run: the split is tested by unit
       test only.
     - In the old run the check would also have caught two harmless sentences ("Our next guest sees it very
       differently from the mayor"; "we will be watching for it"). That costs one extra ask.
3. **Coastwide's links have a new loop.** Seven open "Clive, you've gone quiet again, which in your case means you're
   sitting on something odd about the harbour at first light" (two word for word with the same reply); "The Harbour at
   First Light" is the caption four times; eight headlines are "Clive's X and What's Coming Up". One link still opens
   "Good evening, and welcome back to the middle of Coastwide" (19:42). Five weathers in the hour, two minutes apart at
   the end, with 12, 8, 8 and 11 degrees.
   **Fixed 2026-11-23 (not aired), except the weathers.**
   - **The cause:** the middle links had no brief, and the links' system prompt said "Clive has usually found an odd
     fact". So all nine were Pat prodding Clive for a fact. Each prompt listed the last links "how they began",
     told only to avoid their subjects, and the opening was copied.
   - **Briefs for the middle links:** each now has an angle for each lap (`schedule.py`, as the other middle items
     have). Clive's odd fact comes once a lap and never next to another. The rest: something Pat noticed on her way
     in; a viewer's message or photo; a birthday or thank-you to mark; what's on in town this week; a small
     disagreement; something from the last item. The system prompt says the fact comes only when the item asks.
   - **The prompt:** the last links' list now gives their openings and captions as off limits: other first words,
     not the same line to Clive, a caption of its own. The caption is now kept on the aired record.
   - **A check:** a middle link whose first four words are an earlier link's, or most of its first eight, or
     whose caption is most of an earlier link's, gets one more ask. Whichever of the two repeats less stands
     (`writers.link_echoes`). Over the night's filed links it catches 8 of the 9 repeated openings, and "Good
     evening, and welcome back to the middle of Coastwide" (it matches the opening).
   - **Replayed with Haiku:** the night's twelve links at their own times, on the pre-night copy.
     - Yesterday's code opened five of them "Clive, we have had lamp posts, clocks and beeswax tonight".
     - With the check alone (no briefs), the openings still circled "Clive, you've been quiet since…", three
       word for word, after seven re-asks.
     - With the briefs, the ten middle links were ten different things: a sailmaker Pat passed, a lighthouse
       cat, a biscuit-tin dispute, a viewer's roast photo, a ninetieth birthday, what's on this week. One re-ask
       fired, on a fact link that came straight after another. That led to the spacing now in place, which is
       tested and not replayed.
4. **Facts drift between items and from the briefing.**
   - Full Time has Polgrey "two-nil win over Greymouth Athletic" (18:51) and "lost two-nil to Greymouth Athletic"
     (18:54); "a clean sheet" in the 3-1; the Wreckers' 14 November "a fortnight back" (also The Last Ferry and the
     news); the news says the Tides are "on top of the league" (they are 4th) and invents a points table.
   - The Last Ferry gives high water "at twenty-five to five this afternoon" (17:25: 22:00, a slip the check missed) and
     has the tide high or rising in six items while it ebbed to the 23:38 low.
   - Dolores runs "a chip van" on The Panel; Tam Buchanan is the ferry skipper on Coastwide; Brenda Fisk's shop moves.
   - Documentaries disagree on the wage book, the lifeboat suits (paid and fitted, or two unstitched) and the plaque.
5. **The weekly review's repeat is told for Sunday at 02:02 on Monday**: "Earlier today, this Sunday", "due tomorrow".
   The overnight documentaries likewise tell the small hours as evening ("half past six this evening" at 02:46).
6. **The known three from the scratch evening, all still there:** "live on The Chamber at eight" read aloud (The Panel's
   chair 20:55, guests Helen Strand 23:41 and Gerald Thorne 23:52, the news 21:54 and 23:54); a panellist addressing
   himself ("Gerald has been waiting for the numbers", 20:33); a guest booked as "Gordon Pell, resident, Harbour Row"
   (news 23:47), with Gordon Ashdown, Gordon Fairlie, Tamsin Kearley and Tamsin Rowe as guests too.
7. **The loops and the same few, smaller than before but there.** The Last Ferry's letter is the same letter three times
   (22:06, 22:19, 22:48) and seven guests come back for a second half after a full goodbye; The Panel's engine question
   is asked four times, "fourth question" twice; Morning Tide airs the fire station item word for word twice and the
   lifeboat item twice in three minutes. Ivy Marchetti in 26 news items, Dougal Crane 19, Bernard Moss 15; ON A LOT
   LATELY was in 298 prompts and residents named in it were still booked (Marjorie Pell three times on The Last Ferry).
   Seven Ruths on Coastwide, four on The Last Ferry.
8. **The hour and the day, smaller.** Sunday as a weekday on Coastwide ("the school-run corner", "sold out on a
   Monday"); Monday's Morning Tide says "the weekend is nearly here" and asks what's on "this weekend"; the news says
   the shops are open "until about ten tonight" at 23:10 to 23:39; "a lovely afternoon for a sail" at 23:12.
9. **Writing.** 84 of Dana's news items and all 20 news weathers open "Good evening" (none is a programme's opening);
   "twelve-oh-three" and "Eleven-forty" read as figures (forms `clock_read_out` doesn't know); garbled lines on every
   show ("Gwen Rowley, not Gwen Rowley the painter"; "a pair of oak chips on the shelf in Fowle and Sons").
10. **Small:** the briefing's town history lists "1871: Background: Port Wexley is founded…" three times.

**Came back clean:** the ferry's running state everywhere (nobody aboard after 22:45 or before 07:00, the last-ferry
times right); today's tide table never given as tomorrow's; the scores, scorers and dates of the Tides, the Wreckers and
the darts in the news and the review; the holders of each job in the news; the auction figures; council dates.

**The weekly review's length:** stay at 15 minutes. It is about 2,000 words and already recycles (the 3 December meeting
about seven times, the hake and Polgrey three each); the week's real material is six stories, and the stories it left
out are a day or two old. Its nine sections are each a stand-up at a place plus a guest, grouped by place rather than
by day, and four of its seven guests are the over-used residents. Thirty minutes would need invention.

**Fixes, in the order they would pay:** a thread's NEXT held until its day, in the briefing as well as for waiting
threads (1); The Inquiry naming a free councillor or resident when THE GUEST is booked twice, as `_send_miles` names a
story (2); Coastwide's links told their last two openings, as `_came_round` does for briefs (3); the review and
documentaries re-timed, or not repeated, after midnight (5); the three known faults (6); "Good evening" only on a
programme's first item (9).

### The rest of the review, fixed on 2026-11-23 (one commit after `7eb8718`, not aired)

1. **The small hours told as evening (review item 5).**
   - `special.airs_at` gave every documentary its 21:00 slot whenever that was later than now. So one written at
     02:43 on Monday was told it aired at 21:00 that evening; it went out at 02:46 with the auction at "half past six
     this evening". Overnight it is now told the minute it airs.
   - The week's review repeated at 02:02 can't be re-timed (it's audio). Its label now says when it was first shown:
     "THE WEEK IN PORT WEXLEY · REPEAT FROM SUNDAY" (`documentary.repeat_label`).
2. **The three faults from the scratch evening (item 6).**
   - **The Chamber trail:** "live on The Chamber at eight" comes out of guests' and panellists' lines as the script is
     filed (`writers.no_chamber_trail_from_guests`). A presenter may still trail it.
   - **A panellist speaking to or of himself:** one more ask, naming the lines (`writers.own_name_lines`). With three
     panellists the code can't tell whose line it is.
   - **A new guest with a presenter's first name or whole name** (Gordon Pell, Gordon Ashdown, Gordon Fairlie): one
     more ask (`writers.presenter_named`). Someone the town already knows keeps their name.
3. **The sport against the sports desk (item 4).** `sport.slips` checks every script before it is filed: how long
   ago the Tides' and the Wreckers' last games were, each side's place in its league, and another football match's
   score or winner. A script with a slip gets one more ask naming it, and the one with fewer slips stands. The
   briefing's sport line now ends "no other club's result, no points totals, and each side's place exactly as
   given".
   - Over the night's 331 filed scripts it flags 7 slips, all real: "this afternoon" and "today" for Saturday's
     game, "a fortnight back" for eight days ago, and "on top of the league" in fourth. It flags nothing wrongly,
     once fixtures were left out ("beat Saltby Rovers, next away to Polgrey").
   - It can't catch Full Time's "Their two-nil win over Greymouth Athletic": the line never names Polgrey.
4. **"Good evening" midway (item 9).** A presenter's opening "Good evening" comes off as the script is filed
   (`writers.no_hello_midway`). That covers every news item except a bulletin in the first three minutes of an
   hour, and every middle item of a programme with an opening. Morning Tide's news, a programme's opening and a
   hello to a guest by name keep theirs. Over the night's scripts it takes off 113 (all 20 news weathers, 53
   bulletins, 23 field reports).
5. **Coastwide's weathers (item 3).**
   - The lap's weather is gone, which leaves the top of the programme's and the closing's (five became two).
   - The last forecast is kept with its time. Within three hours, the next is told to keep to its temperature
     (within two degrees) and its sky (`writers._last_forecast`). One more ask if it doesn't
     (`writers.forecast_drift`).
6. **Two ways a step got out early (item 1's leftovers).**
   - **A story title that names its planned step** is marked in the writers' briefing: "its title names that
     planned step, which has NOT happened yet".
   - **A returning guest's loose end whose answer is a step not yet due** says so: "Its answer isn't known yet: it
     is the next step of [t…], due tomorrow…" (`writers._not_settled`). This is the case where Ivy said the rope
     "went on Thursday".
7. **Replayed with Haiku:** 12 mixed items on the pre-night copy (two Coastwide weathers, news bulletins, weathers,
   field reports, sport and an interview from 23:00). There were no templates or errors.
   - Six greetings were taken off, and the 23:00 bulletin kept its own.
   - The news weathers agreed (five, then four degrees).
   - The sport was right both times, so its check didn't fire.
   - Not replayed: The Panel (the self-address ask) and a returning guest with a step not due.

### The last of the review, fixed on 2026-11-23 (`5323cc3`, not aired)

Everything left from the list above: items 4 (the rest), 7, 8, 9 and 10, and the documentaries' cross-check. Each
check was run over the night's 321 filed scripts first. The counts below are caught / wrongly flagged.

1. **The tide's state (item 4).**
   - **The example:** the prompt's example time is now today's own first time. The fixed "twenty-five to five this
     afternoon" was Saturday's 16:35, printed in every prompt, and The Last Ferry gave it as Sunday's high.
   - **Which way it's going:** a new line, "RIGHT NOW the tide is falling (the ebb…), towards low water…", or rising,
     or on the turn within 30 minutes of a high or low (`tides.tide_now`).
   - **`tides.state_slips`:** catches the tide called rising while it falls (or the reverse), or high within two
     hours of low water (or the reverse). On the night: 6 flagged, 5 real ("the tide's still making" at 22:27, "very
     high against the steps" at 22:55, "the water is right up the bottom three" at 23:03…). The sixth was doubtful:
     "spring tides, so the water runs high".
   - **`clock_slips`** also reads the sentence that carries a tide sentence on ("It came up to…"), which is how the
     wrong time escaped: 1 more caught, none wrongly.
   - **Fewer slips stands:** the tide re-ask keeps whichever version has fewer slips, not the second regardless.
2. **The day and the hour (item 8).**
   - **Weekdays:** every weekday now has a note ("It is Monday: the weekend is over…"), not just the weekend.
   - **Sunday's shops** "don't open until about ten in the morning and shut by mid-afternoon". "Open late (about
     ten)" had aired as open until ten that night.
   - **Weekend briefs** are skipped from Sunday to Wednesday (`producer._WEEKEND`), so Morning Tide's "the weekend
     ahead" isn't given on a Monday.
   - **When it airs:** the "Today is" date and the greeting go by the airing time, not the writing time.
   - **The late weather's sailing aside** is "after dark, about tomorrow's sailing".
   - **Not wired in:** a check for "this afternoon" at night. It flagged 5 on the night: 2 real, 1 doubtful, and 2
     wrong (a forecast for tomorrow, a remembered scene).
   - **Not a day fault:** Coastwide's "school-run corner" is a place in thread t625. "Sold out on a Monday" was a
     loose end asked on Saturday. A loose end that names a weekday which hasn't come since it was asked is now
     marked "isn't known yet" (`writers._day_not_come`).
3. **The loops (item 7).**
   - **The Last Ferry's letter:** the letter no longer gets the theme (`rundown.UNTHEMED`). Since an earlier item
     came round, each prompt shows what it said, not just its headline (`_came_round`, 220 characters).
   - **Part one:** a guest's first part is told they're back after the break (`work["continues"]`, set by the
     producer).
   - **The Panel's loop:** the email, "back to a question that split them" and the vox pop go to a question not yet
     gone back to (`panel._back_to`, recorded on the booking), and are told not to number it. "panel" stays out of
     `LOOP_NET`: once the loop's question items are exempt, the net would only catch what `_back_to` now prevents.
   - **Morning Tide** tells a story once in its last eight items (`SAME_STORY_SHOWS`). On the night: 3 flagged,
     all real (the fire station, the lifeboat, the big tides). This also fixes a latent bug: with no thread on
     either item, the check returned None, which meant "fine".
   - **The over-used:**
     - `World.rested_names` now rests officials too, from 12 items (Ivy Marchetti was in 26).
     - The rested are no longer offered to the running order (it offered Marjorie Pell), The Panel, or a return
       visit.
     - A NEW guest whose first name is worn by three or more people today gets one more ask (`worn_names`).
4. **Facts that drift (item 4).**
   - **`role_drift`:** a known person given a job that shares no word with their record gets one more ask. If it
     still drifts, a memory that talks about the other job isn't kept. On the night: 5 of 123 guests flagged. 3
     were real: Tam Buchanan as "Foot ferry skipper", Dougal Crane (a roofer) as "harbour hand", Kit Anand (coffee
     stall) as "Trading standards advisor". The other 2 were hobbies, and the ask says a hobby may be added to the
     job.
   - **Tam's memory:** "Has run the Saltby foot ferry for thirty-one years…" was taken out of `data/world.json`
     (backup `data/world.backup-2026-11-23-before-tam-fix.json`; nothing else changed). Then, at the user's say,
     Dougal Crane's two mooring-rope memories and Kit Anand's roofing-scams one (backup
     `data/world.backup-2026-11-23-before-dougal-kit-fix.json`).
   - **Not covered:** a claim inside a line (Dolores's "chip van", Brenda Fisk's shop moving).
5. **Documentaries and specials see each other** (`special.earlier_programmes`, in the research, the outline and
   every section). That means up to five aired ones sharing their people or words, whatever thread they were on.
   The archive keeps only 400 characters of each, so a fact deeper in one isn't seen.
6. **Small (items 9, 10):**
   - **The town history** gives each fact once, known by its date and first six words, and the "Background:"
     label goes.
   - **"twelve-oh-three"** after a clock cue is said "three minutes past twelve". Phone numbers ("seven oh seven")
     and "my eleven-forty" are left alone.
   - **Who Said That?** reaches back a fortnight, then a month, before the bank tops it up. The editor's "prune and
     smallest prime were filler" came from the rehearsal's moved clock; the real town had 180 usable lines this
     week.
7. **Replayed with Haiku** on the pre-night copy, with the night's late rundown and Panel booking, old code (`057094d`)
   in a worktree against new. There were no templates or errors in either.
   - **The Last Ferry 22:00–22:50 (34 items):**
     - Part ones ending in thanks or goodbye: 7 of 7, now 0 of 7.
     - The four letters were four subjects. On the old code two were the theme's "who holds the small hours".
     - The new tide check caught two "tide coming up" lines.
     - Three real job drifts were asked again, among them a saddler as "competitive rower".
     - The harness doesn't set `first_part`, so its "cont" items booked new guests in both runs. The many "was just
       on" re-asks are that, not this change.
   - **The Panel (night's briefs mapped to the new ones):**
     - The email took the plaque, the vox pop the pool, and "back to a question" the engine.
     - "Second engine or harbour wall…" was a headline three times on the old code; now it is once.
     - No loop item numbered a question.
   - **Morning Tide 06:00–06:36:** the same story told again went from 6 to 2, with 6 re-asks. The replay passes
     the night's briefs, so its 06:28 "weekend ahead" brief is still in; the producer's skip is unit-tested.
   - **Five late weathers:** the tide falling, then on the turn at low water, in all five. One still said "a lovely
     day for a sail" about tomorrow.

## Picking up after the Channel 7 night of 2026-11-21

A real Channel 7 night on the real town, started 18:34 from `data/night_channel7.cmd` with the pictures on. The backup
is `data/world.backup-2026-11-21-pre-night.json`, the log `data/logs/station-2026-11-21-1834.log`. It ran the code as
it stood at 18:34: none of that evening's work (the council fixes, The Chamber's turns, the weather map, the travel
board, the route map, the town close up) was in it.

### The night's review (2026-11-22 morning)

It ran 18:34 to 06:34 and exited cleanly: 660 segments, 48 adverts, no filler, no fallbacks, no stand-ins, worst p99
12.0 ms. Sound is in all seven recordings checked (Full Time, Coastwide, The Inquiry, The Panel, The Last Ferry,
Seventext, Morning Tide: mean -26.6 to -31.6 dB, no silence of five seconds).

- **As intended:**
  - The senior editor reviewed at 18:52, 20:52, 22:52 and 00:52, and held off at 18:38 and 02:52. Eight merges.
  - The desk made 24 rounds, six of them with nothing to do; nine seeds; stories moved in the pool.
  - The editors' meeting at 18:41, four turns and the minutes.
  - 173 overnight repeats, in line with the nights before (175, 188, 184).
- **Both of the 20th's fixes aired and worked:**
  - **The Last Ferry booked nine guests, each once** (an interview and its second part). No guest came back.
  - **The closes waited for their endings.** t506 (the row) closed at 19:09, after the 18:35 bulletin on it. t586
    (the match) was held at 19:09 ("is to close once its ending at 15:00 has been reported") and closed at 21:09,
    once the desk had folded the result's own thread into it. t606 (half-time, no clock time) was held twice and
    closed at 21:39.
- **Miles's report was the hake fourteen times running.** "Hake Glut Keeps Fish Quay Busy Into the Night", from the
  fish quay, was written for every field report from 23:06 to 23:48, and went out again in the repeats (13 times).
  - The prompt listed it three times under MILES'S LAST REPORTS, "this one goes to a different story and place".
  - Nothing asked again: one item a cycle never makes two of the news's last four (`_same_story_again`).
  - **Fixed the same morning:** a field report that tells one of his last three again, by its thread or its
    headline's words, gets one more ask, and the code names the story he goes to: the first quiet one he hasn't just
    done (`writers._reported_already`, `_send_miles`). Replayed with Haiku on a copy of the town, from three hake
    reports: eight reports, eight different headlines, the new ask twice. Not aired yet.
- **Two templates:** Coastwide's interview at 19:29 (Dev Ramachandran: no valid output in two attempts), and The
  Inquiry's feature at 20:14 (it booked THE GUEST, Gerald Thorne, for an item that isn't his).
- **The pictures** (shadow mode): ComfyUI came up at 18:37 and the painter made 101 pictures, the last at 06:26; 47
  more were skipped as the same story again. The launcher stopped ComfyUI at the end and the card is free.
- **Model use:** Haiku 575 calls (7 failed validation once), 3.59M tokens in (1.70M read from the cache) and 294k
  out; DeepSeek thinking 102 calls, 796k in and 251k out; Sonnet 7 calls, 130k in and 17k out.
- **Small:** in the replay Haiku put "the Ferryman bar" in Saltby; the Ferryman is by the Quay Steps on the new map.

### The night's scripts, read closely (2026-11-22)

All 325 scripts first aired that night (about 65,000 words; the 173 repeats left out) were checked mechanically
and read line by line, a reader a show, against a sheet of the station's own facts. The claims below were checked
against the scripts. None is fixed yet, except the hake.

1. **The tides and the ferry are wrong in nearly every forecast.** 13 of the evening news's 14 weathers, 4 of the 6
   late ones, and Coastwide's.
   - Saturday's table is given as "tomorrow" ("High water tomorrow comes at twenty to five in the morning, five
     point one metres": Sunday's was 05:00, 5.3 m). `tides.for_prompt` gives today's table only.
   - Times already past are told as to come ("high water at sixteen thirty-five" at 19:06), and the reverse.
   - The ferry sails in its low-water gap (none 21:58 to 23:38): Miles is "out here on the last ferry" at 22:24 on
     The Last Ferry; Morning Tide has it "running since seven" at 06:20.
   - **Fixed 2026-11-22** (`tides.for_prompt(day, state, now=...)`, `tides.said`, `tides.ferry_now`). The writer now
     gets, for the minute the item airs: today's waters split into those gone and those to come, tomorrow's table,
     the ferry as it is right then (not yet running, running, in its gap, finished, off) and tomorrow's ferry. Every
     time is given in the words to say with its figures after it ("at twenty-five to five this afternoon (16:35)"):
     told the figures alone, Haiku said "twenty-five past four".
     - Replayed four times with Haiku on a copy of the town, the same twelve items each time (ten weathers at the
       night's own times, The Last Ferry's vox pop in the ferry's gap, Morning Tide's report before the first boat).
       On the night 13 of 14 weathers were wrong. In the last replay seven of the twelve were clean; nobody was on
       the ferry while it wasn't running and no item gave today's table as tomorrow's.
     - **A check on the clock words** (`tides.clock_slips`, 2026-11-22): every clock time a script says in a
       sentence about the tide or the ferry must be one of the times it was given (within five minutes; a bare hour
       within fifteen), and a 24-hour time read aloud never passes. One that doesn't match gets one more ask, naming
       it (`WRONG TIMES`). Run over the night's own news weathers it flags 13 of 20. In two more replays of the
       twelve items it asked again once in 24, and the retry was right; read by hand, every clock time in both runs
       was a time given.
     - **Still open, and the check can't see it:** the tense. With the right times, about one item in four still
       tells something to come as done or the reverse ("the ferry has stopped for the night" at 21:41, an hour
       and a quarter early; "the first boat was seven o'clock this morning" at 06:31). A slip that happens to be
       another of the given times also gets by ("twenty to eleven" for 22:48 is tomorrow's last ferry).
2. **Results and people change between items.**
   - Coastwide gave the Tides' result three ways in twenty minutes: "at home to Saltby Rovers this afternoon" (19:00),
     "shared the points" and "draw one apiece" (19:03 to 19:20), then three-one. The news and Full Time had it right.
   - Full Time: Shore and Price given two goals each, a "clean sheet" in a 3-1, the Wreckers' win "a fortnight ago".
   - Coastwide's interview captioned Ruby Tennant (19:36) has "Ned Carrow, retired ferry deckhand" answering as
     the rower.
   - The rope is fitted at 18:41 and "on order from the chandler in Greymouth" at 21:58; the red spinnaker has
     flown, will fly on Sunday, and stays wrapped; the hospice tin is counted before its Tuesday count.
3. **Council business is made up.** The Inquiry's guest says the budget committee "agreed the two-panel booking.
   That was a decision", with minutes, none of it in the story; its close then says "what we have not been able to
   establish is who drew that limit". The Panel has "Gerald Thorne's committee decides on the twelfth".
4. **No sense of the hour or the day.**
   - The overnight documentaries tell Sunday morning as past at 01:00 to 03:30 ("By ten past eight the slip was
     empty"; "The mayor came down the steps at half past ten").
   - Morning Tide on Sunday is a weekday: a school run at 06:07 ("Parents are queuing at the gates by the Academy"),
     shops selling out "before nine" at 06:31.
   - Thursday's darts is live tonight; the match crowd is still arriving at 21:01.
5. **Who is speaking.**
   - A presenter thanks themselves at a hand-over, 22 times: Fran ("Thanks, Fran here at the sports corner"), Pat,
     Dana, Rosie.
     **Fixed 2026-11-22.** Over the two days' calls it was 50 lines, nearly all the first line of an item that hands
     over (30 of them Rosie's hand to Gordon): the item follows another, so the model answers a hand-over nobody made,
     with the name it was just given.
     - A rule in every writer's prompt: nobody thanks themselves, and an item's first line doesn't open with thanks.
     - A repair as the script is filed (`writers.nobody_thanks_themselves`): a presenter's opening thanks to their own
       name comes off ("Thanks, Rosie. Gordon, over to you" is "Gordon, over to you"; "Thanks, Fran here at the sports
       corner" is "Fran here at the sports corner"), and so does a first line's thanks to someone who speaks later in
       the item. Run over the 50 lines it mends 46.
     - The other four were a guest's reply written into the presenter's line ("Welcome to Coastwide. Thank you, Pat.
       Happy to be here"): `writers.guests_reply_split_off` gives it back to the guest.
     - Replayed three times with Haiku, twelve hand-overs each: no presenter thanked themselves. In the first, three
       thanked Gordon before he had spoken, which the repair now takes off; in the next two it fired once in 24.
   - Lines go to the wrong mouth: The Last Ferry's second-guest items give the host's line to the guest (4 of 8);
     Gordon and Miles speak a guest's answer.
   - On Morning Tide Rosie reads every headline and Dana never speaks: check whether that is meant.
   - The briefing is read out: "Full council sits on Thursday the third of December, live on The Chamber at eight"
     on The Panel, which then signs off "Back on the third of December, live on The Chamber at eight".
6. **The loops repeat, as The Chamber's did.**
   - The Last Ferry is one five-item cycle five times: the same viewer's letter five times, the papers four, and two
     second halves that rerun the first half nearly line for line.
   - The Panel asks its four questions, says "our final round of the evening", then runs six more items, the first
     question again as "the first question tonight".
   - The Inquiry's four questions are all asked by 20:07 and put again to six more guests; its guest is trailed four
     times after he has gone.
   - Full Time's round-up airs three times; all three guests are Tides players.
   - Coastwide: ten links under one caption, about 25 subjects in 61 items, and a close that is an opening ("Good
     evening, and welcome to Coastwide").
   - The news: the Tides' result in about 34 of the evening's 75 items.
   **Fixed 2026-11-22 for The Last Ferry, Full Time, The Panel and The Inquiry** (not Coastwide: see below).
   - **A brief that comes round again is told what it made before** (`writers._came_round`): "This kind of item has
     come round before on today's programme, as ...: do NOT write that again." The same brief had got the same
     item, as on The Chamber.
   - **A middle item knows the programme isn't over** (`_still_to_come`): "About 22 minutes of The Panel are still to
     come after this: it is not the last item."
   - **The Inquiry's guest has left** once both parts are written (`_guest_has_gone`), and a title before the name
     no longer lets them back in (`same_person`: the replay booked "Chief Inspector Raymond Doyle" again).
   - **The repeat check covers The Last Ferry and Full Time** (`LOOP_NET`), with its own words for a second half:
     "the same guest, but other questions".
   - The Panel's email brief says the question was already debated, not "the first question tonight".
   - **Replayed whole with Haiku and real bookings** on a copy of the town from before that night:
     - The Last Ferry, twice (31 items each): no two headlines alike; three different letters and three different
       papers each time. In the second run (the first didn't link the halves, a fault in the replay script) every
       second half was the same guest on something new.
     - Full Time (14 items): three different round-ups; its guests a Tides player, a sea swimmer and a baker.
     - The Panel (12 items, against 14 to 16): no "final round" before the end. The first question still came up
       three times: its own debate, the viewer's email on it, and "the question that split them most". Two of the
       loop's five briefs go back to an earlier question by design.
     - The Inquiry (19 items): nobody trailed the guest after he left. He was booked again under his title for the
       last film, which led to `same_person`; that fix has a unit test and was not replayed.
   - **Still open:**
     - **Coastwide.** It has its own memory for a repeated brief, so none of this touches it. Its ten links under
       one caption, the trails for things that never come, and a close that reads as an opening are as they were.
     - The Inquiry still puts much the same four questions to each new guest.
     - **A wrong result, found on the way:** both Last Ferry replays opened "Tides draw one apiece". The story desk
       had written the result into the match's story before it was played ("Saltby lead at the break, the Tides
       level from a corner, and it ends one apiece"), against the 3-1 that sport.py works out. That is where
       Coastwide's "shared the points" came from on the night.
       **Fixed 2026-11-22.** The editors' briefing had no sport in it at all, and the desk's own instructions offered
       "a match" as a day to plan a story for.
       - The editors' briefing has the Sport line now, and the desk is told a game's score, scorers and winner are
         the sports desk's (`world.summary_for_editor`, the desk's `_SYSTEM`).
       - A planned NEXT that names a side and gives a result loses it, back to the clause before
         (`sport.without_result`, from `desk._no_scripted_result`), for the desk's updates and for a new story's
         plan. Not a closing note; not a NEXT for a day gone by, or for today after five. A score the story already
         has in its title or status stands ("the 28-19 card goes up").
       - Run over every planned NEXT in the town and its backups of the fortnight (363), it cuts 12, all of them
         games: "the Tides draw 1-1 at Greymouth Athletic", "Liam Tregear's side take it 2-1", "the match goes down
         five-three". Four wrong cuts found on the way were tuned out ("won't", "one short beat", "the meeting ends
         with", "the sand goes down").
       - **Not tested with the model:** in three real desk rounds on a copy of the town, on the match's morning, the
         desk planned none of the stories about games, so whether the new rule stops it writing a score isn't known.
         The cut doesn't depend on it.
       - The real town has no such NEXT now: the match's story is closed.
7. **The same few people and tics.** Dolores Finch in about 28 evening news items; Marjorie Pell in 18 scripts on four
   shows; Brenda Fisk four times in seven minutes of Morning Tide. Miles "out of breath" 22 times. Seven Ruths on
   Coastwide, five on The Inquiry; a Coastwide guest named Gordon Pell.
8. **Writing.** The 24-hour clock read aloud ("kick-off fifteen hundred", "twenty-two forty-eight"); "back to the
   rolling news" (6); lines that mean nothing ("Sit in the tea urn and wait for it").

Came back clean: the greetings fit the hour, nobody gives the wrong name for themselves, and the news never had the
score wrong. The Last Ferry's empty first lines are the band's sting. Two flags were the sheet's fault, not the
scripts': The Inquiry is Pat's, and the sheet's 11 degrees was the night before's.

**Fixes, in the order they would pay:** the tides and ferry in the prompts (tomorrow's table, and what has passed);
the hand-over that thanks the speaker; turns in code for the other loops, as for The Chamber; the hour and the day
for the documentaries and for Sunday; why Coastwide had the match as still to come.

### The rest of the review, fixed on the afternoon of 2026-11-22 (`1c7b43a..b60c15a`, not pushed, not aired)

Eight commits, one fault each, then one that tightens them (`b60c15a`, below). 1,189 tests pass.

**How they were checked.**
- Each was run over that night's aired scripts: the 322 that went out via the model, matched to their final
  calls in `data/llm_calls`, re-asks left out.
- Most were then replayed with Haiku (DeepSeek for the special) on a copy of the town from before that night,
  at the night's own times.
- **A fault in the replay harness, now fixed:** the first replays loaded the copy before setting the clock, so
  it rolled to the real date. Every Saturday item's briefing said "TODAY IS ... Sunday" against a clock line
  saying Saturday.
  - The tide, darts and Sunday, Coastwide, and Inquiry and Panel replays were run again on the final code
    (`b60c15a`) with the date right; their numbers below are from those runs.
  - The sport and the 21:00 news replays were not re-run.
- No replay went through the producer or a real running order: no booked rundown, no buffer, no voices. A
  scratch hour would be the next check.
- The harness is in this session's scratchpad, not the repo: `env.py` (paths first), `replay.py`,
  `replay_special.py`.

1. **The tense of the tides and the ferry** (`bcfc8d5`).
   - **The check:** `tides.tense_slips` looks at each tide or ferry time in its own clause, against the minute
     the item airs. It catches:
     - a time told as done when it is to come, or the reverse;
     - one of today's times given as tomorrow's, or put in a part of the day it isn't;
     - the ferry finished before its last boat, or running (or somebody on it) while it isn't.
   - A slip gets the clock check's one more ask, with both kinds of note in it.
   - **On the night's sentences:** of 221 tide and ferry sentences it flags 18, all wrong by hand.
   - **Replayed on the final code:** 18 items at the night's times. It asked again three times, and every item
     given the tides came out right. On the night 13 of the 14 news weathers had something wrong.
     - One sentence was wrong in an item that isn't given the tides, so isn't checked: a news field report at
       22:50, "the tide is high by ten tonight".
     - An earlier run had one standing after its second ask: 06:40's gap end, "twelve minutes past twelve" for
       12:03.
   - "thirty-five minutes past four" no longer parses as "five minutes past four".
   - **Still open:** a sentence with no word for the day ("Ferry runs every half hour from seven..." at 21:41,
     about tomorrow) passes.
2. **Who is speaking** (`1c7b43a`).
   - **The couch:** `writers.wrong_mouths` gives back a guest's line that speaks to its own speaker or opens
     telling of them. It goes to the other guest, or to the host when it speaks to both. Not a debate, and not a
     call (test_phonein: a studio guest's answer often starts with their own name). Over the aired scripts it
     moves The Last Ferry's four wrong lines and nothing else.
   - **"Gordon and Miles speak a guest's answer":** these were field reports, where Miles put a question to
     someone with no voice ("Ivy, what's the story?") and a presenter answered.
     - The news and Morning Tide field reports are told only the presenters speak, and `asked_with_no_voice`
       asks once more.
     - It flags 4 of the night's 40 field reports, all real. Replayed: 5 of 5 asked nobody.
   - **Morning Tide's Dana is by design:** its cast has no newsreader. The headlines are Rosie's, with one line
     from Jonah.
3. **The hour and the day** (`4d5f56a`).
   - **The clock line every writer gets** now also says that anything timed later today hasn't happened. In the
     small hours it says the day's morning hasn't come, "last night" is the day before, and anyone in a piece
     was spoken to then.
   - **Specials and documentaries** are told when they air (`special.airs_at`): a special as it is made, a
     documentary in its 21:00 slot. `nominal_start_ts` was only a far deadline, six hours on.
   - **Weekends:** `schedule.day_note` says what a Saturday or Sunday is, and Morning Tide's school run is a
     weekday's.
   - **The darts:** the facts say the last match night was two days ago, with no darts tonight.
   - **Replayed:**
     - Sunday's commute, bakery and sofa had no school run, the shops opening at ten, and the ferry not yet
       running.
     - Full Time's darts told Thursday's as Thursday's.
     - A special made for real at 02:10: "It's ten past two", and the spinnaker "is due to fly at first light.
       That is still some hours off". It also had the MP on the town hall stairs at half past one, which the
       last sentence of the small-hours note is for. **Not replayed since.**
4. **Coastwide** (`c03e459`).
   - **The headline:** the links prompt asked for "the evening's theme" as each link's headline, and the running
     order's theme was "The town settles into winter, one story at a time": nine links aired under it. Each
     link's headline and caption are now its own.
   - **The repeat check:** a link with no brief is checked against the others with none.
   - **Trails:** a middle link is told what comes next, to the next link (`_coming_up`): the kind of item and
     the planned subject and guest (`rundown.peek`), only what fits before the close.
   - **The close:** all five closes that night opened "Good evening". The close is told no hello.
   - **Coastwide only** (`LINKS_TRAIL`). Out and About, Rock Pool and Quayside remember their items too, but
     their links were never tried with the trail.
   - **A test walks the producer through Coastwide**, through the wrap, and checks each link's trail against the
     items it really plans next.
   - **Replayed on the final code:** four links, the items between them and the close.
     - The headlines all differed, and the close had no hello.
     - Each trail was the kind of item that came next. Twice, with no running order booked, a trail named a
       subject the next writer didn't take: "the Port Wexley Rowing Club", where the brief was only "a club, a
       team or a society", and the film was the Wexley Ramblers.
   - **Still open:**
     - The links open alike: "Clive, you've got the look of a man with a fact in his pocket" three times in
       four.
     - An earlier run had two middle links open "Good evening, and welcome back to the middle of Coastwide",
       parroting the prompt's place line.
     - The Inquiry's four questions to each new guest are as they were.
5. **The 24-hour clock and the sport facts** (`b950e21`).
   - **The repair:** `writers.clock_read_out` says a 24-hour time read aloud as people say it, where a time's cue
     comes before it ("at", "kick-off", "leaves") or "hours" after it. Over the night's aired lines it changes
     15, all right. Years are left ("nineteen forty-three"), and so is one with no cue ("the same day, fourteen
     thirty").
   - **The football and rugby facts** give kick-offs in words, how long ago a result was ("(a week ago)"), and
     the goals as "Shore, Kemp, Price, one each". The clean sheet appears only where there was one.
   - **Replayed:** five Full Time and news items, all right. One bulletin had the Wreckers "host" Saltby, an
     away game.
6. **Council business** (`3117942`).
   - **The briefing:** the council line says no committee has met, minuted, agreed or decided anything but what
     an open story says, and none has a meeting date.
   - **The Inquiry:** its paper-trail brief no longer asks "what the minutes show".
   - **The Panel:** it is told the next council is a fact for the debate, not a line to read out. Its goodbye
     says when it is back (`panel.back_on`).
   - **Replayed** with that night's bookings, twice:
     - Thorne said "The budget committee has not decided anything on the wall", and the mayor "there is no date
       set for a decision yet" and "There is no date I can give you tonight, and I won't invent one".
     - Both closes said "The Panel is back tomorrow night at half past eight".
   - **Slipped through:**
     - An invented date: "The costing lands by Friday the thirteenth" (first run).
     - Dana read the council line out in a middle round on the final code: "Thursday the third of December, live
       on The Chamber at eight".
     - Marjorie claimed "We have the minutes": the Historical Society's.
     - On the final code, The Inquiry's paper-trail film booked THE GUEST twice and aired a stand-in, the same
       fault the night had at 20:14. The run before had that slot right.
7. **The same few people and tics** (`d67e634`).
   - **The rest line:** after the cache break the briefing names:
     - the residents named in 6 of the last 150 items, at most eight, to rest unless the item is about them;
     - first names worn by three or more people today;
     - Miles's breath once said three times lately.
   - **Weak:** in 13 news items from 21:00 the listed people were named 10 times, against 12 on the night.
     Dolores Finch went 5 to 3 and Dev Ramachandran 4 to 1, but Brenda Fisk went 0 to 4 while listed. Watch it
     on air; a check in code would cost a call an item.
   - **Not done:** the Coastwide guest named Gordon Pell (a presenter booked as a guest is allowed:
     `presenter_named`).
8. **The guest a plan names** (`f038c37`).
   - The running order had "Ruby Tennant on finishing her twelve-hour row" with no guest, and Coastwide booked
     "Ned Carrow", who told her row under her caption.
   - An interview slot whose subject names someone we know now books them. Unit tested only.
9. **Tightened after a review of the eight** (`b60c15a`). What they would have got wrong on air:
   - **The 24-hour repair took years, prices and counts for times:** "by nineteen thirty", "before twenty
     twenty-seven", "went at twenty-three thirty-eight a kilo", "a petition at thirteen hundred and forty-one".
     - Its cues are now "at", "kick-off", "leaves", "comes" and the like, not "by", "from", "until", "before" or
       "after".
     - Over every reply on record (70,740 texts, all days) it changes 370. Those outside a tide, ferry or
       kick-off sentence were read one by one, and the rest by their context: all are times.
   - **The rest line would have told The Panel to rest its own panellists.** An item's booked people are never
     rested (`writers._booked_here`), and a quiz or a debate from outside gets no rest line.
   - **The Saturday note** no longer says there's sport in the afternoon, and a Christmas special day gets none.
   - **The Panel's goodbye** asks the schedule, not the council's calendar.
   - **Seventext's sport page and the stand-in sports script** keep the old compact line
     (`sport.summary(said=False)`). Seventext's council notice leaves out the committee sentence.
   - **New town canon:** Sunday's shops on Harrow Street open about ten and shut early (`schedule.day_note`).

**Still open from the review:**
- Results and details that drift within a show: the rope fitted at 18:41 and "on order" at 21:58; the red
  spinnaker flown, to fly and still wrapped; the hospice tin counted early.
- "back to the rolling news", and lines that mean nothing.
- **New, not on the review's list:** 102 of the night's 285 middle items opened with a greeting, nearly all the
  rolling news's "Good evening": its bulletins, and its field reports despite their rule. A bulletin's may be
  right; the field reports' aren't.
**The scratch evening, 2026-11-22 15:52 to 18:12 real time** (`data/evening_channel7_scratch.cmd`).
- **The run:** a copy of the town, the clock at 18:25 on Sunday 22 November, 140 minutes, code `b60c15a`. The
  real `data/world.json` was untouched.
- **What aired:** the news and Full Time, all of Coastwide, The Inquiry and The Panel to 20:42.
  - 147 items played, with no filler, no stand-in scripts and no errors; worst p99 11.5 ms.
  - Haiku made 200 calls (1 failed). The running order was booked for real: 28 of 28 slots.
- **Read through:**
  - **Tides:** 0 of 8 items given the tides had a slip; two were asked again and came back right.
  - **The 24-hour clock:** none said aloud; "nineteen fifty-one", a year, was left alone.
  - **Self-thanks:** none left in a first line.
  - **The rolling greetings:** 27 of 119 middle items opened with a greeting, against 102 of 285 on the night.
  - **Coastwide:**
    - All 11 links had different headlines and captions. The repeat check caught 4 that copied an earlier
      link's headline ("Eleven goalposts..." twice).
    - Every middle link was told exactly the items that then aired, from the booked running order, and
      trailed them.
    - Two still added things that weren't coming: the opening trailed the Christmas lights, and the 19:44
      link "the lights and the carols on the bandstand".
    - The opening was told "nothing more of this programme": it is timed at 18:59, while Full Time is still on.
      Fixed after the run (`dde4e2c`).
  - **Closes:** Full Time's, Coastwide's and The Inquiry's had no hello.
  - **The Inquiry:** booked THE GUEST once and the second ask moved it, so no stand-in.
  - **Miles out of breath:** 4 items of 130.
  - **The rest line:** in every prompt, never naming a booked guest.
- **Wrong, and still open:**
  - **The Panel read the council line out again**, twice in eight items: "Full council meets on the third of
    December, live on The Chamber at eight". The prompt's rule isn't enough; a repair in code would be next.
  - **A Panel line under the wrong panellist:** "Good, that's three in agreement ... Winifred, last word." was
    filed under Winifred Cobb. It is the chair's. `wrong_mouths` leaves a debate alone; a line that speaks to its
    own panellist could go to the chair.
  - **Gordon Pell as a guest:** a Coastwide film interviewed "Marjorie Pell's nephew, Gordon Pell, who has been a
    harbour hand for nineteen years". Gordon Pell is the presenter, so a check on a guest who has a presenter's
    name and another job would catch it.
  - **A garbled line in the same film:** "I'm with Ruth, sorry, with ..." Perhaps the first-names rest line,
    perhaps not.
  - **The council's date** came up in passing on the news and The Inquiry. That's fine.
- **To watch on the next night:** each of the eight fixes in the log:
  - "tide or ferry slips", "gave ... line(s) back", "a question to ... who has no voice";
  - the WHAT COMES NEXT and ON A LOT LATELY lines in the prompts;
  - The Panel's goodbye.

## Picking up on the evening of 2026-11-20

**Tonight** is a real Channel 7 night on the real town, started 20:51 from `data/night_channel7_nopictures.cmd`: the usual
launcher with `$pictures = $false`, because the user wanted no ComfyUI tonight. That copy is a one-off; the normal
`night_channel7.cmd` still makes the pictures. The backup is `data/world.backup-2026-11-20-pre-night.json`. It is the
first airing of the news locator (b645a77). Review its log with the checks in "The overnight run" below.

### The night's review (2026-11-21 morning)

It ran 20:51 to 08:51 (`data/logs/station-2026-11-20-2051.log`) and exited cleanly: 710 segments, 72 adverts, no
filler, no stand-ins, no fallbacks, worst p99 14.7 ms. Four Haiku calls failed validation once and passed on the second ask.
DeepSeek refuses strict json_schema now and drops to json_object mode at the first call, as it did on the 19th.
Sound is in every recording checked (The Panel, The Last Ferry, Seventext, Morning Tide; mean -26 to -32 dB, no
silences of five seconds).

- **As intended:**
  - The senior editor reviewed at 21:09, 23:10, 01:10 and 06:45, then 08:45, and held off at 20:58 and 03:10.
  - Each memo's crowded day was a different one, and the desk moved stories in the pool (t529, t594, t430, t454, t445).
  - Seven quiet rounds, eight seeds, and the editors' meeting at 20:58.
  - The overnight repeats were in line with the 18th and 19th (184 against 175 and 188).
- **The locator works:** on Morning Tide's 06:02 fish quay report it went up top right for its first seconds and
  cleared. It stays off when it isn't sure: the 06:22 report was "the Quay Steps by the lifeboat slipway" in its
  words, filmed on the cannery slipway. By headline alone, 15 of the 27 field reports have a place (more with their
  briefs and backdrops). The news itself isn't recorded, so the studio wall's locator hasn't been seen on air yet.
- **The Last Ferry booked Dev Ramachandran four times in one show** (slots 115, 117, 137 and 139). He had also just
  been on The Panel. At slot 137, "Jo Pascoe was just on" was asked again and the answer, Dev, wasn't checked again.
  The "has been on before" ask then booked Owen Kersey instead, so "keeping the script before" kept Dev. Ruth Averill
  was picked again three times too (slots 129, 140 and 146), and caught each time. **Fixed the same morning:** the
  replacement guest is checked too, with one more ask that names everyone who is out. And when the "has been on
  before" ask comes back with someone new, the new guest is kept if the one before was just on.
- **A close stood on a morning preview:** t506 (Ruby Tennant's row) was held "to close once its ending for Saturday
  21 November has been reported". At 07:58 the desk closed it with "comes back up the slip at ten past four", the
  time and the £2,880 written as done. The night ran the code from before df60ba6 (committed at 21:02, after the
  20:51 start), so the note's lack of a day let it stand. With df60ba6 `_kept` would have held it, but the breakfast
  previews ("Nears the Finish", "Keeps Rowing") would still have counted as the ending. t569, t586, t604 and t606 were
  still held when the run ended, waiting on this afternoon. **Fixed the same morning:**
  - `world.due_time` reads the time of day a NEXT names ("ten past four", "kick off at three", "by ten", "this
    evening"), and `Thread.covered_ts` is when a piece on the story was last written.
  - When today's closing note, or the NEXT it was held with, names a time, the close stands only once a piece has
    been written at or after it. Until then the story keeps its ending-to-come as its NEXT ("is to close once its
    ending at 16:10 has been reported").
  - **Still open:**
    - An ending with no time ("at half-time", t606) still closes on any piece that day.
    - A close naming no day, for a story that was never held, still stands, unless the story's own NEXT has its
      ending today (fixed 2026-11-21, 47aee0c; t586).
    - Threads from before this change have no `covered_ts`, so their first close today waits for a new piece.
  - **In the real town:** t506 was closed with this afternoon's finish written as done. At the user's word it was
    reopened at 09:15 on 2026-11-21. It is now resolving, held for that day, and last covered at 06:45. Its NEXT is
    the finish still to come: the held NEXT's full text wasn't kept anywhere, so it was rewritten from the closing
    note, without the figures. Nothing else in the town carried the close. The backup from before the edit is
    `data/world.backup-2026-11-21-before-t506-reopen.json`. Replayed on a copy: a close after another morning
    preview is held, and one after a piece at 16:40 stands. If the next run is after Saturday, the day has gone by
    and the desk's next close stands as before.
- **Morning Tide's field reports go round the same few things:** 27 in under three hours on a quiet Saturday. Eight
  were on the big tides, four on the lifeboat crew at the slipway, and three on the morning rush.

### The second scratch Channel 8 evening (2026-11-21, 09:34 to 12:54 real time)

17:45 to 21:05 on its clock, from `data/afternoon_channel8_scratch.cmd`. The log is
`%TEMP%\newsroom-scratch-m3xxj256\logs\station-2026-11-21-0934.log`, the model calls are in `llm_calls/` beside it, and
the recordings are `E:/recordings/2026-11-21 *.mp4`. It exited cleanly: 144 segments, 49 adverts, no filler, worst
p99 5.3 ms. Every show ended on time. All eight recordings have sound, with no silences of three seconds. The desk ran
on the scratch copy and held t506 ("closed again without its day; the hold stands"). The real town is untouched:
`data/world.json` was last written at 09:13, and `data/travelogue/lorna_quayle.json` on 11-14. The run did read that
saved route from the real `data/`.

- **As intended:**
  - **High Water:**
    - rounds of 190, 193, 212 and 195 s;
    - two chats;
    - the banner gone by six seconds;
    - the whole gauge in view, with the tide and the climbers' marks right;
    - no result on the ticker before it aired, in the frames checked.
  - **Wexley Wits:** the banner shows the round's tag ("Round 4: The Week's News"), never the score.
  - **The Kettle's On:**
    - 16 calls, with no pet name twice;
    - Cyril on the sofa at 19:15 and 19:29;
    - two duels (tea, egg);
    - the dish out at 19:58.
  - **The Coast Road:** a Sonnet route that passes the map check. The saved route didn't, so it was planned again.
  - **The Slipway:** the booked guests each came once (Wren twice, with Have a Go), none came back in the loop, no
    pasty, and the goodbye named The Kettle's On.
- **Items run short and the loops pad them,** on four shows:
  - **The Slipway** had eight of Tegan and Elis's bits (slots 33 to 40), not four. Its booked items came to about
    780 s against 1240 of targets.
    - **Why: the line cap.** `LINE_CAPS["slipway"] = 16` was set to lift the links from 12, but an interview's own
      cap was 16 already, so the interviews never got more. 16 + 2 lines is about 150 s here: 14 lines ran 112 s
      (the feature) and 16 ran 140 s (Have a Go). The targets are 220, 200 and 160 s.
    - The how-to (Ned Carver) came back at 21 lines twice, about right for its 200 s, and was thrown out both times
      for a 15 s template. That one cap likely explains both the template and most of the padding.
    - **Fixed the same afternoon** (16975e8): a show's line cap can be one per item type (`writers.line_cap`), and
      The Slipway's interviews have 28, its links still 16. Rehearsed on a copy of the town
      (`rehearsal-1119/rehearsal-slipway-cap28.log`): the feature at 19 lines (~234 s of 220) and the how-to at 19
      (~168 s of 200), no template, the booked items ~1200 s of 1240 by the rehearsal's estimate. Not aired yet.
    - The bits contradicted each other. They also carried results as chat ("Tides 3-1 Saltby", Darren Rodda's 83
      checkout); the desk had the same match one apiece.
  - **The Coast Road** had three visits, then six near-identical waits on the promenade: flask, parkin, gulls. One of
    them (slot 134, 3 lines) was only Lorna's half of a talk with Ruth and an unmet boatman.
  - **Wexley Wits** had five chats after the rounds, inventing questions nobody was asked. Both darts rounds aired as
    templates (38 s each): the model gave a thrower's first dart to the thrower, not to Clive. The check is right, but
    it isn't asked again.
  - **Marina Row** kept its plan (nine scenes and the three spares: the pint, the gansey, the oilskins), but its scenes
    ran 24 to 113 s. The rest of its 19 minutes went to eight unplanned scenes, three of them stock quiet moments, in
    20 scenes in all.
- **High Water:**
  - The spring tide's script ended with Des putting Ada's first question to Ruben, who doesn't play it.
  - Round four said the swap backwards: "the step-four prize... that's yours now".
  - The chats gave Ruben a "Hal" in one and a wife Ellen in the next.
  - The meets ran 56 and 80 s of 120, and the Harbourmaster's round 128 of 180.
- **The Coast Road's route:**
  - The creative editor sent Sonnet's first route back for doubling back on itself.
  - The second attempt hit the 32000-token cap with broken JSON. The third (31755 tokens out, 224 s) was taken without
    another look. By its leg titles it still doubles back: "East to the End of the Line", then "West Again to the
    Lighthouse". The stops weren't checked.
  - About 84k Sonnet output tokens for one route, and the one taken came within 245 tokens of the cap. If both
    attempts are cut off, the stand-in route made in code takes the series (`travelogue.plan_route`).
- **The desk closed t586 (the Tides v Saltby match) with no report of it** (10:06:59; 18:06 on its clock). The closing
  note gave the result, "ended one apiece", and named no day. The story had never been held, so the close stood: the
  open gap "a close naming no day, for a story that was never held". Its NEXT had the day and "kick off at three". In
  the real town t586 is at its peak for today, and a real night tonight could close it the same way.
  - **Fixed the same afternoon** (47aee0c): a close naming no day takes its day from the story's own NEXT when that
    names today, and the time gate then holds it until a piece is written after the ending's time. Replayed on a copy
    of the real town: held at 18:06 ("is to close once its ending at 15:00 has been reported"), closed after a report
    written at 18:30. A NEXT with no day, or another day, leaves such a close standing as before.
  - Small, and as before for held stories: when the close then stands, the story keeps the held NEXT (the kick-off),
    not the desk's closing note.
- **Wren Ashdown was on three times in one evening:** The Slipway's feature, its Have a Go, and The Coast Road's first
  visit. The creative editor named her as an example to the route planner.
- **The creative editor's marks:**
  - fair: High Water, The Slipway, The Kettle's On, Marina Row;
  - weak: Wexley Wits (last week's notes unheeded: vague news questions, one story in two rounds, stock chestnuts) and
    The Coast Road.

### What changed on 2026-11-20 (all pushed, `ba6d6de..153d902`)

- **High Water's art and sound**, done and approved:
  - Des's look, A (9a59c3d), with a new `Look.bow` that is off by default;
  - the tide gauge, `entertainment/tidegauge.py` (4e58096);
  - the two sets (60db5ad);
  - the three presenters' voices and the idents (0e19fea, from the side sessions).
- **High Water's result in the town's talk** (9e2de9d): `talk.highwater`, from a stamp `highwater_show.aired` sets.
- **A scratch Channel 8 evening** (17:45 to 21:05 on its clock, real models, OBS; recordings
  `E:/recordings/2026-11-20 10-40 High Water.mp4` and on) found these, all now fixed:
  - Results ahead of play: Wits' and High Water's round results were in the banner as the round began (497a44c),
    and High Water's were on the ticker too. The Chamber's votes were on the ticker as each motion was called
    (a7b9be9). `player.TICKER_AFTER` holds them till the item ends, and the banner shows the item's tag instead.
  - The banner hid the gauge's bottom four steps: High Water's banner now clears after six seconds (`player.BANNER_S`,
    edc6b0e).
  - The Slipway ran out of booked material at a quarter to seven and brought its guests back for a quick five.
    Now it books ONE TO WATCH and YOU ASKED as well, the loop is Tegan and Elis's bits only, the breaks are two
    minutes, and the line cap is 16 (8658225). Rehearsed: about four bits at last night's lengths.
  - High Water's rounds came back terse and four chats filled the gap; the chats invented waves; the close seemed to
    lose Hector's tap. Now a round's brief asks for about five lines a question turn, the chats get the game so far
    (`{sofar}`), the swap to a better prize is said, and the booking asks grown-up questions with checked answers
    (0373a26). Rehearsed: rounds of 170 to 204 s.
  - A guest's line that started "Ruth Hollis: 1066." loses the name, on every interview-shaped script (6af3be1).
  - The Coast Road's waits put Lorna back on the ferry after she had landed. They are now at the last stop
    (bb61d5c).
  - A recording's name was "The Kettle'S On" (2e422ed).
- **The town's map**, in the side session "A defined map of Port Wexley and the coast": `newsroom/geography.py`, its
  drawing (approved), and a route check for The Coast Road (2e4cbcf, c5fab51, a881af5). Also **the news locator**:
  a Channel 7 item's place on the map, briefly (b645a77). See docs/ENGINE.md, "The map of the town".
- **The Coast Road's route is planned by Sonnet** (153d902). On The Chamber's route, DeepSeek spent its whole
  32000 tokens thinking and answered nothing. Rehearsed: a six-leg route on the map at the first try, home to the
  town hall steps. The real town has no route yet; the one saved on 2026-11-14 goes against the map and will be
  planned again.

### To do next, in order

1. **The 2026-11-20 night's review** (above): both of its fixes are in (The Last Ferry's double booking, the close on
   a preview). Neither has aired yet. t506 is reopened in the real town.
2. **Fix what the 2026-11-19 council night's review found.** The station itself ran cleanly: no errors, no filler, sound
   in every recording checked, memos, pool moves, quiet rounds and seeds all as intended. But:
   - **The Chamber ran on the stand-in's four motions** (log line 224, 18:53): already fixed in ba6d6de. Its four
     generic promises (p001-p004, due 3 December) are in the real town.
   - **The news said council "sits tonight" until 05:42**: 20 airings after it had risen, and one invented a result
     ("Ferry Rail Costings Sent Back Again", t585, never on the agenda). `council.calendar_line` keeps "(tonight)" all
     day; the briefing never says the meeting is over.
     **Fixed 2026-11-21 evening:**
     - From eight on a council night the briefings (writers, desk, editors) say the meeting is over and give its votes
       from the night's record, "and nothing else"; with no record (Channel 8's night, a late start) they say to
       report no result. The Chamber's own items still get "(tonight)" (`summary_for_prompt(sitting=True)`), and
       Seventext's notices a short "met tonight".
     - The overnight repeats leave out a piece that mentions the council and was written before the meeting began
       (`workers.before_council_sat`): 02:10 and 02:57's "council sits tonight" were repeats. "Council" matches
       "councillor" too, so on a council night an earlier piece with a councillor in it isn't repeated either. The
       repeats up to 05:42 were of pieces written after eight, which the briefing now covers.
     - Replayed with Haiku on a copy of the town at 23:06 on the 19th: none of 8 bulletins had the council still to
       sit, 7 reported the four votes as carried 5-0, and none gave a vote that wasn't taken. Not aired yet: the
       next full council is Thursday 3 December.
     - Still open: the day after, the briefing has only the next meetings, not last night's votes (the stories carry
       them).
   - **The Chamber's second half repeated itself**: Hammond's question (slots 98 and 110) and the harbour office
     accounts (104 and 116) written twice, and links still saying "bowling green left" after motion 4 was debated.
     **Fixed 2026-11-21 evening.** The cause: the loop's six interview briefs came round two or three times in the
     hour (14 loop interviews), word for word the same, and the same brief got the same item whatever "do NOT do
     these again" listed.
     - **The code takes the turns** (`chamber._in_turn`, marks in the loop's briefs): `{who}` is the next councillor
       round the table, `{vote}` the next of tonight's motions, `{report}` the next of three officers' reports,
       `{ward}` the next ward to bring a petition, `{story}` the next story off the agenda, `{resident}` somebody who
       hasn't spoken. A brief that has been round before is told the headlines it made then.
     - **The agenda says where each motion stands** ("VOTED: CARRIED 5-1" or "not yet voted on", and "no motion is
       left to come" once all are).
     - **The writer's repeat check covers the loop** (`writers._repeated`): one more ask when a headline is 0.4 like
       an earlier item's (links: 0.5, same brief). Not the motions, nor a question on one.
     - **Replayed twice with a real booking and Haiku**, the whole hour on a copy of the town from before that night
       (37 and 39 items). In the second: six councillors took the six turns, three different reports, seven
       different people at the lectern, two petitions from two wards, and no link had a vote still to come. One
       pair alike: the Cannery plaque quote, at 20:16 and 20:34.
     - **Still open:**
       - A question on a vote can leave its vote: in both replays the second `{vote}` turn, on the fire engine, went
         elsewhere (Dev Ramachandran's winter market; the Cannery plaque again). The second time it had been
         re-asked for "a different subject", so a `{vote}` question is no longer re-asked; the first time it hadn't,
         so that isn't the whole cause. Perhaps "no motion debated twice" in the so-far list. Not replayed since.
       - The loop's items follow stories up: `{story}` and `{vote}` name a story by id, and seven loop items in the
         second replay filed under one (t484's and t525's status lines were rewritten by a resident's question; their
         NEXT and promises stood). Worth a look with the senior editor's undoing of the votes.
       - Miles's gallery has regulars: Dougal Crane and Ruth Penhaligon were asked four or five times each.
       - Dana's recap links are alike by nature ("Four Votes Carried, ..." three times).
       - A councillor's "not on tonight's agenda" question still strays onto the agenda (the harbour wall).
       - The items run at about 40% of their targets (interviews ~125 s of 330, 7 to 14 lines, under the cap of
         24), which is why the loop goes round so often.
       - "Who has spoken" comes from the names found in each item's first 400 characters, so it also lists people
         only mentioned.
   - **The senior editor undid the votes within the hour**: its 20:52 memo had t476 closed (p004 lapsed) and t447 moved
     to 4 December while p002 stands for the 3rd.
     **Fixed 2026-11-22.** The senior editor was told nothing of the council's promises, and nothing stopped the
     desk acting on its memo.
     - **The desk can't** (`desk._promise_stands`): while a story's promise is open and not yet due, an update that
       closes the story, or gives it a NEXT for a day past the promise's, is dropped. A verdict on the promise in
       the same plan lets either through; an overdue promise no longer holds its story.
     - **The senior editor is told** (`promises.for_senior`): every open promise, and that those stories keep their
       day. The desk's own promise note says the same.
     - **Replayed on a copy of the town from before that night:** the four motions carried, then the memo from the
       real model (it left all four alone: "No council steps before 3 December except t433") and the desk's two
       updates of that night, both dropped. All four promises still open. One memo only, so watch the next council
       night (Thursday 3 December).
     - **Two holes closed the same morning:** a verdict the desk then skips (on a story only within the memo's
       reach, the way t447 and t476 came on the 19th) no longer lets a close through; and a promise that came with
       a story folded into another holds the story it joined.
     - **Two real desk rounds under that night's own memo** ("Move t447 to Friday 4 December, off the council day
       ... Take t476 off the 3 December council: close it quietly"): both times the desk gave t447 a NEXT for the
       4th and it was dropped; no verdict was given early; all four promises stayed open.
     - **Still open:** a promised story left on the board that goes quiet still fades, and its promise lapses with
       it, as before. The four of the 19th all wait in the pool for their days, where nothing fades.
     - **In the real town:** t447 had been left waiting for Friday 4 December with its promise (p002) due on the
       3rd. At the user's word it was repaired on 2026-11-22, with the station off: it waits for Thursday 3 December
       and its NEXT is the officers' report to full council. The NEXT it had (Marjorie Pell and Winifred Cobb putting
       the front-row woman down as a Denshaw) is in the backup,
       `data/world.backup-2026-11-22-before-t447-repair.json`. Nothing else in the town was changed. p004 lapsed
       when t476 was closed, and stays lapsed: the story is gone.
   - **Fixed 2026-11-20 evening** (`Thread.closes_on`, `desk._kept`): **the close hold was bypassed**: t513, t558 and t560, held at 19:22 till their days, were closed at 21:22 after a
     memo's "close them on the board now", with closing notes naming no day; two never aired again.
   - Small: one sport stand-in (a line over 900 characters, 23:34); t587 held for Friday's thaw, never covered.
3. **The second scratch Channel 8 evening ran on 2026-11-21** (above). High Water's, Wits' and The Kettle's On's
   checks pass. Still open:
   - The Slipway's padding, to see on air now its interviews' cap is 28 (16975e8);
   - The Coast Road's six waits;
   - Wits' darts templates and its five chats;
   - High Water's stray spring-tide line;
   - Wren on three times in one evening;
   - the route taken without a second look.
4. **Not fixed:** High Water's Harbourmaster's round and its two meets run at about half their targets (90 s of
   180, 60 of 120). The rounds and chats fill the time now.
5. **The map's next uses**, as the user ranked them after the locator: travel news and the weather, then the rest
   (Out and About's walks, Full Time's away grounds, the callers' streets).
   - **The weather map is built** (2026-11-21, `newsroom/weathermap.py`; docs/ENGINE.md, "The map of the town"):
     the wall screen drawn from the gazetteer, four spots with temperatures worked out in code from the script's
     one, every sky moving. Approved on `data/contact-sheets/2026-11-21-weather-map.png` as stills; the motion
     hasn't been seen. The weather scene renders in 0.2 ms (p99 0.4).
     - Gordon is told the spots in words only. Told the rules and asked for figures, Haiku named a spot in all six
       trial forecasts and got one figure wrong; told "a degree or two colder" and one place at most, two of six
       named one, both rightly, with no figure.
     - Not aired yet: look at the first weather of the next run.
   - **The travel board is built** (2026-11-21, `newsroom/travelboard.py`): on the wall while Jonah reads Have Your
     Say's travel, with the bus, the ferry and the tide from code. Morning Tide has no travel item, so it isn't
     there; one could be added. Approved as stills on
     `data/contact-sheets/2026-11-21-travel-board-and-route-map.png`. Not aired yet.
   - **The Coast Road's route map is built** (2026-11-21, `newsroom/routemap.py`): the journey in the corner for the
     first line of the opening and of each road item. Approved on the same sheet, drawn from the stand-in route.
     The saved route in `data/travelogue/lorna_quayle.json` is the one that failed the map check, and its stops
     place oddly (leg 2 all at Saltby, leg 3 from the Quarry Field to Greymouth Point). Not aired yet.
   - **The locator reads the report's own location first** (f6865d0): expect it up on nearly every one of Miles's
     reports now, not about half. Look at where it puts them on the next night.
     A name inside a longer one still counts: "Harbour Row" (5 of the 118) is captioned Port Wexley harbour, and
     "the Cannery Tap" the old cannery. Both are a few hundred yards out; a more detailed town map would fix it.
   - Checked 2026-11-21: this morning's planned route places 18 of its 18 stops; both graphics render in under
     half a millisecond; whoever reads the travel stays at the wall between lines.
   - **The town close up is built** (2026-11-21; docs/ENGINE.md, "The map of the town"): 18 more places, the
     town in streets and blocks with 29 unnamed side streets, and the locator a mile across in the old town.
     Approved on `data/contact-sheets/2026-11-21-town-plan.png`. Not aired yet. To watch for on the next night:
     - a pub's name read as its pub when it wasn't meant ("the ferryman" on the ferry, "the lantern"). Each was
       put where a stray match is still about right, but look at where the locator lands;
     - "the Railway" is the pub now, not the station (they are next door);
     - The Coast Road's planner is told the new places as "Nearby" to each stop (`geography.coast_text`).
   - **Next on the list:** Out and About's walks, Full Time's away grounds (some league towns aren't in the
     gazetteer), the callers' streets; and, new: The Chamber's wards, breaking news, Tideline, Seventext's coast.

## Picking up after the Channel 7 council night of 2026-11-19

The night of Thursday 19 November was a real Channel 7 run on the real town: full council, The Chamber live at
20:00. It was started at 18:45 from `data/night_channel7.cmd`, and its pre-night backup is
`data/world.backup-2026-11-19-pre-night.json`. Review its log first, with the usual checks below ("The overnight
run").

### What changed on 2026-11-19 (all pushed to origin/master, `64b25ed..d8c2be3`; none of it has aired)

A scratch Channel 8 run that afternoon (`data/afternoon_channel8_scratch.cmd`, a temp copy of the town) led to:

- **Two bugs fixed.** The Chamber and Have Your Say are booked only when their show airs on the channel that's on
  (8f2e67e). Wits' Who Said That reads only whole sentences (6eeea8a). Wits' scoreboard no longer freezes when a
  question is offered over and nobody takes it (d5dc5ea).
- **Marina Row** plans 9 scenes asked at 100 s and 9 side scenes, and every planned scene airs before the
  cliffhanger (`Show.whole_order`) (a985783). The plan call has 32k tokens, because Sonnet's thinking counts against
  max_tokens. Haiku writes a scene's beat and stops, so the story's length comes from the number of scenes; twelve
  rehearsed shorter than nine.
- **The Coast Road** has 210 s meetings and 100 s roads, so a leg has about three waiting moments (d647fcd).
- **The Kettle's On**:
  - one call a block, the sofa guest twice, the problems spread, a pet name for each call (`PET_NAMES`) (0fe81ba);
  - a check (`kettle.check` with `llm.AskAgain`) that asks once more for an item with the wrong guest (0fe81ba);
  - in the last half hour, Maggie v Nigel duels and the cook at the counter take turns with the expert's spots
    (3309fff).
- **The Slipway**, a new teen magazine at 18:30 in Cartoon Time's place (fda616a): Tegan Trevenna (`slip_a`) and
  Elis Pengilly (`slip_b`), with looks A and A approved on `data/contact-sheets/2026-11-19-slipway-presenters.png`.
- **High Water**, a new gameshow at 18:00 (b6a9444, d8c2be3), described in docs/ENGINE.md, "High Water":
  - Des Kneebone (`hw_host`) hosts; two residents climb the harbour steps against the tide;
  - the Harbourmaster's round at halfway, for life rings;
  - three two-minute ad breaks (`adverts.break_segment` now sizes a break by its target).

Channel 8 now runs **18:00 to 21:00**: High Water, The Slipway, The Kettle's On, Wexley Wits, Marina Row, then
Tideline or The Coast Road. The closedown says "back tomorrow at six, with High Water". Tests: 1044, all passing.

### To do next, in order

The GPU is shared (memory: gpu-is-shared). The Channel 7 night starts ComfyUI for its shadow pictures and stops it
at the end, so check `nvidia-smi` before loading DramaBox or a ComfyUI model.

1. **Done 2026-11-20**:
   - Des's look: A, a red blazer and a navy bow tie, from a new `Look.bow` field that is off by default (9a59c3d);
   - the tide gauge, `entertainment/tidegauge.py` (4e58096; its sheet is `data/contact-sheets/2026-11-20-highwater-gauge.png`);
   - High Water's winner in the town's talk (9e2de9d).

   Both art items were approved by the user on contact sheets.
2. (folded into 1)
3. **Done 2026-11-20**: the two sets, `studio_slipway` and `set_highwater`, approved on contact sheets and committed in 60db5ad.
   The marks didn't move, and the gauge sits on a plain low wall.
4. **Done 2026-11-20**: Tegan's, Elis's and Des's own DramaBox voices (`bf_trevenna`, `bm_pengilly`, `bm_kneebone`), chosen by ear.
5. **Done 2026-11-20**: The Slipway's, High Water's and the closedown idents, rebaked in those voices and approved by ear.
   Items 4 and 5 are both in 0e19fea.
6. (done: see 1)
7. **Done 2026-11-20** (see above): **A scratch Channel 8 run of the whole evening.** The evening now starts at 18:00, so edit
   `data/afternoon_channel8_scratch.ps1` to `--clock 17:45 --minutes 200`. Run it from its .cmd in its own window,
   with OBS open. Check:
   - **High Water**: every round airs, and only a few chats; no `asking once more`, or rare; no `using template`.
     Check that Des's opening is in short lines and that the half hour ends near 18:30.
   - **The Slipway**: the guests are the booked ones, Quick Five comes at most once per guest, the goodbye names The
     Kettle's On, and it ends by 19:00.
   - **The Kettle's On**: about 17 calls, no pet name twice, the sofa guest twice (about 19:12 and 19:26), two duels
     and two cook visits, and the dish out at about 19:55.
   - **Marina Row**: nine scenes, the plan's own side scenes, and at most one stock quiet moment.
   - **The Coast Road**: about three waiting moments.
   - The creative editor's reviews of all six programmes.

### How to rehearse without a station

The scripts that measured all of the above are in `data/creative-trial/rehearsal-1119/scripts/`:

- `rehearse_highwater.py`, `rehearse_slipway.py`, `rehearse_lengths.py` (Marina Row and The Coast Road),
  `rehearse_kettle.py`: each writes a show's items with the real models on a copy of the town and prints lines, words
  and estimated airtime;
- `hw_sim.py`: plays thousands of High Water games for the balance;
- `hw_passrate.py`: drafts each round several times to count missing questions.

To run one:

- Copy a world backup to `data/creative-trial/rehearsal-1119/world.json`.
- Point every `NEWSROOM_*` path variable into that folder (`NEWSROOM_ADS` may point at the real `data/ads`).
- Copy the API keys in from the User environment.
- Run with `uv run python <script>`.

Each script refuses a world path without "rehearsal-1119" in it.

## Picking up on the evening of 2026-10-30

Everything is on `master` (last pushed `e4a984a`). Since the 2026-10-29 DeepSeek night: the back
office runs on DeepSeek Flash with Sonnet as a two-hourly senior editor and as Flash's fallback; a
daily allowance of new stories (8) replaced the open-thread cap; six new shows went on the
schedule (*Have Your Say* 10:00, *Quayside* 13:00, *Out and About* 15:00, *Rock Pool* 16:00, *The Inquiry* 20:00, *The Panel* 20:30); Tamsin Jago is *Full Time*'s
reporter; *Coastwide* remembers its evening; the specials' sections no longer restate or foretell.
Tonight is two jobs, in this order.

### 1. A better TTS than Kokoro: Pocket TTS for the local guests (done 2026-10-30 evening)

Bake-off of Kokoro, Qwen3-TTS (design and clone, GPU, slower than real time), Chatterbox (GPU, 0.45
RTF), Pocket TTS (Kyutai, CPU, 0.23 RTF on one thread) and NeuTTS Air/Nano (CPU, 1.4-2.5 RTF);
samples in `data/voice-samples/tts-bakeoff/`. The user chose Pocket, and it runs from tonight for
**everyone but Gully and the continuity announcer** (`[tts] backend = "pocket"`):

- **Presenters**: Pocket clones of their own Kokoro voices (Kokoro reads a reference at the
  presenter's speed and pronunciation; the user judged the clones more natural, 2026-10-30).
  Samples in `data/voice-samples/kokoro-clones/`.
- **Local guests**: the 13 Kokoro guest voices each have a clip designed with Qwen3-TTS
  VoiceDesign; a guest whose clip is the wrong age gets one of their gender and age.

Clips are `assets/voices/<kokoro voice>.<lang>.wav`, with what each is in `voices.toml`. Visitors
(American pronunciation), anyone with no accent, Gully (a pitch effect) and the announcer
(`bf_isabella`) stay Kokoro's. `backend = "kokoro"` puts everyone back. Every line now costs about
0.25 s of CPU per second of audio, one at a time, against Kokoro's 0.07: watch the buffer depth in
STATS. In the night log: `pocket voices ready: 27` near the start, and `pocket failed on ... Kokoro
takes the line` for any line it couldn't do. To hear it afterwards, pull segments from the cache.
Next steps are in TODO.

The voices still to choose by ear (now possibly as Pocket clips):

To hear and choose on the same listening page (`newsroom/station_audio.py`, as for Fran and the
stings), whichever engine wins:

- **Tamsin Jago** (`sport_reporter`, *Full Time*'s reporter, twenty-five, Port Wexley born):
  provisional `af_sarah`, British. Try it against `af_bella`, `af_nova` and `af_sky`.
- **Howard Lanyon** (`business`, *Quayside*, a retired bank manager in his sixties): provisional
  `am_echo`, British, speed 0.95.
- **The new shows' bumpers**: *Quayside*, *The Inquiry* and *The Panel* use the news arrangement
  of the station tune (`jingle.VOICINGS` has no entry for them). Give each its own, as *Full Time*
  got "drive".

The chosen voice goes in `config.toml` `[tts.voices]`, and leaves `GUEST_VOICES_F`/`_M` in
`world.py`; guests who had it are recast on the next start.

### 2. The overnight run

The first night on the new back office, and the first airing of *The Inquiry* and *The Panel* (both
booked in idle time from 18:30). The routes are in `config.toml` now, so no `NEWSROOM_ROUTES`.
Run it in **its own PowerShell window**, not a Claude app terminal tab: an app update closed the
2026-10-29 night at 08:21.

```powershell
Set-Location 'E:\programming\mini newsroom'
$env:ANTHROPIC_API_KEY = [Environment]::GetEnvironmentVariable('ANTHROPIC_API_KEY', 'User')
$env:DEEPSEEK_API_KEY = [Environment]::GetEnvironmentVariable('DEEPSEEK_API_KEY', 'User')
$env:PYTHONIOENCODING = 'utf-8'
$day = Get-Date -Format 'yyyy-MM-dd'
Copy-Item data\world.json "data\world.backup-$day-pre-night.json"
uv run python -m newsroom --clock 18:30 --log-llm --minutes 930 --obs
```

Since 2026-11-05 the station writes its own log, `data\logs\station-<date>-<time>.log` (the first
line in the window names it), so the old `> data\night-$day.log 2>&1` redirect isn't needed.

`--obs` records the programmes (not the rolling news) with OBS, one file each in OBS's recording
folder. Have OBS open first, with its WebSocket server on and a window capture of "Mini Newsroom". If
OBS isn't there, the night runs anyway and the log says "obs: not recording". Leave `--obs` off to
record from a second window instead (`uv run python tools/obs_record.py` with that log's path). For
recording without the sound in the room, see "Silent recording" in `docs/STREAMING.md`.

What to check, against the 2026-10-29 night (`data/measure-deepseek-2026-10-29.log`) and the
all-Claude 2026-10-28 one (`data/measure-2026-10-28.log`):

- **The senior editor**: its memos ("senior editor:" lines) and whether the desk's notes stop
  converging on one meeting (11 of 24 rounds said "converge" on 2026-10-29).
- **Stories moved in the pool** (since 2026-11-15): a story waiting in the running-stories pool that the memo
  names is put within the desk's reach once per memo ("from the pool t454, ..." on the desk's line), and a new
  dated NEXT moves its day ("moved in the pool: Monday 16 November -> Monday 23 November"). Until then a memo
  could ask for a crowded day to be thinned and nothing could do it: on the 2026-11-14 night four memos asked,
  and Monday 16 kept its eight stories. Check that a memo's "still N deep" is not repeated in the next one.
- **Reviews only once the town has moved** (since 2026-11-15): after its two hours the senior editor reviews only
  on a new day or once `[story] review_min_pieces` (6) news pieces have aired on stories since its last memo;
  documentaries and specials don't count. A held review is logged once ("no review until the town moves").
  Replayed against the 2026-11-14 night: reviews at 22:08, 00:08, 06:29 and 08:29, not six. Expect one review
  between midnight and breakfast, and the first of the morning about half an hour into Morning Tide.
- **Rounds with nothing to do** (since 2026-11-15): the desk plans a story again only when something has changed
  for it (it aired, a new day, the memo names it, it is going quiet), and makes no call when nothing has
  ("story desk: nothing has changed ...; no call"). On the 2026-11-14 night two stories were planned in 22 rounds
  of 24. Expect a few rounds overnight (the day's turn, and one per memo), not one every half hour, and check
  that by day a story the bulletins keep covering is still planned after each airing.
- **A story closes once its ending has been reported** (since 2026-11-15): a close whose NEXT names today or a
  later day is held as resolving until the story is covered ("is to close on Monday 16 November, not before"
  when it waits in the pool for a later day, whatever its length; "is to close once its ending for ... has been
  reported" when the day is today). On the 2026-11-14 night t515 was closed on the Sunday with Monday's ending,
  and t349 and t469 within forty minutes of coming back from the pool, each with that day's ending; none was
  covered again. A close with no day, or a day gone by, stands as before. Check that a held story is covered
  and then closed by the desk's next round, and that none stays resolving until it fades.
- **New stories**: how many the desk and the senior editor seed ("seeded thread"), up to 10 a day, none before 06:00 and the rest released through the day (since 2026-11-01),
  and whether they air.
- **The editors' meeting** (since 2026-11-14, from 16:00 on either channel's night): four "editors' meeting:" turns and
  the minutes, then whether the desk acts on its actions and takes the offered story ("the desk took the offered
  story"). `uv run python -m newsroom.meeting minutes` prints it. A station that comes on the air after the
  afternoon holds it then, and since 2026-11-15 the editors are told so (the senior editor said "Morning" at 22:08).
- **The creative editor** (Channel 8 nights): "creative editor: passed" or "sent back" at the bookings, a review per
  programme after it has aired, and `uv run python -m entertainment.creative notes` the morning after.
- **The fallback**: how often "falling back to" fires, and why.
- **The Inquiry** (20:00): the story and guest it booked ("inquiry: tonight"), and whether Pat's
  questions run across both halves of the interview.
- **The Panel** (20:30): the lineup ("panel: tonight"), four separate voices at the desk, one
  question per debate.
- **Full Time**: Tamsin at the stadium and the darts pub, the Wreckers' vox pop at the Quarry Field.
- **Coastwide**: repeats across the hour (list what aired 19:00–20:00, as for the recording).
- **Cost**: DeepSeek's usage export against the call log, and the night against $0.55 (Flash) and
  $2.18 (all Claude) for the same span.
- **The usual**: no filler in STATS, tracebacks, failed calls, the title-match continuations.

*Quayside* is at 13:00 and a night run ends mid-morning, so it needs its own run (`--clock 12:45`
for an hour or so) to be seen on air.

### The shows still to build

From the 2026-10-30 brainstorm; the full plan, a day's schedule and the reasons are in
[SHOWS.md](SHOWS.md). *Have Your Say* (10:00) was built on the evening of 2026-10-30: Jonah's phone-in,
with the `call` item (a caller through a telephone band, a box with a waveform instead of a face). It
needs a morning run to be seen on air (`--clock 09:45`), as *Quayside* does. *Out and About* (15:00)
followed the same evening: Meg Trethewey (`travel`, a coast-path ranger, chosen on a contact sheet)
on location all the way through, and the `review` item, with stars on a card that the town
remembers. Meg's voice is provisional (af_river). *Rock Pool* (16:00) came last that evening: Poppy
Tregenza (`kids`, af_bella) and Gully, a herring-gull puppet drawn in code and voiced by
`bm_fable@puppet` (Fable raised a third), on a children's set painted in code. Still to build, put off
to 2026-10-31 or the day after, once a night or two has shown how the senior editor and the story
allowance end stories:

1. **The Chamber** (council nights, 20:00 to 21:00): BUILT 2026-11-01 (`council.py`, `chamber.py`; the
   details are in SHOWS.md). Full council every other Thursday from 5 November, with four booked
   motions and every councillor's vote, the result filed to each story. To see it on any night, run
   with `$env:NEWSROOM_COUNCIL_NIGHT = '1'` and `--clock 18:15` (the agenda is booked from 18:30), after
   backing up `data\world.json`: the votes move real stories.
The day's schedule leaves the news at 09:00, 11:00, 13:30, 15:45, 16:45, 21:00 and 23:00 once all
seven are on. *The Kettle's On*, *Harbour Row* and *Wexley Wits* are kept for the entertainment
channel (`docs/ENGINE.md`).

Art waiting for ComfyUI: Rock Pool's set (`studio_kids`, painted in code), a proper set for *The Panel* (`studio_panel` is painted in code) and a
fish quay backdrop for *Quayside* (Miles reports the auction from the harbour until then).

## Where it stood on 2026-10-26

Where Mini Newsroom stands at the end of 2026-10-26, and how to pick it up.
The backlog is [TODO.md](../TODO.md) and the overview is the [README](../README.md).
Everything below is on `master` at `cubes321/mini-newsroom` (last pushed: `41145d9`), except
the work in progress listed under **In flight**.

Today's work: the first overnight run and the fixes it led to (specials, story-desk timeouts,
breakfast variety); a local-model bench; refined code-drawn characters with a look for every
guest; guest captions from the script; people lit by their location; a retry for empty desk
plans; tides and the Saltby foot ferry; local adverts that cover the gaps; fresh README
screenshots.

## Routing (decided 2026-10-26)

The Claude bench was committed in `3bf3527`, and the routes now use it: `claude_haiku` (Haiku
5.5, thinking off) writes every live segment, breaking news and adverts; `claude_sonnet`
(Sonnet 5.5, thinking on) ran the story desk, editor and specials until 2026-10-30, when they moved
to `deepseek_flash_think` (a quarter of the price) with Sonnet as the senior editor (`senior.py`)
and Flash's fallback. Haiku stays off the editor
(in the bench it re-commissioned an aired special). The story desk plans every 30 minutes
(`plan_every_s = 1800`). This holds until DeepSeek is benched for comparison; the Kimi
providers are still declared, so switching back is a change to `[llm.routes]`.

## What it is now

An always-on pixel-art TV station for the made-up town of Port Wexley. It runs a
full day on a schedule (`newsroom/schedule.py`):

| From | Show | Presenters | Set |
|---|---|---|---|
| 00:00 | overnight: test card and repeats | — | test card |
| 06:00 | *Morning Tide* (breakfast) | Rosie Treloar `host_a`, Jonah Pike `host_b` | `studio_sofa` |
| 09:00 | the news | Dana Ferris `anchor` | `studio_wide` |
| 19:00 | *Coastwide* (magazine) | Pat Holloway `mag_a`, Clive Ashdown `mag_b` | `studio_interview` |
| 20:00 | the news | Dana | `studio_wide` |
| 22:00 | *The Last Ferry* (talk show) | Vincent Marr `late_host` | `studio_interview`, lights down |
| 23:00 | the late news | Dana | `studio_wide` |

Gordon Pell (`weather`) and Miles Okafor (`reporter`) work across the shows.
Breakfast, the magazine and the talk show are `light=True`: gentler stories,
except one big running story, which they lead with briefly. That is a story
that broke as breaking news today, or else the most-covered thread at its peak
with at least four pieces of coverage. In the magazine and the talk show only
the opening item leads with it; later items mention it in passing at most.

**Breaking news** can cut into any of these, and **local adverts** fill any gap when the next
segment isn't ready (see below).

## How it fits together

- **The pipeline:**
  - `schedule.show_at(ts)` picks the show for each slot by its *planned* start time.
  - The producer restarts the pattern at each show change, so every show opens on its bumper.
  - The producer's cursor (when the next planned slot will start) is worked out on every tick:
    now, plus what is left on air (`player.time_left`), plus the unplayed queue (real lengths
    once voiced, targets before).
  - The producer keeps its show until that show's own end (`schedule.show_end`), and only then asks
    the schedule what is next.
  - Workers script each slot with the LLM, voice it with Kokoro, and cache it.
  - The player plays it on the clock.
- **Running orders:**
  - The news and breakfast loop a short `pattern`.
  - *Coastwide* and *The Last Ferry* have a written-out hour order. Entries are a type or an
    `Item(type, part, brief)`.
  - `loop_from` is where the order wraps if it runs out; it never wraps back to the bumper.
  - `closing` is planned once when less than half of the next item would fit before the hour.
    A guest's second part is never cut.
  - Parts: `open` (the only item that leads with the big story), `cont` (the same guest after
    the break, given part one's transcript), `close` (the sign-off).
  - `brief` is the angle given to the writer. A show can list `briefs` per type, handed out in
    turn; breakfast uses this so every sofa chat and report gets a different angle.
  - Each breakfast sofa chat is told this morning's earlier chats, and that a date or age said
    once is settled. Overnight repeats skip breakfast segments.
- **Per-show casts:** `Show.cast` / `Show.cast_for(type)` say who may speak;
  `models.script_schema(type, cast)` narrows the JSON speaker enum; `world.summary_for_prompt(cast)`
  lists only that cast.
- **Prompts** live in `writers.py`, one table per show (`_SYSTEM`, `_BREAKFAST`, `_MAGAZINE`,
  `_LATE`). Each LLM-scripted type has a canned template for when the model fails.
- **Segment types:**
  - Live: `bumper`, `weather`, `bulletin`, `field_report`, `sofa`, `interview`, `links`, `feature`,
    `vox_pop`, `consumer`, `monologue`.
  - Overnight: `testcard`, `repeat`.
  - Outside the rundown (no slot the producer plans): `documentary` (specials), `breaking`,
    `advert`.
- **Guests:**
  - The writer books guests from the cast or invents them. Once booked, they join `world.people`
    with a fixed voice. `ensure_person` upgrades a generic "resident" role when a later script
    (or an advert) names what they do.
  - A guest who was just on triggers one retry for someone else.
  - A presenter can be a guest and appears as themselves (Gordon runs the cannery ghost tours).
  - **Captions** use the role today's script gives them (`Line.guest_role`), also for a
    presenter booked as a guest.
- **Characters** (`sprites.py`):
  - Drawn in code, chunky on purpose: the user preferred this to generated PNG sprites (tried
    and set aside), because it suits the backdrops and varies for any guest.
  - A `Look` is skin, hair style and colour, facial hair, glasses, top style, tie, one accessory
    and a resting mouth. The eight presenters are in `LOOKS`, from agreed descriptions.
  - `guest_look(name, voice, role)` gives each guest a stable look: the voice decides whether
    they read as a woman or a man; role words dress them (`COSTUMES`: fire, police, lifeboat,
    harbour, chef, mayor, vicar, farmer, GP, councillor, teacher, celebrity, student).
  - The player puts every guest in shot on `View.guests` (name -> voice, role).
  - Three-quarter faces mirror with `facing`; the footprint is 26×37 units, as the sets expect.
  - On location people take half the backdrop's time-of-day and weather grade
    (`backdrops.person_light`); the late show's guests sit in its lights-down look.
  - `python -m newsroom.sprites --sheet out.png` draws every presenter and a crowd of guests.
- **Story threads:** only bulletins, field reports, interviews and features may open new ones.
  The thread cap drops closed threads first and never an open one.
- **Story desk** (`desk.py`): plans a batch of 8 threads per call on k3 (240 s, no SDK retry).
  A plan that updates none of the round's threads is asked for once more, then left for the
  next round.
- **Tides and the foot ferry** (`tides.py`): arithmetic from a fixed epoch, not the model. A
  semi-diurnal tide about 50 minutes later each day with a spring-neap cycle; the Saltby foot
  ferry across the Grey estuary every half hour from 07:00, the last at 23:15, none near low
  water or in a storm or fog. Weather, breakfast and late-show prompts get the day's times.
  `python -m newsroom.tides 2026-11-02`.
- **Shots:**
  - The interview set seats whoever is in `View.people`; close shots crop round the speaker.
  - Outside pieces open at the big-picture wall with the presenter who introduces them.
  - The sofa uses a LIVE inset box instead.
  - A resident on location faces Miles.
- **Breaking news and the tip-line** (`tipline.py`, `breaking.py`):
  - Tips are lines in `data/tipline.txt` (`python -m newsroom.tipline "..."`, `--list`).
  - A plain tip is offered to the next bulletins as VIEWER TIPS; `tip_used` spends it; unused
    tips expire after six hours.
  - A `BREAKING:` line becomes a segment outside the rundown, scripted with Dana at the desk,
    with the sting as a silent first line. The player sets the segment on air aside at the next
    line boundary, airs the breaking news, then resumes. A replay or an advert is dropped
    rather than resumed.
  - A second `BREAKING:` within `[breaking] cooldown_s`, or an old one at a restart, becomes a
    plain tip.
- **Specials:** they have their own cache key, survive restarts (`special.resume_ready`), are
  marked aired with `data/cache/<hash>.aired`, air after the test card overnight and after a
  news bumper in the day, and a failed stage is retried once.
- **The nightly documentary** (`documentary.py`, `[documentary]`, 2026-10-26): a special with
  `work["format"] = "documentary"`, 900 s. `should_commission`: once per broadcast day
  (`last_documentary_date`), from `commission_from` (18:00) until `airs_at` (21:00), never while a
  special is in hand; the editor goes on commissioning specials while a documentary is in hand. Stages: research (archive
  pieces on the thread plus `search_archive`, then `DocumentaryResearch` notes) -> outline
  (`DocumentaryOutline`, 6–10 sections) -> sections -> voice (10 lines a turn, `VOICE_LINES_PER_TURN`,
  for specials too) -> finish (`world.documentaries` gets the timeline and sections; no special
  cooldown). The buffer's side pocket is filtered by format (`buffer.seg_format`); the player pops a
  documentary only at a news bumper within `window_s` of `airs_at` on a day none has aired
  (`last_documentary_aired`). Routes: `documentary_commission` and `documentary_research` on Sonnet;
  the outline and sections reuse the special routes. `--documentary-now` forces a commission.
  First real run (scratch town, Claude, `--clock 20:35`): commissioned at once on t030 (59 pieces),
  researched from 42 archive pieces (8 timeline entries, 7 on record), outlined in 9 sections and
  made in about four minutes; 2,528 words, 838 s; aired at the 21:00 bumper and the news carried on
  after it with no filler. About $0.30 on Sonnet. Not yet seen in the window.
- **Adverts** (`adverts.py`, `data/ads/`, `[adverts]` in config.toml):
  - When the next slot isn't ready the player airs one, outside the rundown, up to
    `max_in_a_row` (3), then the filler card and the weather replay.
  - Eight hand-written `SEEDS` are voiced on the worker's first idle ticks, whatever the buffer
    and with or without a model; the model writes one every `make_every_s` (30 min) in healthy
    idle time, up to `pool_size` (40). A model-written one voiced past 32 s is dropped.
  - An owner who speaks joins the cast. Voiceovers use the guest voices, never the owner's.
  - The scene: the business's place, the owner on screen, an end card, no lower third or ticker.
  - `python -m newsroom.adverts` lists the pool; `--make` writes and voices one.
  - **Ad breaks** (2026-10-26): `ad_break` items in the light shows' orders (breakfast before each
    round of headlines, the magazine between blocks, the talk show between a guest's two parts),
    60 s targets. The worker only marks the slot ready; the player fills it with `BREAK_ADS` (2)
    adverts as it airs, so the pool and the "least recently aired" order are current. An empty
    pool (the first minute of a run) means the break is passed straight over. The producer never
    closes on a break that sits between a guest's parts.
- **Overnight:** repeats come from the last 48 hours of `data/cache/`, with no model calls; the
  story desk and editor keep working.
- **Kimi** (via Moonshot) doesn't get the JSON schema enforced, so the code is tolerant:
  `writers._keys_hint` puts the keys in the system prompt; the schemas accept `speaker_id`,
  guest details on each line and "female"/"male"; short card and status text is clipped on
  parse instead of failing.
- **LM Studio:** thinking is turned off with `extra_body = { reasoning_effort = "none" }`
  (`enable_thinking` is ignored).

## Running and testing

```bash
uv run python -m newsroom                                   # the station, at the real time
uv run python -m newsroom --clock 19:00 --debug             # any show at any hour
uv run python -m newsroom --scratch --clock 22:10 --minutes 3   # on a temp copy of the town
uv run python -m newsroom --log-llm                         # every prompt and reply to data/llm_calls/
NEWSROOM_LLM=off uv run python -m newsroom --scratch ...    # canned scripts only, no model calls
uv run pytest                                               # 73 tests on a temp town, no model, no TTS
uv run python -m newsroom.schedule                          # the day's table
uv run python -m newsroom.llm vox_pop --show magazine --dry-run   # a prompt and its schema
uv run python -m newsroom.workers interview --show news     # one real segment end to end
uv run python -m newsroom.backdrops --sheet sheet.png       # every backdrop, day/dusk/night
uv run python -m newsroom.sprites --sheet people.png        # every presenter and a crowd of guests
uv run python -m newsroom.tides                             # today's tides and ferry
uv run python -m newsroom.adverts                           # the advert pool
uv run python -m newsroom.tipline "BREAKING: Smoke over the old cannery"   # interrupt whatever is on
```

**Off-screen runs:** `SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy` runs the windowed loop
without a window or sound, with `--snap DIR` saving a frame every 10 s. The `--no-window` mode
doesn't build views, so it doesn't exercise the scenes or the player's view code.

**Soak hygiene:** use `--scratch`. It copies the world, the tip-line and the advert pool to a
temp folder and runs on the copies with an empty cache, so a test run can't touch the town's
canon or feed the overnight repeats. Without it, a run writes to `data/world.json` and
`data/cache/`. `pytest` uses temp paths through `tests/conftest.py`; bare
`unittest discover` doesn't, so don't use it.

## State of the town

The story bible (`data/world.json`, not in git) is on broadcast day 3 (2026-10-26):
- 32 threads, 27 of them open (far above `[story] max_open_threads = 8`; the desk closes them
  slowly);
- 59 people, many of them vox-pop residents;
- 8 specials made, 411 items in the archive.

**`data/ads/` doesn't exist yet.** The next real run voices the eight seed adverts in its first
idle moments (about 20 s of CPU), and writes the town into them: Jasper Fowle (hardware),
Kenji Okonkwo (taxis) and Nuala Brennan (the Lighthouse Café) get those roles, Gordon's ghost
tours become "Pell's Cannery Ghost Tours", and Dev's treacle tart is "the Thirteen O'Clock
Tart". Then one Kimi k2.6 call every 30 minutes adds a new advert.

**The Gordon Pell mix-up (fixed 2026-10-26):** the story desk had named him among a thread's
people, which made a "Gordon Pell, resident" entry (p010) that took the credit for 111 mentions
of the weatherman. `ensure_person` now refuses a presenter's name, and `load()` removes such
entries and their ids. p010 and the archive's "Gordon Pell turns forty with cannery cake" (his
agreed look is early 60s) are gone from the real town; the backup is
`data/world.backup-2026-10-26-gordon.json`. Presenters' ages aren't in the prompts.

## Known gaps (details in TODO)

- **Art:** 14 exteriors have lit night art and 8 keep the tint on purpose; some positions are
  still set for the old placeholder pictures (lighthouse beam, slipway water, the crane and
  drill tower behind the clock).
- **Adverts:** a gap advert plays out even if the slot it covers becomes ready a second in, so
  a gap costs up to one advert's length. Breaks aren't seen with a real model yet.
- **Format repetition:** the magazine's and talk show's hour orders wrap once, after about 33
  minutes.
- **Breaking news** comes only from the tip-line; there is no follow-up report from Miles yet.
- **Length caps:** a spoken line over 900 characters (Miles) still fails once and recovers on
  the retry.
- **Not yet seen with a real model:** tides in the scripts, the new guest captions, adverts
  written in a live run (one was written by hand with `--make`), and the LM Studio provider
  through the app's own config.

## Good next steps

1. **A `--log-llm` night on Claude**, the routing chosen on 2026-10-26 (Haiku live, Sonnet
   for the back office, desk every 30 minutes), to get real token counts and costs. Then the
   DeepSeek bench for comparison.
2. **A real-model evening** to see today's features in real scripts: tides and the ferry at
   breakfast and on *The Last Ferry*, guest captions, and adverts in gaps.
3. ~~Small fixes~~: the test-card flash and the Gordon Pell mix-up, done 2026-10-26.
4. ~~Ad breaks inside the light shows~~, done 2026-10-26.
5. ~~Art session~~, done 2026-10-26: `studio_late` for *The Last Ferry*, and 11 more night
   exteriors (14 in all; the other 8 keep the tint on purpose).
6. ~~The world-state lock~~, done 2026-10-26: `World.lock`; `--workers N` works; a special is
   archived when it airs. One worker is still the default.
7. ~~The documentary, part 2~~, done 2026-10-26: archive footage (`documentary.find_clips`,
   `archive_clip` on a section, `Line.archive`). Follow-ups are in TODO.

## Verified

- **The first real documentary**, 2026-10-26 22:05–22:50 on a scratch town (`--scratch --clock 20:30
  --documentary-now --log-llm --minutes 45`, Claude routes): Sonnet chose t030, the baker's petition
  for a second engine (59 pieces); research found 42 archive pieces, 9 timeline entries (6 on record)
  and 2 clips; the outline gave 8 sections with both clips placed; the sections stayed with what is on
  record ("reports differ on the exact time... so we say only that it happened at the fire station").
  13 Sonnet calls, about 83k tokens in and 18k out, and ready about 4 minutes after the commission. It
  aired at the first bumper after 21:00 (844.7 s, 61 lines); the user watched it and liked it. The same
  evening found the four fixes listed in TODO (blank captions, voices on Dana's close-up, cut
  headlines, a thread that led every bulletin) and the weather now comes once a news loop.
- **The first overnight run** (2026-10-25 22:28 to 2026-10-26 07:33): 525 segments, no filler;
  k2.6 made 179 calls, all fine. It found the story-desk timeouts (now 240 s with no retry), the
  specials bugs (now fixed) and breakfast repetition (now fixed).
- **Real Kimi scripts, 2026-10-25 evening:** *Coastwide*'s and *The Last Ferry*'s hours signed
  off within seconds of the hour; breaking news cut in at line boundaries and the programme
  resumed; breakfast was seen with real scripts in the overnight run.
- **2026-10-26, template runs on a scratch town** (`--scratch`, `NEWSROOM_LLM=off`, off-screen):
  three-minute runs in *The Last Ferry*, *Coastwide* and *Morning Tide* with no errors; guests in
  costume (a baker in chef's whites); the startup gap covered by an advert, with 0 s of filler.
- **One real advert from Kimi** ("Buchanan's Boatyard Chandlery", with Tam Buchanan), valid on
  the second attempt; it ran 36 s, which led to the 40–55 word brief and the 32 s cut.
- **Costs** from the Kimi console for the overnight night: 77 k3 calls ($3.18) where the app
  logged 23, because of the old timeout and SDK retry; now fixed.

## Working notes

- **Engine and town:** the backend is to be reused for an entertainment channel (plan in
  [ENGINE.md](ENGINE.md)). When changing or adding anything, keep the mechanics free of Port
  Wexley: names, places, prompts and show details come in through config, the schedule or the
  world, never as literals in engine code. Build work that every channel needs (TTS, parallax,
  the mixer, provider fallback) as engine features from the start.
- **The GPU is shared** (16 GB). Check `nvidia-smi` before loading anything. Kokoro runs on the
  CPU. After a ComfyUI batch, `POST /free` with `unload_models` (it under-reports what it holds).
- **Voices:**
  - Kokoro runs offline (`HF_HUB_OFFLINE=1`). Every voice on disk is in use (presenters and the
    guest pools); advert voiceovers reuse the guest voices.
  - A new voice (`af_sarah`, `af_nova`, `af_sky`, `am_adam`, `am_echo`...) needs a one-time
    `hf_hub_download` with offline mode off, and the user's OK.
- **Scripts:** Claude writes them since 2026-10-26 (Haiku 5.5 for live segments and adverts,
  Sonnet 5.5 for the editor, desk and specials; key in `ANTHROPIC_API_KEY`). Kimi on Moonshot
  (k2.6 live, k3 back office) wrote them before and is still declared.
- **Art:** the user judges by eye. Show a contact sheet (and the art in the real shots) before
  committing. Generated character art was rejected in favour of the code-drawn style.
- **Git:**
  - Commit by explicit paths, never `git add -A`: other sessions share this folder (one has
    uncommitted work in it now).
  - Push only when the user asks.
  - `*.wav` is ignored except under `assets/`, and so is everything the app writes under `data/`
    (the world, cache, tip-line, call logs and adverts).
- **Editing on Windows:** most files are CRLF. A Python edit script that reads bytes, edits with
  `\n` and writes CRLF back keeps diffs small; Git Bash heredocs can mangle `\n` escapes inside
  Python strings, so use the Write tool for scripts with escapes.
