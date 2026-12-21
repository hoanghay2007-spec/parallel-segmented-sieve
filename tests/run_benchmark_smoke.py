#!/usr/bin/env python3
"""Idempotent CTest smoke harness using a fresh temporary output directory."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("benchmark", "analyze"), required=True)
    parser.add_argument("--executable", type=Path, required=True)
    parser.add_argument("--analyzer", type=Path)
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="segmented_sieve_ctest_") as temp:
        root = Path(temp)
        csv_path = root / "benchmark_smoke.csv"
        subprocess.run([
            str(args.executable), str(csv_path),
            "2", "1024", "static", "1", "1", "--smoke",
        ], check=True)
        if not csv_path.is_file() or csv_path.stat().st_size == 0:
            raise RuntimeError("Benchmark did not produce a non-empty CSV.")

        if args.mode == "analyze":
            if args.analyzer is None:
                raise ValueError("--analyzer is required in analyze mode")
            subprocess.run([
                sys.executable, str(args.analyzer), str(csv_path),
                "--min-repeats", "1", "--allow-missing-metadata",
                "--output-dir", str(root / "analysis"),
            ], check=True)
            if not (root / "analysis" / "speedup.csv").is_file():
                raise RuntimeError("Analyzer did not produce speedup.csv.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
