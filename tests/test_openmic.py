"""Open Mic at the Harbour Lights (entertainment/openmic.py), Channel 8's stand-up at 22:30: the slot, the booking,
the checks, and the room's laughs lifted off the script and laid back in as lines of their own. No network: the
model and the voices are stubbed."""
from __future__ import annotations

import time
from datetime import date

import numpy as np
import pytest
import soundfile as sf

import entertainment
from entertainment import creative, highwater_show, movie_night, openmic
from newsroom import assets, llm, schedule, tts, workers, world as world_mod, writers
from newsroom.models import GuestLine, InterviewScript, Line, Segment, SegmentType as T
from newsroom.tts import SynthResult


def _at(h, m=0):
    lt = time.localtime()
    return time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, h, m, 0, 0, 0, -1))


@pytest.fixture
def channel():
    undo = entertainment.use()
    yield
    undo()


def _town():
    """The seeded town, with the residents a real one has: the seed has one with a job."""
    w = world_mod.seed()
    for n, r in (("Bridie Kellaway", "cook at the Crown, Saltby"), ("Oscar Lindqvist", "tide reader at the harbour office"),
                 ("Sybil Marr", "ladder hire, Quay Street"), ("Ernie Polwhele", "retired crabber")):
        w.ensure_person(n, r, "resident")
    return w


def _booking(locals_, name="Gavin Treloar"):
    bits = [{"premise": f"set-up {i}", "punch": f"punchline {i}", "tag": f"tag {i}"} for i in range(openmic.BITS[0])]
    act = {"persona": "deadpan, eyes on the floor", "bits": bits, "closer": "a callback"}
    return openmic.OpenMicBooking.model_validate({
        "locals": [{"name": x["name"], **act} for x in locals_],
        "headliner": {"name": name, "home": "Exeter", **act},
        "des": ["gag one", "gag two", "gag three"]})


def _stub(monkeypatch, name="Gavin Treloar", fail=False):
    seen = []

    def complete_json(task, schema, system, user, **kw):
        seen.append((task, schema, system, user))
        if fail or schema is not openmic.OpenMicBooking:
            raise llm.LLMError("down")
        drawn = [line.split(",")[0].strip("- ").strip() for line in user.split("\n")[1:1 + openmic.LOCALS]]
        return _booking([{"name": n} for n in drawn], name)
    monkeypatch.setattr(llm, "complete_json", complete_json)
    return seen


def _seg(brief, **kw):
    return Segment(slot_id=kw.pop("slot_id", 950), type=kw.pop("type", T.interview), show=openmic.SHOW, brief=brief, target_s=300, **kw)


# ------------------------------------------------------------------ the slot

def test_the_stand_up_follows_the_film_and_the_closedown_moves_to_eleven(channel, monkeypatch):
    monkeypatch.setattr(movie_night, "tonight", lambda day: "a-film")
    assert schedule.show_at(_at(22, 31)).id == "openmic"
    assert schedule.show_end(_at(22, 31)) == _at(23, 0)
    assert schedule.show_at(_at(23, 1)).id == "closedown"


def test_on_a_night_with_no_film_the_stand_up_doesnt_come_back_after_the_test_card(channel, monkeypatch):
    monkeypatch.setattr(movie_night, "tonight", lambda day: None)
    assert schedule.show_at(_at(21, 30)).id == "closedown"
    assert schedule.show_at(_at(22, 31)).id == "closedown"


def test_the_half_hour_plans_every_act_then_trails_then_des_closes_by_eleven(channel, monkeypatch):
    """Through the producer, as on air: a trails show's backup sits past loop_from, and loop_from at the order's end
    divided by zero as the producer looked one item ahead (2026-12-14)."""
    from newsroom.buffer import Buffer
    from newsroom.producer import Producer

    monkeypatch.setattr(movie_night, "tonight", lambda day: "a-film")
    p = Producer(Buffer(), horizon_s=10 ** 6, start_ts=_at(22, 30))
    plan = []
    for _ in range(60):
        seg = p.plan_one()
        plan.append(seg)
        if seg.show == "closedown":
            break
    mine = [s for s in plan if s.show == "openmic"]
    briefs = [s.brief for s in mine if s.type is T.interview]
    assert briefs[:4] == ["{act1}", "{act2}", "{act3}", "{act4}"]          # every act, in order, whatever the time
    assert (mine[-1].type, mine[-1].part) == (T.links, "close")
    assert [s.part for s in mine].count("trails") <= 1
    assert plan[-1].show == "closedown" and abs(plan[-1].nominal_start_ts - _at(23, 0)) < 5 * 60
    # after a film that ran over: still every act (Show.whole_order), the closedown late rather than a set cut
    p = Producer(Buffer(), horizon_s=10 ** 6, start_ts=_at(22, 48))
    late = []
    for _ in range(60):
        seg = p.plan_one()
        late.append(seg)
        if seg.show == "closedown":
            break
    assert [s.brief for s in late if s.type is T.interview][:4] == ["{act1}", "{act2}", "{act3}", "{act4}"]


def test_undo_leaves_no_stand_up_behind(monkeypatch):
    undo = entertainment.use()
    w = _town()
    _stub(monkeypatch)
    openmic.commission(w)                                       # pins the headliner's voice
    assert "Gavin Treloar" in world_mod.PINNED_VOICES
    undo()
    assert "openmic" not in schedule.SHOWS and "openmic" not in schedule.ROTATIONS
    assert "openmic" not in workers.PRE_VOICE_HOOKS and "openmic" not in workers.VOICED_HOOKS
    assert "openmic" not in writers.FICTION_SHOWS and "openmic" not in creative.SHOWS
    assert not world_mod.PINNED_VOICES


# ------------------------------------------------------------------ the booking

def test_the_locals_are_grown_ups_with_a_job_and_nobody_busy_on_channel_seven(channel, monkeypatch):
    w = _town()
    pool = [p for p in w.people if p.kind == "resident" and p.role and p.role != "resident"
            and not world_mod.is_teen(p.role)]
    first = openmic.locals_(w)
    monkeypatch.setattr(creative, "busy", lambda world: {first[0]["name"]: "in a story"})
    again = openmic.locals_(w)
    assert len(pool) > 3 and len({x["name"] for x in again}) == openmic.LOCALS
    assert first[0]["name"] not in {x["name"] for x in again}
    assert all(x["local"] for x in again)


def test_a_child_is_never_drawn_and_a_grown_up_whose_role_names_children_still_is(channel):
    # Both scratch runs of 2026-12-15 booked "Lily Bramwell (Child, guy competition entrant)" for 22:30 in a pub:
    # is_teen is for casting teenage voices and doesn't say "child".
    w = _town()
    for n, r in (("Lily Bramwell", "Child, guy competition entrant"), ("Alfie Rowe", "kid, crab-line champion"),
                 ("Sophie Wrigley", "children's party entertainer, Port Wexley"),
                 ("Eleanor Vance-Tully", "novelist, The Post Boat Girl")):
        w.ensure_person(n, r, "resident")
    drawn = set()
    for day in range(1, 29):                                    # a month of draws
        w.last_date = f"2027-02-{day:02d}"
        drawn |= {x["name"] for x in openmic.locals_(w)}
    assert not drawn & {"Lily Bramwell", "Alfie Rowe"}
    assert {"Sophie Wrigley", "Eleanor Vance-Tully"} <= drawn


def test_a_small_town_draws_its_worthies_too_but_never_its_officials(channel):
    w = world_mod.seed()                                        # one resident with a job: too few for two
    kinds = {p.name: p.kind for p in w.people}
    for day in range(1, 29):                                    # a month of draws
        w.last_date = f"2027-02-{day:02d}"
        got = [kinds[x["name"]] for x in openmic.locals_(w)]
        assert len(got) == openmic.LOCALS and "official" not in got and set(got) <= {"resident", "worthy"}


def test_a_small_town_still_has_comics_on_its_second_night(channel, monkeypatch):
    w = world_mod.seed()                                        # four who may: last night's three are resting
    _stub(monkeypatch)
    first = {a["name"] for a in openmic.commission(w)["acts"] if a["local"]}
    w.last_date = date.fromordinal(date.fromisoformat(w.last_date).toordinal() + 1).isoformat()
    again = openmic.locals_(w)
    assert len(again) == openmic.LOCALS and first & {x["name"] for x in again}


def test_a_local_is_off_the_mic_for_two_months_and_off_high_water_for_a_fortnight(channel, monkeypatch):
    w = _town()
    _stub(monkeypatch)
    k = openmic.commission(w)
    names = {a["name"] for a in k["acts"] if a["local"]}
    w.last_date = date.fromordinal(date.fromisoformat(w.last_date).toordinal() + 13).isoformat()
    assert names <= openmic._off_the_mic(w) and names <= highwater_show._lately_on_channel8(w)
    w.last_date = date.fromordinal(date.fromisoformat(w.last_date).toordinal() + 46).isoformat()   # day 59
    assert names <= openmic._off_the_mic(w) and not names & highwater_show._lately_on_channel8(w)
    w.last_date = date.fromordinal(date.fromisoformat(w.last_date).toordinal() + 2).isoformat()    # day 61
    assert not names & openmic._off_the_mic(w)


def test_the_headliner_is_nobody_in_the_town_and_speaks_in_a_voice_of_their_gender(channel, monkeypatch):
    w = _town()
    _stub(monkeypatch)
    k = openmic.commission(w)
    h = k["acts"][-1]
    assert not h["local"] and h["home"] == "Exeter" and w.person_by_name(h["name"]) is None
    voices = world_mod.GUEST_VOICES_F if h["gender"] == "f" else world_mod.GUEST_VOICES_M
    assert world_mod.PINNED_VOICES[h["name"]][0] == h["voice"] and h["voice"] in voices
    assert w.voice_for("guest", h["name"]) == h["voice"]


def test_a_headliner_named_as_someone_in_the_town_gives_way_to_the_stand_in(channel, monkeypatch):
    w = _town()
    resident = next(p.name for p in w.people if p.kind == "resident")
    _stub(monkeypatch, name=resident)
    k = openmic.commission(w)
    assert k["stand_in"] and k["acts"][-1]["name"] != resident


def test_with_the_model_down_the_night_is_still_booked(channel, monkeypatch):
    w = _town()
    _stub(monkeypatch, fail=True)
    k = openmic.commission(w)
    assert k["stand_in"] and len(k["acts"]) == openmic.LOCALS + 1 and openmic.tonight(w) is k


def test_an_acts_brief_carries_its_material_and_its_name(channel, monkeypatch):
    w = _town()
    _stub(monkeypatch)
    k = openmic.booked(w)
    b = openmic.brief_for(w, "{act2}")
    assert b.startswith(f"ACT 2: {k['acts'][1]['name']}") and "set-up 3 / punchline 3" in b
    assert k["acts"][-1]["name"] in openmic.brief_for(w, "{spot}")


# ------------------------------------------------------------------ the checks

def _script(name, lines):
    """As the writer asks it: the interview schema for Des and a guest, at the show's own line cap."""
    from newsroom.models import script_schema

    schema = script_schema(T.interview, (openmic.HOST, "guest"), max_lines=writers.line_cap(openmic.SHOW, T.interview))
    return schema.model_validate({"lines": [{"speaker": s, "text": t} for s, t in lines], "headline": "An act at the mic",
                                  "lower_third": "Open Mic", "guest_name": name})


def test_an_acts_item_is_their_set_and_names_nobody_from_the_town(channel, monkeypatch):
    w = _town()
    _stub(monkeypatch)
    k = openmic.booked(w)
    a = k["acts"][0]
    seg = _seg(openmic.brief_for(w, "{act1}"))
    good = [("hw_host", "Please welcome them! [applause]")] + [("guest", f"A joke {i}. [laugh]")
                                                               for i in range(openmic.SET_LINES)]
    openmic.check(seg, _script(a["name"], good), w)                      # passes
    with pytest.raises(llm.AskAgain, match="is .*'s set"):
        openmic.check(seg, _script(k["acts"][1]["name"], good), w)
    with pytest.raises(llm.AskAgain, match="nearly every line"):
        openmic.check(seg, _script(a["name"], good[:2] + [("hw_host", "Ha!")] * 3), w)
    other = next(p.name for p in w.people if p.name not in {x["name"] for x in k["acts"]} and " " in p.name)
    with pytest.raises(llm.AskAgain, match="nobody from the town"):
        openmic.check(seg, _script(a["name"], good + [("guest", f"Even {other} laughed.")]), w)


# ------------------------------------------------------------------ the laughs

def _lines(*texts):
    return [Line(speaker="guest", guest_name="Gavin Treloar", text=t) for t in texts]


def test_the_marks_come_off_before_the_voicing_and_say_where_the_room_reacts():
    seg = _seg("")
    seg.lines = _lines("Good evening! [applause]", "I took up running.", "Downhill only. [laugh]",
                       "[big laugh]", "It's a hobby. [pause]", "Goodnight! [Applause]")
    openmic.strip_marks(seg, None)
    assert [l.text for l in seg.lines] == ["Good evening!", "I took up running.", "Downhill only.", "It's a hobby.",
                                          "Goodnight!"]
    # the mark-only line went, its big laugh to the line before (stronger than the laugh it had); [pause] unvoiced
    assert seg.work["laughs"] == [[0, "applause"], [2, "big"], [4, "applause"]]


def test_the_room_reacts_after_the_marked_lines_with_the_speaker_quiet(tmp_path, monkeypatch):
    for kind in openmic.STRENGTH:
        sf.write(tmp_path / f"{kind}_1.wav", np.zeros(24000, dtype=np.float32), 24000)
    monkeypatch.setattr(openmic, "LAUGHS_DIR", tmp_path)
    seg = _seg("")
    seg.lines = _lines("One.", "Two.", "Three.")
    seg.work["laughs"] = [[0, "laugh"], [2, "applause"]]
    openmic.add_laughs(seg, None)
    assert [l.text for l in seg.lines] == ["One.", "", "Two.", "Three.", ""]
    assert seg.lines[1].wav_path == tmp_path / "laugh_1.wav" and seg.lines[4].wav_path == tmp_path / "applause_1.wav"
    assert seg.lines[1].duration_s == 1.0 and not seg.lines[1].mouth_env
    assert seg.lines[1].guest_name == "Gavin Treloar" and seg.lines[1].speaker == "guest"


def test_with_no_recordings_the_show_airs_dry(tmp_path, monkeypatch):
    monkeypatch.setattr(openmic, "LAUGHS_DIR", tmp_path)
    seg = _seg("")
    seg.lines = _lines("One.", "Two.")
    seg.work["laughs"] = [[0, "laugh"]]
    openmic.add_laughs(seg, None)
    assert [l.text for l in seg.lines] == ["One.", "Two."]


def test_an_act_with_no_model_airs_its_booked_set_with_the_room_reacting(channel, tmp_path, monkeypatch):
    """The whole path through the station's worker: the template's marks off before the voices, laughs in after."""
    def synth(text, voice, out, speed=1.0, lang=None, phone=False, age=None):
        assert "[" not in text                                       # no mark is ever voiced
        out.parent.mkdir(parents=True, exist_ok=True)
        sf.write(out, np.zeros(assets.SR // 2, dtype=np.float32), assets.SR, subtype="PCM_16")
        return SynthResult(wav_path=out, duration_s=0.5, mouth_env=[0.0])
    monkeypatch.setattr(tts, "synthesize", synth)
    for kind in openmic.STRENGTH:
        sf.write(tmp_path / f"{kind}_1.wav", np.zeros(24000, dtype=np.float32), 24000)
    monkeypatch.setattr(openmic, "LAUGHS_DIR", tmp_path)
    _stub(monkeypatch, fail=True)
    w = _town()
    seg = workers.generate(_seg("{act1}"), w)
    said = [l for l in seg.lines if l.text]
    quiet = [l for l in seg.lines if not l.text]
    assert said and quiet and all(l.wav_path.parent == tmp_path for l in quiet)
    assert seg.lines[1].text == "" and seg.lines[1].wav_path == tmp_path / "applause_1.wav"   # Des brings them on
    assert seg.lines[-1].wav_path == tmp_path / "applause_1.wav"                               # and off
    assert len(quiet) == 4 * 2 + 3                # a laugh a punchline and a tag, applause on, after the closer, off
    assert not w.person_by_name(seg.lines[2].guest_name).memories                              # fiction


def test_a_set_the_model_wrote_leaves_the_comic_with_no_memory_of_it(channel, tmp_path, monkeypatch):
    """Fiction (writers.FICTION_SHOWS): a written set is a performance, so its jokes never become the comic's memory
    or quotable line. The template can't show it: a canned script is never remembered either way."""
    def synth(text, voice, out, speed=1.0, lang=None, phone=False, age=None):
        out.parent.mkdir(parents=True, exist_ok=True)
        sf.write(out, np.zeros(assets.SR // 2, dtype=np.float32), assets.SR, subtype="PCM_16")
        return SynthResult(wav_path=out, duration_s=0.5, mouth_env=[0.0])
    monkeypatch.setattr(tts, "synthesize", synth)
    monkeypatch.setattr(openmic, "LAUGHS_DIR", tmp_path)
    w = _town()

    def complete_json(task, schema, system, user, **kw):
        if schema is openmic.OpenMicBooking:
            drawn = [line.split(",")[0].strip("- ").strip() for line in user.split("\n")[1:1 + openmic.LOCALS]]
            return _booking([{"name": n} for n in drawn])
        a = openmic.tonight(w)["acts"][0]
        reply = {"lines": [{"speaker": "hw_host", "text": "Please welcome our first act! [applause]"}]
                 + [{"speaker": "guest", "text": f"I hire out ladders, joke number {i}. [laugh]"}
                    for i in range(openmic.SET_LINES)],
                 "headline": "A local act at the mic tonight", "lower_third": "Open Mic: a local act",
                 "guest_name": a["name"], "guest_role": a["role"], "guest_memory": "did a set about hiring ladders",
                 "ask_next_time": "how the ladders are going"}
        return schema.model_validate({k: v for k, v in reply.items() if k in schema.model_fields})
    monkeypatch.setattr(llm, "complete_json", complete_json)
    seg = workers.generate(_seg("{act1}", slot_id=951), w)                  # not the template test's cache entry
    name = openmic.tonight(w)["acts"][0]["name"]
    assert seg.headline == "A local act at the mic tonight"                  # the model's, not the template's
    assert not w.person_by_name(name).memories


def test_des_never_speaks_in_the_middle_of_a_set_and_a_short_one_is_asked_again_once(channel, monkeypatch):
    w = _town()
    _stub(monkeypatch)
    k = openmic.booked(w)
    a = k["acts"][2]
    seg = _seg(openmic.brief_for(w, "{act3}"))
    # the rehearsal of 2026-12-14: Des given the headliner's joke about their mum, mid-set
    lines = ([("hw_host", "Please welcome him!")] + [("guest", f"Joke {i}. [laugh]") for i in range(openmic.SET_LINES)]
             + [("hw_host", "My mum rings me on the road.")] + [("guest", "Goodnight!"), ("hw_host", "Everybody!")])
    script = _script(a["name"], lines)
    openmic.check(seg, script, w)
    assert [l.speaker for l in script.lines][-3:] == ["guest", "guest", "hw_host"]   # his first and last stay his
    assert script.lines[0].speaker == "hw_host"
    short = _script(a["name"], [("hw_host", "On!")] + [("guest", "A joke. [laugh]")] * (openmic.SET_LINES - 1)
                    + [("hw_host", "Off!")])
    with pytest.raises(llm.AskAgain, match="the set is short"):
        openmic.check(seg, short, w)
    openmic.check(seg, short, w)                                      # asked once; the second short one stands


def test_a_line_the_engine_gives_des_for_naming_the_act_goes_back_to_the_act_before_the_voicing(channel):
    """writers.wrong_mouths runs after the check: "They said, Gwendolyn, it's beautiful" went to Des (2026-12-14)."""
    seg = _seg("{act1}")
    seg.lines = [Line(speaker="hw_host", text="Please welcome Gwendolyn! [applause]"),
                 Line(speaker="guest", guest_name="Gwendolyn Parfitt", text="I knit lighthouses. [laugh]"),
                 Line(speaker="hw_host", text="They said, Gwendolyn, it's beautiful."),
                 Line(speaker="guest", guest_name="Gwendolyn Parfitt", text="I said, it's a tea cosy. [laugh]"),
                 Line(speaker="hw_host", text="Gwendolyn Parfitt, everybody!")]
    openmic.strip_marks(seg, None)
    assert [(l.speaker, l.guest_name) for l in seg.lines] == [
        ("hw_host", None), ("guest", "Gwendolyn Parfitt"), ("guest", "Gwendolyn Parfitt"),
        ("guest", "Gwendolyn Parfitt"), ("hw_host", None)]
    bar = _seg("{bar}")                                               # a chat, not a set: left as the writer had it
    bar.lines = [Line(speaker="guest", guest_name="Mick", text="Hello."), Line(speaker="hw_host", text="Mick!"),
                 Line(speaker="guest", guest_name="Mick", text="Des.")]
    openmic.strip_marks(bar, None)
    assert bar.lines[1].speaker == "hw_host"


def test_the_room_marks_are_allowed_where_the_shared_rules_bar_brackets():
    """writers._COMMON_RULES says "no brackets" to every writer: the first rehearsal (2026-12-14) marked no laugh."""
    for system in openmic.SYSTEMS.values():
        assert "no brackets," not in system and "[laugh]" in system and "except THE ROOM's marks" in system


def test_with_no_marks_the_room_still_laughs_where_the_booking_says_the_jokes_are(channel, monkeypatch):
    """Haiku left the marks off two sets in three in the rehearsals (2026-12-14): the booking knows the punchlines."""
    w = _town()
    _stub(monkeypatch)
    a = openmic.booked(w)["acts"][0]
    seg = _seg("{act1}")
    seg.lines = [Line(speaker="hw_host", text="Please welcome our first act."),
                 Line(speaker="guest", guest_name=a["name"], text="Here's set-up 0, as booked."),
                 Line(speaker="guest", guest_name=a["name"], text="And then: punchline 0!"),
                 Line(speaker="guest", guest_name=a["name"], text="Tag 0, said after the laugh."),
                 Line(speaker="guest", guest_name=a["name"], text="An aside that isn't booked."),
                 Line(speaker="guest", guest_name=a["name"], text="A callback to close."),
                 Line(speaker="hw_host", text="Give it up!")]
    openmic.strip_marks(seg, w)
    assert seg.work["laughs"] == [[0, "applause"], [2, "laugh"], [3, "big"], [5, "applause"]]
    seg.lines[2].text, seg.lines[3].text = "An aside.", "Another aside."
    openmic.strip_marks(seg, w)
    assert seg.work["laughs"] == [[0, "applause"], [5, "applause"]]      # nothing booked said: no laugh made up


def test_a_booked_line_is_heard_through_small_changes_and_not_in_a_different_line():
    assert openmic.says("Not one ship has ever crashed into my teapot. [laugh]",
                        "In all these years, not one ship has crashed into my teapot.")
    assert not openmic.says("My teapot is lovely.", "In all these years, not one ship has crashed into my teapot.")
    assert openmic.says("Our buses don't!", "Our buses don't.")       # a short one by all its words
    assert not openmic.says("Our trains do.", "Our buses don't.")
    # common words don't make a match: the stand-in's tag was heard in another bit's set-up
    assert not openmic.says("My doctor said I should get more exercise.", "I said yes. It said, 'Really?'")
    assert openmic.says("I said yes, and it said: really?", "I said yes. It said, 'Really?'")


def test_the_laughs_are_asked_for_as_a_room_full_of_people_not_a_cartoon_effect(tmp_path, monkeypatch):
    """make_laughs went through sfx.py's cartoon defaults: "cartoon sound effect", a negative prompt against any
    voice (a laugh is voices) and every take cut to 2 s. Each kind is asked for as a room, kept its full length,
    and levelled to LAUGH_RMS."""
    import numpy as np
    import soundfile as sf

    from entertainment import sfx

    asked = []

    def fake(url, what, out, seconds=4, seed=7, style=sfx.STYLE, negative=sfx.NEGATIVE, longest=sfx.LONGEST):
        asked.append((what, seconds, style, negative, longest))
        sr = 44100
        take = 0.3 * np.random.default_rng(seed).normal(size=(int((seconds + 2) * sr), 2)).astype(np.float32)
        out.parent.mkdir(parents=True, exist_ok=True)
        sf.write(out, take, sr)
        return sfx.tidy(out, longest)

    monkeypatch.setattr(openmic, "LAUGHS_DIR", tmp_path)
    monkeypatch.setattr(sfx, "generate", fake)
    made = openmic.make_laughs(takes_n=1)
    assert sorted(m.name for m in made) == ["applause_1.wav", "big_1.wav", "laugh_1.wav"]
    for what, seconds, style, negative, longest in asked:
        assert "cartoon" not in style and "voice" not in negative.split(", ") and longest == seconds
    for kind, (seconds, _) in openmic.PROMPTS.items():
        a, sr = sf.read(tmp_path / f"{kind}_1.wav", dtype="float32")
        assert abs(len(a) / sr - seconds) < 0.05, kind
        assert abs(float(np.sqrt(np.mean(np.square(a[: -sr // 2])))) - openmic.LAUGH_RMS) < 0.01, kind
    assert openmic.make_laughs(takes_n=1) == []                       # made once: existing takes are kept


def test_each_take_of_a_kind_is_asked_for_as_a_different_room(tmp_path, monkeypatch):
    """One prompt and four seeds made four takes the user heard as "very similar" (2026-12-14). Every take of a
    kind gets its own description."""
    import numpy as np
    import soundfile as sf

    from entertainment import sfx

    asked = {}

    def fake(url, what, out, seconds=4, seed=7, **kw):
        asked[out.stem] = what
        sf.write(out, 0.1 * np.random.default_rng(seed).normal(size=4410).astype(np.float32), 44100)
        return out

    monkeypatch.setattr(openmic, "LAUGHS_DIR", tmp_path)
    monkeypatch.setattr(sfx, "generate", fake)
    openmic.make_laughs()
    for kind in openmic.PROMPTS:
        mine = [asked[f"{kind}_{n}"] for n in range(1, openmic.TAKES + 1)]
        assert len(set(mine)) == openmic.TAKES, (kind, mine)
