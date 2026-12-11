"""Nobody takes back on air what they just said. On 2026-12-11 the prompt's own bans went out: "it's Priya, no, sorry,
it's Hannah" on the phone-in, "Please welcome Ruth Penrose-free, I mean our guest", "Hal is on the book already"."""
from types import SimpleNamespace as NS

from newsroom import writers


def _script(*texts, guest="Hannah Lowe"):
    return NS(guest_name=guest, lines=[NS(speaker="guest", text=t, guest_name=None) for t in texts])


AIRED = [
    "Morning Jonah, it's Priya, no, sorry, it's Hannah. I'm ringing from Anchor Row.",
    "Please welcome Ruth Penrose-free, I mean our guest, who joins us from the Harbour.",
    "I'm joined by Hal Ashdown, but no, Hal is on the book already, so I'm joined by Eamon Keast.",
    "This is Dougal Crane's workshop, no wait, that's the roofer.",
    "yesterday's high of nine, no, wait, yesterday was nine",
]


def test_every_slip_that_aired_is_caught():
    for text in AIRED:
        assert writers.self_corrections(_script(text)), text


def test_an_ordinary_no_is_left_alone():
    for text in ["No, sorry, it's shut on a Friday.", "Is it open? No, sorry, not till four.",
                 "A gluten-free loaf and a sugar-free jam, I mean it.", "No wait is too long for a pasty.",
                 "I mean, the harbour looks lovely tonight."]:
        assert not writers.self_corrections(_script(text)), text


def test_a_name_taken_back_is_mended_in_code():
    s = _script("Morning Jonah, it's Gerald Ashworth, no, sorry, it's Stephen Yelland. I'm ringing from Fore Street.")
    assert writers.mend_self_corrections(s) == 1
    assert s.lines[0].text == "Morning Jonah, it's Stephen Yelland. I'm ringing from Fore Street."
    assert not writers.self_corrections(s)


def test_the_kinds_the_code_cant_mend_are_left_for_the_log():
    s = _script("This is Dougal Crane's workshop, no wait, that's the roofer.")
    assert writers.mend_self_corrections(s) == 0 and writers.self_corrections(s)


def test_the_house_rules_say_so():
    assert "Nobody corrects themselves on air" in writers._COMMON_RULES


def _interview(monkeypatch, replies):
    from newsroom import llm, world as world_mod
    from newsroom.models import Segment, SegmentType as T
    w = world_mod.seed()
    monkeypatch.setattr(writers, "_recent_guests", writers.deque(maxlen=8))
    asked = []

    def write(task, schema, system, user, **_):
        name, text = replies[min(len(asked), len(replies) - 1)]
        asked.append(user)
        return schema.model_validate({
            "headline": "Second engine costing", "lower_third": "Second engine costing", "guest_name": name,
            "guest_role": "retained firefighter", "guest_gender": "m",
            "lines": [{"speaker": "anchor", "text": "Who's this?"}, {"speaker": "guest", "text": text}]})
    monkeypatch.setattr(llm, "complete_json", write)
    seg = Segment(slot_id=100, type=T.interview, show="news", target_s=60)
    writers.script_segment(seg, w)
    return seg, asked


def test_asked_once_more_and_the_clean_one_airs(monkeypatch):
    seg, asked = _interview(monkeypatch, [
        ("Stephen Yelland", "It's Gerald, no, sorry, it's Stephen. I carry the pager."),
        ("Stephen Yelland", "It's Stephen. I carry the pager.")])
    assert any("SAID AND TAKEN BACK ON AIR" in u for u in asked)
    assert [l.text for l in seg.lines if l.speaker == "guest"] == ["It's Stephen. I carry the pager."]


def test_a_new_ask_that_books_someone_else_is_refused_and_the_name_mended(monkeypatch):
    seg, _ = _interview(monkeypatch, [
        ("Stephen Yelland", "Hello, it's Gerald Ashworth, no, sorry, it's Stephen Yelland. I carry the pager."),
        ("Gerald Ashworth", "Hello, it's Gerald Ashworth. I carry the pager.")])
    assert [l.text for l in seg.lines if l.speaker == "guest"] == ["Hello, it's Stephen Yelland. I carry the pager."]


def test_the_mend_keeps_a_capital():
    s = _script("It's Gerald, no, sorry, it's Stephen. I carry the pager.")
    writers.mend_self_corrections(s)
    assert s.lines[0].text == "It's Stephen. I carry the pager."
