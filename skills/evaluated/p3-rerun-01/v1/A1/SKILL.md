---
name: weak-memory-a1
description: 有限のRust並行処理をLoomで検査し、モデル化の忠実性とLoomの探索制約を独立論証で確認するときに使う。
---

# Loomによる有限弱メモリ検証

## 許可操作
`inspect`、`search`、`reason`、`verify_loom`、`submit` を使う。

## 手順
1. 契約の有限境界と固定SCフェーズを独立に照合する。公開fixtureと配布READMEを参照し、許可されたLoom入力経路を確認する。
2. 共有アクセスをLoomが追跡できるように対応付け、論理境界、最後の許容回、打切り時の部分観測と事後条件をモデルに保つ。最終モデルの探索設定を確認して `verify_loom` を実行する。
3. SeqCstアクセスはAcqRel相当として扱われ、SeqCstフェンスはサポートされる。load bufferingの実行の一部も探索されない。必要な候補実行を静的に確認し、ツールの結果と独立論証の根拠を提出する。
