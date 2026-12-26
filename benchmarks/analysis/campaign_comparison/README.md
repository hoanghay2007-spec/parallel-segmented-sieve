# Campaign comparison: scheduling, thread scaling and segment size

## Approved data policy

- **V2 baseline:** only `campaign_20261222/rerun_20261222_final.*`.
- **Scheduling:** only the 22-Dec-2026 Static and Dynamic sweeps.
- **Thread scaling:** only the 22-Dec-2026 runs for 1, 2, 4, 8 and 12 requested threads.
- **Segment size:** combine the 22-Dec-2026 16/32/64 KiB runs with the 26-Dec-2026 nine-size sweep.
- **24-Dec-2026:** explicitly excluded; no input path in these scripts refers to that campaign.

The 22-Dec and 26-Dec segment campaigns are retained as separate groups. They differ in schedule (Dynamic vs Static), V2/V3 chunk settings, commit and benchmark executable provenance. Therefore, the combined dataset is a **cross-campaign observation table**, not a controlled single-factor experiment. Repeated observations are summarized separately; repeats from different dates are never pooled.

## Run

From repository root:

```bash
python benchmarks/analysis/analyze_campaign_comparison.py
python benchmarks/analysis/plot_campaign_comparison.py
```

Optional paths:

```bash
python benchmarks/analysis/analyze_campaign_comparison.py --results-dir benchmarks/results --output-dir benchmarks/analysis/campaign_comparison
python benchmarks/analysis/plot_campaign_comparison.py --input-dir benchmarks/analysis/campaign_comparison --output-dir benchmarks/analysis/campaign_comparison/plots
```

The analysis validates the expected prime counts for N=10^6, 10^7 and 10^8, validity flags, 15 repeats, warmup metadata, timing fields and segment sizes. It reports Init, Compute, I/O and Total separately. Statistics include median, min/max, quartiles, IQR and standard deviation.

## Interpretation constraints

1. Compare Static vs Dynamic at the same N, requested/actual thread count, segment size, chunk settings and code provenance. The 22-Dec schedule files are the intended matched comparison; inspect metadata before interpreting.
2. Thread scaling is evaluated using the V2 row from the canonical `V1 vs V2` pair. Report actual thread counts, not only requested counts.
3. Do not compute parallel efficiency from a sequential row whose phase boundaries differ. For this survey, thread scaling plots raw V2 compute medians; derive speedup only against a validated 1-thread V2 baseline with matching algorithm and phase.
4. Segment size plots separate the 22-Dec and 26-Dec campaigns. A difference between dates cannot be attributed solely to segment size because schedule/chunk/provenance differ.
5. No cache-miss or cache-hit conclusion is supported without hardware performance counters.
6. Do not use the 24-Dec dataset in baseline, summary tables, charts or report conclusions.

## PCAM framing

- **Partitioning:** distribute sieve segments/blocks and the independent N cases across workers.
- **Communication:** shared-memory workers access immutable base primes; each worker writes its assigned marker range and contributes local counts.
- **Agglomeration:** chunk adjacent segments to amortize scheduling overhead; chunk size is a separate factor from segment bytes.
- **Mapping:** OpenMP workers are mapped by the runtime to the available logical processors. Record actual team size because requested thread count does not guarantee actual execution.

## Outputs

- `v2_scheduling_20261222.csv`
- `v2_thread_scaling_20261222.csv`
- `segment_size_campaigns_20261222_20261226.csv`
- `provenance.json`
- PNG plots under `plots/`

All results are derived from committed raw CSV and metadata files. No synthetic benchmark values are generated.
