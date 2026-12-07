# The cartoons on YouTube: a channel of their own

Decided 2026-12-07: the cartoons go on YouTube as well as Channel 8, on a **separate channel set as "made for
kids"**, not on @portwexley.

- **Made for kids is required, not a choice.** Animated animal characters made "for children and the
  grown-ups watching with them" (every series' tone) are child-directed under COPPA, and YouTube makes every
  upload say so. Mislabelling is what the FTC fines.
- **Why not @portwexley:** made-for-kids videos send no notifications to subscribers and have no comments,
  cards or end screens, so the station's audience would barely see them; [LAUNCH.md](../LAUNCH.md) already
  kept children's TV off the station's Shorts for this reason; and YouTube judges a channel as a whole for
  "inauthentic content", where a live AI station plus a run of kids' cartoons reads less clearly than either
  alone.
- **Only the papermotion versions.** MiniMax H3 is not licensed in the UK ([CREDITS.md](../CREDITS.md)), so
  no H3 render, and nothing cut from one, goes up. The papermotion films are drawn in code and their sound is
  the pipeline's own recording (Pocket TTS voices, Stable Audio score, ambience and effects).

## What it opens with

Eight finished episodes, about 19 minutes (films in `E:\programming\paper cartoons\out\`):

| Series | Episode | Film | Length |
|---|---|---|---|
| Gully and Biscuit | Gully and the Chip Lift | `chiplift.mp4` | 3:23 |
| Gully and Biscuit | Gully and the Doorstep Nap | `doorstep.mp4` | 0:48 |
| Gully and Biscuit | Gully and the Zip-Chip | `zipchip.mp4` | 3:07 |
| Skirting Board | The Biscuit Under the Dresser | `biscuit.mp4` | 2:59 |
| Skirting Board | The Jam Tart That Wouldn't Fit | `tart.mp4` | 2:18 |
| Skirting Board | The Cheese by the Cat Flap | `cheese.mp4` | 2:02 |
| Wild Wexley | The Great Migration | `migration.mp4` | 2:18 |
| Rockpool | The Tide Is Going Out | `tide.mp4` | 2:10 |

Suggested rhythm: one episode of each series at launch (four), then one a week, so the channel shows
regular life while new episodes are made. A playlist per series.

## Setting it up (you)

- [ ] **Create the channel** as a Brand Account under your Google account, as for Port Wexley. Name to
      choose; ideas: *Port Wexley Cartoons* (ties to the town), *Wexley Paper Cartoons*, *Little Wexley*.
- [ ] **Studio → Settings → Channel → Advanced settings → Audience: "Yes, set this channel as made for kids."**
      Every upload then inherits it.
- [ ] **Each upload:** Altered or synthetic content **Yes** (the voices are realistic synthetic speech, and
      DramaBox's licence requires saying the content is machine-generated); category Film & Animation;
      language English (United Kingdom); the series' playlist; the thumbnail.
- [ ] **@portwexley → Customisation → Featured channels:** add the cartoons channel, and mention it in the
      About text.
- [ ] **Before switching on ads:** register with Stability AI (its Community Licence asks anyone using
      Stable Audio for a commercial purpose to register; free under US $1M a year; [CREDITS.md](../CREDITS.md)).
      Made-for-kids videos only get contextual ads, so expect little from them; the channel is mainly for
      people to find the series.

## Title and description (per episode)

```text
Title:
The Great Migration | Wild Wexley

Description:
Port Wexley is a fictional seaside town. These cartoons are written, voiced and scored with AI and animated
in code; every design, voice and episode was chosen and approved by a person.

[one or two lines about the episode, for the grown-ups: e.g. "A wildlife-film narrator sets out to record
the snails' great annual journey. Clement is going three metres to his cousin's birthday party, and he is
late."]

More from Port Wexley: [playlist links] · Channel 7, the town's TV station: https://www.youtube.com/@portwexley

Voices: Pocket TTS by Kyutai (CC BY 4.0, https://huggingface.co/kyutai/pocket-tts), voices designed with
DramaBox. Music and sound effects: Stable Audio 3 by Stability AI. Animation: papermotion (MIT).
Scripts: Claude. Full credits: https://github.com/cubes321/mini-newsroom/blob/master/docs/CREDITS.md
```

Thumbnails (1280×720, all eight made 2026-12-07, `E:\programming\paper cartoons\out\youtube\<film>-thumb.jpg`):
a close frame of the characters, the series in a coloured badge (Gully and Biscuit blue, Skirting Board brick,
Wild Wexley orange, Rockpool teal), the title in big outlined letters placed clear of every face.

## Notes

- Channel 7 has a children's programme called *Rock Pool* (the seagull puppet) and the cartoon series is
  *Rockpool*. Fine inside the town, but on YouTube the two could be confused; worth a thought before the
  Rockpool playlist is named.
- **The end card reads "by Wexley Television"** (`cartoons.END_LINE`, the user's wording, 2026-12-07; it said
  "on channel seven" before): WTV runs both channels, so the card is right on Channel 8 and on YouTube. All
  eight films' cards were made again with `cartoons.cards()` and the films re-assembled the same day, each
  with the fading end-card sound (`end.wav`) the pilots got.
