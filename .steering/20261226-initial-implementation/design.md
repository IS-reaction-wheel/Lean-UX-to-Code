# 初回実装 設計書（design.md）

> **作業単位**：`.steering/20261226-initial-implementation/`  
> **参照正本**：`docs/functional-design.md`、`docs/architecture.md`、`docs/repository-structure.md`、`docs/development-guidelines.md`

---

## 1. 実装アプローチ

依存方向（外側 → 内側）に従い、**内側の層からボトムアップ**で実装と単体テストを積み上げる。

1. **ツール設定（`pyproject.toml`）**：`ruff` / `mypy` / `pytest` の設定を先に整備し、以降の全ステップで即座に検証可能にする。
2. **Domain 層（`src/domain/`）**：標準ライブラリのみで値オブジェクトと 5 つの集計サービスを実装し、境界ケース（うるう年・中間年欠損・不完全月／日・1 年分のみ等）を単体テストで確定させる。
3. **Application 層（`src/application/`）**：不変 DTO 契約、汎用取り込みポート（`Protocol`）、および `AnalyzeSolarDataUseCase` を実装し、モックポートで一部除外・全件失敗・空入力を単体テストする。
4. **Infrastructure 層（`src/infrastructure/ingestion/`）**：`PandasCsvParser`（`utf-8-sig`・各種異常検知）と `LastWinsTimeSeriesMerger`（ファイル名昇順＋後勝ち）を実装し、異常系・順序不変性を単体テストする。
5. **Presentation 層（`src/presentation/`）**：
   - まず NiceGUI 非依存の `presenters/`（`formatters.py`, `chart_options.py`）と `state.py` を実装・単体テストする。
   - 次に `components/`（エリア A〜E）と `pages/dashboard.py` を実装する（`notebook/nicegui_spike.py` の確定パターンを責務分離して移植）。
6. **Composition Root（`app/main.py`）＆ 統合テスト（`tests/integration/`）**：DI 組み立てを行い、E2E 統合テストと品質ゲート 4 コマンドをすべて通過させる。

---

## 2. コンポーネント・モジュール詳細設計

### 2.1 Domain 層（`src/domain/` — Python 標準ライブラリのみ）

| モジュール | 主な型・関数 | 責務 |
|:---|:---|:---|
| `models.py` | `HourlyRecord(timestamp: datetime, kwh: float)` | 1 時間単位の発電量レコード（`frozen=True`）。 |
| `services/monthly_aggregator.py` | `MonthlyRawSummary`, `ExcludedMonthInfo`, `aggregate_monthly(records)` | `(year, month)` ごとに合算し、`実時間数 == 暦日数 × 24` で完全月判定。不完全月の除外理由（開始途中／途中まで／欠損時間あり）を分類する。 |
| `services/baseline_calculator.py` | `MonthlyBaselineInfo`, `calculate_baselines(monthly)`, `calculate_diff_ratios(monthly, baselines)` | 全年完全月（対象年含む）から月別 `min/med/max/n_years` を算出（`n_years >= 2` で成立）。各完全月の基準中央値差比率を計算する。 |
| `services/continuous_calculator.py` | `ContinuousSeriesPoint`, `calculate_continuous_series(monthly)` | 最小年月〜最大年月の全暦月を生成し、連続 12 か月すべて完全月の場合のみ `rolling_12m_kwh` を算出する。 |
| `services/daily_calculator.py` | `DailyMonthInfo`, `AuxMetricInfo`, `calculate_daily_and_aux(records, monthly, start_date, end_date, top_n_days=5)` | `実時間数 == 24` で完全日判定。不完全日・欠損日・期間外日は `None` とし、期間内の欠損・不完全日のみ `missing_days` へ格納。完全月かつ完全日 `>= top_n_days` の月のみ上位 `N` 日平均を算出する。 |
| `services/annual_calculator.py` | `AnnualSummaryInfo`, `calculate_annual_summaries(monthly)`, `calculate_monthly_yoy(monthly)` | 12 か月完全年のみ年間合計を算出。年間・月別ともに明示的に `year - 1` を参照し、双方完全かつ前年 > 0 のみ前年比を算出する。 |

### 2.2 Application 層（`src/application/` — Domain 層＋標準ライブラリのみ）

| モジュール | 主な型・メソッド | 責務 |
|:---|:---|:---|
| `dto.py` | `RawFileInput`, `FileValidationResult`, `PeriodMeta`, `MonthlyRecord`, `MonthlyBaseline`, `ExcludedMonth`, `ContinuousPoint`, `DailyMonthDetail`, `AuxMetricPoint`, `AnnualSummary`, `AnalysisResult` | `docs/functional-design.md` §3.2 準拠の不変 DTO 契約（すべて `@dataclass(frozen=True)`）。 |
| `ports.py` | `CsvSchemaConfig`, `ParsedFileData`, `CsvParserPort(Protocol)`, `TimeSeriesMergerPort(Protocol)` | 汎用 CSV 検証・結合の抽象インターフェース。別 PJ での差し替え境界。 |
| `use_cases/analyze_solar_data.py` | `AnalyzeSolarDataUseCase(parser, merger).execute(raw_files, top_n_days=5) -> AnalysisResult` | 全ファイルの検証結果を集約し、正常 0 件なら `status="error"`、一部除外ありなら `status="partial"`、全件正常なら `status="ok"` としてドメインサービスを呼び出し `AnalysisResult` を構築する。 |

### 2.3 Infrastructure 層（`src/infrastructure/ingestion/` — 汎用・別 PJ 流用単位）

| モジュール | 主なクラス | 責務 |
|:---|:---|:---|
| `csv_parser.py` | `PandasCsvParser`（`CsvParserPort` 実装） | 拡張子 `.csv` チェック、`utf-8-sig` デコード、空ファイルチェック、必須列チェック、`pd.to_datetime(..., format=schema.datetime_format)`、数値変換・NaN・負値チェックをファイル単位で実行し、異常時は原因（`cause`）と対処（`fix`）を返す。 |
| `time_series_merger.py` | `LastWinsTimeSeriesMerger`（`TimeSeriesMergerPort` 実装） | 正常ファイル群を**ファイル名昇順**でソートして結合し、同一日時の重複は後勝ち（`keep="last"`）で排除・日時昇順整列した `list[HourlyRecord]` を返す。 |

### 2.4 Presentation 層（`src/presentation/` — NiceGUI + 純粋表示変換）

| モジュール | 主な要素 | 責務 |
|:---|:---|:---|
| `state.py` | `DashboardState` | `@ui.page('/')` スコープの画面状態（`result`, `is_loading`, `last_error`, `focus_year`, `selected_ym`, `active_tab`, `show_monthly_series`, `show_rolling_12m`）。 |
| `presenters/formatters.py` | `format_kwh`, `format_diff_ratio`, `format_yoy_ratio`, `heatmap_cell_color` | 数値・比率フォーマットおよび ±20% 飽和の発散配色計算（NiceGUI 非依存・`pytest` 対象）。 |
| `presenters/chart_options.py` | `build_chart_a_options`, `build_chart_c_options`, `build_chart_d_daily_options`, `build_chart_d_aux_options` | 各 ECharts チャートのオプション辞書生成（`:formatter` / `:min` / `scale: true` / 12 か月未満時の右軸 `show: False` 切替を含む。NiceGUI 非依存・`pytest` 対象）。 |
| `components/styles.py` | `CUSTOM_HEAD_HTML`, 配色定数 | `.hatch` / `.num` 補助 CSS とデザインモック準拠のカラー定数。 |
| `components/upload_area.py` | `render_upload_area(...)` | エリア A：非表示 `ui.upload(max_file_size=10MB)` への D&D・ファイル・フォルダ選択（`webkitdirectory`）単一合流、Empty 大型枠／Ready 1 行バー、使い方案内（CR-10 確認ダイアログ補足）、一部除外の常時警告バー、エラー通知。 |
| `components/monthly_comparison.py` | `render_monthly_comparison(...)` | エリア B：45:55 レイアウト。B(a) `ui.echart` 基準レンジ図＋B(b) `ui.element('table')` ヒートマップ表、天候注意書き（CR-12）、除外月折りたたみ（CR-7）。 |
| `components/continuous_chart.py` | `render_continuous_chart(...)` | エリア C：全期間月次＋直近 12 か月合計の二軸グラフ、系列表示切替、12 か月未満注記、`selected_ym` 縦線強調。 |
| `components/daily_drilldown.py` | `render_daily_drilldown(...)` | エリア D：選択月の日別棒グラフ（上位 5 日強調・欠損／不完全日注記）＋補助指標の年別推移（補助指標特化注記）＋［選択解除］ボタン。 |
| `components/annual_table.py` | `render_annual_table(...)` | エリア E：年別合計・完全月数・年間前年比テーブルおよび月別数値・前年比一覧。 |
| `pages/dashboard.py` | `register_dashboard_page(use_case)` | `@ui.page('/')` 登録、`DashboardState` 生成、`@ui.refreshable` 分割描画、非同期 `run.io_bound`＋`if not client.is_deleted: with client:` ガード。 |

### 2.5 Composition Root（`app/main.py`）
- リポジトリルートを `sys.path` へ安全に追加したうえで、`PandasCsvParser`・`LastWinsTimeSeriesMerger` を `AnalyzeSolarDataUseCase` へ注入し、`register_dashboard_page(use_case)` を呼び出して `ui.run(title="太陽光発電量チェッカー", host="127.0.0.1", port=8080, reload=False, timeout_graceful_shutdown=1)` で起動する。

---

## 3. ツール設定の変更設計（`pyproject.toml`）

既存の依存関係は変更せず、以下のツール設定セクションを `pyproject.toml` 末尾へ追記する。
- `[tool.ruff]`：`target-version = "py312"`, `line-length = 100`、`[tool.ruff.lint]` に `select = ["E", "F", "I", "UP", "B"]`
- `[tool.mypy]`：`python_version = "3.12"`, `disallow_untyped_defs = true`, `warn_return_any = true`, `warn_unused_ignores = true`, `explicit_package_bases = true`
- `[tool.pytest.ini_options]`：`testpaths = ["tests"]`, `pythonpath = ["."]`

---

## 4. 影響範囲の分析

| 区分 | 対象パス | 影響内容 |
|:---|:---|:---|
| 新規作成 | `src/**`, `app/main.py`, `tests/**` | アプリケーション本体・起動スクリプト・自動テスト一式を新規実装 |
| 軽微更新 | `pyproject.toml` | `ruff` / `mypy` / `pytest` の設定セクション追記のみ（依存変更なし） |
| 変更なし | `docs/`, `ux/`, `notebook/`, `data/` | 参照専用・既存資産へは一切変更を加えない |
