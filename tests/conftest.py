"""テスト共通フィクスチャおよび人工データ生成ヘルパ."""

from __future__ import annotations

import calendar
from datetime import datetime, timedelta

from src.domain.models import HourlyRecord


def make_month_records(
    year: int,
    month: int,
    *,
    hourly_kwh: float = 1.0,
    start_day: int = 1,
    start_hour: int = 0,
    end_day: int | None = None,
    end_hour: int = 23,
    skip_timestamps: set[datetime] | None = None,
    day_kwh_overrides: dict[int, float] | None = None,
) -> list[HourlyRecord]:
    """指定月の 1 時間値レコード列を人工生成する.

    Args:
        year: 西暦年。
        month: 月（1〜12）。
        hourly_kwh: 1 時間あたりの既定発電量（kWh）。
        start_day: 開始日（1〜末日）。
        start_hour: 開始日の開始時（0〜23）。
        end_day: 終了日（省略時は月末日）。
        end_hour: 終了日の終了時（0〜23）。
        skip_timestamps: 欠損させる日時の集合。
        day_kwh_overrides: 日付番号 -> 1 日合計 kWh（24 等分して設定）の上書き辞書。

    Returns:
        生成された `HourlyRecord` のリスト。
    """
    last_day = end_day if end_day is not None else calendar.monthrange(year, month)[1]
    current = datetime(year, month, start_day, start_hour, 0)
    end_dt = datetime(year, month, last_day, end_hour, 0)
    skip = skip_timestamps or set()
    overrides = day_kwh_overrides or {}

    records: list[HourlyRecord] = []
    while current <= end_dt:
        if current not in skip:
            val = overrides[current.day] / 24.0 if current.day in overrides else hourly_kwh
            records.append(HourlyRecord(timestamp=current, kwh=val))
        current += timedelta(hours=1)
    return records


def make_year_records(
    year: int,
    *,
    hourly_kwh: float = 1.0,
    months: list[int] | None = None,
) -> list[HourlyRecord]:
    """指定年の全月（または指定月群）の完全な 1 時間値レコードを生成する.

    Args:
        year: 西暦年。
        hourly_kwh: 1 時間あたりの既定発電量（kWh）。
        months: 生成対象月リスト（省略時は 1〜12 月）。

    Returns:
        生成された `HourlyRecord` のリスト。
    """
    target_months = months if months is not None else list(range(1, 13))
    records: list[HourlyRecord] = []
    for month in target_months:
        records.extend(make_month_records(year, month, hourly_kwh=hourly_kwh))
    return records


def records_to_csv_bytes(
    records: list[HourlyRecord],
    *,
    with_bom: bool = True,
) -> bytes:
    """`HourlyRecord` リストを実データ準拠の 5 列 CSV バイト列へ変換する.

    Args:
        records: 1 時間値レコード列。
        with_bom: UTF-8 BOM を先頭に付与するか。

    Returns:
        CSV のバイト列。
    """
    lines = ["データ日時,発電量(kwh),消費量(kwh),売電量(kwh),買電量(kwh)"]
    for rec in records:
        ts = rec.timestamp.strftime("%Y/%m/%d %H:%M")
        lines.append(f"{ts},{rec.kwh:.4f},0.0,0.0,0.0")
    text = "\n".join(lines) + "\n"
    encoding = "utf-8-sig" if with_bom else "utf-8"
    return text.encode(encoding)
