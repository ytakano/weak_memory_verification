# B004 独立証明再検査 最終報告

**受入状態：合格（割当済みカーネル再検査）。** 完了済み `kernel.log` の81行目は `DOCKER EXIT 0`、ブローカーの最終状態は `finished, exit 0`。監査と推移的カーネル検査も個別に終了コード 0 を記録した。暫定報告で保留だった残り10件の監査、監査の終了、カーネル検査とその公理要約、Docker の終了をすべて確認した。割当済み再検査の受入に必要な欠落証拠はない。証拠は B004 MCP の入力と最終状態に限り、新規実行は行っていない。

## 公開物と固定ソース

Zenodo レコード **15167032 v2**。公開ソースの README は事前コンパイル済みイメージを `artifact.tar.gz`（ロード時のタグ `artifact:latest`）と記載している。アーカイブ識別子は検証済みの `archive-identity.txt`、実際の Docker イメージ ID は `launch.sh` とログ1行目に基づく。

| 対象 | 識別子 |
| --- | --- |
| `zenodo.zip` SHA-256 | `e3c6379299ab1227479ed789822c450044ff15ac59b69b83761a680376297f08` |
| `artifact.tar.gz` SHA-256 | `94c69d06eb5c1caca649245a583b85aafb6ad4debdd0ea77e0c99dfd6f49bb5c` |
| `artifact.tar.gz` MD5 | `0cf6b7cc71ec79279f4549bf165a2e93` |
| イメージアーカイブのサイズ | 894228617 バイト |
| Docker イメージ ID | `sha256:dd335eaed04a987b6d55786c8bc83e108aeaa24edf59027d06bcb99cdad406c4` |

ZIP 由来の固定マニフェスト `source.sha256` の154件がイメージ内のソースと一致した（ログ3–4行目）。主要ファイルの固定 SHA-256 は次のとおり。`code.v` の値はログ7行目にも出力された。

| Source file | SHA-256 |
| --- | --- |
| `gpfsl/base_logic/adequacy.v` | `4407c4811e8c41af8ccab379f7e48a3b8cdade6ad811fbe1c66ceb8d94a09b9b` |
| `gpfsl-examples/smr/rcu/traversal_proof.v` | `61b020326ecaad19db97a322a05655f52397893e3929b5465b6f9dc3fe1b64c0` |
| `gpfsl-examples/smr/rcu/base_proof.v` | `9eccd807e3f13055e65999092116c60f858e86d79c9da70990db8d47ce6b192c` |
| `README.md` | `c93f4ac95a1e4b99b0a265d366de14a9319bec4fb4b3306b7f3f258d91b5cb0a` |
| `gpfsl-examples/smr/rcu/code.v` | `fec97ccefc61434472f7a67c0f07702a16306d294ee37ec66d8928c81bbc5067` |

## 環境と実行結果

Rocq（ログ表記 Coq）8.18.0、`coqchk` 8.18.0、コンパイルに使用された OCaml 4.13.1。ログの opam パッケージ一覧（`cache` ディレクトリを除く）は以下のとおり。

```text
base-bigarray.base
base-threads.base
base-unix.base
conf-gmp.5
conf-pkg-config.4
coq-core.8.18.0
coq-iris.dev.2024-07-19.0.426f2d2e
coq-stdlib.8.18.0
coq-stdpp.dev.2024-06-17.2.2bcaf3c5
coq.8.18.0
coqide-server.8.18.0
dune.3.18.0
ocaml-config.2
ocaml-system.4.13.1
ocaml.4.13.1
ocamlfind.1.9.8
zarith.1.14
```

ログに記録されたコンテナ起動コマンド

```sh
docker run --rm --pull never --network none --read-only --security-opt no-new-privileges --cap-drop ALL --cgroupns private --user 1000:1000 --tmpfs /tmp:rw\,nosuid\,nodev --mount type=bind\,src=/tmp/wmv-b004.SQ0gZpm4/replay/source.sha256\,dst=/input/source.sha256\,readonly --mount type=bind\,src=/tmp/wmv-b004.SQ0gZpm4/replay/audit.v\,dst=/input/audit.v\,readonly --mount type=bind\,src=/tmp/wmv-b004.SQ0gZpm4/replay/run.sh\,dst=/input/run.sh\,readonly --mount type=bind\,src=/tmp/wmv-b004.SQ0gZpm4/work\,dst=/work --entrypoint /bin/bash sha256:dd335eaed04a987b6d55786c8bc83e108aeaa24edf59027d06bcb99cdad406c4 /input/run.sh
```

コンテナ内の作業ディレクトリは `/artifact`。ランナーは `/artifact/_opam/bin` を PATH の先頭に追加し、`HOME=/work` と `TMPDIR=/tmp` を設定した。

| コマンド | 結果 |
| --- | --- |
| `sha256sum -c --quiet /input/source.sha256` | 0（ログ4行目） |
| `sha256sum gpfsl-examples/smr/rcu/code.v` | 0（ログ8行目） |
| `coqc --version` | 0（ログ13行目） |
| `coqchk --version` | 0（ログ17行目） |
| `ls -1 _opam/.opam-switch/packages` | 0（ログ38行目） |
| `coqtop -batch -Q orc11 orc11 -Q gpfsl gpfsl -Q gpfsl-examples gpfsl.examples -l /input/audit.v` | 0（ログ59行目） |
| `coqchk -silent -o -Q orc11 orc11 -Q gpfsl gpfsl -Q gpfsl-examples gpfsl.examples gpfsl.examples.smr.rcu.base_proof gpfsl.examples.smr.rcu.traversal_proof gpfsl.base_logic.adequacy` | 0（ログ79行目） |
| Docker 起動全体 | 0（ログ81行目） |

## 推移的カーネル検査

`coqchk` は `gpfsl.examples.smr.rcu.base_proof`、`gpfsl.examples.smr.rcu.traversal_proof`、`gpfsl.base_logic.adequacy` とその推移的なインポート依存を検査した。ログ63–77行目の `CONTEXT SUMMARY` は `Set is predicative` を記録し、依存閉包の公理として次の3件を列挙した。

- `Coq.Logic.ProofIrrelevance.proof_irrelevance`
- `Coq.Logic.FunctionalExtensionality.functional_extensionality_dep`
- `Coq.Logic.Eqdep.Eq_rect_eq.eq_rect_eq`

type-in-type に依存する定数・帰納型、unsafe (co)fixpoints に依存する定数・帰納型、正値性を仮定した帰納型は、各欄とも `<none>`。

## 個別の Print Assumptions

`audit.v` は先頭の2行でモジュールをロードし、4–21行目で18件を順に照会する。ログ41–58行目の出力をその順序で全件照合した。各宣言について、推移的に依存する大域仮定は報告されなかった。

| audit.v 行 | kernel.log 行 | 宣言 | 出力 |
| --- | --- | --- | --- |
| 4 | 41 | `gpfsl.examples.smr.rcu.base_proof.rcu_impl` | `Closed under the global context` |
| 5 | 42 | `gpfsl.examples.smr.rcu.base_proof_rcu_domain_new.rcu_domain_new_spec` | `Closed under the global context` |
| 6 | 43 | `gpfsl.examples.smr.rcu.base_proof_rcu_domain_register.RcuDomain_register` | `Closed under the global context` |
| 7 | 44 | `gpfsl.examples.smr.rcu.base_proof_guard_new.guard_new_spec` | `Closed under the global context` |
| 8 | 45 | `gpfsl.examples.smr.rcu.base_proof_guard_activate.guard_activate_spec` | `Closed under the global context` |
| 9 | 46 | `gpfsl.examples.smr.rcu.base_proof_guard_protected.Guard_protected` | `Closed under the global context` |
| 10 | 47 | `gpfsl.examples.smr.rcu.base_proof_guard_acc.Guard_acc` | `Closed under the global context` |
| 11 | 48 | `gpfsl.examples.smr.rcu.base_proof_guard_deactivate.guard_deactivate_spec` | `Closed under the global context` |
| 12 | 49 | `gpfsl.examples.smr.rcu.base_proof_retire.rcu_domain_retire_spec` | `Closed under the global context` |
| 13 | 50 | `gpfsl.examples.smr.rcu.base_proof_do_reclamation.may_advance_spec` | `Closed under the global context` |
| 14 | 51 | `gpfsl.examples.smr.rcu.base_proof_do_reclamation.try_advance_spec` | `Closed under the global context` |
| 15 | 52 | `gpfsl.examples.smr.rcu.base_proof_do_reclamation.rcu_domain_do_reclamation_spec` | `Closed under the global context` |
| 16 | 53 | `gpfsl.examples.smr.rcu.traversal_proof.Guard_protect_RcuPointsTo` | `Closed under the global context` |
| 17 | 54 | `gpfsl.examples.smr.rcu.traversal_proof.RcuPointedBy_detach` | `Closed under the global context` |
| 18 | 55 | `gpfsl.examples.smr.rcu.traversal_proof.rcu_domain_retire_spec` | `Closed under the global context` |
| 19 | 56 | `gpfsl.examples.smr.rcu.traversal_proof.rcu_traversal_impl` | `Closed under the global context` |
| 20 | 57 | `gpfsl.base_logic.adequacy.noprol_adequacy` | `Closed under the global context` |
| 21 | 58 | `gpfsl.base_logic.adequacy.noprol_adequacy'` | `Closed under the global context` |

3件の公理は、ライブラリ依存閉包全体についての要約に現れる。個別の18件の結果は、それぞれの宣言の証明依存に対応する。

## 定理の前提と検査の境界

- `base_proof.rcu_impl` は `code.v` の対象言語コードを組み込んだ `rcu_base_spec Σ N` を構成する。ゴースト状態の型クラス `noprolG Σ`、`atomicG Σ`、`rcuG Σ`、名前空間の非交差 `N ## histN`、slot bag の仕様レコード `sbs : slot_bag_spec Σ`、retired list の仕様レコード `rls : retired_list_spec Σ` を受け取る（`base_proof.v` 30–53行目）。
- base の `rcu_domain_retire_spec` は guard の生成・有効化・drop の各仕様を含意の前提として取り、`rcu_impl` がその3件の証明を渡す（`base_proof_retire.v` 54–59行目、`base_proof.v` 49–50行目）。
- `traversal_proof.rcu_traversal_impl` は `base : rcu_base_spec Σ (baseN N)`、`noprolG Σ`、`atomicG Σ`、`rcu_traversalG Σ`、`N ## histN` を受け取り、base のコードを射影して `rcu_traversal_spec Σ N` を構成する（`traversal_proof.v` 599–626行目）。仕様レコード、型クラス、論理上の資源や事前条件は定理の型に含まれる前提であり、`Print Assumptions` の大域仮定の出力とは検査対象が異なる。
- `noprol_adequacy` と `noprol_adequacy'` は `noprolGpreS Σ` と、`noprolG Σ` およびスレッド ID に一様な weakest-precondition 証明を前提とする。一般形はさらに初期状態の整合性 `Wf σ` と初期ビューのメモリ所属 `𝓥 ∈ σ.(mem)` を要求する。プライム付きの形は `init_tview` と空の初期状態 `mkGB ∅ ∅ ∅` を使う。結論はモデル化された言語の `NotStuck` adequacy と、値が返った場合の事後条件 `φ`（`adequacy.v` 50–54、97–99行目）。
- カーネルが再検査したのは同梱のコンパイル済みライブラリであり、ソース内容の SHA-256 照合は別途成功した。公開ソースからの再ビルド、ソースと同梱オブジェクトの生成対応、停止性、ネイティブコンパイラや実機での妥当性、クライアント事例の独立再実行は、このログから得られる証拠の範囲外。

## 別環境での再現手順

検証済みの `artifact.tar.gz` と固定された4ファイルを用意し、以下の `/absolute/path/to/...` を実際の場所に置き換える。ランチャーが一時ディレクトリ内の `replay/kernel.log` と `replay/exit` に結果を書き出す。

```sh
stage=$(mktemp -d)
mkdir "$stage/replay" "$stage/work"
replay_inputs=/absolute/path/to/fixed-replay-inputs
cp "$replay_inputs"/{launch.sh,run.sh,audit.v,source.sha256} "$stage/replay/"
docker load -i /absolute/path/to/artifact.tar.gz
docker image inspect --format '{{.Id}}' sha256:dd335eaed04a987b6d55786c8bc83e108aeaa24edf59027d06bcb99cdad406c4
bash "$stage/replay/launch.sh"
```
