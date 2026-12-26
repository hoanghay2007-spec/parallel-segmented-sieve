# Benchmark result policy

## Authoritative baseline

The report's frozen baseline is the rerun performed on **2026-12-22**:

- Source ref: `benchmark/final-rerun-20261222`
- Source commit: `8d9fa921488b4d9abc533416ad0cc7a2280db9a6`
- CSV: `benchmarks/results/rerun_20261222_final.csv`
- Sidecar metadata: `benchmarks/results/rerun_20261222_final.metadata.json`
- Configuration recorded in metadata: N = 10^6, 10^7, 10^8; 15 repetitions; one warm-up; 16 KiB segment; 12 requested threads; Dynamic schedule; CountOnly.

The baseline CSV and metadata must be copied into the active analysis branch before generating the final report figures. Until then, the source ref above is the canonical provenance pointer, not a claim that those files exist on this branch.

## Excluded from report calculations

All benchmark outputs produced on **2026-12-24** are excluded from the report's official comparison tables, statistics, and figures. This includes files under:

- `benchmarks/results/official_sweeps_20261224/`
- `benchmarks/results/v2_revised_official_20261224.csv` and its sidecars

These files are retained as historical raw data. They must not be deleted or mixed into the 2026-12-22 baseline dataset. Exclusion means "not used for official report calculations", not "invalid measurements".

## New segment-size experiment

The planned one-factor sweep uses the following marker-buffer capacities (bytes):

`1024, 4096, 8192, 16384, 32768, 65536, 131072, 1048576, 4194304`

That is 1, 4, 8, 16, 32, 64, 128 KiB and 1, 4 MiB. Keep N, thread count, scheduling, chunk sizes, output mode, compiler, and machine fixed. Use one warm-up and 15 measured repetitions per configuration.

The 16/32/64/128 KiB values are included as bridge controls against the earlier segment sweep. The new sweep must write to a new result directory and must never overwrite existing data.

## Interpretation constraints

- A segment-size sweep is a controlled experiment only when all non-segment parameters and the measured source commit are identical.
- The marker capacity is the number of odd-only candidates because the implementation uses one `uint8_t` per candidate.
- Buffer allocation time and buffer zero-initialization time must be reported separately from algorithmic marking/counting time, and the timing methodology must state whether parallel values are wall-clock or sum of per-thread durations.
- Buffer reuse alone does not prove fewer cache misses. Cache-miss claims require hardware performance counters.
