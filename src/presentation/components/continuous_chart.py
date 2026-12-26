"""エリア C（全期間の連続時系列・直近 12 か月合計）コンポーネント."""

from __future__ import annotations

from collections.abc import Callable

from nicegui import ui

from src.application.dto import AnalysisResult
from src.presentation.presenters.chart_options import build_chart_c_options
from src.presentation.state import DashboardState


def render_continuous_chart(
    state: DashboardState,
    result: AnalysisResult,
    *,
    on_toggle_monthly: Callable[[bool], None],
    on_toggle_rolling: Callable[[bool], None],
) -> None:
    """エリア C（全期間連続時系列＋直近 12 か月合計の二軸グラフ）を描画する.

    Args:
        state: タブ単位の画面状態。
        result: バックエンド集計結果。
        on_toggle_monthly: 月次系列の表示切替コールバック。
        on_toggle_rolling: 直近 12 か月合計の表示切替コールバック。
    """
    has_rolling = any(pt.rolling_12m_kwh is not None for pt in result.continuous)
    has_missing_rolling = any(pt.rolling_12m_kwh is None for pt in result.continuous)

    with ui.column().classes("w-full gap-2"):
        with ui.row().classes("w-full items-center justify-between"):
            ui.label("全期間の月次推移と直近 12 か月合計（季節変動を除いた長期傾向）").classes(
                "text-xs font-medium text-slate-600"
            )
            with ui.row().classes("items-center gap-3 text-xs"):
                ui.checkbox(
                    "月次発電量",
                    value=state.show_monthly_series,
                    on_change=lambda e: on_toggle_monthly(bool(e.value)),
                ).props("dense")
                ui.checkbox(
                    "直近 12 か月合計",
                    value=state.show_rolling_12m,
                    on_change=lambda e: on_toggle_rolling(bool(e.value)),
                ).props("dense")

        opts = build_chart_c_options(
            result,
            state.selected_ym,
            show_monthly=state.show_monthly_series,
            show_rolling_12m=state.show_rolling_12m,
        )
        ui.echart(opts).classes("w-full h-[300px]")

        if not has_rolling:
            ui.label(
                "※ 連続する完全な 12 か月が揃っていないため、直近 12 か月合計は描画されていません。"
            ).classes("text-xs text-slate-500")
        elif has_missing_rolling:
            ui.label(
                "※ 直近 12 か月合計は連続する完全な 12 か月が揃う期間のみ描画しています"
                "（不足期間は空白）。白抜き丸は不完全月を示します。"
            ).classes("text-xs text-slate-500")
