# Harness Check

[English](README.md) · [한국어](README.ko.md) · **日本語** · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md)

プロジェクトのエージェント向け指示を点検する、無料の Claude Code スキルです。対象は次のとおりです。

- `CLAUDE.md`、`AGENTS.md`、`CLAUDE.local.md`、`.claude/CLAUDE.md`、`docs/agent/`
- これらが読み込むすべてのファイル

エージェントが黙って間違ったコマンドを実行したり、あなたのルールを見落としたりする原因になる問題を見つけます。

指示ファイルは、たいてい手で一度書いたきりになります。その後、スクリプトの名前が変わり、フォルダーが移動し、
`@import` の参照先のファイルがなくなります。エージェントは文句を言いません。推測で進めます。

点検はすべて静的です。ファイルを読むだけで、プロジェクトのコマンドは実行しません。標準ライブラリだけを使い、
Python 3.8+ が必要です。

## 点検する内容：13 の問題

| レベル | チェック | 意味 |
| --- | --- | --- |
| エラー | `no-instructions` | プロジェクトのルートに `CLAUDE.md` も `AGENTS.md` もない |
| エラー | `no-test-command` | プロジェクトにテストがあるのに、実行方法を書いた指示ファイルがない |
| エラー | `stale-script` | `npm run X`（または pnpm、yarn、bun）と書かれているが、`package.json` にスクリプト X がない |
| エラー | `stale-target` | `make X` または `just X` と書かれているが、Makefile や justfile にターゲット X がない |
| エラー | `missing-file` | `python x.py`、`node x.js`、`./x.sh` … で実行するはずのファイルが存在しない |
| エラー | `broken-import` | `CLAUDE.md` の `@path` インポートが解決できない |
| エラー | `secret-like` | API キー、トークン、秘密鍵のような形の文字列（出力ではマスクされます） |
| 警告 | `claude-misses-agents` | `AGENTS.md` があるのに、`CLAUDE.md` がそれをインポートも言及もしていない |
| 警告 | `stale-path` | バッククォートで囲んだパスやリンクが存在しない（git で無視されるフォルダーと生成されるフォルダーは対象外です） |
| 警告 | `machine-path` | 特定のマシンにしか存在しない絶対パス |
| 警告 | `oversized` | 常に読み込まれる指示が、約 300 行または 5,000 トークンを超えている |
| 警告 | `import-depth` | インポートの入れ子が、Claude Code が読み込む深さを超えている |
| 警告 | `stale-remote` | このリポジトリを指す GitHub、GitLab、Bitbucket のリンクで、所有者が git リモートにないもの（組織名やユーザー名が変更された場合） |

次は、`AGENTS.md` が古くなった小さなデモプロジェクトでの実際の出力です。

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

## インストールせずに実行する

```
git clone https://github.com/les125583-code/harness-check
python harness-check/os/skills/harness-check/scripts/check_harness.py /path/to/your/repo
python harness-check/os/skills/harness-check/scripts/check_harness.py /path/to/your/repo --json
```

エラーが見つかると、終了コード 1 で終了します。

## Claude Code のプラグインとしてインストールする

Claude Code 2.1.275 以降では、どのセッションでも次を入力します。

```
/plugin install harness-check --marketplace les125583-code/harness-check
```

ターミナルからは次のとおりです。

```
claude plugin marketplace add les125583-code/harness-check
claude plugin install harness-check@formula-checked
```

そのあと自分のリポジトリで「**エージェントハーネスを点検して**」と頼みます。新しいバージョンは `claude plugin update harness-check@formula-checked` で入手できます。

Cursor や Codex など、ほかのコーディングエージェントには `skills` コマンドで同じスキルを入れられます。

```
npx skills add les125583-code/harness-check
```

## Claude Code のスキルとしてインストールする

| | |
| --- | --- |
| Windows | `install-windows.bat` をダブルクリックします |
| macOS | `install-macos.command` をダブルクリックします（macOS にブロックされたら、右クリックして「開く」を選びます） |
| Linux、または macOS のターミナル | `bash install.sh` |

スキルは `~/.claude/skills/harness-check/` に入ります。`os/skills/harness-check` を自分でそこにコピーしてもかまいません。

Claude Code で自分のリポジトリを開き、「**エージェントハーネスを点検して**」と頼みます。Claude が点検を実行し、
文書に書かれたテストコマンドを確かめ、修正案を示します。ファイルを変更するのは、あなたが頼んだときだけです。

| 目的 | Windows | macOS / Linux |
| --- | --- | --- |
| 削除する | `install-windows.bat -Uninstall` | `bash install.sh uninstall` |
| ひとつのプロジェクトだけに入れる | `install-windows.bat -Scope Project -Project C:\path\to\repo` | `bash install.sh --scope project --project /path/to/repo` |

## CI で使う

```yaml
- uses: actions/checkout@v4
- run: git clone --depth 1 https://github.com/les125583-code/harness-check /tmp/harness-check
- run: python /tmp/harness-check/os/skills/harness-check/scripts/check_harness.py .
```

このリポジトリ自身も、プッシュのたびに同じ方法で点検しています（`.github/workflows/test.yml` を参照）。

## ハーネスを代わりに書いてほしい場合

**Outcome OS** は、同じ制作者による有料の Claude Code スキル集です。次のことを行います。

- リポジトリを調べます
- リポジトリで実際に使われているテスト・リント・ビルドのコマンドを実行します
- `AGENTS.md` と `docs/agent/` を書き、各コマンドをどう確かめたかも記録します
- リファクタリングの後も、内容を実態に合わせて保ちます

https://lestrider6.gumroad.com/l/outcome-os

## ライセンス

MIT。個人の制作者（Formula Checked）がひとりで、Claude Code の助けを借りて作りました。Anthropic とは関係がなく、
Anthropic が推奨するものでもありません。
