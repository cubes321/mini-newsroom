"""The soap engine (entertainment/soap.py) playing Marina Row: an episode planned in the back office, its scenes
written to the plan, and nothing of its fiction reaching the town. The model is stubbed: no network."""
from __future__ import annotations

import time
from datetime import date, timedelta

import pytest

import entertainment
from entertainment import soap
from entertainment.marina_row import MARINA_ROW as M
from newsroom import llm, locations, player, scenes, schedule, talk, world as world_mod, writers
from newsroom.models import Segment, SegmentType as T

CHARS = list(M.characters)


def _at(h, m=0):
    lt = time.localtime()
    return time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, h, m, 0, 0, 0, -1))


@pytest.fixture
def channel():
    undo = entertainment.use()
    yield
    undo()


def _arc():
    return soap.Arc.model_validate({"turning_point": "Queenie finds the letter in episode 4", "storylines": [
        {"name": "The pontoon", "characters": ["Davey Kernick", "Tristan Lockwood"],
         "beats": [f"pontoon beat {i}" for i in range(soap.ARC_EPISODES)]},
        {"name": "Kerra's secret", "characters": ["Kerra Kernick", "Queenie Kernick"],
         "beats": [f"secret beat {i}" for i in range(soap.ARC_EPISODES)]}]})


def test_a_long_turning_point_is_asked_short_given_room_and_only_then_cut_at_a_word():
    """Cut at 200, one reached the creative editor ending "and…", and the arc was sent back for an unfinished
    sentence (the first night on air, 2026-11-14)."""
    data = _arc().model_dump()
    fits = "Episode 5: " + "Queenie walks into The Loft and finds Kerra behind the pass, " * 4 + "and says nothing."
    assert 200 < len(fits) <= 320
    assert soap.Arc.model_validate(data | {"turning_point": fits}).turning_point == fits
    long = soap.Arc.model_validate(data | {"turning_point": "Queenie finds Kerra behind the pass " * 12}).turning_point
    assert len(long) <= 320 and long.endswith("…") and not long[:-1].endswith(" ")
    assert "thirty words" in soap.Arc.model_fields["turning_point"].description


def _episode(**kw):
    sets = ["marina_mermaid", "marina_loft", "marina_kitchen", "marina_row", "marina_mermaid", "marina_loft",
            "marina_kitchen", "marina_mermaid", "marina_row"]
    who = [["Sal Annear", "Davey Kernick"], ["Harriet Lockwood", "Kerra Kernick"],
           ["Queenie Kernick", "Davey Kernick", "Kerra Kernick"], ["Davey Kernick", "Tristan Lockwood"],
           ["Sal Annear", "Queenie Kernick"], ["Harriet Lockwood", "Kerra Kernick"],
           ["Davey Kernick", "Queenie Kernick"], ["Tristan Lockwood", "Sal Annear"],
           ["Queenie Kernick", "Harriet Lockwood"]]
    assert len(sets) == len(who) == soap.SCENES
    return soap.Episode.model_validate({
        "title": "The Apron", "cliffhanger": "Will Queenie tell Davey?", "last_line": "Not one word to your father.",
        "said_by": "Queenie Kernick", "summary": "Davey hears of the petition; Queenie sees Kerra at The Loft.",
        "scenes": [{"set": s, "characters": w, "knows": "nobody knows yet", "beats": f"beat of scene {i + 1}",
                    "ends_on": f"end of scene {i + 1}"} for i, (s, w) in enumerate(zip(sets, who))],
        "spares": [{"set": "marina_mermaid", "characters": ["Sal Annear", "Tristan Lockwood"], "knows": "nothing new",
                    "beats": f"spare beat {i + 1}", "ends_on": "a laugh"} for i in range(soap.SPARES_MIN)], **kw})


def test_a_long_knows_keeps_the_episode_whole_and_only_a_runaway_one_is_cut_at_a_word():
    """The 2026-12-15 scratch evening's seasonal episode was thrown away, and the stand-in aired, for one scene's
    knows of 249 characters against 240: 5 of 20 logged plans failed so, the longest knows 265."""
    knows = ("Queenie knows the figure, because Davey told her, and that it would clear the loan; she doesn't know how "
             "far behind he is. Harriet's hamper sits unopened on the oilcloth. Kerra has gone back out. Queenie has a "
             "price for the loft and has not said it.")
    assert len(knows) == 249
    ep = _episode()
    scenes = [s.model_dump() for s in ep.scenes]
    scenes[8]["knows"] = knows
    assert _episode(scenes=scenes).scenes[8].knows == knows
    scenes[8]["knows"] = "Queenie knows about the loft and Kerra's apron " * 12
    cut = _episode(scenes=scenes).scenes[8].knows
    assert len(cut) <= 320 and cut.endswith("…") and not cut[:-1].endswith(" ")


def test_a_long_summary_keeps_the_episode_whole_and_only_a_runaway_one_is_cut_at_a_word():
    """A summary of 691 characters against 600 threw away the best of eight replayed episode-5 plans (2026-12-15);
    1 of 27 logged plans failed so, and the median summary is 541."""
    summary = ("Kerra tells Davey that she herself will be behind the green door at number nine, a school friend's "
               "empty house where she'll sleep after a late Saturday shift; Davey will knock and say little. Davey "
               "admits to Sal he is three months behind on the boat's loan, and she quietly offers help, which he "
               "refuses too fast. He asks Queenie to think about selling; she is furious and says the loft is all she "
               "has left of his father. Harriet gives Kerra a Saturday double and nearly gives her away to Queenie, who "
               "tells Kerra she has put 'just the Loft' by. Sal refuses to lie for Tamsin. Tristan lets slip that "
               "Harriet thinks only Queenie's name would carry the Row. Queenie questions Sal about Tamsin.")
    assert len(summary) == 691
    assert _episode(summary=summary).summary == summary
    cut = _episode(summary="Davey owes the bank and Sal offers her savings from the tin. " * 20).summary
    assert len(cut) <= 800 and cut.endswith("…") and not cut[:-1].endswith(" ")


def _stub(monkeypatch, scene=None, fail=False):
    seen = []

    def complete_json(task, schema, system, user, **kw):
        seen.append((task, schema, system, user))
        if fail:
            raise llm.LLMError("down")
        if schema is soap.Arc:
            return _arc()
        if schema is soap.Episode:
            return _episode()
        return scene(schema)
    monkeypatch.setattr(llm, "complete_json", complete_json)
    return seen


def test_marina_row_follows_wits_bare_and_never_wraps_onto_a_scene(channel):
    assert schedule.show_at(_at(20, 25)).id == "marina" and schedule.show_end(_at(20, 25)) == _at(20, 40)
    sh = schedule.get("marina")
    assert sh.loop_from == soap.SCENES + 1 and sh.item(1).type is T.bumper and sh.item(1).brief == "titles"
    loop = [sh.item(pos) for pos in range(sh.loop_from, len(sh.pattern))]          # the spare minutes, once
    briefs = [it.brief for it in loop if it.type is T.interview]
    assert briefs == ["{x%d}" % k for k in range(1, soap.SPARES + 1)] and sh.trails    # never one twice, no wrap
    assert [it.type for it in loop[:4]] == [T.interview] * 3 + [T.ad_break]           # three side scenes, a break
    # The cliffhanger, then the credits (2026-12-15), and the trails after them
    assert [(it.type, it.brief) for it in sh.closing] == [(T.interview, "{s%d}" % soap.SCENES), (T.bumper, "credits")]
    assert sh.trails_last
    assert "marina" in player.BARE_SHOWS and "marina" in writers.FICTION_SHOWS and player.SEATS["marina"] == 3
    assert world_mod.PINNED_VOICES["Queenie Kernick"] == ("bf_trethowan", 1.0, "b")
    assert scenes.PINNED_LOOKS["Sal Annear"] == M.characters["Sal Annear"].look


def test_undo_leaves_no_soap_behind():
    undo = entertainment.use()
    undo()
    assert not world_mod.PINNED_VOICES and not scenes.PINNED_LOOKS
    assert "marina" not in player.BARE_SHOWS and "marina" not in writers.FICTION_SHOWS
    assert "marina" not in schedule.SHOWS and "marina_row" not in locations.BY_ID


def test_an_episode_is_planned_once_and_its_actors_join_the_town_not_its_characters(channel, monkeypatch):
    w = world_mod.seed()
    seen = _stub(monkeypatch)
    ep = soap.commission(w, M)
    assert [s[1] for s in seen] == [soap.Arc, soap.Episode] and seen[0][0] == soap.TASK
    assert not ep["stand_in"] and ep["number"] == 1 and soap.booked(w, M) is ep
    assert "THE FIRST ARC" in seen[0][3] and "nothing yet" in seen[1][3]
    for p in M.cast:
        assert w.person_by_name(p.character) is None                       # fiction
        actor = w.person_by_name(p.actor)
        assert actor is not None and actor.voice == p.voice and "Marina Row" in actor.role


def test_a_plan_that_names_a_stranger_or_a_set_we_dont_have_gives_way_to_the_stand_in(channel, monkeypatch):
    w = world_mod.seed()
    bad = _episode()
    bad.scenes[2].characters = ["Queenie Kernick", "Helen Strand"]          # a real resident in the fiction
    monkeypatch.setattr(llm, "complete_json", lambda task, schema, *a, **k: _arc() if schema is soap.Arc else bad)
    ep = soap.commission(w, M)
    assert ep["stand_in"] and ep["title"] == M.stand_in[0] and len(ep["scenes"]) == soap.SCENES


def test_the_last_scene_carries_the_cliffhanger_line_and_each_scene_its_place(channel, monkeypatch):
    w = world_mod.seed()
    _stub(monkeypatch)
    soap.commission(w, M)
    first = soap.brief_for(w, M, "{s1}")
    assert "The Mermaid" in first and "Sal Annear, Davey Kernick" in first and "beat of scene 1" in first
    last = soap.brief_for(w, M, "{s%d}" % soap.SCENES)
    assert "LAST scene" in last and "Not one word to your father." in last


def _scene_reply(lines):
    def reply(schema):
        return schema.model_validate({"headline": "Davey hears about the pontoon", "lower_third": "Marina Row",
                                      "thread_id": None, "lines": lines})
    return reply


def test_a_scene_leaves_the_town_as_it_was(channel, monkeypatch):
    w = world_mod.seed()
    _stub(monkeypatch)
    soap.commission(w, M)
    people, headlines = len(w.people), list(w.headlines)
    _stub(monkeypatch, _scene_reply([
        {"speaker": "guest", "guest_name": "Sal Annear", "text": "You've heard, then.",
         "guest_memory": "x"},
        {"speaker": "guest", "guest_name": "Davey Kernick", "text": "Heard what?"},
        {"speaker": "guest", "guest_name": "Sal Annear", "text": "The petition. Your moorings, Davey."},
        {"speaker": "guest", "guest_name": "Davey Kernick", "text": "Over my dead body."}]))
    seg = Segment(slot_id=3, type=T.interview, show="marina", brief="{s1}", target_s=170)
    writers.script_segment(seg, w)
    assert [l.guest_name for l in seg.lines] == ["Sal Annear", "Davey Kernick", "Sal Annear", "Davey Kernick"]
    assert seg.work["set"] == "marina_mermaid" and seg.work["seats"] == ["Sal Annear", "Davey Kernick"]
    assert len(w.people) == people and w.headlines == headlines and seg.thread_id is None
    entry = w.archive[-1]
    assert entry["fiction"] and entry["text"] == "" and entry["people"] == [] and "guest" not in entry
    assert w.search_archive("petition moorings Davey") == []
    assert "Sal Annear" in soap.tonight(w, M)["written"]["0"]              # the scenes after it see what it said


def test_with_the_model_down_a_scene_is_still_tonights_people_and_the_town_is_untouched(channel, monkeypatch):
    w = world_mod.seed()
    _stub(monkeypatch)
    soap.commission(w, M)
    people, headlines = len(w.people), list(w.headlines)
    _stub(monkeypatch, fail=True)
    seg = Segment(slot_id=9, type=T.interview, show="marina", brief="{s%d}" % soap.SCENES, target_s=100)
    writers.script_segment(seg, w)
    assert {l.guest_name for l in seg.lines} <= {"Queenie Kernick", "Harriet Lockwood"}
    assert seg.lines[-1].text == "Not one word to your father." and seg.lines[-1].guest_name == "Queenie Kernick"
    assert len(w.people) == people and w.headlines == headlines and w.archive[-1]["fiction"]


def test_a_scene_with_someone_who_isnt_in_it_is_not_aired(channel, monkeypatch):
    w = world_mod.seed()
    _stub(monkeypatch)
    soap.commission(w, M)
    _stub(monkeypatch, _scene_reply([
        {"speaker": "guest", "guest_name": "Sal Annear", "text": "Evening."},
        {"speaker": "guest", "guest_name": "Davey Kernick", "text": "Evening, Sal."},
        {"speaker": "guest", "guest_name": "Sal Annear", "text": "Usual?"},
        {"speaker": "guest", "guest_name": "Harriet Lockwood", "text": "I'm not in this scene."}]))
    seg = Segment(slot_id=3, type=T.interview, show="marina", brief="{s1}", target_s=170)
    writers.script_segment(seg, w)
    assert "Harriet Lockwood" not in {l.guest_name for l in seg.lines}          # the stand-in scene instead


def test_a_scene_with_someone_who_isnt_in_it_is_asked_for_once_more_first(channel, monkeypatch):
    """A near miss gets a second ask, told who is in the scene, as the TV movie's scenes do."""
    w = world_mod.seed()
    _stub(monkeypatch)
    soap.commission(w, M)
    good = [{"speaker": "guest", "guest_name": n, "text": t} for n, t in (
        ("Sal Annear", "Evening."), ("Davey Kernick", "Evening, Sal."), ("Sal Annear", "Usual?"),
        ("Davey Kernick", "Go on then."))]
    bad = good[:3] + [{"speaker": "guest", "guest_name": "Harriet Lockwood", "text": "I'm not in this scene."}]
    asked = []

    def complete_json(task, schema, system, user, **kw):
        asked.append(user)
        return _scene_reply(bad if len(asked) == 1 else good)(schema)
    monkeypatch.setattr(llm, "complete_json", complete_json)
    seg = Segment(slot_id=3, type=T.interview, show="marina", brief="{s1}", target_s=170)
    writers.script_segment(seg, w)
    assert [l.text for l in seg.lines] == [l["text"] for l in good]
    assert len(asked) == 2 and "not Harriet Lockwood" in asked[1] and "Davey Kernick" in asked[1]


def test_characters_speak_in_their_actors_voices(channel):
    w = world_mod.seed()
    assert w.voice_for("guest", "Davey Kernick") == "bm_carthew" and w.lang_for("guest", "Davey Kernick") == "b"
    assert w.speed_for("guest", "Davey Kernick") == 1.0 and w.age_for("guest", "Davey Kernick") is None


def test_the_town_talks_about_a_cliffhanger_only_once_its_episode_has_aired(channel, monkeypatch):
    w = world_mod.seed()
    _stub(monkeypatch)
    ep = soap.commission(w, M)
    today = date.fromisoformat(w.last_date)
    tomorrow = today + timedelta(days=1)
    assert talk.soap(w, tomorrow) == []                                       # planned, not shown
    w.record_aired("interview", "Queenie sees", None, "", show="marina", brief=ep["last_brief"], fiction=True)
    said = talk.soap(w, tomorrow)
    assert said and "Will Queenie tell Davey?" in said[0] and "Marina Row" in said[0]
    assert "Not one word" not in said[0]                                      # the question, never the line
    assert talk.soap(w, today) == []                                          # tonight's: not yet the town's
    assert "Will Queenie tell Davey?" in talk.line(w, tomorrow)
    w.last_date = tomorrow.isoformat()
    _stub(monkeypatch)
    seen = _stub(monkeypatch)
    soap.commission(w, M)
    assert "THE LAST CLIFFHANGER (answer it tonight): Will Queenie tell Davey?" in seen[-1][3]
    assert "Episode 1" in seen[-1][3]                                          # previously: the aired one


def test_an_aired_episode_stays_aired_when_the_archive_has_moved_on(channel, monkeypatch):
    """The archive keeps about two and a half nights: by the fourth Channel 8 night episode 1 had left it, the arc
    stopped moving on and "previously" forgot it. The last scene going out stamps the episode itself."""
    w = world_mod.seed()
    _stub(monkeypatch)
    ep = soap.commission(w, M)
    assert "marina" in player.AIRED_HOOKS
    player.AIRED_HOOKS["marina"](Segment(slot_id=3, type=T.interview, show="marina", brief="{s2}", target_s=170), w)
    assert not ep.get("aired")                                                # a scene, not the last one
    player.AIRED_HOOKS["marina"](Segment(slot_id=9, type=T.interview, show="marina", brief=ep["last_brief"],
                                         target_s=170), w)
    assert ep["aired"] and w.archive == []                                    # nothing of it in the archive at all
    tomorrow = date.fromisoformat(w.last_date) + timedelta(days=1)
    assert "Will Queenie tell Davey?" in talk.soap(w, tomorrow)[0]
    w.last_date = tomorrow.isoformat()
    seen = _stub(monkeypatch)
    soap.commission(w, M)
    assert "Episode 1" in seen[-1][3] and [s[1] for s in seen] == [soap.Episode]   # previously; the arc is in hand


def test_a_scene_is_drawn_bare_on_its_own_set(channel):
    import pygame
    from newsroom.player import View

    pygame.init()
    v = View(mode="studio", show="marina", set="interview", set_id="marina_kitchen", bare=True,
             people=[("guest", "Queenie Kernick"), ("guest", "Kerra Kernick")], speaker="guest",
             guest_name="Queenie Kernick", lower_third=("Queenie Kernick", "Port Wexley"), ticker=["x"])
    assert scenes._interview_set(v) == "marina_kitchen"
    marks = scenes._interview_marks(v)
    assert [m[2] for m in marks] == [M.sets["marina_kitchen"][2]["a"], M.sets["marina_kitchen"][2]["b"]]
    canvas = pygame.Surface((320, 180))
    scenes.render(canvas, v, 1.0)                                             # no lower third, ticker or clock to fail


def test_a_scene_that_starts_before_its_slot_is_still_bare_on_its_set_with_its_cast_seated(channel, monkeypatch):
    """The model-off scratch run (2026-11-13): Wits came in short, the soap began at 20:18, and its scenes wore the
    quiz's captions and ticker, because the view took 'bare' from the show scheduled that minute."""
    from newsroom.buffer import Buffer
    from newsroom.models import Line
    from newsroom.player import Player

    w = world_mod.seed()
    monkeypatch.setattr(schedule, "now", lambda: _at(20, 18))
    assert schedule.show_at(_at(20, 18)).id == "wits"
    pl = Player(Buffer(), w, producer=None, audio=False)
    seg = Segment(slot_id=4, type=T.interview, show="marina", brief="{s1}", target_s=170, headline="Davey hears",
                  work={"set": "marina_mermaid", "seats": ["Sal Annear", "Davey Kernick"]},
                  lines=[Line(speaker="guest", text="Heard, then?", guest_name="Sal Annear", duration_s=2.0,
                              mouth_env=[0.5] * 40),
                         Line(speaker="guest", text="Heard what?", guest_name="Davey Kernick", duration_s=2.0,
                              mouth_env=[0.5] * 40)])
    pl.current, pl.line_idx = seg, 0
    pl.seg_start = pl.line_start = _at(20, 18) - 0.5
    v = pl.view()
    assert v.bare and v.set_id == "marina_mermaid" and v.show == "marina"
    assert v.people == [("guest", "Sal Annear"), ("guest", "Davey Kernick")]
    pl._start(seg, _at(20, 18))
    assert all(show != "marina" for show, _ in pl.ticker)                    # its headlines never join the ticker


def test_spare_minutes_go_to_side_scenes_then_quiet_moments_never_a_planned_scene_again(channel, monkeypatch):
    """The model-off scratch run (2026-11-13): five short scenes in a minute, then adverts for twenty until the
    cliffhanger. Spare minutes are side scenes now, three to a break; past the plan's, a quiet moment in the pub."""
    w = world_mod.seed()
    _stub(monkeypatch)
    soap.commission(w, M)
    spare = soap.brief_for(w, M, "{x2}")
    assert "SHORT SIDE SCENE" in spare and "spare beat 2" in spare and "LAST scene" not in spare
    quiets = [soap.brief_for(w, M, "{x%d}" % (soap.SPARES_MIN + k)) for k in (1, 2, 3)]   # past the plan's own
    assert all("quiet moment" in q for q in quiets) and len({q.split(". In it:")[0] for q in quiets}) == 3
    _stub(monkeypatch, fail=True)
    seg = Segment(slot_id=12, type=T.interview, show="marina", brief="{x3}", target_s=100)
    writers.script_segment(seg, w)
    assert {l.guest_name for l in seg.lines} <= {"Sal Annear", "Tristan Lockwood"} and seg.work["set"] == "marina_mermaid"
    assert "x2" in soap.tonight(w, M)["written"]


def test_a_scenes_doubled_names_directions_and_self_address_are_mended_before_it_airs(channel, monkeypatch):
    """The 2026-11-14 night and rehearsal: a scene written "Queenie: Well, go on then", "Sal reads the last clause
    twice" and "Sliding it back under the teapot" spoken aloud, and Harriet calling herself by name."""
    w = world_mod.seed()
    _stub(monkeypatch)
    soap.commission(w, M)
    _stub(monkeypatch, _scene_reply([
        {"speaker": "guest", "guest_name": "Sal Annear", "text": "Sal: You've heard, then."},
        {"speaker": "guest", "guest_name": "Sal Annear", "text": "Davey: Heard what, Sal. (He puts the glass down.)"},
        {"speaker": "guest", "guest_name": "Sal Annear", "text": "Sal reads the last clause twice: the moorings."},
        {"speaker": "guest", "guest_name": "Davey Kernick", "text": "Sliding it back under the beer mat, where she'll "
                                                                    "never look."},
        {"speaker": "guest", "guest_name": "Sal Annear", "text": "Sal, the petition takes your moorings, Davey."},
        {"speaker": "guest", "guest_name": "Davey Kernick", "text": "Coming up. Over my dead body."},
        {"speaker": "guest", "guest_name": "Sal Annear", "text": "Morning, then."}]))
    seg = Segment(slot_id=3, type=T.interview, show="marina", brief="{s1}", target_s=170)
    writers.script_segment(seg, w)
    assert [(l.guest_name, l.text) for l in seg.lines] == [
        ("Sal Annear", "You've heard, then."),
        ("Davey Kernick", "Heard what, Sal."),                                     # the name took the line, the aside went
        ("Sal Annear", "The petition takes your moorings, Davey."),
        ("Davey Kernick", "Coming up. Over my dead body."),
        ("Sal Annear", "Morning, then.")]


def test_the_writers_are_told_family_ties_and_that_a_scene_ends_on_a_line_or_a_look(channel, monkeypatch):
    w = world_mod.seed()
    seen = _stub(monkeypatch)
    soap.commission(w, M)
    plan_user = next(u for _, schema, _, u in seen if schema is soap.Episode)
    assert 'Davey calls Queenie "Mum"' in plan_user
    assert "never an action" in soap.Scene.model_fields["ends_on"].description
    assert "only what is said reaches the screen" in soap.brief_for(w, M, "{s2}")
    assert 'Davey calls Queenie "Mum"' in soap.for_prompt(w, M)


def test_tidy_keeps_answers_auxiliaries_and_the_planned_last_line():
    from newsroom.models import PanelScript

    def mend(lines, keep=""):
        s = PanelScript.model_validate({"headline": "Sal and Queenie", "lower_third": "Marina Row", "thread_id": None, "lines": [
            {"speaker": "guest", "guest_name": who, "text": t} for who, t in lines]})
        soap.tidy(s, ["Sal Annear", "Queenie Kernick"], CHARS, keep)
        return [l.text for l in s.lines]
    said = [("Sal Annear", "What are you doing out here?"), ("Queenie Kernick", "Putting the bins out."),
            ("Sal Annear", "Sal is not daft, Queenie."), ("Queenie Kernick", "Queenie knows best, and you know it."),
            ("Sal Annear", "Sal reads the letter twice.")]
    assert mend(said) == [t for _, t in said[:4]]                         # only the real direction goes
    assert mend(said, keep="Sal reads the letter twice.") == [t for _, t in said]   # the planned last line stays


def test_tonights_order_has_the_plans_side_scenes_and_no_quiet_moment(channel, monkeypatch):
    """2026-12-04: the plan booked seven side scenes, and the stock quiet moments after them brought back the
    weather at The Mermaid and the photograph box, both banned by the editor. The order now has as many side scenes as
    the plan booked, then the channel's trails (Show.trails)."""
    w = world_mod.seed()
    _stub(monkeypatch)
    soap.commission(w, M)
    ep = soap.booked(w, M)
    assert len(ep["spares"]) == soap.SPARES_MIN                                # the fewest a plan gives
    monkeypatch.setattr(world_mod, "current", lambda: w)
    sh = schedule.TONIGHT[M.id](schedule.SHOWS[M.id])
    briefs = [schedule.as_item(e).brief for e in sh.pattern]
    assert [b for b in briefs if b.startswith("{x")] == ["{x%d}" % k for k in range(1, soap.SPARES_MIN + 1)]
    assert sh.trails and sh.whole_order and sh.closing[0].brief == "{s%d}" % soap.SCENES
    scenes = [soap._scene(ep, M, b) for b in briefs if b.startswith("{x")]
    assert not any("quiet moment" in sc["beats"] for sc, _, _ in scenes)
    assert [schedule.as_item(e).type for e in sh.pattern][-1] is T.interview      # no break before the trails
    # Not booked yet as the show starts: the order as it stands, nine side scenes, a quiet moment for any past the plan
    w.soaps[M.id]["episodes"] = []
    assert schedule.TONIGHT[M.id](schedule.SHOWS[M.id]) is schedule.SHOWS[M.id]
    assert len(M.quiet) >= soap.QUIET_NEEDED


def test_marina_row_ends_on_its_cliffhanger_and_credits_with_the_trails_after_them_by_twenty_to_nine(channel,
                                                                                                    monkeypatch):
    """At the lengths of 2026-12-04 (scenes 33-95 s, side scenes about 50), the titles, the plan's seven side scenes,
    the cliffhanger scene, the credits, and the trails after them (Show.trails_last, 2026-12-15: before then the
    trails came first and the episode seemed to end five minutes early), done by 20:40."""
    from newsroom.buffer import Buffer
    from newsroom.producer import Producer

    w = world_mod.seed()
    _stub(monkeypatch)
    soap.commission(w, M)
    ep = soap.booked(w, M)
    ep["spares"] = (ep["spares"] * 2)[:7]
    monkeypatch.setattr(world_mod, "current", lambda: w)
    p = Producer(Buffer(), 600, start_ts=_at(20, 20))
    segs, ended = [], None
    for _ in range(60):
        ts = p.cursor_ts
        seg = p.plan_one()
        if seg.show != M.id:
            ended = ts
            break
        segs.append(seg)
        p.cursor_ts = ts + ({T.ad_break: seg.target_s, T.bumper: seg.target_s if seg.brief else 6}.get(seg.type)
                            or (66 if seg.brief.startswith("{s") else 50))
    assert ended is not None and abs(ended - _at(20, 40)) <= 60
    assert segs[1].brief == "titles"
    assert [s.brief for s in segs if s.brief.startswith("{x")] == ["{x%d}" % k for k in range(1, 8)]
    assert [s.brief for s in segs[-3:]] == ["{s%d}" % soap.SCENES, "credits", "trails"]
    assert segs[-1].part == "trails" and segs[-1].work["fill_to"] == _at(20, 40)


def test_a_series_with_few_quiet_moments_asks_the_one_that_comes_round_to_differ(channel, monkeypatch):
    from dataclasses import replace

    few = replace(M, quiet=M.quiet[:2])
    w = world_mod.seed()
    _stub(monkeypatch)
    soap.commission(w, M)
    ep = soap.booked(w, M)
    n = soap.SPARES_MIN
    first, again = soap._scene(ep, few, "{x%d}" % (n + 1))[0], soap._scene(ep, few, "{x%d}" % (n + 3))[0]
    assert first["set"] == again["set"] and "earlier tonight" in again["beats"] and "earlier" not in first["beats"]


def test_every_planned_scene_airs_before_the_cliffhanger_even_when_the_scenes_run_long(channel):
    """2026-11-19: nine scenes of about 100 s, and the producer closes a show for time. Scenes running half as long
    again would have cut the last planned ones; a soap's whole order airs (Show.whole_order), then the cliffhanger."""
    from newsroom.buffer import Buffer
    from newsroom.producer import Producer

    for factor in (1.0, 1.5):
        p = Producer(Buffer(), 600, start_ts=_at(20, 20))
        briefs = []
        for _ in range(60):
            ts = p.cursor_ts
            seg = p.plan_one()
            if seg.show != "marina":
                break
            briefs.append(seg.brief)
            p.cursor_ts = ts + seg.target_s * (1.0 if seg.type in (T.bumper, T.ad_break) else factor)
        planned = [b for b in briefs if b and b.startswith("{s")]
        assert planned == ["{s%d}" % k for k in range(1, soap.SCENES + 1)], (factor, briefs)
        end = briefs.index("credits")
        assert briefs[end - 1] == "{s%d}" % soap.SCENES and briefs[end + 1:] in ([], ["trails"])


def test_a_season_near_tonight_reaches_the_episode_planner_and_none_otherwise(channel, monkeypatch):
    """Seasonal episodes (the user, 2026-12-14): the country's occasions, never the town's own events."""
    w = world_mod.seed()
    w.last_date = "2026-12-14"
    seen = _stub(monkeypatch)
    soap.commission(w, M)
    episode_user = seen[1][3]
    assert "THE SEASON: Christmas is in 11 days (Friday 25 December)" in episode_user
    assert "THE SEASON" not in seen[0][3]                       # the arc is planned as before

    w2 = world_mod.seed()
    w2.last_date = "2026-12-13"                                 # a day before the build-up
    seen = _stub(monkeypatch)
    soap.commission(w2, M)
    assert "THE SEASON" not in seen[1][3]


def test_the_seasons_edges_and_the_turn_of_the_year():
    assert "Christmas is tomorrow" in soap.season(date(2026, 12, 24))
    assert "Christmas is yesterday" in soap.season(date(2026, 12, 26))
    assert soap.season(date(2026, 12, 27)).startswith("\n\nTHE SEASON: New Year's Eve is in 4 days")
    assert "New Year's Eve is yesterday" in soap.season(date(2027, 1, 1))     # last year's, across the turn
    assert soap.season(date(2027, 1, 2)) == ""
    assert "Bonfire Night is in 3 days" in soap.season(date(2026, 11, 2))
    assert soap.season(date(2026, 11, 1)) == "" and soap.season(date(2026, 11, 6)) == ""
    assert "Easter is today (Sunday 28 March)" in soap.season(date(2027, 3, 28))
    assert "Mothering Sunday is today (Sunday 7 March)" in soap.season(date(2027, 3, 7))


def test_the_scene_writers_hear_of_the_season_the_plan_was_told_of(channel, monkeypatch):
    """Their TOWN CALENDAR says nothing is on in town and to make up no festival: the season says why it may be felt."""
    w = world_mod.seed()
    w.last_date = "2026-12-20"
    _stub(monkeypatch)
    soap.commission(w, M)
    assert "THE SEASON: Christmas, as the plan has it" in soap.for_prompt(w, M)
    w2 = world_mod.seed()
    w2.last_date = "2026-12-01"
    _stub(monkeypatch)
    soap.commission(w2, M)
    assert "THE SEASON" not in soap.for_prompt(w2, M)

