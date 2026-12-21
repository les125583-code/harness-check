# Harness Check (Claude Code plugin)

Harness Check audits a project's agent instruction files: `CLAUDE.md`, `AGENTS.md`, `CLAUDE.local.md`,
`.claude/CLAUDE.md`, `docs/agent/` and every file they import. It finds 13 kinds of problems that make an agent quietly
run the wrong command or miss a rule, such as a missing test command, an `npm run` script or `make` target that no
longer exists, a broken `@import`, a path that only exists on one machine, or a string that looks like a secret.

## Install

In Claude Code 2.1.275 or later:

```
/plugin install harness-check --marketplace les125583-code/harness-check
```

From a terminal, or on an older version:

```
claude plugin marketplace add les125583-code/harness-check
claude plugin install harness-check@formula-checked
```

## Use

In Claude Code, in your repository, say **"Check my agent harness"**. Claude runs the check, confirms the documented
test command, and proposes the smallest fix for each problem. It changes files only when you ask.

## What it runs, reads and sends

- It runs one local script, `skills/harness-check/scripts/check_harness.py` (Python 3.8+, standard library only). The
  script reads the instruction files, `package.json`, `Makefile`, `justfile` and the files they mention. It runs no
  project commands, writes nothing, and masks anything that looks like a secret in its output.
- After the script, the skill asks Claude to run the test command your instructions document, once, exactly as
  written, through Claude Code's normal permission prompts. It never runs commands that deploy, publish, send,
  migrate, delete or cost money, and it does not install dependencies without your OK.
- It makes no network requests and collects no data. See [PRIVACY.md](https://github.com/les125583-code/harness-check/blob/main/PRIVACY.md).

## More

Full documentation, the 13 checks, CI use and other languages:
https://github.com/les125583-code/harness-check

MIT license (see `LICENSE`). Made by Formula Checked, with help from Claude Code. Not affiliated with or endorsed by
Anthropic.
