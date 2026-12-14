# To do

Roughly in the order we expect to tackle them. Done items move to the
bottom with the date.

## Art

- [x] Voices by ear for Howard Lanyon, Tamsin Jago, Meg Trethewey, the six councillors and Helen Strand (2026-11-01):
  DramaBox designs (`bf_jago`, `bm_lanyon`, `bf_trethewey`, `council.VOICES`), cloned live by Pocket, each with a
  Kokoro stand-in in voices.toml (`tts.kokoro_voice`). Qwen3-TTS VoiceDesign was tried first and every "West
  Country" voice came out American (Pocket keeps whatever accent its reference has); Kokoro blends of its eight
  British voices were British but all one family. Listening pages: data/voice-samples/council-presenters/.
- [x] **The local guests recast with DramaBox** (2026-11-01). The 13 Qwen clips had made every "local" guest American
  since Pocket went live (2026-10-30). Now 24 DramaBox voices, four per gender and age (the 13 under their old keys,
  11 new: Wenna, Tamara, Jenifer, Elowen, Morwen, Jowan, Kit, Hedley, Ross, Jory, Bernard), all kept by ear. A new
  guest is cast by gender, age and name (`world.guest_pool`); a town saved before is spread once (`GUEST_CAST`,
  `_recast_guests`): 473 of the real town's 528 moved, nobody changed gender, and bf_isabella's nine residents
  left the announcer's voice. Listening page: data/voice-samples/guests-dramabox/.
- [x] Visitors' voices (2026-11-07): twelve of Kokoro's American voices no presenter has, rendered on the CPU as
  `<key>.a.wav` (`af_us_*`, `am_us_*`) and cloned by Pocket; visitors are cast from them by gender and age
  (`world.visitor_pool`), and the 121 in town moved once (`_recast_visitors`). Chosen by ear on
  data/voice-samples/visitors/. Was: someone "from away" still spoke Kokoro's American voices with no clip.
  DramaBox could design a few `.a.wav` visitors the same way, if they should sound less like Kokoro.
- [x] The new shows' own bumper arrangements (Quayside, The Inquiry, The Panel, Have Your Say, Out and About
  and Rock Pool use the news one). Music chosen by ear 2026-11-04 (`jingle.SHOW_STYLE`: Quayside ticker, Have
  Your Say bright, Out and About folk, Rock Pool toy, The Panel synth, The Chamber organ, The Inquiry cello in
  the minor) and their stems written; each show has its own line in `assets.IDENTS`. The voiced
  bumpers were baked the same night (the voices are on the CPU) and approved by ear.
- [x] Art for Rock Pool's set (`studio_kids`), 2026-11-01 (701e449): ComfyUI art, a sea-green wall with painted
  waves and bunting, a rock pool with a crab and a starfish, a craft table. Gully stays code-drawn
  (`sprites.draw_gully`), like every character.
- [x] Interiors for Out and About's reviews: a tea room, a dining room and a village hall (b4e6d29, 2026-11-02).
- [x] A phone-in desk for Have Your Say (`studio_phonein`, b4e6d29, 2026-11-02). The caller box is still drawn in code.
- [x] Art for The Panel's set (`studio_panel`), 2026-11-01 (701e449): ComfyUI art, a long desk with four places,
  a wide screen and the channel 7 ident; its marks moved up three pixels to sit at the desk.
- [x] A fish quay backdrop for Quayside, 2026-11-01 (e977fc2): boxes on ice, the auctioneer's chalk board, the
  fish vans (`fish_quay`). Quayside's field report is always there, unless breaking news sends Miles out.
- [ ] Station audio follow-ups. Done 2026-11-07: the mixer runs at 44.1 kHz stereo (assets.MUSIC_SR; SDL converts
  each 24 kHz voice on load), stems and bumpers are baked stereo at 44.1 kHz; the fifteen re-rendered stems were
  chosen by ear against the old ones the same day (8851775). Done 2026-11-08 (c5dddca): the bed is rendered in
  code (`jingle.bed`, the vibes take, chosen by ear), and no Stable Audio take is on air. Left: a bed per show.
  Was: a 44.1 kHz stereo mixer (everything plays at 24 kHz mono, so
  the music stems are exported that way; Kokoro would need resampling on load); a bed per show
  (the bed is loaded once at start).
  Done 2026-11-15: six idents that had been baked on a borrowed arrangement were heard by the user and kept as
  they are (data/voice-samples/idents-2026-11-15), so the borrowed arrangement is each one's own:
  `bumper_kettle.wav` and `bumper_tideline.wav` (Out and About's folk), `bumper_marina.wav` (The Inquiry's
  cello), `bumper_coastroad.wav` (Rock Pool's toy), `bumper_closedown_kettle.wav` (Channel 8's goodnight with its
  new words, on the gameshow arrangement), `bumper_tales.wav` (Hugh's Christmas Tales, on The Last Ferry's).
  Deleted the same day at the user's say: `bumper_cartoons.wav`, a leftover that said "channel seven" (Cartoon
  Time uses the tracked `bumper_cartoons_8.wav`), and PROJECT_REVIEW.md, whose findings were fixed 2026-11-03.
- [x] Parallax: built, and on by default since 2026-11-15 (the user; the end of this item). Parked
  2026-10-27: true parallax needs the camera to move, and every backdrop is
  exactly screen-sized, so each exterior (24 days, 14 nights) would have to be redrawn wider in
  ComfyUI with its far layer painted separately: several sessions of art. The cheap version, about an
  evening and no ComfyUI: drifting skies. Lift the sky out of each picture by colour, rebuild it as
  an endless strip with the same gradient and clouds, and let the clouds drift behind the buildings.
  It wouldn't reach the studio sets; check hazy horizons by eye; show before/after first.
  Drifting skies built 2026-10-29 on branch `drifting-skies` (`skies.py`): every exterior, day and
  night art, graded for dusk and weather; the wind hurries the clouds. Approved and merged
  2026-10-30. Finding a sky takes about 50 ms
  the first time a backdrop is drawn; if that shows as a hitch on air, warm them at start-up.
  True parallax (a moving camera over wider art) is still parked. A cheaper route was trialled on 2026-11-03
  on the harbour, Main Street and the fish quay (a foot row per pixel, a gentle drift drawn at window size;
  clips in E:\recordings\parallax-trial) and the user asked for it to be planned: `docs/PARALLAX.md`
  (triage the 24 exteriors by depth, the engine behind `[broadcast] parallax`, a pilot evening, then the art).
  Triage done (12 chosen) and the engine built the same day (`newsroom/parallax.py`, off by default).
  Done since, all on 2026-11-03, each layer set approved before it was committed: the pilot run and the harbour
  and fish quay layers (4047212); the rest of the day set (678c4fb, 5bfe8ed, 80ecf2f, 585ed4e; the park was
  dropped); night plates for the six backdrops with night art of their own (80f87f8); and a ration of about
  one field item in three (`parallax.ONE_IN`, 7225b35). The 2026-11-06 night ran with `--parallax` (recorded
  2026-11-07: frame p99 of 1 to 3 ms; the log has no line for it). Decided 2026-11-15 (the user): on by
  default, `[broadcast] parallax = true` in config.toml. Watch the first night on it: the harbour and the fish
  quay on air, and the frame times in STATS. The moving camera over wider art stays parked.
- [ ] More guest costumes in `sprites.COSTUMES` as new roles turn up. 2026-11-07: 95 of the town's roles matched none;
  volunteers, makers and menders, darts players, choirs and bell ringers, a cyclist, and new words for the rest
  left 12, all plain residents (approved on a sheet). Check a new word against every cast role first: an early
  group's word takes a role from a later one ("clock" took a novelist, "writer" a singer-songwriter). (the first match on a role word
  wins). On 2026-10-28 every role the town had cast matched one. 2026-11-13 (0c34833, approved on a before/after
  sheet): a word inside another word dressed people wrongly ("porter" in supPORTERs made the Supporters' Club
  chairs dockers, "fire" put the bonfire's stewards and a firewood seller in the brigade's uniform); fixed, with
  sellers, a regatta winner, the ukulele and banjo, and a child (cast young, but still drawn grown-up size: a
  smaller figure would need a new `Look` field). Ten guests changed, nobody else. Left: plain residents.
  2026-12-07 (approved on a before/after sheet, data/contact-sheets/2026-12-07-guest-costumes.png): eight new looks
  (pharmacist and optician, florist, beekeeper, gym and yoga, tea dance host, caretaker and launderette, clock and
  bell keepers and churchwardens, outfitter), more words for the old ones, and a short word before a comma now
  matches ("vet, Greenhill Road" had none). 52 of 1,916 changed. Caught on the way: "ices" in "Voices", "clock
  keeper" in an author's book title, "survey" on a bird counter, "honey" on a customer, "merchant" pulling the
  fish merchant off the quay (now last, with "seller").
- [ ] **Graphics made live by ComfyUI** (the user's idea, 2026-11-03; brainstormed 2026-11-04; built 2026-11-06
  in shadow mode, see the end of this item). Decided: **shadow mode first**: the back office makes the pictures
  for a few nights but nothing shows them, and each night's go on a contact sheet to judge how they would fit.
  Then decide where they show (and whether Phase 0, a library approved by the user, comes first).
  - The GPU is free during a run: the voices are on the CPU (`[tts] device = "cpu"`); on the 11-04 night
    the card sat at 1.4 of 16 GB. Qwen-Image-Edit int8 needs ~12 GB, ~6 s a picture warm.
  - The writer names the picture: an optional `picture` line in the script (what to show, no text in it).
    A picture worker beside the station sends it to ComfyUI's HTTP API; items are planned ~10 min ahead.
  - Never waits: if a picture isn't ready, or ComfyUI isn't up, the slot shows what it shows now.
  - Reused by story id, and Rock Pool's by name (Biscuit the cat is always the same Biscuit): a few dozen
    new pictures a day, not hundreds.
  - In the backdrops' pixel-art style, downscaled to the canvas and its palette.
  - Polite on the GPU: check free memory first, stand aside when an art session has ComfyUI busy,
    `/free` when idle, a switch in config.
  - Candidates, most value first: Rock Pool (the animal visitor, the make, children's drawings in crayon,
    story time); the news wall screen (`WALL_SCREEN`) and the sofa handover box (`SOFA_INSET`), one per
    story; Coastwide and Out and About cutaways; sepia "archive photographs" for documentaries and The
    Inquiry; product shots for adverts. Never real people, brands or readable text; the user to decide
    whether serious stories (fires, accidents) get pictures at all.
  - **Built 2026-11-06 in shadow mode** (13b3d91, `newsroom/pictures.py`; off unless `--pictures`): a news story
    (by its thread) or a light-show piece (by its headline) gets a picture at most once a day, from a visual
    brief written by one Haiku call, not named by the writer; nothing shows them. `--sheet DATE` makes the
    night's contact sheets (data/pictures).
  - Two nights so far: 2026-11-06 (204 pictures, about 4 in 5 fit; six faults fixed in d98cf58) and 2026-11-07
    (89; a fault in about 1 in 10, and many near-identical ones from reworded headlines). f10fae4 (2026-11-08)
    turns away a reworded headline's second picture: unchecked, since no night has run with `--pictures` since
    ("again; no new picture" in the log; the 2026-11-14 night's launcher didn't pass it).
  - Decided 2026-11-15 (the user): they stay in shadow, shown nowhere, and the nights make them again:
    data/night_channel7.ps1 starts ComfyUI if it isn't up and passes `--pictures`, on `qwen_image_cfg` (the model
    picked by eye on 2026-11-06). Where they show is decided after the launch, from the sheets.
  - Left: the first night's sheet (`python -m newsroom.pictures --sheet DATE`), and "again; no new picture" in
    the log; whether serious stories ever get one. Open faults (recorded
    2026-11-08): lettering and faces still slip through now and then; the daily cap counts calendar days, so a
    night's morning uses up the next evening's; once pictures show, a reworded item will need the earlier
    picture's file.

## Content

- [x] **Wexley Wits, built 2026-11-07**: the entertainment channel's first show, in a new `entertainment/`
  package (`--channel entertainment`; docs/ENGINE.md). 20:00 to 20:20 (half an hour until the seven-round run showed 14 minutes of quiz): two darts pubs' regulars, Clive
  Ashdown asking, four rounds of six (general, Port Wexley, the week's news, pot luck) booked in one back-office call
  on The Chamber's route, every answer drawn on pub strength and the score kept in `entertainment/quiz.py`;
  each round's brief carries its result. The engine takes another channel's shows through registries
  (`writers.SHOW_SYSTEMS` and the hooks beside it, `workers.IDLE_JOBS`, `scenes.SHOW_SETS`, `player.SEATS`).
  Scratch run the same day: every score Clive read matched the booking; four-question rounds came in at
  70-85 s and chats filled the rest of the half hour, so there are now four rounds of six, a word between
  questions, and six chat angles for whatever time is left.
- [x] **Channel 8** (the user named it 2026-11-13; both channels are WTV's, Wexley Television's). `newsroom/channel.py`
  holds the channel on air (its number, its name written and said, its wordmark), read by the logo, the test card,
  the announcer and the programme card; `entertainment.use()` puts Channel 8 on. The same roundel and harbour with
  an 8 of two rings, eight stripes, an 8 bug; Channel 7's idents are the same frame for frame. Channel 8's
  continuity has its own folder (data/continuity/channel8), so it never says "This is Channel 7".
- [x] **Wexley Wits' set** (`studio_quiz`, seed 202, approved 2026-11-13 in a side session): Clive's lectern, the
  home pair's blue table and the away pair's gold one, a scoreboard ringed with bulbs, a dartboard; marks 3 px
  below each top. **Its ident**: the gameshow arrangement of Beacon (Rhodes, clavinet, funk bass, claps, a quiz
  bell), picked over honkytonk on data/voice-samples/wits-ident; it is Channel 8's ident and closedown music too.
- [x] **The rest of the evening** (the user, 2026-11-13: its own closedown): after Wits the announcer's goodnight
  once ("From all of us at WTV, goodnight") and the test card until seven ("PROGRAMMES RESUME AT 19:00 · A WTV
  SERVICE"), with no repeats and no SEVENTEXT (Channel 7's). New shows take hours from it as they come.
- [ ] **Channel 8's evening, 18:00 to 23:30** (planned with the user 2026-11-13; docs/ENGINE.md "Channel 8's evening"),
  in this order:
  - **Marina Row**, the soap, 20:20 to 20:40 (after Wits, so The Kettle's On keeps its hour): a television street,
    not the real Harbour Row; head-and-shoulders figures first. The bible is agreed (docs/MARINA_ROW.md: the
    Kernicks, the Lockwoods and Sal at The Mermaid, six resident actors, three opening storylines). Looks and voices
    chosen 2026-11-13 (`entertainment/marina_row.py`: data/contact-sheets/2026-11-13-marina-row-cast.png, the
    DramaBox voices on data/voice-samples/marina-row), and its four sets (`marina_kitchen`, `marina_mermaid`,
    `marina_loft`, `marina_row`: data/contact-sheets/2026-11-13-marina-row-sets.png, registered at run time by
    `marina_row.register_sets`, never offered to Channel 7's writers). **The engine, built 2026-11-13**
    (`entertainment/soap.py`, docs/MARINA_ROW.md "How it airs"): Sonnet plans each episode (six scenes, five or six
    spare side scenes, the cliffhanger's question and closing line) and every six aired episodes an arc; Haiku writes
    the scenes, each character speaking as themselves. Two scratch runs: model off (the stand-in) and model on
    ("The Small Print": every scene by the model, the cliffhanger word for word at 20:38, no character in the town,
    no headline leaked; 3 Sonnet and 18 Haiku calls). Fixed on the way: the soap started early when Wits ran short
    and wore Wits' captions (the view now takes "bare" from what's playing); spare minutes were all adverts (now
    side scenes, three to a break, then quiet moments in turn); three side scenes made the same topical joke and one
    named a real pub (prompt rules). Also fixed: Channel 8's scenes could air in Channel 7's overnight repeats (an
    unknown show passed as the news). Done 2026-11-15: the ident, the announcer over The
    Inquiry's cello, kept by ear (`bumper_marina.wav`). Left: end credits; Sonnet for the scenes too (compare
    with `--route interview=claude_sonnet`); the actors' looks on Channel 7 nights. Done 2026-11-14: Wits' and The Kettle's On's headlines no longer reach Channel 7's "Recent
    headlines" (`writers._apply_to_world` records a headline only while Channel 7 is on air).
    First evening on air with the model, 2026-11-14 from 18:15, on a copy of the town (`data/creative-trial/air`;
    the real town holds no aired episode): the creative editor sent the arc back once, passed the episode and
    marked it fair (recorded that night). Fixed after it: an arc's turning point is asked for short and cut at a
    word (0f28f04, 86e582c); an aired episode is stamped on the episode itself (1a5e063). Done 2026-11-16,
    from the editor's remarks at the offline rehearsal the same day: `soap.tidy` mends a scene before the check
    (a "Queenie: ..." name in front of a line goes, and takes the line if it names someone else; directions in
    brackets, "Sal reads the last clause twice" and "Sliding it back under the teapot" are dropped; a speaker
    calling themselves by name loses the name), replayed over the 47 logged scenes: 5 changed, none for the worse;
    the writers are told the Kernicks' ties (`Series.ties`: Davey calls Queenie "Mum"), and a scene ends on a line
    or a look, never an action, since only what is said reaches the screen (the planner and each scene's brief).
    The prompt rules are not yet seen with the model.
    Its "scene" item is the drama engine for the TV movie, the sitcom and the anthology.
  - **Factual**, 20:40 to 21:00 (planned with the user 2026-11-14, docs/FACTUAL.md):
    - Two series alternate by Channel 8 night: *Tideline* (working title), coastal wildlife presented by a new
      naturalist, the reserve's retired warden; and a town celebrity's travelogue, six legs round the coast.
    - Both are canon, not fiction.
    - The animals are drawn in code. The bestiary was built and approved the same day (`entertainment/creatures.py`,
      data/contact-sheets/2026-11-14-tideline-bestiary.png): ten creatures, close-ups in the hide at 4× with the
      place soft, wides at 2×.
    - The naturalist was chosen the same day: Rowan Polglase, the reserve's retired warden (`LOOKS["naturalist"]`,
      look A with binoculars; voice `bm_polglase`, B of three by ear).
    - The winter's seasonal list was approved the same day (`entertainment/seasons.py`), with four pieces of new
      canon: the Salting reserve, the seal colony below the light, the starling roost, and the heronry in Wexley Woods.
    - **Tideline built 2026-11-14** (`entertainment/wildlife.py`; docs/FACTUAL.md "How it's built"):
      - 20:40 to 21:00, alternating with The Coast Road since the same day; the closedown moves to 21:00.
      - One lead sight a night is chosen in code (rests, rarities), and its number is drawn in code. The plan in the
        back office has five sequences and three residents, with a stand-in.
      - Filmed by day in the hide view, through two new hooks: `player.VIEW_HOOKS` and `scenes.SCENES["hide"]`.
      - The wildlife log is stamped as the number airs (`player.AIRED_HOOKS`), and `talk.wildlife` gives Channel 7
        the town talk.
    - Three scratch runs.
      - Model off: clean, with every item on location and in the hide.
      - First model-on run: the plan worked, but the number and the egret facts came in nearly every item, there was
        a "Good evening", and four sequences left the slot half filler. Fixed: the facts are in the first sequence
        only, every item sees all that was said, daytime words are enforced in code, and there are five sequences.
      - Second model-on run, from 20:38: Tideline ran 20:41 to 20:59.
        - The planned part filled 14½ minutes, with three notebook moments.
        - The facts were said once, and each item opened its own way.
        - The live writer gave a counter a husband, and the close gave the clock time: rules added against both,
          not yet tried with the model (nor the planner's memory of earlier episodes).
        - Both runs' first plans failed on the close's length: the limits are now 600 characters.
      - The same egret night came up in both, since the scratch towns were the same: other sights have only been
        tried in the tests.
    - First evening on air with the model, 2026-11-14, on a copy of the town (`data/creative-trial/air`; the real
      town's wildlife log has no entry): the creative editor passed the plan and marked the programme fair
      (recorded that night). Done 2026-11-16, from the editor's remarks at the offline rehearsal the same day, not
      yet seen with the model: the opening gave "six little egrets" before the booked eight and named the pool "the
      Grey estuary", and a resident said 276 against Rowan's 280. The opening is told to give no count and to call
      the place by its own name only (the rules too: no new names for a pool, an estuary or a beach), and a meeting
      on the lead sight is given the booked number, to agree with if it comes up.
    - Left:
      - (done 2026-11-15: the ident, on Out and About's folk arrangement, kept by ear, `bumper_tideline.wav`);
      - a better egret and seal;
      - spring's list and creatures (redshank, avocets, the heronry) before March;
      - (done 2026-11-14: the travelogue, below.) Its host was chosen 2026-11-14: Lorna Quayle, with look A (a
        yellow raincoat) and her own voice `bf_quayle` (C of three), in `entertainment/travelogue.py`.
    - **The Coast Road built 2026-11-14** (`entertainment/travelogue.py`; docs/FACTUAL.md "How it's built (The Coast
      Road)"):
      - Lorna stays a resident; making her a presenter would have deleted her record.
      - The route is planned ahead and saved (`--plan`): "Six Slow Ways and a Tin of Parkin" is in data/travelogue.
        Approved by the user as saved on 2026-11-15, from its six legs and their stops; no leg has aired in the
        real town yet.
      - It alternates with Tideline through `schedule.ROTATIONS`.
      - One scratch run: leg 1 aired cleanly. Fixed after it: the biscuit story in every item, and the day's auction
        figures (untried).
      - Done 2026-11-15: the ident, on Rock Pool's toy arrangement, kept by ear (`bumper_coastroad.wav`).
      - Done 2026-11-16: the finished series as one town-talk entry (`talk.coast_road`: once every leg of a host's
        route has aired, for two days after the last), and the rule against new history names family outright,
        after the first run gave Stan Tully a sister he never had ("a cot for my sister's first"; not yet seen with
        the model).
      - Left: her look on Channel 7 (only her voice follows her there); the route map; a new host when the six legs
        are done.
  - **High Water**, the gameshow, 18:00 (planned and its rules approved 2026-11-19; docs/ENGINE.md "High Water"):
    two residents climb the harbour steps against the tide, Des Kneebone hosting, prizes from the town's advertisers.
    In order: the game engine and its tests; the booking, items and checks, rehearsed offline; the gauge, Des's look,
    the set, his voice and the ident (each approved); the town talk and a scratch Channel 8 run.
  - **Comedy**, 22:30 to 23:00 (from 22:00 until the movie's hour became an hour and a half, 2026-11-23): a stand-up night, then a comedy panel game; a sketch show with recurring sketches
    next; the sitcom after the soap and the TV movie. **The stand-up built 2026-12-14**: *Open Mic at the Harbour
    Lights* (`entertainment/openmic.py`, docs/ENGINE.md "Open Mic"), Des comperes three locals and a visiting
    headliner; the closedown at 23:00. Open: the laughs by ear (twelve made 2026-12-14 in `assets/laughs/`; delete
    any that don't sound right and run `python -m entertainment.openmic laughs` again); the set's art and the ident's music; its first real night.
  - **Late-night drama**, 23:00 to 23:30: an anthology of self-contained tales first; series later.
  - **The 2026-12-14 proposals, parked** (docs/CHANNEL8_PROPOSALS.md): the user chose the stand-up night at 22:30
    and seasonal Marina Row episodes, and to look at the rest again **after a few more Channel 8 nights**, once the
    five shows now on (fair or weak on 12-04 and 12-07) have settled. With the assessment's verdict:
    - *Harbour Trades*, a third 20:40 strand (Harbour Row's crafts, filmed by day): the best fit; after Tideline's
      12-05 fixes have been seen on air, since it would share Tideline's engine. Needs a narrator (look, voice).
    - *Sea Fret*, the 23:00 anthology: the agreed late drama, after the stand-up; brings in off-screen voices.
    - *The Night Tide*, a 23:30 close (tides, the coastal forecast, a thought for the night): only once 22:30 and
      23:00 are filled; perhaps a short strip before the goodnight rather than half an hour.
    - *Tall Tales*, true or bluff, rotating with Wits at 20:00: airs made-up claims about real residents, and halves
      Wits while it's being fixed. Perhaps the comedy's panel game later, with bluffs about the town's past only.
    - *Stage Fright*, the sitcom: last in the agreed comedy order.
    - *WTV Lifeboat Telethon*: needs Channel 8 special days (`schedule.special_day` returns none for any grid but
      Channel 7's) and the whole cast; for a date the user picks.
    - Assessed as poor fits: *The Wexley Ledger* (Hugh Tremayne is Channel 7's history presenter; the lore bank is
      40 facts, already shared by Wits and High Water), *Lantern Light* (Hugh's Christmas Tales on Channel 7, and the
      anthology's ground), *The Night Light* (a third phone-in; night callers inventing events), *Attic & Anchor* and
      *Salt & Soil* (the Kettle's "what's it worth", garden and mending experts), *Bell & Buoy* / *Letter & Line* (a
      third game; the 17:00 hour isn't up against Channel 7, as one channel airs a night). Also the seasonal Wits
      specials (Channel 8 has no special days).
  - **Off-screen voices** for the drama, the TV movie and the comedy (the user, 2026-11-24; look at it when the drama
    and comedy are built): a character who speaks without being on the set, such as a voice from the next room,
    someone at the door, or a tannoy. Phone calls can borrow the phone-in's parts: the telephone band (`tts.telephone`)
    and the caller box (`studio_phonein`), perhaps with the caller's picture in it. Today a film's scene is the two
    or three people on screen (`entertainment/movies.py`), so the writer, the voicing and the scene need a way to
    mark an off-screen line.
  - **The TV movie**, 21:00 to 22:30 (the user, 2026-11-23: an hour and a half, as the first film ran an hour of story; docs/ENGINE.md "The TV movie"): head-and-shoulders
    first, a bank of films each written in full ahead of air, grown gradually, repeats accepted for now. Revisit the
    format (live-written, walking figures, offline blockbusters) once the drama and comedy productions work well.
    The writer is built (`entertainment/movies.py`, 2026-11-23, tests/test_movies.py). The first film, *The Last
    Lot* (a mystery on the fish quay), was written, approved, cast, voiced and recorded on 2026-11-23 with
    `tools/film.py`, with opening titles and end credits (`entertainment/movie_cards.py`). Open: the user's verdict
    on the recording; the looks and FILM_MARKS on a contact sheet; the titles' music, by ear; who acts (the credits
    name characters until there is a company); the name check beyond full names; ad breaks. **On air from 2026-11-23**
    (`entertainment/movie_night.py`, the closedown at 22:30): six more films written, approved, voiced and dressed
    the same day, seven in the bank. Films are now asked 40 scenes (about 73 minutes; The Last Lot ran 56); a film
    that still comes up short is followed by *The Late News* after its credits (`entertainment/late_news.py`, built
    2026-11-24: Dana at Channel 7's desk until 22:30), so *The Last Lot* is fit to air again. Open: the news's ident
    and the late news on a real night.
  - **The Slipway**, 18:30, built 2026-11-19 in Cartoon Time's place (`entertainment/slipway.py`): Tegan Trevenna and
    Elis Pengilly (looks A and A on data/contact-sheets/2026-11-19-slipway-presenters.png); the feature, a how-to,
    Academy Corner, messages, the big question, what's on, the challenge, Quick Five. Not yet aired. Open: their
    voices (DramaBox designs, by ear; Kokoro stands in under bf_trevenna/bm_pengilly, never a guest pool voice), the
    set's art (the breakfast sofa's painter stands in), the ident's music (provisionally "sport"), and the
    closedown's new words baked into bumper_closedown_slipway.wav. Cartoon Time stays on the shelf.
  - The closedown at 23:30, midnight once the last half hour has
    something good. Rotations go by Channel 8 night, not weekday, while the channels alternate.
  - **A creative editor** (the user, 2026-11-13) for the made-up shows: the soap, the factual/wildlife slot, the
    comedy and the drama. Channel 7's senior editor guards the news (facts, the town's canon, repeats). This one
    would keep the fiction good: storylines that build and pay off across episodes, characters who stay
    themselves, jokes that land and aren't told twice, a wildlife film that doesn't reuse last week's animal.
    It would plan ahead (the series arcs, the week's episodes) and send back weak scripts, on a stronger model.
    - **Built 2026-11-14** (`entertainment/creative.py`; docs/ENGINE.md, "The creative editor"), on the `creative`
      route (Opus). After air: a review per programme, notes for the next planner, a ledger (told, established, set
      up and not paid off), remarks for the owner (`python -m entertainment.creative notes`). Before air: the soap's
      arc and episode, Tideline's plan and a new Coast Road route are read and may be sent back once. The Kettle's
      On and Wits get notes only. Programmes enrol themselves, so the comedy and the drama join with one call.
    - On air 2026-11-14 from 18:15, on a copy of the town (`data/creative-trial/air`, the real clock, recorded;
      figures recorded that night): three plans read at 18:30 (the arc sent back once; the episode and Tideline
      passed) and each programme reviewed within a minute of its end (The Kettle's On weak; Wits, Marina Row and
      Tideline fair). Measured: $0.62 for the editor and the meeting ($0.40 for four reviews, $0.09 for three
      plans read, $0.10 the meeting, $0.03 the arc's second plan), against the estimate of about $0.50.
    - The offline rehearsal the same day (two nights, the real models): night one's notes were followed on night
      two. The editor sent back four of the five plans it read, each for a real continuity fault; watch that
      rate on air, since a send-back costs a Sonnet re-plan.
    - Since 2026-11-15 a timed-out Opus call is sent once, not twice (34aa3f1: `max_retries = 0`).
    - **Rehearsed with the real models 2026-11-16** on a copy of the real town (data/creative-trial/rehearsal-1116:
      its `rehearsal.py` stages night1, meeting, night2, light, road, tideline; logs and llm_calls beside it), 118
      calls, about $1.52 ($1.47 Claude). What the 11-16 fixes did:
      - Marina Row: none of the 12 scenes needed `soap.tidy` (no names in front of lines, no directions): the
        rules held at the source. Closing gestures weren't flagged. Still open: lines given to the wrong
        character where nothing in the text says whose they are (scene 6, "He's stopped scrubbing, Sal. Look at
        him." in Davey's mouth), and secrets the plan keeps leaking in the live writing (the editor's remark, twice).
      - Tideline: the count is Rowan's alone on the corrected wording (the 28th: "the count stayed with Rowan
        alone"); the first wording, which gave residents the number to agree with, had all three say it. "The Grey
        estuary" is the backdrop's own name and stands; the planner is now told it. A daytime close's "Goodnight"
        becomes "Goodbye". Still open: the neighbour sight leaks into every item, and counters and skippers come
        round again despite the notes.
      - The Kettle's On: the weights weren't flagged (the card held). Four calls gave callers the expert's lines:
        `_guest_of`'s 11-16 rule now needs "Thanks" or a greeting before the expert's name (a bare "Lowenna, the
        bay tree is..." was her own answer), unnamed lines that speak to the caller by name are the expert's,
        and the expert's name alone as a line goes; replayed over all 151 older call scripts, the one intended
        line changes. The presenters are kept off council business (an opening plugged a petition). Marked weak:
        the expert's own items (letters, myths, weekend jobs) take the time from the sofa and the calls (11 of 24),
        which is the user's 11-15 shape: a decision for the user.
      - The Coast Road: the "no family" rule did not hold on Haiku ("my wife's dresser"); and the editor found the
        leg tripping over itself (an arrival twice at a stop, the clock going backwards between items). Brenda
        Fisk's hems and Stan's eleven boats, which it questioned, are canon. Fixed the same day, and leg 2 rehearsed
        on the fix (the 30th): a sentence giving someone a relative their record doesn't have is cut in code
        (`travelogue._keep_to_the_record`: two cut on leg 2, and family no longer in the editor's remarks; replayed
        on leg 1, only the wife's dresser went, leaving Lorna's "A dresser, in a boat?" with less behind it); each
        item is told where she is in the leg (on the way and not there yet; just arrived; already there; still
        there at the close), and the road no longer arrives early; the day only moves forward; a piece she gives
        alone loses another speaker's lines instead of going to the template; a sentence said word for word earlier
        today goes (`_not_again`: the meeting at the Crown repeated the arrival's first sentence; one a leg in the
        replay); only the close sees how the leg ends; no made-up results or plans (a darts win of 7-2). Leg 3
        rehearsed on all of it (2 December): no template; the opening kept the ending to itself and the close had
        no hello; no made-up results in the editor's remarks; the family cut took one sentence (a husband for Ruth
        Callow); no sentence came round word for word, and no one else spoke in Lorna's own pieces, so those two
        repairs weren't needed (both are in the tests). Still open: the same idea said again in other words (the
        bike's brakes in seven items) and links that contradict the items around them ("third leg done" before the
        third meeting). The editor's "two interviews cut off mid-line" was its own reading: `creative._words` cut
        each item at 2,500 characters mid-word; now `_trim` cuts at whole lines and keeps the start and the end.
        Then a running summary (the same day): every brief says what's done and what's still to come in the leg
        (`day_so_far`), the earlier items are seen in full from the cache (the archive keeps 400 characters, which
        also limited `_not_again`), and what has come up in three items or more is named to be left alone
        (`said_enough`). Leg 4 on it (4 December): the editor no longer found the day going backwards or ending early,
        but the boots came up in nine items of ten although named from the fourth: the leg's travel line ("boots,
        not the good shoes") was in every brief, as leg 3's brakes had been. Now only the opening has the whole line
        and the rest get how she travels (`how`); the stop's first-person note is hers to tell in her own words (it
        went out word for word); a resident knows nothing of who she met at earlier stops (Gwen quoted Wynn). Those
        three not yet seen with the model. Still open, the editor's fourth review running: each stop is a road item,
        an arrival and a meeting, so a place is arrived at more than once; it asks for fewer linking items (a
        format change for the user: the road item could end on the arrival, or the opening take the first stop).
        Leg 5 on those (6 December): no object in nine items any more (the most, "cold", eight, at a winter
        swimmers' stop), and the plan's note read out in four runs of eight words at one stop against fourteen.
        Fixed after it: the day so far is for knowing, not saying (the links read the route aloud), and a sentence of
        Lorna's about the biscuit goes anywhere but leg 1's opening (`_no_biscuit`: four on leg 5). Still open: the
        close skipped the booked ending once, and the links, which the editor still finds repeating each other.
        **The arrival items cut** (the user, 2026-11-16): a leg is now seven planned items, the opening arriving at
        the first stop and each road item ending on the arrival at the next (`show_def`, `ORDER_STEPS`; a leg is
        stamped aired by its first meeting). Leg 6 on it (8 December, the last leg of the route): the first review
        with no place arrived at twice. It found the farewell a meeting early: the last stop's note was the ending
        itself ("Full circle... finish the last of the parkin"), and the road there thanked us for coming along.
        Fixed after it: the road to the last stop is told it arrives and nothing more, and a sentence of Lorna's that
        signs off goes from any item but the close and the meetings (`_no_goodbye`); not yet seen with the model,
        and the route is finished, so the next chance is a new host's route. Still open: link material repeating
        (downhill, knees, the ferry coming in, three or four times on leg 6). Rehearsal total $1.95 Claude.
      - The meeting, the vets and the reviews ran cleanly; the editor sent back four of five plans again.
    - Left: sending back the soap's live scenes; a week-ahead slate once the comedy and the drama exist; a nightly
      planner for The Coast Road's legs (its route is saved, so this series is reviewed but not vetted).
  - **The editors' meeting** (the user, 2026-11-14; built that day, `newsroom/meeting.py`; docs/ENGINE.md): once a
    day from 16:00 the senior editor (Sonnet) and the creative editor (Opus) take two turns each and the minutes are
    written. Its actions reach the story desk and Channel 8's planners; one story may be offered to the desk.
    Nothing of the soap's story is brought to it. `python -m newsroom.meeting minutes`.
    Held live twice on 2026-11-14, as each run started: at 18:15 on the Channel 8 copy, and at 22:02 on the real
    town (seven actions, all for Channel 8, and two canon notes, which reached the desk). About $0.10 a meeting,
    against the estimate of $0.25 a day. Found and fixed: nobody could move a story waiting in the pool when a
    memo asked for it (6535c73, 2026-11-15); the senior editor said "Morning" at 22:08, the prompt having said
    "the afternoon" whatever the hour (6b3ba34, 2026-11-15, not yet seen by the models). Fixed 2026-11-16: a
    Channel 8 start booked The Kettle's On and Wits before the meeting was held, so its actions for that night
    reached only the 18:30 bookings; now the meeting goes ahead of Channel 8's bookings while the next programme is
    more than half an hour off (`workers.MEETING_LEAD_S`), and after them nearer to air (each also books on demand,
    and a failed turn's twenty-minute wait lets them through). Left: names and faces for the two editors; the
    meeting on screen.
- [ ] **The Kettle's On**, built 2026-11-13 (`entertainment/kettle.py`): Channel 8's teatime magazine, 19:00 to 20:00. Maggie Truscott (`kettle_a`, the Cannery café's cook, measures nothing) and Nigel Spargo
  (`kettle_b`, a retired chemistry teacher, weighs everything); one booking from 17:00 (the cook and the dish, a sofa
  guest, the phone-in's subject and caller kinds, the noticeboard) and four experts on the phones in turn (the garden,
  pets, what's it worth, mending). The calls are Have Your Say's `call` item; `writers.STUDIO_HOOKS` and `CALLED` let
  another show's phone-in name its studio guest and its callers' memories. Two scratch runs (2026-11-13): every item
  by the model; the expert's lines went to the caller until STUDIO_HOOKS, calls written side by side began alike
  (now a host and a way in each, in turn), and the recipe's part two repeated part one (now told it can't see it).
  The second run's hour went round its loop seven times: the expert on "frosted dahlias, rhubarb and seaweed" five
  times and callers on the same five problems, so the loop's expert item now has six angles, one a lap, and a call
  sees every call tonight (on air 2026-11-14, below). Its close aired at 19:59 and Wits followed cleanly. It keeps
  the hour (the user, 2026-11-13: the soap goes after Wits instead); watch the next run for the loop repeating.
  On air 2026-11-14 at 19:00 (the Channel 8 evening on a copy of the town, `data/creative-trial/air`): the calls
  still repeated (clay three times, leeks four), and the creative editor marked the hour weak. Fixed that evening
  (0567b7c): the booking gives a problem for every call, about 24, and none comes twice; rehearsed offline (two
  full hours, 19 calls each, none repeated), not yet seen on air.
  Left, for the user:
  - Done 2026-11-15: **its shape**. On that evening the back 43 minutes were one phone-in. The user chose to
    spread the same booked items across the hour: the dish goes in at the top and comes out in the close
    (so it lands at about 19:57 however the items run), the sofa guest is at about 19:17 and the noticeboard at
    the half hour, and the phones come in blocks of one to four calls, each with one of the expert's own items.
    Rehearsed with the real producer at 85%, 100% and 115% of the targets: 13 to 18 calls (still about half the
    hour), the hour ending within twenty seconds of 20:00; from about 19:42 it is the loop (a break, two calls,
    the expert's next item) until the dish comes out. About as many written items an hour as before (27 at the
    targets, against about 26), so no new cost. Not yet seen on air.
  - Done 2026-11-13: the **looks** (A of three each, now in `sprites.LOOKS`) and the **voices** (DramaBox designs
    `bf_truscott` and `bm_spargo`, C and B of three, on data/voice-samples/marina-row).
  - Done 2026-11-15: **its set**, a studio kitchen with a sofa corner (`studio_kettle`, ComfyUI art, candidate A,
    seed 101, picked from four on a contact sheet): Maggie and Nigel behind the kitchen island, the guest on a
    mustard sofa, the kettle on the range, a plain wall for the caller's box. Registered for the run by
    `entertainment.use()`; the breakfast sofa no longer stands in. Not yet seen on air.
  - Done 2026-11-15: **its ident**, on Out and About's folk arrangement, kept by ear (`bumper_kettle.wav`).
  - Done 2026-11-16, **who says a call's lines**: replayed over all 151 logged call scripts (57 of them The
    Kettle's On's since the 11-14 fixes), only one expert line was left unnamed, and `_guest_of` already gave it
    to the expert. The fault left was the other way: a line named for the studio guest that opens on their own
    first name ("Thanks, Sam. That's a relief") is the caller's now. Six lines changed in the replay, five for
    the better (Ruby's thanks, two "Brenda, ..." callers, Joan's "Tam, can the support boat...", Gail's) and one
    worse (a garbled script that put "Tam, you've heard the worry" in front of Tam's own answer).
  - Done 2026-11-16, **town talk** (`talk.kettle`): who cooked what and who was on the sofa, each once its item
    aired (stamped on the booking by `kettle.aired`, since a Channel 7 night can fill the 1,000-entry archive
    before the talk is wanted), for two days; not a stand-in night.
  - Done 2026-11-16, from the creative editor's remarks (2026-11-14), not yet seen with the model: **the recipe
    card** (the booking's `dish.card`, every quantity, then the oven, temperature and time; both recipe items
    read their figures off it, and the editor's digest has it) after Nigel asked for 250 g of flour and the cook
    gave 150 g; a dish that cooks in forty minutes to an hour (a slow braise didn't fit the hour); **the
    presenters' pasts** (Maggie was given Lowenna's "forty years on the Salting" and a guest's mother); and the
    booking is told tonight's date, after a notice said "missing since Monday 16 November" on the 14th.
- [ ] Wexley Wits, next:
  - On air 2026-11-14 at 20:00, seven rounds (the Channel 8 evening on a copy of the town); the creative editor
    marked it fair. The wrong word the user heard at its start was in the ident, not the programme, where Clive
    said it right (the user, 2026-11-15). `bumper_wits.wav` was baked on 2026-11-13, the day before Pocket's
    two-way words were fixed (ff0d046), and its line has "live from Port Wexley". An ident is baked again only
    when it is missing or its music is newer (`assets._stale`), so a pronunciation fix never reaches one already baked. Baked again on 2026-11-15 through
    the station's own ident code and chosen by ear over the old take (data/voice-samples/idents-2026-11-15, take
    B); that exact file is now `assets/bumper_wits.wav`. No other baked ident has a respelled word in its line.
    Done 2026-11-27: an ident is baked again when its line's spoken form changes, not only its music (the line as
    voiced, after the respellings, is kept beside it as `bumper_<show>.wav.said`; `assets._said_changed`). The scoreboard
    on the set now shows the score, going up answer by answer on Clive's verdict (6467328, that evening; the look
    approved on a contact sheet), after the user saw it change only at a round's end. Done 2026-11-23, from the
    editor's remarks at the offline rehearsal ("Who Said That? runs out of quotes": "prune" and "smallest prime" from
    the bank): the round reaches back a fortnight, then a month, before the bank (`quiz.QUOTE_REACH`). The real
    town had 180 usable lines that week; the rehearsal's moved clock left four.
  - First Channel 8 scratch run (2026-11-13, 19:50-20:30 on the new set): the quiz booked at once, all seven rounds
    and the chats written by the model with no template, every score matching the booking (Who Said That 22-16,
    the doubles to the Lugger by one double, 25-22 at the end); the closedown's goodnight at 20:20, then the test
    card; Channel 8's continuity in its own folder. The doubles had the throwers calling their own darts and Clive
    counting points: the brief now says Clive calls them and only doubles count (check next run). Who Said That
    named Instagram once. Channel 7's documentary and two specials were made on Channel 8's night; now none are
    (`schedule.specials_air`), while the story desk keeps going.
  - Cartoon Time's films still end on "on channel seven" (`entertainment/cartoons.py`, left alone while another
    project works on the cartoons).
  - The darts round (built 2026-11-07, `entertainment/oche.py`): round three, three darts each at treble twenty, every
    dart drawn on a real board's geometry; the window at the top left shows the thrower's darts as Clive calls
    them (a script missing a call in order gives way to the code's own round). Second scratch run (2026-11-07, 13:40):
    the 24-question booking validated; three items of five broke the 24-line cap and the code's rounds aired, so Wits
    may now run to 40 lines (8efa096); the model took the throwers team by team, so the calls now follow the thrower
    Clive names (7fbe0ee); two model darts rounds then mapped all twelve. The quiz was over 8 minutes in: chats
    filled the other 22. The user chose two more rounds (2026-11-07): Who Said That? (six lines the week's guests
    said on channel 7, from Person.memories, none naming its speaker) and darts doubles at double twenty (most
    doubles wins; a miss mostly lands in the number ring, "No score."). Seven rounds now; on air 2026-11-14 (above).
  - Done 2026-11-09: the result as town talk (`newsroom/talk.py`: in the writers' briefing for two days).
- [ ] **Cartoons** (the user, 2026-11-07), **on the back burner** (the user, 2026-11-13: another project is
  working out the best way to make them): animated films made offline with H3 and aired from the content bank.
  Part A built: the bank (`newsroom/bank.py`, the shelf in data/bank, airings in the world), films on air
  (`SegmentType.film`, `film.py`: ffmpeg frames drawn at the window's size, the soundtrack through the mixer),
  Cartoon Time 19:00-20:00 on the entertainment channel, and the production tool (`entertainment/cartoons.py`:
  plan, render on Wan2GP headless, assemble, ingest). Two series of our own: Gully and Biscuit, and Morwenna
  Kitto and Ballast (an inventor and her silent tortoise, the user's "inventor and companion" idea, our own).
  Part B, only when the user says: the designs on a sheet, a speed test (ComfyUI H3 20 steps, its turbo LoRA,
  Wan2GP FastH3 NVFP4 8 steps; confirm the voice-clip flags with --dry-run), then a pilot episode. Left: with
  a small shelf an hour of Cartoon Time repeats the same few films.
  As it stands (2026-11-15): Cartoon Time is off Channel 8's schedule until the bank has films (planned back at
  18:30). Since 2026-11-08 a cut-out engine in Blender has been built beside the H3 route (`entertainment/cutout`,
  73b0015 to 5f1f340, with a series of its own, Skirting Board, e8d1c8e); where it stands and its open list are
  in docs/CARTOON_NOTES.md. The cartoons are not part of the Christmas launch (docs/LAUNCH.md).
- [ ] Watch a real evening for what the 2026-10-27 scratch run couldn't show: a British-pronounced local
  guest on air (only heard in samples), a main guest's second part that hands over to the couch
  instead of saying goodnight (`stays_on`, added after the run), the trail and notice prompts after
  their fixes (no repeated title, notices for the public, slide lines cut at a word past 190
  characters), and a special waiting for its hour and then airing.
  2026-11-15: no night review since has ticked these off, so they stand. The guest part has changed: since
  2026-11-01 local guests speak in British DramaBox clips cloned by Pocket, and Kokoro's British pronunciation
  is only the stand-in.
- [x] The Chamber, the last of the 2026-10-30 brainstorm's seven new shows (`docs/SHOWS.md`): built
  2026-11-01, full council live every other Thursday from 5 November, with a council calendar, six
  councillors and booked votes that settle stories. All seven are built. The Kettle's On, Harbour Row and
  Wexley Wits go to the entertainment channel (`docs/ENGINE.md`).
- [x] **The Chamber's second night: Thursday 19 November** (it airs only if a Channel 7 run is going before 18:30).
  Done: aired 2026-11-19 at 19:59 and again 2026-12-03; the hour was rebuilt 2026-12-04 (halves, code-read votes,
  amendments, 25c6848..3ea661f), so the watch-list below is history.
  The first aired on 2026-11-05 (station-2026-11-05-1944.log, its clock about 44 minutes behind the real one):
  four motions on stories from the board, the votes counted in code (t433 carried 4-1, t435 lost 2-3, t434
  carried 4-1, t438 carried 5-1); the hour filled with 37 segments and no stand-in; the four debates ran 155 to
  195 s against 330. The loop still repeated itself: six headlines aired twice in the hour ("Gallery divided as
  the votes fall", "Who won the night in the chamber, and who didn't"), and a link said two votes were still to
  come after all four had been read. Afterwards the desk kept the lost motion's story (t435) resolving, with a
  NEXT for 17 November. Watch on the 19th: the loop (if it still repeats, shorter debate targets with more loop
  angles, or more motions), and the council's promises (built 2026-11-09, never yet on a council night): a
  carried motion becoming a promise, and the desk's verdict when it falls due.
  Was, before the first night (Thursday 5 November, or a test run with `NEWSROOM_COUNCIL_NIGHT=1`):
  whether the agenda picks stories really due at council, the debates read their booked results
  exactly, the votes split believably, the hour fills without the loop repeating itself, and what the
  desk does with the stories afterwards (resolving, then closed?). The 2026-11-01 test run (started at
  19:40) opened on the stand-in, the documentary's stages ahead of the booking (the bookings now come
  first); a booking made by hand on the same world split 4-1-1, 3-2-1, 3-2-1 and 2-3-1 lost. Its debates
  ran about two minutes against 330 s, so the loop came round three times with the same items ("SO FAR
  TONIGHT" is now as strict as Coastwide's); if it still repeats, shorter debate targets with more loop
  angles, or more motions.
- [x] "Later on Channel 7" once an hour in the rolling news (the user's idea, 2026-11-01): the programme
  card was baked every hour but aired only in a gap, and on 2026-10-31 the buffer never ran dry. It now
  also airs ahead of a news bumper when an hour has passed since it last aired (`continuity.PROGRAMMES_EVERY_S`).
- [x] Moods on air (2026-11-01): eight faces (`sprites.MOODS`, chosen on a contact sheet), a `mood` on every
  live script line (`models.Mood`; the model's own words mapped to the nearest, or dropped), and the player
  passing the line's to the speaker's face; the others on screen react (`sprites.REACT`: a smile at a laugh).
  Asked for on two or three lines an item: the first try had Ada Quarrie laughing on four lines of twelve
  and Vincent smiling on four more.
- [x] Moods, watched on the 2026-11-01 night (2026-11-02, 2103b55). The news kept to about one an item, but
  Dana's were 53 "smug" of 78, mostly on dry sign-offs, and the long two-handers ran past "two or three an
  item" (Morning Tide's interviews 5.4, one on the late show 8). Coastwide's clashing pair, Pat and Clive,
  was the most watchable thing on air. Now a script keeps three (`writers.ration_moods`, the rarer faces
  first), the newsreader's last line is plain, and the mood help says smug is a gloat or a dig. Replayed
  on that night's scripts, Dana's smug faces fall from 47 to 24 on the cap alone; check the next night
  for what the new help does.
- [x] Moods, next: in a wide shot only laughing, surprised and a hanging head read: body poses (arms up, a slump)
  would carry it there. Done 2026-11-04, approved on a contact sheet (`sprites.POSES`, `python -m newsroom.sprites
  --poses`): lean, laugh, slump, hands up, arms folded (leaning in or back), a fist to the chin, a hand behind
  the head; easing in and out over 0.3 s, arms only for whoever is talking. Watch on air whether the hand behind
  the head reads as embarrassed. Movement (entrances, crossing to a mark) waits for *Harbour Row* on the
  entertainment channel, with full figures: the poses' easing is the first piece of it.
- [x] Dana's links on The Chamber from the press seats (`chamber_press`, b4e6d29, 2026-11-02).
- [x] Built 2026-11-01 as SEVENTEXT (`teletext.py`): thirteen pages from the world in code, a block of
  about two minutes every eight overnight, the first two blocks a night recorded (`obs_record.py --teletext`).
  Still open: a model-written page or two (a "from the archive" page), and whether eight minutes is too often:
  on the 2026-11-01 night it aired 46 times, 130 s about every 7 minutes, near a third of the small hours
  (the two recorded blocks are in E:\recordings, 02-34 and 02-46).
  Teletext pages overnight (the user's idea, 2026-10-31): between the test card and the repeats,
  the station's teletext service cycles its pages under a music bed, as British TV filled the small
  hours in the 1980s. A 40 × 24 character grid in the eight teletext colours, double-height headings,
  chunky block graphics, a page number and clock in the header row, and pages that turn on their own:
  a news index and one page per story from the day's headlines (short excerpts in teletext's clipped
  style, a few lines each, from the archive), the weather with a block-graphic map, the tides, the
  sport results and Full Time's table, what's on Channel 7 tomorrow, and the town's notices. Drawn in
  code on the 320 × 180 canvas like the rest; the text could come straight from the archive and
  `world`, or from one cheap call per night to rewrite the stories as teletext pages. A silent item
  (no TTS), so it costs nothing to voice and fills time the repeats leave over.
- [x] **A model-planned running order** for Coastwide and The Last Ferry (`newsroom/rundown.py`, 2026-11-13): from
  90 minutes before each, one call (non-thinking Flash: thinking spent its 16000 tokens on 35 slots) gives the
  evening a theme for the links and each planned slot (interview, couch guest, feature, consumer, vox pop; 28 at
  most) a subject from the town and, for an interview, a guest we know, often for their loose end. Keyed by the
  slot's place in the order (`seg.work["order_pos"]`), taken once; nothing for a special night's or day's version;
  a failed call leaves the fixed order. Trials on the 11-08 town were good after two prompt rules (one lighthouse
  per evening, no new history for someone we know); it still invents small events for new people. Watch the first
  night: "rundown: ... planned", whether items keep to their subject, and whether the theme is overdone.
- [x] Not doing (the user, 2026-11-07): Port Wexley keeps its own weather. Was: an optional real-weather hook.
- [x] **A Channel 8 day leaves the annals empty** (2026-11-25): a day with only Channel 8 on air moves no story, so
  2026-11-24's page has none and that Tuesday will be thin in Sunday's *The Week in Port Wexley*. To decide before
  alternating nights feed a Sunday review: a light story-desk tick on such a day, or the review saying the week had
  quiet days rather than stretching what it has. **The user chose the review saying so (2026-12-05), done.**
  `review.quiet_days` finds the days before tonight with no page, or a page that moved no story. Their names go
  first in the review's details, with "say the week had its quiet days; don't stretch the others over them". On the
  real annals this names Tuesday 24 November for the week to 29 November.
- [ ] **The Coast Road's waits at one stop** (2026-11-26): leg 1 had six waits at the Quay Steps (x1 to x6), and x5
  came back as sentences of x2 and x3 word for word; `_not_again` took every line (slot 132, 2026-11-24). Since
  `61b428b` that is asked again, told why. Watch the next Coast Road for "asking once more" on the waits; if the
  repeats go on, fewer waits a stop, or a wait's brief names what the earlier waits were about.
- [x] **Game facts the code already knows** (2026-11-25 review of the 24th): Wexley Wits slot 90 was titled "The
  Anchor and Bell Edge Round Five" when The Lugger won it 4-3 (the board, 16-18, was right), and High Water's round
  4 opened with Doris "on step twelve" when she was on eleven. The code holds both (`quiz` rounds, `highwater`
  steps), so a check could ask again, as the tide times are checked against the table. Done 2026-11-27, over the
  scripts of the 16th and 24th: three of fourteen Wits titles gave a round to the wrong pub (one a 4-4 tie), now put
  right in code (`quiz.mend_title`: a round's winner, the lead, or the result, from the points; a title is cheaper
  mended than the round asked again); High Water had two wrong steps (round 2 "on step seven" when Doris started on
  five, round 4 "twelve" for eleven) and no false ones, now asked once more and then let stand, logged
  (`highwater_show.step_slips`: before a climber's question the step the turn starts from, after it where it left
  them). Not yet replayed with the model. 2026-12-05 (b843727, 411eeee): round 3 of the 12-04 night aired with
  Sybil Marr a step low throughout after the re-ask, so Des's verdicts ("you slip down to step three") are read too,
  a re-ask is told each climber's start, and a step still wrong after it is put right in code (`mend_steps`).
  Watch the next High Water for "put right in code" in the log.
- [x] **Two open decisions from the 2026-11-24 night** (HANDOVER, "What went wrong" 3 and 4): whether a saved
  Coast Road route that the map now turns down (Lorna's, probably since the 18 places added on 2026-11-21) is mended
  rather than replaced; and the Kettle's On booking, where DeepSeek Flash spent 15,601 of its 16,000 tokens on
  reasoning and Sonnet had to book it. Again on 2026-12-04, Tideline's booking: 15,913 of 16,000 on reasoning,
  failed validation, good on the second ask (45 s, 8,751 reasoning). **Decided and done 2026-12-05.**
  - **Mended.** `travelogue._mend` asks once to change only what the map needs. The mended route is checked, then
    kept as `<host>.mended.json` beside the saved one. If it can't be mended, a new route is planned. Tried live on
    Lorna's saved route: no map trouble left, every leg's title kept, and changes only to leg 1's first two stops,
    leg 3's crossing and three stops' places.
  - **Flash thinking gets 32,000 tokens for every call** (config.toml).
- [ ] **Channel 8's shows repeat what they didn't plan** (the 2026-12-04 night, HANDOVER): the creative editor's
  verdicts all point at items past the plan. Tideline (weak) swelled to fifteen items, the heron fishing the lip
  five times, and its booked December sequence never aired; The Slipway's unplanned items invented town facts and
  brought back the paper boat and the sourdough; Marina Row's brought back the banned quiet-pub weather chat and the
  photograph box. No Channel 8 show sets `Show.remembers` (the Christmas fix, 5b3dd7c); they have only the "SO FAR
  TONIGHT" titles. Look at why the orders run past their plans (items short of their targets?) and whether
  `remembers`, or a loop of open subjects, fits each show. A scratch Channel 8 evening would show it.
  Looked at 2026-12-05: the plans filled about 15 of Tideline's 20 minutes, 19 of The Slipway's 30 (items ran at
  about 0.6 of target), and Marina Row's seven side scenes left 3; the backups after them were stock angles that
  clashed with the booking (Tideline's "what it eats" was its fishing sequence, "where to watch" a second close; the
  quiet moments were the editor's banned subjects; the bits' examples were the paper boat). `remembers` wasn't the
  lever: Tideline's prompt already had everything said. **Built the same day (the user: "bigger plan, then trails")**,
  docs/ENGINE.md "A show's trails": `Show.trails` (the order airs once, then one break of the programme card,
  notices and adverts sized to land the closing on time), `schedule.TONIGHT`; Tideline six sequences and three backups
  booked with the plan (32,000 tokens), each item told what the others tell, Rowan never saying "Rowan" in narration,
  a sentence said word for word earlier taken out (`entertainment/said.py`, from The Coast Road); The Slipway four
  bits booked, one of each kind (try it, quick-fire, Elis explains, would you rather; the list, the plan, Tegan's
  week and who won the week gone); Marina Row as many side scenes as booked. Also: Tideline's `\bcounter\b` and
  `\bseals?\b` had been backspace characters since they were written and never matched (counter assistants kept
  out). Scratch runs the same afternoon (HANDOVER): every show ended on time with no stock items; Marina Row's
  trails opened on the programme card; the editor marked Tideline and The Slipway "fair". Fixed after them: the
  residents retold Tideline's backups (now told only to the backups, booked free of the tide and the light), and
  The Slipway's try-it gave a wrong result (the bits now book the right answer). Watch the next real Channel 8 night.
- [x] **Wexley Wits ignores the creative editor's notes** (2026-12-04, "weak"): "the plan ignored most of last
  week's notes a second time": the week's news questions still vague, Who Said That still summaries rather than
  sayings, pub-card general knowledge, no tiebreak booked. **Done 2026-12-05.** The notes did reach the planner (at
  the end of a 31k-character prompt). Three things kept them from landing:
  - Wits' own rules said the opposite. General knowledge asked for "the kind every pub quiz asks", and news
    for "the answer in the headline as given". THE TOWN'S PAST was this week's closed stories, so the local
    round was news too.
  - Who Said That is built in code from `memories[].said`. That field holds the writer's note of a visit, not
    the guest's words, so no note to the planner could fix it.
  - The tiebreak was booked every time, but it was stored only when it was played, so the editor never saw it.

  Fixed:
  - The rules are rewritten: a strange true fact behind each answer, no staples, news questions that name
    the place and the people, and the editor's notes overriding the rules.
  - THE TOWN'S PAST is now the founding, the landmarks, the documentaries' history and stories closed before
    this week. RECENT QUIZZES now carries the answers.
  - A memory now keeps a `line` in the guest's own words (`world.quotable`, from `writers._own_words`).
    Who Said That reads only that, and the bank tops up the round until a week of lines is kept.
  - The booked tiebreak is stored and shown in the digest. The editor is told that Who Said That is code.
  - The booking gets 32,000 tokens: one replay of four thought through 16,000 and replied with nothing.

  Replayed twice each, old prompt against new, on a copy of the town. Old: Canberra, Moby-Dick, murder of
  crows, "Which lights are still dark?", councillors' wards. New: wombat droppings, Plimsoll line, ketchup as
  medicine; "Iris Tregenza is building a driftwood heron in Port Wexley. Which group's stage in Saltby is it
  heading for?"; a local round of landmarks and the Mariner's Gale.

  Two news answers came from stories not yet aired. The news round now gets what was said with each headline,
  and its answers come only from that. A second replay a week on: grounded news; a local round of the clubs.
  See HANDOVER.
- [x] **Wits' local round has a small pool** (2026-12-05): the town has two history facts from before the
  station (1871, 1890), so the local round circles the clubs, landmarks and the calendar. A bank of town lore
  would be canon: the user's say. **The user chose a lore bank for approval, and one that grows (2026-12-05).**
  Done the same day: the seed `newsroom/lore.toml` (40 facts) approved and wired in (`newsroom/lore.py`). Wits'
  local round and High Water's Harbourmaster's round each draw a nightly handful. The bank grows from documentaries'
  pre-station background and a weekly pass over the annals. See HANDOVER.
- [ ] **Watch the lore bank grow** (from 2026-12-05): live tries on a copy kept nothing for most weeks and one fact
  (the Saltby Wreck home to the Tidewater) for the week to 5 Dec. The first real pass runs on the next station
  night. Check `uv run python -m newsroom.lore` after it, and drop anything wrong with `--drop N`. If it keeps
  nothing for weeks, it may need the annals' closed stories or the season's events to read.
- [ ] **Who Said That is bank filler until a week of guests' own lines is kept** (from 2026-12-05). The user chose
  the filler over a one-off backfill from the cached scripts (2026-12-05). Check the digest's "N of 6" on the next
  real Wits.
- [x] **High Water beyond the steps** (the creative editor, 2026-12-04, "fair"): the tide narration lost track of
  prizes as well as steps, both climbers' histories drifted within the half hour "as they did last time", and the
  questions repeated a shape ("longest river in…" twice). Prizes in hand and made fast are in the game, like the
  steps: a check could hold them too. The round's first ask also skipped a question outright.
  **Done 2026-12-05.** Des had the prizes right where the brief told him. The game itself was right: Sylvie slipping
  from 11 to 10 does let the cake go, and Sybil washed off 5 with the water at 7 does start again on 8. The briefs
  never said why, so the editor heard the game contradict itself. A slip below a prize in hand now says it is let go
  and what is in hand instead. A soaking onto a higher step now says the water covers the steps below. No prize
  check: nothing Des said was wrong.

  Also done:
  - Each climber has a fact sheet, booked with the questions from their record and kept by every item (THEIR
    FACTS). A live booking gave "Thirty-one years at the cobbler's bench on Main Street".
  - One climber is bold and one cautious where the pool allows.
  - No two questions in a night share a shape.

  The skipped question was the asked-again path, which already worked.
- [x] **The Kettle's booking clashed with Channel 7's stories** (2026-12-04): Dev Ramachandran, the cook, is in
  three of Channel 7's threads (the winter market, the mayor's loaf, the smoked-chip offcuts). The editors' meeting
  caught it after the booking and kept him off Channel 8 for two weeks. Should a Channel 8 booking see Channel 7's
  people first? **Yes, done 2026-12-05.** The Kettle's PEOPLE was its forty most-seen residents, which is Channel
  7's busiest. `creative.busy` now lists everyone in Channel 7's open stories or booked on it tonight, plus whoever
  a meeting of the last week asked to keep off Channel 8 (`meeting.kept_off`, read from the actions' words).
  - The Kettle, The Slipway and Tideline leave them out of PEOPLE and name them, without reasons.
  - A Kettle booking of one is asked once more, then the stand-in takes over.
  - The Coast Road leaves them out of PEOPLE only, since a route runs for weeks.
  - High Water's draw leaves them out unless that leaves fewer than two.

  On the real town, 65 people are busy, 22 of them from the Kettle's top 40. A live booking chose a pub cook and
  a harbour-office tide reader. Left alone: Wits' teams (the darts pubs' fixed regulars) and saved Coast Road
  routes, which keep whom they meet.
- [x] **The film's ad breaks ran short** (2026-12-04): Quorum's three breaks were 95, 80 and 94 s, where the 11-24
  film's were 182-187 s (180 asked). Probably the adverts the pool had to choose from; check before it matters.
  **Done 2026-12-05.** Not the pool. A break took one advert for each 30 s asked, but the adverts average 22.5 s. So
  11-24's 240 s breaks ran 182-187 and 12-04's 120 s ran 80-95, and the shortfall stacked up after the credits as
  minute breaks back to back (five on 11-24, three on 12-04).
  - A break of 100 s or more is now filled to its seconds (`adverts._fill`, within 10 s). On the real pool: 120 s
    gives 113-130, 240 s gives 243-249.
  - The minute breaks keep their two adverts. High Water's and The Slipway's two-minute breaks now run their two
    minutes, not about 90 s.
  - Also: airings are stamped strictly in order, and a break skips the adverts it already holds. On Windows the
    clock's 15 ms steps let one advert come round twice in a break.
- [ ] **Watch the 2026-12-04 recordings** (`E:\recordings\2026-12-04 *.mp4`): High Water's round 3 (about 9 min into
  its file) to hear how the wrong steps played; Quorum, its first time on air; Tideline for the repeats.

## Engineering

- [x] **The voices say "live" (as in "live from the harbour", "going out live") like "give", not to rhyme with "drive"**
  (heard 2026-11-13). Fixed 2026-11-14: `tts._TWO_WAY` respells a two-way word for Pocket where its context settles
  the sense (`tts.spoken`, which also does names.toml's names; captions keep the real spelling). Contexts mined
  from six days of scripts (data/llm_calls) and checked against them: live on air -> "lighve" (goes live, you're
  live, live on The Chamber, watch it live, a live broadcast; never "I live on Harbour Row"), lead the metal ->
  "led", wound a clock or a parade -> "wownd", bass the singer -> "base", the bow of a boat -> "bough". Chosen
  by ear on the Two-Way Words page in two rounds (lyve and laiv were wrong; lighv right in some lines only).
  Heard right as written, so left to Pocket: read (past), wind (wind up), tear (rip), bass the fish, a
  ribbon's bow. Pocket also says 14 hard names via assets/voices/names.toml (18faeb7).

- [x] Not doing (the user, 2026-11-20: "if it doesn't seem like it's going to be quick enough don't bother"):
  **KittenTTS 2** (github.com/KittenML/KittenTTS, huggingface.co/KittenML/kitten-tts-2). A 1.7B ternary speech LM
  over S3 codec tokens (Chatterbox's codec), cloning from a clip, with ten emotion tags. Timed 2026-11-20 on the
  9950X, all slower than real time, against Pocket's 0.21x on one thread for the same lines:
  - `kittenml` 0.9.8 on PyTorch, cloned from af_heart and bm_lewis: 2.8-3.2x on 16 threads. A first clone also
    pays ~20-70 s, mostly for Whisper large-v3 transcribing the clip on the CPU.
  - KittenML's llama.cpp port `kitten_tts_cpp` 0.2.0, built-in voice Walter: 3.0x warm on 16 threads, 4.4x on 8.
    With the `student_w4` decoder it is 3.1x: the LM takes 42 s of the 46 s (8.6 tokens/s against the codec's 25),
    so no decoder setting saves it. That port also clones only through an offline `prepare_reference.py` step
    with a written transcript.
  Not listened to. Worth another look only if a GPU becomes free for TTS, or a smaller KittenTTS 2 model clones
  (the 82M `kitten-tts-2-mini` is ONNX; its cloning wasn't checked).

- [x] **The first Week in Port Wexley on air: Sunday 22 November** (done: aired 21:01 as "Frost, a Thousand Names
  and a Saturday Roar", 13 min 30 s, repeated 02:02; HANDOVER 2026-11-22) (the station was dark 9-13 Nov, so 15 Nov falls
  back to an ordinary documentary: a week needs 3 annals pages). The on-air path was rehearsed 2026-11-13 on a
  scratch town with the clock at Sunday 8 Nov: pages written, the week chosen unforced, the card, aired at 21:01
  and archived; the story count was taken out of the notes (4ec1f94). Fixed 2026-11-14 (`review._ahead`): a desk
  NEXT whose day has gone is no longer told as still to come, and the ending looks ahead only from stories the
  week carried, never one first heard of that evening. Left: hear the first real one on the 22nd.
- [x] **Found in the same run, in The Inquiry:** scripts one line over the cap (15 of 14, 17 of 16) fail both tries
  and air the template; and the stand-in's title from a thread title came out garbled ("What Next for Salting
  Harmony Choir's Thirty-One Voices Warm Up for?"), a stand-in only because the run began after 18:30. Fixed
  2026-11-13: every script schema still shows the model its cap but passes up to two lines over
  (`models.LINE_SLACK`; on the 11-06 and 11-07 nights 16 scripts went back for 1 to 3 lines, mostly the sofa's);
  the stand-in is the story's title cut at a whole phrase, then "What Next?" ("Salting Harmony Choir's Thirty-One
  Voices Warm Up: What Next?").

- [x] **The findings in PROJECT_REVIEW.md** (2026-11-02), fixed 2026-11-03 (1442823, 5337392, 4400242, e55bb8c).
  The archive had recorded every segment when it was scripted, so the ten minutes of buffer at each shutdown
  (and any failed voice or skipped slot) became coverage nobody saw. The writers still make the entry when they
  write, marked `aired: false`, as the next writers have to see what is about to air. The player confirms it
  when the segment finishes (`world.confirm_aired`), and an entry never confirmed is dropped after an hour, and
  at load. Thread beats, guest memories and council results still land at script time: they are planning, or
  facts about the town. Also: `world.save` snapshots inside its lock (an older town could overwrite a newer
  one); exit waits up to 30 s for the workers; a dropped advert's WAVs get their hour from the drop; the
  segment on air no longer counts as buffer for the healthy check; the transition history keeps the last 5000.
  A 6-minute scratch run: 15 written segments aired, 15 entries confirmed, 31 left waiting at exit.
- [x] **A town events calendar**, from the review's extras (agreed 2026-11-02): `calendar.py` built like
  `council.py` and `sport.py`, hand-written annual events plus rules from the date, no model, nothing saved.
  One or two upcoming events per writer, a date for the desk's NEXT, a What's On page in SEVENTEXT. Draft the
  event list for approval first. Built 2026-11-03: 32 events approved by the user (festivals, school terms
  and half-terms, civic dates, anniversaries), each a rule from the year; budget night and mayor-making
  come from the council's meetings, the elections every four years from 2027. It sets canon: the charter of
  14 March 1871, the Mariner's Gale of 9 December 1910, the cannery's last shift on 25 September 1981 and
  Market Day (since 1890). Each writer gets at most two events in the next five days that suit its show,
  nearest first, and is told to invent none (`for_prompt`; not breaking news). The back office's briefing
  (`summary_for_editor`) has the fortnight with full council, the Tides', the rugby's and the darts'
  matches and the auction's return after a weekend (`coming_up`), and the desk may set a NEXT for one of
  those days; `calendar.due` reads the date back for the long-running pool. SEVENTEXT page 180 is What's
  On. Bonfire Night falls on the first council night (Thu 5 Nov); the fortnightly council also lands on New
  Year's Eve and on election day 2027, left for the user to decide.
- [x] **Special nights**, the user's idea (2026-11-03): New Year's Eve and election day get programmes of
  their own, and Bonfire Night too. Draft agreed the same day, built in order. Done 2026-11-03: council
  doesn't meet on New Year's Eve or election day (`council.cancelled`; the meeting is dropped, not moved).
  **Coastwide at the Bonfire** takes 19:00 to 20:00 on 5 November, every year (`schedule.BONFIRE`, a
  variant of Coastwide with its id, chosen by the calendar through `SPECIAL_NIGHTS`). It is all on
  location: the estuary set as the Salting, graded to night (the user picked it over dusk on a contact
  sheet), with a bonfire and, from 19:30 to 19:50 on the clock, fireworks drawn in code
  (`scenes.draw_bonfire`, `draw_fireworks`). Running order: the lighting, a crowd vox pop, Bea Kowalczyk on
  safety, the guy competition, Gordon's forecast from the studio, Dev's renamed parkin, the bonfire
  builders, the volunteers, the cost of sparklers. The writers are told it's on location and where the
  fireworks have got to by the clock (`schedule.on_location`). `NEWSROOM_SPECIAL_NIGHT=1` forces it for a
  test run. A template scratch run at 19:24 showed it live at the bonfire and the fireworks up from 19:31;
  the briefs still need a live run with the model.
- [x] **Christmas Eve, Christmas Day and Boxing Day**, days of their own (the user, 2026-11-07; `christmas.py`).
  A special day has its own grid and its own versions of the regular shows, chosen by the calendar's event
  (`schedule.special_day`; `NEWSROOM_SPECIAL_DAY` forces one, and `--clock "2026-12-24 19:50"` runs a test on
  the day itself). Christmas Eve: Coastwide at the carols on the quay, Hugh's Christmas Tales, The Last
  Ferry's Christmas Eve, Midnight on the Quay. Christmas Day: Morning Tide at seven, the Christmas Morning
  Service, the Christmas Day Swim, Rock Pool's Christmas, Out and About at Christmas, the Mayor's Christmas
  Message, Christmases Past, Coastwide and The Last Ferry on Christmas night. Boxing Day: the Dip, Quayside
  on the sales, Full Time at the stadium (both clubs at home). Found on the way: the writers never got a
  special night's version of its show (`schedule.get` now takes the time), so on Bonfire Night not one
  prompt said it was at the bonfire. Done 2026-11-15: the harbour church (`church`, candidate A, seed 101), a
  place in town all year and where the Christmas Morning Service comes from (the village hall stood in);
  dressed for Christmas from Christmas Eve to Twelfth Night
  (`church_christmas.png`, candidate C; `christmas.dressed`, `backdrops.DRESSED`). Still to come:
  Christmas idents (the new programmes borrow a show's music).
- [ ] **New Year's Eve and New Year's Day**: planned and agreed 2026-12-04 in docs/NEW_YEAR.md (The Last Ferry to
  23:30, then Midnight at the Harbour Wall with a countdown pinned to the clock; New Year's Day the ordinary day
  with versions, the Dip and The Year Ahead). Build the week of 14 December. **Begun 2026-12-05** (`newyear.py`):
  both grids, Midnight at the Harbour Wall with the countdown and the fireworks, the laps budget; its briefs are
  for the user to read before commit. Next: Coastwide's and The Last Ferry's New Year's Eve, then New Year's Day
  (Morning Tide, the Dip, The Year Ahead), then the strokes and the hold's shot. The first outline, kept for its
  detail: The Last Ferry: New Year's Eve, 22:00 to half past
  midnight in place of The Last Ferry and the 23:00 news. Vincent and the house band; a monologue on the
  year; Port Wexley's Year (the most-covered stories, told back by Dana from the archive); guests from the
  year back; Gordon's forecast for the fireworks; Miles at the harbour wall from 23:30; the countdown, the
  Town Hall clock striking twelve, fireworks off the harbour wall. Needs an item the player holds to the
  real clock so midnight lands on the second (the producer only changes shows at segment boundaries), and
  the chimes and the band's midnight number on a listening page first. Reuse `SPECIAL_NIGHTS`, `location`
  and `draw_fireworks`.
- [ ] **Election night: Port Wexley Decides** (build in spring 2027, for Thu 6 May): 22:00 to 02:00. Dana
  anchors, Miles at the count in the Town Hall, Gordon on the swingometer; results declared ward by ward,
  worked out in code like the football (candidates, votes, turnout from a seeded draw on each ward's
  leanings), Helen Strand's seat last. No campaign coverage while the polls are open (07:00 to 22:00).
  Each ward's slate goes to the user for approval first. Still to decide: whether seats can change hands
  (a new councillor needs a voice by ear, and the council roll would change with the date).

- [x] **The 2026-11-02 night and daytime runs, reviewed 2026-11-03** (0481941, 57046c4). The night ran clean: 968
  segments, no filler or templates, and the mood ration held (Dana 18 smug faces on air, none on a closing line).
  Daytime news field reports opened "Good evening" 26 times over two mornings: Dana's card said "evening news
  anchor", and Haiku followed it over the brief; her role and the brief's greeting are fixed. Quayside's loop
  aired one feature four times in ten minutes with no memory; Out and About's six feature angles put an item's
  own angle out of the last four shown; Have Your Say's caller kinds named people, who rang every lap. Every
  looped show now remembers its day, each item sees the earlier ones on its own brief, a caller kind is a
  description, and a call sees every earlier call of its kind. A Quayside scratch run on the fix had three
  businesses over four features. Its "how they began" excerpts were Howard's same hello (now a middle-of-show
  item says none); watch whether the excerpts name the subject.
- [x] **The rolling news writes the quay auction into almost every bulletin.** On the 2026-11-02 night one auction
  headline aired eight times between 10:21 and 10:40, and the 23:49-00:45 news was nearly all "five boats out";
  on 11-03, 76 of 363 news items. Fixed 2026-11-04: the auction is news once, then leaves the news's briefing,
  and a bulletin or report that leads on it anyway is asked again (`writers._auction_on_news`); the news's
  words for it count too (`quay.about_the_auction`). Morning Tide's lead bulletin and six-minute weather
  still repeat in a milder way (40 repeats in 180 items): watch.
- [x] **Coastwide ran the same items every lap** (2026-11-03): its 19-slot loop came round three times with the
  same briefs, and Haiku wrote the same redshank count, roof-survey scam and parking rise each lap though the
  prompt listed them. Fixed 2026-11-04: a brief per lap (`Item.brief` as a tuple, `Show.item`), angles in turn
  for the vox pops, and a near-repeat headline is asked again (`writers._repeated`).
- [x] **The Inquiry thanked viewers for watching Coastwide** (every night 10-31 to 11-02: the briefing has Pat as
  Coastwide's presenter) and **put THE GUEST back in four "other" interviews** (11-03): asked about a returning
  guest, the third call had lost the "NOT them" note. Fixed 2026-11-04: every goodbye names its own programme,
  later asks keep the earlier notes, a returning-guest ask that books someone else is dropped, and The Inquiry's
  films and vox pops can't book THE GUEST either.
- [x] **Silent recording**: VB-Audio Virtual Cable, OBS recording CABLE Output with Desktop Audio muted, and
  monitoring on or off to listen. Don't mute python in the mixer: that silences the capture too. The station
  side is built (2026-11-03): `[broadcast] audio_device` or `--audio-device`, and `--obs` records each
  programme without a second window (`docs/STREAMING.md`). The cable was installed on 2026-11-04. On this PC its
  output is "Speakers (2- VB-Audio Virtual Cable)", and config.toml is set to it. Still to do: point OBS at
  CABLE Output and record a night on it. Done: OBS records CABLE Output, and the 2026-11-05 night's
  recordings came out fine for sound (the user listened, 2026-11-06).

- [x] **The Inquiry and The Panel ran out after ten minutes** on 2026-10-30: items come in near half their
  targets, and each show reached a one-item loop and repeated it (17 "Waiting on the Mud" films, 10 quick-fire
  rounds). Fixed 2026-10-31: both loops are blocks of bare items that take the angles in the show's `briefs`
  in turn, and The Panel books four questions. The Inquiry's guest part two had been written as a fresh
  interview (the producer pointed "cont" at the vox pop before it; now only interviews count), and its "other
  side" booked THE GUEST: "other" items and its films are told not to, and checked after. A scratch run
  (`data/scratch-evening-2026-10-31.log`, from 19:50) filled both: The Inquiry 25 items in 31 minutes with an
  engineer, a councillor and a resident among its voices, The Panel four debates of 150 to 200 s, a vox pop, a
  quick-fire round and a viewer's email.
- [x] **The Panel takes its questions out of order.** The vox pop briefed for the SECOND question took another
  (the third on 2026-10-30, the third again in the 10-31 scratch run, the first on the 10-31 night), and on the
  night of 10-31 the loop after the four debates put the last question (hake and harbour dues) five more times:
  the interview prompt made every item "ONE question THIS ITEM names", so "the week ahead" became hake too.
  Fixed 2026-11-01: a brief's "{q2}" is the second question in its own words (`panel.brief_for`), the viewer's
  email takes the first, and a round that names no question is that round, not a rerun.
- [x] **The Inquiry's "other" voices are THE GUEST again.** On the 2026-10-31 night Helen Strand was in the
  chair for four of the six "other" interviews (slots 123, 125, 130, 135). `script_segment` caught her each
  time and asked again, but the second answer wasn't checked, and it named her too: the interview prompt
  had Pat ask THE QUESTIONS, which are written for THE GUEST. Fixed 2026-11-01: anyone else is asked about
  what THIS ITEM says they bring, the retry names someone else on the story (`_other_voice`), and THE
  GUEST booked a second time fails the item.
- [x] **The day's new stories were all seeded in the small hours.** On 2026-11-01 all eight went between
  00:04 and 03:34 station time (a green bottle, frost on the Salting path, kippers for the Tides), into the
  overnight repeats, and breakfast, the day and the evening had none left. Fixed 2026-11-01: none before
  `[story] seeds_from` (06:00), then `seeds_per_day` (raised to 10) released evenly over `seeds_over_h` (18),
  one every 1.8 hours (`World.seeds_left`).
- [x] **Overlong captions failed whole scripts.** 30 attempts failed validation on the 2026-10-31 night: 7 on
  a field report's or vox pop's `location` past 60 characters, 3 on a reason, 4 on a headline, caption, vox
  pop question or stance. One sent the editor to Sonnet. Fixed 2026-11-01: headlines, captions, locations,
  the vox pop's question and the documentary's stances are cut at a word (`Headline`, `Caption` in
  `models.py`), and the reasons are clipped like status notes. An empty headline (8 that night) still fails
  and gets the retry, on purpose (`test_captions.py`).
- [x] **A pool for long-running stories** (the user's idea, 2026-11-01). Built 2026-11-04 (`world.pool_threads`,
  `[story] pool`). By then the problem had changed shape: the senior editor had the longest stories closed as
  stalled (t220 at 117x, t298 and t338 at 52x) and the harbour wall came back as t372 with none of its history.
  A long story (open two days or covered ten times) whose NEXT names a later day now waits for it: off the
  writers' board and the desk's rounds, never faded for quiet, not counted as live; the writers see a short
  list of what is waiting, the deep-dive shows still take them, and on its day it is back. On the 11-04 town
  it would have parked 8 of 17. Watch on the first night: "to the pool until", "back from the pool", whether
  the board (7 left on the 11-04 town) feels thin, and whether a waiting story still comes back under a new id.
- [x] **Quayside says "this morning's auction" at the weekend.** Fixed 2026-11-01: its briefs say "the latest
  auction", and QUAY FACTS give the day. It airs every day at 13:00, but the auction
  is weekdays only, so on Saturday and Sunday the figures are Friday's (`schedule.py`, its open and the
  quay report's briefs). Say "the latest auction", or name the day.
- [x] **The Inquiry's stock interview is off the story.** Fixed 2026-11-01: Pat to camera on the questions
  still open; The Chamber's is Helen Strand reading the booked vote. The recorder also skips the
  documentary's overnight repeat now (`special.REPEAT_SLOT`). Slot 133 on 2026-10-31 ("Dev Ramachandran on the
  week in town", 20 s) aired in the middle of The Inquiry after two too-long answers; a failed "other" item
  now lands there too. Give The Inquiry a stock item of its own (Pat to camera on the questions still
  open), or skip to the next item.
- [x] **A thread's people only grow.** `desk.py` appends the people the desk lists, so the prompt's
  "at most four per thread" can never shrink a list: t220 has 22 people, t243 21, t248 16. The senior
  editor asked for three a thread in four memos running (all eight on the 2026-10-31 night), and the desk
  said it had complied. Fixed 2026-11-01: the desk's list replaces the old one, and an aired item or a
  merge only fills a list up to `THREAD_PEOPLE` (four). The long lists shrink as the desk next plans them.
- [x] **The auction became a thread.** `QUAY_LABEL` kept the quay off the leads, but an aired auction
  item with no thread opens one (`World.update_thread`): t260 "Quay auction tops fifteen thousand", plus
  four more the desk folded into it. 38 of 159 bulletins and 22 of 104 field reports on 2026-10-30
  mentioned the auction or hake (33 of 166 news items on the 10-31 night). The desk closed t260 on
  10-31, but t313 "...as Auction Takes Fifteen Thousand Pounds" opened the next morning. Fixed 2026-11-01:
  an auction headline may follow a story up but never opens one (`quay.about_the_auction`), and the
  label says "the latest auction", since at the weekend it is Friday's.
- [x] Pocket warned that a chunk passed its 50 tokens ("generation may skip words"), six times on the
  2026-11-01 night. Fixed 2026-11-02: Pocket splits a long sentence only at a comma, semicolon or colon, so a
  dash now becomes a comma and a clause still past 46 tokens gets a comma before its joining word nearest the
  middle (`tts.pocket_text`). All six lines then fit, by Pocket's own tokenizer.
- [x] **A night on the new back office** (Flash, the Sonnet senior editor and fallback, and the first
  night on Pocket voices): 2026-10-30 21:00 to 10-31 12:29, `data/night-2026-10-30.log` and `-b.log`.
  It stopped at 22:05 on a dropped advert's deleted audio (fixed in bc1e28b) and restarted at 22:09 with
  `--clock 19:39`. 941 segments, 0 s filler, no traceback after the fix, no line fell to Kokoro; the
  buffer's median was 661 s. The senior editor broke the convergence: 1 of 31 desk notes said
  "converge" (11 of 24 on 2026-10-29), and the desk quoted its memos back ("Friday 6 Nov kept clear for
  the wall report"). Its memos kept finding date pile-ups and duplicate threads, and merged 4. 16 new
  threads were seeded (6 from guests' loose ends, 5 by the senior editor). "Falling back to" never
  fired; Haiku's 22 failures were first attempts that passed on the retry, and only two adverts gave up.
  Cost, scaled from the earlier nights' bills (DeepSeek's export not checked): about $1.10 over 15h20m,
  Haiku $0.50, Flash $0.29, Sonnet $0.30; about $0.92 for the 12h50m span, against $0.55 (Flash
  without the senior editor) and $2.18 (all Claude). The "documentary" at 18:30 was a 5-minute special
  left over from an earlier run, airing at the next bumper as designed; the nightly documentary aired
  at 21:01. Flash commissioned 9 specials overnight, about one an hour. Full Time had Tamsin at the
  Tides' training and the Lantern's darts, and three Wreckers vox pops at the Quarry Field; its table
  item came round three times. Coastwide repeated only its weather and a bond-letter scam warning (three
  times). The "£" mojibake wasn't in the logs (the console's encoding).
- [x] **Daytime runs, 2026-11-13** (scratch, Fri 13 Nov). Have Your Say from 09:45 ran on the code stand-in
  (the producer had planned before the idle booking): a question cut mid-word, callers off the story and
  repeating each other. The stand-in's question is now cut at a word (`inquiry.cut_title`) and every call
  prompt carries THE STORY and where it stands. Rerun from 08:25: the model booked at 08:30 and the first
  six calls kept to the story, each with its own angle (four "wait", two "now"; three of them leaned on the
  "costed proof"). Quayside looped one brief five times: its interview and feature briefs are now per lap.
  Out and About cycled its feature angles inside 45 minutes (six more) and every review gave three stars
  (the rule now says three is for a mixed visit). Rock Pool: returning-guest notes brought adult news into
  the kids' show (11 extra calls), so it no longer re-asks; a story retold under a new title got past the
  repeat check, so story time is checked at 0.4, not 0.5; the giant and the smuggler's dog examples came
  out of the brief. Not yet seen: ring-backs (the run ended 20 minutes into the phone-in), and whether
  Out and About's places rest a fortnight (needs two weeks of airings).

- [x] **The two nights of 2026-11-14, reviewed 2026-11-15.** Channel 8 from 18:15 on a copy of the town
  (`data/creative-trial/air`), then Channel 7 from 22:02 on the real town for twelve hours
  (station-2026-11-14-2202.log; figures recorded at the review): 703 segments, no filler, every item by the
  model, 13 recordings all with sound, the annals page for 14 November written, Anthropic $0.70. The first real
  cache clear-out removed 2,935 entries (8.3 GB). Found on the Channel 7 night and fixed 2026-11-15:
  - Nobody could move a story waiting in the pool, though four memos asked (6535c73): the desk is offered a
    waiting story the memo names, once per memo, and may move its day (`desk.reach`, `_redate`).
  - The desk planned the same board every half hour, t484 and t513 in 22 rounds of 24 (988e69c): a story is
    planned again only when something has changed for it (`desk.seen`, `Thread.planned_seen`), and a round with
    nothing to do makes no call.
  - The senior editor reviewed an unchanged board every two hours, six reviews (667b999): after the interval,
    only on a new day or once `[story] review_min_pieces` (6) news pieces have aired on the town's stories
    (`senior.moved`). Replayed on that night: four reviews.
  - The desk closed four stories with their endings still to come, and nobody reported them (e8314a8): a close
    whose NEXT names today or a later day is held as resolving until the story is covered (`desk._held`). The
    four (t349, t469, t515, t526) were put back as resolving in the real town by hand on 2026-11-15, with a
    backup (`data/world.backup-2026-11-15-pre-reopen.json`).
  - Also: the tests refuse to start once newsroom has been imported (6be9259), after a test run overwrote the
    real town (recovered); the editors' meeting is told when it is held late (6b3ba34); a timed-out Opus call
    is sent once (34aa3f1).
- [x] **The Channel 7 night of 2026-11-15, reviewed 2026-11-16**, the first on the 2026-11-15 fixes
  (station-2026-11-15-1951.log, 19:51 to 07:51 on the real town): 692 segments, no filler, worst p99 14.2 ms,
  15 recordings all with sound and no silence over 5 s, the annals page for 15 November written, about $0.80 on
  Anthropic (an estimate, scaled by tokens from the 14th's $0.70; two Opus calls for the meeting, a few cents).
  The fixes held:
  - The pool: 14 re-datings carried out from memos (t474 and t476 moved twice in the night).
  - Held closes: t349, t520 and t526 waited for Monday's coverage and closed at 06:58. t517 was held again to
    27 November with a NEXT beginning "Closed:" while it is still resolving (look at that wording). t462 is due
    Tuesday 17.
  - 7 desk rounds made no call (whether the board went stale for it isn't checked yet); 5 senior reviews and 1
    skip ("no review until the town moves").
  - The meeting on a late start said "Evening" and nothing about the afternoon.
  - Parallax on air: the 06:04 fish quay's boats and van moved about 10 px in 4 s; p99 as before.
  - Pictures in shadow: 73 (53 in the evening, 20 at breakfast; every page looked at), none failed;
    a few odd briefs (darts on a pool table, a juggler with a chainsaw, a fender like a sock).
  - "continues thread" 5, "story desk merged" 11, loose ends 10, "has been on before" 44 (26 the night before;
    each costs a second call).
  - Found and fixed 2026-11-16: The Inquiry (a stand-in, Gerald Thorne, as the station started at 19:51) aired five
    13-second template interviews and a template film: the model booked THE GUEST for the other items, copying
    the night's studio interviews above the ban. Two asks made it worse: "NOT Brenda Fisk: a guest very recently"
    alone sent it back to Thorne, and the last ask was what Thorne had said that night. 6 November lost four the same
    way with a commissioned guest. Now the item is restated at the very end of the prompt (`_not_the_guest`), the
    re-ask after any rebooking keeps THE GUEST's ban, THE GUEST out of place is never asked about as a returning
    guest, and one last ask replaces it. Replayed on Haiku from the night's own prompts: THE GUEST 2 times in 63
    interviews first time, against 6 in 18 as it was; films 1 in 22; the last ask 0 in 8 on the two prompts that
    wouldn't move. Every replayed item stayed on t484. Ending the note on "THE QUESTIONS PAT PUTS to THE GUEST"
    brought it back to 8 in 27. Invented guests: 1 in 9 first time, 4 in 8 on the last ask (each joins the town).
- [ ] Still to watch from that list:
  - Whether the board goes stale when the desk skips a round with nothing to do (7 skips on 2026-11-15).
  - The Inquiry on the fix (from 2026-11-16): "booked THE GUEST ... asking once more" and "using template (booked
    THE GUEST" in the log. Dolores Finch came up in a third of the replayed answers, and she sits on The Panel.
  - The harbour church (`church`): offered to every writer since 2026-11-15, chosen by none on 2026-11-15.
  - The breakfast ticker at 06:04 still carried the evening's weather ("Calm Evening, Clear Spells Overnight").
    Fixed 2026-11-27: a weather headline gives way to the next weather's and leaves the ticker 3 hours after it
    aired (`player.TICKER_WEATHER_S`).
  - On the next Channel 8 evening: The Kettle's On on its own set and its new order (the dish out at about 19:57
    and not cut by the hour, the sofa guest at about 19:17, whether "part two" talks as if no time had passed),
    and parallax there for the first time (The Coast Road's stops have layers).
  - The meeting told Channel 8 it "hasn't been on the air yet": true of the real town, which hasn't aired Channel 8.

- [x] Not doing (the user, 2026-11-07): the current routing stays (Haiku live, DeepSeek Flash back office,
  Sonnet senior editor and fallback). A quick side-by-side that day, six live prompts from the town: Haiku
  3-7 s; gemma-4-26b-a4b-qat 6-13 s, generic, American English, a phone-in reply left unnamed; qwen3.6-35b-a3b
  11-19 s, facts wrong (Oliver Fenwick-Hale an MP). All passed the schema. Was: LM Studio provider: thinking is off with `reasoning_effort: "none"` and
  the local bench is done (qwen3.6-35b-a3b the most coherent, gemma-4-26b-a4b
  the fastest, qwen3.8-flash-next the best writer but about 15 s a script).
  Still to do: an end-to-end run through the app's own provider config rather
  than a rerouting script.
- [x] Not doing, as above (2026-11-07). Was: hybrid routing as config: live segments on LM Studio, the story desk,
  editor and specials on Kimi k3. A one-hour trial with a scratchpad reroute
  ran 93 jobs cleanly; sofa chats took about 27 s on qwen3.8 (Kokoro competes
  for the CPU), and the back office would cost about $0.9 a night on k3.
- [x] Done: DeepSeek Flash (thinking) has run the back office since 2026-10-30. Was: try DeepSeek (needs credits and `DEEPSEEK_API_KEY`). `deepseek_pro` (v4-pro, thinking on)
  and `deepseek_flash` are declared in config.toml but not routed; `--route
  claude_sonnet=deepseek_pro` moves the back office to it for one run. On 2026-10-28 prices
  (third-party listings; confirm on the console) v4-pro is $0.66 in / $1.98 out per million
  off-peak, double at peak (01:00–04:00 and 06:00–10:00 UTC), against Sonnet 5.5's $2 / $10: the
  back office is where it could save (Sonnet was about $4.80 of a $5.20 day on 2026-10-27).
  Flash, about $0.15 / $0.60, is dearer than Haiku 5.5 live. First a dry desk plan on the real
  world, to set beside Sonnet's ten right merges, then a scratch hour with a special and the
  documentary commissioned; judge the desk plans, the special and the documentary by reading.
  Done 2026-10-28: Flash (thinking on) ran the back office for an hour for $0.043 (the DeepSeek
  export matched our logs; reasoning bills as output; 43% of input was its own cache hits), against
  about $0.45 for Sonnet's first 40 minutes that night. The desk merges were sound on all three
  models (v4-pro put the Harrow Street letter, t126, into the baker's petition rather than the
  fire-station thread, and that's defensible: the baker's petition *is* the second-engine
  petition). Flash's first documentary section recited the world brief. The all-Claude baseline
  night (2026-10-28 19:43 to 10-29 11:13, data/measure-2026-10-28.log) cost about $2.60 at list
  prices: Sonnet about $2.20 for 89 calls, Haiku about $0.40 for 692. The DeepSeek night
  (2026-10-29 19:26 to 10-30 08:21, data/measure-deepseek-2026-10-29.log; a Claude desktop update
  closed the terminal tab running it, so run long nights in their own window) cost $0.55 over
  12h50m against $2.18 for the same span of the baseline: Flash $0.23 by DeepSeek's export (which
  matched the log to the token; peak hours, 01:00–04:00 and 06:00–10:00 UTC, double Flash too and
  were half its bill), Haiku $0.32. No call failed for good and nothing fell to filler; Flash's median
  call was 8 s (54 s at worst, unseen behind a 10-minute buffer). Flash commissioned 9 specials to
  Sonnet's 4 and raised a breaking story, but made 12 merges to 17 and steered 11 of 24 rounds onto one
  council meeting (Sonnet 1; Sonnet instead held the same eight threads all night). Neither desk could
  open threads once the board passed `max_open_threads` (8; 11 to 17 were open, so the prompt said
  "seed at most 0"); Sonnet's 3 came in its first two rounds. Built 2026-10-30: Sonnet as the fallback
  for a call DeepSeek fails, and the senior editor (`senior.py`) every two hours. The back office moved
  to Flash in `[llm.routes]` the same day (`--route deepseek_flash_think=claude_sonnet` puts it back
  for a run). Next: a night on it, to see whether the memo breaks the convergence and how often the
  fallback fires.
- [ ] Split the reusable backend from Port Wexley when the entertainment channel starts: plan in
  `docs/ENGINE.md`. Until then, keep town details out of the mechanics when touching a module.
  The first split is made (2026-11-07; docs/ENGINE.md, "The first split"): Channel 8's shows live in
  `entertainment/` and reach the engine through registries by show id. Left: the engine's own repo, once the
  boundary settles. Worth doing with it (a review, 2026-11-26): a show's 20-odd registrations
  (`PROMPT_HOOKS`, `CHECK_HOOKS`, `SEAT_HOOKS`, `LINE_CAPS`...) in one declarative object, so `undo()` can't miss one.
- [x] Claude on the `anthropic` route: Haiku live and Sonnet as senior editor since 2026-10-26. Benched 2026-10-26 on the Kimi bench
  prompts (the route now takes `thinking` and `effort` from `extra_body`, plus
  timeout and retries): Sonnet 5.5 passed 20/20 and writes at least as well as
  Kimi, with real quotes and jokes, and its story desk moves stories on instead
  of restating the next step; 5 s live, 7 s for the desk with thinking. Haiku 5.5
  wrote lively live scripts (12/12, 3.5 s; one empty headline), but its story
  desk listed more than 4 `people` (now fixed: the anthropic path shares the
  validation retry and the desk prompt states the limit, so it passes first
  time), and with thinking off its editor re-commissioned the aired "Same Ink"
  special both times, so keep Haiku off the editor. Claude counts about twice
  Kimi's input tokens for the same prompt (the schema goes into the prompt).
  `claude_haiku` (live) and `claude_sonnet` (desk, editor, specials) are the
  routes since 2026-10-26, with the story desk every 30 minutes
  (`plan_every_s = 1800`, 48 plans a day), until DeepSeek is benched. Estimated 24 h: about
  $3.40–4.35 on that mix against $8–9.50 on Kimi. The story desk is the biggest
  item on both (72 plans a day at `plan_every_s = 1200`, about $2 on Sonnet);
  hourly plans would take Claude's day to about $2.10–3.00. Measured on the
  2026-10-26 night (see Done): about $3.70 a day, about $2.80 with the editor every 30
  minutes. Next: the DeepSeek bench to compare. The back office could use the Batch API
  at half price.
- [x] Price the calls the app abandons (2026-11-07: a timeout is `LLMTimeout`, its row has an `estimate`, prompt
  from its length, `max_tokens` the ceiling, times the SDK's sends; LLM USAGE adds "plus N unanswered"). Was: Since 4ba630a a timeout is already a row
  in the `--log-llm` file (with its error) and a `failed` call in LLM USAGE, but
  with no token counts: the reply never arrives, yet providers bill it in full.
  On the 2026-10-25 night Kimi billed 77 k3 calls ($3.18) where the log showed 23
  (each desk timeout was sent twice by the SDK retry; k3 now has
  `max_retries = 0`). Left to do: an estimate for those rows (prompt size, and
  max_tokens as the ceiling), or a check against the provider's dashboard.
- [x] Dropped with Kimi (2026-11-07: dearer than Haiku, Sonnet and DeepSeek). Was: Kimi sometimes writes a spoken line over 900 characters (Miles) and the
  script fails validation once; the retry usually works. Status notes are now
  clipped on parse (`models._clip`); spoken lines aren't, since cutting speech
  mid-sentence is worse than a retry. (Kimi doesn't get the JSON schema
  enforced; `writers._keys_hint` spells out the keys, and the schemas accept
  `speaker_id`, per-line guest details and "female"/"male".)
- [x] Pocket TTS, what's left (2026-11-07: visitors' clips done; throughput is fine, 0.30x real time on the
  11-06 night with the buffer never under 156 s, so no second Pocket thread). Tried 2026-10-30 against Kokoro, Qwen3-TTS, Chatterbox and NeuTTS
  (samples in data/voice-samples/tts-bakeoff/): the user chose Pocket (Kyutai, CPU, 0.23 RTF on one
  thread, cloning from a few seconds of audio). Wired in that night: presenters clone their own Kokoro
  voices (judged more natural by ear), the local guests clone DramaBox clips since 2026-11-01 (24 of
  them, `assets/voices/`, `voices.toml`), cast by gender and age. Pocket ignores `speed` but keeps its
  reference's pace, so a voice is quickened by stretching its clip (Tamsin's, 8%, pitch kept). Left:
  visitors' clips (`.a.wav`, they're still Kokoro's American voices); and throughput if the buffer
  runs short, since lines are voiced one at a time (Pocket is single-threaded, so two could run on
  two cores if its model state is safe to share). Weights are gated (accept the terms on
  huggingface.co/kyutai/pocket-tts, then `hf auth login`) and CC-BY-4.0.
- [x] **Two stations on one world** (a review, 2026-11-26): `world.save()` writes a station's whole town
  from memory, and its locks are only within one process, so a second station (`--channel entertainment`, LAUNCH.md
  "How it would go out") on the same `data/world.json` would overwrite the first's threads, people and bookings,
  and the other way round, without a word. Done 2026-11-27: `newsroom/townlock.py`, an OS lock on
  `<world>.lock` claimed before anything touches the town; a second station waits 90 s (a closing one's exit
  save) and exits with code 3, naming the holder; every `world.save()` and the creative editor's `review` claim it
  too, so a module's CLI can't save over a town on air. A scratch or
  copied world is another file, so unaffected. Tried with two stations on one copy. Still open: running both at
  once needs one process for both, or the world split (and the cache, tip-line and kill switch are shared too).
- [x] **Pocket lines that run on** (2026-11-24 and 25): a line that reaches Pocket's maximum generation length
  ends still sounding or babbles. Seen three times: Marina Row slot 112 (24th), The Inquiry slot 64 and The Last
  Ferry slot 193 (25th; 21 words in 17.4 s). Done 2026-11-27: Pocket logs "Maximum generation length reached
  without EOS" exactly then (8 times in 18 nights, once for each of the three); `tts._pocket_speak` listens for it
  while a line is voiced and raises `RanOn`, `synthesize` does the line once more with Pocket (its sampling varies:
  the two 25th lines, six takes each, never ran on again) and gives it to Kokoro if that runs on too. A forced
  overrun on the real model was caught, retried and handed over. Not a words-a-second guess: the warning is exact.
- [ ] **The cost against LAUNCH.md's "$1-2 a day"**: check a real night's bill on the consoles before the Ko-fi
  goal is set. 2026-11-25's Channel 7 night (12 h): Haiku 495 calls, 4.12 M in (1.85 M from the cache) and 290 k
  out; DeepSeek Flash thinking 97 calls, 920 k in and 297 k out; Sonnet 8; two other Anthropic calls. Prompts grew
  that week (Haiku's seven-night mean was 3.31 M in); the pool change of 2026-11-26 should bring the back office
  down.
  **Checked on the consoles 2026-12-06** (both bill by UTC day, which is the town's in winter). The night of
  12-05 (Channel 7, 21:05 to 09:05) cost about **$1.20**: Haiku $0.41 (517 calls), Sonnet $0.58 (10 calls: the
  senior editor's review about $0.085 each, every two hours while the town moves, and the meeting's three), DeepSeek
  about $0.20 (84 calls), Opus about $0.03 (the creative editor's two). Rates taken from the clean slice of 12-06
  00:00 to 09:55, when only the station ran, and checked on the 12-02 evening: per million tokens weighted as
  Anthropic prices them (input 1, cache read 0.1, 1-hour cache write 2, output 5), Haiku $0.10, Sonnet $2.0,
  DeepSeek about $0.12. A live programme hour costs $0.08 to $0.17, an overnight hour of repeats about $0.02.
  Round the clock (18 to 19 live hours) that is about **$2.50 to $3 a day for Channel 7**: Haiku about $1.2, the
  senior editor and meeting about $1, DeepSeek about $0.4; Channel 8's evening adds perhaps $0.50 to $1. The 30 days
  to 12-06 billed $99.64 at Anthropic, and DeepSeek $6.56 in November and $1.93 in December to the 6th, but most of it is one-off work (11-23 $27.41 and
  11-26/27 $25 of Sonnet: the TV movies), not running. **Over LAUNCH.md's $1-2.** The lever is the senior editor
  (Sonnet, effort high, a 28 k-token board each time, never cached as its calls are two hours apart): every three
  or four hours, a lower effort, or Flash. Decide before the Ko-fi goal is set.

## Done

- 2026-10-30 Rock Pool at 16:00 (`docs/SHOWS.md`): children's television with Poppy Tregenza (`kids`), six years
  teaching Year Two at Saltby primary, and Gully (`gully`), the herring-gull puppet on her arm, who speaks
  for himself. Both chosen on a contact sheet (A of three, with the herring-gull Gully) and by ear: Poppy
  af_bella, Gully `bm_fable@puppet`, Fable spoken slower and raised a third (`tts.PUPPET`), so no guest
  loses Fable. Gully is drawn in code (`sprites.draw_gully`): a crown, a grey back, an orange-ringed eye,
  a lower beak that drops as he talks, a bob in his puppeteer's hand. In the studio throughout, on a set
  painted in code (`studio_kids`) with Poppy, Gully and one visitor's seat: the make, an animal visitor,
  letters and drawings, story time with Hugh, a guest with a job children love, Gully's poem. No ad
  breaks, no news, no threads, no grown-ups booked back for their loose ends; its canned pieces are Poppy
  and Gully's. First runs (scratch, `--clock 15:52` and `15:57`): a paper-plate owl, Biscuit the lifeboat
  cat, letters from Lily (six) and Oscar (five), Hugh's giant who built the harbour wall "in a curve, like
  a smile". Fixed from them: Poppy and Gully's back-and-forth ran past a bulletin's ten lines, so two makes
  and a story fell to Coastwide's canned links ("your money"), and two visitors past an interview's
  sixteen; their pieces and visitors now take 24 lines (`ChatterScript`, `ChatterInterviewScript`) and
  have canned ones of their own. A visitor's dog was taken for the guest, twice: the animal never is.

- 2026-10-30 Out and About at 15:00 (`docs/SHOWS.md`): Meg Trethewey (`travel`), late 40s, twenty years a
  ranger on the Greymouth coast path (A of three people on a contact sheet: red waterproof, a greying
  plait), presents days out, culture and food, all on location: her pieces to camera are field reports
  with no studio to hand back to, features have a local showing her round, and a new `review` item
  (`ReviewScript`, `outabout.py`) visits a place to eat or a show and gives it stars out of five, on a card
  that goes up as she gives them. The town keeps the reviews (`World.reviews`): a place rests a fortnight,
  an older one may be revisited, and on Coastwide an owner reviewed in the last week may answer back.
  Light, but not the news: no big running story, no threads, and breaking news never sends Meg. A canned
  piece is Meg alone, and isn't remembered. Her voice is provisional (af_river, British). First run
  (scratch, `--clock 14:52`): the Gull's Cove walk, the Gull's Nest tea room (four stars, honest about the
  slow service), the Wexley Players, Dev Ramachandran's soup from the market shed, a choir, the estuary
  hides. Fixed from it: the verdict repeated the stars ("Four stars: ...") under the drawn stars, places
  ended ", Port Wexley", a feature's location and caption over 60 characters each cost a retry (now cut at
  a word, for every show's features), a rehearsal feature was followed by a review of the same play
  (the amateur dramatics are the reviews' now), and two reviews a lap at about 50 s each would have made
  about nine places an afternoon (now one a lap, with the targets at 150 s, for four or five). The
  fortnight's rest now covers every review, not only the eight shown to the writer.

- 2026-10-30 Have Your Say at 10:00 (`docs/SHOWS.md`): Jonah Pike's news phone-in. From 08:30 `phonein.py`
  books the day's question, the studio guest at the heart of it and four to six kinds of caller with
  different views; each call takes the next in turn (a second lap brings someone new with a new point),
  and someone who rang on an earlier day may ring again. A new `call` item (`CallScript`): the caller is
  cast like a vox pop's passer-by, voiced through a telephone band (`tts.telephone`, 300-3400 Hz), and
  shown as a box with their name, where they're ringing from and their voice's waveform, while the studio
  guest stays in the armchair all hour. A call files under the question's thread without moving it and
  never opens one. Dana reads the headlines from the news desk; Jonah does the travel with the tides.
  A viewer tip can become a caller. First run (scratch, `--clock 09:40`): Flash booked the harbour's
  missing £410 phone bid with Ivy Marchetti and six callers (Bernard Moss the sailmaker, the Kessick Bay
  bidder, Dolores Finch, Dev Ramachandran, a retired accountant, a young fisherman); the first six calls
  took them in turn and Ivy answered in five. Fixed from it: calls ran about 55 s to a 100 s budget (now
  130), the second lap repeated the first word for word (Tomas Reid came back as Tomas Reilly), the caller descriptions were cut at 140
  characters, and "Harbour Row, Port Wexley" didn't fit the box. A sample call is in
  `data/voice-samples/phonein-first-call-2026-10-30.wav`.

- 2026-10-30 The Panel at 20:30 (`docs/SHOWS.md`): Dana Ferris chairs three panellists on three questions,
  booked in idle time from 18:30 (`panel.py`) to disagree (an official, a worthy or a business, a resident),
  never tonight's Inquiry story or guest; a stand-in lineup covers a failed booking. Each debate is an
  interview item with `PanelScript`: every panellist's line carries their name, so each has their own
  voice, caption and seat at the long desk (`studio_panel`, painted for now). A question from the public
  (a vox pop) leads into the second debate. The documentary still opens the news at 21:00, and the
  programme card puts it in that line. In the first trial one debate took all three questions; the
  writers are now told one question each.

- 2026-10-30 Quayside at 13:00 (`docs/SHOWS.md`): Howard Lanyon (`business`), thirty years the Harrow Street
  bank manager (look B of three: silver hair, a grey beard, a navy blazer), on the morning's fish auction,
  a business in the armchair, the jobs board, prices and a local firm. `quay.py` works the auction out
  from the date like the scores: twelve boats, twelve species in season, rough days that keep the small
  boats in, prices that rise when the landing is thin, and last week's for comparison; every writer's
  briefing has a Quay line. Haiku's trial items kept to the figures exactly. Voice provisional (see Art).

- 2026-10-30 The Inquiry at 20:00 (`docs/SHOWS.md`): Pat Holloway on one story in depth, chosen from
  18:30 with its questions and guest (`inquiry.py`), then 20:30 is news until The Panel is built. In a
  trial on the real town Flash chose the cannery slipway names, Pat pushed ("That's not quite what I
  asked") and Marjorie Pell admitted the families were written to after the decision. Its bumper
  uses the news arrangement; its own is for when the station sound can be heard.

- 2026-10-30 Small fixes and the thread cap.
  - New stories: `[story] max_open_threads = 8` only ever decided whether the desk could seed, and the
    writers keep 11 to 17 threads open, so on both measured nights it was told to seed none. Now the
    desk may seed one a round (two while fewer than `thin_board = 8` are open), and the desk and the
    senior editor share `seeds_per_day = 8` (`world.seeded`, `world.seeds_left`). The board's size is
    still `max_live_threads` and fading.
  - The title match (`world.same_story`) revives a faded thread only on three-quarters of the shorter
    title, and prefers an open thread on a tie: on 2026-10-28 "Lifeboat crew asks small boats to wait
    for daylight" revived a faded harbour-wall thread on boat, crew and wait.
  - Every exterior's sky is found on a thread at start-up (`backdrops.warm_skies`, 38 in 0.7 s), not
    on the frame a backdrop first airs.
  - Haiku's empty headline needed nothing: a headline must have four characters since 5e5eb87
    (2026-10-26), and none was empty in about 2,100 scripts since.

- 2026-10-30 Tamsin Jago, Full Time's reporter (`sport_reporter`): twenty-five, Port Wexley born, played
  for the Tides' women's side; long dark brown hair, a green waterproof and a Tides-blue scarf (look A of
  three on a contact sheet). She goes live from Tidewater Stadium and from a darts pub (the darts desk
  piece became her report) and asks the Wreckers' supporters at the Quarry Field, so the new backdrops
  are used and Miles is off Full Time (he was on three shows an evening). The field scene draws whoever
  is out on location (`View.reporter`, `models.FIELD_REPORTERS`). Haiku's trial darts report and Quarry
  Field vox pop chose the right backdrops and kept to the darts facts. Voice provisional (see Art).

- 2026-10-30 Coastwide remembers its evening (`writers._show_so_far`), as the breakfast sofa remembers its
  morning: each links, feature, interview, vox pop and consumer item sees tonight's items on the show
  (the last 30) and how the last four of its own kind began, and the goodbye gets the list for its nod.
  In the recorded hour of 2026-10-29 the chip-shop vox pop came round five times in eleven, Dev's
  starter three times, and Biscuit the cat, the darts, the estuary birds, the rogue roofer and Oliver
  Fenwick-Hale twice each. Against that hour's real archive Haiku then wrote four vox pops on four new
  subjects (shop windows, Friday nights, late October, the covered stalls); one feature in four was the
  darts again, and the links' odd fact still leans on the Town Hall clock (a landmark in the briefing).

- 2026-10-30 Special and documentary sections, after reading Flash's ten pieces from the 2026-10-29 night
  (lively, with real voices: "They don't read like a memorial. They read like wages."). Four faults, three
  of them the prompts': a thread's planned NEXT step is marked as not yet happened (it had been told as
  done, "on Saturday she called at Winifred's" on a Thursday, or foretold by a guest); each section gets
  what the piece has already said (`special._already_said`, up to 2,500 words; the documentary had
  restated "eighty-one years on Harbour Row" in five of eight sections, and Sonnet repeats itself too);
  a section gets only the location's name, as told not to Flash still recited the description ("the
  horseshoe of desks" in five specials); and a speaker label written into a line ("Dana: Tonight, ...")
  is stripped before it's voiced (`special.spoken`). Three trial specials on the real town came out
  clean. The standfirst takes up to 180 characters (three lines of the title card hold about 200 in
  Bahnschrift) and is cut at a word past that, so Flash's 141-150 no longer retries the whole outline.

- 2026-10-30 A senior editor and a fallback for the back office. A provider with `fallback` (both
  DeepSeek back-office providers: `claude_sonnet`) hands a call it fails, unreachable or twice invalid,
  to that provider once, from a fresh prompt (`fallback_from` in the call log); not when NEWSROOM_LLM pins
  a provider. The senior editor (`senior.py`, task `senior_editor` on Sonnet, `[story] review_every_s =
  7200`) reads the whole board and the desk's last dozen rounds (`world.desk_notes`), merges duplicates,
  may open one story past the desk's cap, and leaves a memo the desk reads every round until the next.
  Dry run on the real town: it named the four threads converging on the reserves line and the 6 November
  finance meeting and gave each another way on, asked five restating threads for a real event or
  closure, and opened a charity harbour swim from a guest's loose end (10 s, about $0.02 a review).

- 2026-10-30 On-screen text is drawn at the window's size in Bahnschrift (`scenes.present`): text is laid
  out on the 320x180 canvas but queued and drawn over the scaled frame, since viewers found the 8 px
  Consolas scaled 3x hard to read. `logo.py`'s audition sheet renders the canvas alone, so it shows no
  text.

- 2026-10-30 Pieces know their place in the show (`writers._PLACE`): Full Time's and Coastwide's openers
  welcome, the middle pieces don't welcome or say goodbye (Coastwide never trails itself as "next"), the
  Last Ferry leaves goodnight to Vincent's close, and the rolling news has no sign-offs. On 2026-10-28
  every Coastwide middle link welcomed viewers again, and about one bulletin in four said goodnight.

- 2026-10-29 Full Time's own arrangement of the station tune and a new breaking sting, chosen by ear on a
  listening page. Full Time ("sport" voicing, a tone up and 15% quicker): a 70s synth lead in octaves, a
  pulsing root bass and four on the floor (`SPORT_STYLE = "drive"`, over funk and disco). The sting drops
  the brass for the news ident's vibes and Rhodes in minor, a low piano hit and a clock ticking under the
  chord (`BREAKING_STYLE = "vibes"`). Fran keeps `af_jessica`. Stems `ident_sport.wav` and `breaking.wav`.

- 2026-10-28 Full Time has more than the Tides: Port Wexley RFC ("the Wreckers") in Coastal Counties One
  on Saturdays (`rugby.py`: tries, conversions, penalties, bonus points) and the Wexley & District pub
  darts league on Tuesday and Thursday nights (`darts.py`: nine games a match, a point a game, the
  regulars' 180s and checkouts), worked out like the football so every show agrees. Both are in every
  writer's sport line and in the sports desk's facts, and Full Time covers them before its order wraps;
  the darts gives a fresh result most weekday evenings.

- 2026-10-28 The story desk merges duplicate threads (`StoryPlan.merges`, `world.merge_thread`): one
  story under different titles folds into the thread it keeps, with its beats, coverage and people;
  its archive entries and specials point there, and a later follow-up of it goes there too
  (`Thread.merged_into`). The prompt asks for every duplicate: worded "most rounds have none", a dry
  run on the real world merged 3; asking for each, 10, all right (four fire-engine threads into
  t058, the harbour wall's two into t116, three "boats out early" fillers into one). The desk's
  next steps are clipped at 300 characters instead of failing the plan (a Sonnet retry each time).
- 2026-10-28 Guest memory follow-ups. The story desk sees the five newest loose ends guests left and
  may seed one as a news thread (`NewThread.from_guest`): the guest joins it, and their loose end
  is spoken for, so a chat show won't also ask. A writer who books a remembered guest of their own
  accord (not the offered return visit, not the guest staying on the couch) is asked once more with
  what they said before, and their loose end if one is waiting; asked, it is used up.

- 2026-10-28 A new story continues the thread it already is (`world.same_story`): when a news
  writer leaves thread_id empty, a headline sharing three telling words, and 60% of the shorter
  title's, with an open or faded thread's title follows that thread up (a faded one revives).
  Breaking news still opens its own. Replayed over the 160 threads of 2026-10-27: 38 would have
  joined, near enough all the same story (the market petition, the estuary tide, the fire engine
  twice word for word). The writer logs "continues thread".
- 2026-10-28 An outage's canned scripts (`Segment.fallback`) are not replayed from the cache or
  repeated overnight: a six-minute outage's interview aired seven times. The night's 16 were
  marked in the cache by hand.

- 2026-10-28 Hugh Tremayne (`historian`), approved on a contact sheet: a former history teacher in his
  sixties, white hair receding, round glasses, a brown corduroy jacket and a mustard tie. Voice
  `am_santa` (out of the guest pools) with British pronunciation at 0.92: presenters can now have
  their own `speed` and `lang`. He presents the documentaries on the town's history; Miles keeps
  those on a running story (`documentary.presenter`), and a section line the model gives "reporter"
  in a history piece is his. He is a character of the town, saved with the world, for the
  entertainment channel planned in `E:\programming\mini-TVChannel` too.
- 2026-10-28 What documentaries establish is canon for the rest of the station
  (`World._history`). The story desk, the editor and the documentary editor see the last five in
  full: each standfirst and up to four background facts. Every writer's briefing lists the six
  newest background facts dated before their documentary (the town's founding in 1871), in the
  cached head; what a documentary expected to happen ("Scheduled: ... on Thursday") stays with the
  desk. The night's documentary repeats overnight (`[documentary] repeat_at = "02:00"`) after the
  first test card from then, from its cache entry, labelled REPEAT, once, and only if it aired
  within twelve hours; a repeat is not recorded as an airing, so it can't block the next evening's.
- 2026-10-28 Sport. Fran Kellaway (`sport`, a former county footballer in the Tides' blue track top)
  fronts *Full Time*, fifteen minutes from the sports corner at 18:45 before *Coastwide* (headlines,
  Miles at a ground, a guest on the sports desk, the league, then supporters and the smaller clubs,
  and the games coming up), and the sport in the news once in three loops (`T.sport`, about every half
  hour). Every score, scorer, fixture and table position comes from `sport.py`, and every writer's
  briefing has a line on the Tides. *Full Time* is light (no threads), isn't repeated overnight, and
  has no big-running-story line. Fran's voice is `af_jessica` (kept by ear over seven others, 2026-10-29).
- 2026-10-28 Seventeen more costumes, approved on a contact sheet: the publican's bar towel, the
  docker's donkey-jacket yoke, the lighthouse keeper's white peaked cap, aprons for the stallholder, the
  groomer and the lamp-oil maker, the ghost-tour guide's dark coat, the sea-glass collector's anorak, the
  milliner and shoemender folded into the tailor and the cobbler, the pasty maker into the chef; and
  for sport the bowls whites, the rowing and swimming clubs, a referee in black and the Tides' blue.
  The sport and outdoor rules come last, so a coach driver or a ticket collector keeps their uniform.
- 2026-10-28 Gestures, approved on a contact sheet: whoever is talking brings a hand up (about 1.6 s in
  every 5.5, every third time pointing), and whoever has been quiet a moment nods (the head dips one
  unit, about every 4 s), each on their own beat. The mouth the player already passes says who is
  talking (`sprites._gesture`), so every set has them; `draw_character(gesture=...)` fixes one for a sheet.
- 2026-10-28 The schedule can start a show on the quarter ("18:45"): show changes, a show's end, the
  test card's next start and "Later on Channel 7" follow it, and the announcer says "a quarter to seven".
- 2026-10-28 Guests remember. Every guest script (interview, couch, consumer, feature) has
  `guest_memory`, one line on what we learned, and `ask_next_time`, usually null, written in the same
  call. They go on the person (`Person.memories`, the last four; `loose_ends`, broadcast clock,
  forgotten after a week). Once a loose end has waited 12 hours of air time, a chat-show interview on
  *Morning Tide*, *Coastwide* or *The Last Ferry* is offered that guest back (`writers._return_offer`:
  what they said last time and what to ask), once a day per show (`world.guest_returns`), never
  someone among the recent guests. Booking them uses the loose end up. A guest chat no longer
  opens a news thread, so this is where it goes: Hollis Byrne's Saturday stadium gig, Maureen Tapp's
  shortbread tin.
- 2026-10-28 A news field report is offered up to four QUIET STORIES (`writers._quiet_threads`): open
  threads the briefing's five don't show, minus Miles's last three and any he has reported from the
  scene, those with a planned NEXT first and then the longest quiet. It picks one up before starting
  a new story. Told to leave Miles's last three alone with only five to choose from, field reports
  had opened 35 threads on the first evening run, among them four on the second fire engine and five
  on the estuary tide in the wind. Not on the light shows, which can't open a story anyway.
- 2026-10-28 The light shows (*Morning Tide*, *Coastwide*, *The Last Ferry*) follow stories up but
  never open one: every segment type, field reports included, not only guests. Breaking news still
  opens its own thread whatever is on. On the first evening run 44 of the 108 open threads were
  Last Ferry and Coastwide guest chats (Priya Anand's cat, Sadie Quill's rabbit) and five were
  breakfast field reports.
- 2026-10-28 Threads fade off the air when they stop moving (`world.fade_threads`, run before every
  segment and every desk round). The windows are hours of air time since the last beat
  (`moved_ts`, broadcast clock): 8 for a one-off covered once or twice, 24 for most, 12 when
  resolving, 72 at a peak. Past `[story] max_live_threads = 40` open, the stalest fade too, never a
  peak or a story that broke in the last two hours. A faded thread leaves the writers' and the
  desk's boards but stays in the list (now 120, closed then faded evicted first). It comes back on
  a follow-up, or when the desk revives it: the desk sees the five most recently faded, and threads
  GOING QUIET six hours before they fade, to give them a next step or close them. The documentary
  can still pick a faded one. The first evening run left 108 open, nothing ever retiring them; a
  world saved before this gets a full window from load, and `python -m newsroom.world fade [--dry]`
  retires such a backlog by its dates (never while the station runs: it saves the world).
- 2026-10-27 `--clock` moves the town's day too: the day roll (`world.roll_day_if_needed`), the
  writers' "Today is" line and the segment cache key read the broadcast clock, not the real date.
  A run started at `--clock 18:30` at 22:50 had been due to turn Wednesday at real midnight, about
  20:10 on air, with a fresh day's desk break and documentary. The LLM call logs keep the real date.
- 2026-10-27 Art fits: the water shimmer only touches the art's own water pixels inside the `WATER`
  rects (`backdrops._water_mask`, from the day picture), so it keeps off the loading dock's containers,
  the slipway's ramp and boat, and the cannery's quay; the slipway and estuary rects now take in all
  their water (the slipway's channel, the estuary's pool). The fire station's drill tower is one window
  bay shorter in its day and night art, so it clears the clock box. The lighthouse beam already started
  at the lamp. Costumes for the town's trades (`sprites.COSTUMES`, approved on a contact sheet): bib
  aprons in a trade's colours (leather, chip-shop white, coffee, ink, canvas, mechanic's denim), hi-vis
  vests, a tailor's tape measure, a club scarf, a peaked cap for taxis, tickets and the post office,
  the sweep's soot, the clockmaker's loupe; the MP gets the suit.
- 2026-10-27 The loading dock redrawn in ComfyUI (Qwen ref-latent, day seed 101, night seed 404, chosen
  on a before/after sheet) with the whole crane in the picture, its top at y 22, clear of the clock.
- 2026-10-27 The sports corner set, `studio_sports` (Qwen seed 202, picked from four): a small sports desk
  the presenter stands behind (host mark (92, 144)), a swivel chair for a guest (228, 150), the stadium on
  the big screen, a results board, the trophy cabinet and scarves. No show uses it yet (see Sport).

- 2026-10-27 *The Last Ferry*'s couch and house band. The hour order now has a shorter second guest after
  each main guest's two parts (`Item.target_s`, 100 s, part `couch`), and the main guest stays on for it:
  the producer tells their second part not to say goodbye (`stays_on`), and the couch script names the
  speaker on each guest line (`CouchScript`), so the two guests talk to each other as well as to Vincent.
  They sit side by side on the couch (`guest_near`, `guest_far`), and the close shot finds whoever is
  talking. Seen on a scratch town: Dougal Crane came on, and Ivy Marchetti, the harbourmaster, teased him
  about the oars he lent. The house band is a jazz trio on *Beacon* (`jingle.band`: piano, upright bass,
  brushes, no brass), chosen by ear: `walkon` plays each new guest on, `button` comes back from a break,
  as a silent first line (`assets.band_line`). Stems with `python -m newsroom.station_audio --band`.
- 2026-10-27 Specials have an air time: a finished special waits for the first news bumper from the next
  top of the hour that airs specials (`schedule.special_slot`, `work["airs_from"]`); overnight it still
  airs after the next test card.
- 2026-10-27 Model-written continuity (`continuity.make`, route `promo`, in healthy idle time): a trail for
  each finished special and tonight's documentary, valid until it airs ("Tonight at ten o'clock on
  Channel 7: a special report, Two Engines or One?", with the time and title from code and the pitch from
  the model, or the standfirst without one), and up to four community notices a day from the open
  stories (`[continuity]`, every 45 minutes), addressed to the public and valid until midnight.
- 2026-10-27 Guest casting: scripts give `guest_age` (young, middle, old) and `guest_accent` (british,
  american) beside the gender, normalised from whatever the model writes. Age sets the voice's speed and
  the look (grey hair for the old) and lets an old man get `am_santa`; nine new Kokoro voices widen the
  pool (af_sarah, af_nova, af_sky, af_jessica, af_river, af_alloy, am_adam, am_echo, am_santa), and
  bf_isabella is the continuity announcer's alone. Local guests get Kokoro's British pronunciation
  (`[tts] british_guests`, chosen by ear; a second pipeline shares the model). Guests already cast keep
  their voices. A missing `ANTHROPIC_API_KEY` is now "unavailable" (templates) instead of a crash.

- 2026-10-27 Channel 7's station sound and logo, for the first stream. An original five-note tune
  (*Beacon*: C G C E, then a held G, `jingle.py`) chosen by ear from four. Every show plays it in its own
  arrangement: news on vibes and Rhodes (the code render was preferred to the Stable Audio 3 takes),
  breakfast glockenspiel and marimba, Coastwide strings and funk bass, The Last Ferry lounge piano, and
  breaking news brass in minor. Stems in `assets/music/` (`python -m newsroom.station_audio`); `assets.py`
  bakes the bumpers, sting and bed from them and rebuilds one older than its stem. The bed is a Stable
  Audio 3 Medium take (vibraphone and Rhodes, 87 s, looped). Brass and timpani for the news were turned
  down; SA3 restyles of the code tune changed its notes (it was checked note by note), except at low noise.
  The logo (`logo.py`, approved on a contact sheet) builds a piece on each note in the bumper and idents,
  sits on the filler and test cards, and a corner bug shows during programmes.
- 2026-10-27 The evergreen pool (`continuity.py`): a gap runs ident, advert, card, advert, advert,
  ident, card before the filler card. Idents are the logo and the show's tune with a line from a
  continuity announcer (Kokoro bf_isabella); the card is "Later on Channel 7" (the next shows and tonight's
  documentary, valid until the first starts) or a notice: today's tides and Saltby ferry, and five
  hand-written town notices. All baked in idle time without the model, in `data/continuity/`. Never an
  ident straight after a bumper. `docs/STREAMING.md` has the OBS and YouTube setup.
- 2026-10-27 A special's outline and every section writer get the story so far
  (`special.story_so_far`): when the thread opened, each beat once with its date, broadcast day
  and what was known then, the people involved, where it stands and what's planned next, with
  "keep to its dates". Sections had only the briefing's opening date and last beat. Documentaries
  keep their research notes instead. Sampled on the cannery ghost tour: five sections in the
  record's order, from the unvetted tour to Friday's inspection and Saturday's Halloween run.
- 2026-10-27 A field report sees Miles's last three on its show (`writers._field_so_far`, with
  their threads) and goes to another story and place: two in a row had taken the harbour-wall
  pupils, then the one fire engine. The scene report after breaking news is exempt. Three Haiku
  samples after two fire-engine reports went to the coast road, the stadium and Main Street, each
  a new story; watch a night for whether threads still get followed through.
- 2026-10-27 The story desk can break a story itself: when `breaking.desk_may_break` allows (out of
  the cooldown, `[breaking] desk_per_day = 1`, never overnight) its plan may carry something sudden
  (`StoryPlan.breaking`), told it's rare; it airs like a tip-line BREAKING line, from "the
  newsroom's own sources", as a new thread. After any breaking story, the first field report
  scripted within `scene_window_s` (45 min) sends Miles to the scene, once: it replaces the rota's
  angle, is filed on the breaking thread, and its status says what is now confirmed.
  `--breaking-now` asks the desk at its next idle moment. Seen on a scratch town at 10:00: the desk
  broke a fryer-vent fire at Gull's Rest on the quay (tying it to the one-engine story), it aired
  43 s later, and Miles's report from the quay aired 13½ minutes after that and confirmed it:
  nobody hurt, cause unknown. The next field reports all went back to the fire (with bulletins
  leading with it in between), so for the two hours the bulletins lead with a breaking story, a
  field report after the scene report is told to cover another. The editor stays on specials.
- 2026-10-27 `--scratch` keeps the `--log-llm` call log in its temp folder (`llm_calls/` there,
  `NEWSROOM_LLM_CALLS`; the tests use their own too): the 2026-10-26 documentary check had written
  its 65 Claude calls into the real `data/llm_calls/2026-10-26.jsonl`.
- 2026-10-27 *Morning Tide* books a guest for the sofa armchair, about one every seventeen minutes
  (the breakfast loop is two laps, with an `interview` on the first). Each booking takes the next
  of nine breakfast-show kinds in turn: an author with a book out, an inspiring story, a funny
  guest, an actor plugging a film or series, a charity challenge, a band or choir, a chef, someone
  kind, a sportsperson. Both hosts talk to them; anything plugged is invented, with a when and a
  where. The writer sees this morning's guests so titles don't repeat, the goodbye thanks them,
  and the guest chat doesn't get the tide table (Rosie read Marjorie Pell the ferry's low-water
  gap mid-book). Seen on a scratch town: Marjorie Pell's *The Cannery Years*, then Freya Lusk's
  harbour swim, 13 minutes apart.
- 2026-10-27 The first `--log-llm` night on Claude (22:51–09:31, real town): 699 segments, no
  errors, 12 s of filler, 7 of 327 Haiku calls retried once. $1.64 for the 10.7 hours (about
  $3.70 a day): Haiku wrote every on-air script for $0.16; Sonnet's editor was $0.82 (39 checks,
  38 of them "no"), the story desk $0.58 and the one special $0.08. The editor now checks every
  30 minutes, like the desk (`special.check_every_s = 1800`), about $0.40 a night less.
- 2026-10-26 Fixes from the first look at Claude on screen: a headline, location or strap needs
  four characters (Haiku once sent all three blank, and "Live from" aired bare; later "x" for all
  three, which opened a thread called "x"); the news bulletin is
  cast as the anchor and Miles only, and its close-up is cut to on Dana's own lines only (Gordon's
  and Miles's voices had come out of her mouth); a headline too long for the strap drops to the
  8 px font and is cut at a word with an ellipsis (the old cut never added one); the briefing's
  threads rotate (of the day's ties, the one followed up least today first: the cannery ghost tour
  had led six of nine bulletins); the news has the weather once a loop (about every ten minutes);
  t016's "Gordon Pell turns forty" beat and headline were scrubbed from the real town.
- 2026-10-26 The documentary, part 2: archive footage. Archive entries now record their
  cache key (older ones are matched by their text, an exact prefix of the segment's).
  The research stage offers the outline up to eight clips (one line each: a guest's
  quote, or else Miles in the field, 3–45 s); the outline places up to three, one per
  section; the section is written around it, and the clip's audio is copied into the
  documentary's own files. It airs black and white, tagged ARCHIVE, captioned with the
  speaker and the date.
- 2026-10-26 The nightly documentary, part 1 (`documentary.py`): fifteen minutes, *Port
  Wexley Stories*, once a day on a long-running thread or the town's history, chosen by
  the documentary editor from 18:00. A research stage writes notes from the archive (every
  piece on the thread plus a keyword search: a dated timeline marked on record or
  background, people, details, open questions) that the outline (6–10 sections) and each
  section keep to. Voiced ten lines a stage. It airs at the first news bumper from 21:00,
  within the hour, never at a special's break; its canon goes into `world.documentaries`.
- 2026-10-26 MIT licence (`LICENSE`, `pyproject.toml`, README).
- 2026-10-26 Art: *The Last Ferry*'s own set (`studio_late`, a late-night desk and
  couch) and night art for eleven more exteriors (village, residential_street,
  police_station, fire_station, seafront, lighthouse, lifeboat_station, stadium,
  market, cannery, loading_dock), approved on contact sheets; 14 exteriors now have
  their own night art and the other 8 keep the tint on purpose.
- 2026-10-26 A lock around world state (`World.lock`, an RLock taken by every World
  method that reads or changes shared state, and by `save()` for its snapshot), so
  `--workers N` works: one worker at a time reads the tip-line and does the idle work,
  TTS runs one line at a time, and a guest's second part waits for the first. A special
  is archived when it airs (on the main thread, under the lock), not when it is finished;
  the world is saved once more at exit. Without the lock, four threads adding people and
  threads gave dozens of duplicate ids every time.
- 2026-10-26 Ad breaks in *Morning Tide*, *Coastwide* and *The Last Ferry*: `ad_break`
  items in the running orders (before breakfast's headlines, between the magazine's
  blocks, between a talk-show guest's two parts), filled with two adverts from the pool
  as they air. The producer counts a guest's break as part of the guest's run and never
  closes on it.
- 2026-10-26 No frame of test card at a join: when a segment ends, `Player.update` starts
  what follows in the same tick. A presenter can't become one of the people
  (`ensure_person` returns None; the desk skips them), `load()` removes any that did
  (Gordon Pell as p010, credited with 111 mentions), and person ids count on from the
  highest used.
- 2026-10-26 Prompt caching on the Claude route: the top of every briefing (town,
  presenters, public figures, now listed in a fixed order) is cached for an hour
  together with the system prompt and schema (`llm.CACHE_BREAK`, `cache_ttl` per
  provider). Live scripts read 1,800–2,300 cached tokens of about 3,600–4,600, and the
  last four sections of a special 1,750 of 3,600. Cache reads and writes are on each
  call's log line and in LLM USAGE; "in" stays the whole prompt.
- 2026-10-26 Local adverts (`adverts.py`): an evergreen pool of voiced 15–30 s
  ads in `data/ads/` that the player airs when the next segment isn't ready
  (up to three in a row, then the filler card). Eight hand-written ones are
  always voiced; the model writes one every half hour in idle time, up to 40.
  Owners join the cast. `python -m newsroom.adverts [--make]`.
- 2026-10-26 Tides and the Saltby foot ferry from arithmetic (`tides.py`,
  `python -m newsroom.tides`): a semi-diurnal tide about 50 minutes later each
  day with a spring-neap cycle, and a half-hourly foot ferry across the Grey
  estuary (last one 23:15) that can't cross near low water or in a storm or
  fog. Weather, breakfast and late-show scripts are given the day's times.
- 2026-10-26 An empty story-desk plan (none of the round's threads) is asked
  for once more, then left for the next round instead of being stamped done.
- 2026-10-26 People on location take its light (`backdrops.person_light`: half
  the backdrop's time-of-day and weather grade, as if lit by the crew), and the
  late show's guests sit in its lights-down look.
- 2026-10-26 A guest's caption is the role today's script gives them, also for
  a presenter booked as a guest (Gordon on his ghost tours).
- 2026-10-26 Refined code-drawn characters (`sprites.py`): a `Look` per
  presenter from agreed descriptions (hair, facial hair, glasses, clothes, an
  accessory), outlines, three-quarter faces that mirror with `facing`, and a
  look for every guest from their name, voice and role (`guest_look`: the
  voice decides whether they read as a woman or a man, and role words dress
  them, from a firefighter's stripe to a mayor's chain).
  `python -m newsroom.sprites --sheet out.png`. Generated PNG sprites were
  tried first and set aside: the blocks suit the backdrops better and can be
  varied for any guest.
- 2026-10-26 LM Studio thinking turned off with `reasoning_effort: "none"`
  (`enable_thinking` is ignored); local models benched against Kimi.
- 2026-10-26 The thread cap drops closed threads first and never an open one
  (a template smoke run had evicted ten real threads); `--world`, `--cache`
  and `--scratch` keep test runs off the real town.
- 2026-10-26 Specials have their own cache key (a restarted slot number made
  "Baker's Petition" replay the aired "Same Ink, Same Harbour"), honour
  `.aired`, air after the test card overnight so the editor doesn't idle all
  night, and retry a failed stage once.
- 2026-10-26 Story desk in batches of 8 threads, a 240 s k3 timeout with no
  SDK retry (each timeout had been billed twice), token counts per call and
  LLM USAGE totals, full call logs with `--log-llm`.
- 2026-10-26 First overnight run (22:28–07:33): 525 segments and no filler.
  It found the story-desk timeouts, the specials bugs and breakfast repetition.
- 2026-10-26 Breakfast variety, from the first real-Kimi morning (61 sofa chats,
  the town's 155th birthday six times, ages that changed between chats): each
  sofa chat is told this morning's sofa headlines, how the earlier chats on its
  angle began, and that an anniversary, birthday, age or date said once is
  settled. Overnight repeats skip breakfast segments (`Show.repeats_overnight`).
  First unit tests: `uv run pytest` (bare `unittest discover` skips
  `tests/conftest.py`, so it doesn't redirect the town to a temp dir).
- 2026-10-25 Breakfast runs a pattern with briefs handed out in turn (twelve
  sofa angles, six report angles), headlines that always lead with the big
  story, and a goodbye before the news.
- 2026-10-25 The producer's planning clock is worked out each tick from what is
  really queued; the old per-slot retime double-counted drift and ran an hour
  ahead in a real run, signing the magazine off at 19:32.
- 2026-10-25 Bulletins lead with a story for two hours after it broke as
  breaking news (as the follow-up of its own thread); breaking news always
  opens a new thread; status notes are clipped instead of failing validation.
- 2026-10-25 Thread ids count on from the highest used: with the list capped at
  40, every new thread had been getting `t041`, and follow-ups landed on the
  wrong story. The ten duplicates in `data/world.json` were renumbered
  `t042`–`t050`.
- 2026-10-25 The cache key includes a slot's running-order part and brief, so a
  restart can't replay a slot planned another way.

- 2026-10-25 Night art for the harbour, high street and Town Hall
  (`<id>_night.png`): lit windows, shop fronts, lamps, the clock face and boat
  lights, from Qwen-Image-Edit 2511 with the reference latent at the output size
  (the stock graph zoomed by 1-4 px). MOSS Edit HQ v4 kept the layout too, but
  went saturated blue and left the clock and shop fronts dark.
- 2026-10-25 Breaking news and the viewer tip-line: lines in `data/tipline.txt`
  (`python -m newsroom.tipline "..."`) go to the next bulletins as viewer tips;
  `BREAKING:` lines interrupt whatever is on at the next sentence, with a sting
  and Dana at the news desk, then the programme resumes. The story broke today
  is the light shows' big running story.
- 2026-10-25 Hour-long running orders for *Coastwide* and *The Last Ferry*: a
  written-out order with a brief per item, the big story only at the top, two-part
  guests on the talk show, and a sign-off before the next show.
- 2026-10-25 Dusk grade: a sunset tint (purple sky to an orange horizon, violet
  water) for art without its own dusk picture; fixes breakfast's first hour too.
- 2026-10-25 Finished specials survive a restart and air once (`<hash>.aired`).

- 2026-10-25 Day-parts, part 2: studio interviews (in the news every third
  loop, on `studio_interview`), *Coastwide* the early-evening magazine (Pat
  Holloway and Clive Ashdown: links, filmed features, studio guest, vox pops,
  consumer slot) and *The Last Ferry* late-night talk show (Vincent Marr:
  monologue and guest chats, a night look on the interview set), and the
  23:00 late news. Guests join the cast, aren't rebooked straight away, and a
  presenter can be a guest.
- 2026-10-25 Day-parts, part 1: `schedule.py` with a normal day (overnight test
  card and repeats, *Morning Tide* breakfast on the sofa with Rosie Treloar and
  Jonah Pike, the news, the magazine slot), per-show casts and schemas, lighter
  breakfast weighting with a big-running-story exception, `--clock HH:MM`.
- 2026-10-25 Studio sets: the interview set and the breakfast sofa, with
  character marks and art.
- 2026-10-25 Backdrop art: ComfyUI pixel art for all 24 locations plus
  `studio_wide` and `weather_wall`, approved on contact sheets.
- 2026-10-24 Milestone 1: looping broadcast, Kokoro voices, Pygame scenes.
- 2026-10-24 Config-driven providers; Kimi via Moonshot.
- 2026-10-24 Special reports, resumable stages, editor.
- 2026-10-24 Story bible: cast, thread arcs, archive, story desk.
- 2026-10-24 Public GitHub repo with README and screenshots.
- 2026-10-25 Studio shots: an anchor close-up cut into bulletins, and a big-picture
  wall (the weather wall showing the location) for field-report and special handovers.
- 2026-10-25 Backdrop system: 24 writer-selectable locations (town and
  countryside) plus studio sets, PNG-or-placeholder loading, day/dusk/night
  and weather grading, animated water and weather, contact sheet and bake tools.
