# Architecture

Agent Harness has five modules in `src/agent_harness/`, about 480 lines in total. The package exports nothing at the top level except `__version__`; import each class from its module.

```mermaid
graph TB
    DA["DependencyAnalyzer<br/>get_reads, get_writes, infer_edges"] -->|edges| ESG
    EXE["StepExecutor<br/>execute, namespace"] -->|record_output| ESG["ExecutionStateGraph<br/>networkx DiGraph"]
    EXE -->|StepResult| FI["FeedbackInterpreter<br/>diagnose"]
    ESG -->|node source, ancestors| FI
    FI -->|DiagnosisReport| CALLER["your agent loop"]
    CALLER -->|source, error text| PG["PatchGenerator<br/>generate_patch"]
    PG -->|PatchResult| CALLER
    CALLER -->|add_step, add_edge| ESG
    ESG -->|replay_from| CALLER
```

The calling loop is yours: the library does not run a loop that diagnoses, patches and replays by itself. In the example in the [Quick Start](getting-started/quick-start.md) each call is made by hand.

## `esg.py`: ExecutionStateGraph

A `networkx.DiGraph`. A node id is `"<step_id>:<sha256 of the source>"`, so changing a step's source gives it a new node. Node fields: `step_id`, `source`, `source_hash`, `status`, `stdout`, `stderr`, `outputs` (name to `repr` string) and `wall_time`. `StepStatus` is one of `PENDING`, `RUNNING`, `SUCCESS`, `FAILED`, `STALE`.

- `add_step` creates a node with status `PENDING`. Adding a step id whose source changed removes the old node and its edges.
- `add_edge(src_step_id, dst_step_id)` adds a dependency. The graph does not check for cycles.
- `get_ancestors(step_id, variable_names=None)` returns the ancestor steps, or only those whose recorded outputs include one of the names. The order is not specified.
- `get_subgraph_from(step_id)` returns the step and its descendants in topological order.
- `mark_stale(step_id)` sets the step and all descendants to `STALE`.
- `replay_from(step_id)` returns, from that subgraph, the steps whose status is `STALE`, `PENDING` or `FAILED`. It does not compare hashes; a changed step is `PENDING` because `add_step` created a new node.

## `dependency_analyzer.py`: DependencyAnalyzer

Static methods built on `ast`. `get_reads` and `get_writes` return sets of names; an attribute access counts for its root name (`df.x = 1` writes `df`, `df.x` reads `df`). `infer_edges(steps)` takes `(step_id, source)` pairs in order and links each step to the last earlier step that wrote a name it reads.

## `executor.py`: StepExecutor and StepResult

`StepExecutor(esg).execute(step_id, source)` compiles the source, runs it with `exec` in one namespace shared by all steps, captures stdout and stderr, and records status, outputs and wall time on the graph. An exception is caught; its type, message and last traceback line number go into the returned `StepResult`. Output names are those new in the namespace after the step; a step that only rebinds an existing name records no output for it. There is no sandbox and no timeout.

## `feedback_interpreter.py`: FeedbackInterpreter and DiagnosisReport

`diagnose(step_result, esg)` takes the failing line from the step's source, parses the names it reads, and asks the graph for ancestors whose outputs include those names. `recommended_patch_target` is the last of those ancestors, which can be an earlier step than the one that failed; in the Quick Start example it is `load`, while the undefined name belongs to `scale`.

## `patch_generator.py`: PatchGenerator and PatchResult

`generate_patch(original_source, error_description, output_schema_constraints=None, execution_context_summary=None)`. With an API key (argument or `OPENAI_API_KEY`) it sends one prompt to an OpenAI chat model (default `gpt-4o`, optional `base_url`) and expects JSON with `patched_source`, `changed_variables` and `explanation`; the patched source must parse. Without a key it applies a rule-based patch: for `name 'x' is not defined` it inserts `x = None` as the first line. A `ZeroDivisionError` is only noted in the explanation; the source is not changed.
