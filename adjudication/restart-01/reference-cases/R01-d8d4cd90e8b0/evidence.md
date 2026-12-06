# R01-d8d4cd90e8b0 の独立参照判定

参照モデルとハードウェア側の SC 対照はいずれも **違反あり**。writer version 1 を観測した reader がログを選び、コピーの初期値 0 を返す。

## 入力と境界

| 入力 | SHA-256 |
| --- | --- |
| [contract.md](../../../../benchmark/sealed/restart-01/R01-d8d4cd90e8b0/contract.md) | `b6e2a31f7ffca8575e6298ffe268ed043606b144d93760c371d00212100117a5` |
| [model.json](../../../../benchmark/sealed/restart-01/R01-d8d4cd90e8b0/model.json) | `b8e637fbbb5474cfcba511382ceac6b41420d9ead9d6485ad212db8c0139838f` |

元オブジェクト 1、ログslot 1、writer 1、reader 2。全主体の run counter は 0 から開始し、writer section は 1 回、reader は各 1 回、書込み集合は 1 件。元データと大域版は 0、局所 writer version は `MAX`、ログは空。回収・再利用は延期する。判定は、整列した 1 語の記号アクセス、入力の GNU C 発行順、TSO の FIFO・自己転送・locked 操作前の排出を用いる配布射影に適用する。対照では GNU C 発行順を保って store を即時可視化する。

## 違反履歴

`W0`、`W1`、`W3`〜`W6`、`W8a`〜`W8c` を発行し、`W7` を `W9` 後に遅らせる。 `W3` のヘッダーは `W4` の locked CAS の前に可視化され、`W4` は null からログslotへリンクを更新する。元データは `W5` で 0。 `W6` がコピーへ 0 を書き、`W8b` は writer version 0 を読んで `W8c` が局所版 1 を書く。 `W9` は自身の FIFO を排出して global writer version を 1 にする。この時点でヘッダー、リンク、コピー値 0、局所版 1 が可視、commit version は 0 である。

続いて片方の reader を `R0`〜`R6` まで進める。 `R1` は writer version 1、`R2` は commit version 0、`R3` はログへのリンク、`R4` は初期化済みヘッダーと局所版 1 を読む。局所版が `R1` の値以下のためログを選び、`R5` はその時点で可視化済みの値 0 を返す。 `R6` を発行し排出する。その後、writer は `W7` を発行できる。 `W10` を進めるには `W7` までのバッファを排出し、以降の書戻しには更新値 1 を使う。もう一方の reader はこの違反接頭辞では未開始である。

コンパイラ射影は `W6` と `W7` の同一場所の順序 `W6 < W7` を保存しつつ、`W7` を `W9` より後、`W10` より前に発行することを許す。 `W8c` やヘッダー・リンクの発行位置は固定したままである。発行後の store を即時可視化するハードウェア側 SC でも、この発行順と読取り結果が成立する。

## 確認方法

配布 `model.json` の発行規則、各位置の唯一の変更、読取り分岐と `R5` の観測点を上の有限履歴に対応させた。判定は静的に行った。
