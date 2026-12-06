# 固定容量キューのFIFO

完了履歴が実時間順序を守る逐次FIFO仕様へ線形化できることを確認する。dequeueは先頭を取り出し、`WFRING_EMPTY` は対応する逐次位置で空の場合に限る。未完了の呼出しは完了履歴と区別する。

## 初期状態と境界

- 初期空のring 1、order 4、物理32 entry、同時に滞留する値の上限16。参加者2、登録済みhandle各1。異なる値として0〜15を用いる。
- 各参加者は最大8 enqueueと8 dequeue。各API内のslot試行と補助の再試行は合計256回までとし、上限では未完了接頭辞とする。 `nonempty=false`、delay 16、enqueue patience 16、dequeue patience 64。
- C atomicsとGCC/x86-64の機械契約を参照する。アドレスの配置単位は128バイト。128ビットCASと同じ位置への64ビット部分操作を区別し、handleの再登録と値IDの再利用は扱わない。

## 入力の読込み

`model.json` と[モデル規則](model.md)を固定上流ソースに適用する。手元に固定ソースを用意し、`python3 -B smoke.py /path/to/lfqueue` を実行すると、ハッシュを照合し、GCC/x86-64で通常のFIFO履歴を確認する。必要なファイルと確認方法はモデル規則に記す。
