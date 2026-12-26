"""ECharts オプション辞書を構築する純粋関数群（NiceGUI 非依存）."""

from __future__ import annotations

from typing import Any

from src.application.dto import AnalysisResult, DailyMonthDetail

COLOR_ACCENT: str = "#1d4ed8"
COLOR_INK: str = "#0f172a"
COLOR_GRAY: str = "#94a3b8"
COLOR_BAND: str = "#e2e8f0"
COLOR_MEDIAN: str = "#64748b"


def build_chart_a_options(
    result: AnalysisResult,
    focus_year: int | None,
    selected_ym: tuple[int, int] | None,
) -> dict[str, Any]:
    """チャート B(a)（月別基準レンジ＋各年の位置）の ECharts オプションを構築する.

    Args:
        result: バックエンドから返却された集計結果。
        focus_year: 折れ線で強調表示する対象年。
        selected_ym: 現在選択中の `(year, month)`。未選択時は `None`。

    Returns:
        `ui.echart` へ渡す ECharts オプション辞書。
    """
    months = list(range(1, 13))
    base_by_month = {b.month: b for b in result.baseline}
    rec_by_ym = {(r.year, r.month): r for r in result.monthly}

    other_points: list[dict[str, Any]] = []
    for rec in result.monthly:
        if not rec.complete or rec.year == focus_year:
            continue
        other_points.append(
            {
                "value": [rec.month - 1, round(rec.kwh, 1)],
                "y": rec.year,
                "m": rec.month,
                "d": rec.diff_ratio,
            }
        )

    focus_line: list[dict[str, Any] | None] = []
    if focus_year is not None:
        for month in months:
            focus_rec = rec_by_ym.get((focus_year, month))
            if focus_rec and focus_rec.complete:
                focus_line.append(
                    {
                        "value": round(focus_rec.kwh, 1),
                        "y": focus_rec.year,
                        "m": focus_rec.month,
                        "d": focus_rec.diff_ratio,
                    }
                )
            else:
                focus_line.append(None)

    selected_point: list[dict[str, Any]] = []
    if selected_ym is not None:
        sel_rec = rec_by_ym.get(selected_ym)
        if sel_rec and sel_rec.complete:
            selected_point.append({"value": [sel_rec.month - 1, round(sel_rec.kwh, 1)]})

    focus_label = f"{focus_year}年" if focus_year is not None else "注目年"
    band_min: list[float | None] = []
    band_span: list[float | None] = []
    med_line: list[float | None] = []
    for month in months:
        base = base_by_month.get(month)
        if (
            base is not None
            and base.has_baseline
            and base.min_kwh is not None
            and base.med_kwh is not None
            and base.max_kwh is not None
        ):
            band_min.append(round(base.min_kwh, 1))
            band_span.append(round(base.max_kwh - base.min_kwh, 1))
            med_line.append(round(base.med_kwh, 1))
        else:
            band_min.append(None)
            band_span.append(None)
            med_line.append(None)

    return {
        "animation": False,
        "grid": {"left": 54, "right": 14, "top": 36, "bottom": 26},
        "legend": {
            "top": 0,
            "itemWidth": 14,
            "itemHeight": 8,
            "textStyle": {"fontSize": 11, "color": "#475569"},
            "data": ["基準レンジ（最小〜最大）", "基準中央値", "他の年", focus_label],
        },
        "tooltip": {
            "trigger": "item",
            ":formatter": """(p) => {
                if (!p.data || !p.data.y) return '';
                const val = Array.isArray(p.data.value) ? p.data.value[1] : p.data.value;
                const d = p.data.d;
                const pct = d === null || d === undefined
                    ? '—'
                    : (d >= 0 ? '+' : '−') + (Math.abs(d) * 100).toFixed(1) + '%';
                return (
                    `<b>${p.data.y}年${p.data.m}月</b><br>`
                    + `${Math.round(val).toLocaleString('ja-JP')} kWh<br>`
                    + `基準中央値比 ${pct}`
                );
            }""",
        },
        "xAxis": {
            "type": "category",
            "data": [f"{m}月" for m in months],
            "boundaryGap": True,
            "axisLabel": {"fontSize": 11},
            "axisTick": {"show": False},
        },
        "yAxis": {
            "type": "value",
            "name": "kWh／月",
            "nameTextStyle": {"fontSize": 11, "color": "#64748b"},
            ":min": "(v) => Math.max(0, Math.floor((v.min * 0.85) / 50) * 50)",
            "axisLabel": {"fontSize": 11},
            "splitLine": {"lineStyle": {"color": "#eef2f6"}},
        },
        "series": [
            {
                "name": "_min",
                "type": "line",
                "stack": "band",
                "data": band_min,
                "symbol": "none",
                "lineStyle": {"opacity": 0},
                "silent": True,
                "tooltip": {"show": False},
            },
            {
                "name": "基準レンジ（最小〜最大）",
                "type": "line",
                "stack": "band",
                "data": band_span,
                "symbol": "none",
                "lineStyle": {"opacity": 0},
                "areaStyle": {"color": COLOR_BAND},
                "silent": True,
            },
            {
                "name": "基準中央値",
                "type": "line",
                "data": med_line,
                "symbol": "none",
                "lineStyle": {"color": COLOR_MEDIAN, "width": 1.5, "type": "dashed"},
                "silent": True,
            },
            {
                "name": "他の年",
                "type": "scatter",
                "data": other_points,
                "symbolSize": 7,
                "itemStyle": {"color": "#ffffff", "borderColor": COLOR_GRAY, "borderWidth": 1.2},
            },
            {
                "name": focus_label,
                "type": "line",
                "data": focus_line,
                "symbolSize": 9,
                "itemStyle": {"color": COLOR_ACCENT},
                "lineStyle": {"color": COLOR_ACCENT, "width": 2.2},
                "z": 5,
            },
            {
                "name": "_sel",
                "type": "scatter",
                "data": selected_point,
                "symbolSize": 22,
                "itemStyle": {"color": "transparent", "borderColor": COLOR_INK, "borderWidth": 2},
                "silent": True,
                "z": 9,
                "tooltip": {"show": False},
            },
        ],
    }


def build_chart_c_options(
    result: AnalysisResult,
    selected_ym: tuple[int, int] | None,
    *,
    show_monthly: bool = True,
    show_rolling_12m: bool = True,
) -> dict[str, Any]:
    """チャート C（全期間連続時系列・二軸＋右軸自動フィット）のオプションを構築する.

    `rolling_12m_kwh` が全件 `None`（12 か月未満等）または非表示指定の場合は、
    右軸を `show: False` とし右余白を縮小する。

    Args:
        result: バックエンドから返却された集計結果。
        selected_ym: 現在選択中の `(year, month)`。
        show_monthly: 月次系列を表示するか。
        show_rolling_12m: 直近 12 か月合計系列を表示するか。

    Returns:
        `ui.echart` へ渡す ECharts オプション辞書。
    """
    points = result.continuous
    axis = [pt.ym for pt in points]
    monthly_data = [
        {
            "value": round(pt.kwh, 1),
            "symbol": "circle",
            "symbolSize": 4 if pt.complete else 8,
            "itemStyle": (
                {"color": "#64748b"}
                if pt.complete
                else {"color": "#ffffff", "borderColor": "#64748b", "borderWidth": 1.5}
            ),
        }
        if pt.kwh is not None
        else None
        for pt in points
    ]
    rolling_data = [
        round(pt.rolling_12m_kwh, 1) if pt.rolling_12m_kwh is not None else None for pt in points
    ]
    has_rolling_values = any(val is not None for val in rolling_data)
    show_right_axis = show_rolling_12m and has_rolling_values

    series: list[dict[str, Any]] = []
    if show_monthly:
        monthly_series_def: dict[str, Any] = {
            "name": "月次発電量",
            "type": "line",
            "data": monthly_data,
            "connectNulls": False,
            "lineStyle": {"color": "#94a3b8", "width": 1.2},
        }
        series.append(monthly_series_def)

    if show_rolling_12m:
        rolling_series_def: dict[str, Any] = {
            "name": "直近12か月合計",
            "type": "line",
            "yAxisIndex": 1,
            "data": rolling_data,
            "symbol": "none",
            "connectNulls": False,
            "lineStyle": {"color": COLOR_ACCENT, "width": 2.4},
        }
        series.append(rolling_series_def)

    if selected_ym is not None and series:
        sel_key = f"{selected_ym[0]}-{selected_ym[1]:02d}"
        if sel_key in axis:
            series[0]["markLine"] = {
                "silent": True,
                "symbol": "none",
                "label": {
                    "formatter": f"{selected_ym[0]}年{selected_ym[1]}月",
                    "fontSize": 11,
                    "color": COLOR_INK,
                },
                "lineStyle": {"color": COLOR_INK, "width": 1.5, "type": "solid"},
                "data": [{"xAxis": sel_key}],
            }

    return {
        "animation": False,
        "grid": {"left": 58, "right": 68 if show_right_axis else 20, "top": 36, "bottom": 28},
        "legend": {"top": 0, "textStyle": {"fontSize": 11, "color": "#475569"}, "itemHeight": 8},
        "tooltip": {
            "trigger": "axis",
            "axisPointer": {"type": "line"},
            ":valueFormatter": (
                "(v) => v == null ? '—' : Math.round(v).toLocaleString('ja-JP') + ' kWh'"
            ),
        },
        "xAxis": {
            "type": "category",
            "data": axis,
            "axisTick": {"show": False},
            "axisLabel": {
                "interval": 0,
                "fontSize": 11,
                ":formatter": (
                    "(v) => v.slice(0, 4) + '/' + v.slice(5)"
                    if len(axis) <= 12
                    else "(v) => v.endsWith('-01') ? v.slice(0, 4) + '年' : ''"
                ),
            },
        },
        "yAxis": [
            {
                "type": "value",
                "show": show_monthly,
                "name": "月次（kWh/月）",
                "min": 0,
                "nameTextStyle": {"fontSize": 11, "color": "#64748b"},
                "axisLabel": {"fontSize": 11},
                "splitLine": {"lineStyle": {"color": "#eef2f6"}},
            },
            {
                "type": "value",
                "show": show_right_axis,
                "name": "直近12か月合計（kWh/年）",
                "scale": True,
                "nameTextStyle": {"fontSize": 11, "color": COLOR_ACCENT},
                "axisLabel": {"fontSize": 11, "color": COLOR_ACCENT},
                "splitLine": {"show": False},
            },
        ],
        "series": series,
    }


def build_chart_d_daily_options(detail: DailyMonthDetail) -> dict[str, Any]:
    """チャート D 左（選択月の日次棒グラフ・上位 N 日強調）のオプションを構築する.

    Args:
        detail: 選択月の日次推移データ。

    Returns:
        `ui.echart` へ渡す ECharts オプション辞書。
    """
    indexed_valid = [(val, idx) for idx, val in enumerate(detail.values) if val is not None]
    indexed_valid.sort(key=lambda pair: pair[0], reverse=True)
    top_indices = {idx for _, idx in indexed_valid[: detail.top_n]}

    bar_data = [
        None
        if val is None
        else {
            "value": round(val, 2),
            "itemStyle": {"color": COLOR_ACCENT if idx in top_indices else "#cbd5e1"},
        }
        for idx, val in enumerate(detail.values)
    ]

    return {
        "animation": False,
        "grid": {"left": 48, "right": 12, "top": 20, "bottom": 28},
        "tooltip": {
            "trigger": "axis",
            ":valueFormatter": (
                "(v) => v == null ? '欠損／不完全日' : Number(v).toFixed(1) + ' kWh'"
            ),
        },
        "xAxis": {
            "type": "category",
            "data": [str(i + 1) for i in range(len(detail.values))],
            "axisLabel": {"fontSize": 11},
            "axisTick": {"show": False},
            "name": "日",
            "nameTextStyle": {"fontSize": 11, "color": "#64748b"},
        },
        "yAxis": {
            "type": "value",
            "name": "kWh／日",
            "nameTextStyle": {"fontSize": 11, "color": "#64748b"},
            "axisLabel": {"fontSize": 11},
            "splitLine": {"lineStyle": {"color": "#eef2f6"}},
        },
        "series": [{"type": "bar", "data": bar_data, "barCategoryGap": "20%"}],
    }


def build_chart_d_aux_options(
    result: AnalysisResult,
    selected_ym: tuple[int, int],
) -> dict[str, Any]:
    """チャート D 右（選択月の補助指標：上位 N 日平均の年別推移）のオプションを構築する.

    Args:
        result: バックエンドから返却された集計結果。
        selected_ym: 現在選択中の `(year, month)`。

    Returns:
        `ui.echart` へ渡す ECharts オプション辞書。
    """
    sel_year, sel_month = selected_ym
    aux_by_year = {a.year: a.top_n_avg for a in result.aux_metric if a.month == sel_month}
    years = result.years

    points: list[dict[str, Any] | None] = []
    for year in years:
        val = aux_by_year.get(year)
        if val is None:
            points.append(None)
        else:
            is_selected = year == sel_year
            points.append(
                {
                    "value": round(val, 2),
                    "symbolSize": 12 if is_selected else 7,
                    "itemStyle": {
                        "color": COLOR_ACCENT if is_selected else "#ffffff",
                        "borderColor": COLOR_INK if is_selected else COLOR_ACCENT,
                        "borderWidth": 2 if is_selected else 1.5,
                    },
                }
            )

    return {
        "animation": False,
        "grid": {"left": 54, "right": 16, "top": 24, "bottom": 28},
        "tooltip": {
            "trigger": "axis",
            ":valueFormatter": "(v) => v == null ? '算出対象外' : Number(v).toFixed(1) + ' kWh/日'",
        },
        "xAxis": {
            "type": "category",
            "data": [f"{y}年" for y in years],
            "axisLabel": {"fontSize": 11},
            "axisTick": {"show": False},
        },
        "yAxis": {
            "type": "value",
            "name": "kWh／日",
            "scale": True,
            "nameTextStyle": {"fontSize": 11, "color": "#64748b"},
            "axisLabel": {"fontSize": 11},
            "splitLine": {"lineStyle": {"color": "#eef2f6"}},
        },
        "series": [
            {
                "name": f"{sel_month}月 上位5日平均",
                "type": "line",
                "data": points,
                "connectNulls": False,
                "lineStyle": {"color": COLOR_ACCENT, "width": 2},
            }
        ],
    }
