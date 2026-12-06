# wCQ の固定入力、到達性、FIFO 履歴の再確認

## 入力と境界

対象は固定コミット `a2394c5d2d8a311df03dac2279dacd5e7e6d1faa` の [SeqCst 版](../../../benchmark/sealed/restart-01/R01-4dba891c965e/contract.md) と [Release 版](../../../benchmark/sealed/restart-01/R01-45adeff04b28/contract.md)。各ケースの配布スモークで、同じローカルキャッシュにあるヘッダー4本の SHA-256 を各 `model.json` と照合した。Release は一時コピーで `__wfring_slow_inc` の `phase2->seq2` ストアだけを変更した。

初期空の order 4 リング1個、登録済みハンドル2個、各ハンドル最大8 enqueue と8 dequeue、`nonempty=false`、delay 16、patience 16／64、値 ID 0〜15、論理容量16。境界では API 内の slot 試行と補助の再試行を合計し、256回目の試行までの共有効果を残して呼出しを保留する。 [配布モデル](../../../benchmark/sealed/restart-01/R01-4dba891c965e/model.md)

## 到達性と判定

| 項目 | 確認結果 |
| --- | --- |
| 周期処理によるカーソル更新 | 両版の配布スモークで各ハンドルの16回目に確認した。 |
| 周期処理による他ハンドルの確認・補助 | 共通 SC と両版の x86-TSO で到達不能。各ハンドルのカーソルは自分から始まり、最初の周期処理で次のハンドルへ進む。2回目には delay を減らす呼出しがさらに16回必要で、上限は計16呼出し。早期の空返却は delay を減らさない。 |
| enqueue／dequeue の slow path | 公開 API からの到達は未確定。 |
| 動作中の phase2／lookup 補助 | 公開 API からの到達は未確定。陽性対照での到達は既存の校正結果。 |

| ケース | x86-TSO の参照判定 | 共通 SC 対照 |
| --- | --- | --- |
| `R01-4dba891c965e` | 判定未確定 | 判定未確定 |
| `R01-45adeff04b28` | 判定未確定 | 判定未確定 |

## FIFO 判定器と実行結果

[`fifo.py`](fifo.py) は JSON 配列または `api` 配列を含む JSON オブジェクトを受け取る。イベントは `invoke`、`return`、`cutoff`。すべてに `actor` があり、`invoke` には `op` と enqueue の `value`、dequeue の `return` には値 ID または `"empty"`、`cutoff` には `iterations: 256` を指定する。出力には逐次順と省略した未完了呼出しを含める。線形化できない入力は終了値1と最初の違反接頭辞を返す。

判定器は応答が別の呼出しに先行する関係を保ち、完了済みの dequeue の返却を逐次 FIFO の先頭または空と照合する。未完了呼出しは必要に応じて逐次化に含める。試行数の根拠はイベントを生成したモデル側で確認する。`fifo.py` が検査するのは API 履歴で、固定ソースがその履歴を生成できるかは別途確認する。

~~~sh
python3 -B benchmark/sealed/restart-01/R01-4dba891c965e/smoke.py /tmp/r01-wcq-source-d6i8hg8m
python3 -B benchmark/sealed/restart-01/R01-45adeff04b28/smoke.py /tmp/r01-wcq-source-d6i8hg8m
python3 -B -m unittest discover -s adjudication/restart-01/wcq-recheck -p test_fifo.py -v
~~~

両スモークの終了値は0。出力は両版とも `checked empty, FIFO order, and both periodic cursors`。判定器のテストは10件成功。入力には、実時間順序が空返却を禁じる履歴、重なりにより空返却を許す履歴、誤った先頭値、未完了 enqueue・dequeue の補完、未完了呼出しの除外、256回で保留した主体への後続イベントの拒否を含む。 [テスト入力](test_fifo.py)

## SC 担当の停止と確認範囲

SC 担当の実行ターンは自動レビューで `This content was flagged for possible cybersecurity risk.` と通知されて停止した。対象となった個別コマンドは通知に示されなかった。依頼していたのは、固定入力の初期空状態から公開 API を使う決定的な SC 履歴のローカル生成と再生。担当の新規スクリプト、履歴、コマンドの実行結果は提出されていない。直前の計画調査で得た周期処理と既存プローブに関する読取り結果を保全し、当該再生を保留した。

既定サンドボックスでスモークと単体テストを起動した際は `bwrap: loopback: Failed RTM_NEWADDR: Operation not permitted` が出た。各コマンドの目的と入出力を明記した実行承認を得て、両スモークと単体テストを完了した。
