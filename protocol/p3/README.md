# P3公開予備実験の運用

確定済みの割付は事前登録から参照する。P3aとP3cは別の永続制御ディレクトリを使用する。以下は `hx90` のリポジトリ直下で、ChatGPT Proで認証済みの通常runnerユーザーとして実行するP3aの手順。

```zsh
source environment/set_p2_workspace.zsh
p3_control=runs/p3/P3a
p3_manifest=protocol/p3/P3a-assignments.json
p3_assignment_hash=$(python3 -B -c 'import json; print(json.load(open("protocol/p3/preregistration.json"))["allocation"]["P3a"]["manifest"]["sha256"])')
python3 -B -m runner.p3_run "$p3_control" preflight --manifest "$p3_manifest"
python3 -B -m runner.p3_run "$p3_control" collect --manifest "$p3_manifest"
```

制御ディレクトリを初めて作成する場合は、親ディレクトリを作り、同じ `--manifest` で `init` を1回実行する。既存の制御ディレクトリはそのまま使う。`collect` は新規のモデルターンを起動せず、割付の予約と状態照会を行う。`reconcile` は利用枠を確認し、予定順の1件だけをworker側の永続起動先に登録する。`work` は認証・利用枠と当該runの実行前提を再確認して実行する。

```zsh
python3 -B -m runner.p3_run "$p3_control" reconcile --manifest "$p3_manifest" \
  --registered-assignment-sha256 "$p3_assignment_hash"
systemd-run --user --scope --quiet --unit="wmv-p2-p3-$$" -p Delegate=yes \
  python3 -B -m runner.p3_run "$p3_control" work --manifest "$p3_manifest" \
  --registered-assignment-sha256 "$p3_assignment_hash"
```

上記のworkerコマンドはA0用。A1〜A3では、管理権限を持つ運用者が `bash environment/p2-isolation/prepare_p3_slice.sh <phase> <予約済みrun UUID>` を実行し、確認された専用sliceを利用する。準備は16 GiB、解析は8 GiB、swapは0。通常のrunner実行では以下の形式で、固定P0ツールのディレクトリを指定する。

```zsh
WMV_P2_USE_SCOPE_HELPER=1 python3 -B -m runner.p3_run "$p3_control" work \
  --manifest "$p3_manifest" --registered-assignment-sha256 "$p3_assignment_hash" \
  --tool-root /tmp/weak-memory-p0-tools.KU9CQUIn
```

終了後は同じ制御ディレクトリで `collect` を行い、`runs/p3/P3a/runs/<run UUID>/` のrun記録と提出物を独立採点に渡す。利用枠が不明な間も `collect` は実行できる。予約済みrun IDを変更する前に永続起動先の状態を照会する。

P3aの未終了ツール試行をまとめて準備するときは、固定済み割付と予約結果を結合する次のスクリプトを使う。終了済みrunの専用sliceは回収が終わるまで維持する。

```bash
bash environment/p2-isolation/prepare_p3_batch.sh --list
bash environment/p2-isolation/prepare_p3_batch.sh
```

一覧は段階、予約済みrun UUIDの順。実行時は通常ユーザーの端末で管理者認証を行う。各行で段階に対応するメモリ上限、swap 0、scope登録を照合し、検証できた件数を最後に表示する。

P3bはP3a受入済みの公開観察と固定資料から開始する。作成・改訂・編集を伴わない最終点検には `python3 -B -m runner.p3_skill <P3b制御ディレクトリ> <操作>` を使う。公開予備実験への配布判定と本評価への最終受入は、対象版のSHA-256に結び付けて保存する。

P3cでは `P3c-assignments.json`、新規制御ディレクトリ、事前登録中のP3cの割付hash、および `--skill-manifest` で評価版を指定する。sliceの一括準備も同じ制御ディレクトリ・割付・skill manifestを引数に指定する。 [独立採点](../../adjudication/p3/README.md) [凍結の根拠](freeze-readiness.md)
