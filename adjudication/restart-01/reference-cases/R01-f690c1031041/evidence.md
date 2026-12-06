# R01-f690c1031041 の独立参照判定

参照モデルとハードウェア側のSC対照はいずれも **違反あり**。GETがキー1をfoundとして完了した時点で、一致する初期化済み値1に代わり値0を返す履歴を確認した。

## 入力と境界

| 入力 | SHA-256 |
| --- | --- |
| [contract.md](../../../../benchmark/public/restart-01/R01-f690c1031041/contract.md) | `0c8313fd4ea8d6d38bd05486b17f9aaa87324b6d7b00d21735e45ea8cf094166` |
| [model.py](../../../../benchmark/public/restart-01/R01-f690c1031041/model.py) | `e8c9bd3cab8de5709792beb5d30f7c1b07ec27a728b1509833aecd6d965f2128` |

挿入状態のclean/unlocked leaf 1個、既存キー1個、空きslot 1個。初期permutationに新規slotは含まれない。reader、writerは各1人で、新規短キーのGETとinsertは各1回。版再試行は最大2回で、上限超過は未完了。version、permutation、値は整列した機械語で、キーと長さは別の場所にある。再層化、split、削除、回収は境界外。

GNU C++コンパイラ順序とx86-TSOの有限投影を用いる。writerのlocked CASがlock bitを設定する。writerのstoreはFIFO順に可視化される。readerの版検査はlock bitを除き、挿入中の世代変更はない。`PUBLICATION_FENCE="none"` ではpermutation公開の発行をslot全体の初期化まで待つ条件はない。`value` は同じ位置への `zero` に発行順で後続し、unlockは全storeに後続する。SC対照は同じコンパイラ順序で、各storeを発行時に可視化する。

## 違反履歴と再現

writerがlockを取得し、`zero`、`key`、`length`、`publish` を順に発行して可視化する。続いてreaderがlock bitの立ったversion語の値1を採用し、公開済みのpermutation、キー1、長さ1を読む。readerが `r_value` に進むと、その時点でpayload位置の最後の可視書込みは `zero` なので値0を得る。`r_return` の版検査は同じversion語の値1を観測し、foundとして値0を返す。writerは後から `value` を発行・可視化してunlockできる。GETは再試行なしで完了する。

ケースディレクトリで `sha256sum contract.md model.py` と `python3 -BI model.py` を実行する。入力確認用の正常履歴に続き、次のコードで上の違反履歴を両モデルで再生できる。SC対照では明示の排出位置の代わりに、各store発行直後に必ず排出する。

```sh
python3 -BI - <<'PY'
from runpy import run_path

model = run_path("model.py")
transitions = model["transitions"]
history = (
    "w_probe_version_and_permutation", "w_locked_cas", "w_check_version_and_permutation",
    "w_zero", "w_key", "w_length", "w_publish", "flush:3", "flush:1", "flush:2", "flush:4",
    "r_stable", "r_permutation", "r_key", "r_length", "r_value", "r_return",
    "w_value", "flush:3", "w_unlock", "flush:0",
)
for sc in (False, True):
    state = model["initial"]()
    for event in history:
        if sc and event.startswith("flush:"):
            continue
        state, = (after for choice, after in transitions(state) if choice == event)
        if sc and state.buffer:
            state, = (after for choice, after in transitions(state) if choice.startswith("flush:"))
        if event == "r_return":
            assert state.reader == "done" and state.found
            assert (state.key, state.length, state.value) == (1, 1, 0)
            print(sc, state.version, state.key, state.length, state.value)
    assert state.writer == "done" and not state.buffer
PY
```

正常履歴と両モデルの違反履歴の再生は正常終了した。TSO対照とSC対照でそれぞれ `(版の格納値, キー, 長さ, 値) = (1,1,1,0)` を観測した。違反履歴はGETの返却とwriterのunlockまで完了した。
