# 初回実装 タスクリスト（tasklist.md）

> **作業単位**：`.steering/20261226-initial-implementation/`  
> **参照**：`requirements.md`、`design.md`、`docs/development-guidelines.md`

---

## 1. 環境・ツール設定
- [ ] `pyproject.toml` に `[tool.ruff]`・`[tool.mypy]`・`[tool.pytest.ini_options]` 設定を追記する

## 2. Domain 層（`src/domain/`）と単体テスト
- [ ] `src/domain/models.py`（`HourlyRecord` 値オブジェクト）を実装する
- [ ] `src/domain/services/monthly_aggregator.py`（月次集計・厳密完全月判定・除外理由分類）を実装する
- [ ] `src/domain/services/baseline_calculator.py`（同月基準レンジ・中央値差比率）を実装する
- [ ] `src/domain/services/continuous_calculator.py`（連続全暦月・直近 12 か月合計）を実装する
- [ ] `src/domain/services/daily_calculator.py`（日次集計・完全日判定・期間内 `missing_days`・上位 `N` 日平均）を実装する
- [ ] `src/domain/services/annual_calculator.py`（年間合計・明示的 `year - 1` 参照の年間／月別前年比）を実装する
- [ ] `tests/domain/` に単体テスト（正常系・うるう年・1 年のみ・12 か月未満・中間年欠損・不完全日／期間外日・完全日 `top_n` 未満）を実装・通過させる

## 3. Application 層（`src/application/`）と単体テスト
- [ ] `src/application/dto.py`（不変 DTO 一式：`RawFileInput`, `AnalysisResult` 等）を実装する
- [ ] `src/application/ports.py`（`CsvSchemaConfig`, `ParsedFileData`, `CsvParserPort`, `TimeSeriesMergerPort`）を実装する
- [ ] `src/application/use_cases/analyze_solar_data.py`（`AnalyzeSolarDataUseCase`）を実装する
- [ ] `tests/application/` にモックポートを用いた単体テスト（全件正常・一部除外・全件失敗・空入力）を実装・通過させる

## 4. Infrastructure 層（`src/infrastructure/ingestion/`）と単体テスト
- [ ] `src/infrastructure/ingestion/csv_parser.py`（`PandasCsvParser`：`utf-8-sig`・拡張子・空・必須列・日時・数値/NaN/負値検証）を実装する
- [ ] `src/infrastructure/ingestion/time_series_merger.py`（`LastWinsTimeSeriesMerger`：ファイル名昇順・重複後勝ち・日時昇順）を実装する
- [ ] `tests/infrastructure/` に単体テスト（BOM・CSV 以外・列不足・Shift_JIS・空ファイル・日時/数値不正・投入順逆転による順序不変性・年またぎ）を実装・通過させる

## 5. Presentation 層（`src/presentation/`）と単体テスト
- [ ] `src/presentation/state.py`（`DashboardState`）を実装する
- [ ] `src/presentation/presenters/formatters.py`（数値・比率フォーマット、±20% 飽和ヒートマップ配色）を実装する
- [ ] `src/presentation/presenters/chart_options.py`（B(a) / C / D 左 / D 右の ECharts オプション構築、12 か月未満右軸 `show: False` 対応）を実装する
- [ ] `tests/presentation/` に `presenters/` 純粋関数の単体テストを実装・通過させる
- [ ] `src/presentation/components/styles.py`（補助 CSS・配色定数）を実装する
- [ ] `src/presentation/components/upload_area.py`（エリア A：非表示 `ui.upload`・D&D・フォルダ選択・使い方案内 CR-10・常時警告・エラー）を実装する
- [ ] `src/presentation/components/monthly_comparison.py`（エリア B：基準レンジ図＋`ui.element('table')` ヒートマップ・天候注意書き CR-12・除外月折りたたみ CR-7）を実装する
- [ ] `src/presentation/components/continuous_chart.py`（エリア C：二軸グラフ・系列切替・12 か月未満注記）を実装する
- [ ] `src/presentation/components/daily_drilldown.py`（エリア D：日別棒グラフ・補助指標推移・欠損注記・選択解除）を実装する
- [ ] `src/presentation/components/annual_table.py`（エリア E：年別・月別数値・前年比テーブル）を実装する
- [ ] `src/presentation/pages/dashboard.py`（`@ui.page('/')`・`@ui.refreshable` 分割・`run.io_bound`＋`client.is_deleted` ガード）を実装する

## 6. Composition Root・統合テスト・品質チェック
- [ ] `app/main.py`（Composition Root・`timeout_graceful_shutdown=1` 設定）を実装する
- [ ] `tests/conftest.py` および `tests/integration/test_analyze_e2e.py`（人工複数年 CSV による E2E およびローカル `data/` 実データ検証テスト）を実装・通過させる
- [ ] 品質ゲート 4 コマンドをすべて実行しエラー 0 件を確認する
  - `uv run ruff check src tests app`
  - `uv run ruff format --check src tests app`
  - `uv run mypy src tests app`
  - `uv run pytest`
- [ ] `tasklist.md` のチェックリストを完了状態へ更新し、Edge 実機確認手順とともに完了報告する

---

## 完了条件
- 上記全タスクが完了し、品質ゲート 4 コマンドがすべてエラー 0 件で通過していること。
- `docs/architecture.md` の依存方向ルール（`domain` の外部依存ゼロ、`presentation` での `pandas` ゼロ）に違反がないこと。
