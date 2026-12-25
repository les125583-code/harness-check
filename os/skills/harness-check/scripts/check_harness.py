"""Audit a project's agent instruction files (CLAUDE.md, AGENTS.md and what they import).

    python check_harness.py [PROJECT_DIR] [--json]

Standard library only (Python 3.8+). Static checks only: it never runs project commands (not even git;
.git/config is read as a file) and never prints a secret (matches are masked). Exit code 1 when any
error is found, 0 otherwise.

Checks
  E no-instructions    no CLAUDE.md or AGENTS.md at the project root (or in .claude/)
  E no-test-command    the project has tests, but no instruction file names a test command
  E stale-script       `npm|pnpm|yarn|bun run X` / `npm test` where package.json has no script X
  E stale-target       `make X` / `just X` where the Makefile / justfile has no target X
  E missing-file       `python|node|bash|sh|pwsh x` or `./x` where file x does not exist
  E broken-import      `@path` import that does not resolve, in a file Claude Code loads at the start
                       (personal files are skipped: the home folder, and what the root .gitignore ignores)
  E secret-like        a string shaped like an API key, token or private key
  W claude-misses-agents  AGENTS.md exists but CLAUDE.md (or CLAUDE.local.md) does not import or mention it
  W stale-path         a relative path in backticks or a link that does not exist (ignored and generated
                       folders such as node_modules/, .venv/ or anything in .gitignore are skipped)
  W machine-path       an absolute path tied to one machine (C:\\Users\\…, /Users/…, /home/…)
  W oversized          always-loaded instructions above ~300 lines or ~5,000 tokens (heuristic)
  W import-depth       @imports nested deeper than Claude Code loads (5 levels)
  W stale-remote       a github.com / gitlab.com / bitbucket.org link to this same repository under another
                       owner than the checkout's git remotes (an organisation or user that was renamed)
  I size              lines and approximate tokens per file
  I duplicate          the same long line in two instruction files

Which files count as always loaded: CLAUDE.md or .claude/CLAUDE.md, CLAUDE.local.md and their imports. A project
with none of these three is read through AGENTS.md and .claude/AGENTS.md instead (Claude Code 2.1.277 and later).
"""
import fnmatch
import json
import os
import re
import sys
from pathlib import Path

PROBLEM_CHECKS = ("no-instructions", "no-test-command", "stale-script", "stale-target", "missing-file",
                  "broken-import", "secret-like", "claude-misses-agents", "stale-path", "machine-path",
                  "oversized", "import-depth", "stale-remote")
OVERSIZED_LINES, OVERSIZED_TOKENS = 300, 5000     # heuristic for always-loaded instructions
MAX_IMPORT_DEPTH = 5                            # Claude Code stops following @imports here
SKIP = {".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__", ".next", "target", "vendor"}
SECRET = re.compile(r"(sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{30,}|xox[abprs]-[A-Za-z0-9-]{10,}"
                    r"|AIza[0-9A-Za-z_-]{35}|-----BEGIN [A-Z ]*PRIVATE KEY-----)")
MACHINE = re.compile(r"([A-Za-z]:\\Users\\[^\s`'\"]+|/Users/[a-z][^\s`'\"]*|/home/[a-z][^\s`'\"]*)")
RUN_SCRIPT = re.compile(r"\b(npm|pnpm|yarn|bun)\s+(?:run\s+)?([A-Za-z][\w:.-]*)")
MAKE = re.compile(r"\b(make|just)\s+([A-Za-z][\w-]*)")
FILE_CMD = re.compile(r"(?:\b(?:python3?|py|node|bash|sh|pwsh|powershell(?:\.exe)?\s+-File|deno run|tsx|ts-node)\s+|(?<![\w/.])\./)"
                      r"([\w./\\-]+\.(?:py|js|mjs|cjs|ts|sh|ps1|rb))")
FENCE = re.compile(r"^[\s>]*(?:(?:[-*+]|\d+[.)])\s+)*(`{3,}|~{3,})(.*)$")
TEXT_EXT = {"md", "mdx", "mdc", "markdown", "txt", "rst", "adoc", "json", "jsonc", "yaml", "yml", "toml"}
TEST_WORDS = re.compile(r"\b(pytest|unittest|npm test|pnpm test|yarn test|bun test|node --test|jest|vitest|mocha|"
                        r"go test|cargo test|mvn test|gradlew? test|dotnet test|rspec|rake test|phpunit|tox|nox|"
                        r"deno test|make test|just test|(?:npm|pnpm|yarn|bun) run test[\w:-]*)\b", re.I)
REPO_REF = re.compile(r"(?<![\w-])(github\.com|gitlab\.com|bitbucket\.org)[/:]([\w.-]+)/([\w.-]+)", re.I)
NPM_BUILTINS = {"install", "i", "ci", "test", "start", "init", "exec", "x", "dlx", "add", "remove", "update", "outdated",
                "audit", "publish", "pack", "link", "version", "view", "info", "create", "list", "ls", "why", "-v"}


def read(p):
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def tokens(text):
    cjk = len(re.findall(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7a3]", text))
    return round((len(text) - cjk) / 4 + cjk)


def instruction_files(root):
    names = {"CLAUDE.md", "AGENTS.md", "CLAUDE.local.md"}
    found = [p for p in (root / n for n in names) if p.exists()]
    found += [p for p in (root / ".claude" / n for n in ("CLAUDE.md", "AGENTS.md")) if p.exists()]
    for depth1 in root.iterdir():
        if depth1.is_dir() and depth1.name not in SKIP and not depth1.name.startswith("."):
            for p in depth1.rglob("*.md"):
                if p.name in {"CLAUDE.md", "AGENTS.md"} and not (set(p.relative_to(root).parts) & SKIP) and len(p.relative_to(root).parts) <= 4:
                    found.append(p)
    agent_docs = root / "docs" / "agent"
    if agent_docs.is_dir():
        found += sorted(agent_docs.glob("*.md"))
    seen, out = set(), []
    for p in found:
        if p.resolve() not in seen:
            seen.add(p.resolve())
            out.append(p)
    return out


def resolve_import(spec, base):
    spec = spec.rstrip(".,;:)")
    if spec.startswith("~/"):
        return Path.home() / spec[2:]
    p = Path(spec)
    return p if p.is_absolute() else (base.parent / p)


def follow_imports(path, root, findings, chain=()):
    """Return the files loaded together with `path` through @imports (depth-limited like Claude Code)."""
    loaded = [path]
    if len(chain) >= MAX_IMPORT_DEPTH:
        findings.append(("W", "import-depth", rel(path, root), 0, "imports nested deeper than 5 levels are not loaded"))
        return loaded
    fence = ""
    for n, line in enumerate(read(path).splitlines(), 1):
        mark = FENCE.match(line)
        if fence:                                       # only the same marker, at least as long, closes a block
            if mark and mark.group(1).startswith(fence) and not mark.group(2).strip():
                fence = ""
            continue
        if mark and "`" not in mark.group(2):
            fence = mark.group(1)
            continue
        line = re.sub(r"`[^`]*`", "``", line)             # Claude Code does not import from code spans
        for spec in re.findall(r"(?:^|\s)@((?:~/|\.{0,2}/)?[\w./~-]+\.\w+)", line):
            if "@" in spec or spec.count(".") == 0:
                continue
            target = resolve_import(spec, path)
            if not target.exists():
                if "/" not in spec and spec.rsplit(".", 1)[1].lower() not in TEXT_EXT:
                    continue                            # a decorator or a domain (@app.route, @example.com), not a file
                if spec.startswith("~/") or git_ignored(target, root):
                    continue                            # a personal file: absent on other machines on purpose
                findings.append(("E", "broken-import", rel(path, root), n, f"@{spec} does not resolve"))
            elif target.resolve() not in {p.resolve() for p in chain + (path,)}:
                loaded += follow_imports(target, root, findings, chain + (path,))
    return loaded


def rel(p, root):
    try:
        return str(p.relative_to(root)).replace("\\", "/")
    except ValueError:
        return str(p).replace("\\", "/")


def ignored_names(root):
    """Folders and patterns that are meant to be absent from a fresh checkout (generated or git-ignored)."""
    names = set(SKIP) | {"*.egg-info", ".pytest_cache", ".mypy_cache", ".ruff_cache", "coverage", ".coverage", "out"}
    for line in read(root / ".gitignore").splitlines():
        line = line.strip()
        if line and not line.startswith(("#", "!")):
            names.add(line.strip("/"))
    return names


def is_ignored(target, names):
    target = target.replace("\\", "/").strip("/")
    first = target.split("/")[0]
    return any(fnmatch.fnmatch(first, n) or fnmatch.fnmatch(target, n) for n in names)


def gitignore_regex(pattern):
    """One .gitignore pattern (no leading "!", no trailing "/") as a regular expression for a path below the root."""
    if "/" not in pattern:
        pattern = "**/" + pattern                       # a bare name matches at any depth
    pattern = re.sub(r"(?<=[^/])\*\*+|\*\*+(?=[^/*])", "*", pattern)      # "**" is special only between slashes
    out = ""
    for t in re.findall(r"\*\*/|\*\*|\*|\?|\[[!^]?\]?[^\]]*\]|\\.|.", pattern.lstrip("/")):
        if t[0] == "[" and len(t) > 1:
            body = t[1:-1]
            no = body[:1] in ("!", "^")
            out += "[" + "^" * no + re.sub(r"([\\\[\]^&~|])", r"\\\1", body[no:]) + "]"
        else:
            out += {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}.get(t) or re.escape(t[-1])
    return re.compile(out + r"\Z", re.I if sys.platform in ("win32", "darwin") else 0)


def git_ignored(target, root):
    """True when the root .gitignore ignores this path, read the way git reads it: the last matching line wins,
    "!" takes a path back in, and nothing inside an ignored folder can be taken back in."""
    try:
        path = os.path.relpath(str(target), str(root)).replace("\\", "/")
    except ValueError:                                  # another drive on Windows
        return False
    if path == ".." or path.startswith("../"):
        return False
    rules = []
    for line in read(root / ".gitignore").lstrip("\ufeff").splitlines():
        line = line.rstrip()
        if line.strip("!/") and not line.startswith("#"):
            back = line.startswith("!")
            line = line[back:]
            try:
                rules.append((back, line.endswith("/"), gitignore_regex(line.rstrip("/"))))
            except re.error:
                continue
    parts = path.split("/")
    for i in range(1, len(parts) + 1):
        hits = [back for back, folder, rx in rules if rx.match("/".join(parts[:i])) and (i < len(parts) or not folder)]
        if hits and not hits[-1]:
            return True
    return False


def project_scripts(root):
    pkg = root / "package.json"
    if not pkg.exists():
        return None
    try:
        return set((json.loads(read(pkg)).get("scripts") or {}).keys())
    except ValueError:
        return None


def make_targets(root):
    out = {}
    for name, tool in (("Makefile", "make"), ("makefile", "make"), ("justfile", "just")):
        if (root / name).exists():
            out.setdefault(tool, set()).update(re.findall(r"^([A-Za-z][\w-]*):(?!=)", read(root / name), re.M))
    return out


def has_tests(root, scripts):
    if scripts and any(s == "test" or s.startswith("test:") for s in scripts):
        return True
    if any((root / d).is_dir() for d in ("tests", "test", "__tests__", "spec")):
        return True
    if any((root / m).exists() for m in ("go.mod", "Cargo.toml", "pom.xml", "tox.ini")):
        return True
    return any(root.glob("test_*.py")) or any(root.glob("*_test.go"))


def repo_ref(host, owner, repo):
    """Display form host/owner/repo of a repository link, without a trailing '.git' or full stop."""
    repo = repo.rstrip(".")
    if repo.lower().endswith(".git"):
        repo = repo[:-4]
    return f"{host.lower()}/{owner}/{repo}"


def git_remotes(root):
    """{lower-case host/owner/repo: display form} for every remote in the checkout's .git/config.
    The config is read as a file; git is never run."""
    git = root / ".git"
    if git.is_file():                                   # worktree or submodule: "gitdir: <path>"
        m = re.match(r"gitdir:\s*(.+)", read(git).strip())
        if not m:
            return {}
        git = Path(m.group(1).strip())
        git = git if git.is_absolute() else root / git
        common = git / "commondir"                     # worktrees keep the config in the main .git folder
        if common.exists():
            c = Path(read(common).strip())
            git = c if c.is_absolute() else git / c
    out = {}
    for url in re.findall(r"^\s*url\s*=\s*(\S+)", read(git / "config"), re.M):
        m = REPO_REF.search(url)
        if m:
            ref = repo_ref(*m.groups())
            out[ref.lower()] = ref
    return out


def stale_remote(ref, remotes):
    """The remote this link should point at, when the link names this repository under another owner."""
    host, owner, repo = ref.lower().split("/")
    same_repo = [k for k in remotes if k.split("/")[0] == host and k.split("/")[2] == repo]
    if same_repo and all(k.split("/")[1] != owner for k in same_repo):
        return remotes[same_repo[0]]
    return None


def code_spans(text):
    spans = re.findall(r"`([^`\n]+)`", text)
    spans += re.findall(r"```[^\n]*\n(.*?)```", text, re.S)
    return spans


def check(root):
    root = root.resolve()
    findings = []
    files = instruction_files(root)
    if not any(p.name in {"CLAUDE.md", "AGENTS.md"} and p.parent in {root, root / ".claude"} for p in files):
        findings.append(("E", "no-instructions", ".", 0, "no CLAUDE.md or AGENTS.md at the project root"))
    claude = root / "CLAUDE.md" if (root / "CLAUDE.md").exists() else root / ".claude" / "CLAUDE.md"
    loaded = []
    if claude.exists():
        loaded = follow_imports(claude, root, findings)
        if (root / "AGENTS.md").exists() and not any(p.name == "AGENTS.md" and p.parent == root for p in loaded) \
                and "AGENTS.md" not in read(claude):
            findings.append(("W", "claude-misses-agents", rel(claude, root), 0,
                             "AGENTS.md exists but CLAUDE.md neither imports it (@AGENTS.md) nor mentions it"))
    local = root / "CLAUDE.local.md"
    agents = [p for p in (root / "AGENTS.md", root / ".claude" / "AGENTS.md") if p.exists()]
    start = "CLAUDE.md"
    if local.exists():
        from_local = follow_imports(local, root, findings)
        loaded += from_local
        if agents and not claude.exists() and not any(p.name == "AGENTS.md" for p in from_local) \
                and "AGENTS.md" not in read(local):
            name = rel(agents[0], root)
            findings.append(("W", "claude-misses-agents", rel(local, root), 0,
                             f"Claude Code skips {name} when CLAUDE.local.md exists; add @{name} to this file or to a CLAUDE.md at the root"))
    if agents and not claude.exists() and not local.exists():      # Claude Code 2.1.277+ reads AGENTS.md itself here
        start = "AGENTS.md"
        for p in agents:
            loaded += follow_imports(p, root, findings)
    all_files = files + [p for p in loaded if p.resolve() not in {f.resolve() for f in files}]
    scripts = project_scripts(root)
    targets = make_targets(root)
    ignored = ignored_names(root)
    remotes = git_remotes(root)
    mentions_test = False
    line_owner = {}
    for path in all_files:
        text = read(path)
        name = rel(path, root)
        n_lines, n_tok = len(text.splitlines()), tokens(text)
        findings.append(("I", "size", name, 0, f"{n_lines} lines, about {n_tok:,} tokens"))
        if TEST_WORDS.search(text):
            mentions_test = True
        for n, line in enumerate(text.splitlines(), 1):
            m = SECRET.search(line)
            if m:
                findings.append(("E", "secret-like", name, n, f"looks like a secret ({m.group(0)[:4]}…, masked)"))
            m = MACHINE.search(line)
            if m:
                findings.append(("W", "machine-path", name, n, f"machine-specific path {m.group(0)[:60]}"))
            for m in REPO_REF.finditer(line):
                want = stale_remote(repo_ref(*m.groups()), remotes)
                if want:
                    findings.append(("W", "stale-remote", name, n,
                                     f"{repo_ref(*m.groups())} names this repository under another owner; the git remote is {want}"))
            key = line.strip()
            if len(key) > 40 and not key.startswith(("|", "#", "```", "<!--")):
                if key in line_owner and line_owner[key][0] != name:
                    findings.append(("I", "duplicate", name, n, f"same line as {line_owner[key][0]}:{line_owner[key][1]}"))
                line_owner.setdefault(key, (name, n))
        for span in code_spans(text):
            for tool, script in RUN_SCRIPT.findall(span):
                if scripts is not None and script not in NPM_BUILTINS and script not in scripts:
                    findings.append(("E", "stale-script", name, 0, f"`{tool} run {script}`: package.json has no script '{script}'"))
                if scripts is not None and script == "test" and "test" not in scripts:
                    findings.append(("E", "stale-script", name, 0, f"`{tool} test`: package.json has no test script"))
            for tool, target in MAKE.findall(span):
                if tool in targets and target not in targets[tool]:
                    findings.append(("E", "stale-target", name, 0, f"`{tool} {target}`: no such target"))
                elif tool not in targets:
                    findings.append(("E", "stale-target", name, 0, f"`{tool} {target}`: no {'Makefile' if tool == 'make' else 'justfile'} in the project"))
            for f in FILE_CMD.findall(span):
                if "<" in f or "*" in f or is_ignored(f, ignored):
                    continue
                if not (root / f).exists() and not (path.parent / f).exists():
                    findings.append(("E", "missing-file", name, 0, f"`{f}` is run in a command but does not exist"))
        for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", text) + re.findall(r"`([\w.-]+/[\w./-]*)`", text):
            if re.match(r"^[a-z]+:", target) or target.startswith(("/", "~", "<")) or "*" in target or "{" in target                     or is_ignored(target, ignored):
                continue
            if not (path.parent / target).exists() and not (root / target).exists():
                findings.append(("W", "stale-path", name, 0, f"`{target}` does not exist"))
    if has_tests(root, scripts) and not mentions_test:
        findings.append(("E", "no-test-command", ".", 0, "the project has tests, but no instruction file says how to run them"))
    if loaded:
        always = "\n".join(read(p) for p in {p.resolve(): p for p in loaded}.values())     # each file once
        n_lines, n_tok = len(always.splitlines()), tokens(always)
        level = "W" if n_lines > OVERSIZED_LINES or n_tok > OVERSIZED_TOKENS else "I"
        findings.append((level, "oversized" if level == "W" else "size", "(always loaded)", 0,
                         f"{start} plus imports: {n_lines} lines, about {n_tok:,} tokens"
                         + (" — loaded into every session; move procedures into skills or linked docs" if level == "W" else "")))
    uniq, seen = [], set()
    for f in findings:
        if f not in seen:
            seen.add(f)
            uniq.append(f)
    return uniq


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # Windows consoles may not be UTF-8
    except (AttributeError, ValueError):
        pass
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    root = Path(args[0] if args else ".")
    findings = check(root)
    order = {"E": 0, "W": 1, "I": 2}
    findings.sort(key=lambda f: (order[f[0]], f[2], f[3]))
    if "--json" in sys.argv:
        print(json.dumps([dict(zip(("level", "check", "file", "line", "message"), f)) for f in findings], indent=1))
    else:
        label = {"E": "ERROR", "W": "WARN ", "I": "info "}
        for level, code, name, line, msg in findings:
            where = f"{name}:{line}" if line else name
            print(f"{label[level]} {code:<21} {where}  {msg}")
        e = sum(f[0] == "E" for f in findings)
        w = sum(f[0] == "W" for f in findings)
        print(f"\n{'FAIL' if e else 'PASS'}: {e} error(s), {w} warning(s)")
    sys.exit(1 if any(f[0] == "E" for f in findings) else 0)


if __name__ == "__main__":
    main()
