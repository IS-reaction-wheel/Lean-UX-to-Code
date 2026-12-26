"""アプリケーション起動エントリポイント（Composition Root）."""

from __future__ import annotations

import sys
from pathlib import Path

# 開発実行（`uv run python app/main.py`）時にリポジトリルートを import パスへ追加する
if not getattr(sys, "frozen", False):
    _REPO_ROOT = Path(__file__).resolve().parent.parent
    if str(_REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(_REPO_ROOT))

from nicegui import native, ui  # noqa: E402

from src.application.ports import CsvSchemaConfig  # noqa: E402
from src.application.use_cases.analyze_solar_data import (  # noqa: E402
    AnalyzeSolarDataUseCase,
)
from src.infrastructure.ingestion.csv_parser import PandasCsvParser  # noqa: E402
from src.infrastructure.ingestion.time_series_merger import (  # noqa: E402
    LastWinsTimeSeriesMerger,
)
from src.presentation.pages.dashboard import register_dashboard_page  # noqa: E402

_HOST = "127.0.0.1"
_DEFAULT_START_PORT = 8080


def create_use_case() -> AnalyzeSolarDataUseCase:
    """依存関係（Infrastructure → Application）を組み立ててユースケースを生成する.

    Returns:
        依存注入済みの `AnalyzeSolarDataUseCase`。
    """
    parser = PandasCsvParser(schema=CsvSchemaConfig())
    merger = LastWinsTimeSeriesMerger()
    return AnalyzeSolarDataUseCase(parser=parser, merger=merger)


def _print_startup_banner(url: str) -> None:
    """起動 URL と終了方法を標準出力へ案内する.

    Args:
        url: ローカルサーバーのアクセス先 URL。
    """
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


if __name__ == "__main__":
    main()
