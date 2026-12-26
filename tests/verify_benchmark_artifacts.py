#!/usr/bin/env python3
"""Verify raw benchmark CSV, metadata JSON and log triplets."""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path
import sys


EXPECTED_PAIRS_9 = {
    "V1 vs V2",
    "V1 vs V2-Domain",
    "V2 vs V2-Domain",
    "V1 vs V3-S",
    "V3-S vs V3-P",
    "V1 vs V3-P",
    "Cache-S vs Cache-P",
    "V3-S vs Cache-S",
    "V3-P vs Cache-P",
}
EXPECTED_PAIRS_7 = EXPECTED_PAIRS_9 - {
    "V1 vs V2-Domain",
    "V2 vs V2-Domain",
}
EXPECTED_N = {1_000_000, 10_000_000, 100_000_000}


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    result_dir = root / "benchmarks" / "results"
    csv_files = sorted(result_dir.glob("*.csv"))

    # Repository sạch có thể chưa có dữ liệu benchmark.
    # Khi đó bỏ qua kiểm tra artifact thay vì làm CTest thất bại.
    if not csv_files:
        print("SKIP: No benchmark raw CSV files found.")
        return 0

    for csv_path in csv_files:
        stem = csv_path.with_suffix("")
        metadata_path = stem.with_suffix(".metadata.json")
        log_path = stem.with_suffix(".log")

        for required in (metadata_path, log_path):
            if not required.is_file():
                raise RuntimeError(
                    f"{csv_path.name}: missing companion file {required.name}"
                )

        with csv_path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            fieldnames = set(reader.fieldnames or [])
            rows = list(reader)

        has_v2_domain = {
            "v2_domain_blocks_per_thread",
            "v2_domain_chunk_blocks",
        }.issubset(fieldnames)
        expected_rows = 810 if has_v2_domain else 630
        expected_pairs = EXPECTED_PAIRS_9 if has_v2_domain else EXPECTED_PAIRS_7

        if len(rows) != expected_rows:
            raise RuntimeError(
                f"{csv_path.name}: expected {expected_rows} raw records, found {len(rows)}"
            )

        required_columns = {
            "pair", "algorithm", "execution_mode", "order", "n", "repeat",
            "actual_threads", "requested_threads", "schedule", "output_mode",
            "segment_bytes", "v2_chunk_size", "v3_chunk_size",
            "init_ms", "compute_ms", "io_ms", "total_ms",
            "prime_count", "valid",
        }
        missing = required_columns - fieldnames
        if missing:
            raise RuntimeError(
                f"{csv_path.name}: missing required columns: {sorted(missing)}"
            )

        try:
            observed_pairs = {row["pair"] for row in rows}
            observed_n = {int(row["n"]) for row in rows}
            observed_repeats = {int(row["repeat"]) for row in rows}
            for row in rows:
                if int(row["valid"]) != 1:
                    raise RuntimeError(
                        f"{csv_path.name}: invalid benchmark record"
                    )
                if int(row["actual_threads"]) < 1:
                    raise RuntimeError(
                        f"{csv_path.name}: actual_threads must be positive"
                    )
                if int(row["actual_threads"]) > int(row["requested_threads"]):
                    raise RuntimeError(
                        f"{csv_path.name}: actual_threads exceeds requested_threads"
                    )
                for column in ("init_ms", "compute_ms", "io_ms", "total_ms"):
                    if float(row[column]) < 0:
                        raise RuntimeError(
                            f"{csv_path.name}: negative {column}"
                        )
        except (KeyError, TypeError, ValueError) as exc:
            raise RuntimeError(f"{csv_path.name}: malformed numeric fields: {exc}")

        if observed_pairs != expected_pairs:
            raise RuntimeError(
                f"{csv_path.name}: comparison matrix mismatch: {sorted(observed_pairs)}"
            )
        if observed_n != EXPECTED_N:
            raise RuntimeError(
                f"{csv_path.name}: N matrix mismatch: {sorted(observed_n)}"
            )
        if observed_repeats != set(range(1, 16)):
            raise RuntimeError(
                f"{csv_path.name}: repeat IDs mismatch: {sorted(observed_repeats)}"
            )
        for pair in expected_pairs:
            pair_rows = [row for row in rows if row["pair"] == pair]
            if len(pair_rows) != 90:
                raise RuntimeError(
                    f"{csv_path.name}: {pair}: expected 90 records, found {len(pair_rows)}"
                )

        # A valid row count is insufficient: reject duplicated/missing
        # algorithm/configuration/repeat observations within the matrix.
        identity_columns = [
            "pair", "algorithm", "n", "requested_threads", "schedule",
            "segment_bytes", "v2_chunk_size", "v3_chunk_size", "output_mode",
        ]
        if has_v2_domain:
            identity_columns.extend([
                "v2_domain_blocks_per_thread", "v2_domain_chunk_blocks",
            ])
        seen = set()
        for row in rows:
            identity = tuple(row[column] for column in identity_columns) + (row["repeat"],)
            if identity in seen:
                raise RuntimeError(
                    f"{csv_path.name}: duplicate algorithm/configuration/repeat row: {identity}"
                )
            seen.add(identity)

        for pair in expected_pairs:
            for n in EXPECTED_N:
                for algorithm in {row["algorithm"] for row in rows if row["pair"] == pair}:
                    subset = [
                        row for row in rows
                        if row["pair"] == pair
                        and int(row["n"]) == n
                        and row["algorithm"] == algorithm
                    ]
                    repeats = [int(row["repeat"]) for row in subset]
                    if len(repeats) != 15 or set(repeats) != set(range(1, 16)):
                        raise RuntimeError(
                            f"{csv_path.name}: {pair}/{algorithm}/N={n}: "
                            "expected each repeat ID 1..15 exactly once"
                        )

        known_counts = {
            1_000_000: 78_498,
            10_000_000: 664_579,
            100_000_000: 5_761_455,
        }
        for n, expected_count in known_counts.items():
            n_rows = [row for row in rows if int(row["n"]) == n]
            counts = {int(row["prime_count"]) for row in n_rows}
            if counts != {expected_count}:
                raise RuntimeError(
                    f"{csv_path.name}: N={n}: prime_count mismatch, found {sorted(counts)}"
                )

        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if metadata.get("repeat_count") != 15:
            raise RuntimeError(f"{metadata_path.name}: repeat_count must be 15")
        # The 2026-12-22 report baseline is a frozen historical artifact.
        # Its original sidecar predates executable provenance fields and is
        # intentionally preserved byte-for-byte (see RESULTS_POLICY.md).
        # Exempt only this exact CSV + source commit; all new artifacts must
        # provide both executable provenance fields.
        is_frozen_baseline = (
            csv_path.name == "rerun_20261222_final.csv"
            and metadata.get("commit_hash")
            == "8d9fa921488b4d9abc533416ad0cc7a2280db9a6"
        )
        required_metadata = {
            "timestamp_utc", "commit_hash", "git_branch", "os", "cpu_model",
            "physical_cores", "logical_processors", "ram_bytes", "compiler",
            "compiler_flags", "cxx_standard", "build_type", "openmp_runtime",
            "omp_num_threads_env", "omp_dynamic_env", "requested_threads",
            "actual_threads_observed", "warmup_count", "repeat_count",
        }
        if not is_frozen_baseline:
            required_metadata.update({
                "executable_sha256", "executable_size_bytes",
            })
        missing_metadata = required_metadata - set(metadata)
        if missing_metadata:
            raise RuntimeError(
                f"{metadata_path.name}: missing metadata fields: {sorted(missing_metadata)}"
            )
        if int(metadata["requested_threads"]) != int(rows[0]["requested_threads"]):
            raise RuntimeError(
                f"{metadata_path.name}: requested_threads does not match CSV"
            )
        if "executable_sha256" in metadata:
            executable_sha256 = metadata["executable_sha256"]
            if not isinstance(executable_sha256, str) or not re.fullmatch(
                r"[0-9a-f]{64}", executable_sha256
            ):
                raise RuntimeError(
                    f"{metadata_path.name}: executable_sha256 must be a 64-character lowercase SHA-256"
                )
        if "executable_size_bytes" in metadata and (
            not isinstance(metadata["executable_size_bytes"], int)
            or metadata["executable_size_bytes"] <= 0
        ):
            raise RuntimeError(
                f"{metadata_path.name}: executable_size_bytes must be a positive integer"
            )
        observed_threads = sorted({int(row["actual_threads"]) for row in rows})
        if sorted(metadata["actual_threads_observed"]) != observed_threads:
            raise RuntimeError(
                f"{metadata_path.name}: actual_threads_observed does not match CSV"
            )
        if has_v2_domain:
            for key in ("v2_domain_blocks_per_thread", "v2_domain_chunk_blocks"):
                if key not in metadata:
                    raise RuntimeError(
                        f"{metadata_path.name}: missing {key} for V2-domain CSV"
                    )

        log_text = log_path.read_text(encoding="utf-8")
        if "Benchmark hoan tat." not in log_text:
            raise RuntimeError(
                f"{log_path.name}: benchmark completion marker missing"
            )

    print(f"Verified {len(csv_files)} CSV/JSON/log benchmark triplets.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)