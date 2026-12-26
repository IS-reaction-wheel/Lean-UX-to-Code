"""フロントエンド・バックエンド境界の不変データ契約（DTO）定義."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class RawFileInput:
    """ブラウザまたは呼び出し元から渡される生ファイル入力.

    Attributes:
        name: ファイル名（フォルダ選択時は相対パスまたはファイル名）。
        content: ファイルの生バイト列。
    """

    name: str
    content: bytes


@dataclass(frozen=True)
class FileValidationResult:
    """ファイル単位の検証結果.

    Attributes:
        name: ファイル名。
        status: 検証結果（`"ok"` または `"excluded"`）。
        cause: 除外時の原因説明。正常時は `None`。
        fix: 除外時の対処案内。正常時は `None`。
    """

    name: str
    status: Literal["ok", "excluded"]
    cause: str | None = None
    fix: str | None = None


@dataclass(frozen=True)
class PeriodMeta:
    """読み込み済みデータ全体のメタ情報.

    Attributes:
        period_label: 対象期間の表示用ラベル（例: `2018/10/04 〜 2026/12/25`）。
        start_date: 開始日 `(year, month, day)`。
        end_date: 終了日 `(year, month, day)`。
        file_count: 投入された総ファイル数。
        valid_file_count: 正常に読み込まれたファイル数。
        excluded_file_count: 異常により除外されたファイル数。
        record_count: 結合・重複排除後の 1 時間値レコード数。
    """

    period_label: str
    start_date: tuple[int, int, int]
    end_date: tuple[int, int, int]
    file_count: int
    valid_file_count: int
    excluded_file_count: int
    record_count: int


@dataclass(frozen=True)
class MonthlyRecord:
    """月次集計レコード（基準差・前年比つき）.

    Attributes:
        year: 西暦年。
        month: 月（1〜12）。
        kwh: 月間発電量合計（kWh）。
        complete: 完全月フラグ。
        diff_ratio: 同月の基準中央値との差（比率）。不完全月または基準不成立時は `None`。
        yoy_ratio: 明示的に前年同月と比較した前年比。対象外は `None`。
    """

    year: int
    month: int
    kwh: float
    complete: bool
    diff_ratio: float | None
    yoy_ratio: float | None


@dataclass(frozen=True)
class MonthlyBaseline:
    """月別（1〜12 月）の基準レンジ.

    Attributes:
        month: 月（1〜12）。
        min_kwh: 最小値（kWh）。基準不成立時は `None`。
        med_kwh: 中央値（kWh）。基準不成立時は `None`。
        max_kwh: 最大値（kWh）。基準不成立時は `None`。
        n_years: 基準算出に用いた完全月の年数。
        has_baseline: 基準成立フラグ（`n_years >= 2`）。
    """

    month: int
    min_kwh: float | None
    med_kwh: float | None
    max_kwh: float | None
    n_years: int
    has_baseline: bool


@dataclass(frozen=True)
class ExcludedMonth:
    """年比較から除外された不完全月.

    Attributes:
        year: 西暦年。
        month: 月（1〜12）。
        kwh: 月間発電量合計（kWh）。
        exclude_reason: 除外理由の説明文。
    """

    year: int
    month: int
    kwh: float
    exclude_reason: str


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
        values: 暦日数（28〜31）長の日別発電量リスト（欠損・不完全・期間外は `None`）。
        missing_days: データ対象期間内の欠損・不完全日の日付番号リスト。
        top_n: 上位日強調および補助指標の日数。
    """

    values: list[float | None]
    missing_days: list[int]
    top_n: int = 5


@dataclass(frozen=True)
class AuxMetricPoint:
    """補助指標（月内上位 N 日平均発電量）の 1 ポイント.

    Attributes:
        year: 西暦年。
        month: 月（1〜12）。
        top_n_avg: 月内上位 N 日の平均発電量（kWh/日）。算出不可時は `None`。
        valid_days: 当該月内の完全日数。
    """

    year: int
    month: int
    top_n_avg: float | None
    valid_days: int


@dataclass(frozen=True)
class AnnualSummary:
    """年別集計サマリ.

    Attributes:
        year: 西暦年。
        complete_months: 完全月数（0〜12）。
        annual_kwh: 12 か月完全年の年間合計（kWh/年）。不完全年は `None`。
        yoy_ratio: 年間前年比。前年または当年が不完全、または前年 <= 0 の場合は `None`。
    """

    year: int
    complete_months: int
    annual_kwh: float | None
    yoy_ratio: float | None


@dataclass(frozen=True)
class AnalysisResult:
    """太陽光発電データ解析ユースケースの出力契約.

    Attributes:
        status: 全体結果（`"ok"` 全件正常 / `"partial"` 一部除外 / `"error"` 全件失敗）。
        files: ファイル単位の検証結果一覧。
        meta: メタ情報（全件失敗時は `None`）。
        years: 対象年リスト（昇順）。
        monthly: 月次集計レコード一覧。
        baseline: 月別基準レンジ一覧（1〜12 月）。
        excluded_months: 除外月リスト。
        continuous: 全期間の連続時系列一覧。
        daily: `YYYY-MM` をキーとする日次推移辞書。
        aux_metric: 補助指標一覧。
        annual: 年別集計サマリ一覧。
        error_summary: 全件失敗時の要約エラーメッセージ。
    """

    status: Literal["ok", "partial", "error"]
    files: list[FileValidationResult]
    meta: PeriodMeta | None
    years: list[int]
    monthly: list[MonthlyRecord]
    baseline: list[MonthlyBaseline]
    excluded_months: list[ExcludedMonth]
    continuous: list[ContinuousPoint]
    daily: dict[str, DailyMonthDetail]
    aux_metric: list[AuxMetricPoint]
    annual: list[AnnualSummary]
    error_summary: str | None = None
