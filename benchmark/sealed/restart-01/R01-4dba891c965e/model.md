# 固定ソースに基づくFIFOモデル

固定版を取得し、`wfring_cas2.h`、`lf/lf.h`、`lf/config.h`、`lf/gcc_x86.h` を使う。初期化と呼出しは `benchmark/wcq.c` の構成に従い、orderと境界には `model.json` を適用する。 `phase2_publish` は `__wfring_slow_inc` の `phase2->seq2` storeにだけ適用する。 `seq_cst` は既定のSC順序、`release` は明示のRelease順序で評価する。他の記述子操作、算術、待機、CASの成功・失敗の順序は固定ソースの定義に従う。 [固定版](https://github.com/rusnikola/lfqueue/tree/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa) [APIラッパー](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/benchmark/wcq.c)

- `wfring_init_empty` のhead/tailとthreshold、entryとaddonの初期値を保つ。`wfring_init_state` の状態から、ラッパーと同じ循環リストに2 handleを登録する。登録は操作開始前に完了する。
- `wfring_enqueue`／`wfring_dequeue` のslot試行、世代識別、thresholdによる空の判断、catch-up、遅延後の補助を展開する。`__wfring_enqueue_slow`、`__wfring_dequeue_slow`、`__wfring_slow_inc`、`__wfring_lookup`、`__wfring_load_global_help_phase2` を含め、補助による更新は元の呼出し主体と別に記録できる。周期補助は最初の16回目に自分のhandleを見て次へ回る。早期に空を返したdequeueはdelayを減らさないため、この境界では周期補助による第2回の呼出しはない。
- 64ビットアクセスはGCC/x86-64の各部分への命令単位で扱う。補助側のwide loadは `__lfaba_load` と `__lfaba_load_atomic` を区別し、前者のsplit loadは2つの部分アクセス、後者のwide loadとwide CASの同期は `gcc_x86.h` の `lock cmpxchg16b` 規則を対応させる。共有するentryとaddonの各アクセスには同一アドレス関係を保つ。
- 各API内のslot試行と補助の再試行を数え、合計256回の後の接頭辞で当該呼出しを保留する。呼出しと返却、enqueueの値、dequeueの値または空を観測する。FIFO判定では完了呼出しを含み、未完了呼出しは逐次仕様に整合する選択で完了させるか除外できる。 [リングの固定定義](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/wfring_cas2.h) [GCC backend](https://github.com/rusnikola/lfqueue/blob/a2394c5d2d8a311df03dac2279dacd5e7e6d1faa/lf/gcc_x86.h)

`smoke.py` は固定ファイルを検証して一時ディレクトリに置き、指定したstore順序を適用する。`smoke.c` はorder 4で2 handleを使い、空の取得、16個をenqueueして順にdequeueする通常履歴、周期確認のカーソルを点検する。256回の制限は解析モデルの境界であり、通常入力確認はAPIの待機処理を計測しない。
