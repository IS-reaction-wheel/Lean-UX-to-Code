"""全期間の連続時系列および直近 12 か月合計算出サービス."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from src.domain.services.monthly_aggregator import MonthlyRawSummary


@dataclass(frozen=True)
class ContinuousSeriesPoint:
    """連続時系列の 1 か月分ポイント.

    Attributes:
        ym: 年月文字列（`YYYY-MM`）。
        kwh: 月間発電量（kWh）。データが存在しない月は `None`。
        complete: 完全月フラグ。
        rolling_12m_kwh: 当該月を末尾とする連続 12 完全月の合計（kWh/年）。不足時は `None`。
    """

    ym: str
    kwh: float | None
    complete: bool
    rolling_12m_kwh: float | None


def _iter_calendar_months(
    start_ym: tuple[int, int],
    end_ym: tuple[int, int],
) -> list[tuple[int, int]]:
    """開始年月から終了年月までの全暦月を昇順に列挙する.

    Args:
        start_ym: 開始 `(year, month)`。
        end_ym: 終了 `(year, month)`。

    Returns:
        全暦月の `(year, month)` リスト。
    """
    months: list[tuple[int, int]] = []
    year, month = start_ym
    while (year, month) <= end_ym:
        months.append((year, month))
        if month == 12:
            year += 1
            month = 1
        else:
            month += 1
    return months


def calculate_continuous_series(
    monthly: Sequence[MonthlyRawSummary],
) -> list[ContinuousSeriesPoint]:
    """最小年月〜最大年月の全暦月と直近 12 か月合計を算出する.

    Args:
        monthly: 月次基礎集計リスト。

    Returns:
        欠けのない暦月順の連続時系列ポイント一覧。
    """
    if not monthly:
        return []

    by_ym = {(r.year, r.month): r for r in monthly}
    all_yms = _iter_calendar_months(min(by_ym.keys()), max(by_ym.keys()))

    raw_items: list[tuple[int, int, float | None, bool]] = []
    for year, month in all_yms:
        rec = by_ym.get((year, month))
        if rec is None:
            raw_items.append((year, month, None, False))
        else:
            raw_items.append((year, month, rec.kwh, rec.complete))

    points: list[ContinuousSeriesPoint] = []
    for idx, (year, month, kwh, complete) in enumerate(raw_items):
        rolling_12m: float | None = None
        if idx >= 11:
            window = raw_items[idx - 11 : idx + 1]
            if all(item[3] and item[2] is not None for item in window):
                rolling_12m = sum(item[2] for item in window if item[2] is not None)
        points.append(
            ContinuousSeriesPoint(
                ym=f"{year}-{month:02d}",
                kwh=kwh,
                complete=complete,
                rolling_12m_kwh=rolling_12m,
            )
        )
    return points
