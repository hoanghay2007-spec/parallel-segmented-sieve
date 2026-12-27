# A1 – Tính tích vô hướng hai vector song song với OpenMP (`a1_dot_product`)

Module độc lập (đồng thời tích hợp CMake/CTest với kho dự án chính) cài đặt bài toán chung **A1: Tính tích vô hướng hai vector $s = \sum_{i=0}^{N-1} a_i b_i$** bằng **C++17, OpenMP, CMake và Python**.

- **Code Owner:** Phạm Ngọc Đức Anh (`CaCanCu`)
- **Mục đích bàn giao:** Cung cấp mã nguồn hoàn chỉnh, bộ kiểm thử tự động, script benchmark có truy vết provenance (`executable_sha256`), dữ liệu thực nghiệm CSV/JSON/log, biểu đồ PNG và đặc tả kỹ thuật phục vụ các mục báo cáo A1 (`2.1`, `3.2`, `3.4.1`, `4.3`, `5.2`, `6.5`, `7.1`).

---

## 1. Cấu trúc thư mục

```text
a1_dot_product/
├── CMakeLists.txt                       # Build độc lập hoặc qua root CMakeLists.txt
├── README.md                            # Hướng dẫn tái lập & tài liệu bàn giao kỹ thuật
├── include/
│   └── dot_product.h                    # Interface chung: DotProductConfig, DotProductResult, Seq/OMP/Ref APIs
├── src/
│   ├── dot_product_seq.cpp              # Khởi tạo tất định (splitmix64), lõi tuần tự & Kahan reference
│   ├── dot_product_omp.cpp              # Lõi song song OpenMP (reduction + schedule(runtime))
│   └── main.cpp                         # CLI: chế độ --run, --benchmark (warm-up + 15 repeats) và --smoke
├── tests/
│   ├── test_dot_product.cpp             # Unit test: tuần tự, song song, biên, sai số Kahan, stress test, invalid input
│   └── run_a1_smoke.py                  # CTest smoke cho benchmark & analyzer (dùng TemporaryDirectory)
└── benchmarks/
    ├── run_benchmark.py                 # Runner đơn nhân tố: xuất bộ ba .csv / .metadata.json / .log
    ├── analyze_dot_product.py           # Thống kê Median, Min–Max, IQR, Std, Speedup, Efficiency, Bandwidth (GB/s) & vẽ PNG
    ├── results/                         # Dữ liệu thô thực nghiệm A1 (tách biệt hoàn toàn với benchmarks/results/ của A2)
    └── analysis/                        # Bảng tổng hợp (a1_timing_statistics.csv, a1_speedup.csv) & biểu đồ PNG
```

---

## 2. Thiết kế thuật toán, Giả mã và PCAM (Tài liệu bàn giao cho Báo cáo)

### 2.1. Khởi tạo dữ liệu tất định và ranh giới đo thời gian
- Hai vector $a, b \in \mathbb{R}^N$ dùng kiểu `double` (8 byte/phần tử $\Rightarrow$ tổng dung lượng cặp vector là $16N$ byte).
- Dữ liệu được sinh tất định qua hàm băm `splitmix64(i ^ (seed * const))` ánh xạ vào đoạn $[0.25, 1.25)$, đảm bảo kết quả nhất quán giữa mọi hệ điều hành và trình biên dịch.
- **Ranh giới đo thời gian (`std::chrono::steady_clock`):**
  - `init_ms`: cấp phát và khởi tạo hai vector `a`, `b`. `omp_set_schedule()` được gọi trong compute OpenMP và được tính trong `compute_ms`.
  - `compute_ms`: chỉ đo vòng lặp tính tổng $\sum a_i b_i$.
  - `io_ms`: `0.0` (không đọc/ghi tệp trong vòng đo).
  - `total_ms`: đo độc lập xung quanh lời gọi đầy đủ `dot_product_seq()` / `dot_product_omp()`.

### 2.2. Giả mã bản tuần tự và bản song song OpenMP

```text
DOT_PRODUCT_SEQ(a, b, N):
    sum = 0.0
    for i = 0 to N - 1:
        sum = sum + a[i] * b[i]
    return sum

DOT_PRODUCT_OMP(a, b, N, num_threads, schedule, chunk_size):
    if N == 0: actual_threads = 1; return 0.0
    omp_set_schedule(schedule, chunk_size)      // chunk_size == 0 -> mặc định runtime
    sum = 0.0
    parallel num_threads(num_threads) reduction(+ : sum):
        single nowait: actual_threads = omp_get_num_threads()
        for i = 0 to N - 1 schedule(runtime):
            sum = sum + a[i] * b[i]
    return (sum, actual_threads)
```

### 2.3. Thiết kế theo quy trình PCAM
1. **Partitioning (Phân hoạch):** Phân rã tích vô hướng thành $N$ phép nhân phần tử độc lập $c_i = a_i \cdot b_i$ theo chỉ số $i \in [0, N)$. Không có phụ thuộc dữ liệu giữa các phép nhân.
2. **Communication (Giao tiếp & đồng bộ):** Các vector đầu vào `a`, `b` chỉ đọc trong vùng song song (không có data race). Giao tiếp giữa các luồng phát sinh ở bước điều phối work-sharing (`omp for`) và bước tổng hợp kết quả cuối vùng song song thông qua `reduction(+ : sum)` (tạo biến cộng dồn cục bộ về mặt ngữ nghĩa cho từng luồng, giảm lock contention; lưu ý chuẩn OpenMP không quy định căn chỉnh cache line cho các bản sao nội bộ của `reduction`).
3. **Agglomeration (Gom nhóm):** Gom các chỉ số liên tiếp thành các khối lớn cho từng luồng (`schedule(static)` mặc định với `chunk_size = 0`, hoặc gom theo `chunk_size` tường minh khi khảo sát `Static`/`Dynamic`) nhằm giảm chi phí lập lịch và tối ưu truy cập bộ nhớ tuần tự (*spatial locality* & hardware prefetching).
4. **Mapping (Ánh xạ):** Ánh xạ các khối chỉ số lên đội `actual_threads` luồng OpenMP (`omp_set_dynamic(0)`) chạy trên các lõi CPU thông qua `#pragma omp for schedule(runtime)`.

### 2.4. Luồng xử lý (Sơ đồ khối)

```text
[Config: N, T, schedule, chunk, seed]
                │
                ▼
     [Validate Config] ──(invalid)──▶ throw std::invalid_argument
                │
                ▼
      [Init Phase (init_ms)]
  Cấp phát & sinh a[0..N-1], b[0..N-1]
  Thiết lập omp_set_schedule (bản OMP)
                │
                ▼
    [Compute Phase (compute_ms)]
  ┌─────────────────────────┬──────────────────────────────┐
  │ Seq: vòng for tuần tự   │ OMP: parallel reduction(+)   │
  │ (actual_threads = 1)    │ + omp for schedule(runtime)  │
  └─────────────────────────┴──────────────────────────────┘
                │
                ▼
 [Kiểm chứng ngoài vùng đo: so sánh rel_error <= 1e-10]
                │
                ▼
 [Xuất CSV + metadata JSON (executable_sha256) + log + Biểu đồ PNG]
```

---

## 3. Hướng dẫn Build, Test và Tái lập Benchmark

### 3.1. Build & Test tích hợp trong kho dự án chính (17/17 CTest)

```bash
# Debug
cmake -S . -B build/debug -G Ninja -DCMAKE_BUILD_TYPE=Debug
cmake --build build/debug --parallel
ctest --test-dir build/debug --output-on-failure

# Release
cmake -S . -B build/release -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/release --parallel
ctest --test-dir build/release --output-on-failure
```

### 3.2. Build & Test độc lập riêng thư mục `a1_dot_product/` (5/5 CTest)

```bash
cmake -S a1_dot_product -B build/a1_standalone -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/a1_standalone --parallel
ctest --test-dir build/a1_standalone --output-on-failure
```

### 3.3. Chạy thử nhanh CLI và chạy Benchmark tái lập

```bash
# Chạy thử 1 lần với N = 1,000,000, 4 luồng, Static mặc định
./build/release/a1_dot_product/a1_dot_product --run 1000000 4 static 0

# Sweep số luồng T = 1, 2, 4, 8, 12 (1 warm-up, 15 repeats, lưu CSV + metadata JSON + log)
python a1_dot_product/benchmarks/run_benchmark.py \
  --executable build/release/a1_dot_product/a1_dot_product \
  --output a1_dot_product/benchmarks/results/a1_custom_threads.csv \
  --sweep threads --values 1 2 4 8 12 \
  --schedule static --chunk-size 0 --repeat-count 15 \
  --build-type Release \
  --compiler "GCC 16.2.0 (MSYS2 UCRT64)" \
  --compiler-flags "-O3 -DNDEBUG -std=c++17 -fopenmp -Wall -Wextra -Wpedantic" \
  --openmp-runtime "GCC libgomp" \
  --openmp-runtime-version "OpenMP 5.2"

# Phân tích thống kê và sinh biểu đồ PNG
python a1_dot_product/benchmarks/analyze_dot_product.py \
  a1_dot_product/benchmarks/results/a1_custom_threads_threads-*.csv \
  --min-repeats 5 \
  --output-dir a1_dot_product/benchmarks/analysis/custom_threads
```

---

## 4. Tóm tắt Kiểm thử (5/5 CTest A1 – Mục 5.2)

| # | Tên CTest | Phạm vi kiểm chứng | Trạng thái |
| :---: | :--- | :--- | :---: |
| 1 | `A1_DotProductUnit` | Tuần tự (`N=0, 1`, vector trực giao, vector 0); song song & tương đương (`N` biên `0..1000`, $N < T$, $T \in \{1,2,4,8,12\}$, `Static`/`Dynamic`, `chunk ∈ {0,1,4,16}`); sai số số thực đối chiếu **Kahan `long double`** tới $N = 10^6$ và vector xen kẽ dấu triệt tiêu; stress test `Dynamic` 20 lượt ($T=12$); từ chối tham số sai (`num_threads=0`, `chunk<0`, enum sai, con trỏ null). | **Passed** |
| 2 | `A1_DotProductBenchmarkSmoke` | Chạy `a1_dot_product --benchmark ... --smoke` vào `TemporaryDirectory`, xác nhận 4 dòng CSV hợp lệ (`valid == 1`). | **Passed** |
| 3 | `A1_DotProductAnalyzerSmoke` | Chạy `analyze_dot_product.py` trên CSV smoke, xác nhận sinh `a1_speedup.csv`, `a1_timing_statistics.csv` và biểu đồ PNG. | **Passed** |
| 4 | `A1_PythonScriptsSyntax` | Kiểm tra cú pháp (`py_compile`) toàn bộ 3 script Python của A1. | **Passed** |
| 5 | `A1_BenchmarkRunnerDryRun` | Kiểm tra sinh ma trận cấu hình sweep của `run_benchmark.py --dry-run`. | **Passed** |

*Xác nhận tích hợp trên nhánh `feat/a1-dot-product` (commit `f2aa7cf`, Windows 11, Intel Core i7-10750H, GCC 16.2.0 MSYS2 UCRT64, `-Wall -Wextra -Wpedantic -fopenmp`, 0 cảnh báo): **17/17 CTest Passed** ở cả Debug (`33.61 s`) và Release (`30.07 s`).*

---

## 5. Tóm tắt Kết quả Thực nghiệm (Mục 6.5)

- **Môi trường đo (bộ dữ liệu kèm theo trong `a1_dot_product/benchmarks/results/`):** Windows 11 64-bit, **Intel Core i7-10750H** (6 nhân vật lý / 12 luồng logic, RAM 16 GB), GCC 16.2.0 MSYS2 UCRT64 (`-O3 -DNDEBUG -std=c++17 -fopenmp`), `GCC libgomp` (OpenMP 5.2), `OMP_DYNAMIC=FALSE`, commit `f2aa7cf`.
- **Thiết kế thực nghiệm:** 4 kích thước $N \in \{10^5, 10^6, 10^7, 5\times 10^7\}$ (tổng cặp vector `double` lần lượt $1{,}53$, $15{,}26$, $152{,}59$ và $762{,}94\text{ MiB}$), 1 warm-up + **15 repeats**, luân phiên thứ tự `Seq ↔ OMP`.
- **Lưu ý môi trường:** Nếu cần đồng nhất phần cứng với bộ đo chính thức A2 (Intel Core i5-1235U, 10C/12T), nhóm trưởng có thể chạy lại đúng 2 lệnh ở Mục 3.3 trên máy đo chính thức; script tự động ghi nhận đầy đủ `commit_hash` và `executable_sha256` mới.

### 5.1. Sweep số luồng (`Static`, `chunk = 0`, Median trên 15 lượt)

| $T$ | $N$ | Cặp vector (MiB) | Seq Compute (ms) | OMP Compute (ms) | Compute Speedup | Compute Efficiency | OMP Effective BW (GB/s) | Max Rel Error |
| :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| 1 | 100,000 | 1.53 | 0.1658 | 0.2088 | 0.794x | 0.794 | 7.66 | `0.00e+00` |
| 1 | 1,000,000 | 15.26 | 1.7019 | 1.7938 | 0.949x | 0.949 | 8.92 | `0.00e+00` |
| 1 | 10,000,000 | 152.59 | 13.8848 | 14.1009 | 0.985x | 0.985 | 11.35 | `0.00e+00` |
| 1 | 50,000,000 | 762.94 | 69.6104 | 69.3482 | 1.004x | 1.004 | 11.54 | `0.00e+00` |
| 2 | 100,000 | 1.53 | 0.1147 | 0.1458 | 0.787x | 0.393 | 10.97 | `0.00e+00` |
| 2 | 1,000,000 | 15.26 | 1.2764 | 0.8427 | 1.515x | 0.757 | 18.99 | `0.00e+00` |
| 2 | 10,000,000 | 152.59 | 13.8331 | 11.3099 | 1.223x | 0.612 | 14.15 | `5.28e-14` |
| 2 | 50,000,000 | 762.94 | 68.2843 | 51.1615 | 1.335x | 0.667 | 15.64 | `2.42e-13` |
| 4 | 100,000 | 1.53 | 0.1147 | 0.2639 | 0.435x | 0.109 | 6.06 | `0.00e+00` |
| 4 | 1,000,000 | 15.26 | 1.3089 | 0.8170 | **1.602x** | 0.401 | **19.58** | `0.00e+00` |
| 4 | 10,000,000 | 152.59 | 14.2799 | 10.3279 | 1.383x | 0.346 | 15.49 | `6.57e-14` |
| 4 | 50,000,000 | 762.94 | 67.9135 | 48.7883 | **1.392x** | 0.348 | **16.40** | `2.79e-13` |
| 8 | 100,000 | 1.53 | 0.1255 | 0.3344 | 0.375x | 0.047 | 4.78 | `0.00e+00` |
| 8 | 1,000,000 | 15.26 | 1.3773 | 1.0735 | 1.283x | 0.160 | 14.90 | `0.00e+00` |
| 8 | 10,000,000 | 152.59 | 14.0060 | 10.7493 | 1.303x | 0.163 | 14.88 | `6.57e-14` |
| 8 | 50,000,000 | 762.94 | 68.8060 | 49.6316 | 1.386x | 0.173 | 16.12 | `2.66e-13` |
| 12 | 100,000 | 1.53 | 0.1181 | 0.4252 | 0.278x | 0.023 | 3.76 | `0.00e+00` |
| 12 | 1,000,000 | 15.26 | 1.2769 | 1.0645 | 1.200x | 0.100 | 15.03 | `0.00e+00` |
| 12 | 10,000,000 | 152.59 | 13.9609 | 10.8890 | 1.282x | 0.107 | 14.69 | `6.59e-14` |
| 12 | 50,000,000 | 762.94 | 68.6445 | 51.2710 | 1.339x | 0.112 | 15.60 | `2.65e-13` |

### 5.2. So sánh Static vs Dynamic (`T = 12`, `chunk = 65536`, Median trên 15 lượt)

| Chính sách | $N$ | Seq Compute (ms) | OMP Compute (ms) | Compute Speedup | OMP Effective BW (GB/s) | Max Rel Error |
| :--- | ---: | ---: | ---: | ---: | ---: | :---: |
| Static | 100,000 | 0.1204 | 0.4837 | 0.249x | 3.31 | `0.00e+00` |
| Dynamic | 100,000 | 0.1384 | 0.3533 | 0.392x | 4.53 | `0.00e+00` |
| Static | 1,000,000 | 1.2848 | 1.0975 | 1.171x | 14.58 | `0.00e+00` |
| Dynamic | 1,000,000 | 1.2713 | 1.1236 | 1.131x | 14.24 | `0.00e+00` |
| Static | 10,000,000 | 13.8219 | 10.7248 | 1.289x | 14.92 | `6.57e-14` |
| Dynamic | 10,000,000 | 15.3184 | 10.9134 | 1.404x | 14.66 | `6.57e-14` |
| Static | 50,000,000 | 74.1174 | 53.8659 | 1.376x | 14.85 | `2.74e-13` |
| Dynamic | 50,000,000 | 69.9576 | 52.6739 | 1.328x | 15.19 | `2.78e-13` |

### 5.3. Phân tích cốt lõi (Memory Bandwidth Bound)
1. **Cường độ tính toán thấp:** Mỗi phần tử đòi hỏi đọc 16 byte (`a[i]`, `b[i]` kiểu `double`) và chỉ thực hiện 2 FLOPs (1 nhân, 1 cộng) $\Rightarrow \text{Arithmetic Intensity} = 0{,}125\text{ FLOP/byte}$.
2. **Chi phí điều phối áp đảo ở $N$ nhỏ:** Tại $N = 10^5$, thời gian tính chỉ $\approx 0{,}12\text{ ms}$, nhỏ hơn chi phí khởi chạy/đồng bộ đội luồng OpenMP nên bản song song chậm hơn bản tuần tự.
3. **Bão hòa băng thông bộ nhớ chính ở $N$ lớn:** Từ $N = 10^7$ ($152{,}59\text{ MiB}$) đến $5\times 10^7$ ($762{,}94\text{ MiB}$), dữ liệu vượt xa L3 cache ($12\text{ MiB}$). Băng thông hiệu dụng tăng từ $\approx 11{,}5\text{ GB/s}$ ($T=1$) lên mức trần **$\approx 15{,}5\text{–}16{,}4\text{ GB/s}$** ngay tại $T = 4$ (Speedup $\approx 1{,}39\times$), sau đó đi ngang khi tăng lên $T = 8, 12$.
4. **Hiệu năng tương đương giữa `Static` và `Dynamic` ở chunk lớn:** Vì chi phí tính mỗi phần tử đồng đều và nút thắt nằm ở bộ nhớ chính, hai chính sách `Static` và `Dynamic` với `chunk = 65536` cho tốc độ gần tương đương ở $N \ge 10^7$.
5. **Biểu đồ PNG đã tạo sẵn cho báo cáo:**
   - `benchmarks/analysis/threads_sweep/a1_sweep_compute_time_vs_threads.png`
   - `benchmarks/analysis/threads_sweep/a1_sweep_speedup_vs_threads.png`
   - `benchmarks/analysis/threads_sweep/a1_sweep_efficiency_vs_threads.png`
   - `benchmarks/analysis/threads_sweep/a1_sweep_bandwidth_vs_threads.png`
   - `benchmarks/analysis/schedule_sweep/a1_sweep_schedule_comparison.png`

## Kiểm chứng benchmark độc lập
Benchmark dùng Kahan compensated summation trên `long double` làm reference độc lập từ cùng vector đầu vào; reference được tính ngoài vùng đo. Mỗi kết quả Seq/OMP được so sánh trực tiếp với reference, không dùng Seq warm-up làm oracle duy nhất. `io_ms = 0` vì không có file I/O trong vùng đo; CSV được ghi sau toàn bộ lượt đo. `total_ms` bao quanh lời gọi thuật toán (Init + Compute), không bao gồm ghi CSV.
