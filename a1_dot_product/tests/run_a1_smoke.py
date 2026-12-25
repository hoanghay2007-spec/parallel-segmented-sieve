#!/usr/bin/env python3
"""Idempotent CTest smoke harness for A1 Dot Product using TemporaryDirectory."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
import subprocess
import sys
import tempfile


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mode",
        choices=("benchmark", "analyze"),
        required=True,
    )
    parser.add_argument("--executable", type=Path, required=True)
    parser.add_argument("--analyzer", type=Path)
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="a1_dot_product_ctest_") as temp:
        root = Path(temp)
        csv_path = root / "a1_smoke.csv"

        subprocess.run(
            [
                str(args.executable),
                "--benchmark",
                str(csv_path),
                "2",
                "static",
                "0",
                "1",
                "--smoke",
            ],
            check=True,
        )

        if not csv_path.is_file() or csv_path.stat().st_size == 0:
            raise RuntimeError("A1 smoke benchmark did not produce a non-empty CSV.")

        with csv_path.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))

        # Smoke mode runs 2 sizes x 1 repeat x 2 algorithms = 4 rows.
        if len(rows) != 4:
            raise RuntimeError(f"Expected 4 smoke rows, found {len(rows)}")
        if any(row.get("valid") != "1" for row in rows):
            raise RuntimeError("A1 smoke CSV contains invalid records.")

        if args.mode == "analyze":
            if args.analyzer is None:
                raise ValueError("--analyzer is required in analyze mode")
            out_dir = root / "analysis"
            subprocess.run(
                [
                    sys.executable,
                    str(args.analyzer),
                    str(csv_path),
                    "--min-repeats",
                    "1",
                    "--allow-missing-metadata",
                    "--output-dir",
                    str(out_dir),
                ],
                check=True,
            )
            if not (out_dir / "a1_speedup.csv").is_file():
                raise RuntimeError("A1 analyzer did not produce a1_speedup.csv.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())