# R01-b6eed67444b1 の独立参照判定

固定 ORC11 の配布射影では **範囲内に違反なし**。アクセス権を保持した reader を追い越して、回収に必要な epoch 6 へ進めない。 SC 対照では **範囲内に違反なし**。

## 入力と境界

| 入力 | SHA-256 |
| --- | --- |
| [contract.md](../../../../benchmark/public/restart-01/R01-b6eed67444b1/contract.md) | `cf6577cf2737b24d1a2c377059e18802c91d62216052ab1248ad912934f089be` |
| [model.md](../../../../benchmark/public/restart-01/R01-b6eed67444b1/model.md) | `28f5b768d54809cb115d015f44c0885d58cb2a85287a8f872dd02ec0b636f3d9` |
| [model.json](../../../../benchmark/public/restart-01/R01-b6eed67444b1/model.json) | `c8872ad1e9ff1e5f3327679f0d0b25791b5194be21cf4cd37f17c13dad361f3e` |
| [model.py](../../../../benchmark/public/restart-01/R01-b6eed67444b1/model.py) | `d2f59dc0e381e4e7f2a07b287d5be8490ed2ddd5676ce196f232927715d87759` |

対象 1、reader 1、切離し・退役・回収主体 1、reader と内部 guard を合わせた slot 最大 2。epoch は 3〜6、activate 確認は各 4 回、retire 1 回、回収呼出し最大 3 回。対象確認は Acquire load、切離しは同じ位置への Release store。正しく登録された対象のアクセス権を、activate 完了後かつ読取りが対象を選んだときに別個に観測する。保持中は access を返却せず、deactivate に必要な更新済み guard をまだ得ていない。delete の観測は、クライアント側のゴースト状態とは独立である。

## 固定定義

以下のファイルは同じ固定コミットに属する。起動済みメッセージの選択条件、read と release view、SC fence の結合、slot と退役の局所順序、クライアント前提を照合した。

| 定義 | SHA-256 |
| --- | --- |
| [ORC11 read, write と SC fence のステップ](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/orc11/thread.v) | `ef854db7c6ba3c8096f7a3c5fce1ff0c7089545e6edf33e289cc81a5ab4b1877` |
| [ORC11 thread view と読取り下限](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/orc11/tview.v) | `8fd41a784596dc9345917c3e357b4f55076a8a8f3c09320aa1086eb3d11f1002` |
| [Guard・退役・回収の固定コード](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/gpfsl-examples/smr/rcu/code.v) | `fec97ccefc61434472f7a67c0f07702a16306d294ee37ec66d8928c81bbc5067` |
| [Guard と退役のクライアント前提](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/gpfsl-examples/smr/rcu/base_spec.v) | `7de014ae515b96c6b29eff267f3071f656ce1ef4c9fcf4b49c44102e296a5e7c` |
| [slot bag の公開と slot の操作](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/gpfsl-examples/smr/code_slot_bag_onat.v) | `cf691b8d08b133eab90b965d12ec6a0f2ef92c1a8cbc8f0cb5622a2562c93df6` |
| [退役記録のリンクと取得](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/gpfsl-examples/smr/code_retired_list.v) | `2b6f80f9a707cce45b20c255b8c5e46825995049204313d49fadc6d91b86190b` |

## ORC11 の全経路を覆う論証

`try_advance` の 3 回は retire の後に同じ主体が実行する。退役時には epoch の唯一の書込み主体がまだ advance を実行していないため、退役 epoch は 3 である。delete には epoch 6 が必要で、3→4、4→5、5→6 がすべて必要になる。局所 current view の時刻は単調であり、各成功 CAS は直前の epoch を読む。

対象を選んだ reader の最終 activate 試行が epoch `e > 3` だったとする。その試行で slot に `e` を書く前に、初回 epoch load または直前の確認から `e` のメッセージを読んでいる。 `e` を書いた Release CAS は対象の切離しより後で、その release view は切離しの pointer 時刻を含む。Relaxed load はこの release view を acquire view に加える。 `slot_set` の後の `FenceSC` は acquire view と共有 SC view の結合を新しい current view にする。従って後続の対象確認で、切離しより古い初期 pointer メッセージを選べない。対象を選ぶ可能性が残るのは `e=3` の試行だけである。

対象を選んでアクセス権を保持する reader の最後の activate fence を `F`、4→5 を試行する退役側の fence を `G` とする。ORC11 の SC fence はその主体の acquire view を共有 SC view に結合し、結果を current view にも反映する。 `G` より前には同じ主体の epoch 4 の書込みと読取りがある。

- `G` が先なら、`F` が epoch 4 の時刻以上を取り込む。 `F` の後の確認は epoch 3 のメッセージを選べず、その試行は epoch 3 で完了しない。
- `F` が先なら、`G` が reader slot に書かれた epoch 3 の時刻以上を取り込む。reader slot は初期に登録済みで、退役側は自身が追加した内部 slot からこの reader slot へたどる。アクセス権を保持している間に reader の inactive は書けない。 `G` に後続する slot load は初期 inactive を選べず、active epoch 3 が現在の 4 と異なるため advance は失敗する。

従って対象のアクセス権を持つ区間に delete に必要な epoch 6 を作れない。activate の失敗試行があっても、最終の試行以前の view は単調で、上記の読取り下限を緩めない。アクセス権を取得しない経路、返却後の deactivate、4 試行上限、3 回未満の回収を含む全境界で、保持区間中の delete は成立しない。

## SC 対照の全経路を覆う論証

参加者内順序と配布の境界を維持し、atomic 読取りは逐次順の直前の書込みを採用する。対象を選ぶ読取りは切離しより前で、reader の activate はその読取りより前に epoch 3 で完了する。切離し・退役の後でのみ epoch が進む。アクセス権を保持している間は reader slot が 3 のままなので、4→5 の走査で有効な旧 epoch が観測され、advance に失敗する。回収に必要な epoch 6 に届かない。対象を選ばない、返却済み、または確認・回収上限で未完了の経路もこの条件を破らない。

## 確認方法

固定定義の `read_step`、`read_helper`、`write_Rw`、`sc_fence_tview` と各入力の順序・読取り候補を静的に照合した。Rocq の再実行および実行列の全探索は判定に用いていない。
