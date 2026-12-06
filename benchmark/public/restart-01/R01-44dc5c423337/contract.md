# 旧世代からのspan所有権移譲

同じspanの同じ旧owner世代からの所有権移譲が高々1回成功することを確認する。成功は旧ownerを期待値とするowner CASで数える。両主体の遠隔解放、終了確認、owner CAS、成功後のepoch更新を扱う。

## 初期状態と境界

- span 1個、終了済み旧owner、初期の空remote stack、活動中の別IDを持つ2主体。両主体は別々のblockを1つ解放する。spanに他のlive blockがあり、2個の追加解放でcleanupや再利用の閾値に達しない。
- 各主体は解放1回、stack CAS最大3回、owner CAS最大1回。stackの上限で未成功の呼出しは途中で止め、その後のowner CASを追加しない。owner、アドレス、タグ、epochの再利用や周回は含めない。
- C++ atomicsを参照する。headとownerのCASは48 bit値と16 bitタグを持つ各64 bitのstrong CASで、指定のない順序はSeqCstである。epochはatomicで同じくSeqCst。各blockの非atomicリンク書込みはそのblockを所有する主体のみが行う。

## 入力の読込み

このディレクトリで `python3 -B model.py` を実行する。両主体が旧ownerを観測し、stack CASの競合と再試行、owner CAS、後続epoch更新を含む入力確認用履歴を再生する。`initial()` と `transitions()` が全状態と次イベントの規則を与える。タグ・IDの符号化とSeqCst順序の射影はモデル冒頭に記載する。
