"""Local adverts: the seed set, the pool, the model-written ones, and the player airing them in gaps.

Kokoro and the model are stubbed: no audio is synthesised, no network.
"""
import pygame
import pytest

from newsroom import adverts, llm, scenes, world as world_mod
from newsroom.buffer import Buffer
from newsroom.config import CONFIG
from newsroom.models import AdvertScript, Line, Segment, SegmentState, SegmentType
from newsroom.player import Player
from newsroom.producer import Producer
from newsroom.tts import SynthResult


@pytest.fixture
def pool(tmp_path, monkeypatch):
    def synth(text, voice, out, speed=1.0, lang=None):
        out.write_bytes(b"RIFF")                      # only has to exist
        return SynthResult(wav_path=out, duration_s=len(text.split()) / 2.5, mouth_env=[0.5])
    monkeypatch.setattr(adverts.tts, "synthesize", synth)
    p = adverts.AdPool(tmp_path / "ads")
    monkeypatch.setattr(adverts, "_pool", p)
    monkeypatch.setattr(adverts, "_last_try", 0.0)
    return p


@pytest.fixture
def world():
    return world_mod.seed()


def test_seeds_are_15_to_30_seconds_and_name_their_owners():
    for ad_id, s in adverts.SEEDS.items():
        words = sum(len(l.text.split()) for l in s.lines)
        assert 35 <= words <= 75, (ad_id, words)                 # about 15-30 s at 150 words a minute
        assert s.owner_name or all(l.speaker == "voiceover" for l in s.lines)


def test_seeding_voices_one_at_a_time_and_owners_join_the_cast(pool, world):
    assert adverts.seed_one(world) and len(pool) == 1
    while adverts.seed_one(world):
        pass
    assert len(pool) == len(adverts.SEEDS)
    assert world.person_by_name("Jasper Fowle").role == "owner, Fowle & Sons Hardware"   # new to this town
    assert world.person_by_name("Dev Ramachandran").role == "Baker, Harrow Street market"  # a role he had stays
    ghosts = next(a for a in pool._ads.values() if a.id == "seed_ghosts")
    assert ghosts.segment.lines[1].speaker == "guest" and ghosts.segment.lines[1].guest_name == "Gordon Pell"
    assert not any(p.name == "Gordon Pell" for p in world.people)    # a presenter isn't added as a resident
    reloaded = adverts.AdPool(pool.dir)
    assert len(reloaded) == len(adverts.SEEDS)


def test_voiceover_never_shares_the_owners_voice(pool, world):
    for ad_id, s in adverts.SEEDS.items():
        ad = adverts.build(ad_id, s, world, seed=True)
        if s.owner_name:
            assert ad.voice != world.voice_for("guest", s.owner_name), ad_id


def test_pick_rotates_and_never_repeats_a_business_twice_running(pool, world):
    while adverts.seed_one(world):
        pass
    picks = [pool.pick().work["advert"]["business"] for _ in range(len(adverts.SEEDS))]
    assert len(set(picks)) == len(adverts.SEEDS)                 # each once before any comes round again
    more = [pool.pick().work["advert"]["business"] for _ in range(30)]
    assert all(a != b for a, b in zip(more, more[1:]))
    seg = pool.pick()
    assert seg.type is SegmentType.advert and seg.slot_id == -1 and seg.state is SegmentState.ready


@pytest.fixture
def small_pool_size():
    old = CONFIG.adverts                              # CONFIG is frozen; swap the field and put it back
    object.__setattr__(CONFIG, "adverts", type(old)(pool_size=len(adverts.SEEDS) + 2))
    yield
    object.__setattr__(CONFIG, "adverts", old)


def test_the_pool_drops_the_oldest_model_ads_and_keeps_the_seeds(pool, world, small_pool_size):
    while adverts.seed_one(world):
        pass
    for i in range(4):
        s = AdvertScript(business=f"Shop {i}", tagline="t", where="w", backdrop="harbour",
                         lines=[{"speaker": "voiceover", "text": "Buy it."}, {"speaker": "voiceover", "text": "Now."}])
        ad = adverts.build(f"ad_{i}", s, world)
        ad.made = f"2026-10-2{i}"
        pool.add(ad)
    assert len(pool) == len(adverts.SEEDS) + 2
    assert "ad_0" not in pool and "ad_1" not in pool and "ad_3" in pool and "seed_bakery" in pool
    assert not (pool.dir / "ad_0.json").exists() and list(pool.dir.glob("ad_0_*.wav"))   # a break may hold it
    import time
    pool.sweep(time.time() + adverts.RETIRE_S + 60)                  # an hour on: its audio goes too
    assert not list(pool.dir.glob("ad_0*")) and list(pool.dir.glob("ad_3_*.wav"))
    assert list(pool.dir.glob("seed_bakery_*.wav"))
    assert len(adverts.AdPool(pool.dir)) == len(adverts.SEEDS) + 2    # a restart doesn't bring a dropped one back


def test_on_one_day_the_pool_drops_the_one_written_first_not_the_lowest_id(pool, world, small_pool_size):
    """2026-11-27: by (day, id) a gym invented a minute before was the next one dropped."""
    while adverts.seed_one(world):
        pass
    for i, ad_id in enumerate(["ad_ffff", "ad_8888", "ad_0000"]):    # written in this order, ids the other way
        s = AdvertScript(business=f"Shop {i}", tagline="t", where="w", backdrop="harbour",
                         lines=[{"speaker": "voiceover", "text": "Buy it."}, {"speaker": "voiceover", "text": "Now."}])
        ad = adverts.build(ad_id, s, world)
        ad.made, ad.made_ts = "2026-11-27", 1000.0 + i
        pool.add(ad)
    assert "ad_ffff" not in pool and "ad_8888" in pool and "ad_0000" in pool


def test_an_old_advert_dropped_now_keeps_its_audio_for_an_hour(pool, world, small_pool_size):
    """Its WAVs were voiced days ago; the hour a waiting break may need counts from the drop."""
    import os
    import time
    while adverts.seed_one(world):
        pass
    for i in range(3):
        s = AdvertScript(business=f"Shop {i}", tagline="t", where="w", backdrop="harbour",
                         lines=[{"speaker": "voiceover", "text": "Buy it."}, {"speaker": "voiceover", "text": "Now."}])
        ad = adverts.build(f"ad_{i}", s, world)
        ad.made = f"2026-10-2{i}"
        if i == 0:
            voiced = time.time() - 3 * 86400
            for f in pool.dir.glob("ad_0_*.wav"):
                os.utime(f, (voiced, voiced))
        pool.add(ad)
    assert "ad_0" not in pool and list(pool.dir.glob("ad_0_*.wav"))    # dropped, but a break may still hold it
    pool.sweep(time.time() + adverts.RETIRE_S + 60)
    assert not list(pool.dir.glob("ad_0_*.wav"))


def test_a_line_whose_audio_has_gone_is_silence_not_a_crash(pool, world, tmp_path):
    pl = Player(Buffer(), world, producer=None, audio=False)
    played = []

    class Channel:
        def play(self, sound):
            played.append(sound)
    pl.audio, pl._voice = True, Channel()
    pl._set_music = lambda vol: None                                  # no mixer in the tests
    pl.current = Segment(slot_id=-1, type=SegmentType.advert, show="news",
                         lines=[Line(speaker="voiceover", text="Walls mended.", duration_s=2.0,
                                     wav_path=str(tmp_path / "gone.wav"))])
    pl.line_idx = 0
    pl._play_line(0.0)                                                # no FileNotFoundError
    assert played == [] and pl.line_start == 0.0


def test_the_model_writes_a_new_one_and_never_a_duplicate(pool, world, monkeypatch):
    script = AdvertScript(business="Saltby Kayaks", tagline="Paddle the Grey", where="Saltby slipway",
                          backdrop="estuary", owner_name="Rhona Day", owner_role="kayak instructor", owner_gender="f",
                          lines=[{"speaker": "owner", "text": "Ever seen the estuary from the water?"},
                                 {"speaker": "voiceover", "text": "Saltby Kayaks. Paddle the Grey."}])
    monkeypatch.setattr(llm, "complete_json", lambda *a, **k: script)
    ad = adverts.make(world, "new")
    assert ad and "Saltby Kayaks" in pool.businesses()
    assert world.person_by_name("Rhona Day").voice.startswith(("af_", "bf_"))
    assert adverts.make(world, "new") is None                          # already on air

    long = AdvertScript(business="Saltby Windsurf", tagline="t", where="w", backdrop="estuary",
                        lines=[{"speaker": "voiceover", "text": "Waves crash. " * 12}] * 4)
    monkeypatch.setattr(llm, "complete_json", lambda *a, **k: long)
    assert adverts.make(world, "new") is None and "Saltby Windsurf" not in pool.businesses()   # over 32 s
    assert not [f for f in pool.dir.glob("ad_*.wav") if "Windsurf" in f.name]

    def down(*a, **k):
        raise llm.LLMUnavailable("off")
    monkeypatch.setattr(llm, "complete_json", down)
    assert adverts.make(world, "new") is None


def test_an_advert_that_adds_nothing_waits_before_the_next_try(pool, world, monkeypatch):
    """2026-11-05 08:58-09:00: twenty calls in two minutes, each a business already on air, because
    only a new advert moved the clock the workers check."""
    import time
    while adverts.seed_one(world):
        pass
    on_air = next(iter(pool.businesses()))
    calls = []

    def write(*a, **k):
        calls.append(1)
        return AdvertScript(business=on_air, tagline="t", where="w", backdrop="harbour",
                            lines=[{"speaker": "voiceover", "text": "Buy it."}, {"speaker": "voiceover", "text": "Now."}])
    monkeypatch.setattr(llm, "complete_json", write)
    monkeypatch.setattr(pool, "newest_made_ts", lambda: 0.0)        # long overdue for a new one
    assert adverts.should_make()
    assert adverts.make(world, "new") is None and len(calls) == 1
    tried = adverts._last_try
    assert abs(tried - time.time()) < 60
    assert not adverts.should_make(tried + 5)                       # the idle workers don't ask again at once
    assert adverts.should_make(tried + adverts.RETRY_AFTER_S)


def _player(pool, world):
    buf = Buffer()
    return Player(buf, world, Producer(buf, 600), audio=False, ads=pool), buf


def _run_out(pl, now):
    """Let the segment on air finish (line ends are simulated from durations); whatever follows
    starts in the same update."""
    seg = pl.current
    while seg is not None and pl.current is seg:
        now += max(l.duration_s or 0 for l in pl.current.lines) + 0.01
        pl.update(now)
    return now


def test_a_gap_gets_adverts_then_the_filler_card(pool, world):
    while adverts.seed_one(world):
        pass
    pl, buf = _player(pool, world)
    now = 1_000_000.0
    for i in range(CONFIG.adverts.max_in_a_row):
        pl.update(now)
        assert pl.current is not None and pl.current.type is SegmentType.advert, i
        assert pl.view(now).mode == "advert"
        now = _run_out(pl, now)
    pl.update(now)
    assert pl.current is None and pl.filler_since is not None     # three in a row: the card
    assert pl.next_slot == 0 and pl.ads_played == CONFIG.adverts.max_in_a_row


def test_a_ready_slot_follows_the_advert_and_resets_the_count(pool, world):
    while adverts.seed_one(world):
        pass
    pl, buf = _player(pool, world)
    now = 1_000_000.0
    pl.update(now)
    assert pl.current.type is SegmentType.advert
    seg = Segment(slot_id=0, type=SegmentType.bulletin, state=SegmentState.ready, headline="News",
                  lines=[Line(speaker="anchor", text="Good evening.", duration_s=2.0)])
    buf.submit(seg)
    buf.mark(seg, SegmentState.ready)
    now = _run_out(pl, now)
    pl.update(now)
    assert pl.current is seg and pl.ads_in_row == 0


def test_no_frame_of_test_card_between_two_ready_segments(pool, world):
    pl, buf = _player(pool, world)
    segs = [Segment(slot_id=i, type=SegmentType.bulletin, state=SegmentState.ready, headline=f"News {i}",
                    lines=[Line(speaker="anchor", text="Good evening.", duration_s=2.0)]) for i in range(2)]
    for seg in segs:
        buf.submit(seg)
        buf.mark(seg, SegmentState.ready)
    now = 1_000_000.0
    pl.update(now)
    assert pl.current is segs[0]
    now = _run_out(pl, now)
    assert pl.current is segs[1] and pl.view(now).mode == "studio"


def _break(slot=0):
    return adverts.break_segment(Segment(slot_id=slot, type=SegmentType.ad_break, target_s=60.0, show="late"))


def test_a_break_is_two_adverts_back_to_back(pool, world):
    assert _break().lines == []                                  # nothing voiced yet: an empty break
    while adverts.seed_one(world):
        pass
    seg = _break()
    cards = [c for c in seg.cues if c.kind == "advert"]
    assert seg.work["ads"] == len(cards) == adverts.BREAK_ADS
    assert cards[0].payload["business"] != cards[1].payload["business"]
    starts = [sum(l.duration_s for l in seg.lines[:k]) for k in range(1, len(seg.lines))]
    assert cards[0].at_s == 0 and cards[1].at_s in starts      # the second card turns up with its first line
    assert [c.at_s for c in seg.cues if c.kind == "backdrop"] == [c.at_s for c in cards]


def test_the_player_airs_a_break_as_a_slot(pool, world):
    while adverts.seed_one(world):
        pass
    pl, buf = _player(pool, world)
    seg = Segment(slot_id=0, type=SegmentType.ad_break, target_s=60.0, show="late")   # as the worker leaves it
    buf.submit(seg)
    buf.mark(seg, SegmentState.ready)
    now = 1_000_000.0
    pl.update(now)
    assert pl.current is seg and seg.work["ads"] == adverts.BREAK_ADS                 # filled as it airs
    cards = [c for c in seg.cues if c.kind == "advert"]
    assert pl.view(now).mode == "advert" and pl.view(now).advert["business"] == cards[0].payload["business"]
    later = now + cards[1].at_s + 0.01
    pl.seg_start = now                                           # cues follow the segment clock
    assert pl.view(later).advert["business"] == cards[1].payload["business"]
    _run_out(pl, now)
    assert pl.next_slot == 1 and pl.ads_in_row == adverts.BREAK_ADS


def test_an_empty_break_is_passed_over(pool, world):
    pl, buf = _player(pool, world)
    seg = _break()
    buf.submit(seg)
    buf.mark(seg, SegmentState.ready)
    pl.update(1_000_000.0)
    assert pl.next_slot == 1


def test_the_break_between_a_guests_parts_belongs_to_the_guest():
    from newsroom import schedule
    late, breakfast = schedule.get("late"), schedule.get("breakfast")
    guest = next(i for i in range(len(late.pattern)) if late.item(i + 1).type is SegmentType.ad_break)
    assert Producer._continues(late, guest + 1) and Producer._continues(late, guest + 2)
    assert not Producer._continues(late, guest)
    p = Producer(Buffer(), 600)
    p._pos = guest
    assert p._run_s(late) == 180 + 60 + 180
    assert not Producer._continues(breakfast, next(i for i, e in enumerate(breakfast.pattern)
                                                   if e is SegmentType.ad_break))


def test_a_second_part_after_a_break_still_continues_its_guest(monkeypatch, world):
    import time

    from newsroom import writers
    lt = time.localtime()
    buf = Buffer()
    p = Producer(buf, 600, start_ts=time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 22, 2, 0, 0, 0, -1)))
    segs = [p.plan_one() for _ in range(5)]                  # bumper, monologue, interview, break, cont
    assert [s.type for s in segs[2:]] == [SegmentType.interview, SegmentType.ad_break, SegmentType.interview]
    cont = segs[4]
    assert cont.part == "cont" and cont.work["first_part"] == segs[2].slot_id

    seen = {}

    def build_prompt(*a, part="", **k):
        seen["part"] = part
        raise RuntimeError("stop here")
    monkeypatch.setattr(writers, "build_prompt", build_prompt)
    monkeypatch.setitem(writers._last_interview, "late", {"slot": segs[2].slot_id, "name": "Ivy Marchetti"})
    with pytest.raises(RuntimeError):
        writers.script_segment(cont, world)
    assert seen["part"] == "cont"                            # not a fresh interview with a new guest


def test_the_advert_scene_draws_with_and_without_an_owner(pool, world):
    from newsroom.player import View
    pygame.font.init()
    c = pygame.Surface(scenes.CANVAS)
    for card in ({"business": "Harrow Street Market", "tagline": "Fresh", "where": "Saturdays"},
                 {"business": "Pell's Ghost Tours", "tagline": "Boo", "where": "Nightly", "owner": "Gordon Pell",
                  "owner_id": "weather"},
                 {"business": "Okonkwo's Taxis", "tagline": "Home", "where": "Ring 441", "owner": "Kenji Okonkwo",
                  "owner_id": "guest"}):
        scenes.render(c, View(mode="advert", advert=card, backdrop="harbour", speaker="guest", mouth=0.5), 0.5)


def test_a_seed_the_content_check_refuses_is_skipped_and_its_owner_never_cast(pool, world, monkeypatch):
    import dataclasses

    from newsroom import safety

    monkeypatch.setattr(safety, "CONFIG", dataclasses.replace(
        CONFIG, safety=dataclasses.replace(CONFIG.safety, extra_terms=["hardware"])))   # Fowle & Sons Hardware
    safety._pattern.cache_clear()
    monkeypatch.setattr(adverts, "_refused", set())
    try:
        ticks = 0
        while adverts.seed_one(world):
            ticks += 1
            assert ticks < 100, "seed_one went round on the same refused seed"
        refused = {a for a, s in adverts.SEEDS.items() if safety.check(safety.strings(s))}
        assert refused and adverts._refused == refused
        assert len(pool) == len(adverts.SEEDS) - len(refused)
        assert world.person_by_name("Jasper Fowle") is None          # build never ran, so he wasn't cast
    finally:
        safety._pattern.cache_clear()


def test_a_long_break_is_filled_to_its_seconds_not_counted(pool, world):
    """The film's breaks were counted at thirty seconds an advert and the adverts are 20-odd: 182-187 s of 240 on
    2026-11-24, 80-95 of 120 on 2026-12-04, and the rest stacked up after the credits."""
    while adverts.seed_one(world):
        pass
    p = adverts.pool()
    longest = max(a.segment.duration_s for a in p._ads.values())
    for target in (120.0, 140.0):           # what eight adverts of 15-20 s can fill
        seg = adverts.break_segment(Segment(slot_id=7, type=SegmentType.ad_break, target_s=target), p)
        assert target - max(longest, adverts.MIN_LEFT_S) <= seg.duration_s <= target + adverts.OVER_S, target
        assert seg.work["ads"] > round(target / adverts.BREAK_S_PER_AD) or seg.duration_s >= target - 10
    assert adverts.break_segment(Segment(slot_id=8, type=SegmentType.ad_break, target_s=60.0), p).work["ads"] == 2
    seg = adverts.break_segment(Segment(slot_id=9, type=SegmentType.ad_break, target_s=600.0), p)
    ads = [repr(sorted(c.payload.items())) for c in seg.cues if c.kind == "advert"]
    assert seg.work["ads"] == len(p) and len(ads) == len(set(ads))           # a small pool: each advert once
