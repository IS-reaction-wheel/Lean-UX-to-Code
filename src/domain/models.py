"""ドメイン層の値オブジェクト定義."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class HourlyRecord:
    """1 時間単位の発電量レコード.

    Attributes:
        timestamp: 計測日時（1 時間刻み）。
        kwh: 発電量（kWh、非負実数）。
    """

    timestamp: datetime
    kwh: float
