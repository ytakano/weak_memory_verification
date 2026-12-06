# 実行グラフと局所遷移

`initial(lengths)` はproducerのバッチ長をそれぞれ1または2として状態を作る。空文字はnull、A1/A2/B1/B2は相互に異なるnode。全バッチ内リンクとfront/backは初期書込みで与え、初期書込みは各参加者に先行する。各producerの末尾nextのnull書込みはenqueue内部の別イベントである。

`events(state, actor, reads)` は、各参加者の次の操作と局所条件を生成する。`reads` は読取りが取り得る値の候補の写像で、参照判定では同じオブジェクトの初期書込みまたは実行候補に現れる書込みの値を候補にできる。生成される `Access` の read/write はグラフでは別イベントとし、exchangeは単一のRMWに対応する組とする。呼出し・戻り・callback・待機上限イベントを含め、参加者内の生成順序は sequenced-before を与える。終端drainを可能にする両producerの戻り観測には join の happens-before を置く。付属の逐次再生だけが `reads` を現在の共有値に限定する。

C++ atomicの実行候補として、各atomicに初期書込みを先頭とする modification order を置き、各readは同位置の一致する値を持つwriteに reads-from で対応させる。RMWはそのwrite側の直前の変更を読む。sourceの acquire/release/SeqCst を `Access.order` で与え、release sequence、synchronizes-with、happens-before、coherence、SeqCstの制約を満たす実行だけを考える。通常のリンク初期化は参加者を起動する前に終え、モデル内のリンクアクセスは全てatomicである。モデルの観測は `callbacks` と各participantの完了状態。順序の弱化により候補グラフが変わることは、固定版の動作に関する結論を与えない。

各非nullリンクの向きはバッチ内順序、またはbackのmodification orderで先行するenqueueの末尾からその後続のenqueueの先頭である。同一drainのwalkで高々4 nodeをたどる。この構造はexchangeのRMW条件とretire・再投入のない初期境界から従う。局所遷移を列挙する際は、この構造で許されない循環候補を除外する。
