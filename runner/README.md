# P2 ローカル復旧試験

[P2の統合試験・再現・受入記録](../protocol/p2/README.md)に、実Codex App Server、入力配布と検証器、ローカルの復旧証跡をまとめた。実試行への入口は `python3 -B -m runner.p2_run`。以下は既存の模擬復旧試験の手順。

[実験計画](../plan.md) §15.1 の割付予約・起動受理・再開照合を、独立したSQLiteデータベースとローカル模擬ジョブで確認した。run IDは最初の予約時に割付IDと同じトランザクションで保存する。起動先はrun IDを主キーとして要求を受理し、同じIDへの再送には既存ジョブの状態を返す。台帳を凍結manifestのSHA-256と起動先の識別子にひも付けることで、再開時の別manifest・別起動先への差替えを拒否する。

`reconcile` は指定段階の全割付をたどり、非終了runを作成権限のない状態照会で照合する。起動先が受理済みなら、残枠の状況にかかわらず最新状態または終了記録を台帳に保存する。起動先が未受理を確認し、割付が新規起動可能なときに、保存済みのrun IDで起動を要求する。状態照会の失敗と受理応答が不明な場合は、次回の状態照会に持ち越す。`quota_observations` は残枠による新規起動の可否、観測時刻、指定があれば更新予定時刻を保存する。

終了記録はusage、停止理由、最後に保存した提出物のパスを含む。E0では終了記録のファイル別SHA-256と保存済みファイルを照合し、欠落・不一致を元のrunに記録する。照合結果と提出物を採点待ちとして保持する。元のrunの終了記録は再開によって上書きされない。

## 再現

Linux、Python 3.11以上、標準ライブラリで、リポジトリ直下から実行する。テストはすべて `/tmp/weak-memory-p2-*` の専用ディレクトリに模擬データを生成する。

```sh
python3 -B -m unittest runner.test_recovery -v
sha256sum -c runner/SHA256SUMS
```

| 試験 | 起動先と台帳で確認した結果 |
|---|---|
| 予約確定直後・起動要求前にrunnerを `SIGKILL` | 残枠不足と残枠不明の両方で起動件数0。枠回復後、予約済みIDで受理と実行が各1回。 |
| 起動受理直後・台帳更新前にrunnerを `SIGKILL` | 残枠不足で再開し、実行中ジョブを監視して停止理由・部分usage・提出物を回収。未受理の割付は待機し、枠回復後に同一IDで受理。起動先の2件の実行回数は各1回。 |
| 状態照会のみ失敗する起動先 | 残枠があっても新規受理0件。起動済みrunでは最後に確認した状態を維持。照会復旧後に予約済みIDで処理を継続。 |
| 二つのrunnerが同一IDを同時要求 | 二つのプロセスが未受理を照会してから要求し、起動先の受理・実行は各1回。 |
| E0終了記録確定後・資産確認前にrunnerを `SIGKILL` | 同じSHA-256の資産を確認して採点待ちに移行。資産の改変と欠落もそれぞれ記録。 |
| 凍結割付または起動先を差替え | 台帳が照合先との不一致を検出し、起動要求を保留。 |

CLIでも同じ台帳を操作できる。`init` は模擬起動先を一度作成する。`reconcile` の引数にはmanifestのパス、段階、模擬残枠を渡す。出力はrun IDと台帳状態を含むJSON配列。`work` にはそこに記録されたrun IDを渡す。運用例は次のとおり。

```sh
p2_demo=$(mktemp -d /tmp/weak-memory-p2-demo.XXXXXX)
printf '%s\n' '{"assignments":[{"assignment_id":"mock-E0-1","stage":"E0"}]}' > "$p2_demo/manifest.json"
python3 -B -m runner.mock_backend "$p2_demo" init
mock_run_id=$(python3 -B -m runner.mock_backend "$p2_demo" reconcile "$p2_demo/manifest.json" E0 --quota available |
  python3 -c 'import json, sys; print(json.load(sys.stdin)[0]["run_id"])')
python3 -B -m runner.mock_backend "$p2_demo" work "$mock_run_id"
python3 -B -m runner.mock_backend "$p2_demo" reconcile "$p2_demo/manifest.json" E0 --quota insufficient
```

台帳は `runs/ledger.sqlite3`、起動先の受理・実行記録は `mock-jobs.sqlite3`、保存した成果物は `runs/<run ID>/assets/` に生成される。

## 実処理への接続

`recovery.py` の `Backend` が起動先との境界。実処理に接続する際には、runner停止と独立して動くジョブ管理機構が同じrun IDの受理・実行を一度に制限し、終了結果と資産一覧を永続化する。`lookup` は確認できた未受理を `None`、照会不明を `BackendError` で返す。模擬workerは受理済みジョブの実行を一度だけ取得する。worker自体の強制停止からの再開は実処理のジョブ管理機構が担当する。

模擬残枠と模擬usageを用い、Codexの起動は0件。実アカウントの残枠観測、実行権限・入力隔離、トークン・時間・資源上限での停止と使用量回収、SKILL.mdの読込確認、E1・E2への資産配布と再実行ポリシーは、この実装より後に実ジョブ側へ接続する。独立採点とP2全体の完了判定は、この試験結果を受け取る側で行う。
