"""The schedule: which show is on air at a given time.

Pure data plus a clock, no pygame, like locations.py. The producer asks
`show_at(ts)` for each slot it plans (by the slot's nominal start, which runs
up to the planning horizon ahead), so a show change lands at a segment
boundary near the hour rather than cutting anything off.

`time_of_day()` in locations.py is a different thing: it grades the art.

The news and breakfast loop a short pattern. The magazine and the talk show
have a written-out order for the hour instead: an opening, a long middle the
order wraps back to if it runs out (never to the bumper), and a closing the
producer plans once as the hour runs out. Entries can be an `Item` with a
part ("open", "cont" for the same guest after the break, "close") and a brief,
so the third feature of the hour isn't the first one again. A show can also
list `briefs` per type, handed out in turn to entries without their own:
breakfast runs three hours on a short pattern, and its sofa chats and reports
still each get a different angle.

The light shows have ad breaks in their orders (`T.ad_break`, filled from the
advert pool by the worker): breakfast before each round of headlines, the
magazine between its blocks, and the talk show between a guest's two parts.

The broadcast clock is `now()`, which is `time.time()` plus an offset that
`set_clock("HH:MM")` sets, so any show can be tested at any hour.
"""
from __future__ import annotations

import os
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date

from . import calendar, council
from .models import SegmentType as T

RGB = tuple[int, int, int]


@dataclass(frozen=True)
class Item:
    """One entry in a running order when a bare segment type isn't enough."""
    type: T
    part: str = ""                   # "open" | "cont" | "couch" | "close" (writers.py)
    brief: str | tuple[str, ...] = ""   # the angle for this item, given to the writer; a tuple: one per lap
    target_s: float = 0.0            # its own length; 0 = the show's target for the type
    key: str = ""                    # a name for this item, for another item's `after`
    after: str = ""                  # the key of an earlier item in the show that must be written first (a debate's
                                     # second half carries on from its first: The Chamber, 2026-12-04)
    at: str = ""                     # "HH:MM:SS": a pinned item (Show.pinned) goes on air at this second of the clock
    beat_s: float = 0.0              # a pinned item's lines a beat apart from its mark, however long each is (the
                                     # countdown: a number a second)


@dataclass(frozen=True)
class Show:
    id: str
    title: str                       # on the bumper and the filler card
    ticker: str                      # the ticker's label box
    colour: RGB                      # bumper and ticker accent
    pattern: tuple[T | Item, ...]
    target_s: dict[T, float] = field(hash=False)
    cast: tuple[str, ...] = ()       # speaker ids allowed in live segments
    lead: str = "anchor"             # who fronts the show and hands over
    station: str = ""                # how writers are told who they write for
    tone: str = ""
    airs_specials: bool = False      # a ready special may air after this show's bumpers
    light: bool = False              # lighter stories unless a big running story is on (writers.py)
    repeats_overnight: bool = True   # its segments may air again in the overnight repeats (workers.py)
    cast_by_type: dict[T, tuple[str, ...]] = field(default_factory=dict, hash=False)   # narrower casts
    loop_from: int = 0               # where the order wraps when it runs out
    closing: tuple[T | Item, ...] = ()   # planned once as the show's time runs out
    whole_order: bool = False        # its closing waits until the order up to loop_from is all planned: a soap's
                                     # scenes are its story, and one cut for time leaves a hole (2026-11-19)
    # Items pinned to the clock (Item.at), outside the order: the producer plans one where the next item would reach
    # its mark, and the player puts it on at that second, cutting what is on or holding until it (player.py). The
    # bells at midnight on Christmas Eve, the countdown on New Year's Eve (docs/NEW_YEAR.md, 2026-12-04).
    pinned: tuple[Item, ...] = ()
    remembers: str = ""              # its title in the writers' memory of what it aired today (writers.REMEMBERS_ITS_SHOW
                                     # by id, or this for a version: Morning Tide's Christmas morning, not every morning)
    once: bool = False               # its order airs once, then its closing, and the next show starts early: the
                                     # Mayor's Christmas message came in at 2-3 minutes and aired three times in
                                     # its ten (the scratch Christmas Day, 2026-12-04), as a show wraps to the top
    then: str = ""                   # a show id: once the order up to loop_from is planned, the rest of the time is
                                     # that show's (producer.THEN_MIN_S): the news after a short film (2026-11-24)
    trails: bool = False             # its order airs once, never going round again: the time left between its last
                                     # item and its closing is one break of adverts and the channel's cards, the
                                     # programme card first (player, continuity.trails_break). Past their plans,
                                     # Channel 8's shows went round stock items that repeated and made up the town
                                     # (the creative editor, 2026-12-04); the plans and their booked backups fill the
                                     # slot now. Needs a closing.
    trails_last: bool = False        # with trails: the break comes after the closing, not before it (producer.py).
                                     # Marina Row's cliffhanger is its closing, and with the trails before it the
                                     # episode seemed to end five minutes early (the user, 2026-12-15)
    briefs: dict[T, tuple[str, ...]] = field(default_factory=dict, hash=False)   # angles, in turn, per type
    location: str = ""               # a backdrop id: the whole show is out there, no studio (a special night)
    fireworks: tuple[str, str] = ()  # ("19:30", "19:50"): fireworks overhead then, on location
    tod: str = ""                    # the location's grade whatever the clock says ("night": it's dark by seven)
    bonfire: bool = False            # a bonfire burning on the location (scenes.draw_bonfire)

    def cast_for(self, seg_type: T) -> tuple[str, ...]:
        return self.cast_by_type.get(seg_type, self.cast)

    def target_for(self, entry: T | Item) -> float:
        item = as_item(entry)
        return item.target_s or self.target_s[item.type]

    def item(self, pos: int) -> Item:
        """The pattern entry at `pos`, counting on past the end through the wrap. An entry with a brief
        for each lap gets this lap's: with one fixed brief, Coastwide's second and third laps of the
        hour asked for "out in the countryside or on the water" again, and Haiku wrote the same redshank
        count each time, however plainly the prompt listed it as done (2026-11-03)."""
        n = len(self.pattern)
        lap = 0
        if pos >= n:
            lap = 1 + (pos - n) // (n - self.loop_from)
            pos = self.loop_from + (pos - self.loop_from) % (n - self.loop_from)
        item = as_item(self.pattern[pos])
        if isinstance(item.brief, tuple):
            item = replace(item, brief=item.brief[lap % len(item.brief)] if item.brief else "")
        return item

    @property
    def opens(self) -> bool:
        """True when the order marks an opening item: the big running story is covered there only."""
        return any(as_item(e).part == "open" for e in self.pattern)

    @property
    def closing_s(self) -> float:
        return sum(self.target_for(e) for e in self.closing)


def as_item(entry: T | Item) -> Item:
    return entry if isinstance(entry, Item) else Item(entry)


# A show whose order depends on tonight's booking, by id: the producer asks as the show starts, and again as it plans
# each item until the closing, so a booking made after the show started counts; tonight's order must agree with the
# show's own up to where it has got to (Marina Row's side scenes: the plan books five to nine, and the order has as
# many as were booked, a prefix of the nine).
TONIGHT: dict[str, Callable[[Show], Show]] = {}


I = Item

# The Last Ferry's shorter second guest: one part, no break, with the main guest still on the couch.
SHORT_GUEST_S = 100.0
_SHORT = ("a SHORTER SECOND GUEST, one part with no break: a quick hello, one good story and a laugh, "
          "then Vincent thanks them; ")


# Rock Pool's recurring items, each with its own place in the order (writers._ROCKPOOL has the rules).
_MAKE = ("THE MAKE: Poppy makes one thing from things found at home (an egg box, a paper plate, a sock, a "
         "loo-roll tube), step by step so children can make it too, with a grown-up for the scissors; Gully helps, "
         "badly")
_VISITOR = ("an ANIMAL VISITOR: someone brings an animal into the studio (the lifeboat station's cat, a farm's "
            "lambs, a rescued hedgehog, a sheepdog, the school's tortoise): what it eats, how to look after it, one "
            "amazing fact; Gully is jealous")
_LETTERS = ("LETTERS AND DRAWINGS: Gully reads out two or three letters from viewers and Poppy describes the "
            "drawings they sent (a first name and an age only, never a surname or an address)")
# No examples of what the legend is about: the giant who built the harbour wall, given as one, came back on 11-06
# and 11-13, and "a smuggler's dog" became "Biscuit the dog outwits the harbour smugglers" twice in an afternoon
# (Biscuit is the lifeboat station's cat).
_STORY = ("STORY TIME: Hugh Tremayne (\"historian\") reads a legend of the town or the coast for children, one of "
          "its own (the sea, the weather, a creature, a ship), gentle and a little funny, nothing "
          "frightening; Poppy introduces it in a line, and she and Gully ask one question at the end")
_GUEST = ("a GUEST with a job children love (a lifeboat volunteer, the lighthouse keeper, a baker, a vet, the bus "
          "driver, a fisherman): what they do all day, the best bit, and one question from Gully")
# Not "about something on the beach": every poem was on the beach, so its title named no subject to tell one from
# another, and on 2026-12-17 the beach poem came four times in 41 minutes ("Again", "Once More"). The headline names
# what this one is about (writers._same_subject). No examples: an example comes back (story time, above).
_POEM = ("GULLY'S POEM: Gully recites a short silly poem he has written (four to eight rhyming lines) about one "
         "thing he has seen in the town or by the sea, named in the headline; Poppy is kind about it")
# Briefs whose item has the same title every time by design: no repeat check (writers._repeated).
SAME_TITLE_BRIEFS = (_LETTERS,)
# Briefs whose item is a story: a retelling shares fewer words than a repeated headline, so the check is stricter.
RETOLD_BRIEFS = (_STORY,)
# The Chamber's loop links after the agenda: the votes are told in the recaps, not in every link.
_NOT_THE_VOTES = ("NOT a recap of tonight's votes: they have been told, and are told again at the close, so at most "
                  "a clause about one of them, never the list of results again")
# Briefs whose item has one subject (a story's hero, the animal, the thing made): a second item that names any of
# the first's, its title's format words aside, is the same item again (writers._same_subject). On 2026-11-27 Rock
# Pool's first real afternoon had Nettle the gull in three of Hugh's five stories, a hundred-year-old tortoise twice
# and owls made twice, all under titles too unlike for the word count. "A lost thing found" left _STORY's examples
# the same day: three of the five were one. The job guest too: the fire station twice running on 2026-11-28.
SUBJECT_BRIEFS = (_STORY, _VISITOR, _MAKE, _GUEST)

SHOWS: dict[str, Show] = {s.id: s for s in (
    Show(
        "news", "PORT WEXLEY NEWS", "NEWS", (200, 30, 30),
        # One loop in three swaps the field report for a studio interview. The weather comes
        # once a loop, about every ten minutes (at every bumper it was a quarter of the airtime).
        # The sport comes once in three loops, about every half hour.
        pattern=(T.bumper, T.weather, T.bulletin, T.field_report,
                 T.bumper, T.bulletin, T.field_report,
                 T.bumper, T.bulletin, T.interview,
                 T.bumper, T.weather, T.bulletin, T.field_report,
                 T.bumper, T.bulletin, T.sport,
                 T.bumper, T.bulletin, T.interview,
                 T.bumper, T.weather, T.bulletin, T.field_report,
                 T.bumper, T.bulletin, T.field_report,
                 T.bumper, T.bulletin, T.interview),
        target_s={T.bumper: 8.0, T.weather: 60.0, T.bulletin: 75.0, T.field_report: 90.0, T.interview: 90.0,
                  T.sport: 60.0},
        cast=("anchor", "weather", "reporter"), lead="anchor",
        cast_by_type={T.interview: ("anchor", "guest"), T.breaking: ("anchor", "reporter"),
                      T.bulletin: ("anchor", "reporter"),   # Gordon has no place at the desk
                      T.sport: ("sport",)},
        station="Port Wexley News on channel 7",
        tone="warm, dry, local",
        airs_specials=True,
    ),
    Show(
        "breakfast", "MORNING TIDE", "MORNING", (230, 140, 40),
        # Headlines, sofa, weather and a report, round and round for three hours; the briefs
        # below give every sofa chat, report and guest its own angle. The loop is two laps,
        # with a guest in the armchair on the first: one about every seventeen minutes.
        pattern=(T.bumper, I(T.bulletin, "open"), T.sofa, T.weather, T.field_report, T.sofa, T.ad_break,
                 T.bulletin, T.sofa, T.weather, T.field_report, T.sofa, T.interview, T.ad_break,
                 T.bulletin, T.sofa, T.weather, T.field_report, T.sofa, T.sofa, T.ad_break),
        loop_from=7,
        closing=(I(T.sofa, "close"),),
        briefs={
            T.sofa: (
                "the morning papers: two or three local stories the hosts have opinions about",
                "something cheering from the town",
                "a viewer's question or a small local mystery",
                "a pet, a garden or an animal story",
                "on this day in the town's history",
                "what's on in town this week",
                "the hosts' own week: a hobby, a small disaster in the kitchen",
                "food: a recipe, a cafe or the market's best buy this week",
                "a birthday, an anniversary or a long-serving local worth a mention",
                "the weekend ahead: walks, the tide, the sport",
                "a quick quiz between the hosts about the town",
                "a bit of good news from a school or a club",
            ),
            T.field_report: (
                "somewhere waking up: the fish market, the first ferry, a bakery",
                # Every morning, Sunday's too: "Parents are queuing at the gates by the Academy" (06:07, 22 Nov).
                "the morning commute: the buses, the quay, the school run on a weekday (at the weekend: who "
                "is up and out early, and where they're going)",
                "a business opening up for the day",
                "volunteers or a club out early",
                "a follow-up on an open story, from where it is happening",
                "the harbour at first light",
            ),
            T.interview: (
                "an author with a new book out: what it's about, and a story from writing it",
                "someone with an inspiring story: a rescue, a comeback, an ambition finally achieved",
                "a funny guest: a comedian before a gig in town, or a resident with a gloriously silly hobby",
                "an actor promoting a new film or television series, ideally shot or set on this coast",
                "a charity challenge or a record attempt, and how viewers can back it",
                "a musician or a band before a gig in town, or the leader of a local choir",
                "a chef, a baker or a cookery writer with a dish for the season",
                "someone who has done something kind: a volunteer, a neighbour, a long career of helping",
                "a sportsperson after a win, or a coach whose team is on a run",
            ),
        },
        target_s={T.bumper: 8.0, T.bulletin: 60.0, T.sofa: 75.0, T.weather: 45.0, T.field_report: 75.0,
                  T.ad_break: 60.0, T.interview: 150.0},
        cast=("host_a", "host_b", "weather", "reporter"), lead="host_a",
        station="Morning Tide, Port Wexley's breakfast show on channel 7",
        tone="light, warm and chatty, early-morning company; still local and specific",
        cast_by_type={T.sofa: ("host_a", "host_b"), T.interview: ("host_a", "host_b", "guest")},
        light=True,
        repeats_overnight=False,     # "good morning" from the sofa doesn't belong at three a.m.
    ),
    Show(
        "magazine", "COASTWIDE", "COASTWIDE", (40, 140, 150),
        pattern=(
            # the top of the programme: about ten minutes
            T.bumper, I(T.links, "open"),
            I(T.feature, brief="a local tradition or a bit of the town's history"),
            I(T.interview, brief="a resident with a hobby or a collection to show"),
            T.vox_pop,
            I(T.consumer, brief="prices: the market, the shops or the pumps"),
            I(T.links, brief="what viewers have been saying, and Clive's odd fact"),
            I(T.feature, brief="someone with an unusual job in town"),
            T.weather,
            T.ad_break,
            # the middle, about twenty-five minutes with two breaks; the order wraps back to here, two or
            # three times an evening, and each brief has an angle for each lap (Show.item): with one, the
            # same redshank count, roof-survey scam and parking rise came round every lap (2026-11-03).
            # The middle links, one angle a lap each and Clive's fact once a lap, never straight after the top
            # link's: with none, every one was Clive's odd fact, and seven of nine began "Clive, you've gone quiet again, which in your case means..." (2026-11-22).
            I(T.links, brief=("something Pat noticed on her way in today, then what's next",
                              "Clive's odd fact about the town, then what's next",
                              "a viewer's message or photo, read out and enjoyed, then what's next")),
            I(T.interview, brief=("a public figure off duty",
                                  "someone in uniform off duty: a firefighter, a coastguard, a nurse, a harbour hand",
                                  "a councillor or a head teacher on something that isn't their job")),
            I(T.feature, brief=("out in the countryside or on the water",
                                "a walk: the coast path, the woods or the dunes, with someone who knows it",
                                "a building with a story: a chapel, a mill, a lighthouse, a shop front")),
            T.vox_pop,
            I(T.consumer, brief=("a warning: a scam, a rogue trader or a small-print trap",
                                 "your rights: a refund, a repair or a delivery that went wrong",
                                 "saving money at home: heating, a bill, the weekly shop")),
            T.ad_break,
            I(T.links, brief=("Clive's odd fact about the town, then what's next",
                              "a birthday, an anniversary or a thank-you a viewer asked them to mark, then what's next",
                              "what's on in town this week: a fair, a talk, a sale, a show, then what's next")),
            I(T.feature, brief=("a club, a team or a society",
                                "a volunteer group or a charity at work",
                                "the arts: a painter, a choir, a play in rehearsal")),
            I(T.interview, brief=("someone who has lived here a very long time",
                                  "someone who moved here and stayed",
                                  "someone who knows a lot about one small thing in town")),
            T.vox_pop,
            I(T.links, brief=("Pat and Clive disagree about something small: a biscuit, a word, the right way to "
                              "do a thing; then what's next",
                              "something from the last item one of them can't let go of, then what's next",
                              "Clive's odd fact about the town, then what's next")),
            I(T.feature, brief=("food: a cafe, a baker, a fishmonger or a recipe",
                                "a craft or a trade done by hand",
                                "a garden, an allotment or a farm")),
            I(T.consumer, brief=("a bill, a fare or a charge that has changed",
                                 "a product put to the test: Clive tries it so viewers needn't",
                                 "a service in town: the buses, the post, the bins or the library")),
            I(T.interview, brief=("someone young doing something new in town",
                                  "someone who has just done something: a win, a first, a long-awaited finish",
                                  "a collector or an enthusiast with something to show")),
            # No weather in the lap: with one here and one in the closing, Coastwide had five in the hour on
            # 2026-11-22, the last two two minutes apart. The top of the programme's and the closing's are enough.
            I(T.feature, brief=("an animal story", "a mystery from the town's past", "a bit of town gossip, proved or busted")),
            I(T.interview, brief=("a shopkeeper or a publican", "someone who works while the town sleeps",
                                  "someone who makes or mends things")),
            T.vox_pop,
            T.ad_break,
        ),
        loop_from=10,
        closing=(T.weather, I(T.links, "close")),
        briefs={
            # The vox pops have no brief of their own: these in turn (the fireworks question came round three times).
            T.vox_pop: (
                "one question about something in this week's news",
                "one question about food: the best chips, the best pasty, a dish from home",
                "one question about the past: what the town was like when they were young",
                "one question about the weekend: what they're doing, where they're going",
                "one light, daft question: a pet hate, a superstition, a favourite word",
                "one question about the seasons: what they love or dread about this time of year",
                "one question about getting about: the buses, the ferry, the parking",
            ),
        },
        target_s={T.bumper: 8.0, T.links: 45.0, T.feature: 100.0, T.interview: 120.0, T.vox_pop: 60.0,
                  T.consumer: 75.0, T.weather: 40.0, T.ad_break: 60.0},
        cast=("mag_a", "mag_b", "weather", "reporter"), lead="mag_a",
        station="Coastwide, Port Wexley's early-evening magazine on channel 7",
        tone="warm, curious and gently funny, in the spirit of an old-fashioned regional magazine show",
        light=True,
        cast_by_type={
            T.links: ("mag_a", "mag_b"),
            T.interview: ("mag_a", "guest"),
            T.consumer: ("mag_b", "guest"),
            T.feature: ("mag_a", "mag_b", "reporter", "guest"),
            T.vox_pop: ("mag_a", "mag_b", "reporter", "guest"),
            T.weather: ("mag_a", "mag_b", "weather"),
        },
    ),
    Show(
        "late", "THE LAST FERRY", "LATE", (90, 50, 130),
        # One monologue an hour. The main guest stays for two parts either side of a break; a
        # shorter second guest follows for one part, as on the talk shows it is modelled on.
        pattern=(
            T.bumper, I(T.monologue, "open"),
            I(T.interview, brief="a public figure, more candid than usual"), T.ad_break, I(T.interview, "cont"),
            I(T.interview, "couch", brief=_SHORT + "a local character with one story everyone in town has heard a version of",
              target_s=SHORT_GUEST_S),
            I(T.vox_pop, brief="night owls: Miles asks people out late (the taxi rank, the chip shop, the last ferry)"),
            # the order wraps back to here
            I(T.links, brief="a letter from a viewer, read out and answered"),
            I(T.interview, brief="someone who works nights: a nurse, a baker, a ferry hand"), T.ad_break,
            I(T.interview, "cont"),
            I(T.interview, "couch", brief=_SHORT + "a performer, a musician or a comedian on before a gig in town",
              target_s=SHORT_GUEST_S),
            I(T.vox_pop, brief="Miles at the harbour or on the last ferry, asking one late-night question"),
            I(T.links, brief="tomorrow's papers, or what's on in town tomorrow"),
            I(T.interview, brief="someone with a story from the town's past"), T.ad_break, I(T.interview, "cont"),
            I(T.interview, "couch", brief=_SHORT + "someone who has just done something: a win, a rescue, a first, a daft record",
              target_s=SHORT_GUEST_S),
        ),
        loop_from=7,
        closing=(I(T.links, "close"),),
        target_s={T.bumper: 8.0, T.monologue: 60.0, T.interview: 180.0, T.vox_pop: 60.0, T.links: 40.0,
                  T.ad_break: 60.0},
        cast=("late_host", "guest"), lead="late_host",
        station="The Last Ferry, Port Wexley's late-night talk show on channel 7",
        tone="late-night, wry and unhurried; affectionate about the town, never cruel",
        light=True,
        cast_by_type={T.monologue: ("late_host",), T.links: ("late_host",),
                      T.vox_pop: ("late_host", "reporter", "guest")},
    ),
    Show(
        "sport", "FULL TIME", "SPORT", (40, 150, 90),
        # Fifteen minutes of local sport before Coastwide, from the sports corner: the Tides, the
        # Wreckers' rugby and the pub darts (sport.py, rugby.py, darts.py, so the scores are the same
        # everywhere), Tamsin Jago at the stadium and in a darts pub and asking the Wreckers' supporters
        # at the Quarry Field, a guest on the sports desk, and the games coming up. Tamsin took the
        # outside work from Miles on 2026-10-30, so he isn't on three shows an evening.
        # The rugby and the darts come before the wrap: fifteen minutes rarely gets past it.
        pattern=(
            T.bumper,
            I(T.sport, "open", brief="the headlines: the Tides' latest result or news, the Wreckers' rugby, the darts"),
            I(T.field_report, brief="Tamsin live at Tidewater Stadium or the training ground: the Tides this week"),
            I(T.sport, brief="the rugby: the Wreckers' last result, who scored the tries, the table, the next game"),
            I(T.interview, brief="a guest from the Tides, the Wreckers or the darts league, about the last game "
                                 "or match night and the next"),
            I(T.field_report, brief="Tamsin live from a darts pub: the last match night's results, the 180s and the "
                                    "best checkout, the table, who plays next, and the regulars at the bar"),
            # the order wraps back to here
            I(T.sport, brief="the rest of the football league: the other results from the last round and the table"),
            I(T.vox_pop, brief="Tamsin asks Wreckers supporters at the Quarry Field one question"),
            I(T.sport, brief="the smaller clubs: bowls, rowing, the sea swimmers or the Gulls' Sunday side"),
            I(T.interview, brief="someone from one of the smaller clubs, or a young player coming through"),
        ),
        loop_from=6,
        closing=(I(T.sport, "close", brief="the games coming up, and over to Coastwide"),),
        target_s={T.bumper: 8.0, T.sport: 60.0, T.field_report: 100.0, T.interview: 180.0, T.vox_pop: 60.0},
        cast=("sport", "sport_reporter"), lead="sport",
        cast_by_type={T.sport: ("sport",), T.interview: ("sport", "guest"),
                      T.vox_pop: ("sport", "sport_reporter", "guest"), T.field_report: ("sport", "sport_reporter")},
        station="Full Time, the sport from Port Wexley and the Greymouth coast on channel 7",
        tone="quick, keen and local; proud of the clubs, honest about a bad result, never cruel",
        light=True,                  # no news threads from the sports desk: the scores come from sport.py
        repeats_overnight=False,     # tonight's results aren't tomorrow's
    ),
    Show(
        "quayside", "QUAYSIDE", "QUAYSIDE", (40, 104, 124),
        # Half an hour of the town's money at lunchtime with Howard Lanyon: the morning's fish auction
        # (quay.py, so the figures agree everywhere), local firms, jobs and prices (docs/SHOWS.md).
        pattern=(
            T.bumper,
            # "The latest": at the weekend it is Friday's, and QUAY FACTS say so ("this morning" was wrong).
            I(T.links, "open", brief="Howard opens Quayside: the latest auction in a few figures, and what's "
                                     "coming up"),
            I(T.field_report, brief="Miles on the fish quay: the latest auction, the boats that went out "
                                    "and those that stayed in, a skipper or a buyer"),
            I(T.interview, brief="a local business in the armchair: a firm, a shop opening or closing, a trader "
                                 "with a problem"),
            I(T.links, brief="the jobs board: three or four vacancies in town and along the coast, and who to ask",
              target_s=50.0),
            I(T.consumer, brief="prices: the high street, the pumps, a bill or a charge that has changed"),
            T.ad_break,
            I(T.feature, brief="a local firm at work: what it makes or does, who it employs, how trade is"),
            I(T.vox_pop, brief="Miles asks shoppers or traders one question about money"),
            # the order wraps back to here, four or five times in the half hour, so each brief has an angle for each
            # lap (Show.item): with one, a scratch run (2026-11-13) had a quay buyer on sole and mackerel three
            # times and Brenda Fisk taking the hat shop next door twice, as Coastwide had on 2026-11-03.
            I(T.interview, brief=("the harbour trade: the harbourmaster, the merchant on the quay, or someone who "
                                  "buys at the auction",
                                  "a trade that isn't fish: the boatyard, the chandlery, the ice house or the ferry, "
                                  "on how business is",
                                  "someone starting out: a young skipper, an apprentice, a first shop or stall",
                                  "money at home: an adviser, a credit union or the bank on what people in town ask",
                                  "the coast's other money: a holiday let, a campsite or a café on the front out of "
                                  "season"), target_s=150.0),
            I(T.feature, brief=("a shop or business that is new, closing or changing hands",
                                "a family firm and how it has lasted: the generations, the old ledger, what changed",
                                "the market: one stall, its takings and its regulars",
                                "a business the town never sees: a delivery round, a supplier, a cleaner, a night shift",
                                "an idea that might make money: a plan, a pop-up, a bid for a grant")),
        ),
        loop_from=9,
        closing=(I(T.links, "close", brief="Howard's closing figures, and what to watch this week"),),
        target_s={T.bumper: 8.0, T.links: 60.0, T.field_report: 100.0, T.interview: 180.0, T.consumer: 75.0,
                  T.feature: 120.0, T.vox_pop: 60.0, T.ad_break: 60.0},
        cast=("business", "reporter"), lead="business",
        cast_by_type={T.links: ("business",), T.field_report: ("business", "reporter"),
                      T.interview: ("business", "guest"), T.consumer: ("business", "guest"),
                      T.feature: ("business", "reporter", "guest"), T.vox_pop: ("business", "reporter", "guest")},
        station="Quayside, the business half hour on channel 7, with Howard Lanyon",
        tone="dry, clear and local: the figures first, then what they mean for people in town",
        repeats_overnight=False,     # this morning's prices, this lunchtime
    ),
    Show(
        "phonein", "HAVE YOUR SAY", "YOUR SAY", (50, 110, 190),
        # An hour's news phone-in with Jonah Pike after breakfast: one question from the day's news, a
        # studio guest at the heart of it, and viewers ringing in (phonein.py books all three); Dana
        # reads the headlines from the news desk, and Jonah does the travel.
        pattern=(
            T.bumper,
            I(T.links, "open", brief="Jonah opens Have Your Say: today's question, the studio guest by name and "
                                     "role, and the number to ring", target_s=45.0),
            I(T.interview, brief="THE STUDIO GUEST first: Jonah puts today's question to them and gets where they "
                                 "stand, so the callers have something to answer", target_s=120.0),
            T.call,
            T.call,
            # the order wraps back to here, the headlines at the top of it: ten to fifteen minutes, by how
            # long the calls run
            I(T.bulletin, brief="the headlines, from Dana at the news desk in the middle of the phone-in"),
            T.call,
            T.call,
            I(T.links, brief="the travel: the roads, the buses, the ferries and the tide, then back to the phones",
              target_s=40.0),
            T.call,
            T.call,
            T.ad_break,
            I(T.interview, brief="back to THE STUDIO GUEST: Jonah puts the callers' strongest points to them, and "
                                 "presses where they dodged", target_s=100.0),
            T.call,
            T.call,
        ),
        loop_from=5,
        closing=(I(T.links, "close", brief="Jonah sums up what the callers said and where the studio guest moved, "
                                           "thanks them, and gives the number for next time", target_s=40.0),),
        # Haiku wrote calls of about 55 s to a 100 s budget in the first run (2026-10-30): 130 for about 70.
        target_s={T.bumper: 8.0, T.links: 45.0, T.interview: 120.0, T.call: 130.0, T.bulletin: 60.0,
                  T.ad_break: 60.0},
        cast=("host_b", "anchor"), lead="host_b",
        cast_by_type={T.links: ("host_b",), T.interview: ("host_b", "guest"), T.call: ("host_b", "guest"),
                      T.bulletin: ("anchor",)},
        station="Have Your Say, channel 7's news phone-in, with Jonah Pike",
        tone="warm, quick and fair: every caller gets a hearing, nobody gets a speech",
        repeats_overnight=False,     # this morning's question, this morning
    ),
    Show(
        "outabout", "OUT AND ABOUT", "OUT & ABOUT", (70, 140, 80),
        # Forty-five minutes of days out, culture and food with Meg Trethewey, all of it on location: her
        # pieces to camera are field reports with no studio to hand back to, and a review gives a place
        # stars that the town remembers (outabout.py). The briefs below send each lap somewhere new.
        pattern=(
            T.bumper,
            I(T.field_report, "open", brief="Meg opens Out and About to camera from where today starts: a good "
                                            "afternoon, where she is, and what's coming up", target_s=45.0),
            T.feature,
            T.review,
            T.feature,
            T.vox_pop,
            T.ad_break,
            # the order wraps back to here: one review a lap (two a lap made about nine places an afternoon in
            # the first run, 2026-10-30, every one of them kept)
            T.feature,
            T.field_report,
            T.feature,
            T.vox_pop,
            T.ad_break,
            T.feature,
            T.review,
            T.feature,
            T.field_report,
        ),
        loop_from=7,
        closing=(I(T.field_report, "close", brief="Meg signs off from where the day ended: the best of what she "
                                                  "found, and the walk for the weekend", target_s=40.0),),
        briefs={
            T.feature: (
                "a day out along the Greymouth coast: a walk, a cove or a viewpoint, with someone who knows it",
                # the amateur dramatics are the reviews' (a rehearsal, then its review, on 2026-10-30)
                "the town's culture: a gallery opening, or a painter in their studio",
                "food: what's in season on the market, and a recipe cooked with a local cook",
                "a music night, a choir or a band rehearsing, or a talk at the library",
                "somewhere to take the family: the estuary birds, the lighthouse, a farm open day",
                "a maker: a potter, a weaver, a boatbuilder or a baker, and what they make",
                # Six came round again within the forty-five minutes, and the second "day out" was the rock pools at
                # low tide on the Point again (a scratch run, 2026-11-13; three times in all): ten go further.
                "inland: a village, a church, a woodland walk or a garden away from the sea",
                "a little-known corner of town: a lane, a yard, a museum room, a view few people stop for",
                "something to try: a class, a club night, a taster session anyone can turn up to",
                "a bit of history you can visit: a monument, an old quay, a marker with a story",
                # Ten for thirteen features an afternoon (2026-12-11 and 12-17): the eleventh to thirteenth were the
                # first three again, and Meg went back to the painter in the cannery loft ("this time it's a
                # studio") and the market cook ("Dev's back with me"). Fifteen go round once.
                "a sport or a pastime to watch or join: a rowing club, a bowls green, a cliff-top round of golf",
                "a shop worth the trip: a bookshop, a deli, an antiques barn or a junk shop",
                "an outing with animals: a riding stables, a donkey field, a dog-friendly walk and a dog-friendly cafe",
                "the next town along: an afternoon in Saltby or Kessick, what to see and where to stop",
                "out on the water: a boat trip, a kayak hire or a sea-swimming club, from the people who run it",
            ),
            T.review: (
                "a cafe or a tea room at the end of a walk",
                "a show: the amateur dramatics, a concert or an exhibition",
                "a pub lunch or a fish-and-chip shop",
                "a restaurant or a bakery in town or in Saltby",
            ),
            T.field_report: (
                "Meg's walk for the weekend: the route, the tide times, where to park and where to eat",
                "what's on this week: three or four things to do in town and along the coast",
                # two alternating made the weekend walk four times in an afternoon (2026-11-13)
                "where Meg is standing now: what's special about this spot, and how to get here",
                "a rainy-day idea: somewhere indoors along the coast worth the trip",
            ),
            # Two made four vox pops an afternoon of two questions, each asked twice (2026-11-27 and 11-28): six.
            T.vox_pop: (
                "people out walking: the best walk, cafe or view on the coast",
                "people in town: the best thing on this week, or the best chips",
                "families on the front: where to take the children on a wet afternoon",
                "people at the market: what's in the basket today and what they'll cook with it",
                "anyone passing: the one place they would send a visitor first, and why",
                "people out and about: something they tried for the first time this year, a class, a club or a trip",
            ),
        },
        # Haiku wrote reviews of about 50 s to a 120 s budget in the first run: 150 for about a minute and a quarter.
        target_s={T.bumper: 8.0, T.field_report: 60.0, T.feature: 150.0, T.review: 150.0, T.vox_pop: 60.0,
                  T.ad_break: 60.0},
        cast=("travel",), lead="travel",
        cast_by_type={T.feature: ("travel", "guest"), T.review: ("travel", "guest"), T.vox_pop: ("travel", "guest")},
        station="Out and About, channel 7's afternoon of days out, culture and food, with Meg Trethewey",
        tone="warm, outdoorsy and honest: practical tips, real prices, no gushing",
        light=True,
        repeats_overnight=False,     # this afternoon's weekend walk and what's on
    ),
    Show(
        "rockpool", "ROCK POOL", "ROCK POOL", (232, 120, 64),
        # Forty-five minutes of children's television with Poppy Tregenza and Gully, the herring-gull puppet
        # on her arm: a make, an animal visitor, letters and drawings, Gully's poem, a guest with a job
        # children love, and story time with Hugh Tremayne. All in the studio, no ad breaks (the advert
        # pool is pubs and garages), and no news. The loop is long so story time comes round about three times.
        pattern=(
            T.bumper,
            I(T.links, "open", brief="Poppy and Gully say hello: what's on today, and Gully's opinion of it",
              target_s=45.0),
            I(T.links, brief=_MAKE, target_s=180.0),
            I(T.interview, brief=_VISITOR),
            I(T.links, brief=_LETTERS, target_s=90.0),
            # the order wraps back to here
            I(T.links, brief=_STORY, target_s=240.0),
            I(T.interview, brief=_GUEST),
            I(T.links, brief=_POEM, target_s=60.0),
            I(T.links, brief=_MAKE, target_s=180.0),
            I(T.interview, brief=_VISITOR),
            I(T.links, brief=_LETTERS, target_s=90.0),
        ),
        loop_from=5,
        closing=(I(T.links, "close", brief="Poppy and Gully say goodbye until tomorrow; Gully gets the last word",
                   target_s=35.0),),
        target_s={T.bumper: 8.0, T.links: 90.0, T.interview: 180.0},
        cast=("kids", "gully"), lead="kids",
        cast_by_type={T.links: ("kids", "gully", "historian"), T.interview: ("kids", "gully", "guest")},
        station="Rock Pool, channel 7's children's programme, with Poppy Tregenza and Gully",
        tone="kind, bright and silly: short sentences, nothing frightening",
        light=True,
        repeats_overnight=False,     # "see you tomorrow!" doesn't belong at three in the morning
    ),
    Show(
        "panel", "THE PANEL", "THE PANEL", (110, 70, 150),
        # Half an hour of debate: Dana Ferris chairs three panellists on four questions from the week's
        # news, booked earlier in the evening (panel.py); a question from the public on the second. "{q2}"
        # in a brief is the second question in its own words (panel.brief_for).
        pattern=(
            T.bumper,
            I(T.links, "open", brief="Dana opens The Panel: welcome, the three panellists by name and role, and "
                                     "the first question, {q1}", target_s=45.0),
            I(T.interview, brief="the FIRST question, {q1}: Dana puts it, each panellist answers in turn, "
                                 "then they take each other on; Dana keeps it moving and fair"),
            I(T.vox_pop, brief="Miles asks people in town the SECOND question, {q2}; the last of them "
                               "puts it to the panel in their own words"),
            I(T.interview, brief="the SECOND question, {q2}, picking up the member of the public's words: "
                                 "each answers, then they argue it out"),
            T.ad_break,
            I(T.interview, brief="the THIRD question, {q3}: each answers, then the sharpest disagreement "
                                 "of the night; Dana presses whoever dodges"),
            I(T.interview, brief="the FOURTH question, {q4}: each answers, then they take each other on"),
            T.ad_break,
            # The order wraps back to here, taking the angles in `briefs` in turn: on 2026-10-30 a one-item
            # loop ran ten quick-fire rounds in a row.
            I(T.interview), I(T.interview), I(T.vox_pop), I(T.interview),
        ),
        loop_from=9,
        briefs={
            T.interview: (
                "the quick-fire round: Dana's short questions on the week's smaller stories not discussed tonight, a "
                "line or two from each panellist",
                # "one of TONIGHT'S QUESTIONS" was the last one, five times over (2026-10-31)
                # "{qback}" is a question debated already that hasn't been gone back to (panel.brief_for): given
                # "{q1}" here and "the question that split them most", the engine question was asked four times on
                # 2026-11-22.
                "a viewer's email about one of tonight's questions the panel has already debated, {qback}: Dana "
                "reads it out as a reply to what they said then, and they answer it and each other (it is not that "
                "question over again)",
                "back to a question that split them tonight, {qback}: Dana puts the others' arguments to each "
                "panellist and asks whether anything has changed their mind",
                "the week ahead: what each expects from the next council or harbour board meeting, and what they "
                "would do in its place",
                "one thing each would change in Port Wexley tomorrow, and the others say why it wouldn't work",
            ),
            T.vox_pop: (
                "Miles asks people in town about a question the panel argued over tonight, {qback}; the last of "
                "them puts a challenge to one panellist by name",
                "Miles asks people what the panel has missed tonight",
            ),
        },
        closing=(I(T.links, "close", brief="Dana thanks the panel and sums up where they agreed and where they "
                                           "didn't, in a few lines", target_s=40.0),),
        target_s={T.bumper: 8.0, T.links: 45.0, T.interview: 330.0, T.vox_pop: 60.0, T.ad_break: 60.0},
        cast=("anchor", "reporter"), lead="anchor",
        cast_by_type={T.links: ("anchor",), T.interview: ("anchor", "guest"),
                      T.vox_pop: ("anchor", "reporter", "guest")},
        station="The Panel, channel 7's debate, chaired by Dana Ferris",
        tone="lively but civil: real disagreement, real reasons, nobody shouted down",
        repeats_overnight=False,     # tonight's questions, tonight
    ),
    Show(
        "chamber", "THE CHAMBER", "COUNCIL", (46, 104, 78),
        # Full council, live, on council nights (council.py) in place of The Inquiry and The Panel: Helen
        # Strand in the chair, six councillors, four motions booked earlier in the evening from the stories
        # due at council, with every councillor's vote (chamber.py). Dana is in the press seats, Miles in
        # the public gallery. "{m2}" in a brief is the second motion and its result (chamber.brief_for).
        # Each motion in two halves (the case for and the first replies, then the rest and the vote), its recorded
        # vote read by the chair, and a word in the corridor: on 2026-12-03 the four debates came in at 141-189 s
        # against 330, the agenda was done by 20:13, and the loop filled 43 minutes, three laps of it. Business
        # first, as a council's is: the mayor's announcements and a question from the public. Every item up to the
        # loop airs (whole_order), so no vote is cut for time; it runs about 35 minutes as they come in.
        pattern=(
            T.bumper,
            I(T.links, "open", brief="Dana opens The Chamber from the press seats: good evening from the council "
                                     "chamber, full council is in session, and tonight's agenda in a line each; "
                                     "then she introduces Bertram Ladner by name, the retired town clerk beside her "
                                     "(on 4 Dec he went unnamed until 20:07), and he gives one thing to watch for",
              target_s=50.0),
            I(T.interview, brief="the mayor's announcements, before the agenda: Helen Strand opens the meeting, "
                                 "apologies for absence (none tonight), a date or two from the town's own diary, "
                                 "and a thank-you to someone in the town for long service or a kind act; a "
                                 "councillor or two add a word. No vote, and nothing from tonight's agenda yet",
              target_s=110.0),
            I(T.interview, brief="public question time, before the agenda: {resident} puts a question to the mayor "
                                 "from the lectern about {story}, which isn't on tonight's agenda; Helen Strand "
                                 "answers, and the ward councillor adds to it",
              target_s=150.0),
            *(item for n, ordinal in enumerate(("FIRST", "SECOND", "THIRD", "FOURTH"), 1) for item in (
                I(T.interview, key=f"m{n}a", target_s=180.0, brief=f"the {ordinal} motion, {{m{n}a}}" + (
                    "; a member of the public speaks on it first, at the lectern, before the councillors"
                    if n == 2 else "")),
                I(T.interview, after=f"m{n}a", target_s=180.0, brief=f"the {ordinal} motion, {{m{n}}}"),
                I(T.interview, target_s=40.0, brief=f"the recorded vote on the {ordinal} motion, {{d{n}}}"),
                (I(T.links, brief="Dana and Bertram in the press seats: the votes so far and what they settle, the "
                                  "motions still to come, and Bertram on how the chair is handling it") if n == 2 else
                 I(T.vox_pop, target_s=60.0, brief=f"Miles in the corridor outside the chamber, just after the "
                                                   f"{ordinal} vote: {{l{n}}}")),
                *((T.ad_break,) if n in (1, 3) else ()))),
            # The order wraps back to here once the agenda is done, taking the angles in `briefs` in turn: "{who}",
            # "{vote}", "{report}" and the rest are whose turn it is (chamber._in_turn).
            I(T.interview), I(T.vox_pop), I(T.interview), I(T.links),
        ),
        loop_from=22,
        whole_order=True,
        briefs={
            T.interview: (
                "public question time: {resident} puts a question to the mayor from the lectern about {vote}: "
                "what happens now and when; Helen Strand and the motion's mover answer",
                "a question to the mayor from {who}, on something in their own ward that isn't on tonight's "
                "agenda; Helen Strand answers, and another councillor comes in",
                "any other business: {who} raises something small and local from their own ward; one or two "
                "others have a view; Helen Strand moves it on",
                "public question time: {resident} asks the council about {story}, which isn't on tonight's "
                "agenda; Helen Strand answers, and the ward councillor adds to it",
                "a report to note: {report}, an officer's update the council receives without a vote; two "
                "councillors question it, Helen Strand moves on",
                "a petition handed in from {ward}, about something on its own streets that isn't on tonight's "
                "agenda: {resident} presents it from the lectern, the ward councillor speaks for it, Helen Strand "
                "says which committee it goes to",
            ),
            T.vox_pop: (
                "Miles in the public gallery: what the people who came tonight make of the votes so far",
                "Miles in the corridor outside the chamber: people who came for one motion, and what brought them",
                "Miles in the public gallery: what people wish the council would put on its next agenda",
            ),
            # None of these recaps the votes: the recap after the second motion and the closing do. On 2026-12-04 the
            # loop's links had "where the meeting has got to" and "what the votes mean", and four of its five said
            # the same four results and "nothing spent, nothing promised" in other words. So each has its own
            # subject, and the code takes the turns ("{last}", "{rule}", in chamber._in_turn).
            T.links: (
                "Dana and Bertram in the press seats on the item just heard, {last}: what it was about, and what "
                "happens to that kind of business after tonight, in Bertram's experience. " + _NOT_THE_VOTES,
                "Dana and Bertram in the press seats: who has had a good night in the chamber and who hasn't, fairly "
                "put; Bertram won't say how he'd have voted. " + _NOT_THE_VOTES,
                "Dana asks Bertram about {rule}: what it is, why the council does it that way, and where it came up "
                "tonight, if it did, in plain words for people at home. " + _NOT_THE_VOTES,
                "Dana and Bertram in the press seats: something tonight brought back to Bertram from his thirty-two "
                "years as town clerk, a meeting of his years (a point of order, a long night, a chair's ruling), told "
                "lightly, with no figures and nobody living named. " + _NOT_THE_VOTES,
            ),
        },
        closing=(I(T.links, "close", brief="Dana closes from the press seats: tonight's votes and what each "
                                           "settles, in a few lines, a last word from Bertram, and when full "
                                           "council meets next",
                   target_s=45.0),),
        target_s={T.bumper: 8.0, T.links: 45.0, T.interview: 330.0, T.vox_pop: 60.0, T.ad_break: 60.0},
        cast=("anchor", "pundit", "reporter"), lead="anchor",
        # The debates are the chamber's own: the mayor and the councillors, every one a named guest. Dana's links have
        # Bertram Ladner, the retired town clerk, beside her in the press seats (from 2026-12-04).
        cast_by_type={T.links: ("anchor", "pundit"), T.interview: ("guest",), T.vox_pop: ("anchor", "reporter", "guest")},
        station="The Chamber, channel 7's live coverage of Port Wexley Town Council, with Dana Ferris and Bertram "
                "Ladner, the retired town clerk, in the press seats",
        tone="the council as it is: procedure, local passions and real disagreement, the odd point of order; "
             "fair to every side",
        repeats_overnight=False,     # tonight's votes, tonight
    ),
    Show(
        "inquiry", "THE INQUIRY", "INQUIRY", (150, 46, 46),
        # Half an hour on one running story, chosen earlier in the evening with Pat's questions and the
        # guest who has to answer them (inquiry.py). The only serious show of the evening.
        pattern=(
            T.bumper,
            I(T.links, "open", brief="Pat opens The Inquiry to camera: tonight's story in a few lines, and the "
                                     "questions she will put"),
            I(T.feature, brief="Miles's film: how the story began and how it got here, from the record, with "
                               "someone it has affected (not THE GUEST: they are saved for the studio)"),
            I(T.interview, brief="THE GUEST in the studio, part one: Pat puts only the first one or two of THE "
                                 "QUESTIONS, and does not let a vague answer go; the rest come after the break"),
            T.ad_break,
            # "What the minutes show" got minutes nobody had: on 2026-11-21 the budget committee's, which "show the
            # two-panel limit was agreed", and its guest said the committee "agreed the two-panel booking".
            I(T.feature, brief="the paper trail: what the record in the story shows (its letters, plans, bookings "
                               "and what was said on air), and what it leaves out; no minutes, vote or decision that "
                               "the story doesn't have", target_s=120.0),
            I(T.vox_pop, brief="Miles asks the people most affected one question about it"),
            I(T.interview, "cont", brief="THE GUEST, part two: the questions not yet put; Pat holds them to what "
                                         "they said in part one and what the film and the papers showed"),
            T.ad_break,
            # The order wraps back to here. Items come in near half their targets, so on 2026-10-30 the
            # show reached a one-item loop ten minutes in and ran the same film seventeen times; these
            # take the angles in `briefs` in turn instead. "other": anyone but THE GUEST (writers.py).
            I(T.interview, "other"), I(T.feature), I(T.interview, "other"), I(T.feature), I(T.vox_pop),
        ),
        loop_from=9,
        briefs={
            T.interview: (
                "the other side: a resident or a campaigner who sees it differently from THE GUEST",
                "someone who knows how this works (an engineer, a surveyor, an accountant, a retired official): "
                "what the record means, and what should happen",
                "someone whose work or home it touches every day, not heard yet tonight: what it has cost them",
                "a councillor or board member who will vote on it: what they will vote for, and why",
                "someone who was there at the start: how it began, and what was promised then",
                "someone who has changed their mind about it, and what changed it",
            ),
            T.feature: (
                "Miles back on the ground tonight: what it looks like now, and who is waiting",
                "the money: what it costs, who has paid so far, who is asked to pay, and what was promised",
                "the timeline: the dates that matter from the first mention to the next deadline, and the gaps",
                "one household, shop or crew, and what it changes for them day to day",
                "what happens next: the meetings, votes and deadlines ahead, and who decides at each",
                "how the town handled something like it before, from the record and the town's history",
            ),
            T.vox_pop: (
                "Miles asks people somewhere else in town who should decide it, and who should pay",
                "Miles asks people what they would ask THE GUEST, given the chance",
                "Miles asks people whether they believe it will be sorted, and by when",
            ),
        },
        closing=(I(T.links, "close", brief="Pat to camera: what we found, what is still not answered, and who "
                                           "has to answer it next"),),
        target_s={T.bumper: 8.0, T.links: 60.0, T.feature: 150.0, T.interview: 210.0, T.vox_pop: 60.0,
                  T.ad_break: 60.0},
        cast=("mag_a", "reporter"), lead="mag_a",
        cast_by_type={T.links: ("mag_a",), T.feature: ("mag_a", "reporter", "guest"),
                      T.interview: ("mag_a", "guest"), T.vox_pop: ("mag_a", "reporter", "guest")},
        station="The Inquiry, channel 7's investigation, with Pat Holloway",
        tone="probing, fair and precise; plain words, no sensation; the record first, then the questions",
        repeats_overnight=False,     # tonight's questions, tonight
    ),
    Show(
        "overnight", "PORT WEXLEY NEWS", "OVERNIGHT", (90, 90, 140),
        # SEVENTEXT's pages (teletext.py) every other pair of repeats: fourteen pages, ten seconds each.
        pattern=(T.testcard, T.repeat, T.repeat, T.teletext, T.repeat, T.repeat),
        target_s={T.testcard: 60.0, T.repeat: 75.0, T.teletext: 140.0},
        # The editor keeps working overnight, so a special it commissions airs after a test
        # card rather than waiting for the 09:00 news (which a night's worth would flood).
        airs_specials=True,
    ),
)}

# Special nights (agreed 2026-11-03): on a calendar event's day (calendar.py) a slot takes a variant of its
# show, with the same id, so its music, its writers' rules and its look carry over. Bonfire Night: Coastwide
# goes out live from the town bonfire on the Salting, all of it, on the estuary set graded to night (the user
# picked it over dusk), and the fireworks go up over it at half past seven (scenes.draw_fireworks). Gordon's weather stays in the studio.
# The writers are told the fireworks by the clock, not by the order (writers._on_location).
BONFIRE = replace(
    SHOWS["magazine"],
    title="COASTWIDE AT THE BONFIRE",
    pattern=(
        T.bumper,
        I(T.links, "open", brief="the bonfire is about to be lit: the crowd, the guy on top, and what's on tonight"),
        I(T.vox_pop, brief="the crowd arriving at the bonfire: what makes a good bonfire night"),
        I(T.interview, brief="Bea Kowalczyk, Station Officer at Port Wexley fire station, on bonfire and firework "
                             "safety, at the bonfire"),
        I(T.feature, brief="the guy competition: the children's guys lined up by the bonfire, and the winner chosen"),
        I(T.links, brief="the bonfire is lit and roaring: the heat, the crowd, the smell of toffee apples"),
        I(T.weather, brief="Gordon in the studio: the forecast for the fireworks and the night ahead"),
        T.ad_break,
        # The rest of the hour; the order wraps back to here. The items came in short and this went round six
        # times on 2026-11-05: with one brief each, Dev's parkin aired six times, the firework code five and the
        # volunteers with their tins four. So each has an angle for each lap (Show.item), and a person or a
        # subject is in one angle only.
        T.links,
        I(T.feature, brief=(
            "Dev Ramachandran at his stall by the bonfire, and what he has renamed his parkin to tonight",
            "the bonfire itself: how it was built, what went on it, and how long it will burn",
            "the fireworks crew behind the barrier: who sets off the display and how it is planned",
            "the oldest bonfire night anyone in the crowd remembers, from old photographs or a long memory",
            "the town's last guy, rescued from the bonfire for the museum or a shed, and who made it",
            "the lights and the sound: the generator, the tannoy and the person who runs them",
            "bonfire night at sea: the boats moored off the Salting to watch from the water",
            "the smell of the night: woodsmoke, onions and gunpowder, and where each one comes from")),
        I(T.interview, brief=(
            "someone who has helped build the town bonfire for years",
            "the person who lit the bonfire tonight, and how they were chosen",
            "a first-aider on duty: a quiet night so far, or not",
            "someone back in town for the night after years away",
            "a stallholder who isn't Dev: chestnuts, hot dogs or glow sticks",
            "a child who entered the guy competition, with a parent",
            "a ferry hand or a bus driver taking the crowd home tonight",
            "a photographer up a ladder for the picture in tomorrow's paper")),
        I(T.vox_pop, brief=(
            "children and families at the bonfire: the best bit of the night",
            "one question: the best bonfire night you remember",
            "one question: what do you eat on bonfire night",
            "one question: do you like the bangs, or do you put your fingers in your ears",
            "one question: what does your dog think of tonight",
            "one question: the cold: how many layers have you got on",
            "one question: what will you remember about tonight",
            "one question: sparkler, rocket or catherine wheel: which is the best")),
        T.ad_break,
        T.links,
        I(T.feature, brief=(
            "the volunteers who run the night: the stewards, the first-aiders and the lifeboat crew with their "
            "collecting tins",
            "the children's lantern parade round the edge of the field",
            "the clear-up: who sweeps the Salting tomorrow morning, and what they find",
            "the wildlife: the hedgehog check before the bonfire was lit, and the birds on the estuary",
            "the history of bonfire night in Port Wexley: the old rows, the bans and the years it rained off",
            "the food stalls' night: how much soup, how many hot dogs, and the queue that never ends",
            "the music: the brass band or the busker by the gate",
            "the view from the top of the sea wall, where the regulars stand every year")),
        I(T.interview, brief=(
            "a public figure off duty at the bonfire",
            "the organiser of the night, on the crowd, the money and the weather",
            "a firefighter standing by, not on safety but on what bonfire night is like for the crew",
            "someone who has been to every Port Wexley bonfire since they were a child",
            "a teenager who came with friends, and what the night is like for them",
            "a local shopkeeper who has closed early for the night",
            "a lifeboat volunteer on call tonight, watching from the edge of the crowd",
            "someone from the town's twin or a visitor on holiday, seeing a British bonfire night for the first time")),
        I(T.consumer, brief=(
            "sparklers, fireworks and toffee apples: what they cost this year, and the firework code",
            "pets on bonfire night: keeping a dog or a cat calm at home",
            "getting home: the last buses and ferries tonight, and the parking",
            "where the collecting tins' money goes, and how much last year's night raised",
            "old fireworks: what to do with any left over, and what not to do",
            "a warm coat for less: the charity shops and the market",
            "the price of a night out: what a family of four spends at the bonfire",
            "sparkler burns and smoky coats: the first aid and the washing tips for the morning after")),
        T.ad_break,
    ),
    loop_from=8,
    closing=(I(T.links, "close", brief="goodnight from the bonfire as it burns down, and what's on next"),),
    station="Coastwide at the Bonfire, live from Port Wexley's town bonfire on the Salting, on channel 7",
    tone="warm, excited and gently funny, a regional magazine out on location on a cold, smoky night",
    location="estuary",
    fireworks=("19:30", "19:50"),
    tod="night",
    bonfire=True,
)
SPECIAL_NIGHTS: dict[str, tuple[str, Show]] = {"magazine": ("Bonfire Night", BONFIRE)}


def special_night(slot: str, day: date) -> Show | None:
    """The slot's special-night show on `day`, if the calendar has its event then. NEWSROOM_SPECIAL_NIGHT=1
    makes every day a special night (for a test run), 0 none (the tests)."""
    if slot not in SPECIAL_NIGHTS:
        return None
    event, show = SPECIAL_NIGHTS[slot]
    forced = os.environ.get("NEWSROOM_SPECIAL_NIGHT", "")
    if forced in ("0", "1"):
        return show if forced == "1" else None
    return show if any(o.event.name == event for o in calendar.events_on(day)) else None


def on_location(show: Show, ts: float) -> str:
    """For the writers of a show out on location: no studio, where it is, the fireworks by the clock (the
    order can't promise which item lands at half past seven), and what follows the show."""
    hhmm = time.strftime("%H:%M", time.localtime(ts))
    out = [f"ON LOCATION: {show.station}. All of it is out there tonight: no studio, no armchair and no "
           "big-picture wall. The presenters' links, the guests (standing with Pat, not sitting) and the filmed "
           f"pieces and vox pops are all at the one place, backdrop \"{show.location}\"; only the weather comes "
           "from the studio."]
    if show.fireworks:
        start, end = show.fireworks
        # Midnight's fireworks seen from 23:45 are still to come, though "23:45" sorts after "00:00" (New Year's Eve)
        not_yet = hhmm < start or start < "12:00" <= hhmm
        out.append(f"The fireworks go up at {'midnight' if start == '00:00' else start}: not yet." if not_yet else
                   f"THE FIREWORKS ARE GOING UP OVERHEAD RIGHT NOW (until {end}): talk over them, the bangs and "
                   "the crowd's oohs." if hhmm < end else f"The fireworks are over: they went up at {start}.")
    end_ts = show_end(ts)
    out.append(f"After the programme, at {time.strftime('%H:%M', time.localtime(end_ts))}: "
               f"{show_at(end_ts).title.title()}.")
    return " ".join(out)


# A normal day, without breaking news: (start, show id), in order; the last entry at or
# before the time wins. A start is a whole hour, or "HH:MM" for a show that starts on the
# quarter. A show that isn't built yet airs its stand-in.
SCHEDULE: tuple[tuple[int | str, str], ...] = (
    (0, "overnight"),       # test card and repeats; the editor and story desk keep working, specials air
    (6, "breakfast"),       # Morning Tide on the sofa: lighter, chattier
    (9, "news"),            # the news loop through the day and the early evening
    (10, "phonein"),        # Have Your Say: Jonah Pike's news phone-in
    (11, "news"),
    (13, "quayside"),      # Quayside: the business half hour, with the fish auction's prices
    ("13:30", "news"),
    (15, "outabout"),       # Out and About: Meg Trethewey on days out, culture and food
    ("15:45", "news"),
    (16, "rockpool"),       # Rock Pool: Poppy Tregenza and Gully, children's television
    ("16:45", "news"),
    ("18:45", "sport"),     # Full Time: fifteen minutes of local sport
    (19, "magazine"),       # Coastwide: features, a studio guest, vox pops, the consumer slot
    (20, "inquiry"),        # The Inquiry: Pat Holloway on one story in depth
    ("20:30", "panel"),     # The Panel: Dana Ferris chairs three panellists on the week's news
    (21, "news"),           # the documentary airs at its first bumper
    (22, "late"),           # The Last Ferry: a monologue and long guest chats
    (23, "news"),           # the late news
)
STAND_INS: dict[str, str] = {}          # schedule slots whose show isn't built yet -> what airs instead
COUNCIL_NIGHT_OFF = ("inquiry", "panel")   # on a council night (council.py) The Chamber has their hour


def hour_min(start: int | str) -> tuple[int, int]:
    """A schedule start as (hour, minute)."""
    if isinstance(start, str):
        h, m = start.split(":")
        return int(h), int(m)
    return start, 0


def start_label(start: int | str) -> str:
    return "%02d:%02d" % hour_min(start)


SPECIAL_DAYS: dict[str, tuple[tuple, dict[str, Show]]] = {}   # event -> (its grid, its shows' versions): christmas.py
_CHANNEL7 = SCHEDULE                     # entertainment/ puts out a day of its own, with no special days in it


def special_day(day: date) -> tuple[tuple, dict[str, Show]] | None:
    """The day's own grid and versions, if the calendar has a special day then (Christmas Eve, Christmas Day,
    Boxing Day). NEWSROOM_SPECIAL_DAY names one to force for a test run, or 0 for none (the tests)."""
    if SCHEDULE is not _CHANNEL7:
        return None
    forced = os.environ.get("NEWSROOM_SPECIAL_DAY", "")
    if forced:
        return SPECIAL_DAYS.get(forced)
    names = {o.event.name for o in calendar.events_on(day)}
    return next((plan for name, plan in SPECIAL_DAYS.items() if name in names), None)


def grid_for(day: date) -> tuple:
    plan = special_day(day)
    return plan[0] if plan else SCHEDULE


def slot_at(ts: float) -> str:
    """The schedule entry at `ts`, which may be a show that isn't built yet."""
    lt = time.localtime(ts)
    at = (lt.tm_hour, lt.tm_min)
    grid = grid_for(date.fromtimestamp(ts))
    current = grid[0][1]
    for start, show_id in grid:
        if at >= hour_min(start):
            current = show_id
    if current in COUNCIL_NIGHT_OFF and council.council_night(date.fromtimestamp(ts)):
        return "chamber"
    return current


def starts(ts: float, days: int = 2) -> list[tuple[float, str]]:
    """Every schedule entry's start from the day of `ts` on, for `days` days, in order:
    (timestamp, slot). DST-safe: each is built from the calendar day."""
    day = date.fromtimestamp(ts)
    out = []
    for k in range(days):
        d = date.fromordinal(day.toordinal() + k)
        for start, slot in grid_for(d):
            h, m = hour_min(start)
            out.append((time.mktime((d.year, d.month, d.day, h, m, 0, 0, 0, -1)), slot))
    return out


# A slot two shows share in turn, by slot id: (date) -> the show id on that night, or None for the slot's own.
# Channel 8's 20:40 (entertainment/travelogue.py): the travelogue and Tideline alternate by the world's records of
# what aired, not the weekday, since the channels alternate nights.
ROTATIONS: dict = {}


def _rotated(slot: str, day: date) -> Show | None:
    f = ROTATIONS.get(slot)
    sid = f(day) if f else None
    return SHOWS.get(sid) if sid else None


def mark_ts(at: str, around: float) -> float:
    """The moment a pinned item's "HH:MM[:SS]" falls on, nearest `around`: 00:00:00 seen from 23:40 is the coming
    midnight, not the one just gone."""
    h, m, *s = (int(x) for x in at.split(":"))
    lt = time.localtime(around)
    base = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, h, m, s[0] if s else 0, 0, 0, -1))
    return min((base + d * 86400 for d in (-1, 0, 1)), key=lambda t: abs(t - around))


def show_at(ts: float) -> Show:
    slot = slot_at(ts)
    day = date.fromtimestamp(ts)
    plan = special_day(day)
    return ((plan[1].get(slot) if plan else None) or special_night(slot, day) or _rotated(slot, day)
            or SHOWS[STAND_INS.get(slot, slot)])


def show_end(ts: float) -> float:
    """When the show on air at `ts` hands over to a different one: the start of that entry."""
    now_id = show_at(ts).id
    return next((t for t, _ in starts(ts) if t > ts and show_at(t).id != now_id), ts + 24 * 3600)


def specials_air() -> bool:
    """Does the channel's day have a show that airs specials (Channel 7's news and overnight)? Channel 8's doesn't,
    so on its nights the back office makes none: on the first run (2026-11-13) a documentary and two specials
    were made for a channel that wasn't on. The story desk keeps going either way."""
    return any(s in SHOWS and SHOWS[s].airs_specials for _, s in SCHEDULE)


def special_slot(ts: float) -> float:
    """When a special finished at `ts` airs: after the first news bumper from the next top of the
    hour, so a trail can give the time. Overnight at once, after the test card: nobody to trail to."""
    if show_at(ts).id == "overnight":
        return ts
    lt = time.localtime(ts)
    top = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, lt.tm_hour, 0, 0, 0, 0, -1))
    return next((top + k * 3600 for k in range(1, 25) if show_at(top + k * 3600).airs_specials), ts)


def part_of_day(ts: float) -> str:
    """The word presenters use for the time: 'morning', 'afternoon', 'evening' or 'night'."""
    hour = time.localtime(ts).tm_hour
    if 5 <= hour < 12:
        return "morning"
    if 12 <= hour < 17:
        return "afternoon"
    if 17 <= hour < 23:
        return "evening"
    return "night"


_HOUR_WORDS = ("twelve", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven")
_FIVES = {5: "five past", 10: "ten past", 15: "quarter past", 20: "twenty past", 25: "twenty-five past",
          30: "half past", 35: "twenty-five to", 40: "twenty to", 45: "quarter to", 50: "ten to", 55: "five to"}


def _on_the_five(h: int, m: int) -> str:
    if m == 0:
        return "midnight" if h == 0 else "midday" if h == 12 else f"{_HOUR_WORDS[h % 12]} o'clock"
    return f"{_FIVES[m]} {_HOUR_WORDS[(h + (m > 30)) % 12]}"


_UNITS = ("", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
          "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty")


def said_clock(h: int, m: int) -> str:
    """Any minute as people say it: "three o'clock", "half past two", "twelve minutes to eleven"."""
    if m % 5 == 0:
        return _on_the_five(h, m)
    n = m if m < 30 else 60 - m
    words = _UNITS[n] if n <= 20 else f"twenty-{_UNITS[n - 20]}"
    return f"{words} minute{'s' if n > 1 else ''} {'past' if m < 30 else 'to'} {_HOUR_WORDS[(h + (m > 30)) % 12]}"


def spoken_time(ts: float) -> str:
    """The time as a presenter says it, worked out here: on 2026-11-07 Haiku, told 09:54, 09:57 and
    09:59, said "ten to ten" for all three. 09:59 is "coming up to ten o'clock", 09:41 "just after
    twenty to ten"."""
    t = time.localtime(ts)
    near = (t.tm_hour * 60 + t.tm_min + 2) // 5 * 5
    said = _on_the_five(*divmod(near % (24 * 60), 60))
    off = t.tm_min % 5
    return said if off == 0 else f"just after {said}" if off <= 2 else f"coming up to {said}"


def clock_line(ts: float, say_time: bool = True) -> str:
    """The time on the broadcast clock, and what it means for today's dated plans. On 2026-11-05 the
    news still said "bonfire gates open at six" at eleven at night: the prompts gave the date and
    "it is the evening", never the time, so the six o'clock start in the calendar read as to come.
    `say_time` False for a piece that may air a good while after it is written (a special): the hour still
    sets what is done and what is to come, but nobody says it. "The Name Over the Door", written at 17:05 on
    2026-11-28, opened "It is just after five past five" when it aired at 21:00 the next day."""
    lt = time.localtime(ts)
    # The overnight documentaries of 2026-11-22, written at 02:15 and 03:17 with the date and no time, told that
    # Sunday's morning as done: "By ten past eight the slip was empty" (the spinnaker trial, due at first light),
    # "The mayor came down the steps at half past ten".
    small = ""
    if lt.tm_hour < 5:
        day = time.strftime("%A", lt)
        before = time.strftime("%A", time.localtime(ts - 86400))
        # Told the hour, a special at 02:10 had the MP on the town hall stairs "just after half past one" (replay).
        small = (f" It is the small hours of {day}: {day}'s morning hasn't come yet, so nothing planned for {day} "
                 f"has happened, and nobody has been out and about in it; \"last night\" and \"yesterday\" are "
                 f"{before}. The town is asleep: anyone a piece hears from was spoken to on {before}, not at this "
                 "hour.")
    said = (f"if anyone gives the time, they say \"{spoken_time(ts)}\"" if say_time else
            "nobody says the time of day (no \"it is just after five\"): the piece may go out a while after this")
    return (f"It is {time.strftime('%H:%M', lt)} on the broadcast clock: {said}. "
            "Anything timed earlier today has already happened: "
            "tell it as done or under way, never as still to come; anything timed later today has not happened "
            f"yet: never tell it as done.{small}{day_note(ts)}")


def day_note(ts: float) -> str:
    """What sort of day it is, where the writers would otherwise assume a weekday. On Sunday 22 November 2026
    Morning Tide had parents "queuing at the gates by the Academy" at 06:07 (its brief offers "the school run"
    every morning) and the shops selling out "before nine"."""
    if special_day(date.fromtimestamp(ts)):     # Christmas Eve, Christmas Day, Boxing Day: christmas.py says what they are
        return ""
    wd = time.localtime(ts).tm_wday
    if wd == 6:
        # Not "open late (about ten)": the news read it as open until ten that night, five bulletins from 21:05 on
        # 2026-11-22.
        return (" It is Sunday: no school and no school run, no fish auction and hardly a commute; the shops on "
                "Harrow Street don't open until about ten in the morning and shut by mid-afternoon; church bells, the "
                "Sunday papers, a roast.")
    if wd == 5:                 # not the sport: a Saturday may have no game (SPORT FACTS say)
        return " It is Saturday: no school and no school run, and no fish auction; the market and the shops are open."
    # A weekday says so: Monday's Morning Tide had "the weekend is nearly here" (2026-11-23), with nothing to say not.
    if wd == 0:
        return " It is Monday: the weekend is over and the working week begins."
    if wd == 4:
        return " It is Friday: the last working day of the week; the weekend starts tomorrow."
    return (f" It is {time.strftime('%A', time.localtime(ts))}, a working day; the weekend is "
            f"{5 - wd} days off.")


def get(show_id: str | None, ts: float | None = None) -> Show:
    """The show, as it airs at `ts` if given: on Bonfire Night or at Christmas a version of it. Without the time
    the writers got the ordinary Coastwide on 2026-11-05, so not one Bonfire Night prompt said where it was."""
    if ts is not None and (on := show_at(ts)).id == show_id:
        return on
    return SHOWS.get(show_id or "", SHOWS["news"])


def next_start(show_id: str, ts: float | None = None) -> str:
    """When the show hands over, as HH:MM: for "programmes resume at" captions.

    With `ts` it is the show on air then, and the day's own grid answers: on Christmas Day breakfast is at
    seven, not six, and a Christmas show (the midnight service, the carols) isn't in SCHEDULE at all, where
    looking for it raised StopIteration and took the station off air. Without `ts`, the ordinary day's
    entry after `show_id`'s first block, or "" for a show the ordinary day doesn't have."""
    if ts is not None:
        return time.strftime("%H:%M", time.localtime(show_end(ts)))
    i = next((i for i, (_, s) in enumerate(SCHEDULE) if s == show_id), None)
    return "" if i is None else start_label(SCHEDULE[(i + 1) % len(SCHEDULE)][0])


# ------------------------------------------------------------------- clock

_offset_s = 0.0


def now() -> float:
    return time.time() + _offset_s


def set_clock(hhmm: str) -> None:
    """Pretend the local time is `hhmm` today, or "YYYY-MM-DD HH:MM" that day (a scratch run of Christmas Eve);
    the clock then runs normally from there."""
    global _offset_s
    day, _, hhmm = hhmm.strip().rpartition(" ")
    h, m = (int(x) for x in hhmm.split(":"))
    lt = time.localtime()
    y, mo, d = (int(x) for x in day.split("-")) if day else (lt.tm_year, lt.tm_mon, lt.tm_mday)
    target = time.mktime((y, mo, d, h, m, 0, 0, 0, -1))
    _offset_s = target - time.time()


def _cli() -> int:
    for start, slot in SCHEDULE:
        s = SHOWS[STAND_INS.get(slot, slot)]
        items = [as_item(e) for e in s.pattern]
        total = sum(s.target_for(i) for i in items)
        name = slot if slot == s.id else f"{slot} (not built; {s.id} stands in)"
        order = " ".join(i.type.value + (f"({i.part})" if i.part else "") for i in items)
        shape = (f"order ~{total / 60:.0f} min, wraps to item {s.loop_from}, closing ~{s.closing_s:.0f}s"
                 if s.loop_from or s.closing else f"loop ~{total / 60:.1f} min")
        print(f"{start_label(start)}  {name:<10} {s.title:<18}{' light' if s.light else ''}  cast={','.join(s.cast) or '-'}  "
              f"{shape}: {order}")
    lt = time.localtime()
    at = [time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, h, 1, 0, 0, 0, -1)) for h in range(24)]   # DST-safe
    print("by hour: " + " ".join(f"{h:02d}={show_at(ts).id[0]}" for h, ts in enumerate(at)))
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())


# Christmas Eve, Christmas Day and Boxing Day: their programmes and their days. christmas.py needs the shows
# above, so it comes last, and registers itself in SHOWS and SPECIAL_DAYS when it has loaded (whichever of
# the two is imported first).
from . import christmas  # noqa: E402,F401
# New Year's Eve and New Year's Day, the same way (newyear.py, docs/NEW_YEAR.md).
from . import newyear  # noqa: E402,F401
