"""エリア A（データ読み込み・使い方案内・常時警告・エラー表示）コンポーネント."""

from __future__ import annotations

from collections.abc import Callable

from nicegui import ui

from src.presentation.state import DashboardState


def bind_drop_zone_js(drop_zone_id: str, upload_element_id: int) -> None:
    """Tailwind 製 D&D 枠へネイティブ drag/drop ハンドラを紐付け `ui.upload` へ合流させる.

    Args:
        drop_zone_id: D&D 枠の DOM ID。
        upload_element_id: 非表示 `ui.upload` の NiceGUI 要素 ID。
    """
    ui.run_javascript(
        f"""
        const dz = document.getElementById('{drop_zone_id}');
        if (!dz || dz.dataset.bound === '1') return;
        dz.dataset.bound = '1';
        dz.addEventListener('dragover', (ev) => {{
            ev.preventDefault();
            dz.classList.add('bg-blue-50', 'border-blue-400');
        }});
        dz.addEventListener('dragleave', () => {{
            dz.classList.remove('bg-blue-50', 'border-blue-400');
        }});
        dz.addEventListener('drop', (ev) => {{
            ev.preventDefault();
            dz.classList.remove('bg-blue-50', 'border-blue-400');
            const files = Array.from((ev.dataTransfer && ev.dataTransfer.files) || []);
            if (!files.length) return;
            const uploader = getElement({upload_element_id});
            if (uploader && uploader.$refs && uploader.$refs.qRef) {{
                uploader.$refs.qRef.addFiles(files);
            }}
        }});
        """
    )


def open_hidden_picker(input_id: str, upload_element_id: int, is_loading: bool) -> None:
    """非表示の `<input type="file">` を起動し、選択結果を `ui.upload` へ合流させる.

    Args:
        input_id: 対象 `<input>` の DOM ID。
        upload_element_id: 非表示 `ui.upload` の NiceGUI 要素 ID。
        is_loading: 処理中フラグ（True の場合は無視）。
    """
    if is_loading:
        return
    ui.run_javascript(
        f"""
        const input = document.getElementById('{input_id}');
        if (!input) return;
        input.value = '';
        input.onchange = (ev) => {{
            const files = Array.from(ev.target.files || []);
            if (!files.length) return;
            const uploader = getElement({upload_element_id});
            if (uploader && uploader.$refs && uploader.$refs.qRef) {{
                uploader.$refs.qRef.addFiles(files);
            }}
        }};
        input.click();
        """
    )


def render_upload_area(
    state: DashboardState,
    *,
    upload_element_id: int,
    file_input_id: str,
    folder_input_id: str,
    on_dismiss_error: Callable[[], None],
) -> None:
    """エリア A（Empty 大型 D&D 枠／Ready 1 行コンパクトバー・警告・エラー）を描画する.

    Args:
        state: タブ単位の画面状態。
        upload_element_id: 非表示 `ui.upload` の要素 ID。
        file_input_id: ファイル選択 `<input>` の DOM ID。
        folder_input_id: フォルダ選択 `<input>` の DOM ID。
        on_dismiss_error: エラー通知を閉じるコールバック。
    """
    is_ready = state.result is not None and state.result.meta is not None
    dz_id = f"drop-zone-{state.session_id}-{'compact' if is_ready else 'full'}"
    disabled_cls = " opacity-50 pointer-events-none" if state.is_loading else ""

    if is_ready and state.result is not None and state.result.meta is not None:
        meta = state.result.meta
        with ui.row().classes(
            "w-full items-center gap-4 py-2 px-4 bg-white border border-slate-200 rounded-lg"
            + disabled_cls
        ):
            with ui.row().classes("items-center gap-3 text-xs text-slate-700 num"):
                ui.label(f"対象期間: {meta.period_label}").classes("font-medium")
                ui.label(
                    f"読込: {meta.valid_file_count} / {meta.file_count} ファイル"
                    f"（{meta.record_count:,} 時間）"
                ).classes("text-slate-500")

            dz = (
                ui.element("div")
                .props(f'id="{dz_id}"')
                .classes(
                    "flex-1 border-2 border-dashed border-slate-300 rounded bg-slate-50 "
                    "hover:bg-blue-50 hover:border-blue-400 transition cursor-pointer "
                    "py-1.5 px-3 flex items-center justify-center gap-3 text-xs"
                )
            )
            with dz:
                ui.label("CSV を D&D して再読み込み").classes("font-medium text-slate-600")
                ui.button(
                    "ファイル選択",
                    on_click=lambda: open_hidden_picker(
                        file_input_id, upload_element_id, state.is_loading
                    ),
                ).props("flat dense size=xs color=blue-8 no-caps")
                ui.button(
                    "フォルダ選択",
                    on_click=lambda: open_hidden_picker(
                        folder_input_id, upload_element_id, state.is_loading
                    ),
                ).props("flat dense size=xs color=blue-8 no-caps")

            if state.is_loading:
                with ui.row().classes("items-center gap-1.5 text-xs text-blue-800"):
                    ui.spinner(size="xs", color="blue-8")
                    ui.label("集計中...")
    else:
        with ui.card().classes(
            "w-full bg-white border border-slate-200 shadow-none rounded-lg p-6"
        ):
            dz = (
                ui.element("div")
                .props(f'id="{dz_id}"')
                .classes(
                    "w-full border-2 border-dashed border-slate-300 rounded-lg bg-slate-50 "
                    "hover:bg-blue-50 hover:border-blue-400 transition cursor-pointer "
                    "py-10 px-6 text-center" + disabled_cls
                )
            )
            with dz:
                ui.label(
                    "太陽光発電量の CSV（dataOutput_YYYY.csv）を全年分まとめて読み込む"
                ).classes("text-base font-semibold text-slate-800")
                ui.label(
                    "ここに複数年の CSV ファイルをドラッグ＆ドロップ、"
                    "またはボタンから選択してください"
                ).classes("text-xs text-slate-500 mt-1")
                with ui.row().classes("justify-center items-center gap-3 mt-4"):
                    ui.button(
                        "ファイルを選択（複数可）",
                        icon="upload_file",
                        on_click=lambda: open_hidden_picker(
                            file_input_id, upload_element_id, state.is_loading
                        ),
                    ).props("outline dense color=blue-8 no-caps")
                    ui.button(
                        "フォルダを選択",
                        icon="folder_open",
                        on_click=lambda: open_hidden_picker(
                            folder_input_id, upload_element_id, state.is_loading
                        ),
                    ).props("unelevated dense color=blue-8 no-caps")

                if state.is_loading:
                    with ui.row().classes(
                        "justify-center items-center gap-2 mt-4 text-sm text-blue-800"
                    ):
                        ui.spinner(size="sm", color="blue-8")
                        ui.label("CSV を検証・集計しています...")

            # 使い方案内（CR-10：フォルダ選択確認ダイアログの補足を含む）
            with ui.column().classes(
                "w-full mt-5 pt-4 border-t border-slate-100 gap-1 text-xs text-slate-600"
            ):
                ui.label("使い方の案内").classes("font-semibold text-slate-700")
                ui.label(
                    "1. スマホアプリから年ごとの 1 時間値 CSV（dataOutput_YYYY.csv）を出力し、"
                    "PC のフォルダに保存します。"
                )
                ui.label(
                    "2. 上の枠へ複数ファイルを D&D するか、「フォルダを選択」で保存先フォルダを"
                    "指定します（永続保存しないため、毎回全年分を渡してください）。"
                )
                ui.label(
                    "※ フォルダ選択時にブラウザの確認ダイアログ（「アップロードしますか？」）が"
                    "表示されますが、データは PC 内で処理され外部送信されません。"
                    "そのまま「アップロード」を押してください。"
                ).classes("text-slate-500 mt-1")
                ui.label(
                    "※ 1 ファイルあたりのサイズ上限は 10 MB、文字コードは UTF-8（BOM 付き可）です。"
                ).classes("text-slate-500")

    ui.timer(0.1, lambda: bind_drop_zone_js(dz_id, upload_element_id), once=True)

    # 全件失敗・サイズ超過時のエラー通知（閉じられる）
    if state.last_error:
        with ui.row().classes(
            "w-full items-start justify-between bg-red-50 border border-red-200 "
            "rounded-lg px-4 py-3 text-xs text-red-900"
        ):
            with ui.column().classes("gap-1"):
                ui.label("読み込みエラー（既存の表示は維持しています）").classes("font-semibold")
                ui.label(state.last_error)
            ui.button("閉じる", on_click=on_dismiss_error).props(
                "flat dense size=xs color=red-9 no-caps"
            )

    # 一部ファイル除外時の常時警告（閉じられない：CR-11 / IA §5 判断ポイント4）
    if state.result is not None and state.result.status == "partial":
        excluded_files = [f for f in state.result.files if f.status == "excluded"]
        with ui.column().classes(
            "w-full bg-amber-50 border border-amber-300 rounded-lg "
            "px-4 py-3 text-xs text-amber-950 gap-1.5"
        ):
            ui.label(
                f"警告：{len(excluded_files)} 件の異常ファイルを除外して表示しています"
                "（結果に欠けがあります）"
            ).classes("font-semibold")
            for item in excluded_files:
                cause = item.cause or "形式不正"
                fix = item.fix or "CSV を確認してください"
                ui.label(f"・{item.name}：{cause}（対処：{fix}）")
