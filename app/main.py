"""アプリケーション起動エントリポイント（Composition Root）."""

from __future__ import annotations

import sys
from pathlib import Path

# `uv run python app/main.py` 実行時にリポジトリルートを import パスへ追加する
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from nicegui import ui  # noqa: E402

from src.application.ports import CsvSchemaConfig  # noqa: E402
from src.application.use_cases.analyze_solar_data import (  # noqa: E402
    AnalyzeSolarDataUseCase,
)
from src.infrastructure.ingestion.csv_parser import PandasCsvParser  # noqa: E402
from src.infrastructure.ingestion.time_series_merger import (  # noqa: E402
    LastWinsTimeSeriesMerger,
)
from src.presentation.pages.dashboard import register_dashboard_page  # noqa: E402


def create_use_case() -> AnalyzeSolarDataUseCase:
    """依存関係（Infrastructure → Application）を組み立ててユースケースを生成する.

    Returns:
        依存注入済みの `AnalyzeSolarDataUseCase`。
    """
    parser = PandasCsvParser(schema=CsvSchemaConfig())
    merger = LastWinsTimeSeriesMerger()
    return AnalyzeSolarDataUseCase(parser=parser, merger=merger)


def main() -> None:
    """依存関係を組み立てて NiceGUI ローカルサーバーを起動する."""
    use_case = create_use_case()
    register_dashboard_page(use_case)
    ui.run(
        title="太陽光発電量チェッカー",
        host="127.0.0.1",
        port=8080,
        reload=False,
        timeout_graceful_shutdown=1,
    )


if __name__ == "__main__":
    main()
