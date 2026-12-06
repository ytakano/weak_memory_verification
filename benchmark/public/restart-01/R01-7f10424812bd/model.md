# ORC11の有限入力

各主体のプログラム順、atomic access、Fence、内部ステップに、固定形式化のORC11のステップ規則を適用する。以下で指定した制限の下で元定義を展開する。共有変数に対する一括処理として各APIを扱わない。Rocq上でモデルを読む場合、順序指定は `model.json` を参照する。 [RCUのコード](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/gpfsl-examples/smr/rcu/code.v) [ORC11定義](https://github.com/kaist-cp/relaxed-memory-separation-logic/tree/809a443f74ace866e9f3ffba10a9d53cffdd8c66/orc11)

## Guardとクライアント

readerのguardは初期状態に登録済み。退役内部guardのslotは `slot_new` で作り、`slot_bag_push_slot_loop` の元定義に従って公開する。slotのinactive値は−1。どちらのguardも `rcu_guard_activate` でglobal epochをRelaxedで読み、`activate_loop` でその値を `slot_set` のRelease storeで登録する。`activate_fence` が `seq_cst` なら、その位置に `FenceSC` を置く。`none` なら、同じ位置をメモリとthread viewを変えない値の評価1ステップとする。続くRelaxed readで同じepochが得られればactivateを完了し、異なれば得た値で再試行する。readerのdeactivateと内部guardのdropは、元定義どおり `slot_unset` のRelease storeを実行する。 [Slot実装](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/gpfsl-examples/smr/code_slot_bag_onat.v)

クライアントの共有対象の確認はAcquire loadとし、切離しは同じ位置へのRelease storeとする。activateを完了したreaderが対象を読み、`Guard_protected'` の登録・世代・未退役の前提を満たしてアクセスする場合に、アクセス権取得を観測する。外部契約に従い、利用を終えたreaderは `Guard_acc'` に対応してアクセスを返す。deactivateには更新済みguardが必要である。入力のアクセス権はdelete観測と独立したゴースト状態で表し、delete遷移を無効にする条件には使わない。 [Base spec](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/gpfsl-examples/smr/rcu/base_spec.v#L143-L178)

## 退役と回収

`rcu_domain_retire` は追加したguardをactivateし、slotをAcquireで読んだepochを対象の退役記録に設定する。`retired_list_push` でRelaxed head load、private nextの書込み、Release CASを実行し、内部guardをdropする。slot bagとretired listの初期化、immutable link、private record、解放は固定定義に従う。 [Retired list実装](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/gpfsl-examples/smr/code_retired_list.v)

`try_advance` はglobal epochをRelaxedで読み、SC fenceを実行してからbagのheadと各slot値をAcquireで読む。inactiveまたは読取りepochと同じslotだけを走査した場合に1つ先のepochをRelease CASで書く。他のepochのactive slotがあれば読取りepochを返す。epochを書く主体は1人なので、現在値と合わないCASでは書き込まないという元定義の条件も保つ。続く `retired_list_pop_all` のAcquire exchangeでretired listを切り離す。取り出した記録のepochと比較し、取得epochが退役epoch＋3未満なら同じ記録をpushし直す。以上なら対象deleteと記録の解放を観測する。 [回収の固定定義](https://github.com/kaist-cp/relaxed-memory-separation-logic/blob/809a443f74ace866e9f3ffba10a9d53cffdd8c66/gpfsl-examples/smr/rcu/code.v#L23-L84)

付属の逐次確認は、境界内の正常な操作列を一つ点検する。参照判定では、上記のORC11定義、クライアント前提、境界を満たす実行を対象にする。
