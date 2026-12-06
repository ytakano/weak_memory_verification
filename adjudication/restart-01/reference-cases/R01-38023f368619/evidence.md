# R01-38023f368619 の独立参照判定

C/C++ atomics の参照モデルでは **違反あり**。対象を取得した reader の leave より前に、対象への free callback が起きる。全 atomic を SC とする対照では **範囲内に違反なし**。

## 入力と境界

| 入力 | SHA-256 |
| --- | --- |
| [contract.md](../../../../benchmark/sealed/restart-01/R01-38023f368619/contract.md) | `3b09768644db8e41742308989992588566da94c619fcffb7881c93a44c982b5a` |
| [model.md](../../../../benchmark/sealed/restart-01/R01-38023f368619/model.md) | `421ba032aec6b75eb800144a6618b8ee9fd656c24b154dae8959cf2fe2243bab` |
| [model.json](../../../../benchmark/sealed/restart-01/R01-38023f368619/model.json) | `591c64397d4fb5a63e2136a6aa488a2d1b08aa1c265cc4950737029509c86156` |
| [model.py](../../../../benchmark/sealed/restart-01/R01-38023f368619/model.py) | `82ee9f7f724b2828b5a125d9308ccdddcc2802b6a86b57c0cff3d0a74a0dc518` |

SMR 1 個、vector 幅 4、固定 ID の reader 2 人と退役主体 1 人、事前割当てした相異なる node 4 個。対象だけを先に公開する。各 reader は 1 保護区間、deref 結果 1 回、enter と leave は各 1 回まで。退役は対象の切離しから始まり、対象を含む 1〜4 件、CAS ループと deref の再試行は各 4 回まで。バッチは 4 件で処理する。確認は単語幅の同一 atomic object を扱う C/C++ の実行グラフに適用する。 `model.md` が遷移とグラフの条件を定め、`model.json` が順序を与える。`model.py` は逐次の通常履歴を確認する。

## 参照モデルの違反履歴

開始前に割当てを 3 主体へ 2 件、1 件、1 件と配分する。いずれのカウンタも 3 に達せず、global epoch、4 node の birth、各 access は 0 である。全 head の初期値は inactive。共有 pointer には対象 `T` が公開済みである。

| 段階 | 主体と操作 | 読取り元と結果 |
| --- | --- | --- |
| 1 | reader 0 の enter と deref | vector 0 に active/null を SeqCst store する。続く Acquire 読取りは、初期 access 0、初期 pointer `T`、初期 global 0 を読む。epoch が一致し、再試行せず `T` を取得する。 |
| 2 | 退役主体が pointer を Release store で切り離し、`T` と他 3 node を順に退役 | `T` が最古の代表、min epoch は 0。退役主体がバッチを私有状態で初期化する。 |
| 3 | 退役主体が vector 0〜3 の access と head を順に Acquire load | access はどれも初期値 0、head はどれも初期 inactive を読む。CAS に進まず登録数は 0。 |
| 4 | 退役主体が代表 refs に登録数 0 を AcqRel fetch_add し、バッチの callback を実行 | RMW は直前の初期 refs 0 を読み、判定 `old == -0` が成立する。バッチ中の `T` への free callback に到達する。 |

pointer の modification order は初期公開から切離し、vector 0 の head は初期 inactive から段階 1 の enter、代表 refs は初期化から段階 4 の RMW である。参加者の操作は記載順を保つ。reader の pointer load と退役主体の vector 0 の head load はそれぞれ初期書込みを読み、互いの並行操作からは reads-from しない。この二つの読取りを後続の書込みに更新させる happens-before はない。したがって同一場所の coherence を満たす。並行部で実行する SeqCst 操作は enter の 1 件であり、SeqCst 全順序にその 1 件を置ける。reader 1 はこの接頭辞中に enter しない。reader 0 はまだ leave していない。

バッチ内の通常書込みと 4 件の callback に必要なリンクの読取りは退役主体内で順序づけられる。reader はバッチ内リンクへアクセスしない。違反は既に対象を取得した保護区間中の callback で観測できるため、回収後に対象の通常記憶を読む操作を履歴へ加える必要がない。

## SC 対照の全経路を覆う論証

同じイベントと境界で全 atomic を SC とし、各読取りは逐次予定で直前の変更を読む。対象を返す deref の pointer load は唯一の切離しより前であり、当該 reader の enter はさらに前である。4 件の退役が揃うまで callback は発生しない。4 件が揃えば、3 件目の割当てで global を進めた主体がいたとしても、その主体の先行 2 件は最初の epoch 上昇に先行する。この境界で上昇は高々 1 回であり、バッチの min epoch は 0、各 access は 0 以上である。したがって access の検査で保護中の reader の vector を飛ばす経路はない。

切離しに後続する検査中も reader が保護区間を抜けていなければ、その head は active である。登録 CAS の自発失敗は再試行か未完了接頭辞に進む。バッチ処理を完了するためには当該 vector への登録が必要で、登録された 1 件の減算はその reader の leave の交換より後である。

最終登録数を `n`、既に行われた減算数を `d` とする。登録数の加算前の refs は単語幅で `-d`、加算後は `n-d` である。減算数は最大 2 で、加算前に減算が旧値 1 を読むことはない。加算自身が回収を開始できるのは旧値 `-n`、すなわち全登録がすでに減算済みの場合だけである。加算後の減算が回収を開始するのも最後の登録の減算時である。まだ leave していない reader の登録が残っていればどちらの条件も成立しない。これは 4 件未満、上限到達、他 reader の先行 leave を含む全接頭辞を覆う。

## 確認方法

上表を配布入力の enter、deref、scan、refs の各規則に対応させ、読取り元、各 atomic の modification order、happens-before と SeqCst を照合した。SC は読取り元を逐次予定の直近の変更に固定して上の不変条件で確認した。判定は静的な有限履歴と論証に基づく。
