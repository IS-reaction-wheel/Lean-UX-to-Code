# Windows 実行ファイル（.exe）パッケージング 設計書（design.md）

> **作業単位**：`.steering/20261226-package-exe/`  
> **前提ドキュメント**：`.steering/20261226-package-exe/requirements.md`（承認済み）  
> **参照正本**：`docs/architecture.md`、`docs/development-guidelines.md`

---

## 1. 実装アプローチ概要

クリーンアーキテクチャの責務分離を維持したまま、変更箇所を **Composition Root（`app/main.py`）**、**Git 除外設定（`.gitignore`）**、**ビルド手順および関連ドキュメント** のみに限定する。

| 観点 | 設計方針 | 選定理由 |
|:---|:---|:---|
| ビルドツール・実行方法 | `uv run --isolated --no-dev --with pyinstaller pyinstaller ...` | `pyproject.toml` へ依存を追加せず、`.venv` 内の `dev` 依存（`jupyter`, `matplotlib`, `plotly`, `seaborn`, `pytest`, `mypy` 等）も隔離した最小構成でビルドするため。 |
| 出力形式 | `--onedir`（フォルダ一式出力）＋ `--console`（コンソールあり） | 起動時の展開待ちをなくし高速起動を実現しつつ、ウイルス対策ソフトの誤検知リスクを低減する。また、URL 案内と「ウィンドウを閉じる / `Ctrl+C`」による確実な終了手段を提供する。 |
| 成果物名 | `SolarPowerChecker`（出力先：`dist/SolarPowerChecker/SolarPowerChecker.exe`） | PyInstaller のブートローダや Windows パス・シェル上での文字化け・エスケープ問題を避けるため ASCII 識別子を採用する（ブラウザ上のタイトルは引き続き `太陽光発電量チェッカー`）。 |
| NiceGUI 静的アセット同梱 | `--collect-all nicegui` | `uv run --isolated --no-dev --with pyinstaller` の隔離環境内でも `.venv` の絶対パスに依存せず、NiceGUI 4.2.0 のフロントエンド資産（Vue 3 / Quasar / Tailwind / ECharts / テンプレート）とサブモジュールを一括同梱できるため。 |
| アプリケーション本体解決 | `--paths .` | `app/main.py` の `sys.path.insert` は PyInstaller の静的解析時に実行されないため、`--paths .` でリポジトリルートを探索パスへ明示し `src.*` パッケージを漏れなく解決するため。 |

---

## 2. コンポーネント・ファイル別変更設計

### 2.1 `app/main.py`（Composition Root）

#### 変更内容
1. **frozen 実行環境と開発実行環境の両立**
   - `getattr(sys, "frozen", False)` が `False`（通常の `uv run python app/main.py` 実行）のときのみ、従来どおり `_REPO_ROOT` を `sys.path` へ追加する。
   - `.exe`（frozen）実行時は PyInstaller バンドル内から直接 `src.*` をインポートする。
2. **空きポート自動取得とブラウザ自動起動**
   - `from nicegui import native, ui` をインポートし、`native.find_open_port(start_port=8080, host="127.0.0.1")` で空きポートを取得する（`8080` が空いていれば従来と同じ `8080` を使用し、競合時は `8081`〜`8999` の空きポートへ自動フォールバック）。
   - `ui.run(...)` に `host=host`, `port=port`, `show=True`, `reload=False`, `timeout_graceful_shutdown=1` を明示指定する。
3. **コンソール案内出力**
   - `ui.run(...)` 呼び出し直前に、ローカル URL（`http://127.0.0.1:<port>`）、ブラウザが自動で開かない場合の案内、および終了方法（コンソールウィンドウを閉じる / `Ctrl+C`）を `flush=True` で標準出力へ表示する。

#### 変更後の構成イメージ
```python
_HOST = "127.0.0.1"
_DEFAULT_START_PORT = 8080

if not getattr(sys, "frozen", False):
    _REPO_ROOT = Path(__file__).resolve().parent.parent
    if str(_REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(_REPO_ROOT))


def _print_startup_banner(url: str) -> None:
    """起動 URL と終了方法をコンソールへ案内する."""
    print("=" * 60, flush=True)
    print("太陽光発電量チェッカー を起動しています...", flush=True)
    print(f"URL: {url}", flush=True)
    print(
        "ブラウザが自動で開かない場合は、上記 URL をブラウザで開いてください。",
        flush=True,
    )
    print(
        "終了方法: このコンソールウィンドウを閉じるか、Ctrl+C を押してください。",
        flush=True,
    )
    print("=" * 60, flush=True)


def main() -> None:
    """依存関係を組み立てて NiceGUI ローカルサーバーを起動する."""
    use_case = create_use_case()
    register_dashboard_page(use_case)
    port = native.find_open_port(start_port=_DEFAULT_START_PORT, host=_HOST)
    _print_startup_banner(f"http://{_HOST}:{port}")
    ui.run(
        title="太陽光発電量チェッカー",
        host=_HOST,
        port=port,
        show=True,
        reload=False,
        timeout_graceful_shutdown=1,
    )
```

### 2.2 PyInstaller ビルドコマンド

リポジトリルートで以下のコマンドを実行する。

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

#### 各オプションの役割
| オプション | 役割 |
|:---|:---|
| `uv run --isolated --no-dev --with pyinstaller` | `.venv` を参照せず隔離環境を作成し、`pyproject.toml` の `[project].dependencies`（`nicegui`, `pandas`）のみを対象として PyInstaller を一時導入・実行。 |
| `--noconfirm` | 既存の `dist/SolarPowerChecker/` がある場合も確認プロンプトなしで上書き。 |
| `--clean` | 前回ビルドキャッシュ（`build/`）をクリアしてクリーンビルド。 |
| `--onedir` | 実行ファイルと依存ライブラリを 1 フォルダ（`dist/SolarPowerChecker/`）へ出力。 |
| `--console` | コンソールウィンドウを表示（URL 案内・`Ctrl+C` / ウィンドウ閉じによる確実な終了）。 |
| `--name SolarPowerChecker` | 出力フォルダおよび `.exe` のベース名を指定。 |
| `--paths .` | `src/` パッケージを PyInstaller の探索パスへ追加。 |
| `--collect-all nicegui` | NiceGUI の静的ファイル（JS/CSS/ECharts/Quasar/テンプレート）およびサブモジュールを漏れなく同梱。 |

#### ビルド時の切り分け方針
- 万一ビルド後の実行時に不足モジュール・アセット（例：`uvicorn` のループ/プロトコル実装や NiceGUI 関連データ等）が判明した場合は、`--collect-submodules` / `--hidden-import` 等で最小限に追加し、設計書と `README.md` のビルドコマンドへ正確に反映する。
- ビルド完了後、`dist/SolarPowerChecker/_internal/` 配下を確認し、`dev` 依存（`jupyter`, `matplotlib`, `plotly`, `seaborn`, `pytest`, `mypy`）が混入していないことを検証する。

### 2.3 `.gitignore`

`build/` と `dist/` はすでに記載されているため、PyInstaller がリポジトリルートに生成する `*.spec` を追記する。

```gitignore
# PyInstaller
*.spec
```

### 2.4 ドキュメント更新設計（影響分析合意分）

| ファイル | 更新箇所と内容 |
|:---|:---|
| `docs/architecture.md` | §3.1 にパッケージングツール（PyInstaller / `--onedir`）の行を追記。§3.2 に最小依存ビルドコマンド（`uv run --isolated --no-dev --with pyinstaller`）を追記。§4「Windows 終了待機」行に空きポート自動取得（`native.find_open_port()`）・`show=True` の起動仕様を追記。 |
| `docs/development-guidelines.md` | §5「除外対象（`.gitignore`）」に `build/`、`dist/`、`*.spec` を追記。 |
| `README.md` | アプリの起動方法（開発起動 `uv run python app/main.py`）および Windows 実行ファイル（`.exe`）のビルド手順・起動・終了手順のセクションを追記。 |

---

## 3. データ構造・影響範囲の分析

- **データ構造（DTO / Domain モデル）の変更**：なし。
- **テストへの影響**：
  - `tests/` 配下の既存テストは `src/` を対象としており破壊的影響なし。
  - `app/main.py` は品質ゲート（`ruff check` / `ruff format --check` / `mypy`）の対象に含まれるため、Python 3.12+ 型ヒントおよび Google スタイル Docstring 規約に完全準拠させる。
- **クリーンアーキテクチャへの影響**：
  - `src/` 配下（Domain / Application / Infrastructure / Presentation）は一切変更しない。
  - パッケージングに関する変更は Composition Root（`app/main.py`）とビルド・Git 設定のみに局所化される。
