# Harness Check

**English** · [한국어](README.ko.md) · [日本語](README.ja.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md)

A free Claude Code skill that audits your project's agent instructions:

- `CLAUDE.md`, `AGENTS.md`, `CLAUDE.local.md`, `.claude/CLAUDE.md` and `docs/agent/`
- every file they import

It finds the problems that make an agent quietly run the wrong command or miss your rules.

Instruction files are usually written once, by hand. Then a script gets renamed, a folder moves, an `@import` loses
its file. The agent doesn't complain. It guesses.

All checks are static. It reads files and never runs your project's commands. Standard library only, Python 3.8+.

## What it checks: 13 problems

| Level | Check | What it means |
| --- | --- | --- |
| error | `no-instructions` | no `CLAUDE.md` or `AGENTS.md` at the project root |
| error | `no-test-command` | the project has tests, but no instruction file says how to run them |
| error | `stale-script` | `npm run X` (or pnpm, yarn, bun) where `package.json` has no script X |
| error | `stale-target` | `make X` or `just X` where the Makefile or justfile has no target X |
| error | `missing-file` | `python x.py`, `node x.js`, `./x.sh` … where the file does not exist |
| error | `broken-import` | an `@path` import in `CLAUDE.md` that does not resolve |
| error | `secret-like` | a string shaped like an API key, token or private key (masked in the output) |
| warning | `claude-misses-agents` | `AGENTS.md` exists, but `CLAUDE.md` neither imports nor mentions it |
| warning | `stale-path` | a path in backticks or a link that does not exist (git-ignored and generated folders are skipped) |
| warning | `machine-path` | an absolute path that only exists on one machine |
| warning | `oversized` | always-loaded instructions above about 300 lines or 5,000 tokens |
| warning | `import-depth` | imports nested deeper than Claude Code loads |
| warning | `stale-remote` | a GitHub, GitLab or Bitbucket link to this repository under an owner the git remotes don't have (the organisation or user was renamed) |

This is real output on a small demo project whose `AGENTS.md` had gone stale:

```
ERROR no-test-command       .  the project has tests, but no instruction file says how to run them
ERROR stale-script          AGENTS.md  `npm run build`: package.json has no script 'build'
ERROR missing-file          AGENTS.md  `scripts/seed.js` is run in a command but does not exist
WARN  stale-path            AGENTS.md  `src/routes/` does not exist
WARN  claude-misses-agents  CLAUDE.md  AGENTS.md exists but CLAUDE.md neither imports it (@AGENTS.md) nor mentions it
info  size                  (always loaded)  CLAUDE.md plus imports: 2 lines, about 19 tokens
info  size                  AGENTS.md  11 lines, about 53 tokens
info  size                  CLAUDE.md  2 lines, about 19 tokens

FAIL: 3 error(s), 2 warning(s)
```

## Run it without installing

```
git clone https://github.com/les125583-code/harness-check
python harness-check/os/skills/harness-check/scripts/check_harness.py /path/to/your/repo
python harness-check/os/skills/harness-check/scripts/check_harness.py /path/to/your/repo --json
```

It exits with code 1 when it finds an error.

## Install as a Claude Code plugin

In Claude Code 2.1.275 or later, type this in any session:

```
/plugin install harness-check --marketplace les125583-code/harness-check
```

Or from a terminal:

```
claude plugin marketplace add les125583-code/harness-check
claude plugin install harness-check@formula-checked
```

Then say **"Check my agent harness"** in your repository. To get a new version, run `claude plugin update harness-check@formula-checked`.

For Cursor, Codex and other coding agents, the `skills` CLI installs the same skill:

```
npx skills add les125583-code/harness-check
```

## Install as a Claude Code skill

| | |
| --- | --- |
| Windows | double-click `install-windows.bat` |
| macOS | double-click `install-macos.command` (if macOS blocks it, right-click it and choose Open) |
| Linux, or a terminal on macOS | `bash install.sh` |

This puts the skill in `~/.claude/skills/harness-check/`. You can also copy `os/skills/harness-check` there yourself.

In Claude Code, in your repository, say **"Check my agent harness"**. Claude runs the check, confirms the documented
test command, and proposes fixes. It changes files only when you ask.

| To | Windows | macOS / Linux |
| --- | --- | --- |
| remove it | `install-windows.bat -Uninstall` | `bash install.sh uninstall` |
| install into one project | `install-windows.bat -Scope Project -Project C:\path\to\repo` | `bash install.sh --scope project --project /path/to/repo` |

## Use it in CI

```yaml
- uses: actions/checkout@v4
- run: git clone --depth 1 https://github.com/les125583-code/harness-check /tmp/harness-check
- run: python /tmp/harness-check/os/skills/harness-check/scripts/check_harness.py .
```

This repository checks itself the same way on every push (see `.github/workflows/test.yml`).

## Want the harness written for you?

**Outcome OS** is a paid set of Claude Code skills by the same maker. It:

- inspects your repository
- runs its real test, lint and build commands
- writes `AGENTS.md` and `docs/agent/`, with how each command was checked
- keeps them true after refactors

https://lestrider6.gumroad.com/l/outcome-os

## License

MIT. Made by one independent maker (Formula Checked), with help from Claude Code. Not affiliated with or endorsed
by Anthropic.
