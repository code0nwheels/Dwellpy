"""The recorded traces must match what the detectors do now.

A failure means dwelling changed. If that was intended, rewrite the file with
``python tests/dwell_traces.py``; the Rust version is held to the same file.
"""

import copy
import json

import pytest

from dwell_traces import TRACE_FILE, replay

TRACES = json.loads(TRACE_FILE.read_text(encoding="utf-8"))


@pytest.mark.parametrize("trace", TRACES, ids=lambda trace: trace["name"])
def test_detectors_give_the_recorded_answers(trace):
    assert replay(trace) == {"fired": trace["fired"], "movement": trace["movement"]}


@pytest.mark.parametrize("trace", TRACES, ids=lambda trace: trace["name"])
@pytest.mark.parametrize("nudge", [-0.4, 0.4])
def test_answers_do_not_depend_on_rounding(trace, nudge):
    # Otherwise another language could fail a trace without behaving differently
    nudged = copy.deepcopy(trace)
    for key in ("dwell_ms", "min_gap_ms", "appear_ms"):
        nudged["config"][key] += nudge
    assert replay(nudged) == {"fired": trace["fired"], "movement": trace["movement"]}


def test_traces_cover_every_outcome():
    assert any(trace["fired"] for trace in TRACES)
    assert any(not trace["fired"] for trace in TRACES)
    assert set("".join(trace["movement"] for trace in TRACES)) == set("msd")
