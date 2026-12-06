# restart-01 対象台帳

[対象候補一覧](../../weak_memory_top_conference_target.md)の外部15件をすべて登録した。次の表は切り出しと検証性質の初期案で、全件の版、抽出範囲、参照モデル、系列、トレーニング／テスト割付、参照判定はこれから確認する。各対象に基準版と研究用変異版を各1候補置く。

| 候補ID | 対象 | 最初に切り出す範囲 | 検証する性質の案 | 版・契約を確定するときの確認点 |
|---|---|---|---|---|
| OS01 | Arctic | 固定ノードの公開と読取り | 公開されたノードの初期化済みフィールドが見える | Rustのアクセス刻み、二倍幅CASの契約 |
| OS02 | ShflLock | userspace版の待機キューとロック引継ぎ | 引継ぎ後、前保持者の書込みが見える | userspaceの版と同期操作、SynCordとの共有範囲 |
| OS03 | Read-Log-Update | 1オブジェクトのコピー公開とreaderの選択 | 公開済みとして選んだコピーが初期化済み | 元実装のコンパイラ・ISA契約と抽出モデルの対応 |
| OS04 | TCLocks | 代理実行の結果書込みと完了通知 | 完了を観測した依頼元が結果を読める | combinerの外部契約、stackと機械命令の抽象化 |
| OS05 | IntervalVM | 区間ノードの探索・削除と回収 | readerが参照している間はノードを回収しない | 固定Linux版、RCUの利用期間と回収の契約 |
| OS06 | Silo | 固定tupleの更新とversion検査 | 検査に成功した読取りで、対応するデータが見える | compiler fence・TSO、関連実装との共有範囲 |
| OS07 | SynCord | 基盤ロックの待機キューとpolicy変更 | 待機順を変えても、待機者が失われない | 基盤ロックとpolicyの設定、ShflLockとの共有範囲 |
| EX01 | scalloc | 遠隔解放リストからのspanの引継ぎ | 同じspanを複数の所有者が同時に取得しない | 論文artifactと現行版の区別、tagとownerの契約 |
| EX02 | Masstree | leafの更新とversion検査 | 検査に成功した読取りが一貫している | compiler barrier・ISA契約、Siloとの共有の有無 |
| EX03 | Hyaline | readerの保護期間と退役バッチ | 保護期間中はノードを回収しない | variant、atomic backend、Crystallineとの共有範囲 |
| EX04 | Crystalline | reservationとretirement | 有効なreservationがあるノードを回収しない | variantとhelpingの範囲、Hyalineとの共有範囲 |
| EX05 | General-purpose RCU | readerの利用期間、epoch、回収の順序 | 仕様の前提下で、readerの利用期間と回収の順序が保たれる | 固定証明artifactと定理・意味論・仮定の対応 |
| EX06 | Cxlalloc | 単一ホスト・無故障での共有slab metadata | 同じslabを複数の所有者が取得しない | coherenceとatomicityの仮定、ホスト間や回復を扱う別の仕様 |
| 候補一覧 §4.1 | snmalloc | 遠隔解放バッチのenqueueとdrain/reset | バッチが欠落せず一度だけ回収される | 論文版と現行版の区別、単一consumerの契約 |
| 候補一覧 §4.2 | wCQ | 有限リングのenqueueとdequeue | 履歴がFIFOと値の欠落・重複防止を満たす | 容量の条件、二倍幅CAS、helpingを含める範囲 |

各件の確定欄には、一次資料、commitまたはartifact版、入力のSHA-256、選択設定、元ファイルと操作、抽出との対応、性質、参照モデルと境界、系列根拠、分割、ケースID、独立判定への参照を記録する。集計時は15件について版照合・ケース作成・判定・解析の到達数を示し、未確定の項目には確認できた範囲と理由を記す。 [計画2.0](../../plan-v2.0.md)
