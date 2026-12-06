# R01-ed3407d640a5 の独立参照判定

参照モデルとハードウェア側のSC対照はいずれも **範囲内に違反なし**。新規slotのpermutation公開が可視になった時点で、キー、長さ、値の初期化が可視化済みである。

## 入力と境界

| 入力 | SHA-256 |
| --- | --- |
| [contract.md](../../../../benchmark/public/restart-01/R01-ed3407d640a5/contract.md) | `0c8313fd4ea8d6d38bd05486b17f9aaa87324b6d7b00d21735e45ea8cf094166` |
| [model.py](../../../../benchmark/public/restart-01/R01-ed3407d640a5/model.py) | `843c713a563a81505f3adcfe6a55ba7d60799d89752b111d5e3e5822299f1c31` |

挿入状態のclean/unlocked leaf 1個、既存キー1個と空きslot 1個を扱う。新規slotは初期permutationに含まれない。readerとwriterは各1人で、新規短キーのGETとinsertは各1回。版再試行は最大2回とし、上限超過は未完了。version、permutation、値は整列した機械語で、キーと長さは別の場所にある。既存キーは不変。再層化、split、削除、回収は境界外。

GNU C++コンパイラ順序とx86-TSOの有限投影を用いる。writerのlocked CASがlock bitを設定する。入力では挿入世代の変更がなく、readerの版判定はlock bitを区別しない。コンパイラモデルは、同一のpayload位置への `zero` と `value` の順序、公開境界でのstore発行順、unlock前の発行順を保つ。TSOのwriter FIFOはstoreを発行順で可視化する。SC対照では同じ発行順の候補に対しstoreを発行時に可視化する。

## 全経路を覆う論証

新規キーを見つける経路は、初期値0のpermutationが `publish` によって1になった後に `r_permutation` が1を読む場合に限られる。`PUBLICATION_FENCE="compiler"` では、`publish` の発行に先行して `zero`、`key`、`length`、`value` の全storeが発行済みである。FIFOの可視化順と、同じ場所の `zero` が `value` より前であることから、`publish` が可視になった時点の新規slotはキー1、長さ1、値1である。それ以降、これらの位置への書込みは境界内に存在せず、readerは `r_permutation` の後にキー、長さ、値を読む。よってfoundで完了するGETは対応する値1を返す。SC対照でも同じ可視化順が保たれるため、論証がすべての完了GETに適用される。

## 全探索と再現

ケースディレクトリで `sha256sum contract.md model.py` と `python3 -BI model.py` を実行する。入力確認用の正常な挿入とGETの履歴は再生に成功した。以下は到達状態の全探索であり、SC対照で新たにバッファへ入ったstoreは次の操作へ進む前に排出する。

```sh
python3 -BI - <<'PY'
from collections import deque
from runpy import run_path

model = run_path("model.py")
transitions = model["transitions"]
for sc in (False, True):
    initial = model["initial"]()
    queue = deque([initial])
    seen = {initial}
    edges = terminals = violations = found = pending = 0
    while queue:
        state = queue.popleft()
        returned_found = state.reader == "done" and state.found
        found += returned_found
        violations += returned_found and (state.key, state.length, state.value) != (1, 1, 1)
        pending += state.reader == "pending"
        options = list(transitions(state))
        edges += len(options)
        terminals += not options
        for _, after in options:
            if sc and after.buffer:
                after, = (flushed for event, flushed in transitions(after)
                          if event.startswith("flush:"))
            if after not in seen:
                seen.add(after)
                queue.append(after)
    print(sc, len(seen), edges, terminals, found, violations, pending)
PY
```

| モデル | 到達状態 | 遷移 | 終端状態 | found完了の状態 | 違反状態 | 再試行上限で未完了の状態 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| コンパイラ順序とTSO | 1214 | 3047 | 4 | 6 | 0 | 0 |
| コンパイラ順序とハードウェア側SC | 133 | 276 | 4 | 4 | 0 | 0 |

両モデルで探索キューが空になり正常終了した。再試行上限による未完了は到達せず、探索の打切りはない。
