# Quy trình benchmark và phân tích

## 1. Cặp thuật toán

- V1 ↔ V2: so sánh end-to-end giữa sàng cơ sở tuần tự và implementation OpenMP.
- V1 ↔ V3-S: so sánh end-to-end giữa sàng cơ sở và Segmented Sieve tuần tự.
- V3-S ↔ V3-P: tác động riêng của song song hóa Segmented Sieve.
- V1 ↔ V3-P: tỷ số end-to-end giữa baseline tuần tự và thuật toán phân đoạn song song; không gọi là Parallel Speedup hoặc dùng để tính Parallel Efficiency.
- V1 ↔ V2-Domain: tỷ số end-to-end giữa implementation V2-Domain và V1.
- V2 ↔ V2-Domain: tỷ số hai implementation V2 trên cùng miền đánh dấu.
- Cache-S ↔ Cache-P: so sánh hai biến thể cache-oriented.
- V3-S ↔ Cache-S: so sánh hiệu ứng tái sử dụng buffer ở bản tuần tự.
- V3-P ↔ Cache-P: so sánh hiệu ứng cache-oriented ở bản song song.

**Phase compatibility:** V1 thực hiện việc tìm prime ứng viên và marking trong Compute, trong khi V2, V2-Domain, V3 và Cache sinh Base Primes trong Init. Vì vậy, các cặp có baseline V1 không được dùng riêng `compute_ms` để tính Compute Speedup/Compute Efficiency. Riêng `V1 vs V2-Domain` có metric bổ sung `algorithm_ms = init_ms + compute_ms`, được tính trên từng repeat. Analyzer báo cáo `algorithm_ratio` và paired ratio từ metric này. Đây là **Algorithm time ratio** (V1/V2-Domain, toàn bộ Init + Compute, không gồm I/O), không phải Parallel Speedup. Vì V1 và V2-Domain là hai implementation khác nhau, không chia tỷ số này cho số thread để gọi là Parallel Efficiency. Với `V1 vs V2`, `V1 vs V3-S` và `V1 vs V3-P`, hiện chỉ báo cáo `total_ratio`; không suy diễn thành Parallel Speedup/Efficiency. Total time là phép đo end-to-end độc lập, không nhất thiết bằng tổng các phase.

`V2 vs V2-Domain`, `V3-S vs V3-P`, `Cache-S vs Cache-P`, `V3-S vs Cache-S` và `V3-P vs Cache-P` có phạm vi Compute tương ứng theo timing contract nên có thể báo cáo Compute ratio. Chỉ `V3-S vs V3-P` và `Cache-S vs Cache-P` là cặp sequential-baseline/parallel-candidate được dùng để tính Parallel Speedup và Efficiency. V1-based comparisons không được suy diễn thành Parallel Efficiency.

Benchmark chính dùng CountOnly. Muốn đo CollectPrimes phải thay đổi đồng bộ mọi phiên bản trong cặp và ghi output_mode rõ ràng.

## 2. Ma trận mặc định

Executable mặc định dùng N = 10^6, 10^7, 10^8; 15 repeats/algorithm/configuration; một warm-up cho mỗi thuật toán/N. Mỗi repeat chạy hai phía của cặp và đảo thứ tự First/Second luân phiên. Với schema hiện tại gồm 9 cặp, 3 N, 15 repeats và 2 thuật toán được ghi riêng cho mỗi cặp/repeat, CSV đầy đủ có 810 dòng. Runner kiểm tra số dòng, đủ 9 cặp, đúng 3 giá trị N và repeat IDs 1–15 trước khi ghi metadata sidecar. Smoke mode chỉ dành cho CI, N=10^4 và 1 repeat; không dùng số liệu smoke để báo cáo hiệu năng.

Mỗi lần chạy giữ nguyên threads, segment_bytes, schedule, v2 chunk, V2-domain block/chunk và v3 chunk. Khi khảo sát một tham số, chỉ thay đổi tham số đó và lưu mỗi cấu hình vào CSV riêng.

## 3. Timing boundaries (đã chốt)

Tất cả timestamp dùng `std::chrono::steady_clock`.

- **Init (`init_ms`)**: sinh Base Primes và cấp phát/khởi tạo metadata, bộ đếm, cấu trúc kết quả cần thiết. Không chứa marker-buffer allocation của V3 hoặc Cache.
- **Compute (`compute_ms`)**: gồm marker-buffer allocation/zero-initialization, marking, count/collect và merge kết quả. V3 cấp phát marker buffer theo từng segment trong Compute; Cache cấp phát buffer theo thread ở đầu Compute rồi tái sử dụng qua các segment. Như vậy chi phí cấp phát marker buffer của cả hai implementation được tính trong cùng phase. Không gồm Validation, build hay console output.
- **I/O (`io_ms`)**: đọc input/ghi output nếu có. Các sieve hiện không thực hiện file I/O nên benchmark ghi 0.
- **Validation**: đối chiếu prime_count với reference sau khi Total timer đã dừng.
- **Total (`total_ms`)**: đo độc lập quanh lời gọi thuật toán. Không suy ra bằng Init + Compute + I/O.
- Build không được tính vào bất kỳ runtime nào.

Benchmark driver không in console trong lời gọi sieve. Output CSV được ghi sau toàn bộ lượt đo. Speedup phải so sánh cùng phạm vi công việc. Analyzer chỉ tạo Compute ratio cho các cặp có phase boundary tương thích. Với V1/V2-Domain, `algorithm_ms = init_ms + compute_ms` gom chi phí Init và Compute vào cùng phạm vi; metric này không gồm I/O và không thay thế `total_ms`. Không dùng `compute_ms` riêng của cặp này để tính Speedup.

## 4. CSV schema

```csv
pair,algorithm,execution_mode,order,n,repeat,actual_threads,requested_threads,schedule,output_mode,segment_bytes,v2_chunk_size,v2_domain_blocks_per_thread,v2_domain_chunk_blocks,v3_chunk_size,init_ms,compute_ms,io_ms,total_ms,prime_count,valid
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
python benchmarks/run_benchmarks.py --executable build/release/sieve_benchmark --output benchmarks/results/release_s32k_static.csv --threads 12 --segment-bytes 32768 --schedule static --v2-chunk 1 --v3-chunk 1 --v2-domain-blocks-per-thread 4 --v2-domain-chunk-blocks 1 --build-type Release --compiler "GCC <version>" --compiler-flags "-O3 -DNDEBUG"
```

Runner từ chối ghi đè CSV hoặc metadata đã tồn tại. Để chạy cấu hình khác, dùng tên output mới. Script không tự chạy sweep lớn. Có thể chạy một one-factor sweep có kiểm soát (chỉ một tham số thay đổi mỗi lượt):

```bash
python benchmarks/run_benchmarks.py --executable build/release/sieve_benchmark --output benchmarks/results/segment.csv --sweep segment-bytes --values 16384 32768 65536 --threads 8 --schedule static
```

Các sweep được hỗ trợ: `threads`, `segment-bytes`, `schedule`, `v2-chunk`, `v3-chunk`,
`v2-domain-blocks-per-thread`, `v2-domain-chunk-blocks`. Mỗi cấu hình sinh CSV,
JSON metadata và log riêng; file tồn tại bị skip và được báo lỗi, không ghi đè.
Sweep threads lọc cấu hình lớn hơn số logical processors được hệ điều hành báo.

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

Mỗi metric timing có Median, Min, Max, Q1, Q3, IQR, Std. Ngoài bốn phase gốc, analyzer thống kê `algorithm_ms = init_ms + compute_ms`.
- Compute Speedup = Median Compute sequential / Median Compute parallel, chỉ với cặp có Compute boundary tương thích.
- Total Speedup = Median Total sequential / Median Total parallel, chỉ với các cặp sequential/parallel có cùng thuật toán và phạm vi đo phù hợp.
- Algorithm time ratio của V1/V2-Domain = Median Algorithm V1 / Median Algorithm V2-Domain; không gọi là Parallel Speedup và không tính Parallel Efficiency từ cặp khác implementation này.
- Efficiency = Speedup / actual_threads (chỉ khi actual_threads có ý nghĩa và ổn định, và baseline tuần tự thuộc cùng thuật toán).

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

## 11. Kết quả chính và kết quả sweep

Bộ benchmark chính mới nhất phải được xác định bằng commit, timestamp và tên
file trong `benchmarks/results/`. Không lấy kết quả cũ hoặc kết quả sweep
để thay thế benchmark chính nếu môi trường/cấu hình không cùng điều kiện.

Với `N=10^8`, 12 thread và cấu hình chính 32 KiB segment/static:

- `V2-Domain` là implementation V2 mới được benchmark trong cặp
  `V1 vs V2-Domain` và `V2 vs V2-Domain`.
- `V1 vs V2` phải được đọc từ implementation V2-legacy được ghi trong CSV.
- Không ghép các số đo V2-legacy cũ 22/12 với bộ V2-domain mới.

Các kết quả cụ thể lấy từ median trong `timing_statistics.csv` và các tỷ số
trong `speedup.csv`; không ghi giá trị riêng trong tài liệu nếu chưa kiểm tra
lại trực tiếp bộ dữ liệu tương ứng. Không suy ra kết luận cache miss/hit từ
timing; hardware counters chưa được đo. Outlier được xác định bằng IQR fence
1.5×IQR nhưng không tự động loại khỏi dữ liệu thô.

## 12. Bộ dữ liệu thô của từng cấu hình

Mỗi cấu hình benchmark được lưu theo ba file cùng basename:

- `.csv`: dữ liệu thô 810 record đối với schema 9 cặp, 3 N và 15 repeats.
- `.metadata.json`: commit, branch, OS, CPU, RAM, compiler/flags, build type,
  OpenMP environment, requested/actual threads và cấu hình benchmark.
- `.log`: command đã chạy cùng toàn bộ stdout/stderr của benchmark executable.

Các file nằm trong `benchmarks/results/`:

- `v2_domain_official_bpt_v2_domain_blocks_per_thread-{1,2,4,8,16}.*`: sweep
  blocks-per-thread dành cho V2-domain.
- `v2_revised_official_20261224.*`: bộ benchmark chính của V2-domain sau
  khi tích hợp implementation mới.

Không bỏ `.log` khỏi repository: log là bằng chứng command và stderr của
từng cấu hình. Mỗi CSV phải đi cùng metadata và log để dữ liệu có thể truy
nguyên và tái phân tích.
