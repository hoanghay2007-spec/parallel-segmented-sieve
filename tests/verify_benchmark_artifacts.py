#!/usr/bin/env python3
"""Verify raw benchmark CSV, metadata JSON and log triplets."""
from __future__ import annotations

import csv
import json
from pathlib import Path
import sys


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    result_dir = root / "benchmarks" / "results"
    csv_files = sorted(result_dir.glob("*.csv"))
    if not csv_files:
        raise RuntimeError("No benchmark raw CSV files found.")

    for csv_path in csv_files:
        stem = csv_path.with_suffix("")
        metadata_path = stem.with_suffix(".metadata.json")
        log_path = stem.with_suffix(".log")

        for required in (metadata_path, log_path):
            if not required.is_file():
                raise RuntimeError(
                    f"{csv_path.name}: missing companion file {required.name}"
                )

        with csv_path.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        if len(rows) != 630:
            raise RuntimeError(
                f"{csv_path.name}: expected 630 raw records, found {len(rows)}"
            )

        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if metadata.get("repeat_count") != 15:
            raise RuntimeError(
                f"{metadata_path.name}: repeat_count must be 15"
            )

        log_text = log_path.read_text(encoding="utf-8")
        if "Benchmark hoan tat." not in log_text:
            raise RuntimeError(
                f"{log_path.name}: benchmark completion marker missing"
            )

    print(f"Verified {len(csv_files)} CSV/JSON/log benchmark triplets.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)
