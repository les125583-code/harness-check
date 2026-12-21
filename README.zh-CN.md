# Harness Check

[English](README.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [繁體中文](README.zh-TW.md) · **简体中文**

一个免费的 Claude Code 技能，用来审查项目里写给智能体的指令文件：

- `CLAUDE.md`、`AGENTS.md`、`CLAUDE.local.md`、`.claude/CLAUDE.md` 和 `docs/agent/`
- 以及这些文件导入的所有文件

它专门找这样的问题：让智能体悄悄跑错命令，或者漏看你定下的规则。

指令文件往往是手写一遍就不再维护。后来脚本改了名，文件夹挪了位置，`@import` 指向的文件没了。
智能体不会抱怨，只会靠猜。

所有检查都是静态的：只读文件，绝不运行你项目里的命令。仅依赖标准库，需要 Python 3.8+。

## 检查内容：13 类问题

| 级别 | 检查项 | 含义 |
| --- | --- | --- |
| 错误 | `no-instructions` | 项目根目录下既没有 `CLAUDE.md` 也没有 `AGENTS.md` |
| 错误 | `no-test-command` | 项目有测试，但没有哪个指令文件写明怎么运行 |
| 错误 | `stale-script` | 写着 `npm run X`（或 pnpm、yarn、bun），而 `package.json` 里没有脚本 X |
| 错误 | `stale-target` | 写着 `make X` 或 `just X`，而 Makefile 或 justfile 里没有目标 X |
| 错误 | `missing-file` | `python x.py`、`node x.js`、`./x.sh` … 要运行的文件不存在 |
| 错误 | `broken-import` | `CLAUDE.md` 中的 `@path` 导入无法解析 |
| 错误 | `secret-like` | 形似 API 密钥、令牌或私钥的字符串（输出时会做脱敏处理） |
| 警告 | `claude-misses-agents` | 存在 `AGENTS.md`，但 `CLAUDE.md` 既没导入它，也没提到它 |
| 警告 | `stale-path` | 反引号里的路径或链接并不存在（被 git 忽略的文件夹和生成的文件夹会跳过） |
| 警告 | `machine-path` | 只在某一台机器上才有的绝对路径 |
| 警告 | `oversized` | 始终会加载的指令超过约 300 行或 5,000 个 token |
| 警告 | `import-depth` | 导入嵌套的层数超出了 Claude Code 会加载的深度 |
| 警告 | `stale-remote` | 指向本仓库的 GitHub、GitLab 或 Bitbucket 链接，但链接里的所有者在 git 远程地址中找不到（组织或用户改过名） |

下面是在一个小型演示项目上的真实输出，这个项目的 `AGENTS.md` 已经过时了：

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

## 不安装，直接运行

```
git clone https://github.com/les125583-code/harness-check
python harness-check/os/skills/harness-check/scripts/check_harness.py /path/to/your/repo
python harness-check/os/skills/harness-check/scripts/check_harness.py /path/to/your/repo --json
```

发现错误时，它会以退出码 1 结束。

## 安装成 Claude Code 插件

在 Claude Code 2.1.275 及以上版本中，在任意会话里输入：

```
/plugin install harness-check --marketplace les125583-code/harness-check
```

或者在终端里运行：

```
claude plugin marketplace add les125583-code/harness-check
claude plugin install harness-check@formula-checked
```

然后在你的仓库里说“**检查我的智能体 harness**”。新版本用 `claude plugin update harness-check@formula-checked` 获取。

Cursor、Codex 等其他编程智能体，可以用 `skills` 命令安装同一个技能：

```
npx skills add les125583-code/harness-check
```

## 安装成 Claude Code 技能

| | |
| --- | --- |
| Windows | 双击 `install-windows.bat` |
| macOS | 双击 `install-macos.command`（如果被 macOS 拦截，右键点击它并选择“打开”） |
| Linux，或 macOS 上的终端 | `bash install.sh` |

技能会装到 `~/.claude/skills/harness-check/`。你也可以自己把 `os/skills/harness-check` 复制过去。

在 Claude Code 里打开你的仓库，然后说“**检查我的智能体 harness**”。Claude 会运行检查，核实文档里写的测试命令，
并给出修复建议。只有你提出要求，它才会改动文件。

| 目的 | Windows | macOS / Linux |
| --- | --- | --- |
| 卸载 | `install-windows.bat -Uninstall` | `bash install.sh uninstall` |
| 只装到某一个项目 | `install-windows.bat -Scope Project -Project C:\path\to\repo` | `bash install.sh --scope project --project /path/to/repo` |

## 在 CI 中使用

```yaml
- uses: actions/checkout@v4
- run: git clone --depth 1 https://github.com/les125583-code/harness-check /tmp/harness-check
- run: python /tmp/harness-check/os/skills/harness-check/scripts/check_harness.py .
```

本仓库在每次推送时也用同样的办法检查自己（见 `.github/workflows/test.yml`）。

## 想要一份替你写好的 harness？

**Outcome OS** 是同一位制作者的付费 Claude Code 技能套装。它会：

- 检查你的仓库
- 运行仓库里真实的测试、lint 和构建命令
- 写出 `AGENTS.md` 和 `docs/agent/`，并注明每条命令是怎么验证的
- 重构之后，继续让这些内容与实际保持一致

https://lestrider6.gumroad.com/l/outcome-os

## 许可证

MIT。由一位独立制作者（Formula Checked）借助 Claude Code 制作。与 Anthropic 无关，也未获其背书。
