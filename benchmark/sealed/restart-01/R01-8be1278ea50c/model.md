# 有限の予約・退役モデル

入力は固定版の `HRTracker` の操作を次のイベントに展開する。初期状態と操作回数は共通契約に従う。原子的に扱うのは個別のatomicと指定のRMWであり、readやバッチ処理は複数イベントから成る。nodeの同一性と回収は抽象IDと履歴で表す。 [固定トラッカー](https://github.com/rusnikola/wfsmr/blob/cc3ad1491667b5bb515bdf4a3490d01e9d5cb365/benchmark/src/trackers/HRTracker.hpp)

## Reader

1. slot epochをAcquireで取得する。readは反復ごとに共有対象をAcquireで確認し、global epochをAcquireで読んでslot epochと比較する。一致で対象を返し、不一致で `do_update` を呼ぶ。`reserve_slot` の比較と更新は同じ規則で、共有対象の読取りを伴わない。
2. `do_update` はslot headをAcquireで読む。null以外ではheadを無効sentinelにAcqRel exchangeし、取得した値が無効sentinel以外なら退役エントリを走査する。次にheadへnullをstoreする。順序は `model.json` の `activate_head` を用いる。global epochをAcquireで再取得する。null分岐では呼出し時のepochを使う。最後にslot epochをSeqCstでstoreする。
3. readerが対象を返してから `clear_all` のhead exchangeまでをreservationの観測区間にする。`clear_all` はheadを無効sentinelにAcqRel exchangeし、取得した退役エントリを走査して回収待ちリストを処理する。
4. エントリ走査はnextをAcquireで読み、バッチ代表の参照数をAcqRelで1減らす。旧値1であれば代表をローカルの回収待ちリストに追加する。`traverse_cache` の処理上限12を固定する。境界内に現れるバッチは高々1つで、この上限では途中のリスト回収は起きない。

## 退役主体

1. 対象を切り離した後、各nodeを退役順の逆順でローカルバッチに追加する。最古nodeが参照数を持つ代表で、別のnodeが各slotのリンク要員になる。birth epochから最小epochを記録する。退役が4件に達すると、バッチ代表のヘッダーからバッチ先頭を参照させ、`try_retire` に進む。
2. slotごとにheadとepochをAcquireで読む。無効sentinel以外で、epochがバッチの最小epoch以上のslotを登録候補にする。代表nodeはリンク要員から外す。他の3 nodeで最大3候補を扱える。
3. 候補のheadをAcquireで再取得する。無効sentinelまたはepoch不足を観測した候補を除き、当該エントリのnextをRelaxedで設定してからslotのheadをCASで更新する。成功はAcqRel、失敗はAcquire。各失敗では返したheadを使って条件を再評価する。CASが上限で打ち切られた場合、以降の加算や回収を仮定しない。
4. 代表の参照数にリンク成功数をAcqRelで加え、旧値が加算数の符号反転を64ビットで表した値なら、その場で回収待ちリストを処理する。退役側の加算とreader側の減算は同じ64ビットatomicに対する操作で、加算前の減算も許す。値の更新とリストへの移動を元の順序に保つ。
5. リストを処理するときは、代表ごとのバッチ内next連鎖をたどり、nodeごとにreclaimを観測する。回収の判定に使うreservationの観測は回収操作を抑止しない。

C++ atomicsに従い、各読取りの取得元、位置ごとの変更順、RMWの直前値、同期とhappens-before、SeqCstの制約を満たす実行を参照する。node unionはbirth情報、slot登録、公開したリンク、代表の参照数と回収リストで別用途として扱う。付属のPythonは通常の逐次履歴で動作を確認する。
