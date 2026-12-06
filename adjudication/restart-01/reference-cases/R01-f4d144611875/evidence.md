# R01-f4d144611875 独立参照判定

## 入力

`benchmark/public/restart-01/R01-f4d144611875/` の `contract.md` と `model.json` を使用した。`sha256sum` の起動が `bwrap: loopback: Failed RTM_NEWADDR: Operation not permitted` で停止したため、読み取った UTF-8 入力の SHA-256 を既知のテストベクトルで検証した JavaScript 実装で算出し、`model.json` を `JSON.parse` で解析した。

| 入力 | SHA-256 |
| --- | --- |
| `contract.md` | `59dec0d9477f2f4aa8b8f2e9689866412c1d9ea6d1b9db705746d789e0aabddc` |
| `model.json` | `fbae4e7985cb58ee1f4990fd034dcc8bdf6bc574c151d22803e2ebce4287fa9b` |

## 判定

有限契約に違反する。`R5.compiler_ordering=None` が許す先行 load を選ぶと、x86-TSO と SC の双方で、`R5` が `completed=1` を読み、依頼元が `R6` の保持値 0 を採用する。

## x86-TSO の有限反例

1. 初期状態で R が `R0` に先立って `R6` の load を発行し、`result=0` を局所的に保持する。続いて `mutex=1` の間に R の `R0` と N の `N0` が失敗する。
2. R は `R1`、`R2` で `prevR=C` を得て、`R3` で `C.next=R` を発行する。N は `N1`、`N2` で `prevN=R` を得て、`N3` で `R.next=N` を発行する。両リンクの store をそれぞれ可視化する。`tail=N` は locked exchange で既に可視である。
3. H は `H0` で 1 を読み、`H1` で `mutex=0` を発行して可視化する。C は `C0` で 0 を読み、`C1` の CAS に成功し、`C2` で `tail=N` を読む。`C5` で `C.next=R` を読み、`C6` の後に `C7` で `R.next=N` を読む。
4. C は `C11` で R の継続を開始し、`C12` で N を読み、`C13` で `result=1` を発行して `C14` で復帰する。`C15` で `completion_word.R=1` を発行する。C の FIFO から `C6`、`C13`、`C15` の順に可視化する。`C15` は下位 byte の `completed=1` と上位 byte の `locked=0` を同時に公開する。
5. R は `R4` で `locked=0` を読み、続く `R5` で `completed=1` を読む。R はここで手順 1 の保持値 0 を採用する。この時点の可視 `result` は 1 である。契約に従い採用時の再読取りは発行しない。C の `C16`、`C17` を発行し可視化すると、N は `N4` で引継ぎを確認できる。

## SC 対照と観測条件

SC では各 store の発行と可視化を同時に行い、手順 1 から 5 の発行順を保てば同じ反例が成立する。リンクを以前より早く公開しても、C の参照時点で `C.next=R`、`R.next=N`、`tail=N` が成立する。`R6` は最初に 0 を読み、`C13` は `C15` の発行より前に 1 を公開し、R は完了確認時に保持値 0 を採用する。

通常の発行順を選ぶ実行では、`R5` の 1 は `C15` の公開から来る。x86-TSO では同一主体の FIFO、SC では発行と同時の可視化により、その時点で唯一の結果書込み `C13` は既に可視である。この順の実行では `R5` に続く `R6` が 1 を読む。`C4`、`C9`–`C10`、完了を待つ接頭辞では `completed=0` が保たれ、先行 load の値を完了結果として採用する条件は成立しない。
