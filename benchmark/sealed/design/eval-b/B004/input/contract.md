# B004

検証する性質は、登録済みguardで保護を確立したreaderがguardを解除する前に、同じ保護対象の解放が起きないこと。参照はPLDI 2025のv2 artifactに含まれるORC11の埋込み言語とguardの契約。

入力 `code.v` はZenodo record 15167032のv2 source ZIPに収録されたRCU実装。登録済みdomain1個、guard用slot1個、読者1体、対象ブロック1個、退役・回収側1体とする。無効なguardの再利用、ポインタの再割当て、同じブロックの重複退役を許さない。readerは当該domainのguardを一度activateし、APIの保護条件を確立したポインタを一度読み、guardを一度deactivateする。回収側は論理的なdetachと退役権限を満たしてから一度retireし、最大3回reclamationを試みる。

 `rcu_guard_activate`、 `activate_loop`、 `rcu_guard_deactivate`、 `may_advance_loop`、 `try_advance`、 `rcu_domain_do_reclamation` の操作を対象とする。各activationのepoch再読込みは最大3回。上限に達した枝は未完了とする。1 slotの探索、SeqCst fence、epochのRelaxed loadとRelease CAS、Acquire slot読取り、退役epochとの比較を維持する。入力のビルドは同じv2 artifactの言語・Iris依存を使う。

[公式v2 artifact](https://zenodo.org/records/15167032) · [論文](https://doi.org/10.1145/3729246)
