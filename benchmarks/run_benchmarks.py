#!/usr/bin/env python3
"""Run one configuration or a controlled single-factor sweep.

Each configuration gets a unique CSV, JSON metadata sidecar and text log.
No existing result is overwritten. A sweep changes exactly one parameter.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import uuid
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
        import psutil

        value = psutil.cpu_count(logical=False)
        return value if value is not None else "unknown"
    except ImportError:
        return "unknown"


def total_ram_bytes() -> int | str:
    if sys.platform.startswith("linux"):
        try:
            for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) * 1024
        except OSError:
            pass
    if sys.platform == "win32":
        try:
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = MEMORYSTATUSEX()
            status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return int(status.ullTotalPhys)
        except Exception:
            pass
    if sys.platform == "darwin":
        out = command_output(["sysctl", "-n", "hw.memsize"], Path.cwd())
        if out.isdigit():
            return int(out)
    try:
        import psutil

        return int(psutil.virtual_memory().total)
    except ImportError:
        return "unknown"


def cpu_model_name() -> str:
    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            ) as key:
                value, _ = winreg.QueryValueEx(key, "ProcessorNameString")
                if value:
                    return str(value).strip()
        except Exception:
            pass
    detected = platform.processor()
    if detected:
        return detected
    return "unknown"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--executable", type=Path, default=Path("build/sieve_benchmark"))
    p.add_argument(
        "--output",
        type=Path,
        required=True,
        help="CSV base path; sweep outputs receive unique suffixes.",
    )
    p.add_argument("--threads", type=int, default=os.cpu_count() or 1)
    p.add_argument("--segment-bytes", type=int, default=32768)
    p.add_argument("--schedule", choices=("static", "dynamic"), default="static")
    p.add_argument("--v2-chunk", type=int, default=1)
    p.add_argument("--v3-chunk", type=int, default=1)
    p.add_argument(
        "--v2-domain-blocks-per-thread",
        type=int,
        default=4,
        help="Target blocks per thread for V2-domain.",
    )
    p.add_argument(
        "--v2-domain-chunk-blocks",
        type=int,
        default=1,
        help="OpenMP schedule chunk size (in blocks) for V2-domain.",
    )
    p.add_argument(
        "--sweep",
        choices=(
            "threads",
            "segment-bytes",
            "schedule",
            "v2-chunk",
            "v3-chunk",
            "v2-domain-blocks-per-thread",
            "v2-domain-chunk-blocks",
        ),
    )
    p.add_argument("--values", nargs="+", help="Values for the selected one-factor sweep.")
    p.add_argument("--build-type", default="unknown")
    p.add_argument("--compiler", default="unknown")
    p.add_argument("--compiler-flags", default="unknown")
    p.add_argument("--openmp-runtime", default="unknown")
    p.add_argument("--openmp-runtime-version", default="unknown")
    p.add_argument("--warmup-count", type=int, default=1)
    p.add_argument("--repeat-count", type=int, default=15)
    p.add_argument("--dry-run", action="store_true")
    return p.parse_args()


def make_configs(args):
    base = {
        "threads": args.threads,
        "segment_bytes": args.segment_bytes,
        "schedule": args.schedule,
        "v2_chunk": args.v2_chunk,
        "v3_chunk": args.v3_chunk,
        "v2_domain_blocks_per_thread": args.v2_domain_blocks_per_thread,
        "v2_domain_chunk_blocks": args.v2_domain_chunk_blocks,
    }
    for k in (
        "threads",
        "segment_bytes",
        "v2_chunk",
        "v3_chunk",
        "v2_domain_blocks_per_thread",
        "v2_domain_chunk_blocks",
    ):
        if base[k] <= 0:
            raise ValueError(f"{k} must be positive")

    defaults = {
        "threads": [1, 2, 4, 8, 12],
        "segment-bytes": [1024, 4096, 8192, 16384, 32768, 65536, 131072, 1048576, 4194304],
        "schedule": ["static", "dynamic"],
        "v2-chunk": [1, 2, 4, 8],
        "v3-chunk": [1, 2, 4, 8],
        "v2-domain-blocks-per-thread": [1, 2, 4, 8, 16],
        "v2-domain-chunk-blocks": [1, 2, 4, 8],
    }
    if not args.sweep:
        return [base]

    raw = args.values or defaults[args.sweep]
    key = args.sweep.replace("-", "_")
    configs = []
    for value in raw:
        config = dict(base)
        if key in (
            "threads",
            "segment_bytes",
            "v2_chunk",
            "v3_chunk",
            "v2_domain_blocks_per_thread",
            "v2_domain_chunk_blocks",
        ):
            value = int(value)
            if value <= 0:
                raise ValueError(f"{args.sweep} values must be positive")
        elif value not in ("static", "dynamic"):
            raise ValueError(f"Unsupported schedule sweep value: {value}")
        config[key] = value
        configs.append(config)

    if args.sweep == "threads":
        logical = os.cpu_count() or 1
        skipped = [c["threads"] for c in configs if c["threads"] > logical]
        if skipped:
            print(
                f"Skipping requested thread counts above logical processors ({logical}): {skipped}"
            )
        configs = [c for c in configs if c["threads"] <= logical]
        if not configs:
            raise ValueError("No sweep configurations remain after hardware filtering")
    return configs


def safe_stem(path: Path, config: dict, sweep: str | None) -> Path:
    if not sweep:
        return path
    key = sweep.replace("-", "_")
    value = config[key]
    return path.with_name(f"{path.stem}_{key}-{value}{path.suffix}")


def main():
    args = parse_args()
    root = Path(__file__).resolve().parents[1]
    exe = args.executable if args.executable.is_absolute() else root / args.executable
    output_base = args.output if args.output.is_absolute() else root / args.output
    if args.warmup_count != 1 or args.repeat_count != 15:
        raise ValueError("Current benchmark driver fixes warm-up=1 and repeats=15.")
    if not args.dry_run and not exe.is_file():
        raise FileNotFoundError(f"Benchmark executable not found: {exe}")

    configs = make_configs(args)
    env = os.environ.copy()
    env.setdefault("OMP_DYNAMIC", "FALSE")
    commit = command_output(["git", "rev-parse", "HEAD"], root)
    branch_name = command_output(["git", "branch", "--show-current"], root)
    working_tree_status = command_output(["git", "status", "--porcelain"], root)
    if not args.dry_run and (commit == "unknown" or branch_name == "unknown" or working_tree_status != ""):
        raise RuntimeError(
            "Refusing benchmark with unknown Git identity or a dirty working tree. "
            "Commit/stash all source changes first so metadata identifies the exact code measured."
        )
    failures = 0

    for index, config in enumerate(configs, 1):
        csv_path = safe_stem(output_base, config, args.sweep)
        metadata_path = csv_path.with_suffix(".metadata.json")
        log_path = csv_path.with_suffix(".log")
        if csv_path.exists() or metadata_path.exists() or log_path.exists():
            print(
                f"[{index}/{len(configs)}] SKIP existing output: {csv_path}",
                file=sys.stderr,
            )
            failures += 1
            continue

        temp_csv_name = f"benchmark_tmp_{uuid.uuid4().hex}.csv"
        temp_csv_path = root / temp_csv_name
        cmd = [
            str(exe),
            temp_csv_name,
            str(config["threads"]),
            str(config["segment_bytes"]),
            config["schedule"],
            str(config["v2_chunk"]),
            str(config["v3_chunk"]),
            str(config["v2_domain_blocks_per_thread"]),
            str(config["v2_domain_chunk_blocks"]),
        ]
        print(f"[{index}/{len(configs)}] {config}")
        print("  " + " ".join(cmd))
        if args.dry_run:
            continue

        csv_path.parent.mkdir(parents=True, exist_ok=True)
        run = subprocess.run(cmd, cwd=root, env=env, text=True, capture_output=True)
        log_path.write_text(
            "COMMAND: "
            + " ".join(cmd)
            + "\n\nSTDOUT:\n"
            + run.stdout
            + "\nSTDERR:\n"
            + run.stderr,
            encoding="utf-8",
        )
        if run.returncode != 0 or not temp_csv_path.is_file():
            failures += 1
            temp_csv_path.unlink(missing_ok=True)
            print(f"  FAILED exit={run.returncode}; see {log_path}", file=sys.stderr)
            continue

        with temp_csv_path.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))

        expected_pairs = {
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
        expected_n = {1_000_000, 10_000_000, 100_000_000}
        required_columns = {
            "pair",
            "algorithm",
            "n",
            "repeat",
            "actual_threads",
            "requested_threads",
            "v2_domain_blocks_per_thread",
            "v2_domain_chunk_blocks",
            "output_mode",
            "prime_count",
            "valid",
            "marker_alloc_ms",
            "marker_init_ms",
            "marker_alloc_count",
            "marker_reuse_count",
        }
        if not rows:
            failures += 1
            temp_csv_path.unlink(missing_ok=True)
            print(f"  FAILED empty CSV; see {log_path}", file=sys.stderr)
            continue
        missing_columns = required_columns - set(rows[0])
        if missing_columns:
            failures += 1
            temp_csv_path.unlink(missing_ok=True)
            print(
                f"  FAILED CSV schema missing {sorted(missing_columns)}; see {log_path}",
                file=sys.stderr,
            )
            continue
        try:
            observed_pairs = {row["pair"] for row in rows}
            observed_n = {int(row["n"]) for row in rows}
            observed_repeats = {int(row["repeat"]) for row in rows}
            expected_total_rows = len(expected_pairs) * len(expected_n) * 15 * 2
            if len(rows) != expected_total_rows:
                raise ValueError(
                    f"expected {expected_total_rows} records, found {len(rows)}"
                )
            if observed_pairs != expected_pairs:
                raise ValueError(f"comparison matrix mismatch: {sorted(observed_pairs)}")
            if observed_n != expected_n:
                raise ValueError(f"N matrix mismatch: {sorted(observed_n)}")
            if observed_repeats != set(range(1, 16)):
                raise ValueError(f"repeat IDs mismatch: {sorted(observed_repeats)}")
            for pair in expected_pairs:
                pair_rows = [row for row in rows if row["pair"] == pair]
                if len(pair_rows) != 90:
                    raise ValueError(
                        f"{pair}: expected 90 records, found {len(pair_rows)}"
                    )
            actual_threads = sorted({int(row["actual_threads"]) for row in rows})
        except (KeyError, ValueError) as exc:
            failures += 1
            temp_csv_path.unlink(missing_ok=True)
            print(f"  FAILED benchmark matrix: {exc}; see {log_path}", file=sys.stderr)
            continue

        if csv_path.exists():
            temp_csv_path.unlink(missing_ok=True)
            raise FileExistsError(f"Output already exists: {csv_path}")
        temp_csv_path.rename(csv_path)

        metadata = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "commit_hash": commit,
            "git_branch": branch_name,
            "executable_path": str(exe),
            "executable_sha256": sha256_file(exe),
            "executable_size_bytes": exe.stat().st_size,
            "os": platform.platform(),
            "os_name": platform.system(),
            "os_version": platform.version(),
            "cpu_model": cpu_model_name(),
            "cpu_model_source": "Windows registry" if sys.platform == "win32" else "platform.processor",
            "physical_cores": physical_cores(),
            "logical_processors": os.cpu_count() or "unknown",
            "ram_bytes": total_ram_bytes(),
            "compiler": args.compiler,
            "compiler_flags": args.compiler_flags,
            "cxx_standard": "C++17",
            "build_type": args.build_type,
            "openmp_runtime": args.openmp_runtime,
            "openmp_runtime_version": args.openmp_runtime_version,
            "omp_num_threads_env": env.get("OMP_NUM_THREADS", "unset"),
            "omp_dynamic_env": env.get("OMP_DYNAMIC", "unset"),
            "requested_threads": config["threads"],
            "actual_threads_observed": actual_threads,
            "warmup_count": args.warmup_count,
            "repeat_count": args.repeat_count,
            "schedule": config["schedule"],
            "segment_bytes": config["segment_bytes"],
            "v2_chunk_size": config["v2_chunk"],
            "v2_domain_blocks_per_thread": config["v2_domain_blocks_per_thread"],
            "v2_domain_chunk_blocks": config["v2_domain_chunk_blocks"],
            "v3_chunk_size": config["v3_chunk"],
            "output_mode": "CountOnly",
            "csv_file": str(csv_path),
            "metadata_completeness_note": (
                "Unavailable fields are unknown. Executable provenance and "
                "OpenMP runtime should be verified from build configuration."
            ),
        }
        with metadata_path.open("x", encoding="utf-8") as handle:
            json.dump(metadata, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        print(f"  saved {csv_path} and {metadata_path}")

    if args.dry_run:
        print(f"Dry run: {len(configs)} configuration(s); no benchmark executed.")
        return 0
    if failures:
        print(f"{failures} configuration(s) failed or were skipped.", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)