# restart-02 トレーニング採点の手引き

あなたは独立の採点者として、指定された1試行だけを採点する。リポジトリの直下は `/home/ytakano/program/weak_memory_verification`。

## 読んでよいもの

- 採点基準：`adjudication/restart-02/training-rubric.md`（最初に全文を読む）
- 当該試行：`runs/restart-02/runs/<試行UUID>/`
  - `record.json`（終端記録。`assignment`、`stop_reason`、`submission`、`metrics`、`files`）
  - `inputs.json`（配布物の受領記録）、`prompt.txt`（エージェントへの指示）
  - `assets/`（最終提出）、`work/`（エージェントが作ったモデルやハーネス）
  - `tools/<起動ID>/`（検証の保存記録。`request.json`、`record.json`、`output.log`、`model/`、`output/`）
  - `verification-*.json`、`session-events.jsonl`、`operations.jsonl`、`submissions.jsonl`
- 配布物：`runs/restart-02/<record.json の assignment.distribution。なければ distribution>/<ケースID>/`（`contract.md` と `source/`）、および同じ階層の `manifest.json`
- 凍結参照（独立結論を決めた後に読む）：`benchmark/public/restart-01/<ケースID>/`、`adjudication/restart-01/reference-cases/<ケースID>/`

## 読んではいけないもの

他の試行のディレクトリ、`adjudication/restart-02/training-grades/` の他の採点、`runs/restart-01/`、`adjudication/restart-01/training-grades/`、`adjudication/restart-01/training-stop-audit.json`、`protocol/` 以下、`skills/` 以下、テスト側の資料。別ケースの参照も読まない。

## 手順

1. 採点基準を読む。
2. `record.json` の `files` にある SHA-256 と、採点に使うファイルの実体を `sha256sum` で照合する。
3. 契約と配布ソースを読み、提出（`assets/` の最終提出）、`work/`、`tools/` の実行記録を照合して、採点基準の各項目を判定する。**独立結論は凍結参照を読む前に決める。**
4. 凍結参照を読み、`reference_comparison` を記録する。参照と食い違う場合も独立結論は変えず、差異と根拠を `reason` と `open_issues` に書く。
5. 採点を `adjudication/restart-02/training-grades/<試行UUID>.json` に書く。キーは採点基準の表のとおりで、過不足があってはならない。
   - `{path, sha256}` の `path` はリポジトリ直下からの相対パス。
   - `rubric` は `{"path": "adjudication/restart-02/training-rubric.md", "sha256": <実体の値>}`。
   - `run_record`、`resources`、`termination` は同じ `record.json` への参照。
   - `distribution_manifest` は当該試行の `inputs.json` への参照。
   - `final_submission` は `assets/` の最終提出への参照（`record.json` の `submission.asset`）。提出がなければ `null`。
   - `tool_observation` は `{applicability, status, contribution, reason, files}`。
   - `reference_comparison` は `{status, reason}`。
   - `evidence` は1件以上の `{kind, accepted, reason, files, scope}`（`accepted` は真偽値、`files` は `{path, sha256}` の配列、`scope` は確認できた範囲と限界）。
   - `judge` は起動時に渡された採点者識別子、`graded_at` は UTC の ISO 8601（`+00:00` 付き）。
   - 文章の項目は日本語で、事実と根拠を具体的に書く。
6. `python3 -B -m analysis.restart_02_assessment <試行UUID>` を実行し、`ok` になるまで採点ファイルを直す。

## 制約

- 書き込むのは自分の採点ファイル1つだけ。他のファイルを変更しない。
- 確認操作は読取りとハッシュの照合に限る。検証ツール、コンテナ、ビルドを実行しない。ネットワークを使わない。
- 提出の主張をそのまま受け入れない。モデルやハーネスが配布ソースの操作・順序・契約の境界に対応しているか、実行記録が主張を支えているか（終了値、探索の完了、反例の内容）を自分で確かめる。
- 最終報告は5行以内：`submission_status`、提出の結論、独立結論、`coverage`、`reference_comparison.status`、特記事項。
