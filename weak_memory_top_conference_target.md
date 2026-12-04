# Weak memory model検証の対象候補：SOSP・OSDI等の論文と公開実装

調査日：2026年12月4日  
用途：`wf_alloc`・`awkernel_sync`と併せて、弱メモリ並行プログラムの検証手法を比較する公開対象の調査。実装系列ごとの割付案は[研究計画 §6.2](plan.md#62-集合の構成)を参照する。

## 1. 推奨する対象構成

**外部の実装候補として、ShflLock、Read-Log-Update、scalloc、snmalloc、Arcticを優先する。正解判定の根拠を補強する形式化済みアルゴリズムとして、PLDI 2025のRCUを加える。** この構成で、排他制御、遠隔解放、所有権移譲、公開と回収、楽観的な読取り、複雑なCAS操作を比較できる。

SOSP・OSDIの採択研究を7件、EuroSys・ASPLOS・PLDI・OOPSLAの研究を6件、対象分野との適合性が高い専門会議の研究を2件選んだ。以下の優先順位、抽出範囲、検証性質、作業量の見込みは、本実験に向けた提案である。会議、アルゴリズムの特徴、公開成果物については、会議公式ページ、著者論文、著者リポジトリを根拠とする。

| 実験上の役割 | 優先候補 | 採用する理由 | 最初に切り出す範囲 |
|---|---|---|---|
| 排他制御の外部評価 | ShflLock（SOSP 2019） | キューロックの基本構造に、待機列の並べ替えが加わる | 1種類のspinlock、待機ノード公開、引継ぎ、shuffling |
| 公開とメモリ回収の外部評価 | Read-Log-Update（SOSP 2015） | コピーの公開、version、readerの終了、回収が相互作用する | 共有オブジェクト1個に対するreader/writer protocol |
| アロケータの所有権・再利用 | scalloc（OOPSLA 2015） | remote free、span所有権、tagged pointerを含む | `RemoteFreeList`、`PopAll`、spanの状態遷移 |
| アロケータのAcquire/Release | snmalloc（ISMM 2019） | 解放済みメモリをmessageとして返す実装が対象に近い | `FreeListMPSCQ`のenqueue、drain、reset |
| Rustでの外部一般化 | Arctic（OSDI 2026） | Rustのlock-free木構造と128-bit CASを含む | ノード公開、freezing、点操作。回収は段階的に追加 |
| 正解判定の根拠の補強 | General-purpose RCU（PLDI 2025） | relaxed memory下の仕様と機械証明成果物がある | reader参加・離脱、epoch更新、fenceによる同期 |

SOSP・OSDIの範囲で構成する場合の優先群は、ShflLock、Read-Log-Update、Arcticである。TCLocksとIntervalVMは、実装環境への依存を含む追加の難しい課題として適している。

本調査では文献・README・主要ソースを確認した。検証用ハーネスの構築、ビルド、モデル検査、バグの再現は今後の実験で行う。各ツールへの適合性は、小部品を使った予備実験で判定する。

## 2. SOSP・OSDIの候補

| ID | 対象 | 会議 | 公開実装 | 弱メモリ検証の主題 | 実験上の位置づけ |
|---|---|---|---|---|---|
| OS01 | Arctic | OSDI 2026 | Rust | 128-bit CAS、ノード公開、freezing、safe memory reclamation | Rustでの一般化評価 |
| OS02 | ShflLock | SOSP 2019 | C、userspace／Linux実装 | キュー公開、待機列の並べ替え、lock handoff | 排他制御の優先候補 |
| OS03 | Read-Log-Update（RLU） | SOSP 2015 | C | ログとコピーの公開、version、writeback、回収 | 公開・回収の優先候補 |
| OS04 | TCLocks | OSDI 2023 | C、x86-64 asm、Linux実装 | delegation request、combiner、結果と完了通知 | ロックの追加難問 |
| OS05 | IntervalVM／concurrent interval skiplist | SOSP 2025 | Linux C | interval更新、局所ロック、RCUによる探索・回収 | OS実装への一般化 |
| OS06 | Silo | SOSP 2013 | C++ | tuple version、OCC、commit公開、epoch回収 | version検証の追加候補 |
| OS07 | SynCord | OSDI 2022 | Linux C、eBPF | 同期policyの変更、既存ロックとの契約 | 変更追従の評価 |

### 2.1 Arctic：Rustと128-bit CASの外部評価

**論文**：Newton Niほか, [Arctic: A Practical Lock-Free Adaptive Radix Tree](https://www.usenix.org/conference/osdi26/presentation/ni), OSDI 2026, pp. 739–754。

- [論文PDF](https://www.usenix.org/system/files/osdi26-ni.pdf)
- [公式コード](https://github.com/nwtnni/arctic)
- [atomic等の抽象化層 `src/sync.rs`](https://github.com/nwtnni/arctic/blob/main/src/sync.rs)
- [並行操作 `src/concurrent/`](https://github.com/nwtnni/arctic/tree/main/src/concurrent)
- [ノード表現 `src/raw/`](https://github.com/nwtnni/arctic/tree/main/src/raw)

Arcticはlock-freeなAdaptive Radix Treeであり、freezingによる調整と、操作対象のkeyを利用した回収方式を提案する。Rust実装には128-bit CASがあり、既存のRust対象から別のアルゴリズムへ評価を広げる候補になる。公式READMEは、点操作のlinearizability、range/prefix scanの仕様、128-bit CASとプラットフォームに関する条件を記載している。

**抽出案**：最初は固定した少数ノードに対するlookup、insert、removeと、ノードのfreeze／置換を扱う。次に論文の回収方式を有効にし、保護情報の公開と回収を追加する。現行コードには複数の回収方式があるため、選ぶ方式と設定を記録する。

**検証性質の提案**：

1. 公開されたノードの初期化済みフィールドをreaderが観測する。
2. freeze済みノードの更新・置換が定めた状態遷移に従う。
3. 点操作の有限履歴が逐次map仕様と整合する。
4. 保護中のノードを回収せず、再利用で世代を取り違えない。

**導入の論点**：128-bit操作の原子性を検証環境で保持する。2個の独立した64-bit atomicに分解したモデルには、別の意味論が生じる。`src/sync.rs`は計装の入口になるが、128-bit CAS、raw pointer、回収方式への対応を予備実験で確認する。READMEのテスト・proof sketchの記述と、弱メモリ下の機械検証の完了を、それぞれの保証範囲に沿って記録する。range/prefix scanは論文に示された非線形化可能な仕様を採用する。

### 2.2 ShflLock：待機列の並べ替えを含む排他制御

**論文**：Sanidhya Kashyap, Irina Calciu, Xiaohe Cheng, Changwoo Min, Taesoo Kim, [Scalable and Practical Locking with Shuffling](https://gts3.org/assets/papers/2019/kashyap:shfllock.pdf), SOSP 2019。

- [公式コード・artifact](https://github.com/sslab-gatech/shfllock)
- リポジトリ内のuserspace実装：`ulocks/`
- リポジトリ内のLinux実装・patch：`klocks/`

ShflLockはNUMAを意識した待機列のshufflingを行うロック群であり、spinlock、blocking mutex、reader-writer lockを提供する。`awkernel_sync`の排他制御と比べる課題として、キューの公開・引継ぎに、並べ替えの競合を加えられる。

**抽出案**：まずuserspaceのspinlockを1種類選び、3 thread、2種類のNUMA node ID、有限個の待機ノードで構成する。NUMA node IDはpolicyの入力とし、実機の性能差とは分けて扱う。次にreader-writer版へ展開する。

**検証性質の提案**：相互排他、unlock前の書込みの後続lock取得者への公開、キューからの待機者の欠落防止、ノードの二重接続防止、shufflingとhandoffの競合時の整合性。starvationや進行性を評価する場合には、schedulerとshuffling policyの公平性条件を仕様化する。

**導入の論点**：userspace版とkernel版の同期操作を対応付け、それぞれのプラットフォーム契約を保持する。最初の評価では1実装に固定し、他のvariantへの移植・変更追従を別タスクにすると、エージェントの作業量を説明しやすい。

### 2.3 Read-Log-Update：コピーの公開、writeback、回収

**論文**：Alexander Matveev, Nir Shavit, Pascal Felber, Patrick Marlier, *Read-Log-Update: A Lightweight Synchronization Mechanism for Concurrent Programming*, SOSP 2015, pp. 168–183。

- [DOI](https://doi.org/10.1145/2815400.2815406)
- [会議公式の論文概要](https://sigops.org/s/conferences/sosp/2015/current/abstracts.html)
- [公式コード](https://github.com/rlu-sync/rlu)
- [利用方法](https://github.com/rlu-sync/rlu/blob/master/README-RLU.md)
- [中心実装 `rlu.c`](https://github.com/rlu-sync/rlu/blob/master/rlu.c)、[`rlu.h`](https://github.com/rlu-sync/rlu/blob/master/rlu.h)

RLUはRCUの考え方を拡張し、readerの読取りと、複数writerによるコピー・ログを使った更新を協調させる。コピーを公開する順序、readerが参照するversion、元オブジェクトへのwriteback、メモリ回収が一つの課題に現れる。

**抽出案**：共有オブジェクト1個、reader 2、writer 1から始める。copyの初期化、公開、readerの参照先選択、reader終了、writeback、freeを含める。writerを2に増やし、abortや競合解決を追加する。

**検証性質の提案**：未初期化コピーの参照防止、read section内のversion整合性、readerが使用中の元領域・コピーの回収禁止、abort後の所有権の整合性。

**導入の論点**：元実装は`volatile`、GCCの`__sync_*`、barrier等を使う。各操作のコンパイラ・ISA上の契約を明記し、検証用atomic操作との対応を成果物に含める。C11/C++モデル向けの移植を行う場合は、移植版を独立した評価対象として識別する。

### 2.4 TCLocks：delegationと完了通知

**論文**：Vishal Guptaほか, [Ship your Critical Section, Not Your Data: Enabling Transparent Delegation with TCLOCKS](https://www.usenix.org/conference/osdi23/presentation/gupta), OSDI 2023, pp. 1–16。

- [論文PDF](https://www.usenix.org/system/files/osdi23-gupta.pdf)
- [公式コード](https://github.com/rs3lab/TCLocks)
- [artifact guide](https://rs3lab.github.io/TCLocks/docs/artifact.html)
- [userspace実装 `komb.c`](https://github.com/rs3lab/TCLocks/blob/master/src/userspace/litl/src/komb.c)
- [関連header `komb.h`](https://github.com/rs3lab/TCLocks/blob/master/src/userspace/litl/include/komb.h)

TCLocksでは、待機者がcritical sectionの実行情報をstack上に用意し、combinerが軽量context switchを使って代理実行する。相互排他に加え、requestの公開、実行の所有権、結果と完了通知の順序を評価できる。

**抽出案**：queueへのrequest登録、combinerによる受領、抽象的なcritical section、完了通知をモデル化する。context switchには、入力・出力とアクセス可能なstack領域の契約を与える。

**検証性質の提案**：critical sectionの同時実行防止、requestの重複実行防止、完了を観測したcallerからの結果の可視性、待機ノードの安全な再利用。

**導入の論点**：Cとx86-64 inline assembly、stackの操作がある。最初に小さな同期protocolを抽出し、機械命令を含む実装との対応検証を拡張課題とする。契約で抽象化したcontext switchの性質は、検証結果の前提に含める。

### 2.5 IntervalVM：OSの区間構造とRCU

**論文**：TaeWoo Kim, Youngjin Kwon, Jeehoon Kang, *Scalable Address Spaces Using Concurrent Interval Skiplist*, SOSP 2025, pp. 1131–1148。

- [DOI](https://doi.org/10.1145/3731569.3764807)
- [会議公式の採択論文一覧](https://sigops.org/s/conferences/sosp/2025/accepted.html)
- [著者PDF](https://travis1829.github.io/assets/pdf/interval-vm.pdf)
- [公式artifact](https://github.com/kaist-cp/interval-vm)
- [固定artifact](https://zenodo.org/records/16917120)
- [Linux実装](https://github.com/travis1829/linux/tree/v6.8-interval_vm)

IntervalVMはconcurrent interval skiplistを使い、アドレス空間のmappingと同期を扱う。論文ではノード単位のロックと、RCUを使った探索を組み合わせている。OSの共有構造を含むため、Awkernelの同期部品からOS内データ構造への一般化を評価する候補になる。

**抽出案**：artifactの`ds_benchmark`を入口とし、区間のquery・allocation・mappingに必要な小部品を選ぶ。固定した少数区間の探索と更新を対象にし、後段で区間分割・結合と回収を追加する。

**検証性質の提案**：区間の重複や欠落を許さない更新、探索が参照するlinkと区間情報の整合性、削除ノードの早期回収防止、局所ロックで保護する範囲の整合性。

**導入の論点**：LinuxのRCU・atomic・lockの契約を含む。kernelの元コード、抽出コード、有限モデルの3段階を対応付ける。Linux用メモリモデルと一般的なC/C++モデルの区別を記録する。

### 2.6 Silo：tuple versionとcommitの公開

**論文**：Stephen Tu, Wenting Zheng, Eddie Kohler, Barbara Liskov, Samuel Madden, *Speedy Transactions in Multicore In-Memory Databases*, SOSP 2013, pp. 18–32。

- [DOI](https://doi.org/10.1145/2517349.2522713)
- [著者PDF](https://people.csail.mit.edu/stephentu/papers/silo.pdf)
- [公式コード](https://github.com/stephentu/silo)
- 主要な抽出箇所：`tuple.h`、`txn_proto2_impl.h`、`ticker.h`、`rcu.h`／`rcu.cc`

SiloはOCCを使うin-memory databaseである。write setのlock、versionの検証、データとtransaction IDの公開、epochを使った管理を含む。論文はTSO環境でのcompiler fenceの使い方を説明している。

**抽出案**：record 1～2個、transaction 2～3個に限定し、versionを前後で検査するreadと、write／unlockを対象にする。次の段階で複数recordのcommitとepoch回収を追加する。

**検証性質の提案**：検証に成功したreadのpayload整合性、データの書込みとversion／unlockの公開順序、保護中recordの早期回収防止。transaction全体のserializabilityは、履歴とcommit仕様を含む追加の性質として扱う。

**導入の論点**：TSOとcompiler fenceの前提を保持する。原実装をC++／RC11向けに移す作業は、対応する同期を導出するタスクとして計測する。volatile memoryの並行性とdurabilityの仕様はそれぞれモデルを定める。

### 2.7 SynCord：同期policyの変更追従

**論文**：Sujin Parkほか, [Application-Informed Kernel Synchronization Primitives](https://www.usenix.org/conference/osdi22/presentation/park), OSDI 2022, pp. 667–682。

- [公式framework](https://github.com/rs3lab/SynCord)
- [Linux実装](https://github.com/rs3lab/SynCord-linux)
- [artifact guide](https://rs3lab.github.io/SynCord/docs/artifact.html)

SynCordは、アプリケーションの情報を同期policyへ反映するframeworkである。artifactにはShflLockやCNA等のbranchがあり、policy hookと基盤ロックの契約を調べられる。

**抽出案**：選んだロックに対するpolicy変更を課題にし、変更後も安全性が保たれるか、エージェントが新しい前提や検証範囲を識別できるかを調べる。

**導入の論点**：基盤アルゴリズム、policy、branchを固定する。ShflLockと共通する部分を統計上の同系統として扱い、変更追従の能力を測る用途に割り当てる。policyのAPIや許される操作の範囲も課題仕様に含める。

## 3. EuroSys・ASPLOS・PLDI・OOPSLAの候補

| ID | 対象・論文 | 会議 | 公開成果物 | 検証対象としての価値 |
|---|---|---|---|---|
| EX01 | scalloc | OOPSLA 2015 | C++、論文artifact | remote free、tagged pointer、span所有権と再利用 |
| EX02 | Masstree | EuroSys 2012 | C++ | 楽観的読取り、version検査、node split、回収 |
| EX03 | Hyaline | PLDI 2021 | SMR実装、benchmark | readerの参加・離脱、retirement batch、回収 |
| EX04 | Crystalline | PLDI 2024 | SMR実装、artifact | reservation、helping、lock-free／wait-freeのvariant |
| EX05 | General-purpose RCUの検証 | PLDI 2025 | Coq／Rocqの形式化、Docker artifact | relaxed memoryの仕様と機械証明に基づく正解判定 |
| EX06 | Cxlalloc | ASPLOS 2026 | Rust、C FFI、test | CXL共有メモリ、coherence、回復protocol |

### 3.1 scalloc：アロケータと所有権移譲

**論文**：Martin Aigner, Christoph M. Kirsch, Michael Lippautz, Ana Sokolova, *Fast, Multicore-Scalable, Low-Fragmentation Memory Allocation through Large Virtual Memory and Global Data Structures*, OOPSLA 2015。

- [DOI](https://doi.org/10.1145/2814270.2814294)
- [著者プロジェクトページ](https://scalloc.cs.uni-salzburg.at/)
- [論文PDF](https://cs.uni-salzburg.at/~anas/papers/OOPSLA15-Scalloc.pdf)
- [公式コード](https://github.com/cksystemsgroup/scalloc)
- [論文artifact](https://github.com/cksystemsgroup/scalloc-artifact)

scallocはvirtual spanとグローバルな共有構造を使うアロケータである。remote freeをローカルの利用可能リストへ回収する処理とspanの再利用があり、`wf_alloc`と問題設定を対応付けやすい。

調査した現行実装のcommitは`9ef491c391f4d78c23990142ad8b51fa1c1879b8`。

- [`src/span.h`](https://github.com/cksystemsgroup/scalloc/blob/9ef491c391f4d78c23990142ad8b51fa1c1879b8/src/span.h)：`RemoteFreeList = Stack<64>`、remote free、`PopAll`によるローカル回収、owner・epochの状態遷移。
- [`src/stack.h`](https://github.com/cksystemsgroup/scalloc/blob/9ef491c391f4d78c23990142ad8b51fa1c1879b8/src/stack.h)：tagged pointerを使ったstack。`PopAll`の長さの扱いには利用条件がある。
- [`src/atomic_value.h`](https://github.com/cksystemsgroup/scalloc/blob/9ef491c391f4d78c23990142ad8b51fa1c1879b8/src/atomic_value.h)：64-bit atomicへの48-bit値と16-bit tagのpack。該当するload／store／CASではordering引数を省略している。

**検証性質の提案**：解放したblockの欠落・二重回収防止、同じspanのownerの一意性、古いepochによる操作の排除、再利用時のABA条件。

**導入の論点**：確認したatomic操作は既定のSeqCstである。memory orderを弱める課題を加える場合は、元の実装と変更後の実装を識別し、各変更の正否を独立に判定する。短いtagに縮約すると周回条件が変わるため、縮約の意味を明記する。公式READMEは実装の大幅な書換えを説明しているので、論文artifactと現行版を別の版として登録する。

### 3.2 Masstree：version検査と実装意味論の対応

**論文**：Yandong Mao, Eddie Kohler, Robert Morris, [Cache Craftiness for Fast Multicore Key-Value Storage](https://pdos.csail.mit.edu/papers/masstree:eurosys12.pdf), EuroSys 2012。

- [公式コード](https://github.com/kohler/masstree-beta)
- 調査したcommit：`11198427a1170654ca646dd20d96c8f349bca2bd`
- [`nodeversion.hh`](https://github.com/kohler/masstree-beta/blob/11198427a1170654ca646dd20d96c8f349bca2bd/nodeversion.hh)
- [`compiler.hh`](https://github.com/kohler/masstree-beta/blob/11198427a1170654ca646dd20d96c8f349bca2bd/compiler.hh)
- その他の入口：`masstree_get.hh`、`masstree_insert.hh`、`masstree_split.hh`、`kvthread.hh`

Masstreeは楽観的読取りと局所的な更新ロックを使う木構造である。固定ノード数の探索と更新から始め、splitの公開と回収を追加できる。

**検証性質の提案**：version検証に成功したときのpayload整合性、更新途中の読取りの再試行、split後の検索経路の整合性、参照中ノードの回収防止。

**導入の論点**：確認した`nodeversion.hh`の`v_`は通常の整数型であり、`compiler.hh`にはcompiler barrierとx86 atomic命令がある。元実装のプラットフォーム契約と、C++の言語メモリモデルに対応させる追加仮定を明示する。`getrange`は論文に記された操作別の仕様に従って評価する。

### 3.3 Hyaline：回収protocolの実装評価

**論文**：Ruslan Nikolaev, Binoy Ravindran, *Snapshot-Free, Transparent, and Robust Memory Reclamation for Lock-Free Data Structures*, PLDI 2021。

- [DOI](https://doi.org/10.1145/3453483.3454090)
- [会議公式](https://pldi21.sigplan.org/details/pldi-2021-papers/65/Snapshot-Free-Transparent-and-Robust-Memory-Reclamation-for-Lock-Free-Data-Structur)
- [公式コード](https://github.com/rusnikola/lfsmr)
- 抽出の入口：`hyaline/`

Hyalineはメモリ回収のschemeであり、`enter`／`leave`／`retire`、回収対象batch、参照管理を抽出できる。原論文と実装のvariantを対応付け、reader 2とreclaimer 1、有限arenaで評価を始める。

**検証性質の提案**：保護中nodeの回収防止、二重解放防止、retire情報の公開、再利用時の世代の整合性。安全性、回収の進行、未回収メモリの上限を個別に仕様化する。

**導入の論点**：対象variantのatomic backendと進行性の前提を固定する。benchmark環境の構築、protocolの抽出、oracleの作成を別々に計測すると、実装規模による費用を比較できる。PLDI 2021の本論文と、先行するPODC 2019のbrief announcementを文献上で区別する。

### 3.4 Crystalline：helpingと進行性の段階的な追加

**論文**：Ruslan Nikolaev, Binoy Ravindran, [A Family of Fast and Memory Efficient Lock- and Wait-Free Reclamation](https://www.ssrg.ece.vt.edu/papers/pldi24.pdf), PLDI 2024／PACMPL 8, Article 235。

- [DOI](https://doi.org/10.1145/3658851)
- [公式コード](https://github.com/rusnikola/wfsmr)
- [論文に対応するartifact DOI](https://doi.org/10.5281/zenodo.10775789)

CrystallineはHyalineを発展させた回収schemeであり、lock-free版とwait-free版を含む。reservationの公開、保護対象の検証、retirement、helpingの処理が課題になる。

**抽出案**：`Crystalline-L`のreservationとretirementから始め、`protect`を加え、次に`Crystalline-LW`／`Crystalline-W`のslow pathとhelpingを扱う。

**検証性質の提案**：保護nodeの回収防止、reservationの公開、retireの重複処理防止、helperから依頼元への結果公開。wait-freedomには対象primitive、stepの数え方、再試行とthread再利用の条件を記載する。

**導入の論点**：Hyalineと共通する設計系列を統計上で保持する。両方を使うときは、同系統内で複雑さが増した場合の性能差としても分析する。

### 3.5 PLDI 2025のRCU：形式化済み仕様を持つ対象

**論文**：Jaehwang Jung, Sunho Park, Janggun Lee, Jeho Yeon, Jeehoon Kang, *Verifying General-Purpose RCU for Reclamation in Relaxed Memory Separation Logic*, PLDI 2025／PACMPL 9, Article 147。

- [DOI](https://doi.org/10.1145/3729246)
- [会議公式](https://pldi25.sigplan.org/details/pldi-2025-papers/1/Verifying-General-Purpose-RCU-for-Reclamation-in-Relaxed-Memory-Separation-Logic)
- [著者が案内する形式化コード](https://github.com/kaist-cp/relaxed-memory-separation-logic/tree/pldi25)
- [固定artifact v2](https://zenodo.org/records/15167032)
- [論文・コードとの対応を確認できる著者ページ](https://park-sunho.github.io/)

この研究はrelaxed memory下のRCUの仕様と機械証明を提供する。固定artifactにはCoqの証明と、依存を含むDocker imageがある。readerの参加・離脱、epoch更新、fenceを含む同期を、仕様根拠の明確な小課題として利用できる。

**採用方法**：原論文と証明成果物から対象algorithm、定理、メモリモデル、前提を対応付ける。GenMC等の実行型ツール向けにコードを構成するときは、形式化対象から実行コードへの写像を作り、その作業を計測する。

**検証性質の提案**：readerの利用期間と回収の順序、必要なfenceの識別、正しい版に対する誤警報、保証の前提を適切に説明できるか。

**導入の論点**：形式化済みアルゴリズム・仕様のベンチマークとして登録する。定理が保証する対象と前提を、そのままoracleの適用範囲にする。変種の正否は、対応する反例または証明を別途確認する。

### 3.6 Cxlalloc：CXLのcoherenceを含む発展課題

**論文**：Newton Ni, Yan Sun, Zhiting Zhu, Emmett Witchel, *Cxlalloc: Safe and Efficient Memory Allocation for a CXL Pod*, ASPLOS 2026, Vol. 2, pp. 528–545。

- [DOI](https://doi.org/10.1145/3779212.3790149)
- [公式コード](https://github.com/nwtnni/cxlalloc)

CxlallocはCXLで共有するメモリのアロケータであり、Rustのcore、C FFI、複数processのtest等を提供する。host間coherenceや回復protocolを含めたアロケータの検証へ研究を発展させる候補になる。

**抽出案**：まず共有metadataの更新protocolと所有権を抽出し、次にhost間の可視性や回復を加える。

**導入の論点**：同一hostのcache-coherentな共有メモリ、CXL上のhost間可視性、crash後の回復、それぞれについてイベントとモデルを定める。通常のC/C++／Rustのメモリモデルの結果から主張できる範囲を明確にする。FPGAのmCAS等を利用する設定は、別の構成として固定する。

## 4. 対象領域との適合性が高い専門会議の候補

### 4.1 snmalloc：Acquire/Releaseとremote-free message

**論文**：Paul Liétarほか, *snmalloc: A Message Passing Allocator*, ISMM 2019。

- [DOI](https://doi.org/10.1145/3315573.3329980)
- [Microsoft Researchの論文PDF](https://www.microsoft.com/en-us/research/wp-content/uploads/2020/04/snmalloc.pdf)
- [会議公式](https://conf.researchr.org/details/ismm-2019/ismm-2019-papers/3/snmalloc-A-Message-Passing-Allocator)
- [公式コード](https://github.com/microsoft/snmalloc)

snmallocは、別threadが解放したメモリを割当て元へbatchのmessageとして返すアロケータである。`wf_alloc`と比較する用途では、対象の近さと、実装中のmemory orderの具体性が大きな利点になる。

調査した現行実装のcommitは`7cf6017b6481bf59c4a9a45033abb028025af70e`。

- 中心対象：[`src/snmalloc/mem/freelist_queue.h`](https://github.com/microsoft/snmalloc/blob/7cf6017b6481bf59c4a9a45033abb028025af70e/src/snmalloc/mem/freelist_queue.h)の`FreeListMPSCQ`。
- 関連対象：[`remoteallocator.h`](https://github.com/microsoft/snmalloc/blob/7cf6017b6481bf59c4a9a45033abb028025af70e/src/snmalloc/mem/remoteallocator.h)、[`remotecache.h`](https://github.com/microsoft/snmalloc/blob/7cf6017b6481bf59c4a9a45033abb028025af70e/src/snmalloc/mem/remotecache.h)。
- 既存test：[`freelist_mpscq.cc`](https://github.com/microsoft/snmalloc/blob/7cf6017b6481bf59c4a9a45033abb028025af70e/src/test/func/freelist_mpscq/freelist_mpscq.cc)。

enqueueは末尾のnextを初期化した後、`back.exchange(..., memory_order_acq_rel)`を行い、frontまたは前要素のnextへbatchを公開する。drain／resetにはacquire load、relaxed store、acq_rel exchangeがあり、frontのclearとbackのresetの順序がコードコメントで説明されている。

**抽出案**：producer 2、consumer 1、batch長1～2から始め、enqueueとdrain／resetを競合させる。

**検証性質の提案**：batchの保存、二重回収の防止、link公開後の初期化情報の可視性、producerの最終アクセス前の再利用防止、reset前後の世代の整合性。

**導入の論点**：single consumer等の利用契約と、公開途中のproducerに関する前提を保つ。queueの仕様は呼出し側を含む契約から定める。原論文と現行実装の変更が公式READMEで説明されているため、論文版と選択commitを別々に記録する。

### 4.2 wCQ：二倍幅CASとhelping

**論文**：Ruslan Nikolaev, Binoy Ravindran, *wCQ: A Fast Wait-Free Queue with Bounded Memory Usage*, SPAA 2022。

- [DOI](https://doi.org/10.1145/3490148.3538572)
- [著者の実験repository](https://github.com/rusnikola/wfqueue)
- [実装repository](https://github.com/rusnikola/lfqueue)
- [中心実装 `wfring_cas2.h`](https://github.com/rusnikola/lfqueue/blob/master/wfring_cas2.h)

wCQは二倍幅CASを使うwait-free queueである。slotの世代、fast／slow path、helpingを含み、アロケータやqueueの補完課題にできる。

**抽出案**：選んだ実装の容量条件を満たす最小のringから始め、少数producer／consumer、少数操作でenqueueとdequeueを競合させる。

**検証性質の提案**：FIFO、値の欠落・重複防止、slotの世代の整合性、payloadの公開、helperと依頼元の結果の整合性。

**導入の論点**：有限の履歴を逐次FIFO仕様と照合する。wait-freedomの主張には、primitiveとstep bound、schedulerに関する前提を記載する。同じrepositoryのSCQ等との共通部分を記録する。

## 5. 候補を比較するための軸

### 5.1 選定段階で記録する情報

| 軸 | 記録内容 | 本調査での例 |
|---|---|---|
| 元の対象との関連 | 排他制御、remote free、再利用、queue、OS内部構造 | ShflLock、snmalloc、IntervalVM |
| メモリ順序の課題 | publication、handoff、validation、reclamation、fence、CAS | RLU、Masstree、Arctic |
| 実装言語と環境 | Rust／C／C++、userspace／kernel、asm、FFI | Arctic、TCLocks、IntervalVM |
| メモリモデル | 言語モデル、ISA、Linux、CXLの可視性モデル | C++ atomic、TSO、Linux RCU |
| 仕様の粒度 | API、線形化可能な操作、scanの整合性、回収契約 | Arcticの点操作とscan |
| 正解根拠 | 証明、有限反例、履歴照合、独立レビュー | PLDI 2025 RCUの証明成果物 |
| 抽出規模 | thread数、node数、操作数、atomic種類、依存 | 3 thread、固定arena、CAS2 |
| 版の対応 | 論文、artifact、現行commit、設定 | scalloc、snmalloc |
| 由来の独立性 | 共通の基盤実装、後継研究、共通のモデル | HyalineとCrystalline、ShflLockとSynCord |

### 5.2 コーディングエージェントの作業量

作業量は以下の工程ごとに計測する。候補選定段階では、実測前の時間・token数を確定値として割り当てず、予備実験後に予算を固定する。

1. 論文・実装の理解と仕様抽出。
2. 対象commit・依存・設定の固定。
3. 小部品の抽出と実行環境の構築。
4. 元実装と検証モデルの対応付け。
5. ハーネス・assertion・履歴oracleの作成。
6. 検査の実行、失敗原因の切分け、反例の再現。
7. 結果の説明、保証範囲の記載、変更への追従。

入力・出力token、利用料金、tool呼出し、経過時間、検証器のCPU時間・memory、手戻り回数、人手介入を別々に記録する。共有するモデル化部品は初期構築費と対象ごとの追加費に分ける。使用可能なtoolと予算は条件間で固定する。

### 5.3 予備実験における構造上の難しさ

以下はソース構造からの見込みであり、実測結果とは区別する。

| 候補群 | 主な追加作業 |
|---|---|
| ShflLock、scalloc、snmalloc | 小部品の抽出、利用契約の整理、atomic計装、有限arena |
| RLU、Hyaline、Crystalline | 回収protocolと世代管理、複数の不変条件、variantの選択 |
| Arctic、wCQ | 二倍幅CASのモデル化、helping／状態遷移、進行性の前提 |
| Silo、Masstree | compiler／ISA契約と検証用メモリモデルの対応付け |
| TCLocks、IntervalVM | asm、context switch、kernel APIの契約と抽象化 |
| Cxlalloc | host間可視性、回復、装置操作を含むモデルの定義 |
| PLDI 2025 RCU | 証明対象と実行コードの対応、定理をoracleへ接続する作業 |

## 6. 検証課題の導入案

次の段階は対象部品の技術的な調査案である。実験でTrain・Development・Testに渡す入力は[研究計画 §6.2](plan.md#62-集合の構成)の系列割付に従う。

### 6.1 第一段階：3つの近い対象で実行可能性を確認する

**ShflLock、snmalloc、scalloc**からそれぞれ小部品を1個抽出する。検証器の入力まで到達する費用、意味論の対応付けの費用、反例を説明する能力を確認する。

ShflLockでは引継ぎ、snmallocではenqueue／reset、scallocではremote listの回収を課題にする。各課題に正しい版と、独立に正否を確認した変種を登録する。メモリ順序の変更が必ずバグになるという仮定は置かず、正しい変更も評価に含める。

### 6.2 第二段階：公開・回収とRustへ広げる

**RLUとArctic**を追加する。RLUはcopyの公開と回収、ArcticはRust、128-bit CAS、木構造の更新を担当する。Arcticの128-bit操作のモデル化に予算が必要な場合は、その費用を独立に測定する。

**PLDI 2025 RCU**は、仕様と証明を根拠にした正解判定の補強に用いる。証明成果物を使う課題と、実装からoracleを構築する課題の違いを記録する。

### 6.3 第三段階：未使用対象への一般化

SMRを深める場合はHyaline／Crystalline、OSを重視する場合はIntervalVM／TCLocks、version検証を重視する場合はSilo／Masstreeを追加する。Cxlallocはcoherenceや回復モデルを拡張する発展課題とする。

実験から得た知見を`SKILL.md`にまとめる際は、開発用対象での結果から内容を確定し、未使用の対象群へ適用する前に版とhashを固定する。skillの有無による比較では、同じモデル、tool、予算、課題仕様を使い、実装系列ごとに分割する。例えばHyalineとCrystalline、ShflLockとSynCordは共通する知識が多いため、その関係を保持する。

公開論文を使った評価では、モデルの事前学習による既知性を完全には排除できない。実験中の情報流入を制御した評価として説明し、課題の公開時期、閲覧許可、提示した文献、variantの作成方法を記録する。

### 6.4 実装言語と検証経路を比較に反映する

既存計画のA0（静的なソース解析）、A1（Loom経路）、A2（GenMC経路）、A3（Dartagnan経路）を使う場合、各対象の言語・同期primitiveに応じて実行可能な経路を予備実験で確認する。

Rust原実装の評価、C/C++原実装の評価、検証用言語への移植を伴う評価を識別する。C/C++からRustへの移植を含める場合は、対応表、追加仮定、移植の作業量を報告する。適用不能、抽出失敗、予算超過、反例なし、反例ありを別々に記録し、全対象に対する到達率と、適用可能な対象に対する検証性能の両方を示す。

静的解析エージェントの評価では、指摘位置やmemory orderの提案に加え、成立する反例、操作の仕様、メモリモデル、前提条件を説明できるかを採点する。正しいコードへの誤警報と、不十分な探索から安全を断定する回答も測定する。

## 7. 論文のベンチマーク節に記載する項目

各ケースを次の単位で登録すると、後の英語化とartifact公開に対応しやすい。

| 項目 | 内容 |
|---|---|
| 論文と会議 | 正式title、著者、venue、year、DOIまたは公式URL |
| 実装の版 | repository、commit、artifact version、設定、compiler |
| 抽出部品 | 元ファイル、関数、除去した依存、追加したwrapper |
| 仕様 | 対象操作、許容履歴、安全性、進行性と公平性 |
| メモリモデル | 言語／ISA／kernel等、atomic幅、fence、reclamationの前提 |
| 対応関係 | 元実装と検証入力の写像、抽象化の契約、追加仮定 |
| 検証上限 | thread、node、operation、loop、allocation、tagの範囲 |
| 正解根拠 | 独立した反例、形式証明、履歴oracle、レビュー記録 |
| エージェント条件 | model version、prompt、skill hash、tool、閲覧許可、予算 |
| 結果 | 成否区分、検出内容、誤警報、保証範囲、消費資源 |
| 由来クラスタ | 後継研究・共通実装・共通モデルの関係 |

選定根拠は、採択会議、公開実装の有無、対象との関連、弱メモリの論点、再現性、正解判定の強さを組み合わせて説明する。ベンチマークの代表性は、「この候補群で何を覆い、どの性質が発展課題か」を明記することで評価可能になる。

## 8. 優先して読む一次資料

1. **ShflLock** — [SOSP 2019論文](https://gts3.org/assets/papers/2019/kashyap:shfllock.pdf)・[コード](https://github.com/sslab-gatech/shfllock)。排他制御の抽出課題を選ぶ。
2. **RLU** — [SOSP 2015 DOI](https://doi.org/10.1145/2815400.2815406)・[コード](https://github.com/rlu-sync/rlu)。公開、version、回収の依存を整理する。
3. **Arctic** — [OSDI 2026論文](https://www.usenix.org/conference/osdi26/presentation/ni)・[コード](https://github.com/nwtnni/arctic)。Rustでの一般化と128-bit CASの条件を確認する。
4. **scalloc** — [OOPSLA 2015プロジェクトページ](https://scalloc.cs.uni-salzburg.at/)・[コード](https://github.com/cksystemsgroup/scalloc)・[論文artifact](https://github.com/cksystemsgroup/scalloc-artifact)。版の対応とspan再利用を確認する。
5. **snmalloc** — [ISMM 2019論文](https://www.microsoft.com/en-us/research/wp-content/uploads/2020/04/snmalloc.pdf)・[コード](https://github.com/microsoft/snmalloc)。remote-free messageの利用契約とmemory orderを確認する。
6. **General-purpose RCU** — [PLDI 2025公式ページ](https://pldi25.sigplan.org/details/pldi-2025-papers/1/Verifying-General-Purpose-RCU-for-Reclamation-in-Relaxed-Memory-Separation-Logic)・[形式化](https://github.com/kaist-cp/relaxed-memory-separation-logic/tree/pldi25)・[固定artifact](https://zenodo.org/records/15167032)。定理とoracleの対応を設計する。

各節のURLは調査時点の参照先である。実験を開始する際には、branchを指すリンクについてcommitを固定し、取得した文献・artifact・依存のhashを実験manifestへ記録する。
