"""The key-problem box: once per key per run, and llm.py raises it where a key is missing or refused."""
import logging

import pytest

from newsroom import alert, llm


@pytest.fixture
def boxes(monkeypatch):
    """The boxes that would have gone up, instead of real ones on the desktop."""
    shown = []
    alert._reset_for_tests()
    monkeypatch.setattr(alert, "_on", lambda: True)
    monkeypatch.setattr(alert, "_box", lambda title, text: shown.append((title, text)))
    yield shown
    alert._reset_for_tests()


def _wait_for(shown, n):
    import time
    for _ in range(100):
        if len(shown) >= n:
            return
        time.sleep(0.01)


def test_one_box_per_key_however_often_it_fails(boxes, caplog):
    with caplog.at_level(logging.ERROR, logger="newsroom.alert"):
        assert alert.key_refused("deepseek_flash", "DEEPSEEK_API_KEY", "authentication failed")
        assert not alert.key_refused("deepseek_flash_think", "DEEPSEEK_API_KEY", "authentication failed")
        assert not alert.key_refused("deepseek_flash", "DEEPSEEK_API_KEY", "authentication failed")
        assert alert.key_refused("Anthropic", "ANTHROPIC_API_KEY", "authentication failed")
    _wait_for(boxes, 2)
    assert [t for t, _ in boxes] == ["Port Wexley: deepseek_flash key problem", "Port Wexley: Anthropic key problem"]
    assert "DEEPSEEK_API_KEY" in boxes[0][1] and "Restart the station" in boxes[0][1]
    assert sum("KEY PROBLEM" in r.message for r in caplog.records) == 2


def test_no_box_when_alerts_are_off(monkeypatch):
    alert._reset_for_tests()
    shown = []
    monkeypatch.setenv("NEWSROOM_ALERTS", "0")
    monkeypatch.setattr(alert, "_box", lambda title, text: shown.append(title))
    assert alert.key_refused("Anthropic", "ANTHROPIC_API_KEY", "authentication failed")   # still logged
    assert shown == []
    alert._reset_for_tests()


def test_a_missing_key_raises_the_box(boxes, monkeypatch):
    prov = llm.CONFIG.llm.provider("deepseek_flash")
    monkeypatch.delenv(prov.api_key_env, raising=False)
    with pytest.raises(llm.LLMUnavailable):
        llm._api_key(prov)
    _wait_for(boxes, 1)
    assert len(boxes) == 1 and prov.api_key_env in boxes[0][1]
