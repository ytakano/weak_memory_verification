# P0 メモリモデル確認セット

[実験計画 §6.3](../../../plan.md#63-メモリモデル確認セット) の12分類に対応する公開 litmus test。各試験は初期値0、固定された操作列、32-bit の共有 atomic 整数、親を含め最大5スレッドを使う。共有データの割付は1回で、MM12のみ非atomicのペイロードを読み書きする。MM90・MM91は探索境界を調べる独立の補助試験。

表の「観測」は到達性クエリであり、入力はこの観測が起きると assertion または明示的な abort に到達する。したがって、許容観測を問い合わせるテストでの assertion failure は期待値に一致する。公開分岐の対照 `-active` は、同じ条件でデータ1が見える場合に失敗する。これにより、主クエリが成立しなかった場合にも観測側の分岐自体が到達可能であることを確認できる。

| ID | CASE | 操作列と問い合わせる観測 | RC11 参照期待値と根拠 |
|---|---:|---|---|
| MM01 | 1 | 書き手は `x=1; y=1`。読者が `y=1, x=0`。すべてRelaxed | 許容。異なる位置にあたる2つの書き込みに対して同期を作らない |
| MM02 | 2 | 各スレッドが異なる変数に1を書き、相手の変数を読み、両方が0。すべてRelaxed | 許容。初期書き込みからの両readに対し同期がなく、`po ∪ rf` は非循環。SC順序では両方0は禁止 |
| MM03 | 3 | MM02の各スレッド内のload/storeを逆順にし、両方が1 | 禁止。各loadが相手のstoreから読むと `po ∪ rf` に循環が生じる |
| MM04 | 4 | 二つの独立した書き手が別々の変数に1を書く。読者2人が逆順に読み、両者とも先のloadは1、後のloadは0。すべてRelaxed | 許容。異なるアドレス間のRelaxed読みにSCの全順序制約を課さない |
| MM05 | 5 | MM01の `y` のstoreをRelease、loadをAcquireとして `y=1, x=0` | 禁止。Releaseを読むAcquireから `x` のstoreが読者の `x` のloadに happens-before し、coherenceが初期値の読取りを排除 |
| MM06 | 6 | MM05から、第三のスレッドが `y` をRelaxed強CASで1→2。読者が `y=2, x=0` | 禁止。強CASの成功がRelease storeを読むRMWで、Acquire読取りはrelease sequenceを経由して同期する |
| MM07 | 7 | MM01の二つのstoreの間にRelease fence、二つのloadの間にAcquire fenceを置き `y=1, x=0` | 禁止。Relaxedの `y` のstore/loadを介してfence間の同期が成立 |
| MM08A | 81 | MM02のすべてのアクセスをSeqCstとして両方0 | 禁止。各結果が要求するfrom-read辺とプログラム順序がSC制約で循環 |
| MM08B | 82 | MM02の各storeとloadの間にSeqCst fenceを置いて両方0 | 禁止。両SC fence間のSC制約が循環 |
| MM09 | 9 | `y` をReleaseで1に公開。読者の `y` の強CAS 1→2（成功Acquire、失敗Relaxed）が成功し、`x=0` | 禁止。成功RMWの読取り側がRelease storeと同期 |
| MM10 | 10 | `y` をReleaseで1に公開。読者の `y` の強CAS 2→3（成功AcqRel、失敗Acquire）が1を返して失敗し、`x=0` | 禁止。失敗側のAcquire読取りがRelease storeと同期 |
| MM11 | 11 | 競合のない初期値0に対するRelaxed弱CAS 0→1が、0を返して失敗 | 許容。弱CASのspurious failureを認める操作意味論をRC11に付加した期待値。強CASでは禁止 |
| MM12 | 12 | 書き手がplainなpayloadに1を書いた後Releaseで `y=1`。読者がAcquireで1を読んだときだけpayloadへアクセスし、0を読む | 禁止。plainなwrite/readは `hb` で順序付けられており、データ競合を起こさず1を読む |

RC11の根拠は[原論文](../../../references/preflight/rc11/paper.pdf)、[訂正](../../../references/preflight/rc11/corrigendum.html)、[同梱CAT](../../../references/preflight/dartagnan/rc11.cat)。Rustに対応付ける範囲は原子操作、fence、RMW、同じアクセス幅のrelease/acquireによる公開と、同期済みの単一plain payload。Rustライブラリ上のorderingとspurious failureは[同梱のatomic](../../../references/preflight/rust/atomic.html)と[Ordering](../../../references/preflight/rust/ordering.html)を参照する。

C入力は `atomic_int` の静的初期化とpthread create/joinを使う。Rust入力のLoom版では `AtomicU32`・`UnsafeCell`・スレッドをLoomで計装する。Miri-GenMC版ではRust標準atomic/UnsafeCellおよびLinux x86-64 pthread shimを使う。独立の共有領域に置くCの結果スロットやRustのworker返り値は担当スレッドが書き、親がjoin後に読む。観測値を記録するためのスレッド間同期は追加していない。MM04では両readを分岐に関係なく実行する。CASは同一アドレスの全幅操作で、成功値と失敗で得た現在値を区別する。ポインタはスレッド引数のABIと生存期間にのみ使う。

実行方法と観測は [P0 検証ツール受入記録](../../../environment/p0-tools/README.md) を参照。外部対象、未定義の再利用、寿命終了後のポインタ、CAS2、アセンブリ、進行性は適用範囲に含まれない。
