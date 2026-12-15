"""Vẽ biểu đồ E1-E6 từ một file CSV của run_benchmarks.py (cần matplotlib).

Ví dụ:
    python benchmarks/plot_results.py benchmarks/results/benchmark_<...>.csv

Điểm là median của total_ms, vạch dọc là khoảng min-max.
Thí nghiệm chưa có số liệu sẽ được bỏ qua.
"""

import argparse
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

from analyze_results import load, summarize
from run_benchmarks import KIB, experiments

NAMES = {"v1": "V1", "v2": "V2", "v3s": "V3-S", "v3p": "V3-P",
         "static": "static", "dynamic": "dynamic",
         "count": "count_only", "collect": "collect_primes"}
# Mỗi đối tượng giữ một màu cố định trên mọi biểu đồ.
COLORS = {"v1": "#257de0", "v2": "#f47230", "v3s": "#00b894", "v3p": "#f2a600",
          "static": "#6a4ce2", "dynamic": "#ec4647",
          "count": "#ee7fac", "collect": "#008a17"}
MARKERS = {"v1": "o", "v2": "s", "v3s": "^", "v3p": "D",
           "static": "o", "dynamic": "s"}
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"

plt.rcParams.update({
    "font.size": 10, "text.color": INK, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": GRID,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID,
    "axes.axisbelow": True, "legend.frameon": False, "savefig.dpi": 200,
})


def power(n):
    """10000000 -> 10^7 (dạng mathtext); N khác thì in nguyên số."""
    digits = str(n)
    if digits == "1" + "0" * (len(digits) - 1):
        return f"$10^{len(digits) - 1}$"
    return f"{n:,}"


def new_figure(panels, title):
    fig, axes = plt.subplots(1, panels, figsize=(1.5 + 4.2 * panels, 4.2),
                             squeeze=False, layout="constrained")
    fig.suptitle(title, x=0.01, ha="left", fontweight="bold")
    return fig, axes[0]


def draw_lines(ax, points, x_of, series_of):
    """Vẽ mỗi series một đường; trục x chia theo log, nhãn đúng các mức đã đo."""
    series = {}
    for config, stats in points:
        series.setdefault(series_of(config), []).append((x_of(config), stats))
    for name, items in series.items():
        items.sort(key=lambda item: item[0])
        xs = [x for x, _ in items]
        ys = [s["total_median_ms"] for _, s in items]
        errors = [[y - s["total_min_ms"] for y, (_, s) in zip(ys, items)],
                  [s["total_max_ms"] - y for y, (_, s) in zip(ys, items)]]
        ax.errorbar(xs, ys, yerr=errors, color=COLORS[name], label=NAMES[name],
                    marker=MARKERS[name], markersize=6, linewidth=2, capsize=3)
    set_x_ticks(ax, sorted({x_of(config) for config, _ in points}))


def set_x_ticks(ax, values):
    ax.set_xscale("log", base=2)
    ax.xaxis.set_major_locator(FixedLocator(values))
    ax.xaxis.set_minor_locator(NullLocator())


def panels_by(points, key):
    groups = {}
    for config, stats in points:
        groups.setdefault(key(config), []).append((config, stats))
    return sorted(groups.items())


def plot_e1(points):
    fig, (ax,) = new_figure(1, "E1. Thời gian chạy theo N")
    draw_lines(ax, points, lambda c: c.n, lambda c: c.variant)
    ax.set_yscale("log")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: power(round(x))))
    ax.set(xlabel="N", ylabel="Tổng thời gian (ms, thang log)")
    ax.legend()
    return fig


def plot_e2(points):
    groups = panels_by(points, lambda c: c.n)
    fig, axes = new_figure(len(groups), "E2. Speedup theo số thread")
    for ax, (n, items) in zip(axes, groups):
        threads = sorted({c.threads for c, _ in items})
        for variant, baseline in (("v2", "v1"), ("v3p", "v3s")):
            line = sorted((c.threads, s[f"speedup_vs_{baseline}"])
                          for c, s in items
                          if c.variant == variant and f"speedup_vs_{baseline}" in s)
            if line:
                ax.plot(*zip(*line), color=COLORS[variant], linewidth=2,
                        marker=MARKERS[variant], markersize=6,
                        label=f"{NAMES[variant]} so với {NAMES[baseline]}")
        ax.plot(threads, threads, color=MUTED, linewidth=1, linestyle="--",
                label="Lý tưởng")
        set_x_ticks(ax, threads)
        ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:g}"))
        ax.set_ylim(bottom=0)
        ax.set(title=f"N = {power(n)}", xlabel="Số thread", ylabel="Speedup (lần)")
    axes[0].legend()
    return fig


def plot_e3(points):
    groups = panels_by(points, lambda c: c.n)
    fig, axes = new_figure(len(groups), "E3. Thời gian chạy theo segment size")
    for ax, (n, items) in zip(axes, groups):
        draw_lines(ax, items, lambda c: c.segment_bytes // KIB, lambda c: c.variant)
        ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:g}"))
        ax.set_ylim(bottom=0)
        ax.set(title=f"N = {power(n)}", xlabel="Segment (KiB)",
               ylabel="Tổng thời gian (ms)")
    axes[0].legend()
    return fig


def plot_schedule(points, title, panel_key, panel_title, unit):
    groups = panels_by(points, panel_key)
    fig, axes = new_figure(len(groups), title)
    for ax, (key, items) in zip(axes, groups):
        draw_lines(ax, items, lambda c: c.chunk, lambda c: c.schedule)
        ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:g}"
                                                   if x < 1e5 else f"{x:.0f}"))
        ax.set_ylim(bottom=0)
        ax.set(title=panel_title(key), xlabel=f"Chunk ({unit})",
               ylabel="Tổng thời gian (ms)")
    axes[0].legend()
    return fig


def plot_e4(points):
    return plot_schedule(points, "E4. Lập lịch V3-P", lambda c: c.threads,
                         lambda t: f"{t} threads", "segment")


def plot_e5(points):
    return plot_schedule(points, "E5. Lập lịch V2", lambda c: c.n,
                         lambda n: f"N = {power(n)}", "lần lặp")


def plot_e6(points):
    fig, (ax,) = new_figure(1, "E6. Ảnh hưởng của output mode")
    stats_of = {(c.variant, c.output): s for c, s in points}
    variants = [v for v in ("v1", "v3s", "v3p") if any(k[0] == v for k in stats_of)]
    for offset, output in ((-0.2, "count"), (0.2, "collect")):
        present = [(i, stats_of[v, output]) for i, v in enumerate(variants)
                   if (v, output) in stats_of]
        if not present:
            continue
        medians = [s["total_median_ms"] for _, s in present]
        errors = [[m - s["total_min_ms"] for m, (_, s) in zip(medians, present)],
                  [s["total_max_ms"] - m for m, (_, s) in zip(medians, present)]]
        bars = ax.bar([i + offset for i, _ in present], medians, width=0.36,
                      color=COLORS[output], label=NAMES[output], yerr=errors,
                      error_kw={"ecolor": INK, "elinewidth": 1, "capsize": 3})
        ax.bar_label(bars, fmt="%.0f", padding=3, color=INK)
    ax.set_xticks(range(len(variants)), [NAMES[v] for v in variants])
    ax.set_ylabel("Tổng thời gian (ms)")
    ax.legend()
    return fig


PLOTS = {"E1": plot_e1, "E2": plot_e2, "E3": plot_e3, "E4": plot_e4,
         "E5": plot_e5, "E6": plot_e6}


def main():
    parser = argparse.ArgumentParser(description="Plot benchmark results")
    parser.add_argument("csv", type=Path)
    parser.add_argument("--out-dir", type=Path,
                        help="default: <csv name>_charts next to the CSV")
    args = parser.parse_args()

    summary = summarize(load(args.csv))
    out_dir = args.out_dir or args.csv.with_name(args.csv.stem + "_charts")
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, configs in experiments().items():
        points = [(c, summary[c]) for c in configs if c in summary]
        if len(points) < len(configs):
            print(f"{name}: {len(points)}/{len(configs)} configurations measured",
                  file=sys.stderr)
        if not points:
            continue
        fig = PLOTS[name](points)
        path = out_dir / f"{name}.png"
        fig.savefig(path)
        plt.close(fig)
        print(f"Saved {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
