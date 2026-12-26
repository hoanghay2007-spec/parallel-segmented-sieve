#!/usr/bin/env python3
"""Plot campaign_comparison CSV outputs. Requires matplotlib; no synthetic data."""
from __future__ import annotations
import argparse
import csv
from pathlib import Path
import matplotlib.pyplot as plt

def load(path: Path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def save_thread(rows, out):
    rows=[r for r in rows if r["metric"]=="compute_ms" and r["execution_mode"]=="Parallel"]
    ns=sorted({int(r["n"]) for r in rows})
    fig, axes=plt.subplots(1,len(ns),figsize=(5*len(ns),4),squeeze=False)
    for ax,n in zip(axes[0],ns):
        subset=sorted([r for r in rows if int(r["n"])==n],key=lambda x:int(x["group"]))
        x=[int(r["group"]) for r in subset]; y=[float(r["median_ms"]) for r in subset]
        ax.plot(x,y,marker="o"); ax.set_title(f"N={n:,}")
        ax.set_xlabel("Requested threads"); ax.set_ylabel("Compute median (ms)")
        ax.set_xticks(x); ax.grid(True,alpha=.3)
    fig.suptitle("V2 thread scaling — 2026-12-22")
    fig.tight_layout(); fig.savefig(out/"v2_thread_scaling_compute.png",dpi=180); plt.close(fig)

def save_schedule(rows,out):
    rows=[r for r in rows if r["metric"]=="compute_ms" and r["execution_mode"]=="Parallel"]
    ns=sorted({int(r["n"]) for r in rows})
    fig,axes=plt.subplots(1,len(ns),figsize=(5*len(ns),4),squeeze=False)
    for ax,n in zip(axes[0],ns):
        subset=[r for r in rows if int(r["n"])==n]
        labels=[r["group"] for r in subset]; vals=[float(r["median_ms"]) for r in subset]
        ax.bar(labels,vals); ax.set_title(f"N={n:,}"); ax.set_ylabel("Compute median (ms)")
        ax.grid(axis="y",alpha=.3)
    fig.suptitle("V2 schedule comparison — 2026-12-22 (12 threads)")
    fig.tight_layout(); fig.savefig(out/"v2_scheduling_compute.png",dpi=180); plt.close(fig)

def save_segments(rows,out):
    rows=[r for r in rows if r["metric"]=="compute_ms" and r["execution_mode"]=="Parallel"
          and ((r["algorithm"]=="V2" and r["pair"]=="V1 vs V2") or\n               (r["algorithm"]=="V3-P" and r["pair"]=="V3-S vs V3-P") or\n               (r["algorithm"]=="Cache-P" and r["pair"]=="Cache-S vs Cache-P"))]
    ns=sorted({int(r["n"]) for r in rows})
    for n in ns:
        fig,ax=plt.subplots(figsize=(8,5))
        for campaign in ("2026-12-22","2026-12-26"):
            for alg in ("V2","V3-P","Cache-P"):
                subset=sorted([r for r in rows if r["campaign"]==campaign and int(r["n"])==n and r["algorithm"]==alg],
                              key=lambda r:int(r["segment_bytes"]))
                if subset:
                    ax.plot([int(r["segment_bytes"])/1024 for r in subset],
                            [float(r["median_ms"]) for r in subset],marker="o",
                            label=f"{alg} / {campaign}")
        ax.set_xscale("log",base=2); ax.set_xlabel("Segment size (KiB, log2)")
        ax.set_ylabel("Compute median (ms)"); ax.set_title(f"Segment-size observations — N={n:,}")
        ax.grid(True,which="both",alpha=.3); ax.legend(fontsize=8)
        fig.tight_layout(); fig.savefig(out/f"segment_size_compute_N{n}.png",dpi=180); plt.close(fig)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--input-dir",type=Path,default=Path("benchmarks/analysis/campaign_comparison"))
    ap.add_argument("--output-dir",type=Path,default=Path("benchmarks/analysis/campaign_comparison/plots"))
    a=ap.parse_args(); a.output_dir.mkdir(parents=True,exist_ok=True)
    save_thread(load(a.input_dir/"v2_thread_scaling_20261222.csv"),a.output_dir)
    save_schedule(load(a.input_dir/"v2_scheduling_20261222.csv"),a.output_dir)
    save_segments(load(a.input_dir/"segment_size_campaigns_20261222_20261226.csv"),a.output_dir)
    print(f"Plots written to {a.output_dir}")

if __name__=="__main__": main()
