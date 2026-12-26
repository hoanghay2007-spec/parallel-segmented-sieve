#!/usr/bin/env python3
"""Analyze the 2026-12-26 segmented-sieve segment-size sweep.

Reads raw benchmark CSVs plus metadata sidecars. It excludes V2-Domain comparison
pairs from the primary analysis, computes phase statistics from the 15 raw repeats,
and calculates speedup/efficiency only for sequential/parallel variants of the
same algorithm family (V3 and Cache).
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

SEGMENT_SIZES = [1024, 4096, 8192, 16384, 32768, 65536, 131072, 1048576, 4194304]
EXPECTED_N = {1_000_000: 78_498, 10_000_000: 664_579, 100_000_000: 5_761_455}
EXCLUDED_PAIRS = {"V1 vs V2-Domain", "V2 vs V2-Domain"}
SPEEDUP_PAIRS = {
    "V3-S vs V3-P": ("V3-S", "V3-P"),
    "Cache-S vs Cache-P": ("Cache-S", "Cache-P"),
}
PHASES = ("init_ms", "compute_ms", "io_ms", "total_ms")
REQUIRED_RAW = {
    "pair", "algorithm", "execution_mode", "n", "repeat", "actual_threads",
    "requested_threads", "schedule", "output_mode", "segment_bytes",
    "init_ms", "compute_ms", "io_ms", "total_ms", "prime_count", "valid",
}


def quantile(values: list[float], p: float) -> float:
    ordered = sorted(values)
    if not ordered:
        raise ValueError("quantile of empty data")
    pos = (len(ordered) - 1) * p
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return ordered[lo]
    return ordered[lo] * (hi - pos) + ordered[hi] * (pos - lo)


def summarize(values: list[float]) -> dict[str, float | int]:
    if len(values) != 15:
        raise ValueError(f"Expected 15 repeats, got {len(values)}")
    q1, q3 = quantile(values, 0.25), quantile(values, 0.75)
    iqr = q3 - q1
    lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return {
        "median_ms": statistics.median(values),
        "min_ms": min(values),
        "max_ms": max(values),
        "q1_ms": q1,
        "q3_ms": q3,
        "iqr_ms": iqr,
        "std_ms": statistics.stdev(values),
        "repeats": len(values),
        "outlier_count_1_5_iqr": sum(v < lower or v > upper for v in values),
    }


def load_one(root: Path, segment: int) -> tuple[list[dict], dict]:
    raw_path = root / f"segment_sweep_20261226_segment_bytes-{segment}.csv"
    meta_path = root / f"segment_sweep_20261226_segment_bytes-{segment}.metadata.json"
    if not raw_path.is_file() or not meta_path.is_file():
        raise FileNotFoundError(f"Missing raw CSV or metadata for segment={segment}")

    metadata = json.loads(meta_path.read_text(encoding="utf-8"))
    if metadata.get("segment_bytes") != segment:
        raise ValueError(f"{meta_path}: segment_bytes mismatch")
    if metadata.get("repeat_count") != 15 or metadata.get("warmup_count") != 1:
        raise ValueError(f"{meta_path}: unexpected warmup/repeat count")
    if metadata.get("schedule", "").lower() != "static":
        raise ValueError(f"{meta_path}: expected Static schedule")
    if metadata.get("requested_threads") != 12 or metadata.get("output_mode") != "CountOnly":
        raise ValueError(f"{meta_path}: thread count/output mode mismatch")

    rows = []
    with raw_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = REQUIRED_RAW - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{raw_path}: missing columns {sorted(missing)}")
        for row in reader:
            if int(row["segment_bytes"]) != segment:
                raise ValueError(f"{raw_path}: row segment mismatch")
            n = int(row["n"])
            if n not in EXPECTED_N:
                raise ValueError(f"{raw_path}: unexpected N={n}")
            if int(row["repeat"]) not in range(1, 16):
                raise ValueError(f"{raw_path}: invalid repeat index")
            if int(row["valid"]) != 1:
                raise ValueError(f"{raw_path}: invalid correctness flag")
            if int(row["prime_count"]) != EXPECTED_N[n]:
                raise ValueError(f"{raw_path}: wrong prime count for N={n}")
            if row["schedule"].lower() != "static" or row["output_mode"] != "CountOnly":
                raise ValueError(f"{raw_path}: inconsistent run configuration")
            for phase in PHASES:
                value = float(row[phase])
                if not math.isfinite(value) or value < 0:
                    raise ValueError(f"{raw_path}: invalid {phase}={row[phase]}")
                row[phase] = value
            row["n"] = n
            row["repeat"] = int(row["repeat"])
            row["actual_threads"] = int(row["actual_threads"])
            row["requested_threads"] = int(row["requested_threads"])
            row["segment_bytes"] = segment
            rows.append(row)

    if len(rows) != 810:
        raise ValueError(f"{raw_path}: expected 810 rows, got {len(rows)}")
    return rows, metadata


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results-dir", type=Path, default=Path("benchmarks/results"))
    parser.add_argument("--output-dir", type=Path, default=Path("benchmarks/analysis/segment_sweep_20261226"))
    args = parser.parse_args()

    all_rows: list[dict] = []
    metadata_all = []
    for segment in SEGMENT_SIZES:
        rows, metadata = load_one(args.results_dir, segment)
        all_rows.extend(r for r in rows if r["pair"] not in EXCLUDED_PAIRS)
        metadata_all.append(metadata)

    # All nine runs must use the same executable and benchmark configuration.
    stable_fields = (
        "commit_hash", "executable_sha256", "cpu_model", "physical_cores",
        "logical_processors", "compiler", "compiler_flags", "cxx_standard",
        "build_type", "openmp_runtime", "requested_threads", "warmup_count",
        "repeat_count", "schedule", "v2_chunk_size",
        "v2_domain_blocks_per_thread", "v2_domain_chunk_blocks",
        "v3_chunk_size", "output_mode",
    )
    baseline = metadata_all[0]
    for meta in metadata_all[1:]:
        for field in stable_fields:
            if meta.get(field) != baseline.get(field):
                raise ValueError(f"Provenance mismatch in metadata field {field}")

    grouped = defaultdict(list)
    for row in all_rows:
        for phase in PHASES:
            key = (row["segment_bytes"], row["pair"], row["algorithm"],
                   row["execution_mode"], row["n"], phase)
            grouped[key].append(row[phase])

    timing_rows = []
    for key, values in sorted(grouped.items()):
        segment, pair, algorithm, mode, n, phase = key
        timing_rows.append({
            "segment_bytes": segment, "pair": pair, "algorithm": algorithm,
            "execution_mode": mode, "n": n, "metric": phase,
            **summarize(values),
        })

    # Speedup is only defined here for matched sequential/parallel variants
    # within the same family, not for cross-algorithm comparisons.
    lookup = {(r["segment_bytes"], r["pair"], r["algorithm"], r["execution_mode"],
               r["n"], r["metric"]): r for r in timing_rows}
    speedup_rows = []
    for segment in SEGMENT_SIZES:
        for pair, (seq_alg, par_alg) in SPEEDUP_PAIRS.items():
            for n in sorted(EXPECTED_N):
                for phase in ("compute_ms", "total_ms"):
                    seq = lookup.get((segment, pair, seq_alg, "Sequential", n, phase))
                    par = lookup.get((segment, pair, par_alg, "Parallel", n, phase))
                    if not seq or not par:
                        raise ValueError(f"Missing matched pair: {segment}/{pair}/{n}/{phase}")
                    speedup = seq["median_ms"] / par["median_ms"] if par["median_ms"] else math.nan
                    speedup_rows.append({
                        "segment_bytes": segment, "pair": pair, "n": n,
                        "metric": phase, "sequential_median_ms": seq["median_ms"],
                        "parallel_median_ms": par["median_ms"], "speedup": speedup,
                        "requested_threads": 12,
                        "efficiency": speedup / 12,
                    })

    args.output_dir.mkdir(parents=True, exist_ok=True)
    def write_csv(path: Path, rows: list[dict]) -> None:
        if not rows:
            raise ValueError(f"No rows to write: {path}")
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    write_csv(args.output_dir / "timing_statistics.csv", timing_rows)
    write_csv(args.output_dir / "speedup_efficiency.csv", speedup_rows)
    (args.output_dir / "provenance.json").write_text(
        json.dumps({
            "source_date": "2026-12-26",
            "segments_bytes": SEGMENT_SIZES,
            "excluded_pairs": sorted(EXCLUDED_PAIRS),
            "stable_metadata": {k: baseline.get(k) for k in stable_fields},
            "raw_rows_per_segment": 810,
            "filtered_raw_rows_per_segment": 630,
            "repeats": 15,
            "n_values": sorted(EXPECTED_N),
        }, indent=2), encoding="utf-8"
    )
    print(f"Validated {len(SEGMENT_SIZES)} segment configurations")
    print(f"Filtered raw observations: {len(all_rows)}")
    print(f"Timing-statistics rows: {len(timing_rows)}")
    print(f"Speedup/efficiency rows: {len(speedup_rows)}")
    print(f"Output: {args.output_dir}")


if __name__ == "__main__":
    main()
