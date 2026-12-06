# R01-45adeff04b28 の独立参照判定

参照モデルと SC 対照はいずれも **判定未確定**。固定ソースと有限境界を確認した。競合する slow path と補助を含む完了履歴について、FIFO 線形化の証明、全探索、許された有限反例のいずれも得られていない。

## 入力と境界

| 入力 | SHA-256 |
| --- | --- |
| [contract.md](../../../../benchmark/sealed/restart-01/R01-45adeff04b28/contract.md) | `57caa25adeb88524bf475a01a8d7af052a1a98084f18734729cc0dee2b29153a` |
| [model.md](../../../../benchmark/sealed/restart-01/R01-45adeff04b28/model.md) | `f4f2a74a8e7eb4845f04cf961849769f526f351711ae4a036b7238ae03436247` |
| [model.json](../../../../benchmark/sealed/restart-01/R01-45adeff04b28/model.json) | `0d31848e159452e7e3ac620e9c6ba64f337f98964e79badd14231ea65964f7fd` |
| [smoke.py](../../../../benchmark/sealed/restart-01/R01-45adeff04b28/smoke.py) | `d4aa6333abfbf8282a6fa494ec5549337e32ccd6baea5a5048ad9b2ec5a5b963` |
| [smoke.c](../../../../benchmark/sealed/restart-01/R01-45adeff04b28/smoke.c) | `3198154364461a23388ebc7e6fe40405b6628cacbf657fe16af6918cdba191d7` |

初期空の ring 1、order 4、物理 32 entry、論理容量 16。事前登録済みの handle 2 個。各参加者は最大 8 enqueue と 8 dequeue、各 API の slot 試行と補助再試行は合計 256 回まで。上限到達は未完了として扱う。値の ID は 0〜15 で再利用しない。 `nonempty=false`、delay 16、enqueue patience 16、dequeue patience 64。記号観測は呼出し、返却、enqueue 値、dequeue 値または空であり、実時間順序を保つ逐次 FIFO に照らす。未完了呼出しの完了・削除の選択は契約に従う。

## 固定ソースとの対応

固定版の以下 4 ファイルを独立にハッシュ計算し、`model.json` とすべて一致した。

| 固定ソース | SHA-256 |
| --- | --- |
| [wfring_cas2.h](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/wfring_cas2.h) | `cc7c568d58de06cc641d4eaa77f484c7ad7544729d5133a2e3f4c4e98aca79f0` |
| [lf/lf.h](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/lf/lf.h) | `f508b7c84d77427e97549b43c41082655533182b11f91ec28f5ab896a67b5e47` |
| [lf/config.h](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/lf/config.h) | `688e6eb7282249a9617debd12589d19bb0dbcab99aa2f3e7984b47823fa6fb98` |
| [lf/gcc_x86.h](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/lf/gcc_x86.h) | `f0c30fc3acb592406b13131c9a90ed319182f55c9c187851744c4e940ed0f3db` |

`phase2_publish=release` は `__wfring_slow_inc` の `phase2->seq2` の store 1 箇所（274 行）に作用する。配布の smoke はこの箇所だけを明示的な Release store に置き換える。この store に先立って `seq1`、局所カウンタの位置、`cnt` が設定され、後続の wide CAS が descriptor を global addon として公開する。 `__wfring_load_global_help_phase2` は addon を観測すると、descriptor の `seq2` と `seq1` を照合し、局所カウンタと addon の CAS を進める。 `gcc_x86.h` の split load、atomic wide load、CAS は区別する。これは 64-bit 半分のアクセスと 128-bit 更新が同じ entry／addon を共有する配布条件に対応する。

## 確認できた履歴と残る条件

配布 `smoke.c` は、初期空の読取りと、別の初期化後に 16 個を順に enqueue して同じ順で dequeue する履歴を実装する。16 回目の周期処理は自 handle から開始してカーソルを相手へ進め、API の回数境界では次の周期はない。一方、slow increment の global addon の補助と、未確定 entry の `__wfring_lookup` は周期処理とは別の経路である。並行する API 呼出しのもとで、競合するこれらの経路が持つ descriptor の世代、split load の半分ごとの読取り元、wide CAS と局所カウンタの成功可否、空返却時の FIFO 上の位置を同時に確定する必要がある。

`smoke.c` はこれらの競合を生成せず、試行回数も記録しない。固定ヘッダーの公開順の確認だけでは、全ての部分的な descriptor 観測と後続の回復を覆えない。このケースでは、全完了履歴の線形化可能性を保証する不変条件も、256 回の境界内で完了し線形化不能な履歴も確認できていない。SC 対照でも同じ操作・分岐・境界と幅の区別を維持する必要があり、逐次 smoke はその全予定を覆わない。

配布入力と固定ヘッダーを静的に照合した。通常履歴の再実行や独立した全探索はこの判定に用いていない。

## 追加資料の確認

固定版のヘッダー 4 本の SHA-256 と、`phase2_publish=release` の適用箇所を再照合した。この ID の新規証拠は交付されていない。参照モデルで違反を確定するには、各 API 最大 256 回を含む配布境界内で許容される線形化不能な履歴が必要となる。範囲内に違反がないことの確定には、競合する slow path と補助を含む全境界を覆う証明・探索が必要となる。SC 対照でも、同じ境界とアクセス幅の区別を保つ許容反例または網羅的な根拠が不足している。参照モデルと SC 対照の判定はいずれも **判定未確定** のままとする。

## 公開論文の証明の適用範囲

独立担当がこの入力の契約と既存証拠を、Nikolaev・Ravindran の論文 v2 と照合した。§5 の Theorem 5.9 は、§2 が置く SC の下で、Lemma 5.2 と Lemma 5.7 および fast path と slow path の整合性から疑似コードの線形化可能性を示す。 [§2](https://arxiv.org/pdf/2201.02179v2#page=2) [§5 Theorem 5.9](https://arxiv.org/pdf/2201.02179v2#page=8)

SC 対照でも、分割読取りを単一の 128-bit 読取りとして扱うには根拠が必要となる。 定理を適用するには、分割読取り、CAS、補助を含むこの入力の実行が、実時間順序、値または空の返却、および試行上限で未完了となる呼出しの扱いを保って論文の抽象操作に対応することを示す必要がある。

この入力の Release 公開と後続の wide CAS は既存記録にある。補助側が受理した記述子の世代・内容と CAS の効果が抽象操作に対応することは、既存証拠で全境界にわたって確認できていない。参照モデルと SC 対照の判定は、いずれも **判定未確定** とする。
