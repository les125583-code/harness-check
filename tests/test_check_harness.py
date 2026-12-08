"""harness-check: each problem it advertises must be caught, and a clean harness must pass."""
import json
import shutil
import subprocess
import sys

import pytest

from conftest import FIXTURES, SKILLS
from check_harness import PROBLEM_CHECKS, check

SCRIPT = SKILLS / "harness-check" / "scripts" / "check_harness.py"
CLEAN_AGENTS = """# notes-api

## Commands
| Command | What it does | Checked |
| --- | --- | --- |
| `npm test` | tests | passed |
| `npm run lint` | syntax check | passed |

## Layout
- `lib/notes.js` - the store
- `node_modules/` - not committed

See [README](README.md).
"""


@pytest.fixture
def proj(tmp_path):
    dest = tmp_path / "node-web"
    shutil.copytree(FIXTURES / "node-web", dest)
    (dest / "AGENTS.md").write_text(CLEAN_AGENTS, encoding="utf-8")
    (dest / "CLAUDE.md").write_text("@AGENTS.md\n", encoding="utf-8")
    return dest


def codes(root, level=None):
    return {f[1] for f in check(root) if level is None or f[0] == level}


def test_clean_harness_passes(proj):
    assert codes(proj, "E") == set() and codes(proj, "W") == set()
    r = subprocess.run([sys.executable, str(SCRIPT), str(proj)], capture_output=True)
    assert r.returncode == 0 and b"PASS: 0 error(s), 0 warning(s)" in r.stdout


def test_there_are_thirteen_problem_checks():
    assert len(PROBLEM_CHECKS) == len(set(PROBLEM_CHECKS)) == 13


def add(proj, text, name="AGENTS.md"):
    with open(proj / name, "a", encoding="utf-8") as f:
        f.write(text)


CASES = {
    "stale-script": lambda p: add(p, "\nBuild with `npm run build`.\n"),
    "stale-target": lambda p: add(p, "\nRun `make test`.\n"),
    "missing-file": lambda p: add(p, "\nSeed with `node scripts/seed.js`.\n"),
    "broken-import": lambda p: add(p, "@docs/agent/missing.md\n", "CLAUDE.md"),
    "secret-like": lambda p: add(p, "\nkey: sk-" + "a1B2" * 8 + "\n"),
    "stale-path": lambda p: add(p, "\nRoutes live in `src/routes/`.\n"),
    "machine-path": lambda p: add(p, "\nLogs: C:\\Users\\someone\\logs\n"),
    "oversized": lambda p: add(p, "".join(f"- rule number {i} about something specific\n" for i in range(320))),
}


@pytest.mark.parametrize("code", sorted(CASES))
def test_each_problem_is_caught(proj, code):
    CASES[code](proj)
    assert code in codes(proj)


def test_no_instructions(proj):
    (proj / "AGENTS.md").unlink()
    (proj / "CLAUDE.md").unlink()
    assert {"no-instructions", "no-test-command"} <= codes(proj, "E")


def test_no_test_command(proj):
    (proj / "AGENTS.md").write_text("# notes\n\nA notes API.\n", encoding="utf-8")
    assert "no-test-command" in codes(proj, "E")


def test_claude_misses_agents(proj):
    (proj / "CLAUDE.md").write_text("Be brief.\n", encoding="utf-8")
    assert "claude-misses-agents" in codes(proj, "W")


def test_import_depth(proj):
    (proj / "CLAUDE.md").write_text("@AGENTS.md\n@d/l1.md\n", encoding="utf-8")
    (proj / "d").mkdir()
    for i in range(1, 7):
        (proj / "d" / f"l{i}.md").write_text(f"level {i}\n@l{i + 1}.md\n" if i < 6 else "level 6\n", encoding="utf-8")
    assert "import-depth" in codes(proj, "W")


def set_remote(proj, url):
    (proj / ".git").mkdir()
    (proj / ".git" / "config").write_text(f'[remote "origin"]\n\turl = {url}\n', encoding="utf-8")


def test_stale_remote_after_an_org_rename(proj):
    set_remote(proj, "git@github.com:new-org/notes-api.git")
    add(proj, "\nUpstream: https://github.com/old-org/notes-api/blob/main/README.md\n"
              "Also see https://github.com/new-org/notes-api/issues and https://github.com/other/notes-api-client\n")
    hits = [f for f in check(proj) if f[1] == "stale-remote"]
    assert len(hits) == 1 and "github.com/old-org/notes-api" in hits[0][4] and "github.com/new-org/notes-api" in hits[0][4]


def test_no_stale_remote_without_a_checkout(proj):
    add(proj, "\nSee https://github.com/someone/notes-api\n")
    assert "stale-remote" not in codes(proj)


def test_every_advertised_check_has_a_test():
    covered = set(CASES) | {"no-instructions", "no-test-command", "claude-misses-agents", "import-depth", "stale-remote"}
    assert covered == set(PROBLEM_CHECKS)


def test_secret_is_masked_and_json_output(proj):
    add(proj, "\ntoken ghp_" + "x" * 36 + "\n")
    r = subprocess.run([sys.executable, str(SCRIPT), str(proj), "--json"], capture_output=True)
    assert r.returncode == 1
    found = json.loads(r.stdout.decode("utf-8"))
    hit = [f for f in found if f["check"] == "secret-like"]
    assert hit and "x" * 10 not in json.dumps(found)


def test_ignored_and_generated_paths_are_not_stale(proj):
    (proj / ".gitignore").write_text("node_modules/\ncoverage/\n*.log\n", encoding="utf-8")
    add(proj, "\nDo not commit `coverage/lcov.info` or `node_modules/`.\n")
    assert "stale-path" not in codes(proj)
