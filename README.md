# Parallel Segmented Sieve

Dự án Bài tập lớn môn **Lập trình tính toán song song**.

## 1. Giới thiệu

Dự án triển khai và đánh giá các phương pháp tìm số nguyên tố không vượt quá \(N\), tập trung vào **Segmented Sieve (Sàng nguyên tố phân đoạn)** và khả năng tăng tốc bằng OpenMP.

Theo yêu cầu Chủ đề 3, nhóm thực hiện:

- Cài đặt thuật toán sàng nguyên tố cơ sở.
- Cài đặt thuật toán sàng nguyên tố phân đoạn.
- So sánh phiên bản cơ sở và phiên bản phân đoạn.
- Khảo sát ảnh hưởng của kích thước segment.
- Khảo sát chiến lược phân hoạch và phân phối công việc.
- Phân tích ảnh hưởng của cache đến hiệu năng.

## 2. Mục tiêu

1. Xây dựng phiên bản tuần tự làm baseline.
2. Xây dựng các phiên bản song song sử dụng OpenMP.
3. Đảm bảo kết quả giữa các phiên bản nhất quán.
4. Đánh giá hiệu năng theo kích thước dữ liệu và số lượng thread.
5. Phân tích Speedup, Efficiency, khả năng mở rộng và các yếu tố ảnh hưởng đến hiệu năng bộ nhớ.

## 3. Công nghệ sử dụng

| Thành phần | Công nghệ |
|---|---|
| Ngôn ngữ | C++17 |
| Parallel programming | OpenMP |
| Build system | CMake |
| Build generator | Ninja |
| Compiler | GCC (MSYS2 UCRT64) |
| Benchmark và phân tích | Python |
| Quản lý mã nguồn | Git và GitHub |

Thông tin phiên bản compiler, thư viện, hệ điều hành, CPU, số lõi và RAM sẽ được ghi nhận trong báo cáo thực nghiệm.

## 4. Các phiên bản thuật toán

| Mã | Phiên bản | Mục đích |
|---|---|---|
| V1 | Sequential Sieve | Baseline tuần tự |
| V2 | OpenMP Sieve | Đánh giá song song hóa thuật toán cơ sở |
| V3-S | Serial Segmented Sieve | Đánh giá tác động của phân đoạn |
| V3-P | OpenMP Segmented Sieve | Đánh giá song song hóa thuật toán phân đoạn |

Các phép so sánh chính:

- V1 và V2: ảnh hưởng của OpenMP trên thuật toán cơ sở.
- V1 và V3-S: ảnh hưởng của kỹ thuật phân đoạn.
- V3-S và V3-P: ảnh hưởng của OpenMP trên thuật toán phân đoạn.
- V1 và V3-P: so sánh tổng thể.

## 5. Cấu trúc dự án

```text
parallel-segmented-sieve/
├── include/
│   └── sieve/              # Header và interface dùng chung
├── src/
│   ├── common/             # Thành phần dùng chung
│   ├── sequential/         # Thuật toán tuần tự
│   ├── openmp/             # Thuật toán OpenMP
│   └── segmented/          # Thuật toán phân đoạn
├── apps/                   # Chương trình thực thi
├── tests/                  # Bộ kiểm thử
├── benchmarks/
│   ├── results/            # Kết quả thực nghiệm CSV/JSON
│   ├── run_benchmark.py
│   ├── analyze_results.py
│   └── generate_charts.py
├── docs/                   # Tài liệu thiết kế và thực nghiệm
├── CMakeLists.txt
├── README.md
├── AI_USAGE.md
├── CONTRIBUTIONS.md
└── .gitignore
```

## 6. Thiết kế song song theo PCAM

Nhóm áp dụng quy trình PCAM:

- **Partitioning:** Phân hoạch miền dữ liệu hoặc các segment thành những phần công việc có thể xử lý độc lập.
- **Communication:** Xác định dữ liệu cần chia sẻ, dữ liệu dùng chung và các điểm đồng bộ giữa các thread.
- **Agglomeration:** Gom các đơn vị công việc để giảm overhead lập lịch và đồng bộ.
- **Mapping:** Ánh xạ công việc lên các thread xử lý bằng OpenMP.

Phân tích chi tiết được trình bày trong `docs/architecture.md` và `docs/algorithm.md`.

## 7. Build và chạy chương trình

### 7.1. Yêu cầu môi trường

- CMake.
- Ninja.
- GCC có hỗ trợ OpenMP.
- Python 3 đối với các script benchmark và phân tích kết quả.

### 7.2. Build

Tại thư mục gốc dự án, chạy:

```powershell
cmake -S . -B build -G Ninja
cmake --build build
```

### 7.3. Chạy chương trình

Cú pháp chạy cụ thể sẽ được cập nhật sau khi nhóm thống nhất giao diện chương trình trong `apps/main.cpp`.

Không sử dụng lệnh chạy giả định khi executable và các tham số thực tế chưa được triển khai.

## 8. Kiểm thử tính đúng đắn

Nhóm thực hiện kiểm thử theo các hướng:

- So sánh kết quả giữa phiên bản tuần tự và song song.
- Kiểm tra các trường hợp biên như \(N=0,1,2,3\).
- Kiểm tra số nguyên tố, hợp số và bình phương số nguyên tố.
- Kiểm tra khi số lượng thread lớn hơn số đơn vị công việc.
- Kiểm tra các cấu hình segment khác nhau.

Kết quả kiểm thử và phương pháp kiểm chứng được ghi trong `docs/testing.md`.

## 9. Thiết kế thực nghiệm và đánh giá hiệu năng

Các phép đo được tổ chức theo những nguyên tắc:

- Tối thiểu 3 kích thước dữ liệu, trong đó có một kích thước đủ lớn.
- Mỗi cấu hình chạy ít nhất 5 lần.
- Báo cáo Median và độ phân tán bằng Min-Max, IQR hoặc Standard Deviation.
- Tách thời gian Init, Compute và I/O; đồng thời ghi nhận Total.
- Khảo sát ảnh hưởng của số thread, kích thước segment và chính sách scheduling.
- Tính Speedup và Efficiency với baseline phù hợp.
- Lưu kết quả thực nghiệm thực tế dưới dạng CSV/JSON.

Không sử dụng số liệu giả lập để thay thế kết quả chạy thực tế.

Chi tiết được cập nhật trong `docs/experiments.md`.

## 10. Tài liệu dự án

| Tệp | Nội dung |
|---|---|
| `docs/architecture.md` | Thiết kế kiến trúc và PCAM |
| `docs/algorithm.md` | Mô tả thuật toán |
| `docs/testing.md` | Thiết kế và kết quả kiểm thử |
| `docs/experiments.md` | Phương pháp thực nghiệm |
| `AI_USAGE.md` | Nhật ký sử dụng AI |
| `CONTRIBUTIONS.md` | Đóng góp của từng thành viên |

## 11. Thành viên nhóm

Thông tin thành viên và phạm vi công việc được cập nhật trong `CONTRIBUTIONS.md`.

Mỗi thành viên sử dụng tài khoản Git riêng để commit các thay đổi do mình thực hiện.

## 12. Tái lập kết quả

Để tái lập kết quả thực nghiệm, cần:

1. Clone repository.
2. Cài đặt các công cụ và thư viện cần thiết.
3. Build chương trình theo hướng dẫn.
4. Chạy bộ kiểm thử.
5. Chạy script benchmark với cấu hình được ghi nhận.
6. Phân tích dữ liệu CSV/JSON và tạo biểu đồ.

Các lệnh thực tế, cấu hình chạy và môi trường thực nghiệm sẽ được bổ sung sau khi framework benchmark hoàn thiện.

---

**Lưu ý:** Dự án đang trong giai đoạn xây dựng cấu trúc và thống nhất interface. Những hướng dẫn chạy chương trình chưa được triển khai sẽ được cập nhật khi các module hoàn thành.