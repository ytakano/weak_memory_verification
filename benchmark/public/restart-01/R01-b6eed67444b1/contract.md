# Epochベースの回収とguard

対象への適法なアクセス権をreaderが保持する区間内に、その対象のdeleteを観測するか確認する。対象の選択、アクセス権の取得と返却、deleteは別々の観測点とする。guardが有効でも対象を選択していない区間には、対象へのアクセス権を仮定しない。

## 初期状態と境界

- 初期化済みRCU domain 1、初期epoch 3、事前公開済み対象node 1、空のretired list。既に登録されたreader guardのslotはinactive。reader 1と、切離し・退役・回収を行う主体1。退役内部guardの追加slotを含めて最大2 slot。
- readerはactivate、共有対象の確認と利用、deactivateを各1回行う。切離し、retireは各1回までとし、retire後の回収呼出しは最大3回。内外のguardのactivateは各4回までepochを再確認し、上限は未完了接頭辞とする。global epochは3〜6。
- 対象は一度だけ退役でき、アドレスは再利用しない。readerは保護確認が成功した対象をguard内でだけ利用する。退役側は登録されたdomainと一意な退役権を持ち、対象を切り離した後にretireする。
- 参照モデルは、固定Rocq開発のORC11。対象の利用・退役規律に同開発のbase specを使う。

## 入力の読込み

`model.json` は有限境界と順序指定、[モデル規則](model.md) は固定形式化からの遷移と観測の対応を定める。このディレクトリで `python3 -B model.py` を実行すると、入力を読み込み、readerの使用権の取得、内部guardを使った退役、3回の回収の通常履歴を確認する。
