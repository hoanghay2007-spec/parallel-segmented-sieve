#!/usr/bin/env python3
"""Tạo lại số liệu của các bảng 6.2-6.5 và phần biến động ở mục 6.8.

Chỉ dùng thư viện chuẩn. Đọc trực tiếp CSV gốc, không ghi file.
Cách chạy (từ thư mục gốc của repo):  python benchmarks/report_tables.py
"""
import csv
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

RESULTS = Path(__file__).resolve().parent / "results"
RERUN = RESULTS / "rerun_20261222"
MAIN = RERUN / "rerun_20261222_final.csv"
V2_DOMAIN = RESULTS / "v2_revised_official_20261224.csv"
NS = (10**6, 10**7, 10**8)
REPEATS = 15
CONFIG_KEYS = ("commit_hash", "requested_threads", "schedule",
               "segment_bytes", "v2_chunk_size", "v3_chunk_size")


def quantile(values, p):
    """Phân vị nội suy tuyến tính giữa các số đo đã sắp xếp."""
    v = sorted(values)
    pos = (len(v) - 1) * p
    low = int(pos)
    high = min(low + 1, len(v) - 1)
    return v[low] + (v[high] - v[low]) * (pos - low)


def metadata(path):
    return json.loads(path.with_suffix(".metadata.json").read_text(encoding="utf-8"))


def load(path, expected_rows):
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != expected_rows:
        raise SystemExit(f"{path.name}: cần {expected_rows} dòng, có {len(rows)}")
    if any(row["valid"] != "1" for row in rows):
        raise SystemExit(f"{path.name}: có bản ghi không đạt kiểm tra prime_count")
    times, threads = defaultdict(list), defaultdict(set)
    for row in rows:
        key = (row["pair"], int(row["n"]), row["algorithm"])
        times[key].append(float(row["total_ms"]))
        threads[key].add(int(row["actual_threads"]))
    for key, values in times.items():
        if len(values) != REPEATS:
            raise SystemExit(f"{path.name}: {key} có {len(values)} lần lặp")
    return times, threads


def table(title, data, base, other, efficiency_threads=None):
    times, threads = data
    pair = f"{base} vs {other}"
    print(f"\n{title}: {pair} (total_ms)")
    for n in NS:
        cells, medians = [], []
        for algorithm in (base, other):
            v = times[(pair, n, algorithm)]
            med = statistics.median(v)
            iqr = quantile(v, 0.75) - quantile(v, 0.25)
            medians.append(med)
            used = sorted(threads[(pair, n, algorithm)])
            cells.append(f"{algorithm} {med:.2f} [{min(v):.2f} -- {max(v):.2f}] "
                         f"IQR {iqr:.2f} ({100 * iqr / med:.1f}%) luồng {used}")
        ratio = medians[0] / medians[1]
        tail = f" | E = {ratio / efficiency_threads:.2f}" if efficiency_threads else ""
        print(f"  N={n:>9} | {cells[0]} | {cells[1]} | tỷ số {ratio:.2f}{tail}")


def variability(main):
    n = 10**8
    for algorithm in ("V3-S", "V3-P"):
        meds = [statistics.median(v) for (_, size, name), v in main[0].items()
                if size == n and name == algorithm]
        print(f"  {algorithm} qua các cặp của lần đo chính: "
              f"{min(meds):.2f} -- {max(meds):.2f} ms")
    reference = metadata(MAIN)
    files = [p for p in sorted(RERUN.glob("*.csv"))
             if all(metadata(p)[k] == reference[k] for k in CONFIG_KEYS)]
    print(f"  Số file cùng cấu hình và commit: {len(files)}")
    loaded = [load(p, 630)[0] for p in files]
    for base, other in (("V1", "V3-S"), ("V3-S", "V3-P"), ("V1", "V3-P")):
        pair = f"{base} vs {other}"
        ratios = [statistics.median(t[(pair, n, base)]) /
                  statistics.median(t[(pair, n, other)]) for t in loaded]
        print(f"  {base}/{other}: {min(ratios):.2f} -- {max(ratios):.2f}")


def run():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main_data = load(MAIN, 630)
    table("Bảng 6.2", load(V2_DOMAIN, 810), "V1", "V2-Domain")
    table("Bảng 6.3", main_data, "V1", "V3-S")
    table("Bảng 6.4", main_data, "V3-S", "V3-P",
          efficiency_threads=metadata(MAIN)["requested_threads"])
    table("Bảng 6.5", main_data, "V1", "V3-P")
    print("\nMục 6.8, biến động ở N = 10^8")
    variability(main_data)


if __name__ == "__main__":
    run()
