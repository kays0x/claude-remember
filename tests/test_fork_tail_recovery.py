"""Fork behaviour: SessionStart recovers the unsaved TAIL of the previous
session, through save-session.sh --recover, without re-saving a session whose
recorded position already covers its transcript.

The harness (project fixture, recording save-session.sh stub, deferred-phase
wait) is test_recovery_save_stacking_1086.py's own.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_recovery_save_stacking_1086 as harness

pytestmark = harness.pytestmark
PREV = harness.PREV
PREV_LINES = 5  # what harness._startup_project writes for PREV


@pytest.mark.parametrize(
    ("sessions", "expected"),
    [
        pytest.param({}, [f"{PREV} --recover"], id="never-saved"),
        pytest.param({PREV: PREV_LINES - 2}, [f"{PREV} --recover"], id="tail-unsaved"),
        pytest.param({PREV: PREV_LINES}, [], id="fully-saved"),
    ],
)
@pytest.mark.parametrize("roster_marker", [True, False], ids=["marker", "no-marker"])
def test_previous_session_recovery(tmp_path, sessions, expected, roster_marker):
    home, project, remember, current = harness._startup_project(tmp_path)
    tmp = remember / "tmp"
    (tmp / "last-save.json").write_text(json.dumps({"sessions": sessions}))
    if not roster_marker:
        (tmp / "capture-alive.d" / PREV).unlink()
        # An epoch older than PREV's transcript: the one-time upgrade grace is
        # spent, so only the store's own records can vouch for the session.
        epoch = tmp / "roster-epoch"
        epoch.write_text("")
        os.utime(epoch, (1, 1))
        if not sessions:
            expected = []  # #1046: nothing ties this session to this store
    record = tmp_path / "save-calls.txt"
    root = harness._plugin_root_with_slow_recording_stub(tmp_path, record)
    env = harness._env(home, project, remember, root)
    env["REMEMBER_DEFER"] = "0"  # run the deferred phase inline: no race

    harness._resume(root, env, harness._payload(harness.CURRENT, str(current)), remember)

    assert harness._wait_for(
        lambda: harness._marker_finished(tmp / f"deferred-{harness.CURRENT}.pid")
    )
    assert harness._calls(record) == expected
