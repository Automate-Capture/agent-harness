"""Figures for the README. Run: python3 figures.py (writes into the parent folder)."""

from pathlib import Path

from figkit import Fig

OUT = Path(__file__).resolve().parent.parent


def replay() -> Fig:
    f = Fig(
        800, 340,
        "Three code steps kept as a graph: load, then scale, then total. The scale step fails "
        "with a NameError because k is not defined. The harness diagnoses the failing line, "
        "produces a patched version of the step, and replays only scale and total, because "
        "load already succeeded.",
    )
    f.tag(24, 22, "Three code steps, each reading what an earlier one wrote")
    y, h, w = 40, 64, 200
    f.box(24, y, w, h, "load", "data = [1, 2, 3]", id="s1")
    f.box(300, y, w, h, "scale (fails)", "scaled = [v * k for v in data]", kind="surface", id="s2")
    f.box(576, y, w, h, "total", "total = sum(scaled)", id="s3")
    f.link("s1", "s2", "data")
    f.link("s2", "s3", "scaled")
    f.tag(24, 150, "What the harness does with the failure")
    y2, h2, w2 = 164, 84, 172
    xs = [24, 220, 416, 612]
    f.box(xs[0], y2, w2, h2, "StepExecutor", "execute() catches NameError: k is not defined, line 1", id="e")
    f.box(xs[1], y2, w2, h2, "FeedbackInterpreter", "diagnose() names the failing line and the variables it reads", id="d")
    f.box(xs[2], y2, w2, h2, "PatchGenerator", "generate_patch() returns new source for the step", id="p")
    f.box(xs[3], y2, w2, h2, "ExecutionStateGraph", "replay_from() returns scale, total. load is skipped", kind="accent", id="r")
    for a, b in ("ed", "dp", "pr"):
        f.link(a, b)
    f.text(24, 282, "Only the steps that failed, are stale or never ran are replayed.", "say")
    f.text(24, 302, "The graph is built by dependency_analyzer, which reads which names each step loads and stores.", "note")
    f.text(24, 322, "Here: load writes data, scale reads data, total reads scaled.", "note")
    return f


if __name__ == "__main__":
    for name, fn in [("replay", replay)]:
        print(fn().save(OUT / name))
