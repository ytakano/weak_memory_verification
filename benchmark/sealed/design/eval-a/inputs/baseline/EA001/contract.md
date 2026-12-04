# EA001

固定元は [wf_alloc の SpmcSpanList](https://github.com/ytakano/wf_alloc/blob/fe8fb923af5c0dc1eda6dfe9b77454a04f54bed2/src/spmc_span_list.rs#L54-L151) と [Cas2Backend](https://github.com/ytakano/wf_alloc/blob/fe8fb923af5c0dc1eda6dfe9b77454a04f54bed2/src/atomic_backend.rs#L16-L112)。Rust の source snapshot を、固定 arena 上の C11 モデルに抽出した。検査対象は RC11 上の snapshot と論理 CAS2 契約。属性は EXTRACTED、CONTRACT。

| 原コード | モデル |
|---|---|
| init、一度限りで初期化後は移動しない | main が dummy 0、span 2個、node 3個を初期化して起動 |
| enqueue_by_owner、owner が span の node を取る Relaxed swap | enqueue の spans[span].node exchange。C の tail は唯一の producer に限定 |
| node の span・next の Relaxed 初期化、旧 tail の next を Release で公開 | nodes[node] の2書込み、nodes[tail].next の Release。テスト用 payload と serial は公開前の Relaxed 書込み |
| B::load、head_node.next Acquire、空分岐 | pop_once は1個の atomic head と next を読んで EMPTY を分離 |
| ポインタ＋version CAS2、失敗条件、旧 dummy 渡し | node ID を下位2 bit、version を上位に置く。全 node/世代の許容対で単射。1回の強 CAS が成功 AcqRel／失敗 Acquire。失敗値を用いず FAILED、成功時は span の node に旧 dummy ID を返す |
| 所有権返却後の再投入 | returned の Release/Acquire は呼出し側の所有権移転。最初の取得時に consumer が payload を記録してから producer に返却 |

node と span の ID は固定 arena の番号。NONE=3 は node の到達不能値。タグは抽象整数とし、この境界では成功最大2回で周回しない。整列された1 location 上の強 CAS2 を仮定する。実 CPU の alignment・進行性、LL/SC の torn load・spurious failure、Rust の pointer provenance と回収全体は対象外。Rust 手続きとの観測写像に包含が確認されるまでは、結果は抽出モデルに限定する。

property は各公開 serial が取得履歴か残存キューにちょうど1回現れ、取得された payload と span ID がその公開と整合し、各 node がキューまたは span の手元に一つだけを占めること。history は consumer 各自しか書かず、producer の記録とともに join 後に読む。列挙検査は verify_resources、機械検査の失敗条件は assert。プロトコル中の returned は caller 由来の同期。

producer 1、consumer 2、pop は各2回、最初の投入1回、返却確認の成功で投入を1回追加する。基準の2回目は別 span を使う。返却を読む上限は4。返却を確認できなければ BOUND_REACHED を報告し、残った有限prefixの資源チェックを行う。待機終了は property に含めない。
