# Thiết kế kiến trúc module

## 1. Phạm vi

Kiến trúc cho V1, V2, V3-S, V3-P, Cache-S và Cache-P; tài liệu này
xác định ranh giới module và interface.

## 2. Cấu trúc liên quan

include/sieve/
    common.hpp
    sequential.hpp
    openmp.hpp
    segmented.hpp
    scheduling.hpp
    cache_opt.hpp    # Public API cho Cache-S và Cache-P
src/
    common/base_primes.cpp
    sequential/sequential_sieve.cpp
    openmp/openmp_sieve.cpp
    common/scheduling.cpp
    segmented/segmented_sieve.cpp
    segmented/cache_opt.cpp  # Cài đặt hai phiên bản Cache-oriented


## 3. Shared data contract

Các kiểu chung trong `common.hpp`: `Limit`, `Prime`, `PrimeList`,
`SchedulePolicy`, `OutputMode`, `SieveConfig`, `SieveResult`.

Quy ước: - `CountOnly`: chỉ trả count, `primes` rỗng. - `CollectPrimes`:
trả danh sách tăng dần và count. - `init_ms`, `compute_ms` được lưu
trong kết quả; I/O do benchmark driver đo. - Với `Prime=uint32_t`, xác
thực giới hạn N tương thích.

Không tự đổi tên trường hoặc prototype nếu chưa review với các thành
viên phụ thuộc.

## 4. Public interfaces

``` cpp
SieveResult sequential_sieve(const SieveConfig& config);
SieveResult openmp_sieve(const SieveConfig& config);
SieveResult segmented_sieve_serial(const SieveConfig& config);
SieveResult segmented_sieve_omp(const SieveConfig& config);
SieveResult segmented_sieve_cache_serial(const SieveConfig& config);
SieveResult segmented_sieve_cache_omp(const SieveConfig& config);

void configure_openmp_schedule(
    SchedulePolicy policy,
    int chunk_size
);
```

`v2_mark_chunk_size` và `v3_segment_chunk_size` có ý nghĩa khác nhau;
caller phải truyền đúng chunk tương ứng.

## 5. Trách nhiệm Minh Hằng

  -------------------------------------------------------------------------
  File                                  Trách nhiệm
  ------------------------------------- -----------------------------------
  `src/common/base_primes.cpp`          Sinh base primes đến floor(sqrt(N))

  `src/segmented/segmented_sieve.cpp`   Core mark-segment, V3-S và V3-P

  `src/segmented/cache_opt.cpp`         Biến thể/tiện ích khảo sát cache

  `include/sieve/segmented.hpp`         Public API segmented

  `docs/algorithm.md`                   Đặc tả thuật toán

  `docs/architecture.md`                Kiến trúc và luồng dữ liệu
  -------------------------------------------------------------------------

V3-S và V3-P nên dùng chung `mark_segment`; khác nhau chủ yếu ở cách
phân phối segment và tổng hợp kết quả.

## 6. Luồng dữ liệu

1.  Nhận `SieveConfig`.
2.  Validate N, segment size, thread count, chunk size và output mode.
3.  Sinh base primes một lần.
4.  Tạo các segment không chồng lấn.
5.  Đánh dấu từng segment.
6.  Đếm hoặc thu thập prime.
7.  Kết hợp và trả `SieveResult`.

## 7. PCAM cho V3-P

-   **Partitioning:** chia miền thành segment độc lập.
-   **Communication:** base primes chia sẻ chỉ đọc; kết quả cục bộ được
    tổng hợp.
-   **Agglomeration:** chọn segment/chunk để tránh task quá nhỏ.
-   **Mapping:** OpenMP phân phối segment theo schedule.

Trong V3-P, mỗi worker có marker buffer riêng. Không để nhiều thread
`push_back` vào cùng `std::vector`; dùng kết quả cục bộ rồi combine theo
thứ tự segment.

Với Cache-S, một marker buffer được tái sử dụng giữa các segment.
Với Cache-P, mỗi worker sở hữu một marker buffer và tái sử dụng buffer
đó qua các segment được phân công.

## 8. Timing contract

-   Init: chuẩn bị base primes và cấu trúc dữ liệu theo quy ước.
-   Compute: đánh dấu và đếm/thu thập.
-   I/O: đọc/ghi cấu hình, kết quả do benchmark driver đo.
-   Total: tổng phạm vi được định nghĩa trong benchmark.

Phải thống nhất allocation thuộc Init hay Compute giữa các phiên bản.

## 9. Rủi ro

Integer overflow; off-by-one; sai ánh xạ odd-only; race marker/output;
false sharing; scheduling overhead; memory overhead của CollectPrimes.

## 10. Rà soát tối ưu hiện tại

- V2 giữ cùng odd-only Base-Prime marking; tối ưu đường chạy 1-thread và
  bỏ OpenMP worksharing cho phần marking nhỏ hơn ngưỡng team/chunk.
- V3 segment counter được căn chỉnh 64-byte để giảm khả năng false sharing.
- Cache-P giữ marker riêng theo thread và Counter theo thread align
  cache-line; không dùng layout này làm bằng chứng hardware cache miss.
- CollectPrimes của V2 reserve capacity theo thread trong Init để tránh
  reallocations trong Compute.
