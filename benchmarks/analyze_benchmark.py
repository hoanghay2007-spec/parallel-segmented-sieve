#!/usr/bin/env python3
"""Strict analysis for the current benchmark CSV schema.

Legacy CSVs (including the ambiguous num_threads schema) are rejected rather
than silently interpreted. One invocation analyzes one CSV/configuration file.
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

REQUIRED = {
    "pair", "algorithm", "execution_mode", "order", "n", "repeat",
    "actual_threads", "requested_threads", "schedule", "segment_bytes",
    "v2_chunk_size", "v3_chunk_size", "output_mode", "init_ms",
    "compute_ms", "io_ms", "total_ms", "prime_count", "valid",
}
TIMES = ["init_ms", "compute_ms", "io_ms", "total_ms"]
CONFIG = [
    "requested_threads", "segment_bytes", "schedule",
    "v2_chunk_size", "v3_chunk_size", "output_mode",
]
PAIR_ALGORITHMS = {
    "Base Sieve": ("V1", "V2"),
    "Segmented Sieve": ("V3-S", "V3-P"),
    "Cache Optimized": ("Cache-S", "Cache-P"),
}
MODES = {
    "V1": "Sequential", "V2": "Parallel",
    "V3-S": "Sequential", "V3-P": "Parallel",
    "Cache-S": "Sequential", "Cache-P": "Parallel",
}


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("csv", type=Path)
    p.add_argument("--output-dir", type=Path, default=Path("benchmark_analysis"))
    p.add_argument("--min-repeats", type=int, default=5)
    p.add_argument("--metadata", type=Path, help="JSON sidecar; defaults to <csv>.metadata.json")
    p.add_argument("--allow-missing-metadata", action="store_true", help="CI-only smoke mode")
    return p.parse_args()


def load_and_validate(path: Path, min_repeats: int) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(path)
    df = pd.read_csv(path)
    missing = REQUIRED - set(df.columns)
    if missing:
        legacy = "num_threads" in df.columns
        hint = " Legacy/ambiguous thread schema detected." if legacy else ""
        raise ValueError(f"CSV schema mismatch; missing columns: {sorted(missing)}.{hint}")
    if df.empty:
        raise ValueError("CSV contains no records.")

    numeric = [
        "n", "repeat", "actual_threads", "requested_threads",
        "segment_bytes", "v2_chunk_size", "v3_chunk_size",
        "prime_count", "valid", *TIMES,
    ]
    for col in numeric:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    if df[numeric].isna().any().any():
        bad = {c: int(df[c].isna().sum()) for c in numeric if df[c].isna().any()}
        raise ValueError(f"Missing/non-numeric values: {bad}")
    if (df[TIMES] < 0).any().any():
        raise ValueError("Negative timing values are not allowed.")
    if (df[["n", "repeat", "actual_threads", "requested_threads"]] < 1).any().any():
        raise ValueError("N, repeat and thread counts must be positive.")
    if not df["valid"].isin([0, 1, True, False]).all():
        raise ValueError("valid must contain only boolean/0/1 values.")
    invalid = df[df["valid"].astype(int) != 1]
    if not invalid.empty:
        raise ValueError(f"Found {len(invalid)} invalid benchmark records.")

    if not set(df["pair"]).issubset(PAIR_ALGORITHMS):
        raise ValueError(f"Unknown pair values: {set(df['pair']) - set(PAIR_ALGORITHMS)}")
    for pair, (seq_alg, par_alg) in PAIR_ALGORITHMS.items():
        subset = df[df.pair == pair]
        if subset.empty:
            raise ValueError(f"Missing comparison pair: {pair}")
        if set(subset.algorithm) != {seq_alg, par_alg}:
            raise ValueError(f"{pair}: expected algorithms {seq_alg}/{par_alg}")
    for alg, mode in MODES.items():
        subset = df[df.algorithm == alg]
        if not subset.empty and set(subset.execution_mode) != {mode}:
            raise ValueError(f"{alg}: execution_mode must be {mode}")

    seq = df[df.execution_mode == "Sequential"]
    par = df[df.execution_mode == "Parallel"]
    if not (seq.actual_threads == 1).all():
        raise ValueError("Sequential implementations must report actual_threads=1.")
    if (par.actual_threads > par.requested_threads).any():
        raise ValueError("Parallel actual_threads cannot exceed requested_threads.")
    mismatch = par[par.actual_threads != par.requested_threads]
    if not mismatch.empty:
        print(f"WARNING: {len(mismatch)} parallel records did not create the requested team size.")

    # Each pair/configuration/N must contain both algorithms with identical
    # benchmark conditions except actual thread count and execution mode.
    pair_keys = ["pair", "n", *CONFIG]
    for key, group in df.groupby(pair_keys, dropna=False):
        if set(group.algorithm) != set(PAIR_ALGORITHMS[key[0]]):
            raise ValueError(f"Unmatched algorithm pair/configuration: {key}")
        for alg in PAIR_ALGORITHMS[key[0]]:
            g = group[group.algorithm == alg]
            repeats = sorted(g.repeat.astype(int).tolist())
            if len(repeats) < min_repeats:
                raise ValueError(f"{key}/{alg}: only {len(repeats)} repeats; need {min_repeats}.")
            if len(repeats) != len(set(repeats)):
                raise ValueError(f"{key}/{alg}: duplicate repeat IDs.")
        seqg = group[group.execution_mode == "Sequential"]
        parg = group[group.execution_mode == "Parallel"]
        if set(seqg.repeat) != set(parg.repeat):
            raise ValueError(f"{key}: Sequential/Parallel repeat IDs differ.")
        if seqg.prime_count.nunique() != 1 or parg.prime_count.nunique() != 1:
            raise ValueError(f"{key}: prime_count varies within an algorithm.")
        if seqg.prime_count.iloc[0] != parg.prime_count.iloc[0]:
            raise ValueError(f"{key}: Sequential/Parallel prime_count mismatch.")

    # Duplicate records across the complete identity.
    identity = ["pair", "algorithm", "n", *CONFIG, "repeat"]
    if df.duplicated(identity).any():
        raise ValueError("Duplicate algorithm/configuration/repeat rows found.")
    return df


def statistics(df: pd.DataFrame) -> pd.DataFrame:
    group_cols = ["pair", "algorithm", "execution_mode", "n", *CONFIG]
    rows = []
    for keys, group in df.groupby(group_cols, dropna=False):
        meta = dict(zip(group_cols, keys))
        for metric in TIMES:
            x = group[metric]
            rows.append({
                **meta, "metric": metric,
                "median_ms": x.median(), "min_ms": x.min(),
                "max_ms": x.max(), "q1_ms": x.quantile(.25),
                "q3_ms": x.quantile(.75),
                "iqr_ms": x.quantile(.75) - x.quantile(.25),
                "std_ms": x.std(ddof=1) if len(x) > 1 else 0.0,
                "repeats": len(x),
            })
    return pd.DataFrame(rows)


def speedups(df: pd.DataFrame) -> pd.DataFrame:
    keys = ["pair", "n", *CONFIG]
    rows = []
    for key, group in df.groupby(keys, dropna=False):
        pair = key[0]
        seq_alg, par_alg = PAIR_ALGORITHMS[pair]
        seq = group[group.algorithm == seq_alg]
        par = group[group.algorithm == par_alg]
        if seq.empty or par.empty:
            raise ValueError(f"Missing side of comparison {key}")
        sc = seq.compute_ms.median()
        pc = par.compute_ms.median()
        st = seq.total_ms.median()
        pt = par.total_ms.median()
        if pc <= 0 or pt <= 0 or sc <= 0 or st <= 0:
            raise ValueError(f"Non-positive timing prevents speedup: {key}")
        actual = sorted(par.actual_threads.unique().tolist())
        actual_threads = actual[0] if len(actual) == 1 else None
        if actual_threads is not None and actual_threads > 0:
            efficiency_compute = (sc / pc) / actual_threads
            efficiency_total = (st / pt) / actual_threads
        else:
            efficiency_compute = efficiency_total = float("nan")
        rows.append({
            **dict(zip(keys, key)),
            "sequential_algorithm": seq_alg, "parallel_algorithm": par_alg,
            "actual_threads": actual_threads,
            "sequential_compute_median_ms": sc,
            "parallel_compute_median_ms": pc,
            "compute_speedup": sc / pc,
            "compute_efficiency": efficiency_compute,
            "sequential_total_median_ms": st,
            "parallel_total_median_ms": pt,
            "total_speedup": st / pt,
            "total_efficiency": efficiency_total,
        })
    return pd.DataFrame(rows)


def plot_outputs(stats: pd.DataFrame, speed: pd.DataFrame, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    for (pair, *cfg), group in stats[stats.metric == "compute_ms"].groupby(
        ["pair", *CONFIG], dropna=False
    ):
        suffix = "_".join(str(v).replace("/", "-").replace(" ", "") for v in cfg)
        fig, ax = plt.subplots(figsize=(8, 5))
        for alg, g in group.groupby("algorithm"):
            g = g.sort_values("n")
            ax.plot(g.n, g.median_ms, marker="o", label=alg)
        ax.set_xscale("log"); ax.set_yscale("log")
        ax.set_xlabel("N"); ax.set_ylabel("Compute time (ms)")
        ax.set_title(f"{pair} | {suffix}")
        ax.grid(True); ax.legend(); fig.tight_layout()
        fig.savefig(out / f"compute_{pair.replace(' ', '_')}_{suffix}.png", dpi=180)
        plt.close(fig)

    for (pair, *cfg), group in speed.groupby(["pair", *CONFIG], dropna=False):
        suffix = "_".join(str(v).replace("/", "-").replace(" ", "") for v in cfg)
        for metric, label in [("compute_speedup", "Compute Speedup"), ("total_speedup", "End-to-end Speedup")]:
            fig, ax = plt.subplots(figsize=(8, 5))
            g = group.sort_values("n")
            ax.plot(g.n, g[metric], marker="o", label=label)
            ax.axhline(1.0, linestyle="--", label="Speedup = 1")
            ax.set_xscale("log"); ax.set_xlabel("N"); ax.set_ylabel("Speedup")
            ax.set_title(f"{label} | {pair} | {suffix}")
            ax.grid(True); ax.legend(); fig.tight_layout()
            fig.savefig(out / f"{metric}_{pair.replace(' ', '_')}_{suffix}.png", dpi=180)
            plt.close(fig)


def main():
    args = parse_args()
    df = load_and_validate(args.csv, args.min_repeats)
    metadata_path = args.metadata or args.csv.with_suffix(".metadata.json")
    if not metadata_path.is_file():
        if not args.allow_missing_metadata:
            raise FileNotFoundError(f"Required benchmark metadata sidecar not found: {metadata_path}")
        print("WARNING: metadata sidecar omitted for smoke validation only.")
    else:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        required_metadata = {
            "timestamp_utc", "commit_hash", "git_branch", "os", "cpu_model",
            "physical_cores", "logical_processors", "ram_bytes", "compiler",
            "compiler_flags", "cxx_standard", "build_type", "openmp_runtime",
            "omp_num_threads_env", "omp_dynamic_env", "requested_threads",
            "actual_threads_observed", "warmup_count", "repeat_count",
        }
        missing_metadata = required_metadata - set(metadata)
        if missing_metadata:
            raise ValueError(f"Metadata JSON missing fields: {sorted(missing_metadata)}")
        if metadata["requested_threads"] != int(df["requested_threads"].iloc[0]):
            raise ValueError("Metadata requested_threads does not match CSV.")
        observed = sorted({int(x) for x in df["actual_threads"].unique()})
        if sorted(metadata["actual_threads_observed"]) != observed:
            raise ValueError("Metadata actual_threads_observed does not match CSV.")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    stats = statistics(df)
    speed = speedups(df)
    stats.to_csv(args.output_dir / "timing_statistics.csv", index=False)
    speed.to_csv(args.output_dir / "speedup.csv", index=False)
    plot_outputs(stats, speed, args.output_dir)
    print(stats.to_string(index=False))
    print(speed.to_string(index=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)
