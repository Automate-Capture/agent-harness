"""Tests for all agent_harness modules."""

import pytest

from agent_harness.esg import ExecutionStateGraph, StepStatus
from agent_harness.dependency_analyzer import DependencyAnalyzer
from agent_harness.executor import StepExecutor, StepResult
from agent_harness.feedback_interpreter import FeedbackInterpreter, DiagnosisReport
from agent_harness.patch_generator import PatchGenerator, PatchResult


# ── ESG tests ──

class TestExecutionStateGraph:
    def test_add_step_returns_node_id(self):
        esg = ExecutionStateGraph()
        nid = esg.add_step("s1", "x = 1")
        assert "s1:" in nid

    def test_record_output(self):
        esg = ExecutionStateGraph()
        esg.add_step("s1", "x = 1")
        esg.record_output("s1", {"x": "1"}, "out", "", StepStatus.SUCCESS, 0.01)
        node = esg.get_node("s1")
        assert node["status"] == StepStatus.SUCCESS
        assert node["outputs"] == {"x": "1"}
        assert node["stdout"] == "out"

    def test_get_ancestors_basic(self):
        esg = ExecutionStateGraph()
        esg.add_step("s1", "x = 1")
        esg.add_step("s2", "y = x + 1")
        esg.add_edge("s1", "s2")
        esg.record_output("s1", {"x": "1"}, "", "", StepStatus.SUCCESS, 0.0)
        ancestors = esg.get_ancestors("s2", {"x"})
        assert "s1" in ancestors

    def test_get_ancestors_no_filter(self):
        esg = ExecutionStateGraph()
        esg.add_step("s1", "x = 1")
        esg.add_step("s2", "y = x + 1")
        esg.add_edge("s1", "s2")
        ancestors = esg.get_ancestors("s2")
        assert "s1" in ancestors

    def test_get_subgraph_from(self):
        esg = ExecutionStateGraph()
        esg.add_step("s1", "x = 1")
        esg.add_step("s2", "y = x + 1")
        esg.add_step("s3", "z = y + 1")
        esg.add_edge("s1", "s2")
        esg.add_edge("s2", "s3")
        sub = esg.get_subgraph_from("s1")
        assert sub == ["s1", "s2", "s3"]

    def test_mark_stale_cascades(self):
        esg = ExecutionStateGraph()
        esg.add_step("s1", "x = 1")
        esg.add_step("s2", "y = x + 1")
        esg.add_edge("s1", "s2")
        esg.record_output("s1", {"x": "1"}, "", "", StepStatus.SUCCESS, 0.0)
        esg.record_output("s2", {"y": "2"}, "", "", StepStatus.SUCCESS, 0.0)
        esg.mark_stale("s1")
        assert esg.get_node("s1")["status"] == StepStatus.STALE
        assert esg.get_node("s2")["status"] == StepStatus.STALE

    def test_replay_from_skips_success(self):
        esg = ExecutionStateGraph()
        esg.add_step("s1", "x = 1")
        esg.add_step("s2", "y = x + 1")
        esg.add_step("s3", "z = y + 1")
        esg.add_edge("s1", "s2")
        esg.add_edge("s2", "s3")
        esg.record_output("s1", {}, "", "", StepStatus.SUCCESS, 0.0)
        esg.record_output("s2", {}, "", "", StepStatus.SUCCESS, 0.0)
        esg.record_output("s3", {}, "", "", StepStatus.FAILED, 0.0)
        replay = esg.replay_from("s1")
        assert replay == ["s3"]

    def test_replay_from_includes_stale(self):
        esg = ExecutionStateGraph()
        esg.add_step("s1", "x = 1")
        esg.add_step("s2", "y = x + 1")
        esg.add_edge("s1", "s2")
        esg.mark_stale("s1")
        replay = esg.replay_from("s1")
        assert "s1" in replay
        assert "s2" in replay

    def test_add_step_replaces_old_node(self):
        esg = ExecutionStateGraph()
        esg.add_step("s1", "x = 1")
        nid2 = esg.add_step("s1", "x = 2")
        assert esg.get_node("s1")["source"] == "x = 2"


# ── DependencyAnalyzer tests ──

class TestDependencyAnalyzer:
    def test_get_reads_simple(self):
        reads = DependencyAnalyzer.get_reads("y = x + z")
        assert "x" in reads
        assert "z" in reads

    def test_get_writes_simple(self):
        writes = DependencyAnalyzer.get_writes("y = x + 1")
        assert "y" in writes
        assert "x" not in writes

    def test_get_writes_augmented(self):
        writes = DependencyAnalyzer.get_writes("x += 1")
        assert "x" in writes

    def test_get_reads_attribute_chain(self):
        reads = DependencyAnalyzer.get_reads("val = df.column.values")
        assert "df" in reads

    def test_get_writes_attribute_store(self):
        writes = DependencyAnalyzer.get_writes("obj.attr = 5")
        assert "obj" in writes

    def test_infer_edges(self):
        steps = [
            ("s1", "x = 1"),
            ("s2", "y = x + 1"),
            ("s3", "z = y * x"),
        ]
        edges = DependencyAnalyzer.infer_edges(steps)
        assert ("s1", "s2") in edges
        assert ("s2", "s3") in edges
        assert ("s1", "s3") in edges

    def test_infer_edges_no_dependency(self):
        steps = [("s1", "x = 1"), ("s2", "y = 2")]
        edges = DependencyAnalyzer.infer_edges(steps)
        assert len(edges) == 0

    def test_comprehension_target(self):
        writes = DependencyAnalyzer.get_writes("[x for x in range(10)]")
        assert "x" in writes

    def test_reads_builtins(self):
        reads = DependencyAnalyzer.get_reads("y = len(x)")
        assert "len" in reads
        assert "x" in reads


# ── Executor tests ──

class TestStepExecutor:
    def test_success_execution(self):
        esg = ExecutionStateGraph()
        esg.add_step("s1", "x = 42")
        executor = StepExecutor(esg)
        result = executor.execute("s1", "x = 42")
        assert result.status == StepStatus.SUCCESS
        assert result.exception_type is None
        assert executor.namespace["x"] == 42

    def test_stdout_capture(self):
        esg = ExecutionStateGraph()
        esg.add_step("s1", "print('hello')")
        executor = StepExecutor(esg)
        result = executor.execute("s1", "print('hello')")
        assert "hello" in result.stdout

    def test_failure_execution(self):
        esg = ExecutionStateGraph()
        src = "x = 1 / 0"
        esg.add_step("s1", src)
        executor = StepExecutor(esg)
        result = executor.execute("s1", src)
        assert result.status == StepStatus.FAILED
        assert result.exception_type == "ZeroDivisionError"
        assert result.failing_lineno is not None

    def test_shared_namespace(self):
        esg = ExecutionStateGraph()
        esg.add_step("s1", "a = 10")
        esg.add_step("s2", "b = a + 5")
        executor = StepExecutor(esg)
        executor.execute("s1", "a = 10")
        result = executor.execute("s2", "b = a + 5")
        assert result.status == StepStatus.SUCCESS
        assert executor.namespace["b"] == 15

    def test_esg_updated_after_execution(self):
        esg = ExecutionStateGraph()
        esg.add_step("s1", "x = 99")
        executor = StepExecutor(esg)
        executor.execute("s1", "x = 99")
        node = esg.get_node("s1")
        assert node["status"] == StepStatus.SUCCESS

    def test_wall_time_recorded(self):
        esg = ExecutionStateGraph()
        esg.add_step("s1", "x = 1")
        executor = StepExecutor(esg)
        result = executor.execute("s1", "x = 1")
        assert esg.get_node("s1")["wall_time"] >= 0.0


# ── FeedbackInterpreter tests ──

class TestFeedbackInterpreter:
    def test_diagnose_basic(self):
        esg = ExecutionStateGraph()
        esg.add_step("s1", "x = 1")
        esg.add_step("s2", "y = x / 0")
        esg.add_edge("s1", "s2")
        esg.record_output("s1", {"x": "1"}, "", "", StepStatus.SUCCESS, 0.0)

        executor = StepExecutor(esg)
        executor.execute("s1", "x = 1")
        result = executor.execute("s2", "y = x / 0")

        report = FeedbackInterpreter.diagnose(result, esg)
        assert report.failing_step_id == "s2"
        assert "x" in report.implicated_variables
        assert "s1" in report.root_cause_candidates

    def test_diagnose_no_failure_line(self):
        result = StepResult(
            step_id="s1",
            status=StepStatus.FAILED,
            failing_lineno=None,
        )
        esg = ExecutionStateGraph()
        esg.add_step("s1", "x = 1")
        report = FeedbackInterpreter.diagnose(result, esg)
        assert report.failing_line is None
        assert report.implicated_variables == []

    def test_recommended_patch_target(self):
        esg = ExecutionStateGraph()
        esg.add_step("s1", "data = {}")
        esg.add_step("s2", "result = data['key']")
        esg.add_edge("s1", "s2")
        esg.record_output("s1", {"data": "{}"}, "", "", StepStatus.SUCCESS, 0.0)

        executor = StepExecutor(esg)
        executor.execute("s1", "data = {}")
        result = executor.execute("s2", "result = data['key']")

        report = FeedbackInterpreter.diagnose(result, esg)
        assert report.recommended_patch_target == "s1"


# ── PatchGenerator tests ──

class TestPatchGenerator:
    def test_deterministic_undefined_var(self):
        gen = PatchGenerator(api_key=None)
        result = gen.generate_patch(
            "y = x + 1",
            "NameError: name 'x' is not defined",
        )
        assert isinstance(result, PatchResult)
        assert "x" in result.changed_variables
        assert "x = None" in result.patched_source

    def test_deterministic_valid_python(self):
        gen = PatchGenerator(api_key=None)
        result = gen.generate_patch(
            "y = x + 1\nz = y * 2",
            "NameError: name 'x' is not defined",
        )
        import ast
        ast.parse(result.patched_source)

    def test_deterministic_unknown_error(self):
        gen = PatchGenerator(api_key=None)
        result = gen.generate_patch(
            "x = [1,2,3]",
            "RuntimeError: something unusual",
        )
        assert isinstance(result, PatchResult)
        assert result.patched_source == "x = [1,2,3]"

    def test_patch_result_model(self):
        pr = PatchResult(patched_source="x = 1", changed_variables=["x"], explanation="test")
        assert pr.patched_source == "x = 1"


# ── Integration test ──

class TestIntegration:
    def test_full_pipeline(self):
        esg = ExecutionStateGraph()
        analyzer = DependencyAnalyzer()

        steps = [
            ("s1", "data = [1, 2, 3, 4, 5]"),
            ("s2", "total = sum(data)"),
            ("s3", "avg = total / len(data)"),
        ]

        for step_id, source in steps:
            esg.add_step(step_id, source)

        edges = analyzer.infer_edges(steps)
        for src, dst in edges:
            esg.add_edge(src, dst)

        executor = StepExecutor(esg)
        for step_id, source in steps:
            result = executor.execute(step_id, source)
            assert result.status == StepStatus.SUCCESS

        assert executor.namespace["avg"] == 3.0

        esg.add_step("s1", "data = [10, 20, 30]")
        edges = analyzer.infer_edges([
            ("s1", "data = [10, 20, 30]"),
            ("s2", "total = sum(data)"),
            ("s3", "avg = total / len(data)"),
        ])
        for src, dst in edges:
            try:
                esg.add_edge(src, dst)
            except KeyError:
                pass
        esg.mark_stale("s1")
        replay = esg.replay_from("s1")
        assert "s1" in replay

    def test_failure_diagnosis_and_patch(self):
        esg = ExecutionStateGraph()
        steps = [
            ("s1", "values = []"),
            ("s2", "result = sum(values) / len(values)"),
        ]
        for sid, src in steps:
            esg.add_step(sid, src)
        edges = DependencyAnalyzer.infer_edges(steps)
        for src, dst in edges:
            esg.add_edge(src, dst)

        executor = StepExecutor(esg)
        executor.execute("s1", steps[0][1])
        result = executor.execute("s2", steps[1][1])
        assert result.status == StepStatus.FAILED

        report = FeedbackInterpreter.diagnose(result, esg)
        assert report.failing_step_id == "s2"
        assert len(report.implicated_variables) > 0

        gen = PatchGenerator(api_key=None)
        patch = gen.generate_patch(
            steps[1][1],
            f"{result.exception_type}: {result.exception_msg}",
        )
        assert isinstance(patch, PatchResult)
