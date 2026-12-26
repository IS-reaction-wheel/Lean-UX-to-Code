"""年別集計および年間・月別の前年比算出サービス."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

from src.domain.services.monthly_aggregator import MonthlyRawSummary


@dataclass(frozen=True)
class AnnualSummaryInfo:
    """年別集計サマリ.

    Attributes:
        year: 西暦年。
        complete_months: 当該年に含まれる完全月数（0〜12）。
        annual_kwh: 12 か月すべて完全月の場合の年間発電量合計（kWh/年）。それ以外は `None`。
        yoy_ratio: 明示的に `year - 1` と比較した年間前年比。双方完全かつ前年 > 0 のみ算出。
    """

    year: int
    complete_months: int
    annual_kwh: float | None
    yoy_ratio: float | None


def calculate_annual_summaries(
    monthly: Sequence[MonthlyRawSummary],
) -> list[AnnualSummaryInfo]:
    """年別合計および年間前年比を算出する.

    Args:
        monthly: 月次基礎集計リスト。

    Returns:
        西暦年昇順の年別集計サマリ一覧。
    """
    by_year: dict[int, list[MonthlyRawSummary]] = defaultdict(list)
    for rec in monthly:
        by_year[rec.year].append(rec)

    years = sorted(by_year.keys())
    annual_kwh_by_year: dict[int, float | None] = {}
    complete_count_by_year: dict[int, int] = {}

    for year in years:
        complete_recs = [r for r in by_year[year] if r.complete]
        complete_count_by_year[year] = len(complete_recs)
        annual_kwh_by_year[year] = (
            sum(r.kwh for r in complete_recs) if len(complete_recs) == 12 else None
        )

    summaries: list[AnnualSummaryInfo] = []
    for year in years:
        curr_kwh = annual_kwh_by_year[year]
        prev_kwh = annual_kwh_by_year.get(year - 1)
        yoy_ratio: float | None = None
        if curr_kwh is not None and prev_kwh is not None and prev_kwh > 0:
            yoy_ratio = (curr_kwh - prev_kwh) / prev_kwh

        summaries.append(
            AnnualSummaryInfo(
                year=year,
                complete_months=complete_count_by_year[year],
                annual_kwh=curr_kwh,
                yoy_ratio=yoy_ratio,
            )
        )
    return summaries


def calculate_monthly_yoy(
    monthly: Sequence[MonthlyRawSummary],
) -> dict[tuple[int, int], float | None]:
    """月別の前年比を明示的な `year - 1` 参照で算出する.

    Args:
        monthly: 月次基礎集計リスト。

    Returns:
        `(year, month)` をキーとする月別前年比の辞書。
    """
    by_ym = {(r.year, r.month): r for r in monthly}
    result: dict[tuple[int, int], float | None] = {}
    for rec in monthly:
        prev = by_ym.get((rec.year - 1, rec.month))
        if rec.complete and prev is not None and prev.complete and prev.kwh > 0:
            result[(rec.year, rec.month)] = (rec.kwh - prev.kwh) / prev.kwh
        else:
            result[(rec.year, rec.month)] = None
    return result
