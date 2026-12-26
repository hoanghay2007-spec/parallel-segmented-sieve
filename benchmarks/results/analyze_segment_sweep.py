
import csv
import math
from pathlib import Path

ANALYSIS_DIR = Path("benchmarks/analysis")
OUTPUT_FILE = ANALYSIS_DIR / "segment_sweep_compute_summary.csv"

SEGMENT_SIZES = [
    1024, 4096, 8192, 16384, 32768,
    65536, 131072, 1048576, 4194304
]

REQUIRED_COLUMNS = {
    "pair",
    "algorithm",
    "execution_mode",
    "n",
    "segment_bytes",
    "metric",
    "median_ms",
    "min_ms",
    "max_ms",
    "q1_ms",
    "q3_ms",
    "iqr_ms",
    "std_ms",
    "repeats",
}


def parse_number(row, column):
    value = float(row[column])

    if not math.isfinite(value) or value < 0:
        raise ValueError(
            f"Invalid {column}: {row[column]}"
        )

    return value


def main():
    all_rows = []
    seen_keys = set()

    for segment in SEGMENT_SIZES:
        csv_path = (
            ANALYSIS_DIR
            / f"segment_bytes-{segment}"
            / "timing_statistics.csv"
        )

        if not csv_path.exists():
            raise FileNotFoundError(csv_path)

        with csv_path.open(
            "r", encoding="utf-8-sig", newline=""
        ) as file:
            reader = csv.DictReader(file)

            missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
            if missing:
                raise ValueError(
                    f"{csv_path}: missing columns {sorted(missing)}"
                )

            count = 0

            for row in reader:
                if row["metric"] != "compute_ms":
                    continue

                row_segment = int(row["segment_bytes"])

                if row_segment != segment:
                    raise ValueError(
                        f"Segment mismatch in {csv_path}: "
                        f"{row_segment} != {segment}"
                    )

                repeats = int(row["repeats"])
                if repeats != 15:
                    raise ValueError(
                        f"Unexpected repeats={repeats} "
                        f"in {csv_path}"
                    )

                key = (
                    row["pair"],
                    row["algorithm"],
                    row["execution_mode"],
                    int(row["n"]),
                    segment,
                    row["metric"],
                )

                if key in seen_keys:
                    raise ValueError(
                        f"Duplicate record: {key}"
                    )

                seen_keys.add(key)

                # Validate timing statistics.
                values = {
                    col: parse_number(row, col)
                    for col in (
                        "median_ms",
                        "min_ms",
                        "max_ms",
                        "q1_ms",
                        "q3_ms",
                        "iqr_ms",
                        "std_ms",
                    )
                }

                if not (
                    values["min_ms"]
                    <= values["median_ms"]
                    <= values["max_ms"]
                ):
                    raise ValueError(
                        f"Inconsistent min/median/max: {key}"
                    )

                if values["q1_ms"] > values["q3_ms"]:
                    raise ValueError(
                        f"Inconsistent Q1/Q3: {key}"
                    )

                all_rows.append({
                    "pair": row["pair"],
                    "algorithm": row["algorithm"],
                    "execution_mode": row["execution_mode"],
                    "n": int(row["n"]),
                    "segment_bytes": segment,
                    "median_ms": values["median_ms"],
                    "min_ms": values["min_ms"],
                    "max_ms": values["max_ms"],
                    "q1_ms": values["q1_ms"],
                    "q3_ms": values["q3_ms"],
                    "iqr_ms": values["iqr_ms"],
                    "std_ms": values["std_ms"],
                    "repeats": repeats,
                    "outlier_count_1_5_iqr": int(
                        row["outlier_count_1_5_iqr"]
                    ),
                })

                count += 1

        print(f"Segment {segment:>8}: {count} compute records")

    # Sort for convenient comparison.
    all_rows.sort(
        key=lambda r: (
            r["pair"],
            r["n"],
            r["algorithm"],
            r["execution_mode"],
            r["segment_bytes"],
        )
    )

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT_FILE.open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(all_rows[0].keys())
        )
        writer.writeheader()
        writer.writerows(all_rows)

    print("\n===== SUMMARY =====")
    print(f"Segment configurations: {len(SEGMENT_SIZES)}")
    print(f"Total compute records: {len(all_rows)}")
    print(f"Output: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
