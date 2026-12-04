# 公開 litmus の有限 RC11 oracle

[公開セット](../../benchmark/public/memory-model/README.md)の基本13件、公開分岐の到達確認7件、MM11 の強 CAS 対照1件を検査する。訂正済み RC11 は実行グラフを全列挙し、SC 対照は同じ操作列を逐次実行して比較する。外部の検証器を使わず、公開結果を下記の手計算と照合した。正解記録には入力の SHA-256、実効境界、探索の完了状態、反例と再生結果がある。 [public-results.json](public-results.json)

## 再現

リポジトリのルートで実行する。Python 3.12.3 で確認した。Python 標準ライブラリを使う。

```sh
python3 -B adjudication/oracle/public.py --audit
python3 -B adjudication/oracle/public.py | cmp adjudication/oracle/public-results.json -
```

`--audit` は21件の結果を再計算し、RC11 と SC で得た反例を再生する。追加で公開モデルの禁止グラフ9件、値の合わない reads-from を含む証明書6件、強 CAS に指定した自発的失敗と、両モデルの上限打切りを確認する。照合時は Python の終了状態も確認する。

公開モデルの JSON を出力して単独で探索する場合は、次のように実行する。 `--active` は公開分岐の到達確認を選ぶ。証明書を単独で再生する場合は `check.py` に `--rc11-certificate` または `--sc-schedule` と該当する `witness` を保存した JSON のパスを渡す。

```sh
oracle_tmp=$(python3 -B -c 'import tempfile; print(tempfile.mkdtemp(prefix="p1-oracle-"))')
python3 -B adjudication/oracle/public.py --program MM02 > "$oracle_tmp/MM02.json"
python3 -B adjudication/oracle/check.py "$oracle_tmp/MM02.json"
python3 -B adjudication/oracle/check.py "$oracle_tmp/MM02.json" --limit 1
```

## 入力と実行の対応

- `public.py` が C の `CASE` と Rust の該当分岐を、worker ごとの共有操作列と観測述語に写す。共有対象は独立した32 bit 整数で、入力は初期値0から始まる。MM12 の `payload` だけが通常アクセスである。全セルは各試行中に生存する。MM11 は1スレッド中の1操作である。
- Thread 作成が成功し、初期化は全 worker に先行する。親は join 後に各結果を回収する。専有の結果スロットへの記録と親の集計を観測述語へ写し、worker 間に新たな同期を加えない。C の真偽値への変換や Rust の `Ok` と `Err` を、有限の読取り値と CAS の成功フラグとして評価する。 [C 入力](../../benchmark/public/memory-model/litmus.c) · [Rust 入力](../../benchmark/public/memory-model/rust/litmus.rs)
- 成功した CAS は同じ位置に対する隣接した read/write を生成する。Acquire の成功は Acquire read と Relaxed write、AcqRel の成功は Acquire read と Release write を生成する。失敗は指定された失敗時 ordering の read を1つ生成する。強 CAS は比較値が等しければ成功する。弱 CAS はその場合にも書込みなしの失敗を選べる。
- 公開分岐では条件に合う読取りを行った worker だけがデータへ進む。例えば MM10 は強 CAS が失敗して1を読んだときだけ進む。 `-active` は同じ分岐で公開データの1に到達することを確認する。

## 列挙と受理

RC11 では、位置ごとに初期値と全ての書込み定数を読取りの候補にする。これらの値と CAS の分岐を worker ごとに展開し、実際に選ばれた各経路上で、位置と値が一致する全ての reads-from と各位置の全 modification order を列挙する。初期書込みを先頭に固定できるのは、初期化が全操作に先行し、逆順が coherence に反するためである。通常アクセスがある公開モデルでは、競合の有無をプレフィックスでも確認する。

検査器は入力の操作列から `sb` と `rmw` を復元し、証明書の `rf` と `mo` が全イベントを覆うか確認する。グラフを受理するには、coherence、RMW atomicity、部分 SC 順序の非循環性、`sb ∪ rf` の非循環性を全て満たす必要がある。 `rs`、`sw`、`hb`、`eco`、`psc` は再計算する。 `scb` の合成項は二イベント表現に対する訂正の `(sb \ rmw); hb; (sb \ rmw)` を使用する。通常アクセス間に競合を見つけた場合、この oracle の assertion 判定は未確定とする。 [RC11 原論文 §3](../../references/preflight/rc11/paper.pdf) · [訂正](../../references/preflight/rc11/corrigendum.html)

SC では同じスレッド、分岐、初期値、操作境界、CAS の比較条件と自発的失敗の扱いを保つ。全 atomic 操作と fence を SC にし、スレッド順を保つ逐次予定を全列挙する。各 read はその予定で直近の同位置 write を読む。成功 CAS は一手で実行する。通常アクセスは元の区分を保ち、予定の前後関係とは別に同期による `hb` でデータ競合を調べる。SC の到達性は RC11 の候補グラフの列挙を利用せずに判定する。

受入記録には worker 数、位置と幅、操作・イベント上限、読取り値の候補、初期化と寿命の境界を記録する。既定の訪問上限はモデルごとに100,000件で、設定された作業単位を数える。上限を超える作業に進もうとした場合や再帰上限に達した場合は、そのモデルを未確定にし、探索完了として数えない。外部中断時は、正常終了した記録が生成されたことを別途確認する。

## 公開クエリの手計算

次表の結果は各公開クエリが指定した観測の到達性を表す。 `init` は対象位置の初期書込み、`rb` は `rf⁻¹; mo` を表す。

| 公開ID | RC11 | SC | グラフまたは排除の根拠 |
|---|---|---|---|
| MM01 | 到達 | 禁止 | 読者は書き手の `y=1` と `init/x` を読む。Relaxed なのでこの読取り対から同期は生じず、同位置の coherence と `sb ∪ rf` を満たす。SC では `x=1`、`y=1`、`y=1` を読む操作、`x=0` を読む操作の順が必要だが、最後の操作は `x=1` に先行しなければならない。 |
| MM02 | 到達 | 禁止 | 両 read をそれぞれの `init` に結ぶ。RC11 では両 store から相手の read への `hb` が生じない。SC では両 thread の store→read に加え各 read→相手の store が必要になり循環する。 |
| MM03 | 禁止 | 禁止 | 両 read を相手側の store に結ぶと、各 thread の read→store と `rf` で循環する。SC も store→read と read→store の同じ循環を排除する。 |
| MM04 | 到達 | 禁止 | 両読者の先の read を書き手の store、後の read を対象位置の `init` に結ぶ。Relaxed の別位置間の読取りから同期は生じない。SC では一方の読者が `x=1`→`y=1`、他方がその逆の順序を要求する。 |
| MM05 | 禁止 | 禁止 | `y=1` の Release store と Acquire load が同期し、`x=1` からデータ read への `hb` と逆向きの `rb` が共存できない。SC では公開済みの `y` と古い `x` を同時には読めない。 |
| MM06 | 禁止 | 禁止 | `y=2` を生成できる Relaxed RMW は唯一の `y=1` の Release store を読む。Acquire load は release sequence を経て同期し、古い `x` を排除する。SC では RMW が公開後かつ観測前に必要になる。 |
| MM07 | 禁止 | 禁止 | `y=1` の Relaxed store と、それを読む Relaxed load を介して Release fence と Acquire fence が同期する。データ read は `x=1` に `hb` で後続する。SC は同じ書込み順と読取り順から古い `x` を排除する。 |
| MM08A | 禁止 | 禁止 | 両 thread の store→read と `rb` が `psc` を循環させる。SC の順序循環は MM02 と同じ。 |
| MM08B | 禁止 | 禁止 | 左 fence→左 read→右 store→右 fence と、その逆向きの対応する経路がそれぞれ `hb; eco; hb` に入る。SC の各 thread 内では fence を挟んだ store→read が保たれるため、MM02 と同じ循環が残る。 |
| MM09 | 禁止 | 禁止 | 成功 CAS の Acquire read は `y=1` の Release store と同期する。SC でも成功は `y=1` の公開をデータ read に先行させる。 |
| MM10 | 禁止 | 禁止 | 比較値2に対して1が返り、失敗 CAS の Acquire read が `y=1` の公開と同期する。SC でも1を返す失敗は公開後にしか起きない。 |
| MM11 | 到達 | 到達 | 初期値0を読み、等値にもかかわらず弱 CAS が失敗する。書込みはない。強 CAS 対照では、等値なら必ず成功する。 |
| MM12 | 禁止 | 禁止 | `y=1` を読んだ分岐だけが通常アクセスを行う。初期化と公開および観測の `hb` が成立し、通常アクセスの競合と初期値0の読取りを排除する。 |

MM01・MM05・MM06・MM07・MM09・MM10・MM12 の `-active` は両モデルで到達する。書き手を先に実行し、次に MM06 の RMW を実行してから読者を実行すると、必要な公開値とデータ1を順に読める。MM10 では比較値2と公開値1の不一致によって読取り側の分岐へ進む。

## 対応範囲と未確認点

固定された actor とセルに対する load、store、fence、CAS、局所の有限分岐を扱う。MM90・MM91 の fetch-add とループは対象外である。アドレスの別名、混合幅、動的な値の生成、割付や再利用、ポインタの世代と寿命、進行性は扱っていない。C と Rust の対応は表の操作に限り、コンパイラや Rust の意味論全体との一致は検証していない。

公開グラフは CAS の成否、同期、coherence、部分 SC、thin air を確認する。RMW atomicity の違反だけを分離できる競合書込み、訂正前後で判定が異なるグラフ、実際に競合する通常アクセスはこの公開セットに含まれない。反例再生は経路と証明書の再構成を確認し、列挙器と関係の導出コードを共有する。関係の実装を別コードで再検証したものではない。通常アクセスを含む反例の再生だけでは、プログラム全体のデータ競合の有無を判定できない。
