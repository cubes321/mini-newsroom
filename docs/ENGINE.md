# The engine and the channels

The backend is meant to outlive Port Wexley: the plan is to reuse it for an entertainment
channel, and it would make a good basis for other always-on channels too. This note records how
we intend to split it, and when. Agreed 2026-10-28.

## The decision

Split the reusable backend into its own project **when a second channel actually uses it**, not
before. Until then there is one user of the engine, so any boundary drawn now is a guess, and the
engine still changes daily (`llm.py` changed twice on 2026-10-28). A separate repository would turn
every such change into two repos, a version bump and a reinstall.

The sport work shows the pattern: `sport.py`'s private helpers only became public (`round_robin`,
`poisson`, `first_weekday`) once rugby and darts needed them. A second user shows which parts are
general and they don't have to be guessed.

## In stages

1. **Now, at no cost.** When a module is touched anyway, keep the town out of the mechanics:
   names, places, prompts and show details come in through config or the world, not as literals.
   Config-driven providers and the `CACHE_BREAK` briefing split already work this way.
   Engine-wide work (TTS, parallax, the mixer, provider fallback) should be built as engine
   features from the start.
2. **When the entertainment channel starts.** Build it as a second package in this repository, for
   example `newsroom/` (the engine), `portwexley/` and `entertainment/`. Moving code between them
   is still an ordinary refactor in one commit, and one test suite covers both. The first step is
   to map which engine pieces the new channel needs: that map is the outline of the split.
3. **When the boundary has stopped moving** (or a third project wants it). Lift the engine into
   its own repository and install it as a package. Its API will then have been proven by two real
   users.

## Where the code stands (2026-10-28, about 11,900 lines in 30 modules)

| Mostly engine already | Mixed: machinery tangled with Port Wexley | Port Wexley content |
|---|---|---|
| `llm`, `tts`, `buffer`, `workers`, `config`, `producer`, `station_audio`, `tipline`, `breaking`, `models` | `player`, `scenes`, `special`, `documentary`, `continuity`, `adverts`, `schedule`, `desk`, `world`, `writers`, `jingle`, `logo` | `sport`, `rugby`, `darts`, `tides`, `locations`, `backdrops`, the looks in `sprites` |

The middle column is the real work. The biggest modules there are `writers.py` (scripting and
schema checks mixed with the town's voice) and `world.py` (threads, phases and the archive mixed
with the town's people and places). The parts most likely to carry over unchanged to any
channel:

- the buffer and worker pipeline (script ahead, render, play, never dead air);
- per-task LLM routing with usage accounting (and, planned, a fallback provider);
- the cached TTS.

## Engine-wide work queued

These matter for every channel, so they belong to the engine (details in `TODO.md`):

- a better TTS than Kokoro, if one can keep up live;
- parallax / camera movement for the backdrops;
- a 44.1 kHz stereo mixer;
- a fallback provider when one doesn't respond (e.g. Sonnet behind DeepSeek), and an occasional
  supervisor pass, once the overnight cost figures are in.

## A content bank (idea, 2026-10-28)

The entertainment channel could air pre-generated films from a bank that is reused, made offline
(for example with the local video models) rather than live. Port Wexley already has four
one-off versions of this pattern: the advert pool, the continuity pool, the 00:00–06:00 repeats
and finished specials that survive a restart. A bank would be one engine feature that serves all
of them: items made ahead and stored, airings recorded, rules for how soon something may repeat,
and retirement. That makes it a good first thing to generalise when the channel starts.

## Shows kept for the entertainment channel (2026-10-30)

From the brainstorm that produced `docs/SHOWS.md`, three ideas suit the entertainment channel better
than the news channel:

- **The Kettle's On**: a homely morning magazine: a recipe from a local kitchen, a phone-in with a
  studio expert (gardening, pets), a guest on the sofa, the community noticeboard.
- **Harbour Row**: a fifteen-minute daily soap, a continuing story with cliffhangers; needs a drama
  item and a memory of each episode. Its characters are fictional, played by actors (see below).
- **Wexley Wits**: a pub quiz from a darts pub, Clive Ashdown asking, the darts league's pub teams
  playing, the score kept in code, a local-history round from the archive.

The phone-in's `call` item and the `review` item from `docs/SHOWS.md` would serve them too.

## When, and in which world (2026-11-06)

**The entertainment channel shares Port Wexley.** It is the town's second channel: the same
`world.json`, residents and calendar. Harbour Row's actors live in the town, the quiz teams
come from the darts league, and something that happens in the soap or the quiz can become news.
Because of this, the first split runs between the *channels* (schedules, shows, looks, idents)
rather than between the engine and the town. The town's content stays shared and takes no
separate package of its own. A different setting is kept for a later project, which is when the
town gets lifted out of `writers.py` and `world.py`.

**When to start:** once the morning reviews of a few nights in a row find matters of taste and no
mechanical faults (two to four of those a night as of early November). The faults found until then are
engine lessons the second channel would otherwise relearn: clock knowledge, repeat rules, show
memory and cold starts.

**What first:** the content bank (above) and **Wexley Wits**: the cheapest real show, one set and a
score kept in code. **Harbour Row** comes second and brings the full-figure sprites that walk.
**The Kettle's On** whenever it's wanted.

**Testing: alternate nights** (the user, 2026-11-06). One night Channel 7, the next the
entertainment channel (not yet named), on the same machine, stream and world. That keeps one
station's load and cost at a time and leaves running both at once until later. It works well for the
soap: an episode's cliffhanger airs on an entertainment night, Channel 7's night in between talks it
over, and the next entertainment night answers it. The open point is the town's news on the
entertainment nights. The story desk should keep running then, or a thread's NEXT development dated
that day passes unreported. Channel 7's next night can then catch up on what happened.

## Harbour Row and the town (2026-11-06)

*The soap became **Marina Row** on 2026-11-13 (docs/MARINA_ROW.md): Harbour Row is a real street in the town. What
follows holds for it under its new name.*

**Actors and characters, as in real soaps.** Harbour Row is a drama with its own fictional
characters, played by actors who live in Port Wexley. Its storylines are fiction inside the
town, so a soap theft is never a crime the news has to report, and the news can still interview
"the actress who plays Brenda". Its characters stay out of the town's people list. Its actors go
in it, as residents.

**Cliffhangers become the town's talk**, as soaps do in real life:
- Each episode ends by writing its cliffhanger into the world as a *talking point*: the question
  ("Will Brenda tell Jasper?") and the date of the episode that answers it.
- Coastwide can run a "Harbour Row watch" (Pat and Clive's theories). Vox pops can ask who did it,
  and Have Your Say can make a big cliffhanger the day's question. The news covers the soap only now
  and then: when it takes up a real town story, or when one of its actors is in the news.
- No spoilers: the other writers see only what has aired. The soap's arc plan stays out of their
  briefings.
- When the answer airs, the talking point closes, and the next day's shows can react to it.
- The other way round, the soap can borrow from the town (a Bonfire Night episode, a council vote),
  as real soaps do topical scenes.

## The first split: entertainment/ (2026-11-07)

Wexley Wits made the second package: `entertainment/` holds the channel's day (`SCHEDULE`) and its
shows, and `entertainment.use()` puts it on air (`python -m newsroom --channel entertainment`). The
engine never imports it. Instead a show from outside plugs into registries the engine reads by show id:

- `writers`: `SHOW_SYSTEMS` (its prompts), `BRIEF_HOOKS` (tokens in a brief, like The Chamber's
  "{m2}"), `PROMPT_HOOKS` (its booking in every prompt), `TEMPLATE_HOOKS` (a stand-in script when
  the model is down), `SEAT_HOOKS` and `CAPTION_HOOKS` (who sits on the set, under which caption),
  and `BOOKED_SHOWS`, `DEBATE_SHOWS` and `UNFILED_SHOWS`;
- `workers.IDLE_JOBS` (its bookings, after Channel 7's), `scenes.SHOW_SETS`, `player.SEATS`,
  `locations.MARKS` and `assets.IDENTS`;
- added for Channel 8's factual slot (2026-11-14): `player.VIEW_HOOKS` (a show's say over the view), `scenes.SCENES`
  (a view mode of its own: Tideline's hide, The Coast Road's road), `player.AIRED_HOOKS` (a record stamped as a
  segment goes out, for what must outlive the archive), and `schedule.ROTATIONS` (a slot two shows share in turn,
  read through `world.current()`);
- added for Wexley Wits' scoreboard (2026-11-14): `scenes.DRESSINGS` (what a show draws on its own set, behind
  the people, in pixels with `logo.draw_text`, never `scenes.text`: queued text is laid over the finished frame
  and would not zoom with a close shot). The score comes from `quiz.board` (`seg.work["board"]`, set as the item
  is written) through `quiz.view`: it goes up answer by answer, each time on Clive's verdict so the board is never
  ahead of him, and ends every round on the score he reads out.

Channel 7's own shows still use their branches in those modules. They can move onto the registries
when a change touches them anyway, as stage 1 says.

## Channel 8's evening (2026-11-13)

Planned with the user on 2026-11-13, in two sittings. The first, once Cartoon Time's shelf turned out empty (its
hour aired the test card), put The Kettle's On at 19:00. The second filled the rest of the evening:

| Time | Show | Built on |
|---|---|---|
| 18:00 | **High Water**, the gameshow, half an hour (built 2026-11-19, `entertainment/highwater.py`: "High Water" below) | Wits' pattern: rules and scores in code |
| 18:30 | **The Slipway**, the teen magazine, half an hour (built 2026-11-19, `entertainment/slipway.py`), in Cartoon Time's place: good cartoons are hard to render | The Kettle's On's booking and items |
| 19:00 | **The Kettle's On**, the teatime magazine, an hour (built 2026-11-13, `entertainment/kettle.py`) | Channel 7's items |
| 20:00 | Wexley Wits | |
| 20:20 | **The soap**, 20 minutes: titles, nine planned scenes asked at 100 s, which Haiku writes at 60-77 (six of 170 s until 2026-11-19, which aired at about 65 s; twelve rehearsed shorter still), all of them aired before the close (`Show.whole_order`), side scenes and a break for the spare minutes, the cliffhanger last | the scene engine |
| 20:40 | **Factual**: *Tideline*, coastal wildlife with Rowan Polglase (built 2026-11-14, `entertainment/wildlife.py`), alternating with a town celebrity's travelogue (docs/FACTUAL.md) | The Kettle's On's booking, the soap's episode shape |
| 21:00 | **The TV movie**, an hour and a half (an hour until 2026-11-23; built 2026-11-23, first aired 2026-11-24: "The TV movie" below), with *The Late News* after a short film | the scene engine |
| 22:30 | **Comedy**, a different kind each night. The first, *Open Mic at the Harbour Lights* (built 2026-12-14, `entertainment/openmic.py`: "Open Mic" below), every night for now | the monologue, the panel, the scene engine |
| 23:00 | **Late-night drama**: an anthology first (not built: the closedown is at 23:00 until it is) | the scene engine |
| 23:30 | the closedown (midnight once there is something good for the last half hour) | |

- **The Kettle's On first**: the cheap one. It reuses Channel 7's interview and phone-in items through the
  registries; the phone-in needed two more (`writers.STUDIO_HOOKS`, `writers.CALLED`). It keeps the whole hour (the
  user): the soap goes after Wits, not at 19:40, so nothing overlaps.
- **The soap first of what's left**: its "scene" item (characters on a set, cuts between scenes, no presenter) is
  the drama engine the TV movie, the sitcom, the anthology and later drama series all use.
- **The gameshow**: simple at first, to iron out the bugs; one or two original formats before any more. Local
  prizes (a hamper, a weekend away) give Channel 7's town talk something to say.
- **The TV movie**: a bank of TV movies planned ahead (outline, cast, sets) and played out live by the engine, in the
  soap's full-figure format (stage B below). Later, "blockbusters" rendered offline into the content bank for
  special nights. *Changed 2026-11-23: head-and-shoulders, written in full ahead; see "The TV movie" below.*
- **Comedy**, in this order: a stand-up night (the monologue item), a comedy panel game (the panel item), then a
  sketch show with recurring sketches, and the sitcom once the soap and the TV movie are done.
- **Late-night drama**: an anthology first, a self-contained strange tale of the coast each night, cast from the
  guest pools on the town's own backdrops; recurring series later, on what the soap and the movie have built.
- **Rotations go by Channel 8 night, not by weekday**, while the channels alternate: otherwise a weekday's show airs
  once a fortnight. They can move to weekdays when both channels run every night.
- **The soap is Marina Row** (the user, 2026-11-13), a television street and not Harbour Row: that is a real street
  in the town (its net menders, sailmaker and clockmaker, and news of its slates), and the soap's fiction is kept
  apart from it. Its cast, actors, places and opening storylines are in docs/MARINA_ROW.md, the series bible.
- **Head-and-shoulders figures first** (stage A): soap scenes are mostly two or three people across a bar or a
  kitchen table. Walking full figures (stage B) come once the story engine has worked on air.

## High Water, the gameshow (planned 2026-11-19)

Channel 8's 18:00 half hour, agreed with the user on 2026-11-19 (the format, the host and the contestants chosen from
three each, the rules approved as below). With it and The Slipway the channel has three full hours, 18:00 to 21:00.

- **The format**: push your luck against the tide. Two residents a night climb the harbour steps, twelve of them up
  the harbour wall, with a prize on steps 3, 6 and 9, each donated by one of the town's advertisers, and the star
  prize, a weekend away, at the top.
- **A turn**: PADDLE, an easy question (right: up one step; wrong: stay); SWIM, a hard one (right: up two; wrong: slip
  down one); or MAKE FAST, no question: bank the best prize at or below their step, theirs whatever happens, at the
  cost of the turn. A prize reached but not made fast is in hand.
- **The tide**: after each round (two turns each) it rises one to three steps, the rolls bigger as it comes in, from
  low water two steps below the bottom step. One that reaches a climber washes them off: they lose what's in hand,
  keep what's banked, and start again one step above the water, so nobody goes home early and the half hour is never
  short. Two additions in the build, the same evening (`entertainment/highwater.py`): washed off, a climber sits out
  their next turn, and only a prize they climb onto again from there is in hand. Without them, 2,000 played games
  showed the water lifting climbers past prizes into their hands: being washed off cost nothing, and nobody went home
  with less than step 6. Now someone is washed off on about three nights in four, a prize is lost to it on one in
  three, the star prize is won about half the time, and the prizes taken home spread (none 26%, steps 3, 6 and 9
  19%, 43%, 11%).
- **Changed the same evening, with the user** (the first rehearsal's rounds ran 130 s, and the game filled about 17
  minutes of the 30): THREE turns each a round, the prizes on steps 4, 8 and 11, low water one step below the bottom
  step and stronger rolls; Des has a word with each climber before they choose; and **the Harbourmaster's round** at
  halfway, the user's pick of four: five quick-fire questions on Port Wexley, raced for, a right answer winning a
  **life ring** (one each), thrown when the tide reaches its holder, who stays put with all they have. Over 3,000
  played games: someone washed off on 61% of nights, a ring thrown on 56%, a prize lost on 20%, the star prize won 47%,
  home with nothing 20%, step 4 15%, step 8 47%, step 11 17%.
- **The half hour** (the user's two picks, the same evening, when the game still filled 17 minutes and the loop five
  chats): one MEET THE CLIMBER item each, and three ad breaks of two minutes, as a commercial half hour has (an ad
  break now takes one advert for each 30 s of its target, never fewer than two: everyone else's are a minute, and two).
  Every round airs however long they run (`Show.whole_order`). At the third rehearsal's lengths: the rounds about 13
  minutes, the meets 2, the opening, spring tide and result about 4, adverts 6, and three short chats.
- **The spring tide**: after four rounds the higher climber plays for the star prize, two of three swim questions.
  The other keeps the best of what they banked and have in hand.
- **In code, as Wits' darts**: each climber's chance of a right answer (from their role) and their temperament
  (cautious, banking early; bold, swimming and banking late) play the whole game at booking time; the writer writes
  each round to it, and a check holds every answer and step to the script.
- **The host**: Des Kneebone, sixties, thirty summers at the Saltby pier theatre: a bow tie, catchphrases, terrible
  puns, soft on a losing contestant. A presenter, never a resident: a look on a contact sheet, a voice by ear.
- **On screen**: a tide gauge drawn in code (`entertainment/tidegauge.py`, built 2026-11-20). It has the steps, the
  prize tags, a marker with each climber's initial (orange, then teal, by seat), the water, the life rings and the
  prizes made fast, all inside `RECT` beside Des, so it shows in his close shot.
  - It moves on Des's lines, as Wits' board follows Clive's: a step on his verdict after the answer, the tide on his
    line about it after the last turn, and never early. The item's last line puts it right.
  - The set of the harbour steps at dusk (ComfyUI, a contact sheet) leaves `RECT` clear.
- **The town**: who went home with what, the star prize first, goes into the town talk for two days once the result
  has aired (`talk.highwater`, stamped by `highwater_show.aired`); the creative editor gives notes.
- **Built in this order**: the game engine and its tests (no model); the booking (two residents not on Channel 8
  lately, paddle and swim questions with answers, prizes from the advertisers), the items and their checks,
  rehearsed offline; the gauge, Des's look, the set, his voice and the ident, each for the user's approval; the town
  talk and a scratch Channel 8 run.

## The TV movie (planned 2026-11-23)

Channel 8's 21:00 hour, agreed with the user on 2026-11-23. The writer is built (`entertainment/movies.py`, the same
day): `pitch` gives three pitches, `new` starts a film from one, and `write` makes the outline (vetted once by the
creative editor), each act's ten scenes, then the dialogue scene by scene, each given the whole script so far,
saving after every call into `data/movies/<slug>/film.json`, so a failure costs one call. `script.md` is what the user
reads and edits (a hand-edited one is never overwritten), with an estimated running time; `read` has the creative
editor read the finished film, and `approve` puts it in the bank.

**On air from 2026-11-23** (`entertainment/movie_night.py`): the 21:00 slot is a `schedule.ROTATIONS` entry. Of the
films fit to air (approved, finished, voiced for the script and the voices in cast.toml as they stand, every clip on
disk, and long enough to fill the slot with full breaks or with the late news after it), the one aired longest ago
goes on, and the night's pick is
kept in the world's `bank_aired`, so a restart gets the same film. Each film is a show of its own (`movie-<slug>`):
the announcer's ident ("Now on Channel 8, tonight's film: ..."), the titles, every scene with an ad break at each act's
end (the breaks share what the slot leaves, one to four minutes each), the credits; then adverts until 22:30 and a
short break to close on. The order is whole, so a film that starts late or runs over is never cut. Scenes, titles and
credits come ready-made through `workers.READY_HOOKS`; the ident and breaks are the station's own. With no film fit
to air the closedown is at 21:00 as before.

**The late news after a short film** (2026-11-24, the user: after the credits, Dana at Channel 7's desk). A film too
short to fill the slot with full breaks (*The Last Lot*, 57 minutes with its cards) has three-minute breaks
(`NEWS_BREAK_S`), and after its credits its show hands over to *The Late News* (`entertainment/late_news.py`) for
the rest of the slot: the engine's `Show.then`, by which a show, once its order up to the loop is planned, gives the
rest of its time to another (`producer.THEN_MIN_S`: not with less than five minutes left). The handover keeps the
film's end, 22:30, which the schedule doesn't know the news by. *The Late News* is Channel 7's news borrowed: the
announcer over the news tune ("On Channel 8, the late news from WTV, with Dana Ferris"), an opening bulletin that
greets the viewers staying on after the film, the rolling news's loop (bulletins, reports, an interview, the sport and
Gordon's weather, about ten minutes a lap), and a closing bulletin with Dana's goodnight before the closedown. It is
the town's news, filed as Channel 7's is (never fiction, unlike the film), and keeps the news's habits by joining
`writers.SAME_STORY_SHOWS` and `writers.NEWS_SHOWS`. *The Last Lot* gets about 23 minutes of it, from 22:07. A
short film that starts too late for the news has the adverts and the close, as a long one does; a film that would need
more than 30 minutes of news (`NEWS_MAX_S`) is still held out. Scenes can be cut after a film is written (film.json `cut`), which is how *Last
Orders at the Wren* and *Best in Show* came down from 95 and 93 minutes to 83 and 82.

`tools/film.py` casts a film (`cast.toml`: pool voices pinned by name, looks drawn from the name), voices it ahead
into the film's own cache, and plays it out (`preview`, or `air --obs` to record it); *The Last Lot* was recorded
that way on 2026-11-23. It opens with titles and ends with credits (`entertainment/movie_cards.py`, added the same
day at the user's asking): "CHANNEL 8 presents" on black, the first scene's place empty with the title written across
it in the logo's lettering (about 22 s); then a crawl of the cast (each part and a few words of who they are), the
places it was filmed, the writing and the music, held on Channel 8's card (about 44 s). Both are cards of the film's
own show (`scenes.SCENES`, `scenes.NO_CLOCK`), bumpers so the station's bed stays quiet under their music, which is
the station's strings bed cut to its tuneful passes: provisional, to be chosen by ear. While the parts have no
actors, the credits name the characters.

- **Head-and-shoulders first** (stage A): the soap's seated scenes on the scene engine as it stands. Walking full
  figures (stage B) are not a prerequisite.
- **A bank of finished films, grown gradually.** Each film is written in full ahead of air, not live, and kept with
  its script. The bank starts small and gains a film now and then. Repeats are expected and accepted for now ("we'll
  see"); rules for how soon one may come round again can wait until the bank has a few films.
- **Why written ahead:** the soap is written on the night, so its length is only known on air (scenes of 24 to
  113 s, gaps filled by stock quiet moments). An hour needs about 35 scenes, too many for one plan call (a nine-scene
  soap plan takes about 15k of its 32k tokens). A film finished and voiced ahead has a known running time, so its ad
  breaks can be sized to end it at 22:30 with no filler, the creative editor and the user can read the whole thing
  before it airs, and a repeat costs nothing to write.
- **An hour and a half, from the first film** (the user, 2026-11-23): *The Last Lot* came out at about 64 minutes of
  story against the 40 asked for (Sonnet wrote about 240 words a scene, asked 150, in all 32). Rather than cut it, the
  movie takes 21:00 to 22:30, and comedy and the late drama move back half an hour each.
- **Longer films, and a filler for the short ones** (the user, 2026-11-23): voiced, *The Last Lot* ran 56 minutes
  (2.29 words a second, not the 2.0 assumed), 57 with its titles and credits, a quarter of an hour short of a
  ninety-minute slot with about 15 minutes of breaks. Sonnet writes about 240 words a scene whatever it is asked, so
  the number of scenes sets the length: the writer now asks ten scenes an act, 40 in all, about 73 minutes of story,
  89 with the titles, credits and three breaks. Some films will still come up short, so the slot fills what is left
  after the film: the user's idea is to borrow news from Channel 7 (a short bulletin from Channel 7's newsroom
  between the film and 22:30, as ITV's regions once ran a late local news), with programme trailers and the
  adverts. Built 2026-11-24: after the film, Dana at Channel 7's desk (*The Late News*, above).
- **Revisit later:** once the drama (the anthology) and comedy productions work well on air, the format comes back
  up: films written live, walking figures, the offline "blockbusters".
- **Proposed, to settle at the build:**
  - planned by acts (an outline, then each act in its own call), on the soap's route, checked by the creative
    editor, and approved by the user before it joins the bank, like The Coast Road's route and the one-off scripts;
  - fiction (`writers.FICTION_SHOWS`), its parts played by the town's resident actors (pinned looks and voices, as
    Marina Row's), so Channel 7 can say who starred, and its premiere can be town talk; Imogen Vance-Ross, the visiting
    film actress, for a guest part;
  - the town's existing backdrops and the soap's sets, new art only when a film needs it;
  - a genre each film in turn (a mystery, a romance, a thriller, a comedy), and a Port Wexley Christmas film for the
    launch;
  - the closedown moves to 22:30 while the movie is the last programme.

## Open Mic, the stand-up (2026-12-14)

Channel 8's 22:30 half hour, the comedy's first kind (chosen by the user 2026-12-14 from docs/CHANNEL8_PROPOSALS.md,
the rest parked in TODO.md). `entertainment/openmic.py`; tests in tests/test_openmic.py.

- **The night:** Des Kneebone (`hw_host`, High Water's host) comperes in the back room of the Harbour Lights, the darts
  pub at the top of Harbour Row. He opens; acts 1 to 3 are locals having a go (two filled only 17 minutes in the
  rehearsal); Des does a spot of his own; act 4 is a visiting headliner; then trails and Des's goodnight. The closedown is at 23:00.
- **The booking:** the locals are drawn in code, as High Water's climbers are. They are grown-up residents with a
  job, nobody `creative.busy`, nobody on Channel 8 in the last fortnight (High Water's `_lately_on_channel8`, which
  now counts the comics too) and nobody on the mic in the last 60 days. A small town also draws its worthies, never
  its officials. One call on the soap's route (Sonnet) books each act's manner, seven to nine bits (set-up,
  punchline and tag), a closer that calls back, the headliner's name and home town, and Des's one-liners. The headliner is
  nobody in the town: a name the town already has sends the booking to the stand-in. They speak in a guest voice of
  their gender, pinned for the run (`world.PINNED_VOICES`).
- **Fiction** (`writers.FICTION_SHOWS`): a set is a performance, so nothing said becomes a memory, a quotable line or
  the news. `check` asks once more if an act's item isn't that act's set or names anyone from the town.
- **The laughs** come from the booking (`openmic.heard`): a laugh after the line that says a booked punchline, a
  bigger one after its tag, applause as an act comes on and after their closer. In the rehearsals Haiku left its own
  marks off two sets in three, asked or not. Where the writer does end a line with `[laugh]`, `[big laugh]` or
  `[applause]` (Open Mic's rules amend `writers._COMMON_RULES`' "no brackets", which had stopped every mark), the
  stronger counts.
  - `workers.PRE_VOICE_HOOKS` (new) lifts the marks off before the voicing and notes where the room reacts. A line
    that was only a mark gives its reaction to the line before. It first gives back to the act any line of Des's in
    the middle of their set: `writers.wrong_mouths` hands Des a line that names the act ("They said, Gwendolyn,
    it's beautiful").
  - `workers.VOICED_HOOKS` (new) puts each reaction in after its line, as a line of its own with the speaker's mouth
    shut, as The Last Ferry's band does.
  - The recordings are `assets/laughs/<laugh|big|applause>_<n>.wav`, made with the Stable Audio 3 app in Pinokio
    (`uv run python -m entertainment.openmic laughs`, GPU; four of each made 2026-12-14): the user's suggestion for
    this show, where Stable Audio had been kept off air for its licence (12-06). With none there the show airs dry,
    logged once. They are asked for as a room (`ROOM`, `ROOM_NEGATIVE`, full length), not with `sfx.py`'s cartoon
    defaults, which steer away from voices and cut to 2 s, and each take of a kind as a different room: one prompt
    with four seeds made four takes the user heard as the same.
- **A set is short** (under 16 lines of the act's): asked once more, then it stands, as a second failure would give
  the slot to the shorter template. A word at the bar with the headliner is booked as a backup for time to spare.
- **No film, no comedy:** `openmic.rotation` puts the closedown at 22:30 on a night `movie_night` has no film, since
  its 21:00 is the closedown then.

## The soap engine, built (2026-11-13)

`entertainment/soap.py` plays a series (Marina Row first: `entertainment/marina_row.py`, docs/MARINA_ROW.md) one
episode a Channel 8 night, on the interview item with every line a character, like Wits' rounds. The engine gained
small generic hooks for it, all filled by `soap.register` and undone with `entertainment.use()`'s undo:
`writers.FICTION_SHOWS` (nothing of the show reaches the town; `world.record_aired(fiction=True)` keeps only that it
aired, and the archive search and the annals skip it), `world.PINNED_VOICES` and `scenes.PINNED_LOOKS` (a character
speaks and looks like their actor), `player.BARE_SHOWS` (no lower third, ticker or clock, and no ticker entries),
an item's own set (`seg.work["set"]`, `View.set_id`), and marks named a, b, c. `talk.soap` gives Channel 7 an aired
episode's cliffhanger, the question only. The TV movie, the sitcom and the anthology are meant to reuse it.

## The creative editor, built (2026-11-14)

`entertainment/creative.py` is Channel 8's editor, as the senior editor is Channel 7's: it keeps the made-up and the
light programmes good. It runs on the `creative` route (Opus; the senior editor's route if config.toml has none) and
only in the back office, a few calls a Channel 8 night. Nothing of it is on the live writer path.

- **A registry.** A programme enrols with `creative.register(show_id, title, kind=..., brief=..., decides=...,
  vetted=..., digest=..., aired=..., books=...)`: what it is, what its planner decides, how to read a night's plan and
  which nights aired. Marina Row, Tideline and The Coast Road are vetted; The Kettle's On and Wits get notes only. A
  programme not built yet (the comedy, the drama, the TV movie) joins with that one call.
- **After air**, one review per programme in idle time, the same night (`workers.IDLE_JOBS`, last): the plan as
  booked and the words that went out, read from the archive entry's cached segment. A night missed because the station
  was closed is caught up at the next Channel 8 start, and ahead of that programme's booking if there is time. It
  keeps, in `World.creative`: `notes` for the next planner, a `ledger` (told, established, and for a drama what is set
  up and not yet paid off), a `log` of marks with remarks for the owner, and `vets`.
- **Before air**, `creative.redraft` wraps a planner's result: the editor may send a plan back once with notes, the
  planner plans again on its own model, and a second draft that fails the module's own check gives way to the first.
  No plan is read within 30 minutes of air.
- **Notes go to planners only** (`creative.for_planner`, at the end of each booking prompt), never to
  `writers.PROMPT_HOOKS`: what is in every item's prompt is said in every item.
- **The rests stay in code** as hard limits; the editor judges what code can't.
- With the models off or its model out of reach it does nothing, and every planner runs as before.

`python -m entertainment.creative notes` prints each programme's latest mark, notes, remarks and ledger;
`review --dry` reads a night without keeping anything. The soap's episodes are now stamped aired on the episode
(`soap.stamp`, through `player.AIRED_HOOKS`): the archive keeps about two and a half nights, and the arc counts
aired episodes for weeks.

## The editors' meeting, built (2026-11-14)

Once a day the two editors meet (`newsroom/meeting.py`; the user's idea, 2026-11-14): Channel 7's senior editor and
Channel 8's creative editor, each speaking as themselves on their own model (Sonnet and Opus), two rounds, and then
the minutes (Sonnet). One call per idle tick from 16:00: after Channel 7's bookings, and ahead of Channel 8's while
the next programme is more than half an hour off (so they hear what it agreed), after them nearer to air.

- **Its four jobs:** keep the channels out of each other's way (a resident in a hard news story is not tonight's
  jolly guest; code hands both editors the residents on both channels), pass stories between them, guard the shared
  canon, and a joint look at the day.
- **Seats, not channels.** `meeting.seat(name, title, task=..., persona=..., brief=..., people=...)` gives an editor
  a seat; the module knows nothing of the other channel's code. The news seat is its own. The creative editor's is
  registered by `entertainment.attend()`, which `use()` calls on Channel 8 nights and the launcher on Channel 7
  nights, so the meeting is held every day. Its brief reads the world alone.
- **Where the minutes go.** Actions are addressed to a seat. The news side's reach the story desk and the senior
  editor beside the senior memo (`meeting.for_desk`). Channel 8's reach its planners through `creative.for_planner`:
  the ones that name a programme go to that programme, the rest to every programme set in the town. They stand for
  two days, since the channels take turns.
- **One story may be offered to the desk**, which may seed it from the day's allowance as it may a guest's loose
  end. This is the first way a Channel 8 happening can become news; town talk (`talk.py`) is still only talk. The
  offer goes once the desk takes it, after four rounds, or with the day.
- **The drama's story stays out of the room.** The minutes sit in the desk's prompt. The creative editor's seat
  brings only what the town already knows of Marina Row: that it aired, its mark, and the question it left. Never
  the arc, an unaired plan or the fiction ledger; and the only meeting actions the soap's planner hears are ones
  that name it.
- A turn that fails is tried once more; then the day has no meeting and nothing changes. With one seat or a model
  off there is none.

`python -m newsroom.meeting minutes` prints the meeting as held; `hold --dry` holds one now without keeping it.

## The map of the town, built (2026-11-20)

`newsroom/geography.py` is the gazetteer: the one place that says where Port Wexley's places are from each other.
Before it, every writer had its own lie of the land. On 2026-11-20 a Coast Road leg sailed for Saltby from the town
quay, stopped at the fish quay in town, and only then crossed. The user approved the drawing on
`data/contact-sheets/2026-11-20-town-map.png`, made by `tools/town_map.py` from the module.

- **The shape.** It follows teletext's coast. The Grey estuary runs up from the south-west, with Port Wexley on its
  eastern shore and Saltby straight across, eight minutes by the foot ferry (the Quay Steps to the Saltby slip).
  - Below the town the estuary widens into the bay, between Greymouth Point and Wexley Point. The lighthouse is on
    Greymouth Point, on the Saltby side.
  - Above the town come the Salting and Wexley Woods, up to Polgrey Bridge at the head of the estuary. By road,
    Saltby is five miles round each way.
  - East along the coast: Kessick Bay, Carrow Point, Pellow Harbour. West, beyond the point: Greymouth.
- **The data.** `PLACES` gives each place:
  - its side of the Grey (`east`, `west`, or `head` for Polgrey);
  - its district, a council ward or the village;
  - the backdrop that shows it;
  - miles east and north of the Quay Steps;
  - `at`, the stop on the coast it is passed by;
  - `canon`, the line in the town's stories that fixed it. An empty `canon` means it was chosen with the map.

  `COAST` is the shore in order, west to east, the long way round by the head of the estuary. `LINKS` gives the
  neighbours with miles between them. `neighbours()` turns the miles into minutes on foot, by bike, by the coast
  bus (hourly, round by Polgrey) and by the ferry.
- **Placing a writer's words.** `place_for(text, backdrop, where)` reads them in this order:
  1. the gazetteer id the writer gave (`where`);
  2. the longest place name in the text;
  3. a backdrop that shows only one place.

  A farm, a pub, a tea room or the slipway could be on either side, so a stop placed only by one of those is left
  out of the check, not failed.
- **The route check.** `check_legs` applies three rules:
  - a leg's stops run one way along `COAST`;
  - it crosses the Grey at most once, either by the ferry, after its stops on the near side have led to the
    landing, or round by the bridge, which is the same as running one way;
  - a leg starts on the side of the water where the last one ended, unless it crosses first;
  - the journey's first stop and its last are in Port Wexley (`round_trip=True`, `in_town`). A rehearsed route on
    2026-11-20 kept to the map but ended at Pellow Harbour.

  The Coast Road (`entertainment/travelogue.py`) uses it in three places:
  - **Its planner** is given `coast_text()` and a `where` for each stop. A route against the map is asked for once
    more with the reasons, then gives way to the stand-in.
  - **A saved route** (`data/travelogue/<host>.json`) that goes against the map is planned again. The route saved
    on 2026-11-14 is one, with the ferry leg of 2026-11-20 as its first leg.
  - **The stand-in route** keeps to the map.
- **The other writers.** A field report, feature, vox pop or review gets `lie_of_the_land()` after LOCATIONS. That
  is about 700 characters (about 200 tokens) on prompts of 14,000 to 16,000. It is not in the shared briefing,
  which every prompt carries. The creative editor sends back a plan that goes against THE COAST when its planner
  was given it.
- **The news locator** (`newsroom/locator.py`) shows where a Channel 7 news item is: a small inset of the map with
  the spot blinking and the place's name under it. The user approved it on
  `data/contact-sheets/2026-11-20-news-locator.png`.
  - **When:** for Miles's field reports, features and vox pops, it is up for the whole of the wall's handover and
    then for the first `SHOW_S` (6) seconds out on location (`Player._locator`, drawn by `scenes.draw_locator`).
  - **Where:** the item's headline, brief and thread place it first, then a backdrop that shows one place. It
    shows nothing when they can't say, or when they point to both sides of the Grey.
  - **Never on:** Out and About or Channel 8.
  - **On screen:** top right under the clock on location, and in the big screen's corner on the wall, clear of the
    lower third, the ticker and the reporter.
- **The forecast** (`newsroom/forecast.py`, 2026-11-27) is the station's: a low, a high and a sky for each day in
  `World.forecasts`, made in code, never by a model. A day follows the one before (the sky kept 60% of the time, the
  departure from the month's normal easing back a third a day, a clear winter's day colder and its range wider),
  drawn from a generator seeded by the date; the first comes from the last weather on record. The figure for a
  minute is on a curve, the low at sunrise, the high 2¼ hours after the sun is highest. Gordon's prompt (`for_prompt`) has the figure now
  (temp_c and map_state to put), today's high, tonight by its day's name ("Saturday night"), tomorrow, the day after
  and yesterday; a weather more than a degree off the figure, or on another sky, is asked once more
  (`writers.script_segment`). Every other writer's briefing has the same figures in a line (`brief`, after the
  cache break), and the tides' ferry check reads the day's sky. Once the sun is down the map's "sunny" is said as
  clear. Before it, each weather was told only the last one's figure: the 2026-11-25 evening walked from 13 to -6,
  and held to the first of three hours the 26th's night stuck at -4 through a sunny morning.
- **The sun** (`newsroom/sun.py`, 2026-11-27): sunrise, solar noon and sunset for each date, Port Wexley on the south
  Cornish coast (Falmouth's 50.15 N, 5.07 W), NOAA's approximation turned to the machine's local time (so summer
  time comes from the clock): 08:16 and 16:19 at midwinter, 05:09 and 21:33 at midsummer. The art's grade
  (`locations.time_of_day`) is dusk from 40 minutes before sunrise to 20 after and from 30 before sunset to 50 after,
  day between, night outside; the forecast's low is at sunrise and "clear" for "sunny" starts at sunset. Until then
  the grade was by the hour all year (day 07-17, dusk 17-20 and at six): a December sunset glow until 20:00, night
  at 20:00 in June. Approved by the user on `data/contact-sheets/2026-11-27-light-by-the-sun.png`.
- **One station to a town** (`newsroom/townlock.py`, 2026-11-27). `world.save()` writes the whole town from one
  process's memory, so two stations on one world.json would overwrite each other's threads, people and bookings.
  `__main__.main` claims `<world>.lock` first, before the backup, the load, OBS and the window; a second claim on
  that file waits `WAIT_S` (90 s: a closing station's exit save) and refuses with exit code 3, naming the holder from
  the note in the lock file. The lock is the OS's (`msvcrt.locking` on a byte far past the note, since Windows locks
  are mandatory; `flock` elsewhere), so it goes with the process however that ends: no pid file to go stale, and no
  `os.kill(pid, 0)`, which on Windows kills. A scratch or copied world is another file with its own lock. Every
  `world.save()` claims its path too (no wait; a dict lookup in a station that holds it), so a module's CLI that
  saves (desk, senior, meeting, special, adverts, workers) fails with TownTaken at its save beside a station on the
  same world instead of writing over it; the creative editor's `review` claims before it spends a model call.
  Not covered: the cache, tip-line and kill switch are shared by path just
  the same; two stations at once on one town still needs one process for both, or the world split.
- **The weather map** (`newsroom/weathermap.py`, 2026-11-21) is Gordon's wall screen: 24 miles of the same coast,
  Greymouth to Pellow Harbour, with the Grey up to Polgrey. The user approved it on
  `data/contact-sheets/2026-11-21-weather-map.png`.
  - **Four spots** (Greymouth, Polgrey, Port Wexley, Pellow Harbour), each with the sky's symbol and a temperature.
    The script still gives one temperature, Port Wexley's. `spots()` works out the rest: Polgrey 1 colder (2 at 3°C
    or below, or in fog or snow), Greymouth 1 colder in wind, rain or a storm, Pellow Harbour 1 warmer in the sun.
    Gordon is told the spots in words only (`for_prompt`: "a degree or two colder" up at Polgrey, one place at
    most, no figure but Port Wexley's): given the rules and asked for figures, Haiku got one of six wrong.
  - **Every sky moves**: rain and snow fall, cloud and fog drift, the wind streaks, the storm's bolt flashes.
  - It is drawn at the canvas's size each frame, not as a full-size picture, so the weather can move over it. The
    lower third hides the screen's bottom rows, so the window (`X0, X1, Y1`) keeps the coast above them.
- **The travel board** (`newsroom/travelboard.py`, 2026-11-21) is the wall's screen while the travel is read: Have
  Your Say's travel link, the only travel item in the schedule (`travelboard.is_travel` reads the brief). Approved
  on `data/contact-sheets/2026-11-21-travel-board-and-route-map.png`.
  - Whoever reads it stands at the wall (`Player._studio_shot` sets `View.board`, `scenes._studio_wall` draws it).
  - The estuary close up: the coast bus's road in yellow, the ferry's crossing in dashes that run while it does and
    stop, red, when it doesn't.
  - Three rows, FERRY, BUS and TIDE, from `tides.ferry`, `tides.tides` and the gazetteer: the facts the script is
    given (`tides.for_prompt`), so the board and the presenter agree. The ferry row knows the low-water gap, the
    last boat, and a day it is off for the weather.
- **The route map** (`newsroom/routemap.py`, 2026-11-21) is The Coast Road's journey in the corner, on the same
  sheet: the whole route pale, tonight's leg yellow with a dot a stop, and the stop she is heading for ringed.
  - `travelogue.after` puts the route on the opening and each road item (`seg.work["route"]`); it is up for the
    item's first line (`travelogue.view`, `draw_scene`).
  - The window fits the route (`window_for`). A stop the gazetteer can't place keeps its number and is left off.
- **The locator's first word** (2026-11-21) is the report's own `location` (`seg.work["said_at"]`, read by
  `geography.place_at`: the first place it names). Over two days of reports it placed 117 of 118, the headline 79.
- **The town close up** (2026-11-21). The user approved it on `data/contact-sheets/2026-11-21-town-plan.png`, made
  by `tools/town_plan.py`.
  - **18 more places** in the gazetteer (53 in all, 31 in the town), chosen by counting what the archive names:
    Harbour Row (133 mentions), the harbour wall, Gull's Rest, the harbour office and Quay Lane, which shared the
    harbour's dot; the library, the bakery and the Cannery shed; and the darts league's ten pubs (`darts.PUBS`).
    Only the Cannery Tap, the Railway and the Crown at Saltby had a place in the stories; the other seven pubs
    are where their names say (the Lantern on Lantern Row, the Ferryman by the Quay Steps).
  - **Left out on purpose:** the pool (there isn't one: every mention is the petition for one), a museum (the
    Historical Society has no building in the stories), and the Quay Steps (they are the harbour's own dot).
  - **Streets and blocks** (`newsroom/townplan.py`): the named streets (`geography.STREETS`, moved from the tool),
    29 unnamed side and connecting streets (`BACK_STREETS`; a story that names a street can take one), roofs
    either side of each, a back row in the middle (`DENSE`), the harbour wall, the quay's edge, the Quay Steps,
    the park and the grounds. No roof is drawn on water or on a green.
  - **The locator goes down to the streets:** a mile across with the plan drawn, for a place in the old town
    (`locator.STREET_MILES`), so Gull's Rest is not the fish quay. The town at 2.4 miles has the plan too.
- **One coast for all of them.** `weathermap.base(size, win)` draws the land and water for any window on the map;
  the weather, the travel board and the route map each give their own.
- **Still to square.** `travelogue.TRAVEL` films a ferry ride on the cannery `slipway`, but the ferry goes from the
  Quay Steps. Teletext's weather page still has its own coast, a character cell each (`teletext.COAST`).

## Items pinned to the clock, built (2026-12-04)

For what has to land on a second: the bells at midnight on Christmas Eve (Midnight on the Quay) and the New Year's
countdown (docs/NEW_YEAR.md). A show's `pinned=(Item(..., key=, at="HH:MM:SS", beat_s=),)` sits outside its order.

- **The producer** plans the pin where the next item would run past its mark, judging lengths as they will air
  (`Buffer.expected_depth_s`: what is unwritten at the share of its target the show's written items reach, 0.5 until
  two minutes are written), not by the targets, or the pin lands minutes before the items in front of it end. The
  pin's nominal start is its mark and the cursor never goes back before its end while it waits, so what follows is
  written as after it. Never between a guest's two parts. Only the clock leaves a pin out (30 s gone), never an
  estimate: a pin placed late is still cut to on the second.
- **The player** puts it on at its mark: reaching it early (up to `PIN_HOLD_S`, 120 s) it holds on its shot, silent;
  earlier, the gap. A line that would run into a ready pin's mark is not started, and at the mark what is on is cut and
  the slots before the pin left out. A pin still not ready 30 s after its mark is left out. `beat_s` times line n from
  the mark plus n beats (the countdown, a number a second, never drifting).
- **The script** is code (`writers.PINNED`, by key, as the Chamber's division): `christmas.bells_script`,
  `writers.countdown_script` (eleven lines, past a link's cap of ten, which is the model's).
- Simulated in tests/test_pinned_items.py (producer, buffer and player on a fake clock, items written at 0.3 to 1.0 of
  their targets, warm and cold starts): the first line is said on the second every time. Without the expected
  lengths, a cold start at 23:50 aired two minutes of filler and then held for 120 s.

## A show's trails, built (2026-12-05)

The 2026-12-04 Channel 8 evening: Tideline, The Slipway and Marina Row ran out of their plans with 5 to 10 minutes of
the slot left and went round stock items that repeated themselves and made up the town (the creative editor: "Only a
rule capping items to the plan can fix this"). The user's choice: a bigger plan with booked backups, then trails.

- **`Show.trails`**: the order airs once, never wrapping. When it is planned, the producer plans one `ad_break` of part
  "trails" for the time left before the closing (at least `TRAILS_MIN_S`, 40 s; at most `TRAILS_MAX_S`, 300 s, past
  which the closing airs early and the next show starts early, as any show's does), with `work["fill_to"]` = the
  show's end. A show needs a closing to have trails.
- **The player** fills it as it comes on (`continuity.trails_break`), to the show's end less what is left of the show
  after it (`Buffer.after_s`: the closing, by its real length once voiced): the programme card first ("Later on
  Channel 8"), then adverts two at a time with a card (a notice, the tides, a trail) between, joined into one segment
  like an ad break; a piece that would take it more than 15 s past its length is left out. A card in it is a cue
  `{"card": ...}` drawn as the gap's slide (`draw_notice`).
- **`schedule.TONIGHT`**: a show whose order depends on tonight's booking, asked as the show starts and again as each
  item is planned until the closing (Marina Row's side scenes: as many as the plan booked). Tonight's order must agree
  with the show's own up to where it has got to.
- **The shows**: Tideline (six sequences, three backups booked with the plan, a break after the third meeting), The
  Slipway (more messages and four studio bits booked with the rest, one of each kind, in place of the stock bits that
  made up a 4-0 win and folded the same paper boat every week), Marina Row (the plan's side scenes, no quiet moments).
  Tests: tests/test_trails.py, and each show's own.

## The sound of the place, built (2026-12-06)

Until 12-06 a report from the fish quay was a voice over the music bed and nothing else. `newsroom/ambience.py` gives
each location backdrop a loop: 13 of them (`ambience.PLACES`), each heard at several backdrops (`ambience.BACKDROPS`:
the harbour's at the fish quay, the slipway, the cannery...). A test asks that every non-studio location has one.

- **Made in code**, like the bed and the idents: Stable Audio is off air for its licence (2026-11-08). Shaped noise,
  struck partials (a halyard, glasses, a cup), synthesised birds (gull, blackbird, wood pigeon, curlew), cars passing.
  Talk is the one thing code could not fake (the pilot's buzz through vowels "doesn't really" sound like people,
  the user, 12-06): a room's talk is residents' vox pop lines from the cache, softened and in the room's reverb.
- **Seamless by construction**: every filter is one FFT over the whole loop (circular), every swell has a whole
  number of cycles in it, every event wraps round the end, so no crossfade. 40 s a loop; a fixed seed a place.
- **Approved by ear, then installed**: `--audition DIR` writes each alone and under real cached lines from that place
  at its proposed level; `--install DIR places` puts the approved WAVs (never a re-render: talk depends on the cache)
  into `assets/ambience/<loop>.ogg`, about 0.5 MB each, checked for length and seam after decoding.
- **On air**: `place_for(view)` picks the loop from what the frame shows: out on location or a documentary's place,
  the backdrop's; on the interview set, a drama scene's place or The Chamber's room. The studio (the wall's picture of
  a place too), idents, cards, films and the kill switch are dry. `Player.ambience`, called each frame after `view()`,
  plays it on a mixer channel of its own (two are reserved now: the voice and this) through a `Fader`: 1 s in, 0.6 s
  out, and a loop faded out keeps running silent, so coming back to the same place carries on mid-loop. Volume puts a
  loop its place's dB under a line (`PLACES[place][1]`, -14 for the pub to -24 for the church) from the file's
  measured level. Loops load on a thread at start (a decode at a cut would cost frames). The music bed is unchanged.
- `[broadcast] ambience = true`; `--no-ambience` for one run. The log says `ambience: <loop>` / `off` as it changes.

## The content bank, built (2026-11-07)

`newsroom/bank.py` keeps finished films made offline (the shelf: data/bank and its index) and airs them
with a rule for how soon one repeats; when each aired is the world's, so a scratch run's airings stay in
its copy. A `film` segment carries the soundtrack as its one line and the video in its work; the player's
film mode draws frames from an ffmpeg pipe straight onto the window (`film.py`, `scenes.present`). The
entertainment channel's Cartoon Time is its first user (`entertainment/cartoons.py` makes the films); the
advert and continuity pools and the overnight repeats could move onto it when they are next touched.
