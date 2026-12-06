# 保護区間を持つバッチ回収

readerが保護区間中に取得した対象nodeを、そのreaderのleaveより先に回収しないことを確認する。あるreaderの保護区間は、成功したenterからleaveのhead交換まで。対象を読まなかった区間に、対象利用を仮定しない。

- HyalineOSELの単語幅CAS経路。SMR 1、vector幅4、reader 2、退役主体1、参加者IDは再利用しない。readerは各1保護区間、1回のderef結果と区間内の利用、enterとleaveを各1回まで。readerごとのvectorは固定。
- 対象を含むnode 4。対象だけを共有位置に公開し、退役側がこれを切り離してから他3nodeと合わせ1度ずつretireできる。対象を含む任意の1〜4回の許されたretire接頭辞を扱い、4件に達するとバッチを処理する。 `epochFreq=1`、`emptyFreq=4`。再試行は各CASループ・derefで4回までとし、上限後は未完了として残す。
- C/C++ atomicsと同じatomic pointer表現および単語幅・整列を満たすx86-64のABIを参照する。C++ pointerの読取りをC backendの単語幅Acquire loadと同一のatomic objectに写す。回収対象のアドレスを再利用しない。
- `model.json` がイベントの順序を与え、[遷移規則](model.md) が分岐と参照モデルを定める。このディレクトリで `python3 -B model.py` を実行すると、2 readerが取得した対象を含むバッチがleaveを経て回収される通常接頭辞を確認する。
