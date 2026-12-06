# R01-44dc5c423337 の独立参照判定

参照モデルの判定は **範囲内に違反なし**。同じ旧owner世代から成功できるowner CASは高々1回である。参照モデル内の共有atomic操作はすべてSeqCstなので、同じ探索と論証がSC対照にも適用される。

## 入力と境界

| 入力 | SHA-256 |
| --- | --- |
| [contract.md](../../../../benchmark/public/restart-01/R01-44dc5c423337/contract.md) | `823de08a6ceff6e0f56b495cb025a00859800e3b6bbcaf364217fd133c1d48e1` |
| [model.py](../../../../benchmark/public/restart-01/R01-44dc5c423337/model.py) | `05cca780c2ad4e611cb4dac8c6df701b2adef3aa7bde0270d9792fe6046d9d4d` |

spanが1個、初期値は終了済み旧owner `(3,6)`、空remote stack `(0,0)`、epoch `(1 << 31) | 9`。2主体が別々のblockを1個ずつ遠隔解放する。候補ownerは活動中で、それぞれ `(1,20)` と `(2,21)`。各主体はstack CASを最大3回、owner CASを最大1回行う。stack CASの上限で未成功の呼出しはその場で止める。成功後のepoch更新を含む。追加のlive blockがあり、2解放ではcleanup・再利用の閾値に達しない。owner、アドレス、タグ、epochの再利用と周回は境界外。

C++ atomicsの有限SeqCst投影を用いる。headとownerのstrong CASは、それぞれ48-bit値と16-bitタグをまとめて比較する64-bit atomicである。逐次予定は参加者内順序を保ち、各atomic読取りは同一場所の直近の変更を読む。各blockの非atomicリンクの書込みはそのblockを担当する主体が公開前に行い、この投影でリンクを読む操作はない。

## 全経路を覆う論証

旧世代からの成功は、期待値が `OLD=(3,6)` であるowner CASの成功時に数える。`owner_cas` に進めるのは、stack CASが成功し、追って `old_owner == OLD` と判定した主体だけである。先に成功したowner CASは `owner` に `(1,20)` または `(2,21)` を書く。それ以降、`owner` を `OLD` に戻す操作は境界内に存在しない。2回目の候補CASが `OLD` を期待しても、直近の `owner` と比較するstrong CASは失敗する。epochのCASは別の場所を更新するため、この論証はepoch更新の成否と順序に依存しない。stack CASが競合して両主体が後続処理に到達する場合にも、同じ旧世代からの成功回数は高々1である。

## 全探索と再現

ケースディレクトリで `sha256sum contract.md model.py` と `python3 -BI model.py` を実行する。入力確認用履歴はstack CASの競合と再試行、旧ownerを期待値とする1回の成功と1回の失敗、epoch更新を再生して正常終了した。

```sh
python3 -BI - <<'PY'
from collections import deque
from runpy import run_path

model = run_path("model.py")
initial = model["initial"]()
queue = deque([initial])
seen = {initial}
edges = terminals = violations = capped = 0
while queue:
    state = queue.popleft()
    old_transfers = sum(client.revived_from == model["OLD"] for client in state.clients)
    violations += old_transfers > 1
    capped += any(client.pc == "pending" for client in state.clients)
    options = list(model["transitions"](state))
    edges += len(options)
    terminals += not options
    for _, after in options:
        if after not in seen:
            seen.add(after)
            queue.append(after)
print(len(seen), edges, terminals, violations, capped)
PY
```

すべての到達状態を探索した。到達226状態、358遷移、12終端状態、違反0状態、stack CASの上限による未完了0状態。探索キューが空になり正常終了した。
