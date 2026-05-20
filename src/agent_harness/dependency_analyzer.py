"""AST-based variable binding analysis for dependency inference."""

from __future__ import annotations

import ast


class DependencyAnalyzer:
    @staticmethod
    def get_reads(source: str) -> set[str]:
        tree = ast.parse(source)
        reads: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                reads.add(node.id)
            elif isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Load):
                root = DependencyAnalyzer._root_name(node)
                if root:
                    reads.add(root)
        return reads

    @staticmethod
    def get_writes(source: str) -> set[str]:
        tree = ast.parse(source)
        writes: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
                writes.add(node.id)
            elif isinstance(node, ast.AugAssign):
                target = node.target
                if isinstance(target, ast.Name):
                    writes.add(target.id)
                elif isinstance(target, ast.Attribute):
                    root = DependencyAnalyzer._root_name(target)
                    if root:
                        writes.add(root)
            elif isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store):
                root = DependencyAnalyzer._root_name(node)
                if root:
                    writes.add(root)
        return writes

    @staticmethod
    def _root_name(node: ast.AST) -> str | None:
        while isinstance(node, ast.Attribute):
            node = node.value
        if isinstance(node, ast.Name):
            return node.id
        return None

    @staticmethod
    def infer_edges(steps: list[tuple[str, str]]) -> list[tuple[str, str]]:
        edges: list[tuple[str, str]] = []
        last_writer: dict[str, str] = {}
        for step_id, source in steps:
            reads = DependencyAnalyzer.get_reads(source)
            for var in reads:
                if var in last_writer and last_writer[var] != step_id:
                    edge = (last_writer[var], step_id)
                    if edge not in edges:
                        edges.append(edge)
            writes = DependencyAnalyzer.get_writes(source)
            for var in writes:
                last_writer[var] = step_id
        return edges
