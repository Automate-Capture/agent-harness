"""Sandboxed step executor with stdout/stderr capture."""

from __future__ import annotations

import contextlib
import io
import time
import traceback
from typing import Any

from pydantic import BaseModel

from agent_harness.esg import ExecutionStateGraph, StepStatus


class StepResult(BaseModel):
    step_id: str
    status: StepStatus
    stdout: str = ""
    stderr: str = ""
    exception_type: str | None = None
    exception_msg: str | None = None
    failing_lineno: int | None = None
    outputs_snapshot: dict[str, str] = {}


class StepExecutor:
    def __init__(self, esg: ExecutionStateGraph) -> None:
        self._esg = esg
        self._namespace: dict[str, Any] = {}

    @property
    def namespace(self) -> dict[str, Any]:
        return self._namespace

    def execute(self, step_id: str, source: str) -> StepResult:
        keys_before = set(self._namespace.keys())
        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()

        start = time.perf_counter()
        try:
            code = compile(source, f"<step:{step_id}>", "exec")
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
                exec(code, self._namespace)
            wall_time = time.perf_counter() - start
            status = StepStatus.SUCCESS
            exc_type = None
            exc_msg = None
            failing_lineno = None
        except Exception as e:
            wall_time = time.perf_counter() - start
            status = StepStatus.FAILED
            exc_type = type(e).__name__
            exc_msg = str(e)
            tb = traceback.extract_tb(e.__traceback__)
            failing_lineno = tb[-1].lineno if tb else None

        keys_after = set(self._namespace.keys())
        new_or_changed = (keys_after - keys_before) | {
            k for k in keys_before & keys_after
            if k not in ("__builtins__",)
        }
        snapshot = {}
        for k in new_or_changed:
            if k == "__builtins__":
                continue
            try:
                snapshot[k] = repr(self._namespace[k])
            except Exception:
                snapshot[k] = "<unrepresentable>"

        outputs_for_esg = {k: snapshot[k] for k in (keys_after - keys_before - {"__builtins__"})}

        self._esg.record_output(
            step_id=step_id,
            outputs=outputs_for_esg,
            stdout=stdout_buf.getvalue(),
            stderr=stderr_buf.getvalue(),
            status=status,
            wall_time=wall_time,
        )

        return StepResult(
            step_id=step_id,
            status=status,
            stdout=stdout_buf.getvalue(),
            stderr=stderr_buf.getvalue(),
            exception_type=exc_type,
            exception_msg=exc_msg,
            failing_lineno=failing_lineno,
            outputs_snapshot=snapshot,
        )
