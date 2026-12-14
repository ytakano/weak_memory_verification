## 性質と対象操作

`src/snmalloc/mem/freelist_queue.h` の `FreeListMPSCQ` の `enqueue` と `drain_and_reset`（内部の `process_chain` を含む）を扱う。producer が `enqueue` で渡した node が、consumer の `drain_and_reset` のコールバック `cb` に渡される回数について、次の2点を検証する。

1. 重複：どの node も `cb` に2回以上渡されないことを確認する。未完了の接頭辞を含むすべての実行で数える。
2. 消失：2回の `drain_and_reset` がともに戻った実行で、両 producer のバッチの全 node が、2回の呼出しを通じてちょうど1回ずつ `cb` に渡されていることを確認する。

`enqueue` の完了は呼出しの戻りとする。`drain_and_reset` の完了も呼出しの戻りとし、`back` が null で直ちに戻る場合を含む。`drain_and_reset` がまだ戻っていない実行は未完了の接頭辞であり、その時点で `cb` に渡されていない node があっても消失に数えない。消失は、2回の `drain_and_reset` がともに戻った実行でだけ数える。待機がいずれ終わるかどうか（`drain_and_reset` の停止性）は、検査する性質に含めない。`cb` に渡される順序と、どちらの呼出しが渡すかは検査しない。

## 初期状態と有限境界

空の `FreeListMPSCQ<Key>` 1個（`Key_tweak` は `NO_KEY_TWEAK`、`back` と `front` の初期値は null）、producer 2、consumer 1。node は `freelist::Object::T<>` で、producer ごとに1個または2個、合計2〜4個、すべて相異なる。バッチ長の4通りの組合せをすべて範囲とする。`cb` の記録の初期値は空。

呼出し側は、`src/test/func/freelist_mpscq/freelist_mpscq.cc` と同じく `FreeListMPSCQ` を直接呼ぶ形（同ファイルの `Queue`、`Object`、`as_head`、`domesticate`）で、次の操作列に固定する。`RemoteAllocator` やアロケータ本体（`corealloc.h` の `flush` など）を経る呼出し、同ファイルやほかのテストにある別の呼出し方は範囲にしない。

- 準備：queue と全 node を既定構築する（各 node の next の初期値は null）。2 node のバッチは `freelist::Object::atomic_store_next(first, last, Key, NO_KEY_TWEAK)` で first から last へリンクする。1 node のバッチでは first と last が同じ node である。準備は全参加者の開始前に終わり、参加者のすべての操作に happens-before で先行する。
- 各 producer：自分のバッチについて `enqueue(first, last, domesticate)` を1回呼んで戻る。
- consumer：`drain_and_reset(domesticate, domesticate, cb)` を1回呼ぶ。この呼出しは producer と並行し、始まる時点は任意とする。これが戻った後、両 producer の `enqueue` の戻りを同期して確かめてから（スレッドの join に当たり、両 producer の全操作が以後の操作に happens-before で先行する）、同じ呼出しをもう1回行う。
- `cb`：受け取った node を consumer の局所の記録に加えるだけとする。queue、node のリンク、ほかの共有状態には触れず、node の解放、再投入、別の queue 操作をしない。

操作の回数は次のとおり。`enqueue` は producer ごとに1回で、その中の `atomic_store_null` と `back.exchange` は各1回、`front.store` と先行 node への `atomic_store_next` はどちらか一方を1回行う。`back.exchange` とその後の公開（`front.store` または `atomic_store_next`）は別々の操作で、間にほかの参加者の操作が入りうる。`drain_and_reset` は合計2回で、1回の呼出しの中の `back.load`、`front.store(nullptr)`、`back.exchange(nullptr)` は各高々1回。繰り返すのは、`front.load` の待機ループと、`process_chain` が null の next で戻ったときの再走査だけである。

1回の `drain_and_reset` の中で、`front.load` が null を読んだ回数と `atomic_read_next` が null を返した回数の合計が4に達したら、その地点で実行を打ち切る。打ち切った実行は未完了の接頭辞として扱う。その `drain_and_reset` は戻っておらず、後続の呼出しも行われない。打切りは front の待機にもリンクの待機にも同じく適用する。null を観測した反復は共有状態を変えないので、状態を保つ辺として扱ってよい。

node は準備から検査の終わりまで生存する。`dequeue`、`can_dequeue`、3回目以降の `drain_and_reset`、2人目の consumer、同じ producer の2回目の `enqueue`、node の解放・再利用・再投入、fork は境界から除く。

## 参照モデルと外部契約

C++ atomics（ISO C++ の `std::atomic` と `memory_order` の意味）を参照する。設定は既定とし、`SNMALLOC_USE_SELF_VENDORED_STL` を定義せず（`stl::Atomic` は `std::atomic`、`stl::memory_order_*` は `std::memory_order_*`）、`SNMALLOC_CHECK_CLIENT` も定義しない（`mitigations` は `no_checks`）。各 atomic 操作の順序はソースの引数のとおりとし、引数を省いた操作は `AtomicCapPtr` の既定引数の `seq_cst` とする。

判定に使う規則は次のとおり。

- atomic オブジェクトごとに、初期値を先頭とする modification order がある。各 load は、同じオブジェクトへの書込みのどれか1つから読む。
- `exchange` は不可分で、自分の書込みの modification order 上の直前の値を読む。
- happens-before は、スレッド内の sequenced-before、スレッドの開始と join、同期の3つの推移閉包とする。同期は、順序が release・acq_rel・seq_cst の書込みを、順序が acquire・acq_rel・seq_cst の読取りが読んだときにだけ生じる（`exchange` の書込み側と読取り側を含む）。release 以上の書込みに `exchange` の書込みが続く列（release sequence）の途中を読んだ場合も、列の先頭の書込みと同期する。
- modification order は happens-before と矛盾しない。load は、自分に happens-before で先行する同じオブジェクトへの書込みより modification order で前にある書込みからは読めない。load が同じオブジェクトへの書込み W に happens-before で先行するとき、その load は modification order で W より前の書込みから読む。同じオブジェクトへの2つの load が happens-before で並ぶとき、後の load は、前の load が読んだ書込みより modification order で前の書込みからは読めない。
- seq_cst の操作は、happens-before と各 modification order に矛盾しない1つの全順序に並ぶ。
- sequenced-before と reads-from からなる循環を持つ実行は考えない。

判定は C++ のソース水準で行う。各スレッドの操作はソースの順に起き、コンパイラによる並べ替えは考えない。弱い挙動は上の規則からだけ生じる。特定のコンパイラの出力や特定の CPU の上で性質が成り立つことは、成立の根拠にしない。

別のメモリモデルで得た結果は次のように扱う。C++ atomics の公理的な定式化である RC11 での結果は、参照モデルでの結果として扱う。参照モデルが許す実行をすべて許すモデルで性質が成り立てば、参照モデルでも成り立つとする。参照モデルが許す実行の一部だけを許すモデル（逐次一貫性、x86-TSO など）で違反が見つかれば、参照モデルでも違反とする。逆向き（実行が少ないモデルでの成立、実行が多いモデルでの違反）は結論の根拠にしない。

参照モデルに意味論のない操作は次のように扱う。

- node の next：`next_object` と `atomic_next_object` の共用体は、1つの atomic なポインタの場所とする。既定構築は null の初期書込みに当たり、範囲内の参加者によるリンクへのアクセスは、すべて `atomic_next_object` を通る atomic 操作である。
- `encode_next`、`decode_next`、`capptr_rewild`、`address_cast`、`domesticate`（`freelist::HeadPtr::unsafe_from(p.unsafe_ptr())`）は、node の同一性と null を保つ値の変換とし、メモリには触れない。
- `Aal::pause` と `Aal::prefetch` はメモリモデル上の効果を持たない。`invariant` と `SNMALLOC_ASSERT` は性質の検査に含めない。

`drain_and_reset` を実行するのは consumer だけで、並行する `dequeue` や別の `drain_and_reset` はない。
