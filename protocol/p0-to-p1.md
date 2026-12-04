# P1に引き渡す対象と境界

対象と共有範囲は [P0対象調査](p0-spec/README.md) と [固定ソース一覧](p0-spec/sources.json) に基づく。以下はP1でケース化する範囲。実装系列とケースの確定は、抽出した実ファイルと独立oracleを照合してから行う。

| 用途 | 対象 |
|---|---|
| Train | T04とT09を同系列、T05とT16をそれぞれ別系列とする。T09は固定カーネルのpolicy変更を含む。 |
| Development | T12とT13を同系列、T10とT17をそれぞれ別系列とする。T12、T13はいずれもケース化する。 |
| Test 評価A | T01のSPMC span list、T02の直接 `RwLock`、同系列のT08 tupleとT11 node version。4構成要素分の基準snapshotと留保ケースを検討する。 |
| Test 評価B | T03の点操作、T06の公開後のdelegationと完了通知、T07の区間リンク・局所同期、T14のORC11形式化、T15の共有metadata。T15のhost間coherenceとcrash recoveryは参照モデルとoracleが確立した境界から扱う。 |

T01のremote MPSCとT16のqueueには、末尾交換とlink公開の重複がある。T01は版付き単一CAS2でdummyを交替するSPMCに範囲を固定する。T02のMCSとT04のAQSには、tail交換とpredecessorのnode公開を使う共通手順がある。評価AのT02では `RwLock` のreader/writer状態と解放・可視性を対象とする。T06の比較用AQSはT04に由来するため、T06の配布はKOMbの選択範囲に限る。選択範囲が基盤queueのhandoffに広がる場合は系列を再点検する。

X13の第一候補はT01でのspanとnodeの保存。固定arenaとpropertyを保ち、consumer数、consumerごとのpop上限、spanの再投入回数を個別に変える。再投入による所有権返却、CAS2の成功・失敗、tag幅と周回の扱いを固定し、基準境界に対応するE1の候補と3境界をP1で独立に判定する。

4構成要素ずつを各区分でケース化し、各構成要素で初期案と同じケース数・反復数を使う場合、P3aとP3cはそれぞれ準備32、解析64セッションとなる。評価AはE0が160、E1が1,920、E2が320、補助実験はX7が240、X13が15で、評価Bを除く小計は2,847。Train、Development、評価Aの独立系列数は各3件。最終数は独立oracleと公開予備実験の精度・残枠・所要時間を確認して凍結する。
