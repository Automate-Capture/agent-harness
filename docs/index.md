# Agent Harness

Agent Harness is a small Python library that keeps the code steps an AI agent has written as a graph of what reads what, so that after a failure only the steps that failed or depend on a failed one need to run again.

!!! note "Status"
    An experimental implementation from the Research Radar pipeline, installed from source. About 480 lines of code and one test file with 35 test functions. It records no measurements: nothing here shows how much re-execution it saves in practice. The paper in the repository is a design write-up, not an evaluation.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/figures/replay-dark.svg">
  <img src="assets/figures/replay-light.svg" alt="Three code steps kept as a graph: load, then scale, then total. The scale step fails with a NameError because k is not defined. The harness diagnoses the failing line, produces a patched version of the step, and replays only scale and total, because load already succeeded." width="780">
</picture>

## What it does

A code-writing agent usually works in steps: load the data, transform it, summarise it. Each step uses names created by earlier ones. Agent Harness records each step in an *execution state graph*: a directed graph with one node per step and an edge where one step reads a name another step wrote.

- **Dependency analysis.** `DependencyAnalyzer` parses each step with `ast` and links it to the last earlier step that wrote a name it reads.
- **Execution.** `StepExecutor` runs a step with `exec` in one shared namespace and captures stdout, stderr, the exception and the failing line.
- **Diagnosis.** `FeedbackInterpreter` reads a failure back to the failing line, the names on it and the earlier steps that wrote those names.
- **Patching.** `PatchGenerator` returns a patched version of a step: from an OpenAI chat model when `OPENAI_API_KEY` is set, otherwise from a small rule-based fallback.
- **Replay list.** `ExecutionStateGraph.replay_from(step_id)` lists, in dependency order, the step and the steps after it that are stale, pending or failed.

## Install

```bash
git clone https://github.com/Automate-Capture/agent-harness.git
cd agent-harness
pip install -e ".[dev]"
```

The package is not on PyPI. See [Installation](getting-started/installation.md) and the [Quick Start](getting-started/quick-start.md).

## What is not here

- Steps run with `exec` in the current process. They are not sandboxed.
- The rule-based patch recognises only an undefined name, which it sets to `None`. The LLM path has not been run for this documentation.
- Dependencies are inferred from names only. Dynamic code, such as `eval` or attribute access through strings, is not followed.
- There is no multi-agent coordination, no caching across processes, and no measurement of savings.

## Pages

- [Installation](getting-started/installation.md)
- [Quick Start](getting-started/quick-start.md)
- [Architecture](architecture.md)
- [API Reference](reference.md)
- [Research](research.md)
- [Contributing](contributing.md)

MIT licence. See the [LICENSE](https://github.com/Automate-Capture/agent-harness/blob/master/LICENSE) file.
