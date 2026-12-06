# R01-0dca900c77a5 の独立参照判定

C++ atomics の参照モデルでは **違反あり**。対象を返した reader が reservation を保持する間に、退役側が対象への reclaim を観測する。全 atomic を SC とする対照では **範囲内に違反なし**。

## 入力と境界

| 入力 | SHA-256 |
| --- | --- |
| [contract.md](../../../../benchmark/sealed/restart-01/R01-0dca900c77a5/contract.md) | `539353884fa5518bcbf7f3fb2f385dac8537707232fe0921cb60c225af89d889` |
| [model.md](../../../../benchmark/sealed/restart-01/R01-0dca900c77a5/model.md) | `3933c15cd8bc978645a260a7a02d9f02a02a29f38abd360d812440938b22d922` |
| [model.json](../../../../benchmark/sealed/restart-01/R01-0dca900c77a5/model.json) | `02308e7fae4ae17879a3c55e8fc99ebcfb6c9f4164e2ea0a6ddb1d15689c2fef` |
| [model.py](../../../../benchmark/sealed/restart-01/R01-0dca900c77a5/model.py) | `c6ccff06fb282dfa50ec2239e0a156a80e906c12426ffbf9e20610d1555faacf` |

reader 2 人、退役主体 1 人、各 1 slot。slot head は無効 sentinel、slot epoch は 0、global epoch は 1。4 node は 2 件、1 件、1 件に分けて事前割当てし、それぞれの birth は 1。追加割当てとアドレスの再利用はない。退役しきい値は 4。対象 1 個だけを共有位置に公開し、クライアントの切離しは同じ atomic 位置への Release store とする。read と必要な reservation 更新、clear_all は各 reader で 1 回、read と CAS のループは各 4 回まで。判定は null と無効 sentinel を区別し、node と reclaim を抽象 ID で観測する配布モデルに適用する。参照数は 64-bit atomic である。

## 参照モデルの違反履歴

| 段階 | 操作 | 読取り元と結果 |
| --- | --- | --- |
| 1 | reader 0 が read に入り、`do_update` を行う | 初期 slot epoch 0、初期 pointer の対象 `T`、global epoch 1 を読む。epoch が異なるため、初期 sentinel の head を読み、AcqRel exchange は直前の sentinel を取得して sentinel を書く。処理すべき旧リンクはない。head に null を SeqCst store し、global 1 を再取得して slot epoch に 1 を SeqCst store する。 |
| 2 | reader 0 が read を再試行 | 同じ初期公開から `T` を読み、global epoch 1 と更新後の slot epoch 1 が一致するため `T` を返す。clear_all はまだ行わない。 |
| 3 | 退役主体が pointer を Release store で切り離し、4 node を退役 | 最古の `T` が代表、min epoch は 1。代表の参照数は 0。 |
| 4 | 退役主体が 3 slot を検査 | 各 Acquire の head load は初期 sentinel、slot epoch の load は初期値 0 を読む。登録候補は 0 件。 |
| 5 | 退役主体が代表参照数へ 0 を AcqRel 加算し、回収待ちリストを処理 | RMW は直前の初期値 0 を読む。64-bit で `old == -0` が成立し、対象 `T` への reclaim に到達する。 |

reader 0 の head の modification order は初期 sentinel、無効化 exchange、null の公開の順。slot epoch の modification order は初期 0、SeqCst の 1 の順。pointer の modification order は初期の対象公開、切離しの順である。退役側の初期値を読む load は reader の公開を Acquire せず、reader の対象 load は退役側の切離しを Acquire しない。これらの場所の新しい書込みを読むように強制する主体間 happens-before はない。SeqCst 全順序にはhead の null 公開と slot epoch の 1 の公開を、その参加者内順序で置く。退役時の scan は Acquire で、この全順序に入る別の SeqCst 操作を伴わない。退役主体だけがバッチのリンクをたどり、reader 1 は未開始である。対象を返した後かつ clear_all より前の reclaim が観測点となるため、回収後の通常アクセスを履歴に加える必要がない。

## SC 対照の全経路を覆う論証

同じ操作と境界で全 atomic を SC とし、各読取りは逐次予定で直前の変更を読む。global epoch は常に 1。最初は slot epoch が 0 なので、対象を返す反復が成功する前に `do_update` が head を有効な null にし、slot epoch を 1 にする。以後 epoch は一致し、その reader が clear_all に進むまで head が無効化される経路はない。対象を返した pointer load は切離しより前にあるので、切離しに後続する候補検査では、その reader がまだ clear_all していなければ有効な head と slot epoch 1 が読める。全 node の birth が 1 で、候補検査の epoch 条件を満たす。

バッチを処理するには、その有効な slot に対する成功 CAS が必要である。回収対象が見つかる時点まで reader が reservation を保持していると仮定すると、候補の再検査でも有効で、当該登録の減算をまだ実行できない。CAS の上限へ達する経路では代表への加算や回収を行わない。

登録数を `n`、実行済みの減算数を `d` とすると、代表参照数は加算前に `-d`、加算後に `n-d` を 64-bit で保持する。加算前は減算が高々 2 で旧値 1 が出ず、加算時の条件 `old == -n` はすべての登録が減算済みのときだけ成立する。加算後の減算で旧値 1 を読むのは最後の登録を減算する時点だけである。各減算は clear_all の交換より後に行われるため、まだ reservation を保持する reader の登録が残れば reclaim 条件は成立しない。4 件未満の退役や打切りは回収まで進まない。この論証は全接頭辞に適用できる。

## 確認方法

`activate_head` の順序、Acquire scan、更新の各分岐、参照数加算、回収の観測点を上の履歴と論証に照合した。配布 Python の逐次履歴は通常到達性の入力確認に対応する。判定は静的に行った。
