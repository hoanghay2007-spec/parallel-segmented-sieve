# Đánh giá Thiết kế Thuật toán V2 (OpenMP Baseline Sieve) và Đặc tả Cải thiện V2-Domain

- **Phạm vi:** Phân tích V2-legacy (`src/openmp/openmp_sieve.cpp`), xử lý đầy đủ 7 mục MAJOR và 5 mục MINOR từ bản Review kỹ thuật, và chốt đặc tả triển khai `openmp_sieve_domain()` (`src/openmp/openmp_sieve_domain.cpp`).
- **Các tệp liên quan:**
  - `include/sieve/common.hpp`, `include/sieve/openmp.hpp`
  - `src/openmp/openmp_sieve.cpp` (giữ nguyên làm **V2-legacy** để đối chứng)
  - `src/openmp/openmp_sieve_domain.cpp` (triển khai **V2-domain**)
  - `src/common/scheduling.cpp` (`configure_openmp_schedule`)
  - `tests/test_v2_domain.cpp` (unit tests cô lập cho partition, first odd multiple, marking, scan và full prime list oracle)
  - `benchmarks/benchmark.cpp`, `benchmarks/run_benchmarks.py`, `benchmarks/analyze_benchmark.py`, `tests/verify_benchmark_artifacts.py`
- **Nguyên tắc suy luận:** Mọi phân tích về cache line, false sharing và cache locality trong tài liệu này là phân tích kiến trúc dựa trên mẫu truy cập bộ nhớ của mã nguồn; không suy diễn thành kết luận tỷ lệ cache miss/hit khi chưa đo Hardware Performance Counters.

---

## 1. Phân tích V2-legacy (`src/openmp/openmp_sieve.cpp`)

### 1.1. Cấu trúc dữ liệu và phân chia vòng lặp hiện tại
- V2-legacy biểu diễn các số lẻ $2i + 3$ trong mảng toàn cục `std::vector<std::uint8_t> is_composite(odd_count, 0)` với $\text{odd\_count} = \lfloor (N - 1)/2 \rfloor$ khi $N \ge 3$.
- `Init Phase` cấp phát `is_composite`, cấp phát trước `thread_primes` (nếu `CollectPrimes`), sinh danh sách `odd_base_primes` đến $\lfloor\sqrt{N}\rfloor$ và gọi `configure_openmp_schedule(config.schedule, config.v2_mark_chunk_size)`.
- Trong `Compute Phase` (khi `num_threads > 1`), V2 mở một vùng `#pragma omp parallel`, ghi nhận `actual_threads` trong `#pragma omp single`, sau đó mọi luồng cùng duyệt từng `base_p` trong `odd_base_primes`:
  - Nếu $\text{steps} < \text{team\_size} \times \text{v2\_mark\_chunk\_size}$: đánh dấu trong `#pragma omp single`.
  - Ngược lại: phân chia vòng `k = 0..steps-1` bằng `#pragma omp for schedule(runtime)`.
  - Cuối cùng mới thực hiện vòng `#pragma omp for` để đếm (`reduction`) hoặc thu thập (`thread_primes[tid]`).

### 1.2. Nguyên nhân suy giảm hiệu năng của V2-legacy
1. **Đồng bộ lặp lại theo từng base prime:** Mỗi cấu trúc `#pragma omp for` hoặc `#pragma omp single` trong vòng `odd_base_primes` không có `nowait`, nên số lượng implicit barrier tỷ lệ tuyến tính với số lượng base prime hoạt động ($\pi(\lfloor\sqrt{N}\rfloor) - 1$, lên tới 1,228 số nguyên tố lẻ tại $N = 10^8$), cộng thêm các điểm đồng bộ ở `#pragma omp single` ghi `actual_threads`, pha đếm/thu thập và barrier kết thúc vùng parallel.
2. **Chi phí `schedule(static, chunk)` với `chunk` nhỏ (`1, 2, 4, 8`):** `omp_set_schedule(omp_sched_static, chunk_size)` với `chunk_size > 0` áp dụng lập lịch **block-cyclic** (xoay vòng từng mảnh 1–8 bước) thay vì chia khối liên tục (`chunk_size = 0`). Với các số nguyên tố nhỏ ($p = 3, 5, 7$), nhiều luồng có nguy cơ ghi đan xen vào cùng cache line 64 byte (giả thuyết false sharing trên kiến trúc x86-64).
3. **Chi phí `schedule(dynamic, chunk)` với `chunk` nhỏ:** Thân vòng lặp trong chỉ gồm 1 phép ghi 1 byte, nhưng với tổng $\approx 1.45 \times 10^8$ bước tại $N = 10^8$ và `chunk` $\in \{1, 2, 4, 8\}$, các luồng liên tục tranh chấp hàng đợi runtime OpenMP sau mỗi vài phép ghi.
4. **Ngưỡng `parallel_threshold` nhỏ và áp lực bộ nhớ toàn cục:** Ngưỡng `team_size * v2_mark_chunk_size` nhỏ vẫn đẩy các vòng lặp ít bước vào worksharing; đồng thời mảng ~47.68 MB ($N = 10^8$) bị quét lặp qua hàng trăm lượt base prime.

---

## 2. Hai phương án cải thiện và quyết định lựa chọn kiến trúc

- **Phương án 1 (Global-array giữ vòng theo `base_p`, nâng granularity chunk & gom phần đuôi):** Cắt giảm phần lớn barrier và overhead runtime bằng cách tăng ngưỡng song song hóa, mở rộng kích thước chunk và gom các base prime lớn vào 1 khối `single` (biến thể 1A, C++17 data-race-free) hoặc dùng `nowait` + `std::atomic<uint8_t>` relaxed (biến thể 1B). Tuy nhiên vẫn còn nhiều lượt quét toàn mảng cho nhóm $p$ nhỏ và còn phần tuần tự ở đuôi (1A) hoặc cache-line contention (1B).
- **Phương án 2 – Được chọn triển khai (`V2-Domain`: Domain Partitioning trên Global Array):** Đảo trục song song hóa từ theo `base_p` sang **phân hoạch miền chỉ số `[0, odd_count)` thành $B$ block rời nhau**, xử lý toàn bộ base prime cần thiết rồi đếm/thu thập ngay trên từng block. Giữ nguyên biểu diễn mảng toàn cục $O(N)$ để tách bạch học thuật với V3-P (Segmented buffer $O(\sqrt{N} + T\cdot S)$).

---

## 3. Đặc tả chuẩn hóa Phương án 2 (`openmp_sieve_domain`) – Xử lý 7 MAJOR & 5 MINOR

### 3.1. Phân hoạch miền chỉ số và kiểm soát số lượng block (MAJOR-1, MINOR-2, MINOR-5)
Với $N \ge 3$, $\text{odd\_count} = \lfloor (N - 1)/2 \rfloor$ và chỉ số $i$ ánh xạ tới số lẻ $2i + 3$.
- **Không cố định minimum block size (sửa MAJOR-1):** Thay vì ép `block_size >= 65536` (gây thiếu block khi $N$ nhỏ), số block mục tiêu được xác định từ số luồng và tham số cấu hình riêng:
  $$\text{requested\_blocks} = T \times \text{v2\_domain\_blocks\_per\_thread}, \quad B = \min(\text{odd\_count}, \text{requested\_blocks})$$
- **Ngưỡng chuyển sang tuần tự:** Khi `num_threads == 1` hoặc `odd_count < num_threads` (không đủ phần tử để bảo đảm $B \ge T$), hàm chạy đường tuần tự trực tiếp (`actual_threads = 1`), không mở vùng parallel.
- **Điều kiện phân hoạch (`make_domain_blocks`):**
  - Phủ kín `[0, odd_count)`: $L_0 = 0$, $R_{B-1} = \text{odd\_count}$, $R_b = L_{b+1}$, $L_b < R_b$ (không sinh block rỗng; hai block bất kỳ không giao nhau).
  - Ranh giới được tính bằng chia thương – dư (`q = total_units / B`, `r = total_units % B`, `unit_begin = b * q + min(b, r)`) thay vì cộng dồn để tránh tràn số.
  - Khi `total_units = 1 + (odd_count - 1) / 64 >= B`, mọi ranh giới nội bộ được căn chỉnh theo bội số `64` byte; block cuối được phép ngắn hơn. Khi miền nhỏ hơn $64B$, hàm tự chuyển sang chia thương – dư trực tiếp trên `odd_count` để vẫn bảo đảm đủ $B$ block không rỗng.

### 3.2. Căn chỉnh bộ nhớ và giới hạn tuyên bố về False Sharing (MAJOR-2)
- Mảng đánh dấu `is_composite` sử dụng lớp RAII `AlignedByteBuffer` cấp phát qua `::operator new(size, std::align_val_t{64})` chuẩn C++17 (thay vì `std::vector<std::uint8_t>` vốn không bảo đảm base address căn chỉnh 64 byte).
- Với `CollectPrimes`, container kết quả theo từng block dùng `struct alignas(64) AlignedPrimeSlot { PrimeList primes; };` nhằm tách biệt siêu dữ liệu của các block kề nhau lên các đường 64 byte riêng biệt.
- **Tuyên bố trung thực:** `64` byte là **giả định kích thước cache line mục tiêu cho nền tảng x86-64 benchmark**, không phải bảo đảm cố định của chuẩn C++ hay mọi kiến trúc phần cứng (ví dụ kiến trúc cache line 128 byte). Do đó thiết kế **giảm thiểu mạnh nguy cơ false sharing tại các ranh giới block và slot kết quả trên nền tảng mục tiêu**, thay vì khẳng định "0% false sharing trên mọi phần cứng".

### 3.3. Tìm bội lẻ đầu tiên, điều kiện dừng và chống tràn số (MAJOR-5, MINOR-1, MINOR-3)
Với block chỉ số `[begin, end)`, miền số học nửa mở tương ứng là $\text{low} = 2\cdot\text{begin} + 3$ và $\text{high} = 2\cdot\text{end} + 3$.
Hàm `find_first_odd_multiple_in_range(low, high, p, first_out)` tìm bội lẻ nhỏ nhất `first` của số nguyên tố lẻ $p \ge 3$ thỏa mãn $\text{first} \ge \max(\text{low}, p^2)$, $\text{first} \equiv 0 \pmod p$, $\text{first}$ lẻ và $\text{first} < \text{high}$:
1. Kiểm tra điều kiện dừng chống tràn số: nếu `p > (high - 1) / p` thì $p^2 \ge \text{high} \Rightarrow$ dừng vòng `odd_base_primes` (vì danh sách tăng dần).
2. Tính số dư `rem = low % p` (không tính `low + p - 1` để tránh overflow); nếu `rem != 0`, cộng `add = p - rem` sau khi kiểm tra `first <= max - add`.
3. Nếu `first` chẵn, cộng thêm `p` (kiểm tra overflow) để chuyển sang bội lẻ.
4. Gán `first = max(first, p * p)` (phép `p * p` an toàn nhờ Bước 1).
5. Nếu `first >= high`, bỏ qua $p$; ngược lại ánh xạ sang chỉ số `idx = begin + (first - low) / 2` và đánh dấu với bước nhảy `step = p` (kiểm tra `block.end - idx <= step` trước khi cộng `idx += step` để tránh overflow).
- **Xử lý số nguyên tố 2 (MINOR-1):** Mảng chỉ lưu số lẻ; khi $N < 2$ trả về `count = 0`; khi $N \ge 2$ cộng số nguyên tố `2` **đúng một lần** sau khi tổng hợp `odd_prime_count` / nối `block_primes`.

### 3.4. Loop Fusion, Semantics `CountOnly` / `CollectPrimes` và An toàn Ngoại lệ (MAJOR-6, MINOR-4)
- Sau khi `mark_domain_block` hoàn tất trên block `b`, chính worker đang sở hữu block `b` gọi ngay `scan_domain_block` trên `[begin, end)`:
  - `CountOnly`: cộng `local.count` vào biến `reduction(+ : odd_prime_count)` của vùng `#pragma omp parallel`.
  - `CollectPrimes`: ước lượng vừa phải sức chứa cục bộ theo mật độ số nguyên tố ($\approx 2.2 \cdot \text{len} / \ln(\text{low} + 2) + 8$, chặn trên bởi `len`) để tránh cấp phát thừa quá lớn, sau đó move vào `block_primes[b].primes` (mỗi chỉ số `b` chỉ có duy nhất 1 writer) và nối theo thứ tự $b = 0 \dots B - 1$ sau khi thoát vùng parallel để bảo đảm danh sách tăng nghiêm ngặt.
- **Actual threads (MINOR-4):** Ghi nhận `result.actual_threads = omp_get_num_threads()` bên trong `#pragma omp single nowait`.
- **Exception safety:** Bắt ngoại lệ bên trong vòng `#pragma omp for` bằng `std::exception_ptr` + `std::atomic<bool>` để không cho exception thoát khỏi vùng OpenMP, rồi `rethrow_exception` sau khi thoát vùng parallel.

### 3.5. Tách ngữ nghĩa cấu hình và dữ liệu Benchmark (MAJOR-3, MAJOR-4, MAJOR-7)
- Giữ nguyên `openmp_sieve()` và `v2_mark_chunk_size` cho **V2-legacy**.
- Bổ sung 2 trường độc lập trong `SieveConfig`:
  - `v2_domain_blocks_per_thread` (mặc định `4`, khảo sát sweep `{1, 2, 4, 8, 16}`).
  - `v2_domain_chunk_blocks` (mặc định `1`, khảo sát sweep `{1, 2, 4, 8}`).
- Cập nhật đồng bộ CLI `sieve_benchmark`, schema CSV mới (21 cột, 9 cặp = 810 bản ghi gồm `V1 vs V2-Domain` và `V2 vs V2-Domain`), metadata JSON, `run_benchmarks.py` và `analyze_benchmark.py` (tương thích ngược hoàn toàn với bộ CSV 630 dòng cũ).
- **Cân bằng tải (MAJOR-7):** Các block đầu miền số có nhiều bội nhỏ cần đánh dấu hơn block cuối, nên khối lượng công việc không đồng đều giữa các block cùng độ dài. Do đó khảo sát thực nghiệm cả `Static` và `Dynamic` cùng nhiều mức `B/T` và `v2_domain_chunk_blocks` thay vì giả định trước chính sách tối ưu.

---

## 4. Phân tích PCAM và Độ phức tạp cho V2-Domain

| Giai đoạn PCAM | Thiết kế V2-Domain | Kiểm chứng / Giới hạn |
| :--- | :--- | :--- |
| **P – Partitioning** | Phân hoạch `[0, odd_count)` thành $B = \min(\text{odd\_count}, T \cdot \text{bpt})$ block rời nhau, căn chỉnh ranh giới 64B khi khả thi. | Kiểm chứng bằng unit test `test_partition_invariants()` (phủ kín, không overlap, không block rỗng, không overflow). |
| **C – Communication** | `odd_base_primes` read-only; mỗi block `[begin, end)` và `block_primes[b]` chỉ có 1 writer; giao tiếp cuối qua `reduction(+)`. | Không dùng `atomic` trên mảng đánh dấu; an toàn data-race theo chuẩn C++17; không chia sẻ vùng ghi. |
| **A – Agglomeration** | Gộp toàn bộ marking của mọi `base_p` và `scan_domain_block` trên cùng block vào 1 tác vụ hạt thô. | Giảm số lượt quét toàn mảng và tăng temporal locality; đánh đổi overhead kiểm tra base prime $O(B \cdot M)$ được đo qua sweep `B/T`. |
| **M – Mapping** | 1 vòng `#pragma omp for schedule(runtime)` duy nhất phân phối chỉ số block `0..B-1` theo `Static`/`Dynamic` và `v2_domain_chunk_blocks`. | Ghi nhận `actual_threads` thực tế; đo cân bằng tải và tác động của `B/T` & `chunk_blocks` qua benchmark. |

- **Độ phức tạp tính toán:** Công việc đánh dấu cốt lõi vẫn là $O(N \log\log N)$, cộng thêm chi phí kiểm tra danh sách base prime và tính `first` trên từng block tối đa $O(B \cdot M)$ với $M = \pi(\lfloor\sqrt{N}\rfloor) - 1 = \Theta(\sqrt{N}/\ln N)$ (giảm thực tế ở các block đầu nhờ điều kiện dừng `p*p >= high`).
- **Độ phức tạp không gian:** $O(N)$ byte cho mảng toàn cục `is_composite` ($\approx N/2$ byte), cộng $O(\pi(N))$ khi chạy chế độ `CollectPrimes`.
- **Mô hình thời gian tổng quát:**
  $$T_{\text{total}} \approx T_{\text{init}} + \frac{T_{\text{mark\_work}}}{P_{\text{eff}}} + T_{\text{base\_prime\_checks}} + T_{\text{schedule}} + T_{\text{scan\_collect}} + T_{\text{merge}}$$