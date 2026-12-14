# Quick Start

Install first: see [Installation](installation.md). Every example below was run against this repository.

## Infer dependencies between steps

```python
from agent_harness.dependency_analyzer import DependencyAnalyzer

print(DependencyAnalyzer.get_writes("x = 10; y = x + 5"))   # {'x', 'y'}
print(DependencyAnalyzer.get_reads("x = 10; y = x + 5"))    # {'x'}

steps = [
    ("step_1", "x = 10; y = x + 5"),
    ("step_2", "z = y * 2"),
]
print(DependencyAnalyzer.infer_edges(steps))                 # [('step_1', 'step_2')]
```

`infer_edges` links each step to the last earlier step that wrote a name it reads.

## Build the graph and run steps

```python
from agent_harness.dependency_analyzer import DependencyAnalyzer
from agent_harness.esg import ExecutionStateGraph
from agent_harness.executor import StepExecutor

steps = [
    ("step_1", "def add(a, b):\n    return a + b"),
    ("step_2", "result = add(5, 3)"),
]

esg = ExecutionStateGraph()
executor = StepExecutor(esg)
for step_id, source in steps:
    esg.add_step(step_id, source)
for src, dst in DependencyAnalyzer.infer_edges(steps):
    esg.add_edge(src, dst)

for step_id, source in steps:
    executor.execute(step_id, source)

print(executor.namespace["result"])                 # 8
print(esg.get_node("step_2")["status"].value)       # SUCCESS
print(esg.get_node("step_2")["outputs"])            # {'result': '8'}
print(esg.replay_from("step_1"))                    # []
```

The executor records each step's status, output names (as `repr` strings), stdout and stderr on its graph node. After both steps succeed there is nothing to replay.

## Diagnose a failure and list what to replay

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
# FAILED NameError name 'k' is not defined

diagnosis = FeedbackInterpreter.diagnose(result, esg)
print(diagnosis.failing_line, diagnosis.implicated_variables)
# scaled = [v * k for v in data] ['v', 'k', 'data']

patch = PatchGenerator().generate_patch(
    steps[1][1], f"{result.exception_type}: {result.exception_msg}"
)
print(patch.explanation)
# Initialized undefined variable 'k' to None  (rule-based path, no OPENAI_API_KEY)

# The rule-based patch only sets k = None, so supply a fix and replay.
fixed = "k = 2\nscaled = [v * k for v in data]"
esg.add_step("scale", fixed)          # replacing a step drops its edges
esg.add_edge("load", "scale")
esg.add_edge("scale", "total")
print(esg.replay_from("scale"))       # ['scale', 'total']
executor.execute("scale", fixed)
print(esg.replay_from("scale"))       # ['total']
```

Replacing a step with `add_step` removes the old node together with its edges, so the edges are added again. `PatchGenerator` uses an OpenAI chat model when `OPENAI_API_KEY` is set; that path was not run for this page.
