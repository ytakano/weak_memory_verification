# RCU の読取り区間と退役マーカーの順序

一つの原子位置 `L` を `N` で初期化し、公開者は `S`（`N ≠ S`）を Release store する。この書込みを `W` とする。公開者は続けて `call_rcu()` を呼び出す（`Q`）。対応する grace period を `G`、対応する callback の開始を `B`、その callback 内で直接記録する退役マーカーを `M` とする。取得者の一区間を `C`、その開始と終了を `c₀, c₁` とする。`C` 内の Acquire load が `N` を読んだ場合だけ、同じ区間内で局所観測 `O` を記録する。`L` への書込みは初期化と `W` の二つで、対象はこのモデルのイベント順序である。

## 公開仕様から置ける順序

- `C` は `Q` と同じ種類の RCU 区間であり、`rcu_read_lock()` と対応する `rcu_read_unlock()` が load と `O` を囲む。既存の区間は callback の開始までに終了する。`Q` より後に始まった区間は callback と並行できる。マーカーを対応する callback 内で直接記録するので、`G` の完了、`B`、`M` の順に進む。登録呼出しの復帰はこの完了点に使わない。 [Linux v6.8 `call_rcu()`](https://docs.kernel.org/6.8/core-api/kernel-api.html#c.call_rcu) [Linux v6.8 RCU の非同期 API](https://docs.kernel.org/6.8/RCU/whatisRCU.html#what-if-my-updating-thread-cannot-block)
- 複数 CPU のシステムでは、既存区間の終了から `B` までに reader 側の full memory barrier があり、`B` を越えて続く区間には `Q` の後かつその区間の開始前の memory barrier がある。`Q` を CPU A、`B` を CPU B が実行するとき、両 CPU が `Q` と `B` の間で full memory barrier を実行する。A と B が同一 CPU である場合も、この複数 CPU システムでの保証は適用される。公開仕様はこれらのバリアの時期を示す。`W` が reader にどの順序で見えるかには、次の伝播保証を使う。 [Linux v6.8 `call_rcu()`](https://docs.kernel.org/6.8/core-api/kernel-api.html#c.call_rcu)
- `W` は `Q` の前に順序付けられ、さらに対応する `G` の開始側へ LKMM の伝播条件に使える形で順序付けられるとする。Linux v6.8 の TREE_RCU の公開説明は、登録前のアクセスが対応する grace period の開始に先行する順序と、完了した grace period から callback を呼び出す CPU への順序を説明している。`Q` は登録点、`G` は対応する期間、`B` は callback の開始点である。退役マーカーを第三の CPU に委ねる場合は、その処理への引継ぎにも順序保証が必要になる。 [Linux v6.8 TREE_RCU の Callback Registry](https://docs.kernel.org/6.8/RCU/Design/Memory-Ordering/Tree-RCU-Memory-Ordering.html#callback-registry) [同 Callback Invocation](https://docs.kernel.org/6.8/RCU/Design/Memory-Ordering/Tree-RCU-Memory-Ordering.html#callback-invocation)

## 非重複の導出

LKMM の Grace-Period Guarantee を、対応する `G` と `C` に適用する。ここで使う二つの場合は、`C` が `G` の完了より先に終了する場合と、`G` の開始前に更新側で有効な書込みが `c₀` までに reader 側へ伝播する場合である。公開説明の各場合には、時点の関係と伝播の両方が含まれる。`L` を同一位置の整合した marked access として扱えば、`W` が reader に伝播した後の load は、`W` より古い初期書込みから値を取れない。 [Linux v6.8 LKMM 公開説明の RCU 節](https://github.com/torvalds/linux/blob/v6.8/tools/memory-model/Documentation/explanation.txt#L1513-L1541) [Linux v6.8 RCU の Memory-Barrier Guarantees](https://docs.kernel.org/6.8/RCU/Design/Requirements/Requirements.html#memory-barrier-guarantees)

従って、`C` が `G` の完了までに終了しないと仮定すると、伝播の場合が成立する。`W` は `G` の開始前に順序付けられているので `C` の load は `S` を返し、`O` は発生しない。逆に `O` があれば、`O`、`c₁`、`G` の完了、`B`、`M` の順となり、`M` は `N` を観測した区間と重ならない。

| reader の場合 | 証明に使う事実 |
| --- | --- |
| `Q` より前から存在 | 公開 API が `c₁` を `B` より先に置く。`N` を読んだ場合も `O` は区間内にある。 |
| `Q` より後に開始し、`G` 完了前に終了 | `N` を読んだ場合も非重複が成立する。登録後に区間が始まったという事実だけから読取り値は決まらない。 |
| `G` 完了を越えて続く、またはその後に開始 | 伝播の条件により load は `S` を読む。`C` が `B` や `M` をまたぐ場合でも `O` は発生しない。 |

## モデル対応の境界

LKMM 公開説明が `rcu-gp` として直接扱うイベントは `synchronize_rcu()` である。上の `call_rcu()` への適用は、登録前の `W` が対応する `G` の開始側へ順序付けられ、その完了側から `B` へ順序が引き継がれるという公開 RCU の対応に依存する。任意の抽象的な grace-period call が既存区間の終了だけを待つという定義であれば、新規区間に対する `W` の伝播は別途仮定する必要がある。Release/Acquire の指定だけでは、Acquire load が初期値を読んだ実行に `W` との同期は作られない。 [Linux v6.8 LKMM の `rcu-gp`](https://github.com/torvalds/linux/blob/v6.8/tools/memory-model/Documentation/explanation.txt#L1583-L1612) [Linux v6.8 TREE_RCU の Callback Registry](https://docs.kernel.org/6.8/RCU/Design/Memory-Ordering/Tree-RCU-Memory-Ordering.html#callback-registry)

抽象 Release/Acquire は、共有位置 `L` が LKMM の `smp_store_release()` / `smp_load_acquire()` に相当する場合として扱った。LKMM は `rcu_assign_pointer()` を Release store として扱い、`rcu_dereference()` を `READ_ONCE()` として扱う。抽象操作を別の言語モデルに置く場合は、そのモデルと RCU の順序の対応が必要になる。ここでの `O` は区間に属する論理的な記録であり、別の CPU が記録を読み出す時点や、計測系に記録が届く時点の順序には追加の観測規約が必要になる。 [Linux v6.8 LKMM の marked access の説明](https://github.com/torvalds/linux/blob/v6.8/tools/memory-model/Documentation/explanation.txt#L2703-L2731)
