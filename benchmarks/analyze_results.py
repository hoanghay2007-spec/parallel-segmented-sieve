"""Tính thống kê, speedup và efficiency từ một file CSV của run_benchmarks.py.

Ví dụ:
    python benchmarks/analyze_results.py benchmarks/results/benchmark_<...>.csv

Chỉ nhận một file mỗi lần vì số liệu so sánh với nhau phải cùng máy đo.
"""

import argparse
import csv
import statistics
import sys
from collections import defaultdict
from pathlib import Path

from run_benchmarks import Config

SUMMARY_FIELDS = [
    "variant", "N", "threads", "segment_bytes", "schedule", "chunk_size",
    "output_mode", "runs", "init_median_ms", "compute_median_ms",
    "io_median_ms", "total_median_ms", "total_min_ms", "total_max_ms",
    "total_iqr_ms", "speedup_vs_v1", "efficiency_vs_v1", "speedup_vs_v3s",
    "efficiency_vs_v3s",
]


def load(path):
    """Gom các lần đo theo cấu hình; chỉ giữ lần đo có kết quả đúng."""
    groups = defaultdict(list)
    skipped = 0
    with open(path, newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            if row["correctness"] != "pass":
                skipped += 1
                continue
            config = Config(
                row["variant"], int(row["N"]), int(row["threads"]),
                int(row["segment_bytes"]) if row["segment_bytes"] else None,
                row["schedule"] or None,
                int(row["chunk_size"]) if row["chunk_size"] else None,
                row["output_mode"])
            groups[config].append(row)
    if skipped:
        print(f"warning: skipped {skipped} rows without correctness=pass",
              file=sys.stderr)
    return groups


def summarize(groups):
    """Trả về {Config: thống kê}. Speedup dùng median của total_ms."""
    summary = {}
    for config, rows in groups.items():
        total = [float(r["total_ms"]) for r in rows]
        iqr = None
        if len(total) >= 2:
            q1, _, q3 = statistics.quantiles(total, n=4, method="inclusive")
            iqr = q3 - q1
        summary[config] = {
            "runs": len(rows),
            "init_median_ms": statistics.median(float(r["init_ms"]) for r in rows),
            "compute_median_ms": statistics.median(
                float(r["compute_ms"]) for r in rows),
            "io_median_ms": statistics.median(float(r["io_ms"]) for r in rows),
            "total_median_ms": statistics.median(total),
            "total_min_ms": min(total),
            "total_max_ms": max(total),
            "total_iqr_ms": iqr,
        }

    for config, stats in summary.items():
        # Baseline luôn cùng N và output mode; V3-S còn phải cùng segment size.
        baselines = {"v1": Config("v1", config.n, 1, None, None, None, config.output)}
        if config.variant == "v3p":
            baselines["v3s"] = Config("v3s", config.n, 1, config.segment_bytes,
                                      None, None, config.output)
        for name, key in baselines.items():
            if key in summary and stats["total_median_ms"] > 0:
                speedup = summary[key]["total_median_ms"] / stats["total_median_ms"]
                stats[f"speedup_vs_{name}"] = speedup
                stats[f"efficiency_vs_{name}"] = speedup / config.threads
    return summary


def main():
    parser = argparse.ArgumentParser(description="Summarize benchmark results")
    parser.add_argument("csv", type=Path)
    parser.add_argument("--out", type=Path,
                        help="default: <csv name>_summary.csv")
    args = parser.parse_args()

    summary = summarize(load(args.csv))
    if not summary:
        print("error: no valid measurements", file=sys.stderr)
        return 1
    out = args.out or args.csv.with_name(args.csv.stem + "_summary.csv")
    with out.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(SUMMARY_FIELDS)
        for config, stats in summary.items():
            values = [stats.get(field) for field in SUMMARY_FIELDS[len(config):]]
            writer.writerow([*config, *(f"{v:.4f}" if isinstance(v, float) else v
                                        for v in values)])
    print(f"Saved {out} ({len(summary)} configurations)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
