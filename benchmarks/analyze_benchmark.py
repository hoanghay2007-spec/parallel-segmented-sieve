#!/usr/bin/env python3
"""Strict single-CSV benchmark analysis for baseline and V2-domain schemas.

Outputs:
  - timing_statistics.csv: Init/Compute/I/O/Total descriptive statistics
  - speedup.csv: valid speedup, efficiency, paired ratios and Amdahl estimate
  - phase plots for Init, Compute, I/O and Total
  - ratio/speedup plots and efficiency plots

The script intentionally analyzes one benchmark CSV per invocation. Use a
separate output directory for each configuration; existing non-empty output
directories are protected unless --overwrite is supplied.
"""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import math
from pathlib import Path
import re
import sys
from typing import Any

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
V2_DOMAIN_COLUMNS = (
    "v2_domain_blocks_per_thread",
    "v2_domain_chunk_blocks",
)
TIMES = ["init_ms", "compute_ms", "io_ms", "total_ms"]
PHASE_LABELS = {
    "init_ms": "Init time (ms)",
    "compute_ms": "Compute time (ms)",
    "io_ms": "I/O time (ms)",
    "total_ms": "Total time (ms)",
    "algorithm_ms": "Algorithm time (Init + Compute) (ms)",
}
ANALYSIS_TIMES = [*TIMES, "algorithm_ms"]
ALGORITHM_SPEEDUP_PAIRS = {"V1 vs V2-Domain"}
BASE_CONFIG = [
    "requested_threads", "segment_bytes", "schedule",
    "v2_chunk_size", "v3_chunk_size", "output_mode",
]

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
PARALLEL_SPEEDUP_PAIRS = {"V3-S vs V3-P", "Cache-S vs Cache-P"}
COMPUTE_RATIO_COMPATIBLE_PAIRS = {
    "V2 vs V2-Domain",
    "V3-S vs V3-P",
    "Cache-S vs Cache-P",
    "V3-S vs Cache-S",
    "V3-P vs Cache-P",
}


def parse_args():
    parser = argparse.ArgumentParser(
        description="Validate and analyze one benchmark CSV."
    )
    parser.add_argument("csv", type=Path, help="Input benchmark CSV")
    parser.add_argument(
        "--output-dir", type=Path, default=Path("benchmark_analysis"),
        help="Output directory (default: benchmark_analysis)",
    )
    parser.add_argument("--min-repeats", type=int, default=5)
    parser.add_argument(
        "--metadata", type=Path,
        help="JSON sidecar; defaults to <csv stem>.metadata.json",
    )
    parser.add_argument(
        "--allow-missing-metadata", action="store_true",
        help="Allow missing metadata for CI/smoke tests only",
    )
    parser.add_argument(
        "--overwrite", action="store_true",
        help="Allow writing into a non-empty output directory",
    )
    return parser.parse_args()


def get_config_columns(df: pd.DataFrame) -> list[str]:
    if all(col in df.columns for col in V2_DOMAIN_COLUMNS):
        return [
            "requested_threads", "segment_bytes", "schedule", "v2_chunk_size",
            "v2_domain_blocks_per_thread", "v2_domain_chunk_blocks",
            "v3_chunk_size", "output_mode",
        ]
    return list(BASE_CONFIG)


def _require_nonempty_strings(df: pd.DataFrame, columns: list[str]) -> None:
    for col in columns:
        values = df[col].astype("string")
        if values.isna().any() or values.str.strip().eq("").any():
            raise ValueError(f"{col} contains missing or empty values.")
        df[col] = values.str.strip()


def _require_integer_columns(df: pd.DataFrame, columns: list[str]) -> None:
    for col in columns:
        values = df[col]
        if not ((values % 1) == 0).all():
            raise ValueError(f"{col} must contain integer values.")


def load_and_validate(path: Path, min_repeats: int) -> pd.DataFrame:
    if min_repeats < 1:
        raise ValueError("--min-repeats must be at least 1.")
    if not path.is_file():
        raise FileNotFoundError(path)

    df = pd.read_csv(path)
    missing = REQUIRED - set(df.columns)
    if missing:
        legacy_hint = (
            " Legacy/ambiguous thread schema detected."
            if "num_threads" in df.columns else ""
        )
        raise ValueError(
            f"CSV schema mismatch; missing columns: {sorted(missing)}.{legacy_hint}"
        )
    if df.empty:
        raise ValueError("CSV contains no records.")

    present_domain = [c for c in V2_DOMAIN_COLUMNS if c in df.columns]
    if len(present_domain) not in (0, len(V2_DOMAIN_COLUMNS)):
        raise ValueError(
            "Incomplete V2-domain schema; both domain columns must be present."
        )
    has_domain = len(present_domain) == len(V2_DOMAIN_COLUMNS)
    expected_pairs = ALL_PAIR_ALGORITHMS if has_domain else BASE_PAIR_ALGORITHMS

    _require_nonempty_strings(
        df, ["pair", "algorithm", "execution_mode", "order",
             "schedule", "output_mode"]
    )

    numeric = [
        "n", "repeat", "actual_threads", "requested_threads", "segment_bytes",
        "v2_chunk_size", "v3_chunk_size", "prime_count", "valid",
        *present_domain, *TIMES,
    ]
    for col in numeric:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    if df[numeric].isna().any().any():
        bad = {
            col: int(df[col].isna().sum())
            for col in numeric if df[col].isna().any()
        }
        raise ValueError(f"Missing/non-numeric values: {bad}")
    if not all(math.isfinite(float(v)) for col in numeric for v in df[col]):
        raise ValueError("Numeric columns must contain finite values.")

    integer_cols = [
        "n", "repeat", "actual_threads", "requested_threads",
        "segment_bytes", "v2_chunk_size", "v3_chunk_size",
        "prime_count", "valid", *present_domain,
    ]
    _require_integer_columns(df, integer_cols)

    if (df[TIMES] < 0).any().any():
        raise ValueError("Negative timing values are not allowed.")
    positive_cols = [
        "n", "repeat", "actual_threads", "requested_threads",
        "segment_bytes", "v2_chunk_size", "v3_chunk_size", *present_domain,
    ]
    if (df[positive_cols] < 1).any().any():
        raise ValueError(
            "N, repeat, thread counts, segment size and chunk/block parameters "
            "must be positive."
        )
    if not df["valid"].isin([0, 1]).all():
        raise ValueError("valid must contain only 0 or 1.")
    if not (df["valid"] == 1).all():
        raise ValueError(f"Found {(df['valid'] != 1).sum()} invalid benchmark records.")

    unknown_pairs = set(df["pair"]) - set(expected_pairs)
    if unknown_pairs:
        raise ValueError(f"Unknown/mismatched pair values: {sorted(unknown_pairs)}")
    missing_pairs = set(expected_pairs) - set(df["pair"])
    if missing_pairs:
        raise ValueError(f"Missing comparison pairs: {sorted(missing_pairs)}")

    for pair, (base_alg, cand_alg) in expected_pairs.items():
        subset = df[df.pair == pair]
        if set(subset.algorithm) != {base_alg, cand_alg}:
            raise ValueError(
                f"{pair}: expected exactly algorithms {base_alg}/{cand_alg}."
            )

    unknown_algorithms = set(df.algorithm) - set(MODES)
    if unknown_algorithms:
        raise ValueError(f"Unknown algorithms: {sorted(unknown_algorithms)}")
    unknown_modes = set(df.execution_mode) - {"Sequential", "Parallel"}
    if unknown_modes:
        raise ValueError(f"Unknown execution_mode values: {sorted(unknown_modes)}")
    for alg, mode in MODES.items():
        subset = df[df.algorithm == alg]
        if not subset.empty and set(subset.execution_mode) != {mode}:
            raise ValueError(f"{alg}: execution_mode must be {mode}.")

    seq = df[df.execution_mode == "Sequential"]
    par = df[df.execution_mode == "Parallel"]
    if not (seq.actual_threads == 1).all():
        raise ValueError("Sequential implementations must report actual_threads=1.")
    if (par.actual_threads > par.requested_threads).any():
        raise ValueError("Parallel actual_threads cannot exceed requested_threads.")
    mismatch = par[par.actual_threads != par.requested_threads]
    if not mismatch.empty:
        print(
            f"WARNING: {len(mismatch)} parallel records did not create the "
            "requested team size."
        )

    config_cols = get_config_columns(df)
    pair_keys = ["pair", "n", *config_cols]
    for key, group in df.groupby(pair_keys, dropna=False, sort=False):
        expected_algs = set(expected_pairs[key[0]])
        if set(group.algorithm) != expected_algs:
            raise ValueError(f"Unmatched algorithm pair/configuration: {key}")

        for alg in expected_algs:
            g = group[group.algorithm == alg]
            if len(g) < min_repeats:
                raise ValueError(
                    f"{key}/{alg}: only {len(g)} repeats; need {min_repeats}."
                )
            if g.repeat.duplicated().any():
                raise ValueError(f"{key}/{alg}: duplicate repeat IDs.")

        baseline_alg, candidate_alg = expected_pairs[key[0]]
        baseline = group[group.algorithm == baseline_alg].sort_values("repeat")
        candidate = group[group.algorithm == candidate_alg].sort_values("repeat")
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

    # `order` describes the execution position/order for an individual
    # algorithm record. Baseline and candidate may legitimately have different
    # labels in the same repeat (e.g. alternating execution order), so do not
    # require their labels to be identical. Non-empty values are validated above.
    # Keep the column in the source CSV for auditability; interpretation of its
    # vocabulary belongs to the benchmark runner's documented convention.

    # Metric đồng nhất phạm vi công việc: toàn bộ Init + Compute, không gồm I/O.
    df["algorithm_ms"] = df["init_ms"] + df["compute_ms"]

    return df



def validate_metadata(
    metadata_path: Path,
    df: pd.DataFrame,
    has_domain: bool,
    allow_missing: bool,
) -> dict[str, Any] | None:
    if not metadata_path.is_file():
        if not allow_missing:
            raise FileNotFoundError(
                f"Required benchmark metadata sidecar not found: {metadata_path}"
            )
        print("WARNING: metadata sidecar omitted (CI/smoke mode only).")
        return None

    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))

    if not isinstance(metadata, dict):
        raise ValueError("Metadata root must be a JSON object.")

    required = {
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
        "openmp_runtime_version",
        "omp_num_threads_env",
        "omp_dynamic_env",
        "requested_threads",
        "actual_threads_observed",
        "warmup_count",
        "repeat_count",
        "executable_sha256",
        "executable_size_bytes",
    }

    if has_domain:
        required.update(V2_DOMAIN_COLUMNS)

    missing = required - set(metadata)
    if missing:
        raise ValueError(
            f"Metadata JSON missing fields: {sorted(missing)}"
        )

    # Validate provenance strings before using them in reports. Unknown compiler
    # and OpenMP details are permitted because older sidecars may not have
    # captured them; they must remain visible as an explicit limitation.
    string_fields = (
        "timestamp_utc", "commit_hash", "git_branch", "os", "cpu_model",
        "compiler", "compiler_flags", "cxx_standard", "build_type",
        "openmp_runtime", "openmp_runtime_version", "omp_num_threads_env", "omp_dynamic_env",
    )
    for field in string_fields:
        value = metadata[field]
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Metadata {field} must be a non-empty string.")
        metadata[field] = value.strip()

    try:
        datetime.fromisoformat(metadata["timestamp_utc"].replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("Metadata timestamp_utc must be ISO-8601.") from exc
    if not re.fullmatch(r"[0-9a-fA-F]{7,40}", metadata["commit_hash"]):
        raise ValueError("Metadata commit_hash must be 7-40 hexadecimal characters.")
    if metadata["cxx_standard"] != "unknown" and not re.fullmatch(
        r"C\+\+\d{2}", metadata["cxx_standard"]
    ):
        raise ValueError("Metadata cxx_standard must look like C++17 or be unknown.")
    if metadata["build_type"] not in {"Debug", "Release", "RelWithDebInfo", "MinSizeRel", "unknown"}:
        raise ValueError("Metadata build_type is not a recognized build configuration.")

    unavailable = [
        field for field in ("compiler", "compiler_flags", "openmp_runtime")
        if metadata[field].lower() == "unknown"
    ]
    if unavailable:
        print(
            "WARNING: benchmark provenance incomplete; unknown metadata fields: "
            + ", ".join(unavailable)
        )

    # Validate executable hash.
    sha = metadata["executable_sha256"]

    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise ValueError(
            "Metadata executable_sha256 must be 64 lowercase hex characters."
        )

    # Validate integer metadata fields.
    integer_fields = (
        "physical_cores",
        "logical_processors",
        "ram_bytes",
        "warmup_count",
        "repeat_count",
        "requested_threads",
        "executable_size_bytes",
    )

    for field in integer_fields:
        value = metadata[field]

        if (
            not isinstance(value, int)
            or isinstance(value, bool)
            or value < 0
        ):
            raise ValueError(
                f"Metadata {field} must be a non-negative integer."
            )

    if metadata["repeat_count"] < 1:
        raise ValueError("Metadata repeat_count must be positive.")

    if metadata["requested_threads"] < 1:
        raise ValueError("Metadata requested_threads must be positive.")

    if metadata["executable_size_bytes"] < 1:
        raise ValueError("Metadata executable_size_bytes must be positive.")

    if metadata["physical_cores"] < 1:
        raise ValueError("Metadata physical_cores must be positive.")

    if metadata["logical_processors"] < 1:
        raise ValueError("Metadata logical_processors must be positive.")

    # Validate requested thread count against CSV.
    requested_values = sorted(
        df["requested_threads"].unique().astype(int).tolist()
    )

    if requested_values != [metadata["requested_threads"]]:
        raise ValueError(
            "Metadata requested_threads does not match CSV."
        )

    # Validate actual thread counts against CSV.
    observed = sorted(
        df["actual_threads"].unique().astype(int).tolist()
    )

    metadata_observed = metadata["actual_threads_observed"]

    if (
        not isinstance(metadata_observed, list)
        or not metadata_observed
        or any(
            not isinstance(x, int) or isinstance(x, bool) or x < 1
            for x in metadata_observed
        )
        or sorted(set(metadata_observed)) != observed
    ):
        raise ValueError(
            "Metadata actual_threads_observed does not match CSV."
        )

    # Validate repeat_count independently for each benchmark group.
    config_cols = get_config_columns(df)

    repeat_group_cols = [
        "pair",
        "algorithm",
        "n",
        *config_cols,
    ]

    for key, group in df.groupby(
        repeat_group_cols,
        dropna=False,
        sort=False,
    ):
        actual_count = group["repeat"].nunique()

        if actual_count != metadata["repeat_count"]:
            raise ValueError(
                f"{key}: metadata declares "
                f"{metadata['repeat_count']} repeats, "
                f"but CSV contains {actual_count} distinct repeats."
            )

    # Validate V2-Domain configuration metadata.
    if has_domain:
        for col in V2_DOMAIN_COLUMNS:
            values = sorted(
                df[col].unique().astype(int).tolist()
            )

            if values != [int(metadata[col])]:
                raise ValueError(
                    f"Metadata {col} does not match CSV."
                )

    return metadata



def statistics(df: pd.DataFrame, config_cols: list[str]) -> pd.DataFrame:
    group_cols = ["pair", "algorithm", "execution_mode", "n", *config_cols]
    rows = []
    for keys, group in df.groupby(group_cols, dropna=False, sort=False):
        meta = dict(zip(group_cols, keys))
        for metric in ANALYSIS_TIMES:
            x = group[metric].astype(float)
            q1, q3 = x.quantile(0.25), x.quantile(0.75)
            iqr = q3 - q1
            outliers = int(
                ((x < q1 - 1.5 * iqr) | (x > q3 + 1.5 * iqr)).sum()
            )
            rows.append({
                **meta,
                "metric": metric,
                "median_ms": x.median(),
                "min_ms": x.min(),
                "max_ms": x.max(),
                "q1_ms": q1,
                "q3_ms": q3,
                "iqr_ms": iqr,
                "std_ms": x.std(ddof=1),
                "repeats": len(x),
                "outlier_count_1_5_iqr": outliers,
            })
    return pd.DataFrame(rows)


def _paired_ratio(
    baseline: pd.Series, candidate: pd.Series, label: str, key: tuple
) -> pd.Series:
    baseline = baseline.sort_index()
    candidate = candidate.sort_index()
    if not baseline.index.equals(candidate.index):
        raise ValueError(f"{key}: repeat IDs differ for {label} ratio.")
    if (baseline <= 0).any() or (candidate <= 0).any():
        raise ValueError(
            f"{key}: {label} contains zero timing; paired ratio is undefined."
        )
    result = baseline / candidate
    if not result.map(math.isfinite).all():
        raise ValueError(f"{key}: non-finite paired {label} ratio.")
    return result


def speedups(df: pd.DataFrame, config_cols: list[str]) -> pd.DataFrame:
    keys = ["pair", "n", *config_cols]
    rows = []
    for key, group in df.groupby(keys, dropna=False, sort=False):
        pair = key[0]
        baseline_alg, candidate_alg = ALL_PAIR_ALGORITHMS[pair]
        baseline = group[group.algorithm == baseline_alg].copy()
        candidate = group[group.algorithm == candidate_alg].copy()
        if baseline.empty or candidate.empty:
            raise ValueError(f"Missing side of comparison {key}")

        baseline = baseline.set_index("repeat").sort_index()
        candidate = candidate.set_index("repeat").sort_index()
        if not baseline.index.equals(candidate.index):
            raise ValueError(f"{key}: baseline/candidate repeat IDs differ.")

        bc = float(baseline.compute_ms.median())
        cc = float(candidate.compute_ms.median())
        ba = float(baseline.algorithm_ms.median())
        ca = float(candidate.algorithm_ms.median())
        bt = float(baseline.total_ms.median())
        ct = float(candidate.total_ms.median())
        if min(bt, ct) <= 0:
            raise ValueError(f"{key}: non-positive Total median prevents ratio.")
        compute_ratio_valid = pair in COMPUTE_RATIO_COMPATIBLE_PAIRS
        if compute_ratio_valid and min(bc, cc) <= 0:
            raise ValueError(f"{key}: non-positive Compute median prevents ratio.")

        compute_ratio = bc / cc if compute_ratio_valid else float("nan")
        algorithm_ratio = ba / ca if pair in ALGORITHM_SPEEDUP_PAIRS else float("nan")
        threads = sorted(candidate.actual_threads.unique().astype(int).tolist())
        actual_threads = threads[0] if len(threads) == 1 else None
        is_speedup = (
            pair in PARALLEL_SPEEDUP_PAIRS
            and baseline.execution_mode.iloc[0] == "Sequential"
            and candidate.execution_mode.iloc[0] == "Parallel"
        )
        compute_speedup = bc / cc if is_speedup and cc > 0 else float("nan")
        total_speedup = bt / ct if is_speedup else float("nan")
        is_algorithm_speedup = (
            pair in ALGORITHM_SPEEDUP_PAIRS
            and baseline.execution_mode.iloc[0] == "Sequential"
            and candidate.execution_mode.iloc[0] == "Parallel"
        )
        algorithm_speedup = algorithm_ratio if is_algorithm_speedup else float("nan")
        if is_speedup and actual_threads and actual_threads > 0:
            eff_c = compute_speedup / actual_threads
            eff_t = total_speedup / actual_threads
        else:
            eff_c = eff_t = float("nan")
        algorithm_efficiency = (
            algorithm_speedup / actual_threads
            if is_algorithm_speedup and actual_threads and actual_threads > 0
            else float("nan")
        )

        paired_compute = (
            _paired_ratio(
                baseline.compute_ms, candidate.compute_ms, "Compute", key
            )
            if compute_ratio_valid else pd.Series(dtype=float)
        )
        paired_total = _paired_ratio(
            baseline.total_ms, candidate.total_ms, "Total", key
        )
        paired_algorithm = (
            _paired_ratio(
                baseline.algorithm_ms, candidate.algorithm_ms,
                "Algorithm (Init + Compute)", key
            )
            if pair in ALGORITHM_SPEEDUP_PAIRS else pd.Series(dtype=float)
        )

        amdahl_raw = float("nan")
        amdahl_valid = False
        if pair == "V3-S vs V3-P" and is_speedup and actual_threads:
            denominator = 1.0 - 1.0 / actual_threads
            if denominator > 1e-12:
                amdahl_raw = (
                    1.0 / compute_speedup - 1.0 / actual_threads
                ) / denominator
                amdahl_valid = math.isfinite(amdahl_raw) and 0.0 <= amdahl_raw <= 1.0

        rows.append({
            **dict(zip(keys, key)),
            "baseline_algorithm": baseline_alg,
            "candidate_algorithm": candidate_alg,
            "baseline_execution_mode": baseline.execution_mode.iloc[0],
            "candidate_execution_mode": candidate.execution_mode.iloc[0],
            "candidate_actual_threads": actual_threads,
            "baseline_compute_median_ms": bc,
            "candidate_compute_median_ms": cc,
            "compute_ratio": compute_ratio,
            "compute_speedup": compute_speedup,
            "compute_efficiency": eff_c,
            "baseline_algorithm_median_ms": ba,
            "candidate_algorithm_median_ms": ca,
            "algorithm_speedup": algorithm_speedup,
            "algorithm_efficiency": algorithm_efficiency,
            "paired_algorithm_ratio_median": (
                paired_algorithm.median() if not paired_algorithm.empty else float("nan")
            ),
            "paired_algorithm_ratio_iqr": (
                paired_algorithm.quantile(0.75) - paired_algorithm.quantile(0.25)
                if not paired_algorithm.empty else float("nan")
            ),
            "paired_compute_ratio_median": (
                paired_compute.median() if not paired_compute.empty else float("nan")
            ),
            "paired_compute_ratio_iqr": (
                paired_compute.quantile(0.75) - paired_compute.quantile(0.25)
                if not paired_compute.empty else float("nan")
            ),
            "baseline_total_median_ms": bt,
            "candidate_total_median_ms": ct,
            "total_ratio": bt / ct,
            "total_speedup": total_speedup,
            "total_efficiency": eff_t,
            "paired_total_ratio_median": paired_total.median(),
            "paired_total_ratio_iqr": (
                paired_total.quantile(0.75) - paired_total.quantile(0.25)
            ),
            "amdahl_serial_fraction_estimate_raw": amdahl_raw,
            "amdahl_estimate_valid_0_to_1": amdahl_valid,
        })
    return pd.DataFrame(rows)


def _safe_suffix(values: tuple) -> str:
    text = "_".join(
        str(value).replace("/", "-").replace("\\", "-").replace(" ", "")
        for value in values
    )
    return re.sub(r"[^A-Za-z0-9_.=-]+", "_", text)[:180] or "default"


def _save_line_plot(
    group: pd.DataFrame, x_col: str, y_col: str, label_col: str,
    title: str, ylabel: str, path: Path, *, log_y: bool = False,
    reference_line: float | None = None,
) -> None:
    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    for label, part in group.groupby(label_col, sort=True):
        part = part.sort_values(x_col)
        ax.plot(part[x_col], part[y_col], marker="o", label=str(label))
    if reference_line is not None:
        ax.axhline(reference_line, linestyle="--", label=f"Reference = {reference_line:g}")
    ax.set_xscale("log")
    if log_y:
        positive = group[y_col].dropna()
        if not positive.empty and (positive > 0).all():
            ax.set_yscale("log")
    ax.set_xlabel("N")
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.grid(True, which="both", alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=180)
    plt.close(fig)


def plot_outputs(
    stats: pd.DataFrame, speed: pd.DataFrame, out: Path,
    config_cols: list[str],
) -> None:
    out.mkdir(parents=True, exist_ok=True)
    phase_dir = out / "phases"
    ratio_dir = out / "ratios_speedup"
    efficiency_dir = out / "efficiency"
    for directory in (phase_dir, ratio_dir, efficiency_dir):
        directory.mkdir(parents=True, exist_ok=True)

    # Absolute phase timings: all four timing phases.
    for metric in TIMES:
        metric_group = stats[stats.metric == metric]
        for (pair, *cfg), group in metric_group.groupby(
            ["pair", *config_cols], dropna=False, sort=False
        ):
            suffix = _safe_suffix(tuple(cfg))
            _save_line_plot(
                group, "n", "median_ms", "algorithm",
                f"{PHASE_LABELS[metric]} | {pair} | {suffix}",
                PHASE_LABELS[metric],
                phase_dir / f"{metric}_{pair.replace(' ', '_')}_{suffix}.png",
                log_y=True,
            )

    # Baseline/candidate ratios or true parallel speedups.
    for (pair, *cfg), group in speed.groupby(
        ["pair", *config_cols], dropna=False, sort=False
    ):
        suffix = _safe_suffix(tuple(cfg))
        is_true_speedup = (
            pair in PARALLEL_SPEEDUP_PAIRS
            and group.baseline_execution_mode.iloc[0] == "Sequential"
            and group.candidate_execution_mode.iloc[0] == "Parallel"
        )
        for scope, speed_col, ratio_col in (
            ("compute", "compute_speedup", "compute_ratio"),
            ("total", "total_speedup", "total_ratio"),
            ("algorithm", "algorithm_speedup", "algorithm_speedup"),
        ):
            if scope == "compute" and pair not in COMPUTE_RATIO_COMPATIBLE_PAIRS:
                continue
            if scope == "algorithm" and pair not in ALGORITHM_SPEEDUP_PAIRS:
                continue
            value_col = speed_col if (is_true_speedup or scope == "algorithm") else ratio_col
            label = (
                "Algorithm-level speedup (Init + Compute)"
                if scope == "algorithm"
                else (
                    f"{scope.title()} speedup"
                    if is_true_speedup
                    else f"{scope.title()} baseline/candidate ratio"
                )
            )
            valid = group.dropna(subset=[value_col])
            if valid.empty:
                continue
            fig, ax = plt.subplots(figsize=(8.5, 5.2))
            valid = valid.sort_values("n")
            ax.plot(valid.n, valid[value_col], marker="o", label=label)
            ax.axhline(1.0, linestyle="--", label="Reference = 1")
            ax.set_xscale("log")
            ax.set_xlabel("N")
            ax.set_ylabel(label)
            ax.set_title(f"{label} | {pair} | {suffix}")
            ax.grid(True, which="both", alpha=0.3)
            ax.legend()
            fig.tight_layout()
            kind = speed_col if is_true_speedup else ratio_col
            fig.savefig(
                ratio_dir / f"{kind}_{pair.replace(' ', '_')}_{suffix}.png",
                dpi=180,
            )
            plt.close(fig)

        # Efficiency chỉ được tính cho các cặp sequential/parallel hợp lệ.
        efficiency_metrics = []
        if is_true_speedup:
            efficiency_metrics.extend([
                ("compute_efficiency", "Compute efficiency"),
                ("total_efficiency", "End-to-end efficiency"),
            ])
        if pair in ALGORITHM_SPEEDUP_PAIRS:
            efficiency_metrics.append((
                "algorithm_efficiency",
                "Algorithm-level efficiency (Init + Compute)",
            ))
        for metric, label in efficiency_metrics:
                valid = group.dropna(subset=[metric])
                if valid.empty:
                    continue
                fig, ax = plt.subplots(figsize=(8.5, 5.2))
                valid = valid.sort_values("n")
                ax.plot(valid.n, valid[metric], marker="o", label=label)
                ax.axhline(1.0, linestyle="--", label="Efficiency = 1")
                ax.set_xscale("log")
                ax.set_xlabel("N")
                ax.set_ylabel(label)
                ax.set_title(f"{label} | {pair} | {suffix}")
                ax.grid(True, which="both", alpha=0.3)
                ax.legend()
                fig.tight_layout()
                fig.savefig(
                    efficiency_dir / f"{metric}_{pair.replace(' ', '_')}_{suffix}.png",
                    dpi=180,
                )
                plt.close(fig)


def main() -> None:
    args = parse_args()
    if args.min_repeats < 1:
        raise ValueError("--min-repeats must be >= 1.")
    df = load_and_validate(args.csv, args.min_repeats)
    config_cols = get_config_columns(df)
    has_domain = all(col in df.columns for col in V2_DOMAIN_COLUMNS)

    metadata_path = args.metadata or args.csv.with_suffix(".metadata.json")
    metadata = validate_metadata(
        metadata_path, df, has_domain, args.allow_missing_metadata
    )

    if args.output_dir.exists() and any(args.output_dir.iterdir()) and not args.overwrite:
        raise FileExistsError(
            f"Output directory is not empty: {args.output_dir}. "
            "Choose another --output-dir or pass --overwrite."
        )
    args.output_dir.mkdir(parents=True, exist_ok=True)

    stats = statistics(df, config_cols)
    speed = speedups(df, config_cols)
    stats.to_csv(args.output_dir / "timing_statistics.csv", index=False)
    speed.to_csv(args.output_dir / "speedup.csv", index=False)
    if metadata is not None:
        (args.output_dir / "analysis_metadata.json").write_text(
            json.dumps(
                {
                    "input_csv": str(args.csv.resolve()),
                    "metadata_sidecar": str(metadata_path.resolve()),
                    "rows": len(df),
                    "n_values": sorted(df.n.unique().astype(int).tolist()),
                    "repeat_values": sorted(df.repeat.unique().astype(int).tolist()),
                    "config_columns": config_cols,
                    "total_ms_semantics": (
                        "End-to-end wall-clock around the complete algorithm call; "
                        "not required to equal init_ms + compute_ms + io_ms."
                    ),
                    "provenance_complete": not any(
                        str(metadata.get(field, "")).lower() == "unknown"
                        for field in ("compiler", "compiler_flags", "openmp_runtime")
                    ),
                    "provenance_unknown_fields": [
                        field for field in ("compiler", "compiler_flags", "openmp_runtime")
                        if str(metadata.get(field, "")).lower() == "unknown"
                    ],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    plot_outputs(stats, speed, args.output_dir, config_cols)
    print(f"Validated {len(df)} rows from: {args.csv}")
    print(f"Analysis output: {args.output_dir}")
    print(f"Timing statistics rows: {len(stats)}")
    print(f"Comparison rows: {len(speed)}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)
