"""エリア D（日次ドリルダウン・補助指標推移）コンポーネント."""

from __future__ import annotations

from collections.abc import Callable

from nicegui import ui

from src.application.dto import AnalysisResult
from src.presentation.presenters.chart_options import (
    build_chart_d_aux_options,
    build_chart_d_daily_options,
)
from src.presentation.presenters.formatters import format_kwh
from src.presentation.state import DashboardState


def render_daily_drilldown(
    state: DashboardState,
    result: AnalysisResult,
    *,
    on_clear_selection: Callable[[], None],
) -> None:
    """エリア D（選択月の日次推移＋補助指標の年別推移）を描画する.

    Args:
        state: タブ単位の画面状態。
        result: バックエンド集計結果。
        on_clear_selection: 選択解除（C タブへ戻る）コールバック。
    """
    if state.selected_ym is None:
        ui.label(
            "月次比較（上段）のセルまたはグラフの点をクリックして年月を選択してください。"
        ).classes("text-xs text-slate-500 py-8 text-center w-full")
        return

    sel_year, sel_month = state.selected_ym
    ym_key = f"{sel_year}-{sel_month:02d}"
    detail = result.daily.get(ym_key)

    with ui.column().classes("w-full gap-3"):
        with ui.row().classes("w-full items-center justify-between"):
            ui.label(f"{sel_year}年{sel_month}月の日次詳細と補助指標推移").classes(
                "text-sm font-semibold text-slate-800"
            )
            ui.button("選択解除して全期間推移へ戻る", on_click=on_clear_selection).props(
                "outline dense size=xs color=blue-8 no-caps"
            )

        if detail is None:
            ui.label(f"{sel_year}年{sel_month}月の日次データが存在しません。").classes(
                "text-xs text-slate-500"
            )
            return

        with ui.element("div").classes("grid grid-cols-2 gap-5 w-full"):
            # D 左：日別棒グラフ
            with ui.column().classes("w-full gap-1"):
                ui.label(
                    f"{sel_year}年{sel_month}月の日別発電量（上位 {detail.top_n} 日を強調）"
                ).classes("text-xs font-medium text-slate-600")
                ui.echart(build_chart_d_daily_options(detail)).classes("w-full h-[260px]")
                if detail.missing_days:
                    days_str = "・".join(f"{d}日" for d in detail.missing_days)
                    ui.label(
                        f"※ 期間内の欠損・不完全日（24 時間未満）：{days_str}"
                        "（誤認防止のため棒を描画せず補助指標からも除外）"
                    ).classes("text-xs text-amber-800")

            # D 右：補助指標の年別推移
            with ui.column().classes("w-full gap-1"):
                aux_for_month = [
                    a for a in result.aux_metric if a.month == sel_month and a.top_n_avg is not None
                ]
                sel_aux = next(
                    (a for a in result.aux_metric if a.year == sel_year and a.month == sel_month),
                    None,
                )
                aux_val_text = (
                    f"{format_kwh(sel_aux.top_n_avg, decimals=1)} kWh/日"
                    if sel_aux is not None and sel_aux.top_n_avg is not None
                    else "算出対象外（不完全月または有効日数不足）"
                )
                ui.label(
                    f"{sel_month}月の補助指標：月内上位 {detail.top_n} 日平均の年別推移"
                    f"（{sel_year}年: {aux_val_text}）"
                ).classes("text-xs font-medium text-slate-600")

                if aux_for_month:
                    ui.echart(build_chart_d_aux_options(result, state.selected_ym)).classes(
                        "w-full h-[260px]"
                    )
                else:
                    ui.label("この月の補助指標を算出できる完全月がありません。").classes(
                        "text-xs text-slate-500 py-10 text-center w-full"
                    )

                ui.label(
                    "※ 補助指標は天候ノイズを緩和しますが、劣化と完全には区別できません。"
                ).classes("text-xs text-slate-500")
