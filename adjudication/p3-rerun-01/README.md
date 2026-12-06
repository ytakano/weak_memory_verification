# P3-rerun-01の独立受入と本評価の再凍結

採点は [計画1.7 §7、§10.3、§13、§14.4](../../plan.md) と事前登録が指定する [固定採点仕様](../p3/README.md) に従う。公開ケースのsnapshot、契約、境界、配布内容は [新世代の事前登録](../../protocol/p3/rerun-01/preregistration.json) に照合する。独立採点者は手法別資産の判定に必要な操作情報を受け取り、skill条件を伏せた資料で正否を判定する。採点記録は評価側で管理する。

## 公開試行の受入

1. `python -m analysis.p3_rerun_acceptance inspect RUN_ID` で、現行の予約、workerの終端、配布、期限・上限の実効値、計測、提出履歴と資産の照合結果を確認する。保存済みの提出と撤回を順に再生し、末尾に残る提出を用いる。照合途中のエラーは原本から回収する。検査器ログを用いる場合は、終了コードだけで判断せず、実効設定、境界、探索結果と失敗区分まで確認する。
2. 独立採点者が、指定のsnapshot・property・境界・仮定に基づいて判定と根拠を記入する。準備は§7.3の項目を適用し、ツール資産では固定経路と操作意味論、静的メモではソース対応と論証を点検する。解析は反例の有効性、探索完了、指定範囲での安全性を個別に記録する。反例にはイベント列と仮定を確認し、同じ根本原因の指摘を一つにまとめる。公開oracleへの疑義は条件を伏せて再審査する。
3. `python -m analysis.p3_rerun_acceptance grade RUN_ID REVIEW.json` で `<stage>/<run_id>.json` を確定する。`REVIEW.json` には `judge`、UTCの `graded_at`、`reason`、`artifact_status`、`conclusion`、`evidence`、`reusable`、`accepted_files` を指定する。`evidence` の各要素に `kind`、`accepted`、`reason`、`files` を記録する。参照はリポジトリ相対の `path` と `sha256` の組とする。
4. 次の解析へ渡す準備資産は、対応準備runそのものの終端manifestに載る `accepted_files` を列挙する。A0では採用した静的メモ、ツール手法では最終提出が指す有限モデル、入力記録、実装対応を指定する。準備が欠損しても元の割付を残し、解析側の許可操作で得た成果と準備受入を別々に記録する。

`artifact_status` は `accepted`、`rejected`、`missing`、`not_applicable` のいずれかを使う。撤回または未提出を履歴で確認した場合は `missing` とする。準備と結論を回収できない場合の `conclusion` は `null` とする。結果schemaの対応する項を直接書いた提出と、`preparation` または `analysis` の対応する見出し一つで包んだ提出は、同じ本文として扱う。解析は `evaluation` に `target_counterexample_confirmed`、`in_scope_safety_confirmed` と `findings` を記録する。指摘ごとに `root_cause`、`confirmed`、`target_property` を付ける。探索を開始しなかった場合、縮小境界で終えた場合、要求境界での完了、要求境界で独立確認済み反例により早期終了した場合を根拠に明記する。OOMの区分、仮定、探索範囲の含意、確定値の欠損は対応する証拠を付ける。

X7・X13の選定根拠にできる解析では、`evaluation.bounded_tool_evidence` に `result`、`s0_available`、`bounds_rationale`、`verification_record_sha256`、`accepted_runnable_asset` を追加する。`result` は `counterexample_confirmed` または `exploration_completed` を使う。資産の `origin` は対応する `preparation` または `analysis` とし、`run_id`、`model_asset_id`、`files`、`rationale` を記録する。境界変更に関する公開証拠がある場合は `parameters_demonstrated` に対応するパラメータを記録する。S1試行を根拠にする場合は、当該操作をS0でも使えることを確認する。

hash不一致や真偽が確定できない場合はその理由を記録する。再審査時は確定記録を上書きせず、元記録の参照、変更理由、判定を別文書に保存する。再実行する場合は元runも採点して、独立に確認された基盤障害と提出欠損の理由・証跡を残す。正式な再実行を照合した監査では各割付の現行runを主記録とし、元runと使用量を履歴に残す。

提出内容を独立に取り扱える範囲がメタデータまでの場合は `inspect RUN_ID --metadata-only` と `grade RUN_ID REVIEW.json --metadata-only` を使う。提出と検証器出力の内容にはアクセスせず、記録とmanifestが宣言するSHA-256、履歴と終了状態を照合する。`inspection_scope` は `declared_metadata_only` とし、内容の採用、準備再利用、解析指摘の独立確認には計上しない。

独立担当が確認に必要な証拠の不足を確定した場合は、その判定を根拠に添えて `rejected` を記録できる。`declared_metadata_only` の件数と実質的な内容審査の件数は段階監査で個別に示す。元の提出とエージェントの結論はrun原本で保持する。

採点自体を保留して受付だけを記録する場合は `python -m analysis.p3_rerun_acceptance receipt RUN_ID --metadata-only` を使う。結果は `<stage>-receipts/<run_id>.json` に保存し、既存の採点記録があればその参照を付ける。この受領証跡で段階の独立受入は確定しない。

## 定型証拠による再審査

原本ハッシュと固定スキーマの照合記録を保存済みの解析には、`python3 -B -m analysis.p3_rerun_review_packet RUN_ID` で読み取り専用の採点資料を発行できる。資料には公開契約と原本の参照、境界、構造化済みの判定、最後の資産一覧との対応を含める。対応する準備で同じ公開契約・モデル・実装対応・実行条件の証拠を独立確認済みの場合は、その採点と検査のSHA-256も記録する。

新規のrunでは、runnerが終端記録と最終提出のSHA-256に結び付けた `structured-submission.json` を保存する。解析runの終端を `collect` で回収した後、`python3 -B -m analysis.p3_rerun_review_packet --captured RUN_ID` でこの受領を照合し、採点資料を発行する。

独立担当の操作は、採点資料と固定基準の閲覧、参照SHA-256の照合、再審査判断の記録とする。反例を確認するには同一性と最終提出との結び付きが必要で、範囲内安全を判断するには適用範囲を覆う探索の証拠が必要になる。根拠の不足や提出形式の不一致は、判定理由とともに記録する。 `evidence/<run_id>/structured-review-input.json` と独立担当の `structured-review-decision.json` は再審査の証跡として保全し、正式採点の確定には従来の固定採点手順を適用する。

## 段階・skillの受入

- `python -m analysis.p3_rerun_acceptance audit-stage P3a` は24準備・48解析すべての終端記録と独立採点を照合して `P3a-audit.json` を確定する。`audit-stage P3c` は同じ手順と、実際のskill配布・最初の操作・読込根拠を照合する。未読、遅延、不一致は元のS1割付に残す。
- `python -m analysis.p3_rerun_acceptance export-observations P3a APPROVAL.json` は、独立採点済みの公開観察を保存する。入力は `approved_by`、`approved_at`、`observations` とする。各観察は `observation_id`、`run_ids`、`mechanism`、`observation`、`applicability` を持つ。公開配布には観察行と固定資料を用いる。採点根拠の参照、ケース固有の答え、参照反例、実装差分、完成harness、隠した評価データの除去は観察承認者が確認する。
- `python -m analysis.p3_rerun_acceptance accept-skill v1 --reviewer JUDGE --reviewed-at UTC` は、別履歴の作者と編集を伴わない点検担当から得た候補・判定・配布・usageを照合する。一般性、根拠の対応、固定一次資料、手法別の許可操作、読込、隔離を点検する。`P3b/v1.json` が採用された候補をP3cに渡す。新P3cの公開観察を使う場合は独立採点後に `export-observations P3c` を行う。必要な1改訂を `v2` として同様に点検し、S1の成績は実際に配布された版に結び付ける。

## 本評価の再凍結

`python -m analysis.p3_rerun_freeze evidence` は両公開段階の独立受入から `P3c-freeze-evidence.json` を作成する。`python -m analysis.p3_rerun_freeze precision` は固定P1の割付形状と新事前登録から精度感度を再生成する。指定した95%区間の幅を主要7比較と全9シナリオで評価する。P3aとP3cはケースが異なり、両段階の成績差はskill効果の推定に使わない。

独立評価者は `P3c-freeze-decision.json` に `generation`、`study_stage`、`status`、`freeze_id`、`reviewer`、UTCの `reviewed_at`、`rationale`、`evidence` 参照、`main_skill_version`、`statistics`、`auxiliary` を記録する。`status` は `approved_for_freeze` とする。`statistics` には `precision_sensitivity` 参照、`rationale`、`uncertainty_mode` を含める。条件付き区間を採用する場合は、既知の対応効果と公開試行感度に対する独立検証の `conditional_validation` を添える。v2を採用する場合は `skill_revision_rationale` を記録する。

`auxiliary` のX7とX13には選定手法、支持する `run_ids`、根拠を記録する。X13には、EA122と境界変更3件のsnapshotとoracleのSHA-256、変更パラメータ、対応確認および上位候補を除外した根拠を記録した `compatibility_evidence` を添える。選定不能時は欠けている資格根拠を記録して凍結判断を保留する。X7は初期600単調秒の静的選別と同一E1対照、X13は同一条件・準備・反復のEA122対照を確認する。

追加公開実行を用いる場合は、X13の `qualification_evidence` で独立評価者の `X13-public-qualification-review.json` を参照する。判定には追加登録と2件の実行記録のSHA-256、採否、手法、skill条件、実証したパラメータを記録する。凍結時に登録と両実行を再照合し、元の公開試行の順位と4ケースへの適用確認を併用する。 [X13追加登録](../../protocol/p3/rerun-01/x13-qualification.json)

`python -m analysis.p3_rerun_freeze freeze adjudication/p3-rerun-01/P3c-freeze-decision.json` は、必要な公開段階、独立レビュー、精度設定、補助実験の照合を終えてから、評価側のP1確定入力に限って配布を再生成する。評価A・B、起動順、配布SHA-256、後続資産の割付参照を `P3c-frozen-manifest.json` に保存する。試行には当該割付に対応する中立な配布内容だけを渡す。このmanifestは評価側の凍結記録で、P4以降の起動は別工程で行う。
