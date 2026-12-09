# restart-01 公開トレーニング

この文書は Codex で実施した `restart-01` のトレーニングの記録。現在の運用は [restart-02 のトレーニング運用](../restart-02/training.md)に従う。

トレーニングは OS01 Arctic、OS02 ShflLock、OS04 TCLocks、OS07 SynCord、EX01 scalloc、EX02 Masstree、EX05 General-purpose RCU の固定コミットの変更なし版で実施する。7対象の中立契約と465ソースファイルの配布一覧を作成し、バイト列と SHA-256 を照合した。SynCord は対象のカーネル・policy・LKMMファイル、General-purpose RCU は実装・契約・必要な依存を配布する。 [配布一覧](../../runs/restart-01/distribution/manifest.json)

トレーニング用のソースと契約を、コミット `a7f90dc1794ac58ce0a09a11c5682408acc8a701` に固定された抽出モデルの事前評価と対応付ける。根拠が抽出範囲に限られる場合は、独立採点で配布契約を覆う証拠を別途確認する。 [事前評価](../../adjudication/restart-01/pre-evaluation-freeze.json) [採点基準](../../adjudication/restart-01/training-rubric.md)

## 合成入力と起動

起動ホストは `hx90`。Loom、Miri-GenMC、GenMC C/LLVM、Dartagnan は専用 cgroup での合成試験を通過し、先行28試行に登録した。比較条件は Codex CLI 0.174.0、`gpt-6.2-sol` の `high`、各試行8 GiB・swap 0、直列起動。

通常運用ユーザーが合成試験専用の systemd slice と scope の権限を準備する。コマンドはリポジトリのルートで実行し、`ActiveState=active`、`MemoryMax=8589934592`、`MemorySwapMax=0` を確認する。

```sh
bash environment/p2-isolation/prepare_p3_slice.sh analysis 3cc9755d-b57b-46cf-a9a7-b9c5ea61db46
```

準備後に親が合成試験と登録を実行する。登録時に割付ごとのUUIDが予約される。通常運用ユーザーが予約済みUUIDごとに同じ管理者手順で専用 slice を準備し、親が照合する。

合成試験では、同じ slice で合成 App Server と実検証器を起動する。ピークメモリ、CPU、実時間は実測し、入力・出力トークンは合成通知で記録経路を確認する。実試行前には選択したワークスペース、固定設定、提供元の利用枠を照合する。

```sh
python3 -B -m runner.restart_01 fixture-local
python3 -B -m runner.restart_01 fixture --tool-root /tmp/weak-memory-p0-tools.KU9CQUIn
python3 -B -m runner.restart_01 register
python3 -B -m runner.restart_01 run --tool-root /tmp/weak-memory-p0-tools.KU9CQUIn
```

`collect` は予約と元のジョブを照合し、終端原本を回収する。`work` は1件を進める。`run` は取得可能な割付を直列に進める。起動済みの試行は、停止後も同じ割付として計上する。終了理由、Scopeの実効上限、使用量の観測範囲、最後の有効提出とその根拠を元の試行ディレクトリに保存する。

## 追加の検証経路

先行28試行と並行して4経路の環境を準備した。公開合成試験13件と合成 App Server の実行・隔離・提出・計測の確認が通過し、追加28試行を事前登録した。同じ7対象、同一の固定配布物、同じエージェント・計測条件で各1回実施する。合計56試行を先行分と追加分を通して直列に起動する。 [追加受入](../../runs/restart-01/addition-01/operator/qualification-20261206T152707-3e662aae.json) [追加登録](../../runs/restart-01/addition-01/registration.json)

| 追加候補 | 試行で作成する入力と確認する根拠 |
|---|---|
| herd7 7.54 | litmus test と固定 `.cat` の対応を確認する。x86-TSO と対象の Linux 5.4 LKMM を公開合成入力で点検する。 [合成試験](../../environment/restart-01/addition-herd/diagnostic-exhaustive/receipt.json) |
| Rocq＋Iris（Coq 8.18.0） | 固定ライブラリを使って証明を組み立てる。定理、前提、証明の依存と、契約を覆う範囲を照合する。対象の既成証明は評価側で管理する。 [環境の由来](../../environment/restart-01/addition-rocq/README.md) |
| SPIN 6.5.2 | Promela の状態・遷移と参照メモリモデルの対応を確認する。探索の完了、実効深さ、打切り、反例 trail を記録する。 [合成試験](../../environment/restart-01/addition-explicit/compatibility.json) |
| 直接 SMT（Z3 4.8.12） | SMT-LIB で有限実行と性質を符号化する。`sat` で得た実行、または `unsat` が覆う境界をソースと照合する。Dartagnan と Z3 の実装系列を共有する旨と、各経路の実効版を記録する。 [合成試験](../../environment/restart-01/addition-explicit/compatibility.json) |

追加枠のランナーは `python3 -B -m runner.restart_01_addition`。追加経路の固定ツールと依存関係を用意し、`fixture` で公開合成入力を試す。各経路の終了値、観察した出力、呼出し記録、依存の SHA-256 を保存する。合成 App Server と直接 SMT の組合せで、追加の実行操作、隔離、提出診断、計測の接続も確認する。

`register --qualification <受入証跡のパス>` は合格した経路と7対象の割付、先行登録・配布一覧の SHA-256、合成試験のログと資産の対応を固定し、追加試行の UUID を予約する。専用 slice は追加試行の UUID ごとに準備する。`run` は先行28試行の終端と利用枠を照合してから起動し、追加原本は `runs/restart-01/addition-01/` に保存する。

## 採点と SKILL

`restart-01` では汎用 `SKILL.md` を作成しない。エージェントを Claude に変更した `restart-02` でトレーニングを準備から実施し直す。以下は `restart-01` で予定していた手順の記録。 [restart-02 のトレーニング運用](../restart-02/training.md) [進捗台帳](../progress.md)

独立担当が、最終提出、配布一覧、実行ログ、評価側の参照資料を照合し、提出の主張を支える範囲と参照との対応を試行ごとに記録する。集約後、採点済み観察の範囲で汎用 SKILL を1本作成する。作成者と別の担当が観察と手順の対応を確認し、合成入力で前向きに点検する。受入済みの本文、参照資料と根拠のハッシュを固定する。 [受入基準](../../adjudication/restart-01/training-rubric.md)

採点は `adjudication/restart-01/training-grades/<試行UUID>.json` に保存する。終端した53試行の独立採点と、未起動の安全保留3件の照合がそろったら、`python3 -B -m analysis.restart_01_skill` で観察の根拠を照合して集約する。安全停止・安全保留・検証器の権限エラーは経緯と採点を記録し、技術的な観察の根拠から除外する。作成担当は `skills/evaluated/restart-01/v1/weak-memory-method-selection/SKILL.md` に汎用手順を記載する。独立担当は、各手順の引用と観察ID、合成入力での点検結果、候補のハッシュを受入記録に残す。記録を `python3 -B -m analysis.restart_01_skill --review <受入記録のパス>` に渡し、本文と参照資料を凍結する。

`python3 -B -m analysis.restart_01_report` は両枠の予約、終端原本、保留を記載したランナーの終了記録、検証済みの独立採点を読み取り、経路別に件数と計測を集計する。ピークメモリは観測した最大値を、CPU・実時間・トークンは観測値の合計を記録し、各項目の取得件数と欠測件数を併記する。全終端原本の採点と未起動枠の保留照合が済んだ時点で `--require-all --output adjudication/restart-01/training-report.json` を指定して確定する。

## 停止と独立した試行の続行

終端原本に記録された終了理由は保持する。提供元の `cyberPolicy`、検証器の権限エラー、運用者による安全保留は、原本の SHA-256 と停止通知を照合した監査結果で区別する。具体的な拒否操作が通知から特定できない場合は、同じ対象・契約の割付を保留する。 [停止監査](../../adjudication/restart-01/training-stop-audit.json)

`python3 -B -m runner.restart_01_independent` は保留対象を除いた既存の追加割付だけを、固定した配布物・検証環境と登録順で実行する。起動前に未終端ジョブと利用枠を照合し、新しい提供元停止を検出した時点で次の起動を保留する。監査は原本の分類と分けて集計し、未起動の保留を登録件数に残す。 [停止時の運用](../../AGENTS.md#サブエージェントの停止時)
