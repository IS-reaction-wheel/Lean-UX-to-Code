"""NiceGUI フロントエンド技術検証スパイク.

UX 5段階モデル（情報設計・デザインモック）およびバックエンド検証レポートで確定した
データ契約をもとに、本実装（`src/`）前にフロントエンド技術（NiceGUI 4.2+）の
以下 5 観点を 1 ページで検証するための最小構成スクリプト。

1. ファイル I/O とブラウザ制約（複数 D&D・フォルダ選択・UTF-8 BOM `utf-8-sig`）
2. デザインモックの可視化移植（`ui.echart` と JS 関数 `:formatter` / `:min` / `scale: true`）
3. 双方向イベント連動（ECharts クリック・ヒートマップセルクリック ⇔ Python ⇔ 画面更新）
4. 非同期処理と UI フリーズ防止（`run.io_bound` と Loading 表示）
5. 画面スコープ・状態管理と部分再描画（`@ui.page('/')` ローカル状態・`@ui.refreshable`）

起動方法:
    uv run python notebook/nicegui_spike.py

停止方法:
    ターミナルで Ctrl+C を押下
"""

from __future__ import annotations

import csv
import io
import math
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from nicegui import Client, events, run, ui

# =============================================================================
# 1. データ契約モデル（notebook/backend-validation-report.md §4.2 に準拠）
# =============================================================================

REQUIRED_COLUMNS: tuple[str, str] = ("データ日時", "発電量(kwh)")
MAX_UPLOAD_FILE_SIZE_BYTES: int = 10 * 1024 * 1024  # 10 MB（実 CSV 約 300 KB に対し十分余裕）
HEATMAP_SATURATION_RATIO: float = 0.20
COLOR_ACCENT: str = "#1d4ed8"
COLOR_INK: str = "#0f172a"
COLOR_GRAY: str = "#94a3b8"
COLOR_BAND: str = "#e2e8f0"
COLOR_MEDIAN: str = "#64748b"
COLOR_LOW_RGB: tuple[int, int, int] = (213, 94, 0)
COLOR_HIGH_RGB: tuple[int, int, int] = (0, 114, 178)


@dataclass(frozen=True)
class FilePreviewResult:
    """アップロードされた CSV ファイルの検証プレビュー結果.

    Attributes:
        name: ファイル名（フォルダ選択時は相対パスまたはベース名）。
        size_bytes: ファイルサイズ（バイト）。
        has_utf8_bom: 先頭に UTF-8 BOM（`\\xef\\xbb\\xbf`）が付与されているか。
        status: 検証ステータス（`"ok"` または `"excluded"`）。
        row_count: 読み取れたデータ行数（ヘッダ除く）。
        first_timestamp: 先頭行の日時文字列（取得できない場合は `None`）。
        message: 検証結果の要約またはエラー原因。
    """

    name: str
    size_bytes: int
    has_utf8_bom: bool
    status: str
    row_count: int
    first_timestamp: str | None
    message: str


@dataclass(frozen=True)
class MonthlyRecord:
    """月次集計レコード（データ契約の抜粋）.

    Attributes:
        year: 西暦年。
        month: 月（1〜12）。
        kwh: 月間発電量合計（kWh）。
        complete: 完全月フラグ。
        diff_ratio: 同月の基準中央値との差（比率）。不完全月または基準不成立時は `None`。
    """

    year: int
    month: int
    kwh: float
    complete: bool
    diff_ratio: float | None


@dataclass(frozen=True)
class MonthlyBaseline:
    """月別基準レンジ（1〜12 月）.

    Attributes:
        month: 月（1〜12）。
        min_kwh: 最小値（kWh）。
        med_kwh: 中央値（kWh）。
        max_kwh: 最大値（kWh）。
        n_years: 基準算出に用いた完全月の年数。
        has_baseline: 基準が成立しているか（`n_years >= 2`）。
    """

    month: int
    min_kwh: float | None
    med_kwh: float | None
    max_kwh: float | None
    n_years: int
    has_baseline: bool


@dataclass(frozen=True)
class ContinuousPoint:
    """全期間の連続時系列ポイント.

    Attributes:
        ym: 年月キー（`YYYY-MM`）。
        kwh: 月間発電量（kWh）。欠損月は `None`。
        complete: 完全月フラグ。
        rolling_12m_kwh: 直近 12 か月合計（kWh/年）。連続 12 完全月未満は `None`。
    """

    ym: str
    kwh: float | None
    complete: bool
    rolling_12m_kwh: float | None


@dataclass(frozen=True)
class DailyMonthDetail:
    """選択月の日次推移データ.

    Attributes:
        values: 暦日数分の発電量リスト（欠損・不完全・期間外は `None`）。
        missing_days: 期間内の欠損・不完全日の日付番号リスト。
        top_n: 強調対象の上位日数（デフォルト 5）。
    """

    values: list[float | None]
    missing_days: list[int]
    top_n: int = 5


@dataclass(frozen=True)
class SpikeDataset:
    """UI 層へ渡す集計済みデータセット（バックエンド出力契約の最小構成）.

    Attributes:
        period_label: 対象期間ラベル。
        years: 対象年リスト（昇順）。
        monthly: 月次集計レコード一覧。
        baseline: 月別基準レンジ一覧（1〜12 月）。
        continuous: 全期間の連続時系列リスト。
        daily: `YYYY-MM` をキーとする日次推移辞書。
    """

    period_label: str
    years: list[int]
    monthly: list[MonthlyRecord]
    baseline: list[MonthlyBaseline]
    continuous: list[ContinuousPoint]
    daily: dict[str, DailyMonthDetail]


# =============================================================================
# 2. バックエンド境界スタブ（UI 層からは呼び出して結果を描画するだけ）
#    ※ 本番（src/）ではここを Application / Domain 層のユースケースへ差し替える
# =============================================================================


def stub_validate_csv_bytes(filename: str, raw_bytes: bytes) -> FilePreviewResult:
    """アップロードされた 1 ファイル分のバイト列を簡易検証するスタブ関数.

    UTF-8 BOM の有無を確認し、`utf-8-sig` でデコードしたうえで必須列の存在を
    チェックする。本番の完全な日時・数値バリデーションや pandas 結合は `src/` 側の責務。

    Args:
        filename: アップロードされたファイル名。
        raw_bytes: ブラウザから受信した生バイト列。

    Returns:
        ファイル単位の検証プレビュー結果。
    """
    has_bom = raw_bytes.startswith(b"\xef\xbb\xbf")
    if not filename.lower().endswith(".csv"):
        return FilePreviewResult(
            name=filename,
            size_bytes=len(raw_bytes),
            has_utf8_bom=has_bom,
            status="excluded",
            row_count=0,
            first_timestamp=None,
            message="CSV 以外のファイルのため除外（.csv を指定してください）",
        )

    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        return FilePreviewResult(
            name=filename,
            size_bytes=len(raw_bytes),
            has_utf8_bom=has_bom,
            status="excluded",
            row_count=0,
            first_timestamp=None,
            message="文字コード不正（UTF-8 / UTF-8 BOM 付きで出力された CSV を使用してください）",
        )

    reader = csv.reader(io.StringIO(text))
    header = next(reader, None)
    if not header:
        return FilePreviewResult(
            name=filename,
            size_bytes=len(raw_bytes),
            has_utf8_bom=has_bom,
            status="excluded",
            row_count=0,
            first_timestamp=None,
            message="空ファイルのため除外",
        )

    cleaned_header = [col.strip() for col in header]
    missing_cols = [col for col in REQUIRED_COLUMNS if col not in cleaned_header]
    if missing_cols:
        return FilePreviewResult(
            name=filename,
            size_bytes=len(raw_bytes),
            has_utf8_bom=has_bom,
            status="excluded",
            row_count=0,
            first_timestamp=None,
            message=f"列不足（見つからない列: {', '.join(missing_cols)}）",
        )

    dt_idx = cleaned_header.index(REQUIRED_COLUMNS[0])
    row_count = 0
    first_ts: str | None = None
    for row in reader:
        if not row:
            continue
        row_count += 1
        if first_ts is None and len(row) > dt_idx:
            first_ts = row[dt_idx].strip()

    return FilePreviewResult(
        name=filename,
        size_bytes=len(raw_bytes),
        has_utf8_bom=has_bom,
        status="ok",
        row_count=row_count,
        first_timestamp=first_ts,
        message="正常（utf-8-sig デコード・必須列確認 OK）",
    )


def stub_build_spike_dataset() -> SpikeDataset:
    """可視化・連動検証用の最小ダミーデータセットを生成するスタブ関数.

    デザインモックと同じデータ契約（4 年分・一部途中月・2025年8月の低下異常・
    2024年7月の日次欠損）を純粋な Python だけで返す。

    Returns:
        UI 描画用の集計済みダミーデータセット。
    """
    seasonal_base: dict[int, float] = {
        1: 340.0,
        2: 415.0,
        3: 510.0,
        4: 580.0,
        5: 600.0,
        6: 525.0,
        7: 550.0,
        8: 575.0,
        9: 465.0,
        10: 360.0,
        11: 305.0,
        12: 285.0,
    }
    year_offsets: dict[int, float] = {
        2022: 1.02,
        2023: 1.00,
        2024: 0.98,
        2025: 0.97,
        2026: 0.99,
    }
    years = [2022, 2023, 2024, 2025, 2026]

    raw_monthly: list[tuple[int, int, float, bool]] = []
    for year in years:
        for month in range(1, 13):
            if year == 2022 and month < 10:
                continue
            complete = not ((year == 2022 and month == 10) or (year == 2026 and month == 12))
            wave = 1.0 + 0.06 * math.sin(year * 1.7 + month * 0.9)
            kwh = round(seasonal_base[month] * year_offsets[year] * wave, 1)
            if year == 2022 and month == 10:
                kwh = 295.4
            elif year == 2026 and month == 12:
                kwh = 212.8
            elif year == 2025 and month == 8:
                # 仕込み異常：基準中央値より約 -22% 低下（ヒートマップ飽和の確認用）
                kwh = 438.0
            raw_monthly.append((year, month, kwh, complete))

    # 月別基準レンジ（全年の完全月）
    baseline_map: dict[int, MonthlyBaseline] = {}
    for month in range(1, 13):
        vals = sorted(kwh for _, m, kwh, comp in raw_monthly if m == month and comp)
        if len(vals) >= 2:
            mid = len(vals) // 2
            med = vals[mid] if len(vals) % 2 == 1 else (vals[mid - 1] + vals[mid]) / 2.0
            baseline_map[month] = MonthlyBaseline(
                month=month,
                min_kwh=vals[0],
                med_kwh=round(med, 1),
                max_kwh=vals[-1],
                n_years=len(vals),
                has_baseline=True,
            )
        else:
            baseline_map[month] = MonthlyBaseline(
                month=month,
                min_kwh=None,
                med_kwh=None,
                max_kwh=None,
                n_years=len(vals),
                has_baseline=False,
            )

    monthly_records: list[MonthlyRecord] = []
    monthly_lookup: dict[tuple[int, int], MonthlyRecord] = {}
    for year, month, kwh, complete in raw_monthly:
        base = baseline_map[month]
        diff_ratio: float | None = None
        if complete and base.has_baseline and base.med_kwh and base.med_kwh > 0:
            diff_ratio = (kwh - base.med_kwh) / base.med_kwh
        rec = MonthlyRecord(
            year=year,
            month=month,
            kwh=kwh,
            complete=complete,
            diff_ratio=diff_ratio,
        )
        monthly_records.append(rec)
        monthly_lookup[(year, month)] = rec

    # 連続時系列と直近 12 か月合計
    continuous: list[ContinuousPoint] = []
    ym_list = [(rec.year, rec.month) for rec in monthly_records]
    for idx, (year, month) in enumerate(ym_list):
        rec = monthly_lookup[(year, month)]
        rolling_12m: float | None = None
        if idx >= 11:
            window = [monthly_lookup[ym_list[j]] for j in range(idx - 11, idx + 1)]
            if all(item.complete for item in window):
                rolling_12m = round(sum(item.kwh for item in window), 1)
        continuous.append(
            ContinuousPoint(
                ym=f"{year}-{month:02d}",
                kwh=rec.kwh,
                complete=rec.complete,
                rolling_12m_kwh=rolling_12m,
            )
        )

    # 日次推移データ（選択した月を描画できる最小ダミー）
    daily: dict[str, DailyMonthDetail] = {}
    for rec in monthly_records:
        days_in_month = 30 if rec.month in (4, 6, 9, 11) else (28 if rec.month == 2 else 31)
        avg = rec.kwh / days_in_month
        values: list[float | None] = []
        missing_days: list[int] = []
        for day in range(1, days_in_month + 1):
            if rec.year == 2024 and rec.month == 7 and day in (10, 11):
                values.append(None)
                missing_days.append(day)
            else:
                factor = 0.55 + 0.85 * abs(math.sin(rec.year * 3.1 + rec.month * 1.3 + day * 0.7))
                values.append(round(avg * factor, 1))
        daily[f"{rec.year}-{rec.month:02d}"] = DailyMonthDetail(
            values=values,
            missing_days=missing_days,
            top_n=5,
        )

    return SpikeDataset(
        period_label="2022/10/04 〜 2026/12/25（スパイク用ダミー）",
        years=years,
        monthly=monthly_records,
        baseline=[baseline_map[m] for m in range(1, 13)],
        continuous=continuous,
        daily=daily,
    )


def stub_heavy_aggregate(file_payloads: list[tuple[str, bytes]], delay_sec: float = 1.5) -> dict[str, Any]:
    """重いファイル検証・集計処理を模擬する同期ブロッキング関数.

    `run.io_bound` で別スレッド実行し、NiceGUI のイベントループを止めずに
    Loading 表示と UI 操作応答性を保てるか検証するために用いる。

    Args:
        file_payloads: `(ファイル名, 生バイト列)` のタプル一覧。
        delay_sec: 疑似的な処理待ち時間（秒）。

    Returns:
        検証結果一覧・処理時間（ms）・完了時刻を含む辞書。
    """
    started = time.perf_counter()
    time.sleep(delay_sec)
    results = [stub_validate_csv_bytes(name, data) for name, data in file_payloads]
    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
    return {
        "results": results,
        "elapsed_ms": elapsed_ms,
        "finished_at": datetime.now().strftime("%H:%M:%S"),
    }


# =============================================================================
# 3. プレゼンテーション補助関数（純粋な描画データ変換のみ）
# =============================================================================


def format_diff_ratio(diff_ratio: float | None) -> str:
    """基準中央値との差（比率）を表示用パーセント文字列に変換する.

    Args:
        diff_ratio: 基準中央値との差の比率（例: `-0.123`）。

    Returns:
        符号付きパーセント文字列（例: `"−12.3%"`）。`None` の場合は `"—"`。
    """
    if diff_ratio is None:
        return "—"
    sign = "+" if diff_ratio >= 0 else "−"
    return f"{sign}{abs(diff_ratio) * 100:.1f}%"


def heatmap_cell_color(diff_ratio: float | None) -> str:
    """ヒートマップセルの背景色（CSS `rgba(...)`）を計算する.

    バックエンド検証で確定した飽和レンジ（±20%）と色覚バリアフリー発散配色
    （オレンジ／ブルー）を適用する。

    Args:
        diff_ratio: 同月の基準中央値との差の比率。

    Returns:
        CSS 背景色文字列。
    """
    if diff_ratio is None:
        return "#ffffff"
    intensity = min(abs(diff_ratio) / HEATMAP_SATURATION_RATIO, 1.0) * 0.5
    rgb = COLOR_LOW_RGB if diff_ratio < 0 else COLOR_HIGH_RGB
    return f"rgba({rgb[0]}, {rgb[1]}, {rgb[2]}, {intensity:.2f})"


def build_chart_a_options(
    dataset: SpikeDataset,
    focus_year: int,
    selected_ym: tuple[int, int] | None,
) -> dict[str, Any]:
    """チャート B(a)（基準レンジ＋各年の位置）の ECharts オプションを構築する.

    NiceGUI の `:formatter` / `:min` 記法を用いて、Python 辞書から JavaScript 関数を
    安全に渡せることを検証する。

    Args:
        dataset: 集計済みデータセット。
        focus_year: 折れ線で強調表示する年。
        selected_ym: 現在選択中の `(year, month)`。未選択時は `None`。

    Returns:
        `ui.echart` に渡す ECharts オプション辞書。
    """
    months = list(range(1, 13))
    base_by_month = {b.month: b for b in dataset.baseline}
    rec_by_ym = {(r.year, r.month): r for r in dataset.monthly}

    other_points: list[dict[str, Any]] = []
    for rec in dataset.monthly:
        if not rec.complete or rec.year == focus_year:
            continue
        other_points.append(
            {
                "value": [rec.month - 1, rec.kwh],
                "y": rec.year,
                "m": rec.month,
                "d": rec.diff_ratio,
            }
        )

    focus_line: list[dict[str, Any] | None] = []
    for month in months:
        rec = rec_by_ym.get((focus_year, month))
        if rec and rec.complete:
            focus_line.append(
                {
                    "value": rec.kwh,
                    "y": rec.year,
                    "m": rec.month,
                    "d": rec.diff_ratio,
                }
            )
        else:
            focus_line.append(None)

    selected_point: list[dict[str, Any]] = []
    if selected_ym is not None:
        sel_rec = rec_by_ym.get(selected_ym)
        if sel_rec and sel_rec.complete:
            selected_point.append({"value": [sel_rec.month - 1, sel_rec.kwh]})

    return {
        "animation": False,
        "grid": {"left": 54, "right": 14, "top": 36, "bottom": 26},
        "legend": {
            "top": 0,
            "itemWidth": 14,
            "itemHeight": 8,
            "textStyle": {"fontSize": 11, "color": "#475569"},
            "data": ["基準レンジ（最小〜最大）", "基準中央値", "他の年", f"{focus_year}年"],
        },
        "tooltip": {
            "trigger": "item",
            # 観点2：Python 辞書から JS 関数を渡す `:formatter` 記法の検証
            ":formatter": """(p) => {
                if (!p.data || !p.data.y) return '';
                const val = Array.isArray(p.data.value) ? p.data.value[1] : p.data.value;
                const d = p.data.d;
                const pct = d === null || d === undefined
                    ? '—'
                    : (d >= 0 ? '+' : '−') + (Math.abs(d) * 100).toFixed(1) + '%';
                return `<b>${p.data.y}年${p.data.m}月</b><br>${Math.round(val).toLocaleString('ja-JP')} kWh<br>基準中央値比 ${pct}`;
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
            # 観点2：軸の動的 min 計算にも JS 関数を渡せることを検証
            ":min": "(v) => Math.max(0, Math.floor((v.min * 0.85) / 50) * 50)",
            "axisLabel": {"fontSize": 11},
            "splitLine": {"lineStyle": {"color": "#eef2f6"}},
        },
        "series": [
            {
                "name": "_min",
                "type": "line",
                "stack": "band",
                "data": [base_by_month[m].min_kwh for m in months],
                "symbol": "none",
                "lineStyle": {"opacity": 0},
                "silent": True,
                "tooltip": {"show": False},
            },
            {
                "name": "基準レンジ（最小〜最大）",
                "type": "line",
                "stack": "band",
                "data": [
                    round(base_by_month[m].max_kwh - base_by_month[m].min_kwh, 1)
                    if base_by_month[m].has_baseline
                    and base_by_month[m].max_kwh is not None
                    and base_by_month[m].min_kwh is not None
                    else None
                    for m in months
                ],
                "symbol": "none",
                "lineStyle": {"opacity": 0},
                "areaStyle": {"color": COLOR_BAND},
                "silent": True,
            },
            {
                "name": "基準中央値",
                "type": "line",
                "data": [base_by_month[m].med_kwh for m in months],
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
                "name": f"{focus_year}年",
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
    dataset: SpikeDataset,
    selected_ym: tuple[int, int] | None,
    short_mode: bool = False,
) -> dict[str, Any]:
    """チャート C（全期間連続時系列・二軸＋右軸自動フィット）の ECharts オプションを構築する.

    12 か月未満（直近 12 か月合計が全件 `None`）の境界ケースでは、右軸を
    `show: False` として非表示にする（デザインモック準拠）。

    Args:
        dataset: 集計済みデータセット。
        selected_ym: 現在選択中の `(year, month)`。未選択時は `None`。
        short_mode: `True` の場合、直近 8 か月分のみに切り出して境界ケースを再現する。

    Returns:
        `ui.echart` に渡す ECharts オプション辞書。
    """
    points = dataset.continuous[-8:] if short_mode else dataset.continuous
    axis = [pt.ym for pt in points]
    monthly_series = [
        {
            "value": pt.kwh,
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
    rolling_series = [None if short_mode else pt.rolling_12m_kwh for pt in points]
    has_rolling = any(val is not None for val in rolling_series)

    monthly_series_def: dict[str, Any] = {
        "name": "月次発電量",
        "type": "line",
        "data": monthly_series,
        "lineStyle": {"color": "#94a3b8", "width": 1.2},
    }
    if selected_ym is not None:
        sel_key = f"{selected_ym[0]}-{selected_ym[1]:02d}"
        if sel_key in axis:
            monthly_series_def["markLine"] = {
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
        "grid": {"left": 58, "right": 68 if has_rolling else 20, "top": 36, "bottom": 28},
        "legend": {"top": 0, "textStyle": {"fontSize": 11, "color": "#475569"}, "itemHeight": 8},
        "tooltip": {
            "trigger": "axis",
            "axisPointer": {"type": "line"},
            ":valueFormatter": "(v) => v == null ? '—' : Math.round(v).toLocaleString('ja-JP') + ' kWh'",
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
                "name": "月次（kWh/月）",
                "min": 0,
                "nameTextStyle": {"fontSize": 11, "color": "#64748b"},
                "axisLabel": {"fontSize": 11},
                "splitLine": {"lineStyle": {"color": "#eef2f6"}},
            },
            {
                "type": "value",
                "show": has_rolling,
                "name": "直近12か月合計（kWh/年）",
                "scale": True,
                "nameTextStyle": {"fontSize": 11, "color": COLOR_ACCENT},
                "axisLabel": {"fontSize": 11, "color": COLOR_ACCENT},
                "splitLine": {"show": False},
            },
        ],
        "series": [
            monthly_series_def,
            {
                "name": "直近12か月合計",
                "type": "line",
                "yAxisIndex": 1,
                "data": rolling_series,
                "symbol": "none",
                "connectNulls": False,
                "lineStyle": {"color": COLOR_ACCENT, "width": 2.4},
            },
        ],
    }


def build_chart_d1_options(detail: DailyMonthDetail) -> dict[str, Any]:
    """チャート D1（選択月の日次棒グラフ・上位 5 日強調）のオプションを構築する.

    Args:
        detail: 選択月の日次推移データ。

    Returns:
        `ui.echart` に渡す ECharts オプション辞書。
    """
    indexed_valid = [(val, idx) for idx, val in enumerate(detail.values) if val is not None]
    indexed_valid.sort(key=lambda pair: pair[0], reverse=True)
    top_indices = {idx for _, idx in indexed_valid[: detail.top_n]}

    bar_data = [
        None
        if val is None
        else {
            "value": val,
            "itemStyle": {"color": COLOR_ACCENT if idx in top_indices else "#cbd5e1"},
        }
        for idx, val in enumerate(detail.values)
    ]

    return {
        "animation": False,
        "grid": {"left": 48, "right": 12, "top": 18, "bottom": 28},
        "tooltip": {
            "trigger": "axis",
            ":valueFormatter": "(v) => v == null ? '欠損' : Number(v).toFixed(1) + ' kWh'",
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


# =============================================================================
# 4. 画面スコープ状態クラス（クライアント／タブ単位で独立保持）
# =============================================================================


@dataclass
class SpikePageState:
    """1 ブラウザタブ（1 クライアント接続）単位の画面状態.

    `@ui.page('/')` の関数ローカル変数として生成することで、リロード時に初期化され、
    複数タブ間で状態が混線しないことを保証する。

    Attributes:
        session_id: タブ識別用の短縮 UUID。
        created_at: ページ生成時刻。
        dataset: 描画用の集計済みデータセット。
        focus_year: チャート B(a) で折れ線強調する年。
        selected_ym: 選択中の `(year, month)`。未選択時は `None`。
        active_tab: 詳細パネルのアクティブタブ（`"C"` または `"D"`）。
        is_loading: 非同期処理実行中フラグ。
        ping_count: Loading 中の UI 応答確認用クリック回数。
        last_async_summary: 直近の非同期処理サマリ文字列。
        upload_results: 直近のファイル検証結果一覧。
        render_counts: `@ui.refreshable` ごとの再描画回数カウンタ。
    """

    session_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    created_at: str = field(default_factory=lambda: datetime.now().strftime("%H:%M:%S"))
    dataset: SpikeDataset = field(default_factory=stub_build_spike_dataset)
    focus_year: int = 2025
    selected_ym: tuple[int, int] | None = None
    active_tab: str = "C"
    compact_upload_bar: bool = False
    short_series_mode: bool = False
    is_loading: bool = False
    ping_count: int = 0
    last_async_summary: str = "未実行"
    upload_results: list[FilePreviewResult] = field(default_factory=list)
    render_counts: dict[str, int] = field(
        default_factory=lambda: {"upload": 0, "selection": 0, "heatmap": 0, "detail": 0, "async": 0}
    )


# =============================================================================
# 5. NiceGUI ページ定義（5 観点の検証 UI）
# =============================================================================


def inject_spike_styles() -> None:
    """デザインモック準拠の補助 CSS（ハッチング・等幅数字・ヒートマップセル）を登録する."""
    ui.add_head_html(
        """
        <style>
          body {
            font-family: "Segoe UI", "Yu Gothic UI", "Meiryo", sans-serif;
            background: #f8fafc;
            color: #1e293b;
          }
          .num { font-variant-numeric: tabular-nums; }
          .hatch {
            background-image: repeating-linear-gradient(
              45deg, #e2e8f0 0 4px, #f8fafc 4px 8px
            );
          }
          .hm-cell {
            cursor: pointer;
            text-align: center;
            font-size: 12px;
            border: 1px solid #ffffff;
            height: 30px;
            transition: outline 0.08s ease;
          }
          .hm-cell:hover { outline: 2px solid #94a3b8; outline-offset: -2px; }
          .hm-sel { outline: 2px solid #0f172a !important; outline-offset: -2px; font-weight: 700; }
          .hm-yr { cursor: pointer; }
          .hm-yr:hover { color: #1d4ed8; text-decoration: underline; }
        </style>
        """
    )


@ui.page("/")
def index_page(client: Client) -> None:
    """NiceGUI フロントエンド技術検証スパイクのメインページ.

    Args:
        client: NiceGUI が自動注入するクライアント（タブ接続）インスタンス。
    """
    inject_spike_styles()
    state = SpikePageState()

    # -------------------------------------------------------------------------
    # ヘッダー（観点 5：セッション ID でタブ独立・リロード初期化を可視化）
    # -------------------------------------------------------------------------
    with ui.header().classes("bg-white text-slate-800 border-b border-slate-200 shadow-none px-6 py-2"):
        with ui.row().classes("w-full max-w-[1280px] mx-auto items-center justify-between"):
            with ui.row().classes("items-baseline gap-3"):
                ui.label("NiceGUI フロントエンド技術検証スパイク").classes("text-lg font-semibold")
                ui.label("5 観点の動作確認用（最小構成）").classes("text-xs text-slate-500")
            with ui.row().classes("items-center gap-3 text-xs"):
                ui.badge(f"Session: {state.session_id}", color="blue-8").classes("num")
                ui.label(f"生成時刻: {state.created_at}").classes("text-slate-500 num")

    # -------------------------------------------------------------------------
    # メインコンテナ（標準表示幅 1280px・PC 固定想定）
    # -------------------------------------------------------------------------
    with ui.column().classes("w-full max-w-[1280px] mx-auto px-6 py-4 gap-4"):
        # =====================================================================
        # 観点 1：ファイル I/O とブラウザ制約（非表示 ui.upload + 軽量 D&D 枠 + フォルダ選択）
        # =====================================================================
        with ui.card().classes("w-full bg-white border border-slate-200 shadow-none rounded-lg p-4"):
            with ui.row().classes("w-full items-center justify-between"):
                ui.label(
                    "観点 1：ファイル I/O（非表示 ui.upload ＋ Tailwind D&D 枠／1 行バー切替・フォルダ選択・サイズ上限 10MB）"
                ).classes("text-sm font-semibold text-slate-800")

                def toggle_compact_bar() -> None:
                    """Empty 用の大型 D&D 枠と Ready 用の 1 行コンパクトバーを切り替える."""
                    state.compact_upload_bar = not state.compact_upload_bar
                    render_upload_zone.refresh()

                ui.button(
                    "Empty 枠 ⇔ Ready 1行バー切替",
                    icon="swap_vert",
                    on_click=toggle_compact_bar,
                ).props("outline dense size=sm color=blue-8 no-caps")

            upload_widget: ui.upload

            async def handle_multi_upload(e: events.MultiUploadEventArguments) -> None:
                """複数ファイルの一括アップロードを受信し、非同期で簡易検証する.

                Note:
                    `on_begin_upload` が先に発火して `state.is_loading = True` にするため、
                    ここでは `is_loading` による早期 return を行わない。

                Args:
                    e: NiceGUI 4.2 の複数ファイルアップロードイベント引数。
                """
                state.is_loading = True
                try:
                    payloads: list[tuple[str, bytes]] = []
                    for uploaded in e.files:
                        raw_bytes = await uploaded.read()
                        payloads.append((uploaded.name, raw_bytes))
                    # 観点 4 と連携：run.io_bound でイベントループを止めずに検証実行
                    outcome = await run.io_bound(stub_heavy_aggregate, payloads, 0.4)
                    state.upload_results = outcome["results"]
                    state.last_async_summary = (
                        f"CSV 検証完了: {len(payloads)} 件 / {outcome['elapsed_ms']} ms"
                        f"（完了 {outcome['finished_at']}）"
                    )
                    if not client.is_deleted:
                        with client:
                            ui.notify(f"{len(payloads)} ファイルを受信・検証しました", type="positive")
                finally:
                    state.is_loading = False
                    if not client.is_deleted:
                        with client:
                            upload_widget.reset()
                            render_upload_zone.refresh()
                            render_upload_results.refresh()
                            render_async_panel.refresh()

            def handle_begin_upload(_: events.UiEventArguments) -> None:
                """アップロード開始時に Loading 表示を有効化する.

                Args:
                    _: アップロード開始イベント引数。
                """
                state.is_loading = True
                render_upload_zone.refresh()
                render_async_panel.refresh()

            def handle_rejected(_: events.UiEventArguments) -> None:
                """サイズ超過等でファイルが拒否された際に Loading を解除して警告通知する.

                Args:
                    _: アップロード拒否イベント引数。
                """
                state.is_loading = False
                if not client.is_deleted:
                    with client:
                        upload_widget.reset()
                        render_upload_zone.refresh()
                        render_async_panel.refresh()
                        ui.notify(
                            "ファイルサイズ上限（10 MB）超過等のため一部ファイルが拒否されました",
                            type="warning",
                        )

            # 本体の ui.upload は非表示にし、D&D 枠・ファイル選択・フォルダ選択のすべてを
            # qRef.addFiles(files) 経由で単一の HTTP multipart 経路へ合流させる
            upload_widget = (
                ui.upload(
                    multiple=True,
                    auto_upload=True,
                    max_file_size=MAX_UPLOAD_FILE_SIZE_BYTES,
                    on_begin_upload=handle_begin_upload,
                    on_multi_upload=handle_multi_upload,
                    on_rejected=handle_rejected,
                )
                .classes("hidden")
            )

            file_input_id = f"file-picker-{state.session_id}"
            folder_input_id = f"folder-picker-{state.session_id}"
            ui.html(
                f'<input id="{file_input_id}" type="file" multiple accept=".csv" style="display:none" />'
                f'<input id="{folder_input_id}" type="file" webkitdirectory directory multiple style="display:none" />',
                sanitize=False,
            )

            def open_hidden_picker(input_id: str) -> None:
                """非表示の `<input type="file">` を開き、選択結果を非表示 `ui.upload` へ投入する.

                Args:
                    input_id: 対象 `<input>` 要素の DOM ID。
                """
                if state.is_loading:
                    return
                ui.run_javascript(
                    f"""
                    const input = document.getElementById('{input_id}');
                    if (!input) return;
                    input.value = '';
                    input.onchange = (ev) => {{
                        const files = Array.from(ev.target.files || []);
                        if (!files.length) return;
                        const uploader = getElement({upload_widget.id});
                        if (uploader && uploader.$refs && uploader.$refs.qRef) {{
                            uploader.$refs.qRef.addFiles(files);
                        }}
                    }};
                    input.click();
                    """
                )

            def bind_drop_zone_js(drop_zone_id: str) -> None:
                """Tailwind 製 D&D 枠へネイティブ `dragover`/`dragleave`/`drop` ハンドラを紐付ける.

                Args:
                    drop_zone_id: D&D 枠の DOM ID。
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
                        const uploader = getElement({upload_widget.id});
                        if (uploader && uploader.$refs && uploader.$refs.qRef) {{
                            uploader.$refs.qRef.addFiles(files);
                        }}
                    }});
                    """
                )

            @ui.refreshable
            def render_upload_zone() -> None:
                """Empty 用の大型 D&D 枠と Ready 用の 1 行コンパクトバーを切り替えて描画する."""
                dz_id = f"drop-zone-{state.session_id}-{'compact' if state.compact_upload_bar else 'full'}"
                disabled_cls = " opacity-50 pointer-events-none" if state.is_loading else ""

                if state.compact_upload_bar:
                    # Ready 時の 1 行コンパクトバー（高さ約 46px：デザインモック準拠）
                    with ui.row().classes(
                        "w-full items-center gap-4 mt-2 py-1.5 px-3 bg-slate-50 border border-slate-200 rounded-lg"
                        + disabled_cls
                    ):
                        ui.label(f"対象期間: {state.dataset.period_label}").classes("text-xs text-slate-700 num")
                        dz = ui.element("div").props(f'id="{dz_id}"').classes(
                            "flex-1 border-2 border-dashed border-slate-300 rounded bg-white "
                            "hover:bg-blue-50 hover:border-blue-400 transition cursor-pointer "
                            "py-1.5 px-3 flex items-center justify-center gap-3 text-xs"
                        )
                        with dz:
                            ui.label("ここに CSV を D&D").classes("font-medium text-slate-700")
                            ui.button(
                                "ファイル選択",
                                on_click=lambda: open_hidden_picker(file_input_id),
                            ).props("flat dense size=xs color=blue-8 no-caps")
                            ui.button(
                                "フォルダを選択",
                                on_click=lambda: open_hidden_picker(folder_input_id),
                            ).props("flat dense size=xs color=blue-8 no-caps")
                        if state.is_loading:
                            ui.spinner(size="xs", color="blue-8")
                else:
                    # Empty 時の大型 D&D 枠
                    dz = ui.element("div").props(f'id="{dz_id}"').classes(
                        "w-full mt-2 border-2 border-dashed border-slate-300 rounded-lg bg-slate-50 "
                        "hover:bg-blue-50 hover:border-blue-400 transition cursor-pointer py-6 px-4 text-center"
                        + disabled_cls
                    )
                    with dz:
                        ui.label("dataOutput_YYYY.csv を、全年分まとめてここにドラッグ＆ドロップ").classes(
                            "text-sm font-medium text-slate-700"
                        )
                        with ui.row().classes("justify-center items-center gap-3 mt-2"):
                            ui.button(
                                "ファイルを選択（複数可）",
                                icon="upload_file",
                                on_click=lambda: open_hidden_picker(file_input_id),
                            ).props("outline dense color=blue-8 no-caps")
                            ui.button(
                                "フォルダを選択（webkitdirectory）",
                                icon="folder_open",
                                on_click=lambda: open_hidden_picker(folder_input_id),
                            ).props("unelevated dense color=blue-8 no-caps")
                        ui.label(
                            "※ 1 ファイル上限 10 MB。Edge の仕様上、フォルダ選択時は確認ダイアログが表示されます。"
                        ).classes("text-[11px] text-slate-500 mt-1.5")

                ui.timer(0.1, lambda: bind_drop_zone_js(dz_id), once=True)

            render_upload_zone()

            @ui.refreshable
            def render_upload_results() -> None:
                """アップロードされた CSV の検証プレビュー表を部分再描画する."""
                state.render_counts["upload"] += 1
                with ui.row().classes("w-full items-center justify-between mt-2"):
                    ui.label(f"受信・検証結果（{len(state.upload_results)} 件）").classes(
                        "text-xs font-semibold text-slate-600"
                    )
                    ui.label(f"@ui.refreshable 描画回数: {state.render_counts['upload']}").classes(
                        "text-[11px] text-slate-400 num"
                    )

                if not state.upload_results:
                    ui.label(
                        "まだファイルは読み込まれていません（data/ 内の CSV を D&D またはフォルダ選択してください）。"
                    ).classes("text-xs text-slate-400 mt-1")
                    return

                with ui.element("table").classes("w-full text-xs num border-collapse mt-1 border border-slate-200"):
                    with ui.element("thead").classes("bg-slate-100 text-slate-600"):
                        with ui.element("tr"):
                            for col_name in ("ファイル名", "サイズ", "UTF-8 BOM", "状態", "行数", "先頭日時", "検証結果"):
                                with ui.element("th").classes("text-left p-1.5 font-medium"):
                                    ui.label(col_name)
                    with ui.element("tbody"):
                        for item in state.upload_results:
                            row_cls = "border-t border-slate-100" + (
                                " bg-amber-50" if item.status != "ok" else ""
                            )
                            with ui.element("tr").classes(row_cls):
                                with ui.element("td").classes("p-1.5 font-medium"):
                                    ui.label(item.name)
                                with ui.element("td").classes("p-1.5"):
                                    ui.label(f"{item.size_bytes:,} B")
                                with ui.element("td").classes("p-1.5"):
                                    ui.label("あり (BOM)" if item.has_utf8_bom else "なし")
                                with ui.element("td").classes("p-1.5"):
                                    badge_color = "green-7" if item.status == "ok" else "amber-9"
                                    ui.badge(item.status.upper(), color=badge_color)
                                with ui.element("td").classes("p-1.5"):
                                    ui.label(f"{item.row_count:,}")
                                with ui.element("td").classes("p-1.5"):
                                    ui.label(item.first_timestamp or "—")
                                with ui.element("td").classes("p-1.5"):
                                    ui.label(item.message)

            render_upload_results()

        # =====================================================================
        # 観点 2 & 3：ECharts 移植（JS 関数渡し）＋ 双方向イベント連動 ＋ ヒートマップ
        # =====================================================================
        chart_a_ref: dict[str, ui.echart] = {}

        def select_year_month(year: int, month: int, jump_to_daily: bool = True) -> None:
            """選択年月を更新し、チャート B(a)・ヒートマップ B(b)・詳細パネルを連動更新する.

            Args:
                year: 選択された年。
                month: 選択された月（1〜12）。
                jump_to_daily: `True` の場合、詳細パネルを日次タブ（D）へ切り替える。
            """
            if state.selected_ym == (year, month) and jump_to_daily:
                clear_selection()
                return
            state.selected_ym = (year, month)
            state.focus_year = year
            if jump_to_daily:
                state.active_tab = "D"
            sync_visualizations()

        def select_focus_year(year: int) -> None:
            """ヒートマップの年ラベルクリック時に、強調年のみ切り替える（D タブへは遷移しない）.

            Args:
                year: 強調表示する年。
            """
            state.focus_year = year
            sync_visualizations()

        def clear_selection() -> None:
            """年月選択を解除し、詳細パネルを全期間推移（C）へ戻す."""
            state.selected_ym = None
            state.active_tab = "C"
            sync_visualizations()

        def switch_detail_tab(tab_key: str) -> None:
            """詳細パネルのアクティブタブを切り替える.

            Args:
                tab_key: `"C"`（全期間推移）または `"D"`（日次詳細）。
            """
            state.active_tab = tab_key
            render_detail_panel.refresh()

        def sync_visualizations() -> None:
            """チャート B(a) のオプション更新と、連動する `@ui.refreshable` 群の部分再描画を行う."""
            if "chart_a" in chart_a_ref:
                chart_a_ref["chart_a"].options.clear()
                chart_a_ref["chart_a"].options.update(
                    build_chart_a_options(state.dataset, state.focus_year, state.selected_ym)
                )
                chart_a_ref["chart_a"].update()
            render_selection_banner.refresh()
            render_heatmap.refresh()
            render_detail_panel.refresh()

        with ui.card().classes("w-full bg-white border border-slate-200 shadow-none rounded-lg p-4"):
            with ui.row().classes("w-full items-center justify-between"):
                ui.label(
                    "観点 2 & 3：ECharts 移植（:formatter / :min / scale:true）＆ 双方向イベント連動"
                ).classes("text-sm font-semibold text-slate-800")

                @ui.refreshable
                def render_selection_banner() -> None:
                    """現在の選択状態と強調年を表示するステータスバー."""
                    state.render_counts["selection"] += 1
                    with ui.row().classes("items-center gap-2 text-xs"):
                        sel_text = (
                            f"選択中: {state.selected_ym[0]}年{state.selected_ym[1]}月"
                            if state.selected_ym
                            else "選択中: なし"
                        )
                        ui.badge(sel_text, color="blue-8" if state.selected_ym else "grey-6")
                        ui.badge(f"強調年: {state.focus_year}年", color="slate-7")
                        if state.selected_ym:
                            ui.button("選択解除", on_click=clear_selection).props(
                                "outline dense size=sm color=grey-8 no-caps"
                            )
                        ui.label(f"再描画: {state.render_counts['selection']}").classes(
                            "text-[11px] text-slate-400 num"
                        )

                render_selection_banner()

            # 45:55 の 2 カラム構成（デザインモック B(a) / B(b) 準拠）
            with ui.element("div").classes("grid grid-cols-[45fr_55fr] gap-5 w-full mt-3"):
                # B(a): ECharts 基準レンジ＋折れ線
                with ui.column().classes("w-full gap-1"):
                    ui.label("(a) 同月の基準レンジと各年の位置（データ点クリックで連動）").classes(
                        "text-xs font-semibold text-slate-600"
                    )

                    def handle_chart_a_click(e: events.EChartPointClickEventArguments) -> None:
                        """チャート B(a) のデータ点クリックイベントを処理する.

                        Args:
                            e: ECharts ポイントクリックイベント引数。
                        """
                        if isinstance(e.data, dict) and "y" in e.data and "m" in e.data:
                            select_year_month(int(e.data["y"]), int(e.data["m"]), jump_to_daily=True)

                    chart_a = ui.echart(
                        build_chart_a_options(state.dataset, state.focus_year, state.selected_ym),
                        on_point_click=handle_chart_a_click,
                    ).classes("w-full h-[300px]")
                    chart_a_ref["chart_a"] = chart_a

                # B(b): ヒートマップ表（ui.element('table') + Tailwind + ネイティブ Python click）
                with ui.column().classes("w-full gap-1"):
                    ui.label(
                        "(b) 年×月の値（セルクリック→日次D、年ラベルクリック→(a)強調年切替）"
                    ).classes("text-xs font-semibold text-slate-600")

                    @ui.refreshable
                    def render_heatmap() -> None:
                        """年×月のヒートマップ表を部分再描画する."""
                        state.render_counts["heatmap"] += 1
                        rec_map = {(r.year, r.month): r for r in state.dataset.monthly}
                        base_map = {b.month: b for b in state.dataset.baseline}

                        with ui.element("table").classes("w-full border-collapse table-fixed num text-xs"):
                            with ui.element("thead"):
                                with ui.element("tr"):
                                    with ui.element("th").classes(
                                        "w-12 text-left text-slate-500 font-medium pb-1"
                                    ):
                                        ui.label("年")
                                    for month in range(1, 13):
                                        with ui.element("th").classes(
                                            "text-center text-slate-500 font-medium pb-1"
                                        ):
                                            ui.label(f"{month}月")
                            with ui.element("tbody"):
                                for year in state.dataset.years:
                                    with ui.element("tr"):
                                        yr_cls = (
                                            "hm-yr font-medium "
                                            + (
                                                "text-blue-700 underline"
                                                if year == state.focus_year
                                                else "text-slate-600"
                                            )
                                        )
                                        yr_td = ui.element("td").classes(yr_cls)
                                        yr_td.on("click", lambda _, y=year: select_focus_year(y))
                                        with yr_td:
                                            ui.label(str(year)).tooltip(f"{year}年を(a)で強調表示")

                                        for month in range(1, 13):
                                            rec = rec_map.get((year, month))
                                            if rec is None:
                                                with ui.element("td").classes(
                                                    "text-center text-slate-300 border border-white h-[30px]"
                                                ):
                                                    ui.label("–")
                                            elif not rec.complete:
                                                with ui.element("td").classes(
                                                    "hatch text-center text-slate-500 border border-white h-[30px]"
                                                ):
                                                    ui.label("—").tooltip(
                                                        f"{year}年{month}月: {rec.kwh:.0f} kWh（途中月のため除外）"
                                                    )
                                            else:
                                                is_sel = state.selected_ym == (year, month)
                                                cell_cls = "hm-cell" + (" hm-sel" if is_sel else "")
                                                td = (
                                                    ui.element("td")
                                                    .classes(cell_cls)
                                                    .style(f"background:{heatmap_cell_color(rec.diff_ratio)}")
                                                )
                                                td.on(
                                                    "click",
                                                    lambda _, y=year, m=month: select_year_month(
                                                        y, m, jump_to_daily=True
                                                    ),
                                                )
                                                with td:
                                                    ui.label(f"{round(rec.kwh):,}").tooltip(
                                                        f"{year}年{month}月: {rec.kwh:.1f} kWh"
                                                        f"（基準中央値比 {format_diff_ratio(rec.diff_ratio)}）"
                                                    )

                                # 基準中央値行
                                with ui.element("tr"):
                                    with ui.element("td").classes(
                                        "text-[11px] text-slate-500 pt-1.5 leading-tight"
                                    ):
                                        ui.label("基準中央値")
                                    for month in range(1, 13):
                                        base = base_map[month]
                                        with ui.element("td").classes(
                                            "text-center text-[11px] text-slate-500 pt-1.5 italic"
                                        ):
                                            ui.label(
                                                f"{round(base.med_kwh):,}"
                                                if base.med_kwh is not None
                                                else "–"
                                            )

                        with ui.row().classes("w-full items-center justify-between mt-2 text-[11px] text-slate-500"):
                            with ui.row().classes("items-center gap-2"):
                                ui.label("基準より低い")
                                ui.element("span").classes("inline-block w-32 h-2.5 rounded").style(
                                    "background:linear-gradient(90deg,rgb(213,94,0),#fff,rgb(0,114,178))"
                                )
                                ui.label("高い（±20%で飽和）")
                            ui.label(f"ヒートマップ再描画: {state.render_counts['heatmap']}").classes("num")

                    render_heatmap()

            # 詳細パネル（タブ C：全期間二軸 / タブ D：日次詳細）
            ui.separator().classes("my-3")

            @ui.refreshable
            def render_detail_panel() -> None:
                """詳細パネル（タブ C / タブ D）を部分再描画する."""
                state.render_counts["detail"] += 1
                with ui.row().classes("w-full items-center justify-between"):
                    with ui.row().classes("gap-2"):
                        c_color = "blue-8" if state.active_tab == "C" else "grey-7"
                        d_color = "blue-8" if state.active_tab == "D" else "grey-7"
                        ui.button(
                            "タブ C：全期間の推移（二軸＋scale:true）",
                            on_click=lambda: switch_detail_tab("C"),
                        ).props(f"{'unelevated' if state.active_tab == 'C' else 'outline'} dense color={c_color} no-caps")
                        d_label = (
                            f"タブ D：日次の詳細（{state.selected_ym[0]}/{state.selected_ym[1]:02d}）"
                            if state.selected_ym
                            else "タブ D：日次の詳細"
                        )
                        ui.button(
                            d_label,
                            on_click=lambda: switch_detail_tab("D"),
                        ).props(f"{'unelevated' if state.active_tab == 'D' else 'outline'} dense color={d_color} no-caps")
                    ui.label(f"詳細パネル再描画: {state.render_counts['detail']}").classes(
                        "text-[11px] text-slate-400 num"
                    )

                if state.active_tab == "C":
                    def toggle_short_series() -> None:
                        """12 か月未満（右軸非表示）の境界ケース表示を切り替える."""
                        state.short_series_mode = not state.short_series_mode
                        render_detail_panel.refresh()

                    with ui.row().classes("w-full items-center justify-between mt-2"):
                        ui.label(
                            "境界モード: 8 か月のみ（右軸 show: False）"
                            if state.short_series_mode
                            else "通常モード: 全期間（二軸＋右軸 scale: True）"
                        ).classes("text-xs text-slate-600")
                        ui.button(
                            "全期間に戻す" if state.short_series_mode else "境界確認：12か月未満（右軸非表示）",
                            on_click=toggle_short_series,
                        ).props("outline dense size=xs color=slate-7 no-caps")

                    def handle_chart_c_click(e: events.EChartPointClickEventArguments) -> None:
                        """チャート C の月次ポイントクリックで該当月を選択する.

                        Args:
                            e: ECharts ポイントクリックイベント引数。
                        """
                        if e.series_name == "月次発電量" and "-" in str(e.name):
                            y_str, m_str = str(e.name).split("-")
                            select_year_month(int(y_str), int(m_str), jump_to_daily=False)

                    ui.echart(
                        build_chart_c_options(
                            state.dataset, state.selected_ym, short_mode=state.short_series_mode
                        ),
                        on_point_click=handle_chart_c_click,
                    ).classes("w-full h-[280px] mt-1")
                else:
                    if state.selected_ym is None:
                        ui.label(
                            "上の月次比較（a）または（b）で年月をクリックすると、日次推移が表示されます。"
                        ).classes("text-sm text-slate-400 py-10 text-center w-full")
                    else:
                        ym_key = f"{state.selected_ym[0]}-{state.selected_ym[1]:02d}"
                        detail = state.dataset.daily.get(ym_key)
                        if detail is None:
                            ui.label("選択月の日次データがありません。").classes("text-sm text-slate-400")
                        else:
                            ui.label(
                                f"{state.selected_ym[0]}年{state.selected_ym[1]}月の日別発電量"
                                f"（濃い棒＝上位 {detail.top_n} 日）"
                            ).classes("text-xs font-semibold text-slate-700 mt-2")
                            ui.echart(build_chart_d1_options(detail)).classes("w-full h-[240px]")
                            if detail.missing_days:
                                days_str = "、".join(
                                    f"{state.selected_ym[1]}/{d}" for d in detail.missing_days
                                )
                                ui.label(f"欠損・不完全な日: {days_str}（棒なし）").classes(
                                    "text-xs text-amber-700"
                                )

            render_detail_panel()

        # =====================================================================
        # 観点 4 & 5：非同期処理（Loading・フリーズ防止）＆ 状態スコープ確認
        # =====================================================================
        with ui.card().classes("w-full bg-white border border-slate-200 shadow-none rounded-lg p-4"):
            ui.label(
                "観点 4 & 5：非同期処理（run.io_bound＋Loading）＆ 画面スコープ（タブ独立・リロード初期化）"
            ).classes("text-sm font-semibold text-slate-800")

            async def run_simulated_heavy_task() -> None:
                """1.5 秒の疑似ブロッキング処理を `run.io_bound` でバックグラウンド実行する."""
                if state.is_loading:
                    return
                state.is_loading = True
                render_async_panel.refresh()
                try:
                    dummy_csv = "データ日時,発電量(kwh)\n2025/08/01 12:00,4.5\n".encode("utf-8-sig")
                    outcome = await run.io_bound(
                        stub_heavy_aggregate,
                        [("simulated_2025.csv", dummy_csv)],
                        1.5,
                    )
                    state.last_async_summary = (
                        f"疑似集計完了: {outcome['elapsed_ms']} ms（完了 {outcome['finished_at']}）"
                    )
                    if not client.is_deleted:
                        with client:
                            ui.notify("非同期集計が完了しました", type="positive")
                finally:
                    state.is_loading = False
                    if not client.is_deleted:
                        with client:
                            render_async_panel.refresh()

            def increment_ping() -> None:
                """Loading 中でもイベントループが止まっていないことを確認するカウンタを増やす."""
                state.ping_count += 1
                render_async_panel.refresh()

            @ui.refreshable
            def render_async_panel() -> None:
                """非同期実行コントロールと応答確認カウンタを部分再描画する."""
                state.render_counts["async"] += 1
                with ui.row().classes("w-full items-center gap-4 mt-2 flex-wrap"):
                    run_btn = ui.button(
                        "疑似集計を実行（1.5 秒 / run.io_bound）",
                        icon="play_arrow",
                        on_click=run_simulated_heavy_task,
                    ).props("unelevated color=blue-8 no-caps")
                    if state.is_loading:
                        run_btn.disable()

                    ui.button(
                        f"Loading 中も押せる応答テスト（{state.ping_count} 回）",
                        icon="touch_app",
                        on_click=increment_ping,
                    ).props("outline color=slate-8 no-caps")

                    if state.is_loading:
                        with ui.row().classes("items-center gap-2 text-sm text-blue-700 font-medium"):
                            ui.spinner(size="sm", color="blue-8")
                            ui.label("バックグラウンド処理中…（UI は操作可能）")
                    else:
                        ui.label(f"直近の結果: {state.last_async_summary}").classes(
                            "text-xs text-slate-600 num"
                        )

                ui.label(
                    f"画面スコープ確認: ブラウザをリロードすると Session ({state.session_id}) と"
                    f" カウンタ ({state.ping_count})・選択状態が初期化されます。"
                    f"別タブで同じ URL を開くと異なる Session ID が割り当てられます。"
                    f"（再描画回数: {state.render_counts['async']}）"
                ).classes("text-[11px] text-slate-500 mt-2")

            render_async_panel()


if __name__ == "__main__":
    try:
        ui.run(
            host="127.0.0.1",
            port=8080,
            title="NiceGUI フロントエンド技術検証スパイク",
            reload=False,
            show=False,
            timeout_graceful_shutdown=1,
        )
    except KeyboardInterrupt:
        print("NiceGUI サーバーを終了しました。")
