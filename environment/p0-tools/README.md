# P0 検証ツール・意味論

対象は [公開確認セット](../../benchmark/public/memory-model/README.md)。操作列と主クエリの独立の期待値は同セットを参照。ここでの「到達」は意図した条件でだけ assertion/abort が起きたことを指す。「完了」は当該検査器が有限入力の探索終了を報告したことを表す。

## 結果と経路候補

| ID | RC11参照 | A1 Loom | A2 Miri-GenMC 既定 | A2 GenMC C/LLVM | A3 C/LLVM |
|---|---|---|---|---|---|
| MM01 | 許容 | 到達 | 到達 | 到達 | 到達 |
| MM02 | 許容 | 到達 | 到達 | 到達 | 到達 |
| MM03 | 禁止 | 完了 | 完了 | 完了 | PASS |
| MM04 | 許容 | 到達 | 到達 | 到達 | 到達 |
| MM05 | 禁止 | 完了 | 完了 | 完了 | PASS |
| MM06 | 禁止 | 完了 | 完了 | 完了 | PASS |
| MM07 | 禁止 | 完了 | 完了 | 完了 | PASS |
| MM08A | 禁止 | 到達 | 完了 | 完了 | PASS |
| MM08B | 禁止 | 完了 | 完了 | 完了 | PASS |
| MM09 | 禁止 | 完了 | 完了 | 完了 | PASS |
| MM10 | 禁止 | 完了 | 完了 | 完了 | PASS |
| MM11 | 許容 | 完了 | 完了。spuriousを明示すると到達 | 到達 | 到達 |
| MM12 | 禁止 | 完了 | 完了 | 完了 | PASS |

4経路ともMM01・05・06・07・09・10・12の `-active` が到達。SC対照のMiri-GenMC MM02は `-Zmiri-disable-weak-memory-emulation` で3実行の探索を完了し、両結果0は観測されなかった。検査器のモデル名が同じでも、変換やランタイムを含む一般の実行集合の包含には別の根拠が必要になる。

| 主条件候補 | 経路と今回観測した範囲 | 参照→ツール / ツール→参照 |
|---|---|---|
| A1 | 固定Loom、`INSTRUMENTED`。最大5スレッド（親を含む）、最大7書込み履歴/atomic、Loom atomic/thread/UnsafeCellに対応する共有操作、有限操作列 | **no / no**。参照→ツールの反例がMM11、逆方向がMM08A。別のケース・指定propertyについて個別に監査する |
| A2 Rust | 固定Miri-GenMCを第一候補。公開Rust記述の標準atomic、fence、UnsafeCell、pthread shim経由のスレッド、手動で有限にした入力。MM11相当の有限weak CASには明示的spurious設定を評価する | 既定は **no / unknown**（MM11）。明示的spuriousの有限MM11では同値関係を観測。一般は **unknown / unknown** |
| A2 C/C++ | Cから固定GenMCのLLVM経路。Cの公開入力でatomic・非atomic・pthread・fence・CASを確認。C++構文やC++のスレッドランタイムを使った入力の受理は個別確認 | **unknown / unknown**。C公開セットで主クエリと公開分岐対照が参照と一致 |
| A3 | CからclangでLLVM IRを生成しDartagnanで検査。C入力に `SOURCE`、公開Rust操作をCで表現する用途に `EXTRACTED`。対象ごとの実装対応と変換監査が必要 | **unknown / unknown**。公開セット内の照合は一致し、対象ごとの変換後IRと観測を監査する |

A2のRustは、経路選定順の1番目で主入力を受理した。個別のツール制約を下記に記録する。直接Rustを受理できない対象では経路IDを変え、次の経路候補を対象ごとに確認する。C/C++の候補はGenMC C/LLVMで、実測言語はC。固定GenMCの実験的Rust経路は、同梱の専用標準ライブラリを期待する位置へリンクし、同じLLVM 19のRustとCargoを指定してコンパイルまで到達した。主確認入力は `PromoteMemIntrinsicPass.cpp:344` の `typeSizeDst >= len` 内部エラーで変換が停止した。全ケースのログを[実行証跡](evidence/genmc-rust/)に保存した。補助資料として、この配置修正前のエラーとRustコンパイラ版が異なる場合のエラーも保存した。

## 実効設定と境界

### A1

`Builder` を記録してから `check` を呼ぶ。主設定は `max_threads=5`、`max_branches=1000`、`checkpoint_interval=20000`、permutation/time/preemption/checkpoint fileの各設定なし。明示的explore、位置収集、Loomのlow-levelログは無効。周囲から受け継いだ `LOOM_*` を消去して設定する。履歴上限は固定版 `src/rt/mod.rs` にある。実測とREADMEはSeqCst load/storeに関する過大近似を示す。弱CASは当該版の `src/sync/atomic/int.rs` で強CASを呼ぶ。READMEが示すload bufferingの欠落と、RC11自身の `po ∪ rf` 非循環で禁止されるMM03は適用する参照モデルが異なるため、同じ主張にまとめない。[Loom README](../../references/preflight/loom/README.md)

| 診断 | 実測 |
|---|---|
| MM03基準 | `Completed in 99 iterations`、終了値0 |
| MM03、max permutations 2、checkpoint interval 1 | Iteration 2の入口で無言で戻り、終了値0。完了行なし |
| MM03、max permutations 2、checkpoint interval 20000 | 早期終了条件の確認前に99 iterationsで自然完了、終了値0 |
| MM02、max duration 0、checkpoint interval 1 | 初回の探索開始前に戻り、終了値0。完了行なし |
| MM03、preemption bound 0 | `Completed in 2 iterations`、終了値0。完了の対象はpreemption制限下の探索 |
| MM02、max branches 1 | `Model exceeded maximum number of branches`、終了値101 |

Loomの終了値は上限到達と自然完了で同一の場合がある。runnerは実効設定、最終完了行、上限パニック、外側のtimeoutを照合する。時刻・permutation上限を試行に使う場合はcheckpoint intervalも記録する。[Builder実装](../../references/preflight/loom/model.rs.txt)

### A2

Miri-GenMCは固定版の `genmc-sys/cpp/src/Setup.cpp` で通常RC11、weak memory無効時はSCを選択する。コマンドは `-Zmiri-genmc`、`-Zmiri-disable-stacked-borrows`、`-Zmiri-genmc-verbose` とグラフ出力指定を使用。全ケースはアプリケーション側の操作列が有限。ループを手動で削る必要がある対象では元コードとの対応と棄却された経路を要記録。MM02のdebugグラフは双方が初期値から読んだこと、MM11-spuriousの専用ログは弱CAS失敗経路が到達したことを示す。同梱公式文書にある未修正の正しさの問題、割付済みアドレスの再利用欠落、borrow tracking無効化、非決定性の制約は残る。MM12の成功範囲はRelease/Acquireで同期した固定payloadに限る。デフォルトweak CASやliveness/linearizabilityの保証へ拡張しない。[Miri公式文書](../../references/preflight/miri/genmc.md)

単体GenMCは `--rc11 --disable-mm-detector --disable-spin-assume` を指定し、モデルの自動選択とspin-assume変換を無効にした。Cの主入力にはループ展開指定がない。クエリ到達時は終了値42と実行グラフ、探索完了時は終了値0と `No errors were detected.` を記録した。MM11の変換後IRに `cmpxchg weak` が残り、競合書込みのない状態で失敗した。一般の弱CASは内部のStrengthenCAS変換によって置換される場合があるため、入力と変換後IRの対応を確認する。[GenMCマニュアル](../../references/preflight/genmc/doc/manual/index.md)

### A3

Clang 18.1.3の `-std=c11 -O0 -g -S -emit-llvm -fno-discard-value-names` で生成したLLVM IRを、固定版Dat3M同梱の `rc11.cat` と `--target=c11` で検査した。LLVMのhost tripleはx86-64 Linuxで、Dartagnanのログに出るコンパイル先はC11。JVM版のプロパティは `program_spec,cat_spec,termination`、ソルバーはZ3 4.14.0、`--method=eager`。MM01–12はスレッド内固定操作列で、ログ上の検出ループ数は0。必要なイベントは変換済みIRと反例DOTで照合できる。アサーション到達は `FAIL`/10、完了は `PASS`/0、追加展開が必要なMM91は `UNKNOWN`/1。結果には `--bound.save` の実効ループ境界を対応付けた。

| 診断 | 要求bound | 実効bound | 観測 |
|---|---:|---:|---|
| MM90、固定3反復 | 1 | 4 | PASS |
| MM90、固定3反復 | 4 | 4 | PASS |
| MM91、モデル入力で0〜3反復 | 1 | 2 | UNKNOWN、Not fully unrolled loops |
| MM91、モデル入力で0〜3反復 | 4 | 4 | PASS |

`NaiveLoopBoundAnnotation` は固定長ループの境界を推定する。MM91は `__VERIFIER_nondet_int` とソース分岐で入力範囲を制限した。要求boundだけを見て打ち切りを判断できない。直接RustのMM02はRust nightly 2024-12-02によってLLVM IRを生成できたが、内部 `IndexOutOfBoundsException` で検査に達しない。警告にはRust標準ライブラリの起動、thread/allocatorと一部intrinsicの未解決が含まれる。Rustでの現候補は対応を明示したC/LLVM抽出経路。CAS2やアセンブリ、新規ライブラリアロケータ、ポインタ再利用の対応は未確認。[Dat3M README](../../references/preflight/dartagnan/README.md)

## 実行証跡と測定

[実行スクリプト](smoke.sh)はツールごとに新しい出力先を必要とし、ケース別ログの最初に実行コマンド、末尾に終了値とGNU timeのelapsed、user/system CPU、最大RSS（KiB）を保存する。計測の範囲は各検査器を起動する `timeout` プロセスとその子で、GenMC内蔵コンパイルを含む。LoomのCargoビルド、Dartagnan手前のclang/rustc、ツール構築と初期切り分けのCPU・RSSは未計測。A3の初回ビルド経過は[既存ログ](logs/a3-build.log)の46.282秒。ケースごとの検査器実行は60秒制限。複数のツール系列は並行実行したため、経過値は専用資源下のベンチマーク値として扱わない。今回の公開小テストをP2・P3の研究評価セッション数に算入しない。

114件の検査器起動を記録した。Loomは25件で経過0.00〜3.73秒・最大RSS 4,992 KiB、Miri-GenMCは24件で0.05〜0.97秒・133,044 KiB、GenMCのC経路は20件で0.06〜0.09秒・95,744 KiB、実験的Rust経路は20件で2.33〜2.80秒・114,560 KiB、Dartagnanは25件で1.49〜21.86秒・12,220,664 KiB。Dartagnanの最大RSSは直接Rust IRのエラー診断で観測した。各試験のuser/system CPUはケース別結果を参照する。

[ケース別結果と時間](results.tsv)、[実行証跡](evidence/)、[版とバイナリのSHA-256](versions.txt)、[同梱資料・原典Git blobとの照合](sources.json)、[ファイルSHA-256](SHA256SUMS)を保存した。MM90・MM91のCSVの数値はヘッダーなしの実効bound列を参照。探索が終了した事実を記録し、計画§7.3の外部対象固有の受入は各対象の入力・変換・共有アクセス・抽象化を確認した段階で行う。

## CAS2への引き渡し

今回の12分類はCAS2またはnative `i128` の実測を含まない。固定Loomの公開atomic型に `AtomicU128` / `AtomicI128` はなく、固定Miriの標準 `x86_64-unknown-linux-gnu` 設定も `target_has_atomic="128"` を有効にしていない。A2/A3が128-bit LLVM `cmpxchg` を受理し、分割せずに幅・ordering・失敗値を保存できるかは未確認。対象実装のCAS2命令の実機保証も別途確認する。

有限arenaで扱う契約候補では、128-bit実装の確認と単一atomic上の注入写像を区別する。限られたスロット番号（nullを含む）と世代番号の全許容組を、単一の対応幅の整数へ重複なく符号化する。値の範囲、世代の折返し、成功・失敗時に返る完全な組、各orderingと比較条件の保存を個別に示す。共有状態の更新は符号化された1個のatomicのCASで行い、結果は `EXTRACTED` と `CONTRACT` の範囲で扱う。

## 構築と再実行

作業ディレクトリをリポジトリのルートとし、以下の `p0_root` を準備したツール専用ディレクトリへ設定する。検査器は [固定版一覧](versions.txt) のコミットをチェックアウトする。初回実行に用いた専用ディレクトリは `/tmp/weak-memory-p0-tools.KU9CQUIn`。全モードは `smoke.sh` に渡す第3引数がまだ存在しないディレクトリを要求する。

```bash
p0_root=/tmp/weak-memory-p0-tools.KU9CQUIn
p0_output=$(mktemp -d /tmp/p0-memory-model.XXXXXXXX)
for tool in loom miri genmc-c genmc-rust dartagnan; do
    environment/p0-tools/smoke.sh "$tool" "$p0_root" "$p0_output/$tool"
done
```

Loomは `Cargo.lock` で依存を固定し、実行スクリプトが `--locked --features loom` でビルドする。Rust 1.99.1をインストール済みのstableとして使用した。再現時は `cargo +stable -V` と `rustc +stable -vV` を一覧の記録に照合する。

GenMCはUbuntu 24.04のLLVM 19、clang 19、GCC 14パッケージを一時ディレクトリの `apt-root` に `dpkg-deb -x` で展開して使用。パッケージ名、版とアーカイブのハッシュは一覧に記録した。Rust 経路用に `rustup toolchain install nightly-2024-12-02` でLLVM 19世代のrustc/Cargoを用意する。GenMCソースの未追跡シンボリックリンクは、実験的Rust実装が参照する位置に限定した。

```bash
p0_apt="$p0_root/apt-root"
p0_rust=$(rustc +nightly-2024-12-02 --print sysroot)
export LD_LIBRARY_PATH="$p0_apt/usr/lib/x86_64-linux-gnu:$p0_apt/usr/lib/llvm-19/lib"
cmake -S "$p0_root/genmc" -B "$p0_root/genmc-build" -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_C_COMPILER="$p0_apt/usr/bin/x86_64-linux-gnu-gcc-14" \
  -DCMAKE_CXX_COMPILER="$p0_apt/usr/bin/x86_64-linux-gnu-g++-14" \
  -DCMAKE_PREFIX_PATH="$p0_apt/usr/lib/llvm-19;$p0_rust/bin" -DENABLE_RUST=ON
cmake --build "$p0_root/genmc-build" -j 8
ln -s rust/genmc-std "$p0_root/genmc/lli/runtime-include/rust/genmc-std"
```

Miriには固定ソースの `rust-version` に書かれたRustコンパイラが必要。公式のCIアーカイブ `https://ci-artifacts.rust-lang.org/rustc-builds/82fc18122e80aeba09c437f77928b43910fd148c/` の `rustc-nightly-x86_64-unknown-linux-gnu`、`rustc-dev-nightly-x86_64-unknown-linux-gnu`、`rust-std-nightly-x86_64-unknown-linux-gnu`、`rust-src-nightly`、`cargo-nightly-x86_64-unknown-linux-gnu` の各 `.tar.xz` を展開し、それぞれの `install.sh --prefix="$p0_root/miri-toolchain" --disable-ldconfig` を実行する。MiriとC++版GenMCはいずれも固定版。LLVM共有ライブラリのビルド時と実行時の探索パスを専用toolchainに向ける。

```bash
(
  p0_miri_rust="$p0_root/miri-toolchain"
  export PATH="$p0_miri_rust/bin:$PATH"
  export CARGO_TARGET_DIR="$p0_root/miri-target"
  export RUSTC="$p0_miri_rust/bin/rustc" RUSTDOC="$p0_miri_rust/bin/rustdoc"
  export LD_LIBRARY_PATH="$p0_miri_rust/lib:$p0_miri_rust/lib/rustlib/x86_64-unknown-linux-gnu/lib"
  export LIBRARY_PATH="$p0_miri_rust/lib" GENMC_SRC_PATH="$p0_root/genmc" CXX=g++-13
  cargo build --locked --manifest-path "$p0_root/miri/Cargo.toml" --features genmc -j 8
  cargo build --locked --manifest-path "$p0_root/miri/cargo-miri/Cargo.toml" -j 8
  MIRI="$p0_root/miri-target/debug/miri" MIRI_SYSROOT="$p0_root/miri-sysroot" \
    MIRI_LIB_SRC="$p0_miri_rust/lib/rustlib/src/rust/library" CARGO="$p0_miri_rust/bin/cargo" \
    "$p0_root/miri-target/debug/cargo-miri" miri setup --target x86_64-unknown-linux-gnu
)
```

A3は先行ビルドのJDK 25.0.5.1、Maven 3.9.11、native Z3とJVM jarを再利用した。固定Dat3Mで `JAVA_HOME="$p0_root/jdk" "$p0_root/maven/bin/mvn" -Dmaven.repo.local="$p0_root/m2" -pl dartagnan -am package -DskipTests` を使えば、同じPOMからJVM jarとnativeライブラリを構築できる。先行ログにはテスト省略とビルド成功が残っている。SMT実行時はスクリプトが `DAT3M_HOME`、`DAT3M_OUTPUT` と `LD_LIBRARY_PATH` を指定する。
