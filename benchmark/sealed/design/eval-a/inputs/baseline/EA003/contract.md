# EA003

固定元は [Silo dbtuple](https://github.com/stephentu/silo/blob/cc11ca1ea949ef266ee12a9b1c310392519d9e3b/tuple.h)。C++ の x86-64 コードから、単一 tuple の in-place 更新に関する C11 モデルを抽出した。検査対象は RC11 上のモデルの property。元コードの GNU C++／x86-TSO と compiler fence の対応は独立に監査する。属性は EXTRACTED。

| 原コード | モデル |
|---|---|
| lock 344行の CAS と write intent | overwrite が lock/intention bit を同じ32-bit header に CAS。成功 Acquire、失敗 Relaxed |
| mark_modifying 449行、write_record_at 875–887行 | 変更中 bit を通知し、Release fence の後に toy payload 2語と TID を更新 |
| unlock 381行 | version を32だけ進め、lock/intention/modifying を除去し Release で公開 |
| reader_stable_version 509行 | header を Acquire で読み、modifying が立つ間を再試行。基準ケースは write intent で待つ必要のない呼出し |
| record_at 683行、reader_check_version 555行 | TID と payload を読み、Acquire fence の後で header を再確認。LOCKED／INTENT／LATEST を比較から外す |

tuple は固定長かつ non-tentative の latest レコード。対象 TID の上限は全モデル版の TID 以上。利用側は reader が lock を保持しないこと、writer は tuple を lock し単一の in-place 書換えに必要な容量を既に確保していることを満たす。chain、spill、delete、寿命管理、永続化、transaction 全体は範囲外。抽出は volatile・通常メモリアクセスと compiler fence を C11 atomics／fence で表したもので、抽出 fence の HB は元コードの compiler barrier の HB とは区別する。

property は受理した read の TID と2語の組が検証した header 世代の論理レコードと一致すること。toy payload は世代から決まる。writer 1／reader 2、各1操作、再試行4。再試行上限は BOUND_REACHED を報告し、成功していない read を論理レコードとして扱わない。観測用の共有 atomic は追加していない。
