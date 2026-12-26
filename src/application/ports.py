"""汎用 CSV 解析・結合のための抽象ポート定義（依存性逆転境界）."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from src.application.dto import FileValidationResult, RawFileInput
from src.domain.models import HourlyRecord


@dataclass(frozen=True)
class CsvSchemaConfig:
    """汎用 CSV 解析器へ注入するスキーマ設定.

    別プロジェクトへ流用する際は、この設定オブジェクトを差し替えるだけで
    列名・日時書式・文字コードを変更できる。

    Attributes:
        datetime_col: 日時列のヘッダ名。
        value_col: 数値列のヘッダ名。
        datetime_format: 日時パース用の `strftime` 書式文字列。
        encoding: デコード文字コード（既定 `utf-8-sig`）。
        allow_negative: 負の値を許容するか（既定 `False`）。
    """

    datetime_col: str = "データ日時"
    value_col: str = "発電量(kwh)"
    datetime_format: str = "%Y/%m/%d %H:%M"
    encoding: str = "utf-8-sig"
    allow_negative: bool = False


@dataclass(frozen=True)
class ParsedFileData:
    """1 ファイル分の検証結果と抽出済みレコード.

    Attributes:
        validation: ファイル単位の検証結果。
        records: 検証正常時に抽出された 1 時間値レコード一覧（除外時は空リスト）。
    """

    validation: FileValidationResult
    records: list[HourlyRecord]


class CsvParserPort(Protocol):
    """1 ファイル分の生バイト列を検証・パースする抽象ポート."""

    def parse(self, raw_file: RawFileInput) -> ParsedFileData:
        """生ファイル入力を検証し、レコード一覧を返す.

        Args:
            raw_file: ファイル名と生バイト列。

        Returns:
            検証結果と抽出レコードを含む `ParsedFileData`。
        """
        ...


class TimeSeriesMergerPort(Protocol):
    """複数ファイルのパース済みレコードを結合・重複排除する抽象ポート."""

    def merge(self, parsed_files: Sequence[ParsedFileData]) -> list[HourlyRecord]:
        """正常ファイル群のレコードを結合し、日時昇順に整列して返す.

        Args:
            parsed_files: パース済みの正常ファイル一覧。

        Returns:
            重複排除・日時昇順整列済みの 1 時間値レコード一覧。
        """
        ...
