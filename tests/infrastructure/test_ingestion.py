"""Infrastructure 層（汎用 CSV 検証・結合）の単体テスト."""

from __future__ import annotations

from datetime import datetime

import pytest

from src.application.dto import RawFileInput
from src.domain.models import HourlyRecord
from src.infrastructure.ingestion.csv_parser import PandasCsvParser
from src.infrastructure.ingestion.time_series_merger import LastWinsTimeSeriesMerger
from tests.conftest import make_month_records, records_to_csv_bytes


def test_parser_accepts_utf8_bom_and_plain_utf8() -> None:
    """UTF-8 BOM 付き・BOM なしの正常 CSV を正しくパースできる."""
    parser = PandasCsvParser()
    recs = make_month_records(2024, 1, end_day=1, hourly_kwh=2.5)

    for with_bom in (True, False):
        raw = RawFileInput(
            name="dataOutput_2024.csv",
            content=records_to_csv_bytes(recs, with_bom=with_bom),
        )
        parsed = parser.parse(raw)
        assert parsed.validation.status == "ok"
        assert len(parsed.records) == 24
        assert parsed.records[0].kwh == pytest.approx(2.5)


@pytest.mark.parametrize(
    ("filename", "content", "expected_cause_keyword"),
    [
        ("notes.txt", b"hello", "CSV 以外"),
        ("sheet.xlsx", b"PK\x03\x04", "CSV 以外"),
        ("empty.csv", b"", "空"),
        (
            "shiftjis.csv",
            "データ日時,発電量(kwh)\n2024/01/01 00:00,1.0\n".encode("cp932"),
            "文字コード",
        ),
        ("missing_col.csv", "日時,売電量\n2024/01/01 00:00,1.0\n".encode("utf-8-sig"), "必須列"),
        ("header_only.csv", "データ日時,発電量(kwh)\n".encode("utf-8-sig"), "ヘッダのみ"),
        (
            "bad_dt.csv",
            "データ日時,発電量(kwh)\n2024-01-01 00:00,1.0\n".encode("utf-8-sig"),
            "日時形式",
        ),
        (
            "bad_num.csv",
            "データ日時,発電量(kwh)\n2024/01/01 00:00,abc\n".encode("utf-8-sig"),
            "数値",
        ),
        (
            "nan_val.csv",
            "データ日時,発電量(kwh)\n2024/01/01 00:00,\n".encode("utf-8-sig"),
            "数値",
        ),
        (
            "neg_val.csv",
            "データ日時,発電量(kwh)\n2024/01/01 00:00,-0.5\n".encode("utf-8-sig"),
            "負",
        ),
    ],
)
def test_parser_rejects_invalid_files(
    filename: str,
    content: bytes,
    expected_cause_keyword: str,
) -> None:
    """各種異常ファイルを除外し、原因と対処を返す."""
    parser = PandasCsvParser()
    parsed = parser.parse(RawFileInput(name=filename, content=content))

    assert parsed.validation.status == "excluded"
    assert parsed.validation.cause is not None
    assert expected_cause_keyword in parsed.validation.cause
    assert parsed.validation.fix is not None
    assert parsed.records == []


def test_merger_is_order_invariant_and_last_filename_wins() -> None:
    """投入順を逆転してもファイル名昇順・後勝ちで同一の結合結果となる."""
    parser = PandasCsvParser()
    merger = LastWinsTimeSeriesMerger()

    ts_shared = datetime(2024, 1, 1, 12, 0)
    file_a = parser.parse(
        RawFileInput(
            name="dataOutput_2024_a.csv",
            content=records_to_csv_bytes(
                [
                    HourlyRecord(timestamp=datetime(2024, 1, 1, 13, 0), kwh=3.0),
                    HourlyRecord(timestamp=ts_shared, kwh=1.0),
                ]
            ),
        )
    )
    file_b = parser.parse(
        RawFileInput(
            name="dataOutput_2024_b.csv",
            content=records_to_csv_bytes(
                [
                    HourlyRecord(timestamp=ts_shared, kwh=9.9),
                    HourlyRecord(timestamp=datetime(2025, 1, 1, 0, 0), kwh=5.0),
                ]
            ),
        )
    )

    merged_ab = merger.merge([file_a, file_b])
    merged_ba = merger.merge([file_b, file_a])

    assert merged_ab == merged_ba
    assert [r.timestamp for r in merged_ab] == [
        datetime(2024, 1, 1, 12, 0),
        datetime(2024, 1, 1, 13, 0),
        datetime(2025, 1, 1, 0, 0),
    ]
    # ファイル名昇順で後ろの file_b が勝つ
    assert merged_ab[0].kwh == pytest.approx(9.9)
