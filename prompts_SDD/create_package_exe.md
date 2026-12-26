# 指示：Windows 実行ファイル（`.exe` / コンソールあり）のパッケージング実装

## 目的
完成済みの太陽光発電分析アプリケーションを、Python 環境の操作なしにダブルクリックで起動できる **Windows 向け実行ファイル（`.exe`）** としてパッケージングする。
本作業は `GEMINI.md` の「機能追加・修正時の手順」に従い、影響分析とステアリングドキュメントの作成・承認を経て進める。

## 入力ドキュメント・参照ファイル
- `.agents/GEMINI.md`（プロジェクトルール・開発手順・1 ファイルごとの承認ルール）
- `docs/` 配下の永続的ドキュメント一式（仕様・設計・構造・規約・用語の正本。影響分析の対象とする）
- `.steering/` 配下の既存作業ドキュメント（直近の初回実装の経緯・前提確認用）
- 現行コード・設定ファイル：`app/main.py`、`pyproject.toml`、`.gitignore`、`README.md`（必要に応じて `src/` 配下の起動・ページ登録周辺も参照）

## パッケージング要件・設計方針
1. **配布・実行形態（確定事項）**
   - **ビルドツール：** `PyInstaller`
   - **出力形式：** `--onedir`（フォルダ一式出力。起動速度と誤検知回避を重視）
   - **画面モード：** **コンソールあり** ＋ 既定ブラウザ（Microsoft Edge）自動起動（`show=True`）
   - **終了・安定性：** 起動時にローカル URL と終了方法（コンソールを閉じる / `Ctrl+C`）を標準出力へ案内する。空きポート自動取得（`native.find_open_port()`）、`reload=False`、`timeout_graceful_shutdown=1` を適用する。
   - **開発実行との両立：** 既存の `uv run python app/main.py` による開発起動が壊れないこと。
2. **クリーンアーキテクチャの維持**
   - 変更範囲は **Composition Root（`app/main.py`）**、ビルド手順・設定、`.gitignore`、および影響のあるドキュメントのみに限定する。
   - `src/` 配下（Domain / Application / Infrastructure / Presentation）の業務ロジックおよび UI コンポーネントは原則変更しない。
3. **最小依存でのビルド（`dev` 依存の混入防止）**
   - `pyproject.toml` の `dev` 依存（`jupyter`, `matplotlib`, `plotly`, `seaborn`, `pytest`, `mypy` 等）を巻き込まないよう、`uv run --isolated --no-dev --with pyinstaller ...` を基本としてビルドする。
   - もし `pyproject.toml` へ依存を追加する必要がある場合は、勝手にインストールせず必ず事前にユーザーへ提案・確認すること。
4. **成果物と Git 管理**
   - ビルド生成物（`build/`, `dist/`, `*.spec`）は `.gitignore` に追記し、Git 管理対象外とする。
   - `git commit` 等の Git 書き込み操作は行わない（ユーザー手動）。

## 進め方（`GEMINI.md` 準拠）
1. **影響分析**
   - `docs/` 配下の全永続的ドキュメントおよび現行ファイル（`app/main.py`・`pyproject.toml`・`.gitignore`・`README.md`）を確認し、更新が必要なドキュメントと影響範囲を一覧化して報告する。
2. **ステアリングディレクトリ作成**
   - `.steering/[YYYYMMDD]-package-exe/` を作成する（日付は作業当日の `YYYYMMDD`）。
3. **作業ドキュメント作成（1 ファイルごとの承認ゲート）**
   - 以下の順で **1 ファイルずつ** 作成し、毎回必ずユーザーの承認を得てから次へ進むこと。
     1. `.steering/[YYYYMMDD]-package-exe/requirements.md`（要求・受け入れ条件・制約）
     2. `.steering/[YYYYMMDD]-package-exe/design.md`（`app/main.py` の変更方針、PyInstaller コマンド・静的アセット同梱、`--paths .` 解決、影響範囲）
     3. `.steering/[YYYYMMDD]-package-exe/tasklist.md`（実装・ビルド・品質チェック・実機確認タスク一覧）
4. **永続的ドキュメント更新（必要な場合のみ）**
   - 影響分析で合意した `docs/` 配下の該当ファイル（および必要に応じ `README.md` のビルド・起動手順）を更新する。
5. **実装およびビルド実行**
   - `tasklist.md` に沿って `app/main.py`・`.gitignore`・ビルド手順を整備し、PyInstaller ビルドを実行して `dist/` 配下に `.exe` が生成されることを確認する。
   - ※ NiceGUI の静的ファイル不足エラー等が出た場合は `--collect-all nicegui` の追加等で切り分け・解消する。
6. **品質チェックと実機確認手順の提示**
   - `docs/development-guidelines.md` に定められた品質ゲート 4 コマンドをすべて実行し、エラー 0 件を確認する：
     - `uv run ruff check src tests app`
     - `uv run ruff format --check src tests app`
     - `uv run mypy src tests app`
     - `uv run pytest`
   - 完了後、ユーザーがローカル PC 上で `.exe` の実機確認を行うためのチェックリスト（ターミナル起動確認 → ダブルクリック起動 → Edge 自動表示 → 実データ CSV D&D／フォルダ選択 → リロード初期化 → コンソール終了後のプロセス消失確認）を提示する。