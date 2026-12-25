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


# Claude Code 2.1.277 and later reads AGENTS.md itself, but only when the project has no CLAUDE.md,
# .claude/CLAUDE.md or CLAUDE.local.md (https://code.claude.com/docs/en/memory, read 2026-12-25).
LONG = "".join(f"- rule number {i} about something specific\n" for i in range(320))


def test_agents_md_alone_is_what_claude_loads(proj):
    (proj / "CLAUDE.md").unlink()
    assert codes(proj, "E") == set() and codes(proj, "W") == set()
    assert any(f[2] == "(always loaded)" and f[4].startswith("AGENTS.md plus imports") for f in check(proj))
    add(proj, "\n@docs/agent/missing.md\n" + LONG)
    assert "broken-import" in codes(proj, "E") and "oversized" in codes(proj, "W")
    r = subprocess.run([sys.executable, str(SCRIPT), str(proj)], capture_output=True)
    assert r.returncode == 1 and b"FAIL: 1 error(s), 1 warning(s)" in r.stdout


def test_agents_md_in_dot_claude_counts(proj):
    (proj / "CLAUDE.md").unlink()
    (proj / ".claude").mkdir()
    (proj / "AGENTS.md").rename(proj / ".claude" / "AGENTS.md")
    assert codes(proj, "E") == set() and codes(proj, "W") == set()
    add(proj, "\nBuild with `npm run build`.\n@missing.md\n", ".claude/AGENTS.md")
    assert codes(proj, "E") == {"stale-script", "broken-import"}


def test_at_names_in_code_spans_are_not_imports(proj):
    (proj / "CLAUDE.md").unlink()
    add(proj, "\nRun `npx @scope/tool.js` or `pnpm --filter @app/web.api lint`.\n")
    assert "broken-import" not in codes(proj)


@pytest.mark.parametrize("text", [
    "MUST use @pytest.mark.parametrize when applicable. Mail us @example.com or ask @first.last.",
    "~~~\n@docs/a.md\n~~~",
    "````\n```\n@docs/a.md\n```\n@docs/b.md\n````",
    "- step\n  ```python\n  @app.route\n  @docs/a.md\n  ```",
    "> ```\n> @docs/a.md\n> ```",
    "1. ```\n   @docs/a.md\n   ```",
    "Personal notes: @~/.notes/none-here.md and @notes/local.md",
])
def test_text_that_is_not_an_import_is_not_an_error(proj, text):
    (proj / "CLAUDE.md").unlink()
    with open(proj / ".gitignore", "a", encoding="utf-8") as f:
        f.write("\nnotes/local.md\n")
    add(proj, "\n" + text + "\n")
    assert "broken-import" not in codes(proj)
    add(proj, "\n@docs/really-missing.md and @guide.md\n")            # and real ones after it are still caught
    assert len([f for f in check(proj) if f[1] == "broken-import"]) == 2


@pytest.mark.parametrize("ignore, imports, reported", [
    (".claude/*\n!.claude/CLAUDE.md\n", ".claude/CLAUDE.md: @../AGENTS.md", True),       # git does not ignore AGENTS.md
    ("/*\n!/AGENTS.md\n", "CLAUDE.md: @AGENTS.md", True),
    ("*\n!docs/\n!docs/a.md\n", "CLAUDE.md: @docs/a.md", True),
    ("build/\n", "CLAUDE.md: @vendor/rules.md", True),
    ("/docs/\n", "CLAUDE.md: @sub/docs/a.md", True),
    ("doc[!a-z]/\n", "CLAUDE.md: @docs/a.md", True),
    ("# docs/\n", "CLAUDE.md: @docs/a.md", True),
    ("docs/*.md\n", "CLAUDE.md: @docs/deep/a.md", True),
    ("docs/**.md\n", "CLAUDE.md: @docs/deep/a.md", True),
    ("docs/a.md/\n", "CLAUDE.md: @docs/a.md", True),                                     # a pattern for a folder only
    ("*.md\n", "CLAUDE.md: @../a.md", True),                                              # outside the project
    (".claude/local/\n", "CLAUDE.md: @.claude/local/prefs.md", False),
    ("CLAUDE.local.md\n", ".claude/CLAUDE.md: @../CLAUDE.local.md", False),
    ("private/\n", "CLAUDE.md: @docs/private/a.md", False),
    ("**/*.local.md\n", "CLAUDE.md: @notes.local.md", False),
    ("docs/**/a.md\n", "CLAUDE.md: @docs/x/y/a.md", False),
    ("doc[a-z]/\n", "CLAUDE.md: @docs/a.md", False),
    ("docs/\n!docs/a.md\n", "CLAUDE.md: @docs/a.md", False),                              # the folder stays closed
    ("\ufeffdocs/ \r\nx\r\n", "CLAUDE.md: @docs/a.md", False),
])
def test_missing_imports_are_skipped_only_when_git_ignores_them(proj, ignore, imports, reported):
    where, spec = imports.split(": ")
    for name in ("CLAUDE.md", "AGENTS.md"):
        (proj / name).unlink()
    (proj / where).parent.mkdir(exist_ok=True)
    (proj / where).write_text(f"Run `npm test`.\n{spec}\n", encoding="utf-8")
    (proj / ".gitignore").write_bytes(ignore.encode("utf-8"))
    assert ("broken-import" in codes(proj, "E")) is reported


def test_hidden_agents_md_advice_names_the_real_path(proj):
    (proj / "CLAUDE.md").unlink()
    (proj / ".claude").mkdir()
    (proj / "AGENTS.md").rename(proj / ".claude" / "AGENTS.md")
    (proj / "CLAUDE.local.md").write_text("Be brief.\n", encoding="utf-8")
    hit = [f for f in check(proj) if f[1] == "claude-misses-agents"]
    assert len(hit) == 1 and "@.claude/AGENTS.md" in hit[0][4]
    (proj / "CLAUDE.local.md").write_text("Be brief.\n@.claude/AGENTS.md\n", encoding="utf-8")
    assert not {"claude-misses-agents", "broken-import"} & codes(proj)


def test_a_file_loaded_twice_counts_once(proj):
    (proj / "CLAUDE.md").unlink()
    (proj / ".claude").mkdir()
    (proj / ".claude" / "AGENTS.md").write_text("".join(f"- extra rule number {i} here\n" for i in range(160)), encoding="utf-8")
    add(proj, "\n@.claude/AGENTS.md\n")
    assert "oversized" not in codes(proj)


def test_claude_local_hides_agents_md(proj):
    (proj / "CLAUDE.md").unlink()
    (proj / "CLAUDE.local.md").write_text("Be brief.\n", encoding="utf-8")
    hits = [f for f in check(proj) if f[1] == "claude-misses-agents"]
    assert len(hits) == 1 and hits[0][0] == "W" and hits[0][2] == "CLAUDE.local.md"
    (proj / "CLAUDE.local.md").write_text("Be brief.\n@AGENTS.md\n", encoding="utf-8")
    assert "claude-misses-agents" not in codes(proj)


@pytest.mark.parametrize("name", ["CLAUDE.md", ".claude/CLAUDE.md"])
def test_agents_md_is_not_loaded_next_to_a_claude_md(proj, name):
    (proj / "CLAUDE.md").unlink()
    (proj / ".claude").mkdir(exist_ok=True)
    (proj / name).write_text("Rules live in AGENTS.md.\n", encoding="utf-8")
    add(proj, "\n@docs/agent/missing.md\n" + LONG)
    assert not {"broken-import", "oversized"} & codes(proj)      # Claude Code never loads that file here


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
