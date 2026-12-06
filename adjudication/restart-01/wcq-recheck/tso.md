# wCQ の GCC/x86-64 命令対応と局所モデル

固定コミット `a2394c5d2d8a311df03dac2279dacd5e7e6d1faa` のヘッダー4本は、SeqCst 版 `R01-4dba891c965e` と Release 版 `R01-45adeff04b28` の `model.json` に記載された全ハッシュと一致した。GCC 13.3.0 で、order 4・`nonempty=false` の公開 API と補助操作のラッパーをアセンブリへ変換した。固定ヘッダーの読込み後、Release の変更を一時コピーの `phase2->seq2` のストア1箇所に適用した。 [SeqCst 入力](../../../benchmark/sealed/restart-01/R01-4dba891c965e/model.json) [Release 入力](../../../benchmark/sealed/restart-01/R01-45adeff04b28/model.json) [変換スクリプト](tso_codegen.py)

```sh
python3 -B adjudication/restart-01/wcq-recheck/tso_codegen.py \
  /tmp/r01-wcq-source-d6i8hg8m /tmp/r01-wcq-tso-codegen
python3 -B adjudication/restart-01/wcq-recheck/tso_events.py
```

変換スクリプトは、両版について `gcc -std=gnu11 -O2 -mcx16 -g -S -fverbose-asm tso_wrappers.c -o tso_wrappers.s` を実行する。出力先には版ごとのディレクトリが作られる。初回の既定 sandbox は `bwrap: loopback: Failed RTM_NEWADDR: Operation not permitted` で起動前に停止した。自動レビューの承認後に両コマンドが終了コード0で完了した。

## ソース操作と命令の対応

以下の行番号は固定版に対応する。64ビットの部分アクセスと CAS2 は同じ128ビット領域を共有する。リトルエンディアンでは `pair+0` が addon または note で、`pair+8` が entry である。head と tail のグローバルカウンタには entry 側を使う。 [固定キューヘッダー](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/wfring_cas2.h#L107) [GCC backend](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/lf/gcc_x86.h#L70)

| 固定ソースの操作 | GCC 出力とイベント |
| --- | --- |
| `wfring_enqueue` 549–568 行、`wfring_dequeue` 585–639 行、catch-up 389–393 行 | 部分 load と threshold の load は `movq`。head/tail の予約、entry の CAS と消費、threshold の減算、catch-up は `lock xaddq`、`lock cmpxchgq`、`lock orq`、`lock subq`。enqueue の threshold のストアはメモリへの `xchgq`。 |
| `__wfring_do_enqueue_slow` 307 行、`__wfring_do_dequeue_slow` 424 行、`__lfbig_load` | `movq pair+0` と `movq pair+8` の順で二つのイベント。両版のインライン展開と単独ラッパーで確認した。 |
| `__wfring_slow_inc` 257 行、`__lfbig_load_atomic` | 期待値0、更新値0の `lock cmpxchg16b`。一致時も値は0のままで、不一致時には実値の両半分が返る。どちらも一つの不可分イベント。 |
| 246、276、286、319、345、440、452 行の CAS2 | `lock cmpxchg16b`。二つの半分を一度に比較し、成功時だけ両半分の新しい値を確定する。失敗時には実値の両半分が期待値へ戻る。backend の `weak` も `strong` に委譲する。 |
| `__wfring_slow_inc` 271–276 行 | `seq1` はメモリへの `xchgq`、`local` と `cnt` は `movq`。`seq2` は SeqCst 版でメモリへの `xchgq`、Release 版で `movq`。続く CAS2 は `(addon=0, entry=cnt)` を `(addon=phase2, entry=cnt+1)` へ更新する。 |
| `__wfring_load_global_help_phase2` 237–248 行 | 観測したペアから addon を得て、`seq2`、`local`、`cnt`、`seq1` の順に `movq`。二つの世代値が一致すると、`local` を `cnt+2` から `cnt` にする `lock cmpxchgq` を試す。その後、観測したペアを期待値とする CAS2 で addon を消去する。 |
| `__wfring_lookup` 398–408 行、呼出し元497・605行 | `next` と相手の `tail` を64ビットで読む。`tail` の低2ビットを除いた値で候補を選び、CAS はフラグを含む値全体での一致を要する。成功時は FIN ビットを変更する。 |

## 両版の共有イベントの対応

生成された各版の公開 API から参照される `phase2->seq2` の命令は2箇所に展開された。SeqCst 版の `tso_wrappers.s` の376→436行と1917→1982行、Release 版の404→433行と1945→1990行が、対象ストアから次の `lock cmpxchg16b` までに対応する。途中には CAS2 の引数を作るレジスタ演算と命令列に固有のスタックアクセスがある。どの展開にも別のキュー共有アクセス、API 返却、ソース上の次の試行開始はない。失敗した公開 CAS2 からの再試行は、CAS2 の結果が得られた後に分岐する。 [固定ソースの公開と再試行](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/wfring_cas2.h#L257)

x86-TSO の Release ストアは発行元の FIFO バッファへ入り、排出時に共有可視となる。その値を排出する時点で、先に発行された `local` と `cnt` のストアは排出済みである。Release の発行から排出までの間の他スレッドの共有イベントを保ち、排出位置を SeqCst 版の `xchgq` の位置にできる。発行元の共有アクセスはこの区間に入らない。後続する CAS2 は locked 命令であり、比較の成否を判定する前に発行元のバッファが空でなければ実行できない。逆方向は `xchgq` の位置で Release ストアを発行し、即時に排出すればよい。Release 発行済みかつ未排出で終わる有限接頭辞には、SeqCst 版で `xchgq` の直前に止まる接頭辞を対応させる。そこで発行元の返却や試行開始を失うことはなく、他スレッドの読取り・CAS 結果を保てる。この置換は、配布モデルで操作対応した各ストアに適用できる。FIFO 仕様に従うかどうかは、得られる共有履歴の判定を要する。 [x86-TSO 操作規則](https://www.cl.cam.ac.uk/~pes20/weakmemory/x86tso-paper.tphols.pdf#page=10)

最初の slow path、周期補助による他ハンドル参照、lookup に至る直前まで、公開 API の共有書込みは表の locked RMW とメモリへの `xchgq` である。`nextCheck` と `currThread` の通常ストアはそのハンドルを所有する参加者に限って読まれ、登録済みリストの `next` は実行中に変更されない。この接頭辞では共有ストアのバッファ排出を別イベントとして必要としないので、x86-TSO の共有イベント列を SC 対照に移せる。`n=32` のとき `entry & n` は初期値 `-1` で非ゼロであり、fast enqueue の値ID 0〜15を `id ^ 31` に変換してもそのビットを変更しない。fast dequeue の entry 変更はこのビットを保つか立てる。従ってその接頭辞に lookup の `!(entry & n)` を満たす fast dequeue は存在しない。slow path の到達性は SC 側で得る接頭辞または不変条件に対応付ける。 [配布モデル](../../../benchmark/sealed/restart-01/R01-4dba891c965e/model.md)

配布境界では周期補助が別ハンドルの slow path を実行する回はなく、phase2 補助と lookup は phase2 記述子の4フィールドを書き換えない。従って各記述子の世代を進めるのは所有者1人であり、1 API 256回までの試行境界では64ビット世代番号は周回しない。補助側が世代 `s` の `seq2` を読んだ時点で、同世代の `local` と `cnt` のストアは可視化されている。4番目に読んだ `seq1` が `s` なら、それまでに次世代の `seq1` は可視化されていない。次世代の `local` と `cnt` はその `seq1` に続くため、間に読んだ2フィールドも世代 `s` を表す。保持中の addon は記述子アドレスを参照し、公開時の世代値を持たない。フィールド同士が同じ世代である場合も、読み取った addon の公開世代との一致には別の根拠を要する。 [記述子読取りと書込み順](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/wfring_cas2.h#L229) [周期補助の境界](../../../benchmark/sealed/restart-01/R01-4dba891c965e/model.md)

## 有限イベント投影

`tso_events.py` は、グローバルペアと再利用する記述子1個、補助側の最初の1回の CAS2 までを扱う部分モデルである。フィールドごとに値、書込み元、記述子の世代を持ち、所有者の通常ストアの FIFO 排出と各 load の間の予定を列挙する。補助側の共有書込みは locked RMW のみである。所有者の2回の予約と公開 CAS2 が成功する経路に限定し、失敗した補助 CAS2 の後に続く再試行、リングの算術、公開 API の呼出しと返却は含まない。局所モデルの初期状態は API の初期状態からの経路を表さないため、256回の試行境界と FIFO 判定には、別途公開 API 履歴への対応が必要である。 [検査スクリプト](tso_events.py) [実行結果](tso_events.json)

| 局所シナリオ | 到達状態数 | 観測 |
| --- | ---: | --- |
| SeqCst の `seq2` 公開 | 331 | 同世代の local CAS 成功、世代値不一致による local CAS の省略、旧 addon で新しい記述子を読んだ場合の local CAS 成功と旧 addon CAS2 失敗 |
| Release の `seq2` 公開 | 397 | 上と同じ3種類 |
| note と entry の分割 load | 29 | 旧 note=0、新 entry=129 の組を読み、その期待値での CAS2 は失敗 |

両版の生成履歴では、補助側が世代2の公開 CAS2 から addon を得た後、所有者がそれを消去し、同じ記述子を世代3へ更新する。補助側が世代3の `seq2`、`local`、`cnt`、`seq1` を読むと、`seq2==seq1` が成り立ち、世代3の addon 公開前でも local CAS は成功できる。続く addon 消去 CAS2 は保持していた世代2の期待ペアで失敗する。配布入力からこの局所投影へ達する履歴と、その場合に local CAS が API の値・空返却に及ぼす影響は未確認である。

分割 load の局所履歴は低半分の読取り、note を変える CAS2、同じオブジェクトの entry 半分への CAS、上半分の読取りの順である。共有ペアは `(0,128)`、`(1,128)`、`(1,129)` と推移するので、読取りが組み立てた `(0,129)` は一つの時点のペアを表さない。この期待値に対する CAS2 が失敗することを確認した。実装には CAS2 による比較を挟まずに返却や別の64ビット CAS に進む slow path 分岐もある。分割ペアを候補にする場合は、どの分岐がその note と entry を使用したかを公開 API の判定まで追跡する必要がある。 [enqueue slow path](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/wfring_cas2.h#L307) [dequeue slow path](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/wfring_cas2.h#L424)
