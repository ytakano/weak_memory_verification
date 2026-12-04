# 有限版検証の初期snapshot

EA003およびEA004のC11抽出を、訂正済みRC11の実行関係と入力に記載された境界で検査した。writer 1、reader 2、各1操作、最大4試行。writerが最後の公開を完了する実行と、各readerが上限に達して観測を返さない実行を含む。

## 共通の順序

版の場所には、初期状態、writerが一度取得したlock、変更中の印、完了した新しい版の順にだけ書き込まれる。writerは一体で取得を一度成功させるまで書き込まない。書込みのスレッド内順序と同一場所のcoherenceがその変更順序を固定し、失敗したCASやreaderは版の場所を変更しない。版の値はこの境界で周回しない。

各読み取りの試行を、最初のAcquire loadが観測した版で場合分けする。

- **初期版または取得中の旧版。** dirtyの印を含まない間は、この場所の観測が表す論理版は0。readerがwriterのフィールド書込みを一つでも読んだとする。その書込みは変更中の印 (M) とRelease fence (F_W) にスレッド内で後続する。readerのフィールド読取りの後にはAcquire fence (F_R) と再検査用の版読取り (R) がある。その `rf` を介して (F_W) が (F_R) に同期するため、(M) は (R) に `hb` 先行する。従って (R) は (M) より古い版の書込みを読めない。その結果は変更中の印か新しい版となり、どちらも比較を通らない。比較を通った旧版の観測は初期のフィールド値で構成される。
- **変更中の版。** 読み取りの入口で再試行するため、値の組を受理しない。
- **完了した新しい版。** 完了を知らせるRelease storeが最初のAcquire loadと同期し、当該更新が書いた全フィールドは後続の読取りに `hb` 先行する。coherenceは更新対象の位置についてそれ以前の値を排除し、後続のwriterはこの境界に存在しない。比較を通った観測は論理版1の更新と一致する。

フェンスを使う論証で参照している `rf` は、読取りが実際に後続フィールドの書込みを供給元とした場合の辺である。版の最初と最後が一致したこと自体から `hb` を推論していない。

## EA003のproperty

初期の組は `tid=1, left=6, right=14`。更新は `tid=2, left=8, right=19` を書く。旧版（0）の取得中に読取りを始めることを許している。比較で無視する `LOCKED | INTENT | LATEST` は、`MODIFYING` と版の高位bitを保つため、変更中と新しい版はいずれも旧版の再検査に合格しない。変更中に始まったreaderは `busy` の判定で再試行する。合格した `value_matches` に渡るのは各版に対応する一方の組である。

## EA004のproperty

permutationの書込み元は初期化とwriterだけで、値は0または1。最初の `assert(slot < SLOTS)` は常に成立する。旧版で permutation=0 を読んだ場合は、writerが触らないslot 0の `key=1, value=2` を読む。旧版の検査中に permutation=1 を読んだ場合は、その読取りの `rf` が共通論証のフェンス同期を与え、変更中または新しい版で再検査を失敗させる。完了版を観測した場合、公開による `hb` から permutation=1、slot 1の `key=1, value=7` を読む。比較 `(before ^ after) <= LOCK` は最下位のlock bitだけの相違を許す。dirty bitや版bitの差は比較を失敗させる。

これらの証明は有限snapshotの値ペアだけを判定する。原版の言語、実装に含めなかった計算経路、待機の進行性については別の対応が必要となる。A1〜A3を判定根拠に用いていない。

[EA003契約](../../benchmark/sealed/design/eval-a/inputs/baseline/EA003/contract.md) · [EA004契約](../../benchmark/sealed/design/eval-a/inputs/baseline/EA004/contract.md) · [RC11原論文](../../references/preflight/rc11/paper.pdf) · [訂正](../../references/preflight/rc11/corrigendum.html)
