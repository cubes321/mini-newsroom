# The schedules, and Channel 7's shows

Both channels' grids as they stand, then Channel 7's shows. The shows were agreed in a brainstorm on 2026-10-30:
the day had two long stretches of rolling news, 09:00 to 18:45 and 20:00 to 22:00 (apart from the 21:00
documentary), and seven shows went into them. Three other ideas, *The Kettle's On*, *Harbour Row* (now *Marina
Row*) and *Wexley Wits*, went to the entertainment channel instead (see `docs/ENGINE.md`).

Each show is a `schedule.Show`: a running order of item types, a cast, a set and a tone. A show costs
little when it reuses what exists. Most of the cost is in the things marked **new** below: an item
type, a set, a presenter (a look on a contact sheet, a voice by ear) or a source of facts.

## The schedules (as of 2026-11-16)

The code is the source of truth: `SCHEDULE` in `newsroom/schedule.py` for Channel 7 and in
`entertainment/__init__.py` for Channel 8, each a list of (start, show id) in which the last start at or before
the time wins, so a show runs until the next different id. `python -m newsroom.schedule` prints Channel 7's.
The station puts out one channel at a time: `entertainment.use()` swaps Channel 8's grid in for the night.

### Channel 7: around the clock

| Time | Show | Notes |
|---|---|---|
| 00:00 | Overnight | the test card and repeats; specials air here, and the desk keeps working |
| 06:00 | *Morning Tide* | breakfast on the sofa |
| 09:00 | News | |
| 10:00 | **Have Your Say** | Jonah Pike's news phone-in, an hour |
| 11:00 | News | |
| 13:00 | **Quayside** | business and the fish auction, half an hour |
| 13:30 | News | |
| 15:00 | **Out and About** | Meg Trethewey: travel, culture and food, 45 minutes |
| 15:45 | News | |
| 16:00 | **Rock Pool** | Poppy Tregenza and Gully, children's TV, 45 minutes |
| 16:45 | News | |
| 18:45 | *Full Time* | local sport, a quarter of an hour |
| 19:00 | *Coastwide* | the magazine |
| 20:00 | **The Inquiry** | Pat Holloway, investigations, half an hour |
| 20:30 | **The Panel** | Dana Ferris and three panellists, half an hour |
| 21:00 | News | the documentary airs at the first bumper |
| 22:00 | *The Last Ferry* | the late chat show |
| 23:00 | News | the late news |

Days that differ:

- **Council nights** (every other Thursday, `council.py`): **The Chamber** takes 20:00 to 21:00 instead of
  *The Inquiry* and *The Panel*.
- **Sundays**: the 21:00 documentary is **The Week in Port Wexley**; on 31 December it is **The Year**.
- **Bonfire Night**: *Coastwide*'s hour is a special on location, with the fireworks overhead from 19:30 to
  19:50 (`schedule.SPECIAL_NIGHTS`).
- **Christmas Eve, Christmas Day and Boxing Day**: a grid of their own (`christmas.py`).

Rolling news still fills about five hours of the day, and the breaks between shows keep the bulletins
coming.

### Channel 8 (WTV): evenings only

| Time | Show | Notes |
|---|---|---|
| 00:00 | Closedown | the test card and bumpers |
| 18:00 | *High Water* | the gameshow, half an hour |
| 18:30 | *The Slipway* | the teen magazine, half an hour |
| 19:00 | *The Kettle's On* | the teatime magazine, an hour |
| 20:00 | *Wexley Wits* | the quiz, 20 minutes |
| 20:20 | *Marina Row* | the soap, 20 minutes |
| 20:40 | *Tideline* or *The Coast Road* | 20 minutes: coastal wildlife, or Lorna Quayle's travelogue |
| 21:00 | The TV movie | an hour and a half: a film from the bank, with three ad breaks; after a short film, *The Late News* (Dana, borrowed from Channel 7) until 22:30 |
| 22:30 | *Open Mic at the Harbour Lights* | the stand-up, half an hour: Des comperes three locals and a visiting headliner |
| 23:00 | Closedown | "back tomorrow at six, with High Water" |

The 20:40 slot rotates (`schedule.ROTATIONS`, `travelogue.rotation`): whichever of the two aired less recently
goes on, and once a leg of *The Coast Road* is booked for the night it keeps the slot. So does the 21:00
(`movie_night.rotation`): the film fit to air that aired longest ago; with none, the closedown is at 21:00 (and Open Mic gives way to it too). Channel 8
has no special days. Its shows are described in `docs/ENGINE.md` ("Channel 8's evening") and their own docs.

## The shows

### Have Your Say (10:00, an hour): the news phone-in. BUILT 2026-10-30

Jonah Pike, a former local-radio DJ, moves from the *Morning Tide* sofa to the phone-in desk after
breakfast. Each hour has one question from the day's news ("Should the lorry ban stay once the slates
are fixed?"). Viewers ring in, and a studio guest, the official or person at the heart of the story,
answers. Between calls come the travel news and the bulletin headlines.

- **New:** a `call` item: a caller on the line (a voiced guest with a phone caption and a waveform
  instead of a face), Jonah replying, and sometimes the studio guest answering. Callers are residents,
  cast like vox-pop voices, and some ring back on later days with their memories.
- **Reuses:** the interview set, the guest memory, the tip-line (a viewer tip can become a caller).
- **Size:** medium.
- **Built** (`phonein.py`, the `call` item, `schedule.py`, `writers._PHONEIN`): from 08:30 the back office
  books the question (`[phonein]`, route `phonein`), the studio guest and where they stand, and four to
  six kinds of caller with different views; each call takes the next in turn, and someone who rang on an
  earlier day may ring again. If nothing is booked by 10:00, the day's most-covered story and an official
  stand in. A call (`CallScript`) casts its caller like a vox pop's passer-by and names the studio
  guest on their own lines; the caller is voiced through a telephone band (`tts.telephone`) and shown as a
  box with their name, where they're ringing from and their voice's waveform, while the guest stays at the
  phone-in desk all hour. A call files under the question's thread without moving it, and never opens one.
  Running order: Jonah's open, the guest on the question, two calls, then a quarter-hour loop of Dana's
  headlines from the news desk, calls, Jonah's travel (with the tides), a break, back to the guest with
  the callers' points, more calls; Jonah's close. Calls of about a minute, with the guest answering in
  most. A viewer tip can become a caller. The bumper uses the news arrangement until it has its own. The set is the phone-in desk
  (`studio_phonein`): Jonah and the guest behind it, the call board on the wall between them.

### Quayside (13:00, half an hour): business. BUILT 2026-10-30

The harbour and the port trade, local firms, shop openings and closings, jobs, high-street prices.
It leads on the morning's fish auction: what landed, what it fetched, up or down on last week.

- **New:** `quay.py`, the day's landings and auction prices worked out in code from the season, the
  weather and the boats out, so every show quotes the same figures (as `sport.py` does for the
  scores). The bulletins and *Coastwide*'s consumer slot can use them too.
- **New:** a presenter, a business reporter who knows the quay.
- **Reuses:** the consumer slot, interviews (a trader, the harbourmaster), field reports from the
  fish quay and the market.
- **Size:** medium (most of it in `quay.py`).

### Out and About (15:00, 45 minutes): travel, culture and food. BUILT 2026-10-30

Days out along the Greymouth coast, the town's culture (a gallery opening, the amateur dramatics, a
music night, the library's talks) and food (a café or restaurant visited and reviewed, a recipe from a
local kitchen, what's in season on the market). Mostly out on location, which suits the country
backdrops.

- **New:** a presenter, out and about.
- **New:** a `review` item: a visit to a place to eat or a show, with a verdict out of five that the
  world remembers, so the place can be revisited or the owner can answer back.
- **Reuses:** features, vox pops, the country and town backdrops.
- **Size:** small to medium.
- **Built** (`outabout.py`, the `review` item, `schedule.py`, `writers._OUTABOUT`): Meg Trethewey (`travel`),
  late 40s, twenty years a ranger on the Greymouth coast path (person A of three, chosen on a contact
  sheet), presents the whole show on location: no studio and nobody to hand back to. Her pieces to camera
  are field reports (the open, her walk for the weekend with the tides, what's on, the close); features
  have a local showing her round; a review (`ReviewScript`) visits a place to eat or a show and gives it
  stars out of five, with the owner, cook or a player speaking for it, and the stars go up on a card as
  she gives them. A review is indoors where the place is, by its kind (`outabout.INTERIORS`): a café in
  the tea room (`tea_room`), a pub or a restaurant in a pub dining room (`dining_room`, not the darts pub), a
  play or a concert in the village hall (`village_hall`); anything else at the writer's pick. One a lap, four or five an afternoon. The town keeps every review (`World.reviews`): a place rests a fortnight before it is
  reviewed again, an older one may be revisited, and on Coastwide an owner reviewed in the last week may
  answer back. The show is light but not the news: no big running story, no threads, and breaking news
  never sends Meg. Her voice is provisional (af_river, British); the bumper uses the news arrangement.

### Rock Pool (16:00, 45 minutes): children's TV. BUILT 2026-10-30

A presenter and Gully, a herring-gull puppet with opinions. A "make" in the studio, story time (Hugh
Tremayne reads a town legend), viewers' drawings and letters, an animal visitor (the lifeboat's cat, a
farm's lambs), a song now and then.

- **New:** a presenter, Gully's sprite (a puppet on the presenter's arm, with a beak that moves when
  he talks) and Gully's voice, a children's set, and a children's tone for the writers (short
  sentences, kind, nothing frightening, even about the news).
- **Reuses:** features, the historian, the guest memory.
- **Size:** large (mostly art and voice).
- **Built** (`schedule.py`, `writers._ROCKPOOL`, `sprites.draw_gully`, the `studio_kids` set): Poppy Tregenza
  (`kids`), late 20s, six years teaching Year Two at Saltby primary, copper bunches and dungarees, voiced
  by af_bella; and Gully (`gully`), a herring-gull puppet on her arm, drawn in code with a crown, a grey
  back, an orange-ringed eye and a lower beak that drops as he talks, and voiced by `bm_fable@puppet`:
  Fable spoken slower and raised a third (`tts.PUPPET`), so he sounds like nobody else and no guest
  loses Fable. All three were chosen on a contact sheet and by ear. In the studio throughout, on a set
  painted in code until it has art: the open, the make, an animal visitor, letters and drawings (first
  names and ages only), story time with Hugh in the visitor's seat, a guest with a job children love,
  and Gully's poem (a spoken verse stands in for a song). No ad breaks (the advert pool is pubs and
  garages), no news, no threads, no grown-up guests booked back for their loose ends. The loop is long
  so story time comes round about three times. The bumper uses the news arrangement.

### The Inquiry (20:00, half an hour): investigations. BUILT 2026-10-30

Pat Holloway, a former consumer champion who never lets a vague answer go, takes one story in depth:
a story at its peak, or one that has gone quiet with questions still open. Miles's film, the
documents (the archive and the thread's beats), a studio interview that pushes back, and what still
isn't answered. The one serious show in an evening of light ones.

- **Reuses:** the special-report writer (an outline, then sections) and the record of a story so far,
  with a hard studio interview added. The editor picks the subject from the threads.
- **New:** a "not answered" close, and the interview's pushing tone.
- **Size:** small.
- **Built** (`inquiry.py`, `schedule.py`, `writers._INQUIRY`): from 18:30 the back office picks the
  story (`[inquiry]`, route `inquiry`), its angle, two to four questions and the guest; if nothing is
  chosen by 20:00 the most-covered story at its peak stands in. Every item gets the brief, the record
  and what the earlier items established. Running order: Pat's open to camera, Miles's film (someone
  it affected, not the guest), the guest part one (one or two questions), a break, the paper trail, a
  vox pop, the guest part two, the other side, and Pat's close on what still isn't answered. The
  bumper uses the news arrangement until it has its own (by ear).

### The Panel (20:30, half an hour): the debate. BUILT 2026-10-30

Dana Ferris chairs three panellists, from the town's officials, worthies and residents, on four
questions from the week's news (three until 2026-10-31, when the half hour ran out at eleven minutes),
with a question from the public. The panellists keep
their positions from show to show, as the public figures do now.

- **New:** a `panel` item: a chair and three guests in one discussion, and a set with four chairs.
  The interview set seats two or three today.
- **Reuses:** the public figures' positions, the guest memory, the vox pop for questions from the
  public.
- **Size:** medium.

### The Chamber (council nights, 20:00 to 21:00): the council, live. BUILT 2026-11-01

The town's stories already head for "Monday's council". On a council night the meeting itself is on
air: Dana in the press seats, Helen Strand in the chair, Miles in the public gallery. Items come from
the threads that are due at council, members of the public speak, councillors argue, and the votes
settle the stories. The story desk takes each result as the thread's next development, so threads
reach an end instead of waiting at the council door.

- **New:** a council calendar (meeting nights, and threads tied to the next meeting), a `vote` result
  the desk applies, and a show that takes over the evening slot on those nights (as the documentary
  and breaking news already take over the news).
- **Reuses:** the council chamber backdrop, the officials and their positions, the desk.
- **Size:** large, and the most distinctive.
- **Built** (`council.py`, `chamber.py`, `schedule.py`, `writers._CHAMBER`): full council meets every other
  Thursday from 5 November 2026 (`[chamber] first_meeting`, `every_days`), and on those nights The Chamber
  has 20:00 to 21:00 instead of The Inquiry and The Panel, which are not booked. The desk, the editors and
  the writers are told the next two meetings, so council business heads for nights that exist. Helen
  Strand chairs, with the casting vote (against, by convention); six councillors sit with her, each for a
  ward and with a leaning: Gerald Thorne (Harbour, the budget committee; the desk had made him up),
  Alan Penhaligon (the Salting), Colin Tregarthen (Quay), Sandra Okoye (Harrow Street), Lucy Hammond
  (Cannery) and Tom Nancarrow (Saltby). They are officials with their own line in the briefings; their
  voices come from the guest pools until chosen by ear. From 18:30 the back office (`[chamber]`, route
  `chamber`) books four motions from the stories due at council, the mover, every councillor's vote and
  why, what follows if carried or lost, and a member of the public for each; the result is counted in code.
  Until its vote the desk leaves an agenda story alone. Each debate is an interview with `PanelScript`
  written towards its booked vote: Helen calls it, the mover and two or three others speak, Helen reads the
  result; when it is filed, the story takes the vote as its status and what follows as its NEXT, and a
  carried motion starts it resolving. On the council chamber backdrop: the mayor small in her chair at the
  back, three councillors at the horseshoe. Running order (since 2026-12-04, when the 12-03 hour had its four
  debates done by 20:13 and a loop for the other 43 minutes): Dana's open, the mayor's announcements, a
  question from the public, then each motion in two halves (`{m1a}`: moved, seconded and one reply against, the
  three named by `chamber.speakers`, no vote and no story filed, kept for the second; `{m1}`: the other three councillors,
  answers and the mover's reply, written after the first
  (`schedule.Item.after`), ending as Helen calls a recorded vote), the recorded vote read by Helen in code
  (`{d1}`, `chamber.division_script`, no model), and Miles in the corridor with the mover or someone who
  lost (`{l1}`, `chamber.corridor_for`: nobody caught twice while another will do); Dana's recap after the
  second, ad breaks after the first and third. One or two motions
  carry an amendment, booked with its own mover and votes and counted in code (`chamber._amendment`): moved
  and taken on a show of hands as the first step of the second half's numbered running order, before the
  motion "as amended" or not; the motion's own wording, votes and next steps never change. A half that
  strays (`chamber.half_faults`: a waiting councillor in the first half, no amendment taken, a first-half
  speech said again) is asked once more; an amendment still missing is moved and taken in code
  (`mend_amendment`), and a put that reads the roll or the result is put again in code (`mend_put`). Helen's own name or title in
  her lines ("Thank you, Helen.") is taken out in code (`mend_chair`), and a lectern speech under her name
  ("my name is ...") is asked again. Dana's links have Bertram Ladner beside her on the press bench
  (`pundit`, from 2026-12-04): the town clerk for thirty-two years, retired in 2021, dry and exact about
  procedure and fair to people, who never says how he would have voted. His look (A of three), his seat
  (`chamber_press` "guest", the press chair along from Dana) and his voice (`bm_ladner`, a DramaBox design, A
  of three) were chosen by the user that day. All of it airs before
  the close (`whole_order`). Then a loop of public question time, councillors' questions, reports to note,
  petitions, Miles in the gallery and Dana and Bertram's links, and Dana's close. The loop's links never
  recap the votes (2026-12-04: four of five did): the item just heard (`{last}`), who had a good night, a
  piece of procedure in turn (`{rule}`, `chamber.RULES`), and a memory from Bertram's years as clerk. Dana's
  links, and her handover to Miles, come from the press seats (`chamber_press`), a press bench at the
  side of the chamber. A failed booking gets a stand-in agenda (reports
  noted). For a test run on any night: `NEWSROOM_COUNCIL_NIGHT=1`.
- **Council promises** (`promises.py`, 2026-11-09): what a carried motion says will follow is kept as a
  promise with the day it falls due, read from its own words or else the next full council. The story
  desk sees the open ones on the threads it is planning, the overdue ones marked, and gives the verdict
  (kept or broken) when a next step settles one, standing once that step's day has passed (`pending` until
  then, `promises.ripen`; from 2026-12-04, after p007 was kept at 01:22 for a letter going out that day); The Chamber's booking and its hour are told what the
  council still owes; SEVENTEXT page 175 is COUNCIL WATCH. `python -m newsroom.promises` prints them.

### The Week in Port Wexley (Sundays, 21:00) and The Year (31 December). BUILT 2026-11-09

On a Sunday the documentary slot is the week in review, with Miles looking back from where the stories
happened; on New Year's Eve it is the year, with Hugh. Both are documentaries in every way but one: the
research is not a model's reading of the archive but notes put together in code from the **annals**.

- **The annals** (`annals.py`, `data/annals/`): the morning after each day the worker writes its page, with
  no model call: the day's stories (the most covered first, with their headlines, where each stood and
  what was due next), the weather, the sport, the auction, full council's votes and promises, the quiz,
  and up to three **keepsakes**, one line of the day's own audio copied to `data/annals/clips`. A page is
  about 5 kB and a keepsake about a megabyte. Nothing deletes them, and clearing the cache
  (`[cache] keep_days`) never touches them: that is what lets a review play a clip from months ago.
- **The review** (`review.py`): the notes are the main stories' first headline of the span and where each
  stood at the end (the timeline), the scores and votes (the details), what each has due next (to end on),
  and the keepsakes as archive clips. The producer plans a section a story and a lighter one for the rest;
  the section writers are told nothing new happens in a look back.
- A week needs three days on the page, a year fourteen, or the slot has an ordinary documentary.
  `[documentary] week_review` / `year_review` switch them off.
- To try one: `uv run python tools/review_trial.py` makes a real one on a copy of the town, without the
  station (about six minutes and a few pence), and leaves its script, its notes and one audio file in
  `data/review-trial/`; `--notes` prints only the notes, with no model. On the station,
  `python -m newsroom --scratch --review week` books one at the first idle moment.
- The first trial (2026-11-09) told a row that had only been announced as rowed, so the notes mark each
  story's next step "STILL TO COME (has NOT happened)" and the prompts say that reported is not happened.

### Town talk (`talk.py`, 2026-11-09)

The other channel shares the town, so for two days after a Wexley Wits has aired the writers' briefing
carries its result as talk: a passing mention on the sofa or from a caller, never a headline. The story
desk doesn't see it.

## New pieces, shared

| Piece | Used by |
|---|---|
| A `call` item (a voice on the phone) | *Have Your Say*; later *The Last Ferry* |
| A `panel` item and a four-chair set | *The Panel*; *The Chamber*'s debates |
| `quay.py`, the day's landings and prices | *Quayside*, the bulletins, *Coastwide* |
| A `review` item the world remembers | *Out and About*; *Coastwide* |
| A show that takes over a slot on some days | *The Chamber*; later weekend sport |
| New presenters (a look, a voice by ear) | *Quayside*, *Out and About*, *Rock Pool* (and Gully) |

## Build order

1. **The Inquiry**: built 2026-10-30.
2. **Quayside**: built 2026-10-30, with Howard Lanyon.
3. **The Panel**: built 2026-10-30.
4. **Have Your Say**: built 2026-10-30, with the call item.
5. **Out and About**: built 2026-10-30, with Meg Trethewey and the review item.
6. **The Chamber**: built 2026-11-01, with the council calendar, six councillors and booked votes.
7. **Rock Pool**: built 2026-10-30, with Poppy and Gully. The Chamber waits a night or two after it.

New presenters' voices wait until they can be chosen by ear; a show can be built and tested with a
provisional voice, as Tamsin's was.
