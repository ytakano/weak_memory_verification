# restart-01 ケース作成記録（EX・専門会議）

対象と契約は[対象台帳](targets.md)、系列と割付は[確定分割](families-and-split.md)による。固定コミットを指定した GitHub Contents API の Base64 から原バイトを復元し、ここで参照する34ファイルの SHA-256 を[一次資料・原本記録](source-review-ex.md)の対応する行と照合した。

## EX06 Cxlalloc

固定版 `eba659a27ebd580cc72069dfb0bce625ef0580ca`、系列 `cxlalloc`、テスト。作成入力は [R01-5e689dd08098](../../benchmark/sealed/restart-01/R01-5e689dd08098/contract.md)。R01-9d4fa33b7fd2 は弱化版用の予約 ID。

`slab/stack.rs::Global::pop` から `cas.rs::Detectable::update` に渡る順序は成功 AcqRel、失敗 Acquire。最初の `State<Option<Index>>` の load も Acquire になる。closure は空を検出すれば終了し、slab があるとき `Local::next` を Relaxed で読む。後続の `compare_exchange` は取得者ID・世代・slab index の64 bit 組を一体で比較・更新し、成功なら元の slab を渡す。失敗から戻った state を再評価する。呼出し元 `heap.rs::allocate` と `slab/local.rs::Local::own` に対応する所有者記録は Relaxed。`recover-cas` を選ばない構成での回復用処理、ローカル統計とログは観測への影響がないため射影する。検査用の owner 読み取りを有効にした構成での Relaxed load は property の判定に用いない。

弱化版は不適用。初期公開済み slab は1個で、返却・世代周回・代替取得がない。slab を含む head を空にできるのは、当該値を比較する一体の strong CAS 1回までで、所有者記録の入口はその成功のみ。load や CAS のメモリ順序を下げても、初期値およびこの CAS の原子性は変わらない。順序の弱化で対象性質を変えるには、現契約にない再公開や初期化の観測を導入するか、CAS の原子性を変える必要がある。

継承した入力を `python3 -B model.py` で確認した。終了値0。2主体が同じheadを読み、一方のみがCASに成功して所有者を記録する履歴を再生した。

## EX01 scalloc

固定版 `9ef491c391f4d78c23990142ad8b51fa1c1879b8`、系列 `scalloc`、トレーニング。作成入力は [R01-44dc5c423337](../../benchmark/public/restart-01/R01-44dc5c423337/contract.md)。R01-6457d0ab8058 は弱化版用の予約 ID。

`core.h::Core::Free` の epoch・旧ownerスナップショット、`span.h::Free` の再度のowner loadと遠隔経路、`stack.h::PushReturnTag` の head load・block 内の次リンク初期化・head CAS を対応付けた。終了済み旧ownerの検査後は `span.h::TryReviveNew` のタグ付き owner CAS だけが移譲の成功であり、成功後は `TryMarkFloating` の epoch CAS を行う。`atomic_value.h::AtomicTaggedValue::swap` は既定 SeqCst の strong CAS。遠隔対象blockは別々で、リンク書込みは各呼出し元が自己所有するblockに対して行う。`Span::Free` の local free は、新ownerが自分になる前に自身が `Span::Free` を完了するため、この境界では到達しない。

弱化版は不適用。稼働中の両呼出し元にはそれぞれ異なるタグ付きowner IDがあり、終了済みの同じ旧ownerへの書戻し、owner終了と再利用、タグ周回がない。所有権取得の判定は旧ownerを期待する一体の strong CAS の成功数であり、CAS を原子的に保ったまま順序を下げても上限は変わらない。遠隔 stack の順序変更がリンク公開に影響する場合も、対象契約は旧ownerの移譲の一意性である。

継承した入力を `python3 -B model.py` で確認した。終了値0。遠隔stackへの登録競合を経て2主体が移譲を試み、一方の旧owner CASだけが成功する履歴を再生した。

## EX02 Masstree

固定版 `11198427a1170654ca646dd20d96c8f349bca2bd`、系列 `masstree-leaf`、トレーニング。変更なし版 [R01-ed3407d640a5](../../benchmark/public/restart-01/R01-ed3407d640a5/contract.md)、弱化版 [R01-f690c1031041](../../benchmark/public/restart-01/R01-f690c1031041/contract.md)。

`masstree_get.hh::find_unlocked` は `r_stable`、permutation・キー・長さ・値の読取り、`nodeversion.hh::has_changed` とGETの返却に対応する。新規キーは既存キーと異なる短いキーで、境界内で開くslotは1つ。`masstree_insert.hh::find_insert` の版取得・ロック・再確認、slot割当、`kvrow.hh::run_put` の初期化済み値格納、`finish_insert` のpermutation書込み、`nodeversion.hh::unlock` をwriterの操作とする。`masstree_struct.hh::assign` の空値・キー・key lengthの設定も保つ。初期状態が `modstate_insert` なので、変更しないversionの上位bitとロックbitの区別を保つ。 [slot初期化](https://github.com/kohler/masstree-beta/blob/11198427a1170654ca646dd20d96c8f349bca2bd/masstree_struct.hh#L497-L506) [値の格納](https://github.com/kohler/masstree-beta/blob/11198427a1170654ca646dd20d96c8f349bca2bd/kvrow.hh#L166-L191)

検査前に登録した差分は `finish_insert` の `fence()` 1箇所で、コンパイラの memory clobber (`compiler`) を同じモデルの順序制約なし (`none`) に弱める。実行時のx86命令は `finish_insert` の同じストアで、モデルのTSOは共通。新規slotの初期化完了とそのslotを列挙可能にするpermutation公開をつなぐ順序なので選定した。モデルが許すコンパイラ発行順は、固定版のC++コードを特定コンパイラでビルドした結果を主張するものではない。両版の読取り側のfence、unlock側のrelease compiler fence、原子的なlocked CASとTSOのFIFO排出は同じ。 [順序指定](https://github.com/kohler/masstree-beta/blob/11198427a1170654ca646dd20d96c8f349bca2bd/compiler.hh#L77-L93) [permutation公開](https://github.com/kohler/masstree-beta/blob/11198427a1170654ca646dd20d96c8f349bca2bd/masstree_insert.hh#L124-L132)

両版の `python3 -B model.py` は終了値0。writerが新規slotを公開し、readerがキーと初期化済み値を取得する通常履歴を確認した。共通契約はバイト一致。

## snmalloc

固定版 `7cf6017b6481bf59c4a9a45033abb028025af70e`、系列 `snmalloc`、テスト。変更なし版 [R01-ff0358919d7f](../../benchmark/sealed/restart-01/R01-ff0358919d7f/contract.md)、弱化版 [R01-f50365ecee06](../../benchmark/sealed/restart-01/R01-f50365ecee06/contract.md)。

`freelist_queue.h::enqueue` は末尾nextのRelaxed null設定、backのAcqRel exchange、prevの有無によるfrontのSeqCst storeまたはpredecessor nextのRelease storeを行う。 `drain_and_reset` はbackのAcquire確認、frontのAcquire待機、frontのRelaxed初期化・backのAcqRel resetを行い、 `process_chain` ではnextをAcquireでたどってcallbackを記録する。 `freelist.h` の符号化とdomesticationは、nodeの同一性を保存する契約で置き換える。終端drainより前にproducer両者の返却を同期して確認する。

検査前に登録した差分は `enqueue` 中の `back.exchange` の順序指定1箇所で、AcqRelからReleaseにする。交換で先行producerの末尾nodeを得た場合、そのnodeへのnull初期化を認識した上で後続リンクを設定する同期のAcquire側に当たるため選定した。対象はproducer共通の同じソース位置であり、consumerのreset、front publicationとnext publication、原子的なexchangeの意味は共通。 [enqueue・resetの順序](https://github.com/microsoft/snmalloc/blob/7cf6017b6481bf59c4a9a45033abb028025af70e/src/snmalloc/mem/freelist_queue.h#L93-L191) [nextの順序](https://github.com/microsoft/snmalloc/blob/7cf6017b6481bf59c4a9a45033abb028025af70e/src/snmalloc/mem/freelist.h#L491-L538)

両版の `python3 -B model.py` は終了値0。競合drainと終端drainの2世代経路、および先行末尾へのリンク公開を待つ経路で、各nodeのcallbackが1回ずつ発生した。共通契約とモデル規則のバイト一致、`ENQUEUE_EXCHANGE` の値を置換した場合の両版のPython構文木一致を照合した。到達確認は通常の逐次履歴2本を対象とする。

## EX03 Hyaline

固定版 `64f944145184e8fb13c3ca12584f8f5ee7e6ff9c`、系列 `hyaline-crystalline`、テスト。変更なし版 [R01-38023f368619](../../benchmark/sealed/restart-01/R01-38023f368619/contract.md)、弱化版 [R01-3a179ed6ed5d](../../benchmark/sealed/restart-01/R01-3a179ed6ed5d/contract.md)。

`HyalineOSELTracker` の `start_op/read/end_op/retire` は `lfbsmro_*` の単語幅経路を選ぶ。`lfbsmr_cas1.h` の enter、access更新、derefのAcquire読取り、headのSeqCst交換、vector登録CASを遷移に対応付けた。`lfbsmr_common.h` のバッチ先頭追加、最古nodeを代表とするリンク、参照数の調整・減算、ノード単位の解放を観測可能にした。4件の事前割当ては3参加者のカウンタとbirth epochの規則を保つ。対象の切離しは外部クライアントの抽象操作としてRelease storeを選んだ。初期アクセス位置のC++ pointerと単語幅C loadは、同一atomic objectとABIを満たす契約である。通常入力確認は2 readerが対象を読んで、4件のバッチが発火し、双方のleaveによりcallbackまで進む履歴を使う。

検査前に登録した差分は `lfbsmr_cas1.h` の `enter` 中の `vector[*vec].head` storeの順序指定1箇所で、SeqCstからRelease。readerの参加を示すtagの公開と、同じreaderが後続のderefに進む順序に関わる箇所である。leaveのSeqCst交換、accessのSeqCst storeとderefのAcquire、およびretireのAcquire読取り・登録CASを共通にする。 [CAS1定義](https://github.com/rusnikola/lfsmr/blob/64f944145184e8fb13c3ca12584f8f5ee7e6ff9c/hyaline/bits/lfbsmr_cas1.h) [batch定義](https://github.com/rusnikola/lfsmr/blob/64f944145184e8fb13c3ca12584f8f5ee7e6ff9c/hyaline/bits/lfbsmr_common.h)

両版の `python3 -B model.py` は終了値0。2 readerの取得と4 nodeのバッチ発火、2 readerのleave後のcallbackを逐次履歴で確認した。共通契約、モデル規則、確認用Pythonのバイト一致を照合し、JSONを読み込んで `enter` の値に差分が1件あることを確認した。並行履歴の判定には入力の遷移規則を用いる。

## EX05 General-purpose RCU

固定版 `809a443f74ace866e9f3ffba10a9d53cffdd8c66`、系列 `formal-rcu`、トレーニング。変更なし版 [R01-b6eed67444b1](../../benchmark/public/restart-01/R01-b6eed67444b1/contract.md)、弱化版 [R01-7f10424812bd](../../benchmark/public/restart-01/R01-7f10424812bd/contract.md)。

検査前登録。合成入力では `activate_loop` の `slot_set` 後、global epochの再読取り前にあるSC fence 1箇所をモデル化する。変更なし版は `seq_cst`、弱化版はメモリとthread viewを変えない内部ステップ `none` とする。epochの公開と確認を、回収側のepoch前進にあるSC fenceと順序付ける箇所なので選定した。readerと退役内部guardは同じソース箇所を通る。両版で `try_advance` のSC fence、Acquire scan、Release CAS、内部guardとretirement epochの処理を保つ。 [固定定義](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/gpfsl-examples/smr/rcu/code.v#L96-L106)

`rcu_guard_new` と `code_slot_bag_onat.v` のslot挿入、`rcu_domain_retire` の内部guardとretired list、`try_advance` の前進と `rcu_domain_do_reclamation_loop` のdelete条件をモデル規則に対応付けた。クライアントのAcquire readとReleaseの切離し、および利用規律を別に明記した。両版の `python3 -B model.py` は終了値0。使用権取得、退役、3回の回収呼出し、epoch 6でのdeleteに至る通常履歴を確認し、共通ファイルのバイト一致とJSONの `activate_fence` 1項目の差分を照合した。固定Rocq定理の再ビルドとORC11の範囲全体の探索は、この入力読込み確認に含めていない。

## EX04 Crystalline

固定版 `cc3ad1491667b5bb515bdf4a3490d01e9d5cb365`、系列 `hyaline-crystalline`、テスト。変更なし版 [R01-0dca900c77a5](../../benchmark/sealed/restart-01/R01-0dca900c77a5/contract.md)、弱化版 [R01-8be1278ea50c](../../benchmark/sealed/restart-01/R01-8be1278ea50c/contract.md)。

検査前登録。合成入力では `HRTracker::do_update` 内でslotを有効にするheadのnull store 1箇所を、SeqCstからReleaseにする。次のepoch取得やreaderの共有位置読取りに対してreservationを公開する箇所なので選定した。先行するAcqRel exchange、epoch storeのSeqCst、退役側のCAS順序とバッチ計数は共通にする。 [固定定義](https://github.com/rusnikola/wfsmr/blob/cc3ad1491667b5bb515bdf4a3490d01e9d5cb365/benchmark/src/trackers/HRTracker.hpp#L178-L213)

`read` と `reserve_slot` のepoch比較、`do_update` の再登録、`try_retire` のslot選択・リンク・計数、`clear_all` の解除、`traverse` と `free_list` の回収をモデル規則に対応付けた。両版の `python3 -B model.py` は終了値0。2 readerからの取得、4 nodeのバッチ発火、最初の解除では回収を保留し、最後の解除後に回収する通常履歴を確認した。共通ファイルのバイト一致とJSONの `activate_head` 1項目の差分を照合した。

## wCQ

固定版 `a2394c5d2d8a311df03dac2279dacd5e7e6d1faa`、系列 `wcq`、テスト。変更なし版 [R01-4dba891c965e](../../benchmark/sealed/restart-01/R01-4dba891c965e/contract.md)、弱化版 [R01-45adeff04b28](../../benchmark/sealed/restart-01/R01-45adeff04b28/contract.md)。

検査前登録。対象は `__wfring_slow_inc` で補助記述子の `local` と `cnt` を設定した後の `phase2->seq2` store 1箇所。既定SeqCstを明示Releaseにする。自身と補助側が、同じ記述子の世代と対象カウンタを見てheadまたはtail更新を完了する箇所に関わるため選定した。両版で補助側の読取り、wide CASの順序、記述子の世代チェックと呼出し境界を保つ。 [固定定義](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/wfring_cas2.h#L229-L290)

固定ラッパーの登録規則、リングの初期化、enqueue/dequeueのfast経路とslow経路、部分アクセスとwide CAS2をモデル規則に対応付けた。各handleの周期補助カーソルは自分を指して開始する。初回の周期補助はdelayを減らす16回目の呼出しに限り、その場では次handleへのカーソル更新だけを行う。各handleは計16呼出しまでなので第2回の周期補助は起きない。動作中の `__wfring_lookup` と `__wfring_load_global_help_phase2` は別の経路として入力に含めた。 [登録](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/benchmark/wcq.c#L10-L25) [補助の周期処理](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/wfring_cas2.h#L213-L226)

両版の `python3 -B smoke.py <固定ソースの場所>` は終了値0。4ファイルのSHA-256を照合し、GCC/x86-64で一時コピーをビルドした。空での返却、2 handleによる16件のFIFO、周期補助後のカーソル更新を確認した。共通ファイルのバイト一致とJSONの `phase2_publish` 1項目の差分を照合した。通常履歴の確認で観測できた補助処理は周期カーソルの更新であり、slow pathや動作中の補助の到達性は未確認。

### 追加調査の停止

EX作成担当には、両入力について、固定ヘッダーの照合と、固定境界内でのslow pathおよび動作中の補助の到達性確認を依頼した。担当のターンは自動レビューにより `This content was flagged for possible cybersecurity risk.` で終了した。通知から個別の操作は特定できず、担当から追加履歴の提出はなかった。依頼した操作は保留し、再試行は0件。 [既存の独立参照判定](../../adjudication/restart-01/reference-review.md)
