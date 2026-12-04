# P2の入力隔離とメモリ上限のローカル試験

[計画 §8.3](../../plan.md#83-runnerによるセッションの起動と隔離) と [§10.2](../../plan.md#102-試行ごとのトークンと実行資源の上限) のうち、公開入力の物理隔離とcgroup v2の停止証跡を、固定イメージのローカルDockerで確認した。試行レコードは [evidence.json](evidence.json) に保存した。

| 試験 | 観測 |
|---|---|
| S0 | `/input` には公開の `litmus.c` と説明資料だけがあり、`/input/SKILL.md` の直接読み取りは `ENOENT`。A0の明示的なskill読込操作も未登録 |
| S1 | `read_skill` で読み取った134バイトは原本のSHA-256と一致。読込時刻をUTCで記録 |
| A0の操作 | 公開入力の一覧、閲覧、コードと固定資料の文字列検索、静的解析メモの出力に成功。shell、compile、verify、許可一覧外の絶対パスと親ディレクトリ指定は拒否 |
| コンテナの権限 | UID/GID 1000、実効capability 0、`NoNewPrivs=1`、ネットワークインターフェースは `lo` のみ。ルートと入力のマウントは読み取り専用で、公開ソースを書き込み用に開くと `EROFS` |
| 模擬canary | 自分の作業領域のcanaryを読み取れた。同時に起動した他runと模擬評価側のcanaryは、ホストの実パスとコンテナ内の想定マウント先の両方で `ENOENT` |
| 通常終了 | S0、S1とも同じ公開入力のSHA-256を記録し、終了後に静的解析メモを回収。OOM killは0件 |
| OOM | `memory.max=67108864`、`memory.swap.max=0`。`memory.peak=67108864`、`memory.events` の `oom` と `oom_kill` が各1増加し、割付を行った子プロセスはSIGKILLで終了。コンテナ終了後に停止直前の提出物を回収 |

S1の試験用 [SKILL.md](fixtures/SKILL.md) にはfixture識別子だけを置いた。SHA-256は `3af2cfb6655a2e73b6e6e8ece46dbc9f630578e41dc0217f9f219c754c3e7b9f`。公開説明資料には [P0確認セットのREADME](../../benchmark/public/memory-model/README.md) のコピーを使った。公開入力を試行別にコピーし、S1のコピーにだけ試験用SKILLを加えた。ホストrunnerは一時領域に作った模擬canaryのSHA-256を記録し、他runと評価側のディレクトリは当該コンテナにマウントしなかった。

[A0の処理](a0.py) は操作名とファイル名の許可一覧を使い、メモの出力先を `/work/analysis.md` に固定する。[試験プロセス](probe.py) はモデルを介さず、その操作と同じ非root環境でのファイル読み取りを試す。実セッションへ接続する際は、この操作集合を実際に登録したツールと照合し、汎用shell、コマンド実行、任意ファイル操作の拒否をそのセッションで再試験する。定額プランでの起動、実セッションのツール公開、モデルへのskill読込、モデル使用量、トークン・時間上限、再開の検証はこの試験の範囲外。記録の `provider_token_usage` と `token_usage` は未取得を示す `null`。同梱の試行はP2のrunner fixtureとして記録し、予備実験の試行数や成績から除く。

メモリの証跡は、新しい試行cgroupの外にいるホストrunnerが処理前と処理終了後に取得した。OOM試行では、親と子が同じ試行cgroupにいることを割付の直前に確認した。子の終了後は監視用のPID 1を残してカウンタを取得し、PID 1の正常終了後に提出物を読み取った。したがって、OOM試行の子の終了値は `-9`、監視用コンテナの終了値は `0`。64 MiBはOOMを再現するためのfixture上限。取得したピークは試行cgroup全体で、呼び出し別の子cgroup計測は未実施。

## 再実行

ローカルDockerソケットにアクセスできる非root利用者、Python 3.11以降、cgroup v2と `memory.peak` を使えるLinuxホストが必要。検証環境はLinux 6.8、Docker 27.4.0、systemd cgroup driver。使用した `python:3-alpine` のイメージIDは [実行スクリプト](smoke.py) と証跡に固定した。イメージは事前に同じIDでローカルに用意する。スクリプトは空のDockerクライアント設定を使い、イメージのpullを無効にして実行する。

リポジトリのルートで以下を実行する。

```bash
p2_output=$(mktemp -d /tmp/p2-isolation-replay.XXXXXXXX)
python3 -B environment/p2-isolation/smoke.py "$p2_output/evidence.json"
(cd environment/p2-isolation && sha256sum -c SHA256SUMS)
```

再実行時の比較対象は入力SHA、操作結果、cgroupの実効上限、OOM根拠、提出物の回収状態。run ID、時刻、コンテナID、メモリのピークやイベント回数の一部は実行ごとに変動する。
