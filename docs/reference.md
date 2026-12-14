# API Reference

Package `agent_harness` (version `0.1.0`), Python 3.10 or later, dependencies `pydantic` and `networkx`. Import each class from its module.

## `agent_harness.dependency_analyzer.DependencyAnalyzer`

All methods are static.

| Method | Returns | Notes |
|---|---|---|
| `get_reads(source: str)` | `set[str]` | Names loaded; for an attribute, its root name. Raises `SyntaxError` on invalid source. |
| `get_writes(source: str)` | `set[str]` | Names stored or deleted, augmented-assignment targets, and the root name of an attribute store. |
| `infer_edges(steps: list[tuple[str, str]])` | `list[tuple[str, str]]` | Steps are `(step_id, source)` in order. An edge `(a, b)` means `b` reads a name whose last earlier writer is `a`. |

```python
from agent_harness.dependency_analyzer import DependencyAnalyzer

DependencyAnalyzer.get_reads("result = x + y")   # {'x', 'y'}
DependencyAnalyzer.get_writes("result = x + y")  # {'result'}
```

## `agent_harness.esg`

### `StepStatus`

`PENDING`, `RUNNING`, `SUCCESS`, `FAILED`, `STALE` (an `enum.Enum`; the values are the same strings).

### `ExecutionStateGraph()`

| Member | Description |
|---|---|
| `add_step(step_id, source) -> str` | Adds a `PENDING` node and returns its id `"<step_id>:<sha256>"`. Replaces an older node for the same step id, with its edges. |
| `add_edge(src_step_id, dst_step_id)` | Adds an edge. `KeyError` if a step is unknown. |
| `record_output(step_id, outputs, stdout, stderr, status, wall_time)` | Stores a run on the node. `StepExecutor` calls this. |
| `get_node(step_id) -> dict` | A copy of the node's fields. |
| `get_ancestors(step_id, variable_names=None) -> list[str]` | Ancestor step ids, optionally only those with a recorded output in `variable_names`. |
| `get_subgraph_from(step_id) -> list[str]` | The step and its descendants in topological order. |
| `mark_stale(step_id) -> None` | Sets the step and its descendants to `STALE`. |
| `replay_from(step_id) -> list[str]` | Steps in the subgraph that are `STALE`, `PENDING` or `FAILED`, in order. |
| `graph` (property) | The underlying `networkx.DiGraph`. |

## `agent_harness.executor`

### `StepResult` (pydantic model)

`step_id`, `status` (`StepStatus`), `stdout`, `stderr`, `exception_type`, `exception_msg`, `failing_lineno`, `outputs_snapshot` (name to `repr` string).

### `StepExecutor(esg)`

| Member | Description |
|---|---|
| `execute(step_id, source) -> StepResult` | Runs the source with `exec` in the shared namespace and records the result on the graph. `Exception` is caught; `SystemExit` and `KeyboardInterrupt` are not. |
| `namespace` (property) | The shared namespace dictionary. |

## `agent_harness.feedback_interpreter`

### `DiagnosisReport` (pydantic model)

`failing_step_id`, `failing_line`, `implicated_variables`, `root_cause_candidates`, `recommended_patch_target`.

### `FeedbackInterpreter.diagnose(step_result, esg) -> DiagnosisReport`

Static method. See [Architecture](architecture.md) for how the fields are filled.

## `agent_harness.patch_generator`

### `PatchResult` (pydantic model)

`patched_source`, `changed_variables`, `explanation`.

### `PatchGenerator(api_key=None, base_url=None, model="gpt-4o")`

`generate_patch(original_source, error_description, output_schema_constraints=None, execution_context_summary=None) -> PatchResult`. Uses the OpenAI client when a key is available (needs `pip install -e ".[llm]"`), otherwise the rule-based fallback.
