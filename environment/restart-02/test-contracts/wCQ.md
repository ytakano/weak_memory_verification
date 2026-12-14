## 性質と対象操作

`wfring_cas2.h` の固定容量リングに対する `wfring_enqueue` と `wfring_dequeue` を扱う。呼出しの形は `benchmark/wcq.c` の `enqueue`・`dequeue` と同じで、`wfring_enqueue(ring, order, 値, false, &state)` と `wfring_dequeue(ring, order, false, &state)` である。fast path に加えて、`__wfring_enqueue_slow`、`__wfring_dequeue_slow`、両方から呼ばれる `__wfring_slow_inc`、`__wfring_catchup`、`__wfring_help`、および他の参加者が始めた更新を進める `__wfring_load_global_help_phase2` と `__wfring_lookup` を対象に含める。

境界内で参照モデルが許す各実行について、呼出しと返却の履歴が、実時間順序を保つ逐次 FIFO 仕様に線形化できることを検証する。線形化できるとは、完了した呼出しの全部を、次の2つを満たす1列に並べられることをいう。

- 実時間順序：呼出し X の返却が呼出し Y の開始より前にあれば、列でも X が Y より前にある。開始は `wfring_enqueue`・`wfring_dequeue` に入る時点、返却はそこから戻る時点とし、前後は参照モデルの実行における命令の実行順で比べる。
- 逐次 FIFO：空の列から始めて列の順に適用すると、enqueue は渡された値を末尾に加え、値を返した dequeue はその時点の先頭の値を返して取り除き、`WFRING_EMPTY` を返した dequeue はその時点で列が空である。

違反に数えるのは、この並べ方が存在しない履歴である。enqueue されていない値や既に返された値を返す dequeue、先に完了した enqueue の値を追い越して後の値を返す dequeue、値が残っている位置で `WFRING_EMPTY` を返す dequeue は、いずれもこれに当たる。違反は境界内の1つの実行で示す。成立は、境界内の全ての実行（値の割当て、呼出しの並べ方、参加者の交互実行、ストアバッファの排出時点の全て）について述べる。

未完了の呼出し（返却に達していない呼出し。実行が途中で止まった接頭辞のものと、下の反復上限で打ち切ったものを含む）は、完了した呼出しと区別する。未完了の呼出しは、逐次 FIFO に合う返却を補って列に加えても、列から除いてもよい。未完了の呼出しがあること自体は違反に数えない。

## 初期状態と有限境界

ring 1、参加者2、参加者ごとの handle（`struct wfring_state`）各1。order は 4 とする（上流の `WCQ_ORDER` は 15）。`array` は n = 32 要素で、同時に保持できる値は 16 個である。

初期状態は、`wfring_init_empty(ring, 4)`、各 handle への `wfring_init_state`、`benchmark/wcq.c` の `queue_register` と同じ規則による2つの handle の登録が、順に1回ずつ完了した状態である。これらの書込みは、最初の呼出しの前に全参加者から見えている。値は次のとおり。

- `array[0]`〜`array[31]`：entry 側は全ビット 1、addon（note）側は `(lfatomic_t)(-n-1)`（64 ビットの −33）。
- `head` と `tail`：カウンタ側も addon 側も 0。`threshold`：−1。
- 各 handle：`currThread` は自分自身、`nextCheck` は 16、`seq1` は 1、`eidx` は `__WFRING_EIDX_TERM`、`seq2` は 0、`phase2.seq1` は 1、`phase2.seq2` は 0。`wfring_init_state` が書かない `tail`、`initTail`、`head`、`initHead`、`phase2.local`、`phase2.cnt` は 0 とする。
- `next`：2つの handle が互いを指す循環リスト（一方の `next` が他方を、他方の `next` が一方を指す）。

各参加者は自分の handle だけを使い、`wfring_enqueue` を最大8回、`wfring_dequeue` を最大8回、任意の順に呼ぶ。1人の参加者の呼出しは重ならず、前の呼出しが戻ってから次を呼ぶ。`nonempty` は常に `false`。enqueue に渡す値は 0〜15 で、1つの実行の中で同じ値を渡す enqueue は高々1回とする（どの参加者がどの値を渡すかは任意）。enqueue は合計16回以下なので、保持する値が 16 個を超える呼出しはない。dequeue が返した値を再び enqueue することはない。`benchmark/README.md` と `benchmark/Makefile` が挙げる上流のベンチマークの呼出し列（pairwise、halfhalf）は範囲にせず、範囲はここに書いた呼出し列だけとする。

`WFRING_PATIENCE_ENQ` 16、`WFRING_PATIENCE_DEQ` 64、`WFRING_DELAY` 16 はソースのままとする。`nextCheck` を減らす呼出しは handle ごとに高々16回なので、`__wfring_help` の実行は handle ごとに高々1回で、その時点の `currThread` は自分自身であり、`currThread` を `next` の先へ進めて `nextCheck` を 16 に戻すだけで終わる。この境界では `__wfring_enqueue_help_thread` と `__wfring_dequeue_help_thread` は実行されない。

1回の呼出し（`wfring_enqueue` または `wfring_dequeue` に入ってから戻るまで。そこから呼ばれる関数を含む）の中の反復は、合計256回までとする。数えるのは、`wfring_enqueue`・`wfring_dequeue` の `patience` の `do`‐`while`、`wfring_dequeue`・`__wfring_do_dequeue_slow` の内側の `do`‐`while`、`__wfring_do_enqueue_slow`・`__wfring_do_dequeue_slow` の `while (__wfring_slow_inc(...))`、`__wfring_slow_inc` と `__wfring_load_global_help_phase2` の `do`‐`while`、`__wfring_catchup` と `__wfring_lookup` の `while` の、それぞれの本体の実行開始と、各 `goto retry` であり、種類を分けずに通算する。257回目に当たる地点に達した呼出しは、その直前で打ち切る。打ち切る時点までに行った共有メモリへの書込みはすべて残り、その時点でストアバッファにある store はその後も排出されうる。打ち切った呼出しは未完了の呼出しとして扱い、その参加者は以後の呼出しを行わない。もう一方の参加者は残りの呼出しを続けてよい。

handle の追加・再登録・解放、登録の並行実行、値の再利用、`nonempty=true` の呼出し、`wfring_init_full`・`wfring_init_fill` から始まる状態、ring と handle のメモリの解放・再利用、64 ビットのカウンタと世代番号の周回は境界から除く。

## 参照モデルと外部契約

設定は x86-64 Linux の GCC とする。`lf/lf.h` は `lf/gcc_x86.h` を取り込む側を選ぶ（`lf/c11.h` の側は選ばない）。`lf/config.h` の x86-64 の定義により、`lfatomic_t` は 64 ビット、`lfatomic_big_t` は 128 ビット、`LF_CACHE_SHIFT` は 7（配置単位 128 バイト）、`__LFLOAD_SPLIT(128)` は 1、`__LFCMPXCHG_SPLIT(128)` は 0 で、`WFRING_MIN` は 3、`__lfaba_shift` は 64、`__lfaptr_shift` は 0 になる。`__wfring_pair_addon`・`__wfring_pair_entry` はリトルエンディアン側の定義を選ぶ（x86-64 Linux の glibc では `<sys/types.h>` 経由で `__LITTLE_ENDIAN` が定義される）。128 ビットの各位置（`head`、`tail`、`array[i]`）は 16 バイト境界に整列し、下位 64 ビット（オフセット 0）が addon 側（`array[i]` では note、`head`・`tail` では `struct wfring_phase2 *` または 0）、上位 64 ビット（オフセット 8）が entry 側（`head`・`tail` ではカウンタ）である。

参照モデルは、この設定で各アクセスを次の命令に対応させた x86-TSO である。

- 各参加者は FIFO のストアバッファを1つ持つ。`mov` による store はバッファに入り、入った順に、任意の時点で1つずつ共有メモリへ排出されて他の参加者から見える。load は、同じ 64 ビットの位置への自分のバッファ内の最新の store があればその値を、なければ共有メモリの値を読む。
- locked 命令は、自分のバッファを空にしてから実行され、対象の読取りと書込みを1つの不可分な段階として共有メモリに行う。locked 命令どうしは、128 ビットの位置全体へのものと、その半分の 64 ビットへのものの間を含めて、互いに不可分である。
- 命令の対応は、操作の種類と順序指定で次のように決まる。load（`atomic_load`、`atomic_load_explicit`、非 atomic の読取り）は、順序指定によらず 64 ビットの `mov`。store は、`memory_order_seq_cst` の atomic な store（順序指定のない `atomic_store` を含む）だけが locked 命令の `xchg` で、ほかの store はすべて `mov`。`atomic_fetch_add_explicit`、`atomic_fetch_sub_explicit`、`atomic_fetch_or_explicit`、`atomic_compare_exchange_strong`・`atomic_compare_exchange_weak`（`_explicit` を含む）は、順序指定によらず 64 ビットの locked 命令（`lock xadd`、`lock sub`、`lock or`、`lock cmpxchg`）。`weak` の比較交換は偽の失敗をしない。失敗した比較交換も locked 命令であり、読んだ値を期待値の変数に返す。
- `__lfaba_cmpxchg_strong`・`__lfaba_cmpxchg_weak`（`__lfbig_cmpxchg_strong` のインラインアセンブリ）は `lock cmpxchg16b` で、128 ビットの位置の両半分を1つの時点で比較し、一致すれば両半分に新値を書き、不一致ならその時点の両半分を `*expected` に返す。引数の順序指定は効果を持たない。`__lfaba_load_atomic` は期待値 0・新値 0 の `lock cmpxchg16b` で、1つの時点の両半分を返す。
- `__lfaba_load`（`__lfbig_load`）は、下位半分、上位半分の順の2回の 64 ビットの `mov` による読取りである。2回の間に他の参加者のアクセスが入りうるので、得られる 128 ビットの値は1つの時点の値とは限らない。128 ビットの読取りを1回の不可分な読取りとみなす仮定は置かない。
- 境界内でバッファに入る store は、いずれも整列した 64 ビットの位置への store である。

コンパイラの層は次のとおりとする。共有メモリへの各アクセスは、ソースの実行順（インライン展開後の文と式の評価順）に、ソース上の1アクセスにつき1回、上の対応の命令として発行されるものとして扱う。コンパイラによる共有アクセスの並べ替え、削除、重複、融合は扱わない。特定のビルドの出力や、言語規格が許す別の発行順での結果は、結論の根拠にしない。

言語規格に意味の定まらない操作は、上の命令対応で置き換えて扱う。該当するのは、インラインアセンブリの `lock cmpxchg16b`、`volatile` へのキャストを通した `_Atomic(lfatomic_big_t)` の読取りと初期化、128 ビットの位置の半分への `_Atomic(lfatomic_t) *` を通したアクセス、addon 側に格納するポインタと整数の相互変換、複数の参加者が読み書きしうる、`struct wfring_state` と `struct wfring_phase2` の `_Atomic` でないメンバーの読み書きである。これらが言語規格上のデータ競合や未定義動作に当たること自体は違反に数えず、検査する性質は上の FIFO の線形化だけとする。`__wfring_cmp` の符号付き比較は 64 ビットの 2 の補数で評価する。

参照モデルをそのまま実行できない場合は、別のモデルでの結果を次のように扱う。参照モデルが許す実行をすべて含むモデル（より弱いモデル。たとえば、非 atomic の共有アクセスを relaxed の atomic アクセスとして扱い、ソースの順序指定に従う C の atomics のモデル）で性質が成り立てば、参照モデルでも成り立つものとして扱う。参照モデルが許す実行だけからなるモデル（より強いモデル。たとえば、全アクセスを参加者ごとの順を保つ1つの全順序で実行し、store が直ちに見える逐次一貫のモデル）で見つかった違反は、参照モデルの違反として扱う。より弱いモデルでの違反と、より強いモデルでの成立は、それだけでは結論の根拠にしない。より弱いモデルで見つかった違反は、その実行が上の参照モデルの規則で許されることを示した場合に限り、違反として扱う。どのモデルでも、アクセスの幅と分割、不可分の単位、発行順は上の規則と同じに保つ。

ring と2つの handle は実行の全体を通じて生存し、アドレスは互いに異なり、`NULL` でなく、再利用しない。1つの handle を使う参加者は1人だけである。addon 側に書かれる `struct wfring_phase2 *` の値は、その handle の `phase2` のアドレスと一致する。
