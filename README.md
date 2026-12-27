# Lean-UX-to-Code
Lean UX キャンバスから、デザインモック作成、フロントエンド＋バックエンドの仕様駆動開発実装の一連の流れの試行を行ったリポジトリです。
> 太陽光発電データ（1時間間隔）を題材に利用。

> UX ～ 仕様駆動開発による実装まで、所要期間 2日。初回実装で一発かつ正常に動作することを確認。

**デザインモック（クリックで操作可能なモックを開く）**

[![デザインモック（クリックで操作可能なモックを開く）](ux/design-mock.png)](https://is-reaction-wheel.github.io/Lean-UX-to-Code/ux/design-mock.html)

## 目標と実行結果
1. VS Code 内での Lean UX キャンバスの作成。
    - markdown で、Lean UX キャンバスを検討、テキスト情報として作成する。
    - 生成 AI を使って `.drawio` ファイルを作成する。（[プロンプト](prompts_SDD/draw_lean_ux_canvas.md)）
    - VS Code の Draw.io Integration 拡張機能を使って、図の内容を確認する。
    - VS Code の `Draw.io: Convert To...` コマンドで、`.drawio.svg` ファイルに変換する（markdown ファイルへの埋め込みのため）。
    - 変換後、作成した `markdown` ファイルに図を埋め込みする。
2. UI の要件定義と情報設計。
    - 生成 AI の支援の上、[要件定義](ux/scope-requirements.md) を実施する。（[プロンプト](prompts_SDD/draft_scope_requirements.md)）
    - 生成 AI の支援の上、[情報設計＋ワイヤーフレーム設計](ux/information-architecture.md) を実施する。（[プロンプト](prompts_SDD/create_information_architecture.md)）
        > 情報設計書のみだとイメージしにくいので、ワイヤーフレームとセットで検討する。ワイヤーフレーム作成後、`.drawio.svg` に変換し、情報設計書のリンク先も整合させておく。
3. VS Code 内での[デザインモック](https://is-reaction-wheel.github.io/Lean-UX-to-Code/ux/design-mock.html)の作成。
    - 生成 AI に、単一 HTML で動作するデザインモックを実装させる。（[プロンプト](prompts_SDD/create_design_mock.md)）
    -  `CDN` を利用する。
        > `CDN（Content Delivery Network）`：インターネット上の配信サーバーに置かれたライブラリ（JavaScript や CSS など）を、URL 指定だけで直接ブラウザに読み込ませる仕組み。
    - **表層デザイン（ビジュアル）の方針** については、指示[プロンプト](prompts_SDD/create_design_mock.md)内で要求を記述する必要がある。
4. バックエンド部分の notebook 構築。（notebook が仕様を兼ねる。）
    - 生成 AI に、コアロジック確認にフォーカスした [`notebook`](notebook/backend_validation.ipynb) を実装させる。（[プロンプト](prompts_SDD/create_backend_notebook.md)）
        > `notebook` は、`markdown` による説明とコードの動作結果が一体になった、仕様駆動開発における、コアロジックの仕様書を兼ねる。スクリプト向けのソフトウェアアーキテクチャ実装は適さないので、責務をコアロジック確認にフォーカスさせる。

    - `notebook` 実装とあわせ、デザインモックとのデータの整合性（データ品質, 可視化など）を確認し、[レポート](notebook/backend-validation-report.md)として出力させる。
5. フロントエンド部分の事前検証。
   - フロントエンドには `NiceGUI` を採用する想定。Python 中心で Web UI を記述できるフレームワークであり、PoC・MVP ソフトウェアの高速な実装に適している。
   - [事前検証スクリプト](notebook/nicegui_spike.py)を実装し、Microsoft Edge 実機で以下を検証・レポート化した（[プロンプト](prompts_SDD/create_frontend_spike.md) / [検証レポート](notebook/frontend-validation-report.md)）。
     - デザインモックの表現・インタラクションが `NiceGUI` 上で破綻なく再現できるかの確認。
     - ブラウザ制約が絡む機能（複数 D&D・フォルダ選択・非同期 Loading 等）の確実な実装パターンの確定。
     - `NiceGUI` 内部の仕組み（`FastAPI` / `WebSocket` / `Vue`・`Quasar`）と、UI 層とバックエンド層の安全な責務境界の把握。
     - 本実装へ向けた技術的リスク・回避策・上流ドキュメントへのフィードバック抽出。
6. 仕様駆動開発（SDD）によるフロントエンド + バックエンドの実装。
   - ユーザーは仕様の記述・承認に専念し、その仕様を起点にソフトウェアを実装する仕組みを検証（[指示プロンプト](prompts_SDD/create_sdd_specs.md) / [永続的ドキュメント](docs/)）。
     - ソフトウェアアーキテクチャにクリーンアーキテクチャを採用。
     - フロントエンドとバックエンドの疎結合化、およびドメイン層（コアロジック）の UI フレームワーク・外部 I/O からの独立性を確保。
     - 最内層のドメイン層から「実装＋単体テスト確認」を進め、完了後に外側の層へ段階的に広げることで実装の手戻りを最小化。
   - **結果:** 事前のバックエンド／フロントエンド技術検証で境界条件と技術制約を仕様へ織り込んだことで、初回実装で一発かつ正常に動作することを確認。
7. `PyInstaller` によるパッケージ化。
   - 完成済みの太陽光発電分析アプリケーションを、Python 環境の操作なしにダブルクリックで起動できる Windows 向け実行ファイル（`.exe`）としてパッケージング。（[指示プロンプト](prompts_SDD/create_package_exe.md)）

## フォルダ・ファイル構成
|フォルダ・ファイル|説明|備考|
|:---|:---|:---|
|app/|アプリを起動するスクリプト|-|
|data/|太陽光発電データ（csv）|GitHubには未アップロード|
|docs/|永続的ドキュメント（仕様書）|-|
|dummy_data/|動作確認用のダミー太陽光発電データ（csv）|2022〜2025年のサンプル4ファイル|
|notebook/|各実装要素の確認、兼、仕様駆動開発の仕様書|-|
|prompts_SDD/|UX/UI 検討・仕様駆動開発のドキュメント作成指示プロンプト|-|
|src/|主要な実装コード（Clean Architecture）|-|
|tests/|単体テスト・統合テストコード|-|
|ux/|Lean UX, 要件定義, 情報設計, デザインモック|-|
|README.md|本リポジトリの概要|-|

> `dummy_data/` には、アプリの動作をお試し頂くためのサンプルデータを置いています。本アプリでは `発電量(kwh)` のみを使用するため、`消費量(kwh)`・`売電量(kwh)`・`買電量(kwh)` は一律 `0.00` としています。

## 環境
- 開発環境：Windows / Python / VS Code / Antigravity

## アプリの起動・Windows 実行ファイル（`.exe`）ビルド手順

### 開発環境での起動
```powershell
uv run python app/main.py
```
空きポート（既定開始ポート `8080`）を自動取得し、ローカル URL と終了方法をコンソールへ表示したうえで既定ブラウザ（Microsoft Edge）を自動起動します。

### Windows 実行ファイル（`.exe`）のビルド
`.venv` 内の `dev` 依存（`jupyter`, `matplotlib`, `plotly`, `seaborn`, `pytest`, `mypy` 等）を巻き込まないよう、`uv run --isolated --no-dev --with pyinstaller` を使用して `--onedir` 形式でビルドします。

```powershell
uv run --isolated --no-dev --with pyinstaller pyinstaller `
  --noconfirm `
  --clean `
  --onedir `
  --console `
  --name SolarPowerChecker `
  --paths . `
  --collect-all nicegui `
  app/main.py
```

- **出力先**：`dist/SolarPowerChecker/SolarPowerChecker.exe`（フォルダ一式）
- **起動方法**：`SolarPowerChecker.exe` をダブルクリックするとコンソールウィンドウが開き、既定ブラウザが自動起動します。
- **終了方法**：開いたコンソールウィンドウを閉じるか、コンソール上で `Ctrl+C` を押してください。

## 技術ブログ（Zenn）
1. [Lean UX to Code：UX と仕様駆動開発（SDD）で UI をロジカルに素早く構築する](https://zenn.dev/is_rw/articles/3c25181082e029)

## 参考文献
1. [Jeff Gothelf, Josh Seiden 著, 坂田一倫 監訳, 児島修 訳, Lean UX 第3版 ―アジャイルなチームによるプロダクト開発, オライリー・ジャパン, 2022](https://www.oreilly.co.jp/books/9784873119984/)
2. [西見公宏，吉田真吾，大嶋勇樹, 実践Claude Code入門 ―現場で活用するためのAIコーディングの思考法, 技術評論社, 2025](https://gihyo.jp/book/2026/978-4-297-15354-0)
3. [Jesse James Garrett 著, 上野学, 篠原稔和 訳, The Elements of User Experience 5段階モデルで考えるUXデザイン, マイナビブックス, 2022](https://book.mynavi.jp/ec/products/detail/id=129696)
