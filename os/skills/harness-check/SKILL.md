---
name: harness-check
description: Audit a project's agent instruction files (CLAUDE.md, AGENTS.md, CLAUDE.local.md, .claude/CLAUDE.md, docs/agent and everything they import) for problems that make agents fail quietly. Finds a missing test command, commands that call npm scripts, make targets or files that no longer exist, broken @imports and links, repository links that still point at a renamed GitHub organisation, machine-specific paths, oversized always-loaded instructions, duplicated rules and strings that look like secrets. Use when the user asks to check, audit, lint or review CLAUDE.md or AGENTS.md, when an agent keeps running the wrong command, after a refactor or dependency change, or before sharing a repository.
license: MIT (see LICENSE in the repository)
compatibility: Designed for Claude Code. The audit script needs Python 3.8+ (standard library only); without Python, follow the manual steps in this file
---

# Harness check

Reply in the language the user writes in. Keep commands, paths, skill names and check names unchanged.

## 1. Run the audit

From the project root:

```bash
python <this skill folder>/scripts/check_harness.py .
```

It reads the instruction files and what they import, compares every command and path they mention
with the project (package.json scripts, Makefile or justfile targets, files on disk), and prints
findings as ERROR, WARN or info, ending with PASS or FAIL. It runs no project commands and masks
anything that looks like a secret. Use `--json` for machine-readable output.

Without Python, do the same by hand: list the instruction files; for every command in them, check
that the script, target or file exists; check every relative path and `@import` (skip files in the
home folder and files that the root `.gitignore` ignores); and count the lines that load in every
session (CLAUDE.md plus its imports, or AGENTS.md plus its imports when the project has no
CLAUDE.md or CLAUDE.local.md).

## 2. Confirm what static checks cannot

The script proves a command *refers* to something that exists, not that it *works*. Run the
documented test command (and lint or build, if documented) once, exactly as written. Do not run
anything that deploys, publishes, sends, migrates, deletes or costs money, and do not install
dependencies without the user's OK. Record pass, fail (first error line) or could not run.

## 3. Report and propose fixes

Report with the results first: errors, then warnings, then what you ran and what happened.
For each problem, propose the smallest fix (the corrected command or path, or the line to move out
of CLAUDE.md into a skill or a linked doc). Apply fixes only when the user asks. Never print a
secret you found; give the file and line, and tell the user to rotate it if it was ever committed.

Size findings are heuristics, not rules: about 300 lines or 5,000 tokens of always-loaded
instructions is where a CLAUDE.md usually starts crowding out the actual work. The user decides
what to keep.
