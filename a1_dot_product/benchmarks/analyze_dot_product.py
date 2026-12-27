#!/usr/bin/env python3
"""Analyze A1 Dot Product benchmark CSV(s): statistics, Speedup, Efficiency,
Effective Memory Bandwidth (GB/s) and matplotlib PNG charts.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


REQUIRED_COLUMNS = {
    "pair",
    "algorithm",
    "execution_mode",
    "order",
    "n",
    "repeat",
    "actual_threads",
    "requested_threads",
    "schedule",
    "chunk_size",
    "seed",
    "init_ms",
    "compute_ms",
    "io_ms",
    "total_ms",
    "dot_value",
    "abs_error",
    "rel_error",
    "valid",
}

REQUIRED_METADATA = {
    "timestamp_utc",
    "commit_hash",
    "git_branch",
    "executable_sha256",
    "os",
    "cpu_model",
    "logical_processors",
    "ram_bytes",
    "compiler",
    "compiler_flags",
    "cxx_standard",
    "build_type",
    "requested_threads",
    "actual_threads_observed",
    "warmup_count",
    "repeat_count",
    "schedule",
    "chunk_size",
}

CONFIG_COLS = ["requested_threads", "schedule", "chunk_size"]


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csvs", nargs="+", type=Path, help="One or more A1 raw CSV files.")
    p.add_argument("--output-dir", type=Path, default=Path("a1_analysis"))
    p.add_argument("--min-repeats", type=int, default=5)
    p.add_argument(
        "--allow-missing-metadata",
        action="store_true",
        help="CI-only smoke mode where metadata sidecar is omitted.",
    )
    return p.parse_args()


def validate_single_csv(csv_path: Path, min_repeats: int, allow_missing_metadata: bool) -> pd.DataFrame:
    if not csv_path.is_file():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    df = pd.read_csv(csv_path)
    missing_cols = REQUIRED_COLUMNS - set(df.columns)
    if missing_cols:
        raise ValueError(f"{csv_path.name}: CSV schema mismatch, missing {sorted(missing_cols)}")
    if df.empty:
        raise ValueError(f"{csv_path.name}: CSV is empty")
    if (df["valid"] != 1).any():
        raise ValueError(f"{csv_path.name}: contains invalid accuracy records (valid != 1)")

    counts = df.groupby(["n", "algorithm", "requested_threads", "schedule", "chunk_size"])["repeat"].nunique()
    if (counts < min_repeats).any():
        raise ValueError(f"{csv_path.name}: fewer than {min_repeats} repeats found")

    meta_path = csv_path.with_suffix(".metadata.json")
    if not meta_path.is_file():
        if not allow_missing_metadata:
            raise FileNotFoundError(f"Required metadata sidecar not found: {meta_path}")
    else:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        missing_meta = REQUIRED_METADATA - set(meta)
        if missing_meta:
            raise ValueError(f"{meta_path.name}: missing metadata fields {sorted(missing_meta)}")
        if int(meta["requested_threads"]) != int(df["requested_threads"].iloc[0]):
            raise ValueError(f"{meta_path.name}: requested_threads does not match CSV")
        if str(meta["schedule"]).lower() != str(df["schedule"].iloc[0]).lower():
            raise ValueError(f"{meta_path.name}: schedule does not match CSV")
        if int(meta["chunk_size"]) != int(df["chunk_size"].iloc[0]):
            raise ValueError(f"{meta_path.name}: chunk_size does not match CSV")
        observed = sorted({int(x) for x in df["actual_threads"].unique()})
        if sorted(int(x) for x in meta["actual_threads_observed"]) != observed:
            raise ValueError(f"{meta_path.name}: actual_threads_observed does not match CSV")

    return df


def compute_statistics(df: pd.DataFrame) -> pd.DataFrame:
    group_cols = CONFIG_COLS + ["n", "algorithm", "execution_mode"]
    rows: list[dict] = []

    for keys, grp in df.groupby(group_cols, sort=True):
        req_t, sched, chunk, n, algo, mode = keys
        n_int = int(n)
        rec: dict = {
            "requested_threads": int(req_t),
            "actual_threads": int(grp["actual_threads"].median()),
            "schedule": sched,
            "chunk_size": int(chunk),
            "n": n_int,
            "vector_pair_mib": round((16.0 * n_int) / (1024.0 * 1024.0), 3),
            "algorithm": algo,
            "execution_mode": mode,
            "repeats": int(len(grp)),
            "max_abs_error": float(grp["abs_error"].max()),
            "max_rel_error": float(grp["rel_error"].max()),
        }

        for col in ("init_ms", "compute_ms", "io_ms", "total_ms"):
            s = grp[col].astype(float)
            q1 = float(s.quantile(0.25))
            q3 = float(s.quantile(0.75))
            std_val = float(s.std(ddof=1)) if len(s) > 1 else 0.0
            rec[f"{col}_median"] = float(s.median())
            rec[f"{col}_min"] = float(s.min())
            rec[f"{col}_max"] = float(s.max())
            rec[f"{col}_q1"] = q1
            rec[f"{col}_q3"] = q3
            rec[f"{col}_iqr"] = q3 - q1
            rec[f"{col}_mean"] = float(s.mean())
            rec[f"{col}_std"] = std_val

        # Effective memory bandwidth (SI GB/s): reading 2 vectors of double (16 * N bytes).
        comp_med = rec["compute_ms_median"]
        rec["effective_bandwidth_gbps"] = (
            (16.0 * n_int) / (comp_med * 1e6) if comp_med > 0.0 else 0.0
        )
        rows.append(rec)

    return pd.DataFrame(rows).sort_values(CONFIG_COLS + ["n", "algorithm"]).reset_index(drop=True)


def compute_speedups(stats: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    for keys, grp in stats.groupby(CONFIG_COLS + ["n"], sort=True):
        req_t, sched, chunk, n = keys
        seq_rows = grp[grp["algorithm"] == "Seq"]
        omp_rows = grp[grp["algorithm"] == "OMP"]
        if seq_rows.empty or omp_rows.empty:
            continue

        seq = seq_rows.iloc[0]
        omp = omp_rows.iloc[0]
        actual_t = int(omp["actual_threads"])

        comp_speedup = (
            float(seq["compute_ms_median"]) / float(omp["compute_ms_median"])
            if float(omp["compute_ms_median"]) > 0.0
            else 0.0
        )
        total_speedup = (
            float(seq["total_ms_median"]) / float(omp["total_ms_median"])
            if float(omp["total_ms_median"]) > 0.0
            else 0.0
        )

        rows.append(
            {
                "requested_threads": int(req_t),
                "actual_threads": actual_t,
                "schedule": sched,
                "chunk_size": int(chunk),
                "n": int(n),
                "vector_pair_mib": float(seq["vector_pair_mib"]),
                "seq_init_median_ms": float(seq["init_ms_median"]),
                "omp_init_median_ms": float(omp["init_ms_median"]),
                "seq_compute_median_ms": float(seq["compute_ms_median"]),
                "omp_compute_median_ms": float(omp["compute_ms_median"]),
                "seq_total_median_ms": float(seq["total_ms_median"]),
                "omp_total_median_ms": float(omp["total_ms_median"]),
                "compute_speedup": comp_speedup,
                "compute_efficiency": comp_speedup / actual_t if actual_t > 0 else 0.0,
                "total_speedup": total_speedup,
                "total_efficiency": total_speedup / actual_t if actual_t > 0 else 0.0,
                "seq_bandwidth_gbps": float(seq["effective_bandwidth_gbps"]),
                "omp_bandwidth_gbps": float(omp["effective_bandwidth_gbps"]),
                "omp_max_rel_error": float(omp["max_rel_error"]),
            }
        )

    return pd.DataFrame(rows).sort_values(CONFIG_COLS + ["n"]).reset_index(drop=True)


def format_n_label(n: int) -> str:
    if n >= 1_000_000 and n % 1_000_000 == 0:
        return f"{n // 1_000_000}M"
    if n >= 1_000 and n % 1_000 == 0:
        return f"{n // 1_000}K"
    return str(n)


def plot_single_config(stats: pd.DataFrame, speed: pd.DataFrame, out_dir: Path) -> None:
    if speed.empty:
        return

    req_t = int(speed["requested_threads"].iloc[0])
    sched = str(speed["schedule"].iloc[0])
    chunk = int(speed["chunk_size"].iloc[0])
    n_labels = [format_n_label(int(x)) for x in speed["n"]]
    x = list(range(len(n_labels)))

    # 1. Compute time Seq vs OMP
    fig, ax = plt.subplots(figsize=(7.5, 4.6), dpi=150)
    width = 0.36
    ax.bar([i - width / 2 for i in x], speed["seq_compute_median_ms"], width=width, label="Sequential (Seq)")
    ax.bar([i + width / 2 for i in x], speed["omp_compute_median_ms"], width=width, label=f"OpenMP (T={req_t}, {sched})")
    ax.set_xticks(x)
    ax.set_xticklabels(n_labels)
    ax.set_yscale("log")
    ax.set_xlabel("Vector Length (N)")
    ax.set_ylabel("Compute Time Median (ms, log scale)")
    ax.set_title(f"A1 Dot Product: Compute Time (T={req_t}, {sched}, chunk={chunk})")
    ax.grid(axis="y", linestyle="--", alpha=0.5)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_dir / "a1_compute_time_vs_n.png")
    plt.close(fig)

    # 2. Speedup & Efficiency vs N
    fig, ax1 = plt.subplots(figsize=(7.5, 4.6), dpi=150)
    ax1.plot(x, speed["compute_speedup"], marker="o", linewidth=2, label="Compute Speedup")
    ax1.plot(x, speed["total_speedup"], marker="s", linestyle="--", linewidth=2, label="Total Speedup")
    ax1.set_xticks(x)
    ax1.set_xticklabels(n_labels)
    ax1.set_xlabel("Vector Length (N)")
    ax1.set_ylabel("Speedup (x)")
    ax1.grid(True, linestyle="--", alpha=0.5)
    ax2 = ax1.twinx()
    ax2.plot(x, speed["compute_efficiency"], marker="^", color="tab:green", linewidth=1.8, label="Compute Efficiency")
    ax2.set_ylabel("Parallel Efficiency (S / T)")
    ax2.set_ylim(0, max(1.15, float(speed["compute_efficiency"].max()) * 1.15))
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="best")
    ax1.set_title(f"A1 Dot Product: Speedup & Efficiency by N (T={req_t}, {sched})")
    fig.tight_layout()
    fig.savefig(out_dir / "a1_speedup_efficiency_vs_n.png")
    plt.close(fig)

    # 3. Effective Memory Bandwidth vs N
    fig, ax = plt.subplots(figsize=(7.5, 4.6), dpi=150)
    ax.bar([i - width / 2 for i in x], speed["seq_bandwidth_gbps"], width=width, label="Seq Effective BW")
    ax.bar([i + width / 2 for i in x], speed["omp_bandwidth_gbps"], width=width, label=f"OMP (T={req_t}) Effective BW")
    ax.set_xticks(x)
    ax.set_xticklabels(n_labels)
    ax.set_xlabel("Vector Length (N)")
    ax.set_ylabel("Effective Memory Bandwidth (GB/s)")
    ax.set_title(f"A1 Dot Product: Effective Memory Bandwidth (T={req_t}, {sched})")
    ax.grid(axis="y", linestyle="--", alpha=0.5)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_dir / "a1_memory_bandwidth_vs_n.png")
    plt.close(fig)


def plot_sweeps(speed: pd.DataFrame, out_dir: Path) -> None:
    # Thread-scaling sweep charts (when multiple thread counts exist for a single schedule/chunk)
    unique_threads = sorted(speed["requested_threads"].unique())
    unique_schedules = sorted(speed["schedule"].unique())

    if len(unique_threads) > 1:
        # Pick the schedule/chunk with the most thread points (usually Static, chunk=0)
        counts = speed.groupby(["schedule", "chunk_size"])["requested_threads"].nunique()
        best_sched, best_chunk = counts.idxmax()
        sub = speed[(speed["schedule"] == best_sched) & (speed["chunk_size"] == best_chunk)]
        threads = sorted(sub["requested_threads"].unique())
        sizes = sorted(sub["n"].unique())

        # a) Compute Time vs Threads
        fig, ax = plt.subplots(figsize=(7.8, 4.8), dpi=150)
        for n in sizes:
            s = sub[sub["n"] == n].sort_values("requested_threads")
            ax.plot(
                s["requested_threads"],
                s["omp_compute_median_ms"],
                marker="o",
                linewidth=2,
                label=f"N = {format_n_label(int(n))} ({s['vector_pair_mib'].iloc[0]:.1f} MiB)",
            )
        ax.set_xticks(threads)
        ax.set_yscale("log")
        ax.set_xlabel("OpenMP Threads (T)")
        ax.set_ylabel("OMP Compute Time Median (ms, log scale)")
        ax.set_title(f"A1 Dot Product: Compute Time vs Threads ({best_sched}, chunk={best_chunk})")
        ax.grid(True, linestyle="--", alpha=0.5)
        ax.legend()
        fig.tight_layout()
        fig.savefig(out_dir / "a1_sweep_compute_time_vs_threads.png")
        plt.close(fig)

        # b) Speedup vs Threads
        fig, ax = plt.subplots(figsize=(7.8, 4.8), dpi=150)
        for n in sizes:
            s = sub[sub["n"] == n].sort_values("requested_threads")
            ax.plot(
                s["requested_threads"],
                s["compute_speedup"],
                marker="o",
                linewidth=2,
                label=f"N = {format_n_label(int(n))} (Compute)",
            )
        ax.plot(threads, threads, linestyle=":", color="gray", label="Ideal Linear Speedup")
        ax.set_xticks(threads)
        ax.set_xlabel("OpenMP Threads (T)")
        ax.set_ylabel("Parallel Speedup (T_seq / T_omp)")
        ax.set_title(f"A1 Dot Product: Compute Speedup vs Threads ({best_sched}, chunk={best_chunk})")
        ax.grid(True, linestyle="--", alpha=0.5)
        ax.legend()
        fig.tight_layout()
        fig.savefig(out_dir / "a1_sweep_speedup_vs_threads.png")
        plt.close(fig)

        # c) Efficiency vs Threads
        fig, ax = plt.subplots(figsize=(7.8, 4.8), dpi=150)
        for n in sizes:
            s = sub[sub["n"] == n].sort_values("requested_threads")
            ax.plot(
                s["requested_threads"],
                s["compute_efficiency"],
                marker="s",
                linewidth=2,
                label=f"N = {format_n_label(int(n))}",
            )
        ax.axhline(1.0, linestyle=":", color="gray", label="Ideal Efficiency (1.0)")
        ax.set_xticks(threads)
        ax.set_xlabel("OpenMP Threads (T)")
        ax.set_ylabel("Parallel Efficiency (Speedup / Actual Threads)")
        ax.set_title(f"A1 Dot Product: Compute Efficiency vs Threads ({best_sched}, chunk={best_chunk})")
        ax.grid(True, linestyle="--", alpha=0.5)
        ax.legend()
        fig.tight_layout()
        fig.savefig(out_dir / "a1_sweep_efficiency_vs_threads.png")
        plt.close(fig)

        # d) Effective Memory Bandwidth vs Threads
        fig, ax = plt.subplots(figsize=(7.8, 4.8), dpi=150)
        for n in sizes:
            s = sub[sub["n"] == n].sort_values("requested_threads")
            ax.plot(
                s["requested_threads"],
                s["omp_bandwidth_gbps"],
                marker="^",
                linewidth=2,
                label=f"N = {format_n_label(int(n))} ({s['vector_pair_mib'].iloc[0]:.1f} MiB)",
            )
        ax.set_xticks(threads)
        ax.set_xlabel("OpenMP Threads (T)")
        ax.set_ylabel("Effective Memory Bandwidth (GB/s)")
        ax.set_title(f"A1 Dot Product: Memory Bandwidth Scaling & Saturation ({best_sched})")
        ax.grid(True, linestyle="--", alpha=0.5)
        ax.legend()
        fig.tight_layout()
        fig.savefig(out_dir / "a1_sweep_bandwidth_vs_threads.png")
        plt.close(fig)

    # Schedule comparison chart (Static vs Dynamic at matched threads & chunk)
    if len(unique_schedules) > 1:
        max_t = int(speed["requested_threads"].max())
        sub = speed[speed["requested_threads"] == max_t]
        sizes = sorted(sub["n"].unique())
        x = list(range(len(sizes)))
        width = 0.35

        fig, ax = plt.subplots(figsize=(7.6, 4.6), dpi=150)
        for idx, sched in enumerate(unique_schedules):
            s = sub[sub["schedule"] == sched].sort_values("n")
            if len(s) == len(sizes):
                offset = (idx - (len(unique_schedules) - 1) / 2) * width
                chunk_val = int(s["chunk_size"].iloc[0])
                ax.bar(
                    [i + offset for i in x],
                    s["omp_compute_median_ms"],
                    width=width,
                    label=f"{sched} (chunk={chunk_val})",
                )
        ax.set_xticks(x)
        ax.set_xticklabels([format_n_label(int(n)) for n in sizes])
        ax.set_yscale("log")
        ax.set_xlabel("Vector Length (N)")
        ax.set_ylabel("OMP Compute Time Median (ms, log scale)")
        ax.set_title(f"A1 Dot Product: Static vs Dynamic Scheduling (T={max_t})")
        ax.grid(axis="y", linestyle="--", alpha=0.5)
        ax.legend()
        fig.tight_layout()
        fig.savefig(out_dir / "a1_sweep_schedule_comparison.png")
        plt.close(fig)


def main() -> int:
    args = parse_args()
    frames = [
        validate_single_csv(path, args.min_repeats, args.allow_missing_metadata)
        for path in args.csvs
    ]
    df = pd.concat(frames, ignore_index=True)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    stats = compute_statistics(df)
    speed = compute_speedups(stats)

    stats.to_csv(args.output_dir / "a1_timing_statistics.csv", index=False)
    speed.to_csv(args.output_dir / "a1_speedup.csv", index=False)

    if len(args.csvs) == 1:
        plot_single_config(stats, speed, args.output_dir)
    else:
        plot_sweeps(speed, args.output_dir)

    print("=== A1 SPEEDUP & BANDWIDTH SUMMARY ===")
    display_cols = [
        "requested_threads",
        "actual_threads",
        "schedule",
        "chunk_size",
        "n",
        "seq_compute_median_ms",
        "omp_compute_median_ms",
        "compute_speedup",
        "compute_efficiency",
        "omp_bandwidth_gbps",
        "omp_max_rel_error",
    ]
    print(speed[display_cols].to_string(index=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)