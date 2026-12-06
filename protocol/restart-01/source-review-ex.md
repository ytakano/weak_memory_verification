# restart-01 一次資料・実装照合（EX・専門会議）

公開ベンチマークで扱う弱メモリ下の並行処理の契約を、論文と実装の両方から照合した。採用版は2026年12月6日に公式リポジトリの指定ブランチから解決した完全な commit SHA。成果物や旧版は論文との対応を調べるために用いた。以下の境界は初回の抽出モデルに適用する。CAS の再試行上限や参加者の手順はモデル上の制約であり、実装の進行性の保証には用いない。

<a id="ex01"></a>

## EX01 scalloc

- **一次資料と版**　OOPSLA 2015 論文 §3–5 と、`cksystemsgroup/scalloc` の `master` を採用した。commit は `9ef491c391f4d78c23990142ad8b51fa1c1879b8`。論文は span、local/remote free list、owner／epoch を説明する。現行 README は allocator の全面書換えを明記する。比較した artifact `1.2` は `50fa9351f640f26a6c339bd0fc23dab158eb4409` で、環境構築の allocator 取得には `master` を使う。論文測定時のバイト同一性を示す固定 SHA は確認できなかった。 [論文PDF](https://www.cs.uni-salzburg.at/~ck/content/publications/conferences/OOPSLA15-Scalloc.pdf) [採用commit](https://github.com/cksystemsgroup/scalloc/commit/9ef491c391f4d78c23990142ad8b51fa1c1879b8) [現行README](https://github.com/cksystemsgroup/scalloc/blob/9ef491c391f4d78c23990142ad8b51fa1c1879b8/README.md) [artifactスクリプト](https://github.com/cksystemsgroup/scalloc-artifact/blob/50fa9351f640f26a6c339bd0fc23dab158eb4409/tools/create_env.sh#L39-L47)
- **設定・操作・性質**　Linux x86-64 の既定 TLAB を入口とし、`Core::Free` が旧 owner と epoch を取得し、`Span::Free` から `Stack::PushReturnTag` による遠隔解放を行い、旧 owner 終了または世代変更の判定を経て `Span::TryReviveNew` と成功側の `TryMarkFloating` を実行する範囲を採る。同一 span の同一旧 owner 世代から、所有権を取得できる呼出し元は高々1件とする。成功は `TryReviveNew` 内の owner CAS で数える。 [ビルド設定](https://github.com/cksystemsgroup/scalloc/blob/9ef491c391f4d78c23990142ad8b51fa1c1879b8/scalloc.gyp) [呼出し元](https://github.com/cksystemsgroup/scalloc/blob/9ef491c391f4d78c23990142ad8b51fa1c1879b8/src/core.h#L170) [span実装](https://github.com/cksystemsgroup/scalloc/blob/9ef491c391f4d78c23990142ad8b51fa1c1879b8/src/span.h)
- **参照モデル・境界**　C++ の atomic モデル。owner とリスト先頭の64ビット CAS は単一の atomic 操作として保持する。固定版の `AtomicTaggedValue` は48ビットに収まるポインタ表現と16ビット tag を用い、`std::atomic` の順序指定を省略する箇所は SeqCst とする。抽出では、旧 owner が終了済みの span 1個、空の remote list、他に十分な live block を持つ size class、解放対象の異なる block 2個、稼働中の caller 2人を置く。caller は各1回 free し、remote stack の CAS は各3回まで、owner CAS は各1回。所有者・アドレスの再利用と tag／epoch の周回を除く。元の cleanup と再利用閾値に達しない区間を採るため、抽出イベントに global span-pool の返却・再取得を含めない。リンクの非 atomic 書込みは初回公開前の caller 所有を保持する。 [stack](https://github.com/cksystemsgroup/scalloc/blob/9ef491c391f4d78c23990142ad8b51fa1c1879b8/src/stack.h) [タグ付きatomic](https://github.com/cksystemsgroup/scalloc/blob/9ef491c391f4d78c23990142ad8b51fa1c1879b8/src/atomic_value.h)

<a id="ex02"></a>

## EX02 Masstree

- **一次資料と版**　EuroSys 2012 論文 §4 の楽観的 read と leaf の更新を照合した。`kohler/masstree-beta` の `master` を採用した。commit は `11198427a1170654ca646dd20d96c8f349bca2bd`。現行版には後年の変更があり、2012年の測定版とバイト同一であるという根拠は得られなかった。 [論文PDF](https://pdos.csail.mit.edu/papers/masstree:eurosys12.pdf) [採用commit](https://github.com/kohler/masstree-beta/commit/11198427a1170654ca646dd20d96c8f349bca2bd)
- **設定・操作・性質**　並行 nodeversion を選ぶ。同じ root/leaf に対する `basic_table::get` → `unlocked_tcursor::find_unlocked` の version 取得、permutation・キー・値の読取りと `has_changed` 検査を、writer の `tcursor::find_insert` → slot の割当・値の初期化 → `finish_insert` の permutation 公開 → `finish` の unlock に対応させる。GET が挿入対象を found として返す場合には、当該キーに対応する初期化済みの値を返す。 [GET](https://github.com/kohler/masstree-beta/blob/11198427a1170654ca646dd20d96c8f349bca2bd/masstree_get.hh) [挿入](https://github.com/kohler/masstree-beta/blob/11198427a1170654ca646dd20d96c8f349bca2bd/masstree_insert.hh) [nodeversion](https://github.com/kohler/masstree-beta/blob/11198427a1170654ca646dd20d96c8f349bca2bd/nodeversion.hh)
- **参照モデル・境界**　整列した machine-word アクセス、x86-TSO と `compiler.hh` の compiler fence／x86 atomic 命令の組合せ。元コードの version・permutation と値のアクセスは、このコンパイラ／ISA 契約を保持して抽出する。構築済み leaf 1個、既存キー1、本対象キー1、空き slot を用意し、初期 version は clean/unlocked、`modstate_insert` とする。reader 1と writer 1が GET と新規 insert を各1回、reader の version 読取り再試行は2回まで。値を表す machine word と leaf の生存範囲を固定し、split、再層化、削除、永続化、回収は境界から外す。この初期状態で writer は主に permutation を公開するため、無条件の version 変更をモデルに追加しない。Silo が Masstree を依存に持つ根拠と、Silo の tuple 操作へ共有が及ぶ範囲は系列照合に引き渡す。 [barrier実装](https://github.com/kohler/masstree-beta/blob/11198427a1170654ca646dd20d96c8f349bca2bd/compiler.hh) [Silo側submodule設定](https://github.com/stephentu/silo/blob/master/.gitmodules)

<a id="ex03"></a>

## EX03 Hyaline

- **一次資料と版**　PLDI 2021 論文の Hyaline-1S と、`rusnikola/lfsmr` の `master` を照合した。commit は `64f944145184e8fb13c3ca12584f8f5ee7e6ff9c`。固定版の README が PLDI 論文を、評価スクリプトが `HyalineOSEL` を指す。論文での測定時と同じ working tree であったかは未確認。 [論文PDF](https://rusnikola.github.io/files/hyaline-pldi21.pdf) [採用commit](https://github.com/rusnikola/lfsmr/commit/64f944145184e8fb13c3ca12584f8f5ee7e6ff9c) [評価スクリプト](https://github.com/rusnikola/lfsmr/blob/64f944145184e8fb13c3ca12584f8f5ee7e6ff9c/benchmark/ext/parharness/scripts/testscript_hyaline.py)
- **設定・操作・性質**　`tracker=HyalineOSEL` の `start_op/read/end_op/retire` から `lfbsmro_enter/deref/leave/retire`、batch の参照計数と `free_node` まで。reader が取得した node を、対応する `enter` から `leave` までの利用区間に回収しない。公開ポインタの切離し後に1回だけ retire し、reader は区間内でのみ node を利用する。 [トラッカー](https://github.com/rusnikola/lfsmr/blob/64f944145184e8fb13c3ca12584f8f5ee7e6ff9c/benchmark/src/trackers/HyalineOSTrackerEL.hpp#L63-L143) [単語幅CAS実装](https://github.com/rusnikola/lfsmr/blob/64f944145184e8fb13c3ca12584f8f5ee7e6ff9c/hyaline/bits/lfbsmr_cas1.h) [batch実装](https://github.com/rusnikola/lfsmr/blob/64f944145184e8fb13c3ca12584f8f5ee7e6ff9c/hyaline/bits/lfbsmr_common.h)
- **参照モデル・境界**　Linux x86-64 の単語幅 C/C++ atomics と compiler built-in の acquire/release 契約。C++ の atomic pointer を C 側の単語幅 acquire load と同じアクセスに対応付けるには、サイズ・整列・ABI とアクセスの対応が要る。抽出は SMR 1個、reader 2、updater 1、`SMR_ORDER=2` の4 vector、`epochFreq=1`／`emptyFreq=4`、4 node とする。初期化済みの1 node を公開し、他の3 node は同じ batch を発火させるために適法に切り離して退役させる。reader は各1区間、最大1回 deref 成功。updater は node ごとに1回 retire し、4回目で batch に達する。各 CAS／deref の再試行を4回まで観察し、終了後の free 関数呼出しを回収イベントとする。ポインタのアドレス再利用と同じ SMR instance 内の参加者 ID 再利用を除く。元の評価スクリプトの `emptyf=120` と抽出用の4は別設定である。
- **系列**　Crystalline 側の Git 履歴に本採用 commit が含まれ、HyalineOSEL トラッカーと CAS1 実装の Git blob が一致する。wCQ にも同系の `lf` atomic utility があり、例えば GCC のワイド CAS helper が対応する。HyalineOSEL は単語幅経路を選ぶため、wCQ のリング・helping およびワイド CAS の呼出し経路とはコード範囲が異なる。 [Crystalline側Hyalineトラッカー](https://github.com/rusnikola/wfsmr/blob/cc3ad1491667b5bb515bdf4a3490d01e9d5cb365/benchmark/src/trackers/HyalineOSTrackerEL.hpp) [Hyaline側GCC backend](https://github.com/rusnikola/lfsmr/blob/64f944145184e8fb13c3ca12584f8f5ee7e6ff9c/hyaline/bits/gcc_x86.h) [wCQ側GCC backend](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/lf/gcc_x86.h)

<a id="ex04"></a>

## EX04 Crystalline

- **一次資料と版**　PLDI 2024 論文の Crystalline-L を対象とし、`rusnikola/wfsmr` の `master` を採用した。commit は `cc3ad1491667b5bb515bdf4a3490d01e9d5cb365`。導入 commit は `78eb03742a834892fbdbe76602f97cdcfa2ba42d`。論文は Hyaline 由来の退役時参照計数を説明する。論文の artifact DOI は確認したが、Zenodo 側の配布バイトと採用 commit の同一性は確認できなかった。 [論文PDF](https://www.ssrg.ece.vt.edu/papers/pldi24.pdf) [採用commit](https://github.com/rusnikola/wfsmr/commit/cc3ad1491667b5bb515bdf4a3490d01e9d5cb365) [導入commit](https://github.com/rusnikola/wfsmr/commit/78eb03742a834892fbdbe76602f97cdcfa2ba42d) [論文artifact DOI](https://doi.org/10.5281/zenodo.10775789)
- **設定・操作・性質**　`tracker=HR` の `HRTracker` で `read`、`reserve_slot`／`do_update`、`clear_all`、`retire`／`try_retire`、`free_list`／`reclaim` を照合した。対象を保護する有効な reservation を reader が保持する間、対象は回収されない。wait-free variants の slow path と helping は後続の対象とする。 [dispatch](https://github.com/rusnikola/wfsmr/blob/cc3ad1491667b5bb515bdf4a3490d01e9d5cb365/benchmark/src/trackers/MemoryTracker.hpp#L159-L167) [Crystalline-L tracker](https://github.com/rusnikola/wfsmr/blob/cc3ad1491667b5bb515bdf4a3490d01e9d5cb365/benchmark/src/trackers/HRTracker.hpp)
- **参照モデル・境界**　C++ atomics の acquire、acq_rel、SeqCst、relaxed を元の位置に保持する。64ビット epoch、ポインタ／参照数、sentinel と node union の使用局面を区別する。reader 2、updater 1、各参加者に slot 1、初期 epoch 1、初期 slot は `HR_INVPTR`、退役 batch は空。4 node のうち公開する対象を1個とし、updater がそれぞれ最大1回 retire する。`collect=true`、`epochFreq=1`、`emptyFreq=4` に固定し、退役 batch の代表 node とは別に最大3 slot に対応する node を持てるようにする。reader は各1回 read と利用区間、必要な reservation 更新を同じ slot 上で行い、最後に各1回 `clear_all`。CAS と読取りの再試行は各4回まで。元 API の `HR_INVPTR` からの開始・解放、切離し後の retire、non-reuse を保つ。実測スクリプトの threshold はこの抽出境界の値と異なる。 [比較した評価スクリプト](https://github.com/rusnikola/wfsmr/blob/cc3ad1491667b5bb515bdf4a3490d01e9d5cb365/benchmark/ext/parharness/scripts/testscript_crystalline.py)

<a id="ex05"></a>

## EX05 General-purpose RCU

- **一次資料と版**　PLDI 2025 論文 §3.1 と §4 を、`kaist-cp/relaxed-memory-separation-logic` の対象形式化ブランチ `pldi25` に照合した。commit は `809a443f74ace866e9f3ffba10a9d53cffdd8c66`。固定版 README の参照先は Zenodo v3 `15260324`。候補一覧にある v2 `15167032` と v3 では同名 ZIP の公表 MD5 が異なる。今回の入力は固定 GitHub 版の Rocq 開発であり、ZIP 内容とのバイト同一性は確認していない。 [会議公式](https://pldi25.sigplan.org/details/pldi-2025-papers/1/Verifying-General-Purpose-RCU-for-Reclamation-in-Relaxed-Memory-Separation-Logic) [論文DOI](https://doi.org/10.1145/3729246) [採用commit](https://github.com/kaist-cp/relaxed-memory-separation-logic/commit/809a443f74ace866e9f3ffba10a9d53cffdd8c66) [README](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/README-smr.md) [Zenodo v3](https://zenodo.org/records/15260324) [Zenodo v2](https://zenodo.org/records/15167032)
- **設定・操作・性質**　`gpfsl-examples/smr/rcu/` の base spec を選ぶ。`code.v` の guard activate/deactivate、`rcu_domain_retire`、`try_advance`、`rcu_domain_do_reclamation` と、`base_spec.v` の `Guard_protected'`／`Guard_acc'`／`rcu_domain_retire_spec'`、`base_proof.v` の `rcu_impl : rcu_base_spec` を対応付けた。適法に取得された対象への使用権が active guard にある間、対象を delete しない。退役には登録済み領域・一意の `RetirePerm` などの base spec 前提がある。traversal spec や Linux RCU API をこの判定の前提には使わない。 [コード](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/gpfsl-examples/smr/rcu/code.v) [base spec](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/gpfsl-examples/smr/rcu/base_spec.v) [実装の定理](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/gpfsl-examples/smr/rcu/base_proof.v#L40-L72)
- **参照モデル・境界**　固定版 `orc11` の ORC11 操作的モデルと、iRC11/GPSL の証明前提に従う。単一 domain、初期 global epoch 3、登録済み対象 node 1、reader 1、updater 兼回収者 1、inactive の reader guard と retire 内部 guard に対応する最大2 slot、空の retired list。reader の activate・対象アクセス・deactivate を各1回、updater の unlink・retire を各1回、reclamation 呼出しを retire 後に最大3回、内部 epoch は3–6、activate の再評価は最大4回。retire 時の内部 activate/deactivate 相当の操作と、`activate_loop`／`try_advance` の SC fence、retirement epoch + 3 の delete 条件を保持する。初回契約の実行可能な有限モデルへ論理資源とイベントを写す作業は、基準ケース作成時に確認する。 [固定意味論](https://github.com/kaist-cp/relaxed-memory-separation-logic/tree/809a443f74ace866e9f3ffba10a9d53cffdd8c66/orc11)

<a id="ex06"></a>

## EX06 Cxlalloc

- **一次資料と版**　ASPLOS 2026 論文 §4 の slab metadata と global free list を、`nwtnni/cxlalloc` の `main` に照合した。commit は `eba659a27ebd580cc72069dfb0bce625ef0580ca`。論文が同じリポジトリを案内し、README が主ソフトウェア artifact と明記する。測定時 commit のバイト同一性は未確認。 [著者版PDF](https://www.cs.utexas.edu/~witchel/pubs/ni26asplos-cxlalloc.pdf) [採用commit](https://github.com/nwtnni/cxlalloc/commit/eba659a27ebd580cc72069dfb0bce625ef0580ca) [artifact README](https://github.com/nwtnni/cxlalloc/blob/eba659a27ebd580cc72069dfb0bce625ef0580ca/README.md)
- **設定・操作・性質**　単一 x86-64 host の cache-coherent な通常の共有メモリで、`cxlalloc` core の `--no-default-features --features backend-shm` を選ぶ。small slab の `heap.rs::allocate` → `Shared::pop` → `slab/stack.rs::Global::pop` → `cas.rs::Detectable::update` → `slab/local.rs::Local::own` を抽出する。事前の free list への返却は `Global::push` に対応させる。同じ slab を global list から同時に2つの live owner が取得しない。成功した `Global::pop` と後続の `Local::own` の対応を監視する。 [機能設定](https://github.com/nwtnni/cxlalloc/blob/eba659a27ebd580cc72069dfb0bce625ef0580ca/cxlalloc/Cargo.toml) [取得経路](https://github.com/nwtnni/cxlalloc/blob/eba659a27ebd580cc72069dfb0bce625ef0580ca/cxlalloc/src/heap.rs#L242-L266) [global stack](https://github.com/nwtnni/cxlalloc/blob/eba659a27ebd580cc72069dfb0bce625ef0580ca/cxlalloc/src/slab/stack.rs#L93-L153)
- **参照モデル・境界**　共有メモリが単一 host で coherence を保つ条件下の Rust atomic モデル。通常の `ribbit::atomic::Atomic64` による packed head CAS は64ビットで、16ビット ID、16ビット version、32ビット slab index を保つ。バージョン周回なし。stack の更新は AcqRel／Acquire、リンクと owner は元の Relaxed 順序を使う。初期状態は `owner=None`、`next=None` の slab 1個を global list に公開済み、2つの別 thread ID の local list は空。各1回 pop、成功側は各1回 own、head CAS 再試行は各3回まで。回収・再割当て、bump の代替取得、remote free の `claim/steal`、ホスト間 CXL、mCAS、故障回復を境界から外す。採用機能で recovery 用 flush/fence と CXL flush/fence が早期 return する条件を固定ソースで照合した。ビルド結果と実機の配置は未確認。 [atomic backend](https://github.com/nwtnni/cxlalloc/blob/eba659a27ebd580cc72069dfb0bce625ef0580ca/cxlalloc/src/cas.rs) [owner実装](https://github.com/nwtnni/cxlalloc/blob/eba659a27ebd580cc72069dfb0bce625ef0580ca/cxlalloc/src/slab/local.rs) [cache設定](https://github.com/nwtnni/cxlalloc/blob/eba659a27ebd580cc72069dfb0bce625ef0580ca/cxlalloc/src/cache.rs)

<a id="snmalloc"></a>

## 候補一覧 §4.1 snmalloc

- **一次資料と版**　ISMM 2019 論文の遠隔解放バッチと、`microsoft/snmalloc` の `main` を照合した。commit は `7cf6017b6481bf59c4a9a45033abb028025af70e`。固定版 README は原論文以後の実装の変化を明記しており、現行の reset 経路は固定コードの契約に従う。 [著者論文PDF](https://www.microsoft.com/en-us/research/wp-content/uploads/2020/04/snmalloc.pdf) [採用commit](https://github.com/microsoft/snmalloc/commit/7cf6017b6481bf59c4a9a45033abb028025af70e) [現行版README](https://github.com/microsoft/snmalloc/blob/7cf6017b6481bf59c4a9a45033abb028025af70e/README.md#L30-L33)
- **設定・操作・性質**　通常の C++ STL atomic backend（`SNMALLOC_USE_SELF_VENDORED_STL` を設定しない）で、`FreeListMPSCQ::enqueue`、`drain_and_reset` と内部 `process_chain` を選択する。2回の drain 終了時、成功した enqueue の各 batch の node がすべて callback にちょうど1回渡される。2回目は全 producer の完了を確認してから実行する。最初の reset 後に公開された batch は次世代に属す。 [queue本体と契約](https://github.com/microsoft/snmalloc/blob/7cf6017b6481bf59c4a9a45033abb028025af70e/src/snmalloc/mem/freelist_queue.h) [backend選択](https://github.com/microsoft/snmalloc/blob/7cf6017b6481bf59c4a9a45033abb028025af70e/src/snmalloc/stl/atomic.h) [上流テスト](https://github.com/microsoft/snmalloc/blob/7cf6017b6481bf59c4a9a45033abb028025af70e/src/test/func/freelist_mpscq/freelist_mpscq.cc)
- **参照モデル・境界**　C++ atomic モデル。初期 front/back は null、producer 2と単一 consumer 1、異なる batch 2（各1または2 node、最大4 node）。producer は各1回 enqueue、consumer は競合する1回と join 後1回の drain/reset。明示の back exchange AcqRel、front acquire load と reset の Relaxed store、リンクと初回 front のソース既定順序を保持する。元契約は、並行する `dequeue`／所有 allocator の queue 処理／別 drain がなく、back 交換済み producer が front または predecessor link を完了できること、domestication が適法なポインタを返すこと。抽出では node とポインタ表現を固定し、callback は記録のみ、既存 node の再投入・物理解放・fork を除く。producer がまだ連結していない間の consumer 待機は4回まで観察し、待機上限に達した接頭辞から「欠落」を数えない。 [link実装](https://github.com/microsoft/snmalloc/blob/7cf6017b6481bf59c4a9a45033abb028025af70e/src/snmalloc/mem/freelist.h)

<a id="wcq"></a>

## 候補一覧 §4.2 wCQ

- **一次資料と版**　SPAA 2022 の wCQ 論文を、`rusnikola/lfqueue` の現行 `master` に照合した。commit は `a2394c5d2d8a311df03dac2279dacd5e7e6d1faa`。著者の実験 repo `rusnikola/wfqueue` の `main` `cd746f9729e0fe532a0771dd1f8f8a0c3bd8f736` でも `source` gitlink が同じ commit を指す。論文測定時と同じ checkout かは確認できなかった。 [論文DOI](https://doi.org/10.1145/3490148.3538572) [著者版v2](https://arxiv.org/abs/2201.02179v2) [採用commit](https://github.com/rusnikola/lfqueue/commit/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa) [実験repoのgitlink更新](https://github.com/rusnikola/wfqueue/commit/cd746f9729e0fe532a0771dd1f8f8a0c3bd8f736)
- **設定・操作・性質**　GCC/x86-64 経路を選ぶ。`benchmark/wcq.c` の登録と `nonempty=false` の呼出し、`wfring_init_empty`、`wfring_init_state`、`wfring_enqueue/dequeue`、各 slow path、`__wfring_help` を抽出する。完了した履歴が、実時間順序を守る逐次 FIFO 履歴へ対応できることを検証する。成功した dequeue は、以前に enqueue された未取得の先頭の値を返す。 `WFRING_EMPTY` は対応する順序で空のときだけ許す。 [API wrapper](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/benchmark/wcq.c) [リングとhelping](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/wfring_cas2.h)
- **参照モデル・境界**　C atomics と x86-TSO／GCC の機械契約を組み合わせ、整列した128ビット CAS と同じ位置への64ビット部分操作を保持する。固定版の `LF_CACHE_SHIFT=7`（128バイトの配置単位）、`LFATOMIC_WIDTH=64` に対し `WFRING_MIN=3`。評価 wrapper の `WCQ_ORDER=15` に対して抽出は order 4、物理32 entry、同時に載る値の上限16とし、0–15 のうち異なる16値を用いる。空リング1個、登録済みの handle 2個と循環登録リスト、参加者は各8 enqueue／8 dequeue まで（合計32呼出し）。元の `WFRING_DELAY=16` と patience 16／64 を保ち、各 API 内の slot 試行と helper 再試行は合計256回までの接頭辞とする。上限前に完了した履歴と、pending operation を含む接頭辞を区別する。幅を分割した load と `lock cmpxchg16b` の契約を保持し、全 load を128ビット不可分とみなす仮定を置かない。helper／slow path の境界内での到達可能性と compiler 命令の対応は、基準モデル作成時に確認する。 [幅・split設定](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/lf/config.h) [GCC backend](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/lf/gcc_x86.h) [上流の容量設定](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/benchmark/wcq.h)
- **系列**　著者 README は wCQ を SCQ の wait-free 派生版と位置付ける。SCQ、SCQ2 と関連コードは同じ実装系列の比較対象として扱う。Hyaline と共有する atomic utility の範囲は EX03 に記した。 [上流README](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/README.md)

## 取得ファイルの SHA-256

下表は固定 commit を指定した GitHub Contents API の base64 応答をデコードして得た原バイトの SHA-256。項目の commit は上記と同じ。論文 PDF や artifact のうち閲覧表示・書誌メタデータのみを参照したものには SHA-256 を付していない。`snmalloc.pdf` は固定 repo 内のファイルであり、別ホスト掲載 PDF との同一性は確認していない。

| ID | 固定版のファイル | SHA-256 |
|---|---|---|
| EX01 | `README.md` | `96b97a90311a562a8ee2e24778f2c4ad04274e55d7c8acb89d620ca81b7e508b` |
| EX01 | `scalloc.gyp` | `8378b52f01247dcf5eb843d4df47464a79499db38211368e62b1311a1ebaf597` |
| EX01 | `src/atomic_value.h` | `cafc7d9a48c2b887d6f6ce59c76618aebb7752f3898e766717bf31050e35d6d3` |
| EX01 | `src/core_id.h` | `4d8b8dd6940c6b5c65f1bcfe23efcbde22a7d5cc690744f7c3b98ec21a2ae7bf` |
| EX01 | `src/core.h` | `73355e6dfb6d97a5fc71151c6efd43ce5433c892766119d4588cc11aae5c6f4b` |
| EX01 | `src/lab.h` | `ef20ca07f28dff78dc2a2d28ba649ba3c476836e5e6be657837aec923e93832f` |
| EX01 | `src/size_classes.h` | `f53fd5ce299c592bc3072f9700a7b240812ddfc8a414d6ca940dd3ceb4437616` |
| EX01 | `src/span_pool.h` | `f27762b718832b3d887a839436c4a844be9ea3e216b6731cfaca237f6e4bc81a` |
| EX01 | `src/span.h` | `a853c7671bac623710b8ccf13cb7de435d807b3091af7e157ae95a385269f2ab` |
| EX01 | `src/stack.h` | `03bdcce49341573bfaad91500f4baab4ad1c06258a5876e27c2786c749b57d90` |
| EX02 | `compiler.hh` | `2915e1ff912b8f60422ad656aee287f0e68508ad2872ed2e7eda8b8898e45f5e` |
| EX02 | `masstree_get.hh` | `fbd5427adadaa1597c803e855c750b19561622bec08500a5aaaf8c98e1992f18` |
| EX02 | `masstree_insert.hh` | `08bd1017e847b17dfffe18b2cf048d32455e566a2cdbfd7d7ea73dbfd17b4987` |
| EX02 | `masstree.hh` | `4082920a3bb207a1f530a8e38c27503494d5cd9bb911bd0c9cfb377df81cec24` |
| EX02 | `nodeversion.hh` | `1b561106f64062d6f01fcc433e82862b8d6459a6a1cba35035eb69a4c4f919f9` |
| EX03 | `benchmark/ext/parharness/scripts/testscript_hyaline.py` | `40c99485205a5284fc8fb0b0fde27dc3785550a843f23635a6169a2fab86021d` |
| EX03 | `benchmark/src/trackers/HyalineOSTrackerEL.hpp` | `a846a5af66b771ac5de408061fcb72038f7b8508da68dc6aebd2abe9abfaf338` |
| EX03 | `hyaline/bits/c11.h` | `d5f68264660354ff7b1d56fbed486f400bcab5efe445e5c100c24e1139a4d6b3` |
| EX03 | `hyaline/bits/config.h` | `1e4cdf0c019d2fd361760e487329999d3f4af08d7bf1ab6301dfd98e4fe095dd` |
| EX03 | `hyaline/bits/gcc_x86.h` | `c71b41bafc803b2bc1a3cac01aba798c101ff6a3b0c0ef33443ff0c97c017324` |
| EX03 | `hyaline/bits/lf.h` | `eb7d16043d470523497fd401f37dffe195674dac31a29d8be650a53d45776d83` |
| EX03 | `hyaline/bits/lfbsmr_cas1.h` | `c72710627c3a7f3e1c491fd1579ae1fb37e3fdc1cbbb758d749fc6a25f4a5afe` |
| EX03 | `hyaline/bits/lfbsmr_common.h` | `c211a1ae1e19b6e1c45be23ff17671dc719123d90608004db9a2d1bc8483b20a` |
| EX03 | `hyaline/lfbsmro.h` | `6762633c6f148d75c74a540da1381e3bd49a1849c58ff6a2a0d6cafd32a74728` |
| EX04 | `benchmark/ext/parharness/scripts/testscript_crystalline.py` | `a94fe2cbe378226d530cbcfc12b4dc52eac5e0abaeea01978036d098ce949c81` |
| EX04 | `benchmark/src/trackers/HRTracker.hpp` | `5f44f3557d49d83399d269ab51f0514521716b5c5a95343b7421165ed64e6d4e` |
| EX04 | `benchmark/src/trackers/HyalineOSTrackerEL.hpp` | `a846a5af66b771ac5de408061fcb72038f7b8508da68dc6aebd2abe9abfaf338` |
| EX04 | `benchmark/src/trackers/MemoryTracker.hpp` | `82f01e0aa637edecb916d73088c25b45e0cd8fd400a92838abb69ff790800837` |
| EX04 | `hyaline/bits/lfbsmr_cas1.h` | `c72710627c3a7f3e1c491fd1579ae1fb37e3fdc1cbbb758d749fc6a25f4a5afe` |
| EX05 | `gpfsl-examples/smr/rcu/base_proof.v` | `9f1aa6492839abef7ccf3c9d5f1e2d7bec1943f4e8dcf50d2128b00027680cae` |
| EX05 | `gpfsl-examples/smr/rcu/base_spec.v` | `7de014ae515b96c6b29eff267f3071f656ce1ef4c9fcf4b49c44102e296a5e7c` |
| EX05 | `gpfsl-examples/smr/rcu/code.v` | `fec97ccefc61434472f7a67c0f07702a16306d294ee37ec66d8928c81bbc5067` |
| EX05 | `README-smr.md` | `7e96953c6599d49d07ae01e9d51a5813b687afcbdae891fbb76e3c527bb40f8d` |
| EX06 | `cxlalloc/Cargo.toml` | `36021d2c1f65f555c37802b5c1c04ec3dac49881cb343cfe4dcbe48519cadd73` |
| EX06 | `cxlalloc/src/allocator.rs` | `2377730080d54b08a8a6c762604fb91bbb9380f2e0b8cf00237100b532bae9f0` |
| EX06 | `cxlalloc/src/cache.rs` | `65159822576bc67a6b4cb7f37caaa60e3106be7bfe71da69c8760b1408c3905a` |
| EX06 | `cxlalloc/src/cas.rs` | `a0226b2a2a06957ebcef06a91b78ca553cd6534b4b66e6e73a5f2f0172144bac` |
| EX06 | `cxlalloc/src/heap.rs` | `6be74897b8714b8b81668bee579026d128546c7274b4eab0e33646b26517a25a` |
| EX06 | `cxlalloc/src/raw.rs` | `96bba208fae0a408f05d92f287cdd3c67ebd8a4570a0e9ff55b9e6bdffe407d1` |
| EX06 | `cxlalloc/src/size.rs` | `e94430e07a4de042b23d24ce0861f2242512bf7f93abcc2c00f0a1df3a8e5b4e` |
| EX06 | `cxlalloc/src/slab/local.rs` | `aa0acec0922f20e578bde5ff60fcf5eee8902453cf4db3d0d6b76db129557e6f` |
| EX06 | `cxlalloc/src/slab/stack.rs` | `19a47e7fa7286abf9d92155ac45359c49cf935eb51461aa0c709d5e69949719f` |
| snmalloc | `README.md` | `be04e0b3502fa6492643672d4d9f886a93eb6425b00cb31e48b83bceb4541629` |
| snmalloc | `snmalloc.pdf` | `fffb032f14434a87bb8d0620353bb98f8c695a22c96ffcbfb42d005ae849d563` |
| snmalloc | `src/snmalloc/mem/freelist_queue.h` | `672c4e8978f66b8ebee119e05d4a6783cac40ee3ffd3b447d5fd4b0a8c998a9f` |
| snmalloc | `src/snmalloc/mem/freelist.h` | `f3004efb76bb6011783274c5e96a7f5b1835830e985afa7ab000a0aaa0b95b08` |
| snmalloc | `src/snmalloc/mem/remoteallocator.h` | `014f7a6437961ff3e0af747c717218e6c31d96cf1658231dbd2b17ca8f30712c` |
| snmalloc | `src/snmalloc/stl/atomic.h` | `ea37ef74f243ab4a2ce46d65ff2467c37d6b305593190600e0679a6a93da9aa7` |
| snmalloc | `src/test/func/freelist_mpscq/freelist_mpscq.cc` | `7bc5def02c20f464a99f62ae1a5ff89dfe8db65676f814d3bec03950073c6820` |
| wCQ | `benchmark/Makefile` | `f64daa73e01a3d81702913c81587e9e9460f9267db0a78428bfaba06084de1b1` |
| wCQ | `benchmark/wcq.c` | `228739ac5c62c67018b11249f0ce2879a6c2f4a6b7b6a08a4728466f1187dfb1` |
| wCQ | `benchmark/wcq.h` | `6e59a5192523b10df9ef1148cfb2375df03591361d19634de881ca19d61c90fe` |
| wCQ | `lf/config.h` | `688e6eb7282249a9617debd12589d19bb0dbcab99aa2f3e7984b47823fa6fb98` |
| wCQ | `lf/gcc_x86.h` | `f0c30fc3acb592406b13131c9a90ed319182f55c9c187851744c4e940ed0f3db` |
| wCQ | `lf/lf.h` | `f508b7c84d77427e97549b43c41082655533182b11f91ec28f5ab896a67b5e47` |
| wCQ | `wfring_cas2.h` | `cc7c568d58de06cc641d4eaa77f484c7ad7544729d5133a2e3f4c4e98aca79f0` |
