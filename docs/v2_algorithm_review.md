# Đánh giá Thiết kế Thuật toán V2 (OpenMP Baseline Sieve) và Đề xuất Cải thiện

- **Phạm vi nghiên cứu:** Phân tích cấu trúc thuật toán V2, chi phí lập lịch/đồng bộ OpenMP, hành vi truy cập bộ nhớ và đề xuất các phương án cải thiện trên nhánh `benchmark/final-rerun-20261222`.
- **Các tệp liên quan đã rà soát:**
  - `src/openmp/openmp_sieve.cpp` (cài đặt V2 hiện tại)
  - `src/common/scheduling.cpp` (`configure_openmp_schedule`)
  - `include/sieve/common.hpp` (`SieveConfig`, `SieveResult`, `v2_mark_chunk_size`)
  - `benchmarks/benchmark.cpp` (cặp đối chứng `V1 vs V2` tại $N \in \{10^6, 10^7, 10^8\}$, 15 repeats, `CountOnly`)
  - `docs/experiments.md` (ranh giới đo thời gian, quy chuẩn thống kê và kết quả sweep trên `benchmark/final-rerun-20261222`)
- **Nguyên tắc bàn giao và giới hạn suy luận:**
  - Tài liệu chỉ phân tích thiết kế và đề xuất phương án cải thiện; **không chỉnh sửa mã nguồn chính (`src/`)** khi chưa được nhóm rà soát và phê duyệt.
  - Mọi phân tích về **false sharing**, **cache locality** và **băng thông bộ nhớ** trong tài liệu này là **phân tích kiến trúc / giả thuyết lý thuyết** dựa trên cấu trúc truy cập bộ nhớ của mã nguồn; không suy diễn thành kết luận đo đạc cache miss/hit do chưa sử dụng Hardware Performance Counters (tuân thủ Mục 8 và Mục 11 trong `docs/experiments.md`).

---

## 1. Phân tích kiến trúc và cách V2 hiện tại phân chia vòng lặp đánh dấu

### 1.1. Cấu trúc dữ liệu và ranh giới các pha thực thi
V2 (`sieve::openmp_sieve`) sử dụng biểu diễn **Odd-only Global Array** tương đồng với V1 (`sieve::sequential_sieve`), đảm bảo cặp `V1 ↔ V2` là phép so sánh hợp lệ để đánh giá tác động riêng của song song hóa OpenMP (Parallel Speedup & Efficiency):
- Chỉ số `i` trong mảng `std::vector<std::uint8_t> is_composite(odd_count, 0)` ánh xạ tới ứng viên số lẻ $2i + 3$, với $\text{odd\_count} = \lfloor (N - 1)/2 \rfloor$.
- **Init Phase (`init_ms`):** Cấp phát và khởi tạo `0` cho mảng toàn cục `is_composite`, cấp phát trước `thread_primes` (nếu `CollectPrimes`), sinh danh sách số nguyên tố cơ sở lẻ `odd_base_primes` đến $\lfloor\sqrt{N}\rfloor$, và cấu hình `run-sched-var` bằng `configure_openmp_schedule(config.schedule, config.v2_mark_chunk_size)`.
- **Compute Phase (`compute_ms`):**
  - Nhánh `num_threads == 1`: chạy tuần tự hoàn toàn, không mở vùng `#pragma omp parallel`, ghi nhận `result.actual_threads = 1`.
  - Nhánh `num_threads > 1`: mở một vùng `#pragma omp parallel num_threads(num_threads)` duy nhất gồm 3 bước:
    1. Ghi nhận `result.actual_threads = omp_get_num_threads()` trong `#pragma omp single`.
    2. **Vòng lặp ngoài (mọi thread cùng duyệt tuần tự):** duyệt qua từng `base_p` trong `odd_base_primes`. Với mỗi $p$:
       - Tính chỉ số bắt đầu $\text{start} = (p^2 - 3)/2$ và số bước đánh dấu $\text{steps} = \lfloor(\text{odd\_count} - 1 - \text{start})/p\rfloor + 1$.
       - Tính ngưỡng $\text{parallel\_threshold} = \text{team\_size} \times \text{v2\_mark\_chunk\_size}$ (ép kiểu `int64_t` trước khi nhân để tránh tràn số).
       - Nếu $\text{steps} < \text{parallel\_threshold}$: chạy tuần tự vòng `k` trong `#pragma omp single`.
       - Ngược lại: phân chia vòng lặp trong `for (k = 0; k < steps; ++k)` bằng `#pragma omp for schedule(runtime)`.
    3. **Pha đếm / thu thập:** dùng `#pragma omp for reduction(+ : odd_prime_count) schedule(static)` (`CountOnly`) hoặc `#pragma omp for schedule(static)` ghi vào `thread_primes[tid]` rồi gộp tuần tự (`CollectPrimes`).

### 1.2. Sơ đồ luồng thực thi và nút thắt cổ chai của V2 hiện tại

```mermaid
flowchart TD
    A["Init Phase: Cấp phát is_composite (~47.7 MB @ N=10^8)<br/>Sinh odd_base_primes (1,228 primes) + omp_set_schedule(policy, chunk)"] --> B["Mở #pragma omp parallel num_threads(T)"]
    B --> C["#pragma omp single: ghi actual_threads<br/>(Implicit Barrier #0)"]
    C --> D{"Vòng ngoài: mỗi p trong odd_base_primes<br/>(167 @ 10^6 | 445 @ 10^7 | 1,228 @ 10^8)"}
    D --> E{"steps < team_size * v2_chunk?"}
    E -- "Có (đuôi p lớn)" --> F["#pragma omp single: 1 thread đánh dấu<br/>T-1 thread chờ nhàn rỗi"]
    E -- "Không" --> G["#pragma omp for schedule(runtime)<br/>v2_chunk = 1, 2, 4, 8 -> Block-Cyclic / Dynamic Contention"]
    F --> H["IMPLICIT BARRIER<br/>(Lặp lại sau MỖI số nguyên tố p!)"]
    G --> H
    H -- "p kế tiếp" --> D
    D -- "Hết odd_base_primes" --> I["#pragma omp for schedule(static)<br/>Đếm (reduction) hoặc Thu thập (thread_primes)"]
    I --> J["Kết thúc parallel + Gộp kết quả"]

    style G fill:#ffe0e0,stroke:#c00
    style H fill:#fff3cd,stroke:#b8860b
    style F fill:#f8d7da,stroke:#a00
```

### 1.3. Quy mô không gian bài toán và đối chiếu quan sát thực nghiệm

| Kích thước dữ liệu ($N$) | $\lfloor\sqrt{N}\rfloor$ | Số lượng `odd_base_primes` ($\pi(\lfloor\sqrt{N}\rfloor) - 1$) | Dung lượng mảng `is_composite` | Số bước đánh dấu của $p = 3$ | Số bước đánh dấu của $p_{\max}$ gần $\sqrt{N}$ |
| :--- | ---: | ---: | ---: | ---: | ---: |
| $10^6$ | $1{,}000$ | **167** | $\approx 488\text{ KB}$ | $166{,}666$ | $p = 997 \Rightarrow \text{steps} = 4$ |
| $10^7$ | $3{,}162$ | **445** | $\approx 4.77\text{ MB}$ | $1{,}666{,}666$ | $p = 3137 \Rightarrow \text{steps} = 26$ |
| $10^8$ | $10{,}000$ | **1,228** | $\approx 47.68\text{ MB}$ | $16{,}666{,}666$ | $p = 9973 \Rightarrow \text{steps} = 28$ |

**Đối chiếu với kết quả thực nghiệm đã ghi nhận trong `docs/experiments.md` (Mục 11):**
- Trên cấu hình benchmark cuối (`N = 10^8`, 12 threads, `Dynamic`, `v2_chunk = 8`), các biến thể phân đoạn đạt tăng tốc rõ rệt (`V3-S vs V3-P` đạt Compute speedup median $\approx 4.07\times$, efficiency $\approx 0.339$; `Cache-S vs Cache-P` đạt Compute speedup median $\approx 4.70\times$).
- Ngược lại, trong chuỗi sweep `sweep_v2_chunk_v2_chunk-{1,2,4,8}.*` và `final_optimized_20261222.*`, kết quả ghi nhận: **`V2 chunk 8` cải thiện thời gian chạy của V2 so với `chunk 1`, nhưng V2 vẫn chậm hơn V1 trên CPU thử nghiệm**.
- Xu hướng này hoàn toàn nhất quán với 4 nút thắt cấu trúc được phân tích chi tiết ở Mục 2 dưới đây: nâng `v2_chunk` từ `1` lên `8` giúp giảm mật độ tranh chấp lập lịch tới $8\times$, nhưng giá trị `8` vẫn nhỏ hơn nhiều bậc độ lớn so với ngưỡng cần thiết để triệt tiêu chi phí runtime và xung đột cache line, đồng thời không làm giảm số lượng implicit barrier.

---

## 2. Phân tích chi phí `schedule(dynamic)`, `schedule(static)`, `chunk` và Implicit Barrier

### 2.1. Chi phí Implicit Barrier (Nút thắt đồng bộ)
- Trong `src/openmp/openmp_sieve.cpp`, **mỗi số nguyên tố `base_p`** đều đi qua một cấu trúc worksharing (`#pragma omp for schedule(runtime)` hoặc `#pragma omp single`) mà **không có mệnh đề `nowait`**.
- Tổng số điểm đồng bộ toàn đội luồng (barrier) trong một lần gọi `openmp_sieve` ($T > 1$) là:
  $$B_{\text{total}} = 1_{\text{(actual\_threads)}} + \left(\pi(\lfloor\sqrt{N}\rfloor) - 1\right)_{\text{(vòng đánh dấu)}} + 1_{\text{(đếm/thu thập)}} + 1_{\text{(thoát parallel)}}$$
  - Tại $N = 10^6$: **170 barriers**.
  - Tại $N = 10^7$: **448 barriers**.
  - Tại $N = 10^8$: **1,231 barriers**.
- Đối với hàng trăm số nguyên tố $p$ ở nửa sau của `odd_base_primes` (nơi `steps` chỉ từ vài chục đến vài trăm phép ghi 1 byte, thời gian thực thi hữu ích chỉ cỡ vài chục đến vài trăm nano-giây), chi phí một lần đồng bộ toàn đội 8–12 luồng tại barrier lớn hơn thời gian tính toán thực tế từ $10\times$ đến $100\times$.
- Ngay cả khi nhánh `steps < parallel_threshold` được kích hoạt, `#pragma omp single` **vẫn có implicit barrier ở cuối khối**: 1 luồng chạy tuần tự vài chục bước trong khi $T - 1$ luồng còn lại phải chờ hoàn tất trước khi cùng chuyển sang `base_p` kế tiếp.

### 2.2. Bẫy `schedule(static, chunk)` với `chunk` nhỏ (`1, 2, 4, 8`)
Sự kết hợp giữa `src/common/scheduling.cpp` và `src/openmp/openmp_sieve.cpp` tạo ra một hiệu ứng bất lợi lớn cho chế độ `Static`:
- Trong `scheduling.cpp`:
  ```cpp
  case SchedulePolicy::Static:
      omp_set_schedule(omp_sched_static, chunk_size);
  ```
- Theo chuẩn OpenMP, `omp_sched_static` chỉ chia theo **khối liên tục cỡ $\lceil \text{steps}/T \rceil$** khi `chunk_size == 0` (tương đương `schedule(static)` không chỉ định chunk). Khi truyền tường minh `chunk_size` $\in \{1, 2, 4, 8\}$, OpenMP áp dụng lập lịch **Block-Cyclic (xoay vòng)** với kích thước mảnh cực nhỏ.
- **Hệ quả kiến trúc (giả thuyết trên cache line 64 byte):**
  - Với $p = 3$ (bước nhảy trong mảng là `step = 3` byte), một cache line 64 byte chứa tới $\lfloor 64/3 \rfloor = 21$ vị trí đánh dấu liên tiếp (`idx = 3, 6, 9, ..., 63`).
  - Với `schedule(static, 1)` trên $T = 12$ luồng: Thread 0 ghi `idx = 3`, Thread 1 ghi `idx = 6`, ..., Thread 11 ghi `idx = 36` — **cả 12 luồng ghi đan xen vào cùng một cache line 64 byte**.
  - Với `chunk = 2, 4, 8` và các số nguyên tố nhỏ ($p \in \{3, 5, 7\}$), độ trải dữ liệu mỗi chunk chỉ dài $3 \times 8 = 24$ byte $< 64$ byte, nên nhiều core kề nhau vẫn liên tục ghi chung một cache line.
  - Theo cơ chế nhất quán bộ nhớ đệm (cache coherence, ví dụ giao thức MESI), việc nhiều core ghi đồng thời vào cùng cache line dẫn đến **False Sharing** nghiêm trọng và phá vỡ mẫu truy cập tuần tự của hardware prefetcher.

### 2.3. Chi phí `schedule(dynamic, chunk)` với `chunk` nhỏ (`1, 2, 4, 8`)
- Thân vòng lặp trong của V2 cực kỳ nhẹ: chỉ gồm một phép tính địa chỉ `start + k * step` và một lệnh ghi 1 byte (`is_composite[...] = 1`).
- Dưới `schedule(dynamic, c)`, sau mỗi $c$ bước lặp, mỗi luồng phải gọi vào OpenMP runtime (`libgomp`) để tranh chấp và cập nhật con trỏ lặp dùng chung bằng thao tác nguyên tử/khóa nội bộ.
- Tại $N = 10^8$, tổng số lượt đánh dấu đạt $\sum_{3 \le p \le \sqrt{N}} \frac{N - p^2}{2p} \approx 1.45 \times 10^8$:
  - Ở `v2_chunk = 1`: phát sinh tới **$\sim 1.45 \times 10^8$ lần lấy chunk** từ hàng đợi dùng chung.
  - Ở `v2_chunk = 8`: số lần lấy chunk giảm $8\times$ (giải thích vì sao thực nghiệm trong `docs/experiments.md` ghi nhận chunk 8 nhanh hơn chunk 1), nhưng vẫn còn tới **$\sim 1.8 \times 10^7$ lần tranh chấp hàng đợi** cho những phép ghi 1 byte!
- Về bản chất toán học, mọi bước lặp `k` trong cùng một số nguyên tố $p$ có chi phí $O(1)$ **hoàn toàn đồng đều**. Do đó, dùng `schedule(dynamic)` với chunk nhỏ ở vòng lặp trong `k` không mang lại lợi ích cân bằng tải nào mà chỉ khuếch đại chi phí điều phối và nguy cơ false sharing.

### 2.4. Ngưỡng `parallel_threshold` quá thấp
- Công thức hiện tại: `parallel_threshold = team_size * config.v2_mark_chunk_size`.
- Với $T = 12$ và `v2_chunk` $\in \{1, 2, 4, 8\}$, ngưỡng này chỉ nằm trong khoảng **12 đến 96 bước lặp**. Rất nhiều vòng lặp có từ 100 đến 5,000 bước ghi vẫn bị đưa vào `#pragma omp for schedule(runtime)` kèm barrier, nơi chi phí điều phối vượt xa công việc hữu ích.

---

## 3. Đề xuất các phương án cải thiện V2

Để bảo toàn ý nghĩa khoa học của ma trận so sánh trong `docs/experiments.md` (`V1 vs V2` đo hiệu quả song song hóa trên Global-array Sieve; `V3-S vs V3-P` đo hiệu quả song song hóa trên Segmented Sieve), cả hai phương án đề xuất đều **giữ mô hình mảng toàn cục $O(N)$ (Global-array Sieve)**, nhưng giải quyết tận gốc các nút thắt về scheduling, barrier và xung đột bộ nhớ.

---

### Phương án 1: Giữ Global-array Sieve theo từng `base_p`, tối ưu Scheduling, Chunk và Đồng bộ

Phương án này giữ nguyên cấu trúc duyệt ngoài theo `odd_base_primes` của V2 nhưng sửa trực tiếp 4 điểm nghẽn:

1. **Tăng ngưỡng song song hóa thực tế (`MIN_PARALLEL_STEPS`):**
   - Chỉ song song hóa vòng trong `k` khi khối lượng đủ lớn để khấu hao chi phí worksharing và đảm bảo mỗi luồng phụ trách ít nhất nhiều cache line liên tiếp (ví dụ: $\text{steps} \ge \max(T \times \text{eff\_chunk}, 65{,}536)$).
2. **Chuẩn hóa độ hạt (granularity) của chunk theo đơn vị khối lớn:**
   - **Với `Static`:** Sử dụng chia khối liên tục mặc định (`omp_sched_static, 0`) hoặc nếu giữ tham số tỉ lệ từ `v2_mark_chunk_size` thì nhân với hệ số khối căn chỉnh cache line (ví dụ `effective_chunk = v2_mark_chunk_size * 4096` bước $\ge 12\text{ KB}$ ở $p = 3$), loại bỏ hoàn toàn block-cyclic 1–8 phần tử.
   - **Với `Dynamic`:** Bắt buộc nâng kích thước chunk thực thi lên tối thiểu `4096`–`8192` bước (`effective_chunk = v2_mark_chunk_size * 4096`), giảm số lần tranh chấp hàng đợi từ hàng chục triệu xuống chỉ còn vài nghìn lần.
3. **Cắt giảm mạnh số lượng Implicit Barrier ở phần đuôi `odd_base_primes` (2 biến thể):**
   - **Biến thể 1A (Tuân thủ nghiêm ngặt C++17 Data-Race-Free, không dùng `atomic`):**
     - Tách `odd_base_primes` tại điểm cắt `split_idx` (nơi `steps < MIN_PARALLEL_STEPS`, do `steps` giảm đơn điệu theo $p$).
     - **Nhóm A (`0 .. split_idx - 1`, khoảng 30–50 số nguyên tố nhỏ tại $N=10^8$, chiếm $>75\%$ tổng số lượt đánh dấu):** song song hóa vòng trong `k` bằng `#pragma omp for` với khối lớn liên tục.
     - **Nhóm B (`split_idx .. end`, ~1,180 số nguyên tố đuôi):** gom toàn bộ vào **một khối `#pragma omp single` duy nhất**, cắt giảm số barrier từ **1,231 xuống còn ~35–55 barriers** mà vẫn giữ 100% tính an toàn bộ nhớ C++17.
   - **Biến thể 1B (Giảm xuống còn 2 barriers bằng `nowait` + song song hóa vòng ngoài trên `std::atomic<uint8_t>`):**
     - Lưu `is_composite` dưới dạng mảng `std::atomic<std::uint8_t>` và ghi bằng `.store(1, std::memory_order_relaxed)` để hợp lệ hóa việc nhiều luồng ghi đồng thời giá trị `1` vào bội chung của $p_1 \neq p_2$ theo chuẩn C++17.
     - Thêm `nowait` cho các vòng `for` của nhóm A; song song hóa trực tiếp vòng ngoài của nhóm B (`#pragma omp for schedule(dynamic, chunk_p)` theo chỉ số `base_p`). Chỉ giữ 1 barrier trước pha đếm/thu thập và 1 barrier kết thúc vùng parallel.

#### Sơ đồ Phương án 1 (Biến thể 1A & 1B)

```mermaid
flowchart TD
    A["Init Phase: is_composite + odd_base_primes<br/>Xác định điểm cắt split_idx (steps >= MIN_PARALLEL_STEPS)"] --> B["Mở #pragma omp parallel num_threads(T)"]
    B --> C["Nhóm A (p nhỏ, ~30-50 primes, >75% khối lượng)<br/>#pragma omp for với Block Static / Large Chunk (>=4096)"]
    C --> D{"Cơ chế xử lý phần đuôi Nhóm B (~1,180 primes)"}
    D -- "Biến thể 1A (Thuần C++17 Race-Free)" --> E["ĐÚNG 1 khối #pragma omp single<br/>đánh dấu tuần tự toàn bộ Nhóm B (giảm >95% barriers)"]
    D -- "Biến thể 1B (atomic relaxed + nowait)" --> F["#pragma omp for trên vòng ngoài<br/>phân phối trực tiếp các p lớn trong Nhóm B"]
    E --> G["Barrier trước pha đếm/thu thập"]
    F --> G
    G --> H["#pragma omp for schedule(static)<br/>Đếm (reduction) / Thu thập (thread_primes)"]
```

#### Pseudocode Phương án 1 (Biến thể 1A – An toàn C++17, thay đổi tối thiểu)

```text
FUNCTION openmp_sieve_option1A(config):
    // Init Phase: cấp phát is_composite[0..odd_count-1], sinh odd_base_primes
    BASE_UNIT = 4096
    EFF_CHUNK = config.v2_mark_chunk_size * BASE_UNIT
    MIN_PARALLEL_STEPS = max(65536, config.num_threads * EFF_CHUNK)

    // Vì steps(p) giảm đơn điệu khi p tăng, chỉ cần tìm 1 điểm cắt split_idx
    split_idx = first index in odd_base_primes where steps(p) < MIN_PARALLEL_STEPS

    // Cấu hình lịch với chunk đã chuẩn hóa (Static dùng chunk=0 hoặc EFF_CHUNK lớn)
    IF config.schedule == Static:
        omp_set_schedule(omp_sched_static, 0)         // chia khối liên tục, không block-cyclic
    ELSE:
        omp_set_schedule(omp_sched_dynamic, EFF_CHUNK) // chunk lớn giảm atomic contention

    #pragma omp parallel num_threads(config.num_threads)
    {
        // Nhóm A: ~30-50 số nguyên tố nhỏ có khối lượng đánh dấu rất lớn
        FOR idx = 0 TO split_idx - 1:
            p = odd_base_primes[idx]
            start = (p * p - 3) / 2
            steps = (odd_count - 1 - start) / p + 1

            #pragma omp for schedule(runtime)
            FOR k = 0 TO steps - 1:
                is_composite[start + k * p] = 1

        // Nhóm B: gom toàn bộ phần đuôi vào MỘT khối single duy nhất
        // (1 barrier thay vì ~1,180 barriers)
        #pragma omp single
        {
            result.actual_threads = omp_get_num_threads()
            FOR idx = split_idx TO odd_base_primes.size() - 1:
                p = odd_base_primes[idx]
                start = (p * p - 3) / 2
                FOR i = start; i < odd_count; i += p:
                    is_composite[i] = 1
        }
        // Implicit barrier: toàn bộ mảng is_composite đã hoàn tất trước khi đếm

        // Pha đếm / thu thập song song (giữ nguyên cấu trúc V2)
        ...
    }
```

---

### Phương án 2: Phân hoạch miền dữ liệu theo từng Thread trên Global Array (Domain Partitioning)

Thay vì đồng bộ toàn đội luồng sau từng số nguyên tố `base_p`, Phương án 2 **đảo trục song song hóa**: phân hoạch trực tiếp mảng toàn cục `is_composite[0 .. odd_count - 1]` thành $B$ miền dữ liệu rời nhau, căn chỉnh ranh giới theo **bội số của 64 byte** (kích thước cache line phổ biến trên x86-64).

1. **Chiến lược phân hoạch miền (Domain Decomposition):**
   - Toàn bộ mảng toàn cục `is_composite` ($O(N)$ byte) vẫn được cấp phát một lần trong Init Phase giống V1.
   - Chia chỉ số `[0, odd_count)` thành $B$ khối rời nhau $[L_b, R_b)$ với $L_b$ là bội số của 64:
     - Với `Static`: có thể chọn $B = T$ (mỗi luồng giữ 1 miền lớn liên tục $\approx \text{odd\_count}/T$ byte) hoặc chọn số khối hạt thô $B = k \cdot T$ (ví dụ $4T$–$8T$ khối lớn cỡ $\ge 256\text{ KB}$) để dùng chung một cơ chế cho cả `Static` và `Dynamic`.
     - Với `Dynamic`: phân phối $B$ khối hạt thô bằng `configure_openmp_schedule(config.schedule, config.v2_mark_chunk_size)` — lúc này `v2_mark_chunk_size` $\in \{1, 2, 4, 8\}$ mang ý nghĩa tự nhiên là **số khối miền dữ liệu mỗi lượt nhận**, không còn gây tranh chấp hàng triệu lần.
2. **Xử lý độc lập trong từng miền $[L_b, R_b)$ và Loop Fusion (gộp pha đếm):**
   - Mỗi luồng nhận miền $[L_b, R_b)$, duyệt qua danh sách `odd_base_primes` (chỉ đọc, kích thước chỉ $\sim 4.9\text{ KB}$ tại $N = 10^8$), tính bội lẻ đầu tiên của $p$ rơi vào $[2 L_b + 3, 2 R_b + 3)$ mà $\ge p^2$, rồi đánh dấu cục bộ bên trong $[L_b, R_b)$.
   - Ngay sau khi đánh dấu xong $[L_b, R_b)$, luồng đó **đếm hoặc thu thập số nguyên tố ngay trên chính miền $[L_b, R_b)$** (Loop Fusion).
   - Toàn bộ Compute Phase chỉ còn **đúng 1 `#pragma omp for`** và **đúng 1 barrier duy nhất** (khi kết thúc vùng parallel).
3. **Giữ rõ ranh giới học thuật giữa V2 (Phương án 2) và V3-P (Segmented Sieve):**
   - V2 (Phương án 2) **vẫn là Global-array Sieve** với độ phức tạp bộ nhớ $O(N)$ byte (cấp phát và zero-init toàn mảng 47.68 MB tại $N=10^8$ trong Init Phase, phân hoạch theo lát cắt lớn của mảng toàn cục).
   - V3-P / Cache-P là **Segmented Sieve** với độ phức tạp bộ nhớ $O(\sqrt{N} + T \cdot S)$ (không có mảng $O(N)$, dùng buffer nhỏ $S = 16\text{–}64\text{ KB}$ cấp phát trong Compute Phase).
   - Do đó, Phương án 2 khắc phục triệt để hạn chế song song hóa của V2 mà **không làm xóa nhòa ranh giới đối chứng giữa V2 và V3-P**.

#### Sơ đồ Phương án 2 (Domain Partitioning căn chỉnh 64 byte)

```mermaid
flowchart TD
    A["Init Phase: Cấp phát mảng toàn cục is_composite (O(N))<br/>Sinh odd_base_primes (read-only, ~4.9 KB @ N=10^8)"] --> B["Phân hoạch [0, odd_count) thành B miền rời nhau [L_b, R_b)<br/>Căn chỉnh ranh giới theo bội số 64 byte"]
    B --> C["Mở #pragma omp parallel num_threads(T)"]
    C --> D["ĐÚNG 1 #pragma omp for schedule(runtime) reduction(+:odd_prime_count)<br/>(Áp trực tiếp Static/Dynamic và v2_mark_chunk_size lên B miền)"]
    D --> T0["Thread 0: Miền [L_0, R_0)<br/>Sàng toàn bộ base_p -> Đếm/Thu thập ngay"]
    D --> T1["Thread 1: Miền [L_1, R_1)<br/>Sàng toàn bộ base_p -> Đếm/Thu thập ngay"]
    D --> TN["Thread T-1: Miền [L_{T-1}, R_{T-1})<br/>Sàng toàn bộ base_p -> Đếm/Thu thập ngay"]
    T0 --> E["1 Barrier duy nhất cuối vùng parallel<br/>Gộp count / nối block_primes theo thứ tự b = 0..B-1"]
    T1 --> E
    TN --> E

    style D fill:#d4edda,stroke:#155724
    style E fill:#d1ecf1,stroke:#0c5460
```

#### Pseudocode Phương án 2 (Domain Partitioning trên Global Array)

```text
FUNCTION openmp_sieve_option2_domain(config):
    // Init Phase (giữ nguyên timing boundary của V2):
    //   is_composite(odd_count, 0) -- mảng toàn cục O(N)
    //   odd_base_primes = generate_odd_base_primes(floor(sqrt(N)))
    //   Chia thành B miền căn chỉnh 64 byte:
    //     target_blocks = max(config.num_threads, 4 * config.num_threads) // ví dụ 48 khối với 12 threads
    //     raw_block = ceil(odd_count / target_blocks)
    //     block_size = align_up_64(max(raw_block, 65536))  // mỗi miền >= 64 KiB, là bội của 64 byte
    //     num_blocks = ceil(odd_count / block_size)
    configure_openmp_schedule(config.schedule, config.v2_mark_chunk_size)

    block_primes[0..num_blocks-1] (nếu collect_primes)
    odd_prime_count = 0

    // Compute Phase:
    #pragma omp parallel num_threads(config.num_threads)
    {
        #pragma omp single nowait
        {
            result.actual_threads = omp_get_num_threads()
        }

        // CHỈ 1 WORKSHARING LOOP DUY NHẤT cho cả đánh dấu và đếm!
        #pragma omp for schedule(runtime) reduction(+ : odd_prime_count)
        FOR b = 0 TO num_blocks - 1:
            begin = b * block_size
            end   = min(odd_count, begin + block_size)
            low   = 2 * begin + 3
            high_exclusive = 2 * end + 3

            // 1. Đánh dấu cục bộ trên lát cắt [begin, end) của mảng toàn cục
            FOR p IN odd_base_primes:
                IF p > (high_exclusive - 1) / p:
                    BREAK
                first = ((low + p - 1) / p) * p
                IF first % 2 == 0:
                    first += p
                square = p * p
                IF first < square:
                    first = square
                IF first >= high_exclusive:
                    CONTINUE

                idx = begin + (first - low) / 2
                FOR ; idx < end; idx += p:
                    is_composite[idx] = 1

            // 2. Fused Counting / Collecting ngay trên [begin, end)
            FOR idx = begin TO end - 1:
                IF is_composite[idx] == 0:
                    odd_prime_count += 1
                    IF collect_primes:
                        block_primes[b].push_back(2 * idx + 3)
    }
    // <-- Chỉ 1 barrier duy nhất tại điểm thoát vùng parallel

    // Gộp kết quả cuối (thêm số 2 và nối block_primes theo thứ tự b = 0..num_blocks-1)
```

---

## 4. Phân tích theo mô hình PCAM

| Giai đoạn PCAM | V2 Hiện tại | Phương án 1 (Global-array cải thiện Scheduling & Barrier) | Phương án 2 (Domain Partitioning trên Global Array) |
| :--- | :--- | :--- | :--- |
| **P – Partitioning** *(Phân rã bài toán)* | Phân rã mịn (fine-grained) theo từng chỉ số bội $k \in [0, \text{steps})$ **bên trong mỗi** số nguyên tố `base_p`. | **1A:** Phân rã theo $k$ cho nhóm $p$ nhỏ; gom toàn bộ nhóm $p$ lớn thành 1 tác vụ.<br>**1B:** Nhóm $p$ nhỏ phân rã theo $k$; nhóm $p$ lớn phân rã theo từng số nguyên tố `base_p`. | Phân rã theo **miền dữ liệu (data-domain)**: chia mảng `is_composite[0..odd_count)` thành $B$ lát cắt rời nhau $[L_b, R_b)$ căn chỉnh bội 64 byte; mỗi tác vụ tự sàng và đếm trọn miền. |
| **C – Communication** *(Giao tiếp & Đồng bộ)* | Đọc chung `odd_base_primes`, ghi chung `is_composite`. Phát sinh **1,231 implicit barriers** tại $N=10^8$ + đồng bộ atomic `libgomp` rất nặng dưới `dynamic`. | Đọc chung `odd_base_primes`, ghi chung `is_composite`. **1A:** Giảm còn ~35–55 barriers. **1B:** Chỉ còn 2 barriers nhưng phát sinh ghi trùng bội chung giữa các $p$ (cần `atomic relaxed`). | Đọc chung `odd_base_primes` (read-only, không có giao tiếp ghi). **Không chia sẻ vùng ghi** giữa các tác vụ. Giao tiếp tối giản qua `reduction(+)` và **1 barrier duy nhất**. |
| **A – Agglomeration** *(Gom nhóm tác vụ)* | Rất kém: chunk mặc định 1–8 bước lặp là quá mịn, chi phí điều phối và barrier áp đảo phép ghi 1 byte. | Gom tối thiểu $\ge 4{,}096$ bước lặp/chunk ở nhóm $p$ nhỏ để tăng tỷ lệ tính toán/điều phối và gom toàn bộ phần đuôi $p$ lớn. | Gom toàn bộ thao tác đánh dấu của mọi `base_p` + thao tác đếm trên miền $[L_b, R_b)$ vào **1 tác vụ hạt thô (coarse-grained)**, loại bỏ hoàn toàn barrier trung gian. |
| **M – Mapping** *(Ánh xạ lên luồng)* | `schedule(runtime)` áp trực tiếp `chunk=1..8` lên vòng trong từng $p$ → gây block-cyclic / tranh chấp queue trên mọi core. | Ánh xạ khối lớn (`Static` khối liên tục hoặc `Dynamic` chunk lớn) lên $T$ luồng; nhóm $p$ lớn chạy 1 luồng (1A) hoặc `dynamic` theo `base_p` (1B). | Ánh xạ $B$ miền dữ liệu lên $T$ luồng qua 1 lệnh `#pragma omp for schedule(runtime)`: `Static` chia đều các miền, `Dynamic` tự cân bằng tải giữa các miền đầu (nhiều $p$ nhỏ) và miền cuối (ít $p$ hoạt động). |

---

## 5. Đánh giá Race Condition, False Sharing và Cache Locality

### 5.1. Nguy cơ Race Condition (theo mô hình bộ nhớ C++17)
- **V2 hiện tại:** **An toàn (Data-Race-Free).** Nhờ implicit barrier giữa các `base_p`, tại mỗi thời điểm mọi luồng chỉ đánh dấu bội của duy nhất một $p$; các chỉ số `start + k * p` đôi một phân biệt và mỗi phần tử là 1 byte độc lập (`std::uint8_t`, không bị đóng gói bit như `std::vector<bool>`).
- **Phương án 1:**
  - *Biến thể 1A:* **An toàn tuyệt đối (Data-Race-Free)** theo C++17 vì vẫn giữ ranh giới giữa các $p$ song song và gom phần đuôi vào một `#pragma omp single`.
  - *Biến thể 1B (nếu dùng `nowait` hoặc song song vòng ngoài theo `base_p`):* Hai luồng xử lý $p_1 \neq p_2$ có thể **đồng thời ghi giá trị `1` vào cùng một ô nhớ** là bội chung của $p_1 p_2$. Dù ghi cùng giá trị byte trên x86-64 thường không sai kết quả số học, **theo chuẩn C++17 (`[intro.races]`) đây là Data Race (Undefined Behavior)** và sẽ bị ThreadSanitizer báo lỗi. Để hợp chuẩn C++17, biến thể 1B bắt buộc dùng `std::atomic<std::uint8_t>` với `std::memory_order_relaxed`.
- **Phương án 2 (Domain Partitioning):** **An toàn tuyệt đối (Strict C++17 Data-Race-Free) không cần `atomic`.** Mọi luồng chỉ đọc `odd_base_primes` (bất biến) và chỉ ghi vào vùng địa chỉ hoàn toàn rời nhau $[L_b, R_b)$; tổng đếm dùng `reduction(+)` của OpenMP và danh sách `CollectPrimes` ghi vào từng slot `block_primes[b]` riêng biệt.

### 5.2. Nguy cơ False Sharing (phân tích kiến trúc theo cache line 64 byte)
- **V2 hiện tại:** **Rất cao (lý thuyết).** Với `v2_chunk` $\in \{1, 2, 4, 8\}$ áp lên các số nguyên tố nhỏ ($p = 3, 5, 7, 11, \dots$), độ trải dữ liệu mỗi chunk nhỏ hơn 64 byte khiến nhiều core đồng thời ghi vào cùng một cache line. Đây là lời giải thích kiến trúc phù hợp cho việc `V2` chạy chậm hơn `V1` ngay cả khi tăng số luồng.
- **Phương án 1:** **Giảm thiểu mạnh.** Khi nâng chunk lên $\ge 4{,}096$ bước ($\ge 12\text{ KB}$ ngay cả với $p = 3$) hoặc dùng `Static` chia khối liên tục (`chunk = 0`), hai luồng kề nhau chỉ có thể chia sẻ tối đa 1 cache line tại biên giữa hai khối lớn. *(Biến thể 1B vẫn còn nguy cơ tranh chấp cache line khi nhiều luồng ghi đan xen các bội của $p_1, p_2$ gần nhau).*
- **Phương án 2:** **Triệt tiêu hoàn toàn về mặt thiết kế (0% False Sharing).** Nhờ căn chỉnh $L_b, R_b$ theo bội số của 64 byte, không có cache line nào của mảng `is_composite` bị chia sẻ ghi giữa hai miền khác nhau.

### 5.3. Phân tích Cache Locality *(giả thuyết lý thuyết – chưa đo Hardware Performance Counters)*
- **V2 hiện tại:** Mảng `is_composite` tại $N = 10^8$ chiếm **47.68 MB**, lớn hơn nhiều lần so với dung lượng L1/L2 của từng core và cả L3 dùng chung trên CPU laptop/desktop phổ thông. Việc duyệt qua 1,228 số nguyên tố ở vòng ngoài buộc dữ liệu toàn mảng bị quét lặp lại nhiều lượt qua bộ nhớ chính (dễ gặp giới hạn băng thông bộ nhớ – memory-bandwidth bound).
- **Phương án 1:** Cải thiện tính cục bộ không gian (spatial locality) trong từng lượt quét nhờ mỗi luồng đi liên tục thay vì block-cyclic, nhưng **vẫn giữ nguyên mô hình quét toàn mảng 47.68 MB lặp lại** cho toàn bộ nhóm $p$ nhỏ.
- **Phương án 2:** Cải thiện đồng thời cả tính cục bộ không gian lẫn thời gian (spatial & temporal locality) về mặt lý thuyết, vì mỗi luồng hoàn tất trọn vẹn 1,228 lượt đánh dấu **và đếm ngay** trên một lát cắt nhỏ hơn nhiều lần so với toàn mảng trước khi chuyển sang lát cắt tiếp theo. *(Lưu ý: cần kiểm chứng thực nghiệm bằng benchmark timing sau khi triển khai, và chỉ kết luận về tỷ lệ cache hit/miss khi có dữ liệu từ Hardware Performance Counters).*

---

## 6. So sánh Ưu/Nhược điểm và Độ phức tạp

Ký hiệu: $N$ là cận trên, $T$ là số luồng thực thi (`actual_threads`), $M = \pi(\lfloor\sqrt{N}\rfloor) - 1 = \Theta\left(\frac{\sqrt{N}}{\ln N}\right)$ là số lượng `odd_base_primes`, và $B$ là số miền dữ liệu trong Phương án 2.

| Tiêu chí | V2 Hiện tại | Phương án 1A (Global + Large Chunk + Gộp đuôi) | Phương án 1B (Global + `nowait` + `atomic relaxed`) | Phương án 2 (Domain Partitioning 64B-aligned) |
| :--- | :--- | :--- | :--- | :--- |
| **Độ phức tạp tính toán (Work)** | $O(N \log\log N)$ | $O(N \log\log N)$ | $O(N \log\log N)$ | $O\left(N \log\log N + B \cdot \frac{\sqrt{N}}{\ln N}\right)$ |
| **Độ phức tạp bộ nhớ (Space)** | $O(N)$ bytes ($\approx N/2$) | $O(N)$ bytes | $O(N)$ bytes | $O(N)$ bytes (+ $O(\pi(N))$ khi `CollectPrimes`) |
| **Số điểm đồng bộ (Barriers)** | $M + 3$ (**1,231** @ $10^8$) | $k_{\text{small}} + 3$ (~35–55 @ $10^8$) | **2** (1 trước đếm + 1 cuối) | **1** (chỉ cuối vùng parallel) |
| **Race Condition (C++17)** | An toàn | An toàn tuyệt đối | Cần `atomic<uint8_t>` relaxed | An toàn tuyệt đối (không cần `atomic`) |
| **False Sharing (lý thuyết)** | Rất nặng (`chunk=1..8`) | Rất thấp (chỉ tại biên khối lớn) | Trung bình (ghi đan xen nhiều $p$) | **Không có** (căn chỉnh 64 byte) |
| **Hành vi bộ nhớ (lý thuyết)** | Quét lặp toàn mảng 47.7 MB qua $M$ lượt | Vẫn quét toàn mảng cho nhóm A | Nhiều luồng quét đan xen toàn mảng | Làm gọn từng lát cắt rồi đếm ngay (Loop Fusion) |
| **Tương thích `Static`/`Dynamic` & `v2_chunk`** | Suy giảm hiệu năng nặng ở `chunk` nhỏ | Cần hệ số phóng đại `v2_chunk` | Khó giữ ý nghĩa thống nhất giữa 2 vòng lặp | Tự nhiên: áp thẳng `schedule` & `v2_chunk` lên $B$ miền |
| **Ưu điểm nổi bật** | Dễ đọc, gần nhất với sàng cơ bản. | Ít thay đổi code nhất, an toàn 100%, cắt >95% barriers và false sharing. | Gần như không còn barrier, song song hóa cả phần đuôi $p$ lớn. | **Kiến trúc song song sạch và hiệu quả nhất**, chỉ 1 barrier, 0% false sharing, giữ nguyên ranh giới Global-array $O(N)$. |
| **Nhược điểm chính** | Slowdown nặng ở `dynamic` và `static` chunk nhỏ; V2 chậm hơn V1 ở thực nghiệm. | Phần đuôi chạy 1 luồng (tăng serial fraction); vẫn quét mảng lớn cho nhóm A. | Phức tạp hơn; vẫn chịu áp lực băng thông bộ nhớ và tranh chấp cache line. | Thêm phép tính `first` theo biên miền; cần chọn $B$ hợp lý để chi phí $O(B \cdot M)$ không đáng kể. |

---

## 7. Khuyến nghị lựa chọn và Kế hoạch kiểm chứng (khi được duyệt)

1. **Khuyến nghị ưu tiên:** Áp dụng **Phương án 2 (Domain Partitioning căn chỉnh 64 byte trên Global Array)** cho V2:
   - Xử lý đồng thời cả 4 nút thắt (barrier explosion, block-cyclic false sharing, dynamic queue contention, và loop fusion pha đếm) trong khi tuân thủ 100% chuẩn C++17 data-race-free.
   - Tương thích hoàn toàn với `SieveConfig`, `configure_openmp_schedule` và ma trận sweep hiện tại (`threads`, `schedule`, `v2_chunk`) mà **không cần đổi interface chung**.
   - Vẫn giữ nguyên sự tách biệt khoa học với V3-P/Cache-P: V2 cấp phát mảng toàn cục $O(N)$ trong Init Phase và phân hoạch lát cắt lớn trên mảng đó, còn V3-P/Cache-P dùng bộ nhớ $O(\sqrt{N} + T \cdot S)$ với buffer nhỏ cấp phát trong Compute Phase.
2. **Phương án dự phòng:** Nếu nhóm muốn giữ V2 bám sát tuyệt đối dạng song song hóa vòng trong theo từng $p$ để minh họa giới hạn của thuật toán sàng cơ sở so với phân đoạn, áp dụng **Phương án 1A** nhằm loại bỏ slowdown nhân tạo do block-cyclic và barrier ở phần đuôi.
3. **Kế hoạch kiểm chứng sau khi nhóm duyệt triển khai (không tự sửa code trước khi duyệt):**
   - Kiểm thử tính đúng đắn qua CTest ở cả **Debug** và **Release** với mọi `OutputMode` (`CountOnly`, `CollectPrimes`), `SchedulePolicy` (`Static`, `Dynamic`), số luồng $T \in \{1, 2, 4, 8, 12\}$ và các giá trị biên ($N \in \{0, 1, 2, 3, \dots\}$).
   - Chạy lại benchmark theo quy chuẩn `docs/experiments.md` (15 repeats, lưu đủ `.csv`, `.metadata.json`, `.log`, không ghi đè dữ liệu cũ trong `benchmarks/results/`) và chạy `benchmarks/analyze_benchmark.py` để đánh giá chính xác Compute/Total Speedup và Efficiency của cặp `V1 vs V2`.