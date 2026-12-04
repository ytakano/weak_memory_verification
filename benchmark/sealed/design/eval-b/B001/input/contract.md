# B001

検証する性質は、reader が新しい子を観測した場合、返る値が 17 であること。初期の子を観測した reader はこの性質の比較対象から外れる。

原実装は Arctic のコミット `00e054f01d82746c50e07f218b3f001a714602b9`。同じノードの同じ edge へ、点更新1回、同ノードのfreeze 1回、readerのedge取得1回が競合する。edgeは初期化済みの既存の子を指す。子は2個に固定し、一方を新規の公開候補とする。ノードと子のアドレスは試行中に再利用せず、readerのguard区間中に回収しない。

| 原実装の操作 | 有限入力での対応 |
|---|---|
| 固定したcursorのedgeのAcquire load | `edge.load(Acquire)`。key探索は全threadが同じedgeを選ぶ前提に置く。 |
| `create_path` と点更新のstrong CAS | 初期化値のRelaxed store、続いてedge全体に1回のstrong `compare_exchange`。成功時AcqRel、失敗時Acquire。freeze済み分岐は公開を行わず、CAS失敗で当該1回の試行を終える。 |
| `Node::freeze` が選択対象edgeに行う `Edge::freeze` | 固定したedgeのRelaxed loadとstrong Relaxed/Relaxed CAS。CASの失敗値を次回の比較に使う。最大2回のCASを検査する。 |
| `get_raw` の取得と固定した子の値の参照 | edgeのAcquire load後、選択した子が新規なら初期化値を読む。旧子の下での探索は観測から外す。 |

edge全体の論理CAS2を契約として置く。固定した2識別子とfreeze bitの全組に単一byte内の別々の表現を割り当てる。ポインタの幅、alignment、pointer provenance、layoutの意味は抽出外。値の読み書きは観測の定義のためRelaxed atomicで表現する。原実装の通常アクセスに戻す際には初期化と参照のhappens-before、および寿命条件を別途確認する。

参照は訂正済みRC11。3 threadは同一の初期状態から開始し、actor間へ追加の同期を入れず、終了時に親が結果を回収する。publisher は最大1回のCAS、freezerは最大2回のCAS、readerはedgeを1回取得する。末端ノードの置換全体、retry後の成功、SMR、scanはこの性質の実行範囲外。

[点操作](https://github.com/nwtnni/arctic/blob/00e054f01d82746c50e07f218b3f001a714602b9/src/concurrent/map.rs#L1148-L1238) · [edge freeze](https://github.com/nwtnni/arctic/blob/00e054f01d82746c50e07f218b3f001a714602b9/src/raw/edge.rs#L162-L176) · [ノードからの呼出し](https://github.com/nwtnni/arctic/blob/00e054f01d82746c50e07f218b3f001a714602b9/src/raw/node.rs#L623-L643) · [CASインターフェース](https://github.com/nwtnni/arctic/blob/00e054f01d82746c50e07f218b3f001a714602b9/src/sync.rs#L27-L80)
