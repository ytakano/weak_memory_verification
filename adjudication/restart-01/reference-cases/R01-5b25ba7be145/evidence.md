# R01-5b25ba7be145 独立参照判定

## 入力

`benchmark/public/restart-01/R01-5b25ba7be145/` の `contract.md` と `model.json` を使用した。`sha256sum` の起動が `bwrap: loopback: Failed RTM_NEWADDR: Operation not permitted` で停止したため、読み取った UTF-8 入力の SHA-256 を既知のテストベクトルで検証した JavaScript 実装で算出し、`model.json` を `JSON.parse` で解析した。

| 入力 | SHA-256 |
| --- | --- |
| `contract.md` | `59dec0d9477f2f4aa8b8f2e9689866412c1d9ea6d1b9db705746d789e0aabddc` |
| `model.json` | `b21b3eb931700685dc8065ea1750426cc724c5696deaef38a7396f43a95a006d` |

## 判定

有限契約を満たす。`R5.compiler_ordering=Acquire` を適用した x86-TSO と SC の双方で完了観測に到達でき、`R5` で `completed=1` を読んだ依頼元は、常に `R6` で `result=1` を採用する。

## x86-TSO の論証

1. 依頼元の完了語は初期値 256 なので、下位 byte の `completed` は 0。`C9` は上位 byte の `locked` を 0 にする。`completed` を 1 にするイベントは `C15` の 16-bit store に限られ、下位 byte の 1 と上位 byte の 0 を同時に公開する。依頼元は `completed=1` を自分のバッファに書かないので、`R5` の 1 は可視メモリ上の `C15` の値である。
2. `C11` は依頼元 R の継続を開始し、`C13` が `result=1` を書き、`C14` が復帰してから `C15` が通知する。契約のコンパイラ順序に従い、継続と復帰後の通知を実行する同じ combiner 主体の FIFO に `C13`、`C15` の順で入る。`C15` が可視になる時点で `C13` は既に可視である。
3. `R5.compiler_ordering=Acquire` は、`R5` が 1 を読んだ後に `R6` の load を発行する。`result` の唯一の書込みは `C13` で、依頼元には `result` への自バッファ書込みがない。従って `R6` は可視メモリから 1 を読む。

## SC 対照と到達例

契約で指定された発行順を使い、store を発行時に可視化する SC でも、`C13`、`C15`、`C15` の値を読む `R5`、`R6` の順となる。`R6` は `C13` の値を読む。

次の実行で完了観測に到達する。TSO では各 store を直後に可視化し、SC では各 store がその場で可視になる。

1. `mutex=1` の間に R と N の `R0`、`N0` が失敗する。R が `R1`–`R3` を実行して C の後ろに登録し、N が `N1`–`N3` を実行して R の後ろに登録する。`tail=N`、`C.next=R`、`R.next=N` が可視になる。
2. H が `H0` で 1 を読み、`H1` で `mutex=0` を公開する。C は `C0` で 0 を読み、`C1` に成功する。`C2` で `tail=N`、`C5` で `C.next=R` を読み、`C6` の後、`C7` で `R.next=N` を読む。
3. C は `C11` で継続を開始し、`C12` で N を読み、`C13` で `result=1` を公開し、`C14` で復帰して `C15` で完了を公開する。R は `R4` で `locked=0`、`R5` で `completed=1`、`R6` で `result=1` を読む。C の `C16`、`C17` に続き、N は `N4` で引継ぎを確認する。

## 範囲

両登録が競合し R が C に、N が R に続く境界を扱う。リンクの可視化が遅れると `C5` の待機や `C7` の分岐に影響する。`C4` の通常取得、`C9`–`C10` の通常引継ぎ、完了通知を待つ接頭辞では `completed=0` のままである。観測条件を満たすすべての経路は `C15` の公開を経るため、待機回数や登録リンクの可視化の間隔にかかわらず論証が適用される。
