"""メインダッシュボードページ（@ui.page('/') 登録・イベント結線・非同期制御）."""

from __future__ import annotations

from nicegui import Client, events, run, ui

from src.application.dto import RawFileInput
from src.application.use_cases.analyze_solar_data import AnalyzeSolarDataUseCase
from src.presentation.components.annual_table import render_annual_table
from src.presentation.components.continuous_chart import render_continuous_chart
from src.presentation.components.daily_drilldown import render_daily_drilldown
from src.presentation.components.monthly_comparison import render_monthly_comparison
from src.presentation.components.styles import (
    MAX_UPLOAD_FILE_SIZE_BYTES,
    inject_custom_styles,
)
from src.presentation.components.upload_area import render_upload_area
from src.presentation.state import DashboardState, TabKey


def register_dashboard_page(use_case: AnalyzeSolarDataUseCase) -> None:
    """ユースケースを注入して NiceGUI のメインページ（`/`）を登録する.

    Args:
        use_case: 太陽光発電データ解析ユースケース。
    """

    @ui.page("/")
    def dashboard_page(client: Client) -> None:
        """太陽光発電量チェッカーのメイン画面（タブ単位のローカル状態で独立動作）.

        Args:
            client: NiceGUI が自動注入するブラウザタブ接続クライアント。
        """
        inject_custom_styles()
        state = DashboardState()

        # ヘッダ
        with ui.header().classes(
            "bg-white text-slate-800 border-b border-slate-200 shadow-none px-6 py-2.5"
        ):
            with ui.row().classes("w-full max-w-[1280px] mx-auto items-center justify-between"):
                with ui.row().classes("items-baseline gap-3"):
                    ui.label("太陽光発電量チェッカー").classes(
                        "text-base font-semibold text-slate-900"
                    )
                    ui.label("複数年 CSV からの経年変化・健全性確認").classes(
                        "text-xs text-slate-500"
                    )
                ui.label("ローカル処理完結・データ外部送信なし").classes(
                    "text-[11px] text-slate-400"
                )

        # メインコンテナ（標準幅 1280px / 最小幅 1024px）
        with ui.column().classes("w-full min-w-[1024px] max-w-[1280px] mx-auto px-6 py-4 gap-4"):
            upload_widget: ui.upload

            async def handle_multi_upload(e: events.MultiUploadEventArguments) -> None:
                """複数ファイルの一括アップロードを受信し、`run.io_bound` で非同期解析する.

                Note:
                    `on_begin_upload` が先に `state.is_loading = True` を立てるため、
                    ここでは `is_loading` による早期 return を行わない。
                """
                state.is_loading = True
                try:
                    raw_files: list[RawFileInput] = []
                    for uploaded in e.files:
                        content = await uploaded.read()
                        raw_files.append(RawFileInput(name=uploaded.name, content=content))

                    outcome = await run.io_bound(use_case.execute, raw_files)

                    if outcome.status == "error":
                        # 全件失敗時は既存の表示結果（state.result）を破棄せず維持する
                        state.last_error = outcome.error_summary or "CSV の読み込みに失敗しました。"
                        if not client.is_deleted:
                            with client:
                                ui.notify(state.last_error, type="negative")
                    else:
                        state.result = outcome
                        state.last_error = None
                        state.selected_ym = None
                        state.active_tab = "c"
                        state.focus_year = outcome.years[-1] if outcome.years else None
                        if not client.is_deleted:
                            with client:
                                if outcome.status == "partial":
                                    ui.notify(
                                        "一部ファイルを除外して集計しました（警告を確認してください）",
                                        type="warning",
                                    )
                                else:
                                    ui.notify("CSV の読み込みと集計が完了しました", type="positive")
                finally:
                    state.is_loading = False
                    if not client.is_deleted:
                        with client:
                            upload_widget.reset()
                            upload_section.refresh()
                            body_section.refresh()

            def handle_begin_upload(_: events.UiEventArguments) -> None:
                """アップロード開始時に Loading 表示を有効化する."""
                state.is_loading = True
                upload_section.refresh()

            def handle_rejected(_: events.UiEventArguments) -> None:
                """サイズ上限（10 MB）超過等で拒否された際に Loading を解除して通知する."""
                state.is_loading = False
                state.last_error = (
                    "ファイルサイズ上限（10 MB）を超過したファイルが含まれていたため"
                    "拒否されました。1 年単位で出力された発電量 CSV を指定してください。"
                )
                if not client.is_deleted:
                    with client:
                        upload_widget.reset()
                        upload_section.refresh()
                        ui.notify(
                            "ファイルサイズ上限（10 MB）超過のため拒否されました", type="warning"
                        )

            upload_widget = ui.upload(
                multiple=True,
                auto_upload=True,
                max_file_size=MAX_UPLOAD_FILE_SIZE_BYTES,
                on_begin_upload=handle_begin_upload,
                on_multi_upload=handle_multi_upload,
                on_rejected=handle_rejected,
            ).classes("hidden")

            file_input_id = f"file-picker-{state.session_id}"
            folder_input_id = f"folder-picker-{state.session_id}"
            ui.html(
                f'<input id="{file_input_id}" type="file" multiple accept=".csv"'
                ' style="display:none" />'
                f'<input id="{folder_input_id}" type="file" webkitdirectory directory multiple'
                ' style="display:none" />',
                sanitize=False,
            )

            def dismiss_error() -> None:
                state.last_error = None
                upload_section.refresh()

            def select_ym(year: int, month: int) -> None:
                if state.selected_ym == (year, month):
                    clear_selection()
                    return
                state.selected_ym = (year, month)
                state.focus_year = year
                state.active_tab = "d"
                monthly_section.refresh()
                detail_section.refresh()

            def select_focus_year(year: int) -> None:
                state.focus_year = year
                monthly_section.refresh()

            def clear_selection() -> None:
                state.selected_ym = None
                state.active_tab = "c"
                monthly_section.refresh()
                detail_section.refresh()

            def switch_tab(tab_key: TabKey) -> None:
                state.active_tab = tab_key
                detail_section.refresh()

            def toggle_monthly_series(value: bool) -> None:
                state.show_monthly_series = value
                detail_section.refresh()

            def toggle_rolling_12m(value: bool) -> None:
                state.show_rolling_12m = value
                detail_section.refresh()

            @ui.refreshable
            def upload_section() -> None:
                render_upload_area(
                    state,
                    upload_element_id=upload_widget.id,
                    file_input_id=file_input_id,
                    folder_input_id=folder_input_id,
                    on_dismiss_error=dismiss_error,
                )

            @ui.refreshable
            def monthly_section() -> None:
                if state.result is None:
                    return
                render_monthly_comparison(
                    state,
                    state.result,
                    on_select_ym=select_ym,
                    on_select_focus_year=select_focus_year,
                    on_clear_selection=clear_selection,
                )

            @ui.refreshable
            def detail_section() -> None:
                if state.result is None:
                    return
                with ui.card().classes(
                    "w-full bg-white border border-slate-200 shadow-none rounded-lg p-4"
                ):
                    with ui.row().classes(
                        "w-full items-center gap-2 pb-3 mb-3 border-b border-slate-200"
                    ):
                        tab_defs: list[tuple[TabKey, str]] = [
                            ("c", "全期間の連続時系列"),
                            ("d", "日次詳細・補助指標"),
                            ("e", "年別数値・前年比"),
                        ]
                        for key, label in tab_defs:
                            is_active = state.active_tab == key
                            btn_props = (
                                "unelevated dense size=sm color=blue-8 no-caps"
                                if is_active
                                else "outline dense size=sm color=grey-7 no-caps"
                            )
                            ui.button(
                                label,
                                on_click=lambda _, k=key: switch_tab(k),
                            ).props(btn_props)

                    if state.active_tab == "c":
                        render_continuous_chart(
                            state,
                            state.result,
                            on_toggle_monthly=toggle_monthly_series,
                            on_toggle_rolling=toggle_rolling_12m,
                        )
                    elif state.active_tab == "d":
                        render_daily_drilldown(
                            state,
                            state.result,
                            on_clear_selection=clear_selection,
                        )
                    else:
                        render_annual_table(state.result)

            @ui.refreshable
            def body_section() -> None:
                if state.result is None:
                    return
                monthly_section()
                detail_section()

            upload_section()
            body_section()
