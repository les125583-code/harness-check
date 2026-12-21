# Harness Check

[English](README.md) · **한국어** · [日本語](README.ja.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md)

프로젝트의 에이전트 지침을 점검하는 무료 Claude Code 스킬입니다. 점검 대상은 다음과 같습니다.

- `CLAUDE.md`, `AGENTS.md`, `CLAUDE.local.md`, `.claude/CLAUDE.md`, `docs/agent/`
- 이 파일들이 불러오는 모든 파일

에이전트가 말없이 엉뚱한 명령을 실행하거나 내 규칙을 놓치게 만드는 문제를 찾아냅니다.

지침 파일은 보통 손으로 한 번 쓰고 맙니다. 그 뒤에 스크립트 이름이 바뀌고, 폴더가 옮겨지고, `@import`가 가리키던
파일이 사라집니다. 에이전트는 불평하지 않습니다. 추측할 뿐입니다.

모든 점검은 정적입니다. 파일을 읽기만 하고 프로젝트의 명령은 실행하지 않습니다. 표준 라이브러리만 사용하며,
Python 3.8+가 필요합니다.

## 점검 항목: 13가지 문제

| 수준 | 점검 | 의미 |
| --- | --- | --- |
| 오류 | `no-instructions` | 프로젝트 루트에 `CLAUDE.md`도 `AGENTS.md`도 없음 |
| 오류 | `no-test-command` | 프로젝트에 테스트가 있는데, 실행 방법을 적은 지침 파일이 없음 |
| 오류 | `stale-script` | `npm run X`(또는 pnpm, yarn, bun)라고 적혀 있는데 `package.json`에 X 스크립트가 없음 |
| 오류 | `stale-target` | `make X` 또는 `just X`라고 적혀 있는데 Makefile이나 justfile에 X 타깃이 없음 |
| 오류 | `missing-file` | `python x.py`, `node x.js`, `./x.sh` … 처럼 실행하도록 적힌 파일이 실제로는 없음 |
| 오류 | `broken-import` | `CLAUDE.md`의 `@path` import가 가리키는 파일을 찾을 수 없음 |
| 오류 | `secret-like` | API 키, 토큰, 개인 키처럼 생긴 문자열 (출력에서는 가려서 보여 줌) |
| 경고 | `claude-misses-agents` | `AGENTS.md`가 있는데 `CLAUDE.md`가 이를 불러오지도 언급하지도 않음 |
| 경고 | `stale-path` | 백틱으로 감싼 경로나 링크가 실제로 없음 (git이 무시하는 폴더와 생성되는 폴더는 건너뜀) |
| 경고 | `machine-path` | 특정 컴퓨터에만 있는 절대 경로 |
| 경고 | `oversized` | 항상 로드되는 지침이 약 300줄 또는 5,000 토큰을 넘음 |
| 경고 | `import-depth` | import가 Claude Code가 불러오는 깊이보다 더 깊게 중첩됨 |
| 경고 | `stale-remote` | 이 저장소를 가리키는 GitHub, GitLab 또는 Bitbucket 링크인데, 소유자 이름이 git 원격 저장소 설정에 없음 (조직이나 사용자 이름이 바뀐 경우) |

아래는 `AGENTS.md`가 낡아 버린 작은 데모 프로젝트에서 나온 실제 출력입니다.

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

## 설치하지 않고 실행하기

```
git clone https://github.com/les125583-code/harness-check
python harness-check/os/skills/harness-check/scripts/check_harness.py /path/to/your/repo
python harness-check/os/skills/harness-check/scripts/check_harness.py /path/to/your/repo --json
```

오류를 찾으면 종료 코드 1로 끝납니다.

## Claude Code 플러그인으로 설치하기

Claude Code 2.1.275 이상에서는 아무 세션에서나 다음을 입력합니다.

```
/plugin install harness-check --marketplace les125583-code/harness-check
```

터미널에서는 다음과 같이 설치합니다.

```
claude plugin marketplace add les125583-code/harness-check
claude plugin install harness-check@formula-checked
```

그다음 내 저장소에서 "**내 에이전트 하네스 점검해 줘**"라고 말하세요. 새 버전은 `claude plugin update harness-check@formula-checked`로 받습니다.

Cursor, Codex 같은 다른 코딩 에이전트에는 `skills` 명령으로 같은 스킬을 설치합니다.

```
npx skills add les125583-code/harness-check
```

## Claude Code 스킬로 설치하기

| | |
| --- | --- |
| Windows | `install-windows.bat`을 더블클릭합니다 |
| macOS | `install-macos.command`를 더블클릭합니다 (macOS가 막으면 우클릭한 뒤 '열기'를 선택합니다) |
| Linux 또는 macOS 터미널 | `bash install.sh` |

스킬은 `~/.claude/skills/harness-check/`에 설치됩니다. `os/skills/harness-check`를 그 위치에 직접 복사해도 됩니다.

Claude Code에서 내 저장소를 연 뒤 "**내 에이전트 하네스 점검해 줘**"라고 말하세요. Claude가 점검을 실행하고, 문서에
적힌 테스트 명령을 확인한 뒤, 고칠 방법을 제안합니다. 파일은 요청했을 때만 고칩니다.

| 하려는 일 | Windows | macOS / Linux |
| --- | --- | --- |
| 제거 | `install-windows.bat -Uninstall` | `bash install.sh uninstall` |
| 프로젝트 하나에만 설치 | `install-windows.bat -Scope Project -Project C:\path\to\repo` | `bash install.sh --scope project --project /path/to/repo` |

## CI에서 사용하기

```yaml
- uses: actions/checkout@v4
- run: git clone --depth 1 https://github.com/les125583-code/harness-check /tmp/harness-check
- run: python /tmp/harness-check/os/skills/harness-check/scripts/check_harness.py .
```

이 저장소도 푸시할 때마다 같은 방법으로 스스로를 점검합니다 (`.github/workflows/test.yml` 참고).

## 하네스를 대신 써 주길 원한다면

**Outcome OS**는 같은 제작자가 만든 유료 Claude Code 스킬 묶음입니다. 하는 일은 다음과 같습니다.

- 저장소를 살펴봅니다
- 저장소의 실제 테스트·린트·빌드 명령을 실행합니다
- `AGENTS.md`와 `docs/agent/`를 쓰고, 각 명령을 어떻게 확인했는지 함께 적습니다
- 리팩터링한 뒤에도 그 내용이 실제와 맞도록 유지합니다

https://lestrider6.gumroad.com/l/outcome-os

## 라이선스

MIT. 개인 제작자 한 명(Formula Checked)이 Claude Code의 도움을 받아 만들었습니다. Anthropic과는 관계가 없고,
Anthropic이 추천한 제품도 아닙니다.
