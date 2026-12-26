# 開発ガイドライン（Development Guidelines）

> **ドキュメントの位置づけ（SSOT）**  
> 本書は、本プロジェクトにおける「**コーディング規約・命名規則・スタイリング規約・テスト規約（事前検証からの委譲テストケース含む）・品質ゲート・Git 規約**」を定義する正本（Single Source of Truth）である。  
> クリーンアーキテクチャの層構造と依存ルールは `docs/architecture.md`、ファイル配置は `docs/repository-structure.md`、ドメイン用語の対訳は `docs/glossary.md` を参照すること。

---

## 1. コーディング規約

### 1.1 Python 基本規約
- **Python 3.12+ 記法**：`from __future__ import annotations` を先頭に置き、ユニオン型は `X | None`、組み込みジェネリクス（`list[T]`, `dict[K, V]`, `tuple[...]`）を使用する。
- **型ヒント必須**：すべての関数・メソッドの引数・戻り値、およびクラス属性に型ヒントを付与する。`Any` の使用は ECharts オプション辞書（`dict[str, Any]`）など外部ライブラリ境界のみに限定する。
- **Google スタイル Docstring 標準**：すべての公開モジュール・クラス・関数・メソッドに、Google スタイルの Docstring（要約・`Args:`・`Returns:`・必要に応じて `Raises:` / `Attributes:`）を日本語で記述する。
- **不変データ契約**：DTO（`src/application/dto.py`）およびドメイン値オブジェクト（`src/domain/models.py`）は `@dataclass(frozen=True)` を標準とし、副作用による状態破壊を防ぐ。

### 1.2 クリーンアーキテクチャ・疎結合の実装ルール
- **依存方向の厳守**：`docs/architecture.md` §1.2 の禁止 `import`（例：`domain` での `pandas`/`nicegui`、`presentation` での `pandas`）をコードレビューおよびテスト時に必ず確認する。
- **事前検証コードの流用ルール**：`notebook/backend_validation.ipynb` および `notebook/nicegui_spike.py` の実装を流用する際は、必ず責務に対応する層・モジュールへ分解し、型ヒント・Google スタイル Docstring を整えたうえで移植する。層をまたぐ密結合なコピーや `notebook/` からの直接 `import` は禁止する。
- **ライブラリ追加ルール**：`pyproject.toml` に未登録のライブラリを追加したい場合は、勝手にインストールせず必ずユーザーへ目的と候補を提案して承認を得る。

### 1.3 NiceGUI（Presentation 層）固有のコーディング規約
事前検証（`notebook/frontend-validation-report.md`）で判明した不具合を防ぐため、以下を厳守する。

1. **グローバル状態禁止**：画面状態（`DashboardState`）は必ず `@ui.page('/')` 関数内で生成し、モジュール直下に保持しない。
2. **ループ内 `lambda` の値束縛**：ヒートマップセルやボタン等のイベントバインドをループ内で生成する際は、`lambda _, y=year, m=month: handler(y, m)` のようにデフォルト引数で値を束縛する。
3. **非同期ハンドラの安全制御**：
   - 重い処理は必ず `await run.io_bound(...)` で実行し、`try / finally` で `is_loading` を確実に解除する。
   - `await` 後のすべての UI 操作（`ui.notify`, `.refresh()`, `.update()`, `upload.reset()`）は、`if not client.is_deleted: with client:` の中で実行する（スロット削除例外・処理中リロード例外の防止）。
   - `on_multi_upload` の先頭で `if state.is_loading: return` と書いて自前スキップしない（`on_begin_upload` 発火順との競合回避）。二重投入防止は Loading 中の UI 無効化で行う。
4. **XSS 防御**：`ui.html()` での生 HTML 組み立て（特にユーザー入力やファイル名の埋め込み）は原則禁止とし、`ui.element(...)`＋Tailwind＋`.on('click', ...)` を使用する。

---

## 2. 命名規則

詳細なドメイン用語の英語・日本語対応は `docs/glossary.md` に従う。

| 対象 | 規則 | 例 |
|:---|:---|:---|
| パッケージ・モジュール | `snake_case` | `monthly_aggregator.py`, `chart_options.py` |
| クラス・Protocol・DTO | `PascalCase` | `AnalyzeSolarDataUseCase`, `MonthlyBaseline`, `CsvParserPort` |
| 関数・メソッド・変数 | `snake_case` | `build_chart_a_options`, `diff_ratio`, `selected_ym` |
| 定数 | `UPPER_SNAKE_CASE` | `HEATMAP_SATURATION_RATIO`, `MAX_UPLOAD_FILE_SIZE_BYTES` |
| プライベート要素 | 先頭アンダースコア `_` | `_classify_exclude_reason` |
| テストファイル・関数 | `test_<対象>.py` / `test_<対象>_<条件>_<期待結果>` | `test_monthly_aggregator.py`, `test_complete_month_leap_year_returns_true` |

---

## 3. スタイリング規約（UI / Tailwind CSS）

- **デザインシステム統一**：レイアウト・余白・タイポグラフィ・配色は NiceGUI 標準の Tailwind CSS クラスを使用し、`ux/design-mock.html` の表層デザイン（PC 固定・標準幅 1280px・最小幅 1024px・B エリア 45:55 分割）を踏襲する。
- **カスタム CSS の最小化**：Tailwind で表現しにくい補助スタイル（斜線背景 `.hatch`、等幅数字 `.num` 等）のみ `src/presentation/components/styles.py` に集約し、`ui.add_head_html` で最小限だけ注入する。
- **色覚バリアフリー・飽和ルール**：
  - ヒートマップ B(b) の発散配色は **低値＝オレンジ系 `rgb(213, 94, 0)`／高値＝ブルー系 `rgb(0, 114, 178)`** とし、飽和レンジは **±20%**（`HEATMAP_SATURATION_RATIO = 0.20`）に統一する。
  - 数値セルには `tabular-nums` を適用し、桁揃えと視認性を保つ。

---

## 4. テスト規約

### 4.1 テスト戦略と対象範囲
| テスト層 | ツール | 対象 | 方針 |
|:---|:---|:---|:---|
| 単体テスト（Backend） | `pytest` | `domain/`, `application/`, `infrastructure/` | 実データファイル（`data/`）に依存せず、インメモリ生成データで高速・決定論的に全正常系・異常系・境界ケースを検証する。 |
| 単体テスト（Presenter） | `pytest` | `presentation/presenters/` | ECharts オプション構築（12 か月未満時の右軸 `show: False` 等）・色計算（±20% クランプ）・フォーマット関数を純粋関数として検証する。 |
| 統合テスト | `pytest` | `AnalyzeSolarDataUseCase` E2E | 複数年 CSV バイト列から `AnalysisResult` 生成までの一貫性を検証する（`data/` 実データが存在する環境では実データ検証テストも実行、不在時は自動スキップ）。 |
| 手動 UI 確認 | Microsoft Edge | NiceGUI 実画面 | 複数 D&D、フォルダ選択（確認ダイアログ含む）、Loading 表示、ECharts／ヒートマップ双方向連動、タブ独立性、リロード初期化をチェックリストで確認する。 |

### 4.2 事前検証から委譲された必須テストケース（`backend-validation-report.md` §5）
以下の異常系・人工境界ケースは `tests/` にて必ず自動テストを実装する。

| カテゴリ | 必須テストケース | 期待する振る舞い |
|:---|:---|:---|
| **ファイル入力異常** | CSV 以外のファイル混入（`.txt`, `.xlsx`）／フォルダ内に CSV が 0 件 | 該当ファイルを除外（`status="excluded"`＋原因・対処）、または全件失敗エラー |
| **フォーマット異常** | 必須列（`データ日時`, `発電量(kwh)`）不足、文字コード不正（Shift_JIS 等）、空ファイル（0 バイト／ヘッダのみ） | ファイル単位で除外し、原因（`cause`）と対処（`fix`）を返却 |
| **値・日時異常** | 日時書式不正（`YYYY-MM-DD` 等）、数値変換不可文字列、負値・NaN の混入 | ファイル単位でエラー検知し除外（原因・対処つき） |
| **一部除外／全件失敗** | 複数ファイル中 1 ファイルのみ不正／全ファイル不正 | 一部除外は正常ファイルのみで集計継続（`status="partial"`）／全件失敗は `status="error"` |
| **結合・重複境界** | 同一日時重複（投入順を逆転しても結果同一）、逆順投入、年またぎファイル、中間年（例：2022 年）丸ごと欠損 | ファイル名昇順＋後勝ちで決定論的に重複排除。欠損年を挟む 12 か月合計および翌年（2023 年）の年間・月別 `yoy_ratio` が `None` |
| **期間・件数境界** | 1 年分のみ（同月完全月 1 年以下）、12 か月未満、うるう年 2 月（2/29 含む 696 時間） | `has_baseline=False`、`rolling_12m_kwh` 全件 `None`、うるう年完全月判定が `True` |
| **月内・日次欠損境界** | 月初 `00:00` 開始かつ月中 1 時間欠損、欠損日を含む月、不完全日（24 時間未満）、完全日が `top_n` 日未満の月 | 除外理由が「欠損時間あり」、日次 `values` が `None` かつ `missing_days` に期間内欠損・不完全日のみ格納（期間外を含まない）、補助指標は `None` |
| **プレゼンター境界** | `rolling_12m_kwh` 全件 `None` の連続時系列、±20% 超過の `diff_ratio` | C チャート右軸 `show: False`、ヒートマップ色が ±20% で上限クランプされる |

### 4.3 品質ゲート（コード変更後の必須チェック）
コードを変更した際は、完了報告前に以下 4 コマンドをすべて実行しエラー 0 件を確認する。

```powershell
uv run ruff check src tests app
uv run ruff format --check src tests app
uv run mypy src tests app
uv run pytest
```

---

## 5. Git 規約

- **操作主体（ユーザー手動原則）**：`git commit`・`git push`・ブランチ作成などの Git 書き込み操作は**ユーザー自身が実施する**。AI エージェントはユーザーから明示的な指示がない限り自動コミットを行わない（必要に応じてコミットメッセージ案の提示のみ行う）。
- **コミットメッセージ（目安）**：変更意図が簡潔に分かる日本語または Conventional Commits 形式（例：`feat: 月次集計ドメインサービスを実装`、`test: 中間年欠損時の前年比境界テストを追加`、`docs: 開発ガイドラインを作成`）を用いる。
- **コミット粒度**：1 機能・1 修正・1 ドキュメント更新など、論理的にまとまった単位を推奨する。
- **除外対象（`.gitignore`）**：`data/*.csv`（実データ）、`.venv/`、`__pycache__/`、`.pytest_cache/`、`.mypy_cache/`、`.ruff_cache/`、および PyInstaller ビルド生成物（`build/`、`dist/`、`*.spec`）はコミットしない。
- **ブランチ運用**：個人開発のため `main` ベースを基本とし、大きな機能追加や実験的変更を行う場合は `feat/<概要>`・`fix/<概要>` ブランチを切って作業する。
