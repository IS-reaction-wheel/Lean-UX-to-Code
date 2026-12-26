"""太陽光発電データ解析ユースケース（フロントエンドとの単一境界）."""

from __future__ import annotations

from collections.abc import Sequence

from src.application.dto import (
    AnalysisResult,
    AnnualSummary,
    AuxMetricPoint,
    ContinuousPoint,
    DailyMonthDetail,
    ExcludedMonth,
    FileValidationResult,
    MonthlyBaseline,
    MonthlyRecord,
    PeriodMeta,
    RawFileInput,
)
from src.application.ports import CsvParserPort, TimeSeriesMergerPort
from src.domain.services.annual_calculator import (
    calculate_annual_summaries,
    calculate_monthly_yoy,
)
from src.domain.services.baseline_calculator import (
    calculate_baselines,
    calculate_diff_ratios,
)
from src.domain.services.continuous_calculator import calculate_continuous_series
from src.domain.services.daily_calculator import calculate_daily_and_aux
from src.domain.services.monthly_aggregator import aggregate_monthly


class AnalyzeSolarDataUseCase:
    """複数年 CSV を検証・結合し、太陽光発電の全分析指標を算出するユースケース."""

    def __init__(
        self,
        parser: CsvParserPort,
        merger: TimeSeriesMergerPort,
    ) -> None:
        """依存ポートを注入してユースケースを初期化する.

        Args:
            parser: 汎用 CSV 検証・パースポートの実装。
            merger: 汎用時系列結合ポートの実装。
        """
        self._parser = parser
        self._merger = merger

    @staticmethod
    def _build_error_result(
        files: list[FileValidationResult],
        error_summary: str,
    ) -> AnalysisResult:
        """全件失敗時の `AnalysisResult` を構築する.

        Args:
            files: ファイル単位の検証結果一覧。
            error_summary: 利用者向けエラー要約文言。

        Returns:
            `status="error"` の `AnalysisResult`。
        """
        return AnalysisResult(
            status="error",
            files=files,
            meta=None,
            years=[],
            monthly=[],
            baseline=[],
            excluded_months=[],
            continuous=[],
            daily={},
            aux_metric=[],
            annual=[],
            error_summary=error_summary,
        )

    def execute(
        self,
        raw_files: Sequence[RawFileInput],
        *,
        top_n_days: int = 5,
    ) -> AnalysisResult:
        """生ファイル群から全指標を算出し、不変 DTO として返却する.

        Args:
            raw_files: アップロードされた生ファイル一覧。
            top_n_days: 補助指標（月内上位 N 日平均）の日数（既定 5）。

        Returns:
            集計・検証結果を含む `AnalysisResult`。
        """
        if not raw_files:
            return self._build_error_result(
                files=[],
                error_summary=(
                    "読み込み対象の CSV ファイルが見つかりません。"
                    "CSV が保存されたフォルダまたはファイルを選択してください。"
                ),
            )

        parsed_list = [self._parser.parse(raw_file) for raw_file in raw_files]
        validations = [parsed.validation for parsed in parsed_list]
        valid_parsed = [parsed for parsed in parsed_list if parsed.validation.status == "ok"]

        if not valid_parsed:
            return self._build_error_result(
                files=validations,
                error_summary=(
                    "読み込める CSV ファイルが 1 件もありませんでした。"
                    "各ファイルの原因と対処を確認のうえ、正しい CSV を渡し直してください。"
                ),
            )

        records = self._merger.merge(valid_parsed)
        if not records:
            return self._build_error_result(
                files=validations,
                error_summary="結合後の有効なデータ行が 0 件でした。CSV の内容を確認してください。",
            )

        monthly_raw, excluded_info = aggregate_monthly(records)
        baseline_info = calculate_baselines(monthly_raw)
        diff_ratios = calculate_diff_ratios(monthly_raw, baseline_info)
        monthly_yoy = calculate_monthly_yoy(monthly_raw)
        continuous_info = calculate_continuous_series(monthly_raw)

        start_date = records[0].timestamp.date()
        end_date = records[-1].timestamp.date()
        daily_info, aux_info = calculate_daily_and_aux(
            records,
            monthly_raw,
            start_date=start_date,
            end_date=end_date,
            top_n_days=top_n_days,
        )
        annual_info = calculate_annual_summaries(monthly_raw)

        excluded_count = len(validations) - len(valid_parsed)
        meta = PeriodMeta(
            period_label=f"{start_date.strftime('%Y/%m/%d')} 〜 {end_date.strftime('%Y/%m/%d')}",
            start_date=(start_date.year, start_date.month, start_date.day),
            end_date=(end_date.year, end_date.month, end_date.day),
            file_count=len(validations),
            valid_file_count=len(valid_parsed),
            excluded_file_count=excluded_count,
            record_count=len(records),
        )

        years = sorted({rec.year for rec in monthly_raw})
        monthly_dtos = [
            MonthlyRecord(
                year=rec.year,
                month=rec.month,
                kwh=rec.kwh,
                complete=rec.complete,
                diff_ratio=diff_ratios.get((rec.year, rec.month)),
                yoy_ratio=monthly_yoy.get((rec.year, rec.month)),
            )
            for rec in monthly_raw
        ]
        baseline_dtos = [
            MonthlyBaseline(
                month=b.month,
                min_kwh=b.min_kwh,
                med_kwh=b.med_kwh,
                max_kwh=b.max_kwh,
                n_years=b.n_years,
                has_baseline=b.has_baseline,
            )
            for b in baseline_info
        ]
        excluded_dtos = [
            ExcludedMonth(
                year=e.year,
                month=e.month,
                kwh=e.kwh,
                exclude_reason=e.exclude_reason,
            )
            for e in excluded_info
        ]
        continuous_dtos = [
            ContinuousPoint(
                ym=c.ym,
                kwh=c.kwh,
                complete=c.complete,
                rolling_12m_kwh=c.rolling_12m_kwh,
            )
            for c in continuous_info
        ]
        daily_dtos = {
            ym: DailyMonthDetail(
                values=detail.values,
                missing_days=detail.missing_days,
                top_n=detail.top_n,
            )
            for ym, detail in daily_info.items()
        }
        aux_dtos = [
            AuxMetricPoint(
                year=a.year,
                month=a.month,
                top_n_avg=a.top_n_avg,
                valid_days=a.valid_days,
            )
            for a in aux_info
        ]
        annual_dtos = [
            AnnualSummary(
                year=a.year,
                complete_months=a.complete_months,
                annual_kwh=a.annual_kwh,
                yoy_ratio=a.yoy_ratio,
            )
            for a in annual_info
        ]

        return AnalysisResult(
            status="partial" if excluded_count > 0 else "ok",
            files=validations,
            meta=meta,
            years=years,
            monthly=monthly_dtos,
            baseline=baseline_dtos,
            excluded_months=excluded_dtos,
            continuous=continuous_dtos,
            daily=daily_dtos,
            aux_metric=aux_dtos,
            annual=annual_dtos,
            error_summary=None,
        )
