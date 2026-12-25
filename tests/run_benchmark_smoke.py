#!/usr/bin/env python3
"""Idempotent CTest smoke harness using a fresh temporary output directory."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mode",
        choices=("benchmark", "analyze", "reject-legacy", "metadata-invalid"),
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

        if args.mode == "metadata-invalid":
            if args.analyzer is None:
                raise ValueError("--analyzer is required in metadata-invalid mode")
            import pandas as pd

            frame = pd.read_csv(csv_path)
            metadata = {
                "timestamp_utc": "not-a-timestamp",
                "commit_hash": "0123456789abcdef0123456789abcdef01234567",
                "git_branch": "ci-smoke",
                "os": "CI",
                "cpu_model": "CI runner",
                "physical_cores": 2,
                "logical_processors": 2,
                "ram_bytes": 1024,
                "compiler": "unknown",
                "compiler_flags": "unknown",
                "cxx_standard": "C++17",
                "build_type": "Release",
                "openmp_runtime": "unknown",
                "openmp_runtime_version": "unknown",
                "omp_num_threads_env": "unset",
                "omp_dynamic_env": "FALSE",
                "requested_threads": int(frame.requested_threads.iloc[0]),
                "actual_threads_observed": sorted(frame.actual_threads.unique().astype(int).tolist()),
                "warmup_count": 0,
                "repeat_count": int(frame.repeat.nunique()),
                "executable_sha256": hashlib.sha256(b"ci-smoke").hexdigest(),
                "executable_size_bytes": 7,
            }
            if "v2_domain_blocks_per_thread" in frame.columns:
                for field in ("v2_domain_blocks_per_thread", "v2_domain_chunk_blocks"):
                    metadata[field] = int(frame[field].iloc[0])
            csv_path.with_suffix(".metadata.json").write_text(
                json.dumps(metadata), encoding="utf-8"
            )
            result = subprocess.run([
                sys.executable, str(args.analyzer), str(csv_path),
                "--min-repeats", "1", "--output-dir", str(root / "invalid-analysis"),
            ], capture_output=True, text=True)
            if result.returncode == 0 or "timestamp_utc must be ISO-8601" not in result.stderr:
                raise RuntimeError(
                    "Analyzer did not reject malformed timestamp metadata for the expected reason. "
                    f"stdout={result.stdout!r}; stderr={result.stderr!r}"
                )
            return 0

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
                    "V1 vs V2-Domain must not report Compute/Total Speedup."
                )
            required_algorithm_metrics = [
                "algorithm_speedup", "algorithm_efficiency",
                "baseline_algorithm_median_ms", "candidate_algorithm_median_ms",
                "paired_algorithm_ratio_median", "paired_algorithm_ratio_iqr",
            ]
            if v1_v2_domain[required_algorithm_metrics].isna().any().any():
                raise RuntimeError(
                    "V1 vs V2-Domain must report finite Algorithm-level metrics."
                )
            expected_efficiency = (
                v1_v2_domain["algorithm_speedup"]
                / v1_v2_domain["candidate_actual_threads"]
            )
            if not (
                (v1_v2_domain["algorithm_efficiency"] - expected_efficiency).abs()
                < 1e-12
            ).all():
                raise RuntimeError("Algorithm-level Efficiency must use actual_threads.")
            if not (
                (v1_v2_domain["algorithm_speedup"]
                 - v1_v2_domain["baseline_algorithm_median_ms"]
                   / v1_v2_domain["candidate_algorithm_median_ms"]).abs()
                < 1e-12
            ).all():
                raise RuntimeError("Algorithm-level Speedup formula is incorrect.")
            algorithm_stats = pd.read_csv(
                root / "analysis" / "timing_statistics.csv"
            )
            if "algorithm_ms" not in set(algorithm_stats["metric"]):
                raise RuntimeError("Analyzer omitted algorithm_ms statistics.")
            if not list((root / "analysis" / "ratios_speedup").glob(
                "algorithm_speedup_V1_vs_V2-Domain_*.png"
            )):
                raise RuntimeError("Analyzer omitted Algorithm-level Speedup chart.")
            if not list((root / "analysis" / "efficiency").glob(
                "algorithm_efficiency_V1_vs_V2-Domain_*.png"
            )):
                raise RuntimeError("Analyzer omitted Algorithm-level Efficiency chart.")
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
