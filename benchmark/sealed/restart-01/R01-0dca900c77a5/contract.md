# Reservationを使うバッチ回収

readerが対象の取得を完了し、その対象への有効なreservationを保持する区間内に、対象が回収されるか確認する。取得した対象の利用は区間内で行う。対象を取得しなかったreaderの区間では、対象へのreservationを観測しない。

## 初期状態と境界

- `HR` を選んだCrystalline-L。reader 2、退役主体1、各主体にslot 1。slot headはすべて `HR_INVPTR`、slot epochは0、global epochは1、退役バッチと回収待ちリストは空。
- 事前割当ての4 nodeのうち、1 nodeだけを共有位置に公開する。退役主体は対象を切り離し、4 nodeをそれぞれ1回までretireできる。 `collect=true`、`emptyFreq=4`、`epochFreq=1`、参加者数3。事前割当ては主体間で2、1、1件に分け、初期global epoch 1を保つ。検査中の追加割当てとアドレスの再利用はない。
- readerは同じslotでreadと必要なreservation更新を各1呼出し、利用終了後の `clear_all` を1回。読取りとCASループの各上限は4回。上限に達した操作は未完了接頭辞として扱う。
- 参照モデルはC++ atomics。64ビットepoch、64ビット符号なし参照数、nullと無効sentinelを区別する。クライアントの対象切離しは共有位置へのRelease storeとする。

## 入力の読込み

`model.json` の順序指定は[モデル規則](model.md)に適用する。このディレクトリで `python3 -B model.py` を実行すると、readerの保護、4 nodeのバッチ発火、readerの解放、回収に至る通常履歴を確認する。
