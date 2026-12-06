# R01-f50365ecee06 の独立参照判定

C++ atomics の参照モデルと SC 対照はいずれも **範囲内に違反なし**。各 drain の callback は自身の世代に属する相異なる node に限定される。2 回の drain が正常に終了した場合、全 enqueue の全 node が 1 回ずつ渡る。

## 入力と境界

| 入力 | SHA-256 |
| --- | --- |
| [contract.md](../../../../benchmark/sealed/restart-01/R01-f50365ecee06/contract.md) | `2cf10ad1868b5ed7701fb6deca935ed8043263582d28499cc9b961be6d8f644a` |
| [model.md](../../../../benchmark/sealed/restart-01/R01-f50365ecee06/model.md) | `d95ac7b3676e7fd127937112c5de0226b7a7d143ecdaac7bd135d856f988dbe5` |
| [model.py](../../../../benchmark/sealed/restart-01/R01-f50365ecee06/model.py) | `9ac5f74afab07bce36f32eab0c32ca463fb53df9363d3ecbb58f016be66d0240` |

初期状態は空の queue 1 個。producer は 2 人で、互いに素な 1〜2 node のバッチを各 1 回 enqueue する。consumer は 1 人で、競合 drain と、両 producer の戻りを join で観測後に呼ぶ終端 drain を各 1 回まで行う。各 drain は front 待機とリンク待機を通算 4 回で打ち切り、未完了として保持する。node は検査中に生存し続け、callback は観測のみである。

`model.py` の `events()` が局所順序とイベントを生成し、`model.md` が reads-from、modification order、RMW の直前値、happens-before、coherence と SeqCst を制約する。enqueue の back exchange は Release。back の reset exchange は AcqRel。初期 front と back は null。世代先頭の front 公開は SeqCst、前バッチ末尾の next 公開は Release。consumer の front・next load は Acquire、front の clear は Relaxed である。

## 全経路を覆う論証

back の modification order は初期 null、各 enqueue の exchange、実行された各 drain の reset exchange からなる。各 exchange が読む値はその直前の書込みである。初期 null または reset を境界に enqueue を分けると、各非空世代の先頭の producer だけが null を受け取って front を公開する。その後続 producer は直前の producer の末尾を受け取り、そこに自身の先頭へのリンクを公開する。バッチ内の相異なる node は準備済みのリンクで結ばれる。各 next の非null値はこれらのうち高々一つであり、リンクは世代内でバッチ順に前進する。どの時点で next の null が観測されても、局所遷移は待機か打切りに進む。

back の事前検査で非nullを読んだ drain が reset へ進む場合、事前検査の読取り元は coherence によりその reset より back の modification order 上で前にある。consumer は 1 人で、事前検査と同じ呼出しの reset の間に別の reset はない。したがって reset の直前の値は非nullであり、その世代最後の enqueue の末尾である。

reset する drain が採用した非null front を発行した producer について、producer の back exchange、front 公開、consumer の front Acquire load、consumer の reset の順に happens-before がつながる。front 公開を読んだ Acquire が同期するため、その producer の exchange は back の modification order 上でも reset より前であり、将来世代の front を採用する経路はない。前の drain が採用した front の公開は、その drain の Relaxed clear より front の modification order 上で前にある。後続 drain の front load は同じ consumer の clear に happens-before で後続するので、read coherence によりその公開を再読できない。前の drain が back の初期検査で空を返していれば、reset と front 消費はどちらも行っていない。従って非null front を採用して reset する drain は、その reset が閉じる世代の固有の先頭を採用する。

walk の各 callback はこの世代内を順に進む。末尾より前では正しい唯一の非null successor を観測してから、その node を callback に 1 回渡す。末尾では callback を 1 回行って呼出しが完了する。途中の待機と上限打切りを含む任意の接頭辞で callback が重複することはない。正常に完了した非空 drain は、自身の reset が閉じる世代の全 node を渡す。

終端 drain の back 検査では、両 producer の exchange と先行する consumer の reset がある場合はその reset が、すべて当該検査に happens-before で先行する。coherence により、存在するこれらの変更のうち back の modification order で最後のものを読む。null なら先行 reset より後の enqueue がなく、先行する正常 drain が全 node を渡している。非null なら、先行 drain による reset より後の enqueue、または reset がなければ全 enqueue が終端 drain の世代に入る。終端 drain が正常完了すれば、その世代の全 node を渡す。したがって先行 drain と終端 drain がともに正常完了した履歴では、両バッチの全 node が 1 回ずつ渡る。

この論証は両 producer のバッチ長 1 と 2 の全組合せ、どちらの enqueue が先に back を変更する場合、遅延した front・next の公開、4 回の待機で未完了に達する接頭辞を覆う。SC 対照では同じ遷移を参加者内順序の逐次予定で進め、各読取りが直近の書込みを読む。用いた RMW の直前値、front 公開からの先行関係、coherence と終端の join が SC 対照にも成り立つ。

## 確認方法

`events()` の enqueue、back 検査、front 採用、reset、walk の分岐を上記の順序と世代の論証に対応させた。判定は静的な全経路の論証に基づく。配布の 2 つの逐次履歴は通常経路の入力確認に対応する。
