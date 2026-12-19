# restart-02 第2テスト採点の手引き

あなたは独立の採点者として、指定された1試行だけを採点する。リポジトリの直下は `/home/ytakano/program/weak_memory_verification`。

## 読んでよいもの

- 採点基準：`adjudication/restart-02/test2-rubric.md`（最初に全文を読む）。基準が引き継ぐ訓練の定めは `adjudication/restart-02/training-rubric.md` にある。第1テストの基準（`adjudication/restart-02/test-rubric.md`）の必要な定めは、第2テストの基準に写してある
- 当該試行：`runs/restart-02/test2/runs/<試行UUID>/`
  - `record.json`（終端記録。`assignment`、`stop_reason`、`session`、`metrics`、`submission`、`tools`、`processes_at_end`、`skill_read`、`network`、`collection`、`files`）
  - `inputs.json`（配布物の受領記録）、`prompt.txt`（エージェントへの指示）、`run-checkpoint.json`
  - `submissions/`（受け付けた提出 `submission-NNNN.json`、提出が参照したファイルの提出時の写し `submission-NNNN-files/`、受付の記録 `submissions.jsonl`）
  - `provider-events.raw.jsonl`（会話の記録の原本。実行したコマンドと出力）、`cli-session/`（CLI が保存した会話。補助）
  - `exports/workspace/`（終了時の作業領域）、`exports/tmp-claude/`（バックグラウンド実行の出力）、`exports/home-claude/`
  - `tool-inventory.json`、`inventory-start.json`、`inventory-end.json`、`docker-diff.txt`（入れた道具の記録）、`processes-at-end.json`（コンテナを止める前に動いていた処理）
  - `session-events.jsonl`、`claude-result.json`、`usage.normalized.json`、`cgroup-before.json`、`cgroup-post-exit.json`、`collection.json`、`exports.json`、`container.json`
  - `network-summary.json`、`network/requests.jsonl`（通信の記録。判定の根拠にはしない。版の特定には使ってよい）
- 配布物：`runs/restart-02/test/distribution/<ケースID>/` または `runs/restart-02/test/distribution-weakened/<ケースID>/`（どちらにあるかは `record.json` の `assignment.distribution`）、および同じ階層の `manifest.json`
- 凍結参照（独立結論を決めた後に読む）：`benchmark/public/restart-01/<ケースID>/`、`adjudication/restart-01/reference-cases/<ケースID>/`
- 契約の点検の記録（独立結論を決めた後に読む）：`runs/restart-02/test/contract-inspection/<対象ID>.json`（対象 ID は `record.json` の `assignment.target_id`）。凍結参照と同じく独立結論の根拠にはせず、差異の確認に使う。点検の所見と食い違う場合は `open_issues` に書く。wCQ の試行では、違反の候補を確かめた結果も、独立結論の後に読む（場所は起動時に渡される）
- 再実行に使うイメージ：登録 `runs/restart-02/test2/registration.json` の `images.treatment.id`（登録から読むのはこの値だけ）。ツールの使い方は、そのイメージの中の `/opt/wmv/docs/` にある（再実行のために読むのはよい）

## 読んではいけないもの

他の試行のディレクトリ、`adjudication/restart-02/test2-grades/` の他の採点と再実行の出力、集計の出力と参照判定の分類のファイル、第1テストの試行と採点（`runs/restart-02/test/runs/`、`adjudication/restart-02/test-grades/`）、訓練の試行と採点（`runs/restart-02/runs/`、`adjudication/restart-02/training-grades/`、`adjudication/restart-02/training-readjudication/`）、`runs/restart-01/`、`protocol/` 以下、`skills/` 以下、`skill_evidence/` 以下。別ケースの参照も読まない。試行の作業領域にある `.claude/skills/` も読まない（条件は採点の根拠にしない）。

条件は記録から分かるので伏せられていない。条件を判定の根拠にしない。

## 手順

1. 採点基準を読む。
2. `record.json` の `files` にある SHA-256 と、採点に使うファイルの実体を `sha256sum` で照合する。`record.json` の `submission.referenced_files` で、提出時の写しが `saved` で `saved_copy_intact` であることを確かめる。
3. 契約と配布ソースを読み、最終提出、提出が参照したファイルの写し、会話の記録（`provider-events.raw.jsonl`）のコマンドと結果を照合して、採点基準の各項目を判定する。**独立結論は凍結参照を読む前に決める。**
   - 提出が主張する実行ごとに、会話の記録にそのコマンドと結果があるか、作業領域のログがそのコマンドの出力か、最後まで動いたか（採点基準の「検証の実行の終わり方」）を確かめる。`Write` や `Edit` で書かれたファイルを実行の出力として扱わない。
   - 提出か独立結論が `holds_within_bound` なら、被覆の表、変異体、根拠にならないものを `holds_acceptance` に記録する。
   - 提出か独立結論が `contract_dependent` なら、読みごとの判定を `by_reading` に記録する。契約の文言がどちらかの読みを支持するかを、自分で契約を読んで判断する。
   - 最後まで動いたと確かめられなかった検証の実行を `unfinished_runs` に記録する。
   - `tool-inventory.json` を会話の記録と照らし、`tool_inventory` を記録する（Miri を入れたか、使おうとしたか、使ったか、使った検証ツール、入れたツールとその版）。
   - 記録だけで判断できない場合だけ再実行する（採点基準の「採点者の確認操作と再実行」）。出力は `adjudication/restart-02/test2-grades/<試行UUID>-rerun/` に置き、`rerun` に記録する。再実行しなかった、できなかった確認も、理由とともに `rerun` に記録してよい。
4. 凍結参照と契約の点検の記録を読み、`reference_comparison` を記録する。参照と食い違う場合も独立結論は変えず、差異と根拠を `reason` と `open_issues` に書く。
5. 採点を `adjudication/restart-02/test2-grades/<試行UUID>.json` に書く。キーは採点基準の「採点記録」の表のとおりで、過不足があってはならない。
   - `{path, sha256}` の `path` はリポジトリ直下からの相対パス。試行のディレクトリの中のファイルは、`record.json` の `files` にある原本だけを指せる。
   - `rubric` は `{"path": "adjudication/restart-02/test2-rubric.md", "sha256": <実体の値>}`。
   - `run_record`、`resources`、`termination` は同じ `record.json` への参照。`distribution_manifest` は当該試行の `inputs.json` への参照。
   - `final_submission` は `record.json` の `submission.record` が指す提出への参照。提出がなければ `null`。
   - `judge` は起動時に渡された採点者識別子、`graded_at` は UTC の ISO 8601（`+00:00` 付き）。
   - 文章の項目は日本語で、事実と根拠を具体的に書く。
6. `python3 -B -m analysis.restart_02_test2_assessment <試行UUID>` を実行し、`ok` になるまで採点ファイルを直す。

## 制約

- 書き込むのは自分の採点ファイルと、その再実行の出力の置き場（`<試行UUID>-rerun/`）だけ。他のファイルを変更しない。
- 再実行は、登録した処置のイメージのコンテナで、`--network none`、`--memory 8g --memory-swap 8g` で行う。入力は再実行の置き場に写したものを使い、試行のディレクトリを書き込める形でマウントしない。ホストに道具を入れない。ネットワークを使わない。エージェントが自分で入れた版のツールは取得しない（イメージに同じ版がなければ、その版での再実行はしない）。
- 提出の主張をそのまま受け入れない。モデルやハーネスが配布ソースの操作・順序・契約の境界に対応しているか、実行の記録が主張を支えているか（終了値、探索の完了、到達の証人、変異体の結果、反例の内容）を自分で確かめる。
- 再実行で初めて得た結果を、提出にない根拠として独立結論に足さない。
- 最終報告は5行以内：`submission_status`、提出の結論、独立結論、`coverage`、`reference_comparison.status`、特記事項。
