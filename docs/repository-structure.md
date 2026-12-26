# リポジトリ構造定義書（Repository Structure）

> **ドキュメントの位置づけ（SSOT）**  
> 本書は、本リポジトリの「**フォルダ・ファイル構成、各ディレクトリの役割、ファイル配置ルール**」を定義する正本（Single Source of Truth）である。  
> 各層の責務・依存方向ルールは `docs/architecture.md`、コーディング・命名・テスト規約は `docs/development-guidelines.md` を参照すること。

---

## 1. 全体フォルダ・ファイル構成

```text
Lean-UX-to-Code/
├── .agents/                          # AI エージェント向けプロジェクトルール（GEMINI.md）
├── .steering/                        # 作業単位のステアリングドキュメント（[YYYYMMDD]-[タイトル]/）
│   └── [YYYYMMDD]-[開発タイトル]/
│       ├── requirements.md           # 今回の作業要求
│       ├── design.md                 # 変更設計
│       └── tasklist.md               # 実装タスクリスト
├── app/                              # アプリケーション起動エントリポイント（Composition Root）
│   └── main.py                       # 依存組み立て（DI）と NiceGUI サーバー起動
├── data/                             # 実データ CSV（.gitignore 対象、GitHub 未アップロード）
│   └── dataOutput_YYYY.csv
├── docs/                             # 永続的ドキュメント（仕様駆動開発の正本）
│   ├── product-requirements.md       # プロダクト要求定義書
│   ├── functional-design.md          # 機能設計書
│   ├── architecture.md               # 技術仕様書
│   ├── repository-structure.md       # リポジトリ構造定義書（本書）
│   ├── development-guidelines.md     # 開発ガイドライン
│   └── glossary.md                   # ユビキタス言語定義
├── notebook/                         # 事前検証コード・検証レポート（実装時の参照元）
│   ├── backend_validation.ipynb      # バックエンド実データ検証 Notebook
│   ├── backend-validation-report.md  # バックエンド検証レポート
│   ├── nicegui_spike.py              # フロントエンド NiceGUI スパイク
│   └── frontend-validation-report.md # フロントエンド検証レポート
├── prompts_SDD/                      # UX/UI 検討・SDD 工程用プロンプト集
├── src/                              # アプリケーション本体（クリーンアーキテクチャ 4 層）
│   ├── __init__.py
│   ├── domain/                       # Domain 層（標準ライブラリのみ・外部 I/O 非依存）
│   │   ├── __init__.py
│   │   ├── models.py                 # ドメイン値オブジェクト（HourlyRecord 等）
│   │   └── services/                 # 太陽光発電ドメイン集計サービス
│   │       ├── __init__.py
│   │       ├── monthly_aggregator.py     # 月次集計・完全月判定・除外理由分類
│   │       ├── baseline_calculator.py    # 同月基準レンジ・中央値差算出
│   │       ├── continuous_calculator.py  # 連続時系列・直近 12 か月合計算出
│   │       ├── daily_calculator.py       # 日次集計・完全日判定・欠損日・補助指標（上位 N 日平均）
│   │       └── annual_calculator.py      # 年別合計・年間/月別前年比算出
│   ├── application/                  # Application 層（ユースケース・DTO・抽象ポート）
│   │   ├── __init__.py
│   │   ├── dto.py                    # 不変 DTO 契約（RawFileInput, AnalysisResult 等）
│   │   ├── ports.py                  # 抽象ポート（CsvParserPort, TimeSeriesMergerPort）
│   │   └── use_cases/
│   │       ├── __init__.py
│   │       └── analyze_solar_data.py # AnalyzeSolarDataUseCase（フロントとの単一境界）
│   ├── infrastructure/               # Infrastructure 層（汎用 CSV 検証・結合の具体実装）
│   │   ├── __init__.py
│   │   └── ingestion/                # 別 PJ 流用可能な汎用取り込みパッケージ
│   │       ├── __init__.py
│   │       ├── csv_parser.py         # utf-8-sig・列/日時/数値検証・エラー原因/対処生成
│   │       └── time_series_merger.py # ファイル名昇順結合・重複後勝ち・日時昇順整列
│   └── presentation/                 # Presentation 層（NiceGUI UI・純粋表示変換）
│       ├── __init__.py
│       ├── state.py                  # DashboardState（@ui.page ローカル画面状態）
│       ├── presenters/               # NiceGUI 非依存の純粋表示変換（pytest 対象）
│       │   ├── __init__.py
│       │   ├── formatters.py         # 数値・差（%）フォーマット、ヒートマップ色計算（±20% 飽和）
│       │   └── chart_options.py      # ECharts オプション構築（B(a), C, D 左/右）
│       ├── components/               # エリア単位の UI コンポーネント（@ui.refreshable）
│       │   ├── __init__.py
│       │   ├── styles.py             # 共通カスタム CSS（.hatch, .num 等）と配色定数
│       │   ├── upload_area.py        # エリア A（非表示 ui.upload・D&D・フォルダ選択・警告）
│       │   ├── monthly_comparison.py # エリア B（基準レンジ図＋ヒートマップ表・注意書き・除外月）
│       │   ├── continuous_chart.py   # エリア C（全期間連続時系列・直近 12 か月合計）
│       │   ├── daily_drilldown.py    # エリア D（日別推移・補助指標推移）
│       │   └── annual_table.py       # エリア E（年別数値・前年比テーブル）
│       └── pages/
│           ├── __init__.py
│           └── dashboard.py          # @ui.page('/') 画面構成・イベント結線・run.io_bound 制御
├── tests/                            # 自動テスト（src/ の層構造をミラーリング）
│   ├── conftest.py                   # 共通フィクスチャ（人工 CSV 生成ヘルパ等）
│   ├── domain/                       # Domain 層単体テスト（正常・境界・うるう年・中間年欠損等）
│   ├── application/                  # UseCase 単体テスト（一部除外・全件失敗・モックポート等）
│   ├── infrastructure/               # CSV 検証・結合単体テスト（BOM・不正形式・順序不変性等）
│   ├── presentation/                 # presenters/ 純粋関数単体テスト（12か月未満右軸非表示・色計算等）
│   └── integration/                  # 実データ（存在時）または人工複数年 CSV による E2E 結合テスト
├── ux/                               # UX 5段階モデル成果物（キャンバス・要件・IA・ワイヤー・モック）
├── pyproject.toml                    # プロジェクト設定・依存関係・ツール設定
├── uv.lock                           # 依存ロックファイル
└── README.md                         # リポジトリ概要
```

---

## 2. ディレクトリの役割

| ディレクトリ | 役割・ライフサイクル | 変更頻度 |
|:---|:---|:---|
| `app/` | Composition Root（具象クラスの生成・注入と `ui.run(...)` によるローカル起動のみを担当）。 | 低（起動設定・DI 構成変更時のみ） |
| `src/domain/` | 太陽光発電固有の純粋なビジネスルール・計算ロジック。外部ライブラリ非依存。 | 中（ドメイン仕様変更時） |
| `src/application/` | フロントエンドとバックエンドを繋ぐ単一ユースケース・不変 DTO・抽象ポート定義。 | 低〜中（入出力契約変更時） |
| `src/infrastructure/` | 汎用的な CSV 検証・パース・時系列結合の具体実装。別 PJ へディレクトリ単位で流用可能。 | 低（入力形式・結合戦略変更時） |
| `src/presentation/` | NiceGUI による画面状態・表示変換・UI コンポーネント。バックエンドロジックは持たない。 | 中（UI 改善・表示調整時） |
| `tests/` | `pytest` による自動テスト群。`backend-validation-report.md` §5 の委譲ケースを網羅する。 | 高（機能実装・不具合修正と同時） |
| `docs/` | プロジェクト全体の永続的仕様書（北極星）。基本設計が変わらない限り頻繁には更新しない。 | 低 |
| `.steering/` | 開発作業単位の一時ドキュメント（要求・設計・タスク）。作業完了後も履歴として保持する。 | 作業ごと |
| `ux/` / `notebook/` | 上流 UX 成果物および事前検証コード・レポート。本番コード（`src/`）からは `import` しない。 | 凍結（参照用） |
| `data/` | 開発者のローカル実データ CSV 置き場。個人情報・環境固有データのため Git 管理外とする。 | ユーザー管理 |

---

## 3. ファイル配置ルール

1. **層境界と配置の一致（クリーンアーキテクチャ厳守）**
   - ファイルは必ず責務に対応する層（`domain` / `application` / `infrastructure` / `presentation`）に配置し、`docs/architecture.md` §1.2 の依存方向ルールに違反する `import` を禁止する。
   - `src/` 配下の本番コードから `notebook/` 配下のモジュールを直接 `import` してはならない（知見・コードは責務分割して `src/` へ移植する）。
2. **純粋関数と NiceGUI UI の分離**
   - `ui.echart` のオプション辞書構築や数値・配色フォーマットなど、NiceGUI の UI インスタンスに依存しない処理は `src/presentation/components/` ではなく `src/presentation/presenters/` に配置し、`pytest` で直接テスト可能にする。
3. **汎用機能（別 PJ 流用単位）の独立配置**
   - 汎用 CSV 検証・結合コードは `src/infrastructure/ingestion/` に閉じ込め、太陽光発電固有の定数や用語（kWh 等）をハードコードせず、列名・結合設定を引数または設定オブジェクト経由で受け取る。
4. **テストの配置規則**
   - `tests/` 配下は `src/` のパッケージ構造をミラーリングし、テストファイル名は `test_<対象モジュール名>.py` とする。
   - `data/` 配下のローカル実データが存在しない環境（CI 等）でも `tests/` の単体テストがすべて通るよう、テストデータは `tests/conftest.py` 等でインメモリ生成する（実データ依存テストがある場合は `data/` 不在時に自動スキップする）。
5. **図表・画像ファイルの配置**
   - 永続的ドキュメントの図表は `docs/*.md` 内へ Mermaid 記法で直接記載し、独立した `diagrams/` フォルダは作成しない。画像がどうしても必要な場合のみ `docs/images/` を使用する。
6. **ステアリングディレクトリ命名**
   - 作業単位のドキュメントは `.steering/[YYYYMMDD]-[開発タイトル]/` に配置し、`requirements.md` / `design.md` / `tasklist.md` の 3 ファイルで構成する。
