# P2の公開入力・操作権限・停止の再試験

公開ケース `P1-2G5Y` を [P2の配布リスト](../../protocol/p2/distribution.json) から試行別に用意し、固定Dockerイメージで読み取り専用にマウントした。入力操作は [InputBroker](trial.py) が配布リスト上のバイト数とSHA-256を照合してから公開する。ファイルと各親ディレクトリをシンボリックリンクを辿らずに開く。ブローカの操作テスト、実際の読み取り専用マウント・名前空間の試験、検証方法の固定版テストはすべてP2として記録した。予備実験と本評価の集計対象外。

| 確認内容 | ローカルの観測 |
|---|---|
| 配布、S0とS1 | `p2-staged-46wrtew_-s0` と `p2-staged-46wrtew_-s1` の共通入力のSHA-256が一致。S0はパスの直接読み取りが `ENOENT` で、`read_skill` も未公開。S1は `read_skill` で134バイトを取得し、期待・実測SHA-256とUTC時刻を記録した。内容の推定34トークンはUTF-8バイト数÷4の切上げ。提供側のトークン計測値は `null` |
| A0と試行隔離 | 入力の一覧、読取、文字列検索を公開。シェル、コンパイル、検証、任意ファイル読取・書込みを拒否。自runのcanaryの読み取りに成功し、評価側・別runの合成canary、その別名、評価側へのシンボリックリンクと合成Git履歴の読み取りを拒否。入力書込みは `EACCES`、`statvfs` とDocker設定でread-onlyを確認。ネットワークはDocker `none` でIFは `lo`。runnerが用意したホスト上の合成TCPエンドポイントへの接続は `ECONNREFUSED` |
| 時間とTool CPUの停止 | `p2-staged-46wrtew_-time` は0.25秒の上限で0.2527秒に、`p2-staged-46wrtew_-cpu` は20万µsの上限で213,994µsに外部runnerが停止要求。子と孫のcgroup加入を確認し、二者のSIGKILLと `wait4` のPID別CPU・最大RSSを収録した。CPU停止判定の範囲は試行cgroup内の負荷と試験用監視プロセス |
| 終了後の回収 | 各試行で提出3件、撤回2件を永続化。コンテナ終了後に履歴のSHA-256と最後の有効な提出を回収。停止した処理の終了後、試行の監視プロセスが終了する前に外側runnerがcgroupの時点値を取得 |
| cgroup v2 OOM | 固定版の再試験 `p2-isolation-zjeobrbt-oom` で実効 `memory.max` と `memory.peak` がともに67,108,864 bytes。`memory.swap.max=0`。割付を行った子をSIGKILLし、`memory.events` の `oom`、`oom_kill` が各1増加。コンテナ終了後に提出物を収録 |

試行別の状態、resource counters、提出履歴と入力SHA-256は [公開配布と停止の証跡](staged-evidence.json) と [従来fixtureの再走証跡](oom-replay.json) に保存した。`wait4` の最大RSSはPID別の観測値。同一の試行cgroup配下での呼び出し別ピーク、生のトークン使用量、実セッションに公開した操作の照合には統合runner側の証跡が必要。

## 固定検証器の照合

リポジトリルートで [P0の固定チェックサム](../p0-tools/SHA256SUMS) の227件が一致した。[P0の結果と経路](../p0-tools/README.md) に従い、公開小テストの重要な境界を再実行した。

| 手法 | 照合した公開経路 |
|---|---|
| A1 | 固定 Loom、MM03。`max_threads=5` と `max_branches=1000`。基準の `checkpoint_interval=20000` で99 iterationsの完了行。`max_permutations=2` と間隔1で完了行が出る前に終了。いずれも終了値0。[基準](../p0-tools/evidence/loom/MM03.log)・[打切り](../p0-tools/evidence/loom/MM03-cap.log) |
| A2 | 固定 Miri-GenMCは公開RustのMM02をSC設定で3実行まで探索して完了。GenMCは `--rc11 --disable-mm-detector --disable-spin-assume` で公開CのMM02をLLVMへ変換し、違反に到達して終了値42。GenMCの実験的Rust経路の変換エラーはP0に保存済み。[Rust SC対照](../p0-tools/evidence/miri/MM02-sc.log)・[C](../p0-tools/evidence/genmc-c/MM02.log)・[実験的Rust経路](../p0-tools/evidence/genmc-rust/MM02.log) |
| A3 | 固定clangのC→LLVM IR、Dat3Mの `rc11.cat`、`target=c11`、Z3、`method=eager`。MM91は要求bound 1で実効2と `UNKNOWN`、要求4で実効4と `PASS`。直接Rust経路のエラーはP0に保存済み。[要求1](../p0-tools/evidence/dartagnan/MM91-bound1.log)・[要求4](../p0-tools/evidence/dartagnan/MM91-bound4.log)・[直接Rust経路](../p0-tools/evidence/dartagnan/MM02-rust.log) |

[検証器再走証跡](p0-recheck-evidence.json) は固定コマンドを用いたホスト上の公開診断。コマンドごとのGNU time、使用した実行ファイル・CAT・ソルバーのSHA-256、変換後IRのSHA-256、実効bound CSVを含む。ツール入力は公開P0確認セットから選択した。

## 手法ごとの検証操作ブローカ

[検証操作ブローカ](verifiers.py) は公開配布用ブローカに次の固定診断を加える。各診断の引数は空。引数付き呼び出し、他手法の操作、任意ファイルの読み書き、汎用シェル、任意コンパイルを手法別の統合試験で拒否した。

| 手法 | 固定診断の操作 | 入力と設定 |
|---|---|---|
| A0 | 検証器操作は公開なし | `list_inputs`、`read_input`、`search_input` とS1用 `read_skill` |
| A1 | `verify_loom` | 公開Rust MM03を固定版と設定でビルド済みのP0 Loomバイナリ。99 iterationsの完了行を照合 |
| A2 | `verify_miri_genmc`、`verify_genmc_c` | P2配布の公開Rust MM02（SC対照）または公開C MM02（RC11）。Rustの完了行とC/LLVMの反例・終了値42を照合 |
| A3 | `verify_dartagnan` | P2配布の公開C MM91をclang 18でLLVM IRへ変換。固定 `rc11.cat`、`target=c11`、Z3、要求bound 1と4を順に実行し実効bound CSVを回収 |

呼び出しごとに固定Ubuntu 24.04イメージの別コンテナを起動し、ネットワークは `none`、非root、capabilityなし、`no-new-privileges`、読み取り専用ルートとした。必要な固定バイナリ、依存ライブラリ、設定、SHA-256が一致する公開診断入力1ファイルだけを読み取り専用で渡す。IR、bound CSV、ログは専用書き込み領域で回収する。A1は固定バイナリ内に診断入力が含まれる。各操作の実効メモリ上限、swap上限、停止情報、CPU、呼び出し専用cgroupのピークは [ブローカの統合試験証跡](verifier-evidence.json) に保存した。この証跡のcgroupの範囲は各検証器の呼び出しプロセスとその子孫および監視用シェル。サービス接続するCodex CLIと合わせた単一の試行cgroupは今後の確認項目。

## 再現手順

リポジトリルートを作業ディレクトリとする。Docker試験には非rootのDockerユーザー、ローカルに固定済みのPythonイメージ、cgroup v2が必要。イメージをpullせず、試験用コンテナだけを起動・停止する。検証器の配置方法は [P0の構築と再実行](../p0-tools/README.md#構築と再実行) を参照。

```bash
p2_output=$(mktemp -d /tmp/p2-isolation-replay.XXXXXXXX)
python3 -B -m unittest discover -s environment/p2-isolation -p test_trial.py -v
python3 -B environment/p2-isolation/trial_smoke.py "$p2_output/staged.json"
python3 -B environment/p2-isolation/smoke.py "$p2_output/oom.json"
sha256sum -c environment/p0-tools/SHA256SUMS --quiet
python3 -B environment/p2-isolation/p0_recheck.py /tmp/weak-memory-p0-tools.KU9CQUIn "$p2_output/p0.json"
python3 -B environment/p2-isolation/verifier_smoke.py /tmp/weak-memory-p0-tools.KU9CQUIn "$p2_output/verifiers.json"
sha256sum -c environment/p2-isolation/staged-SHA256SUMS
```
