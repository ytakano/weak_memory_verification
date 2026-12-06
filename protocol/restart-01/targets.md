# restart-01 対象台帳

[対象候補一覧](../../weak_memory_top_conference_target.md)の外部15件を登録した。候補一覧の §4.1・§4.2 は、それぞれ `snmalloc`・`wCQ` を対象IDとする。2026-12-06 UTCに対象実装の公式公開ブランチのHEADを完全なcommit SHAに解決した。表のブランチは採用版の確認先、リンクは固定版を指す。論文と採用版の操作の対応、取得原本のSHA-256、設定の根拠は担当報告に記録する。 [計画2.0](../../plan-v2.0.md) [系列の独立照合](family-review.md) [系列と分割](families-and-split.md)

## 固定版・系列・割付

| 対象ID | 対象 | 公式ブランチと固定版 | 参照メモリモデル | 性質の区分 | 系列 | 割付 | 一次資料と原本の記録 |
|---|---|---|---|---|---|---|---|
| OS01 | Arctic | [`main` `00e054f01d82746c50e07f218b3f001a714602b9`](https://github.com/nwtnni/arctic/commit/00e054f01d82746c50e07f218b3f001a714602b9) | Rust atomics | 公開 | `arctic` | トレーニング | [一次資料](https://www.usenix.org/system/files/osdi26-ni.pdf)・[照合記録](source-review-os.md#os01) |
| OS02 | ShflLock | [`master` `0f3273ecfb4311ef9722fbd4e0881c00740e9e66`](https://github.com/sslab-gatech/shfllock/commit/0f3273ecfb4311ef9722fbd4e0881c00740e9e66) | x86-TSO | ロック引継ぎ | `queue-lock` | トレーニング | [一次資料](https://gts3.org/assets/papers/2019/kashyap:shfllock.pdf)・[照合記録](source-review-os.md#os02) |
| OS03 | Read-Log-Update | [`master` `ae47f5b7d13f31909209f2c20bf1187055794934`](https://github.com/rlu-sync/rlu/commit/ae47f5b7d13f31909209f2c20bf1187055794934) | x86-TSO | 公開 | `rlu` | テスト | [一次資料](https://sigops.org/s/conferences/sosp/2015/current/2015-Monterey/077-matveev-online.pdf)・[照合記録](source-review-os.md#os03) |
| OS04 | TCLocks | [`master` `bbfb9f00a12af51dff6ca291cb9829a82960c2ef`](https://github.com/rs3lab/TCLocks/commit/bbfb9f00a12af51dff6ca291cb9829a82960c2ef) | x86-TSO | 公開 | `queue-lock` | トレーニング | [一次資料](https://www.usenix.org/system/files/osdi23-gupta.pdf)・[照合記録](source-review-os.md#os04) |
| OS05 | IntervalVM | [`v6.8-interval_vm` `5d8367899b229502628db00d76b65e490481dd89`](https://github.com/travis1829/linux/commit/5d8367899b229502628db00d76b65e490481dd89) | Linux 6.8 LKMM＋RCU | 回収 | `interval-vm` | テスト | [一次資料](https://travis1829.github.io/assets/pdf/interval-vm.pdf)・[照合記録](source-review-os.md#os05) |
| OS06 | Silo | [`master` `cc11ca1ea949ef266ee12a9b1c310392519d9e3b`](https://github.com/stephentu/silo/commit/cc11ca1ea949ef266ee12a9b1c310392519d9e3b) | x86-TSO | 版検査 | `silo-tuple` | テスト | [一次資料](https://people.csail.mit.edu/stephentu/papers/silo.pdf)・[照合記録](source-review-os.md#os06) |
| OS07 | SynCord | [`shfllock-syncord` `0975d2c8ec211c9edc27a5c860fbf2f1f9dbe532`](https://github.com/rs3lab/SynCord-linux/commit/0975d2c8ec211c9edc27a5c860fbf2f1f9dbe532) | Linux 5.4 LKMM | 待機列 | `queue-lock` | トレーニング | [一次資料](https://www.usenix.org/system/files/osdi22-park.pdf)・[照合記録](source-review-os.md#os07) |
| EX01 | scalloc | [`master` `9ef491c391f4d78c23990142ad8b51fa1c1879b8`](https://github.com/cksystemsgroup/scalloc/commit/9ef491c391f4d78c23990142ad8b51fa1c1879b8) | C++ atomics | 所有権 | `scalloc` | トレーニング | [一次資料](https://www.cs.uni-salzburg.at/~ck/content/publications/conferences/OOPSLA15-Scalloc.pdf)・[照合記録](source-review-ex.md#ex01) |
| EX02 | Masstree | [`master` `11198427a1170654ca646dd20d96c8f349bca2bd`](https://github.com/kohler/masstree-beta/commit/11198427a1170654ca646dd20d96c8f349bca2bd) | x86-TSO | 版検査 | `masstree-leaf` | トレーニング | [一次資料](https://pdos.csail.mit.edu/papers/masstree:eurosys12.pdf)・[照合記録](source-review-ex.md#ex02) |
| EX03 | Hyaline | [`master` `64f944145184e8fb13c3ca12584f8f5ee7e6ff9c`](https://github.com/rusnikola/lfsmr/commit/64f944145184e8fb13c3ca12584f8f5ee7e6ff9c) | C++／C atomics | 回収 | `hyaline-crystalline` | テスト | [一次資料](https://rusnikola.github.io/files/hyaline-pldi21.pdf)・[照合記録](source-review-ex.md#ex03) |
| EX04 | Crystalline | [`master` `cc3ad1491667b5bb515bdf4a3490d01e9d5cb365`](https://github.com/rusnikola/wfsmr/commit/cc3ad1491667b5bb515bdf4a3490d01e9d5cb365) | C++ atomics | 回収 | `hyaline-crystalline` | テスト | [一次資料](https://www.ssrg.ece.vt.edu/papers/pldi24.pdf)・[照合記録](source-review-ex.md#ex04) |
| EX05 | General-purpose RCU | [`pldi25` `809a443f74ace866e9f3ffba10a9d53cffdd8c66`](https://github.com/kaist-cp/relaxed-memory-separation-logic/commit/809a443f74ace866e9f3ffba10a9d53cffdd8c66) | ORC11 | 回収 | `formal-rcu` | トレーニング | [一次資料](https://pldi25.sigplan.org/details/pldi-2025-papers/1/Verifying-General-Purpose-RCU-for-Reclamation-in-Relaxed-Memory-Separation-Logic)・[照合記録](source-review-ex.md#ex05) |
| EX06 | Cxlalloc | [`main` `eba659a27ebd580cc72069dfb0bce625ef0580ca`](https://github.com/nwtnni/cxlalloc/commit/eba659a27ebd580cc72069dfb0bce625ef0580ca) | Rust atomics | 所有権 | `cxlalloc` | テスト | [一次資料](https://www.cs.utexas.edu/~witchel/pubs/ni26asplos-cxlalloc.pdf)・[照合記録](source-review-ex.md#ex06) |
| snmalloc | snmalloc | [`main` `7cf6017b6481bf59c4a9a45033abb028025af70e`](https://github.com/microsoft/snmalloc/commit/7cf6017b6481bf59c4a9a45033abb028025af70e) | C++ atomics | キュー保存 | `snmalloc` | テスト | [一次資料](https://www.microsoft.com/en-us/research/wp-content/uploads/2020/04/snmalloc.pdf)・[照合記録](source-review-ex.md#snmalloc) |
| wCQ | wCQ | [`master` `a2394c5d2d8a311df03dac2279dacd5e7e6d1faa`](https://github.com/rusnikola/lfqueue/commit/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa) | C atomics＋x86 CAS2 | FIFO | `wcq` | テスト | [一次資料](https://arxiv.org/abs/2201.02179v2)・[照合記録](source-review-ex.md#wcq) |

OS07はカーネルと合わせてpolicy側も固定する。 [SynCord framework `a2641f3cc403514c16b24e29035736f538952e99`](https://github.com/rs3lab/SynCord/commit/a2641f3cc403514c16b24e29035736f538952e99)

## 初回の検証契約

操作回数は各参加者の呼出し回数の上限。待機・再試行がある場合は初回抽出の上限までを対象とし、上限で未完了の操作は未完了の接頭辞として扱う。以下の性質はいずれも安全性に関する。具体的な同期操作と外部契約の対応は対象IDから担当報告を参照できる。

| 対象ID | 操作・性質 | 原実装の前提 | 有限境界と初期状態 |
|---|---|---|---|
| OS01 | 固定親edgeのAcquire読取りとノード置換CAS。新edgeを読んだlookupから新ノードの初期化済みフィールドが見える。 | Rust atomics、単一の整列した128-bit atomic、選択した回収方式のguard契約。 | 公開者と読取り各1、親edge1、旧子Node3と新子Node15各1。旧子の3枠を埋めた状態から成長を伴う置換と点lookupを各1回。回収を延期する。 |
| OS02 | userspace AQS spinlockの待機ノード接続、unlock、後続の取得。次に取得したスレッドから前保持者の保護書込みが見える。 | GNU Cとx86-64のフェンス、アクセス幅、整列。後継候補への通知と実際の獲得を区別する。 | ロック1、保持者1と待機者2、NUMA IDは2値。保持済み・キュー空・payload 0から、保持者の書込みと解除、各待機者の取得・読取り・解除を各1回。 |
| OS03 | `rlu_try_lock` のログコピー初期化、`rlu_sync_and_writeback` のversion公開、`rlu_deref_slow_path` のコピー選択。選択したコピーが初期化済みである。 | GNU Cのコンパイラ契約、`volatile`、`__sync_*`、barrier、x86-TSO。ログ参照の設置とversionの公開を区別する。 | 旧値の共有オブジェクト1、ログコピー1、writer 1・reader 2、各1 read section、更新1回。書込み集合上限1、回収を延期する。 |
| OS04 | userspace `komb` の依頼登録、代理実行、`clear_locked_set_completed`、依頼元の確認。完了を確認した依頼元から結果が見える。 | x86-64 TSO、GNUインラインasm、整列した混合幅アクセス、コンパイラ境界。context switchのスタック引継ぎを外部契約にする。 | mutex 1、先行保持者・combiner・依頼元・後続待機者各1。未完了、結果未設定から、対象の依頼・代理実行・完了通知を各1回。 |
| OS05 | `__isl_find_node` の探索、`__isl_remove` のunlink、最終参照と `call_rcu`。探索側がRCU区間内で参照している間に対象ノードを回収しない。 | Linux 6.8 LKMM、リンクのatomic操作、refcount、RCU grace period。参照の利用はread-side区間内に置く。 | 初期は高さ1のskiplistに区間1（境界sentinelは固定）。探索者1、更新者1、callbackの実行主体1。探索・unlink・callbackを各1回。 |
| OS06 | `dbtuple::stable_read` と `write_record_at`、unlock。版検査に成功した読み出しのpayloadが対応する版の値である。 | GNU C++、compiler fence、x86-TSO。`MASSTREE=0`、`MODE=perf`。tupleは取得済み、in-placeの更新容量を確保する。 | tuple 1、読取り主体と書込み主体各1。操作各1回、読取りの版検査は最大2回。2フィールドpayloadは旧版と新版のみ。TIDとheader flagsを保持する。 |
| OS07 | `shuffle_waiters` のpolicy hookと待機列更新。登録済みの待機者がキューまたは引渡し先から欠落しない。 | Linux 5.4 LKMM、ShflLock移植のlock契約、policy比較関数の呼出しと寿命。採用policyの比較は既定と同じNUMA ID等値。 | lockと待機列各1、保持者1・待機者4、NUMA IDは2値。各参加者はlock/unlock各1回まで、policy選択と並べ替え各1回。 |
| EX01 | `Core::Free` の遠隔解放と `Span::TryReviveNew` のowner CAS。同じspanの同じ旧owner世代からの所有権移譲が高々1回成功する。 | C++のatomic操作と既定のSeqCst、tagの実幅、旧ownerの終了または世代変更、各解放主体のblock所有権。 | 旧ownerが終了済みのspan 1、空の遠隔解放リスト、遠隔解放主体2。各主体は別々のblockを1回解放し、owner CAS各1回、stack CAS各3回まで。tagとepochは周回しない。 |
| EX02 | 固定leafでの `stable`、`has_changed`、slot初期化、permutation公開とunlock。GETが挿入対象のキーを見つけた場合に初期化済みの値を返す。 | GNU C++とx86-TSO、`compiler.hh` のcompiler barrierと整列。 | leaf 1、既存キー1と挿入対象キー1、空きslotあり。readerとwriter各1、GETと新規insertを各1回、版読取りの再試行は2回まで。 |
| EX03 | HyalineOSELの参加・参照・離脱・retire。保護期間中のノードを回収しない。 | CAS1実装のatomic操作、retireバッチに関する呼出し契約。 | reader 2・退役主体1、保護間隔は各reader 1回、vector幅4、対象を含むノード4とretire最大4回。`emptyFreq=4`、`epochFreq=1` でバッチ発火を含める。 |
| EX04 | Crystalline-Lの保護・reservation解放・退役バッチ。対象ノードに有効なreservationがある間は回収しない。 | C++ atomics。選択した `tracker=HR` のslotと退役バッチ契約。 | reader 2・退役主体1、保護slot各1、保護と解放各1回、ノード4とretire最大4回。`collect=true`、`emptyFreq=4`、`epochFreq=1`。 |
| EX05 | 形式化のguard、epoch、retire、回収。定理の利用契約を守るreaderがアクセス権を持つ期間に回収しない。 | ORC11形式化のguard利用規律、slot bag、退役と回収に関する仕様。 | 初期化済みRCU domain 1、共有ノード1、reader 1とretire／reclaim主体1。readerのguardとretire内部のguardで最大2 slot、epoch 3〜6、回収操作は最大3回。 |
| EX06 | shared slab poolでの `pop` と `Local::own`。同じslabを同時に2主体が所有しない。 | 同一coherent host、Rust atomics、64-bit atomicと共有マッピング。`--no-default-features --features backend-shm`。CXLホスト間・障害時回復は別の前提を要する。 | 共有free list 1、`owner=None` の事前公開slab 1、取得主体2。各1回pop、成功した側が1回own。無故障で返却は行わない。 |
| snmalloc | `FreeListMPSCQ` のenqueue、drain/reset。公開が完了したバッチを消失させず、一度を超えて返さない。 | C++ atomic ordering、単一consumer、末尾リンク公開まで生存するノードとconsumer引継ぎ。 | 空キュー1、producer 2・consumer 1。producer各1バッチ、各2メッセージ以内。consumerの競合drainと終端drainを各1回。 |
| wCQ | nativeのCAS2リングのenqueue/dequeueをhelpingまで含めて扱う。完了履歴が逐次FIFO仕様に線形化できる。 | C11 atomicsと整列した二倍幅CAS、固定容量、固有参加者登録、slotの世代契約。 | 初期空のリング1、order 4（物理32 entry、滞留値上限16）、参加者とhandle各2。各参加者は最大8 enqueueと8 dequeue。原実装のdelay／patienceを保持する。 |

次工程では、各対象につき固定実装の同期操作とメモリ順序を保った変更なし版と、対象の性質に関わる同期箇所を1つだけ弱めた弱化版を作る。目標は15組・30ケース。上表の初期状態、参加者、操作、性質、外部契約、参照モデル、探索境界と、確定済みの系列・割付を両版に適用する。検査前に元ソースとの対応と弱化箇所を記録し、証拠が得られた範囲で参照判定を付ける。ケースID、参照判定、解析結果は各対象とも未登録。 [ケース作成と判定の手順](../../prompt-restart.md)
