#!/usr/bin/env python3
"""Profile a structured dataset without inventing schema semantics."""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any

import pandas as pd


SUPPORTED_EXTENSIONS = {
    ".csv",
    ".tsv",
    ".json",
    ".jsonl",
    ".ndjson",
    ".xlsx",
    ".xls",
    ".parquet",
}


def _clean_scalar(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _read_text_file(path: Path) -> pd.DataFrame:
    encodings = ("utf-8-sig", "utf-8", "gb18030", "latin-1")
    last_error: Exception | None = None

    for encoding in encodings:
        try:
            if path.suffix.lower() == ".tsv":
                return pd.read_csv(
                    path,
                    sep="\t",
                    encoding=encoding,
                    low_memory=False,
                )

            sample = path.read_bytes()[:65536].decode(encoding, errors="strict")
            try:
                delimiter = csv.Sniffer().sniff(
                    sample,
                    delimiters=",;\t|",
                ).delimiter
            except csv.Error:
                delimiter = ","

            return pd.read_csv(
                path,
                sep=delimiter,
                encoding=encoding,
                low_memory=False,
            )
        except (UnicodeDecodeError, pd.errors.ParserError) as exc:
            last_error = exc

    raise ValueError(f"Could not read delimited text file: {last_error}")


def load_data(path: Path, sheet: str | int | None = None) -> pd.DataFrame:
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ValueError(f"Unsupported file type '{suffix}'. Supported: {supported}")

    if suffix in {".csv", ".tsv"}:
        return _read_text_file(path)
    if suffix in {".jsonl", ".ndjson"}:
        return pd.read_json(path, lines=True)
    if suffix == ".json":
        try:
            return pd.read_json(path)
        except ValueError:
            return pd.read_json(path, lines=True)
    if suffix in {".xlsx", ".xls"}:
        return pd.read_excel(path, sheet_name=0 if sheet is None else sheet)
    if suffix == ".parquet":
        return pd.read_parquet(path)

    raise ValueError(f"Unhandled file type: {suffix}")


def _column_summary(series: pd.Series, samples: int) -> dict[str, Any]:
    non_null = series.dropna()
    missing_count = int(series.isna().sum())
    unique_count = int(non_null.nunique(dropna=True))
    summary: dict[str, Any] = {
        "name": str(series.name),
        "dtype": str(series.dtype),
        "non_null_count": int(non_null.size),
        "missing_count": missing_count,
        "missing_pct": round(missing_count / len(series) * 100, 2) if len(series) else 0.0,
        "unique_count": unique_count,
        "sample_values": [],
    }

    if samples > 0 and len(non_null):
        values = non_null.drop_duplicates().head(samples)
        summary["sample_values"] = [
            str(_clean_scalar(value))[:160] for value in values.tolist()
        ]

    if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
        numeric = pd.to_numeric(non_null, errors="coerce")
        finite = numeric[
            numeric.map(
                lambda value: bool(pd.notna(value) and math.isfinite(value))
            )
        ]
        summary["numeric"] = {
            "finite_count": int(finite.size),
            "min": _clean_scalar(finite.min()) if len(finite) else None,
            "max": _clean_scalar(finite.max()) if len(finite) else None,
            "mean": _clean_scalar(finite.mean()) if len(finite) else None,
            "median": _clean_scalar(finite.median()) if len(finite) else None,
            "std": _clean_scalar(finite.std()) if len(finite) > 1 else None,
            "zero_count": int((finite == 0).sum()),
            "negative_count": int((finite < 0).sum()),
        }
    elif pd.api.types.is_datetime64_any_dtype(series) and len(non_null):
        summary["datetime"] = {
            "min": _clean_scalar(non_null.min()),
            "max": _clean_scalar(non_null.max()),
        }

    return summary


def _quality_warnings(
    frame: pd.DataFrame,
    column_summaries: list[dict[str, Any]],
) -> list[dict[str, str]]:
    warnings: list[dict[str, str]] = []
    rows = len(frame)

    if rows == 0:
        warnings.append(
            {
                "severity": "high",
                "code": "empty_dataset",
                "message": "The dataset has no rows.",
            }
        )

    if frame.empty and len(frame.columns):
        warnings.append(
            {
                "severity": "high",
                "code": "no_data_rows",
                "message": "Columns exist, but there are no records to analyze.",
            }
        )

    if rows:
        duplicate_count = _count_duplicate_rows(frame)
        if duplicate_count:
            warnings.append(
                {
                    "severity": "medium",
                    "code": "duplicate_rows",
                    "message": (
                        f"{duplicate_count} duplicate rows found. Confirm whether they represent "
                        "repeated events or need deduplication."
                    ),
                }
            )

    for column in column_summaries:
        name = column["name"]
        if rows and column["missing_count"] == len(frame):
            warnings.append(
                {
                    "severity": "high",
                    "code": "empty_column",
                    "message": f"Column '{name}' is entirely missing.",
                }
            )
        elif column["missing_pct"] >= 30:
            warnings.append(
                {
                    "severity": "medium",
                    "code": "high_missingness",
                    "message": (
                        f"Column '{name}' is {column['missing_pct']:.2f}% missing; "
                        "check whether missingness is meaningful or systematic."
                    ),
                }
            )

        if rows and column["non_null_count"] and column["unique_count"] == 1:
            warnings.append(
                {
                    "severity": "low",
                    "code": "constant_column",
                    "message": f"Column '{name}' contains only one non-null value.",
                }
            )

    return warnings


def _count_duplicate_rows(frame: pd.DataFrame) -> int:
    try:
        return int(frame.duplicated().sum())
    except TypeError:
        return int(frame.astype(str).duplicated().sum())


def profile_data(
    path: Path,
    *,
    sheet: str | int | None = None,
    samples: int = 0,
) -> dict[str, Any]:
    frame = load_data(path, sheet=sheet)
    columns = [_column_summary(frame[column], samples) for column in frame.columns]
    total_cells = int(frame.shape[0] * frame.shape[1])
    missing_cells = int(frame.isna().sum().sum()) if total_cells else 0

    return {
        "source": str(path),
        "format": path.suffix.lower().lstrip("."),
        "sheet": sheet,
        "rows": int(frame.shape[0]),
        "columns_count": int(frame.shape[1]),
        "total_cells": total_cells,
        "missing_cells": missing_cells,
        "missing_cells_pct": round(missing_cells / total_cells * 100, 2)
        if total_cells
        else 0.0,
        "duplicate_rows": _count_duplicate_rows(frame) if len(frame) else 0,
        "warnings": _quality_warnings(frame, columns),
        "columns": columns,
    }


def _markdown_cell(value: Any) -> str:
    text = "—" if value is None else str(value)
    return text.replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def _format_column_summary(column: dict[str, Any]) -> str:
    numeric = column.get("numeric")
    datetime_summary = column.get("datetime")
    if numeric:
        return (
            f"min={numeric['min']}, median={numeric['median']}, "
            f"mean={numeric['mean']}, max={numeric['max']}"
        )
    if datetime_summary:
        return f"{datetime_summary['min']} to {datetime_summary['max']}"
    return f"{column['unique_count']} unique"


def render_markdown(profile: dict[str, Any]) -> str:
    lines = [
        f"# Data Profile: {Path(profile['source']).name}",
        "",
        f"- Rows: {profile['rows']}",
        f"- Columns: {profile['columns_count']}",
        f"- Missing cells: {profile['missing_cells']} ({profile['missing_cells_pct']:.2f}%)",
        f"- Exact duplicate rows: {profile['duplicate_rows']}",
    ]

    if profile.get("sheet") is not None:
        lines.append(f"- Sheet: {profile['sheet']}")

    lines.extend(["", "## Quality warnings", ""])
    if profile["warnings"]:
        for warning in profile["warnings"]:
            lines.append(
                f"- **{warning['severity'].upper()}** ({warning['code']}): "
                f"{warning['message']}"
            )
    else:
        lines.append(
            "- No automatic quality warnings. This does not prove the data are correct."
        )

    lines.extend(
        [
            "",
            "## Columns",
            "",
            "| Column | Type | Non-null | Missing | Unique | Summary |",
            "| --- | --- | ---: | ---: | ---: | --- |",
        ]
    )
    for column in profile["columns"]:
        lines.append(
            "| "
            + " | ".join(
                [
                    _markdown_cell(column["name"]),
                    _markdown_cell(column["dtype"]),
                    str(column["non_null_count"]),
                    f"{column['missing_count']} ({column['missing_pct']:.2f}%)",
                    str(column["unique_count"]),
                    _markdown_cell(_format_column_summary(column)),
                ]
            )
            + " |"
        )

    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Profile a structured dataset and report quality and distribution details."
        )
    )
    parser.add_argument("path", type=Path, help="Dataset path")
    parser.add_argument("--sheet", help="Worksheet name for Excel files")
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON instead of Markdown",
    )
    parser.add_argument(
        "--samples",
        type=int,
        default=0,
        metavar="N",
        help="Show up to N raw values per column; keep at 0 for sensitive data",
    )
    return parser.parse_args()


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    args = parse_args()
    if args.samples < 0:
        print("error: --samples must be zero or greater", file=sys.stderr)
        return 2
    if not args.path.is_file():
        print(f"error: file not found: {args.path}", file=sys.stderr)
        return 2

    try:
        profile = profile_data(
            args.path,
            sheet=args.sheet,
            samples=args.samples,
        )
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(profile, ensure_ascii=False, indent=2, default=_clean_scalar))
    else:
        print(render_markdown(profile))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
