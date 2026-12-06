# P3-rerun-01の実施

公開試行は `hx90` の通常runnerユーザーで起動する。元の割付IDと順序を引き継ぎ、新UUIDを永続予約する。準備16 GiB、解析8 GiB、swap 0で、トークン・経過時間・Tool CPU秒を観測する。 [事前登録](preregistration.json) [配布照合](../../../runs/p3-rerun-01/operator/distribution/verification.json)

## 実行前

指定Proアカウントを目視確認した運用者が `python3 -B -m runner.p3_rerun_host confirm-workspace` を実行する。照合後、実行コマンドは `runner.p3_rerun_host run` を通す。App Serverでアカウントと公式利用枠を照会する。

`init --stage P3a` を一度使い、`collect --stage P3c` でP3c分も予約できる。管理権限がある運用者は、通常runnerユーザーで `bash environment/p2-isolation/prepare_p3_rerun_fixture_slices.sh` と `bash environment/p2-isolation/prepare_p3_rerun_batch.sh P3a P3c` を実行する。slice、実効上限、予約UUIDと実行UIDの照合は各スクリプトが行う。試行前に固定検証器の公開fixtureと合成通知試験を通す。 [ランナー証跡](../../../runs/p3-rerun-01/operator/runner/) [P3b隔離fixture](../../../runs/p3-rerun-01/operator/host/p3b-isolation.json)

## 公開試行の1件処理

```sh
python3 -B -m runner.p3_rerun_host run -- \
  python3 -B -m runner.p3_rerun runs/p3-rerun-01 reconcile --stage P3a
WMV_P2_USE_SCOPE_HELPER=1 python3 -B -m runner.p3_rerun_host run -- \
  systemd-run --user --scope --quiet --unit="wmv-p2-p3-rerun-$$" -p Delegate=yes \
  python3 -B -m runner.p3_rerun runs/p3-rerun-01 work --stage P3a \
  --tool-root /tmp/weak-memory-p0-tools.KU9CQUIn
python3 -B -m runner.p3_rerun runs/p3-rerun-01 collect --stage P3a
```

`reconcile` は公式の全該当枠が20%以上の場合に1件を受理する。`work` は実起動直前に再照会する。保留時も `collect` で起動先と原本を回収できる。中断後は同じ制御ディレクトリで `collect` を先に実行する。終端後の再実行は独立採点側の§14.4の承認を `retry --approval` に渡し、新規UUIDで記録する。検証器付きの再実行UUIDは同じslice準備手順を用いる。 [採点・受入](../../../adjudication/p3-rerun-01/README.md)

## Skillと凍結

P3aの独立受入と公開観察の発行後、親が固定Proワークスペースと委譲user scopeを使い、`python3 -B -m runner.p3_rerun_skill run draft` と `run review` をこの順に実行する。作成セッションへの配布は新P3aの採用済み公開観察と固定資料に限る。レビューセッションの追加配布は新候補の原本バイトとする。各セッションで専用の空の作業ディレクトリ、分離した認証プロファイル、Landlockによるファイルアクセス制限を使う。

独立担当が候補SHA-256と点検結果を確定したら `python3 -B -m runner.p3_rerun_skill publish v1` でP3c配布版を発行し、公開試行の `--stage` を `P3c` に切り替える。P3c終了後は必要に応じて `run revision`、`run revision-review`、独立点検を行い、`publish v1 --main` または `publish v2 --main` で採用版を固定する。本評価manifestは独立照合後に発行し、P4は別工程として扱う。 [独立照合](../../../adjudication/p3-rerun-01/README.md)

## X13の公開資格検証

`hx90` で `python3 -B -m analysis.p3_rerun_x13` を実行する。登録した公開合成FIFOを、既存のA1解析用fixture sliceと固定Loomで `CONSUMERS=2` と `CONSUMERS=3` の順に検査する。実行済みの記録を再利用する場合は、モデル・実効人数・実行結果のSHA-256を照合する。 [X13追加登録](x13-qualification.json)

独立担当が両実行の証拠を確認し、X13の凍結判断から `qualification_evidence` でその判定を参照する。元の公開予備実験に基づく手法順位と、基準EA122および3変更の独立適用確認を併用する。 [凍結の独立照合](../../../adjudication/p3-rerun-01/README.md#本評価の再凍結)
