---
name: weak-memory-a3
description: Dartagnanで有限プログラムを配布RC11 CATの下で検査し、入力変換、ループ展開と対象propertyを確認するときに使う。
---

# Dartagnanによる有限弱メモリ検証

## 許可操作
`inspect`、`search`、`reason`、`verify_dartagnan`、`submit` を使う。

## 手順
1. 有限契約と固定SCフェーズを独立に照合する。公開fixtureと配布READMEを参照し、入力経路、変換後の形式、配布CATと整合するターゲット、propertyを確認する。
2. 待機・再試行・終了状態の読取りを契約どおりに扱い、上限での成功と打切り時の観測を保つ。論理回数と変換後の各ループの実効展開を照合して `verify_dartagnan` を実行する。
3. FAILの違反property、PASSの完全展開、UNKNOWNの展開不足を配布資料に沿って解釈する。独立したRC11論証と、実行が完了した範囲の根拠を提出する。
