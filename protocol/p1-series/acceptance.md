# 系列と採否の確定

選択した17対象・14系列の割付を引き継ぐ。TrainはF03〜F05の8件、DevelopmentはF06〜F08の8件、評価AはF01・F02・F09、評価Bの採用はF10〜F12とする。F13のB004は留保する。F14はCxlallocの由来を表す系列として記録し、B005の有限射影は探索用に保存する。構成要素で層別してもSiloとMasstreeは同一familyとして集計する。 [候補系列台帳](manifest.json) · [独立実装監査](implementation-review.md)

独立監査に渡せなかったLinux 5点とSynCord 2点は、統括がP0保存版の実バイトを照合した。T07の `islt_commit` 削除経路は旧ノードをlevel 0からReleaseで外し、`locked=true` の参照減算、INVALID tag公開、`destroy=true` の2回目の減算へ進む。`isln_decrement_refs` の旧値1が `call_rcu` を登録する。`__isl_find_node` はAcquireでprevを読み、DELETEDを追う。B003は固定キーと1レベルのこの経路を射影する。通常実装ではread-side区間を呼出し側が提供するため、候補の区間とunlinkからcallbackまでの順序は公開TREE_RCU契約に依存する。T09では固定qspinlockにWAIT nodeの選択、停止条件、リストの付替えおよびカスタム比較hookを確認した。公開ケースは固定された候補列と純粋な選択条件を扱う。 [P0固定版とハッシュ](../p0-spec/sources.json) · [B003契約](../../benchmark/sealed/design/eval-b/B003/input/contract.md)

評価BはB001の固定edge・論理CAS2・固定寿命、B002の公開済み1依頼の整列mixed-width x86-64 TSO射影、B003の固定1レベルのLKMM＋TREE_RCU外部契約を、有限ケースとして採用する。実環境への適用には手法別の対応を確認する。B002の既存コンパイル記録の幅・順序は有限入力に対応し、元バイナリの全ABI・stack切替境界は外部契約として残る。B003のcallback契約を検査器で実体化する場合、unlinkとgrace periodの順序を保存する必要がある。 [評価Bの候補台帳](../../benchmark/sealed/design/eval-b/candidate-inventory.json)

B005とF06は、固定1要素に射影すると、旧headに対してlinkを準備し、tag付きheadのCASで公開し、受取り側がheadのCASで所有権を移す遷移を共有する。次を読む単一claimとリスト一括detach、ordering、tag更新は個別に対応させる。単一host・無故障の有限oracleは受け入れ、留保系列への転移比較は対象外とする。CXL固有の結果には、固定したhost間coherenceと原子性、必要なhelping、fault・永続化・回復の参照モデルと独立根拠が必要。 [B005の有限oracleレビュー](../../adjudication/b005/review.md) · [F06との照合](implementation-review.md#6-b005-versus-f06-and-family-action)

原実装の機構との対応が取れたケースも、容量、タイムアウト、呼出し側とprimitiveの仮定を記録した有限射影として採用する。§5の観測包含両方向は証明済みの範囲を除き `unknown` とし、A1〜A3の実行経路・アクセス幅・CAS失敗・再利用・待機・計装同期の対応を後続の資産受入に渡す。 [配布とP2の検査範囲](distribution.md)
