# restart-02 テストの環境と運用

計画 2.1 §5（未見対象のテスト）を `restart-02` で行うための環境と運用を定める。SKILL の設計の決定は `skill-design-decisions.md`（D-01〜D-18）、採点は `adjudication/restart-02/test-rubric.md` にある。 [計画2.1 §5](../../plan-v2.1.md#5-未見対象のテスト) [SKILL の設計の決定](skill-design-decisions.md) [テストの採点基準](../../adjudication/restart-02/test-rubric.md)

この文書の時点（2026-12-14）では、環境と文書の整備までを終えている。ケースと試行数は決まった（14ケース×2条件＝28試行、反復なし）。弱化版のソースは作成中で、変更なし版の配布物、契約の点検、事前登録、試行の起動は未着手である。

## 1. 2026-12-14 のユーザー決定

| 項目 | 決定 |
|---|---|
| 条件 | 2条件だけで行う。計画 2.1 §5 の「結果2・各手法を固定」は行わない（ユーザーの文言：「手法固定のテストは不要」）。2条件は「スキルと資料あり」と「スキルも資料もなし」とする（下の行） |
| 2条件目の配布物 | スキルも資料も配らない。訓練の8手法の資料も、共通の資料（`environment.md`、使い方の補足）も配らない。配るのは契約、ソース、提出スキーマと操作の説明だけ。計画 2.1 §5 の「主比較では一般のツール資料をそろえる」からの逸脱である |
| ケースと試行数 | 変更なし版8件と弱化版6件の14ケース×2条件＝28試行。反復しない（ユーザーの文言：「テストケースは弱化版含めた14件+スキルもドキュメントも配布しない14件の、合計28件。反復はしない」） |
| 弱化版のソース | fable のサブエージェントが作る（ユーザーの指示）。対応は別の担当が独立に確かめる |
| OS03 の弱化版 | 含める（ユーザー決定）。独立確認は「外す」を推した。反例が、クライアントの書込みが公開関数の呼出し境界をまたいで並べ替えられることに依り、訓練で OS02・OS04 を外したのと同じ構造だからである。含めるため、両版に共通の契約に「クライアントとライブラリを1単位として最適化してよい」ことと、対応するクライアント側の操作を書く。この記述が手がかりになりうること、書換えの前後で x86 の機械語が同じこと（コンパイラが実際に並べ替えるわけではない弱化であること）を報告に書く |
| 長い検証 | 検証の呼出しは最長60分で「実行中」を返して戻る。エージェントは `wait_verification` で待ち続ける。取消しの操作は設けない |
| 試行全体の上限 | 1週間。事前登録し、エージェントには伝えない。理由はトークンの利用枠の待ちで試行が長くなるため（ユーザーの文言：「試行全体での制限は1週間。トークンリミットがあるので、時間がかかる」） |
| 試行中に利用枠に達した場合 | 試行を止めずに一時停止し、利用枠の回復後に同じ会話を再開する。実行中の検証は止めない |
| 一時停止と1週間の時計 | 一時停止の間は1週間の時計を止める（ユーザー決定）。週の枠での停止は最長で約7日続き、時計を止めないと待ちの間に上限に達しうるため。一時停止の間に止めるのは運用者の停止と OOM だけ |
| CLI の版 | 2.1.346 を両条件に固定する。訓練で固定した 2.1.339 は、自動更新でホストから削除されていた（2026-12-13）。計画 2.1 §0 の「CLI の版をトレーニングとテストで共通にする」からの逸脱として記録する |
| ケースの作り方、反復数 | 保留。ユーザーへの説明の後に決める |

## 2. 条件と配布物

| 条件 | 配布物 | 操作 |
|---|---|---|
| スキルと資料あり（`skill`） | ケースの配布物、提出スキーマ、8手法の資料、共通の資料、`skill/SKILL.md` | 共通の操作と `read_skill` |
| スキルも資料もなし（`no_skill_no_docs`） | ケースの配布物と提出スキーマだけ | 共通の操作 |

- ケースの配布物は `contract.md` と `source/`。提出スキーマは `submission-schema.json`（v2）。
- 8手法の資料は訓練の配布資料と同じ。共通の資料は `docs/environment.md` と `docs/<手法>/usage-notes.md`。
- 共通の資料の原本は `environment/restart-02/test-docs/`。
  - `environment.md`：操作の一覧、検証の戻り方、メモリ上限、提出と再提出。
  - `usage-notes.md`：手法ごとの使い方の事実（D-03）。観察カード §1 と観察資料 X-06 から、起動の形、終了値と結論の対応、受理される構文、出力の読み方だけを抜いた。対象名、件数、秒数は入れていない。Iris の事実（D-02）も含む。
  - 試行全体の時間上限は書いていない。
- プロンプトは中立 ID だけを入れ、対象名を入れない。2条件の差は2か所：スキルありの最初の1文（`read_skill` で読んで全体に適用する）と、読むファイルの文（資料ありは `docs/environment.md` と `docs/` の資料を挙げ、資料なしは `contract.md`、`source/`、`submission-schema.json` だけを挙げる）。
- このため、比較が測るのは SKILL 単体の効果ではなく、SKILL と資料を合わせた効果である。資料なしの条件は、メモリ上限の値、手法ごとの使い方の事実（終了値の読み方など）を知らないので、OOM の件数やツールの出力の読み違いの差には、資料の有無が混ざる。D-03（使い方は共通の資料に置く）と D-14（出し直せることは共通の説明に書く）は両条件に資料を配る前提だった。D-14 の事実は操作の説明（`submit`）にもあるので、両条件に届く。
- 資料なしの条件は、メモリ上限の値（8 GiB）や検証の戻り方を、操作の説明（60分で `running` を返すこと、`wait_verification`、同時に1つ）からしか知らない。
- SKILL は `skills/evaluated/restart-02/v1/weak-memory-method-selection/SKILL.md`。受入は別担当が行い、記録は `skills/evaluated/restart-02/v1/accepted_for_test.json` と `skill_evidence/restart-02/v1/procedures.json`。凍結はケースと登録が決まった後に行う。

## 3. 操作

両条件で次の操作を出す。操作の定義の SHA-256 は、`read_skill` を除けば2条件で一致する（`runner/test_restart_02_test.py` で確かめる）。操作の説明は資料を参照しない。

| 種類 | 操作 |
|---|---|
| 入力の読取り | `list_inputs`、`read_input`、`search_input`、`read_input_lines` |
| 作業領域 | `list_work`、`read_work`、`read_evidence`、`write_work`、`patch_work` |
| ビルド補助 | `compile_c` |
| 検証（8手法） | `verify_loom`、`verify_miri_genmc`、`verify_genmc_c`、`verify_dartagnan`、`verify_herd7`、`verify_rocq_iris`、`verify_spin`、`verify_z3_direct` |
| 待機 | `wait_verification(run, note)` |
| 提出 | `submit`、`retract` |
| スキルありだけ | `read_skill` |

- 検証の操作は、訓練の手法ごとのブローカーをそのまま合成して出す。引数と説明は訓練と同じで、「指定された手法を実行する」の文だけを「<手法名> を実行する」に置き換え、戻り方の説明を足した。
- `submit` の説明に、後の有効な提出が前の提出を置き換えること、`retract` で提出がなくなることを書いた（D-14）。

## 4. 検証の戻り方（D-05、D-06）

- 検証の呼出しは、検証をバックグラウンドで起動し、最長60分待つ。
  - 終われば、訓練と同じ結果（終了値、ログの末尾、成果物の一覧 `artifacts`、所要秒、ピークメモリ）を `status: completed` と起動 ID（`v0001` など）とともに返す。成果物は `tools/<実行ごとの ID>/` にあり、`artifacts` がそのパスを示す。
  - 終わらなければ、`status: running`、起動 ID、経過秒、試行のメモリの最新値を返す。
- `wait_verification(run, note)` は、同じ検証をさらに最長60分待つ。`note` はエージェントの経過報告で、`session-events.jsonl` の `verification_wait` に記録する。説明文は中立にし（「進み具合について任意のメモ。記録される」）、予測終了時刻を書くことは SKILL 側だけが求める。
- 検証は同時に1つまで。実行中に別の検証を呼ぶと、実行中の起動 ID と `wait_verification` を案内して拒否する。
- 他の操作（読書き、提出、ビルド補助）は、検証を待っている間も、呼出しが戻った後も使える。待つ間は操作の排他（`operation_lock`）を手放す。
- 検証1起動の60分の強制終了はない。手法ごとのブローカーとビルド補助は数値の上限を必要とするので、1年にした。試行の時計は一時停止の間は止まるが、1年には届かない。それでも達した場合は `verification_time_limit` を記録する。エージェントが読める検証記録（`tools/.../record.json`）からは、この上限の値を除いて見せる。
- 取消しの操作はない。試行が終わるとき（CLI の終了、OOM、運用者の停止、1週間）に、実行中の検証を止める。停止で打ち切った検証は `verification_running_at_stop`、終了時に残っていた検証は `verification_running_at_end` に残る。
- 60秒ごとの MCP 進捗通知（生存通知）は訓練と同じく続ける。

## 5. 試行の終了

| 終了理由 | 条件 |
|---|---|
| `REVIEW_COMPLETED` | エージェントが応答を終えた |
| `TRIAL_TIME_LIMIT` | 試行開始から1週間（604,800秒）。利用枠による一時停止の時間は数えない |
| `INFRASTRUCTURE_ERROR`（`usage_limit_check_unknown`） | 一時停止の間、アカウントの確認が1日続けて答えなかった（ログインの期限切れなど） |
| `OOM` | 試行全体（エージェントと検証ツール）のメモリが 8 GiB に達した。スワップなし |
| `OPERATOR_STOP` | 運用者が止めた |
| そのほか | 訓練と同じ分類（安全停止、基盤エラーなど） |

どの終了でも、終了前の最終提出が採点の対象になる。

## 6. 利用枠による一時停止と再開

- CLI のストリームに利用枠の上限が出て CLI が終わったら、試行を終えずに一時停止する（`paused_for_usage_limit`）。上限とみなすのは、訓練と同じ `api_error_429` や `rate_limit` の拒否に加え、CLI 自身の文言（`Usage limit reached` など。CLI 2.1.346 の実体の文字列から採った）で終わった場合。実際の上限での CLI の振る舞いは未確認で、最初の実例で記録を確かめる。
- 実行中の検証は止めない。待っている操作の呼出しは取り下げ、取り下げたことを `operations.jsonl` に `cancelled` として残す。CLI が残したプロセスはスコープごと止める。
- 通知のリセット時刻（なければ15分後）に60秒を足した時刻まで待ち、アカウントの確認（`check_account`）で利用枠を確かめる。再開の条件は、報告されたすべての窓の状態が `allowed` であること。起動のしきい値（5時間枠 0.8、他 0.95）は再開には使わない。閉じていれば15分ごとに確かめ直す。確認が失敗したら記録して後で確かめ直す。
- 一時停止の間は1週間の時計を止める。待つ間も、OOM と運用者の停止は確かめ続ける。一時停止の合計は `usage_limit_paused_seconds` に残る。
- アカウントの確認が1日続けて答えなければ（ログインの期限切れなど）、試行を `INFRASTRUCTURE_ERROR`（契機 `usage_limit_check_unknown`）で終える。リセット時刻を示した「不足」の返答は、答えとして数える。
- 再開した区間も同じ名前のスコープ（`cli.scope`）で CLI を起動する。一時停止の前に止めたスコープを再び使えることは、実 CLI の再開の確認（10節）で確かめる。
- 既知の限界：操作の排他を待っている間に取り下げた呼出しは、`operations.jsonl` に行が残らない。`session-events.jsonl` と生のストリームには残る。
- runner 側の例外で一時停止が続けられなくなった場合も、試行を `INFRASTRUCTURE_ERROR` として終え、終端の記録を書く。
- 回復したら、同じ会話を `--resume <セッションID>` で再開し、両条件で同じ1文 `The usage limit has reset. Continue the trial.` を送る（`resumed_after_usage_limit`）。
- 再開のため、訓練の `--no-session-persistence` を外した。CLI の会話記録は、試行の原本の `cli-session/` に写す。
- 区間ごとの使用量（トークン、費用、応答数）は区間ごとに記録し、合計を試行の使用量とする（`usage_source: sum_of_segments`）。区間の数は終端記録の `segments`。再開した CLI は区間の分だけを報告することを、再開の環境確認で確かめた（10節）。
- 試行の起動前の利用枠の判定（5時間枠 0.8、他の枠 0.95）は訓練と同じ。

## 7. 提出スキーマ v2

`runner/restart_02_test_submission.py`。訓練のスキーマ（v1、`runner/restart_01_submission.py`）を写して次を変えた。訓練のスキーマは変えていない。

- `schema_version` は 2。
- `conclusion` は `holds_within_bound`、`violation_within_bound`、`contract_dependent`、`undetermined` の4値（D-10）。
- `commands[].role` は `verifier`、`build`、`support` の3値。訓練の `assigned_tool` は「割り付けられた手法」を前提にしていたため、手法を選ぶテストに合わせて置き換えた（計画の作業の外で足した変更）。

## 8. 採点と集計

- 採点基準：`adjudication/restart-02/test-rubric.md`。採点の手引き：`adjudication/restart-02/test-grader-brief.md`。照合：`python3 -B -m analysis.restart_02_test_assessment <試行UUID>`。
- 成立の受入条件（D-09、被覆の表と変異体）を `holds_acceptance`、契約に依存する結論の読みごとの判定を `by_reading` に記録する。
- `contract_dependent` の数え方（2026-12-14、計画の承認で確認）：
  - 主比較の指標（検出率、誤警報率、安全性確認率）では、「検出」にも「誤警報」にも数えない。
  - 件数と、読みごとの判定が支持された件数を、条件ごとに別に示す。
  - 契約の文言が決めていたと採点者が判断したもの（`wording_decides`）は、「支持されない `contract_dependent`」として誤りの側に別掲する。
- 採点者は試行の記録から条件を知りうる。条件は記録から写すだけで、判定の根拠にしない。
- 提出が参照するファイルは、提出の時点で `assets/submission-NNNN-files/` に写す。採点はこの写しで行う。エージェントが提出後も作業を続けるため。

## 9. 実装

訓練の登録が固定したファイルは変えていない。テスト用はすべて新しいファイルに置いた。

| ファイル | 内容 |
|---|---|
| `runner/restart_02_test_inputs.py` | 条件、配布物、共通の資料、合成のブローカー（`TestBroker`）、操作の説明、プロンプト |
| `runner/restart_02_test_launch.py` | セッション（`TestSession`）。検証の戻り方、待機、1週間の停止、利用枠での一時停止と再開、v2 の提出、固定の CLI |
| `runner/restart_02_test_submission.py` | 提出スキーマ v2 |
| `runner/restart_02_test.py` | 点検（`inspect`）と実 CLI の環境確認（`environment-check`、`resume-check`、`long-wait-check`） |
| `runner/restart_02_test_fixture.py`、`runner/claude_synthetic_test.py` | 合成のブローカーと、台本どおりに動く CLI の代役（進捗通知を読み飛ばす） |
| `runner/test_restart_02_test.py` | 単体試験 |
| `analysis/restart_02_test_assessment.py` | テストの採点の照合 |

CLI の実体は `~/.local/share/wmv/claude-2.1.346`（SHA-256 `b76dfbed1b73751a5485bb8d44ea15325854909ac82010a77143b6210c220d06`）。自動更新が消さないよう、版のフォルダの外に写した。

## 10. 確認

### 単体試験

`python3 -B -m unittest runner.test_restart_02_test`：

- 検証が終わる場合の結果と v2 の提出（`contract_dependent`）。
- 待ち時間を過ぎると `running` を返し、別の検証は拒否し、他の操作は使え、`wait_verification` で結果を受け取る。
- 1週間の停止（短い値で）で、提出が残り、実行中の検証が止まる。
- 利用枠で一時停止し、同じ会話を `--resume` と固定の1文で再開する。検証は待ちの間も続く。
- 一時停止の間は1週間の時計が止まる。利用枠の確認の失敗は後で確かめ直す。一時停止中の運用者の停止で試行が終わる。
- CLI の文言だけで上限とみなす。2回以上の一時停止でも同じ会話を再開する。
- 検証を待つ呼出しと並行して、他の呼出し（提出）に答える。
- 資料なしの条件には `docs/` が配られない。検証記録から時間の上限の値が除かれる。
- v2 のスキーマの値域と、訓練のスキーマが変わっていないこと。
- 2条件の操作と配布物。`read_skill` と資料はスキルありだけ。手法ごとの上限は1年。
- CLI が起動する前の失敗でも終端の記録を書く。確認が答えない一時停止は1日で終わる。待機の排他は、取消しが重なっても取り戻す。
- 採点の照合の規則。

訓練の試験（`runner.test_restart_02_launch`、`runner.test_restart_01_submission`、`runner.test_restart_01_tools`）は変更なしで通る。

### 実 CLI の環境確認

| 確認 | コマンド | 内容 |
|---|---|---|
| 2条件 | `python3 -B -m runner.restart_02_test environment-check` | 公開の合成入力（訓練の R5 と同じ C のプログラム）で、2条件を実 CLI と実ツールで通す。有効な提出、検証の完了、`read_skill` と資料はスキルありだけ |
| 再開 | `python3 -B -m runner.restart_02_test resume-check` | 合成のブローカーで、1区間目の終わりを利用枠の上限とみなして（リハーサル）、同じ会話の再開を実 CLI で確かめる |
| 長い待ち | `python3 -B -m runner.restart_02_test long-wait-check` | 合成のブローカーで65分かかる検証を、`running` から `wait_verification` で受け取る |

結果は `runs/restart-02/operator/` 以下に保存する。

#### 再開（2026-12-14 JST）

- 1回目（`runs/restart-02/operator/fixtures/test-resume-20261213T170943/`）は不成立。利用枠が `allowed` でも、通知の最上位のリセット時刻（5時間枠）まで待つ不具合があり（`reset_epoch`）、確認用の時間制限で打ち切った。終端の記録はない。残ったプロセスとスコープはなかった。拒否の状態のときだけリセット時刻を使うよう直し、単体試験を足した。
- 2回目（`runs/restart-02/operator/fixtures/test-resume-20261213T173526/summary.json`）は成立。CLI 2.1.346 で、1区間目の終わりを利用枠の上限とみなして一時停止し、同じセッション ID で `--resume` と固定の1文により再開した。2区間目で提出し、`REVIEW_COMPLETED`。同じ名前のスコープを2区間で使えた。
- 区間ごとの使用量：再開した CLI は、その区間の分だけを報告する（出力トークンは1区間目 90、2区間目 1,496）。合計で二重に数えることはない。

#### 2条件（2026-12-14 JST）

`runs/restart-02/operator/test-environment-check-20261213T173605/environment-check.json`。公開の合成入力、実 CLI 2.1.346、実ツールで、2条件とも成立した。訓練の登録と同じツールの固定値で起動した。

| 条件 | 結果 | 配った資料 | 操作 | 使用量 |
|---|---|---|---|---|
| `skill` | `REVIEW_COMPLETED`、提出 `holds_within_bound` | 31件 | 最初に `read_skill`。GenMC を4回、`compile_c` を1回 | 12応答、約40万トークン、約137秒 |
| `no_skill_no_docs` | `REVIEW_COMPLETED`、提出 `holds_within_bound` | 0件 | GenMC を4回、Dartagnan を2回、`compile_c` を1回 | 13応答、約28万トークン、約124秒 |

- ピークメモリ：確認用の slice は長く使い回しているため、`memory.peak` は以前の OOM の確認で付いた 8 GiB のまま（起動前の値も同じ）。本番の試行は試行ごとに新しい slice を使う。

#### 長い待ち（2026-12-14 JST）

`runs/restart-02/operator/fixtures/test-long-wait-20261213T174044/summary.json`。実 CLI 2.1.346 で成立した。

| 操作 | 結果 | 時間 |
|---|---|---|
| `verify_alpha` | `running` を返して戻る | 3,600秒 |
| `read_input` | 検証の実行中に使えた | 0秒 |
| `wait_verification` | `completed`。`note` を `session-events.jsonl` の `verification_wait` に記録 | 約299秒 |
| `submit` | 受理 | 0秒 |

- 検証の開始から終了までは3,900秒。60分の間、CLI は MCP の呼出しを打ち切らなかった（進捗通知が続いた）。
- 終端は `REVIEW_COMPLETED`。区間は1つ。使用量は4応答、18,534トークン。

## 11. 残る作業と未決

| 作業 | 状態 |
|---|---|
| 弱化版のソース6件 | 案を作成し（`runs/restart-02/test/weakened-edits.json`、`weakened-edits.md`）、独立に確認した（`weakened-edits-review.json`）。OS06、EX03、EX04、snmalloc、wCQ は条件付きで受入、OS03 は確認担当が「外す」を推したがユーザー決定で含める。注意：EX03・EX04 は両版とも違反ありで、反例は書換え箇所に依らない。版の間で判定が変わるのは OS03 と OS06 で、どちらもコンパイラの並べ替えだけによる弱化。提案のパスは上流リポジトリの根からの相対で、配布物の配置に写す。シンボリックリンク（OS03 の `kernel-bench/rlu.c`、snmalloc の `snmalloc-rs/snmalloc-sys/upstream/src`）は保つ |
| 契約の点検で書くこと（D-12） | OS03：1単位として最適化してよいこと、クライアント側の操作。OS06：Reader の形と、コンパイラが並べ替えてよい範囲。snmalloc：リンク待機の打切りを未完了として扱うこと。いずれも両版に共通の契約に書く |
| 変更なし版の配布物と中立の契約 | 未着手 |
| テストの配布物と契約の点検（D-12） | 未着手。ケースの決定の後 |
| 登録と試行の起動（`register`、`run`） | 未着手。試行の順序、停止と再実行を事前登録する |
| SKILL の受入と凍結 | 受入の点検は別担当が実施。凍結は登録の時 |
| 実 CLI の環境確認 | 10節。fixture の scope の `reset-failed`（管理者操作）の後に行う |
