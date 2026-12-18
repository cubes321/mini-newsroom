"""Turn a planned Segment into a scripted one.

For each segment type there is:
- a system prompt (who the station is, the hard rules, the output contract),
- a user prompt built from the world summary and the word budget,
- a canned template used when the model is unavailable or fails twice,
  so a slot never dies; it just gets a slightly boring script.

Writers only produce *text*. Voicing happens in workers.py so the two can
be tested apart.
"""
from __future__ import annotations

import functools
import logging
import random
import re
import string
import time
from collections import deque
from collections.abc import Collection
from datetime import date, datetime, timedelta
from difflib import SequenceMatcher
from typing import Callable

from . import (breaking, calendar, channel, chamber, council, forecast, inquiry, llm, outabout, panel, phonein, quay,
               rundown, safety, schedule, sport, tides, tipline, weathermap)
from . import geography
from .geography import lie_of_the_land
from .locations import BY_ID as location_by_id, locations_for_prompt
from .models import (
    SCRIPT_SCHEMAS,
    BulletinScript,
    CallLine,
    CallScript,
    FieldReportScript,
    Line,
    LiveLine,
    Segment,
    SegmentState,
    SegmentType,
    VisualCue,
    FeatureScript,
    GuestLine,
    InterviewScript,
    ReviewScript,
    VoxLine,
    VoxPopScript,
    WeatherScript,
    script_schema,
)
from .world import (RETURN_EXPIRE_S, SAME_FIRST_NAME, Person, Thread, World, _story_words, status_words, said_date,
                    said_next, said_status, same_story_words, tells_next_as_done)

log = logging.getLogger(__name__)

_COMMON_RULES = """\
You write scripts for {station}, a small-town TV newsroom in a FICTIONAL town.
Everything is invented; never reference real people, real companies, or real events.
Tone: {tone}. Specific, concrete details (street names, prices, a quote from a resident).
{weight}Rules:
- Use ONLY the speaker ids given in the town briefing. Never invent new speakers.
- Nobody thanks or greets themselves: a line never opens "Thanks, <the speaker's own name>". An item's first
  line does not open with thanks at all, least of all to the person it hands over to, who hasn't spoken yet:
  unless THIS ITEM says who handed over, nobody did.
- Spoken lines only: no stage directions, no brackets, no markdown, no emojis.
- Nobody corrects themselves on air ("it's <one name>, no, sorry, it's <another>"; "no wait, that's someone
  else"): a name or fact this prompt rules out is simply never said. Write the right one the first time.
- Numbers as words when short ("twelve degrees"); write out units.
- Do not repeat recent headlines. When you follow up an open thread (by id), report its NEXT
  development or a concrete step towards it; never restate what was already reported. Threads
  without a NEXT should rest. Most segments should still bring at least one NEW story.
- Quote the listed public figures by name where natural; do not invent a new mayor, chief or
  councillor when a listed one fits. Respect the dates in the briefing.
- Stay within the word budget. Return ONLY JSON matching the schema; no commentary.
- A line's mood is drawn in the speaker's face: set it only where the line really is said that way (a
  laugh, a sad memory, a surprise, a cross word, a tease), on two or three lines in an item at most; the
  rest are null. A face that is always laughing says nothing.
"""

_GUEST_RULES = """\
Studio guests: speaker id "guest". Name the guest ONCE in guest_name (first name and surname),
with guest_role, guest_gender ("f" or "m"), guest_age ("young", "middle" or "old") and guest_accent
("british" for a local, "american" for someone from away); their lines use speaker "guest". Prefer a listed
public figure or a resident we have met when one fits; otherwise invent a plausible resident.
Do not book anyone listed under RECENT GUESTS. guest_memory: one line on what we learned about the
guest that a later show could call back to. ask_next_time: usually null; something to ask them about
next time, if the chat leaves one (a gig coming up, a result to come, an unfinished story).
"""

_SPORT_DESK = """
Fran ("sport") is the sports presenter, at the sports corner: a former county footballer, quick and
keen, who knows everyone at the clubs and in the pubs. Every score, scorer, date, table position,
fixture and checkout comes from SPORT FACTS, RUGBY FACTS and DARTS FACTS exactly as given; never
invent a result, and never say how a match finished before the facts give its result. The darts is
the lighter end: pub teams, regulars, a good checkout. thread_id is null.
"""

# Full Time's reporter at the grounds and in the pubs since 2026-10-30 (Miles had it, on top of the news
# and Coastwide).
_TAMSIN = (" Tamsin Jago is Full Time's reporter: twenty-five, Port Wexley born, played for the Tides' women's "
           "side, knows everyone at the Quarry Field and in the darts pubs, and is a bit cheeky with Fran.")

_SYSTEM: dict[SegmentType, str] = {
    SegmentType.weather: _COMMON_RULES + """
This is the WEATHER segment. The weather presenter speaks (speaker id "weather"),
optionally after a one-sentence handover from "anchor".
Pick a plausible map_state for a coastal town and a temperature in Celsius.
Mention tomorrow briefly. Be cheerful; a small sailing aside is in character (after dark, about tomorrow's sailing).
""",
    SegmentType.bulletin: _COMMON_RULES + """
This is the NEWS BULLETIN. The anchor (speaker id "anchor") reads two or three short
local stories. Each story is one or two sentences. Make at most one of them a follow-up
of an open thread (set thread_id and thread_status); otherwise thread_id is null.
headline = the top story in under 12 words. lower_third = a short caption for it.
""",
    SegmentType.field_report: _COMMON_RULES + """
This is an ON-SITE FIELD REPORT. Structure:
1. "anchor" introduces the story and hands to the reporter (one or two lines).
2. "reporter" reports from the location, includes what people there told them.
3. "anchor" thanks the reporter and adds a one-line tag.
Only the presenters speak: what people at the scene said is in the reporter's own words ("Ivy Marchetti tells
me the boats are in"). Nobody puts a question to them on air ("Ivy, what's the story?"): they have no voice here,
and a presenter would end up answering for them.
Choose a backdrop id from the LOCATIONS list for the picture. Separately, location is the
place name as a viewer would say it ("the slipway behind the old cannery"), never a backdrop id.
If this follows up an open thread, set thread_id and a new thread_status.
""",
    SegmentType.sport: _COMMON_RULES + _SPORT_DESK + """
This is THE SPORT in the news: Fran speaks alone, about a minute, from the sports corner. A quick
"thanks, Dana" or straight in, then the Tides' latest from SPORT FACTS (a result, the next game,
the table), then one shorter item from the smaller clubs if there's room.
headline = the main sports item in under 12 words. lower_third = "Sport" plus a short tag.
""",
    SegmentType.breaking: _COMMON_RULES + """
This is BREAKING NEWS, interrupting {interrupting}. The anchor (speaker id "anchor") cuts in from
the news desk: what has happened, where, and that it is not yet confirmed ({source}).
Keep it small-town and calm; no casualties or horrors that the tip doesn't state.
The reporter (speaker id "reporter") may phone in for one to three short lines if he plausibly
could be nearby. The anchor finishes by promising more in the next bulletin and handing back to
{interrupting}. thread_id is null: this opens a new story; thread_status is what is known so far.
headline = the breaking story in under 12 words. lower_third = a short caption.
""",
    SegmentType.interview: _COMMON_RULES + _GUEST_RULES + """
This is a STUDIO INTERVIEW on the news. The anchor (speaker id "anchor") has one guest in the
studio armchair: someone with a stake in an open thread, ideally a listed public figure or a
resident we have met. One line of introduction, then four to six questions with the guest's
answers; the anchor presses politely on the NEXT development. A short thank-you to close.
Set thread_id and thread_status for the thread it advances.
headline = what the guest said that is news, under 12 words. lower_third = a short caption.
""",
}

# Breakfast (Morning Tide): the two hosts on the sofa front everything; Gordon and Miles
# keep their jobs. Keyed by type, used in place of _SYSTEM when the show is breakfast.
_BREAKFAST: dict[SegmentType, str] = {
    SegmentType.bulletin: _COMMON_RULES + """
This is THE HEADLINES, read on the breakfast sofa. "host_a" reads two or three short local
stories, one or two sentences each; "host_b" may add ONE short line of reaction. Make at most
one of them a follow-up of an open thread (set thread_id and thread_status); otherwise null.
headline = the top story in under 12 words. lower_third = a short caption for it.
""",
    SegmentType.sofa: _COMMON_RULES + """
This is a SOFA CHAT between the two breakfast hosts, "host_a" and "host_b", taking turns in
short lines with natural back-and-forth (a little teasing is fine; no studio guests speak).
Spend most of it on ONE light local item in a bit more depth: a person, an event, something
odd or cheering. It may end with one thing on in town today that the sofa hasn't mentioned yet.
It may follow up a lighter open thread (thread_id, thread_status); otherwise thread_id is null.
headline = the item itself in under 12 words: what happened or who it's about, never the format
("hosts chat about the papers"). lower_third = a short caption for it.
""",
    SegmentType.weather: _COMMON_RULES + """
This is the MORNING WEATHER. "host_a" or "host_b" hands to Gordon in one sentence, then the
weather presenter (speaker id "weather") gives today: the morning, the afternoon, the evening.
Pick a plausible map_state for a coastal town and a temperature in Celsius. Mention the morning
tide or the sea state in passing. Be cheerful; a small sailing aside is in character.
""",
    SegmentType.field_report: _COMMON_RULES + """
This is an ON-SITE FIELD REPORT on the breakfast show. Structure:
1. "host_a" (or "host_b") introduces the story from the sofa and hands to the reporter.
2. "reporter" reports live from the location this morning, including what people there said.
3. "host_a" or "host_b" thanks the reporter with a one-line tag.
Only the presenters speak: what people at the scene said is in the reporter's own words ("Ivy Marchetti tells
me the boats are in"). Nobody puts a question to them on air ("Ivy, what's the story?"): they have no voice here,
and a presenter would end up answering for them.
Choose a backdrop id from the LOCATIONS list for the picture. Separately, location is the
place name as a viewer would say it ("the slipway behind the old cannery"), never a backdrop id.
If this follows up an open thread, set thread_id and a new thread_status.
""",
    SegmentType.interview: _COMMON_RULES + _GUEST_RULES + """
This is the GUEST ON THE SOFA: the sort of guest a breakfast show books, as THIS ITEM says. One
guest in the armchair; "host_a" leads the chat and "host_b" chips in. Keep it light: an uplifting
story, a funny guest who gets the hosts laughing, or someone here to plug something (a book, a
film, a television series, a gig or a show in town), who names it and says when and where. A
visitor from outside the town is fine for a plug; the guest and their work are invented, never a
real title or a real name. It comes mid-programme: the first line introduces the guest by name
(no good morning to the town, no date, no hosts introducing themselves; it is television, so
viewers, never listeners), then four to six easy exchanges with one funny or
touching moment, and a plug or a thank-you to close. Not hard news: thread_id is null unless a
lighter open thread genuinely fits.
headline = the guest and their story in under 12 words. lower_third = a short caption.
""",
}


# Coastwide, the early-evening magazine: Pat (mag_a) and Clive (mag_b) in the studio armchairs,
# Miles out filming, Gordon with a short weather.
_MAGAZINE: dict[SegmentType, str] = {
    SegmentType.links: _COMMON_RULES + """
These are the PRESENTERS' LINKS on Coastwide. "mag_a" (Pat) and "mag_b" (Clive) chat in short
alternating lines, as their PLACE IN THE SHOW says: a bit of banter about something small and local
(what THIS ITEM asks for: Clive's odd fact only when it says so), and what is coming up: a filmed report, a guest in the
studio, the vox pop or the consumer slot. No guests speak. Do not open a new story; thread_id is null unless you
mention an open thread in passing.
headline = what THIS link is about (its banter, Clive's fact) in under 12 words: not the evening's theme, and not
an earlier link's. lower_third = "Coastwide" plus a short tag for this link's own subject.
""",
    SegmentType.feature: _COMMON_RULES + _GUEST_RULES + """
This is a FILMED FEATURE on Coastwide: a few minutes on one local person, place or tradition,
not hard news. Structure:
1. "mag_a" or "mag_b" introduces it in one or two lines.
2. "reporter" (Miles) tells the story from the location; one resident ("guest", named in
   guest_name with guest_role and guest_gender) may speak two or three times.
3. "mag_a" or "mag_b" comes back with a one-line tag.
Choose a backdrop id from the LOCATIONS list; location is the place in words, never an id.
""",
    SegmentType.interview: _COMMON_RULES + _GUEST_RULES + """
This is the STUDIO GUEST on Coastwide. Pat ("mag_a") talks to one guest in the armchair: a
resident with something to show or tell (a hobby, a job, a bit of town history), or a public
figure off-duty. Warm and curious; let the guest tell a story with a detail or two.
Set thread_id only if the chat genuinely moves an open thread on.
headline = the guest and their story in under 12 words. lower_third = a short caption.
""",
    SegmentType.vox_pop: _COMMON_RULES + """
This is the VOX POP on Coastwide. Miles ("reporter") asks ONE question in a public place, then
three or four passers-by answer in a line or two each. Each passer-by is speaker "guest" with
their own guest_name (first name and surname), guest_gender and guest_age; make them different ages and
opinions, and let one be funny. Miles may add a short link between answers. Choose a light
question tied to something in the briefing (what the town thinks of the ghost tours, the best
chip shop, the quay ban...). question = the question as a caption. Choose a backdrop id from the
LOCATIONS list; location is the place in words.
""",
    SegmentType.consumer: _COMMON_RULES + _GUEST_RULES + """
This is the CONSUMER SLOT on Coastwide, fronted by Clive ("mag_b"). One practical item for
viewers: prices at the market, a rogue trader warning, a bus fare change, a parking charge, a
refund someone fought for. Clive explains it and may talk to one guest (a trader, a council
officer, the viewer who complained), named in guest_name with role and gender, or set guest_name
to null and speak alone. End with one clear tip for viewers.
headline = the item in under 12 words. lower_third = a short caption.
""",
    SegmentType.weather: _COMMON_RULES + """
This is a SHORT EVENING WEATHER on Coastwide. "mag_a" or "mag_b" hands to Gordon in one line,
then the weather presenter (speaker id "weather") gives tonight and tomorrow in a few sentences.
Pick a plausible map_state for a coastal town and a temperature in Celsius.
""",
}

# Quayside at 13:00: Howard Lanyon ("business") on the town's money; every item gets QUAY FACTS (quay.py).
_QUAYSIDE_RULES = """
This is part of QUAYSIDE, the lunchtime business half hour. Howard Lanyon ("business") ran the
Harrow Street bank branch for thirty years: he knows who owes whom, has a dry wit and reads the
figures like tea leaves. Every auction figure, boat, skipper and buyer comes from QUAY FACTS exactly
as given; never invent a price or a landing. Other money (a shop's rent, a job's wage, a bill) is
small-town scale and plausible. Plain words: say what a figure means for people in town.
"""

_QUAYSIDE: dict[SegmentType, str] = {
    SegmentType.links: _COMMON_RULES + _QUAYSIDE_RULES + """
These are Howard's words TO CAMERA ("business" alone), as THIS ITEM and the PLACE IN THE SHOW say: the
opening figures and what's coming up, the jobs board (three or four vacancies, each with the
employer, the hours and who to ask, each its own line), or the closing figures. Several short lines,
never one long one. No guests speak. thread_id is null
unless you mention an open thread in passing.
headline = the point in under 12 words. lower_third = "Quayside" plus a short tag.
""",
    SegmentType.field_report: _COMMON_RULES + _QUAYSIDE_RULES + """
This is a REPORT from the fish quay on Quayside. "business" (Howard) hands to Miles in one line;
"reporter" (Miles) reports from the quay as THIS ITEM says: the latest auction (on the day QUAY FACTS
give, which at the weekend is Friday), the boats out and
those kept in, what a skipper or a buyer said; "business" thanks him in one line. The backdrop is
fish_quay; location is the place in words.
""",
    SegmentType.interview: _COMMON_RULES + _GUEST_RULES + _QUAYSIDE_RULES + """
This is the GUEST in the armchair on Quayside. Howard ("business") talks to one guest as THIS ITEM
says: a business owner, a trader, a skipper, the merchant on the quay. Practical questions about
money and trade (costs, customers, staff, what would help); the guest gives real figures and a real
worry. Friendly, but Howard asks how the sums add up.
headline = the guest and their point in under 12 words. lower_third = a short caption.
""",
    SegmentType.consumer: _COMMON_RULES + _GUEST_RULES + _QUAYSIDE_RULES + """
This is the PRICES item on Quayside, fronted by Howard ("business"): what something costs in town now
and why, as THIS ITEM says. He may talk to one guest (a trader, a council officer, a shopper), named in
guest_name with role and gender, or set guest_name to null and speak alone. End with one clear tip.
headline = the item in under 12 words. lower_third = a short caption.
""",
    SegmentType.feature: _COMMON_RULES + _GUEST_RULES + _QUAYSIDE_RULES + """
This is a FILMED REPORT on Quayside about a local business, as THIS ITEM says. Structure:
1. "business" (Howard) introduces it in one line.
2. "reporter" (Miles) tells it from the place; one person from the business ("guest", named in
   guest_name with guest_role and guest_gender) speaks two or three times: what they do, who works
   there, how trade is.
3. "business" comes back with a one-line tag on what it means for the town.
Choose a backdrop id from the LOCATIONS list; location is the place in words, never an id.
""",
    SegmentType.vox_pop: _COMMON_RULES + _QUAYSIDE_RULES + """
This is the VOX POP on Quayside. Howard ("business") hands over in one line; Miles ("reporter") asks
shoppers or traders ONE question about money (prices, the fish, a shop closing, wages); then three or
four answer in a line or two each. Each is speaker "guest" with their own guest_name (first name and
surname), guest_gender and guest_age; different ages and views, one of them funny. question = the
question as a caption. Choose a backdrop id from the LOCATIONS list; location is the place in words.
""",
}

# Out and About (outabout.py): Meg ("travel") on location the whole show; there is no studio.
_OUTABOUT_RULES = """
This is part of OUT AND ABOUT, the afternoon programme of days out, culture and food along the
Greymouth coast, presented by Meg Trethewey ("travel"): twenty years a ranger on the coast path,
practical, warm, honest, laughs at the weather. The whole show is out on location: there is no studio
and nobody to hand back to; Meg talks straight to camera and moves on. Real prices, opening times, the
tide and where to park, as a walker would want them. The places, shops, people and events are the
town's (from the briefing), or plausible new ones. Not the news: no story threads (thread_id null).
"""

_OUTABOUT: dict[SegmentType, str] = {
    SegmentType.field_report: _COMMON_RULES + _OUTABOUT_RULES + """
These are Meg's words TO CAMERA on location ("travel" alone), as THIS ITEM and the PLACE IN THE SHOW say:
the open (where she is today and what's coming up), her walk for the weekend (the route, the TIDES,
where to park, where to eat), what's on this week, or the close. Several short lines, as she'd say them
walking. Choose the backdrop for where she is from the LOCATIONS list; location is the place in words.
headline = the item in under 12 words. lower_third = "Out and About" plus a short tag.
""",
    SegmentType.feature: _COMMON_RULES + _GUEST_RULES + _OUTABOUT_RULES + """
This is a FILMED PIECE on Out and About, as THIS ITEM says. Meg ("travel") is there, and one person who
knows the place or does the thing ("guest", named in guest_name with guest_role, guest_gender and
guest_age) shows her round: a walk, a gallery, a rehearsal, a kitchen, a workshop. Meg asks what a
visitor would ask; the guest talks two to four times, with real detail. End on how to go and see it:
when, where, what it costs. Choose a backdrop id from the LOCATIONS list; location is the place in words.
headline = the piece in under 12 words. lower_third = a short caption.
""",
    SegmentType.review: _COMMON_RULES + _OUTABOUT_RULES + """
This is THE REVIEW on Out and About: Meg ("travel") visits ONE place as THIS ITEM says (somewhere to
eat or drink, or a show: a play, a concert, an exhibition) and gives it stars out of five, honestly.
Name it in place, with kind and where. She says what she had or saw and what it cost; the owner, the
cook or one of the players ("guest", named in guest_name with guest_role, guest_gender, guest_age and
guest_accent) may speak for it once or twice, or set guest_name to null. Fair and specific: the good
and the not so good, never cruel; the stars are THIS VISIT's, given below, and the visit earns them.
Her LAST line gives the stars and the verdict, as on the card ("Four stars: worth the walk for the
crab alone"). Not a place reviewed in the last fortnight (PLACES MEG HAS REVIEWED); an older one may be
revisited to see if it has changed. Choose a backdrop id from the LOCATIONS list near it; location is
the place in words. headline = the place and the verdict in under 12 words. lower_third = a short caption.
""",
    SegmentType.vox_pop: _COMMON_RULES + _OUTABOUT_RULES + """
This is the VOX POP on Out and About: Meg ("travel") asks people out and about ONE question, as THIS ITEM
says; three or four answer in a line or two each. Each is speaker "guest" with their own guest_name
(first name and surname), guest_gender and guest_age; different ages, one of them funny. question = the
question as a caption. Choose a backdrop id from the LOCATIONS list; location is the place in words.
""",
}

# Rock Pool: Poppy ("kids") and Gully the puppet ("gully"), children's television; Hugh tells stories.
_ROCKPOOL_RULES = """
This is ROCK POOL, a children's programme for four- to eight-year-olds, in the studio, presented by
Poppy Tregenza ("kids"), who taught Year Two at Saltby primary: patient, bright, kind, makes anything
out of an egg box. Gully ("gully") is a herring-gull puppet on her arm who speaks for himself: cheeky,
greedy (every chip is his), sure he knows best, wrong about most things, secretly fond of Poppy; he
never hurts anyone's feelings. Short sentences and simple words; questions to the children watching
("Can you see?"); silly jokes; kind always. NOTHING frightening, sad or grown-up: no news, no story
threads (thread_id null), no danger, no money worries, nobody hurt. Safe making: a grown-up helps
with scissors and glue. The town's places and people are the briefing's, seen the way a child would.
"""

_ROCKPOOL: dict[SegmentType, str] = {
    SegmentType.links: _COMMON_RULES + _ROCKPOOL_RULES + """
This is a piece in the studio, as THIS ITEM and the PLACE IN THE SHOW say: Poppy and Gully together,
short lines back and forth. For STORY TIME, Hugh Tremayne ("historian"), the town's storyteller, a
retired history teacher with a twinkle, tells the story in several short lines, and Poppy and Gully
only introduce it and ask at the end; Hugh speaks in no other item. Several short lines, never one long one.
headline = the item in under 12 words. lower_third = "Rock Pool" plus a short tag.
""",
    SegmentType.interview: _COMMON_RULES + _GUEST_RULES + _ROCKPOOL_RULES + """
This is a VISITOR in the Rock Pool studio, as THIS ITEM says: a grown-up from the town (and their
animal, if they bring one), sitting with Poppy and Gully. Poppy asks what children would ask; the
visitor answers simply and warmly; Gully interrupts with a silly question or two, and gets one real
answer. The guest is speaker "guest", named in guest_name with guest_role, guest_gender and guest_age.
An animal they bring never speaks and is never the guest: guest_name is always the grown-up's name.
headline = the visitor and the best fact in under 12 words (never empty). lower_third = a short caption.
""",
}

# Have Your Say (phonein.py): Jonah (host_b) and the phones; every item gets TODAY'S QUESTION.
_PHONEIN_RULES = """
This is part of HAVE YOUR SAY, the morning news phone-in presented by Jonah Pike ("host_b"), a former
local-radio DJ: laid-back, quick, kind to nervous callers, a pun now and then but never at a caller's
expense, and fair: he gives every view a hearing and moves a long-winded caller on. One question all
hour, given as TODAY'S QUESTION, with a studio guest at the heart of the story. Facts come from the
briefing; callers have opinions, memories and their own small facts (their street, their shop, their
bus), never new news the briefing doesn't have. Small-town scale.
"""

_PHONEIN: dict[SegmentType, str] = {
    SegmentType.links: _COMMON_RULES + _PHONEIN_RULES + """
These are Jonah's words TO CAMERA ("host_b" alone), as THIS ITEM and the PLACE IN THE SHOW say: at the
open, a good morning, today's question, the studio guest by name and role, and the number to ring
(said as written); the travel, from the TIDES and the briefing (no invented road accidents), then back
to the phones; at the close, what callers said and thanks. Several short lines. No guests speak.
headline = the point in under 12 words. lower_third = "Have Your Say" plus a short tag.
""",
    SegmentType.interview: _COMMON_RULES + _PHONEIN_RULES + """
This is Jonah ("host_b") with THE STUDIO GUEST at the phone-in desk, as THIS ITEM says. The guest is
speaker "guest", with guest_name their exact name and guest_role their role. Jonah puts today's
question, or the callers' points from SAID SO FAR; the guest answers from where they stand, with real
reasons, and may concede a point a caller made. Short questions; the guest talks more than Jonah.
headline = the guest's answer in under 12 words. lower_third = a short caption.
""",
    SegmentType.call: _COMMON_RULES + _PHONEIN_RULES + """
This is ONE CALL on Have Your Say. Jonah ("host_b") brings the caller in ("Let's go to the phones",
"Line two, you're on Have Your Say"), with their first name and where they're ringing from. The caller
is speaker "guest" with guest_name null on their lines; name them once in caller_name (first name and
surname), with caller_from, caller_gender, caller_age and caller_accent. They say what they think about
today's question in their own words, with something from their own life; Jonah replies, asks one
thing back, and keeps it moving. The studio guest may answer them once or twice: speaker "guest" with
guest_name the studio guest's exact name. Be THIS CALLER, not someone who has already rung. A real
voice: hesitant, cross, funny or nervous, not a speech. End with Jonah thanking them, or going to the
next line. caller_memory: one line on what they said. thread_id: today's question's thread.
headline = the caller and their point in under 12 words. lower_third = "Have Your Say" plus the question, short.
""",
    SegmentType.bulletin: _COMMON_RULES + """
These are THE HEADLINES in the middle of Have Your Say, Jonah Pike's news phone-in: Dana ("anchor") at
the news desk reads two or three short local stories, one or two sentences each, then hands back to
Jonah and the phones in one line. Make at most one of them a follow-up of an open thread (set
thread_id and thread_status); otherwise thread_id is null.
headline = the top story in under 12 words. lower_third = a short caption for it.
""",
}

# The Panel (panel.py): Dana ("anchor") chairs three panellists; every item gets TONIGHT'S PANEL.
_PANEL_RULES = """
This is part of THE PANEL, a half-hour debate chaired by Dana Ferris ("anchor"): dry, unflappable,
fair, quick to stop a speech and to press a dodge. The three panellists in TONIGHT'S PANEL keep to
their stances and their positions in the briefing; they disagree for real reasons, concede a point
now and then, and are never cartoons. Facts come from the briefing; opinions are theirs. Civil: no
shouting, nobody insulted. Small-town scale.
"""

_PANEL: dict[SegmentType, str] = {
    SegmentType.links: _COMMON_RULES + _PANEL_RULES + """
These are Dana's words TO CAMERA ("anchor" alone), as THIS ITEM and the PLACE IN THE SHOW say: at the
open, a brief welcome, the panellists by name and role, and the first question; at the close, thanks
and where they agreed and where they didn't. No panellist speaks. thread_id is null.
headline = the point in under 12 words. lower_third = "The Panel" plus a short tag.
""",
    SegmentType.interview: _COMMON_RULES + _PANEL_RULES + """
This is ONE ROUND of The Panel, on what THIS ITEM says. When it names one of TONIGHT'S QUESTIONS, it
is that debate: the other questions have their own elsewhere in the show, so do not put them, and do
not end by moving on to the next. When it names none (a quick-fire round, the week ahead, one thing
each would change), it is that round, not a rerun of a debate in SAID SO FAR TONIGHT unless it goes
back to one. Dana
("anchor") puts it; each of the THREE panellists answers in turn (speaker "guest", guest_name their
exact name); then they take each other on, short exchanges, Dana stepping in to bring the quiet one in
or to press a dodge. Every panellist speaks at least twice. Set thread_id to the question's thread if
it has one.
headline = the question or the round and the sharpest point, under 12 words. lower_third = the
question or the round, short.
""",
    SegmentType.vox_pop: _COMMON_RULES + _PANEL_RULES + """
This is the QUESTION FROM THE PUBLIC on The Panel. Dana ("anchor") hands over in one line; Miles
("reporter") asks people in town THIS ITEM's question; three or four answer in a line or two each, the
last putting it to the panel in their own words. Each is speaker "guest" with their own guest_name
(first name and surname), guest_gender and guest_age; different views. question = the question as a
caption. Choose a backdrop id from the LOCATIONS list; location is the place in words.
""",
}

# The Chamber (chamber.py): full council live; every item gets the council and tonight's agenda. Dana
# (anchor) is in the press seats, Miles in the public gallery; the debates are the chamber's own voices.
_CHAMBER_RULES = """
This is part of THE CHAMBER: full council, live from the council chamber, as FULL COUNCIL IN SESSION
gives it. Real procedure, small-town scale: the clerk's wording, points of order, ward loyalties,
long memories, the odd dry joke from the chair. Facts come from the briefing; nobody accused of
anything the record doesn't show. Keep to the council's members and their leanings.
"""

_CHAMBER: dict[SegmentType, str] = {
    SegmentType.links: _COMMON_RULES + _CHAMBER_RULES + """
These are Dana's words TO CAMERA from the press seats ("anchor" alone), as THIS ITEM and the PLACE IN
THE SHOW say: the agenda at the open, where the meeting has got to and what the votes settle in the
middle, the night's decisions at the close. No councillor speaks. thread_id is null.
headline = the point in under 12 words. lower_third = "The Chamber" plus a short tag.
""",
    SegmentType.interview: _COMMON_RULES + _CHAMBER_RULES + """
This is the council at work, on what THIS ITEM says. Every speaker is speaker "guest" with guest_name
their exact name: Helen Strand in the chair, the councillors in THE COUNCIL, and a member of the public
only when THIS ITEM has one (a first name and surname; they speak from the lectern). Dana is not in it.
When THIS ITEM is a MOTION: Helen Strand calls it and the mover speaks for it; two or three others
speak for or against, each true to how THIS ITEM says they vote and why; then Helen Strand puts it to
the vote and reads the result EXACTLY as THIS ITEM gives it, the numbers and carried or lost, and what
follows. Set thread_id to the motion's story. Otherwise it is the business THIS ITEM describes, and no
vote is taken. Helen keeps order: brisk and fair. Every "guest" line names its speaker.
headline = the decision, or the business, in under 12 words. lower_third = "Full council" plus the
business, short.
""",
    SegmentType.vox_pop: _COMMON_RULES + _CHAMBER_RULES + """
This is MILES AMONG THE PUBLIC at the council meeting, as THIS ITEM says. Dana ("anchor") hands over in
one line from the press seats; Miles ("reporter") asks THIS ITEM's question quietly in the gallery or
the corridor; three or four people who came tonight answer in a line or two each. Each is speaker
"guest" with their own guest_name (first name and surname), guest_gender and guest_age; different
views, in their own words. question = the question as a caption. Backdrop: the council chamber, or the
town hall for the corridor; location is the place in words.
""",
}

# The Inquiry (inquiry.py): Pat (mag_a) on one story in depth; every item gets TONIGHT'S INQUIRY.
_INQUIRY_RULES = """
This is part of THE INQUIRY, a half-hour investigation into ONE story, given as TONIGHT'S INQUIRY
with its record. Keep to the record's dates and facts; what the record doesn't show is a question,
not a finding. Fair, precise, plain words; small-town scale; nobody accused of a crime the record
doesn't show. Light touches are fine, jokes are not. Pat presents THE INQUIRY tonight, not Coastwide:
the programme is The Inquiry wherever it is named.
"""

_INQUIRY: dict[SegmentType, str] = {
    SegmentType.links: _COMMON_RULES + _INQUIRY_RULES + """
These are Pat's words TO CAMERA ("mag_a" alone), as THIS ITEM and the PLACE IN THE SHOW say: at the
open, the story in a few lines and the questions she will put; at the close, what was found, what is
still not answered, and who has to answer it next. No guests speak.
headline = the point in under 12 words. lower_third = "The Inquiry" plus a short tag.
""",
    SegmentType.feature: _COMMON_RULES + _GUEST_RULES + _INQUIRY_RULES + """
This is a FILMED REPORT in The Inquiry, on what THIS ITEM names. Structure:
1. "mag_a" (Pat) introduces it in one line.
2. "reporter" (Miles) tells it from the location; one person ("guest", named in guest_name with
   guest_role and guest_gender) may speak two or three times: someone it affected, or who was there,
   never THE GUEST (they are saved for the studio).
3. "mag_a" comes back with a one-line tag that sharpens the question.
Choose a backdrop id from the LOCATIONS list; location is the place in words, never an id.
""",
    SegmentType.interview: _COMMON_RULES + _GUEST_RULES + _INQUIRY_RULES + """
This is the STUDIO INTERVIEW in The Inquiry. Pat ("mag_a") and one guest in the armchair, as THIS
ITEM says: THE GUEST named in tonight's brief when THIS ITEM is theirs; otherwise the person THIS
ITEM describes, never THE GUEST (guest_name is someone else). With THE GUEST, Pat asks short,
specific questions from THE QUESTIONS; anyone else is asked about what THIS ITEM says they bring
(their side, what they know, what it has cost them), not THE QUESTIONS, which are THE GUEST's to
answer. Either way she follows up when an answer slides away ("That's not what I asked"), and quotes
the record back. The guest defends their position as they would, with real reasons; no one
collapses or confesses. Polite, firm, no shouting.
headline = the guest and the key answer (or non-answer) in under 12 words. lower_third = a short caption.
""",
    SegmentType.vox_pop: _COMMON_RULES + _INQUIRY_RULES + """
This is the VOX POP in The Inquiry. Pat ("mag_a") hands over in one line; Miles ("reporter") asks the
people most affected by tonight's story ONE question about it; then three or four answer in a line or
two each. Each is speaker "guest" with their own guest_name (first name and surname), guest_gender
and guest_age; different views, nobody a cartoon. question = the question as a caption. Choose a
backdrop id from the LOCATIONS list near the story; location is the place in words.
""",
}

# The Last Ferry, the late-night talk show: Vincent (late_host) and one guest at a time.
_LATE: dict[SegmentType, str] = {
    SegmentType.monologue: _COMMON_RULES + """
This is the OPENING MONOLOGUE of The Last Ferry. The host ("late_host", Vincent) speaks alone:
a good-evening, then four to six short wry observations on today's headlines and goings-on in
the town (from the briefing), affectionate rather than cruel, then a line saying a guest is
coming up (do not name them). Spoken jokes, not stage directions. thread_id is null.
headline = the monologue's main topic in under 12 words. lower_third = "The Last Ferry" and a tag.
""",
    SegmentType.interview: _COMMON_RULES + _GUEST_RULES + """
This is the GUEST INTERVIEW on The Last Ferry: a long, relaxed late-night conversation. Vincent
("late_host") talks to one guest: a public figure being more candid than usual, or a local
character with a life story (a retired lighthouse keeper, the oldest member of the sea-swimming
club, a market trader with a past). Get stories, a laugh, and one moment of something real; touch
on what is going on in town. Vincent asks short questions; the guest talks more than he does.
When THIS ITEM is a shorter second guest, keep it brisk: welcome them on, one story, a laugh, goodbye.
headline = the guest and the best thing they said, under 12 words. lower_third = a short caption.
""",
    SegmentType.links: _COMMON_RULES + """
This is a SHORT DESK PIECE on The Last Ferry between guests. Vincent ("late_host") speaks alone, wry
and warm, on the subject given in THIS ITEM (a viewer's letter, tomorrow's papers, what's on). No
guests speak. thread_id is null unless you mention an open thread in passing.
headline = the piece in under 12 words. lower_third = "The Last Ferry" plus a short tag.
""",
    SegmentType.vox_pop: _COMMON_RULES + """
This is the LATE VOX POP on The Last Ferry. Vincent ("late_host") hands over in one line; Miles
("reporter") is out in town late at night and asks ONE question; then three or four night owls
answer in a line or two each. Each is speaker "guest" with their own guest_name (first name and
surname), guest_gender and guest_age; different ages and moods, one of them funny. Vincent may add one line
back in the studio. question = the question as a caption. Choose a backdrop id from the LOCATIONS
list; location is the place in words.
""",
}


# Full Time, the sports show at 18:45: Fran at the sports corner, Miles out at the grounds.
_SPORT: dict[SegmentType, str] = {
    SegmentType.sport: _COMMON_RULES + _SPORT_DESK + """
This is a piece on the SPORTS DESK in Full Time. Fran speaks alone, to camera, on what THIS ITEM
says, in its PLACE IN THE SHOW.
headline = the piece in under 12 words. lower_third = "Full Time" plus a short tag.
""",
    SegmentType.field_report: _COMMON_RULES + _SPORT_DESK + """
This is a LIVE REPORT on Full Time. "sport" (Fran) hands to Tamsin in one line; "sport_reporter"
(Tamsin) reports from the place THIS ITEM names: the club this week, training, the mood, an injury,
the darts regulars, what people there said; "sport" thanks her in one line.""" + _TAMSIN + """
Choose a backdrop id from the LOCATIONS list (stadium for the Tides, quarry_field for the Wreckers,
pub for the darts); location is the place in words, never an id.
""",
    SegmentType.interview: _COMMON_RULES + _GUEST_RULES + _SPORT_DESK + """
This is the GUEST on the sports desk in Full Time. Fran ("sport") talks to one guest as THIS ITEM
says: a player, the manager or coach, a darts captain, someone from a smaller club. Short, lively
questions; the guest tells a story or two (a goal, a try, a dressing-room moment, a night at the
oche, how they started) and is honest about the last result as the FACTS give it. The squads, the
manager, the coach and the darts regulars are in the FACTS: use those names.
headline = the guest and the best thing they said, under 12 words. lower_third = a short caption.
""",
    SegmentType.vox_pop: _COMMON_RULES + _SPORT_DESK + """
This is the VOX POP on Full Time. Fran ("sport") hands over in one line; Tamsin ("sport_reporter")
asks supporters ONE question about the club; then three or four answer in a line or two each.""" + _TAMSIN + """ Each is
speaker "guest" with their own guest_name (first name and surname), guest_gender and guest_age;
different ages and moods, one of them funny. question = the question as a caption. Choose a
backdrop id from the LOCATIONS list; location is the place in words.
""",
}

_LIGHT = """Weight: a LIGHTER programme than the main news. Prefer warm, quirky, everyday local
stories, people and what's on; keep grim or heavy stories out unless the briefing names a
BIG RUNNING STORY, which the headlines lead with briefly (what is new), then move on.
"""


BIG_STORY_MIN_MENTIONS = 4      # a peak the desk planned but nobody has covered yet doesn't count
BREAKING_LEAD_S = 2 * 3600      # bulletins lead with a story this long after it broke

_FROM_THE_SCENE = """

FROM THE SCENE: [{id}] {title} broke {mins} minutes ago as breaking news, not yet confirmed. Known so far:
{status}. This report is Miles ("reporter") live from where it happened: what he can now confirm, or
what turned out to be wrong; what people there saw; what happens next. Choose the backdrop for that
place. Set thread_id "{id}" and a thread_status saying what is now confirmed. No casualties or horrors
the story hasn't stated."""


def scene_due(world: World, now: float) -> str | None:
    """The story that broke most recently, if Miles hasn't reported from the scene yet and it
    broke within the window. One field report covers it (the archive shows one, with its thread
    id: a breaking story opens its own thread, so any field report on that thread is the one)."""
    from .config import CONFIG

    covered = {e.get("thread_id") for e in world.archive if e.get("type") == SegmentType.field_report.value}
    due = [t for t in world.open_threads() if t.breaking_ts and t.id not in covered
           and 0 <= now - t.breaking_ts < CONFIG.breaking.scene_window_s]
    return max(due, key=lambda t: t.breaking_ts).id if due else None


def scene_done(world: World, now: float) -> list[str]:
    """Stories that broke recently and that Miles has already reported from the scene: the
    bulletins carry them now, and other field reports should leave them be (on 2026-10-27 the
    next field report went back to the chip-shop fire, and the bulletin between led with it)."""
    covered = {e.get("thread_id") for e in world.archive if e.get("type") == SegmentType.field_report.value}
    return [t.id for t in world.open_threads()
            if t.breaking_ts and t.id in covered and 0 <= now - t.breaking_ts < BREAKING_LEAD_S]

_CONT = """PART TWO: you are CONTINUING the conversation with {name} ({role}) after the break. Use the
same guest_name, guest_role and guest_gender. One line welcoming viewers back, no long reintroduction,
then pick up where it left off and go somewhere new: another story, a different side of them.
Part one, for continuity: keep every fact the same, and do NOT ask these questions again or retell
the answers:
{asked}"""

_COUCH = """ON THE COUCH: {name} ({role}), the guest Vincent has just been talking to, stays on and moves
down the couch for the next guest, as on the big talk shows. Book and welcome a NEW guest: guest_name,
guest_role and guest_gender are the new guest's. Every "guest" line sets guest_name to who is speaking:
the new guest, or "{name}". The new guest gets most of the time; {name} chips in two or three times,
and the two guests talk to each other as well as to Vincent: they react, tease gently, find something
in common or don't. One conversation among three, not two interviews. Earlier, {name} talked about
this (don't go over it again; a callback is fine):
{asked}"""

# Breakfast runs its dozen sofa angles round five times a morning; without this the same angle
# gets the same item every lap (the town's birthday six times, ages that changed between chats).
SOFA_MEMORY = 24                # this morning's sofa headlines shown to the writer
SOFA_SAME_ANGLE = 4             # earlier chats on this item's angle, with an excerpt

_SOFA_SO_FAR = """ON THE SOFA ALREADY THIS MORNING (do NOT retell any of these, even when the angle comes round
again: pick a different person, place or thing, and don't build the chat round anyone, or any pet,
already featured; a passing mention is fine):
{heads}{same}
Facts already given on air this morning are settled: an anniversary, a birthday, an age or a date
said once is not announced again, and never contradicted."""

# Where a piece sits in its show, by show, type and running-order part (a close gets _CLOSE). Left to
# guess, the middle pieces opened and closed the show: on 2026-10-28 all twelve of Coastwide's middle
# links welcomed viewers, and Full Time's rugby on 2026-10-29 said goodbye with ten minutes to go.
_MIDDLE = ("PLACE IN THE SHOW: the MIDDLE of {title}, already under way: no welcome or hello to the viewers (no "
           "good morning, good afternoon or good evening), and no goodbye or goodnight{extra}. ")
_ROLLING = ("PLACE IN THE SHOW: one item in the rolling news, which runs on all day and evening: no "
            "sign-off from anyone, presenter or guest (no goodnight, goodbye or see you tomorrow). The "
            "next item follows straight on.")
_PLACE: dict[tuple[str, SegmentType], dict[str, str]] = {
    ("sport", SegmentType.sport): {
        "open": "PLACE IN THE SHOW: this OPENS Full Time: a quick good evening and welcome to Full Time, the "
                "headlines, and what's coming up.",
        "": _MIDDLE.format(title="Full Time", extra=", and no hand-over to Coastwide") + "Go straight into it.",
    },
    ("magazine", SegmentType.links): {
        "open": "PLACE IN THE SHOW: this OPENS Coastwide: a good evening and welcome, then the banter and "
                "what's coming up.",
        "": _MIDDLE.format(title="Coastwide", extra=", and never \"Coastwide is next\": it is on now")
            + "Come out of the last item, a little banter, and on to what's next.",
    },
    ("panel", SegmentType.links): {
        "open": "PLACE IN THE SHOW: this OPENS The Panel: a brief good evening, then the panel and the first question.",
        "": _MIDDLE.format(title="The Panel", extra=""),
    },
    ("panel", SegmentType.interview): {"": _MIDDLE.format(title="The Panel", extra="")},
    ("chamber", SegmentType.links): {
        "open": "PLACE IN THE SHOW: this OPENS The Chamber: a brief good evening from the council chamber, then "
                "tonight's agenda.",
        "": _MIDDLE.format(title="The Chamber", extra=""),
    },
    ("chamber", SegmentType.interview): {"": _MIDDLE.format(title="The Chamber", extra="")},
    ("chamber", SegmentType.vox_pop): {"": _MIDDLE.format(title="The Chamber", extra="")},
    ("rockpool", SegmentType.links): {
        "open": "PLACE IN THE SHOW: this OPENS Rock Pool: a big hello to the children watching, then what's on.",
        "": _MIDDLE.format(title="Rock Pool", extra=""),
    },
    ("rockpool", SegmentType.interview): {"": _MIDDLE.format(title="Rock Pool", extra="")},
    ("outabout", SegmentType.field_report): {
        "open": "PLACE IN THE SHOW: this OPENS Out and About: a brief good afternoon from where Meg is, then "
                "what's coming up.",
        "": _MIDDLE.format(title="Out and About", extra=""),
    },
    ("outabout", SegmentType.feature): {"": _MIDDLE.format(title="Out and About", extra="")},
    ("outabout", SegmentType.review): {"": _MIDDLE.format(title="Out and About", extra="")},
    ("outabout", SegmentType.vox_pop): {"": _MIDDLE.format(title="Out and About", extra="")},
    ("phonein", SegmentType.links): {
        "open": "PLACE IN THE SHOW: this OPENS Have Your Say: a brief good morning, then the question and the guest.",
        "": _MIDDLE.format(title="Have Your Say", extra=""),
    },
    ("phonein", SegmentType.interview): {"": _MIDDLE.format(title="Have Your Say", extra="")},
    ("phonein", SegmentType.call): {"": _MIDDLE.format(title="Have Your Say", extra="")},
    ("quayside", SegmentType.links): {
        "open": "PLACE IN THE SHOW: this OPENS Quayside: a brief good afternoon, then the figures.",
        "": _MIDDLE.format(title="Quayside", extra=""),
    },
    # Without these every Quayside item said good afternoon (2026-11-03), and the next writer's "how they
    # began" was Howard's same hello, not the shop it was about.
    **{("quayside", t): {"": _MIDDLE.format(title="Quayside", extra="")}
       for t in (SegmentType.field_report, SegmentType.interview, SegmentType.consumer, SegmentType.feature,
                 SegmentType.vox_pop)},
    ("inquiry", SegmentType.links): {
        "open": "PLACE IN THE SHOW: this OPENS The Inquiry: a brief good evening, then straight into the story.",
        "": _MIDDLE.format(title="The Inquiry", extra=""),
    },
    ("inquiry", SegmentType.interview): {"": _MIDDLE.format(title="The Inquiry", extra="")},
    ("inquiry", SegmentType.feature): {"": _MIDDLE.format(title="The Inquiry", extra="")},
    # Every piece but the monologue and the close, in every part: on 2026-11-18 a returning guest's chat at 22:05
    # opened "Good evening" and ended "Good night, Port Wexley", and the vox pop after it said good evening again.
    **{("late", t): {p: _MIDDLE.format(title="The Last Ferry", extra=": Vincent says goodnight at the end of the "
                                       "show" + ("; welcoming the guest on and thanking them is fine"
                                                 if t is SegmentType.interview else ""))
                     for p in ("", "cont", "couch")}
       for t in (SegmentType.links, SegmentType.interview, SegmentType.vox_pop)},
    ("news", SegmentType.bulletin): {"": _ROLLING},
    # Every news field report, sport desk and interview opened "Good evening" (2026-11-18, two weeks of the cache).
    **{("news", t): {"": _ROLLING + " No hello either (no good evening or good morning): it follows on from the "
                             "item before" + ("; welcoming the guest and thanking them is fine."
                                              if t is SegmentType.interview else ".")}
       for t in (SegmentType.field_report, SegmentType.sport, SegmentType.interview)},
    # Morning Tide's news on the hour and half hour greets the viewers just tuning in, as breakfast TV does.
    ("breakfast", SegmentType.bulletin): {"": "PLACE IN THE SHOW: the news on the hour or half hour in Morning Tide, "
                                              "already under way: a quick good morning is fine; no goodbye."},
}

# The pieces that are not in a show's running order, or that it never writes: no place in the show.
_NO_PLACE = {SegmentType.bumper, SegmentType.ad_break, SegmentType.testcard, SegmentType.repeat,
             SegmentType.teletext, SegmentType.breaking, SegmentType.documentary, SegmentType.film,
             SegmentType.advert, SegmentType.continuity, SegmentType.filler}


CAME_ROUND = 6                     # the earlier headlines a brief that has come round again is shown
CAME_ROUND_SHOWS = ("late", "sport", "panel", "inquiry")
CAME_ROUND_CHARS = 220             # of each earlier item's text: the letter's question is in its first lines


def _came_round(world: World, show: schedule.Show, seg_type: SegmentType, brief: str) -> str:
    """For a brief this show has already used today: what it made then, and that this time is something new.

    A show's order wraps, and its briefs come round with it, word for word. On the 2026-11-21 night The Last
    Ferry read the same viewer's letter five times and the same papers four, Full Time gave its league round-up
    three times, and every show listed the earlier items under "do NOT do these again". The same brief got the
    same item; told what that brief made before, The Chamber's stopped (chamber._in_turn, which does its own).
    Coastwide, Morning Tide and Out and About have their own memory of an item on the same brief."""
    if not brief or show.id not in CAME_ROUND_SHOWS:       # the others have a memory of their own for it
        return ""
    with world.lock:
        before = [(e["headline"], e.get("text") or "") for e in world.archive if e["date"] == world.last_date
                  and e.get("show") == show.id and e.get("brief") == brief and e["type"] == seg_type.value
                  and e.get("headline")]
    if not before:
        return ""
    # With what each said, not its headline alone: The Last Ferry's three letters of 2026-11-22 asked the same
    # thing (who keeps the town going at night) under headlines that shared two words of nine.
    heads = dict(before[-CAME_ROUND:])
    return (". This kind of item has come round before on today's programme, as "
            + "; ".join(f"\"{h}\" (\"{_opening_of(t)}\")" if t else f"\"{h}\"" for h, t in heads.items())
            + ": do NOT write that again, nor ask or answer the same thing in other words. Something new this time: "
              "other people, another subject and a headline of its own")


def _opening_of(text: str, chars: int = CAME_ROUND_CHARS) -> str:
    """The start of an aired item's text, cut at a word."""
    text = " ".join(text.split())
    return text if len(text) <= chars else text[:chars].rsplit(" ", 1)[0] + "..."


def _still_to_come(show: schedule.Show, part: str, at: float) -> str:
    """For an item in the middle of a programme with an ending of its own: how long is left, so nothing in it is
    the last. The Panel said "our final round of the evening" at 20:38 and ran six more items (2026-11-21)."""
    left = schedule.show_end(at) - at
    if part or not show.closing or left < 240:
        return ""
    return (f" About {round(left / 60)} minutes of {_title(show)} are still to come after this: it is not the last "
            "item, so nobody calls anything the \"final\" or \"last\" round, question or word, and nothing is summed up.")


_COMING_KIND = {SegmentType.feature: "a filmed report", SegmentType.interview: "a guest in the studio",
                SegmentType.vox_pop: "the vox pop", SegmentType.consumer: "the consumer slot",
                SegmentType.weather: "the weather", SegmentType.review: "a review",
                SegmentType.field_report: "a report"}
COMING_UP = 2                    # the items a link may trail
# The shows whose middle links are told what comes next, and checked against each other with no brief: Coastwide only.
# Out and About, Rock Pool and Quayside remember their own items too, but their links were never tried with it.
LINKS_TRAIL = ("magazine",)


def _coming_up(world: World, show: schedule.Show, pos, at: float) -> str:
    """What really comes after a link, in order, to the next link: the kind of item, and tonight's planned subject
    and guest when the running order has one. Told only the kinds ("a filmed report, a guest in the studio"),
    Coastwide's links trailed guests and films that never came: "Dougal Crane on the roof of the old cannery, and
    a studio guest from the harbour who has very firm views on the hake" (2026-11-21, 18:56). Only what fits before
    the programme's close: the last link of the replay trailed two items the hour never reached."""
    if pos is None or show.id not in LINKS_TRAIL:
        return ""
    rows, brk = [], False
    t = at + show.target_for(show.item(pos))
    # The opening is timed a moment before the show starts (after the bumper, as Full Time ends): its end is the
    # show's, not Full Time's. Asked at 18:59, the scratch evening of 2026-11-22 told Coastwide's opening "nothing
    # more of this programme but its goodbye", and it trailed the Christmas lights.
    probe = at if schedule.show_at(at).id == show.id else at + 300
    room = schedule.show_end(probe) - show.closing_s
    for p in range(pos + 1, pos + 10):
        it = show.item(p)
        if it.type is SegmentType.links or len(rows) == COMING_UP:
            break
        t += show.target_for(it)
        if t > room:
            break
        if it.type is SegmentType.ad_break:
            brk = brk or not rows
            continue
        kind = _COMING_KIND.get(it.type)
        if not kind:
            continue
        slot = rundown.peek(world, show, p)
        what = (slot or {}).get("subject") or it.brief
        guest = (slot or {}).get("guest")
        rows.append(kind + (f": {what.rstrip('.')}" if what else "") + (f" (with {guest})" if guest else ""))
    if not rows:
        return ("\n\nWHAT COMES NEXT: nothing more of this programme but its goodbye, so trail nothing; a nod to "
                f"{_title(schedule.show_at(schedule.show_end(at)))} later is fine.") if t > room else ""
    return ("\n\nWHAT COMES NEXT, in this order" + (", after the break" if brk else "") + ":\n"
            + "\n".join(f"  - {r}" for r in rows)
            + "\nTrail only these, as they are given here, or nothing: no other guest, film, place or subject is "
              "coming, so name none, and don't promise anything later in the programme.")


def _guest_has_gone(world: World) -> str:
    """The Inquiry, once THE GUEST's second part is written: they have left. On 2026-11-21 Gerald Thorne finished
    at 20:07 and was trailed four more times ("the same questions go to you when we come back")."""
    with world.lock:
        done = any(e["date"] == world.last_date and e.get("show") == inquiry.SHOW
                   and (e.get("brief") or "").startswith("THE GUEST, part two") for e in world.archive)
    return ("\n\nTHE GUEST has given both parts of their interview and has LEFT the studio: nobody says they are "
            "here, back with us, coming up or still to answer, and nothing is put to them.") if done else ""


# The programme's own promises, not any "will": "who should ask the mayor what it will cost" is a fair vox pop.
_STILL_TO_COME = re.compile(r"\b(?:we'll|we will|we're going to|we are going to|next|coming up|after the break|"
                            r"in a moment|here to|joins us|is with us|back with us|still to answer|when we come back)\b",
                            re.I)


def trails_gone_guest(script, world: World) -> list[str]:
    """The sentences of an Inquiry item that speak of THE GUEST as still to come, once they have LEFT. The prompt
    says so, and on the 2026-11-22 night four of Miles's films after the mayor's second part still had "exactly
    the question we will put to the mayor in the studio" and "Helen Strand is here to say what that means"."""
    if not _guest_has_gone(world):
        return []
    guest = (inquiry.tonight(world) or {}).get("guest") or ""
    if not guest:
        return []
    p = next((x for x in world.people if x.name and same_person(x.name, guest)), None)
    office = (p.role.split(",")[0].split(" of ")[0].strip().lower() if p and p.role else "")
    names = [guest, guest.split()[-1]] + ([f"the {office}"] if office and len(office.split()) <= 2 else [])
    who = re.compile(r"\b(?:" + "|".join(re.escape(n) for n in names) + r")\b", re.I)
    out = []
    for l in getattr(script, "lines", []):
        for s in re.split(r"(?<=[.!?])\s+", getattr(l, "text", "")):
            if who.search(s) and _STILL_TO_COME.search(s):
                out.append(s.strip())
    return out


def _place(show: schedule.Show, seg_type: SegmentType, part: str) -> str:
    """Where a piece sits in its show: _PLACE's word for it, or else, in a show with an opening of its own, the
    middle of it (not its opening or its close). Until 2026-11-18 a piece _PLACE didn't name had none: in two
    weeks of the cache over 1,100 middle pieces in seven shows opened "Good morning" or "Good evening" (all of
    Coastwide's interviews, features and vox pops; 353 of Morning Tide's 376 sofa chats; every field report in
    the news), the news's sport said "goodnight from the corner", and The Last Ferry's guests said goodnight
    with the show running on."""
    place = _PLACE.get((show.id, seg_type), {}).get(part)
    if place is not None or part in ("open", "close") or seg_type in _NO_PLACE or not show.opens:
        return place or ""
    guest = seg_type in (SegmentType.interview, SegmentType.call)
    return _MIDDLE.format(title=_title(show), extra="; welcoming the guest or caller on and thanking them is fine"
                          if guest else "")

# The programme is named: Pat is "presenter, Coastwide" in the briefing, and every goodbye of The Inquiry
# from 2026-10-31 to 11-02 thanked viewers for watching Coastwide.
# No hello: all five closes of 2026-11-21 opened "Good evening", Coastwide's "Good evening, and welcome to Coastwide".
_CLOSE = """This is the END of {title}. Wrap up warmly: a nod to what was on, thanks to anyone
who joined you, a {goodbye} from {title} (if the programme is named, it is {title}, never another
programme); {next_title} follows at {next_at}. No new stories. No hello or welcome: the viewers have been
watching all along, so it opens straight into the wrap-up, never "good evening" or "welcome to"."""

# The last interview per show, so a "cont" part keeps the same guest (see schedule.py).
_last_interview: dict[str, dict] = {}

# Shows from outside this package (entertainment/) plug in here, by show id, rather than as more
# branches below: the split between the channels (docs/ENGINE.md) runs through these.
SHOW_SYSTEMS: dict[str, dict[SegmentType, str]] = {}     # the show's system prompts, per item type
BRIEF_HOOKS: dict[str, Callable[[World, str], str]] = {}  # expand a brief's tokens ("{r2}") from a booking
PROMPT_HOOKS: dict[str, Callable[[World], str]] = {}      # the show's booking, added to every item's prompt
TEMPLATE_HOOKS: dict[str, Callable] = {}   # (seg_type, world, rng, part, work, brief) -> a stand-in, or None
SEAT_HOOKS: dict[str, Callable[[World], list[str]]] = {}  # who sits on the set all show (seg.work["seats"])
BOOKED_SHOWS: set[str] = set()      # every guest is booked: no recent-guest or been-on-before re-asks
DEBATE_SHOWS: set[str] = set()      # an interview has several guests, each line naming its speaker
# A pinned item's script (schedule.Show.pinned), written in code by its key: (world, seg, schema) -> script. The bells
# at midnight on Christmas Eve (christmas.py), the New Year's countdown. It skips the model and its checks.
PINNED: dict[str, Callable] = {}

_COUNT = ("Ten.", "Nine.", "Eight.", "Seven.", "Six.", "Five.", "Four.", "Three.", "Two.", "One.")


def countdown_script(world: World, seg: Segment, schema):
    """The last ten seconds of the year, in the anchor's voice: pinned at 23:59:50 with a beat of a second
    (schedule.Item.beat_s), so "Happy New Year" falls on midnight. docs/NEW_YEAR.md, 2026-12-04."""
    lines = [{"speaker": "anchor", "text": n} for n in _COUNT] + [{"speaker": "anchor",
                                                                   "text": f"Happy New Year, {world.town}!"}]
    script = schema.model_validate({"lines": lines[:1], "headline": "Happy New Year", "lower_third": "Midnight",
                                    "thread_id": None})
    script.lines = [type(script.lines[0]).model_validate(l) for l in lines]   # eleven: past a link's ten, which
    return script                                                             # caps the model, not code


PINNED["countdown"] = countdown_script

UNFILED_SHOWS: set[str] = set()     # never files an item under a news story, whatever thread_id it sets
CAPTION_HOOKS: dict[str, Callable] = {}   # (world, guest name) -> their caption on this show, or None
CHECK_HOOKS: dict[str, Callable] = {}     # (seg, script, world): raise llm.LLMError if the script won't do
# A script's most lines, where the type's own cap is too few for the show: one cap for all its items, or one per item
# type ({SegmentType.links: 16, ...}; a type not named keeps its own). The Slipway's 16 lifted its links from 12 but
# left its interviews at their own 16, about 150 s, under targets of 220 s: the 2026-11-21 evening's feature ran
# 112 s, and its how-to came back at 21 lines twice and aired as a 15 s template.
LINE_CAPS: dict[str, int | dict[SegmentType, int]] = {}


def line_cap(show_id: str, seg_type: SegmentType) -> int | None:
    cap = LINE_CAPS.get(show_id)
    return cap.get(seg_type) if isinstance(cap, dict) else cap
AFTER_HOOKS: dict[str, Callable] = {}     # (seg, world): once seg.lines are set, e.g. which line shows what
# A phone-in on a show from outside: (world) -> the guest in the studio who answers callers (Have Your Say's is
# phonein's), so their lines aren't the caller's; and how a caller's memory names the show.
STUDIO_HOOKS: dict[str, Callable[[World], str | None]] = {}
CALLED: dict[str, str] = {}
# A drama (Channel 8's soap): its speakers are characters played by actors, fiction inside the town. Nothing it says
# reaches the town: no headline, no person, memory or loose end, no story; its archive entry says only that it aired.
FICTION_SHOWS: set[str] = set()


def big_story(world: World):
    """The one running story a light show shouldn't skip: something that broke as breaking news
    today, else the most-covered thread at its peak."""
    broke = [t for t in world.open_threads() if t.breaking == world.last_date]
    if broke:
        return max(broke, key=lambda t: (t.updated, t.mentions))
    peak = [t for t in world.open_threads() if t.phase == "peak" and t.mentions >= BIG_STORY_MIN_MENTIONS]
    return max(peak, key=lambda t: (t.mentions, t.updated), default=None)


def _sofa_so_far(world: World, show: schedule.Show, brief: str, part: str) -> str:
    """What the sofa has already done this morning, for the next chat (or the goodbye's nod)."""
    aired = world.aired_today(SegmentType.sofa.value, show.id)
    if not aired:
        return ""
    heads = "\n".join(f"  - {e['headline']}" for e in aired[-SOFA_MEMORY:])
    if part == "close":
        guests = _guests_so_far(world, show)
        return f"ON THE SOFA THIS MORNING (for the nod to what was on):\n{heads}" + (
            f"\nAND IN THE ARMCHAIR:\n{guests}" if guests else "")
    same = [e for e in aired if brief and e.get("brief") == brief][-SOFA_SAME_ANGLE:]
    same_s = ("\nEARLIER CHATS ON THIS ITEM'S ANGLE, how they began (find something else):\n"
              + "\n".join(f"  - {e['headline']}: {e['text']}" for e in same)) if same else ""
    return _SOFA_SO_FAR.format(heads=heads, same=same_s)


# Coastwide runs the same dozen kinds of item round its hour, and like the breakfast sofa it wrote the
# same item each lap: in the hour of 2026-10-29 the chip-shop vox pop five times, Dev's sourdough
# starter three times, Biscuit the harbour cat, the darts, the estuary birds, the rogue roofer and
# Oliver Fenwick-Hale twice each, and "clocks and chips" in nearly every link.
SHOW_MEMORY = 30                # today's items on the show listed for the next writer
SHOW_SAME_TYPE = 4              # earlier items of this item's kind, with how they began
SHOW_SAME_BRIEF = 4             # and earlier items on this item's brief, however far back
# Quayside joined on 2026-11-03: its two-item loop aired the haberdashery's new owners four times in ten
# minutes. Out and About had the memory, but its painter came round again with the same headline: six
# feature angles a lap put the last feature on her angle out of the last four features.
REMEMBERS_ITS_SHOW = {"magazine": "COASTWIDE", "outabout": "OUT AND ABOUT", "rockpool": "ROCK POOL",
                      "quayside": "QUAYSIDE"}


def _own_words(script, name: str | None) -> list[str]:
    """What one guest said in a script, line by line: `name`'s lines (a line names its guest, or the script has
    one), or with None the phone-in caller's, the guest lines that name nobody."""
    out = []
    for l in getattr(script, "lines", []):
        if getattr(l, "speaker", "") != "guest":
            continue
        own = getattr(l, "guest_name", None)
        if (own is None) if name is None else (own or getattr(script, "guest_name", None) or "").strip().lower() == name.strip().lower():
            out.append(l.text)
    return out


def remembers(show: schedule.Show) -> str:
    """The show's title in its memory of today, or "" for a show without one: by id, or the version's own
    (Show.remembers: the Christmas programmes, christmas.py)."""
    return REMEMBERS_ITS_SHOW.get(show.id) or show.remembers
_SHOW_TYPES = (SegmentType.links, SegmentType.feature, SegmentType.interview, SegmentType.vox_pop,
               SegmentType.consumer, SegmentType.review, SegmentType.field_report)

_SHOW_SO_FAR = """ON {title} ALREADY TODAY (do NOT do any of these again, even when this kind of item
comes round: a different subject, question, person, place, pet or food; a callback or passing mention is fine):
{heads}{same}"""


def _its_days(world: World) -> set[str]:
    """The days a show's memory of today reads: today, and in the hour after midnight yesterday too. The day rolls
    when an item is written past twelve, so a programme across midnight (Midnight on the Quay, Midnight at the
    Harbour Wall) forgot its first half hour and asked its guests round again (docs/NEW_YEAR.md, 2026-12-05)."""
    if time.localtime(schedule.now()).tm_hour:
        return {world.last_date}
    return {world.last_date, (date.fromisoformat(world.last_date) - timedelta(days=1)).isoformat()}


def _show_so_far(world: World, show: schedule.Show, seg_type: SegmentType, part: str, brief: str = "") -> str:
    """What a show with a loop has already done today, for the next item (or the goodbye's nod)."""
    title = remembers(show)
    if not title or seg_type not in _SHOW_TYPES:
        return ""
    kinds = {t.value for t in _SHOW_TYPES}
    with world.lock:
        aired = [e for e in world.archive
                 if e["date"] in _its_days(world) and e.get("show") == show.id and e["type"] in kinds]
    if not aired:
        return ""
    heads = "\n".join(f"  - {e['type'].replace('_', ' ')}: {e['headline']}" for e in aired[-SHOW_MEMORY:])
    if part == "close":
        return f"ON {title} TODAY (for the nod to what was on):\n{heads}"
    mine = [e for e in aired if e["type"] == seg_type.value]
    on_brief = [e for e in mine if brief and e.get("brief") == brief][-SHOW_SAME_BRIEF:]
    same = [e for e in mine if e in on_brief or e in mine[-SHOW_SAME_TYPE:]]
    kind = seg_type.value.replace("_", " ")
    if seg_type is SegmentType.links and show.id in LINKS_TRAIL:
        # Shown how the last links began and told only to avoid their subjects, Coastwide's links copied the
        # opening: seven began "Clive, you've gone quiet again, which in your case means..." and four carried the
        # caption "The Harbour at First Light" (2026-11-22). So the words and captions are named as off limits.
        same_s = ("\nTHE LAST LINKS, how they began and their captions. This link begins with other words and "
                  "another idea (not the same line to Clive, not the same joke), and its caption (lower_third) is "
                  "its own, none of these:\n"
                  + "\n".join(f"  - \"{e['text'][:90]}...\" (caption: {e.get('caption') or '?'})" for e in same)
                  ) if same else ""
    else:
        same_s = (f"\nTHE LAST {kind.upper()}S, how they began. This {kind} is about none of these subjects, not "
                  "even from a new angle:\n" + "\n".join(f"  - {e['headline']}: {e['text'][:160]}" for e in same)
                  ) if same else ""
    return _SHOW_SO_FAR.format(title=title, heads=heads, same=same_s)


def _first_words(text: str, n: int = 8) -> list[str]:
    return re.findall(r"[a-z']+", (text or "").lower())[:n]


def _caption_words(caption: str) -> set[str]:
    return {w for w in re.findall(r"[a-z']+", re.sub(r"^\s*coastwide\s*[:|-]\s*", "", (caption or "").lower()))
            if w not in ("the", "a", "and", "of", "at", "on", "in")}


def link_echoes(script, world: World, show: schedule.Show, part: str = "") -> list[str]:
    """What a Coastwide link repeats from the show's earlier links today: its opening words (the first four the
    same, or most of the first eight) or its caption. On 2026-11-22 seven links began "Clive, you've gone quiet
    again, which in your case means..." (two word for word, with the same reply) and four were captioned "The
    Harbour at First Light". The opening and the goodbye are their own, and are left alone.

    Have Your Say's travel too, by its opening only (the travel's caption is rightly the same each time): on
    2026-12-17 its five links from 09:57 began "Right, let's get you up to speed on the roads and the tide before we
    go back to the phones" and read the same times, the last one copied from SAID SO FAR (12-11 the same, in fog)."""
    phone = show.id == phonein.SHOW
    if (show.id not in LINKS_TRAIL and not phone) or part in ("open", "close"):
        return []
    lines = getattr(script, "lines", []) or []
    first = _first_words(lines[0].text if lines else "")
    cap = _caption_words(getattr(script, "lower_third", "") or "")
    with world.lock:
        earlier = [e for e in world.archive if e["date"] == world.last_date and e.get("show") == show.id
                   and e["type"] == SegmentType.links.value]
    out = []
    for e in earlier:
        old = _first_words(e.get("text", ""))
        if len(first) >= 4 and (first[:4] == old[:4]
                                or len(set(first) & set(old)) / max(1, len(set(first) | set(old))) >= 0.6):
            out.append(f"it begins as an earlier link did: \"{' '.join(old)}...\"")
            break
    for e in earlier if not phone else ():
        old = _caption_words(e.get("caption", ""))
        if cap and old and len(cap & old) / len(cap | old) >= 0.6:
            out.append(f"its caption is an earlier link's: \"{e['caption']}\"")
            break
    return out


FIELD_MEMORY = 3                # the last field reports on this show the next one is shown


def _field_so_far(world: World, show: schedule.Show) -> str:
    """The show's last few field reports, so the next goes somewhere else: with nothing to say
    otherwise, two in a row took the same story (the harbour-wall pupils, then the one fire
    engine, on 2026-10-27)."""
    last = world.aired_today(SegmentType.field_report.value, show.id)[-FIELD_MEMORY:]
    if not last:
        return ""
    heads = "\n".join(f"  - {e['headline']}" + (f" [{e['thread_id']}]" if e.get("thread_id") else "") for e in last)
    return ("MILES'S LAST REPORTS (this one goes to a different story and place: do not follow up the "
            f"threads named here; a passing mention is fine):\n{heads}")


QUIET_THREADS = 4               # open threads beyond the briefing's offered to a news field report


def _quiet(world: World, exclude: set[str], auction: bool = True) -> list:
    """The quiet stories themselves, the ones `_quiet_threads` lists, in its order."""
    shown = {t.id for t in world.briefing_threads(auction)} | exclude
    return sorted((t for t in world.board_threads()
                   if t.id not in shown and (auction or not quay.about_the_auction(t.title))),
                  key=lambda t: (not t.next_development, t.moved_ts))[:QUIET_THREADS]


def _reported_already(script, world: World, show: schedule.Show) -> str | None:
    """The headline of one of Miles's last reports on this show that the new one tells again, by its thread or
    its headline's words, or None. The prompt lists them ("this one goes to a different story and place"), and
    on the 2026-11-21 night Haiku wrote "Hake Glut Keeps Fish Quay Busy Into the Night" fourteen times running
    from 23:06 to 23:48, the same headline three times in that list. One item a cycle never makes two of the
    news's last four (`_same_story_again`), so nothing caught it."""
    headline, tid = getattr(script, "headline", "") or "", getattr(script, "thread_id", None)
    for e in reversed(world.aired_today(SegmentType.field_report.value, show.id)[-FIELD_MEMORY:]):
        if (tid and e.get("thread_id") == tid) or (headline and same_story_words(headline, e.get("headline") or "")):
            return e.get("headline") or headline
    return None


def _send_miles(world: World, show: schedule.Show, was: str) -> str:
    """The second ask for a field report that told his last one again: the code names the story he goes to, the
    first quiet one he hasn't just done, since "a different story" alone got the same one back."""
    recent = {e.get("thread_id") for e in world.aired_today(SegmentType.field_report.value, show.id)[-FIELD_MEMORY:]}
    auction = not _auction_on_news(world, show)
    go = next(iter(_quiet(world, recent - {None}, auction)), None) or next(
        (t for t in world.briefing_threads(auction) if t.id not in recent), None)
    out = f"\n\nNOT \"{was}\": Miles has only just reported that (MILES'S LAST REPORTS), from that very place. "
    if go is None:
        return out + "This report is another story altogether, from somewhere else in the town."
    return (out + f"This report is on [{go.id}] {go.title}: {said_status(go)}"
            + said_next(go)
            + f". Set thread_id to \"{go.id}\", put him where that story is (another backdrop and location), "
              "and give it a headline of its own.")


def asked_with_no_voice(script, world: World) -> list[str]:
    """The people a field report puts a question to, who have no voice in it, or []. On the 2026-11-21 night Miles
    asked "Ivy, what's the story?" and Gordon answered ("Gordon Pell here, and I'll just add that the clear sky...");
    "Colin, how's the bin looking?" got Gordon's frost; "Ivy, what's the quay looking like tonight?" got Miles's own
    answer. Only the presenters speak in a field report, so the answer goes to one of them."""
    if not isinstance(script, FieldReportScript):
        return []
    with world.lock:
        cast = {c.name.split()[0] for c in world.characters if c.name}
        known = {p.name.split()[0] for p in world.people if p.name} - cast
    asked = []
    for l in script.lines:
        for q in re.findall(r"[^.!?]*\?", l.text):
            asked += [n for n in re.findall(r"\b([A-Z][a-z]+)\b(?=\s*[,?])", q) if n in known]
    return list(dict.fromkeys(asked))


def _quiet_threads(world: World, exclude: set[str], auction: bool = True) -> str:
    """Open threads the briefing doesn't list, for a news field report to pick up before it
    invents a story: told to go somewhere other than Miles's last three, with only the
    briefing's five to choose from, it started new ones (four "second fire engine" threads and
    five "estuary tide in the wind" on 2026-10-27). Those with a planned NEXT first, then the
    longest quiet, which they also keep from fading. `auction` False (the news has reported it)
    leaves out a thread made of the auction, as the briefing does."""
    quiet = _quiet(world, exclude, auction)
    if not quiet:
        return ""
    rows = "\n".join(f"  - [{t.id}] {t.title}: {said_status(t)}" + said_next(t) for t in quiet)
    return ("QUIET STORIES (open, not in the briefing's list): pick one of these up before starting a new "
            "story; set thread_id to it and deliver its NEXT step (one marked NOT YET only built up to, never "
            "told as done). Start a new story only if none fits.\n" + rows)


_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def _day_not_come(ask: str, asked: str, today: str) -> str | None:
    """The weekday a loose end turns on ("whether the rye sold out on a Monday") if none has come since it was asked
    (`asked`, `today`: ISO dates), or None. Dev Ramachandran was asked it on Saturday and answered it on Sunday."""
    try:
        start, end = date.fromisoformat(asked), date.fromisoformat(today)
    except ValueError:
        return None
    days = {(start + timedelta(days=i)).weekday() for i in range(1, (end - start).days + 1)}
    for m in re.finditer(r"\b(?:on|by|this|next|last|come)\s+(?:a\s+)?(" + "|".join(_WEEKDAYS) + r")s?\b", ask, re.I):
        wd = _WEEKDAYS.index(m.group(1).lower())
        if wd not in days:
            return m.group(1).capitalize()
    return None


def _not_settled(ask: str, world: World | None, asked: str = "") -> str:
    """A loose end whose answer is a story's step that hasn't come yet: the guest says so. On the 2026-11-22 night's
    replay Ivy Marchetti, asked "whether the new mooring rope went on before the big tide", said it "went on
    Thursday", with the rope's fitting the story's NEXT for Monday."""
    if not ask or world is None:
        return ""
    if asked and (day := _day_not_come(ask, asked, world.last_date)):
        return f" Its answer isn't known yet: no {day} has come since it was asked, so they say it hasn't happened yet."
    words = status_words(ask)
    with world.lock:
        for t in world.board_threads():
            nxt = said_next(t)
            if "NOT YET" in nxt and words and len(words & status_words(t.next_development)) / len(words) >= 0.4:
                due = nxt.split("(", 1)[1].split(";")[0]                  # "due on Monday 23 November"
                return (f" Its answer isn't known yet: it is the next step of [{t.id}] {t.title}, {due}, so they "
                        "say it hasn't happened yet.")
    return ""


def _return_offer(p, world: World | None = None) -> str:
    """A guest with a loose end, offered back with what they said last time."""
    end = p.loose_ends[-1]
    said = "; ".join(m["said"] for m in p.memories[-2:]) or "(not noted)"
    return (f"A RETURN VISIT, if it suits THIS ITEM: {p.name} ({p.role}) was on {end['show']} on "
            f"{datetime.fromisoformat(end['date']):%A %d %B}. Last time: {said}. Something to ask them: {end['ask']}."
            + _not_settled(end["ask"], world, end.get("date", "")) +
            " Book them again and pick that up (welcome them back, no long reintroduction; keep what they said "
            "last time the same), or book someone new if it doesn't fit.")


def _guests_so_far(world: World, show: schedule.Show) -> str:
    """This morning's guests in the armchair, one headline each."""
    return "\n".join(f"  - {e['headline']}" for e in world.aired_today(SegmentType.interview.value, show.id))


def _title(show: schedule.Show) -> str:
    """The programme's name as it is said: "Out and About", not "OUT AND ABOUT" or "Out And About"."""
    words = [w[:1].upper() + w[1:] for w in show.title.lower().split()]   # not str.title(): "Hugh'S"
    return " ".join(w.lower() if i and w.lower() in ("and", "of", "the", "at", "on") else w for i, w in enumerate(words))


def _part(show: schedule.Show, at_ts: float | None = None) -> str:
    """'morning', 'afternoon', ... for greetings, when the item airs (`at_ts`), not when it is written: an item
    written at 23:55 airs after midnight. Breakfast is always the morning."""
    return "morning" if show.id == "breakfast" else schedule.part_of_day(at_ts or schedule.now())


def _greeting(show: schedule.Show, at_ts: float | None = None) -> str:
    """The word after "good" in a hello: there is no "good night" hello, so the night says evening."""
    part = _part(show, at_ts)
    return "evening" if part == "night" else part


def _booked_here(world: World, show: schedule.Show, part: str, work: dict) -> frozenset[str] | None:
    """Who this item has booked, never told to rest (World.rested_line): The Panel's panellists, The Inquiry's
    guest, the phone-in's, the running order's, a guest asked back or still on the couch. None for a show whose
    every guest is booked elsewhere (a quiz, a debate from outside): no rest line at all."""
    if show.id in BOOKED_SHOWS or show.id in DEBATE_SHOWS:
        return None
    names = {(work.get("planned") or {}).get("guest"), work.get("return_guest")}
    if part in ("cont", "couch"):
        names.add(_last_interview.get(show.id, {}).get("name"))
    if show.id == panel.SHOW:
        names |= {p.get("name") for p in (panel.tonight(world) or {}).get("panellists", [])}
    if show.id == inquiry.SHOW:
        names.add((inquiry.tonight(world) or {}).get("guest"))
    if show.id == phonein.SHOW:
        names.add((phonein.today(world) or {}).get("guest"))
    return frozenset(n for n in names if n)


def build_prompt(seg_type: SegmentType, world: World, *, target_s: float,
                 show: schedule.Show | None = None, part: str = "", brief: str = "",
                 at_ts: float | None = None, work: dict | None = None,
                 tips: list[str] | None = None) -> tuple[str, str]:
    """System and user prompt. `part` and `brief` come from the show's running order:
    the big running story only at the top of a programme that has one, a second part
    with the same guest, the sign-off."""
    from .config import CONFIG

    show = show or schedule.get("news")
    words = int(target_s / 60 * CONFIG.broadcast.words_per_minute)
    table = {"breakfast": _BREAKFAST, "magazine": _MAGAZINE, "late": _LATE, "sport": _SPORT,
             "inquiry": _INQUIRY, "quayside": _QUAYSIDE, "panel": _PANEL, "chamber": _CHAMBER, "phonein": _PHONEIN,
             "outabout": _OUTABOUT, "rockpool": _ROCKPOOL}.get(show.id) or SHOW_SYSTEMS.get(show.id, {})
    system = table.get(seg_type, _SYSTEM.get(seg_type, ""))
    work = work or {}
    system = system.format(station=show.station, tone=show.tone, weight=_LIGHT if show.light else "",
                           interrupting=work.get("interrupting", "the programme"),
                           source=work.get("source", breaking.FROM_VIEWER))
    auction = not _auction_on_news(world, show)
    booked = _booked_here(world, show, part, work)
    user = (
        f"TOWN BRIEFING\n{world.summary_for_prompt(show.cast_for(seg_type), auction=auction, sitting=show.id == chamber.SHOW, booked=booked, at=at_ts)}\n\n"
        f"Write the {seg_type.value.replace('_', ' ')} segment. "
        f"Word budget: about {words} words total across all lines (plus or minus fifteen percent). "
        f"Today is {date.fromtimestamp(at_ts or schedule.now()):%A %d %B}; it is the {_part(show, at_ts)}, so any "
        f"greeting is \"good {_greeting(show, at_ts)}\". {schedule.clock_line(at_ts or schedule.now())}"
    )
    if show.light and show.id not in ("sport", outabout.SHOW, "rockpool"):   # their own facts, not the news
        big = big_story(world)
        if big and show.opens and part != "open" and seg_type is not SegmentType.bulletin:
            user += (f"\n\nBIG RUNNING STORY: [{big.id}] {big.title}. It was covered at the top of the programme: "
                     "a passing mention at most, and nothing about it unless it fits this item.")
        else:
            user += (f"\n\nBIG RUNNING STORY: [{big.id}] {big.title}"
                     + (said_next(big, at_ts) if big.next_development else "; NEXT: no new step yet")
                     if big else "\n\nNo big running story today: keep it light.")
    cont = _last_interview.get(show.id) if part == "cont" and seg_type is SegmentType.interview else None
    couch = _last_interview.get(show.id) if part == "couch" and seg_type is SegmentType.interview else None
    # The tides are breakfast small talk, not for its guest: Rosie read Marjorie the ferry's
    # low-water gap in the middle of her book (2026-10-27).
    if seg_type is SegmentType.weather or show.id == "late" or (
            show.id == "breakfast" and seg_type is not SegmentType.interview) or (
            show.id == phonein.SHOW and seg_type is SegmentType.links) or (   # the travel: the ferries and the tide
            show.id == outabout.SHOW and seg_type is SegmentType.field_report):   # Meg's walk: the tide
        airs = datetime.fromtimestamp(at_ts or schedule.now())      # the tide and the ferry as they are when it airs
        user += "\n\n" + tides.for_prompt(airs.date(), forecast.sky_at(world, airs), now=airs)
    elif getattr(show, "id", None) not in FICTION_SHOWS and (off := tides.ferry(
            date.fromtimestamp(at_ts or schedule.now()),
            forecast.sky_at(world, datetime.fromtimestamp(at_ts or schedule.now())))["suspended"]):
        # A day with no crossings, for the items not given the ferry: on 2026-12-11 (fog) the anchor had it "getting
        # ready to leave" at 09:11 and a phone-in host had heard "from a few people on the ferry this morning".
        user += (f"\n\nNO FERRY TODAY ({off}): if the foot ferry to Saltby comes up, it is tied up all day. Nobody "
                 "is on it, waiting for it or seeing it leave today.")
    if seg_type is SegmentType.weather:       # the figures on the map behind him (weathermap.py)
        user += "\n\n" + weathermap.for_prompt() + forecast.for_prompt(world, at_ts or schedule.now())
    if seg_type is SegmentType.sport or show.id == "sport":
        user += "\n\n" + sport.for_prompt(datetime.fromtimestamp(at_ts or schedule.now()))
    scene = world.thread(work.get("scene")) if seg_type is SegmentType.field_report else None
    if scene:                             # the rota's angle ("the first ferry") would fight it
        user += _FROM_THE_SCENE.format(id=scene.id, title=scene.title, status=scene.status,
                                       mins=int(max(0, (at_ts or schedule.now()) - scene.breaking_ts) // 60))
    elif brief:
        raw_brief = brief                    # as the running order has it: what the archive files it under
        if show.id == panel.SHOW:            # "{q2}": tonight's second question, in its own words
            brief = panel.brief_for(world, brief)
        elif show.id == chamber.SHOW:        # "{m2}": the second motion, every vote and the result
            brief = chamber.brief_for(world, brief)
        elif show.id in BRIEF_HOOKS:
            brief = BRIEF_HOOKS[show.id](world, brief)
        brief = brief.rstrip(".") + _came_round(world, show, seg_type, raw_brief)
        user += f"\n\nTHIS ITEM: {brief}."
    if show is not None and (plan := rundown.for_prompt(world, show, seg_type, work.get("planned"), brief)):
        user += "\n\n" + plan
        planned = world.person_by_name(work["planned"].get("guest")) if work.get("planned") else None
        if planned is not None and planned.memories:
            user += "\n\n" + _remembered_note(planned, world)[0]
    # Miles's reports on the news: not Meg's pieces to camera on Out and About.
    miles = seg_type is SegmentType.field_report and not scene and show.id != outabout.SHOW
    done = scene_done(world, at_ts or schedule.now()) if miles else []
    if done:
        user += (f"\n\nMiles has already reported from the scene of {', '.join(f'[{d}]' for d in done)}; the bulletins "
                 "carry it now. This report is about another story: do not set thread_id to it.")
    last = _field_so_far(world, show) if miles else ""
    if last:
        user += "\n\n" + last
    if seg_type is SegmentType.field_report and not scene and not show.light:
        recent = {e.get("thread_id") for e in world.aired_today(SegmentType.field_report.value, show.id)[-FIELD_MEMORY:]}
        quiet = _quiet_threads(world, recent | set(done), auction)
        if quiet:
            user += "\n\n" + quiet
    not_the_guest = ""
    if show.id == inquiry.SHOW:
        user += "\n\n" + inquiry.for_prompt(world) + _guest_has_gone(world)
        guest = (inquiry.tonight(world) or {}).get("guest")
        if guest and (part == "other" or seg_type is SegmentType.feature):
            # Asked after the fact, the model booked THE GUEST again three times in one half hour (2026-10-31).
            not_the_guest = _not_the_guest(world, guest, brief, seg_type)
    if show.id == panel.SHOW:
        user += "\n\n" + panel.for_prompt(world) + ("\n" + panel.back_on(at_ts) if part == "close" else "")
    if show.id == chamber.SHOW:
        user += "\n\n" + chamber.for_prompt(world)
    if show.id in PROMPT_HOOKS:
        user += "\n\n" + PROMPT_HOOKS[show.id](world)
    if show.id == phonein.SHOW and seg_type is not SegmentType.bulletin:
        user += "\n\n" + phonein.for_prompt(world, seg_type, brief)
    if show.id == outabout.SHOW:
        user += "\n\n" + outabout.for_prompt(world)
        if seg_type is SegmentType.review:
            user += "\n" + outabout.stars_for_prompt(world)
    if show.id == "magazine" and seg_type is SegmentType.interview and (
            back := outabout.answer_back(world)):
        user += "\n\n" + back
    if show.id == "quayside" and (facts := quay.for_prompt(datetime.fromtimestamp(at_ts or schedule.now()))):
        user += "\n\n" + facts
    if seg_type is not SegmentType.breaking:   # one or two events that suit the show, rationed like the moods
        user += "\n\n" + calendar.for_prompt(show.id, datetime.fromtimestamp(at_ts or schedule.now()))
    if show.location:                          # a special night out on location (Coastwide at the Bonfire)
        user += "\n\n" + schedule.on_location(show, at_ts or schedule.now())
    so_far = _sofa_so_far(world, show, brief, part) if seg_type is SegmentType.sofa else _show_so_far(
        world, show, seg_type, part, brief)
    if so_far:
        user += "\n\n" + so_far
    guests = _guests_so_far(world, show) if seg_type is SegmentType.interview and show.id == "breakfast" else ""
    if guests:
        user += ("\n\nIN THE ARMCHAIR ALREADY THIS MORNING (book a different sort of person, and give anything "
                 f"they plug a title unlike these):\n{guests}")
    if cont:
        user += "\n\n" + _CONT.format(**cont)
        if work.get("stays_on"):
            user += ("\n\nThey stay on the couch for the next guest: no goodbye or thanks at the end. Vincent "
                     "closes by saying another guest is joining them.")
    elif seg_type in (SegmentType.interview, SegmentType.feature, SegmentType.consumer, SegmentType.vox_pop,
                      SegmentType.review) and (
            show.id not in (inquiry.SHOW, panel.SHOW, chamber.SHOW, phonein.SHOW, *BOOKED_SHOWS)):   # their guests are booked, however recent
        recent = list(dict.fromkeys([*world.guests_today(show.id), *_recent_guests]))   # this show's today too
        user += f"\n\nRECENT GUESTS (book someone else): {', '.join(recent) or 'none yet'}"
    if work.get("continues") and seg_type is SegmentType.interview and not cont:
        # The first part of a guest who is back after the break: seven of The Last Ferry's guests thanked the host
        # and said goodbye ("Thank you for coming in, and the chips are on me next time") and came back (2026-11-22).
        user += ("\n\nTHIS IS PART ONE: the guest is back after the break for a second part. End mid-conversation, "
                 "with the host saying they'll be back after the break: no thanks for coming in, no goodbye, nothing "
                 "summed up.")
    back = world.person_by_name(work.get("return_guest")) if seg_type is SegmentType.interview else None
    if back and back.loose_ends:
        user += "\n\n" + _return_offer(back, world)
    if couch:
        user += "\n\n" + _COUCH.format(name=couch["name"], role=couch["role"], asked=couch["asked"][-1500:])
    if seg_type is SegmentType.breaking:
        user += f"\n\nWHAT HAS COME IN (unconfirmed): {work.get('tip', '')}"
    if seg_type is SegmentType.bulletin:
        now = at_ts or schedule.now()
        broke = [t for t in world.open_threads() if t.breaking_ts and 0 <= now - t.breaking_ts < BREAKING_LEAD_S]
        if broke:
            t = max(broke, key=lambda t: t.breaking_ts)
            user += (f"\n\nSTORY THAT BROKE {int((now - t.breaking_ts) // 60)} MINUTES AGO: [{t.id}] {t.title}. "
                     f"Known so far: {t.status}. Lead with it, as the follow-up of this thread: thread_id \"{t.id}\" and "
                     "a thread_status saying what is new, or plainly what is still not confirmed. "
                     "Do not invent casualties.")
    if tips and seg_type is SegmentType.call:
        user += ("\n\nVIEWER TIPS from the tip-line (unconfirmed). If one fits today's question, this caller may be "
                 "the viewer who sent it in, ringing about it in their own words: set tip_used to its number; "
                 "otherwise tip_used is null:\n" + "\n".join(f"  {i + 1}. {t}" for i, t in enumerate(tips)))
    elif tips:
        user += ("\n\nVIEWER TIPS from the tip-line (unconfirmed; use at most one, as a short item, and set "
                 "tip_used to its number; otherwise tip_used is null):\n"
                 + "\n".join(f"  {i + 1}. {t}" for i, t in enumerate(tips)))
    place = _place(show, seg_type, part)
    if place:
        user += "\n\n" + place.rstrip() + _still_to_come(show, part, at_ts or schedule.now())
    if seg_type is SegmentType.links and part != "close":
        user += _coming_up(world, show, work.get("order_pos"), at_ts or schedule.now())
    if part == "close":
        end = schedule.show_end(at_ts or schedule.now())
        after = schedule.show_at(end)
        # "Goodnight" only once it is evening: Quayside said "Goodnight from Quayside" at 13:28 on 2026-12-11, and
        # Out and About at 15:43.
        user += "\n\n" + _CLOSE.format(title=_title(show), goodbye="goodnight" if _part(show, at_ts) in ("evening", "night")
                                        else "goodbye",
                                        next_title=_title(after),
                                        next_at=time.strftime("%H:%M", time.localtime(end)))
        # The test card, not a programme (Channel 7's overnight, Channel 8's closedown): Wexley Wits said "Port
        # Wexley News follows". Off air is a show with nothing live in its order.
        if all(schedule.as_item(e).type in (SegmentType.bumper, SegmentType.testcard, SegmentType.repeat,
                                            SegmentType.teletext) for e in after.pattern):
            user = user.replace(f"{_title(after)} follows at {time.strftime('%H:%M', time.localtime(end))}",
                                "that's all for tonight (no programme follows: name none)")
    if seg_type in (SegmentType.field_report, SegmentType.feature, SegmentType.vox_pop, SegmentType.review):
        user += f"\n\nLOCATIONS (backdrop ids):\n{locations_for_prompt()}\n\n{lie_of_the_land()}"
    if not_the_guest:                     # last, after the night's items with THE GUEST in the armchair
        user += "\n\n" + not_the_guest
    return system, user


def _not_the_guest(world: World, guest: str, brief: str, seg_type: SegmentType, also: tuple[str, ...] = (),
                   suggest: bool = False) -> str:
    """The Inquiry's item that isn't THE GUEST's, restated at the very end of its prompt. On 2026-11-15 the model
    booked Gerald Thorne for six of them, copying the night's studio interviews listed above it; replayed, the
    item said again last booked THE GUEST 2 times in 63, against 6 in 18 as it was (films: 1 in 22; said twice, as
    the last ask does, 0 in 8 on the two that wouldn't move). The wording matters: the same note ending "not THE
    QUESTIONS PAT PUTS to THE GUEST", and saying "guest_name is NOT", booked them 8 in 27.
    Nobody already on tonight either (`also`: whoever the model just booked). `suggest`, on a re-ask, names someone
    free to book (`_free_for_the_inquiry`), or for a film with nobody to name, that it may go without a guest."""
    on = _on_the_inquiry(world, guest, also)
    note = (f"THIS ITEM, once more: {brief.rstrip('.') or 'a film on the story'}. Its guest is NOT {guest}: they are "
            f"THE GUEST, whose parts in the studio are their own. Nor anyone already on The Inquiry tonight: "
            f"{', '.join(on)}. If THIS ITEM describes a councillor or an official, book a different one (the town "
            "council in the briefing lists them) or a new person with a full name and a role of your own.")
    if suggest and (free := _free_for_the_inquiry(world, on, brief, any_councillor=seg_type is SegmentType.interview)):
        note += (f" Book {free[0]} ({free[1]}) for it: free tonight, and not THE GUEST.")
    elif suggest and seg_type is SegmentType.feature:
        note += (" If nobody fits, the film has no guest at all: Miles and Pat alone, with guest_name null and no "
                 "\"guest\" lines.")
    if seg_type is SegmentType.interview:
        note += " Pat welcomes this new guest by name."
    return note


def _on_the_inquiry(world: World, guest: str, also: tuple[str, ...] = ()) -> list[str]:
    """THE GUEST, everyone on The Inquiry tonight, and `also`: nobody the item may book."""
    return list(dict.fromkeys(n for n in (guest, *world.guests_today(inquiry.SHOW), *also) if n))


def _film_alone(world: World, guest: str, brief: str, seg_type: SegmentType, also: tuple[str, ...] = ()) -> bool:
    """The Inquiry's film that booked THE GUEST after its last ask too, with nobody free to name: one more ask with
    no guest in the schema (`_without_guest`, `_alone_note`), so Pat and Miles make it alone. On 2026-12-16 two
    films (a timeline, then "one household") booked THE GUEST three times each, and both went to the same template;
    told "if nobody fits, no guest", the replayed last asks still booked him 4 times in 6; without "guest" in the
    schema, 0 in 6."""
    return seg_type is SegmentType.feature and not _free_for_the_inquiry(world, _on_the_inquiry(world, guest, also),
                                                                         brief)


def _alone_note(guest: str, brief: str) -> str:
    return (f"THIS ITEM, once more: {brief.rstrip('.') or 'a film on the story'}. This film has NO guest: Miles and "
            f"Pat alone. {guest} is THE GUEST, whose parts in the studio are their own, and everyone else on the story "
            "has been on tonight. guest_name is null, and nobody speaks but Pat (mag_a) and Miles (reporter).")


def _without_guest(seg: Segment, show: schedule.Show) -> type[BaseModel]:
    """The item's script schema with no "guest" among its speakers (`_film_alone`)."""
    return script_schema(seg.type, tuple(c for c in show.cast_for(seg.type) if c != "guest"))


_COUNCIL_BRIEF = re.compile(r"\b(?:council\w*|board|vote|votes|official|committee)\b", re.I)


def _free_for_the_inquiry(world: World, on: list[str], brief: str,
                          any_councillor: bool = False) -> tuple[str, str] | None:
    """Someone The Inquiry's item can book, named on the re-ask after it booked THE GUEST: a councillor nobody has
    booked tonight for a brief about the council, else one of the story's own people who hasn't been on. On the
    2026-11-22 night the mayor was booked three times running for "a councillor or board member who will vote on
    it", with five councillors free, and twice the item went to a template. `any_councillor`: with nobody else, a
    councillor for any brief (an interview needs someone in the chair; a film can go without)."""
    taken = [n for n in on if n]
    free = lambda name: not any(same_person(name, n) for n in taken)  # noqa: E731

    def councillor():
        for name, role, *_ in council.COUNCILLORS:
            if free(name):
                return name, f"councillor, {role.removeprefix('Councillor, ')}"
        return None

    if _COUNCIL_BRIEF.search(brief or "") and (c := councillor()):
        return c
    tid = (inquiry.tonight(world) or {}).get("thread_id")
    t = world.thread(tid) if tid else None
    with world.lock:
        for pid in (t.people if t else []):
            p = world.person(pid)
            if p and p.name and p.kind in ("resident", "worthy", "official") and free(p.name):
                return p.name, p.role
    return councillor() if any_councillor else None


# --------------------------------------------------------------- templates

_INQUIRY_STAND_INS = ("record", "questions", "more")


def _inquiry_stand_in(world: World, rng: random.Random, first: str) -> tuple[list[GuestLine], str, str]:
    """Pat to camera on tonight's inquiry, standing in for an item that failed: the record so far, the questions
    still open, or the rest of the questions. Each in turn through the night, the one the item's type prefers
    (`first`) when it is as fresh as the others: on 2026-12-16 the same "...: the record so far" aired at 20:20 and
    20:22, and on 2026-11-15 "...: the questions still open" five times in one Inquiry. Returns the lines, the
    headline and the caption."""
    s = inquiry.tonight(world) or {}
    title = s.get("title") or "The Inquiry"
    qs = list(dict.fromkeys((s.get("questions") or []) + [
        "Who decides, and when?", "What has been promised, and what has been done?"]))
    kinds = [k for k in (first, *_INQUIRY_STAND_INS) if k != "more" or len(qs) > 2]
    with world.lock:
        used = s.setdefault("stand_ins", []) if s else []
        kind = min(dict.fromkeys(kinds), key=used.count)       # the least used; ties to `first`, then in order
        used.append(kind)
    pat = lambda text: GuestLine(speaker="mag_a", text=text)  # noqa: E731
    if kind == "questions":
        return ([pat("Before our next guest, the questions tonight's inquiry is still asking."), pat(qs[0]),
                 pat(qs[1]), pat("Nobody has answered those yet. We'll keep asking.")],
                f"{title}: the questions still open"[:90], "The Inquiry: still to answer")
    if kind == "more":
        return ([pat("And there is more tonight's inquiry wants answered."), *map(pat, qs[2:4]),
                 pat("We'll put them to whoever can answer for it.")],
                f"{title}: what else it asks"[:90], "The Inquiry: what else it asks")
    t = world.thread(s["thread_id"]) if s.get("thread_id") else None
    beats = [b for b in (t.beats if t else []) if b.get("headline")]
    said = [pat(f"On {b.get('day') or b.get('date')}: {b['headline'].rstrip('.')}.")
            for b in sorted(rng.sample(beats, min(2, len(beats))), key=lambda b: b.get("date", ""))]
    return ([pat("Before we go on, what the record shows so far."), *said,
             pat(t.status if t and t.status else "Much of it is still to be answered."),
             pat("That's the record. Now the people who can answer for it.")],
            f"{title}: the record so far"[:90], "The Inquiry: the record so far")


def _template(seg_type: SegmentType, world: World, rng: random.Random, show: schedule.Show, part_: str = "",
              work: dict | None = None, at_ts: float | None = None):
    """Canned scripts fronted by the show's lead; every LLM-scripted type needs one."""
    lead = show.lead
    lead_c = world.character(lead)
    lead_name = lead_c.name.split()[0] if lead_c else "Dana"
    part = _greeting(show)
    if seg_type is SegmentType.weather:
        temp, state = forecast.now(world, at_ts)        # the station's forecast, as the model's weathers give it
        sky = forecast.said(state, forecast.dark(datetime.fromtimestamp(at_ts or schedule.now())))
        later = ("The afternoon looks much the same, with a chance of a brighter spell later on. "
                 "A fine day to get out on the water." if part == "morning" else
                 "Tomorrow looks much the same, with a chance of a brighter spell by the afternoon. "
                 "A fine night for a walk along the front.")
        return WeatherScript(
            lines=[
                LiveLine(speaker=lead, text="Now over to Gordon for the weather."),
                LiveLine(speaker="weather", text=(
                    f"Thanks {lead_name}. A {sky} {part} across {world.town}, {temp} degrees on the harbour "
                    f"and a light onshore breeze. {later}"
                )),
            ],
            headline=f"{state.title()} {part}, {temp} degrees",
            map_state=state, temp_c=temp,
        )
    if seg_type is SegmentType.breaking:
        # Never the tip's own words: this stands in when the model failed or refused the story, and
        # the tip is the one thing nobody on the station wrote (a viewer's, on a public stream).
        back = (work or {}).get("interrupting", "the programme")
        viewer = (work or {}).get("source", breaking.FROM_VIEWER) == breaking.FROM_VIEWER
        came = ("A viewer has been in touch with us about it" if viewer
                else "It's come in to the newsroom in the last few minutes")
        return BulletinScript(
            lines=[
                LiveLine(speaker="anchor", text="We're interrupting the programme with some breaking news."),
                LiveLine(speaker="anchor", text=f"We're hearing reports of an incident in {world.town}. {came}, "
                                                "and we're working to confirm the details now."),
                LiveLine(speaker="anchor", text=f"We'll have more in our next bulletin. Now, back to {back}."),
            ],
            headline=f"Reports of an incident in {world.town}",
            lower_third="Breaking news",
        )
    if seg_type is SegmentType.sofa and part_ == "close":
        return BulletinScript(
            lines=[
                LiveLine(speaker="host_a", text="That's all from us this morning. Thank you for having us on with your breakfast."),
                LiveLine(speaker="host_b", text="Have a good day, Port Wexley. The news is next."),
            ],
            headline="Goodbye from Morning Tide",
            lower_third="Morning Tide, channel seven",
        )
    if seg_type is SegmentType.sofa:
        lm = rng.choice(world.landmarks)
        return BulletinScript(
            lines=[
                LiveLine(speaker="host_a", text=(
                    f"Now, Jonah, I walked past {lm} on the way in this morning and there was a queue already."
                )),
                LiveLine(speaker="host_b", text="At half past five? For what, Rosie?"),
                LiveLine(speaker="host_a", text=(
                    "The Harrow Street bakers are doing their autumn loaf today, and word has got round."
                )),
                LiveLine(speaker="host_b", text=(
                    "Well, I knead to know more. Sorry. Do send us a picture if you're in that queue."
                )),
                LiveLine(speaker="host_a", text=(
                    "And later today, the library's reading hour is at eleven, and the lifeboat crew "
                    "are out on the water for practice this afternoon, so give them a wave."
                )),
            ],
            headline="Early queue for the market bakers' autumn loaf",
            lower_third="Harrow Street market, this morning",
        )
    if seg_type is SegmentType.bulletin:
        lm = rng.choice(world.landmarks)
        return BulletinScript(
            lines=[
                LiveLine(speaker=lead, text=(
                    f"Good {part}. The council has confirmed that repairs to {lm} will begin next week, "
                    "with the work expected to take around a month."
                )),
                LiveLine(speaker=lead, text=(
                    "And the Harrow Street market will stay open an hour later on Saturdays through the autumn, "
                    "after traders voted in favour of the change."
                )),
            ],
            headline=f"Repairs to {lm} begin next week",
            lower_third="Council confirms repair schedule",
        )
    if show.id == "rockpool" and seg_type is SegmentType.links:    # never Coastwide's "your money" (2026-10-30)
        say = ([("kids", "That's all from Rock Pool today. Thank you for making things with us."),
                ("gully", "And for not eating my chips. Bye bye, everyone! See you tomorrow!")] if part_ == "close" else
               [("kids", "Gully, what have you got there?"),
                ("gully", "Nothing. A shell. A shell that looks exactly like a chip."),
                ("kids", "It's a shell, Gully. Can you see it, everyone? It's pink and curly. Let's put it back on the beach "
                         "later, where it lives.")])
        return BulletinScript(lines=[LiveLine(speaker=s, text=t) for s, t in say],
                              headline="Goodbye from Rock Pool" if part_ == "close" else "Gully finds a shell",
                              lower_third="Rock Pool, channel seven")
    if show.id == "rockpool" and seg_type is SegmentType.interview:
        return InterviewScript(
            lines=[GuestLine(speaker="kids", text="We've got a visitor! This is Ruth, from the lifeboat station. Hello, Ruth!"),
                   GuestLine(speaker="guest", text="Hello, Poppy. Hello, Gully. Hello, everyone at home!"),
                   GuestLine(speaker="gully", text="Do lifeboats have chips on board?"),
                   GuestLine(speaker="guest", text="No chips, Gully. But we do have a very big flask of tea."),
                   GuestLine(speaker="kids", text="Thank you for coming, Ruth. Wave goodbye, Gully!")],
            headline="Ruth from the lifeboat station visits", lower_third="Rock Pool: a visitor",
            guest_name="Ruth Penrose", guest_role="lifeboat volunteer", guest_gender="f", guest_age="middle",
            guest_accent="british")
    if show.id == outabout.SHOW and seg_type in (SegmentType.field_report, SegmentType.feature,
                                                 SegmentType.review, SegmentType.vox_pop):
        return _outabout_template(seg_type, part_)
    if (seg_type is SegmentType.field_report and show.id == "quayside" and not (work or {}).get("scene")
            and (auction := quay.report(datetime.fromtimestamp(at_ts or schedule.now())))):
        headline, words = auction             # the figures every other show quotes, in Miles's words
        return FieldReportScript(
            lines=[LiveLine(speaker=lead, text="Now to the fish quay, and Miles Okafor has the latest auction. Miles?"),
                   LiveLine(speaker="reporter", text=f"Thanks {lead_name}. {words}"),
                   LiveLine(speaker=lead, text="Thanks Miles. Those figures again at the end of the programme.")],
            headline=headline, location="the fish quay, Port Wexley harbour", backdrop=quay.BACKDROP,
            lower_third="Quayside: the fish auction",
        )
    if seg_type is SegmentType.field_report:
        return FieldReportScript(
            lines=[
                LiveLine(speaker=lead, text=(
                    f"Our reporter Miles Okafor is down at the harbour {'tonight' if part == 'evening' else 'this ' + part}. Miles?"
                )),
                LiveLine(speaker="reporter", text=(
                    f"Thanks {lead_name}. I'm standing by the old cannery, where a group of volunteers has been "
                    "clearing the slipway. One of them told me it's the first time in twenty years the ramp has "
                    "been usable at low tide. They're hoping to have small boats launching from here by spring."
                )),
                LiveLine(speaker=lead, text="Thanks Miles. We'll keep an eye on that one."),
            ],
            headline="Volunteers clear the old cannery slipway",
            location="The old cannery, Port Wexley harbour",
            backdrop="harbour",
            lower_third="Harbour slipway cleared by volunteers",
        )
    other = next((c for c in show.cast_for(seg_type) if c not in (lead, "guest", "weather", "reporter")), lead)
    if seg_type is SegmentType.links and part_ == "close":
        return BulletinScript(
            lines=[LiveLine(speaker=lead, text=f"That's all from {_title(show)} tonight. Thank you to all our guests."),
                   LiveLine(speaker=other, text="Goodnight from us, and the news is next.")
                   if other != lead else LiveLine(speaker=lead, text="Goodnight, Port Wexley. The news is next.")],
            headline=f"Goodnight from {_title(show)}",
            lower_third=f"{_title(show)}, channel seven",
        )
    if seg_type is SegmentType.links and show.id == "late":
        return BulletinScript(
            lines=[LiveLine(speaker=lead, text="A letter now, from a viewer on Harrow Street, who asks why the gulls "
                                               "only steal chips from people who have just sat down."),
                   LiveLine(speaker=lead, text="I have no answer. I have only sympathy, and a hat I no longer wear.")],
            headline="A letter about the gulls",
            lower_third="The Last Ferry",
        )
    if seg_type is SegmentType.links:
        return BulletinScript(
            lines=[
                LiveLine(speaker=lead, text=f"Good {part}, and welcome to {_title(show)}."),
                LiveLine(speaker=other, text="Did you know the Town Hall clock has stopped at twenty past four more often than any other time?"),
                LiveLine(speaker=lead, text="I did not, and I'm not sure I needed to. Coming up: a guest in the studio, the vox pop, and your money."),
            ],
            headline=f"Tonight on {_title(show)}"[:90],
            lower_third=f"{_title(show)}, channel seven",
        )
    if seg_type is SegmentType.sport:
        latest = sport.summary(datetime.fromtimestamp(schedule.now()), said=False)
        return BulletinScript(
            lines=[LiveLine(speaker="sport", text="Time for the sport." if part_ != "close" else "That's Full Time."),
                   LiveLine(speaker="sport", text=latest.replace("Tidewater Town FC (the Tides): ", "For the Tides: ")),
                   LiveLine(speaker="sport", text="More from the Tides and the smaller clubs next time. Goodnight."
                            if part_ == "close" else "That's the sport for now.")],
            headline="The Tides: the latest",
            lower_third="Sport, channel seven",
        )
    if seg_type is SegmentType.monologue:
        lm = rng.choice(world.landmarks)
        return BulletinScript(
            lines=[
                LiveLine(speaker=lead, text=f"Good evening, and welcome aboard the last ferry of the night."),
                LiveLine(speaker=lead, text=f"Busy day in {world.town}. Somebody told me {lm} is having a moment. "
                                            "I've lived here long enough to know that means a committee."),
                LiveLine(speaker=lead, text="My guest tonight has a story or two. Stay with us."),
            ],
            headline="The day in Port Wexley, briefly",
            lower_third="The Last Ferry",
        )
    if show.id == inquiry.SHOW and seg_type is SegmentType.interview:
        # The stock interview below is off the story: "Dev Ramachandran on the week in town" aired in the
        # middle of The Inquiry on 2026-10-31. Pat to camera on the story stays on it (_inquiry_stand_in).
        lines, headline, caption = _inquiry_stand_in(world, rng, "questions")
        return InterviewScript(lines=lines, headline=headline, lower_third=caption)
    if show.id == chamber.SHOW and seg_type is SegmentType.interview:
        # Helen Strand alone, reading the vote as booked: the stock interview put Dana in the mayor's chair.
        motions = (chamber.tonight(world) or {}).get("motions") or []
        n = (work or {}).get("motion")
        if n is not None and n < len(motions):
            m = motions[n]
            how = (f"the votes are tied, {m['for']} each, and on my casting vote the motion is lost" if m["casting"]
                   else f"{m['for']} for, {m['against']} against, {m['abstain']} abstaining. The motion is "
                        + ("carried" if m["carried"] else "lost"))
            say = [f"The next item: {m['motion']}. Moved by Councillor {m['mover'].split()[-1]}.",
                   "We have heard the arguments, and I'll put it to the vote. Those in favour? Those against? Abstentions?",
                   f"Thank you. {how[0].upper() + how[1:]}."]
            headline = f"Full council {'carries' if m['carried'] else 'rejects'}: {m['motion'].removeprefix('That the council ')}"[:90]
        else:
            say = ["Order, please. Any other business? Then we'll move on.", "Thank you, councillors."]
            headline = "Full council moves on"
        return InterviewScript(lines=[GuestLine(speaker="guest", text=t) for t in say], headline=headline,
                               lower_third="Full council", guest_name=council.CHAIR, guest_role="Mayor of Port Wexley")
    if seg_type in (SegmentType.interview, SegmentType.consumer):
        host = other if seg_type is SegmentType.consumer else lead
        p = next((p for p in world.people if p.kind == "resident"), None) or world.people[0]
        topic = "your money" if seg_type is SegmentType.consumer else "the week in town"
        return InterviewScript(
            lines=[
                GuestLine(speaker=host, text=f"With me tonight is {p.name}, {p.role}. Thank you for coming in."),
                GuestLine(speaker="guest", text="Happy to. It's been quite a week, to be honest."),
                GuestLine(speaker=host, text=f"Tell me about {topic}. What's changed?"),
                GuestLine(speaker="guest", text="People are talking to each other more, which in this town is saying something."),
                GuestLine(speaker=host, text="We'll leave it there. Thank you."),
            ],
            headline=f"{p.name} on {topic}",
            lower_third=p.role[:60],
            guest_name=p.name, guest_role=p.role,
        )
    if seg_type is SegmentType.call:
        booked = phonein.today(world) or {}
        guest = world.person_by_name(booked.get("guest"))
        lines = [CallLine(speaker=lead, text="Let's go to the phones. Line one, you're on Have Your Say. Good morning."),
                 CallLine(speaker="guest", text="Morning, Jonah. Long-time watcher, first time I've rung. I just think "
                                                "people want to be asked before things change, that's all."),
                 CallLine(speaker=lead, text="That's a fair point, and you've rung the right place to make it.")]
        if guest:
            lines += [CallLine(speaker=lead, text=f"{guest.name}, do people get asked?"),
                      CallLine(speaker="guest", guest_name=guest.name,
                               text="They should, and I'd rather hear it on this programme than not at all.")]
        lines.append(CallLine(speaker=lead, text="Thanks for ringing. Keep the calls coming."))
        return CallScript(lines=lines, headline="A caller wants to be asked first",
                          lower_third="Have Your Say", caller_name="Pam Rowe", caller_from="Harrow Street",
                          caller_gender="f", caller_age="old", caller_accent="british",
                          thread_id=booked.get("thread_id"))
    if show.id == inquiry.SHOW and seg_type is SegmentType.feature:
        # The stock feature below is off the story: "The lifeboat crew's newest volunteer" aired three times
        # in the middle of The Inquiry on 2026-11-06. Pat on the story stays on it (_inquiry_stand_in).
        lines, headline, caption = _inquiry_stand_in(world, rng, "record")
        return FeatureScript(lines=lines, headline=headline, location="Wexley Town Hall", backdrop="town_hall",
                             lower_third=caption)
    if seg_type is SegmentType.feature:
        return FeatureScript(
            lines=[
                GuestLine(speaker=lead, text="Now, Miles has been down to the lifeboat station to meet the crew's newest volunteer."),
                GuestLine(speaker="reporter", text="Every Tuesday night the crew train here, whatever the weather, and this month there's a new face."),
                GuestLine(speaker="guest", text="I grew up watching them go out. I thought it was about time I learned how."),
                GuestLine(speaker="reporter", text="Training takes about a year before you go out on a real shout."),
                GuestLine(speaker=lead, text="Good luck to her. Thanks, Miles."),
            ],
            headline="The lifeboat crew's newest volunteer",
            location="the lifeboat station", backdrop="lifeboat_station",
            lower_third="New volunteer joins lifeboat crew",
            guest_name="Kerry Lyle", guest_role="trainee lifeboat crew", guest_gender="f",
        )
    if seg_type is SegmentType.vox_pop:
        return VoxPopScript(
            lines=[
                VoxLine(speaker="reporter", text="We asked people on the high street: what would you put in a time capsule for Port Wexley?"),
                VoxLine(speaker="guest", text="A fish supper. Wrapped properly.", guest_name="Len Hargreaves", guest_gender="m"),
                VoxLine(speaker="guest", text="The bus timetable, so they can laugh at it.", guest_name="Abi Okoro", guest_gender="f"),
                VoxLine(speaker="guest", text="A photo of the harbour at sunrise. Nothing beats it.", guest_name="Maureen Tate", guest_gender="f"),
            ],
            question="What would you put in a Port Wexley time capsule?",
            headline="What goes in the town's time capsule?",
            location="the high street", backdrop="main_street",
        )
    raise ValueError(seg_type)


def _outabout_template(seg_type: SegmentType, part: str):
    """Out and About's canned scripts: Meg on her own, never Miles, with no studio to hand back to."""
    if seg_type is SegmentType.field_report:
        say = ("That's all from me this afternoon. Get out there, and take a waterproof. The news is next."
               if part == "close" else
               "Good afternoon from the coast road. The wind's up, the sea's grey and lovely, and the tea room "
               "at the top is open till four. Stay with me.")
        return FieldReportScript(lines=[LiveLine(speaker="travel", text=say),
                                        LiveLine(speaker="travel", text="Boots on. Let's go.")],
                                 headline="Out and About on the coast road", location="the coast road",
                                 backdrop="coast_road", lower_third="Out and About")
    if seg_type is SegmentType.feature:
        return FeatureScript(
            lines=[GuestLine(speaker="travel", text="I'm in Wexley Woods with someone who has walked this path every "
                                                    "morning for thirty years."),
                   GuestLine(speaker="guest", text="Forty, Meg. Go early and you'll have the deer to yourself."),
                   GuestLine(speaker="travel", text="The car park's free before nine, and the path's dry all the "
                                                    "way to the bridge.")],
            headline="An early walk in Wexley Woods", location="Wexley Woods", backdrop="woods",
            lower_third="Out and About: Wexley Woods", guest_name="Arthur Penhale", guest_role="dog walker",
            guest_gender="m", guest_age="old", guest_accent="british")
    if seg_type is SegmentType.review:
        return ReviewScript(
            lines=[GuestLine(speaker="travel", text="The tea room on the seafront: a pot of tea and a scone for "
                                                    "four pounds fifty."),
                   GuestLine(speaker="travel", text="The scone was warm, the jam was homemade, and the view does the "
                                                    "rest. The cream was a little mean."),
                   GuestLine(speaker="travel", text="Four stars: worth the walk for the scone alone.")],
            headline="Seafront tea room: four stars for the scone", lower_third="The review",
            place="The Promenade Tea Room", kind="tea room", where="the seafront", location="the seafront",
            backdrop="seafront", stars=4, verdict="Worth the walk for the scone alone")
    return VoxPopScript(
        lines=[VoxLine(speaker="travel", text="I asked people on the seafront: where's the best view on the coast?"),
               VoxLine(speaker="guest", text="The lighthouse at sunset. No contest.", guest_name="Jean Hocking",
                       guest_gender="f", guest_age="old"),
               VoxLine(speaker="guest", text="The top of the coast road, on a clear day.", guest_name="Sam Pascoe",
                       guest_gender="m", guest_age="young"),
               VoxLine(speaker="guest", text="My kitchen window, with the kettle on.", guest_name="Rita Nance",
                       guest_gender="f", guest_age="middle")],
        question="Where's the best view on the coast?", headline="The best view on the coast",
        location="the seafront", backdrop="seafront")


# ------------------------------------------------------------------ public


# The prompt asks for two or three moods an item, and a long script forgets: on 2026-11-01 Morning Tide's
# interviews averaged 5.4 and one on the late show had 8. So a script keeps at most this many, the rarer
# faces first (the model reaches for these three), and the newsreader's last line is a plain sign-off.
MOODS_PER_ITEM = 3
COMMON_MOODS = ("laughing", "happy", "smug")


def own_thanks_dropped(text: str, me: str) -> str:
    """A presenter's line without the thanks to themselves it opens with. "Thanks, Rosie. Gordon, over to you" from
    Rosie is "Gordon, over to you"; "Thanks, Fran here at the sports corner" from Fran is "Fran here at the sports
    corner"; "Thanks, Pat and Clive. Gordon..." from Pat loses the lot. A line that is nothing else is left alone."""
    m = re.match(rf"(?:thanks|thank you|cheers)(?: very much)?\W+(?:\w+ and )?{re.escape(me)}(?: and \w+)?\b(\s+here\b)?",
                 text.strip(), re.IGNORECASE)
    if not m:
        return text
    rest = text.strip()[m.end():]
    if m.group(1):
        return f"{me} here{rest}"
    rest = rest.lstrip(" ,.!;:\u2014-")
    return rest[0].upper() + rest[1:] if rest else text


def nobody_thanks_themselves(lines: list[Line], world: World) -> int:
    """Take a presenter's thanks to themselves off the front of their lines; how many were changed.

    On the 2026-11-21 night 22 lines did it, and 50 over the two days' calls, nearly all the first line of an
    item that hands over: "Thanks, Rosie. Gordon, over to you" from Rosie (30 of Morning Tide's weathers), "Thanks,
    Dana here, and the weather is in the safe hands of Gordon Pell", "Thanks, Fran here at the sports corner".
    The item follows another, so the model answers a hand-over nobody made, with the name it was just given."""
    n = 0
    for i, l in enumerate(lines):
        c = world.character(l.speaker) if l.speaker != "guest" else None
        if c is None or not c.name:
            continue
        fixed = own_thanks_dropped(l.text, c.name.split()[0])
        if i == 0 and fixed == l.text:
            # Told not to thank themselves, the item's first speaker thanked whoever they were handing to, who
            # hadn't spoken yet: "Thanks, Gordon. Over to the weather" (the replay of 2026-11-22).
            for other in lines[1:]:
                who = other.guest_name if other.speaker == "guest" else getattr(world.character(other.speaker), "name", "")
                if who and who.split()[0] != c.name.split()[0]:
                    fixed = own_thanks_dropped(l.text, who.split()[0])
                    if fixed != l.text:
                        break
        if fixed != l.text:
            l.text, n = fixed, n + 1
    return n


def guests_reply_split_off(lines: list[Line], world: World) -> list[Line]:
    """A guest's first reply that was written into the presenter's own line, given back to the guest. Four of
    Coastwide's interviews on the 2026-11-21 night opened with Pat saying both halves: "Our next guest knows more
    about the bees of Port Wexley than anyone has a right to. Welcome to Coastwide. Thank you, Pat. Happy to be
    here, though the bees would rather I wasn't talking about them." The thanks to the speaker's own name, after a
    sentence of their own, is where the guest begins: the rest goes to the next guest to speak."""
    out: list[Line] = []
    for i, l in enumerate(lines):
        c = world.character(l.speaker) if l.speaker != "guest" else None
        nxt = next((g for g in lines[i + 1:] if g.speaker == "guest" and g.guest_name), None)
        m = c and nxt and re.search(rf"(?<=[.!?])\s+(?=(?:thanks|thank you)\W+{re.escape(c.name.split()[0])}\s*[.,!])",
                                    l.text, re.IGNORECASE)
        if not m:
            out.append(l)
            continue
        out.append(l.model_copy(update={"text": l.text[:m.start()].strip()}))
        out.append(Line(speaker="guest", text=l.text[m.end():].strip(), guest_name=nxt.guest_name,
                        guest_role=nxt.guest_role))
    return out


_NAMES_SELF = r"(?:i'm|i am|it's|it is|this is|name's|name is|call me|called|just)\s+"
_OF_THEM = r"(?:is|was|has|had|says|said|tells|told|runs|chairs|knows|will|would|can|did|keeps|kept)\b"


def _own_name(text: str, first: str, full: str) -> str | None:
    """How a guest's line uses their own name, which nobody does: "to" when it speaks to them ("And he's never let me
    forget it, has he, Dev?" from Dev), "of" when it opens telling of them ("Marjorie was in the stands with a
    flask. She shouted the splits at me" from Marjorie). Not a guest giving their name ("I'm Ruth, ...", "Dougal
    Crane here", "Bernard Moss, sailmaker") or thanking someone."""
    if not first:
        return None
    for m in re.finditer(rf"\b{re.escape(first)}\b(?=\s*[,?!])", text):
        before = text[:m.start()]
        # "Thanks, Fran, ..." to a presenter of the same first name (nobody_thanks_themselves has a guest's own)
        if not re.search(_NAMES_SELF + r"$", before, re.IGNORECASE) and not re.search(
                r"\b(?:thanks|thank you|cheers)\W*$", before, re.IGNORECASE):
            return "to"
    if re.match(rf"(?:{re.escape(full)}|{re.escape(first)})\s+{_OF_THEM}", text.strip()) and not re.match(
            rf"(?:{re.escape(full)}|{re.escape(first)})\s+here\b", text.strip()):
        return "of"
    return None


_CHAMBER_TRAIL = re.compile(r",?\s*(?:shown\s+)?live on The Chamber(?:\s+(?:at|from)\s+eight(?: o'clock)?)?"
                            r"(?=\s*(?:[,.;!?]|$))", re.I)


_HELLO = re.compile(r"^\s*good (?:evening|morning|afternoon)(?:,?\s+(?:port wexley|everyone|all|again|"
                    r"and welcome(?: back)?(?: to [\w' ]{3,40}?)?))?\s*[.!,:;—-]+\s*", re.I)


def no_hello_midway(lines: list[Line], show: schedule.Show, seg_type: SegmentType, part: str, at: float) -> int:
    """Take a presenter's "Good evening" off the front of their first line, in an item that isn't where its programme
    begins; how many lines changed. On the 2026-11-22 night 84 of the news's items and all 20 of its weathers opened
    "Good evening" (Gordon: "Good evening, Port Wexley. Gordon Pell with your weather"), and Coastwide had "Good
    evening, and welcome back to the middle of Coastwide". The news's bulletin in the first minutes of an hour may
    greet, as Morning Tide's news on the hour and half hour does; guests may say it to their host."""
    if show.id == "news":
        if seg_type is SegmentType.bulletin and datetime.fromtimestamp(at).minute < 3:
            return 0
    elif not show.opens or part in ("open", "close") or (show.id == "breakfast" and seg_type is SegmentType.bulletin):
        return 0
    n, seen = 0, set()
    for l in lines:
        if l.speaker == "guest" or l.speaker in seen:
            continue
        seen.add(l.speaker)                          # each presenter's first line only
        m = _HELLO.match(l.text)
        rest = l.text[m.end():].strip() if m else ""
        if m and len(rest) > 3 and not re.match(r"[A-Z][a-z]+[.!?]", rest):     # not "Good evening, Bea."
            l.text, n = rest[0].upper() + rest[1:], n + 1
    return n


def no_chamber_trail_from_guests(lines: list[Line]) -> int:
    """Take the briefing's "live on The Chamber at eight" out of what guests and panellists say; how many lines
    changed. It is the station's trail, and on the 2026-11-22 night the mayor (23:41) and Gerald Thorne (23:52) said
    it in the news, word for word ("Full council, Thursday the third of December, live on The Chamber at eight.
    Nothing gets decided in a corridor"). A presenter may still trail it."""
    n = 0
    for l in lines:
        if l.speaker != "guest":
            continue
        fixed = _CHAMBER_TRAIL.sub("", l.text).strip()
        fixed = re.sub(r"\s+([,.;!?])", r"\1", re.sub(r",\s*([.;!?])", r"\1", fixed))
        if fixed != l.text and len(fixed) > 3:
            l.text, n = fixed, n + 1
    return n


def own_name_lines(script) -> list[str]:
    """A guest's or panellist's lines that speak to or of their own speaker ("Gerald has been waiting for the
    numbers for months", under Gerald Thorne on The Panel, 2026-11-22). With three panellists the code can't tell
    whose line it is, so a debate is asked again (`wrong_mouths` mends the shows with one or two guests)."""
    out = []
    for l in getattr(script, "lines", []):
        name = getattr(l, "guest_name", None) or (getattr(script, "guest_name", None) if l.speaker == "guest" else None)
        if l.speaker == "guest" and name and _own_name(l.text, name.split()[0], name):
            out.append(f"{name}: \"{l.text[:100]}\"")
    return out


# A slip said aloud and taken back: on 2026-12-11 the prompt's own bans went out on air: "it's Priya, no, sorry, it's
# Hannah" (a first name worn today), "Please welcome Ruth Penrose-free, I mean our guest", "Hal is on the book
# already", "Dougal Crane's workshop, no wait, that's the roofer". A comma before it: "No, sorry, it's shut" opening
# an answer is someone saying no.
_SELF_CORRECTION = re.compile(
    r",\s*(?:but\s+)?no,?\s+(?:sorry|wait|hang on)\b"
    r"|,\s*I mean,?\s+(?:our|the|my)\s+(?:guest|caller|visitor)\b"
    r"|\b(?:is|are|was) on the book already\b", re.I)
# The common kind, a name taken back for another: "it's Gerald Ashworth, no, sorry, it's Stephen Yelland".
_NAME_TAKEN_BACK = re.compile(r"\b[A-Z][\w'-]*(?:\s+[A-Z][\w'-]*)*,\s*no,?\s+sorry,\s*(?=(?:it's|I'm|this is)\s)")


_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
           "november", "december")
_ORDINAL_WORDS = {w: n for n, w in enumerate((
    "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth "
    "fifteenth sixteenth seventeenth eighteenth nineteenth twentieth").split(), 1)}
_ORDINAL_WORDS |= {f"{t}-{w}": n + d for t, d in (("twenty", 20), ("thirty", 30))
                   for w, n in list(_ORDINAL_WORDS.items())[:9] if n + d <= 31}
_ORDINAL_WORDS |= {"thirtieth": 30}
# "Friday the thirteenth", "Saturday 20th", "Sunday the 13th of December", "Friday, 13 December".
_DAY_AND_DATE = re.compile(
    r"\b(" + "|".join(_WEEKDAYS) + r"),?\s+(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)?\b(?![:.]\d)(?:\s+(?:of\s+)?("
    + "|".join(_MONTHS) + r"))?"
    r"|\b(" + "|".join(_WEEKDAYS) + r"),?\s+(?:the\s+)?(" + "|".join(sorted(_ORDINAL_WORDS, key=len, reverse=True))
    + r")\b(?:\s+(?:of\s+)?(" + "|".join(_MONTHS) + r"))?", re.I)


_AFTER_A_DATE = {"at", "in", "on", "and", "to", "until", "till", "from", "for", "when", "is", "was", "will", "with",
                 "by", "or", "but", "so", "as", "we", "they", "it", "that", "this", "next", "last", "morning",
                 "afternoon", "evening", "night"}


def _dates_meant(day: int, month: int | None, airs: date) -> list[date]:
    """The dates a "the <day>" said on `airs` can mean, soonest first: in the month named, else any from a week back
    to two months on. "Thursday the seventeenth" said on 2 December is the 17th of December (a Thursday), not the
    17th of November, which was as near; "Friday the first" said in mid-December is New Year's Day."""
    out = []
    for k in (-1, 0, 1, 2):
        y, m = airs.year + (airs.month - 1 + k) // 12, (airs.month - 1 + k) % 12 + 1
        if month and m != month:
            continue
        try:
            d = date(y, m, day)
        except ValueError:
            continue
        if month or -7 <= (d - airs).days <= 62:
            out.append(d)
    return sorted(out, key=lambda d: (d < airs, abs((d - airs).days)))


def _day_and_date(m: re.Match, airs: date) -> tuple[str, list[date]] | None:
    """The weekday said and the date meant, for a _DAY_AND_DATE match; None for a bare number ("Saturday 14:30" was
    a kick-off, "Saturday 14 degrees" a forecast): digits are a date with "the", an ordinal ending or a month."""
    if m[1]:
        if not (m[3] or re.search(r"\d(?:st|nd|rd|th)\b", m[0]) or re.search(r"\bthe\s", m[0], re.I)):
            return None
        wd, day, mon = m[1], int(m[2]), m[3]
    else:
        # A word is a date only as one: "Saturday the first boat" and "Thursday, first the council..." are not.
        nxt = re.match(r"\s+([A-Za-z']+)", m.string[m.end():])
        if not m[6] and ((nxt and nxt[1].lower() not in _AFTER_A_DATE)
                         or ("," in m[0] and not re.search(r"\bthe\s", m[0], re.I))):
            return None
        wd, day, mon = m[4], _ORDINAL_WORDS[m[5].lower()], m[6]
    dates = _dates_meant(day, _MONTHS.index(mon.lower()) + 1 if mon else None, airs)
    return (wd, dates) if dates else None


def _fits(read: tuple[str, list[date]]) -> bool:
    """The weekday said is the weekday of one of the dates it can mean."""
    return any(_WEEKDAYS[d.weekday()] == read[0].lower() for d in read[1])


def calendar_slips(script, airs: date) -> list[str]:
    """A weekday said with a date it doesn't fall on: on 2026-12-11 (a Friday) the phone-in said "costing due in
    print by Friday the thirteenth" 34 times, from a story's November title; the thirteenth was a Sunday."""
    out = []
    texts = [l.text for l in getattr(script, "lines", [])] + [
        t for f in ("headline", "lower_third", "thread_status") if isinstance(t := getattr(script, f, None), str)]
    for text in texts:
        for m in _DAY_AND_DATE.finditer(text):
            if not (read := _day_and_date(m, airs)):
                continue
            when = read[1][0]
            day = when.day
            if not _fits(read):
                out.append(f"\"{m[0]}\": the {day}{'th' if 10 < day < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(day % 10, 'th')} "
                           f"is a {_WEEKDAYS[when.weekday()].title()}")
    return list(dict.fromkeys(out))


def mend_calendar_slips(script, airs: date) -> int:
    """Drops the weekday from a day and date that disagree ("Friday the thirteenth" -> "the thirteenth"): which of
    the two is wrong the code can't tell, and a date alone doesn't contradict the calendar. How many strings changed."""
    def fix(text: str) -> str:
        def one(m):
            if not (read := _day_and_date(m, airs)) or _fits(read):
                return m[0]
            wd = read[0]
            rest = re.sub(r"^" + wd + r",?\s+", "", m[0], flags=re.I)
            return "the " + rest if rest[:1].isdigit() and not (m[3] or m[6]) else rest
        return _DAY_AND_DATE.sub(one, text)
    n = 0
    for l in getattr(script, "lines", []):
        if (new := fix(l.text)) != l.text:
            l.text, n = new, n + 1
    for f in ("headline", "lower_third", "thread_status"):
        if isinstance(old := getattr(script, f, None), str) and (new := fix(old)) != old:
            setattr(script, f, new)
            n += 1
    return n


def _people_in(script) -> set[str]:
    """Everyone a script names as a guest, lower-cased."""
    return {n.strip().lower() for n in [getattr(script, "guest_name", None),
                                        *(getattr(l, "guest_name", None) for l in getattr(script, "lines", []))] if n}


def self_corrections(script) -> list[str]:
    """The lines of a script where someone takes back what they just said: the prompt's bans said aloud."""
    return [f"{l.speaker}: \"{l.text[:110]}\"" for l in getattr(script, "lines", [])
            if _SELF_CORRECTION.search(getattr(l, "text", "") or "")]


def mend_self_corrections(script) -> int:
    """Takes out a name taken back for another ("it's Gerald Ashworth, no, sorry, it's Stephen" -> "it's Stephen"),
    the one kind the code can mend; how many lines changed."""
    n = 0
    for l in getattr(script, "lines", []):
        new = re.sub(r"\b(it's|I'm|this is)\s+(it's|I'm|this is)\s", r"\2 ", _NAME_TAKEN_BACK.sub("", l.text))
        new = re.sub(r"(^|[.!?]\s+)([a-z])", lambda x: x[1] + x[2].upper(), new)
        if new != l.text:
            l.text, n = new, n + 1
    return n


def presenter_named(name: str | None, world: World) -> str | None:
    """The presenter a NEW guest's name would be taken for, or None: the same first name, or their whole name. On the
    2026-11-22 night the news booked "Gordon Pell, resident, Harbour Row" with Gordon Pell doing its weather, and
    The Inquiry and Coastwide had Gordon Ashdown and Gordon Fairlie. Someone the town already knows keeps theirs."""
    name = (name or "").strip()
    if not name or world.person_by_name(name):
        return None
    with world.lock:
        for c in world.characters:
            if c.name and (same_person(name, c.name) or name.split()[0].lower() == c.name.split()[0].lower()):
                return c.name
    return None


_ROLE_GENERIC = {"retired", "former", "local", "port", "wexley", "resident", "owner", "runs", "with", "from", "street",
                 "road", "town", "worker", "keen", "lifelong", "long", "time", "years", "regular", "volunteer",
                 "guest", "someone", "person", "caller", "viewer", "expert"}


_ROLE_SAME = {"novelist": "author", "writer": "author", "poet": "author", "rower": "charity", "fund": "charity",
              "fundraiser": "charity", "teacher": "school", "schoolteacher": "school", "head": "school"}


def _job_stems(role: str) -> set[str]:
    return {_ROLE_SAME.get(w, w)[:4] for w in re.findall(r"[a-z]+", (role or "").lower())
            if len(w) >= 4 and w not in _ROLE_GENERIC}


# A room no outdoor set can show, and the words before it that put the piece outside it ("outside the gallery").
# Not when a street is named for it: "Harrow Street studio row" (the 2026-11-28 replay) is outdoors.
_INDOORS = re.compile(r"\b(studio|gallery|workshop|museum|library|kitchen|bakehouse|classroom|surgery|exhibition)\b"
                      r"(?!s?\s+(?:row|street|lane|road|yard|hill|quay|square|terrace|walk|way|close)\b)", re.I)
_OUTSIDE_OF = re.compile(r"\b(?:outside|by|near|beside|behind|above|below|opposite|along|across|over|past|from|"
                         r"in front of)\b", re.I)
_AWAY_FROM_THE_SHOP = re.compile(r"\b(?:market|stall|shed|fair|show)\b", re.I)
VISITS = ("quayside", "outabout")        # shows whose features visit someone at their own place


def set_mismatch(script, world: World, seg_type: SegmentType, show_id: str = "") -> str | None:
    """Where the caption and the set disagree, in words for the second ask, or None. On the 2026-11-28 Out and
    About "Report from Quarry Ridge studio" went out over the harbour front and "Quarry Ridge Gallery" over the
    market shed: no set shows a studio or a gallery, and the writer took the nearest. And a feature, which visits
    someone at their place, put Brenda Fisk's shop on Harrow Street under a caption from her record, "tailor and
    alterations, Main Street" (Quayside). Only Quayside's and Out and About's features visit (VISITS): an Inquiry
    film may meet Dev Ramachandran on the fish quay."""
    loc = getattr(script, "location", None) or ""
    bd = location_by_id.get(getattr(script, "backdrop", None) or "")
    if not loc or not bd or bd.kind == "studio":
        return None
    shown = f"{bd.name} {bd.blurb}".lower()
    room = _INDOORS.search(loc)
    if (room and not _OUTSIDE_OF.search(loc[:room.start()]) and room.group(1).lower() not in shown
            and bd.name.lower().removeprefix("the ") not in loc.lower()):
        return (f"the location, \"{loc}\", is inside a {room.group(1).lower()}, and the backdrop \"{bd.id}\" shows "
                f"{bd.blurb}. No backdrop shows that room: set the piece where a backdrop can show it (outside, or "
                "where the work is done or seen) and say that as the location, or choose the backdrop that shows "
                "the place")
    guest = getattr(script, "guest_name", None)
    p = world.person_by_name(guest) if guest and seg_type is SegmentType.feature and show_id in VISITS else None
    if p and "," in (p.role or "") and not _AWAY_FROM_THE_SHOP.search(loc):
        # the place after the job ("sailmaker, Harbour Row"), not one in it ("Harbour campaigner")
        theirs = {pid for _, pid in geography._named(p.role.rsplit(",", 1)[1]) if geography.in_town(pid)}
        here = geography.place_at(loc)
        if theirs and here and geography.in_town(here) and here not in theirs:
            where = geography.BY_ID[sorted(theirs)[0]].name
            return (f"{p.name} is \"{p.role}\" on the town's record, and this piece visits them at "
                    f"{geography.BY_ID[here].name}. Their place is {where}: set it there, with the location and "
                    "the backdrop to match")
    return None


def role_drift(script, world: World) -> tuple[str, str, str] | None:
    """(name, the job the script gave them, the job on their record) when the script's guest is someone the town
    knows and its guest_role shares no job word with their record; or None. On 2026-11-22 Coastwide filed Tam Buchanan,
    a lifeboat coxswain, as "Foot ferry skipper", and the town kept "Has run the Saltby foot ferry for thirty-one years"
    as his memory (the skipper is Ivy Marchetti). A record with no job ("resident") takes the new one (ensure_person)."""
    name, role = getattr(script, "guest_name", None), getattr(script, "guest_role", None) or ""
    p = world.person_by_name(name) if name else None
    if not p or p.role in ("", "resident") or not (new := _job_stems(role)) or not (old := _job_stems(p.role)):
        return None
    return None if new & old else (p.name, role, p.role)


def _keep_to_record(script, drift: tuple[str, str, str], interview: bool) -> None:
    """A guest still given another job after every ask: the item's caption says the record's, as the close-ups do
    (_finish's role()). `drift` is role_drift's (name, the script's job, the record's). The script's guest_role
    stays as written, so the town still doesn't keep what they said (_apply_to_world). An interview's caption that
    doesn't name them would be named from the script's job (caption_names_guest), so it is named here first."""
    name, theirs, record = drift
    cap = getattr(script, "lower_third", "") or ""
    # The job without its place: a caption gives "Tobias Penrose, Boathouse Keeper" for "boathouse keeper, Penrose
    # boathouse", which aired against his record (harbour hand) on 2026-12-05 at 22:44 though the log said it was kept.
    job = theirs.split(",")[0].strip() if theirs else ""
    if (job and job.lower() in cap.lower()) or (interview and name.split()[-1].lower() not in cap.lower()):
        script.lower_third = f"{name}, {record}" if len(name) + len(record) + 2 <= 60 else name[:60]


def headline_parts(headline: str) -> list[str]:
    """A headline cut into its stories, each read as a sentence of its own: in the 2026-11-28 replay "Tides Away at
    Polgrey, Darts Top the Table" was read as the Tides top of the table, and the bulletin asked for again 4 times."""
    return [p for p in re.split(r"\s*[,;:]\s*|\s+[-–—]\s+", headline) if p.strip()]


def worn_names(script, world: World, booked: Collection[str] = ()) -> list[tuple[str, str]]:
    """The people in a script (the guest, and any guest_name on a line) with a first name worn enough already, each
    with why: worn by SAME_FIRST_NAME or more people today (World.first_names_worn), or, for someone new, by
    TOWN_FIRST_NAME or more residents (World.first_names_overused). A resident counts too, unless the item booked
    them (`booked`) or they have been on today already: on 2026-11-28 five of the afternoon's seven Ruths were
    residents the town knew, and only the new ones were checked."""
    today, common = world.first_names_today(), world.first_names_overused()
    keep = {b.lower() for b in booked if b}
    names = dict.fromkeys([getattr(script, "guest_name", None),
                           *(getattr(l, "guest_name", None) for l in getattr(script, "lines", []))])
    out = []
    for n in names:
        if not n or not n.split() or n.lower() in keep:
            continue
        first, known = n.split()[0], world.person_by_name(n)
        been = today.get(first, set())
        if len(been) >= SAME_FIRST_NAME and not (known and known.name in been):
            out.append((n, f"{n} would be one of {len(been) + 1} people called {first} on today"))
        elif not known and first in common:
            out.append((n, f"{n} would be one more of {common[first]} people in the town called {first}"))
    return out


def wrong_mouths(lines: list[Line], world: World) -> int:
    """Give a guest's line that can't be theirs to whoever said it; how many were moved.

    On the 2026-11-21 night The Last Ferry's second-guest items, two guests on the couch, filed lines under the wrong
    one: "And he's never let me forget it, has he, Dev?" under Dev, "Marjorie was in the stands with a flask. She
    shouted the splits at me" under Marjorie, and "Lewis, you have never once ... Mary, did he teach you to brake?",
    Vincent's question to both, under Mary. A line that speaks to its own speaker, or opens telling of them, is the
    other guest's; one that speaks to both guests is the host's. With one guest, the presenter's. Three or more
    guests (The Panel) can't be told apart, so they are left."""
    guests = list(dict.fromkeys(l.guest_name for l in lines if l.speaker == "guest" and l.guest_name))
    host = next((l.speaker for l in lines if l.speaker != "guest" and world.character(l.speaker)), None)
    if not guests or len(guests) > 2:
        return 0
    roles = {l.guest_name: l.guest_role for l in lines if l.speaker == "guest" and l.guest_name}
    n = 0
    for l in lines:
        if l.speaker != "guest" or not l.guest_name:
            continue
        how = _own_name(l.text, l.guest_name.split()[0], l.guest_name)
        if how is None:
            continue
        other = next((g for g in guests if g != l.guest_name), None)
        to_other = other and re.search(rf"\b{re.escape(other.split()[0])}\b(?=\s*[,?!])", l.text)
        if other and not (how == "to" and to_other):
            l.guest_name, l.guest_role = other, roles.get(other)
        elif host:
            l.speaker, l.guest_name, l.guest_role = host, None, None
        else:
            continue
        n += 1
    return n


_H24_WORDS = {w: 13 + i for i, w in enumerate("thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty "
                                               "twenty-one twenty-two twenty-three".split())}
_UNIT_WORDS = "one two three four five six seven eight nine".split()
_MIN_WORDS = {**{f"oh {u}": i for i, u in enumerate(_UNIT_WORDS, 1)},          # "fifteen oh five"
              **{w: 10 + i for i, w in enumerate("ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
                                                 "eighteen nineteen".split())},
              **{t: base for t, base in (("twenty", 20), ("thirty", 30), ("forty", 40), ("fifty", 50))},
              **{f"{t}-{u}": base + i for t, base in (("twenty", 20), ("thirty", 30), ("forty", 40), ("fifty", 50))
                 for i, u in enumerate(_UNIT_WORDS, 1)}}
_H24_WORDS.update({w.replace("-", " "): h for w, h in _H24_WORDS.items() if "-" in w})     # "twenty two forty-eight"
# A time, not a year or a count: "kick-off fifteen hundred", "at twenty-two forty-eight", "fourteen thirty hours".
# Not "by", "from", "until", "before" or "after": "by nineteen thirty", "before twenty twenty-seven" are years.
_CLOCK_CUE = re.compile(r"\b(?:at|kick-?off|kicks off|kick off|leaves?|sails?|comes|came|due|starts?|opens?|"
                        r"kick-?off is)\s+(?:about |around |just |roughly )?$", re.I)
_MIN_WORDS.update({w.replace("-", " "): n for w, n in _MIN_WORDS.items() if "-" in w})      # "forty five"
_READ_24 = re.compile(r"\b(" + "|".join(sorted(_H24_WORDS, key=len, reverse=True)) + r")[ -](hundred|"
                      + "|".join(sorted(_MIN_WORDS, key=len, reverse=True)) + r")(?![\w-])(?<!hundred(?= and\b))"
                      r"(?! (?:metres|degrees|pounds|points|"
                      r"people|years|miles|minutes|feet|tonnes|kilos|pence|quid|per|each|an hour|a (?:kilo|pound|box|"
                      r"head|ticket|night|week|month|year|pint)))( hours)?", re.I)    # "went at twenty-three thirty-eight a kilo"


_H12_WORDS = "one two three four five six seven eight nine ten eleven twelve".split()
# A time read off the figures, "twelve-oh-three" for 12:03 (a news weather's low water, 2026-11-22): the hours
# _READ_24 leaves, with "oh" and a minute under ten. "Eleven-forty" ("my eleven-forty", a skipper's sailing) is speech.
_READ_OH = re.compile(r"\b(" + "|".join(_H12_WORDS) + r")[ -]oh[ -](" + "|".join(_UNIT_WORDS) + r")\b(?![\w-])",
                      re.I)


def caption_names_guest(script) -> str | None:
    """The caption under a studio guest names them: on the 2026-11-27 night one interview in five was captioned
    without, "Night ferry hand, Saltby crossing" for Callum Tate, "Interview: Local Resident" for Cora Jessop, and
    the viewer never saw who it was. Then it is the name and the role (the name alone past sixty characters), as
    most captions are. Only the interviews written with the guest rules: The Panel's and The Chamber's captions
    are the programme's, and so are the hand-built shows' (The Kettle, Tideline, the Mayor's message).
    Returns the caption it replaced, or None."""
    name, cap = (getattr(script, "guest_name", None) or "").strip(), getattr(script, "lower_third", "") or ""
    if not name or name.split()[-1].lower() in cap.lower():
        return None
    role = (getattr(script, "guest_role", None) or "").strip()
    script.lower_third = f"{name}, {role}" if role and len(name) + len(role) + 2 <= 60 else name[:60]
    return cap


def clock_read_out(text: str) -> str:
    """A 24-hour time read aloud, said as people say it: "kick-off fifteen hundred" is "kick-off three o'clock",
    "twenty-two forty-eight" "twelve minutes to eleven". Nobody says the 24-hour clock: on the 2026-11-21 night the
    sport said "fifteen hundred" and "fourteen thirty", and the weather "twenty-two forty-eight", from figures."""
    def say(m: re.Match) -> str:
        hours = bool(m.group(3))
        if not (hours or _CLOCK_CUE.search(text[max(0, m.start() - 30):m.start()])):
            return m.group(0)            # "in nineteen fifty-two", "twenty twenty-six was a good year"
        h = _H24_WORDS[m.group(1).lower()]
        mins = 0 if m.group(2).lower() == "hundred" else _MIN_WORDS[m.group(2).lower()]
        return schedule.said_clock(h, mins)

    def say_oh(m: re.Match) -> str:
        if not _CLOCK_CUE.search(text[max(0, m.start() - 30):m.start()]):
            return m.group(0)            # "oh one six three two, nine six oh, seven oh seven": a phone number
        return schedule.said_clock(_H12_WORDS.index(m.group(1).lower()) + 1,
                                   _UNIT_WORDS.index(m.group(2).lower()) + 1)
    return _READ_OH.sub(say_oh, _READ_24.sub(say, text))


def ration_moods(lines: list[Line]) -> list[Line]:
    """Clear the moods past MOODS_PER_ITEM, the common faces and the later lines first; never a retry."""
    if lines and lines[-1].speaker == "anchor":
        lines[-1].mood = None
    moody = [i for i, l in enumerate(lines) if l.mood]
    keep = set(sorted(moody, key=lambda i: (lines[i].mood in COMMON_MOODS, i))[:MOODS_PER_ITEM])
    for i in moody:
        if i not in keep:
            lines[i].mood = None
    return lines


def script_segment(seg: Segment, world: World) -> Segment:
    """Fill `seg.lines`, `seg.cues`, `seg.headline`; mark `scripted`. Updates world."""
    if seg.type not in SCRIPT_SCHEMAS:
        raise ValueError(f"{seg.type} is not an LLM-scripted type")

    show = schedule.get(seg.show, seg.nominal_start_ts)   # the show as it airs then: at Christmas, its version
    # A second part continues only the interview the producer planned as its first part (the slot
    # before, or the one before an ad break); after a restart that one may have come from the
    # cache, and then this is a fresh interview.
    # The late couch likewise keeps on only the guest whose part was the slot before.
    first = seg.work.get("first_part", seg.slot_id - 1)
    follows = seg.part in ("cont", "couch") and _last_interview.get(show.id, {}).get("slot") == first
    cont = follows and seg.part == "cont"
    couch = _last_interview[show.id] if follows and seg.part == "couch" else None
    part = "" if seg.part in ("cont", "couch") and not follows else seg.part
    tips = tipline.offer() if seg.type in (SegmentType.bulletin, SegmentType.call) else []   # a viewer may ring in
    # A chat show may book back a guest who left something to ask, once a day per show.
    seg.work.pop("return_guest", None)
    seg.work.pop("loose_end_of", None)
    if (seg.type is SegmentType.interview and show.light and not cont and show.id != "rockpool"
            and show.id not in BOOKED_SHOWS                              # a quiz's contestants are its teams
            and world.guest_returns.get(show.id) != world.last_date):     # no councillors' loose ends on Rock Pool
        back = world.return_guests(exclude=set(_recent_guests) | set(world.guests_today(show.id))
                                   | ({couch["name"]} if couch else set()))
        if back:
            seg.work["return_guest"] = back[0].name
    # Tonight's running order (rundown.py): this slot's subject and guest, taken once and kept with the item.
    if "planned" not in seg.work and seg.type in rundown.PLANNED and not cont and not couch:
        seg.work["planned"] = rundown.take(world, show, seg.work.get("order_pos"))
    if (seg.work.get("planned") or {}).get("guest"):
        seg.work.pop("return_guest", None)        # the plan has booked this one's guest
    if seg.type is SegmentType.field_report:
        seg.work.pop("scene", None)
        # Breaking news sends Miles, never Meg from her walk on Out and About.
        scene = scene_due(world, seg.nominal_start_ts or schedule.now()) if show.id != outabout.SHOW else None
        if scene:
            seg.work["scene"] = scene         # build_prompt sends Miles there; _apply_to_world files it on it
            log.info("field_report slot %d: Miles reports from the scene of %s", seg.slot_id, scene)
    if show.id == chamber.SHOW and seg.type is SegmentType.interview:
        seg.work["turns"] = chamber.turns(world, seg.brief)    # as the brief says them; turn_faults holds it to them
    system, user = build_prompt(seg.type, world, target_s=seg.target_s, show=show,
                                part=part, brief=seg.brief, at_ts=seg.nominal_start_ts, work=seg.work, tips=tips)
    # The Panel's three panellists, booked tonight; the council's members in The Chamber.
    debate = seg.type is SegmentType.interview and show.id in (panel.SHOW, chamber.SHOW, *DEBATE_SHOWS)
    if debate and show.id == chamber.SHOW and (n := chamber.motion_in(seg.brief)) is not None:
        seg.work["motion"] = n                # its vote goes to the story when it is filed (_apply_to_world)
    # The phone-in's studio guest is booked for the morning (phonein.py) and stays at the desk all hour.
    studio = ((phonein.today(world) or {}).get("guest") or None if show.id == phonein.SHOW else
              STUDIO_HOOKS[show.id](world) if show.id in STUDIO_HOOKS and seg.type is SegmentType.call else None)
    booked = debate or (seg.type is SegmentType.interview and show.id == phonein.SHOW) or show.id in BOOKED_SHOWS
    if show.id in SEAT_HOOKS:
        seg.work["seats"] = SEAT_HOOKS[show.id](world)     # on the set all show, speaking or not (player.py)
    chatter = show.id == "rockpool"           # Poppy and Gully (and a visitor): many short lines
    schema = script_schema(seg.type, show.cast_for(seg.type), couch=bool(couch), panel=debate, chatter=chatter,
                           max_lines=line_cap(show.id, seg.type))
    system += _keys_hint(schema)
    airs_ts = seg.nominal_start_ts or schedule.now()
    if (seg.type in NEWS_STORY_TYPES and not seg.work.get("scene")     # Miles sent to a breaking scene goes
            and (wet := _weather_had_its_turn(world, show, airs_ts))):
        user += _weather_rested(*wet)          # said before the first ask, and kept for every re-ask below
    if seg.type in NEWS_STORY_TYPES and not seg.work.get("scene") and (won := _result_had_its_turn(world, show, seg)):
        user += _result_rested(*won)           # the day's result, the same way
    if resting := _resting_stories(world, show, seg.type, airs_ts):   # the same, for the stories just covered
        user += _stories_resting(resting, show.title)
    # The Chamber's recorded vote is the booked votes read out: written in code, it skips the model and its checks.
    made = chamber.division_script(world, seg.brief, schema) if debate and show.id == chamber.SHOW else None
    if not made and (pin := PINNED.get(seg.work.get("pin") or "")):
        made = pin(world, seg, schema)
    try:
        if made:
            raise _Made(made)
        script = llm.complete_json(seg.type.value, schema, system, user)
        # Whose turn a Chamber loop item is, which the code takes (chamber.turns): on 2026-12-17 the writer went back
        # to the councillor and the subject it had had. Said with a repeat when there is one too, as both were then.
        turn_of = ((lambda sc: chamber.turn_faults(world, seg.brief, sc, seg.work.get("turns")))
                   if show.id == chamber.SHOW and seg.type is SegmentType.interview else (lambda sc: []))
        for _ in range(REPEAT_ASKS if seg.part != "close" else 0):   # asked not to, models do; asked again, they
            head = getattr(script, "headline", "")                    # may do it again, so the retry is checked too
            same = _same_subject(head, world, show, seg.brief, seg.type)
            turned = turn_of(script)
            # A question on a vote goes back to its vote: told "a different subject", Haiku took the 12-17 question
            # on the second engine to three other subjects, never the engine, in three asks (2026-12-18).
            on_a_vote = "{vote}" in (seg.brief or "")
            not_as_briefed = ("\n\nNOT AS THIS ITEM SAYS:\n" + "\n".join(f"  - {f}" for f in turned)
                              + ("\nWrite it again as THIS ITEM says: the question is on that vote, what it settled "
                                 "and what happens now, under a headline that names it." if on_a_vote else
                                 "\nWrite it again as THIS ITEM says, on a subject of their own that nothing tonight "
                                 "has had.")) if turned else ""
            if done := _repeated(head, world, show, seg.type, seg.brief) or (same and same[0]):
                log.info("%s slot %d: %r was on %s already today%s; asking for another subject", seg.type.value,
                         seg.slot_id, done, show.id, f" ({', '.join(same[1]) or 'no subject named'} again)"
                         if same and same[0] == done else "")
                user += (f"\n\nNOT \"{done}\": that was on {(remembers(show) or show.title).title()} earlier today"
                         + (f", and this one has {' and '.join(same[1])} in it too. Nothing with {' or '.join(same[1])} in "
                            "it" if same and same[0] == done and same[1] else
                            ", and this one's headline doesn't say what it is about: name its one subject there, "
                            "something no earlier one was about" if same and same[0] == done else "") + ". Write "
                         + ("it again as THIS ITEM says, with other people and other words, from what has happened "
                            "since, under its own headline."
                            if show.id == chamber.SHOW and seg.type in (SegmentType.links, SegmentType.vox_pop) else
                            "it again on the vote THIS ITEM names, with somebody else at the lectern."
                            if on_a_vote and turned else
                            "PART TWO again: the same guest, but other questions and another story of theirs, never part "
                            "one over again." if seg.part == "cont" else
                            "about a different subject, with a different person and place, as THIS ITEM says.")
                         + not_as_briefed)
            elif turned:
                log.info("%s slot %d: not whose turn it is (%s); asking again", seg.type.value, seg.slot_id,
                         "; ".join(turned)[:300])
                user += not_as_briefed
            elif isinstance(script, ReviewScript) and (old := outabout.resting(world, script.place)):
                log.info("review slot %d: %r was reviewed on %s; asking for another place", seg.slot_id,
                         script.place, old["date"])
                user += (f"\n\nNOT {old['place']}: Meg reviewed it on {date.fromisoformat(old['date']):%A %d %B}, and "
                         "a place rests a fortnight. Review somewhere she has not been, as THIS ITEM says, under its "
                         "own name.")
            else:
                break
            script = llm.complete_json(seg.type.value, schema, system, user)
        if show.id == chamber.SHOW and seg.type is SegmentType.interview and seg.part != "close":
            head = getattr(script, "headline", "")              # the last ask, taken as it comes: said, for the review
            left = turn_of(script) + [f"told before: {s[0]!r}" for s in [_same_subject(head, world, show, seg.brief,
                                                                                        seg.type)] if s]
            if left:
                log.warning("%s slot %d: %r still not as briefed (%s); it stands", seg.type.value, seg.slot_id, head,
                            "; ".join(left)[:300])
        if quay.about_the_auction(getattr(script, "headline", "")) and (done := _auction_on_news(world, show)):
            log.info("%s slot %d: the auction was on the news already (%r); asking for another story",
                     seg.type.value, seg.slot_id, done)
            user += (f"\n\nNOT the fish auction: the news has reported it already (\"{done}\"). Lead on an open "
                     "story from the briefing instead.")
            script = llm.complete_json(seg.type.value, schema, system, user)
        headline = getattr(script, "headline", "") or ""

        def again_(sc) -> bool:
            """Is `sc` on a story just covered or resting, or a subject the programme has had today?"""
            head = getattr(sc, "headline", "") or ""
            if _same_story_again(_story_to_rest(sc, world), world, show, seg.type,
                                 seg.nominal_start_ts or schedule.now(), head) or turn_of(sc):
                return True                       # (or a Chamber loop item that a later ask took off its turn)
            if seg.part == "close":
                return False
            same = _same_subject(head, world, show, seg.brief, seg.type)
            return bool(_repeated(head, world, show, seg.type, seg.brief) or (same and same[0]))

        def back_on(new, old) -> bool:
            """Would `new` put back a story the programme has only just covered, where `old` kept off it? A later ask
            for something else (a tide time, a guest's job) must not undo the ask below: on 2026-12-03 at 06:46 the
            ferry's re-ask brought the pool petition back, told NOT it, two bulletins running on Morning Tide. Or a
            subject the programme has had today, as the first asks judge it: on 2026-12-06 at 07:53 the re-ask over
            words said aloud brought back Morning Tide's "Greymouth Academy Pupils Raise Money for New Books" of 07:20."""
            return again_(new) and not again_(old)

        def _unless_back_on(new, old):
            """A re-ask's reply over its words alone (words said aloud, a question to nobody), unless it goes back to
            something just covered: then the script before stands, its slip and all."""
            if back_on(new, old):
                log.info("%s slot %d: asked again, it went back to %r, just covered; keeping the script before",
                         seg.type.value, seg.slot_id, getattr(new, "headline", ""))
                return old
            return new

        if again := _same_story_again(_story_to_rest(script, world), world, show, seg.type,
                                      seg.nominal_start_ts or schedule.now(), headline):
            said = f"[{again}]" if world.thread(again) else f"\"{again}\""
            pooled = (rest := world.thread(again)) and world.waiting(rest)
            if pooled:
                log.info("%s slot %d: %s waits in the pool until %s; asking for another story", seg.type.value,
                         seg.slot_id, said, rest.waits_until)
            else:
                log.info("%s slot %d: %s is in %s's last %d items already; asking for another story",
                         seg.type.value, seg.slot_id, said, show.id, SAME_STORY_SHOWS[show.id][0])
            others = [s for s in _resting_stories(world, show, seg.type, airs_ts)
                      if not s.startswith((f"[{again}]", f"\"{again}\""))]
            user += (f"\n\nNOT {said} (\"{headline}\"): "
                     + (f"that story is resting until {said_date(date.fromisoformat(rest.waits_until))}, with nothing new "
                        "before then" if pooled else "the programme has only just covered that story")
                     + (f", and NOT {' or '.join(others)} either: it has only just covered those too" if others else "")
                     + ". Cover another open story from the briefing, on another subject, with its own thread_id (or "
                     "a new one with thread_id null); these can come back later.")
            script = llm.complete_json(seg.type.value, schema, system, user)
        if (seg.type is SegmentType.field_report and show.id != outabout.SHOW and not seg.work.get("scene")
                and (was := _reported_already(script, world, show))):
            log.info("field_report slot %d: Miles has just reported %r; sending him to another story",
                     seg.slot_id, was)
            user += _send_miles(world, show, was)
            script = llm.complete_json(seg.type.value, schema, system, user)
            if _reported_already(script, world, show):
                log.warning("field_report slot %d: %r again after the second ask; it stands", seg.slot_id,
                            getattr(script, "headline", ""))
        # Judged on the script the asks above left: one moved a frost item to the sail's thread and kept "Frost
        # Grips..." as its headline (2026-11-29, 23:08).
        headline = getattr(script, "headline", "") or ""
        if (seg.type in NEWS_STORY_TYPES and weather_led(headline) and not seg.work.get("scene")
                and (wet := _weather_had_its_turn(world, show, airs_ts, _story_of(script, world)))):
            log.info("%s slot %d: %r leads on the weather, %d of the last %d did; asking for another story",
                     seg.type.value, seg.slot_id, headline, wet[0], WEATHER_WINDOW)
            if "NOT THE WEATHER" not in user:
                user += _weather_rested(*wet)
            user += f"\n\nNOT \"{headline}\": that is the weather again. Another story, as above."
            script = llm.complete_json(seg.type.value, schema, system, user)
            if weather_led(getattr(script, "headline", "")):
                log.warning("%s slot %d: %r on the weather after the second ask; it stands", seg.type.value,
                            seg.slot_id, getattr(script, "headline", ""))
        headline = getattr(script, "headline", "") or ""
        if (seg.type in NEWS_STORY_TYPES and result_led(headline) and not seg.work.get("scene")
                and (won := _result_had_its_turn(world, show, seg, leading=True))):
            log.info("%s slot %d: %r leads on a result (%s); asking for another story",
                     seg.type.value, seg.slot_id, headline, won[0])
            if "NOT THE SPORT" not in user:
                user += _result_rested(*won)
            user += f"\n\nNOT \"{headline}\": that is the result again. Another story, as above."
            again = llm.complete_json(seg.type.value, schema, system, user)
            if not back_on(again, script):
                script = again
            if result_led(getattr(script, "headline", "")):
                log.warning("%s slot %d: %r on a result after the second ask; it stands", seg.type.value,
                            seg.slot_id, getattr(script, "headline", ""))
        if cont and (copied := copied_lines(script, _last_interview.get(show.id, {}).get("asked", ""))) >= COPIED_LINES:
            log.info("interview slot %d: part two has %d of part one's lines again; asking again", seg.slot_id, copied)
            user += ("\n\nNOT PART ONE AGAIN: that script says " f"{copied} of part one's lines over again (above, "
                     "\"Part one, for continuity\"). Write PART TWO: one line welcoming viewers back, then questions "
                     "part one did not ask, and answers it did not give.")
            script = llm.complete_json(seg.type.value, schema, system, user)
            if (copied := copied_lines(script, _last_interview[show.id]["asked"])) >= COPIED_LINES:
                log.warning("interview slot %d: part two still has %d of part one's lines; it stands", seg.slot_id,
                            copied)
        if show.id != chamber.SHOW and (said := production_words(script)):   # "on this item" is a council's own
            log.info("%s slot %d: production words said aloud (%s); asking again", seg.type.value, seg.slot_id,
                     "; ".join(f"\"{s}\"" for s in said))
            user += ("\n\nSAID ALOUD BY MISTAKE: " + "; ".join(f"\"{s}\"" for s in said) + ". Those are the "
                     "programme's own working words (a links piece, a lower third, this item), never said on air. "
                     "Write it again with every line as it is said to the viewers.")
            script = _unless_back_on(llm.complete_json(seg.type.value, schema, system, user), script)
        if asked := asked_with_no_voice(script, world):
            log.info("field_report slot %d: a question to %s, who has no voice; asking again", seg.slot_id,
                     ", ".join(asked))
            user += (f"\n\nNO QUESTION TO {' OR '.join(asked).upper()}: only the presenters speak in this report, so "
                     f"nobody asks {' or '.join(asked)} anything on air. The reporter tells what they said, in his own "
                     "words.")
            script = _unless_back_on(llm.complete_json(seg.type.value, schema, system, user), script)
        if "TIDES AT PORT WEXLEY. It is" in user:        # given the tides and the ferry (tides.for_prompt)
            airs = datetime.fromtimestamp(seg.nominal_start_ts or schedule.now())
            sky = forecast.sky_at(world, airs)
            said = [clock_read_out(getattr(l, "text", "")) for l in getattr(script, "lines", [])]
            slips, tense = tides.clock_slips(said, airs, sky), tides.tense_slips(said, airs, sky)
            state = tides.state_slips(said, airs)
            if slips or tense or state:
                # The facts were right and a time was still reworded now and then: "twenty-five past four" for
                # 16:35, "five to twelve" for 12:03 (the replays of 2026-11-22). One more ask, naming them.
                # And told as done when it is to come, or the reverse, in about one item in four: "the ferry has
                # stopped for the night" at 21:41; "High water is at five this morning" at 06:00 (tides.tense_slips).
                log.info("%s slot %d: tide or ferry slips %s; asking again", seg.type.value, seg.slot_id,
                         "; ".join([*(f"\"{x}\" not a time given" for x in slips), *tense, *state]))
                if slips:
                    user += ("\n\nWRONG TIMES: the script said " + ", ".join(f"\"{x}\"" for x in slips) + " of the "
                             "tide or the ferry, and no tide or ferry time is that. Write it again with only the times "
                             "under TIDES and FERRY, each in the words given there, unchanged; or leave the time out.")
                if tense:
                    user += (f"\n\nWRONG WAY ROUND (it is {airs:%H:%M} as this airs; TIDES and FERRY say what is "
                             "already gone, what is still to come, and what is tomorrow's):\n"
                             + "\n".join(f"  - {x}" for x in tense)
                             + "\nWrite it again with each of these told as it is at this minute.")
                if state:
                    # "the tide's still making" and "very high against the steps" while it ebbed to the 23:38 low
                    # (The Last Ferry, 2026-11-22): the tide's state at this minute (tides.state_slips).
                    user += (f"\n\nTHE TIDE RIGHT NOW (it is {airs:%H:%M} as this airs): {tides.tide_now(airs)}. "
                             "These said otherwise:\n" + "\n".join(f"  - {x}" for x in state)
                             + "\nWrite it again with the tide as it is at this minute, or leave it out.")
                again = llm.complete_json(seg.type.value, schema, system, user)
                said2 =[clock_read_out(getattr(l, "text", "")) for l in getattr(again, "lines", [])]
                still = (tides.clock_slips(said2, airs, sky) + tides.tense_slips(said2, airs, sky)
                         + tides.state_slips(said2, airs))
                # The one with fewer stands: on 2026-11-22 the second ask moved the tide into a sentence of its own,
                # kept "twenty-five to five this afternoon", and was kept because it was the second.
                if back_on(again, script):
                    log.info("%s slot %d: asked again over the tide or ferry, it went back to %r, just covered; "
                             "keeping the script before", seg.type.value, seg.slot_id, getattr(again, "headline", ""))
                    still = [*slips, *tense, *state]
                elif len(still) <= len(slips) + len(tense) + len(state):
                    script = again
                else:
                    still = [*slips, *tense, *state]
                if still:
                    log.warning("%s slot %d: tide or ferry slips again after the second ask; they stand: %s",
                                seg.type.value, seg.slot_id, "; ".join(still))
        elif not getattr(script, "fiction", False) and show.id not in FICTION_SHOWS:
            # Not given the ferry, and still put it on the water on a day it doesn't sail: on 2026-12-11 (no crossings,
            # fog) a report about gulls had "the ten-to-five foot ferry is about to leave" at 09:07. One more ask with
            # the ferry as it is; the new one stands only if it mends that and keeps the people.
            airs = datetime.fromtimestamp(seg.nominal_start_ts or schedule.now())
            sky = forecast.sky_at(world, airs)
            said = [clock_read_out(getattr(l, "text", "")) for l in getattr(script, "lines", [])]
            if off := tides.ferry_off_slips(said, airs, sky):
                log.info("%s slot %d: the ferry sails on a day with none (%s); asking again", seg.type.value,
                         seg.slot_id, "; ".join(n[:90] for n in off))
                again = llm.complete_json(seg.type.value, schema, system, user + (
                    f"\n\nNO FERRY TODAY: {tides.ferry_now(airs, sky)}. These have it sailing:\n"
                    + "\n".join(f"  - {n}" for n in off)
                    + "\nWrite it again with the ferry off all day, or leave it out. Everything else as it was."))
                said2 = [clock_read_out(getattr(l, "text", "")) for l in getattr(again, "lines", [])]
                if (len(tides.ferry_off_slips(said2, airs, sky)) < len(off) and not back_on(again, script)
                        and not self_corrections(again) and _people_in(again) == _people_in(script)):
                    script = again
                else:
                    log.warning("%s slot %d: the ferry still sails on a day with none; it stands", seg.type.value,
                                seg.slot_id)
        # A town event of today told as still to come once it has begun (calendar.tense_slips): on 2026-11-27 at
        # 18:29, "Harrow Street Lights Due at Six", with "It began at 18:00" in the prompt. One more ask naming them;
        # the one with fewer stands.
        if not getattr(script, "fiction", False) and show.id not in FICTION_SHOWS:
            airs = datetime.fromtimestamp(seg.nominal_start_ts or schedule.now())
            said = lambda sc: [getattr(sc, "headline", "") or "", *(getattr(l, "text", "") for l in getattr(sc, "lines", []))]  # noqa: E731
            if late := calendar.tense_slips(said(script), airs):
                log.info("%s slot %d: town event told as still to come (%s); asking again", seg.type.value,
                         seg.slot_id, "; ".join(n[:90] for n in late))
                again = llm.complete_json(seg.type.value, schema, system, user + (
                    f"\n\nALREADY BEGUN (it is {airs:%H:%M} as this airs):\n" + "\n".join(f"  - {n}" for n in late)
                    + "\nWrite it again with the event told as happening now or as done, headline included."))
                if len(calendar.tense_slips(said(again), airs)) < len(late) and not back_on(again, script):
                    script = again
                else:
                    log.warning("%s slot %d: town event still to come after the second ask; it stands",
                                seg.type.value, seg.slot_id)
        # The sport against the sports desk's facts: how long ago, a club's place, another match's result
        # (sport.slips). One more ask naming them; the one with fewer stands.
        if not getattr(script, "fiction", False) and show.id not in FICTION_SHOWS:
            when = datetime.fromtimestamp(seg.nominal_start_ts or schedule.now())
            said = lambda sc: [*headline_parts(getattr(sc, "headline", "") or ""),  # noqa: E731
                               *(getattr(l, "text", "") for l in getattr(sc, "lines", []))]
            wrong = sport.slips(said(script), when)       # the headline too: "Tides Still Playing" over the 4-0
            if wrong:
                log.info("%s slot %d: sport slips (%s); asking again", seg.type.value, seg.slot_id,
                         "; ".join(w[-70:] for w in wrong))
                again = llm.complete_json(seg.type.value, schema, system, user + (
                    "\n\nSPORT WRONG (the Sport line in the briefing has the facts):\n"
                    + "\n".join(f"  - {w}" for w in wrong) + "\nWrite it again with these put right."))
                if len(sport.slips(said(again), when)) < len(wrong) and not back_on(again, script):
                    script = again
        # A weather off the station's forecast (forecast.py): one more ask; whichever is nearer stands.
        if seg.type is SegmentType.weather and (want := forecast.drift(
                world, script.temp_c, script.map_state, seg.nominal_start_ts or schedule.now())) is not None:
            temp, sky = want
            log.info("weather slot %d: %d°C %s against the forecast's %d°C %s; asking again", seg.slot_id,
                     script.temp_c, script.map_state, temp, sky)
            again = llm.complete_json(seg.type.value, schema, system, user + (
                f"\n\nOFF THE FORECAST: you gave {script.temp_c}°C and \"{script.map_state}\". Write it again with "
                f"temp_c = {temp} and map_state = \"{sky}\", and say {temp} degrees."))
            off = lambda sc: (abs(sc.temp_c - temp) > forecast.DRIFT) + (sc.map_state != sky)   # noqa: E731
            if (off(again), abs(again.temp_c - temp)) < (off(script), abs(script.temp_c - temp)):
                script = again
        # The Inquiry's other items are anyone but THE GUEST: on 2026-10-30 "the other side" booked them again,
        # and on 2026-11-03 the films did. THE GUEST's own interview, part one ("") and two ("cont"), is
        # booked for tonight however recently they were on elsewhere.
        guest = (inquiry.tonight(world) or {}).get("guest") if show.id == inquiry.SHOW else None
        theirs = seg.type is SegmentType.interview and seg.part in ("", "cont")
        taken = guest if guest and not theirs else None
        rebooked = None if cont or booked else _rebooked(script, world, taken, show.id)
        if rebooked and guest and not taken and seg.type is SegmentType.interview and rebooked.lower() == guest.lower():
            rebooked = None
        if rebooked:                      # the prompt asks for fresh guests; models forget, so ask again once
            log.info("%s slot %d: %s was just on; asking for another guest", seg.type.value, seg.slot_id, rebooked)
            # On The Inquiry, "NOT them: a guest very recently" alone sent the model back to THE GUEST: Brenda
            # Fisk's and Nora Ellison's items were templates by the next ask (2026-11-15). So THE GUEST's ban comes too.
            again = (f"{rebooked} is already on the couch: guest_name is the NEW guest, someone else."
                     if couch and rebooked.lower() == couch["name"].lower()
                     else _not_the_guest(world, taken, seg.brief, seg.type, also=(rebooked,), suggest=True)
                     if taken
                     else f"NOT {rebooked}: they were a guest very recently. Book a different person.")
            user += "\n\n" + again        # and every later ask keeps it
            script = llm.complete_json(seg.type.value, schema, system, user)
            # The answer is checked too: on The Last Ferry of 2026-11-20, told "NOT Jo Pascoe" at slot 137, the model
            # booked Dev Ramachandran, on twice that hour already, and he aired twice more. One more ask, naming
            # everyone who is out. (THE GUEST, out of place, has its own last ask below.)
            twice = _rebooked(script, world, taken, show.id)
            if twice and twice.lower() != (taken or "").lower():
                out = list(dict.fromkeys([*world.guests_today(show.id), *_recent_guests, rebooked, twice]))
                log.info("%s slot %d: %s was just on too; asking once more", seg.type.value, seg.slot_id, twice)
                user += (f"\n\nNOT {twice} either. Everyone here has been on very recently, so none of them: "
                         f"{', '.join(out)}. Book a person who is not on that list.")
                script = llm.complete_json(seg.type.value, schema, system, user)
        # A guest booked of the writer's own accord who has been on before: ask again with what
        # they said, so they don't contradict themselves (the offered return visit had it already).
        # Not on Rock Pool: told what a returning grown-up said on the other shows, the children's visitors brought it
        # in (Bea Kowalczyk wanting a second engine, 2026-11-13), and it cost a second call for eleven of twelve.
        # Never THE GUEST out of place: told what Gerald Thorne had said that night, the model booked him again,
        # and five of The Inquiry's other interviews went to templates (2026-11-15). That one is asked again below.
        known = None if cont or booked or show.id == "rockpool" else _remembered(script, world, {seg.work.get("return_guest"),
                                                                        couch and couch["name"], taken,
                                                                        (seg.work.get("planned") or {}).get("guest")})
        if known:
            log.info("%s slot %d: %s has been on before; asking again with what they said", seg.type.value,
                     seg.slot_id, known.name)
            note, end = _remembered_note(known, world)
            before = script
            script = llm.complete_json(seg.type.value, schema, system, user + "\n\n" + note)
            # Asked about one guest, the model may book another: on 2026-11-03, asked about Tam Buchanan it
            # put THE GUEST back in the chair, four times. Then the script before the ask stands.
            # Unless the one before was a guest just on and this one is new: at slot 137 on 2026-11-20, asked about
            # Dev Ramachandran (on twice that hour), it booked Owen Kersey, and keeping Dev put him on twice more.
            now_booked = (getattr(script, "guest_name", None) or "").strip().lower()
            if now_booked != known.name.lower():
                fresh = (_rebooked(before, world, taken, show.id) and now_booked
                         and not _rebooked(script, world, taken, show.id))
                log.info("%s slot %d: asked about %s, it booked %s; keeping %s", seg.type.value, seg.slot_id,
                         known.name, getattr(script, "guest_name", None),
                         "them, as the one before was just on" if fresh else "the script before")
                if not fresh:
                    script = before
            elif end:
                seg.work["loose_end_of"] = known.name
        # Still THE GUEST, out of place: one last ask, with the item restated last (on 2026-11-06 a film asked
        # once more booked Dev Ramachandran instead of Ivy Marchetti, and it aired).
        if taken and same_person(getattr(script, "guest_name", None), taken):
            log.info("%s slot %d: booked THE GUEST, %s, again; asking once more", seg.type.value, seg.slot_id, taken)
            script = llm.complete_json(seg.type.value, schema, system, user + "\n\nAgain: " + _not_the_guest(
                world, taken, seg.brief, seg.type, suggest=True))
            if same_person(getattr(script, "guest_name", None), taken) and _film_alone(world, taken, seg.brief,
                                                                                        seg.type):
                log.info("%s slot %d: booked THE GUEST, %s, after the last ask too, with nobody free; asking for "
                         "the film with no guest", seg.type.value, seg.slot_id, taken)
                script = llm.complete_json(seg.type.value, _without_guest(seg, show), system,
                                           user + "\n\nAgain: " + _alone_note(taken, seg.brief))
        # THE GUEST trailed after leaving: one more ask naming the sentences; if it does it again, it stands.
        if show.id == inquiry.SHOW and (trail := trails_gone_guest(script, world)):
            log.info("%s slot %d: THE GUEST is trailed after leaving (%s); asking once more", seg.type.value,
                     seg.slot_id, "; ".join(t[:60] for t in trail))
            again = llm.complete_json(seg.type.value, schema, system, user + (
                "\n\nTHE GUEST has LEFT the studio, so these say they are still to come, which is wrong:\n"
                + "\n".join(f"  - {t}" for t in trail)
                + "\nWrite it again with nothing put to them, trailed or promised: what they said earlier tonight "
                  "may be quoted, in the past."))
            if taken and same_person(getattr(again, "guest_name", None), taken):
                log.info("%s slot %d: asked again, it booked THE GUEST; keeping the script before", seg.type.value,
                         seg.slot_id)
            else:
                script = again
        # A Coastwide link that opens, or is captioned, as an earlier one did (or the phone-in's travel that opens as
        # the last did): one more ask; the better one stands.
        if seg.type is SegmentType.links and (echo := link_echoes(script, world, show, seg.part)):
            log.info("%s slot %d: %s; asking once more", seg.type.value, seg.slot_id, "; ".join(echo))
            again = llm.complete_json(seg.type.value, schema, system, user + (
                "\n\nNOT LIKE THE LAST LINKS: " + "; ".join(echo) + ". Write it again: it begins with other words "
                + ("and another idea, and its caption (lower_third) is one of its own." if show.id != phonein.SHOW else
                   "and leads on what is next to come (the next ferry gap, the tide turning, the evening): the same "
                   "times may be needed, but in Jonah's own words this time, shorter, never the last travel again.")))
            # Not over the tide: the travel is all tide and ferry times, checked above, and told to say them in other
            # words; the new one stands only with no more slips than the one it replaces.
            def time_slips(sc) -> int:
                if "TIDES AT PORT WEXLEY. It is" not in user:
                    return 0
                airs = datetime.fromtimestamp(seg.nominal_start_ts or schedule.now())
                sky = forecast.sky_at(world, airs)
                said = [clock_read_out(getattr(l, "text", "")) for l in getattr(sc, "lines", [])]
                return len(tides.clock_slips(said, airs, sky) + tides.tense_slips(said, airs, sky)
                           + tides.state_slips(said, airs))
            if len(link_echoes(again, world, show, seg.part)) < len(echo) and time_slips(again) <= time_slips(script):
                script = again
        # A panellist who speaks to or of themselves: one more ask, naming the lines; the better one stands.
        if debate and (mine := own_name_lines(script)):
            log.info("%s slot %d: a panellist speaks to or of themselves (%s); asking once more", seg.type.value,
                     seg.slot_id, "; ".join(m[:50] for m in mine))
            again = llm.complete_json(seg.type.value, schema, system, user + (
                "\n\nWRONG SPEAKER: nobody speaks to or of themselves by name, so these lines belong to someone "
                "else (another panellist, or the chair):\n" + "\n".join(f"  - {m}" for m in mine)
                + "\nWrite it again with every line under the person who says it."))
            if len(own_name_lines(again)) < len(mine):
                script = again
        # A half of a Chamber debate that strays from its running order: one more ask with every fault named, and
        # the one with fewer faults of either kind stands. Then a put that reads the roll is put again in code.
        if debate and show.id == chamber.SHOW and (faults := chamber.half_faults(world, seg.brief, script)):
            log.info("%s slot %d: %s; asking once more", seg.type.value, seg.slot_id, "; ".join(faults)[:300])
            again = llm.complete_json(seg.type.value, schema, system, user + (
                "\n\nNOT AS BRIEFED:\n" + "\n".join(f"  - {f}" for f in faults)
                + "\nWrite it again in the brief's running order, every line under the person who says it."))
            if (len(chamber.half_faults(world, seg.brief, again)) + len(own_name_lines(again))
                    < len(faults) + len(own_name_lines(script))):
                script = again
        if debate and show.id == chamber.SHOW and chamber.mend_amendment(world, seg.brief, script):
            log.info("%s slot %d: the amendment still not taken; moved and taken in code", seg.type.value, seg.slot_id)
        if debate and show.id == chamber.SHOW and chamber.mend_put(world, seg.brief, script):
            log.info("%s slot %d: the chair's put read the vote; put again in code", seg.type.value, seg.slot_id)
        # The chair saying her own name or title, left after the asks above: The Chamber only, where she chairs and
        # the line is her business. Elsewhere a line under her name that says "Helen," is someone else's, and
        # wrong_mouths and the phone-in move it by that name, so it must stay.
        if show.id == chamber.SHOW and (mended := chamber.mend_chair(script)):
            log.info("%s slot %d: %d of Helen Strand's lines said her own name or title; taken out", seg.type.value,
                     seg.slot_id, mended)
        # A new guest with a presenter's name: one more ask; kept as it was if the next one has one too.
        named = [n for n in dict.fromkeys([getattr(script, "guest_name", None),
                                           *(getattr(l, "guest_name", None) for l in getattr(script, "lines", []))])
                 if n and presenter_named(n, world)]
        if named and not cont and not booked:
            log.info("%s slot %d: %s has a presenter's name (%s); asking once more", seg.type.value, seg.slot_id,
                     named[0], presenter_named(named[0], world))
            again = llm.complete_json(seg.type.value, schema, system, user + (
                f"\n\nNOT {named[0]}: that is a presenter's name here ({presenter_named(named[0], world)}), and "
                "viewers would take one for the other. The guest needs a first name no presenter has."))
            if not any(presenter_named(n, world) for n in [getattr(again, "guest_name", None),
                                                          *(getattr(l, "guest_name", None) for l in again.lines)] if n) \
                    and not (taken and same_person(getattr(again, "guest_name", None), taken)) \
                    and not back_on(again, script):
                script = again
        # Someone with a first name worn by several today, or new with one half the town has: one more ask; the one
        # with fewer stands. The prompt said "Ruth (5)", then "Ruth (6)", and The Last Ferry booked Ruth Adair
        # (2026-11-22); Coastwide had nine Ruths, and the 11-28 afternoon seven, five of them residents.
        mine = _booked_here(world, show, seg.part, seg.work) or ()
        if (worn := worn_names(script, world, mine)) and not cont and not booked:
            log.info("%s slot %d: %s; asking once more", seg.type.value, seg.slot_id, "; ".join(c for _, c in worn))
            again = llm.complete_json(seg.type.value, schema, system, user + (
                "\n\nFIRST NAMES TAKEN: " + "; ".join(c for _, c in worn)
                + ". Anyone in this item who isn't booked for it needs a first name nobody on air has had today, "
                "and nobody new is given a first name half the town has."))
            if len(worn_names(again, world, mine)) < len(worn) and not (
                    taken and same_person(getattr(again, "guest_name", None), taken)) and not back_on(again, script):
                script = again
        # Someone the town knows given another job: one more ask; kept as it was if the next does it too (and then
        # the town doesn't keep what they said: _apply_to_world).
        if drift := role_drift(script, world):
            log.info("%s slot %d: %s given as %r, but their record says %r; asking once more", seg.type.value,
                     seg.slot_id, *drift)
            again = llm.complete_json(seg.type.value, schema, system, user + (
                f"\n\nNOT A {drift[1].upper()}: {drift[0]} is {drift[2]} here, on the town's record. Keep to that job "
                "(guest_role and everything they say about their work; what this item is about may be added to it, "
                "as in \"lifeboat coxswain and knitter\"), or book someone else."))
            if (not role_drift(again, world) and not (taken and same_person(getattr(again, "guest_name", None), taken))
                    and not back_on(again, script)):
                script = again
            elif still := role_drift(script, world):
                # Asked twice, the job still isn't theirs: someone new, then. On 2026-11-28 Ruth Caddick, a former council
                # accountant, aired as "market stallholder and pony keeper" in the wide shot and under her record in the
                # close-ups. If the third ask clashes too, the captions keep to the record (_keep_to_record).
                log.info("%s slot %d: %s still given as %r; asking for someone new", seg.type.value, seg.slot_id,
                         still[0], still[1])
                other = llm.complete_json(seg.type.value, schema, system, user + (
                    f"\n\nNOT {still[0]}: they are {still[2]} on the town's record, never {still[1]}. Book someone NEW "
                    f"for this item, with a name of their own (not {still[0]}), who is {still[1]}."))
                if not role_drift(other, world) and not same_person(getattr(other, "guest_name", None), still[0]) \
                        and not (taken and same_person(getattr(other, "guest_name", None), taken)) \
                        and not back_on(other, script):
                    script = other
                else:
                    _keep_to_record(script, still, seg.type is SegmentType.interview)
                    log.warning("%s slot %d: %s keeps their record's job on screen (%r)", seg.type.value, seg.slot_id,
                                still[0], still[2])
        # The caption against the set: one more ask; kept as it was if the next disagrees too. Not on a show out on
        # one location all night (the player puts it there), nor a review (outabout.backdrop_for takes it indoors).
        if (seg.type is not SegmentType.review and not seg.work.get("location")
                and (odd := set_mismatch(script, world, seg.type, show.id))):
            log.info("%s slot %d: caption and set disagree (%s); asking once more", seg.type.value, seg.slot_id,
                     odd[:120])
            again = llm.complete_json(seg.type.value, schema, system, user + (
                f"\n\nTHE PLACE AND THE SET DISAGREE: {odd}."))
            if not set_mismatch(again, world, seg.type, show.id) and not (
                    taken and same_person(getattr(again, "guest_name", None), taken)) and not back_on(again, script):
                script = again
        # On a story just covered or resting still: the ask away above landed on another (s229 in the 2026-12-11
        # replay, t893 told NOT, gave the resting t941), or an ask after it that takes its reply (a guest's) brought
        # one in (s193: told to book someone else, it gave the fire station's resting second engine under t1012).
        # One more ask naming them all, taken if it is off every one and books nobody just on; else it stands. Not
        # part two or a booked guest: their story comes with them.
        if not (cont or booked) and (still := _same_story_again(
                _story_to_rest(script, world), world, show, seg.type, seg.nominal_start_ts or schedule.now(),
                getattr(script, "headline", "") or "")):
            said = f"[{still}]" if world.thread(still) else f"\"{still}\""
            others = [s for s in _resting_stories(world, show, seg.type, airs_ts)
                      if not s.startswith((f"[{still}]", f"\"{still}\""))]
            log.info("%s slot %d: %r is on %s, a story resting or just covered; asking once more", seg.type.value,
                     seg.slot_id, getattr(script, "headline", ""), said)
            again = llm.complete_json(seg.type.value, schema, system, user + (
                f"\n\nSTILL NOT {said} (\"{getattr(script, 'headline', '')}\")"
                + (f", NOR {' or '.join(others)}" if others else "")
                + ", NOR any story under \"Running stories waiting for their day\": each is resting or only just "
                "covered. Cover another open story from the briefing, on another subject, with its own thread_id (or a "
                "new one with thread_id null)."))
            # A whole new script, after the checks above have run: taken only if no worse on the ones the code reads
            # for itself, so it can't bring back a sailing ferry, a weather lead or a job the record doesn't have.
            airs = datetime.fromtimestamp(seg.nominal_start_ts or schedule.now())
            sky = forecast.sky_at(world, airs)
            real = not getattr(script, "fiction", False) and show.id not in FICTION_SHOWS

            def code_slips(sc) -> int:
                said = [clock_read_out(getattr(l, "text", "")) for l in getattr(sc, "lines", [])]
                head = getattr(sc, "headline", "") or ""
                n = (len(tides.clock_slips(said, airs, sky) + tides.tense_slips(said, airs, sky)
                         + tides.state_slips(said, airs)) if "TIDES AT PORT WEXLEY. It is" in user
                     else len(tides.ferry_off_slips(said, airs, sky)) if real else 0)
                n += len(calendar_slips(sc, airs.date())) + len(self_corrections(sc)) + bool(role_drift(sc, world))
                n += bool(seg.type in NEWS_STORY_TYPES and (weather_led(head) or result_led(head)))
                n += bool(seg.type is SegmentType.field_report and show.id != outabout.SHOW
                          and not seg.work.get("scene") and _reported_already(sc, world, show))
                n += bool(seg.type is not SegmentType.review and not seg.work.get("location")
                          and set_mismatch(sc, world, seg.type, show.id))
                return n
            if not again_(again) and not _rebooked(again, world, taken, show.id) and not (
                    taken and same_person(getattr(again, "guest_name", None), taken)) and \
                    code_slips(again) <= code_slips(script):
                script = again
            else:
                log.warning("%s slot %d: %r is still a story just covered; it stands",
                            seg.type.value, seg.slot_id, getattr(script, "headline", ""))
                # Standing without a thread of its own, it files under the story it was told off, not a new one
                # beside it: on 2026-12-14 at 23:46 "Thorne Says Pool Options Reach Council on Seventeenth" stood on
                # the resting t847 and opened t1099, a fresh thread the next writers were offered until the senior
                # editor merged it at 00:50. Its status stays the story's own: an item on a story told too soon is
                # not the story so far.
                # Not on a guest's tie alone (_guest_resting_story), which steers but never files.
                if world.thread(still) and not world.thread(getattr(script, "thread_id", None)) \
                        and hasattr(script, "thread_id") and _story_to_rest(script, world, guests=False) == still:
                    script.thread_id = still
                    if hasattr(script, "thread_status"):
                        script.thread_status = None
                    log.info("%s slot %d: files under %s, not a new thread", seg.type.value, seg.slot_id, still)
        # Someone taking back a name or fact on air, often what an ask above put in the prompt: one more ask, taken
        # only if it books the same people (the asks above chose them); else the code mends what it can.
        if slips := self_corrections(script):
            log.info("%s slot %d: said and taken back (%s); asking once more", seg.type.value, seg.slot_id,
                     "; ".join(slips)[:200])
            again = llm.complete_json(seg.type.value, schema, system, user + (
                "\n\nSAID AND TAKEN BACK ON AIR:\n" + "\n".join(f"  - {x}" for x in slips)
                + "\nNobody corrects themselves on air. Write it again with the right name or fact said the first "
                "time, and the same people in it."))
            if not self_corrections(again) and _people_in(again) == _people_in(script) and not back_on(again, script):
                script = again
            elif mended := mend_self_corrections(script):
                log.info("%s slot %d: %d name(s) taken back on air; taken out", seg.type.value, seg.slot_id, mended)
            if left := self_corrections(script):
                log.warning("%s slot %d: still said and taken back (%s); it stands", seg.type.value, seg.slot_id,
                            "; ".join(left)[:200])
        # A weekday with a date it doesn't fall on ("Friday the thirteenth" on a Sunday the 13th): one more ask; if it
        # comes back too, the weekday is dropped.
        airs_on = date.fromtimestamp(seg.nominal_start_ts or schedule.now())
        if wrong := calendar_slips(script, airs_on):
            log.info("%s slot %d: day and date disagree (%s); asking once more", seg.type.value, seg.slot_id,
                     "; ".join(wrong)[:200])
            again = llm.complete_json(seg.type.value, schema, system, user + (
                "\n\nNOT ON THAT DAY: " + "; ".join(wrong) + f". Today is {airs_on:%A %d %B}. Say the right day "
                "with each date, or the date alone. Everything else as it was."))
            if len(calendar_slips(again, airs_on)) < len(wrong) and _people_in(again) == _people_in(script) \
                    and not self_corrections(again) and not back_on(again, script):
                script = again
            if mended := mend_calendar_slips(script, airs_on):
                log.info("%s slot %d: %d weekday(s) dropped from a date they don't fall on", seg.type.value,
                         seg.slot_id, mended)
        if bad := safety.check(safety.strings(script)):   # a word that can't go out: ask once more, then the template
            log.warning("%s slot %d: %r in the script; asking again", seg.type.value, seg.slot_id, bad)
            user += ("\n\nKeep every word suitable for daytime television: no swearing, no slurs. Channel 7 "
                     "is a family station.")
            script = llm.complete_json(seg.type.value, schema, system, user)
            if bad := safety.check(safety.strings(script)):
                raise llm.LLMError(f"the script failed the content check twice ({bad!r})")
        if show.id in CHECK_HOOKS:
            try:
                CHECK_HOOKS[show.id](seg, script, world)  # the template stands in if it won't do
            except llm.AskAgain as e:                     # ...or after one more ask, if the check says so
                log.info("%s slot %d: %s; asking once more", seg.type.value, seg.slot_id, e)
                script = llm.complete_json(seg.type.value, schema, system, user + f"\n\nAgain: {e}")
                try:
                    CHECK_HOOKS[show.id](seg, script, world)
                except llm.AskAgain as again:
                    raise llm.LLMError(str(again)) from again
        # The safety ask and a show's own check hook above can bring a script back with a slip in it: what the code
        # can mend, once more (no call).
        mend_self_corrections(script)
        mend_calendar_slips(script, airs_on)
        # Asked again, the model sat THE GUEST in the chair once more four times in one night (2026-10-31).
        if taken and same_person(getattr(script, "guest_name", None), taken):
            raise llm.LLMError(f"booked THE GUEST, {taken}, again for an item that isn't theirs")
        source = "llm"
        used = getattr(script, "tip_used", None)
        if tips and isinstance(used, int) and 1 <= used <= len(tips):
            tipline.consume(tips[used - 1])
    except _Made as m:
        script, source = m.script, "code"
    except llm.LLMError as e:
        log.warning("%s slot %d: using template (%s)", seg.type.value, seg.slot_id, e)
        hook = TEMPLATE_HOOKS.get(show.id)
        script = (hook and hook(seg.type, world, random.Random(seg.content_hash or seg.id), seg.part, seg.work,
                                 seg.brief)) or \
            _template(seg.type, world, random.Random(seg.content_hash or seg.id), show, seg.part, seg.work,
                      seg.nominal_start_ts)
        source = "template"
        # With NEWSROOM_LLM=off the template is the content; otherwise it stands in for a model
        # that was unreachable, and the cache and the overnight repeats must not keep it.
        seg.fallback = llm.provider_for(seg.type.value) != "off"

    # Quayside's report is the auction, so it is on the fish quay whatever the model (or the template)
    # picked; breaking news still sends Miles to the scene instead.
    if seg.type is SegmentType.field_report and show.id == "quayside" and not seg.work.get("scene"):
        script.backdrop = quay.BACKDROP
    # A review is indoors where the place is (a café, a pub's dining room, a play's village hall),
    # whatever exterior the model (or the template) chose near it.
    if isinstance(script, ReviewScript):
        script.backdrop = outabout.backdrop_for(script.kind, script.backdrop)
    stayed = couch["name"] if couch and source == "llm" else None

    call = isinstance(script, CallScript)
    # Given another job after the second ask too, the guest is still captioned as the town knows them: on 2026-11-25
    # Lorna Pascoe, a sea-swimming club member, went out at 22:31 as "retired schoolteacher and amateur timekeeper".
    drifted = role_drift(script, world)

    def role(name: str | None) -> str | None:
        if stayed and name == stayed:
            return couch["role"]
        if drifted and name and (p := world.person_by_name(name)) and p.name == drifted[0]:
            return drifted[2]
        if call and name == script.caller_name:
            return f"On the line from {script.caller_from}"
        if seg.show in CAPTION_HOOKS and (said := CAPTION_HOOKS[seg.show](world, name)):
            return said                       # a quiz contestant: their team, not what the town knows them for
        if (debate or studio) and (p := world.person_by_name(name)):
            return p.role                     # each panellist, or the phone-in's guest, under their own caption
        return getattr(script, "guest_role", None)
    seg.lines = [Line(speaker=l.speaker, text=clock_read_out(l.text.strip()),
                      guest_name=(name := _guest_of(l, script, stayed, studio, before)),
                      guest_role=role(name) if l.speaker == "guest" else None,
                      mood=getattr(l, "mood", None))
                 for before, l in zip([None, *script.lines], script.lines) if l.text.strip()
                 and not _just_their_name(l, script)]
    ration_moods(seg.lines)
    seg.lines = guests_reply_split_off(seg.lines, world)
    # Not a call: _guest_of has its own rules there, and a studio guest's answer often starts with their own name
    # ("Lowenna, the bay tree is a Mediterranean plant", test_phonein).
    if not debate and not call and (moved := wrong_mouths(seg.lines, world)):
        log.info("%s slot %d: gave %d line(s) back to who said them", seg.type.value, seg.slot_id, moved)
    if fixed := nobody_thanks_themselves(seg.lines, world):
        log.info("%s slot %d: took a presenter's thanks to themselves off %d line(s)", seg.type.value, seg.slot_id, fixed)
    if hello := no_hello_midway(seg.lines, show, seg.type, seg.part, seg.nominal_start_ts or schedule.now()):
        log.info("%s slot %d: took a mid-programme good evening off %d line(s)", seg.type.value, seg.slot_id, hello)
    if trimmed := no_chamber_trail_from_guests(seg.lines):
        log.info("%s slot %d: took the briefing's Chamber trail out of %d guest line(s)", seg.type.value, seg.slot_id,
                 trimmed)
    if stayed and any(l.guest_name == stayed for l in seg.lines):
        seg.work["couch"] = stayed            # the player seats them further down the couch
    seg.work.pop("studio_guest", None)
    if studio:
        seg.work["studio_guest"] = studio     # at the desk all hour (player.py), even when a caller speaks
    if call:
        seg.work["caller"], seg.work["caller_from"] = script.caller_name, script.caller_from   # on the phone
    if (source == "llm" and seg.type is SegmentType.interview and _GUEST_RULES in system
            and (named := caption_names_guest(script))):
        log.info("interview slot %d: caption %r named no guest; now %r", seg.slot_id, named, script.lower_third)
    seg.headline = script.headline
    if show.id in AFTER_HOOKS:
        AFTER_HOOKS[show.id](seg, world)
    seg.cues = _cues_for(seg, script)
    _apply_to_world(seg, script, world, template=source == "template")
    seg.state = SegmentState.scripted
    log.info("scripted %s slot %d via %s: %r (%d lines)", seg.type.value, seg.slot_id, source,
             seg.headline, len(seg.lines))
    return seg


class _Made(Exception):
    """A script written in code (The Chamber's recorded vote): it skips the model's asks and checks."""
    def __init__(self, script):
        super().__init__("written in code")
        self.script = script


def _keys_hint(schema) -> str:
    """The output's keys in words. Some servers don't enforce the JSON schema, and a model
    left to guess invents its own shape ("segments" for lines), so spell it out."""
    def keys(model) -> str:
        parts = []
        for name, f in model.model_fields.items():
            item = getattr(f.annotation, "__args__", (None,))[0]
            parts.append(f"{name} (list of {{{keys(item)}}})" if isinstance(item, type) and hasattr(item, "model_fields") else name)
        return ", ".join(parts)
    return f"\nOutput: one JSON object with exactly these keys: {keys(schema)}.\n"


_LITTLE_WORDS = frozenset("about after again from into more over than that their them they this what when where "
                          "which while with your".split())


def _words(headline: str) -> set[str]:
    return {w for w in re.findall(r"[a-z']+", headline.lower()) if len(w) > 3 and w not in _LITTLE_WORDS}


def _repeated(headline: str, world: World, show: schedule.Show, seg_type: SegmentType,
              brief: str = "") -> str | None:
    """An item already on this show today that the new headline all but repeats, or None. The prompt lists
    them, and still Haiku wrote "Counting redshank on the estuary, one cold morning at a time" three times
    on one Coastwide, and the roof-survey scam with one word changed (2026-11-03).

    Links count against earlier links on the same brief only (a story time against the story times), as
    Rock Pool's pieces are links: on 2026-11-06 its five story times were the giant who built the harbour
    wall twice and "Mabel the Seal and the Quay Bell" three times. Letters and drawings keep their title."""
    links = seg_type is SegmentType.links
    # The Chamber's loop after the agenda, too (2026-11-19: the Cannery shed question and the harbour office
    # accounts twice each; Dana's link "Who Won and Lost Tonight" twice). Not its motions, which are booked, nor
    # a question on one of them ("{vote}"), which shares its headline's words and takes its turn in code: asked
    # for "a different subject", it left the fire engine vote for the Cannery plaque again (the 2026-11-21 replay). One
    # that isn't about a motion is checked: on 2026-12-17 the second engine's question was the Salting petition again.
    council_loop = (show.id == chamber.SHOW and not chamber.fixed(brief)
                    and not chamber.on_its_motion(world, headline, brief))
    # The Last Ferry and Full Time too: the letter five times, a second half that was its first half again.
    # And Morning Tide's sofa against its own chats: it lists them (_sofa_so_far), and still on 2026-12-04 it had
    # "Port Wexley Founded In 1871" at 06:14 and 06:42, the red glove and then the red mitten on Harbour Row, Biscuit
    # the bakery cat and then Dolly the hen keeping Harrow Street bakery hours.
    sofa = seg_type is SegmentType.sofa
    if not sofa and ((not remembers(show) and show.id not in LOOP_NET and not council_loop)
                     or seg_type not in _SHOW_TYPES):
        return None
    # A link with no brief against the others with none, on a show that remembers its own: Coastwide's middle links
    # have none, and nine of them aired as "The town settles into winter, one story at a time" (2026-11-21).
    if links and (brief in schedule.SAME_TITLE_BRIEFS or (not brief and show.id not in LINKS_TRAIL)):
        return None
    drop = _POEM_WORDS if brief == schedule._POEM else frozenset()
    new = _words(headline or "") - drop
    if len(new) < (1 if drop else 3):
        return None
    kinds = ({SegmentType.links.value} if links else {SegmentType.sofa.value} if sofa
             else {t.value for t in _SHOW_TYPES} - {SegmentType.links.value})
    with world.lock:
        earlier = [e["headline"] for e in world.archive if e["date"] in _its_days(world)
                   and e.get("show") == show.id and e["type"] in kinds and e.get("headline")
                   and (not links or e.get("brief") == brief)]
    likeness = (RETOLD_LIKENESS if (links and brief in schedule.RETOLD_BRIEFS) or (council_loop and not links)
                else REPEAT_LIKENESS)
    for head in reversed(earlier):
        old = _words(head) - drop
        if old and len(new & old) / len(new | old) >= likeness:
            return head
    return None


# Gully's poem titles are mostly the format: on 2026-11-28 "Gully Shares A New Harbour Poem" was taken for "Gully
# Shares A Brand New Beach Poem" (half the words alike) twice. A poem is what it is about, and the brief puts them all
# on the beach.
_POEM_WORDS = frozenset("gully gully's poem poems shares share reads read recites rhyme rhymes silly brand "
                        "beach about again once more another latest".split())


# The words in a Rock Pool title that say what kind of item it is, or where, rather than what it is about
# (_same_subject): "Hugh Tells the Legend of Nettle and the Clock" is about Nettle and a clock.
_FORMAT_WORDS = frozenset("""a an and at by for from her his in into its of on our the their to with who what
    hugh tell tells told read reads legend story stories tale time make makes making made home rock pool poppy
    gully visit visits visitor visiting bring brings meet meets show shows say says come comes little big very
    silly special friend friends new day today port wexley harbour coast beach sea town gull
    off how out all along goes job jobs work works crew member helper volunteer keeper
    street road lane hill quay market square green front station harrow saltby kessick polgrey tidewater
    greymouth""".split())
# The job guests' titles ("Fire Station Visitor Shows Off The Big Ladder", "Lifeboat Helper Shows Off Her Dry Socks")
# and where a visitor came from ("... Visits From Harrow Street Market", the pony "Harrow Street Pony Hetty") are
# format too: by them a rabbit was the pony and the lifeboat the fire station (2026-11-28). The place names
# are the town's own, and a sea bell or a lifeboat is still a subject.


def _subject_words(headline: str) -> set[str]:
    """What a title is about, by its words: possessives and plurals folded ("Nettle's" is Nettle, "Owls" an owl),
    format words left out."""
    out = set()
    for w in re.findall(r"[a-z]+(?:'[a-z]+)?", (headline or "").lower()):
        w = w.removesuffix("'s")
        if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        if len(w) > 2 and w not in _FORMAT_WORDS:
            out.add(w)
    return out


# Words in an Out and About feature's title that say what kind of outing it is, not where or who: "Kessick Bay
# Cliff Walk" and "Weekend Walk: Ferry, Cliffs And Lighthouse" are two walks, not the same one.
_OUTING_WORDS = _FORMAT_WORDS | frozenset("walk walks winter afternoon morning evening weekend best where your there "
                                          "this that".split())
OUTING_SHARED = 2               # subject words an Out and About feature shares with an earlier one to be its repeat


def _same_outing(headline: str, world: World, show: schedule.Show) -> tuple[str, list[str]] | None:
    """An Out and About feature already on today that this one goes back to, by two words of what its title is about:
    on 2026-12-17 "Painter Works Above the Old Cannery Floor" (15:03) came back as "Painter Shows Harbour Light From
    The Cannery Loft" (15:37), and the estuary birds at 15:14 and 15:34; on 12-11 the painter's loft twice; on 11-27
    Kessick Bay twice and Ruth Ferrar's paintings twice. Across the four afternoons logged, two shared words caught
    those and nothing else (one would have taken any two items "above" or at "the cannery")."""
    if show.id != outabout.SHOW:
        return None
    new = _subject_words(headline) - _OUTING_WORDS
    with world.lock:
        earlier = [e["headline"] for e in world.archive if e["date"] == world.last_date and e.get("show") == show.id
                   and e["type"] == SegmentType.feature.value and e.get("headline")]
    for head in reversed(earlier):
        if len(shared := sorted(new & (_subject_words(head) - _OUTING_WORDS))) >= OUTING_SHARED:
            return head, shared
    return None


# Not _FORMAT_WORDS for a poem: the harbour, the sea or a gull is what a poem is about, where in a story time it is
# only where. Only the little words, and how a poem is said to be read ("his own", "a new one").
_POEM_LITTLE = frozenset("a an and at by for from her his in into its of on our the their to with who what own new "
                         "first little very big my this that poppy".split())


def _poem_subject(headline: str) -> set[str]:
    out = set()
    for w in re.findall(r"[a-z]+(?:'[a-z]+)?", (headline or "").lower()):
        w = w.removesuffix("'s")
        if w in _POEM_WORDS or w in _POEM_LITTLE:
            continue
        if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        if len(w) > 2 and w not in _POEM_WORDS:
            out.add(w)
    return out


def _same_poem(headline: str, world: World, show: schedule.Show) -> tuple[str, list[str]] | None:
    """A poem of Gully's already on today that this one is again: one word of what it is about in common, or no
    subject named at all once there has been a poem (2026-12-17: "Gully Reads His Silly Beach Poem" at 16:09, 16:18,
    then "Again" and "Once More"). An empty list of words: the title names no subject."""
    new = _poem_subject(headline)
    with world.lock:
        earlier = [e["headline"] for e in world.archive if e["date"] == world.last_date and e.get("show") == show.id
                   and e.get("brief") == schedule._POEM and e.get("headline")]
    if earlier and not new:
        return earlier[-1], []
    for head in reversed(earlier):
        if shared := sorted(new & _poem_subject(head)):
            return head, shared
    return None


def _same_subject(headline: str, world: World, show: schedule.Show, brief: str,
                  seg_type: SegmentType | None = None) -> tuple[str, list[str]] | None:
    """An item on this brief already on the show today that shares a subject with this one: (its headline, the
    words), or None. For the briefs whose item has one subject (schedule.SUBJECT_BRIEFS): Rock Pool's story time,
    animal visitor and make. One word is enough there, where `_repeated` wants half of them: on 2026-11-27 "Nettle
    the Gull and the Town Hall Clock" came back as "Hugh Tells the Legend of Nettle and the Clock" (two words of
    eight), and the tortoise as "Dumpling the Hundred-Year Tortoise Visits Rock Pool"."""
    if seg_type is SegmentType.feature and show.id == outabout.SHOW:
        return _same_outing(headline, world, show)
    if brief == schedule._POEM:
        return _same_poem(headline, world, show)
    if show.id == chamber.SHOW and seg_type is SegmentType.interview:
        return chamber.same_business(world, headline, brief)
    if brief not in schedule.SUBJECT_BRIEFS:
        return None
    new = _subject_words(headline)
    with world.lock:
        earlier = [e["headline"] for e in world.archive if e["date"] == world.last_date and e.get("show") == show.id
                   and e.get("brief") == brief and e.get("headline")]
    for head in reversed(earlier):
        if shared := sorted(new & _subject_words(head)):
            return head, shared
    return None


LOOP_NET = ("late", "sport")    # shows with a wrapping order and no ON ... ALREADY TODAY list of their own
REPEAT_LIKENESS = 0.5           # headline words in common (of both together) that make an item a repeat
# How many times a repeat is sent back. Once was not enough: on 2026-11-28 the retry came back the same again on
# Rock Pool (a paper bird, then a paper plate; a sock boat, then a rocket after a rocket) and on Out and About (the
# chips vox pop), as nothing looked at it. The second retry is taken as it comes.
REPEAT_ASKS = 2
# A story told again: "Biscuit the dog outwits the harbour smugglers" and "... outwits smugglers with the Town Hall
# clock" share 3 of 7 words (2026-11-13). Not for every item: Gully's poems all share "Gully reads ... poem".
RETOLD_LIKENESS = 0.4

# The rolling news stayed on one story: on the morning of 2026-11-06, 27 news items in a row on the Salting
# choir's programmes, and that afternoon four of the first five on a coffee stall, though the prompt listed
# the headlines as "do NOT repeat". A story may have a bulletin and its report, then the next item is another.
# On 2026-11-07 "Frost Keeps Harrow Street Busy as Remembrance Nears" still took every other item for twenty
# minutes: 2 of 3 let a story alternate, and items that left thread_id null went unseen (_story_of).
# On 2026-11-08 "Remembrance wreath laid on the harbour water" aired eleven times from 09:00 to 09:26: once the
# desk closed its thread (t507), the items filed under new threads (t508, t512) and under two others' (Tessa's
# row, Arthur's bench), so no one thread had 2 of 4. A story is now known by its headline too.
NEWS_STORY_TYPES = (SegmentType.bulletin, SegmentType.field_report, SegmentType.interview)
# On the 2026-12-06 night 2 of 4 still let the anchor tell a story twice with one item between: a bulletin, Miles's
# report, a bulletin on it again (22 times over the last nights' archive), or a bulletin either side of the sport
# ("Lifeboat Ramp Greased Ahead Of Winter Launches", 22:56 and 22:58), as the sport wasn't counted. Now an ordinary
# story is told once in a while: its bulletin and Miles's report straight after it (a package) are fine, and then it
# rests. The sport's slot counts as an item between.
SAME_STORY_WINDOW = 8           # of the news's last this many items (its sport included),
SAME_STORY_MAX = 2              # a story with this many gets no next one;
SAME_STORY_GAP = 3              # and none within this many items of its last, but a report or interview straight
                                # after its bulletin (the package)
# A story that broke as breaking news leads as long as it likes for BREAKING_LEAD_S, and for the rest of the day it
# broke (big_story's "broke today") may come back with one item between, so long as it comes as another kind of item
# (the anchor, then Miles, then a guest) inside SAME_STORY_GAP, up to BROKE_TODAY_MAX of the last BROKE_TODAY_WINDOW. That's how a big
# ongoing event fills a rolling news hour, where an ordinary story told the same way twice is a repeat (the user,
# 2026-12-07). So is the council's business the night it sat (a motion voted tonight, or a news item chamber.voted_story
# knows for the council's): on the 3 December replay 15 of the 25 items this rest asked away were its votes. Not a story
# at its peak: the darts score and a bandstand session were the two on 2026-12-07.
BROKE_TODAY_WINDOW = 6
BROKE_TODAY_MAX = 3
# Morning Tide tells a story once in its last several: on 2026-11-23 Miles reported the fire station at 06:09 and the
# bulletin told it again at 06:27, nearly word for word, and the lifeboat at 06:30 and 06:33. (window, most, gap): a
# gap of 0 is the plain count, of story items only.
SAME_STORY_SHOWS = {"news": (SAME_STORY_WINDOW, SAME_STORY_MAX, SAME_STORY_GAP), "breakfast": (8, 1, 0)}

# The weather as news. On the 2026-11-29 night frost led 26 of the 23:00 news's 30 bulletins and 11 of its 17 reports
# ("Frost Settles On Port Wexley Harbour", "... Again", "Frost Back On The Seafront Tonight"), and in early November
# "Ice keeps the Saltby ferry in harbour" ran about twenty times. Frost headlines share only "frost", so the same-
# story check saw each as new, each opened its own thread, and the checks by thread let them all through. Items
# filed under other stories (the sail, the darts cup) led on the frost too. The weather is now one subject: a few of
# the news's last items may lead on it, then it rests. The words are the weather's own: cold tea, a cold swim, a
# rain gauge or the sun on a rope are not (checked over 6,287 headlines in the call logs, 2026-12-01).
WEATHER_WORDS = re.compile(
    r"\b(?:frost(?:s|y|ed|ier|iest|ing|bitten)?|frozen|freez(?:e|es|ing)|ice(?!\s+creams?\b)|icy|thaw(?:s|ed|ing)?"
    r"|snow(?:s|y|ed|ing|fall)?|sleet|hail|fog|foggy|mist|misty|drizzle|showers?|rain(?:s|y|ing|fall)?(?!\s+gauge)"
    r"|sunny|sunshine|chill(?:s|y)?|forecasts?|clear(?:s|ing)?\s+skies|skies\s+clear\w*"
    r"|cold\s+(?:snap|spell|front|nights?|settles|holds|lingers|returns)|(?:as|in|through)\s+the\s+cold)\b", re.I)
# Storms, gales and floods are news, not the weather's turn, and never rested; when one has broken, the weather may lead.
STORM_WORDS = re.compile(r"\b(?:storms?|gales?|gusts?|flood(?:s|ed|ing)?|high\s+winds?)\b", re.I)
WEATHER_SHOWS = ("news", "breakfast", "overnight")
WEATHER_WINDOW = 10             # of the news's last this many story items,
WEATHER_MAX = 2                 # this many on the weather rest it


def weather_led(headline: str | None) -> bool:
    """Does a headline lead on the weather, in any of its stories (frost, ice, fog, a forecast, a cold snap)?"""
    return bool(WEATHER_WORDS.search(headline or ""))


def _weather_had_its_turn(world: World, show: schedule.Show, now: float,
                          thread_id: str | None = None) -> tuple[int, str] | None:
    """How many of the news's last WEATHER_WINDOW story items today led on the weather, and the latest's headline,
    once that is WEATHER_MAX or more; else None. A story that broke within BREAKING_LEAD_S leads as long as it likes:
    the item's own (a boat aground in the fog), and while weather itself has broken (a storm), any item, as the prompt
    is told before there is a thread to go by."""
    if show.id not in WEATHER_SHOWS:
        return None
    with world.lock:
        broke = [t for t in world.threads if t.breaking_ts and 0 <= now - t.breaking_ts < BREAKING_LEAD_S]
    if any(t.id == thread_id or weather_led(t.title) or STORM_WORDS.search(t.title) for t in broke):
        return None
    kinds = {k.value for k in NEWS_STORY_TYPES}
    with world.lock:
        last = [e.get("headline") or "" for e in world.archive
                if e["date"] == world.last_date and e.get("show") == show.id and e["type"] in kinds][-WEATHER_WINDOW:]
    wet = [h for h in last if weather_led(h)]
    return (len(wet), wet[-1]) if len(wet) >= WEATHER_MAX else None


# A result as the news. On Saturday 2026-12-05 "Tides beat Stannock three nil" led about 25 of the news's bulletins
# from 21:13 to 23:53, one every lap: a bulletin has no story of its own, the briefing's sport line says "(today)",
# and at one in each lap of about four items the same-story check (2 of 4) never tripped. Told not to repeat the
# headline, the writer made it "Tides Win Three Nil and <the story asked for>", filed under that story. A result is
# now one subject, like the weather: a couple of the news's last items may lead on it, then it rests (the sport has
# its own slot). A club named with a result word: not "Big Spring Tides" nor a fixture ahead (checked over 8,490
# headlines in the call logs, 2026-12-06: 155 results, none of them the sea's tides nor the stadium's shows).
# The clubs by their capitals ("neap tides" are the sea's) and the ground's name only with the club's ("the Tidewater"
# is the stadium, where comedians play).
_CLUB = r"(?-i:Tides|Tidewater\s+(?:Town|FC)|Wreckers|Port\s+Wexley\s+RFC)"
_RESULT = (r"(?:beat(?:s|en)?|win(?:s|ning)?|won|los(?:e|es|t|ing)|draw(?:s|n)?|drew|nil|falls?\s+short|fell\s+short"
           r"|defeat\w*|victor\w*|thrash\w*|routs?|routed|triumph\w*|clean\s+sheets?|\d+\s*[-–]\s*\d+|score\w*|goals?"
           r"|tries|hat[- ]trick)")
RESULT_WORDS = re.compile(rf"\b{_CLUB}\b.*\b{_RESULT}\b|\b{_RESULT}\b.*\b{_CLUB}\b", re.I)
RESULT_SHOWS = ("news", "breakfast")
RESULT_WINDOW = 20              # of the news's last this many story items (and its sport),
RESULT_MAX = 2                  # this many on a result rest it;
RESULT_GAP = 3                  # and none leads on one within this many items of another, or of the sport's slot
# Stacked, Sunday 2026-12-06: with 2 of 20 allowed, two bulletins led on "Tides Beat Stannock Three Nil At Home" with a
# report between them and the sport's own slot came straight after, the result three times in two minutes (21:10 to
# 21:13); at 21:47 a bulletin on it, the sport, and a bulletin on it again. The sport's slot didn't count (not a story
# item), and nothing kept results apart. The news's order puts the sport straight after a bulletin (schedule.SHOWS).


def result_led(headline: str | None) -> bool:
    """Does a headline lead on a match result (the Tides' or the Wreckers'), in any of its stories?"""
    return bool(RESULT_WORDS.search(headline or ""))


def _sport_ahead(show: schedule.Show, pos: int | None) -> bool:
    """Does the programme's own sport slot come within RESULT_GAP story items after the item at `pos` in its order?
    None (a closing or pinned item) has no place in the order to look on from."""
    if pos is None:
        return False
    stories = 0
    for p in range(pos + 1, pos + 1 + 4 * RESULT_GAP):
        kind = show.item(p).type
        if kind is SegmentType.sport:
            return True
        stories += kind in NEWS_STORY_TYPES
        if stories >= RESULT_GAP:
            return False
    return False


def _result_had_its_turn(world: World, show: schedule.Show, seg: Segment | None = None,
                         leading: bool = False) -> tuple[str, str] | None:
    """Why a news story item shouldn't lead on a match result now, and the latest headline that did; None when it may.
    Counted over the programme's story items today and its sport slots, in the order written (one writer thread, so
    the order they air in): RESULT_MAX of the last RESULT_WINDOW; one of the last RESULT_GAP; or the sport's slot
    coming within RESULT_GAP items after this one (`seg`'s place in the order), once a result is in the window or when
    the item in hand (`leading`) leads on one."""
    if show.id not in RESULT_SHOWS:
        return None
    kinds = {k.value for k in NEWS_STORY_TYPES} | {SegmentType.sport.value}
    with world.lock:
        last = [e.get("headline") or "" for e in world.archive
                if e["date"] == world.last_date and e.get("show") == show.id and e["type"] in kinds][-RESULT_WINDOW:]
    won = [h for h in last if result_led(h)]
    latest = won[-1] if won else ""
    if len(won) >= RESULT_MAX:
        return f"the programme has led on a match result in {len(won)} of its last {RESULT_WINDOW} items already", latest
    if any(result_led(h) for h in last[-RESULT_GAP:]):
        return "the programme led on a match result only a moment ago", latest
    if (won or leading) and seg is not None and _sport_ahead(show, seg.work.get("order_pos")):
        return "the sport's own slot comes in a moment, with the result", latest
    return None


def _result_rested(why: str, last: str) -> str:
    told = f" (the latest: \"{last}\")" if last else ""
    return (f"\n\nNOT THE SPORT: {why}{told}, and the sport has its own slot. Lead on another open story from the "
            "briefing, with no Tides or Wreckers result in the headline or at the top of the item: not the result "
            "with another story added on (\"Tides Win and ...\"), either.")


# A guest's part two that was part one again: Eileen Dray's second Last Ferry part (2026-11-29, 22:34) said 11 of
# part one's 12 lines over, though its prompt gave part one "for continuity" and said not to ask them again.
# `asked` keeps each of part one's lines to 220 characters, so the lines are compared at that length.
COPIED_LINES = 3                # part one's lines in part two before it is asked for again
COPIED_LIKENESS = 0.85


def copied_lines(script, asked: str) -> int:
    """How many of a script's lines are lines of part one (`asked`, "  speaker: text" a line) all but word for word."""
    old = [l.split(": ", 1)[1] for l in asked.splitlines() if ": " in l]
    if not old:
        return 0
    n = 0
    for line in getattr(script, "lines", []):
        text = (getattr(line, "text", "") or "")[:220]
        if len(text) >= 20 and any(SequenceMatcher(None, text, o).ratio() >= COPIED_LIKENESS for o in old):
            n += 1
    return n


# The programme's working words said on air: "This is a links piece, so here's the sea and the sky" (The Last Ferry,
# 2026-11-29), "Lower third to follow", "that's your lot for this item". About one script in 600 in the cache.
PRODUCTION_WORDS = re.compile(r"\blinks? piece\b|(?:^|[.!?]\s+)lower third\b|\b(?:for|in) this item\b|"
                              r"\bthis item is\b|\bthis segment\b|\bword budget\b|\bthread_id\b", re.I)


def production_words(script) -> list[str]:
    """The lines of a script that say the programme's working words aloud, each cut to its first 80 characters."""
    return [t[:80] for l in getattr(script, "lines", []) if PRODUCTION_WORDS.search(t := getattr(l, "text", "") or "")]


def _weather_rested(n: int, last: str) -> str:
    return (f"\n\nNOT THE WEATHER: the news has led on it in {n} of its last {WEATHER_WINDOW} items already, the "
            f"latest \"{last}\", and the forecast has its own slot. Lead on another open story from the briefing, "
            "with no frost, ice, fog, cold or forecast in the headline, and none in the item: not a weather item "
            "under a new headline, either.")


def _story_of(script, world: World) -> str | None:
    """The thread an item will file under: its own thread_id, or else the open story its headline
    matches, as _apply_to_world will decide after it is checked."""
    tid = getattr(script, "thread_id", None)
    if tid and world.thread(tid):
        return tid
    same = world.same_story(getattr(script, "headline", "") or "")
    return same[0].id if same else None


def _story_to_rest(script, world: World, guests: bool = True) -> str | None:
    """_story_of for the rest checks: or else the pooled story it is a copy of, where it would open a thread, revive
    a faded one or file under a fresh one, the ways a resting story came back in the 2026-12-11 short replay
    (World.resting_copy). By its headline or that thread's title: t969's revived "Fire Station Campaign Gathers
    Signatures" told the resting second engine, whatever the headline filed under it. Fresh: opened today or
    yesterday (a copy outlives the night), or back from faded within COPY_REVIVED_S, since a revived thread looks
    established (t969 was 20 days old) and its next items (s55, s72) would walk past."""
    tid = _story_of(script, world)
    t = world.thread(tid)
    if t and (world.waiting(t) or (t.phase != "faded" and not _fresh(t, world))):
        return tid
    for text in (getattr(script, "headline", "") or "", t.title if t else ""):
        if text and (copy := world.resting_copy(text)) and copy.id != tid:
            return copy.id
    if guests and (back := _guest_resting_story(script, world, t)) and back.id != tid:
        return back.id
    return tid


def _guest_resting_story(script, world: World, t) -> Thread | None:
    """The pooled story a guest brings back with them: one whose people they are on, sharing two words of its
    title with the headline (or the fresh thread's title; one is too few: "station" ties the fire station's officer to
    the engine whatever she talks about). On 2026-12-14 every resting story back on the news under a new
    thread came in by an interview, straight after "has been on before; asking again with what they said": Bea
    Kowalczyk's "Station Officer Says Second Engine Needed Before Winter" beside the resting t1020, "Fire Station
    Makes Its Case for a Second Engine" (two words, too few for resting_copy), Oliver Fenwick-Hale's harbour wall
    money (t847), Marjorie Pell's cannery history (t1027); about 12 items until the editors merged them. Steering
    only, as a wrong tie costs one ask: never for filing, nor the desk's seeds (World.resting_copy is theirs)."""
    guest = world.person_by_name(getattr(script, "guest_name", None))
    if guest is None:
        return None
    words = _story_words(getattr(script, "headline", "") or "") | (_story_words(t.title) if t else set())
    best = None
    for pooled in world.waiting_threads():
        shared = words & _story_words(pooled.title)
        if guest.id in pooled.people and len(shared) >= GUEST_COPY_WORDS and (best is None or len(shared) > best[1]):
            best = (pooled, len(shared))
    return best[0] if best else None


COPY_REVIVED_S = 3 * 86400
GUEST_COPY_WORDS = 2              # _guest_resting_story


def _fresh(t, world: World) -> bool:
    """Opened today or yesterday, or brought back from faded lately (faded_ts stays set when it revives)."""
    yesterday = (date.fromisoformat(world.last_date) - timedelta(days=1)).isoformat()
    return t.opened >= yesterday or bool(t.faded_ts and 0 <= schedule.now() - t.faded_ts < COPY_REVIVED_S)


def _same_story_again(thread_id: str | None, world: World, show: schedule.Show, seg_type: SegmentType,
                      now: float, headline: str = "") -> str | None:
    """The story, if a `seg_type` item on it now would be told too soon, or None: its thread id, or the earlier
    headline where only the headlines tie them. An earlier item is the same story by its thread or by its headline's
    words, whatever thread it filed under. On the news (a show with a gap) an ordinary story rests with
    SAME_STORY_MAX of its last SAME_STORY_WINDOW items, or one within SAME_STORY_GAP of them, bar the report or
    interview straight after its bulletin; a story that broke within BREAKING_LEAD_S leads as long as it likes, and
    that broke today, or the council's business the night it sat, comes back more often (BROKE_TODAY_*). Elsewhere, with `most` of the last `window` story items."""
    if show.id not in SAME_STORY_SHOWS or seg_type not in NEWS_STORY_TYPES or not (thread_id or headline):
        return None
    # A story waiting in the pool for a later day rests on the news until then. On 2026-12-11 t1020, the fire
    # station's second engine, went to the pool until Saturday at 07:32 and still led 14 bulletins that day, its
    # headlines filing under it (3 mentions to 32). The deep-dive shows (the phone-in) still take it.
    if thread_id and (t := world.thread(thread_id)) and world.waiting(t) and not (
            t.breaking_ts and 0 <= now - t.breaking_ts < BREAKING_LEAD_S):
        return thread_id
    window, most, gap = SAME_STORY_SHOWS[show.id]
    kinds = {k.value for k in NEWS_STORY_TYPES} | ({SegmentType.sport.value} if gap else set())
    with world.lock:
        last = [(e.get("thread_id"), e.get("headline") or "", e["type"]) for e in world.archive
                if e["date"] == world.last_date and e.get("show") == show.id and e["type"] in kinds][-window:]
    hits = [i for i, (tid, head, _) in enumerate(last)
            if (thread_id and tid == thread_id) or (headline and same_story_words(headline, head))]
    same = [last[i][:2] for i in hits]
    big = False
    voted = {m.get("thread_id") for m in (chamber.tonight(world) or {}).get("motions", [])} if gap else set()
    for tid in {thread_id, *(tid for tid, _ in same)} - {None}:
        t = world.thread(tid)
        if t and t.breaking_ts and 0 <= now - t.breaking_ts < BREAKING_LEAD_S:
            return None
        big = big or bool(t and ((t.breaking and t.breaking == world.last_date) or tid in voted))
    if gap and hits and not big and headline:
        big = chamber.voted_story(world, headline, now) is not None
    if not hits:
        return None
    if gap:
        n, latest = len(last), hits[-1]
        package = (latest == n - 1 and last[latest][2] == SegmentType.bulletin.value
                   and seg_type in (SegmentType.field_report, SegmentType.interview))
        if big:
            # back within an ordinary story's rest only as another kind of item, and never straight after
            if not (sum(i >= n - BROKE_TODAY_WINDOW for i in hits) >= BROKE_TODAY_MAX
                    or (latest >= n - gap and last[latest][2] == seg_type.value) or (latest == n - 1 and not package)):
                return None
        elif len(hits) < most and (latest < n - gap or (package and len(hits) == 1)):
            return None
    elif len(same) < most:
        return None
    # Its thread only if an earlier item shares it: a wreath item filed under the ferry's thread must not
    # have the writer steer clear of the ferry
    return thread_id if thread_id and any(tid == thread_id for tid, _ in same) else same[-1][1]


def _resting_stories(world: World, show: schedule.Show, seg_type: SegmentType, now: float) -> list[str]:
    """Every story the programme has only just covered, as _same_story_again judges each of its last items, said
    for the writer: '[t847] ("its latest headline")', or the headline alone where an item has no thread. Told only
    the story it had come back to, Morning Tide's writer went to the other one it had just covered: on 2026-12-04
    from 06:03 to 06:45 every bulletin came back first on the Quay Steps lamps or the harbour wall letter, and
    told NOT one, gave the other (the letter five times in 25 minutes, 643 to 678)."""
    if show.id not in SAME_STORY_SHOWS or seg_type not in NEWS_STORY_TYPES:
        return []
    window = SAME_STORY_SHOWS[show.id][0]
    kinds = {k.value for k in NEWS_STORY_TYPES}
    with world.lock:
        last = [(e.get("thread_id"), e.get("headline") or "") for e in world.archive
                if e["date"] == world.last_date and e.get("show") == show.id and e["type"] in kinds][-window:]
    told: dict[str, str] = {}                 # the story -> its latest headline in the window
    for tid, head in last:
        if not (story := _same_story_again(tid, world, show, seg_type, now, head)):
            continue
        if not world.thread(story) and any(same_story_words(story, h) for h in told.values()):
            continue                          # a headline-only tie to a story already listed
        told.pop(story, None)
        told[story] = head
    return [f"[{s}] (\"{h}\")" if world.thread(s) else f"\"{h}\"" for s, h in told.items()]


def _stories_resting(stories: list[str], title: str) -> str:
    return (f"\n\nJUST COVERED ON {title} (leave these stories for now; they can come back later):\n"
            + "\n".join(f"  - {s}" for s in stories)
            + "\nCover another open story from the briefing, on another subject, with its own thread_id (or a new "
            "one with thread_id null).")

NEWS_SHOWS = ("news", "overnight")


def _auction_on_news(world: World, show: schedule.Show) -> str | None:
    """For the news: the headline of its item on the latest auction, once it has had one. The auction is
    news once; after that the news's briefing goes without it, and a writer who leads on it anyway is asked
    again. On the 2026-11-03 night 76 of 363 news items were the auction, the overnight news nearly all
    of it: "Ten boats in and fifteen thousand pounds on the quay" seven times."""
    if show.id not in NEWS_SHOWS:
        return None
    a = quay.latest(datetime.fromtimestamp(schedule.now()))
    if not a:
        return None
    since = a.day.isoformat()
    with world.lock:
        return next((e["headline"] for e in reversed(world.archive) if e.get("show") in NEWS_SHOWS
                     and e.get("date", "") >= since and quay.about_the_auction(e.get("headline"))), None)


_TITLES = {"councillor", "cllr", "chief", "inspector", "superintendent", "sergeant", "constable", "mayor", "dr",
           "doctor", "mr", "mrs", "ms", "miss", "captain", "reverend", "rev", "father", "sir", "lady", "professor"}


def same_person(a: str | None, b: str | None) -> bool:
    """Are two names the same person, give or take a title? The Inquiry's guest, Raymond Doyle, came back for a
    film at the end of the replay of 2026-11-22 as "Chief Inspector Raymond Doyle", and an exact match let him."""
    ta, tb = ({w.strip(".,").lower() for w in (x or "").split()} - _TITLES for x in (a, b))
    return bool(ta) and bool(tb) and (ta <= tb or tb <= ta) and len(ta & tb) >= min(2, len(ta), len(tb))


def _rebooked(script, world: World, taken: str | None = None, show: str = "") -> str | None:
    """The guest's name if they were just on, have been on `show` already today, or are `taken` (booked
    for another part of the show). (Vox-pop passers-by may recur, and a presenter may be a guest: Gordon
    runs the ghost tours. They appear as themselves.)"""
    name = getattr(script, "guest_name", None)
    if not name or not any(l.speaker == "guest" for l in script.lines):
        return None
    been = {g.lower() for g in [*_recent_guests, *world.guests_today(show)]}
    return name if name.lower() in been - {""} or same_person(name, taken) else None


def _remembered(script, world: World, skip: set) -> Person | None:
    """The booked guest, if they have been on before and said something we kept, unless they are
    in `skip` (the offered return visit, the guest staying on the couch)."""
    name = getattr(script, "guest_name", None)
    if not name or not any(l.speaker == "guest" for l in script.lines):
        return None
    if name.strip().lower() in {s.strip().lower() for s in skip if s}:
        return None
    p = world.person_by_name(name)
    return p if p is not None and p.memories else None


def _remembered_note(p: Person, world: World | None = None) -> tuple[str, dict | None]:
    """What a returning guest said before, and their loose end if one is still waiting."""
    said = "; ".join(f"{m['said']} ({m['show']}, {datetime.fromisoformat(m['date']):%A %d %B})"
                     for m in p.memories[-2:])
    end = next((e for e in reversed(p.loose_ends) if 0 <= schedule.now() - e["ts"] < RETURN_EXPIRE_S), None)
    note = (f"{p.name} has been on before; what they said then is on record: {said}. Keep to it (no "
            "contradicting it), welcome them back, no long reintroduction."
            + (f" Something left to ask them last time: {end['ask']}.{_not_settled(end['ask'], world, end.get('date', ''))} Pick it up if "
               "it suits this item." if end else ""))
    return note, end


def _just_their_name(line, script) -> bool:
    """A guest line that is only its own speaker's name: the name field written into the text ("Lowenna Chenoweth",
    spoken as a line, twice on The Kettle's On, 2026-11-14 and 11-16). Not a caller giving theirs when asked."""
    name = (getattr(line, "guest_name", None) or "").strip()
    return (line.speaker == "guest" and bool(name) and line.text.strip().rstrip(".").strip().lower() == name.lower()
            and name.lower() != (getattr(script, "caller_name", "") or "").strip().lower())


def _addressed(text: str, names: list[str]) -> str | None:
    """Which of `names` (first names) a line speaks to last: "That's fair, Harold. Nora, you've heard
    plenty of that" is to Nora. A name followed by a comma, full stop, question or exclamation mark."""
    at = {m.start(): n for n in names if n for m in re.finditer(rf"\b{re.escape(n)}\b(?=\s*[,.?!])", text)}
    return at[max(at)] if at else None


def _guest_of(line, script, stayed: str | None = None, studio: str | None = None,
              before=None) -> str | None:
    """The guest's name for a guest line: on the line (vox pops) or on the script (interviews).
    On the late couch a line is the guest who `stayed` on, or else the new guest. On a call it is
    the `studio` guest if it names them, and otherwise the caller, unless the line is plainly the
    studio guest's: Jonah has just turned to them, or it speaks to the caller by name. On 2026-11-07
    four calls in fourteen left the studio guest's answer unnamed, and the caller said it ("Walter, the
    costing exists", in Walter's own voice)."""
    if line.speaker != "guest":
        return None
    name = getattr(line, "guest_name", None)
    if isinstance(script, CallScript):
        said, caller = (name or "").strip().lower().split(), script.caller_name.strip().lower().split()
        if not said or not studio or said == caller or said[-1] == caller[-1]:
            if studio and caller:
                names = [studio.split()[0], script.caller_name.split()[0]]
                # "Walter, the costing exists" or "Absolutely, Claire.", not "Hiya, Jonah. It's Claire, ..."
                opens = re.match(rf"(?:\w+,\s+)?{re.escape(names[1])}\b\s*[,.?!]", line.text.strip())
                # Only when the script names the studio guest nowhere: where it names them elsewhere, an
                # unnamed line after "Ivy, that's yours" was the caller chipping in (2026-11-06, twice).
                unnamed = not any(l.speaker == "guest" and (l.guest_name or "").strip() for l in script.lines)
                to = (_addressed(before.text, names)
                      if unnamed and before is not None and before.speaker != "guest" else None)
                own = re.search(rf"\b{re.escape(names[0])}\b", line.text)    # "Ivy's a good harbourmaster": a caller
                # Spoken to the caller anywhere in the line ("A moss killer in the spring, Jean, not now", "And Wendy,
                # don't leave the greenhouse shut"): nobody speaks to themselves (rehearsal, 2026-11-16). Not the
                # caller giving their own name ("It's Wendy, ringing from Tregenna Hill").
                intro = re.search(rf"(?:it's|it is|i'm|i am|this is|name's|name is|called)\s+{re.escape(names[1])}\b",
                                  line.text, re.IGNORECASE)
                to_caller = not intro and bool(re.search(rf"\b{re.escape(names[1])}\b(?=\s*[,.?!])", line.text))
                if not own and (opens or to == names[0] or to_caller):
                    return studio
            return script.caller_name
        guest = studio.lower().split()
        # The full name, the surname, or the first name alone ("Ivy"): Jonah's on first-name terms.
        if not (said == guest or said[-1] == guest[-1] or said == guest[:1]):
            return script.caller_name
        # Named for the studio guest but thanking or greeting them by name: "Thanks, Sam. That's a relief" was the
        # caller's goodbye, and The Kettle's On's vet would have thanked himself (2026-11-14). Only with the thanks or
        # the greeting: a bare "Lowenna, the bay tree is a Mediterranean plant..." was her own answer with her name
        # put in front (rehearsal, 2026-11-16), as was "Tam, you've heard the worry" (2026-11-08).
        if re.match(rf"(?:thanks|thank you|cheers|ta|hello|hi|hiya)\W+{re.escape(studio.split()[0])}\s*[,.?!]",
                    line.text.strip(), re.IGNORECASE):
            return script.caller_name
        return studio
    if stayed:
        return stayed if (name or "").strip().lower() == stayed.lower() else script.guest_name
    return name or getattr(script, "guest_name", None)


def _cues_for(seg: Segment, script) -> list[VisualCue]:
    cues: list[VisualCue] = [VisualCue(at_s=0, kind="ticker", payload={"text": script.headline})]
    if isinstance(script, (FieldReportScript, FeatureScript, VoxPopScript)):
        seg.work["said_at"] = script.location           # where the reporter says they are: the locator's first word
    if isinstance(script, WeatherScript):
        cues.append(VisualCue(at_s=0, kind="map_state", payload={"state": script.map_state, "temp_c": script.temp_c}))
        cues.append(VisualCue(at_s=0, kind="lower_third", payload={"title": "Weather", "subtitle": script.headline}))
    elif isinstance(script, BulletinScript):
        cues.append(VisualCue(at_s=0, kind="lower_third", payload={"title": script.headline, "subtitle": script.lower_third}))
    elif isinstance(script, FieldReportScript):
        cues.append(VisualCue(at_s=0, kind="backdrop", payload={"backdrop": script.backdrop}))
        cues.append(VisualCue(at_s=0, kind="lower_third",
                              payload={"title": script.lower_third, "subtitle": f"Live from {script.location}"}))
    elif isinstance(script, (InterviewScript, CallScript)):
        cues.append(VisualCue(at_s=0, kind="lower_third", payload={"title": script.headline, "subtitle": script.lower_third}))
    elif isinstance(script, ReviewScript):
        cues.append(VisualCue(at_s=0, kind="backdrop", payload={"backdrop": script.backdrop}))
        cues.append(VisualCue(at_s=0, kind="lower_third",
                              payload={"title": script.lower_third, "subtitle": f"Out and About: {script.where}"}))
    elif isinstance(script, FeatureScript):
        cues.append(VisualCue(at_s=0, kind="backdrop", payload={"backdrop": script.backdrop}))
        cues.append(VisualCue(at_s=0, kind="lower_third",
                              payload={"title": script.lower_third, "subtitle": f"Report from {script.location}"}))
    elif isinstance(script, VoxPopScript):
        cues.append(VisualCue(at_s=0, kind="backdrop", payload={"backdrop": script.backdrop}))
        cues.append(VisualCue(at_s=0, kind="lower_third", payload={"title": script.question, "subtitle": f"Vox pop: {script.location}"}))
    return cues


# Segments that may open a new story thread; the rest only follow existing ones up.
THREAD_OPENERS = (SegmentType.bulletin, SegmentType.field_report, SegmentType.interview, SegmentType.feature,
                  SegmentType.breaking)
_recent_guests: deque[str] = deque(maxlen=8)


def _apply_to_world(seg: Segment, script, world: World, *, template: bool = False) -> None:
    if seg.show in FICTION_SHOWS:             # the model's script or the stand-in alike
        seg.thread_id = None
        world.record_aired(seg.type.value, script.headline, None, "", content_hash=seg.content_hash, show=seg.show,
                           brief=seg.brief, aired=False, fiction=True)
        return
    # The headlines are Channel 7's news ("Recent headlines (do NOT repeat these)" in every writer's briefing, and the
    # editor's), kept in the world both channels share: a Wits round or a Kettle's On call would push a story out.
    if channel.CURRENT is channel.SEVEN:
        world.record_headline(script.headline)
    if isinstance(script, WeatherScript):
        world.record_weather(script.map_state, script.temp_c, script.headline)
    elif isinstance(script, CallScript):
        # A caller's view is not news: the call files under today's question without moving its story,
        # and never opens one (the 2026-10-27 lesson, when every chat-show guest became a thread).
        seg.thread_id = script.thread_id if world.thread(script.thread_id) else None
    elif template and seg.type is not SegmentType.breaking:
        # A canned script is the same story every time: it may follow up the thread it
        # already has, but never opens one (NEWSROOM_LLM=off once opened five cannery
        # slipways in 72 seconds). Breaking news still does; its tip is real.
        same = next((t for t in world.open_threads() if t.title == script.headline[:80]), None)
        if same:
            seg.thread_id = world.update_thread(same.id, script.headline, None)
        # A council motion whose debate fell to the stock script was still voted on: its story takes the
        # result, or the desk would leave it alone until midnight.
        n = seg.work.get("motion") if seg.show == chamber.SHOW else None
        if n is not None and (tid := chamber.settle(world, n)):
            seg.thread_id = world.update_thread(tid, script.headline, chamber.status_of(world, n))
    else:
        # A council motion files under its own story with the vote as booked, whatever the model set.
        motion = seg.work.get("motion") if seg.show == chamber.SHOW else None
        booked = (chamber.tonight(world) or {}).get("motions", [])[motion:motion + 1] if motion is not None else []
        if booked and not booked[0].get("applied"):
            script.thread_id, script.thread_status = booked[0]["thread_id"], chamber.status_of(world, motion)
        # Breaking news always opens its own thread, even when the model names a related one
        # (an aground boat is not a follow-up of the lifeboat's old logbooks).
        tid = None if seg.type is SegmentType.breaking else seg.work.get("scene") or getattr(script, "thread_id", None)
        status = getattr(script, "thread_status", None)
        # A debate's first half moves no story (the vote, in its second half, does) and is kept for that half.
        if seg.show == chamber.SHOW and (half := chamber.opens_in(seg.brief)) is not None:
            tid = status = None
            chamber.keep_first_half(world, half, seg.lines)
        known = {t.id for t in world.threads}
        # The light shows follow stories up but never open one: on 2026-10-27 every Last Ferry and
        # Coastwide guest became a news story (Priya Anand's cat, Sadie Quill's rabbit), 44 of the
        # 108 open threads. What a guest talks about goes into their memory instead.
        # The auction is background: it never opens a story of its own (quay.about_the_auction). Nor does
        # the council's other business: only its motions move stories, and those have one already.
        opens = seg.type is SegmentType.breaking or (
            seg.type in THREAD_OPENERS and not schedule.get(seg.show).light
            and not quay.about_the_auction(script.headline) and seg.show != chamber.SHOW)
        if tid not in known and opens and seg.type is not SegmentType.breaking:
            # Not a new story if an open (or faded) thread already has its headline: on 2026-10-27
            # the fire station's case for a second engine ran as twelve threads. The night after a sitting, a vote
            # goes to its motion's story first, by the motion's own words (chamber.voted_story).
            same = world.same_story(script.headline)
            if voted := chamber.voted_story(world, script.headline, seg.nominal_start_ts or schedule.now()):
                if voted[0]:
                    tid = voted[0]
                    log.info("%s slot %d: %r is tonight's council vote on thread %s (%s)", seg.type.value,
                             seg.slot_id, script.headline[:60], tid, ", ".join(voted[1]))
                else:
                    opens = False
                    log.info("%s slot %d: %r recaps the council's votes; it opens no story", seg.type.value,
                             seg.slot_id, script.headline[:60])
            elif same:
                tid = same[0].id
                log.info("%s slot %d: %r continues thread %s (shared %s)", seg.type.value, seg.slot_id,
                         script.headline[:60], tid, ", ".join(sorted(same[1])))
            elif (seg.show == phonein.SHOW and (topic := world.thread((phonein.today(world) or {}).get("thread_id")))
                    and same_story_words(script.headline, topic.title, least=2)):
                # The phone-in's own story, on two words: in the 2026-12-11 replay its "Harbour Row Slip Takes On
                # Water Again" (row, water) opened t1034 beside its topic, t893 "Harbour Row Water Creeps Up Slipway",
                # which was resting till Saturday, and the news followed the new thread round the rest for three
                # items until the senior editor merged it. (Two words for every resting story was too loose: fog
                # weathers and football results tied to the pool, 32 of 750 headlines.)
                tid = topic.id
                log.info("%s slot %d: %r is the phone-in's own story, thread %s", seg.type.value, seg.slot_id,
                         script.headline[:60], tid)
            elif weather_led(script.headline):
                # The weather follows a story up but never opens one, like the auction: on 2026-11-29 every frost
                # headline opened its own thread (t856, t859, t863, t864, t866), and each came back to the news as
                # a fresh story. Not filed under any weather story either: that would write a forecast into the
                # slipway repair's or the wall's status. A real frost story is the desk's to seed.
                opens = False
                log.info("%s slot %d: %r is the weather; it opens no story", seg.type.value, seg.slot_id,
                         script.headline[:60])
        if seg.show in UNFILED_SHOWS:
            tid, opens = None, False          # a quiz's news round names stories; it never moves one
        if tid in known and (t := world.thread(tid)) and tells_next_as_done(status, t, seg.nominal_start_ts or None):
            # An item that told the story's next step early doesn't file it as the story so far: every later
            # prompt would read it as done (2026-11-22: "Blue cannery float carried to the museum store", due 30th).
            log.info("%s slot %d: kept thread %s's status; %r is its NEXT, not due yet", seg.type.value,
                     seg.slot_id, tid, status[:80])
            status = None
        if tid in known or opens:
            seg.thread_id = world.update_thread(tid if tid in known else None, script.headline, status)
        if booked:
            chamber.settle(world, motion)       # what follows the vote is the story's NEXT, once
    # Guests join the recurring cast (a stable voice and look), and the writers avoid rebooking them.
    if getattr(script, "guest_name", None) and any(l.speaker == "guest" for l in seg.lines):
        world.ensure_person(script.guest_name, script.guest_role, gender=script.guest_gender,
                            age=getattr(script, "guest_age", None), accent=getattr(script, "guest_accent", None))
        _recent_guests.append(script.guest_name)
        if not template:
            back = seg.work.get("return_guest")
            if back and back.lower() == script.guest_name.strip().lower():
                world.asked_back(back, seg.show)       # before this visit's own loose end is kept
                log.info("%s slot %d: %s came back to be asked about their loose end", seg.type.value,
                         seg.slot_id, back)
            elif (seg.work.get("loose_end_of") or "").lower() == script.guest_name.strip().lower():
                world.loose_ends_taken(script.guest_name)   # booked again of the writer's accord, and asked
            # capwords, not title(): "The Kettle'S On" and "Hugh'S Christmas Tales" went into the town's memory.
            # What someone said in another job isn't kept: it would be told back as theirs (role_drift).
            # Only a memory about the other job: "talked about her jumpers" stays with a knitter (a widow on record).
            drift = role_drift(script, world)
            memory = getattr(script, "guest_memory", None) or ""
            if drift and not (_job_stems(drift[1]) & _job_stems(memory)):
                drift = None
            if drift:
                log.info("%s slot %d: %s's memory not kept: given as %r, their record says %r", seg.type.value,
                         seg.slot_id, *drift)
            world.remember_guest(script.guest_name, string.capwords(schedule.get(seg.show).title),
                                 None if drift else getattr(script, "guest_memory", None),
                                 getattr(script, "ask_next_time", None), words=_own_words(script, script.guest_name))
    if isinstance(script, ReviewScript):          # the verdict card; the town remembers the stars, not a canned one's
        seg.work["review"] = (outabout.record(world, script) if not template else
                              {"place": script.place, "stars": script.stars, "verdict": script.verdict})
    if isinstance(script, CallScript):            # a resident now, with a voice; they may ring again another day
        world.ensure_person(script.caller_name, "resident", gender=script.caller_gender, age=script.caller_age,
                            accent=script.caller_accent)
        if not template:
            world.remember_guest(script.caller_name, CALLED.get(seg.show, phonein.CALLED), script.caller_memory, None,
                                 words=_own_words(script, None))
    for l in getattr(script, "lines", []):
        if isinstance(l, VoxLine) and l.speaker == "guest" and l.guest_name:
            world.ensure_person(l.guest_name, "resident", gender=l.guest_gender, age=l.guest_age, accent=l.guest_accent)
    if seg.type is SegmentType.interview and getattr(script, "guest_name", None):
        _last_interview[seg.show] = {
            "slot": seg.slot_id, "name": script.guest_name, "role": script.guest_role or "a guest",
            "asked": "\n".join(f"  {l.speaker}: {l.text[:220]}" for l in seg.lines)[:3000]}
    guest = getattr(script, "guest_name", None) if any(l.speaker == "guest" for l in seg.lines) else None
    world.record_aired(seg.type.value, script.headline, seg.thread_id, " ".join(l.text for l in seg.lines),
                       content_hash=seg.content_hash,
                       show=seg.show, brief=seg.brief, guest=(guest or "").strip(),
                       caption=getattr(script, "lower_third", "") or "",
                       aired=False)            # history once the player says it went out (world.confirm_aired)


# The Christmas programmes' prompts (christmas.py): Hugh's tales, Midnight on the Quay, the service, the swim, the
# Mayor's message and Christmases Past.
from . import christmas as _christmas  # noqa: E402

SHOW_SYSTEMS.update(_christmas.systems(_COMMON_RULES, _GUEST_RULES))
LINE_CAPS.update(_christmas.LINE_CAPS)
PINNED.update(_christmas.PINNED)
TEMPLATE_HOOKS.update({s.id: functools.partial(_christmas.template, s.id) for s in _christmas.NEW_SHOWS})
_PLACE.update(_christmas.places(_MIDDLE))

# The New Year programmes' prompts (newyear.py): Midnight at the Harbour Wall so far. Its countdown is
# PINNED["countdown"], above.
from . import newyear as _newyear  # noqa: E402

SHOW_SYSTEMS.update(_newyear.systems(_COMMON_RULES, _GUEST_RULES))
TEMPLATE_HOOKS.update({s.id: functools.partial(_newyear.template, s.id) for s in _newyear.NEW_SHOWS})
_PLACE.update(_newyear.places(_MIDDLE))
