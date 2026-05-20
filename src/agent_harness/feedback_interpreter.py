"""Backward program slicing for failure diagnosis."""

from __future__ import annotations

import ast

from pydantic import BaseModel

from agent_harness.esg import ExecutionStateGraph
from agent_harness.executor import StepResult


class DiagnosisReport(BaseModel):
    failing_step_id: str
    failing_line: str | None = None
    implicated_variables: list[str] = []
    root_cause_candidates: list[str] = []
    recommended_patch_target: str | None = None


class FeedbackInterpreter:
    @staticmethod
    def _extract_reads_from_line(line: str) -> list[str]:
        try:
            tree = ast.parse(line.strip())
        except SyntaxError:
            try:
                tree = ast.parse(line.strip(), mode="eval")
            except SyntaxError:
                return []
        names: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                names.append(node.id)
            elif isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Load):
                root = node
                while isinstance(root, ast.Attribute):
                    root = root.value
                if isinstance(root, ast.Name):
                    names.append(root.id)
        return names

    @staticmethod
    def diagnose(step_result: StepResult, esg: ExecutionStateGraph) -> DiagnosisReport:
        step_id = step_result.step_id
        node = esg.get_node(step_id)
        source = node["source"]
        lines = source.splitlines()

        failing_line = None
        implicated: list[str] = []
        if step_result.failing_lineno is not None and step_result.failing_lineno <= len(lines):
            failing_line = lines[step_result.failing_lineno - 1]
            implicated = FeedbackInterpreter._extract_reads_from_line(failing_line)

        var_set = set(implicated) if implicated else None
        candidates = esg.get_ancestors(step_id, var_set)

        patch_target: str | None = None
        if candidates:
            patch_target = candidates[-1]

        return DiagnosisReport(
            failing_step_id=step_id,
            failing_line=failing_line,
            implicated_variables=implicated,
            root_cause_candidates=candidates,
            recommended_patch_target=patch_target,
        )
