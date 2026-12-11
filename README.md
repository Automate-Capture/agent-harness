# Agent Harness

Agent Harness is a small Python library that keeps the code steps an AI agent has written as a graph of what reads what, so that after a failure only the steps that failed or depend on a failed one need to run again.

> **Status:** an experimental implementation from the Research Radar pipeline, installed from source. It is about 480 lines, has one test file with 33 test functions, and records no measurements: nothing here shows how much re-execution it saves in practice. The paper in the repository is a design write-up, not an evaluation. Published code alone does not establish independent reproduction or production readiness.

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)
[![Docs](https://img.shields.io/badge/docs-mkdocs-informational.svg)](https://automate-capture.github.io/agent-harness/)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/figures/replay-dark.svg">
    <img src="docs/assets/figures/replay-light.svg" alt="Three code steps kept as a graph: load, then scale, then total. The scale step fails with a NameError because k is not defined. The harness diagnoses the failing line, produces a patched version of the step, and replays only scale and total, because load already succeeded." width="780">
  </picture>
</p>

A code-writing agent usually works in steps: load the data, transform it, summarise it. Each step uses names created by earlier ones. When step two fails and gets fixed, a plain loop runs everything again. Agent Harness records each step in an *execution state graph* (a directed graph with one node per step and an edge where one step reads a name another wrote). It runs steps in a shared namespace and captures output and errors, reads a failure back to the line and the names involved, offers a patch for the step, and lists which steps need to run again (those marked stale, failed or not yet run), in dependency order.

## Install

```bash
git clone https://github.com/Automate-Capture/agent-harness.git
cd agent-harness
pip install -e ".[dev]"
pip install networkx
```

Python 3.10 or later. The repository is `agent-harness`; the Python package is **`agent_harness`** (in `src/`). `networkx` is imported by `esg.py` but is not listed in `pyproject.toml`, so install it yourself. The optional LLM patch path also needs `openai`, which is not listed either.

## Try it

```python
from agent_harness.dependency_analyzer import DependencyAnalyzer
from agent_harness.esg import ExecutionStateGraph
from agent_harness.executor import StepExecutor
from agent_harness.feedback_interpreter import FeedbackInterpreter
from agent_harness.patch_generator import PatchGenerator

steps = [
    ("load", "data = [1, 2, 3]"),
    ("scale", "scaled = [v * k for v in data]"),
    ("total", "total = sum(scaled)"),
]

esg = ExecutionStateGraph()
executor = StepExecutor(esg)
for step_id, source in steps:
    esg.add_step(step_id, source)
for src, dst in DependencyAnalyzer.infer_edges(steps):
    esg.add_edge(src, dst)

executor.execute("load", steps[0][1])
result = executor.execute("scale", steps[1][1])
print(result.status.value, result.exception_type, result.exception_msg)

diagnosis = FeedbackInterpreter.diagnose(result, esg)
print(diagnosis.failing_line, diagnosis.implicated_variables)

patch = PatchGenerator().generate_patch(steps[1][1], f"{result.exception_type}: {result.exception_msg}")
print(patch.explanation)

# Use your own fix (the rule-based patch only sets k = None), then replay.
fixed = "k = 2\nscaled = [v * k for v in data]"
esg.add_step("scale", fixed)               # replacing a step drops its edges
esg.add_edge("load", "scale")
esg.add_edge("scale", "total")
print(esg.replay_from("scale"))            # ['scale', 'total']
executor.execute("scale", fixed)
print(esg.replay_from("scale"))            # ['total']
```

Printed when run once against this repository:

```
FAILED NameError name 'k' is not defined
scaled = [v * k for v in data] ['v', 'k', 'data']
Initialized undefined variable 'k' to None
['scale', 'total']
['total']
```

Two details visible here. Replacing a step with `add_step` removes the old node together with its edges, so they are added again. And the rule-based patch only initialises the missing name to `None`, which is why the example supplies its own fix.

## How it works

| Piece | File | What it does |
|---|---|---|
| `DependencyAnalyzer` | `dependency_analyzer.py` | Parses source with `ast`; `get_reads`, `get_writes`, and `infer_edges(steps)` which links each step to the last earlier step that wrote a name it reads. |
| `ExecutionStateGraph` | `esg.py` | A `networkx` graph. A node's id is the step id plus a hash of its source, with status `PENDING`, `RUNNING`, `SUCCESS`, `FAILED` or `STALE`. |
| `StepExecutor` | `executor.py` | `exec`s a step in one shared namespace, captures stdout, stderr, the exception and its line, and records the result in the graph. |
| `FeedbackInterpreter` | `feedback_interpreter.py` | `diagnose(step_result, esg)` returns a `DiagnosisReport`: the failing line, the names it reads, and earlier steps that wrote those names. |
| `PatchGenerator` | `patch_generator.py` | `generate_patch(original_source, error_description)` returns a `PatchResult`. With `OPENAI_API_KEY` set it asks an OpenAI chat model (default `gpt-4o`) for a minimal fix; without it, a small rule-based fallback. |

`replay_from(step_id)` walks the step and everything downstream in dependency order and returns those that are `STALE`, `PENDING` or `FAILED`. `mark_stale(step_id)` sets a step and its descendants to `STALE`.

Limits to know about, from reading the code. Steps run with `exec` in the current process, so they are not sandboxed. `diagnose` suggests as `recommended_patch_target` the last earlier step that wrote one of the implicated names; in the example that is `load`, although the missing name is in `scale`. The rule-based patch recognises only an undefined name. The LLM path was not run for this README.

## Reference

`ExecutionStateGraph` (`esg.py`):

```python
esg = ExecutionStateGraph()
node_id = esg.add_step(step_id, source)              # returns "<step_id>:<hash>"
esg.add_edge(src_step_id, dst_step_id)
esg.record_output(step_id, outputs, stdout, stderr, status, wall_time)  # the executor calls this
esg.get_node(step_id)                                # dict of the node's fields
esg.get_ancestors(step_id, variable_names=None)      # list of step ids
esg.get_subgraph_from(step_id)                       # step and descendants, in order
esg.mark_stale(step_id)                              # returns None
esg.replay_from(step_id)                             # list of step ids to run again
esg.graph                                            # property: the networkx DiGraph
```

`StepExecutor(esg).execute(step_id, source)` returns a `StepResult` (pydantic) with `step_id`, `status`, `stdout`, `stderr`, `exception_type`, `exception_msg`, `failing_lineno` and `outputs_snapshot`. The shared namespace is `executor.namespace`.

### Tests

`tests/test_agent_harness.py` (pytest; `pip install -e ".[dev]"` then `pytest tests/`).

## Paper

The repository includes a short paper by the project author, `paper/main.tex` (title: "Code as Agent Harness: A Compositional Execution-State Management System for Long-Horizon Agentic Code Generation"; no PDF is committed, only the LaTeX source and its build files), and `docs/research.md` with the same title. Neither names an external paper this code reimplements. The documentation site is at <https://automate-capture.github.io/agent-harness/>.

## Contributing and licence

See [CONTRIBUTING.md](CONTRIBUTING.md). MIT licence: [LICENSE](LICENSE).
