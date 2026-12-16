"""Cursor traces with the answers this version gives, for the Rust rewrite.

``tests/traces/dwell_traces.json`` holds simulated cursor paths and what the
dwell detector and the movement detector made of them. The rewrite replays the
same samples and has to give the same answers, so dwelling feels the same.

Rewrite the file after a deliberate change in behaviour:

    python tests/dwell_traces.py

File format: times are whole milliseconds. Each trace has a ``config``,
``samples`` as [time, x, y], ``calls`` (detector calls made just before the
sample with that index) and the answers: ``fired`` (indexes of the samples at
which a dwell fired) and ``movement`` (one letter per sample: m moving,
s settling, d dwelling).
"""

import json
import random
from pathlib import Path

from dwellpy.core.dwell_algorithm import DwellDetector
from dwellpy.ui.components import cursor_movement_detector
from dwellpy.ui.components.cursor_movement_detector import CursorMovementDetector

TRACE_FILE = Path(__file__).parent / "traces" / "dwell_traces.json"

# Thresholds end in half a millisecond and samples fall on whole ones, so no
# answer depends on how a language rounds a time that is exactly on the limit.
CONFIGS = [
    {"move_limit": 5, "dwell_ms": 1000.5, "min_gap_ms": 600.5, "appear_ms": 200.5},
    {"move_limit": 13, "dwell_ms": 300.5, "min_gap_ms": 600.5, "appear_ms": 200.5},
    {"move_limit": 3, "dwell_ms": 100.5, "min_gap_ms": 600.5, "appear_ms": 100.5},
    {"move_limit": 20, "dwell_ms": 2000.5, "min_gap_ms": 1000.5, "appear_ms": 1000.5},
]


def replay(trace):
    """Run a trace through the detectors; returns {'fired': [...], 'movement': '...'}."""
    config = trace["config"]
    now = [0.0]

    def clock():
        return now[0]

    detector = DwellDetector(radius=config["move_limit"], dwell_time=config["dwell_ms"] / 1000,
                             min_gap=config["min_gap_ms"] / 1000, clock=clock)
    movement = CursorMovementDetector(dwell_delay=config["appear_ms"] / 1000)
    calls = {call["at"]: call for call in trace["calls"]}

    fired, states = [], []
    real_time = cursor_movement_detector.time
    cursor_movement_detector.time = type("Clock", (), {"monotonic": staticmethod(clock)})
    try:
        for index, (ms, x, y) in enumerate(trace["samples"]):
            now[0] = ms / 1000
            call = calls.get(index)
            if call and call["call"] == "restart":
                detector.restart(hold=call["hold_ms"] / 1000)
            elif call:
                detector.reset()
            detector.add_position((x, y))
            if detector.check_dwell()[0]:
                fired.append(index)
            states.append(movement.update_position((x, y))[0])
    finally:
        cursor_movement_detector.time = real_time
    return {"fired": fired, "movement": "".join(states)}


class _Path:
    """Builds samples about 100 ms apart, as the polling timer delivers them."""

    def __init__(self, rng):
        self.rng = rng
        self.ms = 5000
        self.x, self.y = 800.0, 500.0
        self.samples = []

    def put(self, x, y):
        self.samples.append([self.ms, round(x), round(y)])
        # Mostly on time, sometimes late: the GUI thread is busy now and then.
        # No multiples of 2 or 5, so a speed is never exactly on the movement
        # detector's limit of 30 px/s, where rounding would decide.
        self.ms += self.rng.choice([97, 99, 99, 101, 101, 103, 109, 173])

    def rest(self, count, tremor=0):
        for _ in range(count):
            self.put(self.x + self.rng.randint(-tremor, tremor),
                     self.y + self.rng.randint(-tremor, tremor))

    def glide(self, dx, dy, count):
        for _ in range(count):
            self.x += dx / count
            self.y += dy / count
            self.put(self.x, self.y)


def _still(path):
    path.rest(60)


def _tremor(path):
    for size in (1, 2, 4, 8, 14):
        path.rest(30, tremor=size)


def _drift(path):
    for step in (1, 2, 4, 6, 12, 19):
        path.glide(step * 25, -step * 10, 25)


def _targets(path):
    for _ in range(12):
        path.glide(path.rng.randint(-400, 400), path.rng.randint(-300, 300), path.rng.randint(2, 9))
        path.rest(path.rng.randint(2, 30), tremor=path.rng.randint(0, 3))


def _twitches(path):
    """Leave a spot and come straight back: must not turn into a double-click."""
    for size in (4, 6, 14, 22):
        path.rest(8)
        path.glide(size, 0, 1)
        path.glide(-size, 0, 2)
        path.rest(25)


def _restless(path):
    """Always on the move: nothing may fire."""
    for direction in (1, -1, 1):
        path.glide(direction * 1200, direction * 300, 40)


SCENARIOS = {"still": _still, "tremor": _tremor, "drift": _drift,
             "targets": _targets, "twitches": _twitches, "restless": _restless}


def build():
    traces = []
    for config_index, config in enumerate(CONFIGS):
        for name, scenario in SCENARIOS.items():
            for with_calls in (False, True):
                rng = random.Random(f"{name}-{config_index}-{with_calls}")
                path = _Path(rng)
                scenario(path)
                calls = []
                if with_calls:
                    for at in sorted(rng.sample(range(len(path.samples)), 5)):
                        kind = rng.choice(["restart", "restart", "reset"])
                        call = {"at": at, "call": kind}
                        if kind == "restart":
                            call["hold_ms"] = rng.choice([0, 1000.5])
                        calls.append(call)
                trace = {"name": f"{name}-{config_index}" + ("-calls" if with_calls else ""),
                         "config": config, "calls": calls, "samples": path.samples}
                trace.update(replay(trace))
                traces.append(trace)
    return traces


def main():
    traces = build()
    TRACE_FILE.parent.mkdir(exist_ok=True)
    lines = ",\n".join(json.dumps(trace, separators=(",", ":")) for trace in traces)
    TRACE_FILE.write_text(f"[\n{lines}\n]\n", encoding="utf-8", newline="\n")
    print(f"{len(traces)} traces, {sum(len(t['samples']) for t in traces)} samples, "
          f"{sum(len(t['fired']) for t in traces)} dwells")


if __name__ == "__main__":
    main()
