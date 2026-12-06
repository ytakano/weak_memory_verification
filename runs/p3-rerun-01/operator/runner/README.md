# P3-rerun-01の公開試行運用

永続予約は `runs/p3-rerun-01/runs/ledger.sqlite3`、起動先は `runs/p3-rerun-01/jobs.sqlite3` に置く。`binding.json` は新規事前登録、公開配布台帳、元割付順、改訂03を同じ運営世代に結び付ける。P3a・P3cは同じworkerロックを共有する。割付順で処理し、起動は一度に1件とする。

## 起動と回収

`hx90` のリポジトリ直下で実行する。段階変数には `P3a` または `P3c` を指定する。P3cの起動には新P3aの独立受入とP3b v1の独立承認済み公開試行向けreleaseが必要。解析割付は、指定された準備の終端と独立受入を照合する。準備資産が不受入または欠損の場合は、その状態と親run IDを記録して解析する。

```sh
wmv_rerun_stage=P3a
python3 -B -m runner.p3_rerun runs/p3-rerun-01 init --stage "$wmv_rerun_stage"
python3 -B -m runner.p3_rerun runs/p3-rerun-01 collect --stage "$wmv_rerun_stage"

python3 -B -m runner.p3_rerun_host run -- \
  python3 -B -m runner.p3_rerun runs/p3-rerun-01 preflight --stage "$wmv_rerun_stage"
python3 -B -m runner.p3_rerun_host run -- \
  python3 -B -m runner.p3_rerun runs/p3-rerun-01 reconcile --stage "$wmv_rerun_stage"
```

`init` と `collect` はモデルを起動せず、予約と既存ジョブを照合する。`reconcile` は指定Proワークスペースと該当公式枠を照会する。全枠の残量が20%以上なら次の1件を起動先に登録する。`work` は同じ試行のApp Serverでも `turn/start` の直前に照会する。照会不能や枠不足の場合は `collect` で既に受理されたrunを照合する。

`A0` のworkerは委譲されたuser scopeで実行する。

```sh
python3 -B -m runner.p3_rerun_host run -- \
  systemd-run --user --scope --quiet --unit="wmv-p2-p3-rerun-$$" -p Delegate=yes \
  python3 -B -m runner.p3_rerun runs/p3-rerun-01 work --stage "$wmv_rerun_stage"
```

`A1`〜`A3` では、管理者が `hx90` の通常runnerユーザーの端末で `bash environment/p2-isolation/prepare_p3_slice.sh <preparation|analysis> <予約UUID>` を実行して専用system sliceとscope権限を準備する。成功はsliceの `ActiveState=active`、`ControlGroup=/wmvp2<ハイフンなしUUID>.slice`、実効 `memory.max=17179869184` または `8589934592`、`memory.swap.max=0` と登録UIDで確認する。公開fixtureで検証した固定P0ツール置き場を用いる。

```sh
WMV_P2_USE_SCOPE_HELPER=1 python3 -B -m runner.p3_rerun_host run -- \
  python3 -B -m runner.p3_rerun runs/p3-rerun-01 work --stage "$wmv_rerun_stage" --tool-root "$wmv_rerun_tool_root"
python3 -B -m runner.p3_rerun runs/p3-rerun-01 collect --stage "$wmv_rerun_stage"
```

App Serverは試行専用の空の制御ディレクトリと専用ホームで起動する。Landlockは評価領域とほかのrun領域の読み取りを拒否する。モデルが扱う入力と検証器操作は当該割付のbrokerが公開する。通常終了後は同じディレクトリに入力・提出とSHA-256、提出の撤回履歴、生の使用量通知と終端通知、資源記録を保存する。確定トークン総量を示す公式の根拠が得られなければ、最終観測量と欠損理由を記録する。

## 中断からの回収

起動先が照会不能のときは新規起動を保留する。`turn-request.json` は送信前に永続化する。マーカーがなく、workerと試行cgroupの稼働が終了していれば、同じ予約UUIDの受理済みジョブとして復帰できる。マーカーがあるrunは既存プロセスを監視するか、終了後に保存済みの記録を回収する。送信済みか未確定のターンを同じUUIDで再送しない。

運営停止を依頼されたrunの運営者は、当該実runのディレクトリに `operator-stop.json` をアトミックに発行する。フィールドは `generation`、`run_id`、`requested_at_utc`、`reason`。workerはこの要求を読み `OPERATOR_STOP` として回収する。§14.4の独立判定がある場合は `retry --stage <段階> --approval <判定JSON>` で元runを残し、新しいUUIDを1件予約する。判定には世代、段階、割付、run ID、原本記録と基盤障害証拠のSHA-256、判定理由を含める。

## 検証

公式サービスを呼ばない合成通知の検証は `python3 -B -m unittest runner.test_p3_rerun -v` で再実行できる。公開fixtureは運営用の六つの専用sliceとuser scopeで `python3 -B -m unittest discover -s environment/p2-isolation -p test_p3_rerun_verifiers.py -v` を実行する。`WMV_P3_RERUN_FIXTURE_IDS` に準備A1〜A3、解析A1〜A3の順でUUIDを指定し、`WMV_P2_TOOL_TEST_ROOT` と `WMV_P3_RERUN_FIXTURE_EVIDENCE` に固定ツール置き場と記録先を指定する。合成試験と公開fixtureはP3の割付や成績の集計対象外。
