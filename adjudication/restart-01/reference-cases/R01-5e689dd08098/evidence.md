# R01-5e689dd08098 の独立参照判定

参照モデルとSC対照の判定はいずれも **範囲内に違反なし**。slab `S` を取得できる成功CASは高々1回であり、成功した主体だけが所有区間を開始する。

## 入力と境界

| 入力 | SHA-256 |
| --- | --- |
| [contract.md](../../../../benchmark/sealed/restart-01/R01-5e689dd08098/contract.md) | `dfe284959b782dddb3412ece1ff7ff4f81421a87454cd3180784760c807a58c2` |
| [model.py](../../../../benchmark/sealed/restart-01/R01-5e689dd08098/model.py) | `3c62bac07adfb929d4784303be1b4e10305764cb51e1ec6980a16ca929fabebc` |

単一のcoherent hostにおける無故障の実行。初期化と公開は両主体に先行する。公開済みslab `S` が1個あり、`head=(5,7,1)`、`S.next=0`、`S.owner` は空。local list は主体ごとに1本、いずれも空。`head` は16-bit ID、16-bit世代、32-bit indexを一括して扱う64-bit atomicで、`next` は32-bit、`owner` は16-bitのatomic。異なる2主体が各1回の `pop` を呼び、1回の呼出しにつきstrong CASは最大3回。成功側は1回の `own` に進み、所有はこの境界内で継続する。世代の周回、返却、再割当ておよび代替取得は境界外。上限に達した場合は未完了の接頭辞として扱う。

参照モデルはRust atomicsの有限投影。開始時のAcquire loadは初期公開値か、既に発行済みのCAS書込みから読める。成功AcqRel CASの読取り元は `head` のmodification orderで自身の書込みの直前にあり、失敗したstrong CASは比較値と異なるtupleをAcquireで返す。SCでは逐次予定の直近書込みを各loadの読取り元とする。`next` は境界内に書込みがなく、両モデルで常に0。

## 所有区間の論証

`pop` がCASへ到達するには、観測した `head` のindexが非空である必要がある。そのようなtupleは初期公開値 `(5,7,1)` のみである。各CASが成功すれば、同一の64-bit atomicにindexが0のtupleを書き込む。その後のmodification orderで非空tupleを再導入する操作は境界内に存在しない。最初の成功CASより後に候補となるCASは、成功であれば直前の書込みを読む必要があるが、そのindexは0で比較値のindexは1である。したがって成功CASは高々1回である。古い初期値を読んだ側も比較の結果、空tupleを受け取る。空tupleを読んだ側は `pop_empty` に進む。

`own` を実行するためには同じ主体の `pop_S` が必要で、その前提が上記の成功CASである。所有区間が重なるための2件目の `own` は到達不能である。この論証は全接頭辞に適用される。SCでも成功CASが同じ比較と書込みを行うため、逐次予定の全てに適用される。

## 全探索と再現

ケースディレクトリで `sha256sum contract.md model.py` と `python3 -BI model.py` を実行する。入力確認用履歴は主体0による取得と、主体1のstrong CAS失敗後の `pop_empty` を再生して正常終了した。

次の探索は `transitions()` を使い、各状態に到達した時点で所有区間の重なりを評価する。`owns` は開始した所有区間を保持するので、共有 `owner` の最終値に依存せず重なりを検査できる。SCでは初期head loadをその時点の `head` と一致する候補に制限する。残るatomic操作は単一値のload、直近の `head` を読む一手のCAS、および所有者のstoreであり、同じ状態遷移で表現できる。

```sh
python3 -BI - <<'PY'
from collections import deque
from runpy import run_path

model = run_path("model.py")
for sc in (False, True):
    initial = model["initial"]()
    queue = deque([initial])
    seen = {initial}
    edges = terminals = violations = capped = 0
    while queue:
        state = queue.popleft()
        violations += all(client.owns for client in state.clients)
        capped += any(client.pc == "pending" for client in state.clients)
        options = list(model["transitions"](state))
        if sc:
            options = [
                (event, after) for event, after in options
                if state.clients[event[0]].pc != "head"
                or after.clients[event[0]].observed == state.head
            ]
        edges += len(options)
        terminals += not options
        for _, after in options:
            if after not in seen:
                seen.add(after)
                queue.append(after)
    print(sc, len(seen), edges, terminals, violations, capped)
PY
```

| モデル | 到達状態 | 遷移 | 終端状態 | 違反状態 | CAS上限で未完了の状態 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Rust atomicsの有限投影 | 65 | 108 | 4 | 0 | 0 |
| SC対照 | 65 | 100 | 4 | 0 | 0 |

両モデルで探索キューが空になり正常終了した。状態探索と上記の論証で判定を確定した。
