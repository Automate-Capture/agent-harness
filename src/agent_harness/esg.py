"""Execution State Graph — DAG of code blocks with dependency tracking."""

from __future__ import annotations

import enum
import hashlib
from typing import Any

import networkx as nx


class StepStatus(enum.Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    STALE = "STALE"


class ExecutionStateGraph:
    def __init__(self) -> None:
        self._g = nx.DiGraph()
        self._step_to_node: dict[str, str] = {}

    @staticmethod
    def _hash_source(source: str) -> str:
        return hashlib.sha256(source.encode()).hexdigest()

    @staticmethod
    def _make_node_id(step_id: str, source: str) -> str:
        return f"{step_id}:{ExecutionStateGraph._hash_source(source)}"

    @property
    def graph(self) -> nx.DiGraph:
        return self._g

    def add_step(self, step_id: str, source: str) -> str:
        node_id = self._make_node_id(step_id, source)
        old_node = self._step_to_node.get(step_id)
        if old_node and old_node != node_id:
            self._g.remove_node(old_node)
        self._step_to_node[step_id] = node_id
        self._g.add_node(
            node_id,
            step_id=step_id,
            source=source,
            source_hash=self._hash_source(source),
            status=StepStatus.PENDING,
            stdout="",
            stderr="",
            outputs={},
            wall_time=0.0,
        )
        return node_id

    def _resolve(self, step_id: str) -> str:
        node_id = self._step_to_node.get(step_id)
        if node_id is None:
            raise KeyError(f"Unknown step: {step_id}")
        return node_id

    def get_node(self, step_id: str) -> dict[str, Any]:
        return dict(self._g.nodes[self._resolve(step_id)])

    def add_edge(self, src_step_id: str, dst_step_id: str) -> None:
        src = self._resolve(src_step_id)
        dst = self._resolve(dst_step_id)
        self._g.add_edge(src, dst)

    def record_output(
        self,
        step_id: str,
        outputs: dict[str, str],
        stdout: str,
        stderr: str,
        status: StepStatus,
        wall_time: float,
    ) -> None:
        node_id = self._resolve(step_id)
        self._g.nodes[node_id].update(
            outputs=outputs,
            stdout=stdout,
            stderr=stderr,
            status=status,
            wall_time=wall_time,
        )

    def get_ancestors(self, step_id: str, variable_names: set[str] | None = None) -> list[str]:
        node_id = self._resolve(step_id)
        ancestor_nodes = nx.ancestors(self._g, node_id)
        results = []
        for anc in ancestor_nodes:
            anc_data = self._g.nodes[anc]
            if variable_names is None:
                results.append(anc_data["step_id"])
            else:
                written = set(anc_data.get("outputs", {}).keys())
                if written & variable_names:
                    results.append(anc_data["step_id"])
        return results

    def get_subgraph_from(self, step_id: str) -> list[str]:
        node_id = self._resolve(step_id)
        descendants = nx.descendants(self._g, node_id)
        sub_nodes = {node_id} | descendants
        subgraph = self._g.subgraph(sub_nodes)
        ordered = list(nx.topological_sort(subgraph))
        return [self._g.nodes[n]["step_id"] for n in ordered]

    def mark_stale(self, step_id: str) -> None:
        node_id = self._resolve(step_id)
        self._g.nodes[node_id]["status"] = StepStatus.STALE
        for desc in nx.descendants(self._g, node_id):
            self._g.nodes[desc]["status"] = StepStatus.STALE

    def replay_from(self, step_id: str) -> list[str]:
        """Minimal re-execution list: skip nodes whose hash and all ancestor hashes are unchanged and succeeded."""
        subgraph_steps = self.get_subgraph_from(step_id)
        result = []
        for sid in subgraph_steps:
            node = self._g.nodes[self._resolve(sid)]
            if node["status"] in (StepStatus.STALE, StepStatus.PENDING, StepStatus.FAILED):
                result.append(sid)
        return result
