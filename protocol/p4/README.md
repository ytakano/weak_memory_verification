# P4 評価Aの初回準備

この文書は失効した旧P4の運用記録。次回のP4は再試行したP3の受入と新しい凍結を起点とする。 [再試行の決定](../p3/rerun-01.md)

対象は凍結manifestの評価A・E0の160割付。配布の照合と予約は `runs/p4/` の運用台帳で行い、runごとの証跡は `runs/p4/runs/<UUID>/` に保存する。全件の独立受入結果と後続参照を `adjudication/p4/` に保存する。 [凍結manifest](../../adjudication/p3/P3c-frozen-manifest.json) [停止条件改訂03](../p3/main-stopping-amendment-03.json)

## 起動前の確認

`hx90` のリポジトリ直下で実行する。`init` は実行根拠と凍結SHA-256を運用台帳に結び付け、`collect` は予約と既存ジョブを照合する。

```zsh
python3 -B -m runner.p4_run runs/p4 init
python3 -B -m runner.p4_run runs/p4 collect
source environment/set_p2_workspace.zsh
python3 -B -m runner.p4_run runs/p4 preflight
python3 -B -m unittest runner.test_p4_inputs runner.test_p4_launch runner.test_p4_run analysis.test_p4_acceptance -v
```

公開fixture用の3 sliceとA1〜A3の予約済みrun用sliceは、管理者が通常runnerユーザーのシェルで準備する。スクリプトが各sliceの実効メモリ16 GiB、swap 0、run UUIDとUIDの認可を照合する。

```bash
bash environment/p2-isolation/prepare_p4_slices.sh
```

固定検証器の経路、試行cgroupへの所属、CPUとメモリを公開fixtureで確認する。

```zsh
WMV_P2_TOOL_TEST_ROOT=/tmp/weak-memory-p0-tools.KU9CQUIn \
WMV_P4_FIXTURE_SLICE_IDS=d7970397-fec6-4b9f-8768-6cb82b62b28a,5477a980-f1c3-4c08-b62c-b2e1531e672e,070c91b7-7381-4d28-a61f-0d1434b2dc9a \
WMV_P4_FIXTURE_EVIDENCE=runs/p4/operator/runner/public-fixture.json \
  python3 -B -m unittest discover -s environment/p2-isolation -p test_p4_verifiers.py -v
```

## 実試行と独立受入

指定Proワークスペースを設定した同じシェルで1件ずつ進める。`reconcile` は公式枠を確認して次の1件を永続起動先へ登録し、`work` は当該runのApp Serverでも正式な残枠を照会してからモデルターンを開始する。保留中は `collect` で既存runを照合し、公式枠が回復した後に `reconcile` から再開する。

```zsh
python3 -B -m runner.p4_run runs/p4 reconcile
WMV_P2_USE_SCOPE_HELPER=1 systemd-run --user --scope --quiet --unit="wmv-p2-p4-$$" -p Delegate=yes \
  python3 -B -m runner.p4_run runs/p4 work --tool-root /tmp/weak-memory-p0-tools.KU9CQUIn
python3 -B -m runner.p4_run runs/p4 collect
```

独立受入担当は `python3 -B -m analysis.p4_acceptance inspect <UUID>` で準備資産と終端を照合し、固定基準に沿った判定を `python3 -B -m analysis.p4_acceptance record <UUID> <判定JSON>` で保存する。全160件の終了と独立受入がそろった後に `python3 -B -m analysis.p4_acceptance handoff` でP5向けの対応を発行する。

§14.4の再実行に該当する場合は、元runの終了記録のSHA-256、障害が解釈可能な実行を妨げた根拠、有効提出がないことを承認JSONに記録し、`python3 -B -m runner.p4_run runs/p4 retry --approval <承認JSON>` で再予約する。元runと承認は台帳に残り、新しいUUIDが主記録に結び付く。
