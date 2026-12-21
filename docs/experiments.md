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

## 4. Biến độc lập

N, threads, segment_bytes, schedule, V2 marking chunk, V3 segment chunk,
output mode và variant. Thay đổi từng yếu tố có kiểm soát khi muốn xác
định tác động riêng.

## 5. Timing protocol

Tất cả timestamp dùng `std::chrono::steady_clock`.

- **Init (`init_ms`)**: cấp phát/khởi tạo buffer và dữ liệu cần thiết; sinh Base Primes. V3-S và V3-P phải sinh Base Primes trong cùng phase.
- **Compute (`compute_ms`)**: đánh dấu hợp số và hoàn tất đếm hoặc thu thập prime. Không bao gồm Validation, build hoặc console output.
- **I/O (`io_ms`)**: đọc input và ghi output nếu thuật toán có thực hiện. Không tính log console dùng để chẩn đoán vào Compute; benchmark hiện tại không thực hiện I/O dữ liệu bên trong thuật toán nên `io_ms=0`.
- **Validation**: đối chiếu kết quả với ground truth sau khi dừng các timer benchmark; không cộng vào Compute.
- **Total (`total_ms`)**: đo độc lập từ ngay trước khi gọi thuật toán đến khi thuật toán trả kết quả trong phạm vi benchmark. Không suy ra Total bằng phép cộng Init + Compute + I/O; phần chênh lệch có thể là overhead hoặc thao tác ngoài các phase.

Benchmark chính dùng `CountOnly`. Khi thử `CollectPrimes`, tất cả phiên bản trong một phép so sánh phải cùng thu thập danh sách prime. Build không thuộc bất kỳ runtime nào. Nếu có warm-up, áp dụng cùng chính sách cho các phiên bản được so sánh.

Speedup phải so sánh cùng loại thời gian: Compute/Compute hoặc Total/Total; không chia Compute của phiên bản này cho Total của phiên bản khác. Báo cáo nên có cả Compute Speedup và End-to-end (Total) Speedup.

Ghi số thread OpenMP thực tế (không chỉ số thread yêu cầu), compiler/version, build type và flags, CPU, RAM, OS, OpenMP runtime/version, commit hash, biến môi trường ảnh hưởng đến thread và số lượt warm-up. Không in console trong vùng Compute hoặc vùng đo Total của từng lần chạy.

## 6. Thống kê

Với các lần đo, báo cáo median, min, max và IQR hoặc standard deviation.
Giữ dữ liệu từng lần chạy; không chỉ lưu giá trị tổng hợp.

## 7. Speedup và efficiency

\[ Speedup(P)=T\_{baseline}/T_P \] \[ Efficiency(P)=Speedup(P)/P \] Dùng
V3-S làm baseline để đo tác động song song hóa V3-P; dùng V1 để đo tác
động tổng thể. So sánh cùng N, output mode, môi trường và timing scope.

## 8. Môi trường

Ghi CPU, physical/logical cores, RAM, OS, compiler/version, optimization
flags, CMake, OpenMP runtime/version nếu xác định được, commit hash và
biến môi trường ảnh hưởng threads.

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
