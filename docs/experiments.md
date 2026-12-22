# Quy trình benchmark và phân tích

## 1. Cặp thuật toán

- V1 ↔ V2: tác động của OpenMP trên sàng cơ sở.
- V1 ↔ V3-S: tác động của phân đoạn khi cả hai thuật toán chạy tuần tự.
- V3-S ↔ V3-P: tác động riêng của song song hóa Segmented Sieve.
- V1 ↔ V3-P: tỷ số tổng thể giữa baseline tuần tự và thuật toán phân đoạn song song; do thay đổi đồng thời thuật toán và execution model, không gọi là Parallel Speedup hoặc dùng để tính Parallel Efficiency.
- Cache-S ↔ Cache-P: so sánh hai biến thể cache-oriented.
- V3-S ↔ Cache-S: so sánh hiệu ứng tái sử dụng buffer ở bản tuần tự.
- V3-P ↔ Cache-P: so sánh hiệu ứng cache-oriented ở bản song song.

V1/V3-S và V3-S/Cache-S là algorithmic ratio giữa hai phiên bản tuần tự. V3-P/Cache-P so sánh hai implementation song song. Các cặp này không được diễn giải thành parallel efficiency; efficiency chỉ có ý nghĩa với baseline tuần tự và candidate song song. Benchmark chính dùng CountOnly. Muốn đo CollectPrimes phải thay đổi đồng bộ mọi phiên bản trong cặp và ghi output_mode rõ ràng.

## 2. Ma trận mặc định

Executable mặc định dùng N = 10^6, 10^7, 10^8; 15 repeats/algorithm/configuration; một warm-up cho mỗi thuật toán/N. Mỗi repeat chạy hai phía của cặp và đảo thứ tự First/Second luân phiên. Với 7 cặp, 3 N, 15 repeats và 2 thuật toán được ghi riêng cho mỗi cặp/repeat, CSV đầy đủ có 630 dòng. Runner kiểm tra số dòng, đủ 7 cặp, đúng 3 giá trị N và repeat IDs 1–15 trước khi ghi metadata sidecar. Smoke mode chỉ dành cho CI, N=10^4 và 1 repeat; không dùng số liệu smoke để báo cáo hiệu năng.

Mỗi lần chạy giữ nguyên threads, segment_bytes, schedule, v2_chunk_size và v3_chunk_size. Khi khảo sát một tham số, chỉ thay đổi tham số đó và lưu mỗi cấu hình vào CSV riêng.

## 3. Timing boundaries (đã chốt)

Tất cả timestamp dùng `std::chrono::steady_clock`.

- **Init (`init_ms`)**: sinh Base Primes và cấp phát/khởi tạo metadata, bộ đếm, cấu trúc kết quả cần thiết. Không chứa marker-buffer allocation của V3 hoặc Cache.
- **Compute (`compute_ms`)**: gồm marker-buffer allocation/zero-initialization, marking, count/collect và merge kết quả. V3 cấp phát marker buffer theo từng segment trong Compute; Cache cấp phát buffer theo thread ở đầu Compute rồi tái sử dụng qua các segment. Như vậy chi phí cấp phát marker buffer của cả hai implementation được tính trong cùng phase. Không gồm Validation, build hay console output.
- **I/O (`io_ms`)**: đọc input/ghi output nếu có. Các sieve hiện không thực hiện file I/O nên benchmark ghi 0.
- **Validation**: đối chiếu prime_count với reference sau khi Total timer đã dừng.
- **Total (`total_ms`)**: đo độc lập quanh lời gọi thuật toán. Không suy ra bằng Init + Compute + I/O.
- Build không được tính vào bất kỳ runtime nào.

Benchmark driver không in console trong lời gọi sieve. Output CSV được ghi sau toàn bộ lượt đo. Speedup phải so sánh Compute/Compute hoặc Total/Total.

## 4. CSV schema

```csv
pair,algorithm,execution_mode,order,n,repeat,actual_threads,requested_threads,schedule,output_mode,segment_bytes,v2_chunk_size,v3_chunk_size,init_ms,compute_ms,io_ms,total_ms,prime_count,valid
```

`actual_threads` là OpenMP team size thực tế; serial luôn 1. `requested_threads` là số yêu cầu trong config. Không dùng cột `num_threads` mơ hồ. `schedule` và các chunk/segment parameters được ghi nhất quán ở cả hai phía của cặp để analyzer kiểm tra cùng điều kiện. Cấu hình khác nhau phải được group riêng.

CSV legacy thiếu actual_threads/requested_threads/output_mode bị analyzer từ chối; không tự động migration vì không thể tái tạo actual thread count đáng tin cậy.

## 5. Metadata sidecar JSON

Dùng runner để tạo file `.metadata.json` cạnh CSV. Metadata gồm timestamp UTC, commit, branch, OS, CPU model, logical/physical cores, RAM, compiler/flags, C++ standard, build type, OpenMP runtime, OMP env, requested/observed actual threads, warmup/repeat, scheduling và segment/chunk config. Trường không đọc được ghi `unknown`; compiler flags và runtime cần người chạy cung cấp/xác minh. Không suy đoán metadata.

## 6. Chạy

Build Release:

```bash
cmake -S . -B build/release -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/release --parallel
ctest --test-dir build/release --output-on-failure
```

Chạy một cấu hình và lưu metadata (ví dụ):

```bash
python benchmarks/run_benchmarks.py --executable build/release/sieve_benchmark --output benchmarks/results/release_s32k_static.csv --threads 8 --segment-bytes 32768 --schedule static --v2-chunk 1 --v3-chunk 1 --build-type Release --compiler "GCC <version>" --compiler-flags "-O3 -DNDEBUG"
```

Runner từ chối ghi đè CSV hoặc metadata đã tồn tại. Để chạy cấu hình khác, dùng tên output mới. Script không tự chạy sweep lớn. Có thể chạy một one-factor sweep có kiểm soát (chỉ một tham số thay đổi mỗi lượt):

```bash
python benchmarks/run_benchmarks.py --executable build/release/sieve_benchmark --output benchmarks/results/segment.csv --sweep segment-bytes --values 16384 32768 65536 --threads 8 --schedule static
```

Các sweep được hỗ trợ: `threads`, `segment-bytes`, `schedule`, `v2-chunk`, `v3-chunk`. Mỗi cấu hình sinh CSV, JSON metadata và log riêng; file tồn tại bị skip và được báo lỗi, không ghi đè. Sweep threads lọc cấu hình lớn hơn số logical processors được hệ điều hành báo.

Phân tích:

```bash
python benchmarks/analyze_benchmark.py benchmarks/results/release_s32k_static.csv --min-repeats 5 --output-dir benchmark_analysis/release_s32k_static
```

Analyzer tạo `timing_statistics.csv`, `speedup.csv` và chart theo từng config. `plot_results.py` chỉ là compatibility entry point gọi analyzer, không chứa logic vẽ trùng lặp.

## 7. Validation analyzer

Analyzer từ chối:
- Thiếu cột/schema legacy.
- Dòng không numeric, thiếu giá trị, timing âm hoặc valid != 1.
- Sequential actual_threads khác 1; actual_threads parallel lớn hơn requested.
- Repeat thiếu/trùng hoặc không đủ ngưỡng.
- Thiếu một phía của cặp, repeat IDs lệch, prime_count không đồng nhất.
- Cấu hình khác nhau giữa hai phía của cặp.

Nếu actual_threads khác requested_threads, analyzer cảnh báo; Efficiency chỉ được tính khi parallel actual_threads ổn định trong nhóm.

## 8. Thống kê và metric

Mỗi metric timing có Median, Min, Max, Q1, Q3, IQR, Std. Tính:
- Compute Speedup = Median Compute sequential / Median Compute parallel.
- Total Speedup = Median Total sequential / Median Total parallel.
- Efficiency = Speedup / actual_threads (chỉ khi actual_threads có ý nghĩa và ổn định).

Không so sánh Compute với Total. Không kết luận Cache-P tốt hơn V3-P nếu số liệu không chứng minh. Không kết luận giảm Cache Miss khi chưa có Hardware Performance Counters.

## 9. Điều kiện tái lập

Lưu CSV gốc, JSON sidecar, commit hash, môi trường, flags, repeat/warm-up và cấu hình. Không ghi đè dữ liệu cũ. Không dùng CTest/smoke timings làm benchmark hiệu năng. Không tạo số liệu giả.


## 10. Quản lý dữ liệu benchmark

Chỉ giữ kết quả benchmark theo schema hiện tại cùng CSV, metadata JSON và log.
Không giữ song song các CSV lịch sử ở thư mục gốc hoặc biểu đồ cũ trong
`benchmark_analysis/`, vì các file đó không cung cấp đủ
`requested_threads`, `actual_threads`, `output_mode` và sidecar metadata để
analyzer mới có thể tái tạo đúng điều kiện chạy. Không suy ra
`actual_threads` từ `num_threads` của dữ liệu cũ.

## 11. Kết quả tối ưu và sweep

Kết quả cấu hình cuối hợp nhất trên `N=10^8`, 12 thread:

- Cấu hình: 16 KiB segment, Dynamic, V2 chunk 8, V3 chunk 4.
- `V3-S vs V3-P`: Compute speedup median khoảng 4.07x, efficiency khoảng
  0.339.
- Paired Compute ratio median khoảng 3.89.
- Ước lượng serial fraction theo mô hình Amdahl khoảng 17.7%.
- `Cache-S vs Cache-P`: Compute speedup median khoảng 4.70x.
- `V1 vs V3-P`: chỉ báo cáo baseline/candidate ratio; không gọi là parallel
  speedup hoặc efficiency vì implementation cũng thay đổi.
- Sweep cho thấy 16 KiB tốt hơn 32/64 KiB trong điều kiện thử này;
  Dynamic tốt hơn Static; V3 chunk 4 là tốt nhất trong mẫu chunk đã thử;
  V2 chunk 8 cải thiện V2 so với chunk 1 nhưng V2 vẫn yếu hơn V1 trên CPU này.

Các kết quả này chỉ mô tả máy và toolchain đã ghi trong metadata.
Không suy ra kết luận cache miss/hit từ timing; hardware counters chưa được
đo. Outlier được xác định bằng IQR fence 1.5×IQR nhưng không tự động loại
khỏi dữ liệu thô.

## 12. Bộ dữ liệu thô của từng cấu hình

Mỗi cấu hình benchmark được lưu theo ba file cùng basename:

- `.csv`: dữ liệu thô 630 record, 7 cặp, 3 N và 15 repeats.
- `.metadata.json`: commit, branch, OS, CPU, RAM, compiler/flags, build type,
  OpenMP environment, requested/actual threads và cấu hình benchmark.
- `.log`: command đã chạy cùng toàn bộ stdout/stderr của benchmark executable.

Các file nằm trong `benchmarks/results/`:

- `final_optimized_20261222.*`: cấu hình cuối hợp nhất.
- `sweep_segment_segment_bytes-{16384,32768,65536}.*`: sweep segment size.
- `sweep_threads_threads-{1,2,4,8,12}.*`: sweep thread count.
- `sweep_schedule_schedule-{static,dynamic}.*`: sweep schedule.
- `sweep_v2_chunk_v2_chunk-{1,2,4,8}.*`: sweep V2 chunk size.
- `sweep_v3_chunk_v3_chunk-{1,2,4,8}.*`: sweep V3 chunk size.

Không bỏ `.log` khỏi repository: log là bằng chứng command và stderr của
từng cấu hình. Mỗi CSV phải đi cùng metadata và log để dữ liệu có thể truy
nguyên và tái phân tích.
