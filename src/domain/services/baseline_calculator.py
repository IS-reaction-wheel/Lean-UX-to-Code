"""同月基準レンジおよび基準中央値との差算出サービス."""

from __future__ import annotations

import statistics
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

from src.domain.services.monthly_aggregator import MonthlyRawSummary


@dataclass(frozen=True)
class MonthlyBaselineInfo:
    """月別（1〜12 月）の基準レンジ情報.

    Attributes:
        month: 月（1〜12）。
        min_kwh: 完全月の最小値（基準不成立時は `None`）。
        med_kwh: 完全月の中央値（基準不成立時は `None`）。
        max_kwh: 完全月の最大値（基準不成立時は `None`）。
        n_years: 基準算出に使用した完全月の年数。
        has_baseline: 基準成立フラグ（`n_years >= 2`）。
    """

    month: int
    min_kwh: float | None
    med_kwh: float | None
    max_kwh: float | None
    n_years: int
    has_baseline: bool


def calculate_baselines(
    monthly: Sequence[MonthlyRawSummary],
) -> list[MonthlyBaselineInfo]:
    """1〜12 月それぞれの基準レンジを全年の完全月から算出する.

    Args:
        monthly: 月次基礎集計リスト。

    Returns:
        1 月〜12 月の基準レンジ一覧（必ず長さ 12）。
    """
    by_month: dict[int, list[float]] = defaultdict(list)
    for rec in monthly:
        if rec.complete:
            by_month[rec.month].append(rec.kwh)

    baselines: list[MonthlyBaselineInfo] = []
    for month in range(1, 13):
        vals = by_month.get(month, [])
        n_years = len(vals)
        if n_years >= 2:
            baselines.append(
                MonthlyBaselineInfo(
                    month=month,
                    min_kwh=min(vals),
                    med_kwh=statistics.median(vals),
                    max_kwh=max(vals),
                    n_years=n_years,
                    has_baseline=True,
                )
            )
        else:
            baselines.append(
                MonthlyBaselineInfo(
                    month=month,
                    min_kwh=None,
                    med_kwh=None,
                    max_kwh=None,
                    n_years=n_years,
                    has_baseline=False,
                )
            )
    return baselines


def calculate_diff_ratios(
    monthly: Sequence[MonthlyRawSummary],
    baselines: Sequence[MonthlyBaselineInfo],
) -> dict[tuple[int, int], float | None]:
    """各月の基準中央値との差（比率）を算出する.

    完全月かつ同月の基準が成立し `med_kwh > 0` の場合のみ算出する。

    Args:
        monthly: 月次基礎集計リスト。
        baselines: 月別基準レンジ一覧。

    Returns:
        `(year, month)` をキーとする差比率の辞書。
    """
    base_by_month = {b.month: b for b in baselines}
    result: dict[tuple[int, int], float | None] = {}
    for rec in monthly:
        base = base_by_month.get(rec.month)
        if (
            rec.complete
            and base is not None
            and base.has_baseline
            and base.med_kwh is not None
            and base.med_kwh > 0
        ):
            result[(rec.year, rec.month)] = (rec.kwh - base.med_kwh) / base.med_kwh
        else:
            result[(rec.year, rec.month)] = None
    return result
