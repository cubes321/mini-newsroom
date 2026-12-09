"""Recording the programmes in OBS: when a file starts and stops, the station's own feed (--obs), and
the sound output the station plays into."""
import logging
import time

import pytest

from newsroom import obs
from newsroom import __main__ as station
from newsroom.special import REPEAT_SLOT


class Fake:
    """A Recorder that writes down what it was told."""

    def __init__(self):
        self.now, self.calls = None, []

    def start(self, name):
        self.now = name
        self.calls.append(("start", name))

    def stop(self):
        self.calls.append(("stop", self.now))
        self.now = None


def line(slot, seg_type, show):
    return f"12:00:00 INFO  newsroom.player: playing slot {slot} {seg_type} (30.0s, 4 lines) [{show}]"


def run(*segments, teletext=2):
    rec = Fake()
    d = obs.Director(rec, teletext)
    for s in segments:
        d.line(line(*s))
    d.close()
    return rec.calls


def test_a_programme_runs_from_its_bumper_to_the_news():
    calls = run((1, "bumper", "quayside"), (2, "feature", "quayside"), (3, "advert", "-"),
                (4, "feature", "quayside"), (5, "headlines", "news"), (6, "headlines", "news"))
    assert calls == [("start", "Quayside"), ("stop", "Quayside")]


def test_the_next_show_starts_a_new_file():
    calls = run((1, "bumper", "quayside"), (2, "feature", "quayside"), (3, "bumper", "rockpool"))
    assert calls[:2] == [("start", "Quayside"), ("stop", "Quayside")]
    assert calls[2][0] == "start" and calls[2][1] != "Quayside"


def test_overnight_leftovers_and_the_documentary_repeat_are_not_recorded():
    assert run((1, "feature", "quayside"), (REPEAT_SLOT, "documentary", "news")) == []


def test_the_documentary_is_a_programme_of_its_own():
    assert run((1, "headlines", "news"), (7, "documentary", "news"), (8, "headlines", "news")) == [
        ("start", obs.DOCUMENTARY), ("stop", obs.DOCUMENTARY)]


def test_a_film_overnight_ends_at_whatever_comes_next():
    """2026-12-03: the 03:26 special's file ran 628 s for a 280 s film, through two repeats, a teletext page and a
    feature, until the 03:36 bulletin; the 04:55 one took a feature in too."""
    calls = run((511, "testcard", "overnight"), (1000006, "documentary", "news"), (512, "interview", "magazine"),
                (513, "interview", "magazine"), (514, "teletext", "overnight"), (516, "bulletin", "news"),
                teletext=0)
    assert calls == [("start", obs.DOCUMENTARY), ("stop", obs.DOCUMENTARY)]
    assert run((1, "documentary", "news"), (2, "advert", "-"), (3, "feature", "magazine")) == [
        ("start", obs.DOCUMENTARY), ("stop", obs.DOCUMENTARY)]                      # an advert leaves it running
    assert run((1, "documentary", "news"), (2, "documentary", "news")) == [
        ("start", obs.DOCUMENTARY), ("stop", obs.DOCUMENTARY)] * 2                  # two films, two files
    assert run((1, "documentary", "news"), (REPEAT_SLOT, "documentary", "news")) == [
        ("start", obs.DOCUMENTARY), ("stop", obs.DOCUMENTARY)]                      # not on into last night's


def test_teletext_records_only_its_first_blocks():
    calls = run((1, "teletext", "overnight"), (2, "card", "overnight"), (3, "teletext", "overnight"),
                (4, "card", "overnight"), (5, "teletext", "overnight"), teletext=2)
    assert calls == [("start", obs.TELETEXT), ("stop", obs.TELETEXT)] * 2


@pytest.fixture
def fake_obs(monkeypatch):
    made = []

    def recorder(dry, say):
        made.append(Fake())
        return made[-1]

    monkeypatch.setattr(obs, "Recorder", recorder)
    yield made
    obs.detach(wait_s=5)


def test_the_station_feeds_its_own_recorder(fake_obs, caplog):
    caplog.set_level(logging.INFO, "newsroom.player")  # as the station's own logging is
    obs.attach()
    player = logging.getLogger("newsroom.player")
    player.info("%s slot %d %s (%.1fs, %d lines) [%s]%s", "playing", 1, "bumper", 30.0, 4, "quayside", "")
    player.info("buffer is fine")                   # not a cue
    obs.detach(wait_s=5)
    assert fake_obs[0].calls == [("start", "Quayside"), ("stop", "Quayside")]
    assert obs._handler is None and not any(isinstance(h, obs._Feed) for h in player.handlers)


def test_obs_being_off_never_stops_the_station(monkeypatch, caplog):
    def off(dry, say):
        raise obs.Off("OBS isn't answering")

    monkeypatch.setattr(obs, "Recorder", off)
    caplog.set_level(logging.INFO)
    obs.attach()
    logging.getLogger("newsroom.player").info("playing slot 1 bumper (30.0s, 4 lines) [quayside]")
    t0 = time.monotonic()
    obs.detach(wait_s=5)
    assert time.monotonic() - t0 < 5
    assert "not recording" in caplog.text


def test_obs_opened_after_the_station_is_found_at_a_later_break(monkeypatch, caplog):
    """The first look failing was final: OBS opened a minute late and nothing was recorded all night."""
    made, looks = [], []

    def recorder(dry, say):
        looks.append(1)
        if len(looks) < 3:
            raise obs.Off("OBS isn't answering")
        made.append(Fake())
        return made[-1]

    monkeypatch.setattr(obs, "Recorder", recorder)
    monkeypatch.setattr(obs, "RETRY_S", 0.0)
    monkeypatch.setattr(obs, "obs_client", lambda: (_ for _ in ()).throw(obs.Off("no OBS in a test")))
    caplog.set_level(logging.INFO)
    obs.attach()
    player = logging.getLogger("newsroom.player")
    player.info("playing slot 1 bulletin (30.0s, 4 lines) [news]")       # not a break: no look
    player.info("playing slot 2 bumper (30.0s, 4 lines) [quayside]")     # looks, still off
    player.info("playing slot 3 bulletin (30.0s, 4 lines) [quayside]")
    player.info("playing slot 4 bumper (30.0s, 4 lines) [outabout]")     # found: recording from this bumper
    obs.detach(wait_s=5)
    assert len(looks) == 3 and "not recording yet" in caplog.text
    assert made[0].calls == [("start", "Out And About"), ("stop", "Out And About")]


def test_the_obs_password_never_reaches_the_log(monkeypatch, tmp_path, caplog):
    import obsws_python

    cfg = tmp_path / "obs-studio" / "plugin_config" / "obs-websocket" / "config.json"
    cfg.parent.mkdir(parents=True)
    cfg.write_text('{"server_enabled": true, "auth_required": true, "server_password": "s3cret-pw"}')
    monkeypatch.setenv("APPDATA", str(tmp_path))

    def client(host, port, password, timeout):     # as the library does on connecting
        logging.getLogger("obsws_python.baseclient.ObsClient").info(
            f"Connecting with parameters: host='{host}' port={port} password='{password}'")
        return object()

    monkeypatch.setattr(obsws_python, "ReqClient", client)
    caplog.set_level(logging.INFO)
    obs.obs_client()
    assert "s3cret-pw" not in caplog.text


class FakeOBS:
    """OBS's WebSocket as the recorder sees it: `lag` status reads still say active after a stop."""

    def __init__(self, tmp_path, lag=0, recording=False):
        self.tmp, self.lag, self.active, self.calls, self.n = tmp_path, lag, recording, [], 0

    def get_record_status(self):
        if self.lag and not self.active:
            self.lag -= 1
            return type("S", (), {"output_active": True})()
        return type("S", (), {"output_active": self.active})()

    def start_record(self):
        self.calls.append("start")
        self.active = True

    def stop_record(self):
        self.calls.append("stop")
        if not self.active:
            from obsws_python.error import OBSSDKRequestError
            raise OBSSDKRequestError("StopRecord", 501, None)
        self.active, self.n = False, self.n + 1
        out = self.tmp / f"2026-12-07 21-10-{self.n:02d}.mp4"
        out.write_bytes(b"")
        return type("R", (), {"output_path": str(out)})()


def recorder(ws):
    rec = obs.Recorder(dry=True, say=lambda s: None, sleep=lambda s: None)
    rec.dry, rec.ws = False, ws
    return rec


def test_a_stop_still_settling_does_not_cost_the_next_programme(tmp_path):
    """2026-12-07 21:10:41: Wexley Wits was stopped and saved, OBS still said it was recording, the recorder stopped
    it again, OBS answered 501, and Marina Row was never started."""
    ws = FakeOBS(tmp_path)
    rec = recorder(ws)
    rec.start("Wexley Wits")
    rec.stop()
    ws.lag = 3                                      # the stop hasn't settled yet
    rec.start("Marina Row")
    assert ws.calls == ["start", "stop", "start"] and ws.active
    assert any("Wexley Wits" in p.name for p in tmp_path.iterdir())


def test_a_recording_nobody_here_started_is_stopped_under_obss_name(tmp_path):
    ws = FakeOBS(tmp_path, recording=True)
    rec = recorder(ws)
    rec.start("Quayside")
    assert ws.calls == ["stop", "start"] and ws.active
    assert [p.name for p in tmp_path.iterdir()] == ["2026-12-07 21-10-01.mp4"]     # not called Quayside


def test_an_output_is_picked_by_part_of_its_name():
    names = ["Headphones (Realtek USB Audio)", "CABLE Input (VB-Audio Virtual Cable)"]
    assert station.pick_output("CABLE Input", names) == names[1]
    assert station.pick_output("cable", names) == names[1]
    assert station.pick_output(names[0], names) == names[0]
    assert station.pick_output("Speakers", names) is None


def test_a_recordings_name_keeps_an_apostrophe_lower_case():
    """2026-11-20: the Kettle's recording was saved as "The Kettle'S On"."""
    import entertainment
    from newsroom import obs

    undo = entertainment.use()
    try:
        assert obs.programme("links", "kettle") == "The Kettle's On"
        assert obs.programme("links", "highwater") == "High Water"
    finally:
        undo()
