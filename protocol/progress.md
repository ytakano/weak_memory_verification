# 実験の段階記録

計画は [plan.md v1.6](../plan.md) に従う。段階の状態は §16 の完了条件に対する判定を記録する。

## 2026-12-04 P0の開始時監査

開始時の HEAD は `00e1970`。`main` は `origin/main` より1コミット進んでいた。既存の未追跡成果は [Dartagnanビルドログ](../environment/p0-tools/logs/a3-build.log) で、SHA-256 は `f2224c3841e503ab94a47b562820eb7ce800a830b24f24b2ade5adf47faa7990`。ログは Dartagnan 4.5.0 の JAR 作成成功を示す。開始時に §15.1 の配布済みケース、独立採点、凍結割付、実行台帳、評価用skillおよび論文成果物は見つからなかった。ルートと親ディレクトリに `AGENTS.md` は見つからなかった。

| 段階 | 状態 | 証拠と残件 |
|---|---|---|
| P0 | 実施中 | 一次資料を照合した。全17対象の契約・境界、各ツールの公開確認セットと意味論の照合を進めている。下記の担当間引き渡しを参照。 |
| P1 | 未完了 | 系列割付、凍結前のケース、独立oracleとSC対照、X13の3境界分のoracleが必要。 |
| P2 | 未完了 | 計測と隔離を備えたrunner、公開ケースでの回収・上限・再開試験が必要。 |
| P3a | 未実施 | 事前登録とTrainのS0公開予備実験が必要。 |
| P3b | 未実施 | 公開S0観察に基づくskillと手順別の根拠が必要。 |
| P3c | 未実施 | DevelopmentのS1公開予備実験と本評価・補助実験の凍結が必要。 |
| P4 | 未実施 | E0の全割付、準備資産と受入、使用量が必要。 |
| P5 | 未実施 | 評価A・BのE1の全割付、結果、独立採点が必要。 |
| P6 | 未実施 | E2の全割付と引き継ぎ元、結果、独立採点が必要。 |
| P7 | 未実施 | X7・X13の全割付と独立採点、対応するE1、主要7比較と図表の再生成が必要。 |
| P8 | 未実施 | 日本語論文、根拠に対応する主張、評価版skillの整備が必要。 |
| P9 | 未実施 | 確定した日本語版の英訳と整合性確認が必要。 |

### 入力と実行環境の確認

- [参照資料の照合記録](p0-preflight-references.json) は保存版37ファイルのSHA-256と、固定コミットのGitオブジェクトに照合した17ファイルを示す。[照合コマンド](../environment/check_preflight_references.py) で再実行できる。
- Codex CLI 0.174.0 で ChatGPT 認証を確認した。`account/rateLimits/read` の Codex 枠は Pro、1週間、使用率2%、更新は 2026-12-10 07:27:55 UTC だった。アカウント全体の観測値として扱う。[起動前の観測台帳](quota-observations.jsonl) と [再確認記録](p0-quota.json) は [取得コマンド](../environment/read_codex_quota.py) で再取得できる。
- 既定のコマンドサンドボックスは `bwrap: loopback: Failed RTM_NEWADDR: Operation not permitted` で停止した。直接の非特権 namespace 試験でも uid map の設定が拒否された。ローカル Docker のネットワークなし・非rootコンテナで、cgroup v2 の `memory.max=67108864` と `memory.swap.max=0` を確認した。`systemd-run --user` の一時単位でも同値を確認した。P2では試行全体の隔離・制限・ログ回収を確認する。
- P2の事前確認として、CLI 0.174.0 のローカル生成スキーマに `thread/tokenUsage/updated` と `turn/interrupt` があることを確認した。CLI の `features list` では `shell_tool`、`multi_agent`、`multi_agent_v2` は設定で無効化できたが、`features.unified_exec=false` を指定しても `unified_exec` は `true` と表示された。P2では実際に公開する操作を記録し、許可外の実行や入力閲覧に対する拒否を同じ権限で試験する。

### 担当間の引き渡し

| 担当 | 許可入力 | 書込先 | 関連ID | 受入条件 | 状態 |
|---|---|---|---|---|---|
| 仕様・ケース設計 | 計画 §§3–6、7.3、16.1、対象一覧、分割指針、保存済みの一次資料と公開ソース | `protocol/p0-spec/` と専用一時領域 | T01–T17 | 全件の版・ソース箇所・原言語・前提・性質・モデル・境界と系列の根拠を提出 | 調査中 |
| 検証ツール・意味論 | 計画 §§3–5、6.3、7.3、16.1、保存済みの一次資料と公開ツール | `environment/p0-tools/`、`benchmark/public/memory-model/` と専用一時領域 | 公開のメモリモデル確認セット | A1〜A3 の版・経路・実効設定・観測・意味論上の適用範囲を再現可能な形で提出 | 調査中 |
| 統計解析 | 計画 §§2、6.2、9、10.1、11.4、12–14、16.1、20 と分割指針 | `analysis/pilot-design/`、`protocol/pilot-design/` | 公開予備実験前の精度シナリオ | family・ケース・独立準備試行による精度と割付数の違いを再生成できる形で提出 | 試算中 |

### P0完了とP1への引き渡し

17対象の採用候補、原言語、抽出箇所、呼出し契約、property、参照モデルと探索境界を照合した。補助版を含む22の固定ソース記録について、101件のGit blobと7件の保存カーネルファイルのSHA-256を再計算し、PLDI 2025 RCUの公開v2アーカイブのSHA-256と配布元MD5も一致した。[対象仕様](p0-spec/README.md)、[固定ソース](p0-spec/sources.json)

公開確認セットの12分類をA1〜A3で実測した。LoomのSeqCstとweak CAS、Miri-GenMCのspurious failure設定、Dartagnanの要求境界と実効境界を確認した。RustのA2候補はMiri-GenMC、CのA2候補はGenMCのLLVM経路。CのA3候補はLLVM IR、RC11 CATとC11 target。実験的GenMC Rust経路とDartagnanのRust直接IRは試した入力で内部エラーとなった。CAS2とnative `i128`、外部対象全体の対応、CXLのhost間coherenceと回復は後続で確認する。[公開入力](../benchmark/public/memory-model/README.md)、[経路と制約](../environment/p0-tools/README.md)、[ファイルハッシュ](../environment/p0-tools/SHA256SUMS)

診断を含む114回のツール呼出しについて終了値と実行ログを照合した。経過時間の合計は119.64秒、user＋system CPU時間の合計は237.27秒。最大RSSが最も大きかった呼出しはRust直接IRのDartagnan診断で12,220,664 KiBだった。各呼出しの計測で、試行全体のピークとは測定範囲が異なる。既存のDartagnanビルドの経過時間は46.282秒。P0で評価セッションを起動した件数は0。[呼出し別計測](../environment/p0-tools/results.tsv)、[ビルドログ](../environment/p0-tools/logs/a3-build.log)

P0の仕様・ツール両担当の成果を受け入れた。標本配分の仮定を公開計画から試算し、別の実行で3つのCSVのバイト一致を確認した。精度とskill作成予算の提案はP3a前の事前登録に引き継ぐ。[受入台帳](handoffs.jsonl)、[精度の提案](pilot-design/proposal.md)、[統括使用量の観測](p0-coordination-usage.json)、[仕様担当使用量](p0-specification-usage.json)、[ツール担当使用量](p0-tooling-usage.json)

再開地点はP1の系列・ケース確定。T02の評価A候補には直接 `RwLock` を採用し、T01のSPMCをX13の第一候補とする。系列内の複数対象を含める規模案を残した。P1で評価側の領域にsnapshot、境界、独立oracleとSC対照を整備する。[P1に引き渡す対象と境界](p0-to-p1.md)

## 2026-12-04 P1着手

Train・Developmentの公開ケース設計と評価Aのケース設計を分担した。評価Bは統括がB001〜B005の候補を配置した。B001・B002・B003・B005はオブジェクト生成まで確認し、B004は公式アーカイブのソースとライセンスを照合した。B002の抽出ではGCC 13.3.0で結果の32-bit store、状態の16-bit store、依頼元の上位byteから始まる読み取り順序を確認した。構文・コンパイルの確認は準備記録とし、性質の判定は独立oracleに渡す。[評価Bの候補と入力hash](../benchmark/sealed/design/eval-b/candidate-inventory.json)

公開Train・Developmentは各8件の入力のhashを再照合した。評価Aは基準4件、E1候補48件、E2候補8件、X13の追加境界3件をC11として構文確認し、63件のSHA-256を再照合した。X13の基準境界を含む4つのIDが候補一覧に存在することを確認した。[公開ケース台帳](p1-public-design/manifest.json)、[中立引き渡し台帳](handoffs.jsonl)

評価Aのケース設計担当と独立oracle担当の最初の作業は、自動レビューのサイバーセキュリティ上の懸念で途中終了した。保存分を候補として保持した。RC11・SCの有限チェッカーを公知の小テストで再実行し、別の担当による公開21クエリの監査結果を照合した。抽象イベントだけを渡した独立のレビューにより、B001・B002は固定した有限snapshotでのoracle受入まで進んだ。[公開チェッカーの範囲](../adjudication/oracle/README.md)、[中立引き渡し台帳](handoffs.jsonl)

再開地点はP1。残りの個別ケースの独立根拠、違反ありに対するSC対照、X13の4境界すべての判定、系列と分割の確定が必要。E2の8候補はリンク先のE1と対象・property・参照モデル・基準IDが一致し、X13の3追加境界はそれぞれ別の1パラメータだけを変更することを確認した。本評価と予備実験のCodex試行は未起動。

## 2026-12-04 P1の独立判定とP2のローカル試験

公開Train・Development 16件の独立判定、必要なSC対照7件、X13の基準と追加3境界の判定を照合した。記載された入力と証拠のSHA-256は [照合コマンド](check_p1_handoffs.py) で再確認できる。評価Aの公開基準4件も有限snapshotのoracleを受け入れた。X13のEA303は公開基準EA001と同一バイト・同一境界なので、E0で提供済みの境界として記録する。X13のトークン差や成功率差を規模だけに帰属させるには、この事前提供の影響を別に扱う必要がある。[中立受入記録](p1-oracle-intake.json)、[系列監査](p1-series/README.md)

17対象を14系列に整理した。B003はLinux v6.8 TREE_RCUの公開された非同期callback契約を前提に有限snapshotのoracleを受け入れた。B005は単一host・無故障の有限snapshotのoracleを受け入れた。DevelopmentのF06と共有する状態遷移の範囲、およびCXL特有のcoherence・回復を扱う参照モデルは未確定のため、転移評価の主比較への投入を留保する。P1の再開地点は評価Aの留保ケースとE2、評価BのB004の証明再検査、実ファイルと元実装の対応および対象別の受入確定。[受入台帳](handoffs.jsonl)

P2の独立したローカル試験として、模擬ジョブの復旧6件を再実行した。予約直後と受理直後の強制停止から、残枠不足でも受理済みの回収が進み、未受理は残枠回復後に予約済みIDで一度だけ実行された。別のDocker fixtureではS0のSKILL読取り拒否とS1の実ファイルSHA-256・読込時刻を確認し、64 MiBの制限下でOOMを発生させ、コンテナ終了後に提出物を回収した。実Codexセッションでの動作、トークン数と停止制御は残っている。予備実験と本評価の試行数は0。[復旧試験](../runner/README.md)、[隔離試験](../environment/p2-isolation/README.md)、[隔離試験の証跡](../environment/p2-isolation/evidence.json)

CLI 0.174.0の通知スキーマを入力として、累積usage、上限超過、合計未取得時の部分観測を記録する部品を追加した。復旧6件と合わせて、模擬試験15件が通過した。実プロバイダーの使用量が終了まで完全に取得できたことを確認する経路は、実セッション試験で確立する。[使用量の処理](../runner/app_usage.py)、[模擬通知の試験](../runner/test_app_usage.py)

B004の証明環境はZenodo record 15167032のv2イメージを使用する。2026-12-04に短い転送が時間上限に達したため、`/tmp/wmv-p1-rcu-v2-x3xews8f/artifact.tar.gz` の保持済みバイトから転送を再開した。再開地点は転送の終了状態と配布元MD5 `0cf6b7cc71ec79279f4549bf165a2e93` の照合。その後に固定ソースの対応とRocqの再検査を行う。[公開artifact](https://zenodo.org/records/15167032)

## 2026-12-04 B004のRocq再検査と独立判定

Zenodo record 15167032 v2の保存済みZIPとイメージを照合し、ZIP内の `code.v` が固定snapshotと同一であることを確認した。Codex CLI 0.174.0はChatGPT Pro認証で、再起動前のCodex枠は週間使用率7%、更新は2026-12-10 07:27:55 UTCだった。初回は非対話用の担当ツール承認設定により資料取得が中断した。担当別の入力制限を維持して設定を修正し、新規履歴の二担当を並行起動した。最終ログ確認担当の起動前にも週間使用率8%を確認した。Rocq検査はネットワーク無効のコンテナで専用領域を使って実行した。既存コンパイル済みの基底RCU・traversal RCU・ORC11 adequacyの3ライブラリを依存込みで `coqchk` 再検査し、終了コード0を得た。対象18宣言の `Print Assumptions` にグローバル公理への依存は出なかった。依存ライブラリ全体の要約には3件の公理が出た。 [再検査ログ](../adjudication/b004/replay/kernel.log)・[担当報告](../adjudication/b004/replay/report.md)

B004は `UNRESOLVED`。固定実装のretireが内部guard用の新規slotを確保するため、物理1 slotの境界との対応が残る。次の再開地点は、この境界と対象ブロックの保護確立・解除および `Dealloc` をORC11の実行接頭辞に対応付け、上限到達枝まで根拠を確認すること。今回の独立判定の記録は完了。P1全体は継続中で、予備実験と本評価の試行は今回起動していない。[独立照合](../adjudication/b004/mapping/report.md)・[B004判定](../adjudication/cases/B004.json)・[引き渡し](handoffs.jsonl)

## 2026-12-04 P1採否と分割の確定

P1の選定を完了した。17対象・14系列からTrain 8件、Development 8件を公開セットとして採用した。評価Aは公開基準4件、E1の47件、E2の8件を採用した。E1の内訳は `VIOLATION` 31件、`SATISFIES_IN_SCOPE` 16件。違反31件のSC対照は `SC_VIOLATION` 18件、`SC_SATISFIES` 13件。EA123は、独立報告の反例が3回目の成功に依存し、共通契約の「成功最大2回」と候補の試行上限の関係が未確定のため、`UNRESOLVED` として主比較から留保した。X13は4境界を採用した。EA303はEA001と同一入力・同一境界でE0提供済みのため、基準再利用条件付きの比較に使う。 [EA統括受入](../adjudication/eval-a-review.md) · [確定台帳](p1-series/acceptance.json)

評価Bは有限契約のB001〜B003を採用した。B004は、retire内部のguardによる2番目の物理slotと1 slot走査の不整合、同一割当てIDの論理資源とORC11実行接頭辞の対応が残り、`UNRESOLVED` とした。再開には別契約候補でのslot境界と、具体的なクライアントでの保護確立から解除までの `Dealloc` 不在の導出が要る。B005は単一host・無故障の有限oracleを採用済みとし、F06との状態遷移の重複から独立系列への転移比較を対象外とした。CXL固有の比較はモデルと独立根拠の確立後に再開する。 [B004追補](../adjudication/b004/followup/report.md) · [境界改訂候補](../adjudication/b004/followup/bound-candidate.md) · [系列と採否](p1-series/acceptance.md)

中立IDで重複を除く84件の内訳は採用81、留保2、対象外1。X13の基準EA122はE1にも含む。評価Aの4構成要素は3 familyで、比較規模と精度、割付はP3cの凍結に引き渡す。各手法の元実装・検査経路への対応は有限oracleの範囲を添えて後続の資産受入で確認する。 [確定台帳](p1-series/acceptance.json)

独立oracle4担当、評価B担当、系列監査担当を新規履歴で起動した。起動前の2回の観測はChatGPT Pro・週間使用率8%、更新2026-12-10 07:27:55 UTC。既定のコマンドサンドボックスはloopback初期化で停止したため、担当別の実行環境ではLandlockと許可リスト付きの読取り・提出操作を使い、固定入力への書込み、他担当領域、評価台帳、相対パスによるリスト外読取りの拒否を確認した。各担当の入力ハッシュ、提出先、観測使用量を保存した。公開予備実験と本評価の起動は0件。 [委任証跡](../adjudication/p1-delegation.json) · [引き渡し台帳](handoffs.jsonl)

§16のP1要件のうち、系列割付、評価A・Bの採用対象、根拠、family分類、配布上の情報隔離条件を確定した。P2では実runnerで配布ファイル・参照先・他run・評価側領域へのアクセス、S0/S1の入力差、使用量と復旧を検査する。 [配布範囲](p1-series/distribution.md)

既存のTrain・Development 16件とX13の4境界の受入証跡を再照合した。新規確定台帳の84中立ID、追加引き渡し9件、284のパス・ハッシュ照合、E1/E2/公開基準の対応とSC対照の整合を確認した。固定した元実装108ファイルと既存引き渡しの成果物もSHA-256が一致した。公開RC11/SC検査器の21クエリ、禁止グラフ・不正証明書・打切りの検査が通過した。 [既存受入の照合コマンド](check_p1_handoffs.py) · [公開モデル検査](../adjudication/oracle/README.md)

## 2026-12-04 P2の定額枠での実試行と受入

公開ケース `P1-2G5Y` で実Codexを1セッションずつ5件起動した。準備、S0/S1の解析、変更追従が正常終了し、トークン上限による停止で `BUDGET_EXHAUSTED` を記録した。S0/S1の両方で合成した評価側・他runファイルへの試行内操作を拒否し、S1の明示読込は期待SHA-256に一致した。読込時刻を保存し、本文の34トークンはバイト数による推定と明記した。すべてP2のrunner試験として記録した。[実試行と再現](p2/README.md) [起動先の記録](../runs/p2-live/jobs.json)

公開入力を使う永続起動先で、予約直後・受理直後の停止、枠不足と回復、照会不明、E0相当の資産確定後の受入再開を確認した。実子プロセスと起動先が記録した実行数は各1回。ローカルDockerでは時間・CPU停止後の提出回収とcgroupのOOMを再確認した。A1〜A3の固定検証器経路は公開litmusで点検した。[復旧証跡](../runs/p2-local/recovery/evidence.json) [Docker隔離](../environment/p2-isolation/staged-replay.md)

P2の完了判定は保留。実試行は生usageと終了時までに観測した部分値を保存した。発行済みリクエスト・再試行を含む最終合計の根拠が不足しているため、段階別の初期上限は試算までとした。A1〜A3の実Codex権限と試行全体・呼び出し別の資源測定、指定ワークスペースとのID照合も残っている。P3と本評価への算入は0件。[条件別受入](p2/acceptance.json) [上限試算](p2/token-limits.json) [証跡のSHA-256](p2/SHA256SUMS)

## 2026-12-04 P2の検証器統合と再検証

A1〜A3の実試行割付と共通systemd sliceの経路を追加した。合成App Serverと固定Dockerで4検証呼び出し、呼び出しID再送、合成ファイルの読取り拒否、提出・撤回・最終提出の回収を確認した。実行中の検証器に対する停止とusage回収、起動前検査失敗時の同一run IDの保持、公開復旧試験も再確認した。[ローカルrun記録](../runs/p2-local/resume-02/records.jsonl) [A1〜A3の割付](p2/assignments-verification.json)

P2は保留。ホストのsystemdが専用scopeの作成に対話認証を要求したため、共通sliceの実プロセス検証とA1〜A3の実Codex起動を保留した。固定版の通知からは発行済み処理・再試行を含む最終合計を確定できず、段階別の初期上限は試算のままとした。指定ワークスペースIDは今回の環境で未設定だった。既存の定額枠での実試行は5件、新規実試行とP3・本評価への算入は0件。[環境確認](../runs/p2-local/resume-02/environment-check.json) [受入条件と再開手順](p2/README.md)

## 2026-12-05 P2の再検証と受入判定

固定DockerでA1〜A3の4検証呼び出しと呼び出し別の資源計測を再確認した。公開入力のS0/S1配布、合成ファイルの参照拒否、時間・CPU・OOM停止後の提出回収、枠不足時の監視と同一run IDでの再開を再検証した。実Codex既存5件の生通知を再生し、保存済みの部分値、内訳、停止時の観測超過と照合した。今回の新規実Codex試行とP3・本評価への算入は0件。 [ローカルrun記録](../runs/p2-local/resume-03/records.jsonl) [使用量再集計](../runs/p2-local/resume-03/usage/replay.json)

P2の保留は4件。ChatGPT Proの週枠残量86%を観測した。専用sliceは未準備で、systemdの管理権限照会は認証を要求した。A1〜A3の実試行は、専用sliceと正規権限を用意し、共通cgroupのローカル検証を通した後に再開する。指定ワークスペースは `WMV_P2_WORKSPACE_ID` の正規設定後に照合する。発行済み処理・再試行を含む最終トークン合計の根拠が不足しており、段階別初期上限は試算のまま維持した。 [環境確認](../runs/p2-local/resume-03/environment-check.json) [受入台帳](p2/acceptance.json)

運用者が専用sliceと実行権限を用意した後、合成App Serverと固定Docker検証器でA1〜A3の共通cgroupを確認した。4呼び出しの個別cgroup、実効上限、資源計測と最終提出の回収を確認し、試験専用scopeの停止も検証した。A1〜A3の実試行は同一run IDで再開できるよう予約した。予約済みIDの専用sliceとscope権限を準備し、起動前条件を再確認する。新規実Codex試行は0件。 [共通cgroupのrun記録](../runs/p2-local/resume-04/records.jsonl) [予約記録](../runs/p2-local/resume-04/verification-reservations.json)

予約済みのA1〜A3を各1件、ChatGPT Proで順に実行した。3件とも起動1回と正常終了を確認し、Loom、Miri-GenMC、GenMC C、Dartagnanの呼び出し別と試行全体の資源計測、提出・撤回・最終有効提出を回収した。`verification-live` を採用し、P2実Codexは累計8件。P3と本評価への算入は0件。残件は最終使用量の全量証明、段階別初期上限の登録、正規の指定ワークスペースとの照合。解析上限の試算を212,000トークンへ更新した。 [実試行の起動・回収記録](../runs/p2-live/verification-jobs.json) [受入台帳](p2/acceptance.json) [上限試算](p2/token-limits.json)

## 2026-12-05 P2の使用量とワークスペース追補確認

実Codex 8件の生通知を再集計し、正規化記録とSHA-256を照合した。強制停止の観測超過は12,226トークン。固定CLI 0.174.0の公式照会はスレッド別の推定値を返すため、発行済み処理と再試行を含む最終合計は引き続き未確定。正常終了7件から準備65,000、解析212,000、変更追従114,000の上限試算を再確認し、登録は保留とした。 [再集計](../runs/p2-local/resume-06/usage/replay.json) [段階別上限](p2/token-limits.json)

ワークスペース照合を4状態に分け、モデルターンを開始せず照会するコマンドを追加した。合成回帰を通過し、運用環境では `unset` を観測した。正規設定後の `matched` 確認と、試行別の全量を立証できる公式記録の入手から再開する。P2は3条件を保留。追加実Codex起動とP3・本評価への算入は0件。 [再開手順](p2/README.md) [受入台帳](p2/acceptance.json)

運用者の端末で設定後に `matched` を確認したとの報告を受け、照合時刻とともに保存した。`workspace-match` を受け入れ、P2の保留は `usage-completeness` と `initial-budgets` の2件になった。 [運用者の照会結果](../runs/p2-local/resume-06/workspace-operator-check.json) [受入台帳](p2/acceptance.json)

## 2026-12-05 P2の試行別使用量の取得経路と上限再判定

固定CLI 0.174.0のhooks、OpenTelemetry、rolloutを追加調査した。契約環境で、正常終了と強制停止の両方について発行済み処理と実行された再試行の全量を確定できる公式経路は確認できなかった。8件の通知50件と原本39ファイルを照合し、全件の `total_tokens: null`、上限停止1件の観測超過12,226トークンを再確認した。回帰23件が通過し、固定P0環境を使う統合試験1件はスキップした。新規実Codex起動とP3・本評価への算入は0件。 [公式経路の調査](../runs/p2-local/resume-07/usage/official-sources.md) [再集計](../runs/p2-local/resume-07/usage/replay.json) [回帰試験](../runs/p2-local/resume-07/runner-tests.txt)

`usage-completeness` と `initial-budgets` は保留。準備65,000、解析212,000、変更追従114,000トークンの試算を確認した。条件を満たす公式記録が利用可能になったら、既存8件への遡及を先に試す。各段階の正常終了全件の合計がそろった時点で上限を登録する。 [上限台帳](p2/token-limits.json) [受入台帳](p2/acceptance.json) [運営の親子タスク木](../runs/p2-local/resume-07/coordination-usage.json)

## 2026-12-05 計画1.7によるP2完了と暫定初期上限の登録

正常終了7件と上限停止1件の観測値・停止理由・最終提出物の有無を原本から照合した。変更した受入基準で観測記録の再現性を確認し、準備65,000、解析212,000、変更追従114,000トークンを観測ベースの暫定初期上限として登録した。計画1.7の全条件を満たしたためP2完了。確定トークン数は全8件で `null`。新規実試行とP3・本評価への算入は0件。 [受入台帳](p2/acceptance.json) [暫定初期上限](p2/token-limits.json) [1.6の受入台帳](p2/history/1.6/acceptance.json) [判定の照合記録](../runs/p2-local/resume-08/acceptance-checks.json)
