# コーディングエージェントによる弱メモリ並行プログラム検証の比較評価：実験計画

- 文書版：1.1
- 作成日：2026年12月3日
- 対象：Rustメモリアロケータ wf_alloc、および同期プリミティブ awkernel_sync
- 最終成果：日本語の学術論文、再現用の実験資産、採点根拠、計測データ、実験結果に基づく弱メモリ検証用SKILL.md
- 英語化：日本語論文の主張・結果・参考文献を確定した後に翻訳
- 実施状態：計画立案と一次資料の確認。実装、ツールのビルド、本評価は未実施
- 数値の扱い：ケース数・試行数・予算は予備実験開始用の採用案。本評価の正解情報を開示する前に最終値を固定する
- SKILL.mdの位置付け：公開ケースの実験結果から評価用の版を作成し、未使用ケースで効果を測定した後に研究成果物として公開する

## 1. 研究目的

同一のコーディングエージェントが異なる検証手法を利用したとき、弱メモリモデル下のRust並行プログラムについて、どの程度の不具合検出と正当性の検証を達成できるかを比較する。

工数の主指標は、エージェントとその配下のエージェントが消費した推論費用、トークン、ツール計算資源、経過時間とする。初回準備、ケースごとの解析、実装変更への追従、検証手順をSKILL.mdへまとめる作業を分けて測定する。

主比較は、エージェントによる静的コード解析、Loomを利用する解析、GenMC系を利用する解析、Dartagnanを利用する解析の4手法と、弱メモリ検証用スキルの有無を組み合わせた8条件とする。エージェントによる仕様理解、解析メモ・harness作成、モデル化、ツール操作、結果解釈を含む作業工程を評価する。検証エンジン単体の探索性能は、受入済みの固定harnessを利用する補助実験で測定する。

論文では、次の成果を提示する。

1. 対象実装、検証する性質、メモリモデル、境界、仮定を明示した評価ケース集合。
2. エージェント作業量を含む、検証手法ごとの検出力・誤判定・未判定の比較。
3. 生成された検証資産の妥当性と、実装への対応を評価する手順。
4. 初回構築と変更追従を含む継続利用時の費用分析。
5. 弱メモリ特有の失敗要因と、各手法を組み合わせる際の知見。
6. 公開ケースの実験結果から作成し、独立したケースで効果を評価した弱メモリ検証用SKILL.md、およびその作成根拠と適用範囲。

研究の一般化範囲は、固定したエージェント構成、ツール版、選定した実装とケース集合とする。広い種類のOS・アロケータ・言語モデルへの一般化は、追加対象による追試で検討する。

## 2. 研究課題と主要評価項目

| ID | 研究課題 | 主な評価項目 |
|---|---|---|
| RQ1 | 同じケース解析予算で、各条件はどの種類の不具合を検出できるか | 確認済みバグ検出率、種類別検出率、誤警報率、誤った安全判定率 |
| RQ2 | エージェントは各手法の解析・検証資産をどの程度の作業量で準備できるか | 準備成功率、準備費、モデル・実装の対応、失敗理由 |
| RQ3 | 予算、スレッド数、操作数、再利用回数によって結果はどう変化するか | 費用に対する検出率曲線、検証完了率、CPU時間、最大メモリ |
| RQ4 | 実装変更後に、検証資産をどの程度の作業量で維持できるか | 更新成功率、更新費、再検証費、修正対象 |
| RQ5 | 静的解析による対象選別と検証ツールの組み合わせは有効か | 追加で検出できたバグ、選別による見逃し、総費用 |
| RQ6 | 各結果は、どの意味論・仮定・実装範囲に対する保証となるか | 反例の根拠、探索境界、証明の量化範囲、外部仮定 |
| RQ7 | 実験から作成したSKILL.mdにより、検証能力と作業量はどう変化するか | 手法ごとのskill導入差、平均差、誤判定・資産妥当性・費用の変化 |
| RQ8 | SKILL.mdの効果は検証手法・構成要素・作業段階によって異なるか | 手法との交互作用、初回準備・解析・変更追従別の差 |

主要な条件間比較は、最大予算における各手法内のskill有無の4比較と、skillを追加しない条件での各ツール手法と静的解析の3比較、計7比較に固定する。Skill平均効果はこの4比較の事前指定した要約とする。Skillありでのツール間差、手法とskillの交互作用、途中の予算checkpoint、別モデルの比較は副次解析とする。

仮説は「ツールの利用によって検出率や誤判定率が変化する」「初回準備費と再利用費の関係が手法ごとに異なる」「実験知見を手順化したskillが検証能力と費用を変化させる」とし、差の方向・大きさを実測する。

## 3. 対象と仕様の確定

### 3.1. 対象リポジトリ

| 対象 | 一次資料 | 実験準備時に固定するもの |
|---|---|---|
| wf_alloc | [公式リポジトリ](https://github.com/ytakano/wf_alloc) | commit、Cargo.lock、feature、対象CPU、サイズ・スレッド数等の定数 |
| awkernel_sync | [公式リポジトリ](https://github.com/tier4/awkernel_sync) | commit、feature、ホスト用経路、カーネル用経路、割り込み処理の扱い |
| Rustのatomic意味論 | [標準ライブラリ公式文書](https://doc.rust-lang.org/std/sync/atomic/) | Rust版、LLVM版、orderingとデータ競合の解釈、利用するメモリモデル |

ブランチ名による参照は探索時の入口とする。実験に用いたソース、文書、依存関係、CATファイル等はcommitまたはdigestで固定し、論文のartifactに対応表を含める。

### 3.2. 主評価の構成要素

主評価の初期候補は次の3構成要素とする。

| 構成要素 | 主な安全性の課題 | 構成例 |
|---|---|---|
| MCS Lock | 排他性、保護データの引継ぎ、ノード公開、enqueueとunlockの競合 | 2〜3 threads、各1〜2回の取得、ノード再利用 |
| RwLock | reader/writerの分離、保護データの可視性、状態更新 | 2 readers＋1 writer、2 writers＋1 reader |
| SPMC span list | spanの重複取得、所有権保存、公開、世代付きheadと再利用 | 1 producer＋2 consumers、2〜4 spans |

SPMCでは論理的なCAS2を利用した契約モデルと、実際のCAS2バックエンドを評価する課題を分ける。主評価に含めるには、ソースとモデルの対応、成功・失敗時ordering、spurious failure、ポインタ・世代番号の表現を明示して受入確認を通過させる。

予備実験でSPMCの課題仕様・独立した正解・実装対応を確立できない場合は、あらかじめ指定した代替対象であるhuge slotのclaim/release状態管理を主評価に採用する。変更は本評価開始前に行い、理由と初期候補の適用可能性結果を報告する。特定のツールだけがSPMCに対応できない場合は、SPMCを維持してその条件の非対応を記録する。

### 3.3. 追加評価の構成要素

- SpinLock：排他性とデータ可視性の小さな確認用対象。
- Remote free：blockの所有権、公開、回収、再利用、保存則。
- Helping：要求の世代更新、応答の競合、二重譲渡、取りこぼし。
- Huge slot：claim/releaseの競合と所有権。
- CAS2バックエンド：atomicity、ordering、失敗時の挙動。
- InterruptGuard：CPUローカル状態、ネスト、復元、ロックとの組み合わせ。
- Allocator全体：構成要素の結合、許容される割り当て失敗、静止状態と実行途中の不変条件。

### 3.4. 構成要素ごとの契約

各構成要素について、次を契約文書に記録する。

1. 呼び出し側が満たす前提：token、ノード寿命、同時利用者、初期化、alignment等。
2. 成功時に保証する結果。
3. 許容する失敗、一時的な未観測、保持・回収の条件。
4. 所有権・資源保存の不変条件。
5. 同期によって可視化されるデータ。
6. 進行性と、それに必要なスケジューラ・メモリ・primitiveの仮定。
7. 線形化可能性など、採用する抽象仕様との関係。

wf_alloc 0.1.2の[公式Rustdoc](https://docs.rs/wf_alloc/0.1.2/wf_alloc/)はremote_mpscをnon-linearizableなremote free-listとして説明している。Remote freeの評価では、この契約を確認して所有権保存・公開・回収条件を設定する。線形化可能性を要求する対象は、対象自身の仕様がそれを要求する場合に限定する。[R01, R13]

ロックの排他性と保護データの可視性は個別のpropertyとして扱う。Allocatorの有限ステップでの終了、許容される割り当て失敗、要求の充足、資源保存も個別に扱う。

## 4. 比較する手法と一次資料

### 4.1. 主比較の4手法

| ID | 条件 | エージェントに許可する主要な操作 | 一次資料 |
|---|---|---|---|
| A0 | 静的コード解析 | ソース・仕様・固定資料の閲覧、検索、推論、解析結果の記述 | [LLMによる並行プログラム分析の先行研究](https://arxiv.org/abs/2501.14326v2) |
| A1 | 静的解析＋Loom | 上記に加え、計装、harness作成、モデル探索、反例解析 | [Loom公式](https://github.com/tokio-rs/loom) |
| A2 | 静的解析＋GenMC系 | 上記に加え、選定したRust/MIR/LLVM経路によるモデル検査 | [GenMC公式](https://github.com/MPI-SWS/genmc)、[Miri-GenMC公式文書](https://rust.googlesource.com/miri/+/refs/heads/master/doc/genmc.md) |
| A3 | 静的解析＋Dartagnan | 上記に加え、変換、CAT・target・boundの設定、SMTによる検査 | [Dartagnan公式](https://github.com/hernanponcedeleon/Dat3M) |

全条件で静的コード解析を利用できる。ツール条件でもエージェントが独自に不具合を発見した場合は記録し、その根拠が静的論証、ツール生成の反例、両者の組み合わせのどれかを分類する。

A0にはファイル読み取り、ディレクトリ一覧、コード検索、固定文書検索、結果出力の操作を提供する。対象コードの実行や検証器の呼び出しは、実験runnerの権限で制御する。各条件で利用可能な操作はプロンプトと実行環境の両方で一致させる。

A1〜A3の主実験では、指定した検証ツールと必要なコンパイラ・変換器を利用できる。通常テスト、Miri、別のモデル検査器を併用する構成は追加条件として識別する。

### 4.2. A2の経路選定

予備実験中に、次の順序で適用可能性を確認する。

1. Miri-GenMCによるRust実装の実行。
2. GenMCの実験的Rust/LLVM経路。
3. 明示的な実装対応を持つ抽出モデル。

経路は、インストール可能性、対象操作の受理、意味論の保持、反例の追跡可能性という技術的条件で選ぶ。隠した本評価ケースの検出率を経路選定に使用しない。

主評価のA2には一つの経路を固定する。構成要素ごとに経路が異なる必要がある場合は、経路を条件IDと集計の層に含める。複数の経路を独立した検証エンジンとして数えない。

Miri-GenMCの公式文書には、開発中であること、手動ビルド、harness形式、メモリ再利用、borrow tracking、weak CASの設定に関する制約が記載されている。実験に採用する版でその状態を再確認し、smoke testの結果を保存する。[R05]

### 4.3. A3の入力経路

Dartagnanの公式文書はLLVM IR、litmus等の入力とコンパイルパイプラインを説明している。対象のRust実装を受理できるかを、intrinsic、ランタイム、ポインタ表現、非atomicアクセスを含めて予備実験で確認する。[R07]

RustからLLVM IRを生成する経路、抽出したC等のモデルを入力する経路を区別する。手書きモデルを使う場合は、その構築費・更新費・実装対応確認を作業量に含める。メモリモデルと内部のtarget設定の対応も記録する。

### 4.4. 目的別の追加手法

| 手法 | 追加実験の役割 | 一次資料 |
|---|---|---|
| 通常のMiri | Rustの動的UB検査、aliasing、再利用に関する補助評価 | [公式リポジトリ](https://github.com/rust-lang/miri) |
| 実機ストレステスト | 実際のコンパイラ・CPUでの再現性 | 両対象リポジトリ、固定したコンパイラ・CPU情報 |
| herd7 / litmus7 | CAS2や公開操作のISA litmus、モデルと実機の対応 | [herdtools7](https://github.com/herd/herdtools7)、[Herding Cats](https://doi.org/10.1145/2627752) |
| AMC / VSync | 待機ループの終了性、必要なordering | [vsyncer](https://github.com/open-s4c/vsyncer)、[VSync論文](https://doi.org/10.1145/3445814.3446748) |
| RELINCHE | 呼び出し回数を制限した抽象仕様とのrefinement | [論文](https://doi.org/10.1145/3704906)、[著者artifact](https://zenodo.org/records/13992580) |
| Rocq＋Iris/iRC11 | 所有権、不変条件、量化した範囲での証明 | [Iris](https://iris-project.org/)、[RustBelt relaxed memory](https://plv.mpi-sws.org/rustbelt/rbrlx/) |
| 静的解析から重点検証へ進む構成 | 候補選別の費用削減と見逃し | 本計画の追加実験X7 |

VSyncの公開実装はGenMCやDartagnanをバックエンドとして使用する。VSync、GenMC、Dartagnanの結果を照合する際は、実際に共有するエンジンとメモリモデルを明示する。[R09]

### 4.5. SKILL.mdの有無を組み合わせた8条件

| 手法 | S0：対象skillを追加しない | S1：実験から作成した対象skillを利用 |
|---|---|---|
| 静的コード解析 | A0-S0 | A0-S1 |
| Loom | A1-S0 | A1-S1 |
| GenMC系 | A2-S0 | A2-S1 |
| Dartagnan | A3-S0 | A3-S1 |

主実験では、S1の初回準備・ケース解析・変更追従を通して同じ凍結版のskillを利用する。したがって、測定対象は検証工程全体へのskill導入効果である。解析時だけに手順を与える効果は、同じ準備済み資産を両条件へ与える追加実験X9で調べる。

全条件に同じ対象仕様、一次資料、メモリモデルの説明、結果schemaを与える。モデル、予算、ツール権限、エージェント数も固定する。S1には、公開ケースの観察から整理した実行順序・判断基準・確認手順を追加する。主実験のskillは手順本文と共通資料への参照から構成し、専用スクリプトや完成済みharnessの追加は別の介入条件にする。

S1は開始時に対象SKILL.mdを明示的に読み込み、そのhash、読込時刻、利用した参照ファイルを記録する。読み込みに要したtokenと時間を各試行の予算へ含める。S0では対象skillを環境・メタデータ・会話履歴から分離し、その他の常設指示は全条件で固定する。Skillを配置しただけの状態、読み込んだ状態、手順に従った状態を区別して記録する。

A0-S1が実施するのは許可された静的読解・推論の手順である。Skillの内容は実験runnerの権限と一致させる。対象skillの利用に失敗した試行も、割り当てたS1条件の結果に残す。

### 4.6. 実験結果からSKILL.mdを作成する手順

1. 本評価ケースと正解を隔離した状態で、公開ケースに対するS0予備実験を行う。
2. 反例の正誤、orderingの読み違い、実装とモデルの乖離、無効なharness、保証範囲の誤認、反復作業の費用を観察する。
3. 複数ケースへ適用できる手順を抽出し、各手順に公開run・失敗機構・一次資料の根拠を対応付ける。
4. 評価用SKILL.mdを作成し、公開ケースに対するS1予備実験で曖昧さ・過剰な作業・権限との整合を確認する。
5. 本評価開始前にskill本文・参照資料・操作資料・採点基準を凍結する。作成者には本評価の正解・注入箇所・参照反例を渡さない。
6. 未使用の本評価ケースで8条件を比較し、検出力・誤判定・費用への影響を測定する。
7. 評価した版と同じ内容を、検証済みの研究成果物として公開する。本評価から得た改善を加えた版には新しい版番号を付け、その効果を主張する場合は新たな未使用ケースで評価する。

公開ケースに対するS0とS1の差は、skill開発時の観察値として扱う。一般化性能の主要結果には未使用ケースの結果を用いる。Skill作成前に本評価集合の分割と情報隔離を確定する。

手順の候補には、仕様の確定、共有アクセスの一覧化、happens-before等の順序関係の確認、CAS成功・失敗の区別、所有権と再利用、harnessの受入、反例の独立確認、保証範囲の記述を含める。最終的な内容と分量は公開実験の証拠に基づいて決める。特定ケースの答え・修正差分・隠した評価用データはskillへ含めない。

成果物の形式には[Agent Skills specification](https://agentskills.io/specification)を参照する。Skill有無の同一課題での比較、履歴の分離、版固定、token・時間の記録は[公式評価ガイド](https://agentskills.io/skill-creation/evaluating-skills)を参考にする。これらの資料は形式と評価手順の資料であり、今回の検証能力向上の実証は本実験で行う。[R18, R19]

本研究が評価するのは、経験から作成した手順内容とその提供方法の組である。ファイル名やMarkdown形式だけの効果を主張する場合には、同じ内容を通常の指示文として与える対照実験を設ける。

## 5. メモリモデル・実装対応・保証範囲

### 5.1. 三つの評価層

| 層 | 主な対象 | 結果に付ける情報 |
|---|---|---|
| 言語・プロトコル層 | atomic操作、非atomicデータ、所有権、assertion | 対象意味論、プログラム、property、入力・実行境界 |
| ISA層 | CAS2、load/store、fence、LL/SC | ISAモデル、命令列、CPU機能、alignment、許容結果 |
| 定理・契約層 | 不変条件、抽象仕様、進行性、合成 | 量化範囲、仮定、証明対象言語、実装との対応 |

主評価の参照モデルはRC11を第一候補とし、予備実験で固定する。Rustの公式atomic文書はC++20に基づく規則を説明しているため、RC11での結果とRust全体についての主張の対応を明記する。モデル名の一致だけを根拠に実行集合の一致を仮定しない。[R03]

各ツール・入力経路について、抽象化の対応を含めて、探索する実行集合が参照範囲を包含するか、一致するか、部分集合か、関係未確定かを記録する。ツール内部の探索完了と、参照範囲の検証完了は別の指標にする。既知の実行の欠落がある経路では、その影響を除外できる根拠がある範囲に限定して保証を記載する。Loom等の対応機能の制約もこの判定へ含める。[R04]

### 5.2. 実装対応の分類

各結果に以下の属性を付ける。この分類は保証の強さを一列に順位付けするものではなく、検証した対象を表す。

- SOURCE：対象Rust実装を直接利用する。
- INSTRUMENTED：atomic、thread、UnsafeCell等の計装を施した実装を利用する。
- EXTRACTED：ソースとの対応表を持つ抽出モデルを利用する。
- CONTRACT：CAS2等のprimitiveの契約を仮定する。
- ISA：具体的な命令列を利用する。
- LOGIC：形式化した言語・意味論に対する論理的な証明を利用する。

一つの結果に複数の属性を付けてよい。たとえば、SPMC実装を計装しCAS2の契約モデルを使う結果にはINSTRUMENTEDとCONTRACTを付ける。

実装対応表には、共有変数、アクセス幅、ordering、分岐、CASの成功・失敗、ポインタ・世代番号、再利用、待機、初期化を記載する。

### 5.3. 進行性の扱い

次の主張を別々に記録する。

1. 指定した有限構成・操作列についての安全性。
2. 公平性の仮定の下での待機終了、deadlock freedom等。
3. 抽象atomic操作を単位に数えた操作全体のステップ上限。
4. Atomic primitiveを実装する命令列の進行性。
5. 物理時間としてのWCET。

Rustの標準atomic操作には一般のwait-free保証がない。wf_allocの上位コードの有限ループを調べる評価と、各primitiveの実装上の進行性を調べる評価を分ける。[R03]

スレッドの公平性、メモリの公平性、ロック所有者が解放する前提をそれぞれ明記する。公平性に関する既存の証明artifactを再利用するときは、artifactが機械化している定理と仮定を確認する。[R10]

## 6. ケース集合

### 6.1. ケースの単位

一つの評価ケースを次の組で定義する。

    case = (
        source_snapshot,
        property,
        reference_memory_model,
        thread_and_object_parameters,
        execution_bounds,
        assumptions
    )

同じソースでもモデルやpropertyが異なれば、別の評価条件となる。ソース全体についての無条件な正誤ラベルは付けない。

### 6.2. 集合の構成

| 集合 | 初期規模 | 用途 |
|---|---:|---|
| メモリモデル確認セット | 12の小テスト | ツールの設定と挙動の確認 |
| 公開の構築用セット | 3構成要素×4ケース＝12ケース | harness・モデル作成と予備実験 |
| 隠した本評価セット | 3構成要素×12ケース＝36ケース | 主な検出力比較 |
| 変更追従セット | 3構成要素×2変更＝6変更 | 維持コストの比較 |
| 未確定・実装全体の探索セット | 件数を別記 | 新規不具合の探索、適用限界の分析 |

本評価の12ケース／構成要素は、確認済みの違反あり8ケースと、指定範囲で違反なしの4ケースを初期目標とする。違反ありはorderingの問題と状態管理・所有権・再利用等の問題を含める。各構成要素に適した不具合を採用し、ラベル付けできないケースは未確定集合へ移す。

ケース数の調整は、独立した正解を確立できるか、重複した機構に偏っていないかに基づいて本評価前に行う。各ツールの検出結果をケース採否の基準に使用しない。

### 6.3. メモリモデル確認セット

初期セットには次の機構を含める。

1. Message passing。
2. Store buffering。
3. Load buffering。
4. IRIW。
5. Acquire/Releaseによる公開。
6. Release sequence。
7. Acquire/Release fence。
8. SeqCst操作とfence。
9. CAS成功時ordering。
10. CAS失敗時ordering。
11. Weak CASのspurious failure。
12. 再利用を伴う世代付き状態、または非atomicデータとの同期。

期待する許容・禁止結果はモデルごとに設定する。確認セットの成功はメモリモデル実装全体の同値性の証明を意味せず、設定誤りと既知の意味論上の差を検出する証拠として扱う。

### 6.4. バグの作成と分類

| 分類 | 変更・課題の例 | 正解確認で必要なこと |
|---|---|---|
| Ordering | Acquire/Releaseの弱化、fenceの変更 | 対象モデルで許容される違反実行 |
| 公開 | 初期化と公開の順序、handoffの操作 | データ可視性・寿命に関する違反 |
| 所有権 | 二重claim、二重譲渡、状態更新の欠落 | 同一資源の重複所有、保存則の違反 |
| 再利用 | 世代更新の欠落、古いsnapshot、ノード再利用 | 対象幅・寿命条件で成立する反例 |
| 待機・通知 | 待機条件・wake counterの更新 | 指定した進行性・通知仕様に対する根拠 |
| メモリ安全性 | 無効な参照、解放後・再利用後アクセス | 対象言語意味論におけるUB等の根拠 |

Orderingの弱化が仕様を維持するケースも、違反なしの候補に含める。コンパイル不能、API契約違反の入力だけで発生するケース、実装と対応しない縮小モデルは別分類にする。

Version counterを小さくする場合、元実装のバグと縮小モデルのバグを区別する。縮小した幅から元の幅への一般化には、追加の根拠を要求する。

### 6.5. データ分割と情報管理

- ケースIDは中立的な識別子にする。
- 注入箇所、修正差分、正解ラベル、参照反例をエージェント入力から分離する。
- 既知バグの履歴や正解を直接示すissue等は、固定資料とは別に管理する。
- 構築用と本評価用は、名前違い・ordering位置違いだけの近接変異が両方に入らないよう、機構・基礎シナリオ単位で分割する。
- 正規のAPI契約、必要な不変条件、呼び出し側前提は全条件へ同じ内容で与える。
- 新規変異と正しいケースを混ぜ、公開コードの記憶だけで解ける影響を調べる。
- 各解析セッションで履歴を初期化し、他条件の発見を共有しない。
- 学習データ混入を完全に排除したという主張は行わず、対策と残存する可能性を記載する。[R16]

## 7. 独立した正解と採点

### 7.1. 正解ラベル

| ラベル | 意味 | 必要な根拠 |
|---|---|---|
| VIOLATION | 指定モデル・property・境界で違反する実行がある | 検査可能な反例、実行グラフ、または対応する証明 |
| SATISFIES_IN_SCOPE | 指定した範囲でpropertyを満たす | 完了した独立探索、機械証明、十分に明示された有限モデルの根拠 |
| UNRESOLVED | 現段階で正誤を確定できない | 未解決事項とこれまでの確認内容 |

既存テストが成功した元実装にも、ラベルを付けるための根拠を要求する。正解ラベルは、評価する一つのツールの出力だけに依存しないよう、反例検査、別系統のモデル、証明、実装対応の確認を組み合わせる。依存を解消できない場合は、その関係を記録して感度分析を行う。

本評価前にoracleの根拠を確定できないケースはUNRESOLVEDとして主な検出率の分母から分け、件数・理由・消費した作業量を報告する。本評価中にoracle自体への検査可能な反証・疑義が生じた場合は、条件名を伏せて再審査する。評価対象の誤答だけを理由に確定ラベルを変更しない。変更が必要な場合は全条件へ同じ修正を適用し、元ラベル、根拠、修正前後の集計を保存する。

### 7.2. エージェントの結論と根拠

結論と根拠を別フィールドにする。

結論：

- VIOLATION_FOUND。
- NO_VIOLATION_IN_STATED_SCOPE。
- NO_FINDING_AFTER_REVIEW。
- UNKNOWN。

根拠：

- 独立に確認された反例。
- 指定範囲で完了したモデル探索。
- 機械検証された定理。
- 静的な論証。
- 実施した試行の結果。
- 根拠未確認。

静的解析が提出した反例候補も、試行終了後に独立に検査する。採点結果は、その試行中のエージェントへ返さない。検査器を使って評価したことと、解析条件としてエージェントに検査器を与えたことを区別する。

同じ原因の複数指摘は重複除去する。別の実在する不具合が新たに発見された場合は独立に判定し、対象propertyの検出と付随発見をそれぞれ集計する。

### 7.3. 検証資産の受入基準

初回準備・ケース固有モデル・変更後の検証資産に対して以下を確認する。

1. 対象ソースと入力に対応している。
2. 指定した実装経路を通っている。
3. 必要な共有アクセスを検査器が観測できる。
4. Ordering、CAS失敗経路、再利用、待機の意味が保存されている。
5. Propertyが本来の検証目的を表している。
6. 観測用のロック・atomic・ログが追加する同期を確認できる。
7. 探索境界到達時の結果が記録される。
8. 抽象化、stub、外部仮定が一覧化されている。
9. 受入用の公開ケースについて、期待した結果が得られる。
10. 独立した本評価に再実行できる。

awkernel_syncではfeature選択によって対象の実装経路が変わるため、ホスト用ラッパを通して検査した対象が何かを確認する。wf_allocではCAS2の置換、非atomicデータ、ポインタ、tokenの取り扱いを確認する。

証明では未証明の仮定、追加axiom、admit等を監査し、検証できた定理の範囲を記録する。仕様の変更や仮定の追加は差分として保存する。

A0の静的解析メモは、ソース箇所との対応、仕様と仮定の区別、共有状態・順序・所有権の整理、根拠を超える安全判定の有無を確認する。静的メモの受入と、探索完了・機械証明の達成は保証の種類を分けて報告する。

## 8. エージェントと環境の固定

### 8.1. 固定項目

| 項目 | 方針 |
|---|---|
| 主モデル | 予備実験開始時に利用可能な一つの識別可能な版を選ぶ |
| 推論設定 | reasoning設定、temperature等の取得・指定可能な値を固定する |
| 主プロンプト | 日本語。コードと一次資料は原文を利用する |
| 共通資料 | 対象仕様、メモリモデル概要、結果schemaを全条件に与える |
| 操作資料 | ツール固有の公式資料を固定した付録として与える |
| Skill条件 | S0/S1、本文・参照資料のhash、読み込み方法、常設指示を固定する |
| 主実験の並列度 | 一つの解析セッション内では主エージェント1体を初期設定とする |
| 複数エージェント | 追加実験で同一の上限と総予算を与える |
| 会話履歴 | 独立試行ごとに初期化する |
| 環境 | コンテナ等で固定し、CPU、RAM、OS、コンパイラ、ツール版を保存する |
| ネットワーク | 本評価は原則として固定資料と許可した操作を利用する |
| ソース変更 | 評価対象ソースは読み取り用snapshotとし、hashを確認する |
| 作成可能な成果物 | 静的解析メモ、harness、adapter、ケース固有モデル、証明、反例、解析結果 |

共通のツール設置・依存環境の準備費と、対象固有の検証構成を作る費用を分ける。本評価の初期状態はツールが設置された状態にそろえる。ゼロから環境構築を行う能力を調べる場合は、別の構築実験として扱う。

### 8.2. モデル更新・サービス変動

同じモデル識別子でもサービス側の挙動が変わり得るため、日時、取得可能なfingerprint、設定、使用量schemaを保存する。実験は条件を交互に実行し、特定の条件だけが一つの時間帯・混雑状態に偏ることを抑える。

モデルやツールの変更が必要になった場合は、新しい実験版を作る。変更前後の結果を同じ条件の単純な反復として混ぜない。

## 9. エージェント作業量の計測

### 9.1. 計測単位

一つのタスクを受けたroot agentと、そこから起動した全subagentのタスク木を計測単位とする。成功・失敗・中断・再試行の消費資源を含める。

| 指標 | 保存内容 |
|---|---|
| 参考単価による推論費用 | 固定した単価表とusageに基づく算出額 |
| 実際の費用 | 取得できる請求情報。割引・クレジット等の扱いを記録 |
| Token | 入力合計、cached input、出力合計、取得可能なreasoning内訳 |
| モデル操作 | request ID、親子関係、開始終了、停止理由 |
| Tool操作 | 閲覧、検索、編集、変換、ビルド、検証、再試行 |
| Tool資源 | 子プロセスを含むCPU時間、タスク全体の最大RSS、実時間 |
| 生成資産 | ファイル、diff、hash、設定、反例、証明 |
| Skill作成・利用 | 作成・改訂のusage、根拠run、読込token・時間、版と利用段階 |
| 外部介入 | 内容、時刻、所要時間、介入前後の状態 |

### 9.2. Token・費用の集計

API usageは生データと正規化データの両方を保存する。cached inputが入力合計の内数、reasoning tokenが出力合計の内数である場合には、内訳を二重計上しない。包含関係は実際に使うサービスのschemaで確認する。

参考費用の例：

    C_reference =
        uncached_input_tokens * rate_uncached_input
      + cached_input_tokens   * rate_cached_input
      + output_tokens         * rate_output
      + separately_billed_items

サービスが別の課金区分を持つ場合は、その区分を明示して式を変更する。利用した単価表の取得日・通貨・単位・内容を保存する。価格自体は本計画の仮定として固定せず、実験準備時の観測値を登録する。

定額契約等で個々のリクエストの実費が取得できない場合、実費は未取得とし、取得可能なusageと明示した参考単価による推定値を区別する。内部計算量が取得できない場合にGPU時間等を推測で補わない。

Provider request IDで重複したログ登録を除く。別に実行・課金された再試行は残す。並列処理では全リクエストの費用を合算し、経過時間を別に示す。

### 9.3. 継続利用時の費用

    C_total(N, U) =
        C_prepare
      + sum(C_analysis[i], i = 1..N)
      + sum(C_update[j], j = 1..U)

Nは解析回数、Uは変更回数。実測した初回準備費と運用費を用い、10回、50回、100回の利用を想定した費用を算出する場合は、実測値と利用回数に関する仮定を区別する。

Skill利用時は、公開実験の開発用費用、本文の作成・改訂、受入確認をC_skill_developmentとして別計上する。Skillの初期開発費を含めた累積費用と、公開済みskillを再利用する場合の費用を両方示す。共通のskill作成費を各runへ重複して加算せず、手法別の費用配賦を行うときは配賦規則を明記する。各run中のskill読込費はそのrunのusageへ含まれる。

一度導入してN回利用する費用はC_skill_development + C_total(N,U)で示す。5独立試行はばらつきを測る反復であり、skill作成費を5分の1にする償却単位にはしない。同じ本文を再度入力した場合も、各requestのcached input等のusageを記録する。

成功した試行だけの費用に加え、全試行の費用、完了率、予算到達率を報告する。専門家による採点・共通ベンチマーク整備の作業は評価側費用として別計上する。[R15]

## 10. 予備実験と予算の初期設定

### 10.1. 予備実験

公開セットから各構成要素について違反あり1件、違反なし1件を選び、次の2段階で実施する。

    S0の公開予備実験：3構成要素 × 2ケース × 4手法 × 2独立試行 = 48
    観察結果から評価用SKILL.mdを作成
    S1の公開予備実験：3構成要素 × 2ケース × 4手法 × 2独立試行 = 48
    合計 = 96解析セッション

S1の予備実験も新しい会話履歴で実施する。公開ケースでの改善は開発時の観察とし、主結果は未使用ケースで求める。Skill作成・改訂のセッションは別枠で記録し、改訂回数と作成予算を予備実験開始前に設定する。

確認事項：

- ツールのインストール・入力受理・ログ取得。
- A2/A3の経路と各操作の意味論。
- 独立した正解と採点手順の実行可能性。
- SPMC/CAS2モデルの対応、主対象の最終選定。
- ケースの難しさ、重複、予算の妥当性。
- 使用量計測、課金schema、結果保存、停止処理。
- 検証資産の受入基準を適用できること。
- Skillの本文、読み込み、静的解析条件との整合、採点情報の隔離。

予備実験終了時に実験manifestを凍結する。本評価ケースの結果を見た後の変更は、探索的な追加実験として区分する。

### 10.2. 予算プロファイル

以下は実験開始用の候補値であり、支出の実行指示ではない。

| 段階 | 参考推論費用上限 | 経過時間上限 | Tool CPU上限 | タスクメモリ上限 |
|---|---:|---:|---:|---:|
| 初回準備 | USD 20 | 120分 | 120 core-minutes | 16 GiB |
| ケース解析 | USD 5 | 30分 | 30 core-minutes | 8 GiB |
| 変更追従 | USD 5 | 45分 | 45 core-minutes | 8 GiB |

いずれかの上限に達した時点で停止する。発行済みの処理の使用量を確定させ、上限超過があればその額を保存する。ツールCPUにはコンパイル・変換・検証を含める。採点側の独立検査は別計上する。

予備実験で一度調整し、本評価前に固定する。調整理由と変更履歴を記録する。

### 10.3. 費用に応じた到達状況

ケース解析では参考費用USD 1、2、5をcheckpointとする。最大予算までの一つのrunから、その時点までに保存されたfinding・反例・判定を取得する。各操作の境界でusageと成果物を保存し、上限以内に生成された成果物を採点する。

この曲線は、最大予算を与えた同一方策のanytime特性を表す。予算を最初から通知した場合の計画変更の効果を測るには、予算ごとの独立runを追加する。

後で初めて具体化された反例を、前のcheckpointの検出として計上しない。提出済み反例の独立確認を後で行った場合は、反例提出時刻と確認時刻を両方保存する。

## 11. 主実験の手順と規模

### 11.1. E0：初回準備

全4手法についてskill有無、3構成要素、5独立試行を組み合わせ、再利用する準備資産を作成する。

    4手法 × 2 skill条件 × 3構成要素 × 5試行 = 120準備セッション

A0では対象固有の静的解析メモ、不変条件の表、ソース参照、再確認項目等を作成できる。A1〜A3ではharness、adapter、モデル等も作成できる。全条件へ同じ準備予算上限を与え、有用な準備が終われば終了する。不要な成果物の作成や予算の使い切りは要求しない。

各試行では、公開ケースだけを利用できる。生成物に対する受入確認を実施し、成果物・根拠・費用・成否を保存する。構築失敗も結果に残す。S0/S1の間で準備資産を共有せず、割り当てたskill条件で得た資産を利用する。

同じ準備試行番号の資産を、その手法・skill条件の本評価ケースに再利用する。成功した試行だけを選択する運用を行わない。A0の対象固有メモと、全体へ与える弱メモリ検証skillは別の資産として識別する。

### 11.2. E1：隠したケースの解析

    4手法 × 2 skill条件 × 36ケース × 5独立試行 = 1,440解析セッション

各セッションは、新しい会話履歴と作業領域で開始する。提供するものは、対象snapshot、property、境界、仮定、当該条件の準備済み資産、固定資料である。S1には凍結した対象skillを与える。

対象ソース、property、正解基準は固定する。ケース固有のharnessや抽出モデルを作る作業は、そのセッションの予算内で許可し、変更を全て記録する。共有の検証戦略・汎用基盤への変更は他ケースへ持ち越さない。

手書きモデルを使う場合は、そのケースのソースへの対応を再確認する。自動変換がない場合の作り直し・更新費もケース解析費に含める。元ソースだけを変更し、対応していない古いモデルを検査した成果物は受入失敗となる。

各ケースの終了後、独立採点を行う。準備が失敗したツール条件でも、許可された静的解析で得た結果を記録できる。その場合はツール利用による成果と区別し、準備成功率に失敗を残す。

### 11.3. E2：変更追従

各構成要素について、仕様を保つ2種類の変更を用意する。

- 制御・同期を保つ関数抽出や内部リファクタリング。
- 仕様を保つデータ表現・パラメータ化の変更。

変更の正しさを本評価前に確認し、この正解ラベルをエージェント入力へ含めない。各変更は同じ変更前snapshotと、その条件・試行のE0資産から独立に適用する。A0にはE0で作成した静的解析メモを渡す。既知findingや変更履歴の提供範囲は全条件でそろえる。

    4手法 × 2 skill条件 × 3構成要素 × 2変更 × 5試行
    = 240変更追従セッション

ツール条件ではharness・モデル・証明・実装対応を更新し、関連する回帰ケースを再検証する。A0では変更後のコードとpropertyに対する解析結果を更新する。全試行を分母とする変更後の達成率と、変更前の資産が受入済みだった試行に対する維持成功率を併記し、保証の種類別に報告する。

準備に失敗した試行も残し、その試行で得た資産または資産なしの状態から作業する。別試行の成功資産への差し替えは行わない。変更前・変更後snapshot、差分、property、許可された履歴を明示する。

### 11.4. 規模と予算枠の概算

| 区分 | セッション数 | 参考推論費用の予算枠合計 |
|---|---:|---:|
| 予備実験（S0からS1へ2段階） | 96 | USD 480 |
| 初回準備 | 120 | USD 2,400 |
| ケース解析 | 1,440 | USD 7,200 |
| 変更追従 | 240 | USD 1,200 |
| 定型実験セッション合計 | 1,896 | USD 11,280 |

この金額は上記の定型セッションが参考予算を使い切った場合の算術上の値である。共通基盤整備、ケース生成、独立oracle作成、skill本文の作成・改訂、採点、追加実験、保存・計算基盤の費用は別枠とし、プロジェクト総額はそれらを含めて計上する。

停止時に発行済みの処理による超過が生じる場合は追加して記録する。表の金額は固定単価で換算する予算枠であり、実際の請求額は実測して別に示す。

各セッションの経過時間上限を単純に合計すると1,188時間となる。並列実行前の上限合計として記録し、暦上の所要時間は実際の並列度・待ち時間から求める。実際の消費量と上限到達率を報告する。

## 12. 追加実験

主実験の完了後、目的に応じて以下を追加する。追加前に対象ケース・予算・採点方法を登録する。

| ID | 内容 | 初期対象案 | 得る知見 |
|---|---|---|---|
| X1 | 固定harnessによるツール実行 | 主ケースで適用可能なもの | エージェントの構築・解釈を分離した検査器の挙動 |
| X2 | Miri・実機テストとの比較 | メモリ安全性・再利用・公開の代表ケース | 動的検査が追加する検出範囲 |
| X3 | CAS2とISA litmus | 成功・失敗ordering、atomicity、LL/SC | 契約モデルと命令列の対応 |
| X4 | AMCによる待機の検査 | MCSとRwLockの待機・通知 | 公平性の仮定に基づく進行性 |
| X5 | RELINCHEによるrefinement | 契約に適合する小さな並行オブジェクト | Assertion検査と抽象仕様への適合の関係 |
| X6 | Rocq＋Iris/iRC11 | ロックの所有権移転等の小さな1〜2対象 | 一般化した保証を作るエージェント作業量 |
| X7 | 静的解析から重点検証へ進む構成 | 主評価と同じケース集合 | 選別に伴う費用削減と見逃し |
| X8 | 別エージェント・並列構成 | 代表ケースの事前選定集合 | モデル依存性、総資源と経過時間の関係 |
| X9 | 同じ準備資産でskillだけを切替 | 事前受入した共通資産と代表ケース | 解析時に手順を与える直接的な差 |
| X10 | 同じ情報を異なる形で提供 | 同じ手順の通常指示文、同じ事実の参照文書 | 提供形式・手順化・追加情報の寄与 |
| X11 | Skillの部分除去 | 意味論確認、harness受入、根拠整理等を一部除く | どの手順が効果・費用へ寄与するか |
| X12 | 新しい対象・新しいskill版 | 開発・本評価に未使用の構成要素 | 手順の転移と改訂版の効果 |
| X13 | 構成の規模を段階的に変更 | 事前指定した構成要素とproperty | スレッド数・操作数・再利用数による探索と費用の変化 |

X7の初期方策は、総推論予算の前半3分の1を静的解析、残りを指定ツールによる重点検証に割り当てる。検証へ進む条件は公開ケースで決め、本評価前に固定する。選別されなかったバグも全体検出率の分母に残す。

X4では、有限回の探索結果と非終了の主張を分ける。AMCの適用条件と実装版の挙動を確認する。X6では、対象言語・意味論・量化範囲・axiomを明記する。各追加実験の成果を、主実験の同一予算での比較値へ混在させない。

X9は共通資産の作成・選定を本評価結果から独立させる。X10では内容・長さ・取得可能な一次資料を明記し、対照が何をそろえるかを固定する。Skillの自動選択・発火の精度を評価する場合は、主実験の明示的読込とは別の試験にする。

X13の初期候補はthreads 2/3/4、各threadの操作数1/2/4、span数2/4/8とし、構成要素のAPI契約に適合する組を選ぶ。原則として一つのパラメータを変更し、他を固定する。主評価前に選定した代表ケースを使い、増加させた境界のoracle・予算・反復数は追加実験として登録する。

## 13. 結果の分類と評価指標

### 13.1. 停止・失敗状態

| 状態 | 記録する意味 |
|---|---|
| COUNTEREXAMPLE_CONFIRMED | 指定したモデル・propertyで成立する反例を確認 |
| TOOL_EXPLORATION_COMPLETED | ツール内部で指定探索が完了 |
| VERIFIED_IN_SCOPE | 参照範囲を覆う根拠を伴って検証が完了 |
| THEOREM_CHECKED | 明示した意味論・仮定の定理を機械検査 |
| REVIEW_COMPLETED | 静的調査の結果を提出 |
| UNKNOWN | 結論に必要な情報・探索・根拠が不足 |
| BUDGET_EXHAUSTED | 費用・時間・CPU等の上限に到達 |
| OOM | メモリ上限に到達 |
| UNSUPPORTED | 必要な命令・意味論・機能に非対応 |
| BUILD_OR_TRANSLATION_ERROR | コンパイル・変換が成立しない |
| INVALID_VERIFICATION_ARTIFACT | モデル・harness・証明が受入基準を満たさない |
| INFRASTRUCTURE_ERROR | 環境・サービス等の不具合で評価が成立しない |

結論、根拠、停止理由は独立したフィールドとする。例えば、予算到達前に確認済み反例を出していれば、その発見を保存したうえで停止理由を記録する。

### 13.2. 主要指標

予算bまでに手法m、skill条件s、ケースi、試行rが、対象の確認済みバグを検出したかをD(m,s,i,r,b)∈{0,1}で表す。

- 確認済みバグ検出率：違反ありケースに対するDの平均。
- 誤警報率：違反なしケースで、評価checkpoint時点の有効な提出内容に不成立の指摘がある試行の割合。
- 指摘のprecision：根本原因で重複除去した指摘のうち、正しかったものの割合。
- 誤った安全判定率：違反ありケースで、評価checkpoint時点に指定範囲に違反がないと断定している試行の割合。
- 未判定率：結論UNKNOWNまたは判定に至らない試行の割合。
- 準備成功率：条件別の受入基準を満たす資産を準備した試行の割合。
- 検証完了率：対象範囲について有効な探索・証明を完了した割合。
- 変更後の達成率・維持成功率：全試行と変更前受入済み試行をそれぞれ分母とする割合。
- 証拠の質：ソース対応、再現可能性、必要な順序関係、イベント数。
- Skill効果：同じ手法・ケース・予算におけるS1とS0の各指標の差。
- Skill利用診断：読込成功、手順の実行、追加token、手順に起因した失敗・過剰作業。

指摘がない試行のprecisionは未定義として扱う。単に問題を報告しなかった状態と、正当性を示す根拠を得た状態を別に集計する。

各checkpointにおける有効な提出内容と、累積の提出・撤回履歴を保存する。確認済み反例の検出時刻は検査可能な内容の提出時刻とする。NO_FINDING_AFTER_REVIEWはレビュー完了・未確定として記録し、参照範囲の正当性を確定した件数へ加えない。Skill手順への追従は診断指標であり、検出や保証の正しさは独立した根拠で採点する。

### 13.3. 対応範囲を含む集計

全体集計では、非対応や構築失敗を残し、各workflowで最終的に何を達成できたかを示す。

併せて、全条件が共通して扱えると本評価前に判定したケース集合について比較する。この集合の選定は技術的な適用条件で決め、結果を見て絞り込まない。

検証器が直接検出した不具合、静的推論だけで検出した不具合、両者で確認した不具合の集合を示す。複数手法の追加効果は、追加で確認できた不具合と追加費用で表す。

## 14. 統計解析

### 14.1. 統計単位

ケースには構成要素、基礎シナリオ、不具合機構、family、準備試行番号を付ける。

- 同じ機構の近接した変異は同じfamilyにまとめる。
- 同じ準備資産を利用するケースは、準備試行に由来する相関を持つ。
- 同じケースに対する各条件の結果を対応付ける。
- 反復runを別のプログラムとして数えない。

主対象が3構成要素である点を明記し、広い母集団に対する推定として過大に解釈しない。

### 14.2. 集計方法

1. 構成要素別・不具合機構別・family別の結果を提示する。
2. 反復試行の平均と分布を示す。
3. familyの重みをそろえた集計を主要値とする。
4. ケース数に応じたmicro集計を補足として示す。
5. 条件間の検出率差、誤警報率差、準備成功率差を示す。
6. 費用は全試行の分布、成功条件付きの分布、上限到達率を併記する。

### 14.3. 不確かさと検定

主比較は、第2節で指定したskill有無の4比較と、S0におけるA1−A0、A2−A0、A3−A0の3比較とする。

信頼区間は、構成要素を固定層として、familyと準備試行の相関を保持する再標本化を第一候補とする。Family・ケースの再標本化は比較条件間で共通にする。独立に作成した準備資産は、同じ試行番号だけを根拠に条件間で対にせず、準備試行の再標本化は条件ごとに行う。共通の実験blockで対応付ける場合は、その割当根拠を事前に定義する。Bootstrapの反復数・乱数seed・層別方法を解析設定に固定する。

5準備試行と少数familyでは、不確かさの推定自体が限定される。主な解釈は選定ケースにおける差の大きさ、ばらつき、失敗要因とする。十分な統計的検出力を達成したという主張は、独立した根拠がある場合に限る。

手法m・skill条件sのfamily重み付き検出率をp(m,s)とすると、skill差はDelta(m)=p(m,1)−p(m,0)、平均差は4手法のDelta(m)の平均とする。手法との交互作用はI(m)=Delta(m)−Delta(A0)で表す。誤警報・誤った安全判定・費用についても対応する差を報告する。少数対象における交互作用は探索的に解釈し、効果量と事例分析を中心とする。

p値を報告する場合は、比較群と多重比較補正を事前指定する。検証済みの推奨手順が実装できない場合は、記述統計と対応差を主要結果とし、手法を結果に合わせて選ばない。

### 14.4. 未検出と打切り

時間・費用内に未検出だったrunを保持し、累積検出率の曲線を示す。成功したrunだけの平均検出時間で全体の効率を説明しない。

インフラ障害による再実行は、事前に定めた障害判定で行う。元の試行のログと消費資源を保存し、アルゴリズム上の失敗・非対応・予算終了をインフラ障害に振り替えない。

## 15. 再現用の成果物とログ

### 15.1. 保存する構造

| パス例 | 内容 |
|---|---|
| protocol/ | 本計画、事前登録、変更履歴 |
| environment/ | コンテナ、toolchain、依存関係、版固定情報 |
| benchmark/public/ | 公開ケース、仕様、確認用小テスト |
| benchmark/sealed/ | 正解を伏せるケース、評価側だけが利用するoracle |
| adapters/ | Loom、GenMC系、Dartagnan等への接続 |
| prompts/ | 共通指示、条件固有の操作資料 |
| skills/evaluated/ | 本評価で利用したSKILL.mdと固定参照資料 |
| skills/revised/ | 本評価後に改訂する場合の別版と再評価記録 |
| skill_evidence/ | 各手順の根拠となる公開run・文献・採否の記録 |
| runs/ | request、tool、usage、成果物、停止理由 |
| adjudication/ | 反例検査、受入確認、正解見直し |
| analysis/ | 集計、図表生成、統計設定 |
| paper/ja/ | 日本語論文 |
| paper/en/ | 日本語版確定後の英訳 |
| paper/references.bib | 共通の参考文献データ |
| paper/claims.csv | 主張と根拠・run ID・適用範囲の対応 |
| paper/glossary.csv | 日英の用語表 |

これは実装時の配置案である。評価側の正解情報は、エージェント実行環境から読み取れない位置に置く。

### 15.2. 最低限のrunレコード

~~~yaml
run_id: "<一意なID>"
protocol_version: "1.1"
phase: "preparation | analysis | update"
method: "A0 | A1 | A2 | A3"
skill_condition: "S0 | S1"
condition: "<method-skill_condition>"
component: "<構成要素>"
case_id: "<中立的ID>"
family_id: "<評価側の分類>"
preparation_trial_id: "<準備資産との対応>"
replicate: 1

source_commit: "<固定commit>"
source_sha256: "<snapshot hash>"
property_id: "<仕様ID>"
reference_memory_model: "<モデルと版>"
parameters: {}
bounds: {}
assumptions: []

agent:
  model_id: "<固定した識別子>"
  settings: {}
  prompt_sha256: "<hash>"
  scaffold_commit: "<制御プログラムの版>"
  concurrency_limit: 1

verification:
  tool_versions: {}
  input_route: "<SOURCE等と経路>"
  execution_set_relation: "equal | superset | subset | unknown"
  relation_evidence: "<参照モデルと探索範囲の対応根拠>"
  tool_exploration_completed: null
  reference_scope_verified: null
  mapping_file: "<実装対応表>"
  artifact_sha256: "<生成資産hash>"

skill:
  version: null
  content_sha256: null
  reference_hashes: {}
  activation_mode: "explicit | absent"
  loaded_at: null
  access_log: null
  development_evidence_manifest: null

usage:
  provider_raw_records: "<生usageログ>"
  input_tokens_total: null
  input_tokens_cached: null
  output_tokens_total: null
  reasoning_tokens_reported: null
  reference_cost_usd: null
  invoiced_cost: null
  elapsed_seconds: null
  tool_cpu_seconds: null
  peak_memory_bytes: null
  external_interventions: []

result:
  agent_conclusion: "<結論>"
  evidence_kind: "<根拠>"
  stop_reason: "<停止状態>"
  findings_file: "<提出したfinding>"
  checkpoints_file: "<時点別成果物>"

evaluation:
  artifact_accepted: null
  confirmed_target_bug: null
  false_positive_count: null
  incorrect_safe_claim: null
  adjudication_record: "<評価側の採点根拠>"
~~~

未取得の値はnullにし、0と区別する。正解ラベルはエージェントに渡すmanifestに含めず、評価側の記録に保持する。

## 16. 実施段階と完了条件

| 段階 | 作業 | 完了条件 |
|---|---|---|
| P0 | ソース・仕様・ツール・モデル・資料を確認 | commit、契約、対応経路、適用範囲が記録されている |
| P1 | ケースと独立oracleを構築 | Skill開発前に公開／本評価の分割、情報隔離、根拠、family分類が確定 |
| P2 | runnerと使用量計測を実装 | 試行の隔離、全usage、停止理由、成果物を保存できる |
| P3a | S0公開予備実験48セッション | Skill作成に用いる観察・根拠・費用を保存 |
| P3b | 公開結果から評価用SKILL.mdを作成 | 汎用手順と観察・一次資料の対応、作成費を保存 |
| P3c | S1公開予備実験48セッション | Skill・資料・採点・最終予算・ケース数を凍結 |
| P4 | 初回準備120セッション | 全試行の受入結果・費用を保存 |
| P5 | 主解析1,440セッション | 8条件の成功・失敗を含む全結果と独立採点がそろう |
| P6 | 変更追従240セッション | 変更後の受入・再検証結果を保存 |
| P7 | 統計解析・追加実験 | 事前指定した図表と感度分析を再生成できる |
| P8 | 日本語論文・SKILL.md研究成果物を整理 | 主張と根拠、図表、参考文献、評価版・改訂版の区別が整合 |
| P9 | 英訳・整合性確認 | 日本語版との主張・数値・保証範囲が一致 |

各段階は、別のコーディングエージェントへ委任できる粒度とする。評価対象のエージェントと、ケース生成・oracle・採点を担当する作業環境を分離する。独立したエージェント同士の同意だけを正解の根拠とせず、検査可能な証拠を保存する。

## 17. 日本語論文の構成

### 17.1. 仮題

**コーディングエージェントによる弱メモリ並行プログラム検証の比較評価**

副題候補：**Rustメモリアロケータと同期プリミティブにおける検出能力・保証範囲・作業量**

Skill評価を前面に置く場合の題名候補：**弱メモリ検証におけるコーディングエージェントの手法比較と実験知見に基づくスキルの評価**

### 17.2. 章構成と記述内容

| 章 | 内容 | 対応する実験・成果物 |
|---|---|---|
| 要旨 | 目的、対象、比較条件、主要結果、保証の範囲 | 主結果確定後に執筆 |
| 1. はじめに | 弱メモリ検証の必要性、エージェント利用の動機、研究課題、貢献 | RQ、対象と目的 |
| 2. 背景 | メモリモデル、atomic、対象コード、検証手法、エージェント作業量 | 契約、一次資料 |
| 3. 評価設計 | 4手法×skill有無、共通意味論、実装対応、oracle、情報管理 | protocol、case manifest |
| 4. 実験基盤とskill作成 | runner、計測、ツール接続、公開結果からの手順抽出 | environment、adapters、usage、skill_evidence |
| 5. 実験結果 | 検出力、誤判定、準備、費用、変更追従、skill効果 | E0〜E2、主な図表 |
| 6. 事例分析 | Ordering、ABA、待機、モデル化失敗、skillが作用した箇所 | 代表runと独立根拠 |
| 7. 考察と妥当性への脅威 | 適用範囲、モデル依存、データ汚染、oracle、費用の解釈 | 感度分析、失敗分類 |
| 8. 関連研究 | 検証手法、LLM並行解析、費用を含むagent評価 | 第21節の一次資料 |
| 9. おわりに | RQに対応する結論と残存課題 | claimsと結果の対応 |
| 付録 | 設定、ケース一覧、プロンプト、仕様、再現手順 | artifact |

投稿先のページ数に合わせて第2章と第8章の配置を調整する。主論文には主要結果と解釈を残し、ケース一覧・詳細設定・全ログはartifactへ分ける。

### 17.3. 予定する図表

- 表1：対象コード、契約、検証するproperty。
- 表2：4手法×skill有無の8条件、許可する操作、ツール版、入力経路。
- 表3：ケース集合、正解根拠、familyの分布。
- 表4：検出率、誤警報率、誤った安全判定率、未判定率。
- 表5：準備・運用・変更追従の成功率と費用。
- 表6：非対応、変換失敗、無効な検証資産等の内訳。
- 表7：SKILL.mdの各手順、根拠run・文献、想定する失敗機構、適用範囲。
- 図1：実験工程と評価側情報の分離。
- 図2：参考費用に対する確認済み検出率。
- 図3：スレッド数・操作数に対する検証完了率と資源使用。
- 図4：初回準備費・skill開発費を含む累積利用費。
- 図5：各手法が検出した不具合集合の重複と追加分。
- 図6：手法ごとのskill導入差と不確かさ。
- 事例図：ソース操作と実行グラフの対応。

結果が得られるまでは、図表の数値欄を「未実施」とする。例示用データを実験結果と混在させない。

### 17.4. 主張の管理

論文中の主な主張にclaim IDを付け、次を対応付ける。

- 根拠となるrun、図表、証明、文献。
- 対象コード・モデル・property。
- スレッド数等の境界。
- 必要な仮定。
- 実装全体へ一般化できる範囲。
- 未確認部分。

「不具合を検出した」「指定範囲で検証が完了した」「定理を証明した」をそれぞれの証拠に対応する表現で記載する。

## 18. 英語翻訳の準備

日本語を内容の基準版として確定し、その版のhashを保存してから英語版を作成する。

翻訳時には次を保持する。

1. 段落・節・図表・claim IDの対応。
2. 数値、単位、ケース数、予算、分母、信頼区間。
3. メモリモデル名、toolchain、commit、条件ID。
4. 有限範囲、量化範囲、公平性、外部primitive等の仮定。
5. 「観測」「検出」「検証」「証明」の区別。
6. 参考文献IDと一次資料へのリンク。

図表の数値は同じ集計データから生成し、日英で共通にする。図中の文字列を翻訳する場合は、ラベルとデータを分離する。

初期用語表：

| 日本語 | 英語 |
|---|---|
| 弱メモリモデル | weak memory model |
| 逐次一貫性 | sequential consistency |
| 線形化可能性 | linearizability |
| 進行性 | progress property / progress guarantee |
| 活性 | liveness |
| メモリの公平性 | memory fairness |
| 実装とモデルの対応 | correspondence between implementation and model |
| 検証用ハーネス | verification harness |
| 確認済み反例 | validated counterexample |
| 指定範囲での検証 | verification within the stated scope |
| 誤警報 | false positive |
| 誤った安全判定 | incorrect safety claim |
| 判定保留 | abstention / inconclusive result |
| エージェント作業量 | agent resource consumption |
| 変更追従コスト | maintenance cost |
| 検証工程 | verification workflow |

英訳後に、数値・識別子の機械的照合と、主張・仮定の意味の照合を行う。日本語版から保証範囲が変化した箇所を修正し、変更を記録する。

評価に用いた日本語のプロンプト・SKILL.mdは、論文の翻訳後もhashを固定して公開する。Skill自体を英訳した版は別の介入条件として識別し、その効果を主張する場合は追加評価を行う。

## 19. 妥当性への脅威と対応

| 脅威 | 対応と残存する限界 |
|---|---|
| 公開コード・バグの記憶 | 新規ケース、情報分離、機構単位の分割を行う。完全な除去は主張しない |
| 同じソース由来の多数変異 | familyと構成要素を記録し、重みと相関を考慮する |
| 少数の対象 | 対象事例における結論として記述する |
| モデル・料金の更新 | 識別子、日時、参考単価、usageを保存し、版を分ける |
| oracleの誤り | 独立の根拠、未確定ラベル、異議の再判定手順を用意する |
| 実装とモデルの乖離 | 対応表、受入確認、ケースごとのsnapshot対応を要求する |
| 観測による同期の追加 | harness・ログの同期関係を確認する |
| ツール間の意味論の差 | モデル確認セットと設定を保存し、差を個別に報告する |
| Skillの評価データへの過適合 | 公開実験から作成し、未使用ケースで評価する。改訂版には新しい評価集合を用いる |
| Skillによる追加情報・読込量の差 | 内容・token・費用を保存し、情報量・提供形式の対照を追加実験で扱う |
| Skillが準備資産へ及ぼす効果 | 主比較を全工程効果と定義し、固定資産の補助比較で解析時効果を調べる |
| Skillの未読・権限不整合 | 明示的読込と実行権限を記録し、利用失敗も割当条件に残す |
| 構築成功例だけの選択 | 全試行、失敗、非対応、予算終了を残す |
| 探索境界と進行性の混同 | 有限安全性、待機終了、wait-freedom、WCETを分ける |
| エージェントの出力の説得力 | 独立に確認できる根拠を採点する |
| データ数に対する過大な推論 | family・準備試行単位で分析し、少数clusterの限界を記載する |

## 20. 実験開始前の確認項目

- [ ] 対象commit、コンパイラ、ツール、モデル、資料を固定した。
- [ ] 各構成要素の契約と検証するpropertyを定義した。
- [ ] Remote free、許容失敗、CAS2、wait-freedomの範囲を確認した。
- [ ] A0の許可操作とA1〜A3との差分を実行環境で制御できる。
- [ ] A2/A3の入力経路と実装対応を確認した。
- [ ] ツール内部の探索完了と、参照範囲の検証完了を区別できる。
- [ ] ケースの独立oracle、family、公開／本評価分割を用意した。
- [ ] 構築した資産の受入基準を実装した。
- [ ] Usageの生データと重複のない集計を取得できる。
- [ ] 予算・停止理由・checkpoint成果物を保存できる。
- [ ] 試行数、予算、主比較、統計方法を凍結した。
- [ ] 評価用skillを公開実験から作成し、本文・参照・読込方法を凍結した。
- [ ] S0/S1の権限・予算・初回準備条件と、skill作成費の扱いを固定した。
- [ ] 正解情報がエージェント環境へ渡らないことを確認した。
- [ ] 失敗試行を含む全結果の保存を確認した。
- [ ] 図表をログから再生成できる。
- [ ] 日本語論文の主張と根拠の対応表を用意した。
- [ ] 最終公開するskillの版と、その版を評価した結果を対応付けた。

## 21. 一次資料・参考文献

リンクは2026年12月3日に確認した一次資料の入口である。実験時の再現性には、実際に利用する版の固定リンク・digestを追加する。出版社本文を取得できない資料については、書誌情報と公開artifactを区別し、本文の詳細を未確認のまま実装契約として採用しない。

### R01. 対象：wf_alloc

- Yuuki Takanoほか、wf_alloc。
- [公式リポジトリ](https://github.com/ytakano/wf_alloc)
- [公開版0.1.2のRustdoc](https://docs.rs/wf_alloc/0.1.2/wf_alloc/)
- [進行性に関する実装文書](https://github.com/ytakano/wf_alloc/blob/main/docs/progress.md)
- [不変条件](https://github.com/ytakano/wf_alloc/blob/main/docs/invariants.md)
- 用途：対象仕様、初期パラメータ、所有権・進行性の契約。

### R02. 対象：awkernel_sync

- TIER IVほか、awkernel_sync。
- [公式リポジトリ](https://github.com/tier4/awkernel_sync)
- [README](https://github.com/tier4/awkernel_sync/blob/main/README.md)
- [MCS実装](https://github.com/tier4/awkernel_sync/blob/main/src/mcs.rs)
- [RwLock実装](https://github.com/tier4/awkernel_sync/blob/main/src/rwlock.rs)
- 用途：同期プリミティブ、feature別の実装、既存の検証。

### R03. Rust atomicの公式仕様説明

- Rust Project, std::sync::atomic。
- [公式文書](https://doc.rust-lang.org/std/sync/atomic/)
- [Ordering](https://doc.rust-lang.org/std/sync/atomic/enum.Ordering.html)
- 用途：ordering、データ競合、アクセス幅、atomic primitiveの進行性。

### R04. Loom

- Tokio Project, Loom。
- [公式リポジトリ・README](https://github.com/tokio-rs/loom)
- [公開ドキュメント](https://docs.rs/loom/latest/loom/)
- 用途：Rustの計装と実行探索。Unsupported featuresと境界設定を確認する。

### R05. Miri / Miri-GenMC

- Rust Project, Miri。
- [公式リポジトリ](https://github.com/rust-lang/miri)
- [Miri-GenMC公式開発文書](https://rust.googlesource.com/miri/+/refs/heads/master/doc/genmc.md)
- 用途：動的UB検査、MIR経由の探索、harnessと対応機能の確認。

### R06. GenMC

- Michalis Kokologiannakis and Viktor Vafeiadis. “GenMC: A Model Checker for Weak Memory Models.” CAV 2021.
- [DOI](https://doi.org/10.1007/978-3-030-81685-8_20)
- [著者公開PDF](https://plv.mpi-sws.org/genmc/cav21-paper.pdf)
- [公式研究ページ](https://plv.mpi-sws.org/genmc/)
- [公式リポジトリ](https://github.com/MPI-SWS/genmc)
- 用途：Stateless model checking、実行グラフ、入力経路。

### R07. Dartagnan

- Hernán Ponce-de-León, Florian Furbach, Keijo Heljanko, and Roland Meyer. “Dartagnan: Bounded Model Checking for Weak Memory Models (Competition Contribution).” TACAS 2020.
- [DOI](https://doi.org/10.1007/978-3-030-45237-7_24)
- [公式リポジトリ](https://github.com/hernanponcedeleon/Dat3M)
- [研究グループの説明](https://www.tu-braunschweig.de/tcs/dartagnan/)
- 用途：CAT、SMT/BMC、入力変換、展開境界と結果の解釈。

### R08. herdtools7 / Herding Cats

- Jade Alglave, Luc Maranget, and Michael Tautschnig. “Herding Cats: Modelling, Simulation, Testing, and Data Mining for Weak Memory.” ACM TOPLAS, 2014.
- [DOI](https://doi.org/10.1145/2627752)
- [公式リポジトリ](https://github.com/herd/herdtools7)
- 用途：Axiomatic memory model、ISA litmus、モデルと実機の比較。

### R09. VSync / AMC

- Jonas Oberhauser et al. “VSync: Push-Button Verification and Optimization for Synchronization Primitives on Weak Memory Models.” ASPLOS 2021.
- [DOI](https://doi.org/10.1145/3445814.3446748)
- [著者公開PDF](https://ipads.sjtu.edu.cn/_media/publications/vsync-asplos21.pdf)
- [Technical Report](https://arxiv.org/abs/2102.06590)
- [vsyncer公式実装](https://github.com/open-s4c/vsyncer)
- [libvsync](https://github.com/open-s4c/libvsync)
- 用途：Await Model Checkingの適用条件、待機、orderingの検証。

### R10. メモリモデルの公平性

- Ori Lahav, Egor Namakonov, Jonas Oberhauser, Anton Podkopaev, and Viktor Vafeiadis. “Making Weak Memory Models Fair.” PACMPL 5, OOPSLA, 2021.
- [DOI](https://doi.org/10.1145/3485475)
- [著者公開PDF](https://people.mpi-sws.org/~viktor/papers/oopsla2021-fairness.pdf)
- [証明artifact](https://github.com/weakmemory/fairness)
- 用途：Livenessの仮定、メモリの公平性、既存証明の再利用範囲。

### R11. RELINCHE

- Pavel Golovin, Michalis Kokologiannakis, and Viktor Vafeiadis. “RELINCHE: Automatically Checking Linearizability under Relaxed Memory Consistency.” POPL 2025.
- [DOI](https://doi.org/10.1145/3704906)
- [学会公式ページ](https://popl25.sigplan.org/details/POPL-2025-popl-research-papers/70/RELINCHE-Automatically-Checking-Linearizability-under-Relaxed-Memory-Consistency)
- [著者artifact v2](https://zenodo.org/records/13992580)
- 用途：呼び出し回数を制限したrefinementと機能的正当性。

### R12. Iris / iRC11 / RustBelt relaxed memory

- Hoang-Hai Dang, Jacques-Henri Jourdan, Jan-Oliver Kaiser, and Derek Dreyer. “RustBelt Meets Relaxed Memory.” POPL 2020.
- [DOI](https://doi.org/10.1145/3371102)
- [公式研究ページ](https://plv.mpi-sws.org/rustbelt/rbrlx/)
- [Iris公式](https://iris-project.org/)
- [iRC11実装](https://gitlab.mpi-sws.org/iris/gpfsl)
- [ORC11実装](https://gitlab.mpi-sws.org/iris/orc11)
- [出版時artifact](https://zenodo.org/records/3539237)
- 用途：Relaxed-memory separation logic、所有権、資源回収、機械証明。

### R13. wfspan

- Xiangzhen Ouyang and Yian Zhu. “wfspan: Wait-free Dynamic Memory Management.” ACM Transactions on Embedded Computing Systems 21(4), Article 43, 2022.
- [DOI](https://doi.org/10.1145/3533724)
- 用途：対象アロケータの基礎となるアルゴリズム。実装との差分と原論文の契約を実験準備時に確認する。

### R14. LLMによる並行プログラムの分析

- Ridhi Jain and Rahul Purandare. “Assessing Large Language Models in Comprehending and Verifying Concurrent Programs across Memory Models.” arXiv:2501.14326v2, 2025.
- [著者公開版](https://arxiv.org/abs/2501.14326v2)
- 用途：静的コード解析baseline、並行性・メモリモデルに関するLLM評価。
- 本計画では、同論文で評価されたモデルと今回のエージェントを区別する。

### R15. エージェント評価と費用

- Sayash Kapoor, Benedikt Stroebl, Zachary S. Siegel, Nitya Nadgir, and Arvind Narayanan. “AI Agents That Matter.” Transactions on Machine Learning Research, 2025.
- [著者公式ページ](https://agents.cs.princeton.edu/)
- [著者所属機関の出版情報](https://collaborate.princeton.edu/en/publications/ai-agents-that-matter/)
- 用途：費用を制御した評価、達成度と費用の同時評価、再現性。

### R16. 新規ケースと評価情報の分離

- Ibragim Badertdinov et al. “SWE-rebench: An Automated Pipeline for Task Collection and Decontaminated Evaluation of Software Engineering Agents.” NeurIPS 2025, Datasets and Benchmarks Track.
- [公式Proceedings](https://proceedings.neurips.cc/paper_files/paper/2025/hash/21bec6ace947b1b58967b945c8ac0f10-Abstract-Datasets_and_Benchmarks_Track.html)
- [著者公開版](https://arxiv.org/abs/2505.20411)
- [著者の評価方法説明](https://swe-rebench.com/about)
- 用途：情報漏洩、ケースの更新、反復試行を含むagent評価。

### R17. 実行環境とログによる再現

- SWE-bench authors, Evaluation Guide.
- [公式評価ガイド](https://www.swebench.com/SWE-bench/guides/evaluation/)
- [公式リポジトリ](https://github.com/SWE-bench/SWE-bench)
- 用途：実行環境の固定、ケースごとの成果物・判定・ログを保存する設計の参考。

### R18. Agent Skillsの形式仕様

- Agent Skills project, “Specification.”
- [公式仕様](https://agentskills.io/specification)
- [仕様と参照実装の公式リポジトリ](https://github.com/agentskills/agentskills)
- 用途：SKILL.mdのfrontmatterとMarkdown本文、参照ファイル、形式検査、版固定。
- 形式検査と、検証手順の正しさ・有効性の評価は別に実施する。ツール権限は実験runnerで制御する。

### R19. Skill出力品質の評価

- Agent Skills project, “Evaluating skill output quality.”
- [公式評価ガイド](https://agentskills.io/skill-creation/evaluating-skills)
- 用途：同一課題でのskill有無比較、clean context、snapshot、token・時間・採点結果の保存。
- ガイドを参考にした反復改良は公開の開発段階で実施し、本評価の採点基準とskillを事前に固定する。

## 付録A. エージェントへの共通指示テンプレート

以下は実装時に固定するプロンプトの原案である。ツール条件の操作資料だけを追加し、結論を誘導するケース固有の説明を含めない。

~~~text
対象snapshot、property、メモリモデル、境界、前提を確認し、
この範囲における不具合の有無を解析してください。

提出物：
1. 結論。
2. 関係するソース箇所と操作。
3. 違反すると判断したproperty。
4. 必要な実行条件と反例の根拠。
5. 実行した検査、設定、生成した成果物。
6. 実装とモデルの対応、および追加した仮定。
7. 未確認事項と結論が成立する範囲。

利用可能な操作と資源上限はmanifestに従ってください。
対象snapshotとpropertyは固定されます。
新たなfindingと判断の更新を、結果schemaに従って随時保存してください。
~~~

A0では読解・検索・推論の操作だけを与える。A1〜A3には指定ツールの操作とケース固有資産の作成を与える。採点側の正解情報は全条件から分離する。

S1には、固定版の対象SKILL.mdの明示的読込指示を追加する。S0/S1で対象仕様と提出物は同じにする。この共通テンプレートは実験入力であり、成果物となるSKILL.mdの内容は公開実験から別途作成する。

## 付録B. ケースの受入記録テンプレート

~~~yaml
case_id: "<中立的ID>"
component: "<構成要素>"
family_id: "<共通機構>"
split: "public | sealed | exploratory"
source_snapshot: "<固定snapshot>"
property:
  id: "<property ID>"
  statement: "<検証する性質>"
memory_model:
  name: "<参照モデル>"
  version: "<固定版>"
parameters: {}
bounds: {}
assumptions: []
implementation_mapping: "<対応表>"
oracle:
  label: "VIOLATION | SATISFIES_IN_SCOPE | UNRESOLVED"
  evidence: []
  independent_validation: []
  residual_dependencies: []
review:
  accepted: false
  rationale: "<採否の根拠>"
~~~

この記録のoracle、family分類等の評価用情報は、エージェントへ渡す公開manifestから分離する。

