# P0 対象仕様と系列の候補

17対象の公開基準版、抽出候補、参照意味論、初期探索境界を記録した。固定 Git 版と確認したファイルの SHA-256 は [sources.json](sources.json) に収録した。対象仕様のうち「確認」は固定ソースまたは著者資料で直接確認した事項、「提案」は P1 で仕様・対応表・独立した照合手順を確定する事項を表す。確認した範囲はソース読解と版・ファイルの照合。各候補の実行、コンパイラ出力との照合、探索完了、定理の再ビルドは P1 以降の受入項目に残る。

| 対象ID | 固定ソースの対象 | 仮割付 | P1引渡し |
|---|---|---|---|
| T01 | wf_alloc | Test A | SPMC の atomic CAS2 契約版 |
| T02 | awkernel_sync | Test A | RwLock 優先。MCS は系列点検を条件とする候補 |
| T03 | Arctic | Test B | 点操作とノード公開。CAS2 契約・SMR の境界確認が必要 |
| T04 | ShflLock | Train | userspace AQS。x86-64 対応表が必要 |
| T05 | RLU | Train | 1コピーの公開と writeback。コンパイラ・ISA 対応表が必要 |
| T06 | TCLocks | Test B | KOMb の抽象 delegation。stack 切替の対応と AQS 範囲の隔離が必要 |
| T07 | IntervalVM | Test B | 探索・削除と RCU 契約。LKMM と寿命モデルが必要 |
| T08 | Silo | Test A | tuple の version 検査。x86-64 対応表が必要 |
| T09 | SynCord | Train | T04 と共通系列の policy 変更。hook の意味論が必要 |
| T10 | scalloc | Development | 現行版の remote list |
| T11 | Masstree | Test A | T08 と共通系列の version 検査。x86-64 対応表が必要 |
| T12 | Hyaline | Development | CAS1 抽出または native CAS2 の契約版 |
| T13 | Crystalline | Development | Crystalline-L の reserve・retire |
| T14 | General-purpose RCU | Test B | 固定 artifact の形式化仕様。証明の監査と実行表現への写像が必要 |
| T15 | Cxlalloc | Test B・保留 | 同一 host の切り出し候補。CXL・回復の参照モデルが必要 |
| T16 | snmalloc | Train | remote batch の enqueue・drain |
| T17 | wCQ | Development | fast path の契約版。重複幅アクセスの意味と helping 到達性の確認が必要 |

## 参照モデルと受入境界

- Rust の言語層は Rust atomic 文書の C++20 由来の ordering と Rust 固有のデータ競合・aliasing・provenance を元の契約とする。対象イベントを抽出し、通常の同幅 atomic・非atomic アクセスに RC11 を適用する場合は差の影響を property ごとに確認する。C/C++ の標準 atomic も対象版の言語規則と RC11 の観測関係を別途確認する。RC11 と対象版の対応の両方向は初期状態では unknown。 [Rust atomic](../../references/preflight/rust/atomic.html)、[Rust Ordering](../../references/preflight/rust/ordering.html)、[RC11 原論文](../../references/preflight/rc11/paper.pdf)、[訂正](../../references/preflight/rc11/corrigendum.html)
- GNU 拡張の `volatile`、compiler barrier、`__sync_*`、inline asm に依存する対象は、コンパイル設定を固定し、生成した x86-64 のメモリアクセスと fence を x86-TSO で照合する導入案とする。compiler barrier はコンパイラ制約として記録する。`__sync_lock_test_and_set` の GCC 契約は Acquire で、実命令の順序は生成コードで確認する。ISO C/C++ のデータ競合の意味論を保持する RC11 抽出を別に作る場合、共有アクセスを atomic に置換した箇所と観測差を記録する。 [GCC Legacy __sync Builtins](https://gcc.gnu.org/onlinedocs/gcc/_005f_005fsync-Builtins.html)
- Linux C は固定カーネル同梱の LKMM を原実装に近い参照経路とし、ポインタ依存、READ_ONCE／WRITE_ONCE、relaxed／成功・失敗 RMW、per-CPU・割り込み前提を記録する。RCU の公開・購読、read-side 区間、grace period、callback 実行、寿命を別々に対応させる。検査器のイベントにない条件は明示的な外部契約に置く。 [Linux RCU](https://www.kernel.org/doc/Documentation/RCU/whatisRCU.txt)、[Linux atomic_t API](https://docs.kernel.org/core-api/wrappers/atomic_t.html)
- 名目の操作数・リトライ数は初期提案。各境界に達した枝を打切りとして記録し、リトライが進まない枝、未完了履歴、初期化・終了処理も区別する。有限 arena でアドレス／世代を実値に対応させ、正当な権限譲渡なしに再利用しない。ログ用の同期は加えず thread-local 記録を終了後に集計するか、検査器のイベントを観測する。線形化照合は対象 API が要求する場合に限定する。
- 各候補は A0 の読解、A1 の Rust 計装または原実装からの移植、A2 の原言語に応じた入力または抽出、A3 の LLVM IR・litmus または抽出を検討できる。A1〜A3 の原コード到達や観測包含は本調査で確認していない。CAS2 を扱う場合は 1 組の原子的 CAS、成功・失敗の観測、要求 alignment を保持し、実命令の層と契約の層を別のケースとして選ぶ。実装が意図して行う部分幅アクセスはその幅を保持する。

## 対象別の仕様候補

### T01 wf_alloc

**確認。** Rust 0.1.2。事前資料の snapshot を採用した。公開タグ `0.1.2` は `ff07fcd61f9480772e63ff19b372847f6fa69d88`。このタグと採用版の差分は文書 HTML 1件で、ソースは一致する。`SpmcSpanList::{init,enqueue_by_owner,try_pop_head_once}` は動かない初期化済みリスト、唯一の producer、他のリストに入っておらず node を持つ span を前提とする。link の Release と next の Acquire、HeadWord の ptr／version に対する1回の CAS2、成功時の旧 dummy の返却を確認した。x86-64 は CMPXCHG16B、AArch64 は LSE 有効時 CASPAL、他は LDAXP／STLXP 系。LL/SC には対の torn load と spurious failure があり、失敗値は使わない。Miri 選択の PlainCas2 は逐次専用。 [SPMC](https://github.com/ytakano/wf_alloc/blob/fe8fb923af5c0dc1eda6dfe9b77454a04f54bed2/src/spmc_span_list.rs#L54-L154)、[CAS2](https://github.com/ytakano/wf_alloc/blob/fe8fb923af5c0dc1eda6dfe9b77454a04f54bed2/src/atomic_backend.rs#L16-L324)、[公式 Rustdoc](https://docs.rs/wf_alloc/0.1.2/wf_alloc/)

**提案。** Rust＋RC11 の EXTRACTED／CONTRACT。単一幅の atomic pair load と強 CAS2 を x86-64 の抽象契約として用いる。成功 AcqRel・失敗 Acquire を下限とし、空・競合失敗・成功を保存する。固定 dummy＋span 2、producer 1／consumer 2、enqueue 最大3回、pop は各 consumer 最大2回。成功時の span 一意取得、初期化済み payload、dummy-node 保存を別 property とし、再投入を1回追加する。失敗時の一時的未取得を許容する。タグ幅を維持し、初期範囲で周回を除外する。LL/SC の部分幅読み出し、予約喪失、ISA と進行性は別課題。スパン取得全体の helping・remote MPSC・実機の進行性には別の契約が必要。

### T02 awkernel_sync

**確認。** 事前資料の Rust crate 0.1.4。`RwLock::{read,write,write_inner}` と guard の `Drop` は state・writer_wake_counter を使う。Acq/Relaxed CAS、解放時の Release store/RMW、wait 前の state と counter の読み直しには意味がある。MCS の `MCSLock::{lock,try_lock}` と `MCSLockGuard::drop` は、呼出しごとの排他的で移動しない MCSNode、初期化後の tail AcqRel swap、Release next 列公開、待機後 Acquire fence、Release handoff を使う。直接型を選ぶ必要があり、`Mutex` の std 機能は parking_lot 経路を選ぶ。 [RwLock](https://github.com/tier4/awkernel_sync/blob/26a56a84a227ecd565372e6c142c5727c9047402/src/rwlock.rs#L34-L278)、[MCS](https://github.com/tier4/awkernel_sync/blob/26a56a84a227ecd565372e6c142c5727c9047402/src/mcs.rs#L34-L174)、[feature](https://github.com/tier4/awkernel_sync/blob/26a56a84a227ecd565372e6c142c5727c9047402/src/mutex.rs#L8-L105)

**提案。** 評価 A の優先は直接 RwLock。保護データは有効な guard の間だけ利用し、非再入、停止時の guard 解放、reader count 非周回を前提とする。reader 2／writer 1、lock 1、payload 2語、各1〜2回。writer 同士の競合は writer 2＋reader 1 にする。writer 排他、reader との非重複、書込みの可視性を別々に評価する。Rust＋RC11。ホストで IRQ guard を no-op にする構成は CPU 間のデータ競合に限り、割り込み、MWAIT と wake の進行性を別契約に置く。MCS の追加候補は lock 1、最大3 thread、各自 node 1個、連続2回の利用と busy の try_lock を含む。有効な待機上限とスケジューラを明記する。

### T03 Arctic

**確認。** Rust crate 0.1.4 の公開 HEAD。README は点操作を線形化可能、scan を別仕様として扱う。通常経路の `Atomic128` は portable-atomic の AtomicU128。get の edge Acquire、点更新の AcqRel／Acquire CAS、edge freeze の Relaxed／Relaxed CAS を確認した。既定 SMR は seize、Shuttle は別 cfg。 [同期](https://github.com/nwtnni/arctic/blob/00e054f01d82746c50e07f218b3f001a714602b9/src/sync.rs#L6-L86)、[点操作](https://github.com/nwtnni/arctic/blob/00e054f01d82746c50e07f218b3f001a714602b9/src/concurrent/map.rs#L1148-L1447)、[freeze](https://github.com/nwtnni/arctic/blob/00e054f01d82746c50e07f218b3f001a714602b9/src/raw/edge.rs#L162-L177)、[OSDI論文](https://www.usenix.org/conference/osdi26/presentation/ni)

**提案。** 固定 node arena、借用結果を guard 内だけで使い、1〜2キー、reader 1／writer 1〜2、各1〜2操作。固定 root と1回の freeze／置換、全試行でノード回収を保留する SMR 契約を置く。128-bit edge のタグ・pointer・inline value・byte 配置を対応させ、CAS は strong、一対の load/CAS と ordering を保つ。初期化済み node の公開、点操作の逐次 map 履歴、freeze 状態の整合を分ける。Rust＋RC11（EXTRACTED／CONTRACT）。portable-atomic の lock-free backend と exact target、実 guard の退役・回収、scan 保証は別途固定する。

### T04 ShflLock

**確認。** 著者の SOSP 2019 repo の固定 HEAD。C userspace の AQS 非 blocking spin 版。`__aqs_mutex_lock`、`__aqs_mutex_unlock`、`shuffle_waiters` は caller の node、tail exchange、predecessor の next、leader と wait count、global lock の取得を利用する。`aqs.h` は GCC builtin、コンパイラ barrier、volatile アクセス、幅の異なる status フィールドを使う。 [ソース](https://github.com/sslab-gatech/shfllock/blob/0f3273ecfb4311ef9722fbd4e0881c00740e9e66/ulocks/src/aqs.c#L204-L522)、[同期ヘッダー](https://github.com/sslab-gatech/shfllock/blob/0f3273ecfb4311ef9722fbd4e0881c00740e9e66/ulocks/include/aqs.h#L35-L150)、[SOSP論文](https://gts3.org/assets/papers/2019/kashyap:shfllock.pdf)

**提案。** x86-64/GNU C で spin policy、COND_VAR=0、固定 NUMA ID 2種、非再入 lock 1、各 caller が完了まで node を保持する。3 thread の handoff、4 thread の待機者並べ替えを別境界にし、各1取得・解放。排他性、前所有者からの payload 可視性、到達可能なノードの一意性と保存を別 property とする。候補は生成命令の x86-TSO 対応。C11 に写す際は overlapping access と compiler barrier を明示し、shuffling を含む状態遷移を保持する。公平性と NUMA の性能差には別の境界が必要。

### T05 RLU

**確認。** 著者 repo の RLU v1.0 README と固定 HEAD。GNU C の `rlu_reader_lock`／`rlu_reader_unlock`、`rlu_try_lock`、`rlu_deref_slow_path`、`rlu_sync_and_writeback`、`rlu_free`。登録済み thread-local state、RLU allocator 由来の header 付き object、read 区間内の dereference、正常終了または abort が呼出し契約。粗粒度版は writer locks、細粒度版は object lock と defer を持つ。volatile の global／local version、`__sync_synchronize`、FAAとCASを確認した。 [実装](https://github.com/rlu-sync/rlu/blob/ae47f5b7d13f31909209f2c20bf1187055794934/rlu.c)、[契約](https://github.com/rlu-sync/rlu/blob/ae47f5b7d13f31909209f2c20bf1187055794934/README-RLU.md)、[SOSP論文](https://doi.org/10.1145/2815400.2815406)

**提案。** coarse variant から reader 2／writer 1、共有 object 1＋copy 1、各1 read section、write 1回、quiescence 1回、writeback 1回。読み取る version に応じた元／copy の選択、完全初期化、read section 中の寿命を照合する。回収を加える場合は detach を操作列に入れ、reader が終了した場合のみ進む wait の境界を別記する。GNU C／x86-TSO を元の基準とし、RC11 移植では版選択・公開・writeback ごとのアクセス変換を監査する。

### T06 TCLocks

**確認。** 著者 OSDI 2023 repo の固定 HEAD。C／x86-64 の userspace KOMb。`__komb_spin_lock_longjmp` は tail swap と predecessor link 後に locked を監視し completed を読む。`run_combiner`、`execute_cs`、`clear_locked_set_completed`、`komb_context_switch`、`__komb_mutex_unlock` は TLS、shadow stack、delegatee の rsp、completed/locked や lock の状態を操作する。completed の通知は `WRITE_ONCE` であり、専用の C11 Release をソースが直接指定する形ではない。 [実装](https://github.com/rs3lab/TCLocks/blob/bbfb9f00a12af51dff6ca291cb9829a82960c2ef/src/userspace/litl/src/komb.c#L105-L578)、[ヘッダー](https://github.com/rs3lab/TCLocks/blob/bbfb9f00a12af51dff6ca291cb9829a82960c2ef/src/userspace/litl/include/komb.h)、[OSDI論文](https://www.usenix.org/conference/osdi23/presentation/gupta)

**提案。** lock 1、caller 3〜4、各1 request、1回の代理実行と完了通知を含む。非再入・非 blocking の固定 critical section、保存 context と stack は停止中も存続し、一時点で唯一の代理者が実行権を持つ。ctx switch は stack/レジスタの排他的アクセスと制御移譲を表し、追加のメモリ同期を仮定する場合は元コードで根拠を確認する。排他、処理の一意性、完了後の結果可視性、node 再利用を別 property とする。GNU C／x86-TSO を参照。exact ABI と TLS、asm、stack complete 観測の抽出対応が確認できるまで Test B の実行候補は保留。

### T07 IntervalVM

**確認。** SOSP artifact の固定 commit と著者 Linux v6.8-interval_vm の固定 commit を取得。artifact 同梱 Linux archive から `lib/interval_skiplist_rev.c`、`lib/interval_skiplist_state.c`、`include/linux/interval_skiplist_rev.h` と LKMM の cat/cfg を抽出し、固定 Linux 版のファイルと一致を確認した。C の `isl_find_node`、`islc_move_next`／`islc_move_prev`、`islt_commit`、`isln_decrement_refs`、`isln_destructor` を候補とする。prev の bit-tag 状態、Linux atomic_long の relaxed, Acquire, Release, try_cmpxchg と RCU callback を用いる。 [SOSP artifact](https://github.com/kaist-cp/interval-vm/tree/b520264ccfba29745250384e519eec8d8d509887)、[探索・更新・回収](https://github.com/travis1829/linux/blob/5d8367899b229502628db00d76b65e490481dd89/lib/interval_skiplist_rev.c#L82-L176)、[link操作](https://github.com/travis1829/linux/blob/5d8367899b229502628db00d76b65e490481dd89/include/linux/interval_skiplist_rev.h#L195-L269)、[SOSP論文](https://doi.org/10.1145/3731569.3764807)

**提案。** 区間2・sentinel・1レベル、reader 1とwriter 1で探索 1、対象区間の unlink 1、RCU callback 1。検索結果を保護される間だけ読む。局所 lock、refcount、reader 区間と callback eligibility を保存し、{最後の ref の返却、grace period 完了、callback 実行}を分離する。LKMM＋契約モデル。split／merge と追加 level の抽象対応、RCU と参照寿命の独立照合、lock による保護への切替条件を P1 で仕様化する。

### T08 Silo

**確認。** 著者 repo の固定 HEAD。C++、Makefile は `-std=c++0x`。論文は x86 TSO を前提とする。中心は `dbtuple::reader_stable_version`、`stable_read`、`write_record_at`、lock／unlock と `txn_impl.h` の `transaction<Protocol,Traits>::commit`。hdr は volatile 整数、TID と payload は別フィールド。Silo の Masstree は固定 gitlink を参照する。 [tuple](https://github.com/stephentu/silo/blob/cc11ca1ea949ef266ee12a9b1c310392519d9e3b/tuple.h#L324-L817)、[commit](https://github.com/stephentu/silo/blob/cc11ca1ea949ef266ee12a9b1c310392519d9e3b/txn_impl.h#L230-L436)、[SOSP論文](https://people.csail.mit.edu/stephentu/papers/silo.pdf)

**提案。** tuple 1、reader/writer 各1、同一 tuple の read と in-place 更新各1、payload 2語、TID の周回なし。writer は更新中に lock を保持し、reader の結果は成功時のみ利用する。固定された lifetime、許容 retry、受理した payload と対応 version の一貫性を照合。x86-TSO＋compiler barrier と exact compiler/flags を固定。RC11 抽出は volatile・通常メモリアクセスを変換した試験として扱う。multi-record OCC の直列化と永続化は拡張。

### T09 SynCord

**確認。** 著者 framework の固定版と `shfllock-syncord`、対照 `shfllock` の固定コミット。Linux C／eBPF の `kernel/locking/qspinlock.c` に `shuffle_waiters` と `syncord_should_reorder`、framework に hook の生成・比較ポリシーがある。候補を選ぶ predicate の結果を使い、queue 更新は基盤ロック側が行う。 [artifact guide](https://rs3lab.github.io/SynCord/docs/artifact.html)、[カーネル実装](https://github.com/rs3lab/SynCord-linux/blob/0975d2c8ec211c9edc27a5c860fbf2f1f9dbe532/kernel/locking/qspinlock.c#L183-L471)、[policy例](https://github.com/rs3lab/SynCord/blob/a2641f3cc403514c16b24e29035736f538952e99/src/concord/policy/numa-grouping/numa-grouping.pfile)

**提案。** T04 と同じ系列内の変更追従。ロック1、最大4 thread、2 NUMA ID、各1回、policy は実行前固定、hook には入力 node の同一性と Boolean 選択だけを許す。lock handoff、node conservation、変更前後の排他を判定する。元モデルは LKMM と eBPF／kernel API の契約。RC11 で補助抽出する場合は per-CPU node、atomic_cmpxchg の種類、依存と read/write の幅を対応させる。livepatch の登録・切替・BPF program lifetime が同時に変化する課題は新しい境界を要する。

### T10 scalloc

**確認。** 指定済みの現行コード版。C++ の `Span::Free`、`Span::MoveRemoteToLocalObjects`、`Stack<64>::PushReturnTag/PopAll`、`AtomicTaggedValue`。符号拡張対応の48-bit pointer＋16-bit tag を単一64-bit atomic に pack。該当操作は明示 ordering の省略により SeqCst。PopAll が長さとして返す tag は途中に個別 pop がない区間で有効。論文用 artifact の README は別の版構成を案内する。 [span](https://github.com/cksystemsgroup/scalloc/blob/9ef491c391f4d78c23990142ad8b51fa1c1879b8/src/span.h#L217-L315)、[stack](https://github.com/cksystemsgroup/scalloc/blob/9ef491c391f4d78c23990142ad8b51fa1c1879b8/src/stack.h#L54-L126)、[packing](https://github.com/cksystemsgroup/scalloc/blob/9ef491c391f4d78c23990142ad8b51fa1c1879b8/src/atomic_value.h)、[論文artifact](https://github.com/cksystemsgroup/scalloc-artifact/tree/50fa9351f640f26a6c339bd0fc23dab158eb4409)

**提案。** C++ atomic／RC11。初期は span 1、最大3 block、owner 1、remote freer 2で push 各1〜2、detach 1〜2、個別 pop なし。caller は同じ block を二重に解放せず、owner のみ local list に移す。資源保存、移転後の payload 公開、quiescent の長さをチェックする。packed tag を変更せず上限内では周回を除外し、再利用や owner epoch の `NewMark*` は次の境界で評価する。

### T11 Masstree

**確認。** 指定済みの現行調査版。C++ の `nodeversion::{stable,has_changed,unlock,mark_insert}`、`unlocked_tcursor::find_unlocked`。version は整数で、`compiler.hh` の fence 類と GNU inline asm／bit 状態を利用。Silo 同梱版の `basic_nodeversion` にも同対応の操作がある。 [nodeversion](https://github.com/kohler/masstree-beta/blob/11198427a1170654ca646dd20d96c8f349bca2bd/nodeversion.hh#L21-L205)、[get](https://github.com/kohler/masstree-beta/blob/11198427a1170654ca646dd20d96c8f349bca2bd/masstree_get.hh#L23-L70)、[compiler](https://github.com/kohler/masstree-beta/blob/11198427a1170654ca646dd20d96c8f349bca2bd/compiler.hh)、[EuroSys論文](https://pdos.csail.mit.edu/papers/masstree:eurosys12.pdf)

**提案。** leaf 1、key 1〜2、reader 1とwriter 1、検索1・更新1、固定 lifetime と version 非周回。dirty 状態の retry、成功時に一致する payload/permutation、更新と version 公開を検査。x86-TSO と compiler 制約を原実装経路に固定する。移植時に version と payload の幅、原実装とは異なる同期、split・隣接 link・epoch を切り離した範囲を明記する。

### T12 Hyaline

**確認。** PLDI 2021 の著者 repo の固定 HEAD。CAS1 の macro `__LFSMR_IMPL1` と生成される enter／leave／retire、共通 batch と free callback の C11 atomic（GNU 拡張を含む）。専用 slot の enter／leave は SeqCst store／exchange、退役 list の CAS は weak AcqRel／Acquire。batch は slot 調査を含み、付けられた参照が消える段階で回収される。 [CAS1](https://github.com/rusnikola/lfsmr/blob/64f944145184e8fb13c3ca12584f8f5ee7e6ff9c/hyaline/bits/lfsmr_cas1.h#L32-L120)、[batch](https://github.com/rusnikola/lfsmr/blob/64f944145184e8fb13c3ca12584f8f5ee7e6ff9c/hyaline/bits/lfsmr_common.h#L69-L220)、[PLDI論文](https://doi.org/10.1145/3453483.3454090)

**提案。** CAS1 の抽出、`order=1` の2専用 slot、reader 2 と reclaimer 1、初期は3退役 node で1 batch、各 reader 1 enter/leave。arena 内の aligned node と退役一意性、reader は保護中だけ参照、退役前には共有到達性を除く。active reader から参照できる node の寿命、回収の一意性、退役情報の公開を RC11 で照合。batch 供給と順序を wrapper 実装と再確認し、weak CAS の失敗を保存する。固定コードの通常の x86-64 `lfsmr` は `lfsmr.h` 39–44 の条件で CAS2 を選ぶ。CAS1 を x86-64 で検査する場合は EXTRACTED と記録する。x86-64 native は pointer＋refcount の組、FAA、CAS2、多倍幅／部分幅経路を別の CONTRACT／ISA 条件にする。

### T13 Crystalline

**確認。** PLDI 2024 著者 repo の固定 HEAD。著者 README の通り C++11 benchmark の tracker に埋め込まれる。`MemoryTracker` は HR と WFR を別選択にし、`HRTracker::{read,do_update,try_retire,retire,clear_all}` に era 検査、専用 reservation list、batch、weak CAS、refcount がある。`WFRTracker::{help_read,help_thread}` は追加の helping 経路。Zenodo v1.0 の公開 README は HR を Crystalline-L、WFR を Crystalline-W として起動する手順を示す。導入時の compile-time 設定は別途固定する。 [HR](https://github.com/rusnikola/wfsmr/blob/cc3ad1491667b5bb515bdf4a3490d01e9d5cb365/benchmark/src/trackers/HRTracker.hpp#L173-L300)、[WFR](https://github.com/rusnikola/wfsmr/blob/cc3ad1491667b5bb515bdf4a3490d01e9d5cb365/benchmark/src/trackers/WFRTracker.hpp#L158-L293)、[選択](https://github.com/rusnikola/wfsmr/blob/cc3ad1491667b5bb515bdf4a3490d01e9d5cb365/benchmark/src/trackers/MemoryTracker.hpp#L150-L170)、[Zenodo artifact README](https://zenodo.org/records/10775789/files/README)、[PLDI論文](https://www.ssrg.ece.vt.edu/papers/pldi24.pdf)

**提案。** HR から2読者・1 reclaimer、各 reader 1 slot と1回の era 更新、最小1 batch を実際に公開できる最大3 retired node から開始する。slot は caller 専用、retire 時に切り離され、birth era と親 node の寿命が妥当、読み終わりに clear。予約中の寿命、回収一意性、attach／refcount を照合。C++ atomic／RC11 とし、overlay の型・aligned access・CAS 成否を監査する。WFR の二倍幅 CAS、helper の request／result と進行性は別段階。

### T14 General-purpose RCU

**確認。** PLDI 2025 著者 Git `pldi25` と Zenodo v2 source ZIP を区別する。ZIP の MD5 は公開値 `37f22d07e70d9af4cfe40711da39397e` に一致、SHA-256 は `e3c6379299ab1227479ed789822c450044ff15ac59b69b83761a680376297f08`。Git と ZIP の `code.v`、`traversal_spec.v` は一致したが、`base_spec.v` と guard activate/reclamation の証明ファイルは差異がある。証明を参照する場合は v2 の code/spec/proof を同じ ZIP から取る。Coq の埋込み言語の `rcu_guard_activate`、`rcu_guard_deactivate`、`try_advance`、`rcu_domain_retire`、`rcu_domain_do_reclamation` と base／traversal 契約が対応する。 [Git code.v](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/gpfsl-examples/smr/rcu/code.v#L23-L132)、[Git対応README](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/README-smr.md#L100-L147)、[Zenodo v2](https://zenodo.org/records/15167032)

**提案。** LOGIC の参照は artifact の ORC11 と Iris 上の仕様。登録済み domain と slot 1〜2、reader 1〜2、退役・回収側1、object 1、guard の参加・離脱各1回、最大3回の epoch 前進要求、回収1回。Guard、RetirePerm、detachment 前提、SC fence、relaxed/acquire load、release CAS を照合する。有限 RC11 モデルへの写像と定理の保証は別記し、型・event・deallocation に関する仮定を監査する。Coq／Iris 依存の完全固定と証明再実行、`Print Assumptions` 相当の確認が必要。

### T15 Cxlalloc

**確認。** 著者が ASPLOS 2026 の primary artifact とする repo の固定 HEAD。Rust core 0.1.0＋C FFI。`slab::stack::Global::{push,pop}` は index と `cas::Detectable::{update,detect}`、`recover::recover_heap` を使う。既定 `arch-gpf,recover`、構成によって cache flush と fence、また FPGA `mcas` を使う。feature 別の cas の引数と device 契約は区別する必要がある。 [slab stack](https://github.com/nwtnni/cxlalloc/blob/eba659a27ebd580cc72069dfb0bce625ef0580ca/cxlalloc/src/slab/stack.rs#L91-L164)、[detectable CAS](https://github.com/nwtnni/cxlalloc/blob/eba659a27ebd580cc72069dfb0bce625ef0580ca/cxlalloc/src/cas.rs#L15-L137)、[cache](https://github.com/nwtnni/cxlalloc/blob/eba659a27ebd580cc72069dfb0bce625ef0580ca/cxlalloc/src/cache.rs)、[ASPLOS論文](https://doi.org/10.1145/3779212.3790149)

**提案。** 同一 host の cache-coherent shared-memory／no-crash 構成を別の EXTRACTED ケースにし、2 actor、slab metadata 最大2個、各 push/pop 最大2回。共有領域の初期化、割当 context と ID の一意性、offset の有効範囲、未所有 index の解放禁止を caller 前提とし、所有権・node 一意性を照合する。RC11 は single-host publish/claim に限定。CXL host 間の coherence、writeback／durability、失敗注入後の detectability と回復の参照モデル、FPGA command／completion に届く観測が未確定。

### T16 snmalloc

**確認。** 予備資料の指定版。C++ の `FreeListMPSCQ::{enqueue,drain_and_reset,dequeue}` と `RemoteAllocator` の caller、`freelist::Object::atomic_store_next/null`。enqueue は batch 末尾 null の Relaxed、back の AcqRel exchange、前末尾 link の Release または front の公開。drain は single consumer と前進する producer を前提とし、front を Relaxed で clear してから back を AcqRel で reset し、callback 前に queue を切り離す。head と queue の domestication、最終アクセス後の再利用、callback 内 re-enqueue の世代分離を API コメントで確認した。 [queue](https://github.com/microsoft/snmalloc/blob/7cf6017b6481bf59c4a9a45033abb028025af70e/src/snmalloc/mem/freelist_queue.h#L76-L207)、[node link](https://github.com/microsoft/snmalloc/blob/7cf6017b6481bf59c4a9a45033abb028025af70e/src/snmalloc/mem/freelist.h#L490-L540)、[ISMM論文](https://www.microsoft.com/en-us/research/wp-content/uploads/2020/04/snmalloc.pdf)

**提案。** C++ atomic／RC11。producer 2、consumer 1、batch 長1〜2、enqueue 各1、drain 最大2。linked chain の所有権と finite pending publish を明記。各 batch の保存・一意消費、link 公開後の payload、reset 後の世代、最後の producer アクセス終了後の再利用を個別に照合。通常は valid pointer mapping の契約を使い、pointer encoding、domestication、backward-edge metadata 設定を固定し、その検査範囲を明示する。

### T17 wCQ

**確認。** C11 atomic＋GNU 拡張。著者 wfqueue repo の `source` gitlink が指す lfqueue を使用。`wfring_cas2.h` の `wfring_init_empty`／`wfring_init_state`、`wfring_enqueue/dequeue`、`__wfring_help` と phase2。ring の物理 slot は `2^(order+1)`、`WFRING_ALIGN` と `WFRING_SIZE(order)` が必要。通常の部分幅 FAA、CAS と、descriptor／cycle の広幅 CAS が同じ場所に関わる。fast path の既定 patience は enqueue 16・dequeue 64。 [source gitlink](https://github.com/rusnikola/wfqueue/tree/cd746f9729e0fe532a0771dd1f8f8a0c3bd8f736)、[ring](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/wfring_cas2.h#L76-L248)、[enqueue/dequeue](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/wfring_cas2.h#L536-L628)、[SPAA論文](https://doi.org/10.1145/3490148.3538572)

**提案。** `order=2` で8 slot、1〜2 producer と1〜2 consumer、各1〜2呼出し、`nonempty=false`。容量と合法 eidx、各 thread の state 初期化と寿命、外部 index/payload 対応を確認する。FIFO の有限履歴、EMPTY、index の重複や欠落、slot generation、helper result を扱う。初期は fast path。mixed-width を直接 RC11 の独立 location に置換せず、pair の射影・更新を契約として定義し、native x86／C の mixed-width 対応は別検査にする。helping に到達する予算は実際の patience・delay を保って調べる。patience 縮約は別抽象モデルと明示する。

## 系列の境界案

分割単位は選択した構成要素の実装・具体的な同期手順。基準版、派生版、複数 harness、進行性を追加した変種、同じ課題の反復は同一系列に属する。P1 で各課題の最終抽出ファイルを振り分け、含まれるコードに応じて更新する。

- **F01 — T01、Test A。** SPMC の `enqueue_by_owner` 102–116、`try_pop_head_once` 122–151 は固定 dummy の交替と版付き dequeue CAS2。T16 `enqueue` 152–193 は producer が back を交換後に旧末尾の link／front を公開し、単一 consumer が reset。T10 `PushReturnTag` 55–65 と `PopAll` 107–118 は head の tagged CAS を中心とした detach。T01 の `remote_mpsc.rs` 33–65 は交換→link を T16 と共有するが、producer が自分の next に旧 head を記録する逆向き chain と UNLINKED/pending を含む。T01 の評価 A から remote MPSC を外す。両方を含める変更時は共通する交換→link の抽出範囲を再監査し、共通の課題にするときは同一区分へ移す。 [T01 SPMC](https://github.com/ytakano/wf_alloc/blob/fe8fb923af5c0dc1eda6dfe9b77454a04f54bed2/src/spmc_span_list.rs#L102-L151)、[T01 remote](https://github.com/ytakano/wf_alloc/blob/fe8fb923af5c0dc1eda6dfe9b77454a04f54bed2/src/remote_mpsc.rs#L33-L65)、[T16 queue](https://github.com/microsoft/snmalloc/blob/7cf6017b6481bf59c4a9a45033abb028025af70e/src/snmalloc/mem/freelist_queue.h#L93-L193)、[T10 stack](https://github.com/cksystemsgroup/scalloc/blob/9ef491c391f4d78c23990142ad8b51fa1c1879b8/src/stack.h#L54-L118)
- **F02 — T02、Test A。** 選択範囲は state＋writer wake counter の RwLock。T02 の MCS `lock` 91–124 と Drop 150–174、T04 の AQS `__aqs_mutex_lock` 337–466 には tail swap→predecessor.next の公開→wait node の signal という具体的な共通部分が含まれる。MCS は所有者の Drop が successor を許可し、AQS は取得経路で次の待機者に signal を送り、別の global locked 状態で所有を決定して解放する（T04 393–457、498–515）。T04 の Train 抽出はこの二段階と shuffling を保存する。共通の enqueue/handoff を課題化するなら MCS を F03 と同じ区分にする。現行案の RwLock の選択により T02／T04 の Train–Test A 間の重複を外せる。 [T02 MCS](https://github.com/tier4/awkernel_sync/blob/26a56a84a227ecd565372e6c142c5727c9047402/src/mcs.rs#L91-L174)、[T02 RwLock](https://github.com/tier4/awkernel_sync/blob/26a56a84a227ecd565372e6c142c5727c9047402/src/rwlock.rs#L54-L160)、[T04 AQS](https://github.com/sslab-gatech/shfllock/blob/0f3273ecfb4311ef9722fbd4e0881c00740e9e66/ulocks/src/aqs.c#L337-L515)
- **F03 — T04＋T09、Train。** T04 の AQS `shuffle_waiters` 204–310 と T09 の固定 kernel `shuffle_waiters` 274–471 は、leader・wait count・待機 link を巡回して候補を選ぶ設計を共有する。T09 の stock ShflLock port の同名関数は186行から。T09 の `syncord_should_reorder` 237行と呼出し388行は選択を kernel policy に差し替える。著者 guide が明示する port と派生の関係に従い、共通経路と policy 変更を同一系列に置く。 [T04 shuffle_waiters](https://github.com/sslab-gatech/shfllock/blob/0f3273ecfb4311ef9722fbd4e0881c00740e9e66/ulocks/src/aqs.c#L204-L310)、[T09 対照port](https://github.com/rs3lab/SynCord-linux/blob/f10a5fdf10c0094cfcd975628eec8f7082f4b48e/kernel/locking/qspinlock.c#L186)、[T09 hook](https://github.com/rs3lab/SynCord-linux/blob/0975d2c8ec211c9edc27a5c860fbf2f1f9dbe532/kernel/locking/qspinlock.c#L237-L471)、[artifact guide](https://rs3lab.github.io/SynCord/docs/artifact.html#syncord-linux)
- **F04 — T16、Train。** batch enqueue／reset の2本の共有端点と callback 所有権が範囲。F01 の remote MPSC を範囲に加える際は F01 の条件で再点検する。
- **F05 — T05、Train。** version／run_counter と writer の copy／writeback を範囲とする。T07 の Linux callback 提供や T14 の domain/guard API に共通する一般的な読者寿命は、具体的な copy 選択・commit/version と異なる。 [T05同期](https://github.com/rlu-sync/rlu/blob/ae47f5b7d13f31909209f2c20bf1187055794934/rlu.c#L467-L605)、[T14 epoch](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/gpfsl-examples/smr/rcu/code.v#L23-L120)
- **F06 — T10、Development。** tagged top CAS と一括 detach、owner への local 移転が範囲。T15 も CAS stack を持つので、T15 の抽出が一般の tagged stack に縮退する場合は再点検する。T15 候補の固有機構は detectable CAS の thread・version・help と故障時の再構成。 [T10 stack](https://github.com/cksystemsgroup/scalloc/blob/9ef491c391f4d78c23990142ad8b51fa1c1879b8/src/stack.h#L54-L118)、[T15 Detectable](https://github.com/nwtnni/cxlalloc/blob/eba659a27ebd580cc72069dfb0bce625ef0580ca/cxlalloc/src/cas.rs#L15-L137)
- **F07 — T12＋T13、Development。** 両固定版の `hyaline/lfsmr.h`、`hyaline/bits/lfsmr_cas1.h` と `hyaline/bits/gcc_x86.h` が byte 一致。T13 の HR の `try_retire` 229–273 は退役 batch を active reservation へ付けて参照を調整し、さらに era と各 pointer slot を扱う。論文 Fig. 6 と §6 が Hyaline-1S からの派生を示すので、T12 の基本回収と T13 の派生・WFR を同じ系列に置く。 [T12 CAS1](https://github.com/rusnikola/lfsmr/blob/64f944145184e8fb13c3ca12584f8f5ee7e6ff9c/hyaline/bits/lfsmr_cas1.h#L32-L118)、[T13 同梱 CAS1](https://github.com/rusnikola/wfsmr/blob/cc3ad1491667b5bb515bdf4a3490d01e9d5cb365/hyaline/bits/lfsmr_cas1.h#L32-L118)、[T13 HR](https://github.com/rusnikola/wfsmr/blob/cc3ad1491667b5bb515bdf4a3490d01e9d5cb365/benchmark/src/trackers/HRTracker.hpp#L229-L299)、[PLDI論文](https://www.ssrg.ece.vt.edu/papers/pldi24.pdf)
- **F08 — T17、Development。** wCQ の slot/cycle FIFO、descriptor と helping を範囲とする。T12/T13 の `hyaline/bits/gcc_x86.h` と T17 の `lf/gcc_x86.h` に著者・補助 atomic 実装の共通がある。共有 backend 自体の課題を設定する場合は F07 と F08 の実装共有を記録して統合する。抽象契約の範囲では FIFO 手順と回収手順を別系列に扱う。 [T12 backend](https://github.com/rusnikola/lfsmr/blob/64f944145184e8fb13c3ca12584f8f5ee7e6ff9c/hyaline/bits/gcc_x86.h#L27)、[T17 backend](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/lf/gcc_x86.h#L56)
- **F09 — T08＋T11、Test A。** T08 の `masstree` gitlink は `1150824e6a10a0384ba4bfed6b916ce62f96315f`。同一 repo の T11 固定版では `nodeversion.hh`、`masstree_get.hh`、`compiler.hh` は更新されている。旧版 `basic_nodeversion::stable/has_changed/unlock`（36／72／110行）と現行 `nodeversion`（36／72／129行）で版検査の構造が続く。Silo 自体の `dbtuple::stable_read` は別実装だが、同梱エンジンと version 検査の近さを考慮して同一区分に維持する。評価 A の第三構成要素は初期案では T08 tuple 一件。T11 は同一系列内の候補とする。 [T08 gitlink 定義](https://github.com/stephentu/silo/blob/cc11ca1ea949ef266ee12a9b1c310392519d9e3b/.gitmodules#L1-L3)、[T08 同梱旧版](https://github.com/kohler/masstree-beta/blob/1150824e6a10a0384ba4bfed6b916ce62f96315f/nodeversion.hh#L36-L123)、[T11 固定版](https://github.com/kohler/masstree-beta/blob/11198427a1170654ca646dd20d96c8f349bca2bd/nodeversion.hh#L36-L140)
- **F10 — T03、Test B。** Arctic の radix tree・freeze と点操作に限定する。T15 と ribbit 系依存の存在を確認したが、T03 の `Atomic128` wrapper は portable-atomic を利用し、T15 の `Detectable` は 64-bit の thread ID と version をもつ。共通 library の primitive そのものを独立対象に選ぶ場合は再点検する。 [T03 Atomic128](https://github.com/nwtnni/arctic/blob/00e054f01d82746c50e07f218b3f001a714602b9/src/sync.rs#L15-L86)、[T15 State](https://github.com/nwtnni/cxlalloc/blob/eba659a27ebd580cc72069dfb0bce625ef0580ca/cxlalloc/src/cas.rs#L15-L40)
- **F11 — T06、Test B。** T06 artifact の AQS は T04 の `ulocks/include/aqs.h` と byte 一致、対応する `aqs.c` は差分あり、README も ShflLock 由来と明記する。KOMb と AQS は queue の tail swap→predecessor.next の公開を共有する。F11 の範囲は caller が公開した request 以降の context の引受、代理実行、completed 通知順序の契約とする。初期モデルの公開済み request は共通 queue 部分の事前条件として与える。queue publish/handoff 自体を評価 property に繰り戻す場合は F03 との統合を点検する。AQS の source とベンチマークの同梱比較は Test B の配布外に置く。 [T06 AQSの由来](https://github.com/rs3lab/TCLocks/blob/bbfb9f00a12af51dff6ca291cb9829a82960c2ef/src/userspace/litl/README.md#L77-L81)、[T06 KOMb公開・完了](https://github.com/rs3lab/TCLocks/blob/bbfb9f00a12af51dff6ca291cb9829a82960c2ef/src/userspace/litl/src/komb.c#L245-L325)、[T04 AQS](https://github.com/sslab-gatech/shfllock/blob/0f3273ecfb4311ef9722fbd4e0881c00740e9e66/ulocks/src/aqs.c#L337-L457)
- **F12 — T07、Test B。** 区間リンクとローカル lock／refcount、Linux の callback grace-period 契約。T14 の ORC11 実装が Linux backend である証拠は確認されず、T07 の範囲は Linux RCU API までとする。 [T07 callback](https://github.com/travis1829/linux/blob/5d8367899b229502628db00d76b65e490481dd89/lib/interval_skiplist_rev.c#L82-L111)、[T14 epoch](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/gpfsl-examples/smr/rcu/code.v#L23-L120)
- **F13 — T14、Test B。** ORC11 の guard／epoch／retire 関連形式化。公開証明の対象は上記の版と API に固定する。
- **F14 — T15、Test B 保留。** Detectable CAS と CXL 固有の回復。T15 は `extern/silo` に Silo の派生 repo を比較用に持つが、抽出範囲は cxlalloc core。将来 Silo 構成を含める場合は F09 との重複を監査する。 [T15 gitlinks](https://github.com/nwtnni/cxlalloc/blob/eba659a27ebd580cc72069dfb0bce625ef0580ca/.gitmodules#L1-L4)
- T04 の AQS と T09 の SynCord は同じ系列を代表する。Train の公開予備実験は T04／T05／T16、Development は T10／T12／T17 の各1構成要素を初期候補とする。T13 と T09 は系列内の追加候補。Test A は T01／T02 RwLock／T08 tuple を初期候補とし、表示した 14 系列の境界・割付は P1 で確定する。

## X13 の代表候補

T01 SPMC の span／node 保存を優先する。初期候補は producer 1／consumer 2、各 thread の操作列に上限を設け、2回の有効な入隊→取得の間に前の span を再投入する境界。再利用を変える境界では操作の回数と caller を固定して、第2投入で前の span とそこへ移った dummy node を再利用する場合と、初期化済みの別 span を用いる場合を比べる。同じ固定 arena には両 span を用意し、未使用 span も状態に残す。両構成とも各 span の引渡し契約と node の conservation を維持し、producer への所有権返却が必要な場合は同じ外部契約を固定する。thread 数を変える境界は同じ再利用上限のまま consumer を増やし、操作数を変える境界は追加の pop 試行等で成功した再投入数の上限を固定する。parameter independence は harness と独立 oracle の設計時に確認する。 [T01 source](https://github.com/ytakano/wf_alloc/blob/fe8fb923af5c0dc1eda6dfe9b77454a04f54bed2/src/spmc_span_list.rs#L83-L151)、[研究計画 §12](../../plan.md#12-必須の補助実験と任意の追加実験)


| 境界案 | Consumer 数 | Consumer 当たりの pop 上限 | 再投入回数の上限 |
|---|---:|---:|---:|
| 基準 E1 | 2 | 2 | 1 |
| Consumer 数 | 3 | 2 | 1 |
| Pop 上限 | 2 | 3 | 1 |
| 再投入 | 2 | 2 | 0 |

Producer は各1、初期化済み span 2・埋込み dummy 1を全境界で共通にする。追加の pop はトライ成功・失敗・空の扱いを変えず、再投入の可否は誰が span を所有しているかで決める。X13 の採用前に T01 の CAS2 契約経路を A1〜A3 で到達確認し、対応が確認できた方法から X13 に使う1手法を選ぶ。各境界で独立 oracle と E1 基準の対応が成立していることを確認する。

T02 MCS の caller node を毎回再利用／別 slot に切り替える設計も可能だが、現行案の評価 A は RwLock。MCS を X13 の対象にするなら先に系列の重複を解消し、対応する E1 の基準ケースを採用する必要がある。
