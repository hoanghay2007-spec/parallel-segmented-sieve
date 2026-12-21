#!/usr/bin/env python3
"""Run one reproducible benchmark configuration and write a JSON sidecar.

The script intentionally runs one configuration per invocation. This avoids
silently mixing parameter sweeps; callers can invoke it repeatedly with
distinct output stems. Existing result files are never overwritten.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from datetime import datetime, timezone


def command_output(command: list[str], cwd: Path) -> str:
    try:
        result = subprocess.run(
            command, cwd=cwd, check=True, capture_output=True, text=True
        )
        return result.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def physical_cores() -> int | str:
    try:
        import psutil  # optional
        value = psutil.cpu_count(logical=False)
        return value if value is not None else "unknown"
    except ImportError:
        return "unknown"


def total_ram_bytes() -> int | str:
    if sys.platform.startswith("linux"):
        try:
            for line in Path("/proc/meminfo").read_text().splitlines():
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) * 1024
        except OSError:
            pass
    if sys.platform == "win32":
        return "unknown"
    try:
        return int(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"))
    except (ValueError, OSError, AttributeError):
        return "unknown"


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--executable", type=Path, default=Path("build/sieve_benchmark"))
    p.add_argument("--output", type=Path, required=True, help="New CSV path; must not exist.")
    p.add_argument("--threads", type=int, default=os.cpu_count() or 1)
    p.add_argument("--segment-bytes", type=int, default=32768)
    p.add_argument("--schedule", choices=("static", "dynamic"), default="static")
    p.add_argument("--v2-chunk", type=int, default=1)
    p.add_argument("--v3-chunk", type=int, default=1)
    p.add_argument("--build-type", default="unknown")
    p.add_argument("--compiler", default="unknown")
    p.add_argument("--compiler-flags", default="unknown")
    p.add_argument("--warmup-count", type=int, default=1)
    p.add_argument("--repeat-count", type=int, default=15)
    return p.parse_args()


def main():
    args = parse_args()
    root = Path(__file__).resolve().parents[1]
    exe = args.executable if args.executable.is_absolute() else root / args.executable
    output = args.output if args.output.is_absolute() else root / args.output
    metadata_path = output.with_suffix(".metadata.json")

    if args.threads < 1 or args.segment_bytes < 1 or args.v2_chunk < 1 or args.v3_chunk < 1:
        raise ValueError("threads, segment-bytes and chunk sizes must be positive")
    if args.warmup_count != 1 or args.repeat_count != 15:
        raise ValueError("Current C++ benchmark fixes warm-up=1 and repeats=15; requested values must match.")
    if not exe.is_file():
        raise FileNotFoundError(f"Benchmark executable not found: {exe}")
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists() or metadata_path.exists():
        raise FileExistsError(f"Refusing to overwrite {output} or {metadata_path}")

    env = os.environ.copy()
    env.setdefault("OMP_DYNAMIC", "FALSE")
    cmd = [
        str(exe), str(output), str(args.threads), str(args.segment_bytes),
        args.schedule, str(args.v2_chunk), str(args.v3_chunk),
    ]
    run = subprocess.run(cmd, cwd=root, env=env, text=True)
    if run.returncode != 0:
        raise RuntimeError(f"Benchmark executable failed with exit code {run.returncode}")

    with output.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise RuntimeError("Benchmark produced an empty CSV")
    actual_threads = sorted({int(row["actual_threads"]) for row in rows})
    metadata = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "commit_hash": command_output(["git", "rev-parse", "HEAD"], root),
        "git_branch": command_output(["git", "branch", "--show-current"], root),
        "os": platform.platform(),
        "os_name": platform.system(),
        "os_version": platform.version(),
        "cpu_model": platform.processor() or "unknown",
        "physical_cores": physical_cores(),
        "logical_processors": os.cpu_count() or "unknown",
        "ram_bytes": total_ram_bytes(),
        "compiler": args.compiler,
        "compiler_flags": args.compiler_flags,
        "cxx_standard": "C++17",
        "build_type": args.build_type,
        "openmp_runtime": "unknown (not exposed by benchmark executable)",
        "omp_num_threads_env": env.get("OMP_NUM_THREADS", "unset"),
        "omp_dynamic_env": env.get("OMP_DYNAMIC", "unset"),
        "requested_threads": args.threads,
        "actual_threads_observed": actual_threads,
        "warmup_count": args.warmup_count,
        "repeat_count": args.repeat_count,
        "schedule": args.schedule,
        "segment_bytes": args.segment_bytes,
        "v2_chunk_size": args.v2_chunk,
        "v3_chunk_size": args.v3_chunk,
        "output_mode": "CountOnly",
        "csv_file": str(output.relative_to(root)),
        "metadata_completeness_note": "Unknown values are explicit; compiler flags and OpenMP runtime must be supplied/verified by the operator.",
    }
    with metadata_path.open("x", encoding="utf-8") as handle:
        json.dump(metadata, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    print(f"CSV: {output}")
    print(f"Metadata: {metadata_path}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)
