# R01-7b9241297fac の独立参照判定

Linux 6.8 の配布 LKMM 射影と RCU grace-period 契約では **範囲内に違反なし**。SC 対照でも同じ RCU 契約を用いて **範囲内に違反なし**。unlink 前のリンクを読んだ区間を終了させるか、その区間に unlink 済みリンクを観測させるまで、callback による回収は先行できない。

## 入力と境界

| 入力 | SHA-256 |
| --- | --- |
| [contract.md](../../../../benchmark/sealed/restart-01/R01-7b9241297fac/contract.md) | `d0308509aa2767ede4587a71021581770fd1b6a210f586c16e1acee3856f99d1` |
| [model.json](../../../../benchmark/sealed/restart-01/R01-7b9241297fac/model.json) | `6565aa38a263eed43b099b73faa7d1947fb1d53950d016e7d6a82ca6e80bb75c` |

公開済み区間 `[1,1]`、高さ 1、固定 sentinel、対象の参照数 1。reader、updater、callback 実行者は各 1。対象の unlink と callback は各 1 回まで。対象を再公開・再利用しない。対象への R2〜R5 のアクセスをそのまま観測し、`DELETED` を読んで対象を返さない分岐でも R2 と R3 のアクセスを数える。対象の回収は `C1` の記号イベントとして観測する。

## 全経路を覆う論証

`R1` の Acquire load が post-unlink の head を読めば、対象へアクセスする分岐に進まない。逆に `R2`〜`R5` が対象へアクセスするには、`R1` が初期 `tail_prev=target` を読まなければならず、すべてのアクセスは `R0`〜`R6` の同じ read-side 区間内である。

登録 `U6` に至る updater 経路では、`U2` がタグを付け、`U4` の成功 RMW が唯一の公開経路 `tail_prev` を head に置き換える。初期条件と唯一の writer のため別更新による CAS 競合はない。 `U5` が参照数を 1 から 0 にし、旧値 1 によって `U6` が callback を登録する。 `U6` より後の対象 grace period の完了が `C0` であり、その後にだけ `C1` が起きる。固定資料の非同期 `call_rcu` の unlink 例と同じ対応である。

対象 reader が grace period に先行する区間なら、grace period は `R6` を待つ。逆に `C0` が完了しても区間が終了していない場合、RCU の Memory-Barrier Guarantees により、grace period より前の unlink からその区間の開始へ順序が及ぶ。 `R1` はこの区間内の一貫した Acquire load なので、唯一の unlink 書込みより前の値 target を取得できない。従って、対象アクセスがあり、`C0` に先行する `R6` がないという組合せは成立しない。前者の `R1` がそもそも対象を読まない経路を含め、全接頭辞で `C1` による早期回収を排除できる。

SC 対照では、初期 target を読む `R1` は逐次順で `U4` の前であるため、その `R0` は callback 対象の grace period の開始にも先行する。 `C0` は `R6` を待ち、`C1` は `C0` に後続する。

## 参照資料と確認範囲

- Grace-Period Guarantee と Memory-Barrier Guarantees（64–117 行、480–512 行）を、read-side 区間の終了と unlink の可視性に適用した。非同期 `call_rcu` の例（1242–1282 行）を `U6`、`C0`、`C1` の対応に用いた。確認したファイルの SHA-256 は `d37529dfe96684c497ad363ae5a34e9c4262eaaf9608d03aecb58d5b32d7b7be`。 [固定 RCU Requirements](https://github.com/travis1829/linux/blob/5d8367899b229502628db00d76b65e490481dd89/Documentation/RCU/Design/Requirements/Requirements.rst)
- 固定 LKMM CAT の RCU 節（110–161 行）では grace period の順序を確認した。 `C0` は配布契約が指定する `call_rcu` の grace-period 完了である。確認した CAT の SHA-256 は `7a4dd2a8646d7ede296d9e6ef156a5b99e9d1176f35bddafa822086eb5be68e8`。 [Linux 6.8 LKMM](https://github.com/travis1829/linux/blob/5d8367899b229502628db00d76b65e490481dd89/tools/memory-model/linux-kernel.cat)

判定は配布モデルの分岐と固定の RCU 規則を使う静的な全経路の論証に基づく。
