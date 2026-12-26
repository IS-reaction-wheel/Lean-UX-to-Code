"""Application 層ユースケースの単体テスト（モックポート使用）."""

from __future__ import annotations

from collections.abc import Sequence

from src.application.dto import FileValidationResult, RawFileInput
from src.application.ports import ParsedFileData
from src.application.use_cases.analyze_solar_data import AnalyzeSolarDataUseCase
from src.domain.models import HourlyRecord
from tests.conftest import make_year_records


class _StubParser:
    """テスト用のスタブ CSV パーサ."""

    def __init__(self, mapping: dict[str, ParsedFileData]) -> None:
        self._mapping = mapping

    def parse(self, raw_file: RawFileInput) -> ParsedFileData:
        return self._mapping[raw_file.name]


class _StubMerger:
    """テスト用のスタブ結合器."""

    def merge(self, parsed_files: Sequence[ParsedFileData]) -> list[HourlyRecord]:
        all_recs: list[HourlyRecord] = []
        for parsed in parsed_files:
            all_recs.extend(parsed.records)
        return sorted(all_recs, key=lambda r: r.timestamp)


def test_use_case_empty_input_returns_error() -> None:
    """入力ファイルが 0 件の場合、status='error' を返す."""
    use_case = AnalyzeSolarDataUseCase(parser=_StubParser({}), merger=_StubMerger())
    result = use_case.execute([])

    assert result.status == "error"
    assert result.meta is None
    assert result.error_summary is not None


def test_use_case_all_excluded_returns_error() -> None:
    """全ファイルが除外された場合、status='error' と除外理由一覧を返す."""
    parser = _StubParser(
        {
            "bad.csv": ParsedFileData(
                validation=FileValidationResult(
                    name="bad.csv",
                    status="excluded",
                    cause="列不足",
                    fix="確認してください",
                ),
                records=[],
            )
        }
    )
    use_case = AnalyzeSolarDataUseCase(parser=parser, merger=_StubMerger())
    result = use_case.execute([RawFileInput(name="bad.csv", content=b"invalid")])

    assert result.status == "error"
    assert result.meta is None
    assert len(result.files) == 1
    assert result.files[0].status == "excluded"


def test_use_case_partial_excluded_continues_with_valid_files() -> None:
    """一部ファイルのみ不正な場合、正常ファイルで集計続行し status='partial' を返す."""
    parser = _StubParser(
        {
            "2023.csv": ParsedFileData(
                validation=FileValidationResult(name="2023.csv", status="ok"),
                records=make_year_records(2023, hourly_kwh=1.0),
            ),
            "broken.txt": ParsedFileData(
                validation=FileValidationResult(
                    name="broken.txt",
                    status="excluded",
                    cause="CSV 以外",
                    fix=".csv を指定",
                ),
                records=[],
            ),
        }
    )
    use_case = AnalyzeSolarDataUseCase(parser=parser, merger=_StubMerger())
    result = use_case.execute(
        [
            RawFileInput(name="2023.csv", content=b"ok"),
            RawFileInput(name="broken.txt", content=b"ng"),
        ]
    )

    assert result.status == "partial"
    assert result.meta is not None
    assert result.meta.file_count == 2
    assert result.meta.valid_file_count == 1
    assert result.meta.excluded_file_count == 1
    assert result.years == [2023]
