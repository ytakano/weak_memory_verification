# R01-7f10424812bd の独立参照判定

固定 ORC11 の配布射影では **違反あり**。適法に取得したアクセス権を保持したまま、3 回目の回収で対象を delete できる。 SC 対照では **範囲内に違反なし**。

## 入力と境界

| 入力 | SHA-256 |
| --- | --- |
| [contract.md](../../../../benchmark/public/restart-01/R01-7f10424812bd/contract.md) | `cf6577cf2737b24d1a2c377059e18802c91d62216052ab1248ad912934f089be` |
| [model.md](../../../../benchmark/public/restart-01/R01-7f10424812bd/model.md) | `28f5b768d54809cb115d015f44c0885d58cb2a85287a8f872dd02ec0b636f3d9` |
| [model.json](../../../../benchmark/public/restart-01/R01-7f10424812bd/model.json) | `e26aec70a356a76b7e42bf0021fc9674f165da34fc998522971bbbe8c19bd2d7` |
| [model.py](../../../../benchmark/public/restart-01/R01-7f10424812bd/model.py) | `d2f59dc0e381e4e7f2a07b287d5be8490ed2ddd5676ce196f232927715d87759` |

対象 1、reader 1、切離し・退役・回収主体 1、reader と内部 guard を合わせた slot 最大 2。epoch は 3〜6、activate 確認は各 4 回、retire 1 回、回収呼出し最大 3 回。対象確認は Acquire load、切離しは同じ位置への Release store。正しく登録された対象のアクセス権を、activate 完了後かつ読取りが対象を選んだときに別個に観測する。保持中は access を返却せず、deactivate に必要な更新済み guard をまだ得ていない。delete の観測は、クライアント側のゴースト状態とは独立である。

## 固定定義

以下のファイルは同じ固定コミットに属する。起動済みメッセージの選択条件、read と release view、SC fence の結合、slot と退役の局所順序、クライアント前提を照合した。

| 定義 | SHA-256 |
| --- | --- |
| [ORC11 read, write と SC fence のステップ](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/orc11/thread.v) | `ef854db7c6ba3c8096f7a3c5fce1ff0c7089545e6edf33e289cc81a5ab4b1877` |
| [ORC11 thread view と読取り下限](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/orc11/tview.v) | `8fd41a784596dc9345917c3e357b4f55076a8a8f3c09320aa1086eb3d11f1002` |
| [Guard・退役・回収の固定コード](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/gpfsl-examples/smr/rcu/code.v) | `fec97ccefc61434472f7a67c0f07702a16306d294ee37ec66d8928c81bbc5067` |
| [Guard と退役のクライアント前提](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/gpfsl-examples/smr/rcu/base_spec.v) | `7de014ae515b96c6b29eff267f3071f656ce1ef4c9fcf4b49c44102e296a5e7c` |
| [slot bag の公開と slot の操作](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/gpfsl-examples/smr/code_slot_bag_onat.v) | `cf691b8d08b133eab90b965d12ec6a0f2ef92c1a8cbc8f0cb5622a2562c93df6` |
| [退役記録のリンクと取得](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/gpfsl-examples/smr/code_retired_list.v) | `2b6f80f9a707cce45b20c255b8c5e46825995049204313d49fadc6d91b86190b` |

## ORC11 の違反履歴

1. reader は global epoch 3 を読み、登録済み slot に 3 を Release で書く。指定の `activate_fence=none` は view を変更しない局所ステップである。続く確認でも現存する epoch 3 のメッセージを選ぶ。reader は初期公開から対象を Acquire load し、対象がまだ退役していない間にアクセス権を取得する。その後はアクセス権を返さず、slot を deactivate しない。
2. 退役主体は対象 pointer を Release で null にする。内部 slot のリンクを初期の bag head へ向けて作り、Release CAS で bag に公開する。内部 slot に 3 を Release で書き、fence 位置を局所ステップとして通り、確認でも epoch 3 を読む。内部 slot の 3 を Acquire で読み、退役 epoch 3 の記録を初期化して Release CAS で公開する。内部 slot を Release で inactive にして内部 guard を解放する。
3. 退役主体は 3 回の `try_advance` で、自身が最後に観測または書いた global epoch 3、4、5 を順に Relaxed で読み、各回に SC fence を実行する。bag head は自身が追加した内部 slot を読む。内部 slot では自身の inactive 書込み、reader slot では初期 inactive 書込みを読み、各回の Release CAS が 4、5、6 に進める。各 CAS はその直前の epoch を読む。
4. 各回の Acquire exchange は退役記録の直近の公開を読む。epoch 4 と 5 では記録を Release CAS で投入し直し、6 では `6 >= 3+3` なので対象の delete に到達する。reader はまだアクセス権を保持している。

reader slot の初期時刻を `s0`、段階 1 の書込み時刻を `s1 > s0` とする。reader は SC fence を実行せず、退役主体は reader の `s1` を読むイベントを持たない。初期 bag 公開と退役主体自身の新 slot 公開が伝える view も reader slot の `s1` を含まない。従って各 SC fence に入る退役側の acquire view と共有 SC view で reader slot の書込み時刻は高々 `s0`。各 scan が `s0` を読むたび、その場所の下限は `s0` に留まる。これは実在するメッセージを選ぶ `read_step` と、その時刻が current view の下限以上であることを要求する `read_helper` を満たす。他の読取りは初期化と参加者内の最新の書込みを選べる。局所のレコードと slot の ordinary link は、自身の操作順または開始前の公開と Acquire でアクセスできる。

アクセス権の取得点は、クライアント契約の登録済みで未退役という前提を満たす段階 1 に置く。退役側は一意な退役権を持つ。配布射影はアクセス権を独立なゴースト状態として観測し、delete 自体の条件にはしない。履歴は delete で止め、回収後の対象アクセスを必要としない。

## SC 対照の全経路を覆う論証

参加者内順序と配布の境界を維持し、atomic 読取りは逐次順の直前の書込みを採用する。対象を選ぶ読取りは切離しより前で、reader の activate はその読取りより前に epoch 3 で完了する。切離し・退役の後でのみ epoch が進む。アクセス権を保持している間は reader slot が 3 のままなので、4→5 の走査で有効な旧 epoch が観測され、advance に失敗する。回収に必要な epoch 6 に届かない。対象を選ばない、返却済み、または確認・回収上限で未完了の経路もこの条件を破らない。

## 確認方法

固定定義の `read_step`、`read_helper`、`write_Rw`、`sc_fence_tview` と各入力の順序・読取り候補を静的に照合した。Rocq の再実行および実行列の全探索は判定に用いていない。
