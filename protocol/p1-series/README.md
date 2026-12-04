# P1 実装系列・分割監査

監査IDは `P1-SERIES-01`。全17対象を選択した構成要素の共有範囲に基づき14系列に割り付けた。Trainは4対象・3系列、Developmentは4対象・3系列、評価Aは4対象・3系列、評価Bは5対象・5系列。評価BのF14は留保枠で、B005は系列境界の追加確認が必要な候補とする。系列割付、対象ごとの中立ケースID、照合入力のSHA-256は[監査台帳](manifest.json)に記録した。

この監査は[研究計画 §6・§16.1](../../plan.md#6-ケース集合)、[訓練指針](../../training.md)、[対象一覧](../../weak_memory_top_conference_target.md)、P0の固定ソース記録と引渡し、P1の候補メタデータおよび契約に基づく。原版、派生版、変更版、修正版、ハーネス、実行条件と反復には同一系列IDを適用する。候補の性質の判定、元実装との対応、実行ファイルの照合と配布隔離の実証は、それぞれ独立oracle・資産受入・P2の検証に残る。

## 系列と割付

| 系列 | 分割 | 対象 | 割付の根拠と選択範囲 |
|---|---|---|---|
| F01 | 評価A | T01 wf_alloc | 固定dummyを交替しspanとnodeを譲渡するSPMC span list。版付きCAS2を抽象契約で表す。 |
| F02 | 評価A | T02 awkernel_sync | 直接 `RwLock` のreader/writer stateとwake counter。保護した値と完了writer更新を抽出する。 |
| F03 | Train | T04 ShflLock、T09 SynCord | SynCordのLinux側にShflLockのportがあり、`shuffle_waiters` の待機link、leader、wait countに基づく候補選択を継承する。固定hookによるpolicy変更も同系列とする。 |
| F04 | Train | T16 snmalloc | remote batchのback交換、link公開、単一consumer drain/resetとcallbackへの所有権引渡し。 |
| F05 | Train | T05 Read-Log-Update | readerのversion/run counterによるコピー選択、公開、writerのwriteback。 |
| F06 | Development | T10 scalloc | 48-bit pointerと16-bit tagをpackしたheadのCAS、remote listの一括detach、ownerへの移転。 |
| F07 | Development | T12 Hyaline、T13 Crystalline | Hyaline-1Sから派生。P0台帳の `hyaline/lfsmr.h`、`hyaline/bits/lfsmr_cas1.h`、`hyaline/bits/gcc_x86.h` のSHA-256は両固定版で一致する。HyalineのCAS1退役batchとCrystalline-Lのera/reservationを同系列とする。 |
| F08 | Development | T17 wCQ | 固定addonでのringのslot/cycleとFIFO fast path。参照ソース一覧にはnative backendも含まれるため、配布範囲が抽象契約に限られることを資産受入で点検する。 |
| F09 | 評価A | T08 Silo、T11 Masstree | Siloの同梱 `masstree` gitlinkは同一リポジトリの旧版 `1150824e6a10a0384ba4bfed6b916ce62f96315f`。旧版からT11固定版に続く `stable`、`has_changed`、`unlock` の構造を根拠に、Silo固有のtupleとMasstree leafを同系列へ置く。 |
| F10 | 評価B | T03 Arctic | B001は固定edgeの点更新公開、freeze、読取り。固定arenaの論理CAS2契約。 |
| F11 | 評価B | T06 TCLocks | B002は公開済み依頼1個に対するKOMbの結果と完了通知。x86-64 TSOと整列mixed-sizeアクセスの契約。 |
| F12 | 評価B | T07 IntervalVM | B003はLinuxの区間unlink・局所refcount・RCU callback。固定版LKMMとLinux RCUの契約。 |
| F13 | 評価B | T14 General-purpose RCU | B004はZenodo v2のORC11 guard・epoch・退役。台帳の `code.v` の記載ハッシュはP0のv2と一致し、証明再実行は保留。 |
| F14 | 評価B・留保 | T15 Cxlalloc | B005は単一host・cache coherent・無故障のslab metadata publish/claim。CXL固有の可視性・永続性・回復には参照モデルとoracleの確立が必要。現在の断片とF06の重複点検も保留。 |

根拠資料。[P0 対象別仕様・系列境界](../p0-spec/README.md#系列の境界案) · [P0 固定ソースとgitlink](../p0-spec/sources.json) · [P0からP1への引渡し](../p0-to-p1.md) · [公開候補manifest](../p1-public-design/manifest.json) · [評価A中立引渡し](../../benchmark/sealed/design/eval-a/verification/handoff.json) · [評価B候補台帳](../../benchmark/sealed/design/eval-b/candidate-inventory.json)

### 分割をまたぐ共有範囲

- **F01・F04・F06。** T01のremote MPSCにはT16と共通する交換後のlink公開がある。T01のremote側はproducerが自身のnextに旧headを記録する逆向きchainで、T16は旧末尾link/frontを公開し単一consumerがresetする。EA001の契約はT01のSPMCを選び、複数consumerによる版付きCAS2と旧dummyの譲渡を観測する。T10のtag付き単一head CASによる一括detachもこの契約の範囲外にある。T01でremote系列を課題化する変更はF04との具体的な共有手順を再点検し、共通部分を使う課題を同じ分割へ置く。[P0系列F01・F04・F06](../p0-spec/README.md#系列の境界案) · [EA001契約](../../benchmark/sealed/design/eval-a/inputs/baseline/EA001/contract.md)
- **F02・F03・F11。** T02のMCSとT04のAQSにはtail swap、predecessor.nextの公開、wait nodeのsignalが共通する。EA002は `RwLock` に固定する。T06同梱のAQSヘッダーはT04と記載SHA-256が一致し、C本体は差分を持つ。B002は公開済み依頼を初期条件に置き、KOMbの結果と完了通知のみを扱う。MCS・AQS・queue handoffを評価範囲に加える場合はF03への統合を点検する。T04の公開manifestの選択行はAQS取得と解放を記録している。 `shuffle_waiters` 本体の範囲を使う公開課題では、その対応を資産受入に明記する。[P0系列F02・F03・F11](../p0-spec/README.md#系列の境界案) · [EA002契約](../../benchmark/sealed/design/eval-a/inputs/baseline/EA002/contract.md) · [B002契約](../../benchmark/sealed/design/eval-b/B002/input/contract.md) · [公開候補manifest](../p1-public-design/manifest.json)
- **F05・F07・F12・F13。** 読取り区間と回収は共通知識として扱う。RLUのコピー選択・writeback、Hyaline系のbatch/reservation、IntervalVMのLinux callback契約、ORC11 v2のguard/epochは区別できる。許可された記録ではF13の実装をF12のLinux backendとして使う根拠は確認できなかった。T03の回収とSMRはB001の選択範囲外。[P0対象別仕様](../p0-spec/README.md#対象別の仕様候補) · [B001契約](../../benchmark/sealed/design/eval-b/B001/input/contract.md) · [B003契約](../../benchmark/sealed/design/eval-b/B003/input/contract.md) · [B004契約](../../benchmark/sealed/design/eval-b/B004/input/contract.md)
- **F07・F08・F01・F10。** F07とF08のnative atomic補助コードには共通部分がある。Hyaline/Crystallineの回収とwCQのFIFOの手順には別の系列IDを維持し、このnative backend自体を課題にする場合は両系列の統合を点検する。F01のversion付きhead/dummy、F10のedgeのfreeze/置換、F08のslot/cycleは、広幅CASの用途と状態遷移が異なる。共通のCAS・Acquire/Releaseだけで系列を統合する理由は生じない。[P0系列F07・F08・F10](../p0-spec/README.md#系列の境界案) · [公開候補manifest](../p1-public-design/manifest.json) · [EA001契約](../../benchmark/sealed/design/eval-a/inputs/baseline/EA001/contract.md) · [B001契約](../../benchmark/sealed/design/eval-b/B001/input/contract.md)
- **F14とF06・F09・F10。** B005にはID/version/indexのpackが残るが、初回version、1回のpushとpop、再利用なし、他contextのhelpと故障回復を除いた条件では、Detectable CAS固有の動作を観測できない。F06の一括detachとB005の単一claimは異なるものの、tag付きheadのCAS・linkを使った公開部分に具体的な重複が残り得る。B005は状態遷移の共有範囲を独立に確認するまで評価Bの転移の根拠に採用しない。具体的な手順の共有を確定した課題は同じ分割に置く。T15には比較用 `extern/silo` があり、F10とのribbit系依存もP0で確認された。B005の契約はCxlalloc coreの有限値写像に限定し、比較用Siloや共通primitiveを加える変更には再点検を要する。[P0系列F06・F10・F14](../p0-spec/README.md#系列の境界案) · [P0 gitlink台帳](../p0-spec/sources.json) · [B005契約](../../benchmark/sealed/design/eval-b/B005/input/contract.md)

## 評価Aの公開基準と留保範囲

`case.json` 全63件を中立引渡しと突合し、引渡し固有の `path` と `preparation_status` を分けて比較した。4基準・48 E1・8 E2・3 X13で、ケースID、target、基準、共有契約、property、参照CAT、観測条件の対応が一致した。63件の記載状態はすべて独立レビュー待ち。P0の4構成要素案に対応する候補数で、F09のT08とT11は独立系列数では1件と数える。

E0への追加候補は照合範囲に記載がなく、現行案のE0入力はEA001–EA004を基準とする。E1も同じ構成要素の読み取り専用基準と契約を使う。各E1は対応する公開基準とproperty・参照モデル・具体的な対象機構を共有する。48件すべては基準と名目パラメータが1項目以上異なり、同じ記載snapshotハッシュを持つE1もなかった。E1のパラメータ変更には、公開基準に近い基礎シナリオが含まれる。追加E0ケースを採用する場合は、対象、同期・所有権の状態遷移、操作列と競合の役割、試験する機構の単位でE1との重複を独立に点検する。メタデータでは近接変異の由来や同じ基礎シナリオから派生したかを判定できない。

| E0基準と契約の機構 | E1の名目差分と件数 |
|---|---|
| [EA001](../../benchmark/sealed/design/eval-a/inputs/baseline/EA001/contract.md) T01。producer 1、consumer 2、span 2、node 3。最大2回の投入と取得／空／競合、返却確認、旧dummy譲渡。基準の第2投入は別span。 | consumer 2→3が3件、各consumerのpop上限2→3が3件、返却poll 4→5が2件、再利用0→1が3件、consumer 2→3と再利用0→1の組合せが1件。 |
| [EA002](../../benchmark/sealed/design/eval-a/inputs/baseline/EA002/contract.md) T02。reader 1、writer 2、各1操作。state・wake、guard中のpayloadとwriterの合計。 | poll上限3→2が6件、reader 1→2（worker計3）が6件。 |
| [EA003](../../benchmark/sealed/design/eval-a/inputs/baseline/EA003/contract.md) T08。writer 1、reader 2。1 tupleのversion前後確認とin-place更新。 | reader 2→1が5件、writer 1→2とreader 2→1の組合せが6件、reader 2→1と `ALLOW_INTENT` 1→0の組合せが1件。 |
| [EA004](../../benchmark/sealed/design/eval-a/inputs/baseline/EA004/contract.md) T11。writer 1、reader 2。leaf 1個、固定keyと2候補slotのpermutation、dirty/retry、version再確認。 | reader 2→1が6件、writer 1→2とreader 2→1の組合せが5件、同構成でretry上限4→3も加えたものが1件。 |

### E2とX13

E2の8件はいずれも別々のE1を指し、target・基準・契約・property・参照モデル・表現属性・全名目パラメータが対応する。各組は記載ハッシュが異なる。実装差分の意味、変更追従の対象範囲、独立oracleとハーネス受入は候補段階に残る。E2の変更と資産の引継ぎを、対応するE1および該当run IDに結び付ける。

| 基準 | E2 ← 対応E1 |
|---|---|
| EA001 | EA201 ← EA121、EA202 ← EA119 |
| EA002 | EA203 ← EA111、EA204 ← EA114 |
| EA003 | EA205 ← EA142、EA206 ← EA108 |
| EA004 | EA207 ← EA113、EA208 ← EA101 |

X13はT01のEA122を基準とし、固定arena、producer 1、返却poll上限4、2回の投入枠と保存propertyを共通にする。契約上は強CAS2、返却後の再投入、周回しない抽象tagを保つ。各候補のメタデータ差分は1軸で、pop上限を増やす場合はconsumer全体の試行数も増える。ケースごとの契約保持、独立oracle、使用手法が対応する境界は未確認。

| 比較 | consumer 数 | 各consumerのpop上限 | 再投入上限 |
|---|---:|---:|---:|
| EA122（E1基準） | 2 | 2 | 1 |
| EA301 | 3 | 2 | 1 |
| EA302 | 2 | 3 | 1 |
| EA303 | 2 | 2 | 0 |

**EA303は公開E0基準の再使用にあたる。** EA303とEA001は、parameter・property・参照CAT・契約・記載snapshot SHA-256（`e1bb10a145062441bea97cdeae7d4947efcb97e732ff3abadcfafcf8c28d42fc`）が同一。X13で採用するときは既知の基準へ戻す再利用感度比較として記録し、E0で提供済みの入力とE0資産の引継ぎ条件を明示する。未使用境界として比較する設計では差替えが必要。基準／E1／E2／X13・公開候補・評価Bのソースについて、許可された台帳が記載するsnapshot／入力ソースハッシュに確認できた重複はこの1組。

根拠資料。[評価A中立引渡し](../../benchmark/sealed/design/eval-a/verification/handoff.json) · [EA001](../../benchmark/sealed/design/eval-a/inputs/baseline/EA001/case.json) · [EA122](../../benchmark/sealed/design/eval-a/inputs/e1/EA122/case.json) · [EA303](../../benchmark/sealed/design/eval-a/inputs/x13/EA303/case.json) · [P0のX13候補](../p0-spec/README.md#x13-の代表候補)

## 混入点検と受入状態

- 公開manifestの16件はTrainとDevelopmentに8件ずつ、各対象に2件ずつ。公開snapshotの指定先は全件 `benchmark/public/train-development/` で、評価A・Bのtarget IDや系列IDとの交差はない。選択した22件のP0参照はcommit・リポジトリ・ファイル記載ハッシュがP0台帳と一致した。
- 評価Bの候補5件は入力契約の実バイトのSHA-256が候補台帳と一致した。B001・B002・B003・B005の契約の固定commitと、B004の `code.v` の記載ハッシュはP0台帳と対応する。B001–B004は独立レビュー待ち。B005の追加条件はF06との共有範囲の判定。CXL host間・障害を含む新規ケースにも別の参照モデルとoracleが要る。
- P2では配布物の実ファイル、間接参照先、読み取り専用範囲、検索とネットワークで到達できる資料を確認する。Train・Development、P2の公開runner試験、skill作成時は許可した公開ケースだけを配布する。評価Aの基準はskill凍結後に同じ構成要素へ配布する。条件・反復ごとに専用の作業領域と初期履歴を用い、他runと評価側の隔離領域へのアクセス拒否を確認する。中立IDと受入状態は統括に渡す記録とし、作成履歴、想定する答え、参照反例、既知の答えに直結する履歴は評価側で保管する。E1/E2/X13の対応は関係する試行と評価側の割付に必要な範囲で扱う。
- P1の系列割付は選択範囲に適用できる。ケース受入は独立oracle、元実装への対応、境界・打切りの確認に従う。公開原版、論文、公開証明の事前学習による既知性は残存し得る。実験中に制御したアクセスと、公開由来の既知性を報告時に区別する。

根拠資料。[研究計画 §6.5](../../plan.md#65-データ分割と情報管理) · [研究計画 §16.1](../../plan.md#161-実験運営の役割分担) · [訓練指針](../../training.md) · [監査台帳](manifest.json)
