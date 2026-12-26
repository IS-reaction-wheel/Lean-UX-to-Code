"""ファイル名昇順・同一日時後勝ちによる汎用時系列結合実装."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from src.application.ports import ParsedFileData
from src.domain.models import HourlyRecord


class LastWinsTimeSeriesMerger:
    """複数ファイルのレコードをファイル名昇順で結合し、重複日時は後勝ちで排除する実装.

    `TimeSeriesMergerPort` を満たす。ブラウザからのファイル投入順序に依存せず、
    常に決定論的な結合結果を返す。
    """

    def merge(self, parsed_files: Sequence[ParsedFileData]) -> list[HourlyRecord]:
        """正常ファイル群をファイル名昇順で結合し、日時昇順に整列して返す.

        Args:
            parsed_files: パース済みの正常ファイル一覧。

        Returns:
            重複排除・日時昇順整列済みの `HourlyRecord` リスト。
        """
        sorted_files = sorted(parsed_files, key=lambda item: item.validation.name)
        merged_by_ts: dict[datetime, float] = {}
        for parsed in sorted_files:
            if parsed.validation.status != "ok":
                continue
            for rec in parsed.records:
                merged_by_ts[rec.timestamp] = rec.kwh

        return [
            HourlyRecord(timestamp=ts, kwh=merged_by_ts[ts]) for ts in sorted(merged_by_ts.keys())
        ]
