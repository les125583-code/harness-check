#!/bin/bash
# Harness Check installer for macOS and Linux (bash 3.2 or newer).
#
#   bash install.sh                          install for your user (skills in ~/.claude, catalog in ~/.outcome-os)
#   bash install.sh check                    check the installation
#   bash install.sh uninstall                remove it: your own edits stay, folders it replaced come back
#   --scope project --project <folder>       install into one project (<folder>/.claude, <folder>/.outcome-os, <folder>/CLAUDE.md)
#   --claude-dir <folder>                    use another Claude folder (default: CLAUDE_CONFIG_DIR, else ~/.claude)
#   --data-dir <folder>                      keep the catalog somewhere else (user scope; default ~/.outcome-os)
#
# The catalog lives outside the .claude folder because Claude Code asks before it edits anything in .claude.
# Before the first install it copies your CLAUDE.md and any skill folder with the same name into
# <data folder>/backup/<date-time>/. Running it again gives the same result.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
PAYLOAD="$HERE/os"
START='<!-- outcome-os:start -->'
END='<!-- outcome-os:end -->'
ACTION="install"
SCOPE="user"
PROJECT=""
CLAUDE_DIR=""
DATA_DIR=""

while [ $# -gt 0 ]; do
  case "$1" in
    install|uninstall|check) ACTION="$1" ;;
    --scope) SCOPE="$2"; shift ;;
    --project) PROJECT="$2"; shift ;;
    --claude-dir) CLAUDE_DIR="$2"; shift ;;
    --data-dir) DATA_DIR="$2"; shift ;;
    -h|--help) sed -n '2,13p' "$0"; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
  shift
done

if [ "$SCOPE" = "user" ]; then
  BASE="${CLAUDE_DIR:-${CLAUDE_CONFIG_DIR:-$HOME/.claude}}"
  mkdir -p "$BASE"
  BASE="$(cd "$BASE" && pwd)"
  MEMORY="$BASE/CLAUDE.md"
  DATA="${DATA_DIR:-$HOME/.outcome-os}"
  [ -d "$DATA" ] && DATA="$(cd "$DATA" && pwd)"
  if [ "$DATA" = "$HOME/.outcome-os" ] || [ "$DATA" = "$(cd "$HOME" && pwd)/.outcome-os" ]; then
    IMPORT='@~/.outcome-os/catalog.md'
  else
    IMPORT="@$DATA/catalog.md"
  fi
elif [ "$SCOPE" = "project" ]; then
  PROJECT="${PROJECT:-$(pwd)}"
  [ -d "$PROJECT" ] || { echo "Project folder not found: $PROJECT" >&2; exit 2; }
  PROJECT="$(cd "$PROJECT" && pwd)"
  BASE="$PROJECT/.claude"
  MEMORY="$PROJECT/CLAUDE.md"
  DATA="$PROJECT/.outcome-os"
  IMPORT='@.outcome-os/catalog.md'
else
  echo "--scope must be user or project" >&2; exit 2
fi
SKILLS_DIR="$BASE/skills"
MANIFEST="$DATA/manifest.txt"

sha() { if command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | cut -d' ' -f1; else sha256sum "$1" | cut -d' ' -f1; fi; }
mget() { [ -f "$MANIFEST" ] && awk -F= -v k="$1" '$1==k{print substr($0, length(k)+2); exit}' "$MANIFEST" || true; }

block() {
  printf '%s\n' "$START"
  awk -v imp="$IMPORT" '{gsub(/\r$/, ""); gsub(/\{\{IMPORT\}\}/, imp); print}' "$PAYLOAD/router.md" | awk 'NF{last=NR} {line[NR]=$0} END{for(i=1;i<=last;i++) print line[i]}'
  printf '%s\n' "$END"
}

# BINMODE=3 keeps CRLF bytes as they are under Git Bash (gawk); other awks ignore the variable.
remove_block() {  # prints the file without the marked block (and the blank line the installer put before it)
  awk -v BINMODE=3 -v s="$START" -v e="$END" '
    { l=$0; sub(/\r$/, "", l) }
    skip { if (l==e) skip=0; next }
    l==s { if (hp && pl=="") hp=0; skip=1; next }
    { if (hp) print p; p=$0; pl=l; hp=1 }
    END { if (hp) print p }' "$1"
}

frontmatter_value() { awk -v k="$2" '{sub(/\r$/, "")} NR==1 && $0!="---"{exit} NR>1 && $0=="---"{exit} NR>1 && index($0, k": ")==1 {print substr($0, length(k)+3); exit}' "$1"; }
frontmatter_keys() { awk '{sub(/\r$/, "")} NR==1 && $0!="---"{exit} NR>1 && $0=="---"{exit} NR>1 && match($0, /^[A-Za-z][A-Za-z0-9_-]*:/) {print substr($0, 1, RLENGTH-1)}' "$1"; }

do_install() {
  [ -d "$PAYLOAD/skills" ] || { echo "Run this from the unzipped Harness Check folder (missing $PAYLOAD)." >&2; exit 2; }
  local payload_skills s t has_router=0 version backup pre="" memory_existed old cat shipped_sha current tmp
  payload_skills="$(cd "$PAYLOAD/skills" && for d in */; do printf '%s ' "${d%/}"; done)"
  payload_skills="${payload_skills% }"
  [ -f "$PAYLOAD/router.md" ] && has_router=1
  mkdir -p "$SKILLS_DIR" "$DATA"
  version="$(tr -d '\r\n' < "$PAYLOAD/VERSION")"
  backup="$(mget backup)"
  memory_existed="$(mget memory_existed)"
  pre="$(mget preexisting)"
  old="$(mget skills)"
  if [ -z "$(mget version)" ]; then
    backup="$DATA/backup/$(date +%Y%m%d-%H%M%S)"
    mkdir -p "$backup/skills"
    if [ -f "$MEMORY" ]; then memory_existed=1; cp "$MEMORY" "$backup/CLAUDE.md"; else memory_existed=0; fi
    pre=""
    for s in $payload_skills; do
      if [ -e "$SKILLS_DIR/$s" ]; then pre="$pre $s"; cp -R "$SKILLS_DIR/$s" "$backup/skills/$s"; fi
    done
    pre="${pre# }"
  fi
  for s in $old; do
    case " $payload_skills " in *" $s "*) ;; *) rm -rf "${SKILLS_DIR:?}/$s" ;; esac
  done
  for s in $payload_skills; do
    rm -rf "${SKILLS_DIR:?}/$s"
    cp -R "$PAYLOAD/skills/$s" "$SKILLS_DIR/$s"
  done
  local catalog_sha=""
  if [ "$has_router" = 1 ]; then
    cat="$DATA/catalog.md"
    shipped_sha="$(sha "$PAYLOAD/catalog.md")"
    if [ ! -f "$cat" ]; then
      cp "$PAYLOAD/catalog.md" "$cat"
    else
      current="$(sha "$cat")"
      if [ "$current" != "$shipped_sha" ]; then
        if [ "$current" = "$(mget catalog_sha)" ]; then
          cp "$PAYLOAD/catalog.md" "$cat"
        else
          cp "$PAYLOAD/catalog.md" "$DATA/catalog.default.md"
          echo "Kept your edited catalog.md; the shipped version is in catalog.default.md"
        fi
      fi
    fi
    catalog_sha="$shipped_sha"
    tmp="$DATA/.block.tmp"
    block > "$tmp"
    if [ -f "$MEMORY" ] && grep -qF "$START" "$MEMORY" && grep -qF "$END" "$MEMORY"; then
      awk -v BINMODE=3 -v s="$START" -v e="$END" -v bf="$tmp" '
        { l=$0; sub(/\r$/, "", l) }
        l==s { while ((getline b < bf) > 0) print b; skip=1; next }
        skip { if (l==e) skip=0; next }
        { print }' "$MEMORY" > "$MEMORY.tmp" && mv "$MEMORY.tmp" "$MEMORY"
    elif [ ! -s "$MEMORY" ]; then
      cp "$tmp" "$MEMORY"
    else
      { [ -n "$(tail -c 1 "$MEMORY")" ] && printf '\n'; printf '\n'; cat "$tmp"; } >> "$MEMORY"
    fi
    rm -f "$tmp"
  fi
  {
    printf 'version=%s\n' "$version"
    printf 'scope=%s\n' "$SCOPE"
    printf 'backup=%s\n' "$backup"
    printf 'memory_existed=%s\n' "$memory_existed"
    printf 'skills=%s\n' "$payload_skills"
    printf 'preexisting=%s\n' "$pre"
    [ -n "$catalog_sha" ] && printf 'catalog_sha=%s\n' "$catalog_sha"
  } > "$MANIFEST"
  echo "Installed Harness Check $version ($SCOPE): $(echo "$payload_skills" | wc -w | tr -d ' ') skills in $SKILLS_DIR"
  [ "$has_router" = 1 ] && echo "Router block in $MEMORY loads $IMPORT (your catalog: $DATA/catalog.md)"
  echo "Backup of what was there before: $backup"
}

do_uninstall() {
  local s backup has_block=0
  backup="$(mget backup)"
  [ -f "$MEMORY" ] && grep -qF "$START" "$MEMORY" && has_block=1
  if [ -z "$(mget version)" ] && [ "$has_block" = 0 ]; then echo "Harness Check is not installed here."; return 0; fi
  if [ "$has_block" = 1 ]; then
    remove_block "$MEMORY" > "$MEMORY.tmp"
    if [ -z "$(tr -d ' \t\r\n' < "$MEMORY.tmp")" ] && [ "$(mget memory_existed)" = 0 ]; then
      rm -f "$MEMORY" "$MEMORY.tmp"
    else
      mv "$MEMORY.tmp" "$MEMORY"
    fi
  fi
  for s in $(mget skills); do rm -rf "${SKILLS_DIR:?}/$s"; done
  for s in $(mget preexisting); do
    [ -d "$backup/skills/$s" ] && cp -R "$backup/skills/$s" "$SKILLS_DIR/$s"
  done
  rmdir "$SKILLS_DIR" 2>/dev/null || true
  [ "$SCOPE" = project ] && { rmdir "$BASE" 2>/dev/null || true; }
  if [ -f "$DATA/catalog.md" ] && [ -n "$backup" ] && [ "$(sha "$DATA/catalog.md")" != "$(mget catalog_sha)" ]; then
    cp "$DATA/catalog.md" "$backup/catalog.yours.md"
    echo "Your edited catalog was saved to $backup/catalog.yours.md"
  fi
  if [ -d "$DATA" ]; then
    for s in "$DATA"/* "$DATA"/.[!.]*; do
      [ -e "$s" ] || continue
      [ "$(basename "$s")" = backup ] || rm -rf "$s"
    done
    [ -d "$DATA/backup" ] || rm -rf "${DATA:?}"
  fi
  echo "Removed Harness Check. Backup kept at $backup"
}

do_check() {
  local fail=0 s file name desc keys bad text starts ends spec target named missing
  ok() { echo "ok    $1"; }
  no() { echo "FAIL  $1"; fail=$((fail+1)); }
  if [ -z "$(mget version)" ]; then no "not installed in $BASE (no manifest)"; echo; echo "FAIL"; return 1; fi
  ok "manifest: Harness Check $(mget version)"
  for s in $(mget skills); do
    file="$SKILLS_DIR/$s/SKILL.md"
    if [ ! -f "$file" ]; then no "$s: SKILL.md missing"; continue; fi
    name="$(frontmatter_value "$file" name)"
    desc="$(frontmatter_value "$file" description)"
    bad="$(frontmatter_keys "$file" | grep -vxE 'name|description|license|compatibility|metadata|allowed-tools' || true)"
    if [ "$name" != "$s" ]; then no "$s: name '$name' does not match the folder"
    elif [ -z "$desc" ] || [ "${#desc}" -gt 1024 ]; then no "$s: description missing or over 1024 characters"
    elif [ -n "$bad" ]; then no "$s: keys outside the Agent Skills spec: $(echo $bad)"
    else ok "skill $s"; fi
  done
  if [ -f "$DATA/catalog.md" ]; then
    if [ ! -f "$MEMORY" ]; then no "router: $MEMORY missing"
    else
      starts="$(grep -cF "$START" "$MEMORY" || true)"
      ends="$(grep -cF "$END" "$MEMORY" || true)"
      if [ "$starts" != 1 ] || [ "$ends" != 1 ]; then no "router: expected one marked block in CLAUDE.md, found $starts start / $ends end markers"
      elif ! grep -qF "$IMPORT" "$MEMORY"; then no "router: import line $IMPORT missing from the block"
      else ok "router block loads $IMPORT"; fi
    fi
    spec="${IMPORT#@}"
    case "$spec" in
      "~/"*) target="$HOME/${spec#\~/}" ;;
      /*) target="$spec" ;;
      [A-Za-z]:/*) target="$spec" ;;
      *) target="$(dirname "$MEMORY")/$spec" ;;
    esac
    if [ -f "$target" ]; then ok "catalog found"; else no "catalog not found at $target"; fi
    named="$(grep -oE '(^|[^a-z-])(os-[a-z]+(-[a-z]+)*|harness-check)' "$DATA/catalog.md" | sed -E 's/^[^a-z]//' | sort -u)"
    missing=""
    for s in $named; do [ -d "$SKILLS_DIR/$s" ] || missing="$missing $s"; done
    if [ -n "$missing" ]; then no "catalog routes to skills that are not installed:$missing"
    else ok "catalog routes only to installed skills ($(echo "$named" | wc -w | tr -d ' '))"; fi
  fi
  if [ "$fail" -gt 0 ]; then echo; echo "FAIL: $fail problem(s)"; return 1; fi
  echo; echo "PASS"
}

case "$ACTION" in
  install) do_install; do_check ;;
  uninstall) do_uninstall ;;
  check) do_check ;;
esac
