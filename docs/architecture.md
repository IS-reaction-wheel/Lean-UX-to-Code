# 技術仕様書（Architecture）

> **ドキュメントの位置づけ（SSOT）**  
> 本書は、本アプリケーションの「**クリーンアーキテクチャの層構造・依存ルール・テクノロジースタック・開発ツールと手法・事前検証コードの流用方針・技術的制約・パフォーマンス要件**」を定義する正本（Single Source of Truth）である。  
> 要件・受け入れ条件は `docs/product-requirements.md`、機能構成・DTO 契約は `docs/functional-design.md`、具体的なディレクトリ・ファイル配置は `docs/repository-structure.md` を参照すること。

---

## 1. アーキテクチャ方針（クリーンアーキテクチャと疎結合）

### 1.1 層構造と依存方向
本プロジェクトは 4 層クリーンアーキテクチャ＋起動時の依存性注入（Composition Root）を採用する。  
**依存方向は常に「外側 → 内側」の一方向に限定**し、内側の層（Domain / Application）は外側の層（Infrastructure / Presentation）の具体実装を一切 `import` しない。

```mermaid
flowchart TB
    Root["Composition Root（app/）\n依存組み立て・uvicorn/NiceGUI 起動"]

    subgraph Outer["外側（フレームワーク・外部 I/O）"]
        Pres["Presentation 層\nNiceGUI 画面・状態・純粋表示変換"]
        Infra["Infrastructure 層\nCSV 解析・結合（pandas 等）"]
    end

    subgraph Inner["内側（業務ルール・ユースケース）"]
        App["Application 層\nユースケース・DTO・抽象ポート（Protocol）"]
        Dom["Domain 層\n太陽光発電ドメインモデル・集計ルール"]
    end

    Root --> Pres
    Root --> Infra
    Root --> App
    Pres -->|"DTO / UseCase 呼び出しのみ"| App
    Infra -.->|"Protocol を実装（DIP）"| App
    App --> Dom
```

### 1.2 各層の責務と禁止事項

| 層 | 責務 | 許可される依存 | 禁止事項 |
|:---|:---|:---|:---|
| **Domain 層** | 太陽光発電固有の業務ロジック（完全月・完全日判定、月次集計、同月基準レンジ・差、連続時系列・12 か月合計、日次集計、補助指標、年別数値・前年比）とドメイン値オブジェクト | Python 標準ライブラリのみ | `nicegui`, `pandas`, ファイル I/O、HTTP/WebSocket、UI 表現（色・HTML・ECharts）への依存 |
| **Application 層** | ユースケース（`AnalyzeSolarDataUseCase`）、入出力 DTO 契約（`RawFileInput`, `AnalysisResult` 等）、汎用 CSV 解析・結合の抽象ポート（`CsvParserPort`, `TimeSeriesMergerPort`）の定義とオーケストレーション | Domain 層、Python 標準ライブラリ | `nicegui` への依存、特定 CSV ライブラリ（`pandas` 等）の直接 `import`、表示都合の加工 |
| **Infrastructure 層** | 汎用 CSV 検証・デコード（`utf-8-sig`）・パース実装、差し替え可能な時系列結合戦略（ファイル名昇順＋重複後勝ち）の具体実装 | Application 層（ポート実装）、Domain 層（値オブジェクト）、`pandas`・標準ライブラリ | `nicegui` への依存、太陽光発電固有の集計ルール（基準レンジ・補助指標等）の実装 |
| **Presentation 層** | NiceGUI 画面構築（`@ui.page`・`@ui.refreshable`）、タブ独立の画面状態（`DashboardState`）、ファイル受領・`run.io_bound` 呼び出し、ECharts オプション生成・ヒートマップ色計算（純粋関数） | Application 層（DTO・ユースケース）、`nicegui`、標準ライブラリ | `pandas` の `import`、CSV 解析・検証ロジック、発電量集計ロジック、グローバル変数での画面状態保持 |
| **Composition Root（`app/`）** | 具象クラス（Infrastructure）をユースケース（Application）へ注入し、Presentation 層を起動する唯一の組み立て点 | 全層（組み立てのみ） | 業務ロジック・UI 描画ロジックの記述 |

### 1.3 汎用データ取り込みの差し替え構造（FR-1〜3 対応）
- `Application` 層に汎用インターフェース（`typing.Protocol`）として `CsvParserPort`（1 ファイル分のバイト列検証・抽出）と `TimeSeriesMergerPort`（複数ファイル分の時系列結合・重複排除）を定義する。
- `Infrastructure` 層にデフォルト実装（`utf-8-sig`・5 列固定・ファイル名昇順＋後勝ち結合）を配置する。
- これにより、別プロジェクトへ流用する際も **結合ロジックや CSV フォーマット検証のみを差し替え可能** とし、ユースケースや UI 入力枠の構造をそのまま再利用できる。

### 1.4 フロントエンドとバックエンドの疎結合ルール
- Presentation 層とバックエンドの接点は `AnalyzeSolarDataUseCase.execute(raw_files, top_n_days=5) -> AnalysisResult` のみとする。
- やり取りするデータは `frozen=True` の不変 DTO に限定し、UI 側からバックエンド内部状態を変更できないようにする。
- 将来的にバックエンドを FastAPI の別プロセス（REST API）へ分離する場合でも、`Domain` / `Application` / `Infrastructure` 層およびバックエンド単体テストは一切変更せずに再利用できる。

---

## 2. 事前検証コードの流用方針

事前検証成果物（`notebook/backend_validation.ipynb`・`notebook/nicegui_spike.py`）は、**クリーンアーキテクチャの責務分離・依存ルールを維持できる範囲で積極的に流用する**（層をまたぐ密結合なコピーは禁止）。

| 事前検証成果物 | 積極的に流用する知見・実装 | 再構成・配置先 | 流用禁止（やり直す点） |
|:---|:---|:---|:---|
| `notebook/backend_validation.ipynb` | ・`utf-8-sig` 読み込み・必須列チェック・日時パース・ファイル名昇順＋後勝ち結合<br>・厳密時間一致による完全月／完全日判定、除外理由分類<br>・基準レンジ・連続 12 か月合計・上位 5 日平均・`year - 1` 明示参照の前年比計算 | ・検証・結合 → `Infrastructure` 層<br>・集計・指標算出 → `Domain` 層（`pandas` 非依存の純粋ロジックへ整理）<br>・DTO → `Application` 層 | ・Notebook 特有のグローバル DataFrame 引き回しや、検証と集計が 1 関数に混在した構造のまま持ち込むこと |
| `notebook/nicegui_spike.py` | ・非表示 `ui.upload`（`max_file_size=10MB`, `on_rejected`）へ D&D・ファイル選択・`webkitdirectory` を単一合流させるパターン<br>・`ui.echart` の `:formatter` / `:min` / `scale: true` 記法と純粋関数オプション構築<br>・`ui.element('table')` + Tailwind + `.on('click')` のヒートマップ実装<br>・`run.io_bound` + `try/finally` + `if not client.is_deleted: with client:` ガード | ・コンポーネント分割 → `Presentation` 層（エリア A〜E）<br>・チャートオプション・色計算 → `Presentation` 層の純粋関数モジュール | ・スパイク内のダミースタブ（`stub_*`）や、単一ファイルに画面・状態・検証が同居した構造のまま持ち込むこと |

---

## 3. テクノロジースタック

### 3.1 実行環境・ランタイム（`pyproject.toml` 準拠）
| 区分 | 技術・バージョン | 役割・選定理由 |
|:---|:---|:---|
| OS / ブラウザ | Windows 11 / Microsoft Edge | 利用環境要件（PC 固定・ローカル実行） |
| 言語 | Python `>=3.12` | 型ヒント（`X \| Y`, `dataclass`, `Protocol`）と高速な標準実行環境 |
| パッケージ管理 | `uv`（`pyproject.toml` / `uv.lock`） | 再現性の高い高速な依存管理・仮想環境実行 |
| UI フレームワーク | `nicegui>=4.2.0`（内部：FastAPI / uvicorn / Vue 3 / Quasar / Tailwind CSS / Apache ECharts） | Python 中心でモック同等のリッチ UI・双方向イベント・ECharts 描画を実現 |
| データ処理（Infra） | `pandas>=3.1.2` | Infrastructure 層における CSV パース・型変換・結合処理の効率化 |
| テスト | `pytest>=9.2.0` / `pytest-cov>=7.1.0`（`dev` 依存） | Domain / Application / Infrastructure / Presentation 純粋関数の自動単体・統合テストおよびカバレッジ計測 |
| リント・フォーマット | `ruff>=0.17.8`（`dev` 依存） | コーディング規約チェック・import 整列・コードフォーマット |
| 静的型チェック | `mypy>=2.5.0` / `pandas-stubs`（`dev` 依存） | 型ヒント・`Protocol` 適合性・`None` 安全性および `pandas` 利用箇所の静的検証 |
| パッケージング（配布） | `PyInstaller`（`uv run --isolated --no-dev --with pyinstaller` で一時導入） | Windows 向け `.exe`（`--onedir`・コンソールあり）の最小依存ビルド（`pyproject.toml` へ追加せず `.venv` 内の `dev` 依存も隔離・除外） |

### 3.2 開発ツールと手法
- **開発手法**：仕様駆動開発（SDD）。`docs/`（永続的ドキュメント）を正本とし、実装単位ごとに `.steering/[YYYYMMDD]-[タイトル]/` で要件・設計・タスクを管理する。
- **品質検証コマンド（標準）**：
  - リント：`uv run ruff check src tests app`
  - フォーマット確認：`uv run ruff format --check src tests app`
  - 型チェック：`uv run mypy src tests app`
  - テスト：`uv run pytest`（カバレッジ計測時は `--cov=src` を付与）
- **Windows 実行ファイル（`.exe`）ビルドコマンド**：
  - `uv run --isolated --no-dev --with pyinstaller pyinstaller --noconfirm --clean --onedir --console --name SolarPowerChecker --paths . --collect-all nicegui app/main.py`
  - `--isolated --no-dev` により `.venv` 内の `dev` 依存を隔離・除外し、`dist/SolarPowerChecker/SolarPowerChecker.exe`（`--onedir` 形式）を生成する。
- **その他 `dev` 依存**：事前検証用（`jupyter` / `matplotlib` / `matplotlib-fontja` / `plotly` / `seaborn`）は `notebook/` 検証用途として保持する。

---

## 4. 技術的制約と要件

事前検証（`notebook/backend-validation-report.md`・`notebook/frontend-validation-report.md`）で確認済みの技術的制約を以下に示す。

| カテゴリ | 制約・注意点 | 設計上の対策 |
|:---|:---|:---|
| **文字コード（BOM）** | 実データ CSV は全ファイル UTF-8 with BOM（`\xef\xbb\xbf`）。通常の `utf-8` だと先頭列名が `"\ufeffデータ日時"` となり列不足を誤検知する。 | CSV 読み込みは **`utf-8-sig`** を標準とする。 |
| **NiceGUI 4.x API** | NiceGUI 3/4 の破壊的変更により、`on_multi_upload` のイベントは `e.content` ではなく `e.files`（`list[FileUpload]`）＋ `await f.read()` を用いる。`on_multi_upload` 使用時は自動で `batch=True`。 | NiceGUI `>=4.2.0` 前提で実装し、`on_multi_upload` 側では自前の `is_loading` による早期リターンを書かない（`on_begin_upload` 発火順の罠を回避）。処理完了後および `on_rejected` 時に `upload.reset()` を呼ぶ。 |
| **非同期スロット削除例外** | `@ui.refreshable` 内から起動した `async` ハンドラが `await` 前に自身を `.refresh()` すると、元スロットが破棄され `await` 後の `ui.notify()` 等で `RuntimeError` が発生する。 | `@ui.page` で受け取った `client: Client` を保持し、`await` 後の全 UI 操作を `if not client.is_deleted: with client:` で囲む。 |
| **フォルダ選択（Edge 仕様）** | `<input type="file" webkitdirectory>` 実行時、Edge 標準のアップロード確認ダイアログが表示される（ローカルでも回避不可）。 | UI の使い方案内（CR-10）に「確認ダイアログで『アップロード』を押下しても外部送信されない」旨を明記する。 |
| **ECharts 動的プロパティ** | `tooltip.formatter` や `yAxis.min` などの JS コールバックは Python 辞書にそのまま書けない。 | NiceGUI の `:` プレフィックス記法（`:formatter`, `:min`）で JS 関数文字列を渡す。タブ切替による幅 0px 崩れ防止のため、`@ui.refreshable` 内でチャートを生成する。 |
| **Windows 起動・終了制御** | ポート競合や、ブラウザタブを開いたまま `Ctrl+C` で停止した際の uvicorn WebSocket 切断無期限待機を防ぐ必要がある。 | `app/main.py` にて `native.find_open_port(start_port=8080, host="127.0.0.1")` で空きポートを自動取得し、URL と終了方法を標準出力へ案内したうえで `ui.run(..., show=True, reload=False, timeout_graceful_shutdown=1)` で起動する。 |
| **セキュリティ・XSS** | `ui.html()` の生 HTML 組み立ては XSS リスクやイベント属性削除（`sanitize=True`）を招く。 | ヒートマップ等は `ui.element('table')` + Tailwind + `.on('click')` で構築し、生 HTML 組み立てを原則禁止する。1 ファイル上限 10 MB を `ui.upload` で防御する。 |

---

## 5. パフォーマンス要件

| 指標 | 要件・目標値 | 事前検証での実測値・設計根拠 |
|:---|:---|:---|
| **一括解析・集計時間（E2E）** | 9 年分（約 7.2 万行）の CSV 読み込み〜全指標算出を **1.0 秒以内** | 実測平均 **239.2 ms**（最小 231.3 ms / 最大 263.0 ms）。永続化なしの都度読み込みでも実用上十分高速。 |
| **非同期実行方式** | イベントループをブロックせず Loading 表示・応答性を維持 | `await run.io_bound(...)`（スレッドプール実行）を採用。`run.cpu_bound` はプロセス起動・pickle 化コストが 240 ms 規模の処理に対して過大なため不採用。 |
| **画面再描画コスト** | 月選択・タブ切替時の体感遅延を最小化 | `@ui.refreshable` をエリア単位（A / B / 詳細パネル C・D・E）に分割し部分再描画する。ヒートマップ（約 110 セル）は数十 ms 未満で描画完了。 |
| **メモリ使用量** | ローカル PC で安定動作し、タブクローズ・リロードで解放 | 画面状態と `AnalysisResult` は `@ui.page('/')` スコープのみに保持し、グローバルキャッシュを持たない。 |
