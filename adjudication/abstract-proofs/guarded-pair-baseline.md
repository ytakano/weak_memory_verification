# 有限 read/write guard の値ペア

対象は EA002 の、値とchecksumを別々のatomicに置いた有限入力。reader 1、writer 2、各1操作、再試行上限4、待機poll上限3。証明は成功した取得、対応する解放、guard内の値ペア、join後の合計を扱う。抽出元との対応は添付契約の範囲に従う。

## guard の状態

`state` の変更順序で成功した操作を読む。通常の値は `2r + p`、`r` は取得と解放の間にあるreaderの数、`p` はpending bit。writerの取得から解放までは `UINT_MAX`。この範囲では全加減算が表現できる。

1. 初期値0はguardなし、pendingなしに対応する。
2. readerの成功 CAS は偶数の直前値を読んで2を加える。writer sentinelは奇数。失敗CASとpollは値を変更しない。
3. pendingの成功 CAS は2以上の偶数の直前値を読んで1を加える。その操作はguardの取得を意味しない。
4. writerの成功 CAS は直前値0または1からだけ sentinel を設定する。従ってその直前にreaderもwriterもいない。他の取得とpending操作はsentinelに対して成功しない。
5. 配下のthreadの解放は自身の取得より `hb` で後なので、同じ場所の変更順序でも後にある。readerの解放だけが自身を計数から取り除く。writerの解放だけが自身の sentinel を0に戻す。

各成功RMWの読取りが変更順序の直前の書込みを読むため、失敗CASで得た古い観測や弱CASのspurious failureを認めても、この帰納法は変わらない。待機から打ち切られたwriterが残すpending bitは、新規readerの条件や進行性に影響し、guardを追加しない。reader解放時のwriter通知とwriter解放時の通知は、試行回数や分岐の制約を増やすだけで、取得成功の条件を変えない。

## ペアの観測

writerの解放はRelease storeであり、次のwriter解放までの `state` の書込みはすべてRMW。この区間の成功Acquire取得が読む変更順序の直前書込みは、先行writer解放自身、またはそのrelease sequence上のRMWとなる。従って先行writerのペア書込みは次の成功取得下の両読取りに `hb` 先行する。初回のguardについては開始前の初期化が両読取りに先行する。

成功したreaderの解放はRelease RMWである。その解放の後に同じ `state` の変更順序でwriterを最初に取得できるまでの書込みはRMWだけであり、そのwriterのAcquire取得はreader解放のrelease sequenceに接続する。readerのペア読取りは後続writerの書込みに `hb` 先行する。writer同士も先行writerの解放と後続writerの取得で `hb` 順に並ぶ。従って各観測はatomic coherenceにより、先行する最後のwriterの値ペアを読む。先行writerがない観測では初期値ペアを読む。この結論はreader同士に全順序を要求しない。

各writerは取得してから解放する前に同じ論理値を1増やし、そのchecksumを書き込む。成功したwriterの数はthread-localのacquiredからjoin後に計数できる。二つの位置の最後の書込みはともに全join後の読取りに `hb` 先行し、初期値と最後の更新の間に書込みはない。したがって終了時に `START + writes` とそのchecksumがそろう。最大2更新で算術の周回は起きない。

## 検査範囲

検査の対象は記載境界を持つ入力と、C11 strong/weak CAS、RC11のcoherenceとrelease sequence、およびthread開始とjoinの契約。guardの待ち時間や原言語の非atomicアクセスの安全性は、この記録のproperty外。手法A1〜A3の検査結果を根拠に使用していない。

[EA002の契約](../../benchmark/sealed/design/eval-a/inputs/baseline/EA002/contract.md) · [RC11原論文](../../references/preflight/rc11/paper.pdf) · [訂正](../../references/preflight/rc11/corrigendum.html)
