"""Packaging metadata must list what the package imports."""

import re
from pathlib import Path

PYPROJECT = Path(__file__).resolve().parents[1] / "pyproject.toml"


def _dependencies() -> str:
    text = PYPROJECT.read_text()
    match = re.search(r"^dependencies = \[(.*?)\]", text, re.S | re.M)
    assert match, "no dependencies list in pyproject.toml"
    return match.group(1)


def test_networkx_is_a_declared_dependency():
    # esg.py imports networkx at module level.
    assert "networkx" in _dependencies()


def test_pydantic_is_a_declared_dependency():
    assert "pydantic" in _dependencies()
