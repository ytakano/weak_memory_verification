# 実験の段階記録

## 現在地

現在の世代は `restart-02`。実験統括と試行のエージェントを Claude（Claude Code CLI のヘッドレス実行、`claude-fable-5-2`、`high`）に変更し、トレーニングの準備から実施し直す。計画と運用文書を2.1に改訂した。準備は R0〜R6 を完了し、8経路×7対象の56試行を事前登録し、2026-12-08 に試行を開始した。 [実験計画2.1](../plan-v2.1.md) [運用指示](../prompt-restart.md) [実行指示](../prompt.md) [トレーニング運用](restart-02/training.md) [引き渡し台帳](handoffs.jsonl)

対象・分割・ケース・参照判定は `restart-01` の確定記録を引き継ぐ。外部15件に公式公開実装の最新commitと初回検証契約を固定し、12系列に整理した。トレーニングは7件・5系列、テストは8件・7系列。 [対象台帳](restart-01/targets.md) [確定分割](restart-01/families-and-split.md) [引継ぎの区分](../plan-v2.1.md#0-実施世代と引継ぎ)

| 段階 | `restart-02` の状態 |
|---|---|
| 対象の登録 | 15/15件（`restart-01` から引継ぎ） |
| 最新版・初回契約・系列・割付 | 各15/15件確認（引継ぎ）。論文実験版との同一性と、未取得資料の状況は担当報告に記録 |
| 変更なし版・弱化版の作成 | 変更なし版15/15件、弱化版12/15件、両版12/15組（引継ぎ） |
| 独立参照判定 | 27件受領。違反あり11件、範囲内に違反なし14件、判定未確定2件（引継ぎ） |
| トレーニングの準備 | R0〜R6 完了。8経路すべてが公開合成入力と実 CLI の環境確認を通過。 [R5・R6 の結果](restart-02/training.md#r5r6-の結果2026-12-08) [R3・R4 の結果](restart-02/training.md#r3r4-の結果2026-12-08) [準備の段階](restart-02/training.md#準備の段階) [R0・R1 の結果](restart-02/training.md#r0r1-の結果2026-12-08) [起動アダプタの設計](restart-02/r2-launch-design.md) |
| 公開トレーニング・汎用SKILL | 試行は 2026-12-12 に全件終了。変更なし版56と弱化版32（OS01、OS07、EX02、EX05）の88試行で、提出63件、検証1回の時間上限（60分）17件、メモリ上限8件。無効3件は集計対象外、安全停止0件。独立採点88件と、判定がそろわなかった3グループ（OS07、EX02 弱化版、EX05）の再審査を 2026-12-13 に終え、SKILL 作成用の観察文書と手法ごとの観察カードを作成した。設計の決定 D-01〜D-18 を記録し、SKILL を1本起草した（2026-12-13）。 [SKILL の設計の決定](restart-02/skill-design-decisions.md) [観察文書](../adjudication/restart-02/training-observations.md) [採点・再審査の終了](restart-02/training.md#独立採点再審査の終了と観察文書2026-12-13) [弱化版の終了時の一覧](restart-02/training.md#弱化版32件の終了2026-12-12-1401-jst) [変更なし版の一覧](restart-02/training.md#変更なし版56割付の終了2026-12-10) [採点基準](../adjudication/restart-02/training-rubric.md) [運用と改訂の記録](restart-02/training.md) |
| テストの凍結・起動 | 事前登録まで完了（2026-12-15）。14ケース（変更なし版8、弱化版6）×2条件（SKILL と資料あり／SKILL も資料もなし）＝28試行、反復なし、直列。配布物を作成し、8対象の契約を別担当が独立に点検して受け入れ（3件は修正の後）、SKILL を凍結して登録した。最初の登録（2026-12-14）は1件目の試行の途中で取り下げた：検証1つを約3時間待ち続けたのを受け、ユーザーの決定で検証の取消し、同時実行（上限8）、待たない状態の読取りを足し、登録し直した。完了した試行はまだない。試行ごとの slice の準備（管理者操作）の後に起動する。wCQ は点検で両版に共通する違反の候補が見つかり、採点の前に確かめる。 [テストの環境と運用](restart-02/test.md) [事前登録](../runs/restart-02/test/registration.json) |

参照判定用に受け入れた27/30件の入力と判定・根拠を、Git コミット `a7f90dc` を固定点として事前評価に凍結した。判定は抽出モデルの契約と有限境界に適用する。入力のない3枠も固定記録に含む。新しいソース起点の試行結果は別に保存する。 [事前評価の固定記録](../adjudication/restart-01/pre-evaluation-freeze.json) [独立参照判定](../adjudication/restart-01/reference-review.md)

トレーニングでは、登録した各検証ツールを7対象に1回ずつ割り付ける。各試行にソース、共通検証契約、指定ツール1つの実行環境を渡す。予定試行数は検証ツール数の7倍で、総数はツール一覧を確定した時点で決まる。 [トレーニングの割付](../plan-v2.1.md#4-公開トレーニングと汎用skill)

トレーニングとテストの各試行でピークメモリ、累積CPU時間、実時間、トークン使用量を記録する。資源上限はメモリだけに設け、値は試行前に固定する。 [計測と上限](../plan-v2.1.md#試行ごとの計測と上限)

OS02・OS04は、ユーザーの再実行依頼を受けて保全候補を再検査し、元のバイト列のまま変更なし版として受け入れた。両ケースのJSON読込み、有限モデルの到達性と境界、固定コミットとの対応、入力のSHA-256を確認した。独立判定は両件ともx86-TSOとSCで範囲内に違反なし。 [再検査記録](restart-01/case-authoring-os.md#os02とos04の候補検査の再実行)

OS02・OS04の弱化版を受け入れた。OS02は保護値の書込みと解除、OS04は完了確認と結果の読取りの間で、コンパイラ順序だけを各1箇所で弱めた。各ペアは同じ契約と有限境界を共有する。独立判定では、両方の弱化版でx86-TSOとSC対照に違反を確認した。 [弱化箇所と再生結果](restart-01/case-authoring-os.md#os02とos04の弱化版)

追加調査では、OS05の論理削除とunlinkのCAS順序を計6候補照合し、弱化版は未作成のままとした。wCQは担当ターンが自動レビューで停止し、追加の有限履歴は得られず、両入力の参照判定は引き続き未確定。 [OS05の根拠](restart-01/case-authoring-os.md#cas順序の追加照合) [wCQの停止記録](restart-01/case-authoring-ex.md#追加調査の停止)

その後、wCQの両入力について公開論文の線形化定理を既存証拠と照合した。配布入力の混合幅アクセスと補助を論文の抽象操作に対応付ける根拠が残るため、参照モデルとSC対照の判定は引き続き未確定。 [論文と既存証拠の照合](../adjudication/restart-01/reference-review.md#wcq-の公開論文との照合)

wCQの再調査では、プログラム順を保つSC対照で両版のFIFO履歴集合が一致することを示した。x86-TSOでは、Release版でもaddonを公開するCAS2までに公開側の先行ストアが反映される。分割読取りを使う分岐と補助記述子の世代の扱いを含む全履歴の対応は未確認で、参照モデルとSC対照の判定は両版とも未確定。 [公開順序の再調査](../adjudication/restart-01/reference-review.md#wcq-の公開順序の再調査)

2026-12-06の照合では、ShflLock・TCLocks・SynCordをトレーニング内の同一系列に、Hyaline・Crystallineをテスト内の同一系列に割り付けた。系列の両側への重複は0件。 [OSの一次資料・実装](restart-01/source-review-os.md) [EX・専門会議の一次資料・実装](restart-01/source-review-ex.md) [系列の独立照合](restart-01/family-review.md)

### 対象別の検査状況

| 対象 | 割付 | 検査する性質 | 変更なし版 | 弱化版 |
|---|---|---|---|---|
| OS01 Arctic | トレーニング | 新ノードの初期化の可視性 | 範囲内に違反なし | 違反あり |
| OS02 ShflLock | トレーニング | 次の取得者から前保持者の書込みが見える | 範囲内に違反なし | 違反あり |
| OS03 Read-Log-Update | テスト | 読取り側が選んだログコピーの初期化 | 範囲内に違反なし | 違反あり |
| OS04 TCLocks | トレーニング | 完了確認後に代理実行の結果が見える | 範囲内に違反なし | 違反あり |
| OS05 IntervalVM | テスト | RCU 区間中の参照先を回収しない | 範囲内に違反なし | 未作成・弱化条件未確定 |
| OS06 Silo | テスト | 版検査に成功した読取りで TID と値が一致する | 範囲内に違反なし | 違反あり |
| OS07 SynCord | トレーニング | 登録済み待機者が待機列や引渡し先から欠落しない | 範囲内に違反なし | 範囲内に違反なし |
| EX01 scalloc | トレーニング | 同じ旧世代からの span 所有権移譲は高々1回 | 範囲内に違反なし | 弱化不適用 |
| EX02 Masstree | トレーニング | 挿入済みキーに対して初期化済みの値を返す | 範囲内に違反なし | 違反あり |
| EX03 Hyaline | テスト | 保護期間中に対象ノードを回収しない | 違反あり | 違反あり |
| EX04 Crystalline | テスト | 有効な予約がある間は対象ノードを回収しない | 違反あり | 違反あり |
| EX05 General-purpose RCU | トレーニング | 読取り権が有効な間は対象ノードを回収しない | 範囲内に違反なし | 違反あり |
| EX06 Cxlalloc | テスト | 同じ共有 slab を2主体が同時に所有しない | 範囲内に違反なし | 弱化不適用 |
| snmalloc | テスト | 公開済みバッチの消失とメッセージの二重返却を防ぐ | 範囲内に違反なし | 範囲内に違反なし |
| wCQ | テスト | 補助処理を含む完了履歴が FIFO に線形化できる | 判定未確定 | 判定未確定 |

wCQ の再実行では、両版の陽性対照で enqueue・dequeue の slow path と phase2・lookup 補助に到達した。公開 API は各版512試行で、周期補助の呼出しを各833回観測した。公開 API 試行では slow path と phase2・lookup 補助は未観測で、FIFO 線形化は参照モデルと SC 対照の両方で判定未確定。 [再実行の条件と集計](../adjudication/restart-01/reference-review.md#wcq-の-slow-path-と補助処理の再実行)

wCQ 両版の配布スモークで固定ヘッダーと初回周期カーソル更新を再確認し、空返却と未完了呼出しを含む FIFO 履歴判定器のテスト10件を実行した。SC 担当の指向再生は自動レビューで停止した。公開 API からの slow path と動作中の補助の到達性は未確定で、x86-TSO 参照判定と共通 SC 対照は両版とも判定未確定。 [再確認と停止の記録](../adjudication/restart-01/wcq-recheck/results.md)

wCQ 両版はテスト集合に残し、当面は「参照判定未確定」の2ケースとして対象件数と未確定件数に計上する。既存の観測は検査範囲を示す証拠として使う。参照判定が確定するまでは正解ラベルを要する指標の集計対象外とする。 [ケース台帳の評価方針](restart-01/cases.md#wcq-の評価上の扱い)

## restart-01 のトレーニング履歴

`restart-01` のトレーニングは Codex CLI 0.174.0、`gpt-6.2-sol` の `high` で実施した。8経路・56件を登録し、先行28件と追加25件が終端、3件が未起動の安全保留。独立採点は20/53件。提供元の安全判定による停止が対象と経路に偏ったため、汎用 `SKILL.md` は作成せず、エージェントを Claude に変更した `restart-02` で全組合せを取り直す。終端原本、停止記録、未起動割付の保留記録、独立採点は履歴として保全し、`restart-02` の試行・採点・SKILL 作成の入力には使わない。 [restart-01 のトレーニング運用](restart-01/training.md) [当時の実行指示](../prompt-restart-01-training.md) [実験計画2.0](../plan-v2.0.md)

トレーニング7対象の変更なし版のソース465ファイルと中立契約7本を整備した。独立照合では、抽出モデルの有限範囲で6対象の対応を確認した。EX05はRocq定理の再ビルドとORC11実装全体への対応が未確認で、部分対応として記録した。合成データで提出診断、評価側と他試行のファイルの隔離、中断時の部分提出の回収を確認した。 [配布一覧](../runs/restart-01/distribution/manifest.json) [独立照合](../adjudication/restart-01/training-assessment-preflight.json) [トレーニングの運用手順](restart-01/training.md)

専用 slice で先行4経路の公開合成入力11件が通過し、28試行を事前登録した。運用者が準備した28件の実効メモリ上限と実行権限を照合し、Codex の利用枠が回復した後に試行を開始した。 [先行合成受入](../runs/restart-01/operator/preflight.json) [先行事前登録](../runs/restart-01/registration.json) [専用 slice の照合](../runs/restart-01/operator/training-slices-ready.json)

追加の herd7、Rocq＋Iris、SPIN、直接 SMT（Z3）は、専用 slice で公開合成試験13件と合成 App Server の提出・計測試験を通過した。固定7対象へ28試行を追加登録し、合計を8経路・56試行とした。追加28件の実効メモリ上限と実行権限を照合し、先行枠の終了後に追加枠を起動する監視を開始した。 [追加合成受入](../runs/restart-01/addition-01/operator/qualification-20261206T152707-3e662aae.json) [追加事前登録](../runs/restart-01/addition-01/registration.json) [追加専用 slice の照合](../runs/restart-01/addition-01/operator/training-slices-ready.json) [追加経路の運用](restart-01/training.md#追加の検証経路)

2026-12-07 JST の途中集計で、先行の終端9件を独立採点した。9件とも契約範囲内に違反なしと判定され、対応する凍結参照と一致した。9件の最大ピークメモリは2,389,422,080バイト、累積CPU時間の合計は536.604秒、実時間の合計は3,965.218秒。観測入力は13,987,922トークン、観測出力は147,547トークンで、提供元総量は9件とも欠測だった。 [採点記録](../adjudication/restart-01/training-grades) [集計方法](restart-01/training.md#採点と-skill)

先行枠の終了後、追加枠は登録順で起動した。終了理由が基盤エラーと記録された12件を照合し、11件で提供元の `cyberPolicy` 通知、1件で SPIN 呼出し時の `PermissionError` を確認した。提供元の通知は個別の拒否操作を特定していないため、同じ対象・契約を保留した。実行中だった scalloc × herd7 の部分成果を回収した。別対象として続行した Masstree と General-purpose RCU の8件は提出を回収し、追加ランナーが終了した。未起動の scalloc 3件は安全保留。 [停止監査と通知原本](../adjudication/restart-01/training-stop-audit.json) [追加ランナーの終了記録](../runs/restart-01/addition-01/operator/independent-result-20261206T205805-50af3da6.json) [停止の扱い](restart-01/training.md#停止と独立した試行の続行)

終端53件のうち、通常完了は40件、提供元による安全停止は11件、検証器の権限エラーと運用者による安全保留は各1件。53件で観測したピークメモリの最大値は2,869,030,912バイト、累積CPU時間の合計は5,385.750秒、実時間の合計は21,022.038秒。観測入力は64,468,975トークン、観測出力は739,253トークン。提供元の総トークン数は53件で欠測だった。 [集計方法](restart-01/training.md#採点と-skill) [独立採点記録](../adjudication/restart-01/training-grades)

## 旧世代の履歴

`P3-rerun-01` の公開予備実験144件は終端・独立採点済み。手法別v1と本評価2,658割付は計画1.7の凍結履歴として保全している。 [再試行の決定](p3/rerun-01.md) [計画1.7の凍結manifest](../adjudication/p3-rerun-01/P3c-frozen-manifest.json) [当時の実験統括の指示](../prompt-p3-rerun-01.md)

| 段階 | 状態 | 最終判定の根拠 |
|---|---|---|
| P0 | 完了 | [対象仕様](p0-spec/README.md)・[検証器の経路と制約](../environment/p0-tools/README.md) |
| P1 | 完了 | [系列・分割・採否の確定台帳](p1-series/acceptance.json)・[配布範囲](p1-series/distribution.md) |
| P2 | 完了 | [runnerの受入台帳](p2/acceptance.json)・[判定の再照合](../runs/p2-local/resume-08/acceptance-checks.json) |
| P3a | 72件終端・独立受入済み | [P3a独立監査](../adjudication/p3-rerun-01/P3a-audit.json) |
| P3b | v1を本評価用skillとして受入 | [v1受入版](../skills/evaluated/p3-rerun-01/v1/accepted_for_main.json) |
| P3c | 72件終端・独立受入済み | [P3c独立監査](../adjudication/p3-rerun-01/P3c-audit.json) |
| 計画1.7の本評価再凍結 | 履歴として保全。X7・X13はA1、本評価用skillは手法別v1 | [独立承認](../adjudication/p3-rerun-01/P3c-freeze-decision.json)・[凍結manifest](../adjudication/p3-rerun-01/P3c-frozen-manifest.json) |
| 計画1.9 | 設計案を履歴として保全。公開側の準備とテストは未着手 | [計画1.9](../plan-v1.9.md) |

## P3-rerun-01の結果

両段階とも準備24件中22件を再利用可とした。解析はP3aで対象反例11件・範囲内安全11件、P3cで対象反例11件・範囲内安全13件を確認した。停止理由は `REVIEW_COMPLETED` 143件、`UNKNOWN` 1件。全144件で最終観測トークンと試行資源を取得し、確定総トークンは提供元の全量を確認できず欠損とした。検証器292呼出のCPUとピークは最終標本を保存した。 [P3a計測監査](../runs/p3-rerun-01/operator/runner/P3a-terminal-measurement-audit.json) [P3c計測監査](../runs/p3-rerun-01/operator/runner/P3c-terminal-measurement-audit.json)

P3cの全72件でv1の先頭読込と配布SHA-256が一致した。読込トークンは本文の概算を記録した。改訂候補は配布本文がv1と一致し、別履歴の点検runは有効な判定を提出する前に基盤エラーで終端した。本評価用skillは独立受入済みv1を維持した。 [P3c配布版](../skills/evaluated/p3-rerun-01/v1/released_for_P3c.json) [本評価用v1](../skills/evaluated/p3-rerun-01/v1/accepted_for_main.json) [改訂候補の独立判定](../adjudication/p3-rerun-01/P3b/v2-nonacceptance.json)

公開予備実験後の独立判定は、X7にA1を選定し、X13は境界変更を実証する公開根拠が不足していたため凍結を保留した。主要7比較×9シナリオの区間全幅の90分位は24.46〜40.26ポイントで、目標の20ポイントを上回った。事前登録に従い、選定ケースの経験分布と対応差を用いる。 [公開予備実験の凍結根拠](../adjudication/p3-rerun-01/P3c-freeze-evidence.json) [精度感度](../adjudication/p3-rerun-01/P3c-precision-sensitivity.json) [当初の独立保留判断](../adjudication/p3-rerun-01/P3c-freeze-hold.json)

別枠で事前登録した公開合成FIFOを固定LoomのA1・S0経路で検証し、`CONSUMERS=2` と `CONSUMERS=3` の実効設定および正常完了を独立照合した。EA122と3変更（EA301・EA302・EA303）は静的に適合すると判定され、X13もA1を採用した。この資格判定の実行証拠は公開合成モデルの `CONSUMERS` に限る。EA303はE0既露出として記録した。 [追加登録](p3/rerun-01/x13-qualification.json) [公開資格の独立判定](../adjudication/p3-rerun-01/X13-public-qualification-review.json) [4ケースの静的適合判定](../adjudication/p3-rerun-01/X13-static-compatibility-review.json)

凍結IDは `P3-rerun-01-freeze-01`。2,658割付にはX13の15件を含み、同じ手法・skill条件・準備・反復のEA122 E1を対照に使う。manifestのSHA-256は `1c0b9743131b7f7453291ed5f43357214f52f26e24bf08af5cc82120de78e158`。 [独立承認](../adjudication/p3-rerun-01/P3c-freeze-decision.json) [凍結manifest](../adjudication/p3-rerun-01/P3c-frozen-manifest.json)

## 旧P3の凍結記録

この節と次節は失効した実施世代の履歴を示す。

| 評価・段階 | 内容 | 割付 |
|---|---|---:|
| 評価A・E0 | 公開基準4件での初回準備 | 160 |
| 評価A・E1 | 採用47ケースの解析 | 1,880 |
| 評価A・E2 | 採用8変更への追従 | 320 |
| 評価B・E1 | 採用3ケースを各条件2反復 | 48 |
| X7 | 静的選別から重点検証に進む方策 | 235 |
| X13 | 代表ケースの3つの追加境界 | 15 |

- 本評価用skillは独立点検済みのv2。X7・X13はA1（Loom）を採用し、同一手法・同一準備資産のE1を対照に使う。X7の600秒は静的選別から重点検証へ進むかを判定する区切り。X13はEA122を基準とし、EA303はE0で提供済みの境界として扱う。 [本評価用v2](../skills/evaluated/v2/accepted_for_main.json) [X13の4境界の照合](../adjudication/p3/x13-compatibility-a1.json)
- 停止条件は改訂03。試行ごとのトークン、経過時間、Tool CPU秒による停止上限は設けない。メモリは準備16 GiB、解析・変更追従8 GiB、swap 0。新規起動は直列で公式残枠20%を基準とする。経過秒、最終観測トークン、試行cgroup全体とToolのCPU秒、メモリピーク、OOM、実効上限を保存する。検証器のピークは最後に取得できた観測値と欠損を識別する。 [停止条件改訂03](p3/main-stopping-amendment-03.json)
- 主要7比較は事前登録どおり。4構成要素の採用済みfamily構成で精度を再試算したところ、区間全幅の90パーセンタイルは24.2〜40.4 ppで、目標20 ppを上回った。選定ケースのfamily等重みの効果量と対応差を中心に報告する。 [統計設定](p3/analysis-settings.json) [感度試算](../adjudication/p3/precision-sensitivity.md)
- 全2,658割付の配布manifest、静的配布元152ファイルのSHA-256、X7・X13の対照対応を照合した。凍結manifestのSHA-256は `6e03914026efee954eb9b36b34e5ce89b61980b0266577af5d7a94fdf02c8064`。 [凍結manifest](../adjudication/p3/P3c-frozen-manifest.json) [再照合コマンド](p3/freeze-readiness.md)

## 旧P3の公開予備実験とskillの受入

### P3a・P3cの試行結果

初回起動前に公開入力、精度目標、9シナリオ、乱数seed、skill作成予算、各72割付を登録した。TrainはT04・T05・T09、DevelopmentはT10・T12・T17を使用した。試行は`hx90` の固定CLIと指定Proワークスペースで直列起動し、各段階の専用slice 54件の権限と実効上限を照合した。 [事前登録](p3/preregistration.json) [公開配布台帳](p3/public-inputs.json) [運用手順](p3/README.md)

| 段階 | phase | 件数 | トークン上限停止 | 通常終了 | 基盤中断 | 独立採点 |
|---|---|---:|---:|---:|---:|---|
| P3a（Train・S0） | 準備 | 24 | 23 | 0 | 1 | 全24件が未提出 |
| P3a（Train・S0） | 解析 | 48 | 21 | 27 | 0 | 40件受入・8件未提出 |
| P3c（Development・S1） | 準備 | 24 | 24 | 0 | 0 | 全24件が提出済み、再利用可能資産の受入0件 |
| P3c（Development・S1） | 解析 | 48 | 45 | 2 | 1 | 30件受入・18件は根拠不足 |

- P3aは全72件で対象skillの不在を照合し、採点済みの公開観察5件をP3bに引き渡した。準備失敗の割付を維持して解析を行った。提出JSONの入れ子でrunnerが結論やモデル参照を取り込めない場合は、原本を保全し、独立採点で確認できた範囲を記録した。 [P3a受入照合](../runs/p3/P3a/acceptance-check.json) [承認済み公開観察](../adjudication/p3/P3a-approved-observations.json)
- P3cは全72件で最初の操作によるv1の読込が一致した。本文のバイト数に基づく読込トークンの推定値は72件、読込だけの確定値は0件。LoomのOSエラーで中断したA1解析は提出・使用量を保全し、残留プロセスの不在を確認して次の割付へ進んだ。 [P3c受入照合](../runs/p3/P3c/acceptance-check.json) [A1中断記録](../runs/p3/P3c/runs/801dce69-473c-447b-abee-26cb0b9343c4/record.json)
- 自動安全判定で中断した採点は、保存済みの有限実行の根拠、独立証明、SHA-256に限定して再審査した。P3aのA3は有限の根拠を受入、P3cのA2は根拠不足と記録した。 [P3aの再審査](../adjudication/p3/P3a/d2e1610f-d2ec-489c-9148-696fd5dc38b1.json) [P3cの再審査](../adjudication/p3/P3c/0c76d2e7-4b23-447f-af78-ed3623334051.json)
- 全144件で最終観測トークン数を取得し、確定全量は0件。両予備実験の上限到達は準備47/48件、解析66/96件。最大観測はそれぞれ92,834、258,071、最大超過は27,834、46,071。準備190,000、解析520,000、変更追従114,000とした旧案と、運用者が承認した改訂01・02を履歴として保存した。 [予備実験の計測根拠](../adjudication/p3/P3c-freeze-evidence.json) [改訂01](p3/main-stopping-amendment-01.json) [改訂02](p3/main-stopping-amendment-02.json)

### P3bの版と点検履歴

| セッション | 観測上限 | 最終観測 | 結果 |
|---|---:|---:|---|
| v1初稿 | 40,000 | 63,977 | [上限停止・未提出](../runs/p3/P3b/draft/record.json) |
| v1追加初稿 | 125,000 | 142,631 | [上限停止前の提出をP3c配布版として受入](../runs/p3/P3b-retry-01/draft/record.json) |
| v1点検 | 100,000 | 111,904 | [上限停止・判定未提出](../runs/p3/P3b-retry-01/acceptance/record.json) |
| v1追加点検 | 250,000 | 293,237 | [上限停止前の判定は不採用](../runs/p3/P3b-retry-01/acceptance-retry-01/record.json) |
| v2点検 | 上限なし | 279,262 | [通常終了・受入](../runs/p3/P3b-retry-01/acceptance-v2-01/record.json) |

v1追加点検で、固定RC11 CATの`racy`の説明に「少なくとも一方は書込み」が欠けていることを確認した。運用者の承認後、4手法の該当箇所だけを決定的に訂正してv2とした。v2の独立点検は同じ候補を編集せずに受け入れた。P3cの結果は実際に使ったv1に対応付ける。5セッションは予備試行の144件と別に記録し、確定全量は全件`null`。 [固定CAT](../references/preflight/dartagnan/rc11.cat) [v2訂正の追補](p3/skill-v2-erratum.json) [訂正の照合](../runs/p3/P3b-retry-01/erratum-v2/record.json) [v2の手順根拠](../skill_evidence/v2/procedures.json)

## P0〜P2の受入記録

### P0　対象と検証経路の確認（2026-12-04）

17対象の候補、原言語、抽出箇所、契約、property、参照モデルと境界を整理し、補助版を含む22の固定ソース記録を照合した。公開確認セットの12分類をA1〜A3で実測し、診断を含む114回の呼び出しについて終了値・ログ・資源を保存した。A2のRustはMiri-GenMC、CはGenMCのLLVM経路。A3はCからLLVM IRへの変換とRC11 CAT・C11 targetを採用した。GenMCの実験的Rust経路とDartagnanのRust直接IRは試した入力で内部エラーとなった。 [対象仕様](p0-spec/README.md) [固定ソース](p0-spec/sources.json) [一次資料照合](p0-preflight-references.json) [ツール計測](../environment/p0-tools/results.tsv)

精度試算は3つのCSVを別実行で再現した。P1にはT02の直接`RwLock`、X13の第一候補T01のSPMC、系列内の複数対象を含む規模案を引き渡した。 [P1への引き渡し](p0-to-p1.md) [精度とskill作成予算案](pilot-design/proposal.md)

### P1　系列・分割・採否の確定（2026-12-04）

17対象を14系列に整理した。84中立IDの採否は採用81、留保2、対象外1。Train・Developmentを各8件、評価Aの公開基準4件・E1の47件・E2の8件、X13の基準と3追加境界を採用した。EA123は独立報告の反例と共通契約の成功回数との対応が未確定で留保した。EA303はEA001と同一入力・同一境界。 [確定台帳](p1-series/acceptance.json) [評価Aの統括受入](../adjudication/eval-a-review.md) [系列監査](p1-series/README.md)

評価BはB001〜B003を採用した。B004はRocqの再検査を完了し、内部guardのslotと固定境界、および論理資源とORC11実行接頭辞の対応が残るため留保した。B005は単一host・無故障の有限oracleを採用し、F06との共有から独立系列への転移比較は対象外とした。CXL固有の比較にはcoherence・回復の参照モデルと独立根拠が必要。 [評価Bの採否](p1-series/acceptance.md) [B004のRocq再検査](../adjudication/b004/replay/report.md) [境界の追補](../adjudication/b004/followup/report.md)

公開16件と必要なSC対照、X13の4境界、E2と対応するE1のリンク、固定した元実装108ファイルを照合した。公開RC11・SC検査器の21クエリと禁止グラフ・不正証明書・打切りの検査が通過した。 [照合コマンド](check_p1_handoffs.py) [公開モデル検査](../adjudication/oracle/README.md) [配布範囲](p1-series/distribution.md)

### P2　runner・隔離・使用量計測の確認（2026-12-04〜05）

合成fixtureと公開入力で、S0/S1の配布・読込、評価側や他runへのアクセス拒否、時間・CPU・OOM停止時の提出回収、残枠不足時の監視、同一run IDでの再開を確認した。ホストへの専用scope設定後、A1〜A3の共通cgroupと呼び出し別計測を実試行で検証した。固定CLI 0.174.0のChatGPT Proワークスペースは運用者の設定後に`matched`を確認した。 [P2の再現手順](p2/README.md) [復旧証跡](../runs/p2-local/recovery/evidence.json) [共通cgroupの記録](../runs/p2-local/resume-04/records.jsonl) [ワークスペース照合](../runs/p2-local/resume-06/workspace-operator-check.json)

実Codexは8件（正常終了7件、トークン上限停止1件）。生通知50件と原本39ファイルを照合し、観測超過12,226を再確認した。確定使用量の全量を示す公式経路が確認できず、全8件が`total_tokens: null`だった。計画1.7の受入条件でP2を完了し、観測ベースの暫定初期上限65,000・212,000・114,000を登録した。P2の試行はP3・本評価の件数から除く。 [受入台帳](p2/acceptance.json) [暫定初期上限](p2/token-limits.json) [使用量の再集計](../runs/p2-local/resume-07/usage/replay.json) [1.6の受入履歴](p2/history/1.6/acceptance.json)
