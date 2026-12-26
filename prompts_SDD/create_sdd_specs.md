# 指示：永続的ドキュメント（`docs/`）の作成

## 目的
`GEMINI.md` のプロジェクトルールに従い、UX 5段階モデルおよび事前検証の成果物を統合して、`docs/` 配下の永続的ドキュメント一式を作成する。

## 入力ドキュメント・参照コード
- `GEMINI.md`（ドキュメント分類・作成順序・承認ルール・図表ルールの基準）
- `ux/` 配下の成果物（`scope-requirements.md`、`information-architecture.md`、`design-mock.html` 等）
- `notebook/` 配下の成果物
  - 検証レポート：`backend-validation-report.md`、`frontend-validation-report.md`
  - 検証コード：`backend_validation.ipynb`、`nicegui_spike.py`
- `README.md`、`pyproject.toml`

## 必須の設計方針（各ドキュメントへ必ず反映すること）
1. **クリーンアーキテクチャの採用**
   - 層構造と依存方向（外側 → 内側）を明確に定義し、ドメイン層が UI フレームワークや外部 I/O に依存しない設計とする。
2. **フロントエンドとバックエンドの疎結合**
   - フロントエンド（NiceGUI）は状態保持・イベント処理・表示変換に専念させ、データ検証・集計・業務ロジックはバックエンド側へ完全に分離する。
   - 両者の接続は明確なデータ契約（DTO）とユースケース呼び出し境界のみに限定し、将来的にバックエンドを API 化・別プロセス化してもコアロジックを再利用できる構成とする。
3. **事前検証コードの流用方針**
   - `notebook/backend_validation.ipynb`（コアロジック）および `notebook/nicegui_spike.py`（NiceGUI の描画・イベント・非同期制御パターン）の知見・実装は、**クリーンアーキテクチャの責務分離・依存ルールを維持できる範囲で積極的に流用する**方針を明記する（層をまたぐ密結合な流用は禁止）。

## 作成ルールと制約
- **構成・手順の厳守：** 出力ファイル（`docs/` の 6 ファイル）、記載項目、図表ルール（Mermaid 記法推奨・必要最小限）はすべて `GEMINI.md` に従う。
- **過剰記述の回避：** テンプレート項目を形式的に埋めず、本プロジェクトに不要な項目（例：永続化なし前提における DB の ER 図など）は「対象外（理由）」と簡潔に記す。
- **重複禁止（SSOT）：** 同じ仕様を複数ファイルへ重複記載せず、定義元を 1 ファイルに決めて他からは参照する。
- **検証結果の確実な反映：** `notebook/` の両検証レポートで確定した仕様・制約・申し送り事項・委譲テストケースを、該当するドキュメントへ漏れなく落とし込む。
- **コーディング・ライブラリ規約：** 型ヒントと Google スタイルの Docstring を標準とする。開発用ライブラリ（`pytest` / `ruff` 等）の追加が必要な場合は勝手にインストールせず提案する。

## 進め方（1 ファイルごとの承認ゲート）
`GEMINI.md` の手順どおり、以下の順で **1 ファイルずつ** 作成する。

1. `docs/product-requirements.md`
2. `docs/functional-design.md`
3. `docs/architecture.md`
4. `docs/repository-structure.md`
5. `docs/development-guidelines.md`
6. `docs/glossary.md`

- **重要：** 1 ファイルを作成するごとに必ず作業を止め、要点と確認ポイントを簡潔に提示してユーザーの承認を得ること。承認前に次のファイルへ進まない。
- 全 6 ファイルの承認完了後、次工程（`.steering/[YYYYMMDD]-initial-implementation/` の作成）へ進むかユーザーに確認する。