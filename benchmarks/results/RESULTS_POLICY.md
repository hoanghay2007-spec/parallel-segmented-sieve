# Benchmark result policy

## Authoritative baseline

The report's frozen baseline is the rerun performed on **2026-12-22**:

- Source ref: `benchmark/final-rerun-20261222`
- Source commit: `8d9fa921488b4d9abc533416ad0cc7a2280db9a6`
- CSV: `benchmarks/results/rerun_20261222_final.csv`
- Sidecar metadata: `benchmarks/results/rerun_20261222_final.metadata.json`
- Configuration recorded in metadata: N = 10^6, 10^7, 10^8; 15 repetitions; one warm-up; 16 KiB segment; 12 requested threads; Dynamic schedule; CountOnly.

The baseline CSV, metadata, and original run log have been copied into this branch at the paths listed above. Their contents are preserved byte-for-byte from the source branch.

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


## Marker-buffer instrumentation (new runs)

New benchmark CSVs include `marker_alloc_ms`, `marker_init_ms`,
`marker_alloc_count`, and `marker_reuse_count`.

- `marker_alloc_ms`: accumulated duration spent in `vector::reserve()`.
- `marker_init_ms`: accumulated duration spent in `vector::resize(..., 0)`,
  i.e. initializing the active marker elements after capacity reservation.
- `marker_alloc_count`: number of marker buffers whose capacity was reserved.
- `marker_reuse_count`: number of segment executions beyond the first use of
  each active worker buffer (zero for V3, which allocates a buffer per segment).

For V3-P, allocation and initialization durations are summed across workers;
they are aggregate operation time, not elapsed wall-clock time and must not be
added to `compute_ms` or interpreted as a separate wall-clock phase.
Cache-P allocates one marker buffer per requested worker before the OpenMP
loop and reuses it; if the runtime creates fewer workers, unused preallocated
buffers remain reflected in `marker_alloc_count`. The reuse count uses the
observed team size. These fields are diagnostic breakdowns within Compute;
the existing Init/Compute/I/O/Total definitions remain unchanged.

The reserve/resize split is an operational measurement, not a guarantee that
allocator bookkeeping and physical page commitment are fully separable on
every operating system. Interpret it together with total Compute time and
the recorded platform/compiler metadata.
