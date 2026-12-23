# Phân tích hiệu năng V2 (OpenMP Sieve)

## Tóm tắt

- Trên máy đo của nhóm, với N = 10^8 và 12 thread, V2 dùng Dynamic chunk 8 chậm hơn V1 (tỷ số V1/V2 từ 0,19 đến 0,39). Đổi sang Static chunk 8 thì V2 nhanh hơn V1: **1,25 lần**.
- Với Dynamic, mỗi lần tăng gấp đôi chunk từ 1 lên 8, thời gian V2 giảm còn khoảng 55–68%. Chunk 8 vẫn quá nhỏ.
- Với N = 10^6 và 10^7, V2 dùng 12 thread thua V1 ở mọi cấu hình đã đo. Chỉ đổi schedule hoặc chunk là chưa đủ cho N nhỏ.
- Cấu hình nên thử tiếp trên máy đo của nhóm: **Static, chunk 1024**, đối chứng với Dynamic chunk 1024.

Phần phân tích thuật toán và phương án sửa V2 nằm trong `docs/v2_algorithm_review.md` (nhánh `docs/v2-algorithm-review`). Tài liệu này chỉ phân tích số đo và không sửa mã V2.

## 1. Dữ liệu và cách tính

- Nguồn: 19 file `benchmarks/results/rerun_20261222_*.csv`, cặp `V1 vs V2`. Mỗi file có 3 giá trị N, 15 lần lặp cho mỗi thuật toán, chế độ CountOnly. Tất cả các dòng có `valid = 1`. Các file CSV được giữ nguyên.
- Máy đo của nhóm (theo metadata): Intel Family 6 Model 154, 10 nhân vật lý, 12 luồng logic, RAM 8,2 GB, Windows 11, GCC 16.2.0, `-O3 -DNDEBUG -fopenmp`, commit `8d9fa92`.
- Số trong bảng là median của `compute_ms`, đơn vị ms. Khoảng trong ngoặc vuông là min–max.
- Speedup S = median V1 / median V2, lấy trong cùng một file. Efficiency E = S / số thread thực tế.
- Các median V1, V2 đã được tính lại từ CSV và khớp với `speedup.csv` trong `benchmark_analysis/`.

Hai đặc điểm của mã V2 (`src/openmp/openmp_sieve.cpp`) cần nhớ khi đọc số liệu:

1. Mỗi số nguyên tố cơ sở p có một vòng đánh dấu riêng, cuối vòng có barrier ngầm.
2. Vòng đánh dấu chỉ được chia cho các thread khi số bước ≥ `số thread × chunk`. Nếu không, một thread làm trong `omp single`. Vì vậy **đổi chunk cũng làm đổi số vòng chạy song song**.

## 2. Kết quả trên máy đo của nhóm

### 2.1. Theo N, 12 thread

| N | Schedule, chunk | V1 | V2 | S | E |
|---|---|---:|---:|---:|---:|
| 10^6 | Dynamic, 8 | 1,79 | 25,33 [22,48–50,30] | 0,07 | 0,006 |
| 10^6 | Static, 8 | 1,58 | 22,56 [13,53–30,02] | 0,07 | 0,006 |
| 10^7 | Dynamic, 8 | 20,37 | 143,09 [133,91–197,24] | 0,14 | 0,012 |
| 10^7 | Static, 8 | 19,49 | 40,74 [35,98–47,93] | 0,48 | 0,040 |
| 10^8 | Dynamic, 8 | 599,11 | 1787,54 [1647,99–2222,86] | 0,34 | 0,028 |
| 10^8 | Static, 8 | 572,25 | 458,68 [435,93–534,96] | **1,25** | 0,104 |

Nguồn: `rerun_20261222_schedule_schedule-{dynamic,static}.csv`.

N càng lớn thì V2 càng bớt bất lợi. Static hơn Dynamic rõ rệt ở N = 10^7 (3,5 lần) và 10^8 (3,9 lần). Ở N = 10^6 hai lịch gần như nhau, min–max chồng lên nhau.

### 2.2. Theo chunk, Dynamic, 12 thread

| Chunk | V2, N = 10^6 | V2, N = 10^7 | V2, N = 10^8 | IQR (10^8) | S (10^8) |
|---:|---:|---:|---:|---:|---:|
| 1 | 76,47 | 813,99 | 11493,07 | 597,85 | 0,04 |
| 2 | 43,41 | 620,03 | 6270,64 | 1290,64 | 0,07 |
| 4 | 39,35 | 346,96 | 3627,17 | 138,61 | 0,12 |
| 8 | 28,67 | 218,48 | 2466,95 | 82,84 | 0,19 |

Nguồn: `rerun_20261222_v2chunk_v2_chunk-{1,2,4,8}.csv`.

Ở N = 10^8, số liệu gần với dạng T = a + b/chunk. Lấy a ≈ 1048 ms, b ≈ 10445 ms từ chunk 1 và 2, công thức cho 3659 ms ở chunk 4 và 2354 ms ở chunk 8; số đo là 3627 và 2467 ms. Phần b/chunk tỷ lệ với số lần cấp phát chunk, phù hợp với chi phí lập lịch. Đây là mô tả trong khoảng chunk 1–8, không dùng để dự đoán chunk lớn.

### 2.3. Theo số thread, Dynamic chunk 8

| Thread | S (10^6) | S (10^7) | V1 (10^8) | V2 (10^8) | S (10^8) | E (10^8) |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2,70 | 1,84 | 628,59 | 528,03 | 1,19 | 1,190 |
| 2 | 0,17 | 0,28 | 670,55 | 1096,34 | 0,61 | 0,306 |
| 4 | 0,12 | 0,25 | 700,32 | 1213,90 | 0,58 | 0,144 |
| 8 | 0,10 | 0,19 | 626,49 | 1591,88 | 0,39 | 0,049 |
| 12 | 0,07 | 0,16 | 705,91 | 1845,09 | 0,38 | 0,032 |

Nguồn: `rerun_20261222_threads_threads-{1,2,4,8,12}.csv`.

Với Dynamic chunk 8, tăng thread làm V2 chậm đi. Chưa có số đo theo thread cho Static.

Ở 1 thread, V2 đi theo nhánh tuần tự (không tạo vùng parallel) nhưng vẫn nhanh hơn V1. Tính theo `total_ms` thì tỷ số ở N = 10^6 là 2,65, nên khác biệt này không phải do cách chia Init/Compute. Nguyên nhân chưa xác định; có thể do trình biên dịch tối ưu hai vòng lặp khác nhau. Hệ quả: **V1/V2 không chỉ phản ánh tác động của song song hóa**. Nếu so V2 Static 12 thread (458,68 ms) với V2 1 thread (528,03 ms) thì chỉ còn khoảng 1,15 lần, và hai số này thuộc hai đợt đo khác nhau.

### 2.4. Độ ổn định của phép đo

Có 11 file dùng cùng cấu hình V2 (12 thread, Dynamic, chunk 8), vì `segment_bytes` và `v3_chunk_size` không ảnh hưởng đến V2. Ở N = 10^8:

| Đại lượng | Nhỏ nhất | Lớn nhất |
|---|---:|---:|
| Median V2 giữa các file | 1783,82 | 2466,95 |
| S giữa các file | 0,19 | 0,39 |

Median V1 trong cả 19 file cũng thay đổi từ 430,78 đến 705,91 ms dù cấu hình V1 không đổi. Vì vậy:

- Giữa các file, median V2 lệch nhau tới 1,38 lần và median V1 tới 1,64 lần. Chênh lệch nhỏ hơn mức này giữa hai file khác nhau chưa đủ để kết luận.
- Kết luận Static hơn Dynamic (3,9 lần) và chunk 8 hơn chunk 1 (4,7 lần) ở N = 10^8 vượt xa mức dao động này.
- Kết quả Static nhanh hơn V1 1,25 lần mới có một đợt đo. Trong đợt đó min–max của V1 [469,44–669,17] và V2 [435,93–534,96] còn chồng nhau, cần đo lặp lại.

## 3. Đo thăm dò với chunk lớn trên máy khác

Dữ liệu của nhóm chưa có chunk lớn hơn 8. Để chọn khoảng chunk cần thử, đã đo thêm trên một máy khác. **Không gộp số liệu này với mục 2 và không dùng làm kết quả chính thức.**

- Máy: Apple M5 (4 nhân nhanh và 6 nhân tiết kiệm điện), RAM 16 GiB, macOS 27.2.1, Apple clang 21.0.0, libomp 23.1.7, `-O3 -DNDEBUG`.
- Mã nguồn và benchmark driver giữ nguyên của nhánh này (commit `da5f2b6`), 15 lần lặp, đo ngày 2026-12-23. Mọi kết quả có `valid = 1`.

Tỷ số V1/V2, 10 thread. Hai số trong cột N = 10^8 là hai đợt đo đủ mọi chunk; cột N = 10^7 lấy từ đợt đầu:

| Chunk | Dynamic, 10^8 | Static, 10^8 | Dynamic, 10^7 | Static, 10^7 | Số vòng song song / 1228 (10^8) |
|---:|---:|---:|---:|---:|---:|
| 8 | 0,21 / 0,22 | 1,57 / 1,14 | 0,10 | 0,51 | 1221 |
| 64 | 1,00 / 0,99 | 1,54 / 1,56 | 0,34 | 0,54 | 1159 |
| **1024** | **1,62 / 1,66** | **1,63 / 1,69** | 0,52 | 0,52 | 560 |
| 16384 | 1,27 / 1,26 | 1,26 / 1,27 | 0,50 | 0,51 | 61 |
| 262144 | 1,08 / 1,10 | 1,10 / 1,09 | 0,46 | 0,48 | 7 |

Một số lượt ở N = 10^8 bị nhiễu, rõ nhất là đợt hai của Static chunk 8 (IQR của V2 là 68 ms trên median 140 ms). Static chunk 8 và 16384 còn được đo thêm một lần, cho 1,54 và 1,46, cũng có IQR lớn (43–57 ms). Tám lượt đo theo số thread với chunk 8 và 16384 không đưa vào tài liệu vì V1 trôi từ khoảng 145 lên 230 ms trong lúc đo; phần theo số thread dưới đây đã được đo lại với chunk 1024.

Theo số thread, Static chunk 1024, hai đợt đo:

| Thread | S (10^6) | S (10^7) | S (10^8) | E (10^8) |
|---:|---:|---:|---:|---:|
| 1 | 0,86 / 0,87 | 0,95 / 1,00 | 0,96 / 0,98 | 0,96 / 0,98 |
| 2 | 0,46 / 0,50 | 0,99 / 1,00 | 1,30 / 1,33 | 0,65 / 0,66 |
| 4 | 0,39 / 0,39 | 1,17 / 1,15 | 1,59 / 1,65 | 0,40 / 0,41 |
| 8 | 0,17 / 0,17 | 0,63 / 0,61 | 1,77 / 1,79 | 0,22 / 0,22 |
| 10 | 0,14 / 0,13 | 0,52 / 0,51 | 1,67 / 1,69 | 0,17 / 0,17 |

Nhận xét, chỉ đúng cho máy này:

- Dynamic tốt lên rất nhanh khi tăng chunk từ 8 lên 1024, rồi bằng Static.
- Từ chunk 16384, cả hai lịch đều kém đi. Cùng lúc đó số vòng được chia song song giảm mạnh do ngưỡng `số thread × chunk`.
- Ở N = 10^6 với chunk 262144, không vòng đánh dấu nào được chia cho các thread, nhưng V2 vẫn mất khoảng 4,8 ms so với 0,65 ms của V1. Phần chậm này không đến từ việc cấp phát chunk đánh dấu. Phần còn lại là chi phí vùng parallel, `omp single` và barrier lặp lại cho 167 số nguyên tố cơ sở.
- Số thread tốt nhất phụ thuộc N: 1 thread ở 10^6, 4 thread ở 10^7, 8 thread ở 10^8.

## 4. Các giả thuyết

**Scheduling overhead.** N = 10^8 có 96.285.414 lượt đánh dấu, mỗi lượt chỉ ghi 1 byte. Dynamic chunk 1 phải cấp phát gần 96 triệu lần, chunk 8 khoảng 12 triệu lần. Xu hướng ở 2.2 và mục 3 đều phù hợp với giả thuyết này.

**Chi phí đồng bộ (barrier).** Số barrier bằng khoảng số lượng số nguyên tố cơ sở: 167, 445 và 1228 ở ba giá trị N. Khi N nhỏ, công việc giữa hai barrier rất ít. Điều này giải thích hợp lý vì sao Static vẫn thua V1 ở N = 10^6.

**Memory bandwidth.** Ở N = 10^8, mảng đánh dấu chiếm khoảng 47,7 MiB và được quét lại cho từng số nguyên tố cơ sở. Efficiency thấp ngay cả ở cấu hình tốt (0,104 trên máy nhóm) phù hợp với giới hạn băng thông, nhưng barrier hoặc nhân không đồng đều cũng gây ra hiện tượng tương tự.

**Cache locality.** V3-S nhanh hơn V1 khoảng 6 lần ở N = 10^8 trong `rerun_20261222_final` (658,58 so với 110,50 ms). V3-S xử lý từng đoạn nhỏ thay vì quét cả mảng, nên kết quả này gợi ý V2 bị hạn chế bởi cách truy cập bộ nhớ. Thời gian chạy không cho biết số cache miss.

**False sharing.** Với p = 3 và chunk 8, một chunk chỉ trải trên 24 byte, nhỏ hơn cache line 64 byte, nên nhiều thread có thể ghi vào cùng một line. Tuy vậy Static chunk 8 cũng có đặc điểm này mà vẫn nhanh hơn Dynamic chunk 8 đến 3,9 lần. False sharing vì thế khó là nguyên nhân chính của chênh lệch Static/Dynamic; mức ảnh hưởng riêng của nó chưa đo được.

## 5. Dữ liệu chứng minh và giả thuyết

| Nội dung | Mức độ | Căn cứ hoặc việc cần làm |
|---|---|---|
| Dynamic chunk 1–8 làm V2 chậm hơn V1 ở 12 thread | Dữ liệu chứng minh | Mọi file Dynamic 12 thread, cả ba N |
| Tăng chunk từ 1 lên 8 làm Dynamic nhanh lên | Dữ liệu chứng minh | 2.2 |
| Static chunk 8 nhanh hơn Dynamic chunk 8 ở N = 10^7 và 10^8 | Dữ liệu chứng minh | 2.1, vượt xa mức dao động ở 2.4 |
| Tăng thread làm Dynamic chunk 8 chậm đi | Dữ liệu chứng minh | 2.3 |
| Static chunk 8 nhanh hơn V1 ở N = 10^8 | Có dữ liệu, cần lặp lại | Mới có một đợt đo, S = 1,25 |
| Chunk khoảng 1024 tốt hơn chunk 8 cho Dynamic | Mới đúng trên máy thăm dò | Cần đo trên máy của nhóm |
| Chi phí cấp phát chunk là nguyên nhân chính của Dynamic chậm | Giả thuyết được dữ liệu ủng hộ | Profiling thời gian trong OpenMP runtime |
| Barrier là nguyên nhân chính khi N nhỏ | Giả thuyết được dữ liệu ủng hộ | Đo thời gian chờ barrier (VTune hoặc OMPT) |
| Memory bandwidth giới hạn V2 ở N = 10^8 | Giả thuyết | Đo băng thông bằng VTune hoặc LIKWID |
| V2 có nhiều cache miss | Giả thuyết | Hardware counter LLC/L2 miss |
| False sharing đáng kể khi chunk nhỏ | Giả thuyết | `perf c2c` trên Linux hoặc VTune |

## 6. Ma trận thí nghiệm bổ sung

Chạy trên máy đo của nhóm, giữ segment 16 KiB và V3 chunk 4 như bộ rerun. Driver tự chạy cả ba N, 15 lần lặp.

| Mã | Mục đích | Schedule | V2 chunk | Thread | Số file |
|---|---|---|---|---|---:|
| P1 | Tìm chunk cho hai lịch | Static, Dynamic | 8, 64, 1024, 4096, 16384 | 12 | 10 |
| P2 | Khả năng mở rộng của Static | Static | 8, 1024 | 1, 2, 4, 8 | 8 |
| P3 | Kiểm tra độ ổn định | Static | 8, 1024 | 12 | 4 (thêm 2 đợt) |

Tổng cộng 22 file. Nếu thiếu thời gian, ưu tiên P1 với chunk 8 và 1024, sau đó đến P3.

Ví dụ P1, phần Static:

```bash
python benchmarks/run_benchmarks.py \
  --executable build/release/sieve_benchmark \
  --output benchmarks/results/v2_static.csv \
  --sweep v2-chunk --values 8 64 1024 4096 16384 \
  --schedule static --threads 12 --segment-bytes 16384 --v3-chunk 4 \
  --build-type Release --compiler "GCC 16.2.0" --compiler-flags "-O3 -DNDEBUG"
```

Để giảm dao động ở 2.4: cắm sạc, cố định power plan, đóng ứng dụng nền, xen kẽ thứ tự cấu hình giữa các đợt.

Hai thí nghiệm sau cần sửa mã nên phải được nhóm duyệt trước:

- Tách ngưỡng song song hóa khỏi chunk. Hiện chưa thể biết chunk lớn chậm đi vì chính chunk hay vì có ít vòng chạy song song hơn.
- Đo lại P1 sau khi áp dụng phương án trong `docs/v2_algorithm_review.md`, để so sánh trước và sau.

## 7. Cấu hình đề xuất

| Thứ tự | Cấu hình | Lý do |
|---:|---|---|
| 1 | Static, chunk 1024, 12 thread | Static đã tốt nhất trên máy nhóm; 1024 tốt nhất trên máy thăm dò và trải ít nhất 3 KiB mỗi chunk |
| 2 | Dynamic, chunk 1024, 12 thread | Kiểm tra Dynamic có đuổi kịp Static khi giảm số lần cấp phát chunk |
| 3 | Static, chunk 1024, 4 và 8 thread | Máy thăm dò cho thấy dùng hết thread chưa chắc nhanh nhất |

Nếu phải chọn ngay từ dữ liệu hiện có của nhóm, dùng **Static, chunk 8** cho V2. Các bước đánh dấu của cùng một p có khối lượng như nhau, nên Dynamic ít có lợi về cân bằng tải.

Trong báo cáo nên ghi rõ V2 chỉ có lợi khi N lớn. Muốn cải thiện ở N = 10^6 và 10^7 thì cần giảm số barrier, tức là sửa thuật toán chứ không chỉ chỉnh tham số.

## 8. Hạn chế

- Bộ rerun chỉ có một file Static, và chưa có chunk lớn hơn 8.
- Phép đo trên máy nhóm dao động lớn giữa các file (2.4).
- Máy thăm dò khác CPU, hệ điều hành, compiler và OpenMP runtime. Giá trị chunk tốt nhất có thể khác trên máy của nhóm.
- Cả hai máy có nhân không đồng đều. Benchmark không cố định thread vào nhân.
- Chưa dùng profiler hoặc hardware counter, nên không kết luận về cache miss, băng thông hay false sharing.
