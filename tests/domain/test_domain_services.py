"""Domain 層集計サービスの単体テスト."""

from __future__ import annotations

from datetime import date, datetime

import pytest

from src.domain.services.annual_calculator import (
    calculate_annual_summaries,
    calculate_monthly_yoy,
)
from src.domain.services.baseline_calculator import (
    calculate_baselines,
    calculate_diff_ratios,
)
from src.domain.services.continuous_calculator import calculate_continuous_series
from src.domain.services.daily_calculator import calculate_daily_and_aux
from src.domain.services.monthly_aggregator import aggregate_monthly
from tests.conftest import make_month_records, make_year_records


def test_monthly_aggregator_complete_and_leap_year() -> None:
    """うるう年 2 月（696 時間）の完全月判定と 1 時間欠損時の不完全月判定を確認する."""
    leap_full = make_month_records(2020, 2, hourly_kwh=0.5)
    leap_missing = make_month_records(
        2024,
        2,
        hourly_kwh=0.5,
        skip_timestamps={datetime(2024, 2, 15, 12, 0)},
    )
    summaries, excluded = aggregate_monthly(leap_full + leap_missing)

    assert len(summaries) == 2
    assert summaries[0].year == 2020 and summaries[0].month == 2
    assert summaries[0].complete is True
    assert summaries[0].kwh == pytest.approx(696 * 0.5)

    assert summaries[1].year == 2024 and summaries[1].month == 2
    assert summaries[1].complete is False
    assert len(excluded) == 1
    assert "欠損時間" in excluded[0].exclude_reason


def test_monthly_aggregator_exclude_reasons() -> None:
    """開始途中・終了途中・月初 00:00 開始かつ月中 1 時間欠損の除外理由を正しく分類する."""
    mid_start = make_month_records(2023, 1, start_day=5, start_hour=10)
    mid_end = make_month_records(2023, 2, end_day=20, end_hour=15)
    internal_gap = make_month_records(
        2023,
        3,
        skip_timestamps={datetime(2023, 3, 10, 8, 0)},
    )
    _, excluded = aggregate_monthly(mid_start + mid_end + internal_gap)

    reasons = {(e.year, e.month): e.exclude_reason for e in excluded}
    assert "開始途中" in reasons[(2023, 1)]
    assert "途中まで" in reasons[(2023, 2)]
    assert "欠損時間" in reasons[(2023, 3)]


def test_baseline_single_year_has_no_baseline() -> None:
    """同月の完全月が 1 年分以下の場合、基準不成立かつ差比率は None になる."""
    records = make_year_records(2024, hourly_kwh=1.0)
    monthly, _ = aggregate_monthly(records)
    baselines = calculate_baselines(monthly)
    diffs = calculate_diff_ratios(monthly, baselines)

    assert len(baselines) == 12
    assert all(not b.has_baseline and b.med_kwh is None for b in baselines)
    assert all(val is None for val in diffs.values())


def test_baseline_multiple_years_and_diff_ratio() -> None:
    """複数年完全月から基準レンジ（最小・中央値・最大）と差比率を正しく算出する."""
    recs = (
        make_month_records(2022, 7, hourly_kwh=1.0)  # 744 kWh
        + make_month_records(2023, 7, hourly_kwh=2.0)  # 1488 kWh (median)
        + make_month_records(2024, 7, hourly_kwh=3.0)  # 2232 kWh
    )
    monthly, _ = aggregate_monthly(recs)
    baselines = calculate_baselines(monthly)
    july_base = baselines[6]

    assert july_base.month == 7
    assert july_base.has_baseline is True
    assert july_base.n_years == 3
    assert july_base.min_kwh == pytest.approx(744.0)
    assert july_base.med_kwh == pytest.approx(1488.0)
    assert july_base.max_kwh == pytest.approx(2232.0)

    diffs = calculate_diff_ratios(monthly, baselines)
    assert diffs[(2022, 7)] == pytest.approx(-0.5)
    assert diffs[(2023, 7)] == pytest.approx(0.0)
    assert diffs[(2024, 7)] == pytest.approx(0.5)


def test_continuous_series_under_12_months_and_gap_year() -> None:
    """12 か月未満は直近 12 か月合計が全件 None、中間年欠損を挟む期間も None になる."""
    short_monthly, _ = aggregate_monthly(make_year_records(2024, months=[1, 2, 3, 4, 5]))
    short_cont = calculate_continuous_series(short_monthly)
    assert len(short_cont) == 5
    assert all(pt.rolling_12m_kwh is None for pt in short_cont)

    # 2021 年と 2023 年のみ（2022 年が丸ごと欠損）
    gap_recs = make_year_records(2021, hourly_kwh=1.0) + make_year_records(2023, hourly_kwh=1.0)
    gap_monthly, _ = aggregate_monthly(gap_recs)
    gap_cont = calculate_continuous_series(gap_monthly)

    assert len(gap_cont) == 36
    by_ym = {pt.ym: pt for pt in gap_cont}
    assert by_ym["2021-12"].rolling_12m_kwh == pytest.approx(8760.0)
    assert by_ym["2022-06"].kwh is None
    assert by_ym["2022-06"].rolling_12m_kwh is None
    assert by_ym["2023-11"].rolling_12m_kwh is None
    assert by_ym["2023-12"].rolling_12m_kwh == pytest.approx(8760.0)


def test_daily_and_aux_incomplete_day_missing_days_and_top_n() -> None:
    """不完全日・期間外日の区別と、完全月・上位 N 日平均の境界条件を確認する."""
    # 2024-01 は 1/5 開始（1/5 は 14 時間のみの不完全日）、1/10 は 1 時間欠損（不完全日）
    jan_incomplete = make_month_records(
        2024,
        1,
        start_day=5,
        start_hour=10,
        skip_timestamps={datetime(2024, 1, 10, 12, 0)},
    )
    # 2024-02 は完全月（うるう年 29 日）。上位 5 日を 100, 90, 80, 70, 60 kWh に上書き
    feb_complete = make_month_records(
        2024,
        2,
        hourly_kwh=0.5,
        day_kwh_overrides={1: 100.0, 2: 90.0, 3: 80.0, 4: 70.0, 5: 60.0},
    )
    recs = jan_incomplete + feb_complete
    monthly, _ = aggregate_monthly(recs)

    daily_map, aux_list = calculate_daily_and_aux(
        recs,
        monthly,
        start_date=date(2024, 1, 5),
        end_date=date(2024, 2, 29),
        top_n_days=5,
    )

    jan_detail = daily_map["2024-01"]
    assert len(jan_detail.values) == 31
    # 1/1〜1/4 は期間外なので None だが missing_days には含まない
    assert jan_detail.values[0:4] == [None, None, None, None]
    # 1/5（不完全日）と 1/10（欠損時間あり）のみ期間内 missing_days に入る
    assert jan_detail.values[4] is None
    assert jan_detail.values[9] is None
    assert jan_detail.missing_days == [5, 10]

    aux_by_ym = {(a.year, a.month): a for a in aux_list}
    # 2024-01 は不完全月なので補助指標は None
    assert aux_by_ym[(2024, 1)].top_n_avg is None
    # 2024-02 は上位 5 日平均 = (100+90+80+70+60)/5 = 80.0
    assert aux_by_ym[(2024, 2)].top_n_avg == pytest.approx(80.0)
    assert aux_by_ym[(2024, 2)].valid_days == 29

    # top_n_days が有効日数を超える場合は None
    _, aux_large_n = calculate_daily_and_aux(
        recs,
        monthly,
        start_date=date(2024, 1, 5),
        end_date=date(2024, 2, 29),
        top_n_days=35,
    )
    assert all(a.top_n_avg is None for a in aux_large_n)


def test_annual_and_monthly_yoy_with_missing_middle_year() -> None:
    """中間年（2022 年）欠損時、2023 年の年間・月別前年比がいずれも None になる."""
    recs = (
        make_year_records(2021, hourly_kwh=1.0)
        + make_year_records(2023, hourly_kwh=1.2)
        + make_year_records(2024, hourly_kwh=1.5)
    )
    monthly, _ = aggregate_monthly(recs)
    annuals = calculate_annual_summaries(monthly)
    monthly_yoy = calculate_monthly_yoy(monthly)

    ann_by_year = {a.year: a for a in annuals}
    assert ann_by_year[2021].yoy_ratio is None
    assert ann_by_year[2023].yoy_ratio is None
    assert ann_by_year[2024].annual_kwh == pytest.approx(8784 * 1.5)
    assert ann_by_year[2024].yoy_ratio == pytest.approx((8784 * 1.5 - 8760 * 1.2) / (8760 * 1.2))

    assert monthly_yoy[(2023, 5)] is None
    assert monthly_yoy[(2024, 5)] == pytest.approx((1.5 - 1.2) / 1.2)
