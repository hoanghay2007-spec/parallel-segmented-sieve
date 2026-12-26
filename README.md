# Parallel Segmented Sieve

BTL môn **Lập trình tính toán song song**: C++17, OpenMP, CMake và Python. Repository triển khai bảy biến thể: V1, V2, V2-Domain, V3-S, V3-P, Cache-S và Cache-P.

## Thuật toán

| Phiên bản | Entry point | File |
|---|---|---|
| V1 | `sequential_sieve` | `src/sequential/sequential_sieve.cpp` |
| V2 | `openmp_sieve` | `src/openmp/openmp_sieve.cpp` |
| V2-Domain | `openmp_sieve_domain` | `src/openmp/openmp_sieve_domain.cpp` |
| V3-S | `segmented_sieve_serial` | `src/segmented/segmented_sieve.cpp` |
| V3-P | `segmented_sieve_omp` | `src/segmented/segmented_sieve.cpp` |
| Cache-S | `segmented_sieve_cache_serial` | `src/segmented/cache_opt.cpp` |
| Cache-P | `segmented_sieve_cache_omp` | `src/segmented/cache_opt.cpp` |

## Yêu cầu

- CMake 3.20+
- C++17 compiler có OpenMP
- Ninja (nếu dùng lệnh bên dưới)
- Python 3.10+; packages: `pandas`, `matplotlib`, `psutil`
- Có thể cài nhanh bằng `python -m pip install -r requirements.txt`

## Configure / Build / Test

Debug:

```bash
cmake -S . -B build/debug -G Ninja -DCMAKE_BUILD_TYPE=Debug
cmake --build build/debug --parallel
ctest --test-dir build/debug --output-on-failure
```

Release:

```bash
cmake -S . -B build/release -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/release --parallel
ctest --test-dir build/release --output-on-failure
```

Sanitizer GCC/Clang (AddressSanitizer + UndefinedBehaviorSanitizer):

```bash
cmake -S . -B build/sanitize -G Ninja -DCMAKE_BUILD_TYPE=Debug \
  -DSANITIZER=address,undefined
cmake --build build/sanitize --parallel
ctest --test-dir build/sanitize --output-on-failure
```

ThreadSanitizer không được khuyến nghị trên Windows/MinGW nếu runtime không
hỗ trợ đầy đủ. Dùng ASan/UBSan trước; chỉ bật TSan trên Linux toolchain có
OpenMP và libtsan tương thích.

CTest gồm correctness tests cho V1/V2/V2-Domain, base primes, V3, Cache; benchmark smoke; analyzer smoke; Python syntax validation. Smoke chỉ kiểm tra correctness/schema, không phải performance result.

## Benchmark

Executable benchmark chạy ba N: 10^6, 10^7, 10^8; warm-up 1 lần/algorithm/N; 15 repeats; CountOnly; thứ tự baseline/candidate đảo luân phiên. Chín cặp được đo độc lập: V1/V2, V1/V2-Domain, V2/V2-Domain, V1/V3-S, V3-S/V3-P, V1/V3-P, Cache-S/Cache-P, V3-S/Cache-S và V3-P/Cache-P. Cú pháp:

```text
sieve_benchmark [output.csv] [threads] [segment_bytes] [static|dynamic] [v2_chunk] [v3_chunk] [v2_domain_blocks_per_thread] [v2_domain_chunk_blocks] [--smoke]
```

Không ghi đè CSV đã tồn tại. Khuyến nghị dùng runner để tạo metadata JSON:

```bash
python benchmarks/run_benchmarks.py \
  --executable build/release/sieve_benchmark \
  --output benchmarks/results/release_s32k_static.csv \
  --threads 8 --segment-bytes 32768 --schedule static \
  --v2-chunk 1 --v3-chunk 1 --build-type Release \
  --compiler "GCC <version>" --compiler-flags "-O3 -DNDEBUG"
```

Single-factor sweep (mỗi cấu hình tạo CSV/metadata/log riêng, không chạy mặc định):

```bash
python benchmarks/run_benchmarks.py --executable build/release/sieve_benchmark --output benchmarks/results/segment.csv --sweep segment-bytes --values 16384 32768 65536 --threads 8 --schedule static
```

Các sweep hợp lệ: `threads`, `segment-bytes`, `schedule`, `v2-chunk`, `v3-chunk`,
`v2-domain-blocks-per-thread`, `v2-domain-chunk-blocks`. Mỗi sweep chỉ thay đổi
một tham số; không tự động chạy toàn bộ tích Descartes.

Phân tích và vẽ biểu đồ:

```bash
python benchmarks/analyze_benchmark.py \
  benchmarks/results/release_s32k_static.csv \
  --min-repeats 5 \
  --output-dir benchmark_analysis/release_s32k_static
```

Analyzer từ chối schema cũ/thiếu cột, dữ liệu không hợp lệ, cấu hình ghép cặp không khớp hoặc repeats không đủ. Không dùng dữ liệu smoke làm kết quả báo cáo.

## Timing contract

- Init: buffer/data initialization và Base Primes.
- Compute: marking, count/collect và merge theo implementation.
- I/O: đọc/ghi file nếu có; hiện tại bằng 0.
- Validation: ngoài benchmark.
- Total: đo độc lập quanh function call bằng `steady_clock`; không mặc định bằng tổng ba phase.
- Không tính build; không in console trong vùng Compute/Total.

Speedup chỉ so sánh cùng workload và timing phase tương ứng. Do V1 thực hiện tìm prime ứng viên trong Compute còn V2/V2-Domain/V3/Cache sinh Base Primes trong Init, mọi cặp có baseline V1 chỉ xuất `total_ratio`; Compute ratio và paired Compute ratio để trống, không vẽ. Total ratio là so sánh end-to-end, không tự động được gọi là Parallel Speedup. Chỉ `V3-S vs V3-P` và `Cache-S vs Cache-P` được tính Parallel Speedup/Efficiency. `V2 vs V2-Domain`, `V3-S vs Cache-S` và `V3-P vs Cache-P` chỉ là implementation ratio, không phải Parallel Speedup/Efficiency. CSV ghi riêng requested_threads và actual_threads.

## Benchmark data provenance

Các bộ dữ liệu trong `benchmarks/results/` không thuộc cùng một lần chạy và
không được gộp thành một ma trận benchmark duy nhất:

- `official_sweeps_20261224/`: bộ sweep chính thức gồm 24 cấu hình, được
  ghi metadata với commit nguồn `ad03568528282d605e85d32299fd33195c0528d4`.
  Đây là bộ dữ liệu dùng cho phân tích sweep trong PR này.
- `segment_sweep_segment_bytes-*.{csv,log,metadata.json}`: sweep segment size
  cũ gồm 4 cấu hình (16, 32, 64 và 128 KiB), metadata ghi commit
  `d1070502dd7ee0f1d3c722bc0fb93ea78b6e7326` trên nhánh `main`.
  Giữ lại như dữ liệu lịch sử; không nhập vào kết quả chính thức
  `official_sweeps_20261224` nếu chưa phân tích và xác nhận khả năng so sánh.
- `v2_revised_official_20261224.{csv,log,metadata.json}`: lần chạy riêng,
  metadata ghi commit `4248e7d2b357c370faf9960e3c4d847c1c686358` trên nhánh
  `benchmark/v2-domain-official`. Không xem đây là một trong 24 cấu hình
  của bộ sweep chính thức nói trên.

Khi tổng hợp kết quả, luôn đối chiếu `commit_hash`, `git_branch`,
`timestamp_utc`, executable SHA-256, compiler và OpenMP runtime trong
sidecar. Một trường có giá trị `unknown` là provenance chưa được xác minh,
không được tự suy diễn từ máy hoặc toolchain hiện tại. Các metadata của
segment sweep cũ hiện cũng ghi compiler/OpenMP runtime là `unknown`;
vì vậy chỉ dùng chúng cho phân tích thăm dò khi giới hạn này được nêu rõ.

## Cấu trúc

```text
include/sieve/       Public headers và shared contract
src/common/          Base-prime generation
src/sequential/      V1
src/openmp/          V2
src/segmented/       V3 và Cache variants
tests/               Correctness tests
benchmarks/          Benchmark, runner, analyzer
docs/                Algorithm, architecture, experiments, testing
.github/workflows/   CI Debug/Release + CTest
AI_USAGE.md          Nhật ký hỗ trợ AI
CONTRIBUTIONS.md     Phân công và đóng góp
```

## PCAM

- V2: Partition marking iterations theo từng base prime; shared marker/base primes read-only giữa các worksharing phase; chunk control; OpenMP mapping.
- V2-Domain: phân hoạch miền chỉ số odd-only của global array thành `B` block rời nhau (cấp phát căn chỉnh 64 byte theo nền tảng mục tiêu); Base Primes read-only; gộp marking và scan/count/collect trên từng block; lập lịch OpenMP theo block index (`v2_domain_blocks_per_thread`, `v2_domain_chunk_blocks`).
- V3-P: Partition theo segment; Base Primes read-only, kết quả per-segment; chunk aggregation; OpenMP schedule mapping.
- Cache-P: phân đoạn tương tự V3-P nhưng mỗi worker tái sử dụng marker buffer riêng; per-thread counters; merge sau parallel region.

Chi tiết và giới hạn xem `docs/architecture.md`, `docs/algorithm.md`, `docs/experiments.md`, `docs/testing.md`.

## Nhóm

Thành viên, module ownership và cross-review được ghi trong `CONTRIBUTIONS.md`. Git history là bằng chứng cuối cùng cho đóng góp thực tế.


## Official benchmark dataset policy

The report's authoritative baseline and excluded historical runs are defined in [`benchmarks/results/RESULTS_POLICY.md`](benchmarks/results/RESULTS_POLICY.md). The 2026-12-24 files are retained for provenance but excluded from official report analysis. Do not delete or merge them into the 2026-12-22 baseline.


### Marker-buffer allocation metrics

New benchmark outputs also report `marker_alloc_ms`, `marker_init_ms`,
`marker_alloc_count`, and `marker_reuse_count`. Their definitions and
interpretation limits are documented in
`benchmarks/results/RESULTS_POLICY.md`. In parallel V3-P, the two timing
columns sum per-worker operation durations; they are not wall-clock phase
times. Do not add them to Compute when calculating speedup.
