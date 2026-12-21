# Kiến trúc repository và PCAM

## 1. Source of truth

| Vai trò | File |
|---|---|
| Shared types/config/result | `include/sieve/common.hpp` |
| V1 interface/implementation | `include/sieve/sequential.hpp`, `src/sequential/sequential_sieve.cpp` |
| V2 interface/implementation | `include/sieve/openmp.hpp`, `src/openmp/openmp_sieve.cpp` |
| V3 interface/implementation | `include/sieve/segmented.hpp`, `src/common/base_primes.cpp`, `src/segmented/segmented_sieve.cpp` |
| Cache interface/implementation | `include/sieve/cache_opt.hpp`, `src/segmented/cache_opt.cpp` |
| Benchmark | `benchmarks/benchmark.cpp` |
| Analyzer/plotting | `benchmarks/analyze_benchmark.py` |
| Reproducible runner | `benchmarks/run_benchmarks.py` |

Scheduling helper dùng chung nằm tại `include/sieve/scheduling.hpp` và `src/common/scheduling.cpp`; V2/V3-P/Cache-P gọi `configure_openmp_schedule()` trong Init, sau đó worksharing sử dụng `schedule(runtime)`.

## 2. Shared contract

`SieveConfig` mang N, marker bytes mỗi segment, requested thread count, schedule, hai chunk sizes và output mode. `SieveResult` mang count, prime list, Init/Compute milliseconds và actual_threads.

- CountOnly: chỉ count; prime list rỗng.
- CollectPrimes: danh sách prime tăng dần và count khớp size.
- Serial variants luôn actual_threads=1.
- Parallel variants ghi actual OpenMP team size trong parallel region; nếu không tạo region, mặc định 1.
- I/O và Total do benchmark harness đo độc lập.

## 3. Dependency map

```text
common.hpp
  ├── sequential.hpp -> sequential_sieve.cpp
  ├── openmp.hpp     -> openmp_sieve.cpp
  ├── segmented.hpp -> base_primes.cpp + segmented_sieve.cpp
  └── cache_opt.hpp -> cache_opt.cpp
                         └── uses generate_base_primes from segmented.hpp

scheduling.cpp -> openmp_sieve.cpp / segmented_sieve.cpp / cache_opt.cpp\nbenchmark.cpp -> all six public entry points
test_v1_v2.cpp -> V1 + V2
test_base_primes.cpp -> generate_base_primes
test_segmented.cpp -> V3-S + V3-P + base primes
test_cache_opt.cpp -> Cache-S + Cache-P + base primes
analyze_benchmark.py -> benchmark CSV schema
run_benchmarks.py -> executable + metadata sidecar JSON
```

## 4. Data lifecycle

### V3-S/V3-P
1. Init: sinh Base Primes đến floor(sqrt(N)); cấp phát segment result arrays.
2. Compute: mỗi segment tạo marker cục bộ; đánh dấu và đếm/thu thập.
3. Merge: sau khi xử lý xong, cộng count và nối danh sách theo thứ tự segment. Merge hiện nằm trong compute_ms.

### Cache-S
1. Init: sinh Base Primes; cấp phát một marker buffer có capacity tối đa segment.
2. Compute: fill vùng buffer được dùng, đánh dấu, đếm/thu thập; buffer được tái sử dụng tuần tự.
3. Merge: segment prime vectors được nối theo thứ tự; merge nằm trong compute_ms.

### Cache-P
1. Init: sinh Base Primes read-only; cấp phát một marker buffer cho mỗi requested worker; cấp phát per-thread counters và per-segment outputs khi CollectPrimes.
2. Compute: OpenMP worker lấy buffer riêng theo thread id; schedule segment; không chia sẻ marker buffer.
3. Merge: cộng per-thread counts, nối per-segment prime list theo thứ tự segment.

## 5. PCAM – V2

- **Partitioning:** với mỗi base prime p, phân hoạch các odd-index multiples bắt đầu tại p² thành iterations.
- **Communication:** marker là shared array; base primes read-only. Implicit barrier của mỗi omp for đảm bảo hoàn tất marking cho p trước p tiếp theo. CountOnly dùng reduction; CollectPrimes ghi vào vector riêng thread.
- **Agglomeration:** chunk size cấu hình qua v2_mark_chunk_size; quá nhỏ tăng scheduling overhead, quá lớn có thể giảm cân bằng.
- **Mapping:** OpenMP static/dynamic worksharing ánh xạ các multiples lên team.

## 6. PCAM – V3-P

- **Partitioning:** miền odd-index chia thành segment không chồng lấn.
- **Communication:** Base Primes chia sẻ read-only; mỗi segment ghi vào slot count/list riêng; không có shared marker.
- **Agglomeration:** segment_bytes quyết định working set; v3_segment_chunk_size quyết định số segment mỗi scheduling chunk.
- **Mapping:** OpenMP static/dynamic schedule phân phối segment cho worker.

## 7. PCAM – Cache-P

- **Partitioning:** giống V3-P theo segment.
- **Communication:** Base Primes read-only; marker buffer private per worker; output private per segment; counter private per thread.
- **Agglomeration:** worker tái sử dụng marker buffer qua nhiều segment, giảm số lần cấp phát marker theo segment.
- **Mapping:** OpenMP schedule map segment lên worker; mỗi worker truy cập buffer bằng thread id.

## 8. Timing contract

Dùng steady_clock. Init bao gồm buffer/data setup và Base Primes; Compute bao gồm marking + count/collect + merge theo code hiện tại; Validation ngoài benchmark. I/O là 0 trong các thuật toán hiện tại vì không đọc/ghi file. Total đo độc lập quanh invocation, không bằng tổng các phase. Build không thuộc runtime.

## 9. Rủi ro và giới hạn

- V2 worksharing có implicit barrier sau mỗi prime; bỏ barrier hoặc đổi cấu trúc vòng lặp phải review race lại.
- False sharing có thể xảy ra ở metadata/counters lân cận; alignas(64) là giả định phần cứng, cần profiling.
- Cache-P cấp phát marker memory xấp xỉ requested_threads × segment_bytes.
- CollectPrimes có allocation và merge overhead; không so sánh với CountOnly.
- Chưa có TSan/Archer hoặc hardware counters được xác nhận trong audit này.
