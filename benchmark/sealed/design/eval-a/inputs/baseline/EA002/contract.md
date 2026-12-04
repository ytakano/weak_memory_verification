# EA002

固定元は [awkernel_sync の直結 RwLock](https://github.com/tier4/awkernel_sync/blob/26a56a84a227ecd565372e6c142c5727c9047402/src/rwlock.rs#L54-L160)、[guard の Drop](https://github.com/tier4/awkernel_sync/blob/26a56a84a227ecd565372e6c142c5727c9047402/src/rwlock.rs#L258-L280)、[ソフトウェア wait](https://github.com/tier4/awkernel_sync/blob/26a56a84a227ecd565372e6c142c5727c9047402/src/mwait.rs#L162-L181)。Rust の状態機械を C11 に抽出し RC11 で検査する。属性は EXTRACTED。

| 原コード | モデル |
|---|---|
| RwLock::read | Relaxed load、偶数 state の +2 weak CAS、成功 Acquire、失敗 Relaxed、同値の間の Relaxed poll と再読取り |
| RwLock::write → write_inner | state ≤1 の強 CAS で writer sentinel、成功 Acquire、失敗 Relaxed。偶数 state では pending bit に Relaxed CAS。wake snapshot の Acquire／state 再読取りの Relaxed と poll 入口 |
| reader guard Drop | Release の −2 RMW、以前の state が3のときだけ wake_counter を Release で増加 |
| writer guard Drop | Release の state=0、続いて wake_counter に Release RMW |
| guard 内の保護データ | 値と checksum の2個の Relaxed atomic を proxy とする。論理値の観測と writer 1回分の更新を検査する |

非再入、1 lock、guard を所持する間だけ payload にアクセスし、各取得に対応する解放を1回行う。native の usize::MAX を UINT_MAX に写し、通常の reader count と wake counter は周回しない。直接型、std 相当の no-op IRQ、ソフトウェア poll を対象とする。weak CAS は RC11 で spurious failure を許す。MCS、parking_lot、割り込み制御、MWAIT 命令は含まない。非atomic／UnsafeCell のデータ競合を atomic proxy から判定しない。

property は取得した reader／writer の保護データが一貫した値の組を持ち、完了した writer 更新が join 後の合計と一致すること。monitor 用ロックや追加 atomic を使わない。writer 排他そのものの判定には別に guard 取得・解放のイベント履歴の照合を要する。reader 1／writer 2、各1操作。外側再試行は4、1回の poll は3 load。上限を使い切った actor は guard を取得せず停止し BOUND_REACHED を報告する。writer pending bit の公開後に止まる辺を残し、進行性は判定しない。
