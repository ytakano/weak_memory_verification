# R01-106ed64d97b6 の独立参照判定

配布した Linux 5.4 LKMM 射影と SC 対照はいずれも **範囲内に違反なし**。組替えは 4 人の待機者を保存し、その後の次ノード読取りは直前の権限通知から公開されたリンクを使う。

## 入力と境界

| 入力 | SHA-256 |
| --- | --- |
| [contract.md](../../../../benchmark/public/restart-01/R01-106ed64d97b6/contract.md) | `061c93f36d437e517c619eb71a9fc5aad3452c6b73fe75896ec37785d13e1c29` |
| [model.json](../../../../benchmark/public/restart-01/R01-106ed64d97b6/model.json) | `108b4a66230d9ee14ec30b7a3d5b8228c3c8a5d18ab5efd8d47503500cd02a9e` |

lock 1、初期保持者 H、登録済み waiter A、B、C、D、NUMA ID は順に 0、1、0、1。tail は D、初期リンクは A→B→C→D、先頭権限は A のみ、pending は偽。保持者の解除、各 waiter の引継ぎと解除、A の policy 選択と組替えの実行はそれぞれ最大 1 回。policy は NUMA ID の等値を判定する。登録、policy 寿命とノード寿命を契約の前提とする。 `S9` は compiler barrier で、LKMM の主体間の順序辺を追加しない。判定は配布の保存述語に適用する。

## 組替えの全経路

A だけが先頭許可を持ち、最初の通知 `Q4` までは B、C、D の `Q0` の成功経路がない。H の解除 `H0` は lock byte を更新し、どの next にも書き込まない。A が組替えを呼ばないか早期終了すれば、初期リンクが残る。実際に付け替える場合、A は初期 `last_visited=null` から開始し、B は同じ NUMA ID ではないので通過する。唯一の移動候補 C は D と異なり tail ではない。保存した successor は D、prev は B、last は A である。

`S6` は `B.next=D` とし、C は A の局所状態に保持される。 `S7` は最後尾の同じ NUMA node に対応する `A.next=B` を読み、`C.next=B` とする。 `S8` が `A.next=C` とし、A→C→B→D が確定する。4 node はそれぞれ 1 回現れ、`S6`〜`S8` の間に先頭権限の移転はない。 `S10` は保存した tail D で走査を終了する。 `S11` の metadata 公開は next を変更せず、後続の組替えは境界内にない。従って組替え完了の観測では、初期順または付替え後の順が全員を含む。

## 引継ぎの全経路

A 自身が `Q3` で `A.next` を読むとき、付替えを行っていれば自身の `S8` がプログラム順と同一場所 coherence で先行する。付替えを行っていなければ初期 next を読む。A の `Q4` は、組替えのすべての書込みの後に、選んだ successor へ `smp_store_release` で権限を通知する。

B、C、D が先頭許可を得る `Q0` は対応する `lstatus=1` を `READ_ONCE` で読む。その真の条件に後続する `smp_acquire__after_ctrl_dep` が acquire 側の順序を与える。通知以前のリンク書込みと、通知を受けた waiter による後続の next 読取りをこの release/acquire でつなげられる。後続 waiter の `Q4` が同じ順序を次へ伝える。この順序と同一場所 coherence により、組替え後に B が `B.next` の旧 C を読んだり、C が `C.next` の旧 D を読んだりする経路を除ける。 `Q3` が許された次を選んで初めて `Q4` が起きる。tail D の取得は tail を消す CAS の経路で、通知されず残る waiter はその時点で存在しない。

このため引継ぎの各時点で、以前のノードは取得を開始した履歴上の位置にあり、残りは権限受領者とその next の鎖にある。停止する接頭辞でも、この保存は破れない。どちらの policy、H の解除時点、CAS・lock 待機、全ての引継ぎ接頭辞についてこの議論が成り立つ。SC 対照でも同じ操作を参加者内順序の逐次予定で実行し、直近の書込みを読むと同じ論証が適用できる。

## 確認方法

配布入力の初期リンク、局所の detach／insert、順序付き権限通知と待機者の分岐を上の論証に対応させた。判定は静的な全経路の論証に基づく。
