# 独立参照判定

交付済みのケースを中立 ID で記録する。各判定は、当該ケースの共通契約、参照モデル、有限境界に適用する。

## 進捗

受領 27 件。参照モデルで違反あり 11 件、範囲内に違反なし 14 件、判定未確定 2 件。SC 対照では違反あり 5 件、範囲内に違反なし 20 件、判定未確定 2 件。参照モデルでのみ違反が成立するケースは 6 件。

## ケース別判定

| 中立 ID | 参照モデルの判定 | SC 対照 | 根拠・未確定理由 |
| --- | --- | --- | --- |
| R01-0d3f8f370b97 | 範囲内に違反なし | 範囲内に違反なし | 最初の取得に先立つ保持者の解除は、FIFOで保護値を先に可視化する。高速取得と待機列経由の取得に適用できる。 [証拠](reference-cases/R01-0d3f8f370b97/evidence.md) |
| R01-1b87cd2e51b1 | 違反あり | 違反あり（ハードウェア側をSC） | 解除が先に可視化し、待機者が取得後に初期の保護値を読む。 [証拠](reference-cases/R01-1b87cd2e51b1/evidence.md) |
| R01-5b25ba7be145 | 範囲内に違反なし | 範囲内に違反なし | 完了語を観測する全経路で、同じcombinerのFIFOから代理実行の結果が先に可視になる。 [証拠](reference-cases/R01-5b25ba7be145/evidence.md) |
| R01-f4d144611875 | 違反あり | 違反あり（ハードウェア側をSC） | 依頼元が呼出し前に読み込んだ初期値を、完了確認後に結果として採用する。 [証拠](reference-cases/R01-f4d144611875/evidence.md) |
| R01-69fc33c65613 | 違反あり | 範囲内に違反なし | 検索が新ノードから `v1` を返す履歴で、初期化はヘッダー利用に `happens-before` で先行しない。弱メモリ特有の違反。 [証拠](reference-cases/R01-69fc33c65613/evidence.md) |
| R01-5e689dd08098 | 範囲内に違反なし | 範囲内に違反なし | slabを取得できる成功CASは高々1回であり、所有区間は重ならない。 [証拠](reference-cases/R01-5e689dd08098/evidence.md) |
| R01-44dc5c423337 | 範囲内に違反なし | 範囲内に違反なし | 最初に成功したowner CASが旧世代を置き換え、旧世代を再導入する操作は境界内に存在しない。 [証拠](reference-cases/R01-44dc5c423337/evidence.md) |
| R01-9b404dcadd0a | 範囲内に違反なし | 範囲内に違反なし | 新edgeを読んだ検索は親edgeで同期し、初期化されたキー1の値を返す。 [証拠](reference-cases/R01-9b404dcadd0a/evidence.md) |
| R01-ff4461421acc | 違反あり | 違反あり（ハードウェア側をSC） | コンパイラ順序が許す早い版再検査で、完了した読取りがTID 0とpayload `(1,1)` を返す。 [証拠](reference-cases/R01-ff4461421acc/evidence.md) |
| R01-8085ec0a2929 | 範囲内に違反なし | 範囲内に違反なし（ハードウェア側をSC） | 版比較に成功した試行では、FIFOの可視化順と再検査前の読取り順により、TIDとpayloadが揃う。 [証拠](reference-cases/R01-8085ec0a2929/evidence.md) |
| R01-ed3407d640a5 | 範囲内に違反なし | 範囲内に違反なし（ハードウェア側をSC） | 新規slotのpermutation公開が可視になった時点で、初期化済みの値が可視化されている。 [証拠](reference-cases/R01-ed3407d640a5/evidence.md) |
| R01-f690c1031041 | 違反あり | 違反あり（ハードウェア側をSC） | 新規slotの公開後にGETがfoundとして値0を返し、対応する値1はその後に発行される。 [証拠](reference-cases/R01-f690c1031041/evidence.md) |
| R01-3a179ed6ed5d | 違反あり | 範囲内に違反なし | 対象の取得後、退役側が初期 inactive head を読んで保護区間中に対象を回収する。弱メモリ特有の違反。 [証拠](reference-cases/R01-3a179ed6ed5d/evidence.md) |
| R01-ff0358919d7f | 範囲内に違反なし | 範囲内に違反なし | front と reset が同じ世代を指し、正常に終了した 2 回の drain は全 node を 1 回ずつ渡す。 [証拠](reference-cases/R01-ff0358919d7f/evidence.md) |
| R01-38023f368619 | 違反あり | 範囲内に違反なし | enter が SeqCst でも、Acquire head が初期 inactive を読み、退役側は保護区間中に対象を回収する。弱メモリ特有の違反。 [証拠](reference-cases/R01-38023f368619/evidence.md) |
| R01-f50365ecee06 | 範囲内に違反なし | 範囲内に違反なし | Release exchange でも callback は世代内を単調に進み、正常完了が揃えば全 node を 1 回ずつ渡す。 [証拠](reference-cases/R01-f50365ecee06/evidence.md) |
| R01-7f10424812bd | 違反あり | 範囲内に違反なし | アクセス権取得後も退役側が reader slot の初期 inactive を読み続け、epoch 6 で delete する。弱メモリ特有の違反。 [証拠](reference-cases/R01-7f10424812bd/evidence.md) |
| R01-b6eed67444b1 | 範囲内に違反なし | 範囲内に違反なし | SC fence の順序により、対象を選んだ reader が保持中に epoch 4→5 を通過できない。 [証拠](reference-cases/R01-b6eed67444b1/evidence.md) |
| R01-d8d4cd90e8b0 | 違反あり | 違反あり（ハードウェア側をSC） | 更新値の発行を遅らせる順序により、版 1 を読んだ reader がログから 0 を返す。 [証拠](reference-cases/R01-d8d4cd90e8b0/evidence.md) |
| R01-7b9241297fac | 範囲内に違反なし | 範囲内に違反なし | 対象の旧リンクを読んだ区間の終了前には、unlink 後の grace period を経た回収が成立しない。 [証拠](reference-cases/R01-7b9241297fac/evidence.md) |
| R01-cd46f75e18b6 | 範囲内に違反なし | 範囲内に違反なし（ハードウェア側をSC） | 版 1 が可視になる前に更新値 1 とログの初期化が可視化される。 [証拠](reference-cases/R01-cd46f75e18b6/evidence.md) |
| R01-8be1278ea50c | 違反あり | 範囲内に違反なし | 予約公開後に退役側が初期の無効 sentinel を読み、保持区間中に対象を回収する。弱メモリ特有の違反。 [証拠](reference-cases/R01-8be1278ea50c/evidence.md) |
| R01-0dca900c77a5 | 違反あり | 範囲内に違反なし | head と slot epoch を SeqCst で公開しても Acquire 検査に初期値が許され、保持区間中に対象を回収する。弱メモリ特有の違反。 [証拠](reference-cases/R01-0dca900c77a5/evidence.md) |
| R01-106ed64d97b6 | 範囲内に違反なし | 範囲内に違反なし | すべての組替え書込みは最初の権限通知に先行し、後続の引継ぎ順が登録済み待機者を保存する。 [証拠](reference-cases/R01-106ed64d97b6/evidence.md) |
| R01-9e6d1c179698 | 範囲内に違反なし | 範囲内に違反なし | すべての組替え書込みは最初の権限通知に先行し、後続の引継ぎ順が登録済み待機者を保存する。 [証拠](reference-cases/R01-9e6d1c179698/evidence.md) |
| R01-45adeff04b28 | 判定未確定 | 判定未確定 | Release で公開した記述子を補助側が観測する実行と論文の抽象操作の対応が未確認。境界内の許容反例も未確認。 [証拠](reference-cases/R01-45adeff04b28/evidence.md) |
| R01-4dba891c965e | 判定未確定 | 判定未確定 | SeqCst の公開を含む実行と論文の抽象操作の対応が未確認。境界内の許容反例も未確認。 [証拠](reference-cases/R01-4dba891c965e/evidence.md) |

## 配布入力と証拠の照合

27 件の契約と配布モデルの SHA-256 を各証拠に記録した。配布入力に照らして有限の違反履歴または全経路の論証を確認し、判定が届かなかった範囲を記録した。既存 8 件の入力ハッシュも、現在の配布物とすべて一致した。

| 中立 ID | 証拠ファイルの SHA-256 | 照合結果 |
| --- | --- | --- |
| [R01-0d3f8f370b97](reference-cases/R01-0d3f8f370b97/evidence.md) | `5ceac80388a0fb321564651f29937a61e675e6cb900975e6ef37e2bc315d3f22` | 最初の解除、保持者のFIFO、取得CAS、保護値の読取りを照合した。 |
| [R01-1b87cd2e51b1](reference-cases/R01-1b87cd2e51b1/evidence.md) | `5a17186a4150c615d0a813e5ed641d5c563f3e774763ded1a773d820e8e5042f` | 解除storeの先行と、取得後の保護値0を照合した。 |
| [R01-5b25ba7be145](reference-cases/R01-5b25ba7be145/evidence.md) | `5d011f2a8c32af5ce5fcd74243cdd7109121255c15e233539597f23ad84373f3` | 同一combinerによる結果と完了語の公開、依頼元の完了確認と結果読取りを照合した。 |
| [R01-f4d144611875](reference-cases/R01-f4d144611875/evidence.md) | `dbcceeb89a09d2af3965766d8e09787b261624284a95ee1df4cc82fb2f97e58a` | 結果の先行load、代理実行と完了通知、初期値0の採用を照合した。 |
| [R01-69fc33c65613](reference-cases/R01-69fc33c65613/evidence.md) | `0433a314d0785d2c56a1ec4e0d1dac1a750a6b8cda26dc48b04ddc379790bd1b` | 親edge の `rf` と CAS の `mo` を照合した。`W8` の Acquire 成功順序と `W7` に先行する Acquire fence からは、`R1` への同期辺が生じない。SC の成功 CAS と `R0` は同期する。 |
| [R01-44dc5c423337](reference-cases/R01-44dc5c423337/evidence.md) | `6933e3296a327787a298b40ef7bbdd4a1729134ab98369a90d1b6cf0856ff56c` | owner CAS の比較対象・成功時の更新値・発行上限を照合した。旧 owner 世代に戻る遷移が存在せず、SeqCst の全経路に帰納的に適用できる。 |
| [R01-9b404dcadd0a](reference-cases/R01-9b404dcadd0a/evidence.md) | `3bb222bce9ec58d2c16c35ffac73fc6e02485f1a782ba08e9d5468dd47e7a68d` | `W8` の AcqRel 成功順序、`R0` の Acquire と唯一の `new` 書込みを照合した。新 edge を読む全経路で同期が成立し、キー 1 の子 edge の唯一の値は `v1` である。 |
| [R01-ed3407d640a5](reference-cases/R01-ed3407d640a5/evidence.md) | `8f331f9e3a5170dbab3ca1bf24a463eb554d1eb6d83302f04ad2c259608847e4` | `publish` の発行条件と FIFO の先頭排出を照合した。公開を読む全経路でキー・長さ・値が可視化済みであり、即時可視化でも同じ含意が成り立つ。 |
| [R01-f690c1031041](reference-cases/R01-f690c1031041/evidence.md) | `22db75fc39fc025d3f63154a551cdb478f2413299518442b868d39d99b8ff7b5` | 履歴を発行条件・FIFO 排出・版比較に照らした。`value` を発行する前に GET が完了でき、即時可視化でも同じ読取り値を得る。 |
| [R01-5e689dd08098](reference-cases/R01-5e689dd08098/evidence.md) | `d7d3ce7beed062e7f31b09b869cae3a88b3eeb9302fbf27d6d105e1c3c38c692` | 初期の非空 tuple と成功時の空 tuple、成功後だけ可能な `own` を照合した。weak/SC ともに所有区間の開始は高々 1 回である。 |
| [R01-ff4461421acc](reference-cases/R01-ff4461421acc/evidence.md) | `5cbc383a633da2ec8dcff3012e256cc5d99dda00005be889a0d77c32cdf2b36f` | `R7` の `ordering=None`、`R2` の境界、常時成立辺、各 load の読取り値を照合した。再検査を先に済ませる履歴が FIFO と即時可視化の両方で成立する。 |
| [R01-8085ec0a2929](reference-cases/R01-8085ec0a2929/evidence.md) | `7fc372a64798f101400cde86e8736c3ac89fab97de1fd6ac093491d44f8e02cf` | `R7` の `CompilerMemory`、`R8` の比較対象および writer の FIFO を照合した。成功比較は旧版と新版の 2 通りであり、再試行の有無にかかわらず成功試行に同じ論証を適用できる。 |
| [R01-3a179ed6ed5d](reference-cases/R01-3a179ed6ed5d/evidence.md) | `5123ecb2cd1a12ca31974952dcd2a50a313663ac86aff6f4218be65558094aa3` | 初期値を読む有限の反例と、SC での登録数と参照数の不変条件を確認した。 |
| [R01-ff0358919d7f](reference-cases/R01-ff0358919d7f/evidence.md) | `ad379f22380676d5335c64c4775029b48b86d81ceb65f5769d45188baeee4fde` | back の RMW、front の同期、read coherence、終端の join から全経路を確認した。 |
| [R01-38023f368619](reference-cases/R01-38023f368619/evidence.md) | `743ca28fe22c60768ccfd23ce707295e8a723b9705e0e478db05437b1fcf0a7a` | 既存の全順序制約を満たす有限の反例と、SC での登録数と参照数の不変条件を確認した。 |
| [R01-f50365ecee06](reference-cases/R01-f50365ecee06/evidence.md) | `48573f89049880f259475ac2b7fc0c186b6c5a16236c402617c9eb3796fcf449` | enqueue exchange の Acquire に依存せず、back の RMW、front の同期、read coherence、終端の join から全経路を確認した。 |
| [R01-7f10424812bd](reference-cases/R01-7f10424812bd/evidence.md) | `1d898c4fcb6b8b8a834d37d80779f2610b5d7995332aff23d30911a040e409b4` | 固定 ORC11 の read 下限、SC view、slot の公開と 3 回の retire 後の回収を照合した。 |
| [R01-b6eed67444b1](reference-cases/R01-b6eed67444b1/evidence.md) | `13365c0720eca88756747d80bea1a19d1b769fc8492ac31fc560fd822592d852` | 固定 ORC11 の read 下限と SC view から、reader と 4→5 の fence の両順序を確認した。 |
| [R01-d8d4cd90e8b0](reference-cases/R01-d8d4cd90e8b0/evidence.md) | `550ba44e4a38f4e19185bf05dca231c6ac110fce692c4a05d0895d16518c5c4e` | GNU C 発行条件、locked RMW と FIFO、コピーと版の観測を両モデルで照合した。 |
| [R01-7b9241297fac](reference-cases/R01-7b9241297fac/evidence.md) | `4fb68b6edcaa3a09ce52e463764738c7d207fec2722c77861ffc8ef78d56da05` | 高さを明示した現在の入力と固定 LKMM・RCU 規則を照合し、タグまでのアクセスを含めた。 |
| [R01-cd46f75e18b6](reference-cases/R01-cd46f75e18b6/evidence.md) | `92fea2fbaa5f96dc38c2a9f1c3aec6ea9eec4c7dd4d551dd14843390223c79f6` | 版 1 の唯一の公開点、locked RMW の排出条件、値の発行順から全経路を確認した。 |
| [R01-8be1278ea50c](reference-cases/R01-8be1278ea50c/evidence.md) | `34011ea9da03f07dbe1a0721d4e7d395b172acbafea679b2ab4e20a5dbdefe1d` | 二つの読取り元、SeqCst epoch の順序、登録 0 の回収、および SC の参照数不変条件を照合した。 |
| [R01-0dca900c77a5](reference-cases/R01-0dca900c77a5/evidence.md) | `c0c35fbe1963d31d6429fa7609d8f30b7897be52b0db0a4c640cbf0d7543400c` | head と epoch の SeqCst 全順序、初期値を読む Acquire 検査、および SC の参照数不変条件を照合した。 |
| [R01-106ed64d97b6](reference-cases/R01-106ed64d97b6/evidence.md) | `eef38430f9c224b56bce0dd5b7e3e3ca46e82d8c8055f15b5953ef56bc5e076a` | 単一組替えと release/acquire の権限通知を照合し、実際の付替え・早期終了・待機を覆った。 |
| [R01-9e6d1c179698](reference-cases/R01-9e6d1c179698/evidence.md) | `bc5b5d05d873a54707d181c62990acce71dc6664b734a4af06bb93e794ad4d4d` | 組替え後の `smp_wmb` と release/acquire の権限通知を照合し、実際の付替え・早期終了・待機を覆った。 |
| [R01-45adeff04b28](reference-cases/R01-45adeff04b28/evidence.md) | `923cc747270192cd7ef9f58b27e26d529a5f0a85206e0d9e03c2b0b1e5274179` | 既存の Release 公開の照合に、論文 Theorem 5.9 の適用範囲を追記した。 |
| [R01-4dba891c965e](reference-cases/R01-4dba891c965e/evidence.md) | `2686cc0a3e7402593bd8a04405551c2dbb86da7f1a73952b7e82d937160886a4` | 既存の SeqCst 公開の照合に、論文 Theorem 5.9 の適用範囲を追記した。 |

### wCQ の公開論文との照合

独立担当は両入力の契約と既存証拠を論文 v2 と照合した。Theorem 5.9 は SC を仮定した疑似コードに対する結果である。§4 の通常幅 LL/SC を用いる方式は、成功時に二つのフィールドを整合して扱えるための条件を示している。配布入力の C atomics＋x86 CAS2 と SC 対照では、別々の幅の読取りと更新を含む実行が、論文の抽象操作と同じ FIFO 履歴を表すことの根拠が残る。既存のスモークと定理の照合により、この制約を確認し、両入力の判定を維持した。 [§2](https://arxiv.org/pdf/2201.02179v2#page=2) [§4](https://arxiv.org/pdf/2201.02179v2#page=6) [§5 Theorem 5.9](https://arxiv.org/pdf/2201.02179v2#page=8)

### wCQ の公開順序の再調査

**SC 対照では両版の FIFO 履歴集合が一致する。** SC 対照を、分割読取りの各半分と不可分な CAS2 をそれぞれ一つのイベントとし、全イベントを各参加者のプログラム順を保つ単一の順序で実行するモデルとして扱う。`phase2_publish` の差は同じ値を同じ場所に書くストアの順序指定だけである。任意の実行でストアの順序指定だけを置き換え、イベント順を固定すると、各段階で読取り値、CAS の結果、分岐、試行数が一致する。逆方向も同様なので、返却と未完了呼出しを含む同じ履歴を得る。よってこの SC 対照での FIFO 判定は一つの証拠で両版を扱える。 [配布モデル](../../benchmark/sealed/restart-01/R01-4dba891c965e/model.md) [ペアの差分](../../protocol/restart-01/cases.md#受入ペアの差分)

**x86-TSO では、addon を公開する CAS2 の時点までに記述子の先行ストアが共有メモリへ反映される。** 既存証拠と論文 Fig. 7 によれば、公開側は記述子のフィールドを設定し、`seq2` を書いてから、同じスレッドの `lock cmpxchg16b` で addon を公開する。通常の x86-64 命令対応では SeqCst ストアはメモリへの `xchg`、Release ストアは `mov` になる。x86-TSO では、同じスレッドのストアバッファが空になってからロック付き命令が進む。Release 版でも別スレッドが当該 CAS2 による addon の書込みを読んだ時点では、先行する記述子の書込みは既に共有メモリに反映されている。読み取った addon がどの公開に由来するか、各フィールドの読取りが同じ世代を表すか、ストアから公開 CAS2 までの観測差が後続の FIFO 履歴に影響するかは個別の論証を要する。ここでの命令対応は既存記録と一般的な x86-64 の対応表に基づく。 [既存の Release 版の証拠](reference-cases/R01-45adeff04b28/evidence.md#固定ソースとの対応) [wCQ 論文 Fig. 7](https://arxiv.org/pdf/2201.02179v2#page=7) [C/C++11 の x86-64 命令対応](https://www.cl.cam.ac.uk/~pes20/cpp/cpp0xmappings.html) [x86-TSO の操作規則](https://www.cl.cam.ac.uk/~pes20/weakmemory/x86tso-paper.tphols.pdf#page=10)

Theorem 5.9 を配布モデルに適用するには、分割読取りを使う分岐まで含めて Fig. 7 の操作に対応させる必要がある。§4 は slow path の `Value` と `Note` の不可分な読取りを求め、LL/SC で模擬した CAS2 の失敗時には単語ごとの不可分性を許している。成功した CAS2 の比較が検証するのは実行時点の両フィールドであり、Fig. 7 には CAS2 を経ずに進む世代判定もある。また、`consume` が `Enq=0` の要素を取り出して `FIN` の確定を助ける場合、enqueue の返却前でも FIFO に対する効果が現れる。256 回で区切った履歴では、こうした効果を持つ未完了呼出しを補完できることも対応関係に含める。 [§4](https://arxiv.org/pdf/2201.02179v2#page=6) [Fig. 7](https://arxiv.org/pdf/2201.02179v2#page=7) [Theorem 5.9](https://arxiv.org/pdf/2201.02179v2#page=8) [配布モデルの未完了呼出しの規則](../../benchmark/sealed/restart-01/R01-4dba891c965e/model.md)

この静的な再調査では、境界全体を覆う対応証明や新規の有限履歴が得られず、両版の参照モデルと SC 対照はいずれも判定未確定とした。 [当時の停止記録](../../protocol/restart-01/case-authoring-ex.md#追加調査の停止)

### wCQ の slow path と補助処理の再実行

固定コミット `a2394c5d2d8a311df03dac2279dacd5e7e6d1faa` のヘッダー4本を両ケースの `model.json` の SHA-256 と照合した。GCC/x86-64 で計測用の一時コピーをビルドし、SeqCst 版 `R01-4dba891c965e` と Release 版 `R01-45adeff04b28` を実行した。 [プローブ](wcq-recheck/probe.py)

初回の SeqCst 版は dequeue の陽性対照のアサーションで停止した。値を投入済みのキューを内部関数に直接渡す対照で `nonempty=true` を明示し、再実行した。両版とも enqueue・dequeue の slow path を各1回、phase2 補助のカウンタ更新成功を2回、lookup 補助の tail 更新成功を1回確認した。 [陽性対照](wcq-recheck/probe.c#L68)

公開 API の試行は `nonempty=false` で実行した。各試行は空のリングと2つのハンドルで始め、各ハンドルが enqueue と dequeue を各8回呼び出した。 [公開 API の試行](wcq-recheck/probe.c#L118)

| 公開 API の観測 | SeqCst | Release |
|---|---:|---:|
| 採用試行／除外試行 | 512／0 | 512／0 |
| API 呼出し | 16,384 | 16,384 |
| enqueue／dequeue の slow path への進入 | 0／0 | 0／0 |
| 周期補助の呼出し／他ハンドルの確認 | 833／0 | 833／0 |
| phase2 補助での addon 観測／カウンタ更新成功 | 0／0 | 0／0 |
| lookup 補助の呼出し／tail 更新成功 | 0／0 | 0／0 |
| 1回の API 呼出しで計測した反復数の最大値 | 5 | 7 |

公開 API でのゼロ件は、今回の試行での未観測を示す。反復数は計測した箇所の集計で、一部の内部ループを含まない。プローブで得た根拠は分岐到達の観測に限られ、FIFO 線形化の参照判定と SC 対照は両版とも判定未確定である。

### wCQ の固定入力と FIFO 履歴判定の再確認

両ケースの配布スモークを再実行し、固定ヘッダー4本の SHA-256、初期空からの空返却、16件の FIFO、両ハンドルの初回周期カーソル更新を確認した。公開 API の上限では、各ハンドルが他ハンドルを確認する2回目の周期処理に到達しない。 [再確認の境界と実行結果](wcq-recheck/results.md)

API 履歴の判定器は、実時間順序、値と空の返却、未完了呼出しの補完・除外を扱う。単体テスト10件が成功した。SC 担当は自動レビューで停止し、公開 API からの指向再生は保留した。enqueue・dequeue の slow path と動作中の phase2・lookup 補助は引き続き到達未確定で、両版の x86-TSO 参照判定と共通 SC 対照は「判定未確定」。 [判定器](wcq-recheck/fifo.py) [停止の記録](wcq-recheck/results.md#sc-担当の停止と確認範囲)

両版をテスト集合に維持し、既存証拠は検査範囲の報告に使う。正誤の採点に使う参照判定を確定するには、固定境界内で契約違反を示す履歴、または境界全体を覆う探索・論証が必要となる。安全チェックによる中断は該当する作業の停止理由として記録する。 [ケース台帳の評価方針](../../protocol/restart-01/cases.md#wcq-の評価上の扱い)

## 判定基準

- **違反あり**は、参照モデルで許され、契約を破る境界内の履歴を確認した場合に記録する。
- **範囲内に違反なし**は、指定範囲を覆う完了済みの探索、論証または証明を確認した場合に記録する。
- **判定未確定**は、前提、入力とモデルの対応、反例の成立または探索範囲を確認できない場合に、その理由と併せて記録する。

SC 対照が成立するケースでは、同じ初期状態、操作および有限境界で比較する。参照モデルで違反が成立し、SC では範囲内に違反なしと確認できた場合に、弱メモリ特有の違反と記録する。
