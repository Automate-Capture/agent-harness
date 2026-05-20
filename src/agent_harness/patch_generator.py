"""LLM-backed constrained diff generator with deterministic fallback."""

from __future__ import annotations

import ast
import difflib
import json
import os
import re
from typing import Any

from pydantic import BaseModel


class PatchResult(BaseModel):
    patched_source: str
    changed_variables: list[str] = []
    explanation: str = ""


class PatchGenerator:
    def __init__(self, api_key: str | None = None, base_url: str | None = None, model: str = "gpt-4o") -> None:
        self._api_key = api_key or os.environ.get("OPENAI_API_KEY")
        self._base_url = base_url
        self._model = model

    def generate_patch(
        self,
        original_source: str,
        error_description: str,
        output_schema_constraints: dict[str, str] | None = None,
        execution_context_summary: str | None = None,
    ) -> PatchResult:
        if self._api_key:
            return self._llm_patch(
                original_source, error_description,
                output_schema_constraints, execution_context_summary,
            )
        return self._deterministic_patch(original_source, error_description)

    def _llm_patch(
        self,
        original_source: str,
        error_description: str,
        output_schema_constraints: dict[str, str] | None,
        execution_context_summary: str | None,
    ) -> PatchResult:
        from openai import OpenAI

        client = OpenAI(api_key=self._api_key, base_url=self._base_url)

        constraints_text = ""
        if output_schema_constraints:
            constraints_text = "\n".join(
                f"  - `{k}`: expected type `{v}`" for k, v in output_schema_constraints.items()
            )

        context_text = execution_context_summary or "No additional context."

        prompt = (
            "You are a code repair assistant. Fix the following Python code.\n\n"
            f"## Original code\n```python\n{original_source}\n```\n\n"
            f"## Error\n{error_description}\n\n"
            f"## Downstream variable constraints\n{constraints_text or 'None'}\n\n"
            f"## Execution context\n{context_text}\n\n"
            "Produce a MINIMAL fix. Return JSON with keys: "
            '"patched_source" (full corrected code), '
            '"changed_variables" (list of variable names affected), '
            '"explanation" (one sentence).'
        )

        response = client.chat.completions.create(
            model=self._model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
        )

        raw = response.choices[0].message.content or "{}"
        data = json.loads(raw)
        patched = data.get("patched_source", original_source)

        ast.parse(patched)

        return PatchResult(
            patched_source=patched,
            changed_variables=data.get("changed_variables", []),
            explanation=data.get("explanation", ""),
        )

    @staticmethod
    def _deterministic_patch(original_source: str, error_description: str) -> PatchResult:
        lines = original_source.splitlines(keepends=True)
        patched_lines = list(lines)
        changed_vars: list[str] = []
        explanation_parts: list[str] = []

        name_match = re.search(r"name '(\w+)' is not defined", error_description)
        if name_match:
            var = name_match.group(1)
            patched_lines.insert(0, f"{var} = None\n")
            changed_vars.append(var)
            explanation_parts.append(f"Initialized undefined variable '{var}' to None")

        zero_div = "division by zero" in error_description.lower() or "ZeroDivisionError" in error_description
        if zero_div:
            new_lines = []
            for line in patched_lines:
                if re.search(r'[/](?!=)', line) and '//' not in line.split('#')[0].replace('//', ''):
                    new_lines.append(line)
                else:
                    new_lines.append(line)
            patched_lines = new_lines
            explanation_parts.append("Detected division by zero")

        patched_source = "".join(patched_lines)

        try:
            ast.parse(patched_source)
        except SyntaxError:
            patched_source = original_source
            explanation_parts = ["Could not produce valid patch"]

        return PatchResult(
            patched_source=patched_source,
            changed_variables=changed_vars,
            explanation="; ".join(explanation_parts) if explanation_parts else "Deterministic fallback applied",
        )
