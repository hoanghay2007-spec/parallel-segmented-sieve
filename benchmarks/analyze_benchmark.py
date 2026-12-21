
import sys
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt


# ============================================================
# 1. CAU HINH
# ============================================================

INPUT_CSV = Path(
    sys.argv[1] if len(sys.argv) > 1
    else "benchmark_results_15runs.csv"
)

OUTPUT_DIR = Path("benchmark_analysis")

PAIR_COLUMN = "pair"

TIME_COLUMNS = [
    "init_ms",
    "compute_ms",
    "io_ms",
    "total_ms",
]

EXPECTED_REPEATS = 15

EXPECTED_PAIRS = {
    "Base Sieve",
    "Segmented Sieve",
    "Cache Optimized",
}

EXPECTED_ALGORITHMS = {
    "Base Sieve": {"V1", "V2"},
    "Segmented Sieve": {"V3-S", "V3-P"},
    "Cache Optimized": {"Cache-S", "Cache-P"},
}

EXPECTED_MODES = {
    "V1": "Sequential",
    "V2": "Parallel",
    "V3-S": "Sequential",
    "V3-P": "Parallel",
    "Cache-S": "Sequential",
    "Cache-P": "Parallel",
}


# ============================================================
# 2. DOC CSV
# ============================================================

def load_data(path):
    if not path.exists():
        raise FileNotFoundError(
            f"Khong tim thay file CSV: {path}"
        )

    df = pd.read_csv(path)

    required_columns = {
        "pair",
        "algorithm",
        "execution_mode",
        "order",
        "n",
        "repeat",
        "num_threads",
        "schedule",
        "segment_bytes",
        "v2_chunk_size",
        "v3_chunk_size",
        "prime_count",
        "valid",
        *TIME_COLUMNS,
    }

    missing = required_columns - set(df.columns)

    if missing:
        raise ValueError(
            f"CSV thieu cac cot: {sorted(missing)}"
        )

    if df.empty:
        raise ValueError("CSV khong co du lieu.")

    return df


# ============================================================
# 3. KIEM TRA DU LIEU
# ============================================================

def validate_data(df):
    print("\n========== KIEM TRA DU LIEU ==========")

    # Chuyen cac cot so ve numeric
    numeric_columns = [
        "n",
        "repeat",
        "num_threads",
        "segment_bytes",
        "v2_chunk_size",
        "v3_chunk_size",
        "prime_count",
        "valid",
        *TIME_COLUMNS,
    ]

    for column in numeric_columns:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

    if df[numeric_columns].isna().any().any():
        raise ValueError(
            "Co cot so chua gia tri thieu hoac khong hop le."
        )

    # Kiem tra so ban ghi
    print(f"Tong so ban ghi: {len(df)}")

    expected_records = (
        len(EXPECTED_PAIRS)
        * df["n"].nunique()
        * EXPECTED_REPEATS
        * 2
    )

    if len(df) != expected_records:
        raise ValueError(
            f"Mong doi {expected_records} ban ghi, "
            f"nhung nhan duoc {len(df)}."
        )

    print("So luong ban ghi dung.")

    # Kiem tra valid
    if not df["valid"].isin([0, 1]).all():
        raise ValueError("Cot valid chi duoc chua 0 hoac 1.")

    invalid = df[df["valid"] != 1]

    print(f"So ban ghi khong hop le: {len(invalid)}")

    if not invalid.empty:
        print(invalid.to_string(index=False))
        raise ValueError("Co ket qua thuat toan khong hop le.")

    print("Tat ca ban ghi deu valid = 1.")

    # Kiem tra prime_count
    count_variation = (
        df.groupby("n")["prime_count"].nunique()
    )

    inconsistent = count_variation[count_variation > 1]

    if not inconsistent.empty:
        print(inconsistent)
        raise ValueError(
            "prime_count khong nhat quan giua cac thuat toan."
        )

    print("prime_count nhat quan.")

    # Kiem tra danh sach pair
    actual_pairs = set(df[PAIR_COLUMN].unique())

    print("\nCac cap thuat toan:")
    for pair in sorted(actual_pairs):
        print(f"  - {pair}")

    if actual_pairs != EXPECTED_PAIRS:
        raise ValueError(
            f"Pair khong dung.\n"
            f"Expected: {EXPECTED_PAIRS}\n"
            f"Actual: {actual_pairs}"
        )

    # Kiem tra algorithm cua tung pair
    for pair, expected_algorithms in EXPECTED_ALGORITHMS.items():
        actual_algorithms = set(
            df.loc[
                df[PAIR_COLUMN] == pair,
                "algorithm"
            ]
        )

        if actual_algorithms != expected_algorithms:
            raise ValueError(
                f"{pair}: algorithm khong dung.\n"
                f"Expected: {expected_algorithms}\n"
                f"Actual: {actual_algorithms}"
            )

    # Kiem tra execution_mode
    for algorithm, expected_mode in EXPECTED_MODES.items():
        actual_modes = set(
            df.loc[
                df["algorithm"] == algorithm,
                "execution_mode"
            ]
        )

        if actual_modes != {expected_mode}:
            raise ValueError(
                f"{algorithm}: execution_mode sai: "
                f"{actual_modes}"
            )

    # Kiem tra so lan lap
    repeat_counts = (
        df.groupby([PAIR_COLUMN, "n"])
        .agg(
            unique_repeats=("repeat", "nunique"),
            records=("repeat", "size"),
        )
    )

    print("\nSo lan lap theo pair va N:")
    print(repeat_counts)

    bad_repeats = repeat_counts[
        (repeat_counts["unique_repeats"] != EXPECTED_REPEATS)
        | (repeat_counts["records"] != EXPECTED_REPEATS * 2)
    ]

    if not bad_repeats.empty:
        print(bad_repeats)
        raise ValueError(
            "So lan lap khong dung."
        )

    # Kiem tra moi repeat co dung 1 Sequential va 1 Parallel
    for (pair, n), group in df.groupby([PAIR_COLUMN, "n"]):

        mode_counts = (
            group.groupby(["repeat", "execution_mode"])
            .size()
            .unstack(fill_value=0)
        )

        if not {"Sequential", "Parallel"}.issubset(
            mode_counts.columns
        ):
            raise ValueError(
                f"{pair}, N={n}: thieu execution mode."
            )

        if not (
            (mode_counts["Sequential"] == 1)
            & (mode_counts["Parallel"] == 1)
        ).all():
            raise ValueError(
                f"{pair}, N={n}: repeat bi thieu hoac trung."
            )

    # Kiem tra thoi gian
    if (df[TIME_COLUMNS] < 0).any().any():
        raise ValueError("Phat hien thoi gian am.")

    # Kiem tra tham so
    if (df["num_threads"] < 1).any():
        raise ValueError("num_threads phai >= 1.")

    if (df["n"] < 0).any():
        raise ValueError("N khong duoc am.")

    print("\nTat ca kiem tra du lieu deu thanh cong.")


# ============================================================
# 4. THONG KE THOI GIAN
# ============================================================

def calculate_statistics(df):
    rows = []

    group_columns = [
        PAIR_COLUMN,
        "algorithm",
        "execution_mode",
        "n",
    ]

    for keys, group in df.groupby(group_columns):

        pair, algorithm, mode, n = keys

        for metric in TIME_COLUMNS:

            values = group[metric]

            q1 = values.quantile(0.25)
            q3 = values.quantile(0.75)

            rows.append({
                "pair": pair,
                "algorithm": algorithm,
                "execution_mode": mode,
                "n": n,
                "metric": metric,
                "median_ms": values.median(),
                "min_ms": values.min(),
                "max_ms": values.max(),
                "q1_ms": q1,
                "q3_ms": q3,
                "iqr_ms": q3 - q1,
                "std_ms": values.std(),
            })

    result = pd.DataFrame(rows)

    result.to_csv(
        OUTPUT_DIR / "timing_statistics.csv",
        index=False
    )

    return result


# ============================================================
# 5. TINH SPEEDUP
# ============================================================

def calculate_speedup(df):
    rows = []

    for (pair, n), group in df.groupby([PAIR_COLUMN, "n"]):

        sequential = group[
            group["execution_mode"] == "Sequential"
        ]

        parallel = group[
            group["execution_mode"] == "Parallel"
        ]

        if sequential.empty or parallel.empty:
            raise ValueError(
                f"Thieu Sequential/Parallel: {pair}, N={n}"
            )

        seq_compute = sequential["compute_ms"].median()
        par_compute = parallel["compute_ms"].median()
        seq_total = sequential["total_ms"].median()
        par_total = parallel["total_ms"].median()

        if par_compute <= 0 or par_total <= 0:
            raise ValueError(
                f"Parallel timing khong hop le: {pair}, N={n}"
            )

        rows.append({
            "pair": pair,
            "n": n,
            "sequential_algorithm": sequential["algorithm"].iloc[0],
            "parallel_algorithm": parallel["algorithm"].iloc[0],
            "sequential_compute_median_ms": seq_compute,
            "parallel_compute_median_ms": par_compute,
            "compute_speedup": seq_compute / par_compute,
            "sequential_total_median_ms": seq_total,
            "parallel_total_median_ms": par_total,
            "total_speedup": seq_total / par_total,
        })

    result = pd.DataFrame(rows)

    result.to_csv(
        OUTPUT_DIR / "speedup.csv",
        index=False
    )

    return result


# ============================================================
# 6. VE BIEU DO COMPUTE TIME
# ============================================================

def plot_compute_time(stats):
    data = stats[
        stats["metric"] == "compute_ms"
    ]

    for pair, group in data.groupby(PAIR_COLUMN):

        plt.figure(figsize=(8, 5))

        for algorithm, algorithm_data in group.groupby("algorithm"):

            algorithm_data = algorithm_data.sort_values("n")

            plt.plot(
                algorithm_data["n"],
                algorithm_data["median_ms"],
                marker="o",
                label=algorithm,
            )

        plt.xscale("log")
        plt.yscale("log")

        plt.xlabel("N")
        plt.ylabel("Compute time (ms)")
        plt.title(f"Compute Time - {pair}")

        plt.legend()
        plt.grid(True)

        plt.tight_layout()

        filename = (
            str(pair)
            .replace("/", "_")
            .replace(" ", "_")
        )

        plt.savefig(
            OUTPUT_DIR / f"compute_{filename}.png",
            dpi=200,
        )

        plt.close()


# ============================================================
# 7. VE BIEU DO SPEEDUP
# ============================================================

def plot_speedup(speedup):
    if speedup.empty:
        return

    metrics = [
        ("compute_speedup", "Compute Speedup"),
        ("total_speedup", "End-to-end Speedup"),
    ]

    for pair, group in speedup.groupby(PAIR_COLUMN):
        group = group.sort_values("n")
        filename = (
            str(pair)
            .replace("/", "_")
            .replace(" ", "_")
        )

        for column, label in metrics:
            plt.figure(figsize=(8, 5))
            plt.plot(
                group["n"],
                group[column],
                marker="o",
                label=label,
            )
            plt.axhline(
                y=1.0,
                linestyle="--",
                label="Speedup = 1",
            )
            plt.xscale("log")
            plt.xlabel("N")
            plt.ylabel("Speedup")
            plt.title(f"{label} - {pair}")
            plt.legend()
            plt.grid(True)
            plt.tight_layout()
            plt.savefig(
                OUTPUT_DIR / f"{column}_{filename}.png",
                dpi=200,
            )
            plt.close()


# ============================================================
# 8. IN KET QUA
# ============================================================

def print_results(stats, speedup):

    print("\n========== MEDIAN COMPUTE TIME ==========")

    compute_stats = stats[
        stats["metric"] == "compute_ms"
    ]

    display_columns = [
        "pair",
        "algorithm",
        "execution_mode",
        "n",
        "median_ms",
        "min_ms",
        "max_ms",
        "iqr_ms",
        "std_ms",
    ]

    print(
        compute_stats[display_columns]
        .sort_values(
            ["pair", "n", "execution_mode"]
        )
        .to_string(index=False)
    )

    print("\n========== COMPUTE / END-TO-END SPEEDUP ==========")

    if speedup.empty:
        print("Khong co du lieu Speedup.")
    else:
        print(
            speedup.sort_values(
                ["pair", "n"]
            ).to_string(index=False)
        )


# ============================================================
# 9. MAIN
# ============================================================

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("Doc CSV:", INPUT_CSV.resolve())

    df = load_data(INPUT_CSV)

    validate_data(df)

    stats = calculate_statistics(df)

    speedup = calculate_speedup(df)

    plot_compute_time(stats)

    plot_speedup(speedup)

    print_results(stats, speedup)

    print("\n========== HOAN TAT ==========")
    print("Cac file ket qua duoc luu tai:")
    print(OUTPUT_DIR.resolve())


if __name__ == "__main__":
    main()
