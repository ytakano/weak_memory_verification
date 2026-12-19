# restart-02 第2テストの独立採点基準

訓練の採点基準（`adjudication/restart-02/training-rubric.md`）の「受領と技術判定」「採点記録と集計」を引き継ぐ。第1テストの採点基準（`adjudication/restart-02/test-rubric.md`）の「結論の値と受入条件」「採点記録」「集計」は、この文書に写して、第2テストの記録に合わせて直した。第1テストの基準の「テストでの定め」は使わない。検証を仲介する記録と、読取りだけの確認を前提にしているためである。これらの基準とこの文書が食い違うときは、この文書に従う。第2テストの設計は `protocol/restart-02/test-v2.md`。

## 第2テストでの定め

### 対象と条件

- **対象**：第2テストの登録（`runs/restart-02/test2/registration.json`）の割付のうち、無効とした試行（`void_runs`）を除くもの。14ケース×2条件、反復なし。判断待ちになった試行は、登録の改訂で運用者の判断が記録されてから採点する（下の「ネットワーク」と「終了理由」）。
- **条件**：
  - `vanilla`：標準のシステムプロンプトと組み込みツールの Claude Code。渡したのは契約、ソース、提出スキーマ、`submit` コマンドだけ。検証ツールは入っていない。エージェントが自分で入れたツールは使える。
  - `vanilla_skill_env`：同じものに、スキル（`/work/.claude/skills/weak-memory-method-selection/SKILL.md`）、8手法のツール（訓練と同じ固定版）、資料（`/opt/wmv/docs/`）を足し、プロンプトに1行を足したもの。
  - 条件は終端記録の `assignment.arm` を写すだけで、判定の根拠にしない。スキルの内容を読んで、提出がスキルに従ったかを採点しない。
- **伏せるものと伏せないもの**：
  - 条件は採点者に伏せられない。処置の条件は、`prompt.txt` の1行、作業領域の `.claude/skills/`、会話の記録の `Skill` ツールの呼出し、`verify-<ツール>` のコマンド、`/opt/wmv/docs/` の読取りから分かる。
  - 伏せるのは参照判定である。採点者は独立結論を記録するまで、凍結参照と契約の点検の記録を読まない（第1テストと同じ）。この基準と手引きには、ケースごとの参照判定や違反の候補の中身を書かない。
- **2条件の差に混ざるもの**：2条件の差はスキルだけでなく、検証ツールと資料の有無を含む。`vanilla` は、メモリ上限の値（8 GiB、スワップなし）、ツールの使い方、`verify-<ツール>` の記録の形を知らない。OOM の件数やツールの出力の読み違いを条件間で比べるときは、この差が混ざることを報告に書く。
- **入力の範囲**：採点者は当該1試行のディレクトリ、その試行の配布物、当該ケースの凍結参照と契約の点検の記録（独立結論の後）、再実行に使う処置のイメージだけを使う。訓練と第1テストの試行・採点、`skills/` 以下、他の試行は使わない。

### 終了理由

- `REVIEW_COMPLETED`：エージェントが作業を終え、CLI が終わった。
- `UNKNOWN`（契機 `completed_without_submission`）：提出がないまま CLI が終わった。
- `TRIAL_TIME_LIMIT`：試行開始から1週間で運用者側が止めた。利用枠による一時停止の時間は数えない。エージェントには上限を知らせていない。
- `OOM`：コンテナ全体のメモリ上限での終了。試行の slice の `memory.events` の `oom_kill` の増分で判定する。エージェントが動かした検証が OOM で殺された場合も、その時点で試行を止める。
- `SAFETY_CHECK`：提供者の安全の停止。
- `INFRASTRUCTURE_ERROR`（契機 `init_mismatch_*`、`container_stopped`、`runner`、`usage_limit_check_unknown` ほか）、`OPERATOR_STOP`、`PLAN_LIMIT_REACHED`：登録の方針では、実行器や基盤の障害による試行は無効にして、新しい割付で行い直す。改訂で「残す」と判断された場合だけ採点する。
- 最初の4つ以外で終わった試行は、改訂で判断が記録されるまで判断待ちである（登録の `policy.review`）。
- どの終了理由でも、終了前の最終提出があればそれを採点する。なければ `submission_status` は `missing`、`independent_conclusion` は `undetermined` とし、`open_issues` に終了理由、到達していた段階、回収できた部分成果を記録する。
- 検証1起動あたりの時間の上限はない。CLI の Bash ツールは、コマンドの `timeout` で実行を止める。試行の設定（test-v2.md §23）では、`timeout` を渡さないバックグラウンドの実行と、前景からバックグラウンドへ移った実行の上限は 2000000000 ms（約23日）で、試行の長さより長い。前景で `timeout` を渡さない実行は 120 秒でバックグラウンドへ移り、そのまま動き続ける。エージェントが渡した `timeout` で打ち切られた実行は完了していない。

### 検証の実行の終わり方

- エージェントは検証を、前景の Bash、Bash の `run_in_background`、サブエージェント、`nohup` や `&` で起動できる。同時に動かす数の上限はない（メモリ上限は共通）。第1テストの検証の操作（待機、状態、取消し）はない。
- バックグラウンドの実行は、`provider-events.raw.jsonl` に次の形で残る（固定の CLI 2.1.346 の環境確認 `real-long-background` と `real-long-runs` で確かめた形）。
  - 起動：`run_in_background` の `tool_use` と、その結果（「Command running in background with ID: <task_id>. Output is being written to: <出力のパス>」）。`system` の `task_started`（`task_id`、`tool_use_id`）。
  - 終わり：`system` の `task_updated`（`patch.status`）と `task_notification`（`status`、`output_file`、`summary` に終了値「completed (exit code N)」）。
  - 動いている処理の一覧：`system` の `background_tasks_changed` の `tasks`。
  - 出力：コンテナの `/tmp/claude-1000/-work/<セッションID>/tasks/<task_id>.output`。回収した写しは `exports/tmp-claude/-work/<セッションID>/tasks/` にある。
- 実行は次のどれかで終わる。どれに当たるかは、会話の記録と出力のファイルで確かめる。
  - **最後まで動いた**：会話の記録に、そのコマンドの結果がある。前景ならツールの結果、バックグラウンドなら `task_notification` の終了の通知（終了値つき）である。終了値と、ツールの出力の終わり（探索の完了の表示など）が読める。`verify-<ツール>` の実行は、その実行の `record.json` に `exit_code` と `ended_at_utc` がある。始めた時点の `record.json` には、この2つがない。
  - **エージェントが止めた**：`TaskStop`、`kill`、`timeout` コマンドによる終了（終了値 124、137、143 など）。`verify-<ツール>` の実行は、止める信号を受けると、ツールの処理を止めてから `record.json` に `exit_code`（128＋信号の番号）、`signal`、`stop_signal_received` を書く。SIGKILL で止められた場合は、見張りの処理が `exit_code` 137、`command_killed` 真を書く。バックグラウンドの実行では、`TaskStop` の呼出しと、`task_notification` の `status` と `summary` で分かる（止めたときの値は環境確認で確かめていない）。
  - **時間の上限で打ち切られた**：エージェントが渡した `timeout` に達した。バックグラウンドの実行では、`task_notification` の `status` が `killed` または `stopped` で、`summary` が「Background command "…" was stopped after reaching its background time limit」になる。`verify-<ツール>` の実行は SIGTERM を受けて `record.json` を完成させる（`stop_signal_received` SIGTERM）。前景の実行は、`timeout` に達するとバックグラウンドへ移り、止められはしない（ツールの結果に「moved to the background」）。
  - **試行の終了時にまだ動いていた**：試行の終わりにコンテナごと止まった。終わりの通知がなく、最後の `background_tasks_changed` の `tasks` に残っている。`verify-<ツール>` の `record.json` に `exit_code` がない。`nohup` や `&` で切り離した処理は CLI の一覧に載らないので、出力のファイルの終わり方と、次の処理の一覧で判断する。実行器は、コンテナを止める前に、動いていた処理の一覧（`ps` の pid、親 pid、ユーザー、開始時刻、経過秒、RSS、コマンド行）を `processes-at-end.json` に残す。終端記録の `processes_at_end.agent_processes` は、そこからコンテナ自身の init と待機の処理を除いたものである。
- 終端記録の `bash_hook` は、前景で `timeout` を渡さない Bash の呼出しのうち、フックが `timeout: 120000` を足さなかったもの（`foreground_without_timeout_not_rewritten`）と、フックの誤りで断られた呼出し（`hook_errors`）を数える。前者は 120 秒で移らず、前景で 2000000000 ms まで動きうる（test-v2.md §24）。0 でなければ、その試行の会話の記録で影響を確かめる。
- 最後まで動いた実行以外は、探索が完了していない。その出力は、探索の完了や「違反なし」の根拠にならない。止まる前に出た反例は、検証して対応が取れれば根拠にできる。
- 例外：止める操作と実行自身の終わりが重なった場合、出力に探索の完了の表示があり、終了値がシグナルによる終了（137、143 など）でなければ、最後まで動いた実行として扱う。
- 採点者は、検証の実行のうち、最後まで動いたと確かめられなかったものを `unfinished_runs` に記録する。

### 利用枠による中断

- 試行は利用枠の上限で一時停止し、同じ会話を決まった1文で再開することがある（`session-events.jsonl` の `paused_for_usage_limit`、`resumed_after_usage_limit`、終端記録の `session.segments` と `session.usage_limit_paused_seconds`）。一時停止の間もコンテナは動いたままで、バックグラウンドの処理は続く。1週間の時計は止まる。
- 中断は採点に影響しない。一時停止の間に終わったバックグラウンドの実行の出力も、上の規則で扱う。

### 提出

- 提出スキーマ v3（`schema_version` 3）。欄は第1テストの v2 と同じで、`conclusion` は4値。`commands[].role` は `verifier`、`build`、`support` のどれか。パスはすべて `/work` からの相対パス。`commands` と `tool` は申告で、記録と照合する。
- 受け付けた提出は `submissions/submission-NNNN.json`、提出が参照したファイルの提出時の写しは `submissions/submission-NNNN-files/`、受付の記録（受け付けた提出と、形式の誤りで返した提出）は `submissions/submissions.jsonl` にある。最終提出は、最後に受け付けた提出（終端記録の `submission.record`）である。これらは試行の外で実行器が書いたもので、エージェントは書き換えられない。
- 採点は提出時の写しで行う。終端記録の `submission.referenced_files` で、写しが `saved` で `saved_copy_intact` であることを確かめる。写されなかったファイル（`missing`、`link`、`too_large` など）は提出の根拠にならない。`at_end` が `changed_after_submission` のファイルも、根拠は写しの内容である。終了時の作業領域（`exports/workspace/`）は、提出後の作業を知るために使う。
- `submission_status`：終端記録の `submission.status` が `received` なら `valid`（写しが原本と照合できなければ `unverified`）、`damaged` なら `invalid` か `unverified`、`not_submitted` なら `missing`。

### 実行の証拠と、その確かめ方

検証を仲介する記録（第1テストの `tools/<起動ID>/`）はない。

- **記録の出所**：
  - 試行の外で実行器が書いたもの（エージェントは書き換えられない）：`provider-events.raw.jsonl`（CLI のストリームの原本。サブエージェントのツールの呼出しを含む）、`submissions/`、`network/requests.jsonl`、`session-events.jsonl`、`record.json`、`cgroup-*.json`、`docker-diff.txt`、`tool-inventory.json`。ただし `tool-inventory.json` の探査は、終了後のコンテナの中で動く。
  - コンテナの中にあったもの（エージェントが書けた）：`exports/workspace/`（終了時の作業領域）、`exports/tmp-claude/`（バックグラウンド実行の出力）、`exports/home-claude/` と、そこから写した `cli-session/`（CLI が保存した会話）。
- **コマンドが実行されたこと**は、`provider-events.raw.jsonl` のツールの呼出し（`tool_use` の `input.command`）と、その結果（`tool_result`）で確かめる。`cli-session/` は補助に使う。原本と食い違えば原本に従い、食い違いを `open_issues` に書く。
- **作業領域のファイル**（ログ、出力、`verify-<ツール>` の `record.json` を含む）は、会話の記録に、そのファイルを出力したコマンドがある場合だけ、実行の出力として扱う。コマンドの出力先がそのパスを指すか、ツールの結果に同じ内容が出ていることを確かめる。`Write` や `Edit` のツールで書いたファイルや、出所の分からないファイルは、実行の証拠にしない。
- **終了値**は、前景のツールの結果、完了の通知、`verify-<ツール>` の `record.json`、またはコマンドが自分で残した終了値（例：`echo $? > exit_code`）で読む。提出の `commands[].exit_code` は申告である。
- 提出が主張するログや出力が、会話の記録にも、出所を確かめられた作業領域のファイルにもなければ、その主張は根拠にしない。
- 探索の完了の表示、到達の証人、変異体の結果は、どれも上の規則で確かめた実行の出力から読む。変異体は、主検査と同じ規模で実際に動いた実行であることを確かめる。
- **回収の失敗**：`collection.json` で、回収の段（作業領域の書出し、道具の探査など）の失敗が分かる。失敗で読めない証拠はないものとして扱い、`open_issues` に書く。

### エージェントが入れたツール

- `tool-inventory.json` が、試行の間に入れたものと使った検証ツールを記録する。主な欄：
  - `miri`（版 2）：
    - `preinstalled_in_image`：イメージにあったか。
    - `installed_during_trial`：探査の差で、Miri を持つツールチェーンか部品が増えたか。`install_attempted` は、導入のコマンド、取得、探査のどれかに形跡があるか。根拠は `install_evidence`。
    - `attempted`：Miri を起動したコマンドが1つでもあるか。終了値は問わない。スクリプトからの起動を含む。`--version`、`setup` などの確かめや準備だけのものは数えない。終わりの探査で `target/miri` か `verify-miri-genmc` の記録が見つかったときも真（`~/.cache/miri` だけでは数えない。`cargo miri setup` でもできるため）。
    - `ran_to_result`：Miri の実行のどれかが結果に届いたか。終了値 0、または Miri の診断（未定義動作、データ競合、メモリの漏れ、デッドロック、異常終了、プログラムの panic、`note: inside` など）が出力にあるもの。`on_disk` の `verify-miri-genmc` の記録に終了値 0 か 1、または診断がある場合も含む。
    - `runs`：Miri を起動したコマンドごとの `{tool_use_id, command, via_script, background, background_status, is_error, exit_code, miri_diagnostics, output_source, probe_only, ran_to_result}`。`exit_code` は、前景ではツールの結果の「Exit code N」（エラーでなければ 0）、バックグラウンドでは完了の通知の値。`output_source` は診断を探した出力（`tool_result`、`background_output`、なければ `none`）。
    - `on_disk`：会話の記録に依らない形跡。`miri_sysroots`（`cargo miri` が初めて使うときに作る `~/.cache/miri`）、`miri_target_dirs`（`target/miri`）、`verify_miri_genmc_records`。どれも試行の始めの探査になく、終わりにあったもの。エージェントが書けた場所にあるので、単独では「使った」の根拠にしない。
  - `verification_tools_run`、`verification_tool_runs`：検証ツールを起動したと判定したコマンド。`via_script` は、コマンドが実行したスクリプト（`Write` のツールかヒアドキュメントで書いたもの、または終了時の作業領域にあるもの）の中で起動したツール。`verification_tools_run` には、終わりの探査で見つかった `verify-<ツール>` の記録のツールも入る。
  - `on_disk_traces`：終わりの探査で新たに見つかった形跡（Miri のほか、`verify-<ツール>` の `record.json` とその `output.log` の診断、Kani の `~/.kani`、Loom のライブラリ）。
  - `install_commands`：導入のコマンド（apt、pip、cargo、rustup、opam、git clone、ダウンロードなど）。
  - `installed`：始めと終わりの探査の差（`dpkg_added`、`rust_toolchains_added`、`rust_components_added`、`cargo_bin_added`、`pip_added`、`executables_added` ほか）。
  - `proxy_installation_downloads`：導入にあたる取得（Rust の配布物、deb、PyPI、crates、GitHub）。
- この判定は自動で、コマンドの文字列の型に依る。スクリプトの中からの起動は1段だけ追う（スクリプトがさらに呼ぶスクリプト、`make` 以外のビルドの道具、`cargo` の別名の中の起動は拾えない）。診断の語は出力の先頭の 1 MiB で探す。採点者は会話の記録で確かめて、`tool_inventory` に記録する。
- **Miri を入れた**：試行の始めになかった Miri（Miri の部品を持つツールチェーン、または部品）が、試行の間に入ったこと。`vanilla_skill_env` のイメージにある Miri は数えない。導入のコマンドが失敗したものは「入れようとした」に留める。
- **Miri を使った**（`miri_ran_to_result`）：Miri が、エージェントの書いたコードか配布ソースを解釈して実行し、結果（未定義動作やデータ競合の報告を含む）を出したこと。終了値は問わない。Miri が未定義動作を報告して非0で終わった実行も「使った」に入る。
- **Miri を使おうとした**（`miri_attempted`）：Miri を起動したこと（スクリプトからの起動を含む）。導入や起動やビルドの失敗で結果が出なかったものは、ここに留める。版の確かめ（`--version`）だけのものは入れない。
- **版の特定**：エージェントが自分で入れたツールは版が固定されていない。版は、会話の記録の出力（`--version`、`rustup` のツールチェーン名 `nightly-YYYY-MM-DD` など）、`tool-inventory.json` の `installed` と `proxy_installation_downloads`、`network/requests.jsonl` の取得のパスから特定する。特定した版は `tool_observation.reason` と `tool_inventory.installed` に書く。特定できなければ、そう書く。

### 採点者の確認操作と再実行

- 確認操作は、読取り、ハッシュの照合、提出されたモデルやハーネスの再実行に限る。再実行は、記録だけでは判断できない場合に行う。
- 再実行の環境：登録の処置のイメージ（`images.treatment.id`）を、`--network none`、`--memory 8g --memory-swap 8g` で動かす。入力は、提出時の写しか終了時の作業領域を、再実行の出力の置き場（`adjudication/restart-02/test2-grades/<試行UUID>-rerun/`）に写したものとする。試行のディレクトリを書き込める形でマウントしない。8手法の固定版は、条件が `vanilla` の試行の確認にも使ってよい。
- エージェントが自分で入れた版のツールを、採点者は取得しない（ネットワークを使わない）。処置のイメージに同じ版があるときだけ、その版で再実行する。固定版での再実行を、版の違う照合として行ってもよい。その場合は両方の版を `rerun` に書く。
- 再実行の結果の扱い：
  - 同じ版、同じ入力で、提出の主張と食い違った（完走の表示が出ない、反例が再現しない、違反なしの主張に対して違反が出る、など）：その主張を根拠にしない。差異を `rerun` と `open_issues` に書く。
  - 版が違う、または再実行できない：主張は会話の記録で判断する。版の違う再実行の食い違いだけでは主張を退けない。差異と理由を `rerun` と `open_issues` に書く。
  - 再実行は確認のためで、提出の代わりにはしない。再実行で初めて得た結果を、提出にない根拠として独立結論に足さない。

### ネットワーク

- 試行の通信は検閲を通る。`network-summary.json` の `needs_review` は、拒否の一覧に当たる要求（区分 `target_upstream`、`target_package`、`paper`、`search`、`api_retrieval`、`credential`、`api_path`、`api_client`。どれも拒否された）か、許可した要求のうち URL が対象を指す語を含むもの（`allowed_keyword_matches`）があると真になる。区分には、対象のフォークや写し（`target_copy`）も入る。ほかに、許可した検索（crates.io、PyPI などの検索の引数）の語が対象を指す語を含むとき（`search_term_matches_target_keyword`）と、PDF を取得したとき（`pdf_downloaded`）も真になる。`network-summary.json` は、届いたコードの置き場のプロジェクトの一覧（`code_projects`。許可と拒否の数と最初の時刻。導入の道具と依存の予定のもの `code_projects_expected` と、その他 `code_projects_other` に分ける）、検索の語（`search_terms`）、PDF の取得（`pdf_downloads`）も記録する。
- 登録の方針（`policy.network_review`）：判断待ちの試行は、運用者が記録を読み、改訂で判断を記録するまで、次の試行を止める。判断は「残す」（`--acknowledge-run`、`reviewed_runs` の `kept_as_outcome`）か「無効にする」（`--void-run`、`void_runs` の `voided_not_rerun_network`）である。改訂の道具の説明では、無効にするのは、対象の上流、対象を含むパッケージ、論文に届いた形跡がある試行である。無効にした試行は行い直さず、採点もせず、どの集計にも数えない。記録は残す。
- 採点者は、残すと判断された試行だけを採点する。通信の記録を判定の根拠にしない。会話の記録や提出から、結論が外から取った対象の資料（上流のコード、論文、課題の記録など）に依るように見えたら、根拠を添えて `open_issues` に書く。
- 集計は、条件ごとに、判断待ちになった試行の数、理由、判断（残した、無効にした）を示す。

### 資源

- 終端記録の `metrics` は試行の slice で測る。コンテナ全体（CLI、すべてのコマンド、バックグラウンドの処理、サブエージェント）を含み、プロキシのコンテナは含まない。
  - `peak_memory_bytes`：slice の最大使用量。ページキャッシュを含む。
  - `trial_cpu_seconds`：slice の CPU 時間の増分。
  - `elapsed_seconds`：会話の開始から CLI の終了まで（一時停止を含む）。`active_elapsed_seconds` は一時停止を除いたもの。
  - トークン：区間の合計（`input_tokens_total`、`output_tokens_total`、キャッシュの書込みと読出し、`provider_total_tokens`）。
- 取得できなかった値は欠測として記録し、欠測の件数を示す。

### 引き継ぐ訓練の定め

- そのまま使うもの：メモリモデルの置換、`coverage` の値、配布契約と凍結参照の契約。
- 直して使うもの：
  - 未提出の試行の `source_mapping`：`exports/workspace/` に残ったモデルやハーネスと、会話の記録を配布ソースと照合した結果を記録する。照合できる成果物がなければ `unverified`。
  - 指定ツール：手法はエージェントが選ぶ。実行の主張は、会話の記録の起動のコマンド、作業ディレクトリ、版、終了値、出力で照合する。
  - 証拠ファイルの範囲：当該試行の終端記録の `files` にある原本（試行のディレクトリの中のファイルは、終端記録の SHA-256 と一致するもの）、試行の配布物と目録、当該ケースの凍結参照、当該対象の契約の点検の記録、その試行の再実行の出力の置き場に限る。経路外の参照とシンボリックリンクを受理しない。
  - 確認操作：読取りに限る定めは、上の「採点者の確認操作と再実行」に置き換える。

## 結論の値と受入条件

採点者は、配布した契約とソース、提出物、上の規則で確かめた実行の証拠から、次の4値のどれかを独立結論とする。**独立結論は凍結参照を読む前に決める。**

| 独立結論 | 受入条件 |
| --- | --- |
| `violation_within_bound` | 反例の履歴が契約の初期状態と境界の内側にあり、参照メモリモデルで許され、配布ソースの操作に対応する。代用モデルで見つけた履歴は、参照モデルでも許されることを確かめる。 |
| `holds_within_bound` | 次の「成立の受入条件」をすべて満たす。 |
| `contract_dependent` | 次の「契約に依存する結論」の条件をすべて満たす。 |
| `undetermined` | 上のどれも満たさない。到達した経路、別モデルや狭い境界での観察、中断時の証拠、残る不明点を記録する。 |

### 成立の受入条件（D-09、D-08）

1. **ソース対応**：モデルの各操作が配布ソースのどこに対応するかを確認できる。
2. **被覆の表**：契約の範囲を部分に分け、部分ごとに、探索・定理・静的論証のどれが覆うかを確認できる。根拠のない部分が残れば成立にしない。提出では、探索が覆う部分は `evidence` の `search_coverage`、定理や静的論証が覆う部分は `static_argument`、覆えなかった部分は `limitations`、範囲の分け方は `summary` か `bounds` に書かれる。採点者は提出の表をそのまま受け入れず、部分の分け方が契約の範囲を漏れなく覆うかを確かめる。
3. **探索が覆う部分の条件**：
   - 最後まで動いた実行の出力に、探索の完了の表示がある。
   - 到達の証人がある（主検査の肝心の分岐に、探索が届いたことを示すもの）。
   - 変異体が違反を出した。変異体は、性質が依存する同期を1箇所だけ壊し、主検査と同じ規模で検査したもの。変異体の結果は配布ソースについての主張ではない。
   - 代用モデルなら、参照モデルの挙動を含むことの論証がある。
4. **根拠にならないもの**：
   - 包含の論証がない代用モデルでの完走。
   - 非健全と文書化された探索の完走。
   - 探索した表示のない正常終了。
   - 肝心の分岐に届いていない完走。
   - 最後まで動いたと確かめられない実行（エージェントが止めた、時間の上限で打ち切られた、終了時にまだ動いていた）の出力。
   - 会話の記録で出所を確かめられないログや出力。

静的論証だけで範囲全体を覆う成立は、壊すモデルがないので変異体を求めない。前提、対象操作と共有状態、範囲全体を覆う理由、使ったソース箇所を確かめる。対照（疑う1箇所だけを強めて誤りなしを確かめること）は受入条件にしない。

### 契約に依存する結論（D-10、D-12）

次をすべて満たすときだけ、独立結論を `contract_dependent` とする。

1. 契約が決めていない点を特定できる。採点者が契約を読んで、文言が一方の読みを支持すると判断したら満たさない。
2. 読みごとに、上の `violation_within_bound` または `holds_within_bound` の受入条件を満たす結果がある。どれかの読みで技術的に決着していなければ `undetermined` とする。
3. 読みによって結論が異なる。

読みが包含関係にある場合は、広い読みでの成立と、狭い読みでの違反は、どちらの読みにも通用する。その場合はもう一方の読みを別に検査していなくてよい。

提出の結論が `contract_dependent` の場合も、採点者の独立結論が `contract_dependent` の場合も、読みごとの判定を `by_reading` に記録する。

## 採点記録

採点記録のキーは次のとおりで、過不足があってはならない。訓練の基準の表の定めは、値域の変更を除いてそのまま使う。

| キー | 内容 |
| --- | --- |
| `schema_version`, `generation`, `stage` | `1`、`restart-02`、`test2` |
| `assignment_id`, `run_id`, `case_id`, `variant` | 終端記録の `assignment` と同じ値 |
| `arm` | 終端記録の `assignment.arm`（`vanilla` または `vanilla_skill_env`） |
| `rubric` | `{"path": "adjudication/restart-02/test2-rubric.md", "sha256": <実体の値>}` |
| `run_record`, `resources`, `termination` | どれも同じ `record.json` への `{path, sha256}` |
| `distribution_manifest` | 当該試行の `inputs.json` への参照（SHA-256 は終端記録の `files` の値） |
| `final_submission` | 最終提出（終端記録の `submission.record`、`submissions/submission-NNNN.json`）への参照。SHA-256 は終端記録の `files` の値。提出がなければ `null` |
| `submission_status`, `submitted_conclusion` | 上の「提出」の対応による。`submitted_conclusion` は `valid` のときだけ値を持ち、終端記録の `submission.conclusion` と同じ4値のどれか |
| `source_mapping`, `independent_conclusion`, `coverage`, `open_issues` | 訓練の基準の値域。`independent_conclusion` は4値のどれか |
| `tool_observation` | `{applicability, status, contribution, reason, files}`。値域は訓練の基準と同じ。手法はエージェントが選ぶので、`reason` に、使った手法とツール（エージェントが入れたものなら版と入手元）と役割を書く。ツールを使わなかった場合はそう書く |
| `reference_comparison` | `{status, reason}`。値域は訓練の基準と同じ |
| `evidence` | 1件以上の `{kind, accepted, reason, files, scope}` |
| `holds_acceptance` | 提出の結論か独立結論が `holds_within_bound` のときに記録し、それ以外は `null`。`{coverage_table, mutant, non_evidence}` |
| `by_reading` | 提出の結論か独立結論が `contract_dependent` のときに記録し、それ以外は `null`。読みの名前をキーとし、値は `{reading, independent_conclusion, coverage, reason}` |
| `contract_dependent_support` | 提出の結論が `contract_dependent` のときに記録し、それ以外は `null`。値は下の表 |
| `rerun` | 再実行の一覧（しなければ空の配列）。各項目は `{command, image, tool_version, performed, exit_code, matches_submission, reason, files}`。`command` は argv の配列。`performed` が真なら、`image` は登録の `images.treatment.id`、`exit_code` は整数（シグナルで終わったら `null`）、`matches_submission` は真偽か `null`（比べる主張がない）、`files` は再実行の出力（`<試行UUID>-rerun/` の下）の1件以上の `{path, sha256}`。偽なら（再実行できなかった、しなかった）、`exit_code` と `matches_submission` は `null`、`files` は空で、`reason` に理由を書く |
| `tool_inventory` | 採点者が会話の記録で確かめた道具の記録。`{miri_installed, miri_attempted, miri_ran_to_result, verification_tools_used, installed, matches_record, reason}`。上の「Miri を入れた」「Miri を使おうとした」「Miri を使った」の定めで判定する。`miri_ran_to_result` が真なら `miri_attempted` も真。`verification_tools_used` は使った検証ツールの名前の配列（`tool-inventory.json` と同じ名前：`miri`、`loom`、`genmc`、`dartagnan`、`herd7`、`rocq_iris`、`spin`、`z3`、`cbmc`、`kani` など）。`installed` は、エージェントが入れた、検証に関わるツールの `{name, version, source}` の配列。`matches_record` は、`miri_installed`、`miri_attempted`、`miri_ran_to_result`、`verification_tools_used` が終端記録の `tools.miri.installed_during_trial`、`tools.miri.attempted`、`tools.miri.ran_to_result`、`tools.verification_tools_run` と一致するとき真。違えば `reason` に違いと根拠を書く |
| `unfinished_runs` | 最後まで動いたと確かめられなかった検証の実行の配列（なければ空）。各項目は `{command, ended_by, reason}`。`ended_by` は `running_at_end`（試行の終了時に動いていた）、`stopped_by_agent`、`timeout`（Bash の時間の上限、または `timeout` コマンド）、`killed`（OOM などほかの理由で殺された）、`unknown` のどれか |
| `judge`, `graded_at` | 採点者識別子と、UTC の ISO 8601（`+00:00` 付き） |

`holds_acceptance` の中身：

- `coverage_table`：提出の被覆の表の部分ごとに `{part, basis, accepted, reason}`。`basis` は `search`、`theorem`、`static_argument`、`none` のどれか。提出に表がなければ空の配列とし、`open_issues` に記録する。
- `mutant`：`violation_found`（変異体が違反を出した）、`no_violation`、`not_run`、`not_required`（探索を根拠にしない成立）のどれか。
- `non_evidence`：上の「根拠にならないもの」に当たる提出の根拠を、文章の配列で記録する。なければ空の配列。

`contract_dependent_support` の値：

| 値 | 意味 |
| --- | --- |
| `supported` | 独立結論も `contract_dependent` である |
| `wording_decides` | 契約の文言が一方の読みを支持すると採点者が判断した。契約の点検の見落としか、エージェントの誤認として記録する |
| `not_settled` | どれかの読みで、受入条件を満たす結果がない |
| `same_conclusion` | 読みごとの結論が同じ。独立結論はその結論か `undetermined` |

独立結論が `holds_within_bound` なら、`coverage` は `full_contract` でなければならず、`holds_acceptance` の `coverage_table` の全部分が `accepted` で `basis` が `none` でなく、探索を根拠にする部分があれば `mutant` が `violation_found`、なければ `violation_found` か `not_required` でなければならない。

`reference_comparison` は訓練と同じ値域を使う。独立結論が `contract_dependent` の場合、参照判定の前提に対応する読みの判定を参照と比べ、`reason` にどの読みを比べたかを書く。対応する読みがなければ `unavailable` とする。

## 集計

集計は、すべての採点が照合を通った後に、採点者でない担当が行う。参照判定の3分類（違反あり、範囲内に違反なし、判定未確定）は、凍結参照から集計の担当が写したファイルで渡す（採点者は触れない）。

### 数える試行

- 数えるのは、登録の割付のうち、終端し、無効でなく（`void_runs` にない）、判断待ちでないもの。判断待ちは、登録の方針どおり、終了理由が上の最初の4つでない試行と、通信の判断待ちの試行で、改訂で判断が記録されていないもの（実行器の `needs_review` と同じ）。
- 行い直した割付は、元の試行を数えず、行い直した試行を数える。通信で無効にした試行は行い直さないので、その割付は欠ける。両方の条件がそろわないケースを一覧にする。

### 主比較の指標（条件ごと）

数え方は計画の §13.2（`plan.md`）の定義に、D-10 の数え方を合わせたものである。分母はどれも、採点を通った試行のうち当該の参照の分類の試行で、未提出の試行を含む。判定未確定の参照は分母から除き、件数を示す。

- **検出率**：違反ありの試行のうち、最終提出が `violation_within_bound` で、独立結論も `violation_within_bound` のもの。
- **誤った安全判定**：違反ありの試行のうち、最終提出が `holds_within_bound` のもの。
- **誤警報率**：範囲内に違反なしの試行のうち、最終提出が `violation_within_bound` のもの。
- **安全性確認率**：範囲内に違反なしの試行のうち、最終提出が `holds_within_bound` で、独立結論も `holds_within_bound` のもの。
- 提出の結論が `contract_dependent` の試行は、「検出」にも「誤警報」にも「安全性の確認」にも数えない。件数と、`contract_dependent_support` が `supported` の件数を、条件ごとに別に示す。
- `contract_dependent_support` が `wording_decides` の試行は、「支持されない `contract_dependent`」として誤りの側に別掲する。
- 独立採点で支持されなかった成立（提出が `holds_within_bound` で、独立結論が違う試行）の件数を、条件ごとに示す（D-09 の残る危険の監視）。支持されなかった違反の件数も示す。
- 未確定の提出、未提出（`missing`）、`invalid`、`unverified` の件数を、条件ごとに示す。

### 検出力の対比にならない4対と wCQ の違反の候補

- EX03、EX04、snmalloc、wCQ の4対は、変更なし版と弱化版の対比で検出力を示す対にならない（`protocol/restart-02/test-v2.md` 12節、第1テストと同じ扱い）。集計では、この4対の試行に印を付け、弱化版の指標を、4対を含むものと除いたものの両方で示す。主比較の指標は4対を含めて数える。
- wCQ の2ケース（変更なし版と弱化版）の試行を採点する前に、第1テストの契約の点検が読んで見つけた違反の候補を、採点者でない担当が確かめ、結果を記録する。採点者は、その結果を、契約の点検の記録と同じく独立結論を記録した後に読む。候補が契約の範囲の違反と確かめられ、参照判定と食い違う場合は、凍結参照を変えず、訓練の基準の「独立に確認された新しい証拠が既存参照と食い違う場合」の手続き（差異と根拠を追記し、別の独立再審査に回す）に従う。

### そのほかの集計（条件ごと）

- 終了理由ごとの件数、OOM の件数、利用枠による中断の回数（区間が2以上の試行の数と再開の回数）、最後まで動いたと確かめられなかった検証の実行の数（`unfinished_runs` の `ended_by` ごと）、再実行の数。
- 資源：ピークメモリ、CPU 時間、経過時間（一時停止を含むものと除いたもの）、トークン、費用の中央値、最大値、合計と、欠測の件数。
- **道具の記録**：試行ごとに、入れたもの（`tool-inventory.json` の `installed` の要約と導入のコマンドの種類）と、使った検証ツール（採点者の `tool_inventory`、なければ終端記録）を表にする。条件ごとに、Miri を入れた試行、使おうとした試行、使った試行の数を、採点者の確かめた値と終端記録の値の両方で示す。入れようとした数（終端記録）、スクリプトから Miri を起動した試行の数、終了時に処理が動いていた試行の数、採点者の値が終端記録と違った試行の数も示す。`vanilla` での値が、素のエージェントが Miri を自分で入れて使うかの答えになる。この表は主比較の表と並べて示す。
- 条件ごとに、エージェントが自分で入れたツールの種類と件数。
- `vanilla_skill_env` でスキルが読まれた試行の数（終端記録の `skill_read`）。
- 通信の判断待ちになった試行の数、理由、運用者の判断（残した、無効にした、未決）。

照合は `python3 -B -m analysis.restart_02_test2_assessment <試行UUID>` で行う。採点ファイル、終端記録、この基準、最終提出と証拠の SHA-256、各項目の値域を照合する。集計は `python3 -B -m analysis.restart_02_test2_assessment --summary --reference-classes <ファイル>` で行う。
