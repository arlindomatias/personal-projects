#!/usr/bin/env python3
"""
Convert every CSV file in this script's folder to an Excel (.xlsx) file.

- The separator (",", ";", tab) is auto-detected.
- Numbers written by R/Python with "." as decimal are stored as real numbers,
  so Excel shows them correctly regardless of the system locale.
- Each output file is saved next to its CSV, with the same name.

Requirements:
    pip install pandas openpyxl

Usage:
    python csv_to_excel.py              # converts CSVs in the script's folder
    python csv_to_excel.py --round 3    # also rounds decimals to 3 places
"""

import argparse
import sys
from pathlib import Path

import pandas as pd


def read_csv_auto(path: Path) -> pd.DataFrame:
    """Read a CSV, sniffing the separator and trying common encodings."""
    for encoding in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(path, sep=None, engine="python", encoding=encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Could not decode {path.name}")


def autofit_columns(writer: pd.ExcelWriter, df: pd.DataFrame, sheet: str) -> None:
    """Adjust column widths to the content (capped at 50 characters)."""
    ws = writer.sheets[sheet]
    for i, col in enumerate(df.columns, start=1):
        values = df[col].astype(str).tolist() + [str(col)]
        width = min(max(len(v) for v in values) + 2, 50)
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = width


def convert(path: Path, decimals: int | None) -> Path:
    df = read_csv_auto(path)
    if decimals is not None:
        df = df.round(decimals)

    out = path.with_suffix(".xlsx")
    sheet = path.stem[:31]  # Excel sheet names are limited to 31 characters
    with pd.ExcelWriter(out, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=sheet)
        autofit_columns(writer, df, sheet)
        writer.sheets[sheet].freeze_panes = "A2"  # keep header visible
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert all CSVs in a folder to .xlsx")
    parser.add_argument("--round", type=int, default=None, dest="decimals",
                        help="round numeric columns to N decimal places")
    args = parser.parse_args()

    folder = Path(__file__).resolve().parent
    csv_files = sorted(folder.glob("*.csv"))

    if not csv_files:
        print(f"No CSV files found in {folder}")
        return 0

    failed = 0
    for path in csv_files:
        try:
            out = convert(path, args.decimals)
            print(f"OK    {path.name} -> {out.name}")
        except Exception as exc:  # keep going if one file fails
            failed += 1
            print(f"FAIL  {path.name}: {exc}", file=sys.stderr)

    print(f"\nDone: {len(csv_files) - failed} converted, {failed} failed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
