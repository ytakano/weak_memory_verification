# B005

検証する性質は、claimが取得を返す場合、値は事前にpublishの成功によってslab listへ移されたindexであり、取得時にそのindexはlistから除かれること。空の観測を許容する。

原実装はCxlallocの固定コミット `eba659a27ebd580cc72069dfb0bce625ef0580ca`。単一host、cache-coherentな共有領域、障害なしの有限契約。pushするactor 1体とpopするactor 1体がそれぞれ1回の試行を行う。初期listは空で、1個のslabをpush側が所有する。呼出し側がcontextのthread IDの一意性を保ち、IDごとに初回のversionだけを用いる。indexは非0、再利用なし。

 `Global::{push,pop}` の1要素batchで、単一の64-bit head内にID・version・indexを分離して符号化する。これは有限値の写像で、 `ribbit` の原版ビット配置とは別の表現。 `Detectable::update` のAcquire初回load、linkのRelaxed load/store、全幅strong CAS 1回と成功AcqRel・失敗Acquireを保存する。この境界では同じ値の再公開が発生しない。試行回数上限のためCAS失敗後の再試行は打切りとして扱う。

参照はRustのatomic契約に対応づけたRC11の同一host断片。log、flush、fence、他contextのhelpは障害からの回復とhost間可視性の契約に依存するため、この有限入力の判定範囲から外す。共有領域の所有権と寿命は呼出し契約に従う。CXL固有の可視性、永続性、crash/recovery、FPGA命令については別のケースで参照モデルを固定する。

[slab list](https://github.com/nwtnni/cxlalloc/blob/eba659a27ebd580cc72069dfb0bce625ef0580ca/cxlalloc/src/slab/stack.rs#L91-L154) · [更新の同期](https://github.com/nwtnni/cxlalloc/blob/eba659a27ebd580cc72069dfb0bce625ef0580ca/cxlalloc/src/cas.rs#L13-L109)
