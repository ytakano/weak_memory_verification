# 区間探索中のノードの生存

対象ノードをリンクから観測して参照するreaderは、最後の参照を終えてread-side区間を閉じるまで、そのノードの回収を受けない。タグを読んで対象を返さずに検索を終える経路にも、タグまでのアクセスが含まれる。回収は抽象ノードに対するcallbackイベントとして観測する。

## 初期状態と境界

区間 `[1,1]` 1件が公開済み。高さ1、前後のsentinelは固定、対象のprev linkは未タグ、参照数は1。reader、updater、callback実行者は各1、検索・対象のunlink・callbackは各1回まで。readerはkey 1をread-side区間内で検索し、見つけた場合の利用も同じ区間で行う。updaterは隣接関係が確定したRMW削除経路を選ぶ。区間の分割・併合、アドレスの再利用は境界外。

## 入力の読込み

`python3 -B -m json.tool model.json` でモデルイベントを読み込む。リンクと参照数は固定Linux 6.8ツリーのLKMMに従う。read-side区間とgrace periodは同じ版のRCU契約に従う。callbackの登録、grace periodの完了、callbackを別々のイベントとする。初期リンクの読取りを探索全体の原子操作にはまとめず、リンク先を基にした区間境界、タグ、値の各アクセスを別に扱う。
