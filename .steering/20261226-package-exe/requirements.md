# Windows 実行ファイル（.exe）パッケージング 要求定義書（requirements.md）

> **作業単位**：`.steering/20261226-package-exe/`  
> **参照正本**：`docs/product-requirements.md`、`docs/functional-design.md`、`docs/architecture.md`、`docs/repository-structure.md`、`docs/development-guidelines.md`、`docs/glossary.md`  
> **入力指示**：`prompts_SDD/create_package_exe.md`

---

## 1. 今回の作業の目的・スコープ

完成済みの太陽光発電分析アプリケーションを、Python 環境やターミナルの操作なしにダブルクリックで起動できる **Windows 向け実行ファイル（`.exe` / コンソールあり）** としてパッケージングする。

### 対象範囲
1. **起動エントリポイントの整備（`app/main.py`）**
   - 空きポート自動取得（`nicegui.native.find_open_port()`）によるポート競合回避。
   - 既定ブラウザ（Microsoft Edge）の自動起動（`show=True`）。
   - `reload=False` および `timeout_graceful_shutdown=1` の適用。
   - 起動時にローカル URL（`http://127.0.0.1:<port>`）および終了方法（コンソールウィンドウを閉じる / `Ctrl+C`）を標準出力へ案内する。
   - 既存の開発起動（`uv run python app/main.py`）との両立を維持する。
2. **PyInstaller による最小依存ビルド手順の確立とビルド実行**
   - `uv run --isolated --no-dev --with pyinstaller ...` により、`.venv` 内の `dev` 依存（`jupyter`, `matplotlib`, `plotly`, `seaborn`, `pytest`, `mypy` 等）を隔離・除外して `--onedir` 形式でビルドする。
   - NiceGUI 実行に必要な静的ファイル・テンプレート・アセットを過不足なく同梱し、`dist/` 配下に実行ファイル一式を生成する。
3. **Git 除外設定の整備（`.gitignore`）**
   - ビルド生成物（`build/`, `dist/`, `*.spec`）を `.gitignore` で管理対象外とする（`build/`, `dist/` は記載済みのため `*.spec` を追記）。
4. **関連ドキュメントの更新**
   - 影響分析で合意した永続的ドキュメント（`docs/architecture.md`、`docs/development-guidelines.md`）および `README.md` にビルド・起動手順および除外対象を反映する。

### 対象外（スコープ外）
- `src/` 配下（Domain / Application / Infrastructure / Presentation）の業務ロジック・UI コンポーネントの機能変更（クリーンアーキテクチャの責務分離を維持し、原則変更しない）。
- `--onefile` 形式での単一バイナリ化、コンソール非表示（`--noconsole` / `--windowed`）モード、ネイティブウィンドウ（`native=True` / `pywebview`）化。
- コード署名（Code Signing）やインストーラ（MSIX / Inno Setup 等）の作成。
- `git commit` 等の Git 書き込み操作（ユーザー手動）。

---

## 2. 対象ユーザーストーリー

| ID | ユーザーストーリー |
|:---|:---|
| **US-EXE-1** | 設備の所有者として、Python や `uv` のコマンドを打たずに、フォルダ内の `.exe` をダブルクリックするだけでアプリを起動し、既定ブラウザ（Microsoft Edge）で分析画面を開きたい。 |
| **US-EXE-2** | 設備の所有者として、利用終了時にコンソールウィンドウを閉じる（または `Ctrl+C` を押す）だけで確実にローカルサーバープロセスを終了させたい。 |
| **US-EXE-3** | 開発者として、最小限のランタイム依存のみで再現性高く `.exe` をビルドでき、かつ従来の `uv run python app/main.py` による開発フローや自動品質ゲートを壊さずに維持したい。 |

---

## 3. 受け入れ条件

1. **ビルド成功と成果物生成**
   - `uv run --isolated --no-dev --with pyinstaller ...` により `--onedir` ビルドがエラーなく完了し、`dist/` 配下に `.exe` と実行に必要なファイル一式が生成されること。
   - ビルド成果物に `dev` 依存（`jupyter`, `matplotlib`, `plotly`, `seaborn`, `pytest`, `mypy` 等）が混入していないこと。
2. **起動・終了・開発実行の両立**
   - `app/main.py` が空きポートを自動取得して `http://127.0.0.1:<port>` で起動し、ローカル URL と終了方法を標準出力に表示すること。
   - `show=True`、`reload=False`、`timeout_graceful_shutdown=1` が設定されていること。
   - 従来の `uv run python app/main.py` による開発起動が正常に動作すること。
3. **クリーンアーキテクチャおよび Git 管理ルール遵守**
   - 変更が Composition Root（`app/main.py`）、`.gitignore`、および合意したドキュメント（`docs/`, `README.md`）に限定され、`src/` 配下の業務ロジック・UI に不要な変更が入っていないこと。
   - `build/`, `dist/`, `*.spec` が `.gitignore` に含まれており、Git 管理対象外であること。
4. **自動品質ゲートの全通過**
   - 以下 4 コマンドがすべてエラー 0 件で通過すること：
     - `uv run ruff check src tests app`
     - `uv run ruff format --check src tests app`
     - `uv run mypy src tests app`
     - `uv run pytest`
5. **実機確認チェックリストの提示**
   - 完了報告時に、ユーザーがローカル PC 上で `.exe` を検証するための手順（ターミナル起動 → ダブルクリック起動 → Edge 自動表示 → 実データ CSV D&D／フォルダ選択 → リロード初期化 → コンソール終了後のプロセス消失確認）が提示されていること。

---

## 4. 制約事項

- **依存追加の禁止**：`pyproject.toml` へ依存を追加する必要が生じた場合は、無断で追加・インストールせず必ず事前にユーザーへ提案・承認を得ること（基本方針として `uv run --isolated --no-dev --with pyinstaller` を用い、`pyproject.toml` の変更は行わない）。
- **層境界の維持**：`docs/architecture.md` §1.2 の依存ルールを厳守し、`src/` 配下へのパッケージング固有コードの混入を避けること。
- **承認ゲートの遵守**：`.steering/20261226-package-exe/` 配下のドキュメント（`requirements.md` → `design.md` → `tasklist.md`）は 1 ファイルごとにユーザー承認を得てから次へ進むこと。
- **Git 操作の制限**：`git commit`・`git push` 等の Git 書き込み操作は行わないこと。
