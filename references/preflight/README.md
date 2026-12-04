# 予備実験用の参照資料

主比較で扱う手法の仕様と制約を確認するための取得済み資料。取得元、取得日時、コミット（GitHub由来の資料）、SHA-256は [manifest.json](manifest.json) に記録した。これらは採用候補の資料であり、予備実験で実際に使うツールとソースの版を決めた際に照合する。

| 提供範囲 | 資料 | 確認する事項 |
|---|---|---|
| 全条件 | 採用した対象の契約・原言語の資料・参照モデル。保存済み資料は [Rust atomic](rust/atomic.html)、[Ordering](rust/ordering.html)、[RC11原論文](rc11/paper.pdf)と[訂正](rc11/corrigendum.html)、[wf_alloc](wf_alloc/README.md)、[awkernel_sync](awkernel_sync/README.md) | 各ケースのordering、参照モデルの定義、対象の契約と呼び出し側の前提 |
| A0 | 共通資料とrunnerが提供する読解・検索操作 | ソースと仕様を根拠に論証する。検証器の操作資料はA1〜A3の各条件に提供する |
| A1 | [Loom README](loom/README.md)、[探索設定の実装・文書](loom/model.rs.txt) | 計装対象、READMEにある未対応の挙動、探索設定と探索完了の意味 |
| A2 | [Miri-GenMC](miri/genmc.md)、[GenMC README](genmc/README.md)、[GenMCマニュアル](genmc/doc/manual/index.md)、[GenMC論文](genmc/paper.pdf) | MiriでのGenMC経路と実験的なRust/LLVM経路について、ビルド要件、入力、意味論、制約を確認する。Miri-GenMCの既知の正しさの問題、ループ境界、弱いCASのspurious failure設定を確認する |
| A3 | [Dat3M README](dartagnan/README.md)、[同梱のRC11 CAT](dartagnan/rc11.cat) | LLVM IR入力、CATとtargetの対応、ループ展開と結果の解釈。CATは読解用で、実行には採用コミットのツールと同梱ファイル一式を使用する |
| X14 | [半順序符号化](smt/partial-orders-cav2013.pdf)、[DartagnanのSMT符号化](dartagnan/leveraging-compiler-optimizations-tacas2021.pdf) | 直接SMTの定式化、A3との比較条件、実行候補と符号化の独立確認 |
| X15 | [SPIN公式マニュアル](spin/manual.html)、[TSO／PSOライブラリ](spin/weak-memory-library-jip2018.pdf)、[観測ロバスト性](spin/observational-robustness-popl2021.pdf) | Promelaの状態遷移、弱メモリの計装・変換、各研究のメモリモデルと検査対象 |

[静的解析の先行研究](papers/static-analysis.pdf)は計画作成側の参考資料。試行でエージェントが参照する資料は、runnerで提供範囲を明示したうえで予備実験終了時に固定する。対象リポジトリのREADMEは仕様確認の入口とし、ケースごとの契約とソースは採用コミットに対応させる。公開artifactに原本を同梱する場合は、各資料の配布条件を確認する。
