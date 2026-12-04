# X13 の独立判定根拠

4 件の `snapshot.c` の assertion を、固定 RC11 の実行順序と小さい整数状態の手計算で検査した。参照モデルは Dat3M `0d5699085d91bca932d20e535e6f9aabb31732ed` の `cat/rc11.cat`。リポジトリ上の固定ファイルは `references/preflight/dartagnan/rc11.cat`、SHA-256 は `f28994c92b3a20969c2df9530042e6cfb35c9470750c40d0a0efa65bc30008c3`。入力ごとのパスと SHA-256 は `verdicts.json` に記録した。

EA122 は `CONSUMERS=2, POP_LIMIT=2, REUSE=1`。EA301 は consumer 数を 3、EA302 は各 consumer の pop 上限を 3、EA303 は再利用を 0 にする。各追加 snapshot の変更は 7 行目の該当定数だけで、`RETURN_POLLS=4`、`NODES=3`、`SPANS=2`、`ROUNDS=2` は全件で共通する。共有契約の基準例にある具体的な定数については、各 `case.json` と `snapshot.c` の一致する値を採用した。以下のソース行番号は 4 件で共通する。

## RC11 で用いる関係

- 固定 cat の `no-thin-air` より、有限実行には `po | rf` の位相順序がある。以下では、書込み `W` がある読取りの `rf` 元なら、この順序で `W` は先行する。位相順序の前後関係を `hb` として扱う箇所では、個別に同期を示す。
- `coherencermw` と `atomicity` により、RMW の読取りは同じ location の変更順序でその書込みの直前にある値を読む。共有契約の強 CAS は、比較値とこの読取り値が一致した場合に成功する。失敗時の値は 83 行目で捨てる。`head` の変更は初期化と成功 CAS に限られる。
- `coherence1` により、同じ location で書込み `W` が読取り `R` に `hb` 先行するなら、`R` が `W` より古い書込みを読むことはできない。その場合は `R fr W hb R` のサイクルになる。release を acquire が直接読む場合の `sw` を、`next` の公開、`returned` の返却、および `head` の成功 CAS からの読取りに適用する。
- スレッドの初期状態は `pthread_create` より前の初期化から来る。最終検査には `pthread_join` に成功した全スレッドのアクセスが `hb` 先行する。履歴は consumer ごとに書込み元が一つで、`tail`、`submissions`、`submission_count`、`cut` は producer だけが稼働中に触れる。検査側のこれらの読取りは join 後である。

## 公開と成功 CAS の順序

初期の dummy は node 0、span 0 と span 1 の手元の node はそれぞれ 1 と 2 である。`H0` を初期 head、`S1` と `S2` を head の変更順序における最初と次の成功 CAS とする。各構成の総試行数は `CONSUMERS × POP_LIMIT ≤ 6`。CAS が成功すると直前の head の version を 1 増やすため、成功した回数が version に一致し、タグは周回しない。成功した試行で 70 行目の Acquire load が読んだ head は、CAS の変更順序上の直前の head と同じ書込みに由来する。`EMPTY` と `FAILED` の試行では、資源、履歴、返却状態は変更されない。

1. **最初の公開。** 63 行目の最初の公開までは、位相順序における `next` の候補は初期の `NONE` と、62 行目で書く `NONE` に限られる。非 `NONE` を必要とする CAS 成功は、この公開に先行できない。従って最初の 58 行目の交換が読むのは span 0 の初期所有 node 1 である。producer は node 1 を初期化し、`next[0]=1` を release で公開する。その公開は serial 1 と payload 10 の書込みに `po` 後続する。
2. **最初の取得。** `S1` は node 0 を dummy とする `H0` と比較する。2 回目の公開に先行する `S1` は `next[0]=1` を読み、次の dummy が node 1 となる。2 回目の enqueue に入るには、その呼出し前の acquire poll が、先行する取得の履歴追加より後に行われた `returned=1` の release を読む必要がある。よって 2 回目の enqueue があれば、その前に少なくとも `S1` がある。また、2 回目の公開より前に `S1` に続く成功はない。次の成功では `next[1]` が非 `NONE` でなければならず、その直前までの書込み候補は初期化と最初の enqueue による `NONE` だけである。2 回目の enqueue 内で書くリセットも `NONE` である。従って 2 回目の enqueue を許した履歴と返却は `S1` の取得に由来する。2 回目がなければ、同じ `S1` の議論が全実行に及ぶ。
3. **最初の記録と所有権返却。** `S1` が読んだ公開は 73 行目の acquire と同期する。86–91 行目の読取りでは、公開に先行する `nodes[1].span=0`、span 0 の serial 1、payload 10 が初期値を排除する。2 回目の enqueue が始まる実行でも、その呼出しが読む返却の前に `S1` の読取りと履歴の追記がすべて済んでいる。2 回目に由来する書込みはこの読取りの `rf` 元になれない。88 行目は旧 dummy 0 を span 0 に割り当てる。
4. **2 回目の公開。** producer の acquire poll は `S1` の返却 release と同期する。再利用する場合、最初の交換、`S1` の span 0 への node 0 の割当て、2 回目の交換が `hb` で順に並ぶ。追加の消費による割当ては、2 回目の公開に依存する。従って交換は span 0 から node 0 を取り出せる。再利用しない場合、span 1 から初期所有 node 2 を取り出せる。どちらの場合も producer は取り出した node の `next` を `NONE` にし、serial 2、payload 13、選択した span ID を準備し、node 1 の `next` への release で公開する。
5. **2 回目の取得と最終 dummy。** `S2` は node 1 を dummy とする head と比較し、2 回目の release から取得したリンクを使う。acquire の後で読む span ID、serial、payload は、それぞれ 2 回目の公開で準備した値に定まる。同じ location の以前の値は coherence で排除され、producer の書込みはここで尽きる。88 行目は node 1 をその span に割り当てる。第 3 の成功 CAS の候補は、70 行目で `S2` の head を acquire で読んだ試行に限られる。その acquire より前に、`next` を `NONE` にした 2 回目の enqueue のリセットが、公開の release/acquire と `S2` の CAS の release/acquire を経由して `hb` 先行する。再利用ありでは node 0 への古いリンク `next[0]=1` は coherence が排除する。再利用なしでは node 2 の `next` に非 `NONE` の書込みがない。従って第 3 の成功 CAS の候補は空分岐に進む。

2 の順序の根拠は `po | rf` の位相順序における 2 回目の enqueue の直前までの状態である。それ以前に `S1` がなければ、この enqueue を許す `returned=1` の書込みが存在しない。`S1` の存在後に 2 回目の公開より早く `S2` を置くと、その acquire が `2 回目の公開 rf→ acquire po→ S2` の依存に反する。この順序付けで、2 回目の enqueue の引数と node を決める前に、最初の履歴と返却を確定できる。

各成功試行の `former_dummy` と `next` は上記の node ID であり、head のフィールドは成功 CAS の変更列に沿ってこれらの値に限られる。失敗・空試行も同じ head の書込み列と `next` の初期化・リセット・公開のみを読むので、到達する 72、77 行目の範囲検査は成立する。59、87 行目の検査はそれぞれ交換が返した初期所有 node または返却 node と、取得した公開上の span ID から成立する。各 consumer が記録する件数はその pop 上限以下である。

## 終了時の確認

join 後の読取りには、初期化と各スレッドが終えた書込みが先行する。`head` は成功 CAS の変更順序で最後の値を読む。`nodes[*].next`、`nodes[*].span`、serial と payload は producer の順序通りの最終値が可視である。`spans[*].node` の書込みは、公開、取得、必要時の返却、再投入、次の取得を経て同じ span の上で `hb` 順に並ぶ。各 location の先行する書込みと coherence から、検査側はその最終値を読む。

以下の行がすべての完了実行を覆う。キューは dummy を含む node の列、`—` は `NONE` である。履歴とキュー欄の serial は、それぞれ履歴に記録された取得と dummy より後ろに残った公開を指す。

| 公開回数 | 成功回数 | 再利用 | キュー | span 0 の node | span 1 の node | 履歴の serial | キューの serial |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 0 | 両方 | 0, 1 | — | 2 | — | 1 |
| 1 | 1 | 両方 | 1 | 0 | 2 | 1 | — |
| 2 | 1 | あり | 1, 0 | — | 2 | 1 | 2 |
| 2 | 2 | あり | 0 | 1 | 2 | 1, 2 | — |
| 2 | 1 | なし | 1, 2 | 0 | — | 1 | 2 |
| 2 | 2 | なし | 2 | 0 | 1 | 1, 2 | — |

すべての行で最後の node は `tail`、その `next` は `NONE`。キューと span の手元の node は重複なく 0、1、2 をちょうど一つずつ含む。キューの各非 dummy node の span は対応する公開の span である。履歴の serial 1 は span 0 と payload 10、serial 2 は `REUSE` が 1 のとき span 0、0 のとき span 1 と payload 13 を持つ。キューに残った serial についても、同じ対応が join 後の読取りで成立する。従って 126–128 行目と 143–175 行目の assertion は全行で成立する。

110–120 行目の pop ループは成功回数にかかわらず設定された回数で止まる。`case.json` の診断説明には retry exhaustion も挙がっているが、実際に `BOUND_REACHED` を出力するのは 99–105 行目の 4 回の返却 poll が尽きた場合だけで、出力は 202 行目の資源検査の後に行われる。この証明は、poll が尽きた場合も、pop 上限に達してキューに残存項目がある場合も含む。待機終了はこの property の範囲外である。

手計算の対象は `snapshot.c` の有限 RC11 実行と共有契約の強 CAS である。全 4 件のラベルは `SATISFIES_IN_SCOPE`。`plan.md` §7.1 の SC 対照を要する `VIOLATION` は該当しない。
