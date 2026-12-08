# harness-check

A Claude Code skill and a standard-library Python script that audit agent instruction files.

## Commands

| Command | What it does |
| --- | --- |
| `pytest -q tests` | runs the test suite (needs `pip install pytest`) |
| `python os/skills/harness-check/scripts/check_harness.py .` | runs the check on this repository |

## Layout

- `os/skills/harness-check/SKILL.md` - the skill Claude Code loads
- `os/skills/harness-check/scripts/check_harness.py` - the checker
- `tests/` - one test per advertised problem, on the fixture in `tests/fixtures/node-web/`
- `install.sh`, `install.ps1` - installers

## Rules

- The checker stays standard-library only and never runs the project's commands.
- Every check it advertises has a test in `tests/test_check_harness.py`.
