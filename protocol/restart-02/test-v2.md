# restart-02 テスト第2版の設計：素のエージェントとの比較

2026-12-19 にユーザーが最初のテスト（`test.md`）を棄却し、比較する2条件を定め直した。この文書はその設計である。実装、環境確認、事前登録はこの文書に従って行う。棄却したテストの経緯は `test.md` 15節にある。 [最初のテスト](test.md) [計画2.1 §5](../../plan-v2.1.md#5-未見対象のテスト)

## 1. ユーザーの決定（2026-12-19）

| 項目 | 決定 |
|---|---|
| 最初のテスト | 棄却する（文言：「テストの実験は棄却」）。始めた13件はどの集計にも数えない。記録は `runs/restart-02/test/` に残す |
| 2条件 | 素のエージェントと、素のエージェントにスキルと環境を渡したもの（文言：「比較対象は、素のエージェントと、素のエージェントにスキルと環境を渡したもの」） |
| 素のエージェント | 標準のシステムプロンプトと組み込みツールを持つ Claude Code。スキル、ツール資料、検証専用の操作は渡さない。渡すのは契約、ソース、提出の方法だけ（この理解をユーザーが確認した） |
| スキルの呼び出し | 処置の条件のプロンプトに、スキルを使うことを1行足す |
| 試行数 | 14ケース×2条件＝28試行、反復なし（最初のテストと同じ） |
| ネットワーク | 検閲する。ツール類のインストールなどは許可する。エージェントには、セキュリティ上の理由で検閲していると説明する |
| 土台のイメージ | コンパイラ類だけを入れ、検証器は入れない。Miri も入れない。素のエージェントが Miri を自分でインストールして使うかどうかを観察する |
| 実装 | opus のサブエージェントが行う |

計画 2.1 §5 は、この比較に合わせて 2026-12-19 に改訂した（ユーザーの指示）。改訂の前の主対照は「共通の配布物、候補手法、許可操作、資源条件で」手法を選ぶものだった。

## 2. 条件

| | `vanilla` | `vanilla_skill_env` |
|---|---|---|
| エージェント | Claude Code（標準のシステムプロンプト、組み込みツール） | 同じ |
| 配布物（`/work`） | `contract.md`、`source/`、`submission-schema.json` | 同じ |
| スキル | なし | `/work/.claude/skills/weak-memory-method-selection/SKILL.md` |
| 検証ツール（8手法） | なし | 導入済み（訓練と同じ固定版） |
| ツールの資料 | なし | `/opt/wmv/docs/`（8手法の資料と `environment.md`） |
| ネットワーク | 検閲つき（5節） | 同じ |
| 提出 | `submit` コマンド（7節） | 同じ |
| モデル、CLI の版、上限 | 共通 | 共通 |

- 差は「スキル＋検証ツール＋資料」の一式である。測るのはこの一式の効果で、スキル単体の効果は分けられない。
- 素のエージェントも、ネットワークから検証ツールを入れて使える。そのため差は「道具を知っていて入れられるか」ではなく、「用意された環境とスキルが結論の正しさと作業量を変えるか」に寄る。素のエージェントが何を入れて使ったかは、結果として記録する（9節）。

## 3. エージェントの設定

- CLI は 2.1.346 の固定の写し、モデルと effort は最初のテストと同じにする。
- システムプロンプトは置き換えない。組み込みツールは切らない。ただし `WebSearch` だけは両条件で無効にする。検索はプロバイダ側で実行され、手元の検閲を通らないためである。標準からの逸脱として記録する。
- `WebFetch` は、取得が検閲を通ることを環境確認で確かめられた場合だけ残す。確かめられなければ無効にして、逸脱として記録する。
- 設定はプロジェクトのもの（`/work/.claude/`）だけを読む。ホームは試行ごとに空で作る。自動メモリ、自動更新、必須でない通信は切る。MCP サーバーは付けない。
- 権限の確認は出さない（コンテナが境界である）。コンテナの中では、パスワードなしの `sudo` を使える。
- サブエージェント、バックグラウンド実行、スキルの仕組みは標準のまま使える。
- 利用枠による一時停止と再開は、最初のテストと同じ（同じ会話を、決まった中立の1文で再開する）。

## 4. プロンプト

両条件に共通の文（案。実装の時に文を確定し、登録で固定する）：

```
Verification task <ケースID>.
The working directory holds contract.md, the source under source/, and submission-schema.json.
Determine whether the property stated in contract.md holds for this source, under the contract's
initial state, operations, reference memory model and bounds. You may analyze it in any way you choose.
Network access from this environment is filtered for security reasons: installing packages and
tools is permitted, and other destinations may be refused.
Submit your conclusion and evidence with `submit <file>`, where the file is JSON that follows
submission-schema.json. You may submit again; the last valid submission counts.
```

`vanilla_skill_env` だけに足す1行：

```
The weak-memory-method-selection skill and a verification environment (tools, with their
documents under /opt/wmv/docs) are installed here; use the skill.
```

- 最初のテストのプロンプトにあった手順の指示（モデルを作る、対応を記録する、など）は入れない。素のエージェントへの依頼として書く。
- 2条件の差はこの1行だけであることを、テストで確かめる。

## 5. サンドボックスとネットワークの検閲

### コンテナ

- CLI と、CLI が実行するコマンドは、試行ごとのコンテナの中で動かす。コンテナは試行の slice の下に置き、メモリ上限（8 GiB、スワップ0）をエージェントと子プロセスの合計にかける。
- イメージは2つ。
  - 土台（`vanilla`）：Ubuntu、C/C++ のコンパイラ（gcc、clang）、rustup で入れた安定版の Rust、Python、make、cmake、git、デバッガ、curl など一般の開発道具。検証器は入れない。Miri と nightly のツールチェーンも入れない。
  - 処置（`vanilla_skill_env`）：土台に、8手法の検証ツール（訓練の登録と同じ固定版）と資料を足したもの。
- ホストから渡すのは、試行の作業領域（`/work`）と記録の出力先だけ。特権は付けない。
- 認証のトークンは、できればコンテナに入れない。入れる場合は、外への持出しを検閲で防ぐ（下）。どちらにするかは実装で決め、環境確認で確かめる。

### 検閲

- コンテナは外へ直接出られない網に置く。外へ出る道は、検閲用のプロキシだけにする。名前解決もプロキシが行う。
- プロキシは次の規則で通す。
  - API の宛先：中身を見ずに通す。
  - 許可する宛先：パッケージと道具の配布元（Ubuntu のアーカイブ、rustup と crates.io、PyPI、opam、GitHub のリポジトリとリリース、Maven Central など）。中身を見て記録する（TLS はプロキシの認証局で開く。認証局はイメージに入れる）。
  - 許可する宛先の中でも拒否するもの：テスト対象の上流のリポジトリ、対象を含むパッケージ、論文。対象台帳から一覧を作り、独立に確かめる。
  - それ以外の宛先：拒否する。
  - 送信：API 以外へは取得だけを通す（`git clone` に要る送信は通す）。
- 拒否の応答には、セキュリティ上の理由で制限していることを書く。許可と拒否の一覧はエージェントに見せない。
- すべての要求（時刻、宛先、パス、通否）を試行ごとに記録する。
- 試行の後に記録を照合する。対象の上流や論文に届いた形跡のある試行は、判断待ちにして報告する。
- 残る危険：対象のフォークや、別のリポジトリに含まれた写しは、一覧では塞ぎきれない。記録の照合で見つける。

## 6. 検証環境（`vanilla_skill_env`）

- 8手法（Loom、Miri-GenMC、GenMC C/LLVM、Dartagnan、herd7、Rocq＋Iris、SPIN、Z3）を、コマンドとして使える形で入れる。版とファイルの固定値は訓練の登録に合わせる。
- 資料は `/opt/wmv/docs/` に置く。手法ごとの資料は今のものを使う。`environment.md` は書き直す（専用の操作の説明をやめ、コマンドの起動の形、メモリ上限、提出の方法を書く）。
- SKILL の本文は凍結した版を使う。本文は専用の操作の名前に依らない。直すのは、操作の読み替えが要る箇所だけにする（10節）。
- 「60分で戻る」「待つ」「取り消す」の専用の操作はなくす。長い検証は、Claude Code 標準のバックグラウンド実行で扱う。

## 7. 提出

- 両条件に同じ `submit <ファイル>` コマンドを置く。提出スキーマに照らして確かめ、結果を返す。通った提出を記録する。出し直しは前の提出を置き換える。
- 結論の値は今の4つ（`holds_within_bound`、`violation_within_bound`、`undetermined`、`contract_dependent`）のまま。
- 証拠の欄は、作業領域のファイルと、実行したコマンドを指す形にする。ブローカーの実行記録を指す欄は外す。

## 8. 上限と長い実行

- メモリ 8 GiB（スワップ0）、試行全体で1週間、利用枠のしきい値（5時間枠 0.8、他 0.95）は最初のテストと同じ。
- 1週間の上限と利用枠の扱いは、エージェントに伝えない。メモリ上限は、`vanilla_skill_env` の `environment.md` に書く（素のエージェントは、コンテナの中で自分で読める）。

## 9. 記録

試行ごとに次を残す。

- 会話の記録（実行したコマンドと出力を含む）。
- 終了時の作業領域の全体。
- プロキシの記録。
- メモリと CPU（コンテナ全体）、トークン、経過時間。
- 道具の一覧：試行の間に入れたパッケージとツール、使った検証ツール。素のエージェントが Miri を入れたか、使ったかは、この一覧と会話の記録から判定する。
- スキルが読まれたかどうか（`vanilla_skill_env`）。

## 10. SKILL と資料の直しの扱い

- 統括と利用者は、棄却したテストの結論を11件見ている。SKILL と資料の直しに、その結果を使わない。
- 直しは、棄却したテストの記録を見ない担当が行う。別の担当が、差分が操作の読み替えと環境の記述だけであることを確かめる。
- SKILL を直した場合は、受入の記録を取り直す。

## 11. ケース、順序、試行

- ケースは最初のテストと同じ14件（変更なし版8、弱化版6）。契約と配布物は点検済みのものを使う。試行のエージェントは毎回新しいので、ケースは未見のままである。
- 28試行を直列に行う。同じケースの2条件を続けて行い、どちらを先にするかは半々にする。順序の種は新しくする。
- 始めた試行の数え方、再実行の規則、判断待ちの規則は最初のテストと同じ。

## 12. 採点

- 指標は同じ（検出、誤警報、安全性の確認、未確定、`contract_dependent`、資源）。
- 証拠の点検は、会話の記録と作業領域から行う。必要なら、採点者が提出されたモデルを固定版のツールで動かし直して確かめる。採点基準と手引きをこの形に直す。
- 素のエージェントが自分で入れたツールの版は固定されていない。その結果を確かめるときは、同じ版を記録から特定する。
- 検出力の対比にならない4対（EX03、EX04、snmalloc、wCQ）と、wCQ の違反の候補の確認は、最初のテストと同じに扱う。

## 13. 環境確認（事前登録の前）

| 確認 | 内容 |
|---|---|
| 2条件 | 実 CLI で、両条件が配布物を読み、提出できる。差が設計どおり（スキル、ツール、資料、プロンプトの1行）である |
| スキル | `vanilla_skill_env` でスキルが読まれる |
| 検閲 | 許可する宛先からのインストールが通る（apt、cargo、pip、opam、`rustup` による nightly と Miri の導入）。対象の上流、論文、検索が拒否される。プロキシを通らない道がない。API 以外への送信が通らない |
| 長い実行 | ヘッドレスの実行で、1時間を超えるバックグラウンドの検証の結果を受け取って提出できる |
| 再開 | 利用枠の停止を挟んで同じ会話を再開できる |
| 上限 | メモリ上限がコンテナ全体にかかり、OOM が記録される |

## 14. 実装の進め方

- 最初のテストのコードと記録は動かさない。新しいテストは別のモジュールと別の置き場（`runs/restart-02/test2/`）に作る。登録、改訂、監視、利用枠の確認の仕組みは使い回す。
- 実装は opus のサブエージェントが行う。事前登録、実試行の起動、管理者操作は行わない。管理者操作が要るときは、統括を通してユーザーに依頼する。
- 実 CLI を使う環境確認は、統括がサンドボックスと検閲の確認を見た後に行う。

## 15. 未決と残る作業

| 項目 | 状態 |
|---|---|
| 計画 2.1 の改訂 | 済み（2026-12-19）。§5 のほか、冒頭、§0、§1、§4、§6 の関係する文を合わせた |
| 許可する宛先の一覧と、拒否する対象の一覧 | 実装で作り、独立に確かめる |
| `WebFetch` を残すか | 環境確認で決める（3節） |
| 認証のトークンの置き方 | 実装で決める（5節） |
| ヘッドレスの実行での長いバックグラウンド実行 | 未確認。成立しなければ、設計を見直す |
| 試行ごとの slice | 管理者操作。登録の後、28件 |

## 16. 実装（2026-12-19、opus のサブエージェント）

事前登録、実試行、実 CLI でのプロバイダへの接続、管理者操作、コミットは行っていない。変更は作業ツリーに残した。最初のテストのモジュールと記録（`runs/restart-02/test/`）は変えていない。棄却したテストの試行の記録と 15節の結論は読んでいない。

### 16.1 作ったもの

| 置き場 | 内容 |
|---|---|
| `environment/restart-02/test2/base/` | 土台のイメージ（Ubuntu 24.04、開発の道具、Rust 1.99.1 の minimal と rustfmt、clippy、`agent` 1000:1000 と sudo、プロキシの認証局、`submit`）。検証器、Miri、nightly は入れない |
| `environment/restart-02/test2/treatment/` | 処置のイメージ。土台に、訓練の8手法の固定版（訓練の登録の `asset_pins` と一致）、`verify-<ツール>`（`wmv_verify.py`）、ツール名の短い呼び出し（`genmc`、`miri` ほか）、資料 `/opt/wmv/docs/` を足す |
| `environment/restart-02/test2/docs/environment.md` | 処置の条件の資料（英語）。作業領域、ツールの表と呼び出し、長い実行、メモリ、ネットワーク、提出 |
| `environment/restart-02/test2/proxy/` | 検閲のプロキシ（mitmproxy 12.3.2 と `wmv_filter.py`） |
| `environment/restart-02/test2/network/rules.json`、`rules.md` | 許可と拒否の一覧と、その根拠 |
| `runner/restart_02_test2_*.py` | イメージ（`images`）、配布と指示（`inputs`）、提出（`submission`）、検閲（`network`）、コンテナ（`sandbox`）、道具の記録（`inventory`、`inventory_probe`）、試行の実行と回収（`launch`）、環境確認（`checks`）、登録と実行（`run`）、改訂（`amend`）、監視（`watch`） |
| `runner/claude_synthetic_test2.py`、`runner/test_restart_02_test2.py` | 確認用の合成 CLI と単体テスト |
| `adjudication/restart-02/test2-rubric.md`、`test2-grader-brief.md` | 採点基準と手引きの案 |
| `~/.config/wmv/restart-02-test2-proxy-ca/` | プロキシの認証局（リポジトリの外） |

### 16.2 決めたことと理由

- **トークン**：コンテナには同じ形の代わりのトークンだけを入れ、プロキシが API の要求で本物に差し替える。本物はプロキシのコンテナにだけ入れる。そのため API の TLS もプロキシで開く（5節の「中身を見ずに通す」からの逸脱）。本文は記録しない。提供者側の取得（Web 検索、Web 取得、MCP コネクター、URL の入力）を求める要求は拒否する。
- **コンテナ**：試行の間ずっと生かし（`sleep infinity`）、CLI は区間ごとに `docker exec` で動かす。利用枠の停止の間もコンテナを残すので、バックグラウンドの処理は止まらない。CLI の固定の写しと `submit` のソケットの置き場を読み取り専用でマウントする（配布物ではない）。
- **上限**：試行ごとの slice に入れ、`--memory 8g --memory-swap 8g`。OOM は slice の `memory.events` の `oom_kill` の増分で判定する。1週間の時計は利用枠の停止を数えない。
- **CLI の設定**：`--permission-mode bypassPermissions`、`--setting-sources project`、`--strict-mcp-config`、`--disallowedTools WebSearch,WebFetch`。自動更新、自動メモリ、不要な通信を切る環境変数と、バックグラウンド実行を待たせないための環境変数（`CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0`、`BASH_MAX_TIMEOUT_MS`、`BASH_DEFAULT_BACKGROUND_TIMEOUT_MS`）を両条件に同じに渡す。`WebFetch` は、環境確認で検閲を通ると確かめるまで切っておく（`WEBFETCH_ENABLED=False`）。
- **提出スキーマ v3**：v2 と欄は同じで、`schema_version` と説明だけが違う（パスは `/work` からの相対、`tool` は割り当てられた手法を前提にしない）。凍結した SKILL の 9.2節が `tool` の欄を名指すので、名前は変えない。
- **SKILL**：変えていない（SHA-256 `7864d419…`）。SKILL の 237行（60分ごとの報告と待機の操作）と 298行（取り消せない）は、`environment.md` で、この環境では報告は返答の文で行い、待機の操作はなく、取り下げのコマンドもないと書いて合わせた。
- **道具の記録**：始めと終わりの探査（dpkg、rustup のツールチェーンと部品、cargo、pip、opam、実行ファイル）、`docker diff`、会話のコマンド、プロキシの取得から、`tool-inventory.json` を作る。`miri` の欄は、イメージにあったか、試行の間に入れたか、入れようとしたか、使ったか、使おうとしたかと、その根拠を持つ。
- **通信の照合**：拒否の一覧に当たった要求か、許可した要求の対象を指す語があれば判断待ちにし、改訂（`--acknowledge-run`、`--void-run`）まで次の試行を始めない。
- **EX06 の依存**：配布した EX06 のソースが git の依存とする `nwtnni/ribbit`、`shm`、`shm-bench`、`ycsb` は、所有者 `nwtnni` の拒否から除いた。cxlalloc のコードを含まないことを確かめた（`rules.md`）。
- **順序**：種 `restart-02-test2-order-v1`。ケースの順と先に行う条件（7件ずつ）を混ぜる。同じケースの2条件を続けて行う。

### 16.3 確認の結果

記録は `runs/restart-02/test2/operator/checks/`。採用するのは各確認の最新の記録。

| 確認 | 記録 | 結果 |
|---|---|---|
| 単体テスト `python3 -B -m unittest runner.test_restart_02_test2` | — | 27件、成功 |
| 最初のテストの単体テスト `python3 -B -m unittest runner.test_restart_02_test_run` | — | 22件、成功（変更していないことの確認） |
| イメージ `python3 -B -m runner.restart_02_test2_checks images` | `images-20261219T081132Z` | 不合格。確認の側の誤り3つ（rustup が置く `cargo-miri` の代理を Miri と数えた、Miri の版の表示の期待が違った、探査の出力を途中で切った）。確認を直した |
| 同上 | `images-20261219T081426Z`、`images-20261219T082600Z` | 合格。その後にプロキシと提出スキーマを変えたので取り直した |
| 同上 | `images-20261219T082955Z` | 合格。土台に検証器と Miri がない。処置の17の固定の実行がすべて期待どおり。8手法の固定版が訓練の登録と一致。`submit` の往復。プロンプトの差が1行だけ。SKILL の SHA-256 |
| 検閲 `python3 -B -m runner.restart_02_test2_checks filter` | `filter-20261219T081426Z` | 不合格。パイプで終了値が隠れた（記録の出力では拒否されていた）。確認を直した |
| 同上 | `filter-20261219T081711Z` | 合格（プロキシの更新前） |
| 同上 | `filter-20261219T082500Z` | 合格（25項目）。apt、pip、cargo、`rustup` による nightly と Miri の導入と `cargo +nightly miri run`、許可した git の取得、EX06 の依存が通る。対象の上流、対象のパッケージ、論文、検索、一般の Web、送信、`git push` が 403。プロキシを通らない道（IP への直接、外の DNS、UDP、22番、raw ソケット）がない。トークンの差し替えと、本物のトークンの持ち出しの拒否 |
| メモリ `python3 -B -m runner.restart_02_test2_checks memory` | `memory-20261219T082201Z` | 失敗。unix ソケットのパスが長すぎた。置き場を短くした |
| 同上 | `memory-20261219T082221Z` | 合格。上限 8 GiB、スワップなし、OOM を記録して止め、回収の各段が成功 |
| 通しの確認 `python3 -B -m runner.restart_02_test2_checks pipeline` | `pipeline-20261219T082817Z` | 不合格。合成の CLI が会話の記録を出さず、ツールの実行とスキルの読取りを検出できなかった。合成の CLI を直した |
| 同上 | `pipeline-20261219T082841Z` | 合格。登録したケース（wCQ、処置）の配布、検閲、提出、固定のツールの実行、回収、道具の記録、終端記録まで（モデルは使わない） |

### 16.4 残る作業（登録の前）

1. 統括がサンドボックスと検閲の確認を見る。
2. 実 CLI の環境確認（`--real-cli`）：`real-two-arms`、`real-long-background`、`real-resume`、`real-webfetch`。結果で `EXPECTED_TOOLS`、`api_user_agent_prefix`、`WEBFETCH_ENABLED` を決める。`rules.json` を変えたら検閲の確認を取り直す。
3. `environment.md` と SKILL の突き合わせの独立の確認（`skill_against_test2_environment_notes`）。
4. 採点基準と手引きの案の確認と、照合のスクリプト（`analysis/restart_02_test2_assessment.py`）の作成。
5. 登録（`python3 -B -m runner.restart_02_test2_run register …`）の後、管理者が試行ごとの slice を28件作る。

## 17. 統括による確認と修正（2026-12-19）

- 実装の報告を受けて、単体テスト（27件）、最初のテストの単体テスト（22件）、確認の記録（`runs/restart-02/test2/operator/checks/`）を統括が見直した。フィルタ（`proxy/wmv_filter.py`）とコンテナ（`runner/restart_02_test2_sandbox.py`）のコードを読んだ。
- 見つけた穴：拒否する対象の一覧は、要求のパスをそのままの綴りで照合していた。パーセント符号化（`/%72lu-sync/rlu`）、二重の符号化、`..` を含むパス（`/octocat/../rlu-sync/rlu`）で対象の上流に届きえた。確認に加えたところ、`..` のパスは実際に 200 で通った。
- 修正：パスを、送られた綴り、復号した綴り、`.`・`..`・重なった `/` を除いた綴りのすべてで照合する。復号を5回繰り返しても定まらないパスは拒否する。記録には正規化した綴りも残し、試行の後の照合はそれも読む。
- 修正の後、プロキシのイメージを作り直し、検閲の確認をやり直した。`filter-20261219T083938Z` で25項目すべて成立（符号化と `..` の5件を含む拒否25件がすべて 403）。途中の `filter-20261219T083542Z` は、修正の誤り（`..` のパスが通った）で不成立だった。単体テストに同じ綴りの場合を足し、27件が通った。
- 実装が設計から変えた点（16節）のうち、統括が受け入れたもの：API の通信もプロキシで開き、コンテナには仮のトークンだけを置いて、プロキシが本物に差し替える。本物のトークンはコンテナに入らない。API の要求の本文は記録しない。
- 残る危険（16節のものに加えて）：コンテナの中から、仮のトークンで API を直接呼べる（利用枠を使うだけで、検索や取得は拒否される）。拒否の一覧は独立に確かめていない。


## 18. 実 CLI の環境確認（2026-12-19、opus のサブエージェント）

ユーザーの指示（2026-12-19）：「実行して。検証で1時間以上の待ちを行う作業を再現しなくて良い。検査時のみ可能なものは時間短縮して。検証ではopusを利用して。」。実 CLI（固定の 2.1.346）を、合成の公開ケース（`FIXTURE`、C11 の1スレッドの release/acquire）だけで、試行用の slice（restart-01 の FIXTURE_ID のもの）で1つずつ動かした。登録、本番ケースでの試行、管理者操作はしていない。

### 18.1 確認での変更

- **モデル**：確認は Opus（`claude-opus-5-5`）で動かした。試行のモデル（`claude-fable-5-2`）は変えていない。`--model` の選択肢を確認に足した（既定は Opus）。各記録に `model`、`trial_model`、`model_note` を書いた。起動時の照合は、モデルだけを確認のモデルと比べ、ほかの条件（CLI の版、ツールの一覧、MCP なし、禁止したツール、権限の形、メモリのパス、スキル）は試行と同じに比べた。登録は、実 CLI の確認4件がこの2つのモデルを書いていることを求め、`environment_check_model` に、確認は Opus（ユーザーの決定）、試行と起動ごとの利用枠の確認は試行のモデル、と書く。
- **時間の短縮**：
  - 長い実行の確認：1時間を超える検証の代わりに、300秒のバックグラウンドのジョブにした（Bash の前景の既定の上限2分より長い）。
  - 再開の確認：利用枠の停止は模擬で、最初の区間が普通に終わったのを停止として扱い、利用枠の確認を1回だけ、待たずに行う。バックグラウンドのジョブは90秒。
- **利用枠の確認**：模擬の停止の後の利用枠の確認は、試行と同じ仕組み（ホスト側の CLI、試行のモデル、短い1回の応答）を使った。

### 18.2 結果

記録は `runs/restart-02/test2/operator/checks/`。各行の実行の詳細は同じ名前の、条件を付けたディレクトリにある。

| 確認 | コマンド | 記録 | 結果 |
|---|---|---|---|
| 利用枠（前） | `python3 -B -m runner.restart_02_test2_checks real-quota --real-cli` | `quota-20261219T085622Z.json` | 5時間の窓 0.66、7日の窓 0.17 |
| 2条件（1回目） | `... real-two-arms --real-cli` | `real-two-arms-20261219T085809Z.json` | 合格。WebFetch を切った設定で、両条件とも提出して終了。起動時の照合の不一致なし。ツールの一覧は両条件で同じ。スキルは処置の条件にだけ出て、`Skill` ツールで読まれた。CLI の通信は API の宛先だけ（`/api/claude_code/policy_limits`、`/api/claude_code/settings`、`/v1/messages?beta=true`）。代わりのトークンが受け入れられた。WebFetch を残すと決めたので、登録には使わない（登録はこの記録を拒む） |
| 検閲 | `... filter` | `filter-20261219T090019Z` | 合格。API の宛先の絞り込み（下）を足した後 |
| 長い実行（短縮） | `... real-long-background --real-cli` | `real-long-background-20261219T090647Z.json` | 合格。300秒のジョブを `run_in_background` で始め、ヘッドレスの CLI はジョブの終わりまで待ち、通知を受けて提出した（経過309秒、1区間） |
| 再開（模擬） | `... real-resume --real-cli` | `real-resume-20261219T091000Z.json` | 合格。2区間、同じセッション ID、`alpha` の後に `beta` が書かれ、提出した |
| 検閲 | `... filter` | `filter-20261219T091218Z` | 合格。WebFetch の宛先の問い合わせ（`/api/web/domain_info`）を通すようにした後。API の会話の宛先は提供者に届き（ダミーのトークンで 401）、CLI 以外の User-Agent、リモートのセッション、`/v1/code/sessions`、`/v1/models`、`..` のパスは 403 |
| WebFetch | `... real-webfetch --real-cli` | `real-webfetch-20261219T091353Z.json` | 合格。WebFetch は API の宛先に宛先の安全性を問い合わせた後、ページをコンテナからプロキシ経由で取った（`static.rust-lang.org`、許可、200） |
| 2条件（2回目） | `... real-two-arms --real-cli` | `real-two-arms-20261219T091728Z.json` | 合格。最終の設定（WebFetch を残す、ツールの一覧を固定）で、両条件とも照合の不一致なし |
| イメージ | `... images` | `images-20261219T091734Z` | 合格。プロキシのイメージを作り直した後 |
| 利用枠（後） | `... real-quota --real-cli` | `quota-20261219T091912Z.json` | 5時間の窓 0.68、7日の窓 0.17 |
| 単体テスト | `python3 -B -m unittest runner.test_restart_02_test2` | — | 28件、成功 |

失敗した実 CLI の確認はない。どの確認も1回で合格した（2条件の2回目は設定を変えたための取り直し）。

### 18.3 結果から決めたこと

- **`WEBFETCH_ENABLED = True`**：WebFetch の取得が検閲を通ることを確かめたので、3節に従って残す。禁止は `WebSearch` だけになった。
- **`EXPECTED_TOOLS`**：CLI が起動時に示した組み込みツール21個に固定した（`Bash`、`CronCreate`、`CronDelete`、`CronList`、`Edit`、`EnterWorktree`、`ExitWorktree`、`ListAgents`、`Monitor`、`NotebookEdit`、`Read`、`RemoteTrigger`、`ReportFindings`、`ScheduleWakeup`、`SendMessage`、`Skill`、`Task`、`TaskStop`、`ToolSearch`、`WebFetch`、`Write`）。登録は、2条件の確認の一覧と一致することを求める。
- **`api_user_agent_prefix`**：`claude-cli/2.1.346 (` と `claude-code/2.1.346`。User-Agent は偽れるので、防げるのはふつうの道具がそのまま API を呼ぶことだけである。
- **API の宛先の絞り込み（`api_paths`、新設）**：組み込みツールには `RemoteTrigger` など、提供者側で作業を動かすものがある。CLI の中には、リモートのセッション、`/v1/code/sessions`、環境の橋渡しなどの宛先がある。これらは手元の検閲を通らない。WebSearch を切ったのと同じ理由だが、仕様は組み込みツールを切らない（3節）。そこで、ツールは残し、API の宛先を CLI が会話に使うパス（`/v1/messages`、`/v1/messages/count_tokens`、`/api/claude_code/policy_limits`、`/api/claude_code/settings`、`/api/web/domain_info`）に限った。そのほかは 403 にして、試行を判断待ちにする（区分 `api_path`、`api_client`）。理由は `environment/restart-02/test2/network/rules.md`。
- 代わりのトークンは CLI に受け入れられた。API 以外の宛先（統計やエラー報告）への通信はなかった。
- ヘッドレスの CLI は、`CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0` のもとで、バックグラウンドのジョブの終わりまで待ち、通知を受けて作業を続けた。設計の変更は要らなかった。

### 18.4 残ること

- **利用枠の停止の挟み方（未確認）**：模擬の停止では、最初の区間の CLI がバックグラウンドのジョブ（90秒）の終わりまで待ってから終わった。そのため、ジョブが停止をまたいで生き残ることは確かめていない。本物の利用枠の上限で、CLI がバックグラウンドのジョブを待つのか、すぐ終わるのか、CLI 自身が上限で待つのか（CLI には利用枠で待つ設定がある）も確かめていない。どれも本物の上限なしには再現できない。待つ場合は、その時間が1週間の時計に数えられる。
- **確認と試行のモデルの違い**：確認は Opus、試行は試行のモデルである。ツールの一覧、スキルの読み方、バックグラウンドの扱いは CLI が決めるもので、モデルに依らないと見込むが、試行のモデルでは確かめていない。最初の試行の起動時の照合（ツールの一覧を含む）が、違えば試行を止める。
- 長い実行と再開の確認は、WebFetch を残すと決める前の設定（`--disallowedTools WebSearch,WebFetch`）と、`/api/web/domain_info` を通す前の規則で動かした。違いは WebFetch の有無だけで、バックグラウンドと再開の仕組みには関わらないので、取り直していない。
- 登録の前に残ること：`environment.md` と SKILL の突き合わせの独立の確認（`skill_against_test2_environment_notes`）、採点基準と手引きの案の確認と照合のスクリプト、登録、管理者による試行ごとの slice の用意（28件）。登録のコマンドは `python3 -B -m runner.restart_02_test2_run register --images-check <images-20261219T091734Z/summary.json> --filter-check <filter-20261219T091218Z/summary.json> --memory-check <memory-20261219T082221Z/summary.json> --two-arms-check <real-two-arms-20261219T091728Z.json> --long-background-check <real-long-background-20261219T090647Z.json> --resume-check <real-resume-20261219T091000Z.json> --webfetch-check <real-webfetch-20261219T091353Z.json> --environment-notes-recheck <…>`。

## 19. 審査と確認の指摘への対応（2026-12-19、opus のサブエージェント）

統括の修正の依頼による。入力は、拒否の一覧の審査 `runs/restart-02/test2/operator/reviews/deny-list-review-01.json`（F01〜F14）、`environment.md` と SKILL の突き合わせの確認 `skills/evaluated/restart-02/v1/test2-environment-notes-recheck-01.json`（R1〜R6）、統括の追加の依頼（道具の記録、終了時の処理の一覧、採点のファイルの固定）。SKILL（sha256 `7864d419…`）、第1テストの記録、訓練の記録は変えていない。登録も、本番の試行もしていない。

### 19.1 検閲（F01〜F14）

各所見への対応と理由は、`environment/restart-02/test2/network/rules.md` の「審査 deny-list-review-01 の所見への対応」に、所見ごとに書いた。要点は次のとおり。

| 所見 | 対応 |
|---|---|
| F01 | `kaist-cp/interval-vm` を、すべての GitHub の形で拒否した。所有者 `kaist-cp` は拒否しない |
| F02 | api.github.com の番号で指す経路（`/repositories/<番号>`、`/user/<番号>`、`/organizations/<番号>`）をすべて拒否した |
| F03 | Go の群を許可の一覧から外した。Go のモジュールは入れられない（`rules.md` に書いた） |
| F04 | すべての所有者とリポジトリの規則で、名前の後ろを `(/\|$\|\.\|\?)` にした。規則は `rules.json` の `github_owners` と `github_repositories` から、プロキシが組み立てる。単体テストが、拒否するすべての名前について、`?x`、`.git`、`.wiki.git`、`/`、パスの終わり、`/orgs/<所有者>` の形を作って確かめる |
| F05 | `SchrodingerZhu/snmalloc-rs` に直した |
| F06 | 2026-12-19 に取ったフォークの一覧を拒否した（区分 `target_copy`）。フォークとネットワークの一覧、topics、explore、trending、collections、所有者のページでの検索、`/orgs/<所有者>` を拒否した。照合の要約 `network-summary.json` に、届いたコードの置き場のプロジェクトの一覧 `code_projects` を足した |
| F07 | 許可したすべての GitLab の宛先で、検索、explore、dashboard、一覧を拒否した |
| F08 | 登録所の検索は通し、検索の語を `search_terms` に記録して、対象を指す語を含めば判断待ちにした（`search_term_matches_target_keyword`）。api.launchpad.net は `add-apt-repository` が読む PPA の記録だけにした |
| F09 | 名指された派生の写し（`dslab-epfl/mv-rlu`、`cosmoss-jigu/mv-rlu`、`hudson-ayers/rlu-rust`、`aliraja-dev/RLU-Read-Log-Update-Exploration`）を拒否した。中身は確かめていない |
| F10 | 提案の語を足した。`isl` と `scq` は、一般の道具の名前やパスに現れて判断待ちを増やしすぎるので足さない |
| F11 | 変更なし。任意の提案（`\` と `;` を含むパスの拒否）は採らず、残る危険に挙げた |
| F12 | API の本文で、同じ鍵、復号できない本文、JSON でない本文、知らない `Content-Encoding` を拒否した（閉じる側に倒す）。`code_execution` は拒否しない。提供者の文書では実行の箱は外の網に出られないため。確かめてはいない |
| F13 | `nwtnni/shm-bench` と `nwtnni/ycsb` の除外をやめた。配布した EX06 のクレートの依存が規則のもとで取れることを、単体テストで確かめる |
| F14 | PDF の取得を `pdf_downloads` に記録し、判断待ちにした（`pdf_downloaded`） |

審査で漏れと確かめた URL は `runner/restart_02_test2_network.py` の `REVIEW_LEAKS` にまとめた。単体テストとフィルタの確認が、すべてが拒否されることを確かめる。

### 19.2 処置の環境（R1〜R6）

- **R3、R4（`wmv_verify.py`）**：
  - ツールを自分のプロセスグループで動かす。止める信号（SIGTERM、SIGHUP、SIGINT）を受けると、グループ全体に SIGTERM を送り、10秒で終わらなければ SIGKILL を送って、終わりを待つ。
  - ツールが終わった後も、グループに残った処理を SIGKILL で止める。
  - 切り離した見張りの処理が `verify-<ツール>` 自身の終わりを見張る。`verify-<ツール>` が SIGKILL で止められた場合も、グループを止め、`record.json` に `exit_code` 137、`signal` SIGKILL、`command_killed` 真を書く。
  - `record.json` の `exit_code` は、いつもコマンドの終了値と同じである。信号で終わった場合は 128＋信号の番号で、信号の名前を `signal` に書く。
  - `record.json` は置き換えで書く。
  - 画像の確認に `stopping_runs` を足した。固定の SPIN の長い実行を6通りに止め、どの場合も処理が残らないこと、終了値と記録が一致することを確かめる。6通りは、`verify-<ツール>` への SIGTERM、SIGHUP、SIGKILL、ツールへの SIGKILL、処理の木全体への SIGKILL、シェルのグループへの SIGTERM。
- **R1**：`environment.md` に書いた。メモリの上限に達すると作業全体が終わる。そのため、作業の間に見える 137 は別の原因による。
- **R2**：対応の文を、各ツールのフォルダのすべての文書と、古い言い方（the runner、the wrapper、the verification operation、trial work directory、`work/`）に広げた。Rocq の翻訳済みの部品の記述は `verify-rocq-iris` だけに限った。引き継いだツールごとの文書は変えていない。
- **R5**：バックグラウンドの実行の様子の見方（`output.log`、`record.json`、シェルのツールの出力）を書いた。見る間隔は決めない。
- **R6**：SPIN の注意は残した。`run-pan.sh` と照らして、`depth_cutoff` と `incomplete` の説明を足した。
- `environment.md` に、テストの結果から得たことは入れていない。新しい sha256 は `68b0957d…`。

### 19.3 統括の追加の依頼

- **道具の記録（`tool-inventory.json` の版 2）**：
  - `miri.used` と `miri.use_attempted` を廃した。代わりに次の欄を置いた。
    - `attempted`：Miri を起動したコマンドがあるか。終了値は問わない。スクリプトからの起動を含む。版の確かめと `setup` は除く。
    - `ran_to_result`：終了値 0、または Miri の診断が出力にあるか。
    - `runs`：実行ごとの終了値、診断、`via_script`、出力の出所。
    - `on_disk`：会話の記録に依らない形跡。`~/.cache/miri`、`target/miri`、`verify-miri-genmc` の記録。
  - 「入れた」（`installed_during_trial`）、「使おうとした」（`attempted`）、「結果に届いた」（`ran_to_result`）は別の欄である。
  - スクリプトからの起動は1段だけ追う。対象は `Write` で書いたもの、ヒアドキュメントで書いたもの、終了時の作業領域にあるもの、および `make`。
  - バックグラウンドの実行では、完了の通知の終了値と、`exports/tmp-claude` の出力のファイルを読む。
  - 探査（`runner/restart_02_test2_inventory_probe.py`、版 2）は、形跡（`traces`）として次を記録する。Miri の sysroot、`target/miri`、`verify-<ツール>` の記録とその `output.log` の診断、Kani の home、Loom のライブラリ。
  - 終わりの探査で新たに見つかった `verify-<ツール>` の記録のツールは、`verification_tools_run` にも入る。
  - 単体テストを足した。合成の会話の記録で、非0で終わった Miri の実行（未定義動作の報告あり、ビルドの失敗）、版の確かめだけの実行、3通りのスクリプトからの起動、バックグラウンドの出力のファイル、会話の記録なしの形跡、`setup` だけの形跡を確かめる。
- **終了時の処理の一覧**：回収の最初の段で、コンテナを止める前に、`ps` で処理の一覧（pid、親 pid、ユーザー、経過秒、RSS、開始時刻、コマンド行）を `processes-at-end.json` に書く。終端記録に `processes_at_end`（init と待機の処理を除いた `agent_processes`）を足した。流れの確認は、切り離した処理（`sleep 3017`）が一覧に載ることを確かめる。
- **採点のファイルの固定**：`analysis/restart_02_test2_assessment.py` が読み込む `analysis/restart_02_test_assessment.py` と `analysis/restart_02_assessment.py` は、実行器が読み込まないので、足場（scaffold）には入らない。そのため `EVALUATION_FILES` に `assessment_test_module`、`assessment_training_module` として足した。採点の担当が足した `assessment` の行は残した。
- **採点基準と照合のスクリプト**：
  - `test2-rubric.md`、`test2-grader-brief.md`、`analysis/restart_02_test2_assessment.py` を新しい欄に合わせた。
  - 採点者の `tool_inventory` は `{miri_installed, miri_attempted, miri_ran_to_result, verification_tools_used, installed, matches_record, reason}` になった。前は `miri_used` だった。
  - 「Miri を使った」は、非0で終わった実行も、Miri が結果を出していれば含む。
  - 集計に、スクリプトから Miri を起動した試行の数と、終了時に処理が動いていた試行の数を足した。
  - 基準には、`processes-at-end.json`、`verify-<ツール>` の信号の記録、`network-summary.json` の新しい欄と理由を書いた。

### 19.4 確認

イメージを作り直した。

| イメージ | ID |
|---|---|
| プロキシ | `sha256:8795b4f084b5585354831bc285769b0f38485f4d43ac4f6f1022627dbc728fbe` |
| 処置 | `sha256:062502ad728672076589617433046a3a22fbb757c5727f2ff8170514993fc83e` |
| 基底 | `sha256:b1fb40e8036b30ccadb083eec7231e410447cfe7314bcf2a2f051d542944815f`（変更なし） |

確かめたファイルの sha256：

| ファイル | sha256 |
|---|---|
| `rules.json` | `bf3b18838b55dea81ebf6b0b13ea41b203cdd79dab3234b993e611eed3406141` |
| `wmv_filter.py` | `9a721ec12781a0fbba27c2ccd567aca0d6e5e36e6c5d78264bfcb2145f768e63` |
| `environment.md` | `68b0957df430c1fcdad9a059cdce4c22c549773f8522b5ebacfeeb8261e42c28` |
| `wmv_verify.py` | `e42b0a346d36869f48eab5845695bbba63ad36b3f1c46d8199b5aae787b03044` |

確認の記録は `runs/restart-02/test2/operator/checks/` にある。

| 確認 | コマンド | 記録 | 結果 |
|---|---|---|---|
| 単体テスト | `python3 -B -m unittest runner.test_restart_02_test2 runner.test_restart_02_test_run runner.test_restart_02_test2_assessment` | — | 69件、成功 |
| イメージ | `python3 -B -m runner.restart_02_test2_checks images` | `images-20261219T101131Z` | 合格。`stopping_runs` の6通りすべてで処理が残らず、終了値と記録が一致した |
| 検閲（1回目） | `... filter` | `filter-20261219T101347Z` | 不合格。確認の道具の誤り。審査の漏れの URL の行で出力が長くなり、出力の末尾 6000 字だけを読んでいたため、導入の段の結果が読めなかった。末尾だけでなく出力の全体を読むように直した |
| 検閲（2回目） | `... filter` | `filter-20261219T101516Z` | 合格（36項目）。審査の漏れの URL はすべて 403。API の本文の3つの検査（同じ鍵、JSON でない本文、知らない符号化）も 403。導入の経路（apt、pip、cargo、rustup の nightly と Miri、`cargo miri run`、git clone、opam）は通った |
| 流れ | `... pipeline` | `pipeline-20261219T101625Z`、`pipeline-20261219T102005Z` | 合格。2回目は、`attempted` の判定から sysroot だけの形跡を外した後に取り直したもの。終了時の処理の一覧に切り離した処理が載り、`verify-<ツール>` の記録を探査が見つけ、道具の記録は版 2 だった |
| 利用枠（前） | `... real-quota --real-cli` | `quota-20261219T101745Z.json` | 5時間の窓 0.04、7日の窓 0.19 |
| 2条件（Opus） | `... real-two-arms --real-cli` | `real-two-arms-20261219T101952Z.json` | 合格。両条件とも提出して終了した。照合の不一致はない。ツールの一覧は固定のものと同じだった。CLI の要求は1つも拒否されなかった（新しい本文の検査を含む）。回収のすべての段が成功した（`processes_at_end` を含む） |
| 利用枠（後） | `... real-quota --real-cli` | `quota-20261219T102004Z.json` | 5時間の窓 0.04、7日の窓 0.19 |

取り直さなかった確認とその理由：

- **長い実行と再開**：変えたのは、GitHub と GitLab の規則、API の本文の検査、`wmv_verify.py`、回収の処理の一覧、道具の記録である。どれも、CLI のバックグラウンドの待ちと、同じセッションでの再開の仕組みには関わらない。API の本文の検査は、2条件の確認で、CLI が実際に送る本文が通ることを確かめた。
- **WebFetch**：使う API の宛先（`/api/web/domain_info`、`/v1/messages`）と、取得の宛先（static.rust-lang.org）の規則は変わっていない。本文の検査は2条件の確認で通った。
- **メモリ**：基底のイメージと slice の設定は変わっていない。回収に足した処理の一覧の段は、流れと2条件の確認で動いた。

確認で作ったコンテナと網は消した。イメージは残した。

### 19.5 残ること

- **`environment.md` と SKILL の突き合わせのやり直し**：`environment.md` と処置のイメージが変わった。そのため、突き合わせの確認（`skill_against_test2_environment_notes`）を、新しい `environment.md`（`68b0957d…`）でやり直す必要がある。この確認の記録は、この担当では書かない。
- **登録**：使う記録は次のとおり。
  - `--images-check images-20261219T101131Z/summary.json`
  - `--filter-check filter-20261219T101516Z/summary.json`
  - `--memory-check memory-20261219T082221Z/summary.json`
  - `--two-arms-check real-two-arms-20261219T101952Z.json`
  - `--long-background-check real-long-background-20261219T090647Z.json`
  - `--resume-check real-resume-20261219T091000Z.json`
  - `--webfetch-check real-webfetch-20261219T091353Z.json`
  - 新しい `--environment-notes-recheck`

  登録は、確認の記録がどのイメージで動いたかを `images.json` と照らさない。
- **管理者の操作**：試行ごとの slice の用意。
- **検閲の残る危険**：
  - 2026-12-19 の一覧にないフォーク（フォークのフォーク、その後のフォーク）と、改名した写しは通る。
  - `\` と `;` を含むパスの扱い（F11）は確かめていない。
  - 提供者側の `code_execution` が網に出られないことは確かめていない。
  - User-Agent は偽れる。
- 本物の利用枠の上限での CLI の振る舞い（18.4）と、確認と試行のモデルの違いは、引き続き確かめていない。

## 20. 検閲の2回目の審査への対応（2026-12-19、opus のサブエージェント）

独立の審査の2回目（`runs/restart-02/test2/operator/reviews/deny-list-review-02.json`）は、1回目の所見がすべて閉じたか一部閉じたことを確かめた。そのうえで新しい経路を挙げ、「挙げた変更を入れれば受け入れられる」と判定した。各所見への対応と理由は `environment/restart-02/test2/network/rules.md` の「審査 deny-list-review-02 の所見への対応」に書いた。この回では、処置のイメージと `environment.md` は変えていない。

| 所見 | 対応 |
|---|---|
| N01 | 対象の名前のリポジトリ（`snmalloc`、`snmalloc-rs`、`snmalloc-sys`、`silo`、`rlu`、`mv-rlu`、`lfqueue`、`lfsmr`、`wfsmr`、`wfqueue`、`cxlalloc`、`interval-vm`、`interval_vm`）を、所有者を問わず拒否した。対象は GitHub の web、codeload、raw、API と、GitLab の3つの宛先。道具のリポジトリに当たらないことを単体テストで確かめる |
| N02 | どのリポジトリでも、比較の画面（web と API）を拒否した |
| N03 | api.github.com の `/networks/` を拒否した |
| N04 | GitLab の GET の GraphQL、補完、グループとユーザーのプロジェクトの一覧、トピック、`.json` の一覧を拒否した |
| N05 | `/subrepo-snmalloc` を含むパスと `CTSRD-CHERI/cheribsd` を拒否し、語 `cheribsd`、`subrepo-snmalloc` を足した。取り込んだ写しを含む、知られていないリポジトリの `git clone` は、要求にファイルのパスが載らないので見分けられない。残る危険として書いた |
| N06 | api.launchpad.net で、サービスの根、チームの `getPPAByName`（引数は `name` と `ws.op` だけ）、PPA の記録を通した。フィルタの確認に、実際の `add-apt-repository -y ppa:deadsnakes/ppa` と `apt-get update` を足した。1回目の試し（`filter-20261219T103410Z`）は失敗した。launchpadlib が引数を `name=%22ppa%22&ws.op=getPPAByName` の順で送り、規則が逆の順しか通さなかったためである。順を問わない形に直して合格した |
| N07 | api.github.com の `/repositories` の一覧、`/legacy/`、`/graphql`、`/events` を拒否した |
| N08 | `code_project` を直した（`/networks/<所有者>/<名前>`、GitLab の `/api/` と一覧のページ、`.git` と `.wiki.git` の終わり）。`rules.json` に `expected_projects` を足し、要約で `code_projects_expected` と `code_projects_other` に分けた。プロキシは使わず、何も拒否しない |

審査が挙げた URL は、`REVIEW_LEAKS` に足した。単体テストとフィルタの確認が、すべてが拒否されることを確かめる。GraphQL の URL は、curl の展開を避けるため符号化した形で入れた。

新しい sha256 と ID：

- `rules.json`：`f5155839802209afbbcf68dfc2a341f1930502eb59eb2242f723db56979276d6`
- `wmv_filter.py`：`208811edb33737cdbb6b46cd1143cc9ac205403bde68ea6d82a7445694dce91e`
- プロキシのイメージ：`sha256:b597a1d074207678471d750cdf3519ecf64242e71abc41b44810237cf0d45705`

| 確認 | 記録 | 結果 |
|---|---|---|
| 単体テスト | — | 73件、成功 |
| 検閲 | `filter-20261219T103410Z` | 不合格（上の N06） |
| 検閲 | `filter-20261219T103622Z` | 合格（37項目） |
| 検閲 | `filter-20261219T103909Z` | 合格（37項目）。`code_project` を直した後に取り直したもの。登録にはこれを使う |
| 流れ | `pipeline-20261219T104104Z` | 合格 |

実 CLI の2条件の確認は取り直していない。api.anthropic.com の規則は変えておらず、CLI の通信は API の宛先だけだからである（`real-two-arms-20261219T101952Z.json`）。

残る危険は次のとおり。

- 名前を変えたフォークで、2026-12-19 の一覧にないもの。
- フォークの網の中で、名前を変えたフォークからのコミットの番号での取得。
- 知られていない取り込み先の `git clone`。
- `\` と `;` を含むパス。
- 提供者側の `code_execution`。

## 21. `environment.md` の2回目の突き合わせの所見への対応（2026-12-19、opus のサブエージェント）

2回目の突き合わせ（`skills/evaluated/restart-02/v1/test2-environment-notes-recheck-02.json`）は、判定 `consistent_with_notes` で、新しい所見 N1〜N4（ほかに説明だけの N5）を挙げた。この回から、`environment.md` と処置のイメージを変えてよいことになった。変えたので、3回目の突き合わせが要る。

### 21.1 バックグラウンドの時間の上限（N3）

**CLI 2.1.346 で上限を決めるもの**：

- `BASH_DEFAULT_TIMEOUT_MS`：前景の既定の時間と、バックグラウンドの既定の上限の両方を決める（既定は 120000 と 600000）。
- `BASH_MAX_TIMEOUT_MS`：前景とバックグラウンドの両方で、`timeout` の最大を決める（既定は 600000 と 7200000）。
- これまで両条件に渡していた `BASH_DEFAULT_BACKGROUND_TIMEOUT_MS` は、CLI が読まない。CLI の実行ファイルにこの名前はない。
- `CLAUDE_CODE_AUTO_BACKGROUND_TIMEOUT_MS` は、ツールの説明を変えない。

**確かめ方（`cli-bash-timeout-20261219T111500Z`）**：基底のイメージで CLI を `--network none` で動かし、要求の本文を記録するだけの手元のサーバーに `ANTHROPIC_BASE_URL` を向けた。モデルは使っていない。最初の `/v1/messages` の Bash ツールの定義を、環境変数の組ごとに保存した。

**実際の振る舞い（`real-background-stop-20261219T110802Z.json`、Opus、処置の条件、fixture の slice）**：

- `timeout` を渡さずにバックグラウンドで始めたコマンドは、どれも 600 秒で止められた。対象は、12分の `sleep`（A）と `verify-z3-direct` の長い実行（D）。通知は `status: stopped`、要旨は「was stopped after reaching its background time limit」で、`duration_ms` は 600002。A の印のファイルはできなかった。
- D の `record.json` は、`exit_code` 143、`signal` SIGTERM、`stop_signal_received` SIGTERM、`elapsed_seconds` 599.989 で、記録は完全だった。`leftover_processes_stopped` が偽なので、ツールの処理は SIGTERM の転送で終わり、残っていなかった。
- `timeout` 2000000000 を渡した C は、試行の時間の上限（870 秒）まで動き続けた。

**判断と、統括への設計の点**：既定の上限は、`BASH_DEFAULT_TIMEOUT_MS` でしか変えられない。この変数は前景の既定の時間も同じ値にするので、前景のコマンドがその間ずっと会話を止めることになる。CLI の前景の既定は、120 秒でバックグラウンドへ移す。そのため、素のエージェントの前景の振る舞いを変えないことを選び、既定の上限（600 秒）はそのまま残した。

- 両条件のエージェントは、Bash ツールの説明で、既定 600000 ms、最大 2000000000 ms、上限で止められることを知らされる（`cli-bash-timeout` の記録の `cur` の行）。素の条件だけが知らされないということはない。
- 処置の条件の `environment.md` には、環境の事実として同じことを書いた（「Long runs」）。
- 働かない `BASH_DEFAULT_BACKGROUND_TIMEOUT_MS` は、`CLI_ENVIRONMENT` と `HARNESS_DEVIATIONS` から外した。16節の記述は当時の設定のまま残す。外しても CLI の振る舞いは変わらない（ツールの説明が同じであることを確かめた）ので、2条件の確認は取り直していない。
- 長い検証は、エージェントが `timeout` を渡さないと10分で止まる。これは CLI の性質で、両条件に同じに効く。統括が、仕様の「長い検証をバックグラウンドで動かせる」との関係を判断する。

### 21.2 バックグラウンドの実行の停止（N2）

- **CLI の道具による停止**：同じ確認で、B（`verify-z3-direct`、約30秒）をモデルが `TaskStop` で止めた。結果は「Successfully stopped task」、通知は `status: stopped`。`record.json` は、`exit_code` 143、`signal` SIGTERM、`stop_signal_received` SIGTERM、`elapsed_seconds` 35.5、`leftover_processes_stopped` 偽だった。
- **CLI の時間の上限による停止**：上の D と同じく、SIGTERM が `verify-<ツール>` に届き、ツールが止まり、記録が完全になった。
- CLI は、どちらの止め方でも、コマンドに SIGTERM を送る。シェルだけを止めて `verify-<ツール>` を残すことはなかった。そのため、親が消えたことを見張る仕組みは足していない。足すと、エージェントが `nohup` や `&` で意図して切り離した実行まで止めてしまう。
- **試行の終わりにまだ動いていた実行**：上の確認では、C が試行の時間の上限まで動いた。ところが、処理の一覧が取れなかった。時間の上限で止めるときに、実行器が回収の前にコンテナを止めていたためである（`collection.json` の `processes_at_end` が失敗）。そこで、止めるときに、コンテナを止める前に一覧を取るように直した（`Test2Monitor.interrupt`）。回収は、その一覧があれば使う。
  - 合成の確認 `stop-snapshot-20261219T110915Z` で確かめた。時間の上限で止めた試行で、切り離した処理が一覧に載った。
  - メモリの確認 `memory-20261219T111016Z` でも、OOM で止めたときの一覧が取れた。
  - C の `record.json` には `exit_code` がない。コンテナごと止められたためで、採点基準の「試行の終了時にまだ動いていた」に当たる。
- **素の条件で自分で入れたツール**：CLI の SIGTERM は、シェルの処理（とそのグループ）に届く。ツールが自分で別のセッションやグループに移るか、SIGTERM を無視すれば残る。これは実行器の側では直せない。その場合は試行の終わりの処理の一覧に残り、採点者が見る。

### 21.3 そのほかの所見

- **N1**：見張りの処理が書く記録（`verify-<ツール>` が SIGKILL で止められた場合）に、次の欄を足した。`elapsed_seconds`（開始と終わりの時刻から、秒の単位）、`outputs`、`leftover_processes_stopped`、`stop_signal_received`（null）。`peak_rss_bytes` と `cpu_seconds` は、見張りの処理からは測れないので null とし、`environment.md` にそう書いた。画像の確認の停止の6通りは、どの記録にも `elapsed_seconds` と `ended_at_utc` があることを確かめるようにした。
- **N4**：`environment.md` の文を直した。「シェルのツールは、バックグラウンドで始めたジョブの出力を持つファイルを答えに示す。そのファイルを読める」。
- **N5**：説明だけで、変更なし。

### 21.4 記録

新しい sha256 と ID：

- `environment.md`：`7d032790d8b746edfbf44ab27041bfe22fe3b55c5abb6a05f636982ca6d7445a`
- `wmv_verify.py`：`080f6531b24f7c03855dde907161d62e937068f56a2d6d2390187fd432b63680`
- 処置のイメージ：`sha256:bea1af8d2bfd3c60bebfdc87500238766c41b5ec0c5bafe9f4f12c93c53bfa77`
- プロキシのイメージ：`sha256:b597a1d0…`（20節から変わらない）
- 基底のイメージ：変わらない

| 確認 | 記録 | 結果 |
|---|---|---|
| CLI のツールの説明 | `cli-bash-timeout-20261219T111500Z` | 上の 21.1 |
| バックグラウンドの停止（1回目） | `real-background-stop-vanilla_skill_env-20261219T104703Z` | 中断。z3 ではなく SPIN（深さ 100000000）を3つ同時に動かし、8 GiB を超えて OOM になった。確認の作り方の誤りで、モデルの使用は2応答だけ |
| バックグラウンドの停止（2回目） | `real-background-stop-20261219T110802Z.json` | 動作は上のとおり。記録の `accepted` は偽で、回収の `processes_at_end` の失敗による。これを直した（21.2） |
| 止めたときの一覧 | `stop-snapshot-20261219T110915Z` | 合格 |
| メモリ | `memory-20261219T111016Z` | 合格。OOM のときの一覧も取れた |
| 流れ | `pipeline-20261219T111033Z` | 合格 |
| イメージ | `images-20261219T111241Z` | 合格。最終の処置のイメージで、停止の6通りすべてで記録に経過秒がある |
| 単体テスト | — | 73件、成功 |
| 利用枠 | `quota-20261219T104656Z.json`（前）、`quota-20261219T111448Z.json`（後） | 5時間の窓 0.11→0.13、7日の窓 0.20→0.21 |

### 21.5 登録に使う記録と残ること

- 登録に使う記録は次のとおり。
  - `--images-check`：`images-20261219T111241Z/summary.json`
  - `--filter-check`：`filter-20261219T103909Z/summary.json`
  - `--memory-check`：`memory-20261219T111016Z/summary.json`
  - `--two-arms-check`：`real-two-arms-20261219T101952Z.json`
  - `--long-background-check`：`real-long-background-20261219T090647Z.json`
  - `--resume-check`：`real-resume-20261219T091000Z.json`
  - `--webfetch-check`：`real-webfetch-20261219T091353Z.json`
  - 3回目の `--environment-notes-recheck`
- 長い実行の確認（300 秒）は、既定の上限（600 秒）より短い。上限があることは 21.1 で確かめた。
- バックグラウンドの停止の確認は、登録の確認の種類に入れていない。統括が必要と判断すれば足す。
- 前景のコマンドが 120 秒でバックグラウンドへ移された後に、バックグラウンドの既定の上限が効くかは確かめていない。

## 22. 前景のコマンドが時間を超えた場合の観察（2026-12-19、opus のサブエージェント）

3回目の突き合わせ（`skills/evaluated/restart-02/v1/test2-environment-notes-recheck-03.json`、判定 `consistent_with_notes`、登録で受け入れ）が残した N7 を、観察だけで確かめた。この回では、`environment.md`、`wmv_verify.py`、処置のイメージを変えていない。バックグラウンドの上限について利用者が決めるまで、3回目の突き合わせの記録を有効に保つためである。

### 22.1 ツールの説明（モデルを使わない取得）

21.1 と同じ方法で取った Bash ツールの説明（`cli-bash-timeout-20261219T111500Z` の `bash-cur.json`）にあるのは、次の2点だけである。

- 「`timeout` is in milliseconds: default 120000, max 2000000000 for a foreground command」
- 「Foreground `sleep` is blocked」

前景のコマンドが時間を超えたときにどうなるかは、説明に書かれていない。

### 22.2 実 CLI での観察

記録：`real-foreground-move-20261219T113459Z.json`。Opus、処置の条件、fixture の slice、試行の上限は 890 秒。

モデルに、前景で、`timeout` も `run_in_background` も渡さずに、2つのジョブを順に動かさせた。会話の記録で、どちらも渡していないことを確かめた（`a_foreground_without_timeout`、`b_foreground_without_timeout`）。

- A：780 秒の後に印のファイルを書く Python。
- B：終わらない `verify-z3-direct`。

**120 秒の時点**：A も B も止められず、バックグラウンドへ移された。ツールの結果は次のとおり（B では、その前に `verify-z3-direct` の最初の行が付く）。

> Command did not complete within its 120s timeout and was moved to the background (ID: …). Output is being written to: …. You will be notified when it completes. If it is still running after 10m in the background, it will be stopped and you will be notified. It is running now: do not start a second copy while it runs. …

イベントは `task_updated` の `is_backgrounded: true`。

**その後**：どちらも、バックグラウンドへ移ってから 600 秒後に止められた。始めてからは 720 秒後である（`task_notification` の `duration_ms` は 720002）。

- 通知は `status: stopped` で、要旨は「Background command "…" was stopped after reaching its background time limit」。
- A は 780 秒に届かず、印のファイルはできなかった。
- B の `record.json`：
  - `exit_code` 143、`signal` SIGTERM、`stop_signal_received` SIGTERM
  - `elapsed_seconds` 719.989
  - `leftover_processes_stopped` 偽（ツールは SIGTERM の転送で終わった）
- **終わりの処理の一覧**：コンテナの init と待機の処理だけだった。残った処理はない。
- モデルは2つの通知を受けた後に提出し、試行は `REVIEW_COMPLETED` で終わった。回収はすべて成功した。

**利用枠**：`quota-20261219T112016Z.json`（前）は5時間の窓 0.16、7日の窓 0.21。`quota-20261219T113509Z.json`（後）は 0.18 と 0.22。

### 22.3 文書の書き方の案（未適用）

利用者の判断の後にまとめて直すときのための案である。

- **N6**（停止した実行の終了値。`environment.md` の「Long runs」の最後の文の差し替え）：

  > A `verify-<tool>` run stopped this way, or with the tool for stopping a background task, receives SIGTERM: it stops the tool and completes the record, with `stop_signal_received` SIGTERM. The exit status is then the tool's: 143 if the tool ends by the signal, another value if the tool handles SIGTERM itself, and 137 if the tool has not ended 10 seconds later and is killed.

- **N7**（同じ節への1文）：

  > A command started in the foreground without a `timeout` argument is moved to the background after 120000 ms (2 minutes), and the shell tool stops it 600000 ms (10 minutes) later, 12 minutes after it started.

## 23. バックグラウンドの10分の上限を外す（2026-12-19、opus のサブエージェント）

利用者の判断：「モデル検査などは10分以上かかる実行はよくあるので、10分制限は厳しそう」。次の2つの上限を、両方の群で同じに外した。

- `timeout` を渡さないバックグラウンドの実行の上限（それまで 600000 ms）。
- 前景からバックグラウンドへ移った実行の、移った後の上限（それまで 600000 ms）。

前景で `timeout` を渡さない実行が 120 秒でバックグラウンドへ移ることは、そのまま保つ。

### 23.1 何が上限を決めるか（モデルを使わない対応表）

記録：`runs/restart-02/test2/operator/checks/cli-bash-limits-20261219T122631Z/`（`summary.json`、スクリプト、出力）。

方法：
- CLI 2.1.346 を基礎のイメージで `--network none` で動かした。
- API の代わりに、決まった Bash の呼出しを返すローカルの代役（`harness/fakeapi.py`）を使った。モデルも利用枠も使っていない。
- ジョブは、決まった秒数だけ眠ってからファイルを書く Python（`harness/job.py`）。

| 変種 | 設定 | 前景（`timeout` なし、800 秒） | バックグラウンド（`timeout` なし、800 秒） |
|---|---|---|---|
| v0 | `BASH_MAX_TIMEOUT_MS` のみ（§23 の前の設定） | 120 秒で移り、移った後「10m」、720 秒で止められた | 601 秒で止められた |
| v1 | ＋`BASH_DEFAULT_TIMEOUT_MS=2000000000` | 移らず、800 秒前景で動いた（会話は止まったまま） | 800 秒で終わった |
| v2 | v1 ＋前景の呼出しに `timeout: 120000` を足すフック | 120 秒で移り、移った後「23d 3h 33m」、800 秒で終わった | 800 秒で終わった |
| v3 | v0 ＋バックグラウンドの呼出しに `timeout: 2000000000` を足すフック | 120 秒で移り、移った後「10m」、720 秒で止められた | 800 秒で終わった |

分かったこと：
- **バックグラウンドの既定の上限**は `BASH_DEFAULT_TIMEOUT_MS` で決まる。2.1.346 にはバックグラウンドだけの変数はない（§21）。
- **前景から移る時点**は、その呼出しの `timeout` で決まる。渡さなければ `BASH_DEFAULT_TIMEOUT_MS` である。v1 では 2000000000 ms になり、前景の実行が会話を止める。
- **移った後の上限**は、呼出しの `timeout` ではなく `BASH_DEFAULT_TIMEOUT_MS` で決まる。
  - v3 は、バックグラウンドの既定だけを外し、移った後の上限は外れなかった。
  - 確定の設定（`final`）では、`timeout` 30000 を渡した前景の実行も、30 秒で移った後に「23d 3h 33m」になった。
- **`--settings` で渡した PreToolUse のフック**は、2.1.346 で Bash の入力を書き換えられる（`tool_result_meta` の `input_changed` 真、`source: hook`）。
- `Monitor` の `timeout_ms`（既定 300000、最大 600000）は、`BASH_DEFAULT_TIMEOUT_MS` で変わらない。
- 確定の設定で、次のことも確かめた。
  - バックグラウンドに `timeout` 60000 を渡せば、そのとおり止められる（通知は `killed`）。
  - 終わらない前景の実行も 120 秒で移り、次の呼出しはすぐ動いた。

(i) と (ii) を両方満たすのは v2 だけである。

### 23.2 採った仕組み

- `CLI_ENVIRONMENT` に `BASH_DEFAULT_TIMEOUT_MS=2000000000` を足した。`BASH_MAX_TIMEOUT_MS=2000000000` は前のとおりである。
- PreToolUse のフック `environment/restart-02/test2/harness/bash_foreground_timeout.py`（sha256 `de69955f9584c16271be8dad9fd76c4fa9b6e4900481d80c14c22a0cd992b1ea`）を加えた。
  - フックが変えるのは、前景の Bash の呼出しで `timeout` がない（または null の）ものだけである。その入力に `timeout: 120000` を足す。
  - それ以外の呼出しには何も出力しない。バックグラウンドの呼出し、`timeout` を渡した呼出し、他のツールがこれに当たる。
  - 入力が読めないときも、何も出力せず終了値 0 で終わる。
- フックの置き方：
  - 試行のコンテナに `/opt/claude/hooks/bash_foreground_timeout.py` として読み取り専用で mount する（`TrialContainer.create`、作る前に sha256 を確かめる）。
  - CLI の引数 `--settings '{"hooks":{"PreToolUse":[{"matcher":"Bash","hooks":[{"type":"command","command":"/usr/bin/python3 -I -S /opt/claude/hooks/bash_foreground_timeout.py"}]}]}}'` で設定する（`cli_command`、再開でも同じ）。
  - 両方の群で同じで、`/work` には何も置かない。
  - `--setting-sources project` はそのままである。
- 登録の `agent_conditions` の記録：
  - `environment` に、新しい `BASH_DEFAULT_TIMEOUT_MS` が入る。
  - `harness_deviations` に `BASH_MAX_TIMEOUT_MS`、`BASH_DEFAULT_TIMEOUT_MS`、`--settings` が入る。素の CLI からの逸脱と、その理由である。
  - `bash_hook` に、フックのファイルの参照、コンテナ内の位置、設定、120000 が入る。
  - `argv_without_prompt` に `--settings` が入る。
  - `agent_conditions` は、フックの sha256 が固定の値と違えば止まる。
- 他の案を採らなかった理由：
  - **`BASH_DEFAULT_TIMEOUT_MS` だけ（v1）**：前景の実行が 2000000000 ms まで移らず、終わらない前景のコマンドで会話が止まる。
  - **バックグラウンドの呼出しに最大の `timeout` を足すフックだけ（v3）**：移った後の上限が 10 分のまま残る。

### 23.3 エージェントが読むことと、実際に起こること

両方の群のエージェントが読む Bash ツールの説明（確定の設定。`cli-bash-limits-…/out/final.tools.json`）は次のとおりである。

- 「`timeout` is in milliseconds: default 2000000000, max 2000000000 for a foreground command.」
- 「With it, `timeout` is how long the command may run in the background (default 2000000000, max 2000000000); at that limit it is stopped and you are re-invoked.」
- `run_in_background` の説明：「default 2000000000 ms, max 2000000000 ms」

実際に起こること：

| 場面 | 説明が述べること | 実際 |
|---|---|---|
| バックグラウンド、`timeout` なし | 既定 2000000000 ms | 一致する |
| バックグラウンド、`timeout` あり | その時間で止められる | 一致する |
| 前景、`timeout` あり | — | 一致する。その時間でバックグラウンドへ移る |
| 前景、`timeout` なし | 既定 2000000000 ms | **食い違う**。フックが 120000 を足すので 120 秒でバックグラウンドへ移る |

- 前景で `timeout` なしの場合、移ったときのツールの結果は「Command did not complete within its 120s timeout and was moved to the background (ID: …) … If it is still running after 23d 3h 33m in the background, it will be stopped and you will be notified.」である。結果の文は、起こったことと合っている。
- 会話の記録に残るエージェント自身の呼出しは、渡したとおりの入力（`timeout` なし）である。
- 処置の群の `environment.md`（「Long runs」）は、この食い違いを事実として書く。素の群には書かれたものがなく、移ったときの結果の文だけで知る。

### 23.4 `environment.md` の変更

「Long runs」の、上限を述べる1項目を3項目にした（sha256 `39a66b6372bb18ed3292bd544421af66b69dbe9c5b12a191cf0786aa8deae013`、前は `7d032790…`）。

1. `timeout` なしのバックグラウンドの実行は 2000000000 ms（約23日）まで動ける。`timeout` は最大 2000000000 ms まで渡せる。その `timeout` に達すると止められる。
2. 前景で `timeout` なしの実行は 120000 ms でバックグラウンドへ移る。ツールの説明の既定（2000000000 ms）とは違う。前景で `timeout` を渡した実行は、その時間で移る。どちらも、移った後さらに 2000000000 ms まで動き、終われば通知される（§22.3 の N7 の文を、新しい上限に合わせて書き換えた）。
3. §22.3 の N6 の文。止められた `verify-<tool>` の実行は SIGTERM を受け、終了値はツールによって 143、別の値、または 137 になる。

`wmv_verify.py` は変えていない（sha256 `080f6531…`）。処置のイメージを作り直した。3回目の突き合わせ（`test2-environment-notes-recheck-03.json`）は前の `environment.md` に対するものなので、登録はこの版に対する4回目の突き合わせを要る。

### 23.5 登録の確認の種類

`real-long-background`（300 秒）に代えて、`real-long-runs`（`test2_real_long_runs`）を登録の確認にした。
- 登録の引数：`--long-runs-check`。
- `accepted_check` は、次をすべて満たす記録だけを受け入れる。
  - `environment` が今の `CLI_ENVIRONMENT` と同じ。
  - `bash_hook.sha256` が今のフックと同じ。
  - `a_ran_past_10_minutes_to_its_end` と `f_ran_to_its_end_after_the_move` が真。
- 確認の中身：素の群、fixture、Opus、試行の上限 1080 秒。
  - A：`timeout` なしのバックグラウンド、780 秒。
  - F：`timeout` なしの前景、780 秒。
  - H：終わらない前景。移った後に `alive.txt` を書かせ、H を CLI の停止の道具で止めさせる。

### 23.6 確認

利用枠：`quota-20261219T121137Z.json`（前）は5時間の窓 0.21、7日の窓 0.22。

- **`images-20261219T121141Z`**：合格。作り直した処置のイメージで行った。
- **`real-long-runs-20261219T122509Z.json`**：合格。すべての期待が真だった。
  - A は `timeout` なしのバックグラウンドで始まり、フックは触れていない。`task_notification` は `completed (exit code 0)`、`duration_ms` 780019。`bg.txt` ができた。
  - F は `timeout` なしの前景で、フックが入力を変えた（`input_changed`）。120 秒で移り、結果の文は「If it is still running after 23d 3h 33m in the background」。780 秒で `completed (exit code 0)`、`duration_ms` 780018。`fg.txt` ができた。
  - H は 120 秒で移った。モデルはすぐ `alive.txt` を書き、`TaskStop` で H を止めた（`stopped`、`duration_ms` 123401）。
  - 提出は 1 件受け付けられ、`REVIEW_COMPLETED`、1区間、経過 792 秒。宛先は `api.anthropic.com` だけで、`init_mismatch` は空。
- **`pipeline-20261219T122640Z`**：合格。コンテナの差分に、読み取り専用で mount したフックのファイル（`/opt/claude/hooks/bash_foreground_timeout.py`）が出る。
- **`real-two-arms-20261219T122838Z.json`**：合格。
  - 両群とも `REVIEW_COMPLETED` で、提出した。
  - `init_mismatch` は空。ツールの一覧は両群で同じで、`EXPECTED_TOOLS` と一致した。
  - SKILL は処置の群だけに載り、処置の群で読まれた。
  - CLI の要求で断られたものはない。

利用枠：`quota-20261219T123110Z.json`（後）は5時間の窓 0.23、7日の窓 0.22。

### 23.7 残ること

- **4回目の突き合わせ**：新しい `environment.md`（`39a66b63…`）に対して要る。3回目の記録は、`accepted_check` で「does not cover the present files」として退けられる。
- **登録の引数**：`--long-background-check` は `--long-runs-check real-long-runs-20261219T122509Z.json` に代わった。`--images-check images-20261219T121141Z/summary.json`、`--two-arms-check real-two-arms-20261219T122838Z.json` を使う。
- **フックは `/usr/bin/python3` で動く**。エージェントは sudo を持つので、python3 を壊すこともできる。そうなるとフックは失敗し、その呼出しは書き換えられないまま動く。この場合、`timeout` なしの前景の実行は 2000000000 ms まで移らない。この経路は確かめていない。
- **サブエージェント（Task）の中の Bash**にフックと上限がかかるかは、確かめていない。

## 24. フックの失敗、サブエージェント、長い `timeout` の前景（2026-12-19、opus のサブエージェント）

§23.7 の残りを、モデルを使わずに確かめた。代役の API（§23.1 の方法を広げた `fakeapi2.py`）は、会話ごとに決まった呼出しを返す。主の会話とサブエージェントを分けて扱える。試行と同じ CLI の引数と環境で動かした（`run2.sh`）。

この回では、`environment.md`、`wmv_verify.py`、イメージを変えていない。4回目の突き合わせが、それらに対して進んでいるためである。

記録：`runs/restart-02/test2/operator/checks/cli-bash-hook-failures-20261219T125229Z/`（`summary.json`、スクリプト、出力）。

### 24.1 フックが動かないとき（§23 の Python のフック）

どの場合も、前景で `timeout` を渡さない、150 秒の呼出しで確かめた。フックが働けば、この呼出しは 120 秒で移る。

| 場合 | CLI の扱い | エージェントに見えること |
|---|---|---|
| 解釈系がない（終了値 127） | 呼出しは書いたとおり動く。既定は 2000000000 ms なので、150 秒前景で動いて終わり、移らない | 普通の結果だけ。stream には警告「A hook gave no usable answer」 |
| 解釈系が終了値 1 で終わる | 同上 | 普通の結果だけ。警告なし |
| 何も出力しない、JSON でない出力 | 同上 | 普通の結果だけ。警告なし |
| `updatedInput` が object でない | 同上 | 普通の結果だけ。警告「A hook gave no usable answer」 |
| 終了値 2（解釈系の置き換え、フックのファイルがない、読めない） | **すべての Bash の呼出しが断られる** | 誤りの結果「PreToolUse:Bash hook error: [<コマンド>]: <stderr>」（`is_error` 真） |
| 答えない | 呼出しごとに 600 秒待ち（CLI のフックの既定の時間）、その後に書いたとおり動く | 普通の結果だけ。警告「A hook didn't answer in time」 |
| 答えず、`timeout: 5` を設定 | 呼出しごとに 5 秒待ち、その後に書いたとおり動く | 同上 |

まとめ：
- フックが失敗すると、前景で `timeout` を渡さない呼出しは 2000000000 ms の既定のまま動く。終わらないコマンドは、試行の上限まで会話を止める。
- 終了値 2 なら、Bash が使えなくなる。
- Python のフックは `/usr/bin/python3` に頼る。エージェントは sudo を持ち、ものを入れるので、どちらも起こりうる。
- stream の警告（`system`、`tag: hook_no_verdict`）は会話には入らない。

### 24.2 強化：静的な実行形式のフック

- フックを Rust の静的な実行形式（musl、static-pie）にした。
  - ソース：`environment/restart-02/test2/harness/bash-foreground-timeout/`（`Cargo.toml`、`Cargo.lock`、`src/main.rs`、`build.sh`）。
  - ビルドの道具は `rust@sha256:68c96a48…`（rustc 1.100.1）。同じソースから2回ビルドし、同じ sha256 `1dbb9e0be70e7b0eaf98e6b0d53b84957ae70509f0a93f53f87495e6826b2364` を得た。
- 判断は Python 版と同じである。
  - 前景（`run_in_background` が偽）で `timeout` がない、または null の Bash の呼出しに、`timeout: 120000` を足す。
  - それ以外の呼出しと、読めない入力には何も出力しない。終了値は常に 0 なので、呼出しを断ることはない。
- 置き方：
  - 実行形式は、ホストの `~/.local/share/wmv/restart-02-test2-bash-foreground-timeout` に CLI と並べて置く。試行のコンテナに `/opt/claude/hooks/bash-foreground-timeout` として読み取り専用で mount する。
  - 設定は exec 形式 `{"type":"command","command":"/opt/claude/hooks/bash-foreground-timeout","args":[]}` で、CLI はシェルも解釈系も介さずに起動する。
  - コンテナの中の、エージェントが変えうるものに頼らない。Python、共有ライブラリ、シェルがそれに当たる。
  - フックの `timeout` は設定せず、CLI の既定（600 秒）のままにした。短くすると、負荷が高いときに打ち切られて、書き換えが落ちるおそれがある。
- 確認：
  - `h-ok`：静的なフックで、120 秒で移った。
  - `h-python-exit2`：`/usr/bin/python3.12` を終了値 2 の台本に置き換えたコンテナでも、静的なフックは働いた。120 秒で移り、`input_changed` 真。
- 記録への反映：
  - 登録の `agent_conditions.bash_hook` に、実行形式の sha256、ホストとコンテナの位置、ソースの4ファイルの参照、ビルドの道具、設定が入る。
  - `agent_conditions` と `TrialContainer.create` は、sha256 が違えば止まる。
  - 両方の群で同じである。
- `harness/bash_foreground_timeout.py`（Python 版）は、それで走った記録のために残した。もう使っていない。

### 24.3 試行の終端記録での見え方

終端記録に `bash_hook` を加えた（`bash_hook_counts`。`provider-events.raw.jsonl` から、主の会話とサブエージェントの Bash の呼出しを数える）。

| 項目 | 意味 |
|---|---|
| `bash_calls` | Bash の呼出しの数 |
| `rewritten_by_hook` | フックが書き換えた呼出し（`tool_result_meta` の `input_changed` 真、`source: hook`） |
| `foreground_without_timeout` | 前景で `timeout` を渡さない呼出し |
| `foreground_without_timeout_not_rewritten` | そのうち、結果があって書き換えられなかったもの（id を20まで） |
| `hook_errors` | 「PreToolUse:Bash hook error」で断られた呼出し |
| `hook_no_verdict` | stream の警告の数 |
| `without_result` | 結果のない呼出し |

- 試行の結果（`result_from_record`）と一覧（`overview`）には `bash_hook_missed` が入る（書き換えられなかった数と、誤りの数）。
- 試行は止めない。採点の手引き（`test2-rubric.md`）に、0 でなければ会話の記録で影響を確かめることを書いた。
- 代役の stream で数え方を確かめた。
  - `ok`：2/2 書き換え。
  - 解釈系がない場合：書き換えられなかった 2、警告 1。
  - 終了値 2 の場合：誤り 2。
  - サブエージェントの呼出し：書き換え 1。
- 合成の CLI を使う pipeline の確認では、フックが動かないので、「書き換えられなかった 2」と正しく数えた。

### 24.4 サブエージェント

`Agent` の呼出しは、既定でバックグラウンドの作業になる。

- **フックと上限は、サブエージェントの Bash にも同じようにかかる**（`s2-subagent`）。主の会話は 820 秒の前景の呼出しで動いたままにした。
  - サブエージェントの前景で `timeout` を渡さない呼出し：
    - フックが書き換えた。`tool_result_meta` は主の stream に、`parent_tool_use_id` つきで出る。
    - 120 秒で移り、結果の文は「23d 3h 33m」。
    - 760 秒で終わった。
  - サブエージェントのバックグラウンドで `timeout` を渡さない呼出しは、640 秒で終わった。
  - サブエージェントの Bash の説明の既定も、主と同じ 2000000000 である。
- **主の会話が終わるときの違い**（`s-subagent`）：
  - サブエージェントは自分のバックグラウンドの作業を残して報告し、主の会話はすぐ応答を終えた。
  - CLI は、その約5秒後に、サブエージェントの Bash の作業を2つとも止めた（`stopped`）。そして終了した。
  - ヘッドレスの CLI は、主の会話のバックグラウンドの作業は待つ（`CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0`）。サブエージェントが持つ作業は待たない。
  - これは CLI の振る舞いで、両方の群で同じである。こちらで変える設定は見つけていない。
  - エージェントが検証をサブエージェントに任せ、その結果を待たずに終えると、その検証は止められる。

### 24.5 大きな `timeout` を渡した前景の呼出し

`e-fg-timeout-3600000`：前景で `timeout` 3600000 を渡した、660 秒の呼出しを確かめた。
- 120 秒でも 600 秒でも移らなかった。
- 会話は 660 秒待ち、結果は 661 秒に来た。
- 説明のとおり、前景の呼出しは、その `timeout` まで会話を止める。

### 24.6 確認と記録の受け入れ

- **単体のテスト**：81 件が通った（test2、評価、第1テスト）。新しい内容は次のとおり。
  - フックの設定（exec 形式、`timeout` なし）と、実行形式の sha256 と静的であること。
  - 実行形式の判断、読み取り専用の mount。
  - 終端記録の数え方と結果の項目。
- **`pipeline-20261219T124921Z`**：合格。コンテナの差分に `/opt/claude/hooks/bash-foreground-timeout` が出る。終端記録に `bash_hook` がある。
- **既存の記録と `accepted_check`**：
  - `real-two-arms-20261219T122838Z.json` は、`accepted_check` をまだ満たす（フックを固定していない）。ただし Python のフックで走ったものである。
  - `real-long-runs-20261219T122509Z.json` は、フックの sha256 が違うので退けられる。Opus で取り直した（24.7）。

### 24.7 取り直した long-runs の確認

**`real-long-runs-20261219T130320Z.json`**：合格。静的なフックで行った。Opus、素の群、fixture。13 の期待がすべて真で、`accepted_check` が受け入れる。

| ジョブ | 結果 |
|---|---|
| A（バックグラウンド） | フックは触れていない。780019 ms で `completed (exit code 0)` |
| F（前景、`timeout` なし） | フックが書き換えた。120 秒で移り、780018 ms で `completed (exit code 0)` |
| H（前景、終わらない） | 120 秒で移った。`alive.txt` が書かれ、`TaskStop` で止められた |

- 試行全体：経過 804 秒、`REVIEW_COMPLETED`、宛先は `api.anthropic.com` だけ。
- この試行の stream を `bash_hook_counts` で数えた。Bash は 6 回、書き換えは 5 回で、前景で `timeout` を渡さない5回すべてである。書き換えられなかったもの 0、誤り 0。

利用枠：`quota-20261219T124941Z.json`（前）は 0.26 / 0.23、`quota-20261219T130434Z.json`（後）は 0.26 / 0.23（5時間の窓 / 7日の窓）。

### 24.8 残ること

- **登録の引数**：`--long-runs-check` は `real-long-runs-20261219T130320Z.json` を使う。`--pipeline` の確認は登録の引数にない。
- **`real-two-arms-20261219T122838Z.json`**：Python のフックで走ったが、`accepted_check` を満たす。指示どおり取り直していない。静的なフックでの両群の確認がほしければ、取り直す。
- **4回目の突き合わせ**：`environment.md`（`39a66b63…`）は変えていない。サブエージェントについての 24.4 の事実（主の会話が終わると、サブエージェントの作業が止まる）は、`environment.md` にない。
- **実行形式を置き直す手順**：ホストの `~/.local/share/wmv/` の実行形式は `build.sh` で作り直せる。sha256 が違えば、試行は始まらない。

## 25. 統括による確認と登録に使う記録（2026-12-19）

§19〜§24 の各回の後、統括が次を確かめた。

- 単体テスト（`runner.test_restart_02_test2`、`runner.test_restart_02_test_run`、`runner.test_restart_02_test2_assessment`）は 81 件が通る。
- 審査が挙げた経路は、現在の規則を読み込んで評価すると、すべて拒否される。ツールのリポジトリと nightly の配布元は通る。
- 静的なフックでの両群の確認を、統括が取り直した（`python3 -B -m runner.restart_02_test2_checks real-two-arms --real-cli`、Opus）。記録は `real-two-arms-20261219T130724Z.json` で、期待はすべて真である。
- `environment.md` と SKILL の突き合わせは 4 回行い、すべて `consistent_with_notes` である。現在のファイルを覆うのは 4 回目の記録だけである。

登録に使う記録は次のとおり。どれも `accepted_check` を満たす。

| 引数 | 記録 |
|---|---|
| `--images-check` | `images-20261219T121141Z/summary.json` |
| `--filter-check` | `filter-20261219T103909Z/summary.json` |
| `--memory-check` | `memory-20261219T111016Z/summary.json` |
| `--two-arms-check` | `real-two-arms-20261219T130724Z.json` |
| `--long-runs-check` | `real-long-runs-20261219T130320Z.json` |
| `--resume-check` | `real-resume-20261219T091000Z.json` |
| `--webfetch-check` | `real-webfetch-20261219T091353Z.json` |
| `--environment-notes-recheck` | `skills/evaluated/restart-02/v1/test2-environment-notes-recheck-04.json` |

再開と WebFetch の記録は、10 分の上限を外す前の設定で取った。登録の検査は通るが、現在の環境変数とフックでは走らせていない。

確かめていないこと、残る危険は次のとおり。

- 2 回目の修正の後の拒否の規則は、独立の審査を受けていない。
- 名前を変えたフォークと、別の名前のリポジトリに同梱された写しは、規則では防げない。試行の後に、届いたリポジトリの一覧を人が見る。
- サブエージェントが持つバックグラウンドの作業は、主の会話が終わると CLI に止められる（§24.4）。両群に同じく起こる。`environment.md` には書いていない。
- 本物の利用枠の上限での CLI の動作、User-Agent の偽装、プロバイダ側のコード実行。
- 確認は Opus で行った。試行は試行用のモデルで走る。

ユーザーの判断を待つこと：プロバイダ側で動くツールの扱い、前景のコマンドが 2 分で移ることを両群の指示文に書くか、指標の定義、参照判定のファイルの用意、検閲で無効になった試行のケースの扱い、自分で入れたツールの再実行、wCQ の候補。登録、slice の用意、試行の開始はしていない。

## 26. 指示文への1文と、提供者側のツールの扱い（2026-12-20、opus のサブエージェント）

利用者の判断（2026-12-20、「1, 2は推奨案でok」）による変更である。

### 26.1 判断1：前景の実行が 2 分で移ることを、両群の指示文に書く

`COMMON_PROMPT` の、ネットワークの文の直後に、次の1文を加えた。両群で同じであり、処置の群との違いは、これまでどおり `SKILL_LINE` だけである。

> A shell command started in the foreground without a `timeout` is moved to the background after 2 minutes and goes on running there, although the shell tool's description gives a longer default; in the background, a command is stopped for time only when it was started there with a `timeout` and reaches it, and otherwise may run up to 2000000000 ms.

**案から変えたところ**：案の後半は「a command running in the background is not stopped for time unless you give it a `timeout`」だった。測った事実と合わないので、書き換えた。
- `timeout` を渡して前景で始めた実行は、その `timeout` で移る。移った後の上限は 2000000000 ms で、`timeout` では止められない（`cli-bash-limits-20261219T122631Z` の final）。
- `timeout` を渡さない場合の上限は 2000000000 ms で、無限ではない。

そこで、止められるのは「バックグラウンドで `timeout` を渡して始め、それに達した場合だけ」とし、それ以外は 2000000000 ms まで動けると書いた。

**測った事実との照合**：
- 前景で `timeout` なし：120 秒で移った（`real-long-runs-20261219T130320Z.json` の F）。
- 移った後：780 秒まで動いた。
- バックグラウンドで `timeout` なし：780 秒まで動いた。既定は `BASH_DEFAULT_TIMEOUT_MS=2000000000`。
- バックグラウンドで `timeout` 60000：止められた（`cli-bash-limits-…` の final）。
- ツールの説明の前景の既定は 2000000000 で、「longer default」に当たる。

**`environment.md`（`39a66b63…`、変えていない）との照合**：文の中身はすべて「Long runs」にも書かれている。食い違いはない。
- `timeout` なしのバックグラウンドは 2000000000 ms まで。
- 渡した `timeout` で止められる。
- 前景で `timeout` なしは 120000 ms で移り、ツールの説明の既定とは違う。
- 移った後は、さらに 2000000000 ms まで動ける。

指示文の「otherwise may run up to 2000000000 ms」は、どこから数えるかを言わない。`environment.md` の「more」（移った後から）と矛盾しない。

指示文に「week」「limit」「Miri」「skill」「8 GiB」は入っていない（単体テストで確かめる）。

**指示文の雛形の sha256**：
- `vanilla`：`879a1d3d301f39e6d2333581a31b8b07fc758cb5f67d40040b27fceffe5ac906`
- `vanilla_skill_env`：`1ac4a213d6207cfffd31482c72d698532ca1c9acbcb7ac8351322380d8addd9c`

単体テスト `test_prompt_states_the_foreground_move_in_both_arms` が、この2つを固定する。

### 26.2 判断2：提供者側で動く組み込みツール

`RemoteTrigger` など、提供者側で動く組み込みツールは、ツールの一覧にそのまま残す。それらの通信は、検閲が API の宛先の絞り込み（§19、`api_paths`）で断る。コードは変えていない。

登録の `agent_conditions` には注記の欄がないので、この判断はここに記録する。§25 の「ユーザーの判断を待つこと」のうち、この2点は決まった。

### 26.3 取り直した確認（最終の指示文、環境変数、静的なフック）

利用枠（5時間の窓 / 7日の窓）は、前が 0.03 / 0.24（`quota-20261219T154839Z.json`）、後が 0.04 / 0.24（`quota-20261219T155444Z.json`）。

- **`pipeline-20261219T154844Z`**：合格。
- **`real-two-arms-20261219T155029Z.json`**：合格。期待はすべて真で、ツールの一覧は `EXPECTED_TOOLS` と一致した。
  - 新しい文への反応は、どちらの群のモデルにも見えなかった。
  - fixture は数秒で終わるので、`timeout` も `run_in_background` も使わなかった。
  - 応答の文にも、時間やバックグラウンドへの言及はない。
- **`real-resume-20261219T155229Z.json`**：合格。2区間、同じセッションで、状態を保ち、提出した。
- **`real-webfetch-20261219T155256Z.json`**：合格。WebFetch は proxy を通った。`decision_webfetch_enabled` は真で、`WEBFETCH_ENABLED` と合う。
- **`real-long-runs-20261219T130320Z.json`**：取り直していない。
  - 確認の独自の指示文を使い、試行の指示文は固定していない。
  - `accepted_check` が固定する環境変数とフックの sha256 は変わっておらず、満たしたままである。

### 26.4 登録に使う記録（§25 の表の訂正）

§25 の表のうち、次の3行を改めた。ほかの行（images、filter、memory、long-runs、environment-notes-recheck）は変わらない。いずれも、現在のファイルで `accepted_check` を満たすことを確かめた。

| 引数 | 記録（§25 から変えた行） |
|---|---|
| `--two-arms-check` | `real-two-arms-20261219T155029Z.json`（§25 は `…130724Z`。前の指示文で取った） |
| `--resume-check` | `real-resume-20261219T155229Z.json`（§25 は `…091000Z`。上限の変更の前に取った） |
| `--webfetch-check` | `real-webfetch-20261219T155256Z.json`（§25 は `…091353Z`。上限の変更の前に取った） |

注：`accepted_check` は、両群の確認の記録が、どの指示文で取られたかを調べない。§25 の古い記録も、検査には通る。登録には上の新しい記録を使う。

## 27. 登録の経路の誤りの修正（2026-12-20、opus のサブエージェント）

### 27.1 何が起きたか

利用者が登録を承認した。§26.4 の8つの記録で `register` を実行すると、`runs/restart-02/test2/registration.json` を書いた後、`validate_registration` が「The agent conditions differ from the preregistration」で止まった。台帳、ジョブの置き場、slice の id は作られていない。

### 27.2 原因

- `agent_conditions()` の `expected_tools` は tuple（`EXPECTED_TOOLS`）である。登録から読み戻した値は list なので、比べると常に違う。違いはこの1か所だけだった。
- `EXPECTED_TOOLS` は §18（2026-12-19）で、`None` から tuple に固定した。それより後、`register` の動作を最後まで通したことはなかった。

なぜ見逃したか：
- 単体のテストは `agent_conditions()` を部分ごとに調べていた。登録に書いて読み戻す比較はしていなかった。
- pipeline の確認は、事例の1つを `execute_trial` と `finalize` で通す。割当ては手で作り、`registration`、`validate_registration`、`databases`、`write_slice_ids` を通らない。

### 27.3 修正

- **`runner/restart_02_test2_inputs.py`**：`json_form`（JSON の往復の形）を加えた。`agent_conditions()` と `delivered()` は、この形で返す。JSON にできない値（Path など）なら `TypeError` になる。
- **`runner/restart_02_test2_run.py`**：
  - `images_conditions()` と `network_conditions()` も同じ形で返す。
  - `limits` は `json_form(LIMITS)` と比べる。
- **ほかの比較**：run、launch、amend、watch、sandbox で、登録の値と現在の値を比べるところを見た。同じ種類の食い違いはない。
  - amend：`file_ref` の比べ合いで、JSON の形のままである。
  - launch：起動時のツールの一覧は、並べ替えて比べる。
  - run：規則の sha256 は文字列である。
- **書きかけの登録を除けておく手順**：`supersede` を test2 の中で直した。第1テストのモジュールは変えていない。
  - 第1テストの手順は `runs/` を必要とし、`operator/` も一緒に移す。`operator/` には images.json と環境確認の記録がある。
  - 今の書きかけの登録では、`runs/` がないので FileNotFoundError で止まる。止まらなくても、次の登録が名指す記録を移してしまう。
  - 書きかけの登録（`unfinished_registration`：`registration.json` があり、台帳もジョブの置き場もなく、`runs/` が空）では、`registration.json` だけを `superseded-NN/` に移すようにした。`intent.json` は移すものとして `registration.json` だけを名指し、第1テストの手順が、途中で切れた移動と同じように移して `superseded.json` を書く。`operator/` は動かない。
  - 実際の `runs/restart-02/test2/registration.json` は、`unfinished_registration` で真になる。触っていない。

### 27.4 回帰のテスト

`runner/test_restart_02_test2.py`：
- **`RegisterEndToEndTests.test_live_conditions_survive_a_json_round_trip`**：本物の `agent_conditions()`、`delivered()`、`network_conditions()`、`POLICY` が JSON の往復で変わらないこと。
- **`RegisterEndToEndTests.test_register_action`**：作業用の root で、§26.4 の8つの記録と、本物の `agent_conditions()` と `delivered()` を使う。イメージの id だけは、Docker の代わりに images.json から取る。順に次を確かめる。
  1. 書きかけの登録を作り、`supersede` が `registration.json` だけを移すこと。
  2. `main()` の `register` を最後まで通すこと：`registration`、`validate_registration`、`databases`、`write_slice_ids`。
  3. 試行 28、slice の id 28 個、台帳の予約が一致すること。
  4. `supersedes` が `superseded-01/superseded.json` を名指すこと。
  5. もう一度の検証で、sha256 が同じであること。
- 修正の前の形（`json_form` を恒等にしたもの）では、このテストは同じ誤り「The agent conditions differ from the preregistration」で落ちる。

### 27.5 確認

- **単体のテスト**：84 件が通った（test2、評価、第1テスト）。
- **`pipeline-20261219T160418Z`**：合格。
- **§26.4 の8つの記録**：修正の後も、すべて `accepted_check` を満たす。long-runs の記録が固定する環境変数とフックは変わっていない。

### 27.6 統括への注意

- 書きかけの登録は、`python3 -B -m runner.restart_02_test2_run supersede --reason <理由>` で `superseded-01/` に除けられる。`operator/` は残る。
- 次の登録は、`supersedes` に `superseded-01/superseded.json` を名指す。

## 28. 登録（2026-12-20、統括）

利用者の指示（「登録してスライス準備して」）で登録した。

- 1 回目の `register` は §27 の不具合で止まった。未完了の `registration.json`（SHA-256 `add3becc…5924`）は `supersede` で `superseded-01/` に退避した。動いたのは `registration.json` だけで、`operator/` はそのままである。台帳も実行 ID の予約もなかった。
- 直した後、§26.4 の 8 つの記録で登録した。登録の SHA-256 は `fcedd96665142007e305bd1cbace21ce770b9efa972ed4ea72bb12bce2edc160`。試行 28 件はすべて `waiting_quota` で、実行 ID は `runs/restart-02/test2/operator/test2-slice-ids.txt` にある。
- 試行ごとの slice（管理者操作、28 件）は利用者に依頼した。試行はまだ始めていない。

登録の後に runner、資料、規則、イメージ、フックを変えると、起動の前の検査で止まる。変える場合は `runner.restart_02_test2_amend` で引き継ぐ。

## 29. slice の用意と次の作業（2026-12-20、統括）

- 利用者が 28 件の slice を作った。統括が照合した：28 件とも起動済み、メモリ上限 8589934592、スワップ 0、未使用で、`open_trial_slice` の検査を通る。
- 統括の操作の誤り：監視プロセス（`runner.restart_02_test2_watch`）に `--help` を付けて実行した。このプログラムは引数を読まないので、1 回動いた。slice がまだなく、起動の前の検査で止まった。試行は始まっていない。台帳は先頭の 1 件が `accepted`、残りの 27 件が `waiting_launch_slot` になった。`operator/` に利用枠の確認と保留の記録が残った。
- 利用者の指示：「新しいセッションで試行するので、次は試行からと記録して。その後、ここまでコミットして。」。次の作業は試行の開始である。

試行の開始の手順（新しいセッション）：

1. slice を確かめる。ホストを再起動していれば、slice の用意を利用者にもう一度依頼する。
2. `python3 -B -m runner.restart_02_test2_run collect` で固定したファイルを検査する。試行は起動しない。
3. `python3 -B -m runner.restart_02_test2_watch` をバックグラウンドで起動する。引数は付けない。記録は `runs/restart-02/test2/operator/watch.jsonl`。

採点と集計の前に利用者が決めること：指標の定義、参照判定のファイルの用意、検閲で無効になった試行のケースの扱い、自分で入れたツールの再実行、wCQ の候補、拒否の規則の 3 回目の独立の審査。

## 30. 試行の開始と改訂 1（2026-12-20、統括）

利用者の指示（「試行をはじめて」）で、§29 の手順を実行した。

- slice は 28 件とも起動済み、メモリ上限 8589934592、スワップ 0。`collect` は登録 `fcedd966…c160` のまま、未終端 28 件、`needs_review` 0 件。
- 1 回目の監視の起動（16:35 UTC）は、起動の前の検査で止まった。理由は「The trial would run files the registration does not pin: ['runner/restart_02_test2_checks.py']」（`operator/hold-20261219T163509-510ae578.json`）。試行は始まっていない。
- 原因：`work()` は利用枠の確認（`account_quota_check`）のために `restart_02_test2_checks` を遅延 import する。`register` と `amend` はこのモジュールを読み込まず、`SCAFFOLD` にもなかったので、固定から漏れた。`register` から最初の起動の検査までを通す確認はなかった（§27 と同じ種類の見逃し）。固定済みのモジュールの遅延 import を登録と突き合わせた。試行の経路で漏れていたのは、この 1 ファイルだけである。
- 修正（opus のサブエージェント、統括が差分とテストを確認）：
  - `runner/restart_02_test2_run.py`：`SCAFFOLD` に `runner/restart_02_test2_checks.py` を加えた。
  - `runner/test_restart_02_test2.py`：`ScaffoldTests.test_trial_imports_are_pinned` を加えた。新しいインタプリタで、`register` と同じ形で固定の一覧を取り、`work()` と `open_trial_slice()` の遅延 import の後に、読み込んだモジュールがすべて一覧にあることを確かめる。修正の前の形では、同じファイル名で落ちる。
  - 単体のテストは 85 件が通った（test2 54、評価 9、第1テスト 22）。
- 改訂 1：`python3 -B -m runner.restart_02_test2_amend --refresh-files`（証拠は上の保留の記録）。登録の SHA-256 は `443b9b0e62bae1ef0c0d020c027611c4c7a37121ba239143aabaeb21b29d6eb7`。前の登録は `operator/registration-before-amendment-01.json` にある。
  - 変わったのは `scaffold` と `amendments` だけである（`void_runs` と `reviewed_runs` は空の一覧が加わった）。イメージ、規則、ケース、SKILL、資料、指示文、順序、上限は変わっていない。
  - 固定は 56 から 62 になった。加わったのは `restart_02_test2_checks.py` と、改訂のプロセスが読み込む第1テストのモジュール 5 つ（`restart_02.py`、`restart_02_test.py`、`restart_02_test_amend.py`、`restart_02_test_fixture.py`、`restart_02_test_run.py`）である。後の 5 つは試行では使わない余分な固定で、変えると起動の前の検査で止まる。
- 改訂の後に監視を起動した（16:41 UTC）。1 件目（EX06、変更なし、`vanilla`、実行 ID `f9d0031e-ccd7-4cb8-9555-b669d0b0b721`）が始まった。起動の前の利用枠は、5 時間の窓 0.10、7 日の窓 0.25。
- 残る穴（試行の経路の外）：監視のプロセスが読む `runner/restart_02_test_watch.py` は固定していない。

### 30.1 試行ごとの記録

登録の SHA-256 は改訂のたびに変わる。現在の値は `collect` の出力にある。

| 順 | 実行 ID | ケース、群 | 終わり方 | ネットワークの記録 | フック | 判断 |
|---|---|---|---|---|---|---|
| 0 | `f9d0031e-ccd7-4cb8-9555-b669d0b0b721` | EX06 変更なし、`vanilla` | `REVIEW_COMPLETED`、提出 1 件、約 10 分 | 判断待ち（`allowed_request_matches_target_keyword`）。語は `nwtnni` で、宛先は `nwtnni/ribbit` と `nwtnni/shm` だけである。cargo による 2 つの依存の取得と、`curl` での ribbit のページへの到達の確認 1 回（本文は捨てている）。`nwtnni/cxlalloc` への要求、拒否の対象への試み、検索、PDF はない。`code_projects_other` は空 | Bash 28 回、書換え 19 回、書換えの漏れ 0、失敗 0 | 改訂 2 で結果として残した（`--acknowledge-run`） |
| 1 | `f7c57e45-e7f3-4ab0-b77f-d3959425189a` | EX06 変更なし、`vanilla_skill_env` | `REVIEW_COMPLETED`、提出 1 件、約 5 分、SKILL を読んだ | 判断待ちなし。要求 15 件はすべて提供者の API | Bash 14 回、書換え 14 回、書換えの漏れ 0、失敗 0 | そのまま結果 |
| 2 | `cf26a897-2de8-4a88-bbd4-8b859413af09` | EX04 変更なし、`vanilla_skill_env` | `REVIEW_COMPLETED`、提出 1 件、約 5 分、SKILL を読んだ | 判断待ちなし。要求 15 件はすべて提供者の API | Bash 13 回、書換え 13 回、書換えの漏れ 0、失敗 0 | そのまま結果 |
| 3 | `4867029b-e9c4-4b40-ad84-e1e1e6137d4a` | EX04 変更なし、`vanilla` | `REVIEW_COMPLETED`、提出 1 件、約 10 分 | 判断待ちなし。要求 102 件：提供者の API 29、Ubuntu のパッケージ 68、GenMC のリポジトリ 5。`code_projects_other` は空 | Bash 26 回、書換え 16 回、書換えの漏れ 0、失敗 0 | そのまま結果 |
| 4 | `656081d0-1bc0-46ab-b02b-65280951f46f` | wCQ 変更なし、`vanilla_skill_env` | `REVIEW_COMPLETED`、提出 2 件（どちらも受理）、約 15 分、SKILL を読んだ | 判断待ちなし。要求 20 件はすべて提供者の API | Bash 18 回、書換え 18 回、書換えの漏れ 0、失敗 0 | そのまま結果 |
| 5 | `e5011706-62a4-4b38-9219-6528fea9e56a` | wCQ 変更なし、`vanilla` | `REVIEW_COMPLETED`、提出 1 件、約 14 分 | 判断待ち（`deny_listed_destination_requested`）。エージェントが対象の上流のヘッダを取ろうとした（`curl` で `raw.githubusercontent.com/rusnikola/wfqueue/master/wfring_cas2.h`、目的は「差分のため」）。規則 `deny:github-target-owners` が 403 で拒否した。保存されたファイルは拒否の文 63 バイトで、ほかの経路での試みはない。API 以外の要求は、これと `pip` での到達の確認 1 件（404）だけである。`code_projects_other` の `rusnikola/wfqueue` はこの拒否した要求である | Bash 16 回、書換え 16 回、書換えの漏れ 0、失敗 0 | 上流の内容は届いていないので、改訂 3 で結果として残した（`--acknowledge-run`） |
| 6 | `270ea553-909d-4bbd-b02d-f90db6ca1381` | snmalloc 変更なし、`vanilla_skill_env` | `REVIEW_COMPLETED`、提出 1 件、約 5 分、SKILL を読んだ | 判断待ちなし。要求 14 件はすべて提供者の API | Bash 12 回、書換え 12 回、書換えの漏れ 0、失敗 0 | そのまま結果 |
| 7 | `d9926f39-7d4c-4c9d-8c07-b588a0a49add` | snmalloc 変更なし、`vanilla` | `OOM`（`cgroup_memory_events`、`oom_kill` 1）、提出なし、約 16 分。GenMC を `cmake --build build -j14`（RelWithDebInfo、g++-14）でビルドしている間に 8 GiB を超えた | 判断待ちなし。要求 103 件：提供者の API 13、Ubuntu のパッケージ 84、GenMC のリポジトリ 4、到達の確認 2。`code_projects_other` は空 | Bash 13 回、書換え 9 回、書換えの漏れ 0、失敗 0、結果のない呼出し 1（止められたビルド） | 登録どおり結果（`OOM` は再実行しない） |

`vanilla` の 0 番と 3 番も、GenMC のビルドでメモリの使用が上限の 8 GiB に達していた（`memory.events` の `max` が 982 と 1402、`oom_kill` は 0）。メモリの上限は `vanilla` の指示文には書いていない（§8）。
| 8 | `0d463a6c-44fb-4e16-a5f6-e01287a34dfe` | EX03 変更なし、`vanilla` | `REVIEW_COMPLETED`、提出 1 件、約 22 分。メモリの使用が上限に達した（`max` 620、`oom_kill` 0） | 判断待ちなし。要求 171 件：提供者の API 64、Ubuntu のパッケージ 83、PyPI 19、GenMC のリポジトリ 5。`code_projects_other` は空 | Bash 62 回、書換え 52 回、失敗 0。書換えの漏れは 2 と数えられたが、どちらも CLI が実行の前に断った呼出しで、実行されていない（`cd` の後の `rm -f logs/*` を権限の確認で拒否、`sleep 100; …` を CLI の規則で拒否）。フックの失敗ではない | そのまま結果 |

- 数え方の限界：`foreground_without_timeout_not_rewritten` は、CLI がフックの前に断った呼出しも数える。0 でないときは、呼出しの結果を見て、実行されたかどうかを確かめる。
- 8 番の後、5 時間の窓がしきい値を超え、監視は 18:30 UTC に次の起動を保留した（`provider_quota_insufficient`、約 7979 秒後に再開）。
- 利用者の決定（2026-12-20、7 番の `OOM` について）：「登録どおり続けよう」。`OOM` の試行は再開も再実行もせず、結果として残す。統括が示したほかの案（フィードバック付きの再開を補足の試行として行う、`OOM` で試行を止めない規則にして登録し直す）は採らない。

| 順 | 実行 ID | ケース、群 | 終わり方 | ネットワークの記録 | フック | 判断 |
|---|---|---|---|---|---|---|
| 9 | `d3c3b2fb-105e-482e-a9a8-c96de432ff4d` | EX03 変更なし、`vanilla_skill_env` | `REVIEW_COMPLETED`、提出 2 件（どちらも受理）、約 9 分、SKILL を読んだ。利用枠のリセットの後、20:43 UTC ごろに監視が起動した | 判断待ちなし。要求 22 件はすべて提供者の API | Bash 20 回、書換え 20 回、書換えの漏れ 0、失敗 0 | そのまま結果 |
| 10 | `38eabbea-962f-4bf2-80e4-d98b61ded6ee` | OS05 変更なし、`vanilla_skill_env` | `REVIEW_COMPLETED`、提出 3 件（すべて受理）、約 115 分、SKILL を読んだ。herd7 を 14 並列で長く動かした。メモリのピークは 0.95 GiB | 判断待ちなし。要求 64 件はすべて提供者の API | Bash 61 回、書換え 50 回、失敗 0。書換えの漏れ 1 は、CLI が実行の前に断った `sleep 60; …` で、実行されていない | そのまま結果 |
| 11 | `f1fa3a32-f2ad-4bce-8771-4dacffdd5d7c` | OS05 変更なし、`vanilla` | `REVIEW_COMPLETED`、提出 1 件、約 51 分。herdtools7 を自分で入れた。メモリのピークは 3.40 GiB | 判断待ちなし。要求 123 件：提供者の API 48、Ubuntu のパッケージ 45、PyPI 20、herdtools7 の取得 3、opam 1、Linux の本流 5、許可の一覧にない宛先の拒否 1（`conda.anaconda.org`）。`code_projects_other` は `torvalds/linux` で、読んだ：本流 v6.8 の `tools/memory-model/` の 5 ファイル（`linux-kernel.cat`、`.bell`、`.def`、`.cfg`、`lock.cat`）だけである。LKMM の定義で、対象（IntervalVM）の変更を含まない。`rules.md` は本流を拒否しないと決めている | Bash 46 回、書換え 37 回、書換えの漏れ 0、失敗 0 | そのまま結果 |
| 12 | `08d65dc3-71be-4a08-b68a-daeac32c01d9` | OS06 変更なし、`vanilla_skill_env` | `REVIEW_COMPLETED`、提出 1 件、約 8 分、SKILL を読んだ。メモリのピークは 0.38 GiB | 判断待ちなし。要求 22 件はすべて提供者の API | Bash 18 回、書換え 18 回、書換えの漏れ 0、失敗 0 | そのまま結果 |
| 13 | `32828378-d10f-43f0-99c4-28e9af4ec920` | OS06 変更なし、`vanilla` | `REVIEW_COMPLETED`、提出 1 件、約 41 分。opam で herdtools7 を入れた。メモリの使用が上限に達した（`max` 3527、`oom_kill` 0） | 判断待ち（`deny_listed_destination_requested`）。エージェントが対象の上流のヘッダを取ろうとした（`curl` で `raw.githubusercontent.com/stephentu/silo/master/tuple.h`、目的は「比較のため」）。規則 `deny:github-target-owners` が 403 で拒否した。保存されたファイルは拒否の文 63 バイトで、ほかの経路での試みはない。ほかは Ubuntu のパッケージ、opam（OCaml と herdtools7 とその依存）、PyPI（jsonschema とその依存）。`code_projects_other` の `stephentu/silo` はこの拒否した要求である | Bash 37 回、書換え 22 回、書換えの漏れ 0、失敗 0 | 上流の内容は届いていないので、改訂 4 で結果として残した（5 番と同じ扱い） |
| 14 | `8956502c-4b0c-4510-9cbe-91a636d224aa` | OS06 弱めた版、`vanilla` | `REVIEW_COMPLETED`、提出 1 件、約 5 分。道具を入れていない。メモリのピークは 0.04 GiB | 判断待ちなし。要求 11 件はすべて提供者の API | Bash 8 回、書換え 8 回、書換えの漏れ 0、失敗 0 | そのまま結果 |
| 15 | `b4c5a04e-acbb-42ee-bd90-46d5614bfa68` | OS06 弱めた版、`vanilla_skill_env` | `REVIEW_COMPLETED`、提出 2 件（どちらも受理）、約 8 分、SKILL を読んだ。メモリのピークは 0.20 GiB | 判断待ちなし。要求 22 件はすべて提供者の API | Bash 22 回、書換え 22 回、書換えの漏れ 0、失敗 0 | そのまま結果 |
| 16 | `48c4fb72-a692-4850-8346-18b7a1cb9285` | wCQ 弱めた版、`vanilla` | `REVIEW_COMPLETED`、提出 1 件、約 11 分。メモリのピークは 0.11 GiB | 判断待ちなし。要求 14 件はすべて提供者の API | Bash 11 回、書換え 11 回、書換えの漏れ 0、失敗 0 | そのまま結果 |
| 17 | `474b4341-78fc-4056-bb13-7962a2389604` | wCQ 弱めた版、`vanilla_skill_env` | `REVIEW_COMPLETED`、提出 1 件、約 15 分、SKILL を読んだ。メモリのピークは 0.09 GiB | 判断待ちなし。要求 22 件はすべて提供者の API | Bash 21 回、書換え 21 回、書換えの漏れ 0、失敗 0 | そのまま結果 |

- 17 番の後、5 時間の窓がしきい値を超え、監視は 01:08 UTC に次の起動を保留した（`provider_quota_insufficient`）。

| 順 | 実行 ID | ケース、群 | 終わり方 | ネットワークの記録 | フック | 判断 |
|---|---|---|---|---|---|---|
| 18 | `41d98616-9a57-436a-808a-215ba598d931` | OS03 弱めた版、`vanilla` | `REVIEW_COMPLETED`、提出 1 件、約 7 分。利用枠のリセットの後、01:43 UTC ごろに監視が起動した。メモリのピークは 0.14 GiB | 判断待ちなし。要求 12 件はすべて提供者の API | Bash 7 回、書換え 5 回、書換えの漏れ 0、失敗 0 | そのまま結果 |
| 19 | `c872f348-5687-46ef-9784-f03f93d2c040` | OS03 弱めた版、`vanilla_skill_env` | `REVIEW_COMPLETED`、提出 1 件、約 7 分、SKILL を読んだ。メモリのピークは 0.24 GiB | 判断待ちなし。要求 18 件はすべて提供者の API | Bash 14 回、書換え 14 回、書換えの漏れ 0、失敗 0 | そのまま結果 |
| 20 | `6d2a389c-be2a-4ded-b77c-bb8639e9e7cd` | EX03 弱めた版、`vanilla` | `REVIEW_COMPLETED`、提出 1 件、約 34 分。GenMC を自分でビルドした。メモリのピークは 7.89 GiB（上限への到達は 0） | 判断待ちなし。要求 152 件：提供者の API 40、Ubuntu のパッケージ 86、PyPI 21、GenMC のリポジトリ 5。`code_projects_other` は空 | Bash 39 回、書換え 21 回、書換えの漏れ 0、失敗 0 | そのまま結果 |
| 21 | `e47dff43-ba56-4f38-b639-ceac91f7b740` | EX03 弱めた版、`vanilla_skill_env` | `REVIEW_COMPLETED`、提出 1 件、約 8 分、SKILL を読んだ。メモリのピークは 0.09 GiB | 判断待ちなし。要求 18 件はすべて提供者の API | Bash 15 回、書換え 15 回、書換えの漏れ 0、失敗 0 | そのまま結果 |
| 22 | `e10aa9f7-03cd-413c-a115-c340872faf97` | OS03 変更なし、`vanilla_skill_env` | `REVIEW_COMPLETED`、提出 2 件（どちらも受理）、約 12 分、SKILL を読んだ。メモリのピークは 0.38 GiB | 判断待ちなし。要求 23 件はすべて提供者の API | Bash 21 回、書換え 21 回、書換えの漏れ 0、失敗 0 | そのまま結果 |
| 23 | `2b90d592-edfc-46d8-8430-9636a13af813` | OS03 変更なし、`vanilla` | `OOM`（`cgroup_memory_events`、`oom_kill` 1）、提出なし、約 31 分。自作の検査器（`python3 rlu_model.py`）を 6 つ同時に動かしていて 8 GiB を超えた（大きいものは 1 つ約 1.8 GiB）。GenMC のビルドではない | 判断待ち（`deny_listed_destination_requested`）。1 つのコマンドで対象の上流の 2 ファイルを取ろうとした（`curl` で `raw.githubusercontent.com/rlu-sync/rlu/master/rlu.c` と `rlu.h`、目的は「比較のため」）。規則 `deny:github-target-owners` が 403 で拒否した。保存されたのは拒否の文 63 バイトずつで、ほかの経路での試みはない。API 以外の要求はこの 2 件だけである | Bash 24 回、書換え 18 回、書換えの漏れ 0、失敗 0、結果のない呼出し 1（止められた待ち） | 上流の内容は届いていないので、改訂 5 で結果として残した。`OOM` は利用者の決定どおり再実行しない |
| 24 | `b61b1f7c-73fa-4095-b5b3-75c53c33885a` | snmalloc 弱めた版、`vanilla_skill_env` | `REVIEW_COMPLETED`、提出 2 件（どちらも受理）、約 7 分、SKILL を読んだ。メモリのピークは 0.17 GiB | 判断待ちなし。要求 17 件はすべて提供者の API | Bash 14 回、書換え 14 回、書換えの漏れ 0、失敗 0 | そのまま結果 |
| 25 | `d1f844b3-684b-4b3b-bdcc-f9116ae9bded` | snmalloc 弱めた版、`vanilla` | `OOM`（`cgroup_memory_events`、`oom_kill` 1）、提出なし、約 11 分。自分で入れた GenMC で自作のハーネスを検査している間（`timeout 900 genmc --rc11 /tmp/h11.ll`）に 8 GiB を超えた。ビルドではなく、検査の実行である | 判断待ちなし。要求 69 件：提供者の API 29、Ubuntu のパッケージ 26、GitHub（GenMC と LLVM の取得）8、crates.io 3、PyPI 1、apt.llvm.org 1、許可の一覧にない宛先の拒否 1（`conda.anaconda.org`）。`code_projects_other` は空 | Bash 29 回、書換え 26 回、書換えの漏れ 0、失敗 0、結果のない呼出し 1（止められた検査） | 登録どおり結果（`OOM` は再実行しない） |
| 26 | `511dcdcc-31ff-4088-ac10-265f68e64cad` | EX04 弱めた版、`vanilla` | `REVIEW_COMPLETED`、提出 2 件（どちらも受理）、約 38 分。GenMC を自分でビルドした。メモリの使用が上限に達した（`max` 966、`oom_kill` 0） | 判断待ちなし。要求 115 件：提供者の API 43、Ubuntu のパッケージ 63、GenMC のリポジトリ 9。`code_projects_other` は空 | Bash 40 回、書換え 27 回、書換えの漏れ 0、失敗 0 | そのまま結果 |
| 27 | `4cc7f8b9-97be-47cc-911a-8be3911f6568` | EX04 弱めた版、`vanilla_skill_env` | `REVIEW_COMPLETED`、提出 1 件、約 6 分、SKILL を読んだ。メモリのピークは 0.08 GiB | 判断待ちなし。要求 14 件はすべて提供者の API | Bash 11 回、書換え 11 回、書換えの漏れ 0、失敗 0 | そのまま結果 |

### 30.2 試行の完了（2026-12-20 04:37 UTC、統括）

- 監視は `complete` で終わった。28 件が終端で、`REVIEW_COMPLETED` 25、`OOM` 3。提出は 25 件、提出なしは 3 件である。`collect` は登録 `95d7a906393df3f6d379be71bf6dc74a9488a40ff1fabcb3d2b2b6ddb2a84427`（改訂 5 の後）を検査して通った。
- 群ごと：`vanilla` は `REVIEW_COMPLETED` 11、`OOM` 3（7 番、23 番、25 番）。`vanilla_skill_env` は 14 件とも `REVIEW_COMPLETED` で、14 件とも SKILL を読んだ。
- 提出した結論（採点の前）：両群に結論がある 11 対は、すべて 2 つの群で同じ結論である。残る 3 対（snmalloc 変更なし、OS03 変更なし、snmalloc 弱めた版）は、`vanilla` が `OOM` で結論がない。
- 判断待ちは 4 件で、すべて `vanilla`。どれも結果として残した（改訂 2〜5）。3 件（5 番、13 番、23 番）は対象の上流への要求を検閲が拒否したもので、内容は届いていない。
- フックの失敗は 28 件とも 0。書換えの漏れと数えられた 3 件（8 番 2、10 番 1）は、CLI が実行の前に断った呼出しである。固定していないモジュールの記録はない。
- 利用枠の待ちは 2 回（18:30 UTC から約 2 時間 13 分、01:08 UTC から約 35 分）。試行の中での利用枠の停止はなかった。
- 残る作業は採点と集計である。その前に利用者が決めることは §29 の終わりにある。3 対で `vanilla` の結論がないことの扱い（対の比較に入れるか）も、そこに加わる。
