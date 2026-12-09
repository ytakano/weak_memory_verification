# Rocq・Iris の使用手順

Rocq 8.18.0 で試行内の `.v` ファイルを型検査する。Iris、stdpp、ORC11 と GPSL の汎用ライブラリを利用できる。 [Rocq リファレンス](https://docs.rocq-prover.org/v8.18/refman/) [Iris チュートリアル](https://gitlab.mpi-sws.org/iris/tutorial)

- ORC11 のメモリ順序と動作は `From orc11 Require Import mem_order.` などで読み込む。GPSL のプログラム構文や論理規則は `gpfsl.lang`、`gpfsl.base_logic`、`gpfsl.logic` にある。
- Iris の証明モードは `From iris.proofmode Require Import proofmode.` で読み込む。対象の性質、実行、初期状態、境界、外部の利用規律を、定理の仮定と結論に対応付ける。境界は証明する定理とモデルに記述する。
- 配布物に Rocq のコードと仕様がある場合、必要なソースモジュールが試行環境でコンパイルされる。試行で作成した定理の仮定は `Print Assumptions 定理名.` で確認できる。提出には定理名、証明、参照するソース箇所、使用した仮定を記載する。
- 実行ログには `coqc` と `coqchk -o` の結果が残る。終了値0の目印は `WMV_ROCQ_KERNEL_CHECK_OK`。試行が宣言した未証明の定数があれば、終了値2と `WMV_ROCQ_TRIAL_ASSUMPTION` が記録される。個々の定理について、ワークスペース内の宣言と依存した仮定を照合する。
