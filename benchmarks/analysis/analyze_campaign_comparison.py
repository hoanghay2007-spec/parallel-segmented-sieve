#!/usr/bin/env python3
"""Analyze approved 2026-12-22 and 2026-12-26 benchmark campaigns.

Policy:
- V2 baseline, scheduling and thread scaling: 2026-12-22 only.
- Segment-size analysis: combine 2026-12-22 (16/32/64 KiB) and
  2026-12-26 (nine requested sizes), but retain campaign provenance.
- Never read 2026-12-24 artifacts.
- Never pool repeats across campaigns or claim a controlled single-factor sweep
  where schedule/chunk/compiler provenance differs.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

N_EXPECTED = {1_000_000: 78_498, 10_000_000: 664_579, 100_000_000: 5_761_455}
PHASES = ("init_ms", "compute_ms", "io_ms", "total_ms")
ROOT_22 = "campaign_20261222"
FILES_22 = {
    "baseline": "rerun_20261222_final",
    "schedule_static": "rerun_20261222_schedule_schedule-static",
    "schedule_dynamic": "rerun_20261222_schedule_schedule-dynamic",
    "threads_1": "rerun_20261222_threads_threads-1",
    "threads_2": "rerun_20261222_threads_threads-2",
    "threads_4": "rerun_20261222_threads_threads-4",
    "threads_8": "rerun_20261222_threads_threads-8",
    "threads_12": "rerun_20261222_threads_threads-12",
}
SEGMENTS_22 = (16384, 32768, 65536)
SEGMENTS_26 = (1024, 4096, 8192, 16384, 32768, 65536, 131072, 1048576, 4194304)
REQUIRED = {"pair", "algorithm", "execution_mode", "n", "repeat", "actual_threads",
            "requested_threads", "schedule", "output_mode", "segment_bytes",
            "init_ms", "compute_ms", "io_ms", "total_ms", "prime_count", "valid"}


def quantile(xs: list[float], p: float) -> float:
    a = sorted(xs)
    pos = (len(a) - 1) * p
    lo, hi = math.floor(pos), math.ceil(pos)
    return a[lo] if lo == hi else a[lo] * (hi - pos) + a[hi] * (pos - lo)


def stats(xs: list[float]) -> dict:
    if len(xs) != 15:
        raise ValueError(f"Expected 15 repeats; got {len(xs)}")
    q1, q3 = quantile(xs, .25), quantile(xs, .75)
    return {"median_ms": statistics.median(xs), "min_ms": min(xs), "max_ms": max(xs),
            "q1_ms": q1, "q3_ms": q3, "iqr_ms": q3-q1,
            "std_ms": statistics.stdev(xs), "repeats": len(xs)}


def read_dataset(results: Path, stem: str, campaign: str, segment: int | None = None) -> tuple[list[dict], dict]:
    folder = results / ROOT_22 if campaign == "2026-12-22" else results
    csv_path = folder / f"{stem}.csv"
    meta_path = folder / f"{stem}.metadata.json"
    if not csv_path.exists() or not meta_path.exists():
        raise FileNotFoundError(f"Missing source CSV/metadata: {csv_path}")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if meta.get("repeat_count") != 15 or meta.get("warmup_count") != 1:
        raise ValueError(f"{meta_path}: expected 1 warmup and 15 repeats")
    rows = []
    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = REQUIRED - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{csv_path}: missing columns {sorted(missing)}")
        for r in reader:
            n = int(r["n"])
            if n not in N_EXPECTED or int(r["prime_count"]) != N_EXPECTED[n] or int(r["valid"]) != 1:
                raise ValueError(f"{csv_path}: correctness/N validation failed")
            if int(r["repeat"]) not in range(1, 16):
                raise ValueError(f"{csv_path}: invalid repeat index")
            for phase in PHASES:
                x = float(r[phase])
                if not math.isfinite(x) or x < 0:
                    raise ValueError(f"{csv_path}: invalid {phase}")
                r[phase] = x
            r.update(n=n, repeat=int(r["repeat"]), actual_threads=int(r["actual_threads"]),
                     requested_threads=int(r["requested_threads"]),
                     segment_bytes=int(r["segment_bytes"]), campaign=campaign,
                     source_file=csv_path.name, source_commit=meta.get("commit_hash", "unknown"))
            rows.append(r)
    expected_rows = 630 if campaign == "2026-12-22" else 810
    if len(rows) != expected_rows:
        raise ValueError(f"{csv_path}: expected {expected_rows} rows, got {len(rows)}")
    repeat_keys = defaultdict(list)
    for row in rows:
        repeat_keys[(row["pair"], row["algorithm"], row["execution_mode"], row["n"])].append(row["repeat"])
    for key, repeats in repeat_keys.items():
        if sorted(repeats) != list(range(1, 16)):
            raise ValueError(f"{csv_path}: incomplete/duplicate repeats for {key}: {sorted(repeats)}")
    if segment is not None and (meta.get("segment_bytes") != segment or any(r["segment_bytes"] != segment for r in rows)):
        raise ValueError(f"{csv_path}: segment size mismatch")
    return rows, meta


def v2_summary(rows: list[dict], group_field: str) -> list[dict]:
    groups = defaultdict(list)
    for r in rows:
        if r["algorithm"] != "V2" or r["pair"] != "V1 vs V2":
            continue
        groups[(r[group_field], r["n"], r["execution_mode"])].append(r)
    out = []
    for (group, n, mode), rs in sorted(groups.items(), key=lambda x: str(x[0])):
        # One record per algorithm/N/mode/repeat; reject accidental duplicates.
        for phase in PHASES:
            values = [r[phase] for r in rs]
            out.append({"group": group, "n": n, "algorithm": "V2",
                        "execution_mode": mode, "metric": phase, **stats(values),
                        "requested_threads": sorted({r["requested_threads"] for r in rs}),
                        "actual_threads": sorted({r["actual_threads"] for r in rs}),
                        "schedule": sorted({r["schedule"] for r in rs})})
    return out


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        raise ValueError(f"No rows to write: {path}")
    keys = list(rows[0])
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-dir", type=Path, default=Path("benchmarks/results"))
    ap.add_argument("--output-dir", type=Path, default=Path("benchmarks/analysis/campaign_comparison"))
    args = ap.parse_args()
    rows_by_key, metas = {}, {}

    # The canonical V2 baseline is exclusively the 22-Dec final campaign.
    for key, stem in FILES_22.items():
        rows_by_key[key], metas[key] = read_dataset(args.results_dir, stem, "2026-12-22")
    baseline_rows = rows_by_key["baseline"]
    baseline_v2 = [r for r in baseline_rows if r["algorithm"] == "V2"]
    if not baseline_v2:
        raise ValueError("V2 baseline contains no V2 rows")

    schedule_rows = rows_by_key["schedule_static"] + rows_by_key["schedule_dynamic"]
    schedule_summary = v2_summary(schedule_rows, "schedule")
    thread_rows = []
    for key, rs in rows_by_key.items():
        if key.startswith("threads_"):
            thread_rows.extend(rs)
    thread_summary = v2_summary(thread_rows, "requested_threads")
    # Matched V2 scaling: 1-thread V2 is the baseline; use actual team size
    # for efficiency because requested and actual OpenMP team sizes can differ.
    thread_lookup = {(r["group"], r["n"], r["execution_mode"], r["metric"]): r
                     for r in thread_summary}
    scaling_rows = []
    for n in sorted(N_EXPECTED):
        for mode in ("Parallel",):
            for phase in ("compute_ms", "total_ms"):
                base = thread_lookup.get((1, n, mode, phase))
                if base is None:
                    raise ValueError(f"Missing 1-thread V2 baseline for N={n}, {phase}")
                for item in [r for r in thread_summary if r["n"] == n and
                             r["execution_mode"] == mode and r["metric"] == phase]:
                    actual = item["actual_threads"]
                    if len(actual) != 1 or actual[0] < 1:
                        raise ValueError(f"Ambiguous actual thread count: {actual}")
                    p = actual[0]
                    speedup = base["median_ms"] / item["median_ms"]
                    scaling_rows.append({"n": n, "requested_threads": item["group"],
                                         "actual_threads": p, "metric": phase,
                                         "baseline_1t_median_ms": base["median_ms"],
                                         "parallel_median_ms": item["median_ms"],
                                         "speedup": speedup, "efficiency": speedup / p})

    # Segment-size observations: keep 22-Dec and 26-Dec as separate campaigns.
    segment_rows = []
    segment_meta = []
    for size in SEGMENTS_22:
        stem = f"rerun_20261222_segment_segment_bytes-{size}"
        rs, meta = read_dataset(args.results_dir, stem, "2026-12-22", size)
        segment_rows.extend(rs)
        segment_meta.append({"campaign": "2026-12-22", "segment_bytes": size,
                             "commit_hash": meta.get("commit_hash"), "schedule": meta.get("schedule"),
                             "v2_chunk_size": meta.get("v2_chunk_size"), "v3_chunk_size": meta.get("v3_chunk_size")})
    for size in SEGMENTS_26:
        stem = f"segment_sweep_20261226_segment_bytes-{size}"
        rs, meta = read_dataset(args.results_dir, stem, "2026-12-26", size)
        segment_rows.extend(rs)
        segment_meta.append({"campaign": "2026-12-26", "segment_bytes": size,
                             "commit_hash": meta.get("commit_hash"), "schedule": meta.get("schedule"),
                             "v2_chunk_size": meta.get("v2_chunk_size"), "v3_chunk_size": meta.get("v3_chunk_size")})

    # Preserve campaign-level summaries; never combine repeat samples across dates.
    seg_groups = defaultdict(list)
    for r in segment_rows:
        if r["algorithm"] in {"V2", "V3-S", "V3-P", "Cache-S", "Cache-P"}:
            seg_groups[(r["campaign"], r["segment_bytes"], r["pair"], r["algorithm"], r["n"], r["execution_mode"])].append(r)
    segment_summary = []
    for (campaign, size, pair, alg, n, mode), rs in sorted(seg_groups.items()):
        for phase in PHASES:
            segment_summary.append({"campaign": campaign, "segment_bytes": size, "pair": pair, "algorithm": alg,
                                    "n": n, "execution_mode": mode, "metric": phase, **stats([r[phase] for r in rs]),
                                    "schedule": sorted({r["schedule"] for r in rs}),
                                    "source_commits": sorted({r["source_commit"] for r in rs})})

    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(args.output_dir / "v2_scheduling_20261222.csv", schedule_summary)
    write_csv(args.output_dir / "v2_thread_scaling_20261222.csv", thread_summary)
    write_csv(args.output_dir / "v2_thread_scaling_speedup_efficiency_20261222.csv", scaling_rows)
    write_csv(args.output_dir / "segment_size_campaigns_20261222_20261226.csv", segment_summary)
    (args.output_dir / "provenance.json").write_text(json.dumps({
        "v2_baseline": {"campaign": "2026-12-22", "source": FILES_22["baseline"],
                        "commit_hash": metas["baseline"].get("commit_hash")},
        "scheduling": {"campaign": "2026-12-22", "files": [FILES_22["schedule_static"], FILES_22["schedule_dynamic"]]},
        "thread_scaling": {"campaign": "2026-12-22", "requested_threads": [1, 2, 4, 8, 12]},
        "segment_size": {"campaigns": ["2026-12-22", "2026-12-26"],
                         "segment_sizes_bytes": sorted(set(SEGMENTS_22 + SEGMENTS_26)),
                         "campaign_metadata": segment_meta,
                         "interpretation": "Separate campaigns; do not pool repeats or attribute cross-campaign differences solely to segment size."},
        "excluded_campaign": "2026-12-24",
        "n_values": sorted(N_EXPECTED), "warmup_count": 1, "repeats": 15,
        "timing_phases": list(PHASES)
    }, indent=2), encoding="utf-8")
    print(f"V2 baseline rows: {len(baseline_v2)}")
    print(f"Scheduling summary rows: {len(schedule_summary)}")
    print(f"Thread-scaling summary rows: {len(thread_summary)}")
    print(f"Segment summary rows: {len(segment_summary)}")
    print(f"Output: {args.output_dir}")


if __name__ == "__main__":
    main()
