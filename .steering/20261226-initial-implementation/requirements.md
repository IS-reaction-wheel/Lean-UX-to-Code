# 初回実装 要求定義書（requirements.md）

> **作業単位**：`.steering/20261226-initial-implementation/`  
> **参照正本**：`docs/product-requirements.md`、`docs/functional-design.md`、`docs/architecture.md`、`docs/repository-structure.md`、`docs/development-guidelines.md`、`docs/glossary.md`

---

## 1. 今回の作業の目的・スコープ

永続的ドキュメント（`docs/`）および事前検証成果物（`notebook/backend_validation.ipynb`・`notebook/nicegui_spike.py`）に基づき、太陽光発電データ可視化アプリケーションの初回実装を完了させる。

### 実装対象範囲
1. **クリーンアーキテクチャ 4 層（`src/`）と起動エントリポイント（`app/main.py`）の実装**
   - `Domain` 層：太陽光発電ドメイン値オブジェクト・月次／基準レンジ／連続時系列・12 か月合計／日次・補助指標／年別・前年比の集計サービス（標準ライブラリのみ）。
   - `Application` 層：不変 DTO 契約、汎用 CSV 解析・結合ポート（`Protocol`）、`AnalyzeSolarDataUseCase`。
   - `Infrastructure` 層：汎用 CSV 検証・デコード（`utf-8-sig`）・結合（ファイル名昇順＋後勝ち）の具体実装（`src/infrastructure/ingestion/`）。
   - `Presentation` 層：画面状態（`DashboardState`）、NiceGUI 非依存の純粋表示変換（`presenters/`）、エリア A〜E コンポーネント（`components/`）、`@ui.page('/')` ページ（`pages/dashboard.py`）。
   - `app/main.py`：Composition Root（DI 組み立てと `ui.run(..., reload=False, timeout_graceful_shutdown=1)`）。
2. **自動テスト一式（`tests/`）の実装**
   - `docs/development-guidelines.md` §4.2 の委譲テストケース（異常系・人工境界・プレゼンター境界）および統合テストを網羅する。
3. **開発ツール設定の整備（`pyproject.toml`）**
   - `ruff` / `mypy` / `pytest` の基本設定を `pyproject.toml` へ追加し、品質ゲート 4 コマンドを安定稼働させる。

### 対象外（スコープ外）
- `docs/product-requirements.md` §6.3 に記載されたスコープ外項目（DB 永続化、外部気象連携、消費量・売電量・買電量の集計等）。
- `notebook/`・`ux/` の既存ファイルの変更。

---

## 2. 対象ユーザーストーリー・機能要件

- **ユーザーストーリー**：`US-1` 〜 `US-6`（`docs/product-requirements.md` §4）
- **機能要件**：`FR-1` 〜 `FR-12`（Must・Should すべて初回実装に含める）
- **コンテンツ要件**：`CR-1` 〜 `CR-12`（フォルダ選択時のブラウザ確認ダイアログ補足・天候注意書き・除外月注記・エラー原因／対処を含む）

---

## 3. 受け入れ条件

1. **機能受け入れ条件**：`docs/product-requirements.md` §7 の `AC-1` 〜 `AC-7` をすべて満たすこと。
2. **自動品質ゲートの全通過**：以下 4 コマンドがすべてエラー 0 件で完了すること。
   - `uv run ruff check src tests app`
   - `uv run ruff format --check src tests app`
   - `uv run mypy src tests app`
   - `uv run pytest`
3. **実データ非依存テスト**：`data/` が存在しない環境でも単体テストが全件成功し、ローカルに `data/dataOutput_2018.csv`〜`2026.csv` が存在する場合は実データ結合テストも検証・成功すること。
4. **ローカル実機確認準備**：`uv run python app/main.py` で正常起動し、Microsoft Edge 上で手動確認できる状態であること。

---

## 4. 制約事項

- `docs/architecture.md` §1.2 の依存方向ルール（外側 → 内側、`domain` の外部依存禁止、`presentation` での `pandas` 禁止）を厳守すること。
- `notebook/` 配下からの直接 `import` は禁止し、検証済み知見・ロジックは責務分離したうえで `src/` へ再構成すること。
- 既存の `pyproject.toml` 依存ライブラリのみを使用し、新たなライブラリの無断追加を行わないこと。
- Git の書き込み操作（`commit` 等）は自動実行しないこと。
