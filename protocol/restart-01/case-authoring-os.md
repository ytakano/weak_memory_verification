# restart-01 OSケース作成記録

対象台帳と確定分割に従い、固定ソースの操作を有限イベントに対応付ける。表の版の対応と弱化箇所は作成・統括側で管理する。 [対象台帳](targets.md) [確定分割](families-and-split.md) [一次資料・固定原本](source-review-os.md)

## OS01

- 固定版 `00e054f01d82746c50e07f218b3f001a714602b9`、系列 `arctic`、トレーニング。変更なし版 [R01-9b404dcadd0a](../../benchmark/public/restart-01/R01-9b404dcadd0a/contract.md)、弱化版 [R01-69fc33c65613](../../benchmark/public/restart-01/R01-69fc33c65613/contract.md)。
- 入力確認前に弱化を登録する。抽象モデルの親edge置換イベント `W8` の成功時orderingを `AcqRel` から `Acquire` へ変更する。失敗時 `Acquire`、強CAS、比較値、書込み値を維持する。新ノードの初期化を後続のlookupへ公開するrelease成分を調べるために選んだ。
- `W0/R0` は固定親edgeのAcquire読取り、`W1–W4` は旧ヘッダーと3子edgeのfreeze、`W5–W7` はコピー・Acquire fence・新ノード初期化、`W8–W9` は親edge CASと退役を表す。`R1–R3` は選択したノードのヘッダーと子edgeを使うlookupを表す。 [更新とlookup](https://github.com/nwtnni/arctic/blob/00e054f01d82746c50e07f218b3f001a714602b9/src/concurrent/map.rs#L1148) [freezeと置換](https://github.com/nwtnni/arctic/blob/00e054f01d82746c50e07f218b3f001a714602b9/src/raw/node.rs#L623) [コピーとAcquire fence](https://github.com/nwtnni/arctic/blob/00e054f01d82746c50e07f218b3f001a714602b9/src/raw/node.rs#L120) [探索](https://github.com/nwtnni/arctic/blob/00e054f01d82746c50e07f218b3f001a714602b9/src/raw/cursor.rs#L134)
- 取得したGitHub Contents APIの原バイトをSHA-256で照合した。`src/concurrent/map.rs` は `a63bc99a47785cdc4b471043d00fff8c238f614b2f0efbd507f2f90fa6c8aa62`、`src/raw/cursor.rs` は `791f21a11429bb590c47b07582e4575595bb448126f888b2502e1cbbfffd5cad`、`src/raw/node.rs` は `9b335da24b6bb81ecf11154983292948f0c67f2e342bbf9e626d0dfb5fbaf02f`、`src/sync.rs` は `e99b1645ca63024cffd48af3137c40c2e830fcaa459b5753e5e23acd524976c6`。freezeの追加照合に用いた `src/raw/edge.rs` は `e8b210bd9cdf86020589cc1cda4bbffbd7675a59afeb51f3c283ba38fe366958`、`src/raw/node/node_3.rs` は `cffabb9e9629bbd35550b5515df9213e291a501eee3b2b9b094cfbfe8d17d7a3`。
- 両入力を `python3 -B -m json.tool model.json` で読込み、共通契約のバイト一致と `W8` の成功順序の単一差分を照合した。旧ノードのlookupを完了してから置換を成功させて退役を登録する経路を、両入力で照合した。新ノードの利用は有限の初期化先行性を観測する。

## OS03

- 固定版 `ae47f5b7d13f31909209f2c20bf1187055794934`、系列 `rlu`、テスト。対象は1 writer・2 reader、初期値0の元オブジェクトとログ各1、各reader節1回、更新1回、ログの再利用と回収を延期する。 [初回契約と原本](source-review-os.md#os03)
- 検査前に登録する弱化箇所は、`rlu_sync_and_writeback` の `FETCH_AND_ADD(&g_rlu_writer_version, 1)` に対応する `W9`。GNU Cの全メモリに対する発行順制約を、通常のpayloadストアに対して制約を追加しない指定へ弱める。x86-TSOのlocked RMW、グローバルversionの加算、参照モデルの他の規則は共通。writerの初期化済みログをversionで公開する境界なので選定した。これはモデル上のコンパイラ順序の比較であり、特定のコンパイラで生じる命令列は実験条件に含まない。 [version公開](https://github.com/rlu-sync/rlu/blob/ae47f5b7d13f31909209f2c20bf1187055794934/rlu.c#L549-L577) [同期マクロ](https://github.com/rlu-sync/rlu/blob/ae47f5b7d13f31909209f2c20bf1187055794934/rlu.c#L87-L92)
- 変更なし版 [R01-cd46f75e18b6](../../benchmark/sealed/restart-01/R01-cd46f75e18b6/contract.md)、弱化版 [R01-d8d4cd90e8b0](../../benchmark/sealed/restart-01/R01-d8d4cd90e8b0/contract.md)。`W0–W1` と `R0–R2` は局所versionを設定する `rlu_register_thread` と `rlu_reader_lock`、`W3–W7` は `rlu_try_lock` のヘッダー初期化・コピー位置CAS・payloadコピーと呼出し元の更新。`W8a–W16` は `rlu_reader_unlock` からwrite-set公開、quiescence、書戻しとcommit version公開に至る。`R3–R6` は `rlu_deref_slow_path` のログ位置・owner・versionの選択、値の読取りと節終了。 [ログ位置とコピー](https://github.com/rlu-sync/rlu/blob/ae47f5b7d13f31909209f2c20bf1187055794934/rlu.c#L905-L934) [quiescence](https://github.com/rlu-sync/rlu/blob/ae47f5b7d13f31909209f2c20bf1187055794934/rlu.c#L467-L531) [節の開始とログ選択](https://github.com/rlu-sync/rlu/blob/ae47f5b7d13f31909209f2c20bf1187055794934/rlu.c#L752-L848)
- 保存した契約の一致、JSON読込み、`W9.order` だけの意味差分を確認した。両入力で各1節の通常履歴を記号再生し、旧readerが元の値0を返す経路、新readerがログから更新値1を返す経路、元の値への書戻し、リンク解除とcommit version更新に到達した。GNU C側の順序は入力に記載した有限射影を使った。参照判定はその射影とx86-TSOの組合せについて行う。

## OS05

- 固定版 `5d8367899b229502628db00d76b65e490481dd89`、系列 `interval-vm`、テスト。reader・updater・callback各1、公開済み高さ1の区間 `[1,1]` 1件、固定sentinel、参照数1。対象は `__isl_remove` が隣接関係を受け取るRMW経路。 [初回契約と原本](source-review-os.md#os05)
- 変更なし版 [R01-7b9241297fac](../../benchmark/sealed/restart-01/R01-7b9241297fac/contract.md)。`R0–R6` はRCU区間内の `__isl_find_node` と利用、`U1–U4` は `isln_set_tag` のAcquire読取りと成功時full CAS、prevのAcquire読取りと成功時full unlink CAS、`U5–U6` は参照数1からのRelease減算と `call_rcu` 登録。`C0–C1` はgrace period完了と抽象ノードに対するdestructorの観測。 [探索](https://github.com/travis1829/linux/blob/5d8367899b229502628db00d76b65e490481dd89/lib/interval_skiplist_rev.c#L1036-L1063) [削除](https://github.com/travis1829/linux/blob/5d8367899b229502628db00d76b65e490481dd89/lib/interval_skiplist_rev.c#L1466-L1505) [リンク操作](https://github.com/travis1829/linux/blob/5d8367899b229502628db00d76b65e490481dd89/include/linux/interval_skiplist_rev.h#L199-L211) [最終参照とcallback](https://github.com/travis1829/linux/blob/5d8367899b229502628db00d76b65e490481dd89/lib/interval_skiplist_rev.c#L82-L109)
- JSONを読み込み、対象を取得する経路、DELETEDタグを読んで対象を返さない経路、unlink後にsentinelへ進む経路を記号再生した。各経路で最終参照の減算、callbackの登録、readerの区間終了後のcallbackへ到達した。grace periodとLKMM上のリンク観測の関係は参照判定の対象に残した。
- 弱化版は未作成。区間、リンク、参照数は参加者開始前に初期化し、別の所有者、挿入、再利用がない。最終参照のRMWと論理削除の順序だけを変えても、登録済みcallbackの実行時点を支配するgrace-period契約は変わらない。リンクの観測とgrace periodを結ぶ有効な単一変更は、この抽出で使用するLinux 6.8の契約と整合する形で確定できていない。

### CAS順序の追加照合

- `U2` の論理削除と `U4` のunlinkを個別に選び、成功時のfull順序をAcquire、Release、Relaxedに下げる場合を静的に比較した。各候補でCASの原子性、比較値、成功時の書込み、失敗時の規則は共通。両箇所は同じヘルパーを呼ぶため、比較では呼出し箇所を一つに限った。 [論理削除](https://github.com/travis1829/linux/blob/5d8367899b229502628db00d76b65e490481dd89/lib/interval_skiplist_rev.c#L121-L132) [unlink](https://github.com/travis1829/linux/blob/5d8367899b229502628db00d76b65e490481dd89/lib/interval_skiplist_rev.c#L1474-L1503) [atomic long CASの順序規則](https://github.com/travis1829/linux/blob/5d8367899b229502628db00d76b65e490481dd89/include/linux/atomic/atomic-long.h#L1437-L1526)
- `U2` の順序を下げても、タグを読む探索が参照するフィールドは参加者開始前に公開済みで、タグに先行して新たに公開するデータはない。旧リンクを読んだ `R1` から `U4` の書込みへの `fr` は、`R3` がDELETEDを読む経路にも成立する。`U4` の順序を下げても、同じアドレスで旧リンクを置き換える書込みと `fr` は残る。`U4` の書込みは後続の `U5` のRelease減算へ `po-rel` で順序付けられ、`U5` の戻り値が `U6` のcallback登録を許す。固定のRCU契約では登録前のunlinkが対応するgrace periodに先行し、callbackはその完了後に実行される。新リンクを読む経路はsentinelに進む。 [LKMMの`po-rel`・coherence](https://github.com/travis1829/linux/blob/5d8367899b229502628db00d76b65e490481dd89/tools/memory-model/linux-kernel.cat#L27-L73) [LKMMのRCU順序](https://github.com/travis1829/linux/blob/5d8367899b229502628db00d76b65e490481dd89/tools/memory-model/linux-kernel.cat#L124-L161) [登録前のアクセスとgrace period](https://github.com/travis1829/linux/blob/5d8367899b229502628db00d76b65e490481dd89/Documentation/RCU/Design/Memory-Ordering/Tree-RCU-Memory-Ordering.rst#L269-L313) [callback契約](https://github.com/travis1829/linux/blob/5d8367899b229502628db00d76b65e490481dd89/Documentation/RCU/whatisRCU.rst#L513-L520)
- 6候補いずれでも、対象性質に関わる旧リンクの観測からgrace periodまでの順序制約は上記の規則で維持される。有効な弱化箇所は確定せず、`R01-d97a2fa49128` は未作成の予約枠として維持する。追加照合は固定原本と抽出イベントに基づく候補選定の記録であり、既存入力の参照判定には別に独立証拠を用いる。

## OS06

- 固定版 `cc11ca1ea949ef266ee12a9b1c310392519d9e3b`、系列 `silo-tuple`、テスト。変更なし版 [R01-8085ec0a2929](../../benchmark/sealed/restart-01/R01-8085ec0a2929/contract.md)、弱化版 [R01-ff4461421acc](../../benchmark/sealed/restart-01/R01-ff4461421acc/contract.md)。
- 入力確認前に弱化を登録する。`reader_check_version` 冒頭のコンパイラ用フェンスに対応する `R7` のorderingを、全メモリのコンパイラ順序を保持する指定から制約を加えない指定に変える。読取りを囲む前側のフェンス、再検査のマスクと分岐、全参加者のアクセスとx86-TSOの規則を保つ。選定理由は、payload読取りと後側の版検査を順序付ける箇所であること。モデルはGNU C++のメモリクロバー契約と有限のアクセスを記述する。 [後側の版検査](https://github.com/stephentu/silo/blob/cc11ca1ea949ef266ee12a9b1c310392519d9e3b/tuple.h#L555) [コンパイラ用フェンス](https://github.com/stephentu/silo/blob/cc11ca1ea949ef266ee12a9b1c310392519d9e3b/macros.h#L69)
- `R0–R9` は初回TID確認、安定ヘッダー、選択TIDとpayload、マスクを適用したヘッダー再検査、返却または再試行を表す。`W0–W12` はwrite-intent付きのロック、modifying公開、2フィールドとTIDの更新、ロック解除を表す。 [ロック](https://github.com/stephentu/silo/blob/cc11ca1ea949ef266ee12a9b1c310392519d9e3b/tuple.h#L343) [modifying](https://github.com/stephentu/silo/blob/cc11ca1ea949ef266ee12a9b1c310392519d9e3b/tuple.h#L449) [in-place更新](https://github.com/stephentu/silo/blob/cc11ca1ea949ef266ee12a9b1c310392519d9e3b/tuple.h#L855) [返却分岐](https://github.com/stephentu/silo/blob/cc11ca1ea949ef266ee12a9b1c310392519d9e3b/tuple.h#L681)
- 固定原本SHA-256は `tuple.h` が `dba3be68693896556bc57970c62b76f0bb3a19777115138856830eba3b7f537d`、`macros.h` が `2c10e600ecb8d7a977133e3e589cce8a54e553a1432e46880811d9bda671d5a7`。
- 両入力を `python3 -B -m json.tool model.json` で読込み、共通契約のバイト一致と `R7` の順序指定の単一差分を照合した。旧TIDと旧payloadの版一致返却、更新、FIFO排出までの共通経路を確認した。コンパイラ順序は入力の抽象規則を適用した。

## OS07

- 固定版 `0975d2c8ec211c9edc27a5c860fbf2f1f9dbe532`、policy framework `a2641f3cc403514c16b24e29035736f538952e99`、系列 `queue-lock`、トレーニング。Linux 5.4 LKMMの下で、先行保持者1人、合法に登録済みの待機者4人、NUMA ID `0,1,0,1`、policy選択と付替え各1回を扱う。 [初回契約と原本](source-review-os.md#os07)
- 検査前に登録する弱化は、`shuffle_waiters` の3つのリンク書込み後にある `smp_wmb()` に対応する `S9` を、コンパイラ用 `barrier()` に弱める。キュー組替えの完了から後続通知への書込み順序を調べるために選定した。policyの比較、packed tailとノードの寿命、保護されたlockと先頭通知、その他の順序指定は共通。 [リンク付替えの書込みとバリア](https://github.com/rs3lab/SynCord-linux/blob/0975d2c8ec211c9edc27a5c860fbf2f1f9dbe532/kernel/locking/qspinlock.c#L448-L455)
- 変更なし版 [R01-9e6d1c179698](../../benchmark/public/restart-01/R01-9e6d1c179698/contract.md)、弱化版 [R01-106ed64d97b6](../../benchmark/public/restart-01/R01-106ed64d97b6/contract.md)。`S0–S5` は比較関数選択、`last_visited` のAcquire読取り、走査とtail確認、`S6–S11` は選ばれたノードの付替え、バリア、次のshuffle担当のRelease通知。`Q0–Q5` はhead通知とAcquire、locked bitの取得、次ノードのAcquire読取り、`lstatus` のRelease通知、解除。先行保持者の解除を `H0` とする。初期の登録を外部契約に置き、付替え中のノードは局所状態に保持する。 [走査と選択](https://github.com/rs3lab/SynCord-linux/blob/0975d2c8ec211c9edc27a5c860fbf2f1f9dbe532/kernel/locking/qspinlock.c#L274-L481) [head通知と引継ぎ](https://github.com/rs3lab/SynCord-linux/blob/0975d2c8ec211c9edc27a5c860fbf2f1f9dbe532/kernel/locking/qspinlock.c#L851-L968) [NUMA比較policy](https://github.com/rs3lab/SynCord/blob/a2641f3cc403514c16b24e29035736f538952e99/src/concord/policy/numa-grouping/numa-grouping.pfile)
- 保存した契約の一致、JSON読込み、`S9.order` だけの意味差分を確認した。両入力で組替えを行わない取得経路（A、B、C、D）と、既定およびカスタムpolicyでの組替え経路（A、C、B、D）を記号再生した。局所保持を含む付替え中のノード所在と、4人の引継ぎ・取得・解除に到達した。リンクの可視化を含むLKMMの範囲全体の判定は独立担当に委ねる。

## 自動レビューによる停止

OS担当のケース作成のターンは `This content was flagged for possible cybersecurity risk.` で終了した。停止時に予定していた作業は、OS02の待機列・保持者解除とOS04の代理実行完了の有限JSON入力の読込み、到達、境界、固定原本対応およびハッシュの確認だった。通知から個別のコマンドや対象を特定できる情報は得られなかった。同じ操作の再試行は0件。

- OS02とOS04は変更なし版の候補を保存した時点で停止した。読込み・到達・モデル対応の確認が残り、弱化版は未作成。候補は配布場所から作業記録側に移動した。 [OS02候補](drafts/R01-0d3f8f370b97/contract.md) [OS04候補](drafts/R01-5b25ba7be145/contract.md)
- 停止時点でOS03、OS05、OS07は固定原本の読解まで進んでいた。その後の作成状況は上の各節に記録した。

## OS02とOS04の候補検査の再実行

ユーザーの明示依頼を受け、更新した [再開手順](../../AGENTS.md#サブエージェントの停止時) に従って、変更なし版2件を再検査した。保全した契約とモデルを読み込み、固定コミットの公開ソースを照合した。有限JSONを一時的な状態再生器で実行し、初期値、操作条件、FIFOバッファ排出、重複する幅のアクセス、待機条件を確認した。状態を変えない待機は自己ループとして数え、NUMAの選択でロック語や次ノードが変わらない範囲は同じ状態で扱った。

### OS02

固定版は `0f3273ecfb4311ef9722fbd4e0881c00740e9e66`。初期状態はロック保持済み、待機列空、payload 0。保持者1人、待機者2人、NUMA IDは2値で、各参加者の取得・解除は契約どおり各1回まで。 [配布契約](../../benchmark/public/restart-01/R01-0d3f8f370b97/contract.md)

- `W0` は下位16-bitの取得CAS、`W1–W5` はノード初期化、tail交換、後続リンク公開、資格待ちと32-bitのstealing禁止、`W6–W7` はlock byteの読取りと8-bit取得CAS、`W8–W11` はtailのCASとstealing再許可、または後続への資格通知に対応する。`H1` と `W13` はlock byteの解除に対応する。 `H0` と `W12` は契約が置く保護対象のアクセス。 [取得](https://github.com/sslab-gatech/shfllock/blob/0f3273ecfb4311ef9722fbd4e0881c00740e9e66/ulocks/src/aqs.c#L353-L457) [stealingの切替](https://github.com/sslab-gatech/shfllock/blob/0f3273ecfb4311ef9722fbd4e0881c00740e9e66/ulocks/src/aqs.c#L157-L179) [解除](https://github.com/sslab-gatech/shfllock/blob/0f3273ecfb4311ef9722fbd4e0881c00740e9e66/ulocks/src/aqs.c#L498-L515) [アクセス幅](https://github.com/sslab-gatech/shfllock/blob/0f3273ecfb4311ef9722fbd4e0881c00740e9e66/ulocks/include/aqs.h#L126-L171)
- 待機者2人では、走査できる後続があっても末尾である。走査はリンク付替えの前で止まり、NUMA IDの4組に同じ射影を適用できる。tail交換とリンク公開の間に先頭がtailのCASに失敗した場合、先頭はその後続のリンクを待つ。 [走査の終了条件](https://github.com/sslab-gatech/shfllock/blob/0f3273ecfb4311ef9722fbd4e0881c00740e9e66/ulocks/src/aqs.c#L213-L263)
- 再生器で486状態を訪問した。高速取得、先頭と後続の登録、リンク公開前のtail CAS失敗と再読取り、tail除去、後続通知後の両待機者の取得と解除に到達した。取得後の読取り結果は両待機者とも `payload=1` だった。後続通知の観測 `W4` と取得 `W7` は別ステップである。

### OS04

固定版は `bbfb9f00a12af51dff6ca291cb9829a82960c2ef`。mutex 1個、保持者・combiner・依頼元・後続待機者各1人。combinerの登録が済んだ接頭辞から、依頼元がcombinerの直後、後続待機者が依頼元の直後に登録する境界を検査した。依頼元の継続の実行と完了通知は各1回まで。 [配布契約](../../benchmark/public/restart-01/R01-5b25ba7be145/contract.md)

- `H0–H1` は通常保持者の解除に対応する。`R0–R5` と `N0–N4` は通常取得CASの失敗、ノード初期化と待機列への公開、およびlocked byteの待機を表す。依頼元の `R5` は別のcompleted byteを読む。 [通常取得](https://github.com/rs3lab/TCLocks/blob/bbfb9f00a12af51dff6ca291cb9829a82960c2ef/src/userspace/litl/src/komb.c#L471-L494) [登録と待機](https://github.com/rs3lab/TCLocks/blob/bbfb9f00a12af51dff6ca291cb9829a82960c2ef/src/userspace/litl/src/komb.c#L299-L389) [保持者の解除](https://github.com/rs3lab/TCLocks/blob/bbfb9f00a12af51dff6ca291cb9829a82960c2ef/src/userspace/litl/src/komb.c#L526-L551)
- `C0–C7` はcombiner取得、tail切離しの試行、後続リンクの読取り、代理実行の選択に対応する。`C8–C10` は後続のない依頼元への通常の引継ぎで、`C11–C14` は同一combiner上での依頼元の継続と復帰を表す。`C15` は `locked_completed` への整列16-bit store、`C16–C17` は通常ロック状態と後続通知に対応する。`C13` と `R6` は契約が置く結果へのアクセス。 [combiner取得](https://github.com/rs3lab/TCLocks/blob/bbfb9f00a12af51dff6ca291cb9829a82960c2ef/src/userspace/litl/src/komb.c#L156-L180) [実行と通知](https://github.com/rs3lab/TCLocks/blob/bbfb9f00a12af51dff6ca291cb9829a82960c2ef/src/userspace/litl/src/komb.c#L253-L297) [継続の復帰](https://github.com/rs3lab/TCLocks/blob/bbfb9f00a12af51dff6ca291cb9829a82960c2ef/src/userspace/litl/src/komb.c#L559-L575) [完了フィールドの配置](https://github.com/rs3lab/TCLocks/blob/bbfb9f00a12af51dff6ca291cb9829a82960c2ef/src/userspace/litl/include/komb.h#L107-L125)
- 再生器で998状態を訪問した。リンク公開待ち、通常取得、通常引継ぎの `R5=0`、代理実行完了の `R5=1`、後続への引継ぎに到達した。代理実行の経路では `C13` の結果storeが `C15` の完了語storeに先立って可視化し、`R4=0`、`R5=1`、`R6=1` となった。

| ケースID | `contract.md` のSHA-256 | `model.json` のSHA-256 |
| --- | --- | --- |
| `R01-0d3f8f370b97` | `187c4bcfa7e060eabd91050be016a5c3cbc136cb849baa26480a6902f7c22859` | `6803c60fedd6bc6ec8f0b9fcf42841920d59206900d5d3d6100848c2c6a89d7e` |
| `R01-5b25ba7be145` | `a01e24b0ba1d11761ec6f7543a70569e675ea6d49506218c6832b59707fc4683` | `40166cd7436158a2b6565d92c213ca93151fd9c6112ebb3b3f4570576beecd0f` |

再検査時点の配布入力は保全候補と内容が一致した。どちらも変更なし版として受け入れ、独立参照判定に交付した。この時点では変更なし版の候補検査までを扱った。

## OS02とOS04の弱化版

検査前に次の弱化箇所を登録する。x86-TSOのFIFO、locked RMW、全アクセスの幅と値、初期状態、イベント数、境界を両版で共有する。変更なし版に明示する順序は、先の参照判定で成立を仮定した順序である。共通契約に両値の意味を記載し、版間の差分は各1個のJSON値に限る。

| 対象 | 変更なし版 | 弱化版 | 指定と変更前後 |
| --- | --- | --- | --- |
| OS02 | `R01-0d3f8f370b97` | `R01-1b87cd2e51b1` | `/participants/holder/1/compiler_ordering`、`Release` → `None` |
| OS04 | `R01-5b25ba7be145` | `R01-f4d144611875` | `/participants/requester/5/compiler_ordering`、`Acquire` → `None` |

- **OS02**。呼出し側の保護値store `H0` と、公開された `aqs_mutex_unlock` の中で発行されるlock byteの解除store `H1` の間のコンパイラ順序を選ぶ。呼出し側が解除関数を通じたメモリ効果を考慮する境界を `H1` に対応付ける。変更後は独立アドレスへの `H0` の発行を解除storeの後へ遅らせる選択を許す。GNU Cの呼出し境界の有限射影で、バイトstoreと取得CASの機械命令側の規則を維持する。 [解除の公開関数とstore](https://github.com/sslab-gatech/shfllock/blob/0f3273ecfb4311ef9722fbd4e0881c00740e9e66/ulocks/src/aqs.c#L498-L523)
- **OS04**。依頼元が `__komb_spin_lock_longjmp` で完了を確認し、公開された `komb_mutex_lock` を抜けて結果を読む順序を選ぶ。結果を読む呼出し側から見たコンパイラ境界を、完了を確認する `R5` に対応付ける。変更後は、固定された有効アドレスからの `R6` のloadを呼出し前に発行し、完了を確認した経路でのみ保持値を結果として採用する選択を許す。combiner上の継続・復帰、代理実行による書込み、16-bitの完了通知、依頼元のbyte読取りを共通にする。 [完了の確認](https://github.com/rs3lab/TCLocks/blob/bbfb9f00a12af51dff6ca291cb9829a82960c2ef/src/userspace/litl/src/komb.c#L299-L321) [公開取得関数](https://github.com/rs3lab/TCLocks/blob/bbfb9f00a12af51dff6ca291cb9829a82960c2ef/src/userspace/litl/src/komb.c#L471-L509)

4件のJSON読込み、各対の契約ファイルのバイト一致、指定した1値だけの差分を確認した。変更なし版では順序指定を除くと既存JSONに一致する。有限状態の再生では、どちらの版も通常の観測値1に到達した。OS02の弱化版は `H1` の可視化後に待機者が取得して `H0` の発行前に0を読める。OS04の弱化版は呼出し前に読んだ0を、完了確認後に採用できる。いずれも同じコンパイラ発行順を適用したSC対照に対応する到達例がある。

| ケースID | x86-TSOで訪問した状態 | SC対照で訪問した状態 |
| --- | --- | --- |
| `R01-0d3f8f370b97` | 486 | 309 |
| `R01-1b87cd2e51b1` | 3,105 | 1,675 |
| `R01-5b25ba7be145` | 998 | 477 |
| `R01-f4d144611875` | 2,454 | 1,189 |

検査範囲はコンパイラ発行順を明示した有限モデルである。固定実装の配布バイナリや特定コンパイラの生成コードの測定は別の実験条件となる。
