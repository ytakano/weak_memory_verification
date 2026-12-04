# 抽象イベントのRC11整合性

RがVまで読む有限実行で、可能な組 `(Rが読んだE, Rが読んだV)` は **(1, 17)** と **(3, 17)**。この二つには逐次一貫（SC）実行も存在する。

## 前提と記号

EとVは相異なる原子的な位置で、初期書込み `I_E` と `I_V` の値は0。WはVに17を書く `w_V` を行い、その後でEの期待値0を1にするstrong CASを一度試行する。成功時の読み `w_r` はAcquire、書込み `w_E` はReleaseで、`w_r → w_E` が `rmw` 辺となる。失敗時はAcquire読みだけが生じる。Fが0→2または1→3に成功したとき、その読み `f_r` と書込み `f_E` はともにRelaxedで、`f_r → f_E` が `rmw` 辺となる。Rの読みをそれぞれ `r_E`（Acquire）、`r_V`（Relaxed）とし、`r_E` が1か3のときだけ `r_E → r_V` が `sb` 辺となる。書込み元はここに列挙した初期書込みと各スレッドの書込みで尽くされる。 [RC11論文 §3.1–3.2](../../references/preflight/rc11/paper.pdf)

## 有限RC11での導出

1. **rfとmo。** 各読みは同じ位置・同じ値を持つ一意の書込み元を必要とする。Eの1を最初に生成できるのはWのCAS成功である。Eの3を生成するFの成功は1を読み、その書込み元は `w_E` となる。したがって、いずれの観測でも `I_E →rf w_r →rmw w_E` があり、Eが3の場合はさらに `w_E →rf f_r →rmw f_E` がある。各RMWの入力を書いたイベントは、その更新の `mo` 上で直前となる。入力元が更新と同一かそれ以後なら `rmw` の `sb` 辺が `rf` または `mo;rf` で戻り、coherenceに反する。入力元と更新の間に別の書込みがあれば `rmw ∩ (rb;mo)` が非空となり、atomicityに反する。Eが3の分岐では `I_E <mo w_E <mo f_E`。Fが先に0→2へ更新した分岐では、Wの0→1成功は成立せず、RがVを読む条件を満たさない。 [RC11論文 §3.1–3.2](../../references/preflight/rc11/paper.pdf)
2. **release sequenceとhb。** `r_E` が1を読む場合、書込み元はrelease書込み `w_E` 自身である。3を読む場合、書込み元 `f_E` は `w_E →rf f_r →rmw f_E` により `w_E` のrelease sequenceに入る。どちらもAcquire読み `r_E` に対して `w_E →sw r_E` が成立する。FのRelaxed更新を通る場合も `sw` 辺の始点は `w_E` である。よって `w_V →sb w_r →sb w_E →sw r_E →sb r_V` から `w_V →hb r_V` を得る。 [RC11論文 §3.2のrs・sw・hb](../../references/preflight/rc11/paper.pdf)
3. **Vのcoherence。** 初期化の `sb` とwrite-write coherenceから `I_V →mo w_V`。仮に `I_V →rf r_V` なら、`rb = rf⁻¹;mo` により `r_V →rb w_V`。これは `w_V →hb r_V →eco w_V` という自分自身への `hb;eco` 辺を作るため許されない。残るVの書込み元は `w_V` であり、`r_V` の値は17となる。 [RC11論文 §3.2の定義1・命題1](../../references/preflight/rc11/paper.pdf)

Fで同値を書き戻すRMWまで許す解釈でも、値1・3を生成した書込みから、その値を再度書くRMWへ `rf;rmw` をたどれる限り同じ結論になる。有限の厳密な `mo` では同値の書戻しだけで最初の1・3を作れず、途中の書戻しがすべてRMWならrelease sequenceが続く。別の通常書込みや、同じ数値を独立に生成できる第三の書込みを追加する場合は、書込み元とrelease sequenceを改めて検査する。

## 成立する実行とSCの確認

各行は初期化後の順序を表す。角括弧内のRMWは不可分とする。

| 観測 | SC順序の証人 | `r_E` の書込み元 | `r_V` の書込み元 |
|---|---|---|---|
| (1, 17) | `w_V → [w_r,w_E] → r_E → r_V → [f_r,f_E]` | `w_E` | `w_V` |
| (3, 17) | `w_V → [w_r,w_E] → [f_r,f_E] → r_E → r_V` | `f_E` | `w_V` |

両行でWはEの初期値0を読み、FはWが書いた1を読む。SC順序は `sb` を延長し、各読みの `rf` 元は同じ位置の直前の書込みとなる。この順序から `rf` と位置ごとの `mo` を置くと、各 `sb`・`sw`・`rf`・`mo`・`rb` 辺は前向きで、RC11のcoherence、atomicity、no-thin-airを満たす。元のモード指定にはSCアクセスもSCフェンスも含まれないため `psc` は空であり、訂正文が提案する `psc` の修正は上の導出に影響しない。 [RC11論文 §3.2](../../references/preflight/rc11/paper.pdf)・[RC11訂正文](../../references/preflight/rc11/corrigendum.html)

SC順序で `r_E` が1か3を返す場合も、WのRelease書込みが `r_E` より前となる。3を返す場合はその間にFのRMWが入る。Wのプログラム順とRの読み順を合わせると `w_V <SC r_V` で、Vの最新書込みは17となる。

## 検査手順

1. まずEを1または3に固定し、値の一致と各読みでの一意性に従って `rf` の候補を置く。位置ごとの `mo` を全順序とし、各成功RMWが直前の書込みを読むことを確認する。失敗したWにrelease書込みを置かない。
2. Eの `rf;rmw` 鎖をたどり、`w_E` のrelease sequenceに `r_E` の書込み元が入ることを確認する。そこから `sw` を置き、`(sb ∪ sw)⁺` に `w_V → r_V` があることを確認する。
3. Vの `rf` 元を `I_V` と `w_V` に切り替える。前者は `r_V →rb w_V` と `w_V →hb r_V` の閉路があり、後者は証人表の順序で全辺を照合できる。
4. SCでは証人表を初期化から順に走査し、読みごとの直近書込みと各RMWの不可分性を照合する。
