# Windows 実行ファイル（.exe）パッケージング タスクリスト（tasklist.md）

> **作業単位**：`.steering/20261226-package-exe/`  
> **前提ドキュメント**：`requirements.md`（承認済み）、`design.md`（承認済み）

---

## タスク一覧

### フェーズ 1：ドキュメント更新（影響分析合意分）
- [x] **T-1**：`docs/architecture.md` の更新（§3.1・§3.2 に PyInstaller 最小依存ビルド方針を追記、§4 に空きポート自動取得・`show=True` の起動設定を反映）
- [x] **T-2**：`docs/development-guidelines.md` の更新（§5 Git 規約の `.gitignore` 除外対象へ `build/`, `dist/`, `*.spec` を追記）
- [x] **T-3**：`README.md` の更新（開発起動手順、および Windows 実行ファイル `.exe` のビルド・起動・終了手順を追記）

### フェーズ 2：実装および設定更新
- [x] **T-4**：`app/main.py` の更新
  - `getattr(sys, "frozen", False)` ガードで開発起動と `.exe` 実行を両立
  - `nicegui.native.find_open_port(start_port=8080, host="127.0.0.1")` による空きポート自動取得
  - 起動時コンソール案内（ローカル URL・終了方法）の出力関数 `_print_startup_banner` を追加
  - `ui.run(..., host="127.0.0.1", port=port, show=True, reload=False, timeout_graceful_shutdown=1)` の設定
- [x] **T-5**：`.gitignore` へ `*.spec` を追記（`build/`, `dist/`, `*.spec` がすべて除外されていることを確認）

### フェーズ 3：PyInstaller ビルドおよび成果物検証
- [x] **T-6**：最小依存での PyInstaller `--onedir` ビルド実行
  - `uv run --isolated --no-dev --with pyinstaller pyinstaller --noconfirm --clean --onedir --console --name SolarPowerChecker --paths . --collect-all nicegui app/main.py`
  - `dist/SolarPowerChecker/SolarPowerChecker.exe` および `_internal/` 一式の生成を確認
- [x] **T-7**：ビルド成果物の健全性確認
  - `_internal/` 配下に NiceGUI 静的アセット（`static` / `echart`）が同梱されていること、かつ `dev` 依存（`jupyter`, `matplotlib`, `plotly`, `seaborn`, `pytest`, `mypy`）が混入していないことを確認（サイズ 129.5 MB）
  - `.exe` の起動〜`http://127.0.0.1:8080` の HTTP 200 応答および STDERR なしのスモーク確認を完了

### フェーズ 4：品質ゲートおよび完了報告
- [x] **T-8**：品質ゲート 4 コマンドの実行とエラー 0 件確認
  - `uv run ruff check src tests app`
  - `uv run ruff format --check src tests app`
  - `uv run mypy src tests app`
  - `uv run pytest`
- [x] **T-9**：`tasklist.md` の進捗チェックを完了状態へ更新し、ユーザー向け `.exe` 実機確認チェックリストを提示する

---

## 完了条件

1. 上記タスク **T-1 〜 T-9** がすべて完了し、チェックボックスが `[x]` であること。
2. `dist/SolarPowerChecker/SolarPowerChecker.exe` が `dev` 依存なしで正常に生成されていること。
3. 品質ゲート 4 コマンドすべてがエラー 0 件で通過していること。
4. `src/` 配下および `pyproject.toml` に不要な変更が入っていないこと、`git commit` 等の Git 書き込み操作を行っていないこと。
5. ユーザーがローカル PC 上で `.exe` の実機確認を実施するためのチェックリストが提示されていること。
