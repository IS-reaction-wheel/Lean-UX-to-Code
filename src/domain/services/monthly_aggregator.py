"""月次集計・厳密完全月判定・除外理由分類サービス."""

from __future__ import annotations

import calendar
import math
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from src.domain.models import HourlyRecord


@dataclass(frozen=True)
class MonthlyRawSummary:
    """月次の基礎集計結果.

    Attributes:
        year: 西暦年。
        month: 月（1〜12）。
        kwh: 月間発電量合計（kWh）。
        complete: 厳密完全月フラグ（実時間数 == 暦日数 × 24 かつ NaN なし）。
    """

    year: int
    month: int
    kwh: float
    complete: bool


@dataclass(frozen=True)
class ExcludedMonthInfo:
    """年比較から除外された不完全月の情報.

    Attributes:
        year: 西暦年。
        month: 月（1〜12）。
        kwh: 当該月の発電量合計（kWh）。
        exclude_reason: 除外理由の説明文。
    """

    year: int
    month: int
    kwh: float
    exclude_reason: str


def _classify_exclude_reason(
    year: int,
    month: int,
    timestamps: set[datetime],
    has_nan: bool,
) -> str:
    """不完全月の除外理由を分類する.

    Args:
        year: 西暦年。
        month: 月（1〜12）。
        timestamps: 当該月に含まれる一意な日時集合。
        has_nan: 当該月内に NaN が含まれているか。

    Returns:
        除外理由の日本語説明文。
    """
    if has_nan or not timestamps:
        return "欠損時間があるため（1か月分に満たない）"

    days_in_month = calendar.monthrange(year, month)[1]
    month_start = datetime(year, month, 1, 0, 0)
    month_end = datetime(year, month, days_in_month, 23, 0)

    first_ts = min(timestamps)
    last_ts = max(timestamps)
    span_hours = int((last_ts - first_ts).total_seconds() // 3600) + 1
    has_internal_gap = len(timestamps) < span_hours

    if not has_internal_gap and first_ts > month_start and last_ts == month_end:
        return "データ開始途中のため（1か月分に満たない）"
    if not has_internal_gap and first_ts == month_start and last_ts < month_end:
        return "途中までのデータのため（1か月分に満たない）"
    return "欠損時間があるため（1か月分に満たない）"


def aggregate_monthly(
    records: Sequence[HourlyRecord],
) -> tuple[list[MonthlyRawSummary], list[ExcludedMonthInfo]]:
    """1 時間値レコードから月次集計および不完全月リストを算出する.

    Args:
        records: 日時昇順に整列済みの 1 時間値レコード列。

    Returns:
        `(月次基礎集計リスト, 除外月リスト)` のタプル。いずれも `(year, month)` 昇順。
    """
    grouped: dict[tuple[int, int], list[HourlyRecord]] = defaultdict(list)
    for rec in records:
        grouped[(rec.timestamp.year, rec.timestamp.month)].append(rec)

    summaries: list[MonthlyRawSummary] = []
    excluded: list[ExcludedMonthInfo] = []

    for year, month in sorted(grouped.keys()):
        month_recs = grouped[(year, month)]
        days_in_month = calendar.monthrange(year, month)[1]
        expected_hours = days_in_month * 24

        has_nan = any(math.isnan(r.kwh) for r in month_recs)
        unique_ts = {r.timestamp for r in month_recs}
        total_kwh = sum(r.kwh for r in month_recs if not math.isnan(r.kwh))
        is_complete = (len(unique_ts) == expected_hours) and (not has_nan)

        summaries.append(
            MonthlyRawSummary(
                year=year,
                month=month,
                kwh=total_kwh,
                complete=is_complete,
            )
        )
        if not is_complete:
            reason = _classify_exclude_reason(year, month, unique_ts, has_nan)
            excluded.append(
                ExcludedMonthInfo(
                    year=year,
                    month=month,
                    kwh=total_kwh,
                    exclude_reason=reason,
                )
            )

    return summaries, excluded
