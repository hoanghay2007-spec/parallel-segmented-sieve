# Kế hoạch thực nghiệm và phân tích hiệu năng

## 1. Mục tiêu

Đánh giá thuật toán cơ sở/segmented, số OpenMP threads, segment size,
scheduling/chunk size, marker representation/cache locality và output
mode.

Benchmark runner và thống kê do thành viên phụ trách benchmark quản lý.
Minh Hằng cung cấp cấu hình kỹ thuật và diễn giải V3.

## 2. Ma trận so sánh

  So sánh        Câu hỏi
  -------------- --------------------------------------------------
  V1 vs V2       OpenMP ảnh hưởng sàng cơ sở thế nào?
  V1 vs V3-S     Segmentation ảnh hưởng thời gian/bộ nhớ thế nào?
  V3-S vs V3-P   Song song hóa V3 đem lại gì?
  V1 vs V3-P     Hiệu quả tổng thể so với baseline?

## 3. Quy mô và số lần chạy

Theo đề BTL: tối thiểu 3 kích thước N, một kích thước đủ lớn; mỗi cấu
hình ít nhất 5 lần; báo cáo median và min-max, IQR hoặc standard
deviation. Ghi N thực tế; không thay bằng số liệu minh họa.

### 3.1. Ma trận thí nghiệm dự kiến

N dùng 10^7, 10^8, 10^9. Mỗi thí nghiệm chỉ thay đổi các yếu tố ghi trong
bảng, các yếu tố còn lại giữ cấu hình mặc định: 8 threads, segment 32 KiB,
static, V3 segment chunk 1, V2 marking chunk 16384, count_only. V1 và V3-S
luôn chạy 1 thread.

| Mã | Mục đích | Variant | Yếu tố thay đổi | N |
|----|----------|---------|-----------------|---|
| E1 | So sánh các phiên bản | V1, V2, V3-S, V3-P | variant | 10^7, 10^8, 10^9 |
| E2 | Số thread | V2, V3-P | threads: 1, 2, 4, 8, 16 | 10^7, 10^8, 10^9 |
| E3 | Segment size | V3-S, V3-P | 4, 8, 16, 32, 64, 128, 256, 512, 1024 KiB | 10^8, 10^9 |
| E4 | Lập lịch V3-P | V3-P | static/dynamic; chunk 1, 4, 16, 64; threads 8, 16 | 10^9 |
| E5 | Lập lịch V2 | V2 | static/dynamic; chunk 64, 1024, 16384, 262144 | 10^8, 10^9 |
| E6 | Output mode | V1, V3-S, V3-P | count_only, collect_primes | 10^8 |

Cấu hình trùng nhau giữa các thí nghiệm chỉ đo một lần. Tổng cộng 99 cấu
hình, tương đương 495 lần đo (chưa tính warm-up). Không chạy toàn bộ tổ hợp
của mọi biến.

Cách chạy, sau khi V1-V3 đã có mã (script vẽ cần matplotlib):

``` text
cmake -S . -B build -G Ninja -DSIEVE_BUILD_BENCHMARK=ON
cmake --build build
python benchmarks/run_benchmarks.py
python benchmarks/analyze_results.py benchmarks/results/<file>.csv
python benchmarks/plot_results.py benchmarks/results/<file>.csv
```

`run_benchmarks.py` nhận `--experiments E1 E2`, `--max-n` và `--dry-run` để
chạy một phần hoặc xem trước. Mỗi lần chạy tạo một file CSV (số liệu từng lần
đo) và một file JSON (môi trường).

Marker representation chỉ được đưa vào ma trận nếu mã V3 có tùy chọn tương
ứng; `SieveConfig` hiện chưa có.

## 4. Biến độc lập

N, threads, segment_bytes, schedule, V2 marking chunk, V3 segment chunk,
output mode và variant. Thay đổi từng yếu tố có kiểm soát khi muốn xác
định tác động riêng.

## 5. Timing protocol

Đo riêng: - `init_ms`: chuẩn bị dữ liệu/base primes theo ranh giới thống
nhất. - `compute_ms`: tính toán lõi. - `io_ms`: I/O benchmark. -
`total_ms`: tổng phạm vi được định nghĩa.

Dùng `std::chrono::steady_clock`. Ghi rõ allocation thuộc Init hay
Compute. Không trộn phạm vi timing giữa phiên bản. Nếu có warm-up, ghi
số lần warm-up. Loại run lỗi correctness khỏi thống kê hiệu năng và lưu
lại trạng thái lỗi.

### 5.1. Ranh giới đo (đề xuất, cần nhóm xác nhận trước khi cài V1-V3)

- `init_ms`: sinh base primes và cấp phát dữ liệu dùng chung.
- `compute_ms`: đánh dấu và đếm/thu số nguyên tố, gồm cả cấp phát buffer
  riêng của từng thread trong vùng parallel.
- `total_ms`: driver đo quanh toàn bộ lời gọi hàm sàng.
- `io_ms`: ghi danh sách số nguyên tố ra file nhị phân; không nằm trong
  `total_ms`. Với count_only không có dữ liệu để ghi nên bằng 0.
- Warm-up: 1 lần cho mỗi cấu hình, không đưa vào thống kê.

## 6. Thống kê

Với các lần đo, báo cáo median, min, max và IQR hoặc standard deviation.
Giữ dữ liệu từng lần chạy; không chỉ lưu giá trị tổng hợp.

## 7. Speedup và efficiency

\[ Speedup(P)=T\_{baseline}/T_P \] \[ Efficiency(P)=Speedup(P)/P \] Dùng
V3-S làm baseline để đo tác động song song hóa V3-P; dùng V1 để đo tác
động tổng thể. So sánh cùng N, output mode, môi trường và timing scope.

`analyze_results.py` tính speedup từ median của `total_ms`, vì giá trị này do
driver đo giống nhau cho mọi phiên bản. So với V3-S thì còn phải cùng segment
size. Chỉ dùng các lần đo có `correctness=pass`.

## 8. Môi trường

Ghi CPU, physical/logical cores, RAM, OS, compiler/version, optimization
flags, CMake, OpenMP runtime/version nếu xác định được, commit hash và
biến môi trường ảnh hưởng threads.

### 8.1. Máy đo chính (ghi ngày 2026-12-07)

| Thành phần | Giá trị |
|------------|---------|
| CPU | AMD Ryzen 7 7735H, 8 nhân vật lý, 16 luồng logic |
| Cache | L1 tổng 512 KiB, L2 tổng 4 MiB, L3 16 MiB |
| RAM | 13,7 GiB khả dụng |
| Hệ điều hành | Windows 11 Home 10.0.22631 |
| Compiler | g++ 16.2.0 (MinGW-W64 UCRT, WinLibs), x86_64-w64-mingw32 |
| OpenMP | libgomp, `_OPENMP` = 202111 |
| Công cụ | CMake 4.4.4, Ninja 1.13.2, Python 3.14.7 |
| Build khi đo | Release (`-O3 -DNDEBUG`), `-Wall -Wextra -Wpedantic` |
| Biến môi trường | Không đặt `OMP_*` hoặc `GOMP_*` |
| Nguồn điện | Cắm sạc, ghi lại power plan tại thời điểm đo |

Commit hash được ghi trong từng dòng kết quả.

### 8.2. Khi đo trên nhiều máy

Các số liệu được so sánh với nhau (kể cả baseline của speedup) phải đo trên
cùng một máy. Nếu chia việc, mỗi máy nhận trọn một thí nghiệm E1-E6, ghi
môi trường riêng, không gộp số liệu giữa các máy.

## 9. CSV/JSON schema gợi ý

``` text
timestamp,commit,variant,N,threads,segment_bytes,schedule,
chunk_size,output_mode,run_id,init_ms,compute_ms,io_ms,total_ms,
count,correctness,compiler,compiler_flags
```

Có thể mở rộng schema nhưng cần thống nhất trước khi benchmark runner và
chart script tích hợp.

## 10. Cache Optimization

Khi đổi segment size, xem xét marker working set, base primes và cấu
trúc phụ trợ; phân biệt cache locality với tổng dung lượng bộ nhớ. Không
khẳng định cache miss giảm nếu không có hardware counter/bằng chứng.
Segment lớn hơn không mặc nhiên nhanh hơn; phân tích cả allocation,
scheduling overhead và cache behavior.

## 11. Threats to validity

Ghi tải nền, CPU turbo/tần số, giới hạn RAM, compiler/runtime, các lần
chạy bất thường và tiêu chí xử lý outlier. Không loại outlier tùy ý; giữ
dữ liệu gốc và ghi lý do nếu loại.
