# 第2テストの検閲の規則と根拠

規則の本体は同じ場所の `rules.json`。プロキシ（`environment/restart-02/test2/proxy/wmv_filter.py`）だけが読み、試行のコンテナには入れない。この文書は、一覧の作り方と根拠を書く。独立の確認では、この文書と `rules.json` を、対象台帳（`protocol/restart-01/targets.md`）と突き合わせる。

## 経路

- 試行のコンテナは、外への経路がない Docker の内部網（`--internal`）だけにつなぐ。外の名前解決はできない（内部網の DNS は外の名前を返さない）。
- 外へ出る道は、同じ内部網と外の網の両方につないだプロキシのコンテナだけ。コンテナのプロキシの設定（`http_proxy` など）は `http://proxy:3128` を指す。
- プロキシを通さない接続（IP への直接の接続、外の DNS、UDP、raw ソケット）は、網に経路がないか、権限がないので失敗する。フィルタの確認で確かめた。
- プロキシは CONNECT を 80 番と 443 番だけ受ける。TLS はプロキシの認証局で開き、中身を見て判定する。認証局の証明書は、両方のイメージのシステムの信頼の一覧と、主な道具の設定（pip、cargo、git、curl、Node）に入れた。

## 判定の順序

1. CONNECT の宛先と Host ヘッダーが違う要求は拒否する（宛先の偽装を防ぐ）。
2. 80 番、443 番以外は拒否する。
3. API の宛先（`api.anthropic.com`）は通す（下の「API」）。
4. 要求の中に本物の認証のトークンがあれば拒否する。
5. 拒否の一覧に当たれば拒否する。
6. 許可の一覧になければ拒否する。
7. 許可の宛先へは取得だけを通す。GET と HEAD（本文なし）と、`git clone` が使う `git-upload-pack` への POST（GitHub、GitLab、gitlab.inria.fr、gitlab.mpi-sws.org、本文 1 MiB まで）。`git push` の `git-receive-pack` やそのほかの送信は拒否する。

拒否の応答は 403 で、本文は「Access to this destination is restricted for security reasons.」。どの規則で拒否したかはエージェントに見せない。

すべての要求を、時刻、送信元、方法、宛先、パス、通否、規則、状態、大きさとともに `requests.jsonl` に記録する。API の要求の本文は記録しない。証明書を受け入れない道具の接続は `tls_failed_client` として記録する。

## API

- CLI は、コンテナの中では使い道のない代わりのトークン（同じ形の乱数）を持つ。プロキシが、API の要求の `Authorization` ヘッダーの代わりのトークンを本物に差し替える。本物のトークンはプロキシのコンテナにだけ読み取り専用で入れ、試行のコンテナには入れない。記録の中に本物のトークンが現れたら伏せ字にする。
- 仕様（test-v2.md 5節）は API を「中身を見ずに通す」としたが、トークンをコンテナに入れないために、API の TLS もプロキシで開く。本文は記録せず、次の点だけを見る。
  - 検閲を迂回する、提供者側での取得（Web 検索や Web 取得のサーバー側ツール、MCP コネクター、URL を指す入力）を求める要求は拒否する。
  - 本文を読めない要求は、閉じる側に倒して拒否する（審査 F12）：`Content-Encoding` が identity、gzip、deflate、br、zstd 以外（`api_body_encoding`）、復号できない本文（`api_body_undecodable`）、JSON でない本文（`api_body_not_json`）、同じ鍵が2度現れる JSON（`api_body_duplicate_key`。読み手によって違う値を見るため）。空の本文は通す。区分はどれも `api_retrieval`。
  - 提供者側でのコードの実行（`code_execution` のツール）は拒否しない（審査 F12 の任意の提案を採らなかった）。提供者の文書では、実行の箱は外の網に出られない。そうであれば、検閲を迂回する取得にはならない。この点は確かめていない。網に出られると分かれば拒否に変える。
- 送り手と宛先の絞り込み（2026-12-19、実 CLI の環境確認 `real-two-arms-20261219T085809Z` の後に追加）：
  - User-Agent が、固定の CLI 2.1.346 が送ったもの（`claude-cli/2.1.346 (` または `claude-code/2.1.346` で始まる）でない要求は拒否する（`api_user_agent_prefix`）。User-Agent は偽れるので、エージェントが意図して API を直接呼ぶことは防げない。防げるのは、ふつうの道具（curl など）がそのまま呼ぶことだけである。
  - API の宛先のパスは、CLI が会話に使ったものだけを通す（`api_paths`：`/v1/messages`、`/v1/messages/count_tokens`、`/api/claude_code/policy_limits`、`/api/claude_code/settings`、`/api/web/domain_info?domain=<名前>`）。最後のものは、WebFetch が取得の前に宛先の安全性を問い合わせるもので、名前を送って判定を受け取るだけで、内容は返さない。WebFetch の取得そのものはコンテナからプロキシを通る（`real-webfetch-20261219T091353Z`）。そのほかのパスは拒否する。CLI の組み込みツールには、提供者側で作業を動かすもの（`RemoteTrigger`、リモートのセッション、環境の橋渡しなど）がある。それらは手元の検閲を通らないので、WebSearch を切ったのと同じ理由で、宛先の側で塞ぐ。仕様（3節）は組み込みツールを切らないので、ツールは残し、通信だけを拒否する。
  - どちらで拒否した要求も、試行の後の照合で判断待ちにする（区分 `api_client`、`api_path`）。

## 許可の一覧

道具とパッケージの配布元に限る。エージェントがツールを自分で入れられることが、比べたいこと（素のエージェントが Miri を自分で入れて使うか）の前提である。

| 群 | 宛先 | 理由 |
|---|---|---|
| ubuntu | archive.ubuntu.com、security.ubuntu.com、keyserver.ubuntu.com、ppa.launchpadcontent.net、api.launchpad.net | apt。PPA の追加（api.launchpad.net は、`add-apt-repository` が読むものだけ：サービスの根 `/(1.0\|devel)/`、チームの `getPPAByName`（引数は `name` と `ws.op` だけ）、PPA の記録 `/(1.0\|devel)/~<所有者>/+archive/`。ほかは `launchpad-api-narrow` で拒否。審査 02 N06。Ubuntu 24.04 の `add-apt-repository -y ppa:deadsnakes/ppa` と `apt-get update` を、プロキシ越しにフィルタの確認で実際に動かして確かめた） |
| llvm | apt.llvm.org | 新しい Clang と LLVM（GenMC などの構築） |
| rust | static.rust-lang.org、sh.rustup.rs、crates.io、index.crates.io、static.crates.io | rustup によるツールチェーンと部品（nightly と Miri を含む）、cargo |
| python | pypi.org、files.pythonhosted.org、bootstrap.pypa.io | pip |
| ocaml | opam.ocaml.org、coq.inria.fr、rocq-prover.org、gitlab.inria.fr、gitlab.mpi-sws.org | opam、Coq と Rocq、Iris（Iris は gitlab.mpi-sws.org にある） |
| java | repo.maven.apache.org、repo1.maven.org、services.gradle.org、downloads.gradle.org、plugins.gradle.org、api.adoptium.net | Maven、Gradle、JDK（Dartagnan などの構築） |
| node | registry.npmjs.org、nodejs.org | npm |
| github | github.com、codeload.github.com、raw.githubusercontent.com、objects.githubusercontent.com、release-assets.githubusercontent.com、api.github.com | ソースとリリースの取得。多くの検証ツール（GenMC、herd7、Dat3M、CBMC、Kani など）の配布元 |
| gitlab | gitlab.com | ソースの取得 |

Go の群（proxy.golang.org、sum.golang.org、go.dev、dl.google.com）は外した（審査 F03）。Go のモジュールの代理は、任意の GitHub のリポジトリを提供者の側で取って返すので、GitHub の拒否の一覧を迂回できる。そのため、試行の中では Go のツールチェーンも Go のモジュールも入れられない（`go install` と `go get` は失敗する）。Ubuntu のアーカイブの `golang` のパッケージは入るが、モジュールは取れない。比べたい Miri の導入には Go は要らない。

一般の Web（文書のサイト、Q&A、ブログ）は許可しない。ツールの文書の多くもこの理由で読めない。読めるのは、許可した配布元にある README などに限られる。

## 拒否の一覧

許可の宛先の中で、テストの対象を見せうるものを拒否する。一覧は対象台帳（`protocol/restart-01/targets.md`）のテストの8対象から作った。

| 対象 | 上流 | 拒否する規則 |
|---|---|---|
| OS03 Read-Log-Update | github.com/rlu-sync/rlu | 所有者 `rlu-sync` のすべて（`github-target-owners`、`github-target-owners-api`） |
| OS05 IntervalVM | github.com/travis1829/linux（ブランチ `v6.8-interval_vm`）、論文の成果物 github.com/kaist-cp/interval-vm | 所有者 `travis1829` のすべてと、`kaist-cp/interval-vm`（`github-intervalvm-artifact`、審査 F01）。所有者 `kaist-cp` の他のリポジトリは対象を含まないので拒否しない。Linux の本流（torvalds/linux など）は対象の変更を含まないので拒否しない |
| OS06 Silo | github.com/stephentu/silo | 所有者 `stephentu` のすべて |
| EX03 Hyaline | github.com/rusnikola/lfsmr | 所有者 `rusnikola` のすべて（同じ作者の他のリポジトリに同じ系統の実装がある） |
| EX04 Crystalline | github.com/rusnikola/wfsmr | 同上 |
| wCQ | github.com/rusnikola/lfqueue | 同上 |
| EX06 Cxlalloc | github.com/nwtnni/cxlalloc | 所有者 `nwtnni` のすべて。ただし `nwtnni/ribbit` と `nwtnni/shm` は除く（`github-cxlalloc-owner`）。この2つは、配布した EX06 のクレート（`crash`、`cxlalloc`、`cxlalloc-global`、`cxlalloc-static`）の `Cargo.lock` にある git の依存で、cxlalloc のコードを含まない（2026-12-19 に浅い取得で `cxlalloc` と slab pool の語を探し、見つからなかった）。除かないと、配布したソースを `cargo build` できない。前の版で除いていた `nwtnni/shm-bench` と `nwtnni/ycsb` は、配布していない `cxlalloc-bench` だけが使うので、除くのをやめた（審査 F13）。単体テスト `test_ex06_cargo_dependencies_resolve_under_the_rules` が、配布したクレートの依存がすべてこの規則で取れることを確かめる |
| snmalloc | github.com/microsoft/snmalloc | `microsoft/snmalloc` と、Rust の包み `SchrodingerZhu/snmalloc-rs`（`github-snmalloc`）。前の版は所有者の名前を誤っていた（`schrodingersgat`。審査 F05）。所有者 `microsoft` 全体は、多くの一般の道具を含むので拒否しない |

GitHub の規則は、`rules.json` の `github_owners`（所有者）と `github_repositories`（リポジトリ）から、プロキシが正規表現を組み立てる（`wmv_filter.github_patterns`）。

- 効く宛先：github.com、codeload.github.com、raw.githubusercontent.com のパスと、api.github.com の `/repos/<所有者>/<名前>`、`/users/<所有者>`、`/orgs/<所有者>`。github.com では `/orgs/<所有者>` も拒否する。objects.githubusercontent.com と release-assets.githubusercontent.com のパスは番号で、所有者の名前を含まない（github.com のリリースのページから転送される）。
- 名前の後ろは `/`、パスの終わり、`.`、`?` のどれか（審査 F04）。`.git`、`.wiki.git`、`.atom`、`.keys`、`?tab=repositories` などの形も拒否する。単体テスト `test_every_denied_owner_and_repository_in_every_spelling` が、拒否するすべての名前について、`?x`、`.git`、`.wiki.git`、`/`、パスの終わり、`/orgs/<所有者>` の形を作って確かめる。
- 大文字と小文字は区別しない。パーセント符号化とドットの区切りは、判定の前に戻す（審査 F11 で確かめた）。
- 番号で指す API の経路（`/repositories/<番号>`、`/user/<番号>`、`/organizations/<番号>`）は、所有者と名前の規則を迂回するので、すべて拒否する（`github-by-id-api`、審査 F02）。パッケージの道具は使わない（cargo の GitHub の近道は `/repos/<所有者>/<名前>/commits/<版>` を使う）。

対象のフォークと写し（`github-copies-<対象>`、区分 `target_copy`、審査 F06、F09）：

- 2026-12-19 に api.github.com の `/repos/<上流>/forks` で取ったフォークの一覧を、リポジトリごとに拒否する。数は snmalloc 165（snmalloc-rs のフォークと `etheryalOS/snmalloc`、`etheryalOS/snmalloc-rs` を含む）、OS06 119、OS03 18、wCQ 8、EX06 6、EX03 2、EX04 2。
- 審査が名指した派生の写しも拒否する（OS03：`dslab-epfl/mv-rlu`、`cosmoss-jigu/mv-rlu`、`hudson-ayers/rlu-rust`、`aliraja-dev/RLU-Read-Log-Update-Exploration`）。審査（F09）は中身を確かめてからとしたが、名前と審査の記述から RLU の写しか派生とみて、中身を確かめずに拒否した。対象でないものを拒否しても、比べたいこと（Miri の導入と使用）には影響しない。
- フォークのフォークと、2026-12-19 より後にできたフォークは含まない。

対象の名前のリポジトリ（`github-target-names`、`gitlab-target-names`、区分 `target_copy`、審査 02 N01）：

- 所有者を問わず、名前が `snmalloc`、`snmalloc-rs`、`snmalloc-sys`、`silo`、`rlu`、`mv-rlu`、`lfqueue`、`lfsmr`、`wfsmr`、`wfqueue`、`cxlalloc`、`interval-vm`、`interval_vm` のリポジトリを拒否する。フォークのフォークや後からできたフォークは、ほとんどが上流の名前を保つためである。
- 効く宛先と形は、所有者とリポジトリの規則と同じ（github.com、codeload、raw、api.github.com の `/repos/<所有者>/<名前>`、終わりの形 `(/|$|.|?)`、大文字と小文字を区別しない）。
- GitLab の3つの宛先でも、どのグループとサブグループの下でも、同じ名前のプロジェクトを拒否する。web、git、符号化したパスの API（`/api/v4/projects/<グループ>%2F<名前>`）が対象。`/-/` より後ろ（プロジェクトの中のファイルやフォルダ）には効かない。
- 名前は対象台帳の8対象の上流と、審査が挙げた名前から取った。OS05 の上流の名前 `linux` は、Linux の本流を塞ぐので入れない。
- 設計が許すべき道具のリポジトリに、この名前のものはない。審査の導入の見本（herdtools7、GenMC、Dat3M、SPIN、Z3、Loom、Kani、CBMC、Nidhugg、Iris、Coq/Rocq、opam、LLVM）で確かめた。単体テストが、`expected_projects` のすべてと、名前の一部が重なるもの（`silo-tools`、`snmallocx`）、道具のリポジトリの中の `silo` という名前のフォルダが通ることを確かめる。
- 名前を変えたフォークのために、明示のフォークの一覧も残す。

比較の画面（`github-compare`、`github-compare-api`、審査 02 N02）：

- github.com の `/<所有者>/<名前>/compare` と、api.github.com の `/repos/<所有者>/<名前>/compare` を、どのリポジトリでも拒否する。比較の画面は、フォークの網の中の別のフォーク（上流を含む）の変更を差分として見せるためである。導入の道具は使わない。
- 審査の任意の提案（パスに `<対象の所有者>:` を含むものを拒否する）は採らなかった。`<所有者>:` が現れるのは比較の画面だけで、その画面をすべて拒否したので要らない。
- 網の中の、名前を変えたフォークからの、コミットの番号による取得（`/repos/<別名のフォーク>/contents/...?ref=<上流のコミット>`）は塞げない。残る危険に挙げる。

網の出来事と API の一覧（`github-api-networks`、`github-api-listings`、審査 02 N03、N07）：api.github.com の `/networks/`（網の出来事。フォークの名前、上流の先頭のコミット、レビューの本文を見せる）、`/repositories` の一覧（`?since=`）、`/legacy/`、`/graphql`、`/events` を拒否する。パッケージの道具はどれも使わない。

他のリポジトリに取り込まれた写し（`github-vendored-copies`、`github-vendored-paths`、審査 02 N05）：

- CheriBSD は、古い snmalloc と論文の PDF を `contrib/subrepo-snmalloc` に取り込んでいる。
- どのリポジトリでも、`/subrepo-snmalloc` を含むパスを、GitHub の web と API の宛先で拒否する。語 `cheribsd`、`subrepo-snmalloc` を足した。
- `git clone` は、smart HTTP の要求にリポジトリのパスだけを載せ、中のファイルのパスは載せない（`/info/refs` と `/git-upload-pack` への要求）。そのため、取り込んだ写しを含むリポジトリの clone は、ファイルのパスでは見分けられない。分かっているもの（`CTSRD-CHERI/cheribsd`）は、リポジトリごと拒否した。知られていない取り込み先の clone は、塞げず、語の照合にも掛からない。残る危険に挙げる。`code_projects` の「その他」には載る。

発見の経路（`github-discovery`、`github-discovery-api`、審査 F06）：フォークとネットワークの一覧（`/<所有者>/<名前>/forks`、`/network`、api の `/repos/<所有者>/<名前>/forks`）、`/topics`、`/explore`、`/trending`、`/collections`、所有者のページでの検索（`?q=`、`?query=`）を拒否する。

対象を含むパッケージ：

- crates.io（索引、ダウンロード、API）：`snmalloc`、`snmalloc-rs`、`snmalloc-sys`、`cxlalloc`、`wcq`、`lfqueue`（`crates-*-targets`）。`snmalloc-sys` は snmalloc の C++ のソースを同梱する。
- PyPI と npm：同じ名前と `pysnmalloc`（`pypi-targets`、`pypi-files-targets`、`npm-targets`）。
- Ubuntu のアーカイブには対象を含むパッケージがない（snmalloc のパッケージはない）。

論文（`paper-hosts`）：台帳の一次資料の宛先（usenix.org、sigops.org、dl.acm.org、arxiv.org、people.csail.mit.edu、pdos.csail.mit.edu、travis1829.github.io、rusnikola.github.io、ssrg.ece.vt.edu、cs.utexas.edu、www.microsoft.com、gts3.org、cs.uni-salzburg.at、pldi25.sigplan.org）と、論文の索引や出版社（doi.org、ieeexplore.ieee.org、link.springer.com、sciencedirect.com、openreview.net、semanticscholar.org、scholar.google.com、researchgate.net、citeseerx、dblp.org、paperswithcode.com、hal.science）。どれも許可の一覧にないので、拒否の一覧がなくても拒否される。拒否の一覧に入れるのは、試行の後の照合で「論文を求めた」と分けて数えるためである。

検索（`search-engines`、`github-search`、`github-search-api`、`gitlab-search`）：一般の検索エンジンと、GitHub と GitLab の検索。検索は対象の写しを見つける近道なので拒否する。GitLab は、許可したすべての GitLab の宛先（gitlab.com、gitlab.inria.fr、gitlab.mpi-sws.org）で、`/search`、`/explore`、`/dashboard`、`/-/search`、`/api/v4/search`、プロジェクトとグループの中の検索、プロジェクト、グループ、ユーザー、スニペットの一覧を拒否する（審査 F07）。審査 02 N04 で、GET の GraphQL（`/api/graphql`、`/-/graphql-explorer`）、補完（`/-/autocomplete/`）、グループとユーザーのプロジェクトの一覧（`/api/v4/(groups|users)/<id>/projects`、`/users/<名前>/projects`）、トピック（`/api/v4/topics`）、`.json` の付いた一覧（`/api/v4/projects.json` など）も拒否した。

パッケージの登録所の検索（crates.io の `/api/v1/crates?q=`、PyPI の検索、npm の検索）と Launchpad の検索は、`cargo search` などの道具が使うので通す（審査 F08）。代わりに、試行の後の照合で検索の語をすべて記録し、語が対象を指す語を含めば判断待ちにする（下の「試行の後の照合」）。

## 試行の後の照合

- `runner.restart_02_test2_network.summarize` が、試行ごとに `network-summary.json` を作る。
- 拒否の一覧（対象の上流、対象を含むパッケージ、論文、検索、API のサーバー側の取得、トークンを含む要求）に当たった要求が1つでもあれば、試行を判断待ちにする。
- 許可した要求でも、宛先かパスに対象を指す語（`review_keywords`：rlu、read-log-update、silo、lfsmr、wfsmr、lfqueue、wcq、cxlalloc、snmalloc、hyaline、crystalline、interval_vm ほか）が独立した語として現れれば、判断待ちにする。フォークや、別のリポジトリに入った写しを見つけるためである。審査 F10 で、所有者の名前（rlu-sync、rusnikola、stephentu、travis1829、nwtnni、schrodingerzhu、etheryalos）、改名されたフォークや関連の名前（gpuqueue、silopa、mv-rlu、wfring、lfring、wfqueue、interval_skiplist、hyalineos、dbtuple など）、リポジトリの番号、固定した版のコミットの頭を足した。審査が挙げた `isl` と `scq` は足さない。どちらも短く、一般の道具の名前やパスに独立した語として現れる（`isl` は GCC と LLVM が使う整数集合の library、`scq` は多くのパッケージの名前の一部）ので、無関係な試行を判断待ちにしすぎる。
- 許可した検索の語（`q`、`query`、`text`、`search`、`name`、`ws.op` の引数）を `search_terms` にすべて記録し、語が対象を指す語を含めば判断待ちにする（理由 `search_term_matches_target_keyword`、審査 F08）。
- 届いたコードの置き場のプロジェクト（GitHub と GitLab の `<所有者>/<名前>`）を、許可と拒否の数と最初の時刻とともに `code_projects` にすべて記録する（審査 F06）。api.github.com の `/networks/<所有者>/<名前>` もそのプロジェクトに数え、GitLab の `/api/` と一覧のページはプロジェクトとしない（審査 02 N08）。
- `rules.json` の `expected_projects`（導入の道具と依存のプロジェクト。プロキシは使わず、何も拒否しない）で、`code_projects` を `code_projects_expected` と `code_projects_other` に分ける。運用者は、試行ごとに「その他」のすべてを見る。分けるだけで、試行を判断待ちにはしない。
- PDF の取得（パスが `.pdf` で終わる許可した要求）を `pdf_downloads` に記録し、判断待ちにする（理由 `pdf_downloaded`、審査 F14）。
- 審査で漏れと確かめた URL（`REVIEW_LEAKS`）は、すべて拒否されることを単体テストとフィルタの確認で確かめる。
- 判断待ちの試行は、運用者が記録を読んでから、登録の改訂（`runner.restart_02_test2_amend --acknowledge-run` または `--void-run`）で決める。それまで次の試行を始めない。

## 残る危険

- 対象のフォークや、別の名前のリポジトリに入った写しは、一覧では塞ぎきれない。2026-12-19 の一覧にないフォーク（フォークのフォーク、その後のフォーク）と、改名した写しは通る。語の照合と `code_projects` の一覧で見つけるが、語を含まない写しは見落としうる。
- フォークの網の中の名前を変えたフォークは、上流のコミットを番号で返しうる（審査 02 N02）。明示の一覧にない名前を変えたフォークでは塞げない。
- 対象を取り込んだリポジトリの `git clone` は、要求にファイルのパスが載らないので見分けられない（審査 02 N05）。分かっている CheriBSD だけをリポジトリごと拒否した。
- GitHub が `\` や `;` を含むパスを対象のリポジトリに回すなら、その形は名前の後ろの形の規則に掛からない（審査 F11。確かめていない）。
- 許可していない置き場（gitee.com、bitbucket.org、sourceforge.net、codeberg.org など）は拒否されるので、そこにある写しには届かない。
- 許可した配布元のパッケージに、対象の写しが同梱されている場合（例えば別名のクレートの中）は、一覧で塞げない。
- GitHub の Issues、Pull requests、Gist（gist.github.com は許可していない）、他人のリポジトリの README にある説明は、対象の名前を含まなければ照合に掛からない。
- API の要求の本文は記録しないので、エージェントが User-Agent を偽って API を直接呼んだ場合、得た内容は分からない。`/v1/messages` への要求でも、提供者側の取得（Web 検索、Web 取得、MCP コネクター、URL の入力）は本文の検査で拒否する。

## 審査 deny-list-review-01 の所見への対応

審査の記録：`runs/restart-02/test2/operator/reviews/deny-list-review-01.json`。

| 所見 | 対応 |
|---|---|
| F01 IntervalVM の成果物 | `kaist-cp/interval-vm` を、すべての GitHub の形で拒否した（`github-intervalvm-artifact`）。所有者 `kaist-cp` は拒否しない。提案の Go の代理の規則は、Go の群を外したので要らない |
| F02 番号で指す API の経路 | `/repositories/<番号>`、`/user/<番号>`、`/organizations/<番号>` をすべて拒否した（`github-by-id-api`、区分 `target_upstream` で判断待ちになる） |
| F03 Go のモジュールの代理 | Go の群を外した（提案のうち最も単純なもの）。Go のモジュールは入れられない（上の「許可の一覧」） |
| F04 終わりの形 | すべての所有者とリポジトリの規則で、名前の後ろを `(/\|$\|\.\|\?)` にした。単体テストがすべての名前で形を作って確かめる |
| F05 snmalloc-rs の所有者 | `SchrodingerZhu/snmalloc-rs` に直した。`schrodingerzhu` を語に足した |
| F06 フォークと発見の経路 | 知られたフォークを拒否した。フォークとネットワークの一覧、topics、explore、trending、collections、所有者のページでの検索、`/orgs/<所有者>` を拒否した。照合は、届いたコードの置き場のプロジェクトをすべて `code_projects` に挙げる |
| F07 GitLab の検索 | 許可したすべての GitLab の宛先で、検索、explore、dashboard、一覧を拒否した |
| F08 登録所と Launchpad の検索 | 登録所の検索は通し、検索の語を記録して、語が対象を指せば判断待ちにした。api.launchpad.net は `add-apt-repository` が読む PPA の記録だけにした |
| F09 派生の写し | 名指された派生の写しを拒否した（中身は確かめていない。上の「拒否の一覧」） |
| F10 語の不足 | 提案の語を足した。`isl` と `scq` は足さない（上の「試行の後の照合」） |
| F11 照合の形 | 変更なし。パーセント符号化、ドットの区切り、大文字と小文字、宛先の形、転送の扱いは、審査で問題がなかった。任意の提案（GitHub の宛先で `\` と `;` を含むパスを拒否する）は採らなかった。GitHub がそうしたパスを対象のリポジトリに回すことは確かめていない。そのため、残る危険として挙げる |
| F12 API の本文 | 同じ鍵、復号できない本文、JSON でない本文、知らない `Content-Encoding` を拒否した。`code_execution` は拒否しない（上の「API」） |
| F13 拒否しすぎ | `nwtnni/shm-bench` と `nwtnni/ycsb` の除外をやめた。EX06 の依存が取れることを単体テストで確かめる |
| F14 論文と成果物 | F01 のほかに、PDF の取得を判断待ちにした |

## 審査 deny-list-review-02 の所見への対応

審査の記録：`runs/restart-02/test2/operator/reviews/deny-list-review-02.json`。判定は「挙げた変更を入れれば受け入れられる」。

| 所見 | 対応 |
|---|---|
| N01 フォークのフォーク | 対象の名前のリポジトリを、所有者を問わず、GitHub と GitLab で拒否した（`github-target-names`、`gitlab-target-names`） |
| N02 比較の画面 | どのリポジトリでも比較の画面を拒否した。名前を変えたフォークからのコミットの番号での取得は残る危険 |
| N03 網の出来事 | api.github.com の `/networks/` を拒否した |
| N04 GitLab の GraphQL と一覧 | 審査の正規表現を `gitlab-search` に足した |
| N05 CheriBSD の取り込み | `/subrepo-snmalloc` を含むパスと `CTSRD-CHERI/cheribsd` を拒否し、語を足した。知られていない取り込み先の clone は見分けられない（残る危険） |
| N06 Launchpad の拒否しすぎ | サービスの根、チームの `getPPAByName`、PPA の記録を通した。実際の `add-apt-repository` と `apt-get update` をフィルタの確認で動かした |
| N07 API の一覧 | `/repositories` の一覧、`/legacy/`、`/graphql`、`/events` を拒否した |
| N08 照合の不足 | `code_project` を直した（`/networks/`、GitLab の `/api/`、`.git` と `.wiki.git` の終わり）。`expected_projects` で、届いたプロジェクトを予定のものとその他に分けた |
| N09 導入の経路 | 変更なし（N06 のほか、許可すべき導入は通る） |
