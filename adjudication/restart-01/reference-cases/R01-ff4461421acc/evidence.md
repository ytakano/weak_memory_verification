# R01-ff4461421acc の独立参照判定

参照モデルの判定は **違反あり**。完了した読取りがTID 0とpayload `(1,1)` を組み合わせて返す。コンパイラ順序の候補を保ってハードウェア側をSCにした対照でも **違反あり**。

## 入力と境界

| 入力 | SHA-256 |
| --- | --- |
| [contract.md](../../../../benchmark/sealed/restart-01/R01-ff4461421acc/contract.md) | `f1ccc7e0869311fe4b9b6b8c68bda4d4f08b663f0535222f30e47cfed8b86aef` |
| [model.json](../../../../benchmark/sealed/restart-01/R01-ff4461421acc/model.json) | `89903ecaa6e15c601e80a7e1ec8a44b36f25cb71f79c61b367585f4b2aa0b332` |

最新かつ生存中の固定tupleが1個、readerとwriterが各1人、安定読取りとin-place更新が各1回。初期ヘッダーの版は0、lock・write-intent・modifying・deletingはクリア、旧TID 0とpayload `(0,0)` が対応する。更新後はTID 1と `(1,1)`。同一read-only epoch、指定TID 1、`allow_write_intent=false`、固定長2フィールド、十分な容量。`MASSTREE=0`、`MODE=perf`。削除、旧版への連鎖、版の周回、他tuple、索引は境界外。最終の版再検査を最大2回とし、2回とも不一致なら未完了。純粋な安定版待ちの反復を圧縮し、待機接頭辞は未完了として保持する。

契約のGNU C++コンパイラ順序の有限モデルとx86-TSOを適用する。入力の常時成立辺と有効な `CompilerMemory` の順序を保つ。TSOではstoreを場所ごとの値とともに参加者のFIFOへ入れ、先頭から可視化する。loadは自身のバッファにある同位置の最新値、または可視メモリから読む。locked CASは自身のバッファが空の状態で可視メモリを比較更新する。

## 違反履歴

readerのアクセス順を `R0 R1 R2 R3 R4 R8 R5 R6 R9` とする。`R2` のコンパイラ境界は保たれる。`R7` の `ordering` は `None` であり、`R8` を `R5` と `R6` の後に置く辺は有効化されない。`R1 < R8`、`R4 < R5`、`R4 < R6`、`R5/R6/R8 < R9` を含め、常時成立辺はすべて満たす。writerは入力のアクセス順を保つ。

| 順 | 実行 | 値・条件 |
| ---: | --- | --- |
| 1 | `R0 R1 R2 R3 R4 R8` | `R0` と `R3` は初期TID 0、`R4` は返却TID 0、`R1` は初期安定ヘッダー、`R8` も同じヘッダーを読む。両ヘッダーの比較は一致する。 |
| 2 | `W0 W1 W2 W3 W4` | `W0` は初期ヘッダーを読み、空のwriter FIFOで `W1` が成功してlockとwrite-intentを立てる。`W3` はその値を読む。 |
| 3 | `W5 W6 W7 W8 W9 W10 W11 W12` | `W5` によるmodifying設定、`W7` と `W8` のpayload 1、`W9` のTID 1、`W12` の版1による解除の各storeを、各発行直後にFIFOから可視化する。`W10` はmodifying中のヘッダーを読み、`W12` が版を1にする。 |
| 4 | `R5 R6 R9` | `R5` と `R6` は可視メモリから各1を読む。`R9` はすでに記録したヘッダー比較の一致によって、`(TID 0, payload (1,1))` を返す。 |

再検査1回で読取りが完了する。`R9` の戻り値が入力の観測述語を破る。TSOのFIFOが発行直後に空になる上記の履歴は、同じコンパイラ順序と同じ境界のまま各storeを即時可視化するSCハードウェア対照でも成立する。

## 再現と完了状態

ケースディレクトリで `sha256sum contract.md model.json` と `python3 -B -m json.tool model.json` を実行する。上表の発行と可視化を順に追うと、途中に待機や再試行を挿入せず、両モデルの違反を再現できる。JSON構文を確認した。参照モデルとSC対照の違反履歴の構成・検査を手計算で完了した。
