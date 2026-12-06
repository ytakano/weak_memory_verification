# 固定leafへの挿入とGET

単一leafで、新規キーをGETが found として返した場合に、そのキーと対応する初期化済み値を返すことを確認する。既存キーは不変で、探索対象は新規キーである。

## 初期状態と境界

- clean/unlocked で挿入状態のleaf 1個、既存キー1個、対象を格納可能な空きslot 1個。初期permutationに新規slotは含まれない。固定長の短いキーを選び、再層化、split、削除、回収を必要としない。
- readerとwriter各1、GETと新規insert各1回。readerの版読取りの再試行は2回まで。上限超過時は未完了の接頭辞とする。aligned machine-wordのversion、permutation、値を用いる。新規slotのキーとkey lengthは別の領域である。
- GNU C++のコンパイラ順序制約とx86-TSOを参照する。コンパイラの制約は操作の発行順、TSOは発行されたload・store・locked CASの整合性に適用する。storeは発行後にFIFOバッファから可視になる。ロックbitの変更だけではversion検査でretryしない。
- lock・GETのversion検査・slot初期化・permutation公開・unlockを含む。固定leafへの短いキー挿入なので、writerは挿入世代を増やす mark を行わない。値は同じ期間生存する1機械語で表す。

## 入力の読込み

このディレクトリで `python3 -B model.py` を実行する。writerが新規slotを公開し、readerがキーと初期化済み値を取得する通常履歴を再生する。`initial()` と `transitions()` から各主体の発行およびstoreバッファの排出を生成する。モデル内の順序指定はコンパイラとTSOの層を区別する。
