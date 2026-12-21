# CONTRIBUTIONS.md

Tệp này mô tả phạm vi công việc, trách nhiệm và đóng góp của từng thành viên trong dự án Parallel Segmented Sieve.

## 1. Thành viên và phân công công việc

### Thành viên 1 – Minh Hằng

**Phụ trách: Segmented Sieve và Cache Optimization**

| File/Module | Phạm vi phụ trách |
|---|---|
| `src/common/base_primes.cpp` | Xây dựng danh sách số nguyên tố cơ sở |
| `src/segmented/segmented_sieve.cpp` | Cài đặt V3-S và V3-P |
| `src/segmented/cache_opt.cpp` | Các phương án khảo sát cache và locality |
| `include/sieve/segmented.hpp` | Interface cho thuật toán phân đoạn |
| `docs/architecture.md` | Kiến trúc và phân tích PCAM |
| `docs/algorithm.md` | Mô tả thuật toán |

**Trách nhiệm chính:**
- Cài đặt Segmented Sieve tuần tự và song song.
- Đảm bảo hai phiên bản sử dụng chung lõi đánh dấu segment.
- Phân tích kích thước segment, working set và cache locality.
- Giải thích ảnh hưởng của phân đoạn đến hiệu năng.
- Phối hợp cung cấp cấu hình kỹ thuật cho thành viên phụ trách benchmark.

### Thành viên 2 – Đanh

**Phụ trách: Sequential Baseline, OpenMP và Correctness Testing**

| File/Module | Phạm vi phụ trách |
|---|---|
| `src/sequential/sequential_sieve.cpp` | Cài đặt V1 |
| `src/openmp/openmp_sieve.cpp` | Cài đặt V2 |
| `include/sieve/sequential.hpp` | Interface V1 |
| `include/sieve/openmp.hpp` | Interface V2 |
| `tests/test_v1_v2.cpp` | Kiểm thử V1/V2 với reference sieve |
| `tests/test_base_primes.cpp` | Kiểm thử Base Primes và giới hạn |
| `tests/test_segmented.cpp`, `tests/test_cache_opt.cpp` | Kiểm thử V3/Cache và schedule |
| `docs/testing.md` | Tài liệu kiểm thử |

**Trách nhiệm chính:**
- Xây dựng V1 làm baseline tuần tự.
- Cài đặt V2 bằng OpenMP.
- Kiểm tra tính đúng đắn của cả bốn phiên bản V1, V2, V3-S và V3-P.
- Kiểm tra race condition, lỗi truy cập bộ nhớ và các trường hợp biên.
- So sánh kết quả tuần tự và song song.

### Thành viên 3 – Hiền

**Phụ trách: Scheduling, Benchmark và Performance Analysis**

| File/Module | Phạm vi phụ trách |
|---|---|
| `include/sieve/scheduling.hpp`, `src/common/scheduling.cpp` | Interface và cấu hình OpenMP runtime scheduling |
| `src/openmp/openmp_sieve.cpp` | Cross-review cấu hình V2 scheduling và OpenMP worksharing |\n| `benchmarks/benchmark.cpp` | Benchmark driver và schema CSV |
| `benchmarks/run_benchmarks.py` | Chạy một cấu hình benchmark và ghi metadata JSON |
| `benchmarks/analyze_benchmark.py` | Kiểm tra schema, thống kê và Speedup/Efficiency |
| `benchmarks/plot_results.py` | Entry point tương thích, delegate sang analyzer |
| `benchmarks/results/` | Lưu CSV/JSON kết quả thực tế |
| `docs/experiments.md` | Phương pháp và kết quả thực nghiệm |

**Trách nhiệm chính:**
- Xây dựng framework benchmark dùng chung cho cả nhóm.
- Khảo sát Static và Dynamic scheduling.
- Tổ chức chạy thử theo kích thước dữ liệu, số thread và kích thước segment.
- Tổng hợp Median, Min-Max, IQR hoặc Standard Deviation.
- Tính Speedup và Efficiency theo baseline phù hợp.
- Phân tích và trực quan hóa kết quả thực nghiệm.

## 2. Phạm vi phối hợp và kiểm soát chéo

Các thành viên có trách nhiệm review lẫn nhau nhưng không thay đổi quyền sở hữu module đã phân công.

| Nội dung phối hợp | Thành viên liên quan |
|---|---|
| Thống nhất `SieveConfig` và `SieveResult` | Cả ba |
| Thống nhất interface V1, V2, V3-S, V3-P | Đanh và MH |
| Thống nhất cách cấu hình scheduling | Đanh, MH và Hiền |
| Thống nhất cấu hình benchmark | MH, Đanh và Hiền |
| Kiểm tra kết quả giữa các phiên bản | Đanh và MH |
| Tổng hợp và diễn giải hiệu năng | Hiền, có review của MH và Đanh |

**Nguyên tắc phối hợp:**
- Không tự ý đổi tên hàm, kiểu dữ liệu hoặc cấu trúc `SieveConfig`, `SieveResult` mà không thông báo cho cả nhóm.
- Thành viên phụ trách module chịu trách nhiệm chính về việc sửa lỗi trong module đó.
- Người review kiểm tra interface, tính đúng đắn và khả năng tích hợp; review không đồng nghĩa với đồng sở hữu mã nguồn.
- Mọi thay đổi interface phải được thống nhất trước khi merge.

## 3. Quy tắc Git và ghi nhận đóng góp

- Mỗi thành viên sử dụng tài khoản GitHub cá nhân.
- Mỗi thành viên làm việc trên branch riêng khi bắt đầu triển khai module.
- Commit phải phản ánh thay đổi có ý nghĩa, sử dụng thông điệp rõ ràng.
- Không dồn toàn bộ mã nguồn vào một hoặc hai commit cuối kỳ.
- Các thay đổi cần được kiểm tra trước khi merge vào `main`.
- Không commit file build, executable hoặc file tạm không thuộc sản phẩm.

Gợi ý quy ước commit:

```text
feat: implement sequential sieve
feat: implement segmented sieve
feat: add OpenMP scheduling
test: add edge case tests
perf: add benchmark configurations
docs: update algorithm documentation
fix: correct segment boundary handling
```

## 4. Cách xác định đóng góp thực tế

Đóng góp thực tế của từng thành viên được xác định dựa trên:

- Lịch sử commit GitHub gắn với tài khoản cá nhân.
- Nội dung và phạm vi thay đổi trong từng commit.
- Pull Request và kết quả review.
- Các tài liệu, kiểm thử và kết quả thực nghiệm do thành viên thực hiện.

Khi tổng kết dự án, nhóm đối chiếu lịch sử Git với phạm vi công việc đã phân công để đánh giá mức độ hoàn thành.

## 5. Cam kết

Các thành viên cam kết:
- Thực hiện đúng phạm vi công việc đã phân công.
- Chủ động trao đổi khi có thay đổi ảnh hưởng đến interface chung.
- Review và kiểm chứng mã nguồn trước khi tích hợp.
- Ghi nhận trung thực đóng góp và lịch sử phát triển trên Git.
- Chịu trách nhiệm về phần công việc do mình thực hiện.

## 6. Đối chiếu repository hiện tại

Các đường dẫn trong bảng phân công phải được hiểu theo module đang tồn tại trên `main`. Các skeleton TODO không được xem là sản phẩm đã hoàn thành. Hiện các test thực tế được đăng ký trong CMake là `test_v1_v2`, `test_base_primes`, `test_segmented`, `test_cache_opt`; benchmark là `benchmark.cpp`, `run_benchmarks.py`, `analyze_benchmark.py`. `plot_results.py` chỉ chuyển tiếp sang analyzer, không có implementation vẽ riêng.

Bảng phân công mô tả ownership dự kiến. Đóng góp đã thực hiện phải xác nhận bằng author/committer của Git commits, PR và nội dung diff; tài liệu này không tự suy ra tỷ lệ phần trăm đóng góp.
