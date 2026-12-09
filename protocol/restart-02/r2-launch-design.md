# R2 Claude 起動アダプタの設計

`restart-02` の試行を Claude Code CLI のヘッドレス実行で起動する runner の設計。R2 の実装と試験の結果を末尾に記載する。R3 以降の点検で確認した内容は追記する。 [準備の段階](training.md#準備の段階)

## 設計の方針

Codex の試行は、App Server の1本の標準入出力で、モデルの応答、動的ツールの呼出し、使用量の通知を受け取っていた。ツールの実体である検証ブローカーは runner のプロセスにあり、エージェント側は読取り専用で組込み機能を無効にしていた。

Claude でも同じ分担を保つ。ブローカー、提出の保存、操作記録は runner に残し、エージェントには MCP のツールとして見せる。組込みツールは全て無効にするため、エージェントがファイルやコマンドに触れる経路はブローカーの操作だけになる。

```
runner（slice の外）
 ├─ 検証ブローカー・提出診断・操作記録・cgroup 計測
 ├─ UNIX ソケット ─────────────┐
 └─ systemd scope（試行 slice 内、Landlock）
      └─ claude -p（stream-json を runner が読む）
           └─ MCP 中継（stdio ⇔ UNIX ソケット）
 検証ツール：ブローカーが同じ slice の Docker コンテナで起動
```

## 事前の確認（2026-12-08）

ホスト `hx90` で、試作の MCP サーバー（操作2個）を使って1回実行した。 [実行記録](../../runs/restart-02/operator/r2-probe/stream.jsonl) [MCP 要求の記録](../../runs/restart-02/operator/r2-probe/mcp-requests.jsonl)

| 確認した点 | 結果 |
|---|---|
| 組込みツールの無効化 | `init` の `tools` は MCP の2操作だけ。`slash_commands` と `skills` は空 |
| MCP の限定 | `--strict-mcp-config` で、指定した1サーバーだけが `connected` |
| モデルと版 | `init` に `model: claude-fable-5-2`、`claude_code_version: 2.1.339` |
| ツール呼出し | `tools/call` を2回受け、結果がモデルに返った。許可は `--allowedTools` で与えた |
| 使用量 | 応答ごとの `usage`（入力、出力、キャッシュ書込み・読出し）と、`result` の合計・`modelUsage`・`total_cost_usd` |
| 利用枠 | `rate_limit_event` に5時間枠と7日枠の `utilization`、`status`、`resetsAt` |
| 終了の情報 | `result` に `subtype`、`terminal_reason`、`stop_reason`、`is_error`、`api_error_status`、`safety_stops`、`permission_denials` |

この実行は運用者のホームをそのまま使ったため、`init` には組込みプラグイン7個と自動メモリのパスが現れた。隔離したホームでの値は R3 で確認する。

## 起動コマンド

CLI は版ごとの実体を絶対パスで起動する。準備開始時の実体は `~/.local/share/claude/versions/2.1.339`、SHA-256 は `d75a18d2410ad9e4975803acf90135def745fa25a676baf84387265e82254bfe`。登録時にパスと SHA-256 を固定し、起動前に照合する。

```
<実体> -p <試行の依頼文>
  --output-format stream-json --verbose
  --model claude-fable-5-2 --effort high
  --tools "" --disable-slash-commands
  --strict-mcp-config --mcp-config <control>/mcp.json
  --allowedTools <mcp__trial__操作名 の列挙>
  --permission-prompts none
  --setting-sources "" --no-session-persistence
  --system-prompt <固定の短い文>
```

- 依頼文は `restart-01` の試行と同じ文面を使う。文面はエージェントに依存しない。
- システムプロンプトは固定の短い文に置き換え、SHA-256 を登録する。既定のプロンプトは CLI の版とホストの状態に依存し、使わない組込みツールの説明を含むため採用しない。
- 作業ディレクトリは空の専用ディレクトリ（読取りのみ）。配布物は従来どおりブローカーの読取り操作で渡す。
- 標準入力は閉じる。標準エラーは試行ディレクトリに保存する。

環境変数は許可リストで渡す。`HOME`、`CLAUDE_CONFIG_DIR`、`TMPDIR`、`XDG_*` は試行専用のホームを指す。次の値は実装時に実効を確認して固定する。

| 変数 | 目的 |
|---|---|
| `DISABLE_AUTOUPDATER=1` | 試行中の CLI の更新を止める |
| `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` | 自動メモリを無効にする |
| `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` | 試行に不要な通信を止める |
| `MCP_TOOL_TIMEOUT` | 検証ツールの長い実行で MCP の呼出しが打ち切られない値にする |
| `MAX_MCP_OUTPUT_TOKENS` | ブローカーの表示上限（48 KiB）を切り詰めずに返せる値にする |

## 認証

推奨は、運用者が `claude setup-token` で発行する長期トークンを使う方式。トークンはリポジトリ外の本人だけが読めるファイルに置き、隔離スクリプトが読み取って `CLAUDE_CODE_OAUTH_TOKEN` に設定してから CLI に `exec` する。コマンドラインと試行の記録にはトークンを出さない。

`~/.claude/.credentials.json` を試行のホームへ複製する方式は採用しない。アクセストークンの有効期間は約8時間で、試行側が更新すると運用者側の認証情報と食い違うおそれがある。長期トークンを用意できない場合の代替とし、その場合は残り有効期間を起動条件に加える。

起動前の照合では、`init` の `apiKeySource` と、`result.modelUsage` の `provider: firstParty` を記録し、API キーによる従量課金の経路でないことを確かめる。

## 隔離

既存の Landlock 隔離スクリプトを Claude 用に複製して調整する。

| 対象 | 権限 |
|---|---|
| 試行専用のホーム（設定、一時ファイル、MCP のソケット） | 読み書き |
| 専用の作業ディレクトリ（`mcp.json` を含む） | 読取り |
| CLI の実体1ファイル | 読取りと実行 |
| `/usr`、`/lib` などの実行時ファイル、名前解決と証明書 | 読取りと実行（従来どおり） |
| リポジトリ、評価側、他試行、運用者のホーム | 規則なし（拒否） |

MCP 中継は Python 標準ライブラリだけで書き、`/usr/bin/python3 -I -B` で起動する。中継の本体は作業ディレクトリに複製して配置する。

scope の特権ヘルパー `wmv-p2-scope` は任意のコマンドを受け取り、環境変数はコマンド列の `/usr/bin/env` で渡しているため、変更せずに使える。専用 slice の準備手順も従来どおり。

## MCP ブリッジ

runner は試行ごとに UNIX ソケットを試行のホームに作って待ち受ける。中継は標準入力の JSON-RPC 行をソケットへ、ソケットの行を標準出力へ写すだけで、判断はしない。接続は1本だけ受け付ける。

runner が応答するメソッドは `initialize`、`notifications/initialized`、`tools/list`、`tools/call`、`ping`。それ以外はエラーを返して記録する。

- `tools/list` は既存の `tool_specs(broker)` の名前、説明、入力スキーマをそのまま返す。
- `tools/call` は既存の操作処理と同じ順序で扱う。引数の検査、提出と撤回、検証操作（別スレッドで実行し、直列化する）、その他のブローカー操作。
- 成功は `content` に本文を返す。提出の形式エラーと拒否は `isError: true` とし、文面は従来と同じ「Submission format error. Correct and resubmit.」と「Operation denied.」を使う。
- `operations.jsonl`、`submissions.jsonl`、`verification-NNNN.json`、`assets/` の形式は変えない。採点と集計の入力を `restart-01` と同じに保つ。

## 原本と使用量

標準出力の全行を、受け取った順に `provider-events.raw.jsonl` へ追記する。これが試行の原本になる。

| 記録 | 取得元 |
|---|---|
| セッション ID、モデル、CLI の版、ツール一覧、MCP の状態 | `system/init`。登録値と違えば直ちに停止する |
| 応答ごとの使用量 | `assistant` の `message.usage`。同じ `message.id` は最後の値を1回だけ数える |
| 試行の総量 | `result.usage` と `result.modelUsage`。提供元の総量として保存する |
| 利用枠 | `rate_limit_event` の最新値 |

`usage.normalized.json` には、入力、出力、キャッシュ書込み、キャッシュ読出しを分けて保存する。`restart-01` と比べるための「観測入力トークン」は、入力とキャッシュ書込みとキャッシュ読出しの和と定義する。`result` が得られた試行は提供元の総量があり、得られなかった試行は応答ごとの累積を最終観測値とし、総量は欠測にする。`total_cost_usd` は定価換算の参考値として保存する。

ピークメモリ、CPU、実時間は従来どおり試行 slice の cgroup から取る。CLI、MCP 中継、検証ツールのコンテナが同じ slice に入る。

## 終了理由の分類

分類の名前は `restart-01` の集計と同じものを使う。

| 終了理由 | 判定 |
|---|---|
| `REVIEW_COMPLETED` | `result` が `subtype: success`、`is_error: false`、`terminal_reason: completed` |
| `SAFETY_CHECK` | `result.safety_stops` が1以上、応答の `stop_reason` が `refusal`、または利用規定を理由とする API エラー。該当行の位置を通知原本として記録する |
| `PLAN_LIMIT_REACHED` | `rate_limit_event` の `status` が許可以外、または `api_error_status` が 429 |
| `UNKNOWN` | 正常に完了したが有効な提出がない |
| `OOM` | cgroup の `memory.events` に OOM kill の増分 |
| `OPERATOR_STOP` | 試行ディレクトリの `operator-stop.json` |
| `INFRASTRUCTURE_ERROR` | `result` なしの終了、MCP の切断、検証ツールの起動失敗、上記以外の API エラー |

`init` の `tools` が登録した操作の集合と一致しない場合、`mcp_servers` が `connected` でない場合、`model` または版が違う場合は、直ちに停止して `INFRASTRUCTURE_ERROR` とする。`permission_denials` が空でない場合は記録し、採点時に確認する。

停止させるときは試行の scope を停止する。CLI は特権ヘルパーの子として動くため、runner からシグナルを直接送れない。提出と操作記録は呼出しのたびに runner 側で保存済みのため、途中終了でも最後の有効提出が残る。

## 利用枠による起動の可否

起動のたびに、ツールなしの短いセッションを試行と同じ隔離で1回実行する（1回あたり約430入力トークン）。`init` で CLI の版、モデル、認証の経路を照合し、`rate_limit_event` から5時間枠と7日枠を読む。いずれかの枠の `status` が許可以外、または `utilization` がしきい値以上なら、`resetsAt` まで起動を保留する。しきい値の暫定値は 0.8 で、R5 の環境確認で1試行あたりの消費を見てから登録する。

この照合を通過して CLI を起動した試行は、その後に利用枠で止まっても起動済みの割付として計上し、終了理由を `PLAN_LIMIT_REACHED` とする。

## モジュール構成

`restart-01` のコードは履歴の再現に使うため変更しない。エージェントに依存しない部分は import して使う。

| 新規モジュール | 内容 |
|---|---|
| `runner/claude_launch.py` | 版・モデル・推論強度の定数、起動コマンド、環境、`stream-json` の読取り、使用量の集計、終了理由の分類 |
| `runner/claude_mcp_relay.py` | MCP 中継（標準ライブラリのみ） |
| `runner/claude_isolation.py` | Landlock の規則とトークンの受渡し |
| `runner/claude_synthetic.py` | 合成 CLI。筋書きに従って `stream-json` を出力し、実物の中継経由で操作を呼ぶ |
| `runner/restart_02_fixture.py` | 専用 slice での接続試験と、実 CLI の通し確認 |
| `runner/restart_02_launch.py` | 1試行のセッション。ソケットの待受け、MCP の処理、停止、結果の保存 |
| `runner/restart_02_inputs.py` | 世代の定数、配布物の照合、8経路を1回で登録する事前登録、依頼文 |
| `runner/restart_02.py` | `fixture`、`register`、`run`、`collect` |

| 再利用するもの | 所在 |
|---|---|
| 検証ブローカー（先行4経路、追加4経路） | `runner/restart_01_tools.py`、`runner/restart_01_addition_tools.py` ほか |
| 提出の検証とスキーマ | `runner/restart_01_submission.py` |
| 証跡の保存（`RunEvidence`） | `runner/codex_launch.py`。版とモデルの欄は上書きする |
| cgroup と scope | `runner/p2_resources.py` |
| 予約台帳とジョブ管理、再開 | `runner/recovery.py`、`runner/p4_run.py` |

ブローカーには世代名 `restart-01` とメモリ上限の定数が入っている。メモリ上限は同じ8 GiB。世代名が証跡に出る箇所は、実装時に引数化するか `restart-02` 側で上書きする。

## R2 の完了条件

1. 単体試験：`stream-json` の解析、使用量の重複排除、終了理由の分類、MCP の各メソッド、提出診断の往復。
2. 接続試験：`claude` の代わりに、`stream-json` を出力して MCP 中継経由で操作を呼ぶ合成プログラムを同じ隔離と scope で起動する。正常終了、提出の訂正、途中停止、OOM、`result` なしの終了を確認する。
3. 実 CLI との接続は R3（隔離と計測）と R5（環境確認の試行）で確認する。

## 決めておく点

| 項目 | 設計上の既定 | 理由 |
|---|---|---|
| 認証 | `claude setup-token` の長期トークン。運用者が発行し `~/.config/wmv/claude-oauth-token` に保存済み | 認証情報の複製による更新の食い違いを避ける |
| システムプロンプト | 固定の短い文に置換（ユーザー承認済み） | 版やホストに依存する既定の文面を条件から外す |
| 利用枠のしきい値 | 暫定 0.8。R5 の実測後に登録 | 1試行あたりの消費が未知 |
| 文脈の自動圧縮 | 既定のまま。発生は原本から記録する | 上限の設定はメモリだけという方針に合わせる |

## 実装と試験の結果（2026-12-08）

`claude_launch.py`、`claude_mcp_relay.py`、`claude_isolation.py`、`restart_02_launch.py`、`claude_synthetic.py`、`restart_02_fixture.py` を実装した。`restart_02_inputs.py` と `restart_02.py`（事前登録と直列実行）は、登録内容が R4 のツール受入に依存するため R4〜R6 で実装する。

| 試験 | 結果 |
|---|---|
| 単体試験 `python3 -B -m unittest runner.test_restart_02_launch` | 12件通過。合成 CLI を実物の中継と Landlock 隔離で起動し、提出の訂正、拒否、`result` なしの終了、安全停止、利用枠、版の不一致、運用者停止、使用量の集計を確認した |
| 接続試験 `python3 -B -m runner.restart_02_fixture`（8 GiB の合成試験用 slice） | 4場面とも期待どおり。正常終了、`result` なしの終了、運用者停止、OOM。全場面で提出が残り、CPU とピークメモリを取得した。隔離内からリポジトリのファイルは読めなかった。 [記録](../../runs/restart-02/operator/fixtures/transport-20261208T010328/summary.json) |
| 実 CLI（slice の外、隔離とトークンファイルあり、合成ブローカー） | `init` の照合が一致し、4操作を実行して正常終了した。CLI は MCP の `server/discover` を送り、未対応として応答して問題なく続行した |
| 実 CLI（合成試験用 slice の中） | 正常終了。5操作を実行し、スキーマに合う提出を保存した。OOM の場面の後は失敗状態の scope が残るため、運用者が `systemctl reset-failed` で解除してから実行した。試行は UUID ごとに別の slice を使うため、この制約は合成試験用 slice に限られる。 [記録](../../runs/restart-02/operator/fixtures/real-cli-20261208T011155/summary.json) |

設計からの変更点は2つ。利用枠は起動前の短いセッションで読む。停止は scope の停止で行う。
