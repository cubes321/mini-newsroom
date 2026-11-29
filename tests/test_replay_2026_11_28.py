"""What the 2026-11-28 afternoon's replay (a scratch copy, run that night) still got wrong: a name pieced together
from two people's ("Maud Carrick" and "Ruth" made Ruth Carrick, and 181 of the day's 402 names were no one's), a
two-story headline read as one sentence ("Tides Away at Polgrey, Darts Top the Table"), and a street named for its
studios taken for a studio. No network."""
from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace as NS

from newsroom import sport, world as world_mod, writers
from newsroom.models import SegmentType as T


def test_only_a_name_said_in_full_is_someone_on_air():
    w = world_mod.seed()
    ruth = w.ensure_person("Ruth Carrick", "retired teacher")
    maud = w.ensure_person("Maud Carrick", "boatbuilder")
    hollis = w.ensure_person("Ruth Hollis", "sea swimmer")
    text = ("Please welcome Ruth Hollis, no, Ruth is on already, so please welcome Maud Carrick, "
            "and Ruth Hollis's towel.")
    named = world_mod.named_in(w.people, text)
    assert maud.id in named and hollis.id in named and ruth.id not in named
    assert hollis.id not in world_mod.named_in(w.people, "Ruth Hollister swam at noon.")


def test_the_day_counts_only_the_ruths_who_were_on():
    w = world_mod.seed()
    w.ensure_person("Ruth Carrick", "retired teacher")
    w.ensure_person("Maud Carrick", "boatbuilder")
    w.ensure_person("Ruth Hollis", "sea swimmer")
    w.record_aired("bulletin", "Light Boats Form Up", None,
                   "Maud Carrick has the light boats out, and Ruth Hollis is set for her dip.", show="news")
    assert w.first_names_today().get("Ruth") == {"Ruth Hollis"}


def test_a_headline_is_read_story_by_story():
    assert writers.headline_parts("Tides Away at Polgrey, Darts Top the Table") == ["Tides Away at Polgrey",
                                                                                   "Darts Top the Table"]
    assert writers.headline_parts("Harrow Street - Busy as the Frost Gathers") == ["Harrow Street",
                                                                                  "Busy as the Frost Gathers"]
    when = datetime(2026, 11, 28, 13, 45)                                     # the Tides fourth, the Wreckers fifth
    assert not sport.slips(writers.headline_parts("Tides Away at Polgrey, Darts Top the Table"), when)
    assert sport.slips(writers.headline_parts("Tides Top the Table, Darts Win Again"), when)


def test_a_street_named_for_its_studios_is_outdoors():
    w = world_mod.seed()
    odd = lambda loc, bd: writers.set_mismatch(NS(location=loc, backdrop=bd, guest_name=None), w, T.feature)  # noqa: E731
    assert odd("Harrow Street studio row, Port Wexley", "main_street") is None
    assert odd("Gallery Lane, Port Wexley", "main_street") is None
    assert "inside a studio" in odd("Harrow Street studio, Port Wexley", "main_street")
