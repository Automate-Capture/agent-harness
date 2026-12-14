# Contributing

## Development setup

```bash
git clone https://github.com/Automate-Capture/agent-harness.git
cd agent-harness
pip install -e ".[dev]"
```

## Running tests

```bash
pytest tests/
```

## Code style

The repository configures `ruff` in `pyproject.toml` (line length 100, rules E, F, W, I, UP). Add tests for new behaviour.

## Pull requests

1. Fork the repository and create a branch.
2. Make the change with a test.
3. Run `pytest tests/`.
4. Open a pull request.

## Reporting issues

Include a description of the problem, the steps to reproduce it, the expected and actual behaviour, and the Python version and operating system.
