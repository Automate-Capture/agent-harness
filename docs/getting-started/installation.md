# Installation

Agent Harness is installed from source. It is not published on PyPI.

```bash
git clone https://github.com/Automate-Capture/agent-harness.git
cd agent-harness
pip install -e ".[dev]"
```

The repository is `agent-harness`; the Python package is `agent_harness` (in `src/`).

## Requirements

- Python 3.10 or later.
- `pydantic` 2 and `networkx` 3, installed with the package.
- Optional: `pip install -e ".[llm]"` adds `openai`, used only by the LLM path of `PatchGenerator`. Set `OPENAI_API_KEY` to use it; without the key the rule-based fallback runs.

## Check the install

```bash
pytest tests/
```
