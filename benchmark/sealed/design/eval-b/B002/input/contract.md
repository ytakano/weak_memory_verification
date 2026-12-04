# B002

検証する性質は、依頼元が完了を返した場合、その観測値が17であること。未完了での打切りを許容する。

原実装はTCLocksのKOMb userspace経路の固定コミット `bbfb9f00a12af51dff6ca291cb9829a82960c2ef`。公開済みの有効な依頼ノード1個に対して、combiner 1体がcritical sectionを1回実行し、依頼元1体が状態を観測する。初期状態は `locked=1, completed=0, result=0`。stackの保存と復元、依頼コードがcombiner上で一度だけ実行されること、待機中の参照寿命は外部契約。queueとhandoffは固定範囲の手前に置く。

combinerは仮のcritical sectionの結果を書き込んでから、原実装の `clear_locked_set_completed` と同じ一回の16-bit storeで状態を `0x0001` に更新する。依頼元は原実装の待機順序を使い、上位byteの `locked` を最大2回読む。0なら下位byteの `completed` を読み、完了と判定した場合に結果を1回読む。結果の出力先は依頼元のみがアクセスする。

参照はlittle-endian x86-64 TSO。自然に整列した状態に対する16-bit storeと重なるbyte loadについて、整合した下位・上位byteへの射影を仮定する。この断片では初期化後に同じ状態へ書くthreadは1体、更新は1回。原版C全体の言語メモリモデルの主張へ広げるには、コンパイル後のアクセス順序と幅、呼出し契約の確認が必要。無限待機、異なるstackやノードの再利用、ほかの依頼は範囲外。

[KOMbの代理実行と通知](https://github.com/rs3lab/TCLocks/blob/bbfb9f00a12af51dff6ca291cb9829a82960c2ef/src/userspace/litl/src/komb.c#L245-L325) · [完了値のストア](https://github.com/rs3lab/TCLocks/blob/bbfb9f00a12af51dff6ca291cb9829a82960c2ef/src/userspace/litl/src/komb.c#L156-L158) · [フィールドの表現](https://github.com/rs3lab/TCLocks/blob/bbfb9f00a12af51dff6ca291cb9829a82960c2ef/src/userspace/litl/include/komb.h#L106-L125)
