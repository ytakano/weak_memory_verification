# restart-01 実装系列とトレーニング／テスト分割

対象の公式公開実装15件を2026-12-06 UTCの確認に基づき固定し、初回の抽出範囲で12系列に整理した。トレーニング7件・5系列、テスト8件・7系列。基準版、変異版、抽出モデル、ハーネスと派生物は、対応する原実装と同じ側に置く。 [対象台帳](targets.md) [系列の独立照合](family-review.md)

## 割付

| 対象ID | 対象 | 系列 | 割付 | 言語・環境 | 参照モデル | 性質 | 割付理由 |
|---|---|---|---|---|---|---|---|
| OS01 | Arctic | `arctic` | トレーニング | Rust | Rust atomics | 公開 | Rustの公開と128-bit atomicを公開点検に含める。 |
| OS02 | ShflLock | `queue-lock` | トレーニング | C | x86-TSO | ロック引継ぎ | キューの引継ぎを公開点検に置き、TCLocks・SynCordと同じ側で扱う。 |
| OS03 | Read-Log-Update | `rlu` | テスト | C | x86-TSO | 公開 | GNU C／x86-TSOのコピー選択を未見系列として評価する。 |
| OS04 | TCLocks | `queue-lock` | トレーニング | C＋x86-64 asm | x86-TSO | 公開 | 代理実行の完了通知を公開点検に加え、登録キューでの共有を考慮してShflLockと同じ側に置く。 |
| OS05 | IntervalVM | `interval-vm` | テスト | Linux C | Linux 6.8 LKMM＋RCU | 回収 | Linux 6.8のRCUを利用する区間探索・回収を未見系列に置く。 |
| OS06 | Silo | `silo-tuple` | テスト | C++ | x86-TSO | 版検査 | 固定tupleの版検査を未見系列に置く。 |
| OS07 | SynCord | `queue-lock` | トレーニング | Linux C＋eBPF policy | Linux 5.4 LKMM | 待機列 | ShflLock移植のpolicy変更を同じ側で扱い、Linuxの待機列を公開点検に含める。 |
| EX01 | scalloc | `scalloc` | トレーニング | C++ | C++ atomics | 所有権 | C++のatomicsとspan所有権を公開点検に含める。 |
| EX02 | Masstree | `masstree-leaf` | トレーニング | C++ | x86-TSO | 版検査 | nodeの版検査とcompiler／ISA契約を公開点検に含める。 |
| EX03 | Hyaline | `hyaline-crystalline` | テスト | C／C++ | C++／C atomics | 回収 | バッチ回収をCrystallineと同じ未見系列に置く。 |
| EX04 | Crystalline | `hyaline-crystalline` | テスト | C++ | C++ atomics | 回収 | Hyalineから派生したreservationと回収を同じ未見系列に置く。 |
| EX05 | General-purpose RCU | `formal-rcu` | トレーニング | Coq／Rocq | ORC11 | 回収 | ORC11の形式化と定理を公開点検に使う。 |
| EX06 | Cxlalloc | `cxlalloc` | テスト | Rust | Rust atomics | 所有権 | Rustの共有slab所有権を未見系列に置く。 |
| snmalloc | snmalloc | `snmalloc` | テスト | C++ | C++ atomics | キュー保存 | 現行MPSCキューのバッチ保存を未見系列に置く。 |
| wCQ | wCQ | `wcq` | テスト | C | C atomics＋x86 CAS2 | FIFO | helpingを含むFIFOを未見系列に置き、共通のatomicヘッダを持つ回収系と同じ側に置く。 |

## 系列の判断

- `queue-lock` はShflLock、SynCord、TCLocksをまとめる。SynCordはShflLockをLinux 5.4に移植し、待機列の並べ替えにpolicy hookを加える。TCLocksの依頼登録とShflLockはtail交換と前ノードのnext公開を共有する。依頼登録で使う同期マクロの本体が一致し、待機policyとinterposeの共通ヘッダは原バイトも一致した。 [ShflLockの待機処理](https://github.com/sslab-gatech/shfllock/blob/0f3273ecfb4311ef9722fbd4e0881c00740e9e66/ulocks/src/aqs.c#L337) [SynCordの移植記録](https://rs3lab.github.io/SynCord/docs/artifact.html#syncord-linux) [TCLocksの依頼登録](https://github.com/rs3lab/TCLocks/blob/bbfb9f00a12af51dff6ca291cb9829a82960c2ef/src/userspace/litl/src/komb.c#L300) [共有ファイルの照合](family-review.md)
- `hyaline-crystalline` は共有Git履歴と回収設計の派生に基づく。wCQとHyalineにはwide-CASヘッダの共有箇所がある。選択したHyalineOSELはCAS1経路、Crystalline-Lは `HRTracker` のatomic操作、wCQはリングとhelpingであり、抽出する状態遷移は別である。3件ともテスト側なので、CAS2等へ範囲を広げて関係が強まる場合も割付は同じ側に収まる。 [Crystalline-L/Wの追加コミット](https://github.com/rusnikola/wfsmr/commit/78eb03742a834892fbdbe76602f97cdcfa2ba42d) [HyalineOSELの実装](https://github.com/rusnikola/lfsmr/blob/64f944145184e8fb13c3ca12584f8f5ee7e6ff9c/hyaline/lfbsmro.h) [wCQのリング](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/wfring_cas2.h)
- SiloのMasstree依存は索引を通じたもの。Siloは取得後の固定tuple、Masstreeは固定leafの処理を抽出し、実行経路が共有する索引コードをSiloの入力へ含めない。IntervalVMと形式化RCUは前者がLinux RCUの利用者、後者がORC11上の独自のRCU実装であり、抽出する実装系列を分けた。 [Siloの索引依存](https://github.com/stephentu/silo/blob/cc11ca1ea949ef266ee12a9b1c310392519d9e3b/.gitmodules) [Siloのtuple](https://github.com/stephentu/silo/blob/cc11ca1ea949ef266ee12a9b1c310392519d9e3b/tuple.h) [IntervalVMの回収](https://github.com/travis1829/linux/blob/5d8367899b229502628db00d76b65e490481dd89/lib/interval_skiplist_rev.c#L82) [形式化RCUの実装案内](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/README-smr.md)
- ArcticとCxlallocは共通のRibbit依存の有無を設定まで照合した。Arcticの現行の既定構成では対象のpacked edgeに `portable-atomic` を使い、Ribbit依存は別の回収featureに限られる。Cxlallocの共有slab所有権は独自の遷移で扱う。残る対象同士については、類似する遠隔解放やRCU利用の契約と、実際に共有する実装を区別した。 [Arcticの機能設定](https://github.com/nwtnni/arctic/blob/00e054f01d82746c50e07f218b3f001a714602b9/Cargo.toml) [Cxlallocの取得経路](https://github.com/nwtnni/cxlalloc/blob/eba659a27ebd580cc72069dfb0bce625ef0580ca/cxlalloc/src/heap.rs) [系列の独立照合](family-review.md)

## 内訳と照合

HyalineはCライブラリを呼ぶC++トラッカーであるため、言語集計はC++に計上した。Linux Cとinline asmを含むCはCに計上した。メモリモデルの集計では方言やABIの前提を持つC／C++のatomicモデルをまとめ、Linux 5.4・6.8のLKMMを同じ区分に計上した。個別の契約は対象台帳に従う。

| 軸 | 区分 | トレーニング | テスト |
|---|---|---:|---:|
| 言語 | Rust | 1 | 1 |
| 言語 | C | 3 | 3 |
| 言語 | C++ | 2 | 4 |
| 言語 | Coq／Rocq | 1 | 0 |
| 参照モデル | Rust atomics | 1 | 1 |
| 参照モデル | x86-TSO | 3 | 2 |
| 参照モデル | Linux LKMM | 1 | 1 |
| 参照モデル | C／C++ atomics | 1 | 4 |
| 参照モデル | ORC11 | 1 | 0 |
| 性質 | 公開 | 2 | 1 |
| 性質 | ロック引継ぎ | 1 | 0 |
| 性質 | 待機列 | 1 | 0 |
| 性質 | 回収 | 1 | 3 |
| 性質 | 所有権 | 1 | 1 |
| 性質 | 版検査 | 1 | 1 |
| 性質 | キュー保存 | 0 | 1 |
| 性質 | FIFO | 0 | 1 |

予備の割付案は固定版の再照合でも成立したため採用した。Rust、C、C++と、Rust atomics、x86-TSO、LKMM、C／C++ atomicsが両側にある。キューロック3件は同じ側に置いたため、ロック引継ぎと待機列の性質はトレーニングに集中する。バッチ回収の派生系列はテスト側にまとめた。形式化RCU、キュー保存、FIFOは各1対象のため片側に限られる。

[対象候補一覧](../../weak_memory_top_conference_target.md)と[対象台帳](targets.md)の15件を照合した。15件すべてに1つの所属系列と1つの割付があり、系列の共通集合は空である。現在の判定は表の抽出範囲に適用する。Siloの索引、TCLocksの別ロック、Arcticの別回収方式などへ抽出を広げる場合は、境界から共有コードを再照合する。
