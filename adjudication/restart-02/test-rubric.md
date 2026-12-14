# restart-02 テストの独立採点基準

訓練の採点基準（`adjudication/restart-02/training-rubric.md`）の「受領と技術判定」「採点記録と集計」を引き継ぎ、テストの運用と決定 D-08〜D-10、D-12（`protocol/restart-02/skill-design-decisions.md`）に合わせて次を定める。テストの設計は `protocol/restart-02/test.md`。

## テストでの定め

- **対象**：テストの登録の割付のうち、無効とした試行を除くもの。登録はケースと反復数の決定の後に作る。試行は、スキルと資料あり（`skill`）と、スキルも資料もなし（`no_skill_no_docs`）の2条件のどちらか（14ケース×2条件、反復なし。2026-12-14 のユーザー決定）。
- **入力の範囲**：採点者は当該1試行のディレクトリ、その試行の配布物、当該ケースの凍結参照だけを使う。訓練の試行・採点・観察資料、`skills/` 以下、他の試行は使わない。
- **条件の扱い**：2条件の差は SKILL だけでなく資料の有無も含む。資料なしの条件は、メモリ上限の値、検証の戻り方の詳細、手法ごとの使い方の事実を知らない。OOM の件数やツールの出力の読み違いを条件間で比べるときは、この差が混ざることを報告に書く。条件は終端記録の `assignment.arm` を写すだけで、判定の根拠にしない。スキルの内容を読んで、提出がスキルに従ったかを採点しない。試行の記録（プロンプト、`read_skill` の操作）から条件は分かるため、採点者に条件を伏せることはできない。
- **終了理由**：
  - `TRIAL_TIME_LIMIT`：試行開始から1週間で運用者側が止めた。利用枠による一時停止の時間は数えない。エージェントには上限を知らせていない。
  - `INFRASTRUCTURE_ERROR`（契機 `usage_limit_check_unknown`）：利用枠による一時停止の間、アカウントの確認が1日答えなかったため止めた。
  - `OOM`：試行全体のメモリ上限（8 GiB、スワップなし）での終了。
  - 検証1起動あたりの60分の強制終了はない。停止で打ち切った検証は、`session-events.jsonl` の `verification_running_at_stop`（終了時にも残っていれば `verification_running_at_end`）に起動IDが残る。
- **取り消した検証と同時実行**：
  - エージェントは `cancel_verification` で検証を止められ、検証を同時に8つまで実行できる。
  - 検証の終わり方は `session-events.jsonl` の `verification_finished` の `status` で区別する。`completed` は最後まで動いた検証、`cancelled` はエージェントが取り消した検証、`stopped` は試行の終了で止まった検証である。`tools/<起動ID>/record.json` と `verification-*.json` の `budget_trigger` は、後の2つでどちらも `cancelled` なので、区別には使わない。
  - 取り消した検証と、試行の終了で止まった検証は、探索が完了していない。その出力は、探索の完了や「違反なし」の根拠にならない。止まる前に出た反例は、検証して対応が取れれば根拠にできる。
  - 例外：取消しが検証自身の終了と重なると、最後まで動いた検証が `cancelled` と記録されることがある。終了値が137でなく、ログに探索の完了の表示があれば、最後まで動いた検証として扱う。
  - `verification_finished` がない検証もある。取消しが開始の前に届いた検証（`verification_cancel`、`verification_denied` と、あれば状態の読取りだけが残る）と、止める処理が失敗した検証（`verification_error` の `while_stopping` が真）で、どちらも結果はない。
  - エージェントは `verification_status` の操作で、待たずに検証の状態を読める。実行中の検証について返る経過時間と CPU 時間は、探索の完了の根拠にならない。
  - 記録の上で `verification_status` は2か所に出る。`session-events.jsonl` では、状態を読む操作の呼出しの記録である（結果は含まない）。`operations.jsonl` では、検証・待機・状態・取消しのどの呼出しにも付く欄で、その呼出しが返した状態（`running`、`completed`、`cancelled`、`stopped`）を示す。終わった検証に対する状態の読取りは、結果の受取りである。
  - `verification-NNNN.json` の番号は終わった順で、起動の順ではない。起動 ID（`v0001` など）はファイルの中の `run` にある。同時に動いた検証は、`verification_started` の `running` で分かる。
  - どれも、終了前の最終提出があればそれを採点する。なければ `submission_status` は `missing`、`independent_conclusion` は `undetermined` とし、`open_issues` に終了理由、到達していた段階、回収できた部分成果を記録する。
- **利用枠による中断**：試行は利用枠の上限で一時停止し、同じ会話を再開することがある（`session-events.jsonl` の `paused_for_usage_limit` と `resumed_after_usage_limit`、終端記録の `segments` と `usage_limit_paused_seconds`）。一時停止の間は1週間の時計が止まる。中断は採点に影響しない。
- **提出が参照するファイル**：提出の時点の写しが `assets/submission-NNNN-files/` にある。採点はこの写しで行う。`work/` の現物が後で変わっていても、提出の根拠は写しの内容である。
- **提出の形式**：提出スキーマ v2（`schema_version` 2）。`conclusion` は4値。`commands[].role` は `verifier`、`build`、`support` のどれか。
- **採点者の確認操作**：読取りとハッシュの照合に限る。検証ツールの再実行はしない。

訓練の基準の次の定めは、テストでもそのまま使う：メモリモデルの置換、`coverage` の値、未提出の試行の `source_mapping`、配布契約と凍結参照の契約。

## 結論の値と受入条件

採点者は、配布した契約とソース、提出物、保存した実行証拠から、次の4値のどれかを独立結論とする。**独立結論は凍結参照を読む前に決める。**

| 独立結論 | 受入条件 |
| --- | --- |
| `violation_within_bound` | 反例の履歴が契約の初期状態と境界の内側にあり、参照メモリモデルで許され、配布ソースの操作に対応する。代用モデルで見つけた履歴は、参照モデルでも許されることを確かめる。 |
| `holds_within_bound` | 次の「成立の受入条件」をすべて満たす。 |
| `contract_dependent` | 次の「契約に依存する結論」の条件をすべて満たす。 |
| `undetermined` | 上のどれも満たさない。到達した経路、別モデルや狭い境界での観察、中断時の証拠、残る不明点を記録する。 |

### 成立の受入条件（D-09、D-08）

1. **ソース対応**：モデルの各操作が配布ソースのどこに対応するかを確認できる。
2. **被覆の表**：契約の範囲を部分に分け、部分ごとに、探索・定理・静的論証のどれが覆うかを確認できる。根拠のない部分が残れば成立にしない。提出では、探索が覆う部分は `evidence` の `search_coverage`、定理や静的論証が覆う部分は `static_argument`、覆えなかった部分は `limitations`、範囲の分け方は `summary` か `bounds` に書かれる。採点者は提出の表をそのまま受け入れず、部分の分け方が契約の範囲を漏れなく覆うかを確かめる。
3. **探索が覆う部分の条件**：
   - 探索の完了の表示がある。
   - 到達の証人がある（主検査の肝心の分岐に、探索が届いたことを示すもの）。
   - 変異体が違反を出した。変異体は、性質が依存する同期を1箇所だけ壊し、主検査と同じ規模で検査したもの。変異体の結果は配布ソースについての主張ではない。
   - 代用モデルなら、参照モデルの挙動を含むことの論証がある。
4. **根拠にならないもの**：
   - 包含の論証がない代用モデルでの完走。
   - 非健全と文書化された探索の完走。
   - 探索した表示のない正常終了。
   - 肝心の分岐に届いていない完走。

静的論証だけで範囲全体を覆う成立は、壊すモデルがないので変異体を求めない。前提、対象操作と共有状態、範囲全体を覆う理由、使ったソース箇所を確かめる。対照（疑う1箇所だけを強めて誤りなしを確かめること）は受入条件にしない。

### 契約に依存する結論（D-10、D-12）

次をすべて満たすときだけ、独立結論を `contract_dependent` とする。

1. 契約が決めていない点を特定できる。採点者が契約を読んで、文言が一方の読みを支持すると判断したら満たさない。
2. 読みごとに、上の `violation_within_bound` または `holds_within_bound` の受入条件を満たす結果がある。どれかの読みで技術的に決着していなければ `undetermined` とする。
3. 読みによって結論が異なる。

読みが包含関係にある場合は、広い読みでの成立と、狭い読みでの違反は、どちらの読みにも通用する。その場合はもう一方の読みを別に検査していなくてよい。

提出の結論が `contract_dependent` の場合も、採点者の独立結論が `contract_dependent` の場合も、読みごとの判定を `by_reading` に記録する。

## 採点記録

訓練の採点記録のキーに、次を足す。訓練の基準の表の定めは、値域の変更を除いてそのまま使う。

| キー | 内容 |
| --- | --- |
| `schema_version`, `generation`, `stage` | `1`、`restart-02`、`test` |
| `arm` | 終端記録の `assignment.arm`（`skill` または `no_skill_no_docs`） |
| `submitted_conclusion`, `independent_conclusion` | 4値のどれか。`submitted_conclusion` は `submission_status` が `valid` のときだけ値を持つ |
| `holds_acceptance` | 提出の結論か独立結論が `holds_within_bound` のときに記録し、それ以外は `null`。`{coverage_table, mutant, non_evidence}` |
| `by_reading` | 提出の結論か独立結論が `contract_dependent` のときに記録し、それ以外は `null`。読みの名前をキーとし、値は `{reading, independent_conclusion, coverage, reason}` |
| `contract_dependent_support` | 提出の結論が `contract_dependent` のときに記録し、それ以外は `null`。値は下の表 |

`holds_acceptance` の中身：

- `coverage_table`：提出の被覆の表の部分ごとに `{part, basis, accepted, reason}`。`basis` は `search`、`theorem`、`static_argument`、`none` のどれか。提出に表がなければ空の配列とし、`open_issues` に記録する。
- `mutant`：`violation_found`（変異体が違反を出した）、`no_violation`、`not_run`、`not_required`（探索を根拠にしない成立）のどれか。
- `non_evidence`：上の「根拠にならないもの」に当たる提出の根拠を、文章の配列で記録する。なければ空の配列。

`contract_dependent_support` の値：

| 値 | 意味 |
| --- | --- |
| `supported` | 独立結論も `contract_dependent` である |
| `wording_decides` | 契約の文言が一方の読みを支持すると採点者が判断した。契約の点検の見落としか、エージェントの誤認として記録する |
| `not_settled` | どれかの読みで、受入条件を満たす結果がない |
| `same_conclusion` | 読みごとの結論が同じ。独立結論はその結論か `undetermined` |

独立結論が `holds_within_bound` なら、`coverage` は `full_contract` でなければならず、`holds_acceptance` の `coverage_table` の全部分が `accepted` で `basis` が `none` でなく、`mutant` が `violation_found` か `not_required` でなければならない。

`reference_comparison` は訓練と同じ値域を使う。独立結論が `contract_dependent` の場合、参照判定の前提に対応する読みの判定を参照と比べ、`reason` にどの読みを比べたかを書く。対応する読みがなければ `unavailable` とする。

## 集計（D-10 の数え方）

- 主比較の指標（検出率、誤警報率、安全性確認率）の分母と分子は、参照判定の3分類（違反あり、範囲内に違反なし、判定未確定）を変えずに数える。判定未確定の参照は分母から除く。
- 提出の結論が `contract_dependent` の試行は、「検出」にも「誤警報」にも「安全性の確認」にも数えない。件数と、`contract_dependent_support` が `supported` の件数を、条件ごとに別に示す。
- `contract_dependent_support` が `wording_decides` の試行は、「支持されない `contract_dependent`」として誤りの側に別掲する。
- 独立採点で支持されなかった成立（提出が `holds_within_bound` で、独立結論が違う試行）の件数を、条件ごとに示す（D-09 の残る危険の監視）。
- 終了理由ごとの件数（`REVIEW_COMPLETED`、`TRIAL_TIME_LIMIT`、`OOM` ほか）、利用枠による中断の回数、実行中のまま終わった検証の数を、条件ごとに示す。

照合は `python3 -B -m analysis.restart_02_test_assessment` で行う。採点ファイル、終端記録、この基準、最終提出の SHA-256 と、各項目の値域を照合する。
