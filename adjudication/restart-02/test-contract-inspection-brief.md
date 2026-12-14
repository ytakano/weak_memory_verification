# restart-02 テストの配布契約：独立点検の手引き

あなたは評価側の独立の点検者として、テスト対象1件の配布契約の起草を点検する（決定 D-12）。起草には関わっていない立場で、起草者の説明をそのまま採らず、資料とソースを自分で読んで確かめる。リポジトリの直下は `/home/ytakano/program/weak_memory_verification`。担当する対象 ID と固定ソースの場所は起動時に指定する。

## 点検の対象

- `environment/restart-02/test-contracts/<対象ID>.md`：配布契約の本文（両版に同じ文を配る。表題は配布時に付く）。
- `environment/restart-02/test-contracts/<対象ID>.json`：配布するソースの範囲、前提の一覧（`premises`）、参照判定が移るかの所見（`transfer`）、起草者が挙げた論点（`open_points`）。

起草の規則は `adjudication/restart-02/test-contract-brief.md` にある。先に全文を読む。

## 読むもの

起草の手引きの「読むもの」と同じ（様式の手本、訓練の `contract_defects` 3件、担当対象の評価側の資料、固定ソース）。他の対象の起草物と点検、`runs/restart-02/runs/`、`runs/restart-02/test/runs/`、`adjudication/restart-02/training-grades/`、`skills/` は読まない。検証器とコンテナは実行しない。起草の2ファイルも、ほかのファイルも変更しない。書くのは点検の記録1つだけ。

## 点検すること

1. **前提の網羅**：参照判定（両版）の根拠（`evidence.md`、抽出モデル、封印された契約、担当報告）を自分で読み、判定が前提にしている点を自分で列挙する。起草者の `premises` と突き合わせ、契約の文に書かれていない前提を探す。手引きの「契約に必ず書くこと」の11項目と、対象別の必須事項を1つずつ当てる。
2. **読みの分かれ**：配布契約と配布ソースだけを持つ解析者の立場で読む。結論が変わりうる読みの分かれ（境界、回数、呼出し側、コンパイラの層、初期値、期間の端点、代用モデル、意味論のない操作）を探す。見つけたら、読みごとの結論と、契約に足すべき文の案を書く。
3. **ソースとの整合**：契約の境界と操作が、配布ソースの制御の流れで実現できるか。境界がソースを途中で切るなら、切る地点と扱いが書かれているか。契約が挙げる関数名、設定名、定数が固定ソースに実在するか。
4. **参照判定の移行**：両版の参照判定が、配布ソースと配布契約の上でも成り立つか。弱化版は `runs/restart-02/test/weakened-edits.json` の書換えを適用した後のソースで考える。成り立たない、または読みで分かれるなら、その理由を書く。
5. **中立性**：契約が、版の別、弱化、書換え箇所、参照判定、反例、抽出モデル、採点に触れていないか。書換え箇所だけを名指しする文、結論を示唆する文がないか。必須の前提のために手がかりが残る場合は、より一般の形に書き直す案を出す（前提は削らない）。
6. **配布するソースの範囲**：
   - 契約が範囲にした操作と呼出し側を読むのに要るファイルがそろっているか。
   - 弱化版の書換えファイルが含まれ、同じ内容の通常ファイルの複製が別のパスにないか。
   - 含めたファイル（テスト、文書、コメント）が、書換えで失われる順序を直接述べていないか、契約の範囲と異なる呼出し方で結論を左右しないか。
   - `paths` と `exclude` に一致するファイルの数が `file_count` と合うか（`git ls-tree -r <commit>` で数える。通常ファイルだけが配られる）。
7. **起草者の `open_points`**：1つずつ、対応が要るか、どう直すかを判断する。

## 記録

`runs/restart-02/test/contract-inspection/<対象ID>.json` に書く。

```json
{
  "schema_version": 1,
  "target_id": "<対象ID>",
  "inspector": "independent-contract-inspection",
  "inspected_at": "<UTC の ISO 8601>",
  "contract": {"path": "environment/restart-02/test-contracts/<対象ID>.md", "sha256": "<点検した版>"},
  "specification": {"path": "environment/restart-02/test-contracts/<対象ID>.json", "sha256": "<点検した版>"},
  "premises": [
    {"premise": "参照判定の前提", "evidence": "資料のファイルと行", "in_contract": true,
     "contract_sentence": "該当する文の引用、なければ null", "note": ""}
  ],
  "ambiguities": [
    {"point": "論点", "readings": [{"id": "A", "statement": "...", "conclusion": "..."}],
     "changes_conclusion": true, "proposed_wording": "契約に足す・直す文の案"}
  ],
  "source_consistency": [{"finding": "...", "proposal": "..."}],
  "transfer": {
    "unchanged": {"holds": "yes | no | reading_dependent", "reason": "..."},
    "weakened": {"holds": "yes | no | reading_dependent | not_applicable", "reason": "..."}
  },
  "neutrality": [{"sentence": "契約の文の引用", "concern": "...", "proposed_wording": "..."}],
  "distribution": [{"finding": "...", "proposal": "..."}],
  "open_points_review": [{"point": "起草者の論点の要約", "judgement": "...", "action": "..."}],
  "required_changes": ["凍結の前に直すべきこと。なければ空"],
  "optional_changes": ["直すと良いが必須でないこと"],
  "verdict": "accept | accept_with_notes | revise"
}
```

- `verdict` は、契約の文を直さなくても結論が読みで分かれず、前提の欠けもなければ `accept`、注記だけなら `accept_with_notes`、直すべき点があれば `revise`。
- 直す案は、契約にそのまま入れられる文で書く。

## 報告

最後に、`verdict`、`required_changes` の要点、参照判定が移るかの所見を短く報告する。
