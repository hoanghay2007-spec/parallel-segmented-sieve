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
    parser.add_argument(
        "--mode",
        choices=("benchmark", "analyze", "reject-legacy"),
        required=True,
    )
    parser.add_argument("--executable", type=Path, required=True)
    parser.add_argument("--analyzer", type=Path)
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="segmented_sieve_ctest_") as temp:
        root = Path(temp)
        csv_path = root / "benchmark_smoke.csv"
        if args.mode == "reject-legacy":
            csv_path.write_text(
                "num_threads,n,repeat,total_ms\n"
                "4,10000,1,1.0\n",
                encoding="utf-8",
            )
            if args.analyzer is None:
                raise ValueError("--analyzer is required in reject-legacy mode")
            result = subprocess.run([
                sys.executable, str(args.analyzer), str(csv_path),
            ], capture_output=True, text=True)
            if result.returncode == 0:
                raise RuntimeError(
                    "Legacy/ambiguous CSV was accepted by the analyzer."
                )
            if "CSV schema mismatch" not in result.stderr:
                raise RuntimeError(
                    "Analyzer rejected legacy CSV for the wrong reason."
                )
            return 0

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
            speedup_path = root / "analysis" / "speedup.csv"
            if not speedup_path.is_file():
                raise RuntimeError("Analyzer did not produce speedup.csv.")
            import pandas as pd

            speedups = pd.read_csv(speedup_path)
            v1_v2_domain = speedups[
                speedups["pair"] == "V1 vs V2-Domain"
            ]
            if v1_v2_domain.empty:
                raise RuntimeError("Analyzer omitted V1 vs V2-Domain.")
            if v1_v2_domain[
                ["compute_speedup", "total_speedup",
                 "compute_efficiency", "total_efficiency"]
            ].notna().any().any():
                raise RuntimeError(
                    "V1 vs V2-Domain must not report Parallel Speedup/Efficiency."
                )
            v1_v2 = speedups[speedups["pair"] == "V1 vs V2"]
            if v1_v2.empty:
                raise RuntimeError("Analyzer omitted V1 vs V2.")
            if v1_v2[
                ["compute_speedup", "total_speedup",
                 "compute_efficiency", "total_efficiency"]
            ].notna().any().any():
                raise RuntimeError(
                    "V1 vs V2 must not report Parallel Speedup/Efficiency."
                )

            invalid_compute_pairs = {
                "V1 vs V2",
                "V1 vs V2-Domain",
                "V1 vs V3-S",
                "V1 vs V3-P",
            }
            for pair in invalid_compute_pairs:
                rows = speedups[speedups["pair"] == pair]
                if rows.empty:
                    raise RuntimeError(f"Analyzer omitted {pair}.")
                if rows[["compute_ratio", "paired_compute_ratio_median",
                         "paired_compute_ratio_iqr"]].notna().any().any():
                    raise RuntimeError(
                        f"{pair} has incompatible Init/Compute boundaries; "
                        "Compute ratios must be null."
                    )
                if rows["total_ratio"].isna().any():
                    raise RuntimeError(f"{pair} must retain end-to-end total_ratio.")

            for pair in invalid_compute_pairs:
                token = pair.replace(" ", "_")
                if list((root / "analysis").glob(f"compute_ratio_{token}_*.png")):
                    raise RuntimeError(f"Analyzer generated an invalid Compute ratio chart for {pair}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
