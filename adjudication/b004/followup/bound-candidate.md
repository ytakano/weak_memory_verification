# B004の境界改訂候補

評価側識別子 `B004-ALT-01`。参照する固定入力は [B004の契約](../../../benchmark/sealed/design/eval-b/B004/input/contract.md) と [v2の実装](../../../benchmark/sealed/design/eval-b/B004/input/code.v)。原実装を共用する別の契約候補として、同一domainのbagにreaderとretire内部guardの物理slotが各1個、計2個まで存在し、走査は到達した全slotを扱うと定義する。先頭の値で打ち切る元の分岐を含む。slotの解除後もbagにはentryが残る。

readerとretire内部の各activationについて、初回epoch読取りと最大3回の再読込みを保存する。3回目の一致では継続し、不一致では次のslot書込み前で接頭辞を打ち切る。打切り前のイベントを保持する。retireが完了した回収側には最大3回の回収試行を許す。物理slotの追加上限にはクライアントによる2個の生成以外を行わない条件が必要となる。

受入は留保。登録済みの具体的なクライアント、同じ割当てIDへの資源移譲、保護確立と物理slot解除のアンカー、および対象 `Dealloc` の不在を接頭辞に対して示す閉じたWPまたは同等の対応が必要。slot登録や退役リストのCAS再試行を含む未完了枝も接頭辞として定義する。 [B004独立適用性レビュー](report.md)
