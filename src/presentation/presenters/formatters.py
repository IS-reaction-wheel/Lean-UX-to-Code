"""数値・比率フォーマットおよびヒートマップ発散配色の純粋関数."""

from __future__ import annotations

HEATMAP_SATURATION_RATIO: float = 0.20
COLOR_LOW_RGB: tuple[int, int, int] = (213, 94, 0)
COLOR_HIGH_RGB: tuple[int, int, int] = (0, 114, 178)


def format_kwh(value: float | None, *, decimals: int = 0) -> str:
    """発電量（kWh）を表示用文字列へ整形する.

    Args:
        value: 発電量（kWh）。`None` の場合は `"—"`。
        decimals: 小数点以下の桁数（既定 0）。

    Returns:
        カンマ区切り数値文字列（例: `"1,234"` / `"12.3"`）、または `"—"`。
    """
    if value is None:
        return "—"
    if decimals == 0:
        return f"{round(value):,}"
    return f"{value:,.{decimals}f}"


def format_ratio_pct(ratio: float | None) -> str:
    """比率（小数表現）を符号付きパーセント文字列へ整形する.

    Args:
        ratio: 比率（例: `-0.123` → `"−12.3%"`、`0.05` → `"+5.0%"`）。

    Returns:
        符号付きパーセント文字列。`None` の場合は `"—"`。
    """
    if ratio is None:
        return "—"
    sign = "+" if ratio >= 0 else "−"
    return f"{sign}{abs(ratio) * 100:.1f}%"


def heatmap_cell_color(diff_ratio: float | None) -> str:
    """ヒートマップ B(b) セルの背景色（CSS `rgba(...)`）を計算する.

    飽和レンジ（±20%）で上限クランプし、色覚バリアフリーの発散配色
    （低値＝オレンジ／高値＝ブルー）を返す。

    Args:
        diff_ratio: 同月の基準中央値との差（比率）。算出不可時は `None`。

    Returns:
        CSS 背景色文字列。
    """
    if diff_ratio is None:
        return "#ffffff"
    intensity = min(abs(diff_ratio) / HEATMAP_SATURATION_RATIO, 1.0) * 0.5
    rgb = COLOR_LOW_RGB if diff_ratio < 0 else COLOR_HIGH_RGB
    return f"rgba({rgb[0]}, {rgb[1]}, {rgb[2]}, {intensity:.2f})"
