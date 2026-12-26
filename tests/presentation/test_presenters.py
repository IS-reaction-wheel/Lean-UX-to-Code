"""Presentation 層（純粋表示変換 presenters/）の単体テスト."""

from __future__ import annotations

from src.application.dto import (
    AnalysisResult,
    AuxMetricPoint,
    ContinuousPoint,
    DailyMonthDetail,
    MonthlyBaseline,
    MonthlyRecord,
)
from src.presentation.presenters.chart_options import (
    build_chart_a_options,
    build_chart_c_options,
    build_chart_d_aux_options,
    build_chart_d_daily_options,
)
from src.presentation.presenters.formatters import (
    format_kwh,
    format_ratio_pct,
    heatmap_cell_color,
)


def _sample_result(*, with_rolling: bool) -> AnalysisResult:
    """テスト用の最小 `AnalysisResult` を構築する."""
    continuous = [
        ContinuousPoint(
            ym=f"2024-{m:02d}",
            kwh=400.0 + m * 10.0,
            complete=True,
            rolling_12m_kwh=5000.0 if (with_rolling and m == 12) else None,
        )
        for m in range(1, 13 if with_rolling else 7)
    ]
    return AnalysisResult(
        status="ok",
        files=[],
        meta=None,
        years=[2023, 2024],
        monthly=[
            MonthlyRecord(2023, 7, 500.0, True, -0.05, None),
            MonthlyRecord(2024, 7, 550.0, True, 0.05, 0.10),
        ],
        baseline=[
            MonthlyBaseline(m, 450.0, 525.0, 600.0, 2, True)
            if m == 7
            else MonthlyBaseline(m, None, None, None, 0, False)
            for m in range(1, 13)
        ],
        excluded_months=[],
        continuous=continuous,
        daily={
            "2024-07": DailyMonthDetail(values=[10.0, None, 30.0, 20.0], missing_days=[2], top_n=2)
        },
        aux_metric=[
            AuxMetricPoint(2023, 7, 22.5, 31),
            AuxMetricPoint(2024, 7, 25.0, 31),
        ],
        annual=[],
    )


def test_formatters_and_heatmap_saturation_clamp() -> None:
    """数値・比率フォーマットおよび ±20% 飽和クランプを確認する."""
    assert format_kwh(None) == "—"
    assert format_kwh(1234.6) == "1,235"
    assert format_kwh(12.34, decimals=1) == "12.3"

    assert format_ratio_pct(None) == "—"
    assert format_ratio_pct(0.1234) == "+12.3%"
    assert format_ratio_pct(-0.05) == "−5.0%"

    assert heatmap_cell_color(None) == "#ffffff"
    # ±20% 超過は上限アルファ 0.50 にクランプされる
    assert heatmap_cell_color(-0.20) == "rgba(213, 94, 0, 0.50)"
    assert heatmap_cell_color(-0.42) == "rgba(213, 94, 0, 0.50)"
    assert heatmap_cell_color(0.20) == "rgba(0, 114, 178, 0.50)"
    assert heatmap_cell_color(0.35) == "rgba(0, 114, 178, 0.50)"
    assert heatmap_cell_color(0.10) == "rgba(0, 114, 178, 0.25)"


def test_chart_c_hides_right_axis_when_under_12_months() -> None:
    """12 か月未満（rolling_12m_kwh 全件 None）時は右軸が非表示になり余白が縮小される."""
    short_opts = build_chart_c_options(_sample_result(with_rolling=False), selected_ym=None)
    assert short_opts["yAxis"][1]["show"] is False
    assert short_opts["grid"]["right"] == 20

    full_opts = build_chart_c_options(_sample_result(with_rolling=True), selected_ym=(2024, 7))
    assert full_opts["yAxis"][1]["show"] is True
    assert full_opts["yAxis"][1]["scale"] is True
    assert full_opts["grid"]["right"] == 68
    assert full_opts["series"][0]["markLine"]["data"] == [{"xAxis": "2024-07"}]


def test_chart_a_and_d_options_structure() -> None:
    """B(a)・D 左・D 右のオプション構造と上位日強調を確認する."""
    res = _sample_result(with_rolling=True)
    opts_a = build_chart_a_options(res, focus_year=2024, selected_ym=(2024, 7))
    assert len(opts_a["xAxis"]["data"]) == 12
    assert ":formatter" in opts_a["tooltip"]
    assert ":min" in opts_a["yAxis"]

    opts_d1 = build_chart_d_daily_options(res.daily["2024-07"])
    bars = opts_d1["series"][0]["data"]
    assert bars[1] is None
    # 上位 2 日（index 2=30.0, index 3=20.0）がアクセント色で強調される
    assert bars[2]["itemStyle"]["color"] == "#1d4ed8"
    assert bars[3]["itemStyle"]["color"] == "#1d4ed8"
    assert bars[0]["itemStyle"]["color"] == "#cbd5e1"

    opts_d2 = build_chart_d_aux_options(res, selected_ym=(2024, 7))
    assert opts_d2["xAxis"]["data"] == ["2023年", "2024年"]
    assert opts_d2["series"][0]["data"][1]["symbolSize"] == 12
