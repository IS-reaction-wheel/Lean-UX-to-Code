"""エリア B（月次比較：基準レンジ図＋年×月ヒートマップ表・注意書き・除外月）."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from nicegui import ui

from src.application.dto import AnalysisResult
from src.presentation.presenters.chart_options import build_chart_a_options
from src.presentation.presenters.formatters import (
    format_kwh,
    format_ratio_pct,
    heatmap_cell_color,
)
from src.presentation.state import DashboardState


def render_monthly_comparison(
    state: DashboardState,
    result: AnalysisResult,
    *,
    on_select_ym: Callable[[int, int], None],
    on_select_focus_year: Callable[[int], None],
    on_clear_selection: Callable[[], None],
) -> None:
    """エリア B（月次比較：常時表示の主役エリア）を描画する.

    Args:
        state: タブ単位の画面状態。
        result: バックエンド集計結果。
        on_select_ym: 年月選択コールバック `(year, month)`。
        on_select_focus_year: 注目年切替コールバック `(year)`。
        on_clear_selection: 選択解除コールバック。
    """
    rec_by_ym = {(r.year, r.month): r for r in result.monthly}
    base_by_month = {b.month: b for b in result.baseline}
    has_any_baseline = any(b.has_baseline for b in result.baseline)

    with ui.card().classes("w-full bg-white border border-slate-200 shadow-none rounded-lg p-4"):
        # ヘッダバー
        with ui.row().classes("w-full items-center justify-between"):
            with ui.row().classes("items-baseline gap-3"):
                ui.label("月次発電量の年別比較").classes("text-sm font-semibold text-slate-800")
                ui.label("セルまたはグラフの点をクリックすると日次詳細を表示します").classes(
                    "text-xs text-slate-500"
                )
            with ui.row().classes("items-center gap-2 text-xs"):
                if state.focus_year is not None:
                    ui.badge(f"注目年: {state.focus_year}年", color="blue-8")
                if state.selected_ym is not None:
                    ui.badge(
                        f"選択中: {state.selected_ym[0]}年{state.selected_ym[1]}月",
                        color="slate-8",
                    )
                    ui.button("選択解除", on_click=on_clear_selection).props(
                        "outline dense size=xs color=grey-8 no-caps"
                    )

        if not has_any_baseline:
            ui.label(
                "※ 同月の完全月が 2 年以上揃っていないため、"
                "基準レンジおよび基準差の配色は算出できません（値のみ表示）。"
            ).classes(
                "text-xs text-amber-800 bg-amber-50 border "
                "border-amber-200 rounded px-3 py-1.5 mt-2"
            )

        # 45:55 の 2 カラム構成（B(a) 基準レンジ図 / B(b) ヒートマップ表）
        with ui.element("div").classes("grid grid-cols-[45fr_55fr] gap-5 w-full mt-3 items-start"):
            # B(a): 基準レンジ図
            with ui.column().classes("w-full gap-1"):
                ui.label("同月の基準レンジと各年の位置").classes(
                    "text-xs font-medium text-slate-600"
                )
                chart_opts = build_chart_a_options(result, state.focus_year, state.selected_ym)

                def _handle_point_click(ev: Any) -> None:
                    data = getattr(ev, "data", None)
                    if isinstance(data, dict) and "y" in data and "m" in data:
                        on_select_ym(int(data["y"]), int(data["m"]))

                ui.echart(chart_opts, on_point_click=_handle_point_click).classes(
                    "w-full h-[310px]"
                )

            # B(b): 年×月ヒートマップ表（ui.element('table') + Tailwind + .on('click')）
            with ui.column().classes("w-full gap-1"):
                with ui.row().classes("w-full items-center justify-between"):
                    ui.label(
                        "年×月ヒートマップ（数値: kWh / 色: 基準中央値との差・±20% 飽和）"
                    ).classes("text-xs font-medium text-slate-600")
                    with ui.row().classes("items-center gap-2 text-[11px] text-slate-500"):
                        ui.element("span").classes("inline-block w-3 h-3 rounded-sm").style(
                            "background: rgba(213, 94, 0, 0.50)"
                        )
                        ui.label("低 −20%")
                        ui.element("span").classes("inline-block w-3 h-3 rounded-sm").style(
                            "background: rgba(0, 114, 178, 0.50)"
                        )
                        ui.label("高 +20%")

                with ui.element("table").classes("w-full border-collapse num table-fixed"):
                    with ui.element("thead"):
                        with ui.element("tr").classes("text-[11px] text-slate-500"):
                            with ui.element("th").classes("w-14 text-left py-1 font-medium"):
                                ui.label("年＼月")
                            for month in range(1, 13):
                                with ui.element("th").classes("text-center py-1 font-medium"):
                                    ui.label(f"{month}月")

                    with ui.element("tbody"):
                        # 基準中央値行
                        with ui.element("tr").classes("bg-slate-50 border-b border-slate-200"):
                            with ui.element("td").classes(
                                "text-[11px] text-slate-500 py-1 font-medium"
                            ):
                                ui.label("基準中央")
                            for month in range(1, 13):
                                base = base_by_month.get(month)
                                med_text = (
                                    format_kwh(base.med_kwh) if base and base.has_baseline else "—"
                                )
                                with ui.element("td").classes(
                                    "text-center text-[11px] text-slate-500 py-1"
                                ):
                                    ui.label(med_text)

                        # 各年行（昇順で時系列確認）
                        for year in result.years:
                            is_focus = year == state.focus_year
                            with ui.element("tr"):
                                yr_cls = "text-xs py-1 pr-1 hm-yr " + (
                                    "font-bold text-blue-800"
                                    if is_focus
                                    else "font-medium text-slate-700"
                                )
                                yr_td = ui.element("td").classes(yr_cls)
                                yr_td.on("click", lambda _, y=year: on_select_focus_year(y))
                                with yr_td:
                                    ui.label(f"{year}")

                                for month in range(1, 13):
                                    rec = rec_by_ym.get((year, month))
                                    if rec is None:
                                        with ui.element("td").classes(
                                            "hm-cell bg-slate-50 text-slate-300"
                                        ):
                                            ui.label("—")
                                        continue

                                    is_sel = state.selected_ym == (year, month)
                                    if not rec.complete:
                                        cell = ui.element("td").classes(
                                            "hm-cell hatch text-slate-500"
                                            + (" hm-sel" if is_sel else "")
                                        )
                                        cell.on(
                                            "click", lambda _, y=year, m=month: on_select_ym(y, m)
                                        )
                                        with cell:
                                            ui.label(format_kwh(rec.kwh))
                                            ui.tooltip(
                                                f"{year}年{month}月："
                                                f"{format_kwh(rec.kwh, decimals=1)} kWh"
                                                "（不完全月・年比較対象外）"
                                            )
                                    else:
                                        bg = heatmap_cell_color(rec.diff_ratio)
                                        cell = (
                                            ui.element("td")
                                            .classes(
                                                "hm-cell text-slate-900"
                                                + (" hm-sel" if is_sel else "")
                                            )
                                            .style(f"background: {bg}")
                                        )
                                        cell.on(
                                            "click", lambda _, y=year, m=month: on_select_ym(y, m)
                                        )
                                        with cell:
                                            ui.label(format_kwh(rec.kwh))
                                            ui.tooltip(
                                                f"{year}年{month}月："
                                                f"{format_kwh(rec.kwh, decimals=1)} kWh / "
                                                f"基準中央値比 {format_ratio_pct(rec.diff_ratio)}"
                                            )

        # 天候注意書き（CR-12：B 下端に常時表示）
        ui.label(
            "※ 天候の影響で年ごとの発電量は変動します。"
            "1 年の増減ではなく、複数年にわたる継続的な低下傾向に注目してください。"
        ).classes("text-xs text-slate-500 mt-3 pt-2 border-t border-slate-100")

        # 除外月注記（CR-7：存在する場合のみ折りたたみ表示）
        if result.excluded_months:
            with ui.expansion(
                f"年比較から除外した月（{len(result.excluded_months)} 件）",
                icon="info_outline",
            ).classes("w-full mt-2 bg-slate-50 rounded border border-slate-200 text-xs"):
                with ui.column().classes("gap-1 py-1 px-2 text-xs text-slate-600 num"):
                    for ex in result.excluded_months:
                        ui.label(
                            f"・{ex.year}年{ex.month}月：{format_kwh(ex.kwh, decimals=1)} kWh"
                            f"（{ex.exclude_reason}）"
                        )
