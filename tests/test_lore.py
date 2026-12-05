"""The town's lore (newsroom/lore.py): the approved seed, the nightly draw, and how the bank grows."""
from __future__ import annotations

import json

import pytest

from newsroom import annals, llm, lore, world as world_mod
from newsroom.config import CONFIG


def _town(day: str = "2026-12-05") -> world_mod.World:
    w = world_mod.seed()
    w.last_date = day
    return w


def _page(day: str, stories: list[dict]) -> None:
    p = annals.folder() / f"{day}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"date": day, "weekday": "Mon", "stories": stories, "pieces": []}), encoding="utf-8")


@pytest.fixture(autouse=True)
def _own_annals(tmp_path):
    """An annals folder of the test's own (CONFIG is frozen, so set it by hand and put it back)."""
    was = CONFIG.paths.annals
    object.__setattr__(CONFIG.paths, "annals", tmp_path / "annals")
    yield
    object.__setattr__(CONFIG.paths, "annals", was)


def test_the_seed_is_the_approved_forty():
    s = lore.seed()
    assert len(s) == 40
    assert all(f["fact"] and f["source"] == "seed" for f in s)
    assert sum(bool(f["year"]) for f in s) > 30                    # a few standing facts have none
    assert lore.line({"year": "", "fact": "Standing."}) == "Standing."
    assert len({lore._key(f["fact"]) for f in s}) == 40          # no two alike


def test_the_draw_is_fixed_for_a_night_and_differs_by_programme_and_night():
    w = _town()
    a = lore.draw(w, 8, "wits")
    assert a == lore.draw(w, 8, "wits") and len(a) == 8
    assert a != lore.draw(w, 8, "highwater")
    w.last_date = "2026-12-06"
    assert a != lore.draw(w, 8, "wits")


def test_an_addition_is_dated_sourced_and_not_kept_twice():
    w = _town()
    assert lore.add(w, "The first sandcastle contest was judged on the sands below the Quay Steps.", "1931", "test")
    assert not lore.add(w, "The first sandcastle contest was judged on the sands below the Quay Steps, in rain.",
                        "1931", "test")                            # its first eight words
    assert not lore.add(w, "A sandcastle contest below the Quay Steps had its first judging that summer.",
                        "1931", "test")                            # most of its words
    assert not lore.add(w, "Too short", "1952", "test")
    assert not lore.add(w, lore.seed()[0]["fact"], "1871", "test")  # the seed has it
    assert not lore.add(w, "The pancake race down Harrow Street was first run by a baker's boy.", "1950", "test")
    assert w.lore == [{"year": "1931", "fact": "The first sandcastle contest was judged on the sands below the Quay Steps.",
                       "added": "2026-12-05", "source": "test"}]
    assert "1931: The first sandcastle contest" in "\n".join(lore.line(f) for f in lore.facts(w))


def test_no_two_seed_facts_count_as_the_same():
    s = lore.seed()
    assert not [f["fact"] for i, f in enumerate(s) if lore.known(f["fact"], f["year"], s[:i] + s[i + 1:])]


def test_a_documentary_leaves_only_its_background_from_before_the_town_came_on_air():
    w = _town("2027-01-10")
    entry = {"date": "2027-01-10", "title": "The Bell", "timeline": [
        {"date": "1910", "event": "Background: the boathouse bell is first rung for the Bramble Queen."},
        {"date": "14 March 1962", "event": "The bell is recast at Saltby after the great gale. Background only."},
        {"date": "2014", "event": "The station first films the bell.", "on_record": True},
        {"date": "2026-10-30", "event": "The bell is sent for a new pin."},                  # the news, not lore
        {"date": "Thursday 2026-12-17", "event": "Scheduled: the bell is rung for the carols."},
        {"date": "1890", "event": "The documentary's framing dates the bell's rope to 1890; nothing corroborates it."},
        {"date": "about 1871", "event": "Port Wexley is founded on the Greymouth coast; the harbour and the "
                                        "cannery grow up with the town."},                  # the seed has it
        {"date": "", "event": "Undated: the bell has always been rung for a lifeboat launch."}]}
    assert lore.from_documentary(w, entry) == 2
    assert [lore.line(f) for f in w.lore] == ["1910: The boathouse bell is first rung for the Bramble Queen.",
                                               "1962: The bell is recast at Saltby after the great gale."]
    assert all(f["source"] == "documentary 2027-01-10: The Bell" for f in w.lore)
    assert lore.from_documentary(w, entry) == 0                    # made twice, kept once


def test_the_weekly_pass_is_due_a_week_on_and_only_with_a_week_to_read():
    w = _town()
    assert not lore.due(w)                                         # no pages
    _page("2026-12-01", [{"title": "Lifeboat Day", "phase": "closed", "status": "The new boat named."}])
    assert lore.due(w)
    w.lore_grown = "2026-12-01"
    assert not lore.due(w)
    w.last_date = "2026-12-08"
    _page("2026-12-07", [{"title": "Pier Lights", "phase": "closed", "status": "Lit."}])
    assert lore.due(w)


def test_the_weekly_pass_keeps_at_most_three_and_marks_the_day_even_on_a_failure(monkeypatch):
    w = _town()
    _page("2026-12-02", [{"title": "Lifeboat Day", "phase": "closed", "status": "The new boat named Morwenna Sleeman."}])
    seen = {}

    def fake(task, schema, system, user, **kw):
        seen["user"] = user
        return schema(facts=[lore.Find(year="2026", fact="The new lifeboat Morwenna Sleeman was named at the slipway."),
                             lore.Find(year="2026", fact="The new lifeboat Mary Treloar was named at the slipway."),
                             lore.Find(year="1871", fact=lore.seed()[0]["fact"])])
    monkeypatch.setattr(llm, "complete_json", fake)
    assert lore.grow(w) == 1                                       # the seed's own boat, and the seed, not kept
    assert w.lore_grown == "2026-12-05" and not lore.due(w)
    assert "Lifeboat Day (closed): The new boat named Morwenna Sleeman." in seen["user"]
    assert "THE LORE (already kept)" in seen["user"]
    assert w.lore[-1]["source"] == "the week to 2026-12-05"

    def broken(*a, **kw):
        raise llm.LLMError("down")
    monkeypatch.setattr(llm, "complete_json", broken)
    w.last_date, w.lore_grown = "2026-12-12", ""
    _page("2026-12-10", [{"title": "Pier Lights", "phase": "closed", "status": "Lit."}])
    assert lore.grow(w) == 0 and w.lore_grown == "2026-12-12"


def test_the_command_line_lists_and_drops_an_addition(tmp_path, capsys):
    w = _town()
    lore.add(w, "The first sandcastle contest was judged on the sands below the Quay Steps.", "1931", "test")
    lore.add(w, "The harbour wall was raised a yard after the 1953 surge.", "1953", "test")
    path = tmp_path / "world.json"
    world_mod.save(w, path)
    assert lore.main(["--world", str(path)]) == 0
    out = capsys.readouterr().out
    assert "THE SEED (lore.toml, 40 facts)" in out and "  2. 1953: The harbour wall" in out
    assert lore.main(["--world", str(path), "--drop", "1"]) == 0
    assert [f["year"] for f in json.loads(path.read_text(encoding="utf-8"))["lore"]] == ["1953"]
    assert lore.main(["--world", str(path), "--drop", "5"]) == 2


def test_a_fact_doesnt_say_its_year_twice():
    w = _town()
    assert lore.add(w, "In 2026, the first clinker dinghy came off the moulds at the boatyard.", "2026", "test")
    assert lore.add(w, "by March 1931, the Harbour Row lamps were all lit by gas.", "1931", "test")
    assert [lore.line(f) for f in w.lore] == ["2026: The first clinker dinghy came off the moulds at the boatyard.",
                                               "1931: The Harbour Row lamps were all lit by gas."]
