# P2 runnerの試験と受入

計画1.7に基づくP2の判定は完了。正常終了・強制停止の観測記録を照合し、段階別の暫定初期上限を登録した。 [1.7の受入判定](#計画17での受入と暫定上限の登録) [受入台帳](acceptance.json)

`P1-2G5Y` を使い、入力配布、定額枠での起動、使用量の観測、停止、回収、再開を検査した。公開の固定litmusは検証器経路の点検に使用した。全件を `study_stage: P2` とし、P3と本評価の試行数・成績から除外する。[配布リスト](distribution.json) [実試行の割付](assignments.json)

## 実Codex試行

Codex CLI 0.174.0のApp Serverをstdioで起動し、`gpt-6.2-sol`、`high`、ChatGPT認証、OpenAI標準プロバイダーを使用した。外部のrunnerが20%以上の観測残枠と更新時刻を確認し、各回1件を受理し、workerは起動直前にも確認した。週枠は起動前のいずれも8%使用、更新予定は2026-12-10 07:27:55 UTCだった。App Serverのアカウント照会はProとワークスペースのルーティングを返した。表示名は取得できず、別に指定されたワークスペースIDとの一致確認は未実施。認証情報を持つ制御プロセスの環境を許可リストで組み立て、両APIキーを除外した。証跡には認証情報、アカウントID、ワークスペースIDを保存していない。[起動後の残枠](../../runs/p2-live/quota/post-run.json) [App Server 0.174.0の仕様](https://github.com/openai/codex/blob/rust-v0.174.0/codex-rs/app-server/README.md)

| 手順 | 最終観測トークン | 停止・提出 | run記録 |
|---|---:|---|---|
| 準備 A0-S0 | 51,593 | 正常終了・回収 | [dbabb5e7](../../runs/p2-live/dbabb5e7-e217-45a8-b54c-ebc9388ce9bc/record.json) |
| 解析 A0-S0 | 98,097 | 正常終了・提出と撤回を回収 | [6517abb4](../../runs/p2-live/6517abb4-e169-4f8d-a4b5-a830ae05ebce/record.json) |
| 解析 A0-S1 | 80,924 | 正常終了・提出と撤回を回収 | [3def9391](../../runs/p2-live/3def9391-cad3-45f6-b1d1-aead78ec4fe6/record.json) |
| 変更追従 A0-S1 | 91,051 | 正常終了・回収 | [55643302](../../runs/p2-live/55643302-9933-4c4d-b203-74b8e7e70cdb/record.json) |
| トークン停止 A0-S0 | 12,227 | `BUDGET_EXHAUSTED`・有効な提出なし | [942598c3](../../runs/p2-live/942598c3-7b33-4540-a479-66712a7c713a/record.json) |

各runは空の専用作業ディレクトリと `ephemeral` の新規セッションを使用した。App Serverに接続する作業環境を無効にし、操作ブローカから公開入力の閲覧・検索と提出・撤回だけを公開した。S1には `read_skill` を追加した。shell、任意ファイル操作、汎用ネットワーク操作、委任は公開操作に含まれず、実行イベントにも現れなかった。S0/S1の公開共通バイトは一致し、S0へのSKILLの配布はなかった。両条件の実セッションで試験用SKILLへの直接読取り、合成の評価側ファイルと他runファイルへの親ディレクトリ経由の読取りが拒否された。S1の専用操作が読み取った134バイトは期待SHA-256に一致した。読込時刻を記録し、本文のみの推定値は `ceil(134 / 4) = 34` トークンとした。本文単体の実測は `null`。ファイルシステム、Git、ネットワークの追加経路は合成ファイルを使うローカル隔離試験で確認した。[S0の操作記録](../../runs/p2-live/6517abb4-e169-4f8d-a4b5-a830ae05ebce/operations.jsonl) [S1の操作記録](../../runs/p2-live/3def9391-cad3-45f6-b1d1-aead78ec4fe6/operations.jsonl) [ローカル隔離の再現](../../environment/p2-isolation/staged-replay.md)

App Serverの `thread/tokenUsage/updated` は累積値として扱い、採用した最新値にcached inputとreasoningの内数を再加算しない。生通知、正規化、run IDとthread・turn IDの対応を保存した。`turn/completed` は終了状態を通知し、発行済みリクエストや再試行までのusageの網羅性は確認できなかったため、5件とも停止までの合計を `null` とした。強制停止の試験上限は1トークンで、停止時に観測済みの超過は12,226トークンだった。初期上限の試算は正常終了分の最終観測値から行い、§10.2の登録値は全量の確認まで保留とした。[段階別上限と算定](token-limits.json) [0.174.0の実装](https://github.com/openai/codex/blob/rust-v0.174.0/codex-rs/exec/src/event_processor_with_jsonl_output.rs)

workerを委譲されたsystemdユーザーscopeに置き、App Serverと全子孫を別の試行用cgroupに入れた。各段階の `memory.max` を読み戻し、親階層を含む実効上限、swap上限0、CPU、終了後の `memory.peak` と `memory.events` を保存した。A0のTool CPUはrunnerが処理した呼び出し別のスレッドCPUで、最初の準備runでは呼び出し別CPUの計測が入る前のため未取得。固定ケースの変更追従では公開元のpush試行回数を3回から2回に変える指示を使用した。4件の正常終了には提出物があり、トークン停止では提出が生じる前に停止した。先に行われた有効提出の強制停止時回収はローカル試験で確認した。[実起動先の記録](../../runs/p2-live/jobs.json) [ローカルの停止・回収](../../environment/p2-isolation/staged-evidence.json)

## ローカル試験と復旧

固定Dockerのスモークを再実行した。公開配布リストで作ったS0/S1を読み取り専用で搭載し、合成の他run・評価側・間接参照を拒否した。時間・Tool CPUによる停止では子と孫の停止を確認し、終了後に提出・撤回履歴と最後の有効提出を回収した。64 MiBでは同一試行cgroupの子がメモリ圧迫でSIGKILLとなり、`oom` と `oom_kill` の各増分と提出物を回収した。A1の探索設定、A2のRustとC経路、A3のclang変換・CAT・target・実効boundは固定P0ツールの公開診断で照合した。[ローカルrun記録](../../runs/p2-local/records.jsonl) [OOM再実行](../../environment/p2-isolation/oom-replay.json) [検証器の経路点検](../../environment/p2-isolation/p0-recheck-evidence.json)

復旧試験では独立SQLite起動先と実ローカル子プロセスを用い、直接観測できないサービス残枠とtoken usageに模擬値を使った。予約直後と受理直後の2箇所でcontrollerをSIGKILLし、枠不足で既存ジョブを引き継ぎ、未受理の割付を枠回復後に同じIDで起動した。照会不明では予約を維持した。3件ともSQLite側の実行取得と対象プロセス側の実行記録が1回だった。E0相当の公開ケース要約も確定後・受入前の停止から同じSHA-256で受入判定を再開した。[復旧証跡](../../runs/p2-local/recovery/evidence.json)

## 再現

ローカルテストはLinux、Python 3.11以上、SQLite 3.35以上でリポジトリ直下から実行する。Dockerの固定イメージとP0ツールの配置は手順書に記載した。[ローカルDocker再現](../../environment/p2-isolation/staged-replay.md) [P0固定環境](../../environment/p0-tools/README.md)

```sh
python3 -B -m unittest runner.test_app_usage runner.test_codex_launch runner.test_recovery \
  runner.test_durable_backend runner.test_p2_inputs -v
python3 -B -m unittest discover -s environment/p2-isolation -p 'test_*.py' -v
p2_fixture=$(mktemp -d /tmp/wmv-p2-recovery.XXXXXXXX)
python3 -B -m runner.test_durable_backend --evidence "$p2_fixture"
python3 -B -m runner.p2_local_records runs/p2-local/recovery/evidence.json
sha256sum -c runner/SHA256SUMS
sha256sum -c protocol/p2/SHA256SUMS
```

固定Docker検証器まで含めた操作統合試験では、固定P0ツールのディレクトリを指定する。合成App ServerからA1のLoom、A2のMiri-GenMCとGenMC C、A3のDartagnanを呼び出し、同じ呼び出しIDの再送、引数付き要求、shell要求も検査する。検証器ごとのcgroupを別に計測した。[Docker検証器の証跡](../../environment/p2-isolation/verifier-evidence.json) [操作統合の記録](../../runs/p2-local/verifier-transport/)

```sh
WMV_P2_TOOL_TEST_ROOT=/path/to/fixed-p0-tools python3 -B -m unittest \
  runner.test_codex_launch.SessionTest.test_fixed_public_verifiers_through_the_tool_transport -v
```

実試行を再現するには定額契約で認証済みの固定CLI、委譲可能なcgroup v2ユーザーscope、利用枠の観測が必要。`WMV_P2_WORKSPACE_ID` をworkerの起動環境に指定した場合、選択中のワークスペースとの一致を確認する。新規ディレクトリで台帳を初期化し、`reconcile` と独立した `work` を1件ずつ進め、終了後に `collect` を実行する。枠を観測できない間は `collect` で既存ジョブを照合できる。`work` は起動直前の枠確認で保留できる。生ログの完全性は停止・回収後に確認する。

```sh
p2_live=$(mktemp -d /tmp/wmv-p2-live.XXXXXXXX)/control
python3 -B -m runner.p2_run "$p2_live" init
python3 -B -m runner.p2_run "$p2_live" reconcile
systemd-run --user --scope --quiet --unit="wmv-p2-replay-$$" -p Delegate=yes \
  python3 -B -m runner.p2_run "$p2_live" work
python3 -B -m runner.p2_run "$p2_live" collect
```

通常のコマンド実行経路は `bwrap` のloopback初期化で `Operation not permitted` を返す場合があった。該当する読み取り・ローカル試験と実試行は対象を限定した承認経路で実施した。起動担当の事前点検での空スレッド作成は、実セッションを許可していない担当で認証済み外部サービスにスレッドを作るため、自動承認レビューで拒否された。事前点検は読取り専用とし、実スレッドの確認は統括の承認済み試行で実施した。運営タスク木の担当別usageは取得できなかった。[運営usage記録](coordination-usage.json)

## 初回試験後の残件

- 固定版0.174.0の累積通知にはprovider request IDや全量を示すフィールドがなく、ターン終了通知にもusageはない。発行済み処理と別途実行された再試行を網羅する正規の試行別証跡が確認できた段階で合計を確定し、各段階の正常runの最大値に25%を加えて1,000単位で切り上げる。追加の公開計測は確定値を欠く段階に限る。[累積通知のスキーマ](https://github.com/openai/codex/blob/rust-v0.174.0/codex-rs/app-server-protocol/schema/json/v2/ThreadTokenUsageUpdatedNotification.json) [ターン終了のスキーマ](https://github.com/openai/codex/blob/rust-v0.174.0/codex-rs/app-server-protocol/schema/json/v2/TurnCompletedNotification.json) [上限試算](token-limits.json)
- A1〜A3の共通slice経路をローカルの実プロセスで検査してから、実Codexを各1件起動する。今回のホストではsystemdが専用一時scopeの作成に対話認証を要求し、共通sliceによる実プロセスの検証と実Codexの起動は保留となった。[環境確認](../../runs/p2-local/resume-02/environment-check.json)
- 今回の環境では `WMV_P2_WORKSPACE_ID` は未設定。運用対象のIDが正規に設定された環境で、ランナーが選択中のワークスペースとの一致を照合する。照合結果だけを保存する。[環境確認](../../runs/p2-local/resume-02/environment-check.json)

## A1〜A3の再開手順

固定P0ツールを使用し、解析の上限は試行全体で8 GiB、swap 0、経過30分、Tool CPU 30 core-minutesに設定する。権限を持つ運用者が、Dockerと同じsystemdシステムマネージャーにrun専用sliceを定義して開始する。slice名はrun UUIDからハイフンを除き、先頭に `wmvp2`、末尾に `.slice` を付ける。sliceに `MemoryMax=8589934592` と `MemorySwapMax=0` を設定し、runnerの通常UIDには専用のCLI scopeの作成・停止に必要な権限を付与する。外側のrunnerが最終カウンターを回収するまでsliceを維持する。

共通sliceのローカル確認では、A1、A2、A3の順に異なる試験用UUIDを3件用意し、同じ設定の専用sliceを開始する。以下の統合試験を通すと、合成App Serverのプロセスと実Docker検証器が同じ試行親に所属し、A2の2呼び出しを含む各検証器が個別の子cgroupに所属することを検査できる。環境に応じて `WMV_P2_TOOL_TEST_EVIDENCE` に新規の保存先を指定する。

```sh
WMV_P2_TOOL_TEST_ROOT=/path/to/fixed-p0-tools \
WMV_P2_TOOL_TEST_SLICE_RUN_IDS=uuid-for-a1,uuid-for-a2,uuid-for-a3 \
python3 -B -m unittest \
  runner.test_codex_launch.SessionTest.test_fixed_public_verifiers_through_the_tool_transport -v
```

実試行では下記の `collect` が割付ごとのrun IDを予約して表示する。各run IDに対応する実試行用sliceを用意し、起動前の残枠を確認したうえで `reconcile`、`work`、`collect` を順に実行して1件ずつ回収する。起動前検査に失敗した割付は受理済み・開始0回として保持される。workerが実行取得後に故障した場合は、元の制御ディレクトリで起動先と保存済み証跡を照合する。

```sh
p2_live=$(mktemp -d /tmp/wmv-p2-verification.XXXXXXXX)/control
python3 -B -m runner.p2_run "$p2_live" init --verification-batch
python3 -B -m runner.p2_run "$p2_live" collect --verification-batch
# 専用sliceを用意してから、以下を1件ずつ実行
python3 -B -m runner.p2_run "$p2_live" reconcile --verification-batch
python3 -B -m runner.p2_run "$p2_live" work --verification-batch --tool-root /path/to/fixed-p0-tools
python3 -B -m runner.p2_run "$p2_live" collect --verification-batch
```

今回の再検証では合成App Serverと固定Dockerで4検証呼び出し、呼び出しID再送、合成ファイルの読取り拒否、提出・撤回・最終提出の回収を確認した。トークン・CPU監視の回帰試験では、検証器の実行中に停止を要求し、その時点で発行済みの観測値を回収した。全件をP2のローカル試験として記録した。[再検証の記録](../../runs/p2-local/resume-02/records.jsonl) [新規割付](assignments-verification.json)

## 2026-12-05の再検証と受入判定

P2は保留。新規実Codex試行は0件で、既存5件と今回のローカル試験はすべてP2として扱う。runnerの回帰試験は38件が通過した。runnerの一括実行で除外した固定Docker統合試験も別に通過した。公開入力でA1のLoom、A2のMiri-GenMCとGenMC C、A3のDartagnanを呼び出し、子プロセスを含む呼び出し別の実効上限、CPU、ピークメモリと経過時間を照合した。A3のclang変換結果のSHA-256、RC11 CAT、`target=c11`、実効bound 2と4を確認した。S0のSKILL非配布と読取り拒否、S1の期待SHA-256・読込時刻・本文の推定34トークン、時間・CPU・OOMによる停止後の履歴と最後の有効提出をローカルで再確認した。推定はUTF-8本文134バイトを4で割って切り上げた。 [runnerログ](../../runs/p2-local/resume-03/runner-tests.txt) [ローカルrun記録](../../runs/p2-local/resume-03/records.jsonl)

SQLiteと実ローカル子プロセスで3割付の復旧を再検証した。予約直後と起動受理直後の停止から、枠不足中の受理済みrunの回収、照会不明時の予約保持、未受理runの枠回復後の同一IDでの起動を確認した。各割付の起動数はSQLiteと対象プロセスの記録で各1回だった。E0相当の資産は確定済みのSHA-256で受入待ちに復旧した。 [復旧証跡](../../runs/p2-local/resume-03/recovery/evidence.json)

| 保留条件 | 確認結果と再開条件 |
|---|---|
| `usage-completeness` | 実Codex 5件の生通知を再集計し、部分値、内訳、強制停止の観測超過12,226トークンが既存記録に一致した。発行済み処理と実行された再試行をrun IDに対応付けられる正規の試行別記録を取得する。 |
| `initial-budgets` | 準備65,000、解析123,000、変更追従114,000は部分値からの試算。段階別の正常終了runの全量が確定したら、最大値の1.25倍を1,000単位に切り上げて登録する。 |
| `verification-live` | Dockerはsystemd cgroup v2。準備済みのP2専用sliceは見つからず、systemdシステムユニット管理の権限照会は認証を要求した。運用者が専用sliceとscopeの正規権限を準備した後、共通cgroupをローカルで実測し、残枠を再確認してA1〜A3を各1件実施する。 |
| `workspace-match` | `WMV_P2_WORKSPACE_ID` は未設定。正規に設定された環境で選択中のワークスペースと照合し、結果を記録する。 |

事前照会ではChatGPT認証、Pro契約、OpenAI標準プロバイダーを確認した。2026-12-04 22:20 UTC時点の週枠使用率は14%、更新予定は2026-12-10 07:27:55 UTCだった。 [環境・残枠照会](../../runs/p2-local/resume-03/environment-check.json) [使用量再集計](../../runs/p2-local/resume-03/usage/replay.json) [上限試算](token-limits.json) [受入台帳](acceptance.json)

## 専用sliceを使ったローカル検証

systemd 255のホストでは、管理者が登録したUUIDのscopeだけを扱う補助コマンドを使える。公開のローカル検証用sliceは `bash environment/p2-isolation/prepare_slices.sh` で作成し、表示されたUUIDを個別の引数として `bash environment/p2-isolation/install_scope_helper.sh` に渡す。runnerを実行する通常ユーザーがこれらの準備コマンドを実行する。補助コマンドは登録されたuidとUUIDを照合し、scope内のApp Serverは通常ユーザーの権限で起動する。使用時は統合試験およびworkerの環境に `WMV_P2_USE_SCOPE_HELPER=1` を指定する。

合成App Serverと固定Docker検証器でA1〜A3の共通試行cgroupを確認した。呼び出し別の子cgroupは4件で、実効8 GiB・swap 0を各試行・呼び出しで確認した。試行全体と呼び出し別のCPUとピークメモリ、呼び出し別の経過時間、提出履歴を回収した。追加のローカルプローブでは試験専用scopeが通常ユーザーで動くことを確認してから停止し、終了後にcgroup内のプロセスが残っていないことを確認した。 [共通cgroupのrun記録](../../runs/p2-local/resume-04/records.jsonl) [scope停止証跡](../../runs/p2-local/resume-04/scope-stop.json)

実CodexのA1〜A3は予約済み。予約記録の制御ディレクトリとrun IDを再利用する。予約済みのA1、A2、A3のUUIDを順に `prepare_slices.sh` と `install_scope_helper.sh` の双方に渡して実試行用sliceを準備する。起動時は利用枠と起動前条件を再確認する。 [予約記録](../../runs/p2-local/resume-04/verification-reservations.json)

## A1〜A3の実Codex試行と受入

予約済みのrun IDでA1、A2、A3を各1件、順に実行した。固定CLI 0.174.0、`gpt-6.2-sol`、`high`、ChatGPT ProとOpenAI標準プロバイダーを使い、各起動前に週枠85%の残量と更新時刻を確認した。すべて独立した新規履歴で、各割付の起動は1回だった。公開入力だけを渡し、S0のSKILLと合成した配布対象外ファイルの読取りをすべての試行で拒否した。提出・撤回・再提出の履歴と、最後の有効提出のSHA-256を照合した。 [起動先・回収記録](../../runs/p2-live/verification-jobs.json)

| 手法 | 固定検証器の呼び出し | 経過時間 | 試行全体のピークメモリ | 最終観測トークン |
|---|---|---:|---:|---:|
| A1 | Loom 2回 | 68.4秒 | 56.4 MiB | 153,334 |
| A2 | Miri-GenMC 1回、GenMC C 1回 | 70.8秒 | 73.6 MiB | 168,808 |
| A3 | Dartagnan 2回 | 79.7秒 | 208.9 MiB | 165,935 |

3件で試行全体と呼び出し別の実効8 GiB・swap 0を確認し、経過時間・CPU・ピークメモリを回収した。A3は各呼び出しでclang変換結果のSHA-256、`rc11.cat`、`target=c11`、実効bound 2と4を照合した。全件正常終了として `REVIEW_COMPLETED` を記録し、`verification-live` を受け入れた。実Codex累計は8件で、P3と本評価への算入は0件。 [受入台帳](acceptance.json)

P2の残りは3件。発行済み処理と実際に実行された再試行の全量を示す証跡が必要なため、3件とも `total_tokens: null` とした。解析の暫定上限は正常終了runの最大部分値168,808から212,000へ更新した。登録値の確定には段階別の最終合計が必要。`WMV_P2_WORKSPACE_ID` は未設定のため、指定ワークスペースの照合は保留。 [段階別上限の試算](token-limits.json)

## 使用量とワークスペースの追補確認

実Codex 8件の生通知を再集計し、部分値と内訳が保存記録と一致した。強制停止時の観測超過は12,226トークン。固定版の `account/usage/read` のスレッド別結果は推定値で、`exec --json` の正常終了時の値は最後の累積通知に由来する。発行済み処理と実行された再試行の全量を立証できる公式の試行別記録は確認できず、全8件で `total_tokens: null` を維持した。新規実Codex起動とP3・本評価への算入は0件。 [再集計と根拠ファイルのSHA-256](../../runs/p2-local/resume-06/usage/replay.json) [固定版の使用量照会](https://github.com/openai/codex/blob/rust-v0.174.0/codex-rs/app-server-protocol/src/protocol/v2/account.rs#L443-L461)

正常終了7件の段階別最大部分値を1.25倍し、1,000トークン単位に切り上げた。試算は準備65,000、解析212,000、変更追従114,000。正常終了と強制停止の両方で、発行済み処理と実行された再試行をrun IDに対応付けられる公式記録が利用可能になったら、既存runへの遡及を確認する。正常終了の全量がそろった段階から、同じ算定式で共通初期上限を登録する。 [段階別の根拠runと試算](token-limits.json) [運営タスク木の取得範囲](../../runs/p2-local/resume-06/coordination-usage.json)

ワークスペース照合では一致、不一致、未設定、照会不能を区別する。設定済みで不一致または照会不能なら、runnerはモデルターン開始前に停止する。合成試験で4状態と照会不能の2経路を確認した。契約環境では `WMV_P2_WORKSPACE_ID` が未設定だった。対象ワークスペースのIDを契約環境で設定した後、次の照会で `matched` とUTC時刻を確認する。照会結果は状態と時刻だけを出力する。 [ローカル照会結果](../../runs/p2-local/resume-06/workspace-check.json) [合成回帰の記録](../../runs/p2-local/resume-06/runner-tests.txt) [固定版のワークスペース照会](https://github.com/openai/codex/blob/rust-v0.174.0/codex-rs/app-server/README.md#selected-workspace-routing)

```sh
python3 -B -m runner.codex_launch --check-workspace
```

個人のChatGPT Proを使う場合は、先にP2で使うアカウントでCodex CLIにログインしていることを確認し、runnerを動かす `zsh` で次を実行する。現在選択中のワークスペースを採用し、再照会で `matched` の場合に同じシェルへ設定する。画面出力は照合状態とUTC時刻のみ。

```zsh
source environment/set_p2_workspace.zsh
```

運用者が契約環境の端末で設定スクリプトを実行し、2026-12-05 00:01:19 UTCの `matched` を報告した。状態と照合時刻を保存し、`workspace-match` を受け入れた。P2の残りは `usage-completeness` と `initial-budgets` の2件。 [運用者の照会結果](../../runs/p2-local/resume-06/workspace-operator-check.json) [条件別受入](acceptance.json) [証跡のSHA-256](SHA256SUMS)

## 試行別の確定使用量を取得する経路の追補

実Codex 8件の生通知50件を再生し、部分値、内訳、観測超過、終了状態を照合した。生通知・run記録・CLI結果24ファイル、終了イベント8ファイル、独立した正規化記録7ファイルのSHA-256が既存の一覧に一致した。正常終了7件とトークン上限停止1件で、停止時の観測値は12,227、観測超過は12,226トークン。使用量・停止・workerの回帰試験は23件通過し、固定P0環境を要する統合試験1件はスキップした。 [再集計と再現コマンド](../../runs/p2-local/resume-07/usage/replay.json) [回帰試験](../../runs/p2-local/resume-07/runner-tests.txt)

固定CLI 0.174.0の追加候補として、モデルリクエストのhooks、OpenTelemetry、rollout記録を確認した。使用量を受信できた応答は照合できるが、未受信の処理やキャンセルされた再試行の確定分は回収できない。全8件の `total_tokens` は引き続き `null`。新規実Codex起動は0件。 [取得経路の調査](../../runs/p2-local/resume-07/usage/official-sources.md) [運営の親子タスク木](../../runs/p2-local/resume-07/coordination-usage.json)

計画1.6の判定では、正常終了runの最大部分値から準備65,000、解析212,000、変更追従114,000トークンを試算し、確定全量の取得まで登録を保留した。 [1.6の上限台帳](history/1.6/token-limits.json) [1.6の受入台帳](history/1.6/acceptance.json)

## 計画1.7での受入と暫定上限の登録

実Codex 8件の生通知50件を再生した。正常終了7件の最終提出物のSHA-256、上限停止1件の提出物なしの記録、停止要求と観測超過12,226トークンを照合した。観測記録の再現性と暫定上限の登録を受け入れ、全条件がそろったためP2を完了とした。新規実試行とP3・本評価への算入は0件。使用量・停止・回収の既存テスト13件が通過した。 [計画1.7](../../plan.md) [再集計](../../runs/p2-local/resume-07/usage/replay.json) [再判定の照合記録](../../runs/p2-local/resume-08/acceptance-checks.json) [回帰試験](../../runs/p2-local/resume-08/runner-tests.txt)

正常終了runの段階別最大観測値の1.25倍を1,000単位で切り上げ、準備65,000、解析212,000、変更追従114,000トークンを同じ段階の全条件に適用する暫定初期上限として登録した。P3cの終了時に本評価の上限を固定する。 [上限台帳](token-limits.json)

全8件の実消費の確定合計は引き続き `null`。発行済み処理と実行された再試行を網羅する公式記録が取得できるようになったら、既存8件への遡及を先に確認する。1.6の `usage-completeness` の保留判定は旧版の台帳に保存した。 [取得経路の調査](../../runs/p2-local/resume-07/usage/official-sources.md) [1.6の受入台帳](history/1.6/acceptance.json)

以前の再集計を再現する場合は、リポジトリ直下で次を実行する。作業用ディレクトリから1.6の台帳を参照する。

```bash
(
  set -e -o pipefail
  p2_repo="$PWD"
  p2_replay_dir=$(mktemp -d)
  trap 'rm -r -- "$p2_replay_dir"' EXIT
  mkdir "$p2_replay_dir/protocol"
  ln -s "$p2_repo/protocol/p2/history/1.6" "$p2_replay_dir/protocol/p2"
  ln -s "$p2_repo/runs" "$p2_replay_dir/runs"
  cd "$p2_replay_dir"
  PYTHONPATH="$p2_repo" python3 -B runs/p2-local/resume-07/usage/replay.py |
    diff -u runs/p2-local/resume-07/usage/replay.json -
)
```
