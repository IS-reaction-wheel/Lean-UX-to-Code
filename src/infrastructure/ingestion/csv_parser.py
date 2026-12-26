"""pandas を用いた汎用 CSV 検証・パース実装."""

from __future__ import annotations

import io
from datetime import datetime

import pandas as pd

from src.application.dto import FileValidationResult, RawFileInput
from src.application.ports import CsvSchemaConfig, ParsedFileData
from src.domain.models import HourlyRecord


class PandasCsvParser:
    """スキーマ設定に基づき単一 CSV ファイルを検証・パースする実装.

    `CsvParserPort` を満たす。列名・日時書式・文字コードは `CsvSchemaConfig` で
    外部注入でき、別プロジェクトへそのまま流用可能。
    """

    def __init__(self, schema: CsvSchemaConfig | None = None) -> None:
        """スキーマ設定を指定してパーサを初期化する.

        Args:
            schema: CSV スキーマ設定。省略時はデフォルト設定を使用する。
        """
        self._schema = schema or CsvSchemaConfig()

    @staticmethod
    def _excluded(name: str, cause: str, fix: str) -> ParsedFileData:
        """除外結果の `ParsedFileData` を生成する.

        Args:
            name: ファイル名。
            cause: 除外原因。
            fix: 対処方法。

        Returns:
            `status="excluded"` の `ParsedFileData`。
        """
        return ParsedFileData(
            validation=FileValidationResult(
                name=name,
                status="excluded",
                cause=cause,
                fix=fix,
            ),
            records=[],
        )

    def parse(self, raw_file: RawFileInput) -> ParsedFileData:
        """1 ファイル分の生バイト列を検証し、`HourlyRecord` リストへ変換する.

        Args:
            raw_file: ファイル名と生バイト列。

        Returns:
            検証結果と抽出済みレコード。
        """
        name = raw_file.name
        if not name.lower().endswith(".csv"):
            return self._excluded(
                name=name,
                cause="CSV 以外のファイル形式です",
                fix="拡張子が .csv のファイルを選択してください",
            )

        if not raw_file.content:
            return self._excluded(
                name=name,
                cause="データが存在しない空のファイルです（0 バイト）",
                fix="データが含まれる CSV ファイルを指定してください",
            )

        try:
            text = raw_file.content.decode(self._schema.encoding)
        except UnicodeDecodeError:
            return self._excluded(
                name=name,
                cause="文字コードが不正です（UTF-8 として読み込めません）",
                fix="スマホアプリから出力した元の CSV（UTF-8 / BOM 付き）を使用してください",
            )

        try:
            df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
        except (pd.errors.EmptyDataError, pd.errors.ParserError, ValueError):
            return self._excluded(
                name=name,
                cause="CSV 形式が不正で解析できません",
                fix="破損や手動編集のない元の CSV ファイルを指定してください",
            )

        df.columns = pd.Index([str(col).strip() for col in df.columns])
        required = (self._schema.datetime_col, self._schema.value_col)
        missing_cols = [col for col in required if col not in df.columns]
        if missing_cols:
            return self._excluded(
                name=name,
                cause=f"必須列が不足しています（不足列: {', '.join(missing_cols)}）",
                fix="所定のフォーマットで出力された CSV ファイルか確認してください",
            )

        if len(df) == 0:
            return self._excluded(
                name=name,
                cause="ヘッダのみでデータ行が存在しません",
                fix="データが含まれる CSV ファイルを指定してください",
            )

        dt_raw = df[self._schema.datetime_col].astype(str).str.strip()
        dt_parsed = pd.to_datetime(
            dt_raw,
            format=self._schema.datetime_format,
            errors="coerce",
        )
        if bool(dt_parsed.isna().any()):
            return self._excluded(
                name=name,
                cause="日時形式が不正な行が含まれています（想定形式: YYYY/MM/DD HH:MM）",
                fix="手動編集されていない元の CSV ファイルを使用してください",
            )

        val_raw = df[self._schema.value_col].astype(str).str.strip()
        val_parsed = pd.to_numeric(val_raw, errors="coerce")
        if bool(val_parsed.isna().any()):
            return self._excluded(
                name=name,
                cause="数値に変換できない値または欠損（NaN）が含まれています",
                fix="破損や空欄のない元の CSV ファイルを使用してください",
            )

        if (not self._schema.allow_negative) and bool((val_parsed < 0).any()):
            return self._excluded(
                name=name,
                cause="負の数値が含まれています",
                fix="正常な計測データの CSV ファイルを使用してください",
            )

        timestamps: list[datetime] = [ts.to_pydatetime() for ts in dt_parsed]
        values: list[float] = [float(v) for v in val_parsed.tolist()]
        records = [
            HourlyRecord(timestamp=ts, kwh=val) for ts, val in zip(timestamps, values, strict=True)
        ]

        return ParsedFileData(
            validation=FileValidationResult(name=name, status="ok"),
            records=records,
        )
