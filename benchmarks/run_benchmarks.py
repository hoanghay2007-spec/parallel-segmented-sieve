"""Chạy ma trận thí nghiệm E1-E6 (docs/experiments.md, mục 3.1) và lưu CSV.

Ví dụ:
    python benchmarks/run_benchmarks.py --dry-run
    python benchmarks/run_benchmarks.py --experiments E1 E2
"""

import argparse
import csv
import json
import os
import platform
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent
KIB = 1024
V2_CHUNK = 16384

FIELDS = [
    "timestamp", "commit", "variant", "N", "threads", "segment_bytes",
    "schedule", "chunk_size", "output_mode", "run_id", "init_ms",
    "compute_ms", "io_ms", "total_ms", "count", "correctness", "compiler",
    "compiler_flags",
]


class Config(NamedTuple):
    """Một cấu hình đo. None nghĩa là yếu tố không áp dụng cho variant đó."""

    variant: str
    n: int
    threads: int
    segment_bytes: int | None
    schedule: str | None
    chunk: int | None
    output: str


def make(variant, n, threads=8, segment=32 * KIB, schedule="static",
         chunk=None, output="count"):
    """Tạo cấu hình, các yếu tố không truyền vào giữ giá trị mặc định."""
    parallel = variant in ("v2", "v3p")
    if parallel and chunk is None:
        chunk = V2_CHUNK if variant == "v2" else 1
    return Config(
        variant, n,
        threads if parallel else 1,
        segment if variant in ("v3s", "v3p") else None,
        schedule if parallel else None,
        chunk if parallel else None,
        output,
    )


def experiments():
    """Trả về các cấu hình của từng thí nghiệm, kể cả cấu hình trùng nhau."""
    sizes = (10**7, 10**8, 10**9)
    return {
        "E1": [make(v, n) for n in sizes for v in ("v1", "v2", "v3s", "v3p")],
        "E2": [make(v, n, threads=t) for n in sizes for v in ("v2", "v3p")
               for t in (1, 2, 4, 8, 16)],
        "E3": [make(v, n, segment=k * KIB) for n in sizes[1:]
               for v in ("v3s", "v3p")
               for k in (4, 8, 16, 32, 64, 128, 256, 512, 1024)],
        "E4": [make("v3p", 10**9, threads=t, schedule=s, chunk=c)
               for t in (8, 16) for s in ("static", "dynamic")
               for c in (1, 4, 16, 64)],
        "E5": [make("v2", n, schedule=s, chunk=c) for n in sizes[1:]
               for s in ("static", "dynamic")
               for c in (64, 1024, 16384, 262144)],
        "E6": [make(v, 10**8, output=o) for v in ("v1", "v3s", "v3p")
               for o in ("count", "collect")],
    }


def command(exe, config, runs, warmup, io_file):
    args = [str(exe), "--variant", config.variant, "--n", str(config.n),
            "--threads", str(config.threads), "--output", config.output,
            "--runs", str(runs), "--warmup", str(warmup)]
    if config.segment_bytes is not None:
        args += ["--segment-bytes", str(config.segment_bytes)]
    if config.schedule is not None:
        args += ["--schedule", config.schedule, "--chunk", str(config.chunk)]
    if config.output == "collect":
        args += ["--io-file", str(io_file)]
    return args


def git_commit():
    """Hash commit hiện tại; thêm '-dirty' nếu mã nguồn có thay đổi chưa commit."""
    def git(*args):
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    sources = ("include", "src", "benchmarks/benchmark.cpp", "CMakeLists.txt")
    dirty = git("status", "--porcelain", "--", *sources)
    return git("rev-parse", "--short", "HEAD") + ("-dirty" if dirty else "")


def cpu_name():
    if sys.platform == "win32":
        import winreg
        key = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as handle:
            return winreg.QueryValueEx(handle, "ProcessorNameString")[0].strip()
    return platform.processor()


def environment(commit, runs, warmup):
    return {
        "started": datetime.now().astimezone().isoformat(timespec="seconds"),
        "commit": commit,
        "cpu": cpu_name(),
        "logical_cpus": os.cpu_count(),
        "os": platform.platform(),
        "python": platform.python_version(),
        "omp_env": {k: v for k, v in os.environ.items()
                    if k.startswith(("OMP_", "GOMP_"))},
        "runs": runs,
        "warmup": warmup,
    }


def main():
    parser = argparse.ArgumentParser(description="Run benchmark experiments")
    suffix = ".exe" if sys.platform == "win32" else ""
    parser.add_argument("--exe", type=Path,
                        default=ROOT / "build" / f"benchmark{suffix}")
    parser.add_argument("--experiments", nargs="+", metavar="E",
                        choices=list(experiments()), default=list(experiments()))
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--warmup", type=int, default=1)
    parser.add_argument("--max-n", type=int, help="skip configurations above this N")
    parser.add_argument("--out-dir", type=Path,
                        default=ROOT / "benchmarks" / "results")
    parser.add_argument("--dry-run", action="store_true",
                        help="print the commands without running them")
    args = parser.parse_args()

    # dict.fromkeys bỏ cấu hình trùng nhưng giữ nguyên thứ tự.
    matrix = experiments()
    configs = list(dict.fromkeys(
        c for name in args.experiments for c in matrix[name]
        if args.max_n is None or c.n <= args.max_n))
    io_file = ROOT / "benchmarks" / "tmp" / "primes.bin"

    if args.dry_run:
        for config in configs:
            print(" ".join(command(args.exe, config, args.runs, args.warmup, io_file)))
        print(f"{len(configs)} configurations, {len(configs) * args.runs} runs")
        return 0
    if not args.exe.is_file():
        parser.error(f"benchmark not found: {args.exe} (build it first)")

    io_file.parent.mkdir(parents=True, exist_ok=True)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    commit = git_commit()
    stem = args.out_dir / f"benchmark_{datetime.now():%Y%m%d_%H%M%S}"
    csv_path = stem.with_suffix(".csv")
    stem.with_suffix(".json").write_text(
        json.dumps(environment(commit, args.runs, args.warmup), indent=2),
        encoding="utf-8")

    failures = 0
    with csv_path.open("x", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, FIELDS)
        writer.writeheader()
        for index, config in enumerate(configs, 1):
            print(f"[{index}/{len(configs)}] {config}", flush=True)
            timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
            result = subprocess.run(
                command(args.exe, config, args.runs, args.warmup, io_file),
                capture_output=True, text=True)
            rows = list(csv.DictReader(result.stdout.splitlines()))
            for row in rows:
                writer.writerow({"timestamp": timestamp, "commit": commit, **row})
            # Giữ lại dấu vết của cấu hình bị lỗi thay vì bỏ qua âm thầm.
            if len(rows) != args.runs:
                writer.writerow({
                    "timestamp": timestamp, "commit": commit,
                    "variant": config.variant, "N": config.n,
                    "threads": config.threads,
                    "segment_bytes": config.segment_bytes,
                    "schedule": config.schedule, "chunk_size": config.chunk,
                    "output_mode": config.output, "correctness": "error"})
            file.flush()
            if result.returncode != 0 or len(rows) != args.runs:
                failures += 1
                print(f"  FAILED (exit {result.returncode}): "
                      f"{result.stderr.strip()}", file=sys.stderr)
    io_file.unlink(missing_ok=True)

    print(f"Saved {csv_path}")
    if failures:
        print(f"{failures} configurations failed", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
