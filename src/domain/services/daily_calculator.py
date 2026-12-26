"""日次集計・完全日判定・期間内欠損日抽出・補助指標（上位 N 日平均）算出サービス."""

from __future__ import annotations

import calendar
import math
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from src.domain.models import HourlyRecord
from src.domain.services.monthly_aggregator import MonthlyRawSummary


@dataclass(frozen=True)
class DailyMonthInfo:
    """1 か月分の日次推移データ.

    Attributes:
        values: 暦日数（28〜31）長の日別発電量リスト。完全日は kWh、欠損・不完全・期間外は `None`。
        missing_days: データ対象期間内（`start_date` 〜 `end_date`）における
            欠損・不完全日の日付番号。
        top_n: 補助指標および上位日強調の日数。
    """

    values: list[float | None]
    missing_days: list[int]
    top_n: int


@dataclass(frozen=True)
class AuxMetricInfo:
    """月別の補助指標（月内上位 N 日平均発電量）.

    Attributes:
        year: 西暦年。
        month: 月（1〜12）。
        top_n_avg: 完全月かつ完全日が `top_n` 日以上の場合の上位 N 日平均（kWh/日）。
            算出不可時は `None`。
        valid_days: 当該月内の完全日数。
    """

    year: int
    month: int
    top_n_avg: float | None
    valid_days: int


def calculate_daily_and_aux(
    records: Sequence[HourlyRecord],
    monthly: Sequence[MonthlyRawSummary],
    start_date: date,
    end_date: date,
    *,
    top_n_days: int = 5,
) -> tuple[dict[str, DailyMonthInfo], list[AuxMetricInfo]]:
    """日次推移データと補助指標（月内上位 N 日平均）を算出する.

    完全日判定は「実時間数 == 24 かつ NaN なし」とする。不完全日および欠損日は
    日次配列上で `None` とし、補助指標からも除外する。

    Args:
        records: 1 時間値レコード列。
        monthly: 月次基礎集計リスト。
        start_date: データ対象期間の開始日（両端含む）。
        end_date: データ対象期間の終了日（両端含む）。
        top_n_days: 補助指標の抽出上位日数（デフォルト 5）。

    Returns:
        `(`YYYY-MM` -> DailyMonthInfo の辞書, AuxMetricInfo のリスト)` のタプル。
    """
    by_day: dict[date, list[HourlyRecord]] = defaultdict(list)
    for rec in records:
        by_day[rec.timestamp.date()].append(rec)

    complete_day_kwh: dict[date, float] = {}
    for day_date, day_recs in by_day.items():
        has_nan = any(math.isnan(r.kwh) for r in day_recs)
        unique_hours = {r.timestamp.hour for r in day_recs}
        if len(unique_hours) == 24 and not has_nan:
            complete_day_kwh[day_date] = sum(r.kwh for r in day_recs)

    daily_map: dict[str, DailyMonthInfo] = {}
    aux_list: list[AuxMetricInfo] = []

    for month_rec in monthly:
        days_in_month = calendar.monthrange(month_rec.year, month_rec.month)[1]
        values: list[float | None] = []
        missing_days: list[int] = []

        for day_num in range(1, days_in_month + 1):
            current = date(month_rec.year, month_rec.month, day_num)
            kwh = complete_day_kwh.get(current)
            if kwh is not None:
                values.append(kwh)
            else:
                values.append(None)
                if start_date <= current <= end_date:
                    missing_days.append(day_num)

        ym_key = f"{month_rec.year}-{month_rec.month:02d}"
        daily_map[ym_key] = DailyMonthInfo(
            values=values,
            missing_days=missing_days,
            top_n=top_n_days,
        )

        valid_vals = [v for v in values if v is not None]
        valid_days = len(valid_vals)
        top_n_avg: float | None = None
        if month_rec.complete and top_n_days > 0 and valid_days >= top_n_days:
            top_vals = sorted(valid_vals, reverse=True)[:top_n_days]
            top_n_avg = sum(top_vals) / top_n_days

        aux_list.append(
            AuxMetricInfo(
                year=month_rec.year,
                month=month_rec.month,
                top_n_avg=top_n_avg,
                valid_days=valid_days,
            )
        )

    return daily_map, aux_list
