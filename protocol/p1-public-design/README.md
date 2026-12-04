# P1 Train・Development 公開ケース設計記録

評価側の記録。独立確認には [公開 snapshot](../../benchmark/public/train-development/) の対象 ID のファイルだけを渡す。[manifest.json](manifest.json) はケースの SHA-256、選択した原典の commit・行・ファイル SHA-256、区分、系列、参照モデル、受入状態を記録する。変更の作成記録は [authoring.md](authoring.md) に置く。参照モデル、契約、property、有限境界の規範は個々の snapshot にある。

| 区分 | 対象 | 独立系列 | 中立 ID | 受入状態の留保 |
|---|---|---|---|---|
| Train | T04 ShflLock | ShflLock / SynCord | P1-7S6B, P1-2Z4H | GNU C の幅・x86-64 生成命令と抽出の対応、独立確認 |
| Train | T09 SynCord | ShflLock / SynCord | P1-8A9J, P1-5V2F | 固定 policy の埋込み契約、LKMM と単独フェーズの対応、独立確認 |
| Train | T05 RLU | RLU | P1-4Q7R, P1-9C3N | GNU C の機械命令と version/copy 抽出の対応、独立確認 |
| Train | T16 snmalloc | snmalloc | P1-6K2D, P1-3D6U | 抽出の独立確認と世代・打切りの再実行、C++ 観測対応 |
| Development | T10 scalloc | scalloc | P1-3M8W, P1-2G5Y | 抽出の独立確認と C++ 観測対応 |
| Development | T12 Hyaline | Hyaline / Crystalline | P1-5L1X, P1-8F7A | CAS1 フェーズ抽出・弱 CAS 打切りの独立確認、C11 観測対応 |
| Development | T13 Crystalline | Hyaline / Crystalline | P1-4H9C, P1-7R2M | HR overlay と reservation フェーズの対応、抽出の独立確認 |
| Development | T17 wCQ | wCQ | P1-9W3D, P1-6N4T | fixed-addon contract と同幅 projection の独立確認、native mixed-width 対応 |

各区分は独立系列3、構成要素4、候補8である。全件が独立確認に渡せる仕様を持つ候補の段階にある。アセットの受入は独立 oracle、§7.3 の経路・操作対応、打切り記録、再実行の照合を経て記録する。ソース対応の観測包含は下記の抽出と元実装の間で両方向 unknown。いずれも機構の有限モデルで、実装全体の性質や実機の進行性に一般化するための証拠は別途確立する。

## T04 ShflLock

- `__aqs_mutex_lock` の fast path 成功直後から初期 owner を与える。二 waiter の `smp_swap(tail)`、predecessor.next 公開、lstatus 待機、global locked の CAS、tail CAS の失敗後に next を待つ分岐、後続 waiter 通知を残す。source の CAS は旧値を返すので Boolean の strong CAS として表した。初期 owner の unlock と各 waiter の unlock は同じ共有 lock に書く。
- 64-bit pointer、status の byte / wider access と `locked_no_stealing` の重なりを、固定 ID と独立な同幅 atomic location に置換した。GCC builtin、volatile、`WRITE_ONCE` / `READ_ONCE` は、元実装の命令列測定に先立つ候補 ordering に置換した。lock protected payload は toy atomic の観測値。stealing switch、node leader、shuffle、NUMA、POSIX condvar、統計と待機中の pause を省いた。各ケースで polling と CAS を打ち切る。

## T09 SynCord

- kernel `shuffle_waiters` の initial next/last/prev、tail 判定、hook の Boolean 分岐、隣接 branch、非隣接 branch の3リンク更新を有限 SC で表した。CPU ID の比較は固定ノード ID の一致へ写し、各待機ノードを異なる CPU とする。`default_cmp_func` と `syncord_should_reorder` の hook インターフェースをそれぞれ利用する。custom policy の固定された分類値は抽象モデルの入力。
- 4ノードの連結済みフェーズを開始条件とし、最後の tail への再チェックを次反復に置換した。tail D に達する workload を選んだ。probability guard は再配置を実行する分岐を選ぶ。 `smp_wmb` は単一更新役で途中の観測がない境界に吸収した。wait count、sleader と last_visited の引継ぎ、per-CPU allocator、livepatch、eBPF 呼出し実装、handoff、競合する enqueue を省いた。

## T05 RLU

- `rlu_try_lock` の copy header 設置から copy 構築、`rlu_sync_and_writeback` の writer_version・global writer version 公開、`rlu_register_thread` と `rlu_deref_slow_path` の版比較と copy 選択に対応する。writer 1により copy pointer の競合 CAS は成功経路に固定し、設置を atomic store にした。書込みの payload は2つの toy atomic word。
- `is_steal` の global-local commit version 比較は commit version=0 の固定フェーズにより local!=0 に写した。MAX_VERSION は 2 に縮約し、0 と1のみを共有 commit 前の版として使う。GNU C の volatile header、全フェンス RMW、payload コピーは抽出の RC11 ordering に置換した。register の run_counter、quiescence 検査、writeback、log 回収、abort は省いた。original と copy の寿命を1フェーズに限定して固定する。

## T16 snmalloc

- `FreeListMPSCQ::enqueue` の末尾 null、back exchange、空と非空の分岐と、`drain_and_reset` の back 確認、front poll、front clear、back reset、target までの link 走査を対応させた。back と front の別 location、Release の link 書込みと Acquire の読み、前末尾への最後のアクセスは残した。single consumer、長さ1の batch 2、consumer 一回、release-sequence を含む RC11。有効な固定 ID とし domestication と符号化を恒等写像に置換した。
- 実装の message 処理は、局所記録または toy payload の読み取りに置換した。source の callback は新世代への再投入を認めるが、この境界は再投入のない enqueue だけを許す。prefetch、`pause`、profiling、allocator 模擬動作、dequeue と queue の移動を省いた。境界は各 wait 3回、最大2ノードの走査。世代は back の modification order と reset で決める。

## T10 scalloc

- `Span::Free` の remote 分岐、`MoveRemoteToLocalObjects` の remote 非空条件と local 空の `SetList`、`Stack::PushReturnTag`、`Stack::PopAll` を対応させた。64-bit packed word の下位48 bit と上位16 bit を保ち、pointer を2固定 IDにした。link は通常アクセス、load と CAS の ordering は SeqCst。CAS の失敗値を捨てる制御を残した。
- Span owner の比較は、呼出し役があらかじめ異なるという契約にした。owner branch の span epoch、他リストへの移動、`Free` の個数返値、既存 local list への node ごとの挿入、ログ、任意の pointer packing と周回を省いた。owner と producer の完了後にのみ終端リストを読む。タグと保存を照合する。scope 内 CAS は各3回まで。

## T12 Hyaline

- `__LFSMR_IMPL1` の enter 済み2専用 slot、leave の SeqCst exchange、retire の active bit、弱 CAS AcqRel/Acquire、adjust_refs と traverse の fetch_add/sub を対応させた。batch 3 token は最大2 attach と1 ref header の形。閉じた batch と利用中の X を開始時に与える。初期 active は enter の結果、slot の packed 1-bit 参加値は記号 ACTIVE・attachment ID に置換した。
- `next` の連結は一つの batch だけなので空 successor とし、`batch_link` は固定 b に写した。退役構築、trim、offset と pointer 検査、native CAS2、後続 batch と実メモリ操作を省いた。free callback は3 token を返還したことの局所記録に置換した。leave と retire の refs 調整が逆順になる可能性を同幅 modulo 算術で保存する。weak CAS 失敗を観測し、3回で cut off する。

## T13 Crystalline

- `MemoryTracker` の HR を選んだ。`HRTracker::try_retire` の先行 slot/era scan、CAS 前の INVALID と era 再確認、参照数の加算を残す。`clear_all` の exchange と `traverse` の減算を抽出する。初期予約は `do_update` 後の状態に制限する。slot.first と slot.epoch は元の分離を保存する。overlay は状態別に ownership が確定した固定 token へ写す。
- 空 attachment の list と一つの batch、参照数 header と最大2 attachment の容量を与え、next link と traversal cache は対応する空 value と局所処理になる。era は最初から異なる2値、allocation・epoch 増分と read/era 更新ループ、複数 batch と first list の複数要素、WFR の helping を省いた。free_list は局所観測へ置換した。weak CAS は3回で打切り。

## T17 wCQ

- `wfring_init_empty` と連続した enqueue の結果を開始状態に展開した。64-bit lane、order=2、8 slot、順列による map、2項目の index と cycle、head の fetch_add、slot load・fetch_or、低位 bits の読出しを抽出した。各 caller の nextCheck は開始値16で一回だけ、元の delay を保持する。二人とも非空呼出し前提を満たす。source の phase2 lookup 条件は追加の addon 更新がない選択範囲では OUTSIDE として記録する。
- 各 pair の addon が固定され、全試行で overlapping pair 操作を行わない契約で active lane を同一幅 atomic にモデル化した。16-byte pair alignment と array のレイアウト要件は原典側の契約。空経路、threshold、enqueue との競合、catchup、weak CAS の不一致経路、helping、周回、index と実 object の mapping を省いた。対応する fast path を通る条件は独立確認で照合する。
