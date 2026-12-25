#!/usr/bin/env python3
"""Run one A1 Dot Product configuration or a controlled single-factor sweep.

Each configuration writes a unique trio (.csv, .metadata.json, .log).
Existing files are never overwritten.
"""
from __future__ import annotations

import argparse
import csv
import ctypes
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import uuid


def command_output(command: list[str], cwd: Path | None = None, timeout: int = 5) -> str:
    try:
        result = subprocess.run(
            command,
            cwd=cwd,
            check=True,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return result.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def detect_cpu_model() -> tuple[str, str]:
    if os.name == "nt":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            ) as key:
                name, _ = winreg.QueryValueEx(key, "ProcessorNameString")
                if isinstance(name, str) and name.strip():
                    return name.strip(), "Windows registry"
        except OSError:
            pass
    elif Path("/proc/cpuinfo").is_file():
        try:
            for line in Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.lower().startswith("model name"):
                    parts = line.split(":", 1)
                    if len(parts) == 2 and parts[1].strip():
                        return parts[1].strip(), "/proc/cpuinfo"
        except OSError:
            pass

    proc = platform.processor()
    return (proc.strip() if proc else "unknown"), "platform.processor"


def detect_physical_cores() -> int | str:
    try:
        import psutil

        val = psutil.cpu_count(logical=False)
        if val is not None:
            return int(val)
    except ImportError:
        pass

    if os.name == "nt":
        out = command_output(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "(Get-CimInstance Win32_Processor | Measure-Object -Property NumberOfCores -Sum).Sum",
            ],
            timeout=5,
        )
        if out.isdigit():
            return int(out)
    return "unknown"


def detect_ram_bytes() -> int | str:
    try:
        import psutil

        return int(psutil.virtual_memory().total)
    except ImportError:
        pass

    if os.name == "nt":
        try:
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

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return int(stat.ullTotalPhys)
        except Exception:
            pass
    elif Path("/proc/meminfo").is_file():
        try:
            for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
                if line.startswith("MemTotal:"):
                    parts = line.split()
                    if len(parts) >= 2 and parts[1].isdigit():
                        return int(parts[1]) * 1024
        except OSError:
            pass
    return "unknown"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--executable", type=Path, required=True)
    p.add_argument(
        "--output",
        type=Path,
        required=True,
        help="CSV base path; sweep runs append _<param>-<value>.",
    )
    p.add_argument("--threads", type=int, default=os.cpu_count() or 1)
    p.add_argument("--schedule", choices=("static", "dynamic"), default="static")
    p.add_argument("--chunk-size", type=int, default=0)
    p.add_argument("--repeat-count", type=int, default=15)
    p.add_argument("--warmup-count", type=int, default=1)
    p.add_argument(
        "--sweep",
        choices=("threads", "schedule", "chunk-size"),
    )
    p.add_argument("--values", nargs="+", help="Values for the selected one-factor sweep.")
    p.add_argument("--build-type", default="Release")
    p.add_argument("--compiler", default="unknown")
    p.add_argument("--compiler-flags", default="unknown")
    p.add_argument("--openmp-runtime", default="unknown")
    p.add_argument("--openmp-runtime-version", default="unknown")
    p.add_argument("--dry-run", action="store_true")
    return p.parse_args()


def make_configs(args: argparse.Namespace) -> list[dict]:
    base = {
        "threads": args.threads,
        "schedule": args.schedule,
        "chunk_size": args.chunk_size,
    }
    if not args.sweep:
        return [base]
    if not args.values:
        raise ValueError("--values is required when --sweep is set.")

    configs: list[dict] = []
    for raw in args.values:
        cfg = dict(base)
        if args.sweep == "threads":
            cfg["threads"] = int(raw)
        elif args.sweep == "schedule":
            if raw not in ("static", "dynamic"):
                raise ValueError(f"Invalid schedule value: {raw}")
            cfg["schedule"] = raw
        elif args.sweep == "chunk-size":
            cfg["chunk_size"] = int(raw)
        configs.append(cfg)
    return configs


def safe_stem(path: Path, config: dict, sweep: str | None) -> Path:
    if not sweep:
        return path
    key = sweep.replace("-", "_")
    value = config[key]
    return path.with_name(f"{path.stem}_{key}-{value}{path.suffix}")


def main() -> int:
    args = parse_args()
    repo_root = Path(__file__).resolve().parents[2]
    exe = args.executable if args.executable.is_absolute() else (Path.cwd() / args.executable)
    output_base = args.output if args.output.is_absolute() else (Path.cwd() / args.output)

    if args.warmup_count != 1:
        raise ValueError("Current A1 driver fixes warmup_count=1.")
    if args.repeat_count < 5 and not args.dry_run:
        raise ValueError("repeat_count must be >= 5 for official A1 benchmarks.")
    if not args.dry_run and not exe.is_file():
        raise FileNotFoundError(f"A1 executable not found: {exe}")

    configs = make_configs(args)
    env = os.environ.copy()
    env.setdefault("OMP_DYNAMIC", "FALSE")

    commit = command_output(["git", "rev-parse", "HEAD"], cwd=repo_root)
    branch_name = command_output(["git", "branch", "--show-current"], cwd=repo_root)
    cpu_model, cpu_source = detect_cpu_model()
    phys_cores = detect_physical_cores()
    logical_procs = os.cpu_count() or "unknown"
    ram_bytes = detect_ram_bytes()
    exe_sha256 = sha256_file(exe) if exe.is_file() else "unknown"
    exe_size = exe.stat().st_size if exe.is_file() else "unknown"

    expected_sizes = {100_000, 1_000_000, 10_000_000, 50_000_000}
    expected_rows = len(expected_sizes) * args.repeat_count * 2
    required_cols = {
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

    failures = 0
    for idx, cfg in enumerate(configs, 1):
        csv_path = safe_stem(output_base, cfg, args.sweep)
        meta_path = csv_path.with_suffix(".metadata.json")
        log_path = csv_path.with_suffix(".log")

        if csv_path.exists() or meta_path.exists() or log_path.exists():
            print(f"[{idx}/{len(configs)}] SKIP existing output: {csv_path}", file=sys.stderr)
            failures += 1
            continue

        temp_csv = csv_path.parent / f".a1_tmp_{uuid.uuid4().hex}.csv"
        cmd = [
            str(exe),
            "--benchmark",
            str(temp_csv),
            str(cfg["threads"]),
            cfg["schedule"],
            str(cfg["chunk_size"]),
            str(args.repeat_count),
        ]

        print(f"[{idx}/{len(configs)}] {cfg}")
        print("  " + " ".join(cmd))
        if args.dry_run:
            continue

        csv_path.parent.mkdir(parents=True, exist_ok=True)
        run = subprocess.run(cmd, cwd=repo_root, env=env, text=True, capture_output=True)
        log_path.write_text(
            "COMMAND: "
            + " ".join(cmd)
            + "\n\nSTDOUT:\n"
            + run.stdout
            + "\nSTDERR:\n"
            + run.stderr,
            encoding="utf-8",
        )

        if run.returncode != 0 or not temp_csv.is_file():
            failures += 1
            temp_csv.unlink(missing_ok=True)
            print(f"  FAILED exit={run.returncode}; see {log_path}", file=sys.stderr)
            continue

        with temp_csv.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))

        try:
            if not rows:
                raise ValueError("empty CSV")
            missing = required_cols - set(rows[0])
            if missing:
                raise ValueError(f"missing columns: {sorted(missing)}")
            if len(rows) != expected_rows:
                raise ValueError(f"expected {expected_rows} rows, found {len(rows)}")
            if {int(r["n"]) for r in rows} != expected_sizes:
                raise ValueError("N matrix mismatch")
            if {int(r["repeat"]) for r in rows} != set(range(1, args.repeat_count + 1)):
                raise ValueError("repeat IDs mismatch")
            if any(r["valid"] != "1" for r in rows):
                raise ValueError("CSV contains invalid accuracy records")
            actual_threads = sorted({int(r["actual_threads"]) for r in rows})
        except (KeyError, ValueError) as exc:
            failures += 1
            temp_csv.unlink(missing_ok=True)
            print(f"  FAILED validation: {exc}; see {log_path}", file=sys.stderr)
            continue

        temp_csv.rename(csv_path)

        metadata = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "commit_hash": commit,
            "git_branch": branch_name,
            "executable_path": str(exe.resolve()),
            "executable_sha256": exe_sha256,
            "executable_size_bytes": exe_size,
            "os": platform.platform(),
            "os_name": platform.system(),
            "os_version": platform.version(),
            "cpu_model": cpu_model,
            "cpu_model_source": cpu_source,
            "physical_cores": phys_cores,
            "logical_processors": logical_procs,
            "ram_bytes": ram_bytes,
            "compiler": args.compiler,
            "compiler_flags": args.compiler_flags,
            "cxx_standard": "C++17",
            "build_type": args.build_type,
            "openmp_runtime": args.openmp_runtime,
            "openmp_runtime_version": args.openmp_runtime_version,
            "omp_num_threads_env": env.get("OMP_NUM_THREADS", "unset"),
            "omp_dynamic_env": env.get("OMP_DYNAMIC", "unset"),
            "requested_threads": cfg["threads"],
            "actual_threads_observed": actual_threads,
            "warmup_count": args.warmup_count,
            "repeat_count": args.repeat_count,
            "schedule": cfg["schedule"],
            "chunk_size": cfg["chunk_size"],
            "seed": 42,
            "data_sizes": sorted(expected_sizes),
            "csv_file": str(csv_path.resolve()),
        }
        with meta_path.open("x", encoding="utf-8") as handle:
            json.dump(metadata, handle, indent=2, ensure_ascii=False)
            handle.write("\n")

        print(f"  saved {csv_path.name} and {meta_path.name}")

    if args.dry_run:
        print(f"Dry run: {len(configs)} configuration(s); no benchmark executed.")
        return 0
    if failures:
        print(f"{failures} configuration(s) failed or were skipped.", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())