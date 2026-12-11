"""A warning for whoever is at the PC, never for the viewers: a key the provider turned away.

An expired or missing key doesn't stop the station. Every script quietly falls back to a template (or DeepSeek's
back office to Sonnet), the picture looks normal, and the only sign is a line in the log (2026-11-25: a night on
templates before anyone noticed). So the first time a provider refuses its key in a run, this puts a Windows
message box on top of everything, and it stays until someone clicks OK.

The box is a desktop window of its own: OBS records the station's window by Windows Graphics Capture, which takes
that one window's own pixels, so the box never reaches a recording or the stream even when it sits over the
picture. It doesn't take the focus, and the station carries on behind it.

One box per key per run (both DeepSeek routes share one key, both Claude models another), so a dead key doesn't
stack up hundreds of them. NEWSROOM_ALERTS=0 turns the boxes
off (the tests do), and they are never shown off Windows; the ERROR log line is written either way.
"""
from __future__ import annotations

import logging
import os
import sys
import threading
from datetime import datetime

log = logging.getLogger(__name__)

_SHOWN: set[str] = set()
_LOCK = threading.Lock()

_MB_OK = 0x0
_MB_ICONWARNING = 0x30
_MB_TOPMOST = 0x40000


def _on() -> bool:
    return sys.platform == "win32" and os.environ.get("NEWSROOM_ALERTS", "1") != "0"


def _box(title: str, text: str) -> None:
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, text, title, _MB_OK | _MB_ICONWARNING | _MB_TOPMOST)
    except Exception as e:  # noqa: BLE001 - a warning that can't be shown must never take the station down
        log.warning("alert: couldn't show the message box (%s)", e)


def key_refused(provider: str, key_env: str, why: str) -> bool:
    """`provider` turned its key away (`why`: what it said). Logs an ERROR and, the first time for this
    key in the run, shows the box. True if this call was the first for the key, so the box (when on) went up."""
    mark = key_env or provider
    with _LOCK:
        if mark in _SHOWN:
            return False
        _SHOWN.add(mark)
    when = datetime.now().strftime("%H:%M")
    log.error("KEY PROBLEM: %s, %s at %s (%s); its scripts are falling back until the key is replaced",
              provider, key_env or "its key", when, why)
    if _on():
        text = (f"{provider}: a problem with {key_env or 'its key'} at {when}.\n\n{why}\n\n"
                f"Until {key_env or 'the key'} is replaced (the User environment variable), the station "
                f"carries on, but what this provider would write comes from templates or a fallback model.\n\n"
                f"Restart the station after replacing the key.")
        threading.Thread(target=_box, args=(f"Port Wexley: {provider} key problem", text),
                         name="key-alert", daemon=True).start()
    return True


def _reset_for_tests() -> None:
    with _LOCK:
        _SHOWN.clear()
