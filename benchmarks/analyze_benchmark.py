#!/usr/bin/env python3
"""Strict analysis for both the 7-pair baseline schema and the 9-pair V2-domain schema.

Legacy CSVs (including the ambiguous num_threads schema) are rejected rather than
silently interpreted. One invocation analyzes one CSV/configuration file.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
import re
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

REQUIRED = {
    "pair",
    "algorithm",
    "execution_mode",
    "order",
    "n",
    "repeat",
    "actual_threads",
    "requested_threads",
    "schedule",
    "segment_bytes",
    "v2_chunk_size",
    "v3_chunk_size",
    "output_mode",
    "init_ms",
    "compute_ms",
    "io_ms",
    "total_ms",
    "prime_count",
    "valid",
}
V2_DOMAIN_COLUMNS = (
    "v2_domain_blocks_per_thread",
    "v2_domain_chunk_blocks",
)
TIMES = ["init_ms", "compute_ms", "io_ms", "total_ms"]
BASE_CONFIG = [
    "requested_threads",
    "segment_bytes",
    "schedule",
    "v2_chunk_size",
    "v3_chunk_size",
    "output_mode",
]

# Ordered as (baseline, candidate). A candidate may be serial or parallel.
BASE_PAIR_ALGORITHMS = {
    "V1 vs V2": ("V1", "V2"),
    "V1 vs V3-S": ("V1", "V3-S"),
    "V3-S vs V3-P": ("V3-S", "V3-P"),
    "V1 vs V3-P": ("V1", "V3-P"),
    "Cache-S vs Cache-P": ("Cache-S", "Cache-P"),
    "V3-S vs Cache-S": ("V3-S", "Cache-S"),
    "V3-P vs Cache-P": ("V3-P", "Cache-P"),
}
V2_DOMAIN_PAIR_ALGORITHMS = {
    "V1 vs V2-Domain": ("V1", "V2-Domain"),
    "V2 vs V2-Domain": ("V2", "V2-Domain"),
}
ALL_PAIR_ALGORITHMS = {**BASE_PAIR_ALGORITHMS, **V2_DOMAIN_PAIR_ALGORITHMS}

MODES = {
    "V1": "Sequential",
    "V2": "Parallel",
    "V2-Domain": "Parallel",
    "V3-S": "Sequential",
    "V3-P": "Parallel",
    "Cache-S": "Sequential",
    "Cache-P": "Parallel",
}

# Only pairs that compare the same workload with a sequential baseline and
# a parallel candidate are parallel-speedup measurements.
# V1 vs V2 and V1 vs V2-Domain change algorithm/implementation semantics,
# so neither is Parallel Speedup or Parallel Efficiency here.
PARALLEL_SPEEDUP_PAIRS = {
    "V3-S vs V3-P",
    "Cache-S vs Cache-P",
}

# Compute ratios require matching phase boundaries. V1 performs candidate
# discovery during Compute, while the other implementations generate base
# primes during Init; therefore every V1-based Compute comparison is invalid.
COMPUTE_RATIO_COMPATIBLE_PAIRS = {
    "V2 vs V2-Domain",
    "V3-S vs V3-P",
    "Cache-S vs Cache-P",
    "V3-S vs Cache-S",
    "V3-P vs Cache-P",
}


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("csv", type=Path)
    p.add_argument("--output-dir", type=Path, default=Path("benchmark_analysis"))
    p.add_argument("--min-repeats", type=int, default=5)
    p.add_argument("--metadata", type=Path, help="JSON sidecar; defaults to <csv>.metadata.json")
    p.add_argument(
        "--allow-missing-metadata",
        action="store_true",
        help="CI-only smoke mode",
    )
    return p.parse_args()


def get_config_columns(df: pd.DataFrame) -> list[str]:
    if all(col in df.columns for col in V2_DOMAIN_COLUMNS):
        return [
            "requested_threads",
            "segment_bytes",
            "schedule",
            "v2_chunk_size",
            "v2_domain_blocks_per_thread",
            "v2_domain_chunk_blocks",
            "v3_chunk_size",
            "output_mode",
        ]
    return list(BASE_CONFIG)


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

    present_domain_cols = [c for c in V2_DOMAIN_COLUMNS if c in df.columns]
    if len(present_domain_cols) not in (0, len(V2_DOMAIN_COLUMNS)):
        raise ValueError(
            "CSV schema mismatch; incomplete V2-domain configuration columns: "
            f"{present_domain_cols}"
        )
    has_v2_domain_schema = len(present_domain_cols) == len(V2_DOMAIN_COLUMNS)
    config_cols = get_config_columns(df)
    expected_pairs = ALL_PAIR_ALGORITHMS if has_v2_domain_schema else BASE_PAIR_ALGORITHMS

    numeric = [
        "n",
        "repeat",
        "actual_threads",
        "requested_threads",
        "segment_bytes",
        "v2_chunk_size",
        "v3_chunk_size",
        "prime_count",
        "valid",
        *present_domain_cols,
        *TIMES,
    ]
    for col in numeric:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    if df[numeric].isna().any().any():
        bad = {c: int(df[c].isna().sum()) for c in numeric if df[c].isna().any()}
        raise ValueError(f"Missing/non-numeric values: {bad}")
    if (df[TIMES] < 0).any().any():
        raise ValueError("Negative timing values are not allowed.")
    positive_cols = [
        "n",
        "repeat",
        "actual_threads",
        "requested_threads",
        "segment_bytes",
        "v2_chunk_size",
        "v3_chunk_size",
        *present_domain_cols,
    ]
    if (df[positive_cols] < 1).any().any():
        raise ValueError("N, repeat, thread counts and chunk/block parameters must be positive.")
    if not df["valid"].isin([0, 1, True, False]).all():
        raise ValueError("valid must contain only boolean/0/1 values.")
    invalid = df[df["valid"].astype(int) != 1]
    if not invalid.empty:
        raise ValueError(f"Found {len(invalid)} invalid benchmark records.")

    if not set(df["pair"]).issubset(expected_pairs):
        raise ValueError(f"Unknown or mismatched pair values: {set(df['pair']) - set(expected_pairs)}")
    for pair, (base_alg, cand_alg) in expected_pairs.items():
        subset = df[df.pair == pair]
        if subset.empty:
            raise ValueError(f"Missing comparison pair: {pair}")
        if set(subset.algorithm) != {base_alg, cand_alg}:
            raise ValueError(f"{pair}: expected algorithms {base_alg}/{cand_alg}")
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

    pair_keys = ["pair", "n", *config_cols]
    for key, group in df.groupby(pair_keys, dropna=False):
        if set(group.algorithm) != set(expected_pairs[key[0]]):
            raise ValueError(f"Unmatched algorithm pair/configuration: {key}")
        for alg in expected_pairs[key[0]]:
            g = group[group.algorithm == alg]
            repeats = sorted(g.repeat.astype(int).tolist())
            if len(repeats) < min_repeats:
                raise ValueError(f"{key}/{alg}: only {len(repeats)} repeats; need {min_repeats}.")
            if len(repeats) != len(set(repeats)):
                raise ValueError(f"{key}/{alg}: duplicate repeat IDs.")
        baseline_alg, candidate_alg = expected_pairs[key[0]]
        baseline = group[group.algorithm == baseline_alg]
        candidate = group[group.algorithm == candidate_alg]
        if baseline.empty or candidate.empty:
            raise ValueError(f"{key}: baseline/candidate record missing.")
        if set(baseline.repeat) != set(candidate.repeat):
            raise ValueError(f"{key}: baseline/candidate repeat IDs differ.")
        if baseline.prime_count.nunique() != 1 or candidate.prime_count.nunique() != 1:
            raise ValueError(f"{key}: prime_count varies within an algorithm.")
        if baseline.prime_count.iloc[0] != candidate.prime_count.iloc[0]:
            raise ValueError(f"{key}: baseline/candidate prime_count mismatch.")
        if (
            baseline.execution_mode.iloc[0] == "Parallel"
            and candidate.execution_mode.iloc[0] == "Parallel"
        ):
            left = baseline.set_index("repeat").actual_threads.sort_index()
            right = candidate.set_index("repeat").actual_threads.sort_index()
            if not left.equals(right):
                raise ValueError(
                    f"{key}: parallel baseline/candidate actual thread counts differ."
                )

    identity = ["pair", "algorithm", "n", *config_cols, "repeat"]
    if df.duplicated(identity).any():
        raise ValueError("Duplicate algorithm/configuration/repeat rows found.")
    return df


def statistics(df: pd.DataFrame, config_cols: list[str]) -> pd.DataFrame:
    group_cols = ["pair", "algorithm", "execution_mode", "n", *config_cols]
    rows = []
    for keys, group in df.groupby(group_cols, dropna=False):
        meta = dict(zip(group_cols, keys))
        for metric in TIMES:
            x = group[metric]
            q1 = x.quantile(0.25)
            q3 = x.quantile(0.75)
            iqr = q3 - q1
            outliers = int(((x < q1 - 1.5 * iqr) | (x > q3 + 1.5 * iqr)).sum())
            rows.append(
                {
                    **meta,
                    "metric": metric,
                    "median_ms": x.median(),
                    "min_ms": x.min(),
                    "max_ms": x.max(),
                    "q1_ms": q1,
                    "q3_ms": q3,
                    "iqr_ms": iqr,
                    "std_ms": x.std(ddof=1) if len(x) > 1 else 0.0,
                    "repeats": len(x),
                    "outlier_count_1_5_iqr": outliers,
                }
            )
    return pd.DataFrame(rows)


def speedups(df: pd.DataFrame, config_cols: list[str]) -> pd.DataFrame:
    keys = ["pair", "n", *config_cols]
    rows = []
    for key, group in df.groupby(keys, dropna=False):
        baseline_alg, candidate_alg = ALL_PAIR_ALGORITHMS[key[0]]
        baseline = group[group.algorithm == baseline_alg]
        candidate = group[group.algorithm == candidate_alg]
        if baseline.empty or candidate.empty:
            raise ValueError(f"Missing side of comparison {key}")
        bc, cc = baseline.compute_ms.median(), candidate.compute_ms.median()
        bt, ct = baseline.total_ms.median(), candidate.total_ms.median()
        if min(bt, ct) <= 0:
            raise ValueError(f"Non-positive total timing prevents ratio calculation: {key}")
        compute_ratio_valid = key[0] in COMPUTE_RATIO_COMPATIBLE_PAIRS
        if compute_ratio_valid and min(bc, cc) <= 0:
            raise ValueError(f"Non-positive Compute timing prevents ratio calculation: {key}")
        compute_ratio = bc / cc if compute_ratio_valid else float("nan")
        threads = sorted(candidate.actual_threads.unique().tolist())
        actual_threads = threads[0] if len(threads) == 1 else None
        is_speedup = (
            key[0] in PARALLEL_SPEEDUP_PAIRS
            and baseline.execution_mode.iloc[0] == "Sequential"
            and candidate.execution_mode.iloc[0] == "Parallel"
        )
        if is_speedup and actual_threads and actual_threads > 0:
            eff_c, eff_t = (bc / cc) / actual_threads, (bt / ct) / actual_threads
        else:
            eff_c = eff_t = float("nan")

        baseline_by_repeat = baseline.set_index("repeat")
        candidate_by_repeat = candidate.set_index("repeat")
        paired_compute = (
            baseline_by_repeat.compute_ms / candidate_by_repeat.compute_ms
        ).dropna() if compute_ratio_valid else pd.Series(dtype=float)
        paired_total = (
            baseline_by_repeat.total_ms / candidate_by_repeat.total_ms
        ).dropna()

        amdahl_serial_fraction = float("nan")
        if key[0] == "V3-S vs V3-P" and is_speedup and actual_threads:
            speedup = bc / cc
            denominator = 1.0 - 1.0 / actual_threads
            if abs(denominator) > 1e-12:
                amdahl_serial_fraction = (
                    1.0 / speedup - 1.0 / actual_threads
                ) / denominator
                amdahl_serial_fraction = min(1.0, max(0.0, amdahl_serial_fraction))

        rows.append(
            {
                **dict(zip(keys, key)),
                "baseline_algorithm": baseline_alg,
                "candidate_algorithm": candidate_alg,
                "baseline_execution_mode": baseline.execution_mode.iloc[0],
                "candidate_execution_mode": candidate.execution_mode.iloc[0],
                "candidate_actual_threads": actual_threads,
                "baseline_compute_median_ms": bc,
                "candidate_compute_median_ms": cc,
                "compute_ratio": compute_ratio,
                "compute_speedup": (bc / cc) if is_speedup else float("nan"),
                "compute_efficiency": eff_c,
                "paired_compute_ratio_median": paired_compute.median(),
                "paired_compute_ratio_iqr": (
                    paired_compute.quantile(0.75) - paired_compute.quantile(0.25)
                    if not paired_compute.empty
                    else float("nan")
                ),
                "baseline_total_median_ms": bt,
                "candidate_total_median_ms": ct,
                "total_ratio": bt / ct,
                "total_speedup": (bt / ct) if is_speedup else float("nan"),
                "total_efficiency": eff_t,
                "paired_total_ratio_median": paired_total.median(),
                "paired_total_ratio_iqr": (
                    paired_total.quantile(0.75) - paired_total.quantile(0.25)
                    if not paired_total.empty
                    else float("nan")
                ),
                "amdahl_serial_fraction_estimate": amdahl_serial_fraction,
            }
        )
    return pd.DataFrame(rows)


def plot_outputs(
    stats: pd.DataFrame, speed: pd.DataFrame, out: Path, config_cols: list[str]
):
    out.mkdir(parents=True, exist_ok=True)
    for (pair, *cfg), group in stats[stats.metric == "compute_ms"].groupby(
        ["pair", *config_cols], dropna=False
    ):
        suffix = "_".join(str(v).replace("/", "-").replace(" ", "") for v in cfg)
        fig, ax = plt.subplots(figsize=(8, 5))
        for alg, g in group.groupby("algorithm"):
            g = g.sort_values("n")
            ax.plot(g.n, g.median_ms, marker="o", label=alg)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel("N")
        ax.set_ylabel("Compute time (ms)")
        ax.set_title(f"{pair} | {suffix}")
        ax.grid(True)
        ax.legend()
        fig.tight_layout()
        fig.savefig(out / f"compute_{pair.replace(' ', '_')}_{suffix}.png", dpi=180)
        plt.close(fig)

    for (pair, *cfg), group in speed.groupby(["pair", *config_cols], dropna=False):
        suffix = "_".join(str(v).replace("/", "-").replace(" ", "") for v in cfg)
        true_speedup = (
            pair in PARALLEL_SPEEDUP_PAIRS
            and group.baseline_execution_mode.iloc[0] == "Sequential"
            and group.candidate_execution_mode.iloc[0] == "Parallel"
        )
        for metric, ratio_metric, scope in [
            ("compute_speedup", "compute_ratio", "Compute"),
            ("total_speedup", "total_ratio", "End-to-end"),
        ]:
            if scope == "Compute" and pair not in COMPUTE_RATIO_COMPATIBLE_PAIRS:
                continue
            value_col = metric if true_speedup else ratio_metric
            filename_kind = metric if true_speedup else ratio_metric
            label = (
                f"{scope} Speedup"
                if true_speedup
                else f"{scope} Baseline/Candidate Ratio"
            )
            fig, ax = plt.subplots(figsize=(8, 5))
            g = group.sort_values("n")
            ax.plot(g.n, g[value_col], marker="o", label=label)
            ax.axhline(1.0, linestyle="--", label="Ratio = 1")
            ax.set_xscale("log")
            ax.set_xlabel("N")
            ax.set_ylabel(label)
            ax.set_title(f"{label} | {pair} | {suffix}")
            ax.grid(True)
            ax.legend()
            fig.tight_layout()
            fig.savefig(out / f"{filename_kind}_{pair.replace(' ', '_')}_{suffix}.png", dpi=180)
            plt.close(fig)


def main():
    args = parse_args()
    df = load_and_validate(args.csv, args.min_repeats)
    config_cols = get_config_columns(df)
    has_v2_domain_schema = all(c in df.columns for c in V2_DOMAIN_COLUMNS)

    metadata_path = args.metadata or args.csv.with_suffix(".metadata.json")
    if not metadata_path.is_file():
        if not args.allow_missing_metadata:
            raise FileNotFoundError(
                f"Required benchmark metadata sidecar not found: {metadata_path}"
            )
        print("WARNING: metadata sidecar omitted for smoke validation only.")
    else:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        required_metadata = {
            "timestamp_utc",
            "commit_hash",
            "git_branch",
            "os",
            "cpu_model",
            "physical_cores",
            "logical_processors",
            "ram_bytes",
            "compiler",
            "compiler_flags",
            "cxx_standard",
            "build_type",
            "openmp_runtime",
            "omp_num_threads_env",
            "omp_dynamic_env",
            "requested_threads",
            "actual_threads_observed",
            "warmup_count",
            "repeat_count",
            "executable_sha256",
            "executable_size_bytes",
        }
        if has_v2_domain_schema:
            required_metadata |= set(V2_DOMAIN_COLUMNS)
        missing_metadata = required_metadata - set(metadata)
        if missing_metadata:
            raise ValueError(f"Metadata JSON missing fields: {sorted(missing_metadata)}")
        timestamp_utc = metadata["timestamp_utc"]
        if not isinstance(timestamp_utc, str):
            raise ValueError("Metadata timestamp_utc must be ISO-8601 with timezone.")
        try:
            parsed_timestamp = dt.datetime.fromisoformat(timestamp_utc.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("Metadata timestamp_utc must be ISO-8601 with timezone.") from exc
        if parsed_timestamp.tzinfo is None or parsed_timestamp.utcoffset() is None:
            raise ValueError("Metadata timestamp_utc must be ISO-8601 with timezone.")
        if not isinstance(metadata["executable_sha256"], str) or not re.fullmatch(
            r"[0-9a-f]{64}", metadata["executable_sha256"]
        ):
            raise ValueError("Metadata executable_sha256 must be 64 lowercase hexadecimal characters.")
        if not isinstance(metadata["executable_size_bytes"], int) or metadata["executable_size_bytes"] <= 0:
            raise ValueError("Metadata executable_size_bytes must be a positive integer.")
        if metadata["requested_threads"] != int(df["requested_threads"].iloc[0]):
            raise ValueError("Metadata requested_threads does not match CSV.")
        observed = sorted({int(x) for x in df["actual_threads"].unique()})
        if sorted(metadata["actual_threads_observed"]) != observed:
            raise ValueError("Metadata actual_threads_observed does not match CSV.")
        if has_v2_domain_schema:
            for col in V2_DOMAIN_COLUMNS:
                if int(metadata[col]) != int(df[col].iloc[0]):
                    raise ValueError(f"Metadata {col} does not match CSV.")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    stats = statistics(df, config_cols)
    speed = speedups(df, config_cols)
    stats.to_csv(args.output_dir / "timing_statistics.csv", index=False)
    speed.to_csv(args.output_dir / "speedup.csv", index=False)
    plot_outputs(stats, speed, args.output_dir, config_cols)
    print(stats.to_string(index=False))
    print(speed.to_string(index=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)