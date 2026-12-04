# P1 公開候補の作成記録

評価側への記録。下記は有限抽出の入力または操作選択の記録で、独立確認の配布対象は各 snapshot ファイル。

| 対象 | 最初の設計 | 次の設計 |
|---|---|---|
| T04 | P1-7S6B は queued waiter の lock CAS を Acquire とした。 | P1-2Z4H は抽出 CAS の成功 ordering を Relaxed にした。 |
| T09 | P1-8A9J は NUMA の固定 predicate と3リンクの splice を用いる。 | P1-5V2F は分類値を使う固定 custom policy と、3番目のリンクに別の局所値を使う抽象状態遷移を組み合わせる。 |
| T05 | P1-4Q7R は copy と版の公開境界に Release store を使う。 | P1-9C3N は同じフェーズで Relaxed store を使う。 |
| T16 | P1-6K2D は front の SeqCst store、局所 callback の payload サンプル、back 世代を用いる。 | P1-3D6U は front の Release store を選び、局所 callback の観測を ID 保存に限定した。 |
| T10 | P1-3M8W は PopAll の tag を local list の長さとして引き渡す。 | P1-2G5Y は非空時の局所受領カウンタの加算を追加した。 |
| T12 | P1-5L1X は slot への付加数を退役時の調整数として用いる。 | P1-8F7A は局所集計関数を変更した。 |
| T13 | P1-4H9C は先行 scan で birth era と同じ予約を候補に含める。 | P1-7R2M は先行 scan の比較境界を変更した。 |
| T17 | P1-9W3D は観測した entry の index bits を返す。 | P1-6N4T は有限 index 表現の局所 decode を変更した。 |

公開予備実験への選定は、独立した §7.1 の判定と §7.3 の受入後に行う。P1-6K2D と P1-3M8W を先に引き渡した。その他はこの作成記録と切り離して個別に提供できる。
