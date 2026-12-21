# harness-check

A Claude Code skill and a standard-library Python script that audit agent instruction files.

## Commands

| Command | What it does |
| --- | --- |
| `pytest -q tests` | runs the test suite (needs `pip install pytest`) |
| `python os/skills/harness-check/scripts/check_harness.py .` | runs the check on this repository |
| `claude plugin validate os --profile directory --strict` | checks the plugin the way the Claude plugin directory does |

## Layout

- `os/skills/harness-check/SKILL.md` - the skill Claude Code loads
- `os/skills/harness-check/scripts/check_harness.py` - the checker
- `tests/` - one test per advertised problem, on the fixture in `tests/fixtures/node-web/`
- `install.sh`, `install.ps1` - installers
- `.claude-plugin/marketplace.json` - this repository as a plugin marketplace with one plugin, `os/`
- `os/.claude-plugin/plugin.json`, `os/README.md`, `os/LICENSE` - the plugin; `PRIVACY.md` is its privacy policy
- `skills.sh.json` - tells the `skills` CLI (skills.sh) to look in `os/skills`

## Rules

- The checker stays standard-library only and never runs the project's commands.
- Every check it advertises has a test in `tests/test_check_harness.py`.
- Raise `version` in `os/.claude-plugin/plugin.json` with every change to `os/`: installs stay on the old version until it changes.
- The skill and the plugin README carry no product promotion.
