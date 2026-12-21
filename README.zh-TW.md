# Harness Check

[English](README.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · **繁體中文** · [简体中文](README.zh-CN.md)

這是一個免費的 Claude Code 技能，用來檢查專案裡給 AI 代理的指示檔：

- `CLAUDE.md`、`AGENTS.md`、`CLAUDE.local.md`、`.claude/CLAUDE.md` 與 `docs/agent/`
- 以及它們匯入的每一個檔案

它會找出那些讓代理默默執行錯誤指令、或漏掉你的規則的問題。

指示檔通常是手寫一次就沒再動過。之後腳本改了名字、資料夾搬了位置、`@import` 指向的檔案不見了。
代理不會抱怨，它只會用猜的。

所有檢查都是靜態的：只讀取檔案，不會執行你專案裡的任何指令。只使用標準函式庫，需要 Python 3.8+。

## 檢查內容：13 種問題

| 等級 | 檢查 | 說明 |
| --- | --- | --- |
| 錯誤 | `no-instructions` | 專案根目錄沒有 `CLAUDE.md` 或 `AGENTS.md` |
| 錯誤 | `no-test-command` | 專案有測試，卻沒有任何指示檔說明如何執行 |
| 錯誤 | `stale-script` | 寫了 `npm run X`（或 pnpm、yarn、bun），但 `package.json` 裡沒有 X 這個腳本 |
| 錯誤 | `stale-target` | 寫了 `make X` 或 `just X`，但 Makefile 或 justfile 裡沒有 X 這個目標 |
| 錯誤 | `missing-file` | `python x.py`、`node x.js`、`./x.sh` … 要執行的檔案並不存在 |
| 錯誤 | `broken-import` | `CLAUDE.md` 裡的 `@path` 匯入找不到對應的檔案 |
| 錯誤 | `secret-like` | 看起來像 API 金鑰、權杖（token）或私密金鑰的字串（輸出時會遮蔽） |
| 警告 | `claude-misses-agents` | 有 `AGENTS.md`，但 `CLAUDE.md` 既沒有匯入它，也沒有提到它 |
| 警告 | `stale-path` | 反引號裡的路徑或連結並不存在（被 git 忽略的資料夾與自動產生的資料夾會略過） |
| 警告 | `machine-path` | 只存在於某一台電腦上的絕對路徑 |
| 警告 | `oversized` | 每次都會載入的指示超過約 300 行或 5,000 個 token |
| 警告 | `import-depth` | 匯入的巢狀層數超過 Claude Code 會載入的深度 |
| 警告 | `stale-remote` | 指向本儲存庫的 GitHub、GitLab 或 Bitbucket 連結，但其擁有者不在 git 遠端設定中（組織或使用者改過名稱） |

以下是在一個小型示範專案上的實際輸出，該專案的 `AGENTS.md` 已經過時：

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

## 不安裝直接執行

```
git clone https://github.com/les125583-code/harness-check
python harness-check/os/skills/harness-check/scripts/check_harness.py /path/to/your/repo
python harness-check/os/skills/harness-check/scripts/check_harness.py /path/to/your/repo --json
```

發現錯誤時，它會以結束代碼 1 結束。

## 安裝為 Claude Code 外掛

在 Claude Code 2.1.275 以上版本中，於任一工作階段輸入：

```
/plugin install harness-check --marketplace les125583-code/harness-check
```

或在終端機執行：

```
claude plugin marketplace add les125583-code/harness-check
claude plugin install harness-check@formula-checked
```

接著在你的儲存庫中說「**檢查我的 AI 代理 harness**」。新版本用 `claude plugin update harness-check@formula-checked` 取得。

Cursor、Codex 等其他程式設計代理，可以用 `skills` 指令安裝同一個技能：

```
npx skills add les125583-code/harness-check
```

## 安裝為 Claude Code 技能

| | |
| --- | --- |
| Windows | 按兩下 `install-windows.bat` |
| macOS | 按兩下 `install-macos.command`（如果被 macOS 擋下，請按右鍵並選擇「打開」） |
| Linux，或 macOS 的終端機 | `bash install.sh` |

技能會安裝到 `~/.claude/skills/harness-check/`。你也可以自己把 `os/skills/harness-check` 複製到那裡。

在 Claude Code 裡開啟你的儲存庫，然後說「**檢查我的 AI 代理 harness**」。Claude 會執行檢查、確認文件中記載的測試指令，
並提出修正建議。只有在你要求時，它才會修改檔案。

| 目的 | Windows | macOS / Linux |
| --- | --- | --- |
| 移除 | `install-windows.bat -Uninstall` | `bash install.sh uninstall` |
| 只安裝到單一專案 | `install-windows.bat -Scope Project -Project C:\path\to\repo` | `bash install.sh --scope project --project /path/to/repo` |

## 在 CI 中使用

```yaml
- uses: actions/checkout@v4
- run: git clone --depth 1 https://github.com/les125583-code/harness-check /tmp/harness-check
- run: python /tmp/harness-check/os/skills/harness-check/scripts/check_harness.py .
```

本儲存庫每次推送時，也用同樣的方式檢查自己（請見 `.github/workflows/test.yml`）。

## 想要有人幫你把 harness 寫好？

**Outcome OS** 是同一位製作者推出的付費 Claude Code 技能組。它會：

- 檢視你的儲存庫
- 執行儲存庫裡實際的測試、lint 與建置指令
- 寫出 `AGENTS.md` 與 `docs/agent/`，並記錄每個指令是如何確認的
- 在重構之後，讓這些內容繼續與實際情況相符

https://lestrider6.gumroad.com/l/outcome-os

## License

MIT。由一位獨立製作者（Formula Checked）在 Claude Code 的協助下製作。與 Anthropic 無關，也未獲其背書。
