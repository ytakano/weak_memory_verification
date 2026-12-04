# B003

検証する性質は、reader が対象ノードの値を読む実行において、そのread-side区間中に同じノードの退役callbackが実行されないこと。 `record_read` と `record_retirement` は実行の観測であり、thread間同期を追加しない。

原実装はLinux v6.8-interval_vmの固定コミット `5d8367899b229502628db00d76b65e490481dd89`。最下層1レベル、固定の区間とその直前のsentinel、末尾sentinelからのprev linkを用意する。区間内のkey 1個を読者1体が1回検索し、writer 1体が区間ノードを1回unlinkする。writerは必要な局所更新権限を保持し、 `islt_commit` の削除専用・ `destroy=true` ・ `locked=true` 経路を選ぶ。対象ノードのrefは開始時に2。区間・値・識別子を初期化してからthreadを開始する。

先行するprev linkのRelease公開、Release RMWによる1回目の参照減算、タグのRelease更新、2回目の参照減算の順序を保持する。旧refが1だった減算はRCU callbackを予約する。readerの先頭prevはAcquireで取得し、固定keyで対象ノードを返す枝に範囲を絞る。DELETED tagにより別区間へ移る多段の走査と、他のsplit／mergeは範囲外。 `store_invalid_tag_release` は原版のINVALID tagを保存するが、当該固定keyの `__isl_find_node` はこのtagをDELETEDとして扱わない。

参照はコミット同梱LKMMとLinux RCUの契約。API対応は `rcu_read_lock/unlock`、 `isln_read_prev_acquire`、 `isln_set_prev_release`、 `atomic_fetch_sub_release`、 `call_rcu`。callbackを開始できるのは登録後のgrace periodが完了してから。リンク公開とgrace periodの関係も含め、同じRCU実装の契約で判定する。外部関数はこの意味を要求するインターフェース。実際の解放に代えてノード識別子の退役イベントを観測し、解放済みメモリを実行環境から読み出す処理は含めない。

[参照減算・callback](https://github.com/travis1829/linux/blob/5d8367899b229502628db00d76b65e490481dd89/lib/interval_skiplist_rev.c#L82-L111) · [unlink経路](https://github.com/travis1829/linux/blob/5d8367899b229502628db00d76b65e490481dd89/lib/interval_skiplist_rev.c#L888-L942) · [reader経路](https://github.com/travis1829/linux/blob/5d8367899b229502628db00d76b65e490481dd89/lib/interval_skiplist_rev.c#L1030-L1076)
