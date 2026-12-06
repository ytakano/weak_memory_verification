# 2世代のメッセージキュー保存

完了したenqueueが渡した各nodeについて、重複したcallbackが発生しないことを確認する。2回のdrainが正常に終了した履歴では、完了した全enqueueの全nodeがちょうど1回callbackに渡ることも確認する。

## 初期状態と境界

- 空のqueue 1個、producer 2・consumer 1。各producerは相互に素な1〜2 nodeのバッチを1回enqueueする。バッチ内の先頭から末尾までのリンクは事前に準備済みで、nodeは検査終了まで生存する。
- consumerは競合drain 1回と、両producerの戻りを同期して観測した後の終端drain 1回を呼べる。各drainのfront待機とリンク待機を合わせて4回まで観察する。打切りは未完了接頭辞であり、node欠落を認定しない。
- C++ atomicsとSTL backendを参照する。単一consumerがresetする。producerが末尾を交換した後に行うfrontまたはpredecessor linkの公開は別イベントとする。domesticationは適法なnodeまたはnullの識別を保存する。callbackは観測のみで、nodeの解放、再投入、別のqueue処理、forkはない。

## 入力の読込み

このディレクトリで `python3 -B model.py` を実行する。reset後に2世代目を公開する履歴と、1世代目のdrainが遅延したpredecessor linkを待つ履歴を再生する。局所の遷移規則は `model.py` の `events()`、実行候補に適用するメモリ順序は [モデル規則](model.md) にある。付属の履歴確認ではこの2例に逐次順序を与える。
