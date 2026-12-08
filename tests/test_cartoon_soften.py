"""A line Pocket runs on with is retried with its very short sentences joined by commas (2026-12-08)."""
from entertainment.cartoons import _soften


def test_short_sentences_run_on_with_a_comma_and_the_words_stay():
    assert _soften("Peas. Then sprouts. It only gets worse.") == "Peas, Then sprouts, It only gets worse."
    assert _soften("It is gone. It sniffed the star.") == "It is gone, It sniffed the star."


def test_long_sentences_the_last_one_and_titles_are_left_alone():
    assert _soften("Hello there my friend. Yes.") == "Hello there my friend. Yes."
    assert _soften("Mr. Smith is here.") == "Mr. Smith is here."
