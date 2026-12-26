"""エリア E（年別数値・月別前年比テーブル）コンポーネント."""

from __future__ import annotations

from nicegui import ui

from src.application.dto import AnalysisResult
from src.presentation.presenters.formatters import format_kwh, format_ratio_pct


def render_annual_table(result: AnalysisResult) -> None:
    """エリア E（年別合計・前年比および月別前年比テーブル）を描画する.

    Args:
        result: バックエンド集計結果。
    """
    rec_by_ym = {(r.year, r.month): r for r in result.monthly}

    with ui.column().classes("w-full gap-4"):
        # 年別サマリ表
        with ui.column().classes("w-full gap-1"):
            ui.label(
                "年別集計サマリ（12 か月すべて完全月が揃う年のみ年間合計・前年比を算出）"
            ).classes("text-xs font-medium text-slate-600")
            with ui.element("table").classes(
                "w-full text-xs num border-collapse border border-slate-200"
            ):
                with ui.element("thead").classes("bg-slate-50 text-slate-600"):
                    with ui.element("tr"):
                        for heading in ("年", "完全月数", "年間合計（kWh/年）", "年間前年比"):
                            with ui.element("th").classes(
                                "text-right first:text-left p-2 font-medium"
                            ):
                                ui.label(heading)
                with ui.element("tbody"):
                    for ann in result.annual:
                        with ui.element("tr").classes("border-t border-slate-100"):
                            with ui.element("td").classes("p-2 font-medium text-slate-800"):
                                ui.label(f"{ann.year}年")
                            with ui.element("td").classes("p-2 text-right text-slate-600"):
                                ui.label(f"{ann.complete_months} / 12")
                            with ui.element("td").classes(
                                "p-2 text-right font-medium text-slate-800"
                            ):
                                ui.label(format_kwh(ann.annual_kwh))
                            with ui.element("td").classes("p-2 text-right text-slate-700"):
                                ui.label(format_ratio_pct(ann.yoy_ratio))

        # 月別前年比マトリクス
        with ui.column().classes("w-full gap-1"):
            ui.label("月別前年比一覧（前年同月と当月がいずれも完全月の場合のみ算出）").classes(
                "text-xs font-medium text-slate-600"
            )
            with ui.element("table").classes(
                "w-full text-[11px] num border-collapse border border-slate-200 table-fixed"
            ):
                with ui.element("thead").classes("bg-slate-50 text-slate-600"):
                    with ui.element("tr"):
                        with ui.element("th").classes("w-14 text-left p-1.5 font-medium"):
                            ui.label("年＼月")
                        for month in range(1, 13):
                            with ui.element("th").classes("text-right p-1.5 font-medium"):
                                ui.label(f"{month}月")
                with ui.element("tbody"):
                    for year in result.years:
                        with ui.element("tr").classes("border-t border-slate-100"):
                            with ui.element("td").classes("p-1.5 font-medium text-slate-700"):
                                ui.label(f"{year}")
                            for month in range(1, 13):
                                rec = rec_by_ym.get((year, month))
                                text = format_ratio_pct(rec.yoy_ratio) if rec is not None else "—"
                                with ui.element("td").classes("p-1.5 text-right text-slate-700"):
                                    ui.label(text)
