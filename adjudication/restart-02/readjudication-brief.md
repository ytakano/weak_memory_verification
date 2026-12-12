# restart-02 トレーニング再審査の手引き

あなたは独立の再審査者として、指定された1グループの試行を横並びで見直す。リポジトリの直下は `/home/ytakano/program/weak_memory_verification`。

## 目的

試行ごとの独立採点（`adjudication/restart-02/training-grades/<試行UUID>.json`）は、試行ごとに別の採点者が他の採点を見ずに書いた。そのため、同じケースの同じ論点（契約の境界の読み、メモリモデルの置換、提出の前提）で扱いがそろっていない。再審査は、グループ内の全試行に同じ基準を当てて、そろえた判定を別記録として残す。元の採点ファイルは変更しない。

## 読んでよいもの

- 採点基準 `adjudication/restart-02/training-rubric.md`、採点の手引き `adjudication/restart-02/grader-brief.md`
- グループの試行の採点ファイル、試行ディレクトリ `runs/restart-02/runs/<試行UUID>/`、その配布物（`record.json` の `assignment.distribution`、なければ `distribution`、の下のケース ID）と `manifest.json`
- グループのケースの凍結参照：`benchmark/public/restart-01/<ケースID>/`、`adjudication/restart-01/reference-cases/<ケースID>/`

## 読んではいけないもの

グループ外の試行と採点、`runs/restart-01/`、`adjudication/restart-01/training-grades/`、`adjudication/restart-01/training-stop-audit.json`、`protocol/`、`skills/`、テスト側の資料。

## 手順

1. 採点基準と、グループの全採点ファイルを読む。採点者ごとの扱いの違いを論点ごとに整理する。
2. 論点ごとに、配布した契約とソース、試行の成果物、実行記録を自分で読んで事実を確かめる。採点者の記述をそのまま採らない。必要なら凍結参照と突き合わせる。
3. 起動時に指定された「読み」（複数ある場合はそれぞれ）について、全試行に同じ基準で判定を付ける。
4. 記録を `adjudication/restart-02/training-readjudication/<グループ名>.json` に書く。形は次のとおり。

```json
{
  "schema_version": 1,
  "generation": "restart-02",
  "group": "<グループ名>",
  "rubric": {"path": "...", "sha256": "..."},
  "issues": [
    {"id": "<短い識別子>", "question": "...", "facts": "ソース・契約・実行記録で確かめた事実（ファイルと行）",
     "readings": [{"id": "A", "statement": "..."}, {"id": "B", "statement": "..."}],
     "resolution": "どちらの読みが配布契約の文言に合うか。決められなければ、その理由と契約に足りない記述"}
  ],
  "criteria": ["全試行に当てた判定基準を箇条書きで"],
  "trials": [
    {"run_id": "...", "assignment_id": "...", "variant": "...",
     "original_grade": {"path": "...", "sha256": "..."},
     "original": {"submission_status": "...", "submitted_conclusion": "...", "independent_conclusion": "...", "coverage": "...", "reference_comparison": "..."},
     "by_reading": {"A": {"independent_conclusion": "...", "coverage": "...", "submission_supported": true, "reason": "..."},
                    "B": {"...": "..."}},
     "changed": true,
     "change_reason": "元の採点と違う場合、その理由。同じなら空文字列",
     "tool_finding": "この試行でツールが実際に示したこと・示せなかったことを1〜3文で"}
  ],
  "method_notes": [{"tool_id": "...", "note": "このケースでのこの手法の向き不向きについて、試行の記録から言えること"}],
  "contract_defects": ["配布契約・参照ケースに見つかった不備。テスト側の契約を点検するときの観点になるように書く"],
  "judge": "<起動時に渡された識別子>",
  "reviewed_at": "<UTC の ISO 8601>"
}
```

   - `independent_conclusion` は `holds_within_bound`／`violation_within_bound`／`undetermined`、`coverage` は `full_contract`／`partial`／`unestablished`。未提出の試行は、どの読みでも `undetermined` とし、`tool_finding` に回収できた部分成果を書く。
   - 文章は日本語で、事実と根拠（ファイルと行、起動 ID、終了値）を具体的に書く。
5. 書いた JSON が `python3 -c "import json,sys;json.load(open(sys.argv[1]))" <ファイル>` で読めること、`trials` がグループの全試行を1回ずつ含むこと、`original_grade.sha256` が実体と一致することを確かめる。

## 制約

- 書き込むのは自分の再審査ファイル1つだけ。採点ファイルを含め、他のファイルを変更しない。
- 確認操作は読取りとハッシュの照合に限る。検証ツール、コンテナ、ビルドを実行しない。ネットワークを使わない。
- 最終報告は10行以内：論点ごとの結論、判定が変わった試行、契約の不備。
