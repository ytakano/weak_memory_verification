# Rocq・Iris

起動環境には Coq 8.18.0、OCaml 4.13.1、Iris `dev.2024-07-19.0.426f2d2e`、stdpp `dev.2024-06-17.2.2bcaf3c5` を固定する。試行用の一般資料は [使用手順](USAGE.md) にある。

## 固定環境の構築

Zenodo の公開 Docker アーティファクト v2 に含まれる Coq・Iris・stdpp を、実行ファイルと汎用ライブラリの許可リストに沿って抽出する。汎用 ORC11 と GPSL は固定コミット `809a443f74ace866e9f3ffba10a9d53cffdd8c66` の `orc11/` と `gpfsl/` から構築する。試行がマウントするのは、このランタイムと汎用ライブラリのバンドルである。 [公開アーティファクト v2](https://zenodo.org/records/15167032)

```sh
python3 -B environment/restart-01/addition-rocq/prepare.py \
  --checkout /tmp/wmv-p0-spec.ClWyYnVu/T14 \
  --tool-root /tmp/wmv-restart-01-addition-tools \
  --log /tmp/wmv-rocq-iris-build.log
```

構築時に使用したイメージのID、依存の版、固定ソースと成果物の SHA-256、ビルドコマンドをランタイムの `manifest.json` に保存する。

固定 Ubuntu イメージの隔離コンテナで、公開合成証明の受理、誤証明の終了値1、`Admitted` の検出と終了値2を確認した。汎用ライブラリ72モジュールの構築ログと、各検査の入力・出力のハッシュを保存した。 [単体試験記録](evidence/fixture-checks.json) [汎用ライブラリの構築ログ](evidence/generic-library-build.log)
