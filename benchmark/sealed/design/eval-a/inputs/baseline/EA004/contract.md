# EA004

固定元は [Masstree nodeversion32](https://github.com/kohler/masstree-beta/blob/11198427a1170654ca646dd20d96c8f349bca2bd/nodeversion.hh#L21-L154)、[find_unlocked](https://github.com/kohler/masstree-beta/blob/11198427a1170654ca646dd20d96c8f349bca2bd/masstree_get.hh#L23-L58) と [compiler fence](https://github.com/kohler/masstree-beta/blob/11198427a1170654ca646dd20d96c8f349bca2bd/compiler.hh#L75-L105)。C++ から C11 の leaf 1個に抽出し RC11 上で検査する。属性は EXTRACTED。

| 原コード | モデル |
|---|---|
| nodeversion::stable と dirty_mask | lookup_key が Acquire で32-bit version を読み、inserting/splitting bit を検査 |
| nodeversion::lock と mark_insert | CAS 成功 Acquire、失敗 Relaxed。locked state で INSERTING を立て Release fence を置く |
| leaf 更新・permutation | 固定キー、2候補 slot のどちらかを選ぶ単一の toy permutation。key/value 配列の更新を Relaxed で表す |
| unlock | 挿入分岐の version +8、lock/dirty をクリアし Release ストア |
| find_unlocked と has_changed | permutation で key/value を読み、Acquire fence 後に version を再読取。xor が lock bit 以下なら観測を受理 |

leaf、同じ1キー、固定長のスロットを共有し、更新は lock の所有者だけが行う。挿入版で version が split 境界へ到達しない有限長にとどめる。tree descent、split、long key、multi-layer node、GC、アロケーションを含めない。抽出の C11 atomics と fence から GNU C++／x86-TSO の compiler fence への対応は、実コンパイラと ISA を指定して別に確認する。

property は受理した point lookup の slot、キー、および値が検証した version に対応すること。writer 1／reader 2、各1操作、再試行4。上限に達した actor は BOUND_REACHED。有効な lookup を成功としてだけ数え、打切りは進行性の証拠にしない。観測のためにロックや追加 atomic を導入しない。
