# 機能設計書（Functional Design）

> **ドキュメントの位置づけ（SSOT）**  
> 本書は、本アプリケーションの「**システム構成・機能アーキテクチャ・データモデル（DTO 契約）・コアロジック仕様・コンポーネント設計・画面状態遷移・ユースケース／将来 API 境界**」を定義する正本（Single Source of Truth）である。  
> 要求・受け入れ条件は `docs/product-requirements.md`、技術スタック・クリーンアーキテクチャの依存ルール詳細は `docs/architecture.md`、ファイル配置は `docs/repository-structure.md` を参照すること。

---

## 1. システム構成図

本アプリケーションはローカル PC 上で単一の Python プロセス（NiceGUI / FastAPI / uvicorn）として動作し、データベースや外部 API を持たないステートレス構成である。  
ただし**フロントエンド（Presentation 層）とバックエンド（Application / Domain / Infrastructure 層）は明確な DTO 契約とユースケース境界で疎結合に分離**する。

```mermaid
flowchart LR
    subgraph Browser["ブラウザ（Microsoft Edge / PC）"]
        UI_View["Vue 3 + Quasar + Tailwind CSS\nApache ECharts"]
    end

    subgraph Process["ローカル Python プロセス（NiceGUI / FastAPI / uvicorn）"]
        subgraph Frontend["Presentation 層（NiceGUI UI）"]
            Page["@ui.page('/')\nDashboardState（タブ独立）"]
            Comp["UI コンポーネント（エリア A〜E）\n@ui.refreshable"]
            Presenter["純粋表示変換\n（ECharts オプション・色計算）"]
        end

        subgraph Boundary["ユースケース境界（DTO 契約のみ）"]
            UC["AnalyzeSolarDataUseCase\n（run.io_bound で非同期実行）"]
        end

        subgraph Backend["バックエンド（汎用 I/O + 固有ドメイン）"]
            Ingest["汎用 CSV 検証・結合\n（差し替え可能な結合器）"]
            Domain["太陽光発電ドメイン集計\n（月次・基準・12M・日次・補助・年別）"]
        end
    end

    UI_View <-->|"WebSocket (イベント / 差分更新)"| Page
    UI_View -->|"HTTP POST multipart (CSV)"| Page
    Page --> Comp
    Comp --> Presenter
    Page -->|"list[RawFileInput]"| UC
    UC -->|"AnalysisResult (不変DTO)"| Page
    UC --> Ingest
    UC --> Domain
```

---

## 2. 機能ごとのアーキテクチャ

### 2.1 汎用領域と固有領域の分離
`ux/information-architecture.md` §2（OOUI）および FR-1〜3 の再利用要件に基づき、バックエンド機能を「**汎用データ取り込み領域**」と「**太陽光発電固有の分析領域**」に明確に分離する。

| 機能領域 | 責務 | 発電量ドメイン知識 | 流用元・方針 |
|:---|:---|:---|:---|
| **汎用 CSV 取り込み・結合**（FR-1〜3, FR-6） | バイト列の拡張子・サイズ・文字コード（`utf-8-sig`）・必須列・日時・数値検証、ファイル名昇順ソート、差し替え可能な結合戦略（Strategy）による重複排除・時系列整列 | **持たない**（列名・結合ルールは設定／差し替えインターフェースで注入） | `notebook/backend_validation.ipynb` の検証・結合ロジックをインターフェース化して流用 |
| **太陽光発電ドメイン集計**（FR-4, 5, 7〜9, 11, 12） | 結合済み時系列からの月次集計・完全月判定・同月基準レンジ・基準差・連続時系列・直近 12 か月合計・日次集計・完全日判定・補助指標（上位 N 日平均）・年別数値・前年比の算出 | **持つ**（純粋なドメインルール。UI・I/O に非依存） | `notebook/backend_validation.ipynb` の確定アルゴリズムをドメインサービスへ再構成して流用 |
| **プレゼンテーション・UI**（エリア A〜E, FR-10） | ブラウザからのファイル受領、`run.io_bound` による非同期ユースケース実行、画面状態（`selected_ym`, `focus_year`, `active_tab`）の保持、ECharts オプション構築・ヒートマップ色計算・エラー／警告表示 | **表示変換のみ**（集計・検証ロジックは一切持たない） | `notebook/nicegui_spike.py` の描画・イベント・非同期制御パターンをコンポーネント分割して流用 |

### 2.2 コアロジック計算定義・境界判定ルール（確定仕様）
`notebook/backend-validation-report.md` §4.1 で確定したバックエンドの計算仕様を以下に定義する。

| 処理 | 計算定義・境界ルール |
|:---|:---|
| **CSV 検証・読み込み** | 拡張子 `.csv` チェック、文字コード `utf-8-sig` デコード、空ファイルチェック、必須列（`データ日時`, `発電量(kwh)`）存在チェック、日時書式 `%Y/%m/%d %H:%M` パース、発電量の数値変換・NaN/負値チェックをファイル単位で実行。不正ファイルは原因（`cause`）と対処（`fix`）を付与して除外する。 |
| **複数 CSV 結合** | 正常ファイルを**ファイル名昇順**にソートして結合し、同一日時の重複は**後勝ち（`keep="last"`）**で排除して日時昇順に整列する（ブラウザ投入順の不定性を排除）。 |
| **月次集計・完全月判定** | `(year, month)` ごとに `kwh` を合算。**`実時間数 == 暦日数 × 24` かつ NaN なし**を完全月（`complete = True`）とする。不完全月の `exclude_reason` は、月初 `00:00` より後開始かつ途中欠損なし＝「開始途中」、月末 `23:00` より前終了かつ途中欠損なし＝「途中まで」、それ以外＝「欠損時間あり」とする。 |
| **同月基準レンジ・差** | 月（1〜12）ごとに全年の完全月（対象年自身を含む）から `min / med / max / n_years` を算出。`n_years >= 2` で基準成立（`has_baseline = True`）、1 年以下は基準不成立（各値 `None`）。各完全月の差は `(kwh - med) / med`（基準成立かつ `med > 0` のみ算出）。 |
| **連続時系列・12 か月合計** | 最小年月〜最大年月の全暦月を欠けなく生成（データなし月は `kwh = None`）。`rolling_12m_kwh` は該当月を末尾とする連続 12 か月が**すべて完全月**の場合のみ合算し、それ以外は `None`。 |
| **日次集計・完全日判定** | 日付ごとに `kwh` を合算。**`実時間数 == 24` かつ NaN なし**を完全日とする。不完全日・欠損日・期間外日は日次配列上で `None` とし、データ対象期間内（`start_date` 〜 `end_date`）の欠損・不完全日のみ日付番号を `missing_days` に格納する。 |
| **補助指標（CR-5）** | 完全月のみ算出（不完全月は `None`）。対象月内の完全日の日別 `kwh` から上位 `N` 日（デフォルト `N = 5`、可変パラメータ）を抽出し算術平均（kWh/日）を算出。有効日数が `N` 未満なら `None`。 |
| **年別数値・前年比** | 年間合計は 12 か月すべて完全月が揃う年のみ算出。年間前年比および月別前年比は行の前後ではなく**明示的に `year - 1` を参照**し、対象年・前年の双方が完全かつ前年 `kwh > 0` の場合のみ `(当年 - 前年) / 前年` を算出する。 |

---

## 3. データモデル定義

### 3.1 ER 図（データベース設計）
**対象外**：本アプリケーションはデータを永続化せず（DB レス・ローカルメモリ完結）、起動・リロードのたびに CSV を読み込む設計のため、RDB のテーブル定義および ER 図は不要とする（`docs/product-requirements.md` §6.3）。

### 3.2 インメモリ・データ契約（DTO モデル）
バックエンド（Application 層）とフロントエンド（Presentation 層）の境界で受け渡す不変（`frozen=True`）データ契約を以下に定義する（`notebook/backend-validation-report.md` §4.2 準拠）。

```mermaid
classDiagram
    class RawFileInput {
        +str name
        +bytes content
    }

    class AnalysisResult {
        +str status  %% "ok" | "partial" | "error"
        +list~FileValidationResult~ files
        +PeriodMeta | None meta
        +list~int~ years
        +list~MonthlyRecord~ monthly
        +list~MonthlyBaseline~ baseline
        +list~ExcludedMonth~ excluded_months
        +list~ContinuousPoint~ continuous
        +dict~str, DailyMonthDetail~ daily
        +list~AuxMetricPoint~ aux_metric
        +list~AnnualSummary~ annual
        +str | None error_summary
    }

    class FileValidationResult {
        +str name
        +str status  %% "ok" | "excluded"
        +str | None cause
        +str | None fix
    }

    class PeriodMeta {
        +str period_label
        +tuple~int,int,int~ start_date
        +tuple~int,int,int~ end_date
        +int file_count
        +int valid_file_count
        +int excluded_file_count
        +int record_count
    }

    class MonthlyRecord {
        +int year
        +int month
        +float kwh
        +bool complete
        +float | None diff_ratio
        +float | None yoy_ratio
    }

    class MonthlyBaseline {
        +int month
        +float | None min_kwh
        +float | None med_kwh
        +float | None max_kwh
        +int n_years
        +bool has_baseline
    }

    class ExcludedMonth {
        +int year
        +int month
        +float kwh
        +str exclude_reason
    }

    class ContinuousPoint {
        +str ym
        +float | None kwh
        +bool complete
        +float | None rolling_12m_kwh
    }

    class DailyMonthDetail {
        +list~float | None~ values
        +list~int~ missing_days
        +int top_n
    }

    class AuxMetricPoint {
        +int year
        +int month
        +float | None top_n_avg
        +int valid_days
    }

    class AnnualSummary {
        +int year
        +int complete_months
        +float | None annual_kwh
        +float | None yoy_ratio
    }

    AnalysisResult "1" *-- "*" FileValidationResult
    AnalysisResult "1" *-- "0..1" PeriodMeta
    AnalysisResult "1" *-- "*" MonthlyRecord
    AnalysisResult "1" *-- "0..12" MonthlyBaseline
    AnalysisResult "1" *-- "*" ExcludedMonth
    AnalysisResult "1" *-- "*" ContinuousPoint
    AnalysisResult "1" *-- "*" DailyMonthDetail
    AnalysisResult "1" *-- "*" AuxMetricPoint
    AnalysisResult "1" *-- "*" AnnualSummary
```

#### エラー種別と原因・対処マッピング（CR-11）
| エラー種別 | 検知層 | `cause`（原因の例） | `fix`（対処の例） |
|:---|:---|:---|:---|
| サイズ上限超過（> 10 MB） | Presentation (`ui.upload`) | ファイルサイズが上限（10 MB）を超えています | 1 年単位で出力された発電量 CSV を指定してください |
| CSV 以外のファイル | Infrastructure（検証器） | CSV 以外のファイル形式です | `.csv` 形式のファイルを選択してください |
| フォルダ内 CSV なし | Application（ユースケース） | 読み込み対象の CSV ファイルが見つかりません | CSV が保存されたフォルダまたはファイルを指定してください |
| 文字コード不正 | Infrastructure（検証器） | UTF-8 として読み込めません | スマホアプリから出力した元の CSV（UTF-8 / BOM 付き）を使用してください |
| 空ファイル | Infrastructure（検証器） | データ行が存在しない空のファイルです | データが含まれる CSV ファイルを指定してください |
| 必須列不足 | Infrastructure（検証器） | 必須列（`データ日時`, `発電量(kwh)`）が不足しています | 太陽光発電量の CSV ファイルか確認してください |
| 日時・数値形式不正 | Infrastructure（検証器） | 日時形式（`YYYY/MM/DD HH:MM`）または発電量数値が不正です | 手動編集されていない元の CSV を使用してください |

---

## 4. ユースケース・画面遷移・ワイヤーフレーム

### 4.1 ユースケース図

```mermaid
flowchart LR
    User(("設備所有者"))
    UC1["複数年 CSV を読み込む\n（D&D / フォルダ指定）"]
    UC2["月次発電量を年別比較する\n（基準レンジ / ヒートマップ）"]
    UC3["長期推移を確認する\n（全期間月次 / 12か月合計）"]
    UC4["選択月の日次詳細を確認する\n（日別推移 / 上位5日平均）"]
    UC5["年別数値・前年比を確認する"]

    User --> UC1
    User --> UC2
    User --> UC3
    User --> UC4
    User --> UC5
```

### 4.2 画面状態遷移図
`ux/information-architecture.md` §1・§4 に基づく 1 画面完結の状態遷移を以下に示す。

```mermaid
stateDiagram-v2
    [*] --> Empty: 起動 / リロード
    Empty --> Loading: CSV 投入（D&D / ファイル / フォルダ）
    Loading --> Ready: 全件正常（status="ok"）
    Loading --> ReadyWithWarning: 一部除外（status="partial"）
    Loading --> Empty: 全件失敗（既存結果なし）+ エラー通知
    Loading --> Ready: 全件失敗（既存結果あり）+ エラー通知（既存維持）

    Ready --> Loading: CSV 再投入
    ReadyWithWarning --> Loading: CSV 再投入

    state Ready {
        [*] --> TabC: 既定（全期間連続時系列）
        TabC --> TabD: 月次比較 B で年月を選択
        TabD --> TabC: 選択解除 / タブ切替
        TabC --> TabE: タブ切替（年別数値）
        TabE --> TabC: タブ切替
        TabE --> TabD: 月次比較 B で年月を選択
    }
```

### 4.3 ワイヤーフレーム参照
画面レイアウト・エリア配置（A〜E）および視覚仕様は、上流 UX 工程の成果物を正とする。
- メイン画面（Ready）：`ux/wireframe-01-ready.drawio.svg`
- 状態バリエーション（Empty / Loading / Error / Warning）：`ux/wireframe-02-states.drawio.svg`
- 深掘り（日次ドリルダウン D / 年別数値 E）：`ux/wireframe-03-drilldown.drawio.svg`
- 表層デザインモック：`ux/design-mock.html`（プレビュー：`ux/design-mock.png`）

---

## 5. コンポーネント設計（Presentation 層）

### 5.1 画面状態管理（`@ui.page('/')` スコープ）
グローバル変数は一切使用せず、`@ui.page('/')` のリクエストごとに `DashboardState`（dataclass）を生成する（タブ独立性・リロード初期化の担保）。

| 状態フィールド | 型 | 初期値 | 役割 |
|:---|:---|:---|:---|
| `result` | `AnalysisResult \| None` | `None` | バックエンドから返却された最新の集計結果（全件失敗時は破棄せず維持） |
| `is_loading` | `bool` | `False` | 非同期処理中フラグ（Loading 表示・二重投入防止） |
| `last_error` | `str \| None` | `None` | 全件失敗時またはサイズ超過時のエラー通知メッセージ |
| `focus_year` | `int \| None` | `None` | B(a) で折れ線強調する対象年（既定は最新年） |
| `selected_ym` | `tuple[int, int] \| None` | `None` | 画面全体で共有する単一の選択年月（`None` は未選択） |
| `active_tab` | `Literal["c", "d", "e"]` | `"c"` | 詳細パネルの表示タブ |
| `show_monthly_series` | `bool` | `True` | C の月次系列表示フラグ |
| `show_rolling_12m` | `bool` | `True` | C の直近 12 か月合計系列表示フラグ |

### 5.2 UI コンポーネント構成（エリア A〜E）

| エリア | コンポーネント | 再描画単位 | 主な責務と採用パターン（`frontend-validation-report.md` 確定） |
|:---|:---|:---|:---|
| **A** | `upload_area` | `@ui.refreshable` | ・非表示の `ui.upload(multiple=True, auto_upload=True, max_file_size=10MB)` を保持し、D&D・ファイル選択・フォルダ選択（非表示 `<input webkitdirectory>` → `qRef.addFiles()`）を単一の `on_multi_upload` へ合流。<br>・Empty 時は大型 D&D 枠＋使い方案内（CR-10：フォルダ選択時のブラウザ確認ダイアログ補足を含む）、Ready 時は 1 行コンパクトバー＋読込サマリ（CR-8）を表示。<br>・一部除外時は「結果に欠けがあります」の閉じられない常時警告バーと除外詳細を表示。 |
| **B** | `monthly_comparison` | `@ui.refreshable` | ・**常時表示の主役エリア**（45:55 の 2 カラム構成）。<br>・**B(a) 基準レンジ図**：`ui.echart`（バンド＋中央値破線＋他年散布＋注目年折れ線）。点クリックで `selected_ym` 更新。<br>・**B(b) 年×月ヒートマップ**：`ui.element('table')` + Tailwind + `.on('click')`（XSS 安全）。セル値は kWh 絶対値、背景色は基準中央値との差（±20% 飽和、色覚バリアフリー発散配色）。年ラベルクリックで `focus_year` 切替、セルクリックで `selected_ym` 更新＋D タブへ自動遷移。<br>・下端に天候注意書き（CR-12）と除外月の折りたたみ注記（CR-7）を配置。 |
| **C** | `continuous_chart` | `@ui.refreshable` | ・`ui.echart` による二軸併記（左軸：月次 kWh、右軸：直近 12 か月合計 kWh/年）。<br>・右軸はゼロ起点非強制＋`scale: true` 自動フィット。12 か月合計が全件 `None` の場合は右軸 `show: False` かつ算出不可注記を表示。<br>・`selected_ym` に連動して縦線（`markLine`）を表示。 |
| **D** | `daily_drilldown` | `@ui.refreshable` | ・左：選択月の日別棒グラフ（上位 5 日強調、不完全日・欠損日は `null`＋`missing_days` 注記）。<br>・右：選択月の全年における補助指標（上位 5 日平均 kWh/日）推移（選択年を強調、補助指標特化の簡潔な注記を配置）。<br>・［選択解除］操作で `selected_ym = None` とし C タブへ戻す。 |
| **E** | `annual_table` | `@ui.refreshable` | ・年別集計表（年間合計、前年比、完全月数）および月別数値・前年比の確認テーブル。 |

### 5.3 非同期実行とクライアント生存ガード
- ファイル受領後、`is_loading = True` にして UI をリフレッシュし、`await run.io_bound(use_case.execute, raw_files)` でバックエンドを実行する。
- `try / finally` で `is_loading = False` を確実に復元し、`await` 後のすべての UI 操作（`ui.notify`, `.refresh()`, `.update()`, `upload.reset()`）は `@ui.page` で受け取った `client: Client` に対して `if not client.is_deleted: with client:` の中で実行する（スロット削除例外・処理中リロード例外の防止）。
- ECharts オプション構築関数（`build_chart_*_options`）およびヒートマップ色計算関数は NiceGUI インスタンスに依存しない**純粋関数**として分離し、`pytest` で直接単体テスト可能とする。

---

## 6. ユースケース境界および将来 API 設計

### 6.1 現行のユースケース境界（単一プロセス内呼び出し）
Presentation 層が呼び出すバックエンドのエントリポイントは、原則として単一のユースケースインターフェースに限定する。

```python
# Application 層エントリポイント（契約イメージ）
class AnalyzeSolarDataUseCase:
    def execute(
        self,
        raw_files: Sequence[RawFileInput],
        *,
        top_n_days: int = 5,
    ) -> AnalysisResult: ...
```

### 6.2 将来バックエンドを API 化・別プロセス化する場合のマッピング方針
本アプリでは現時点で REST API サーバーの構築は行わないが、上記の疎結合境界を維持することで、将来的な分離時には以下の 1 エンドポイントで無修正移行できる設計とする。

| 項目 | 将来 API マッピング案 |
|:---|:---|
| エンドポイント | `POST /api/v1/solar/analyze` |
| リクエスト | `multipart/form-data`（`files[]`: CSV ファイル群、`top_n_days`: 任意整数デフォルト 5） |
| レスポンス（200 OK） | `AnalysisResult` の JSON シリアライズ（`status`: `"ok" \| "partial" \| "error"`） |
| 再利用範囲 | `Domain` / `Application` / `Infrastructure` 層および `tests/` のバックエンドテスト一式を無修正で再利用可能 |
