# CONTRIBUTIONS.md

## 1. Nguyễn Thị Minh Hằng – Core Developer, Integration và Technical Lead

| Phạm vi                | File/module                                             | Công việc                                                                |
| ---------------------- | ------------------------------------------------------- | ------------------------------------------------------------------------ |
| Core algorithm         | `base_primes.cpp`, `segmented_sieve.cpp`                | Thiết kế và triển khai Base Primes, V3-S, V3-P                           |
| Cache optimization     | `cache_opt.cpp`                                         | Triển khai Cache-S, Cache-P, buffer reuse và khảo sát cache locality     |
| Interface và kiến trúc | `common.hpp`, `segmented.hpp`, `scheduling.hpp`         | Thiết kế, chuẩn hóa và đồng bộ interface giữa các module                 |
| Build và CI            | `CMakeLists.txt`, `.github/workflows/ci.yml`            | Tích hợp build, CTest và CI; rà soát lỗi cấu hình                        |
| Benchmark core         | `benchmark.cpp`                                         | Hoàn thiện benchmark driver, comparison matrix và timing boundaries      |
| V2-Domain benchmark    | `openmp_sieve_domain.cpp`, `test_v2_domain.cpp`         | Triển khai/kiểm thử V2-Domain và bổ sung cặp benchmark so sánh           |
| Benchmark analysis     | `analyze_benchmark.py`                                  | Hoàn thiện metric, Speedup, Efficiency, paired ratio và thống kê         |
| Benchmark validation   | `run_benchmarks.py`, `tests/`                           | Hoàn thiện sweep, smoke test, kiểm tra schema và tính hợp lệ của dữ liệu |
| Data integration       | `benchmarks/results/`                                  | Rà soát dữ liệu gốc, metadata và log; analysis được tái tạo bằng script                  |
| Documentation          | `README.md`, `docs/`, `AI_USAGE.md`, `CONTRIBUTIONS.md` | Tổng hợp, hoàn thiện và đồng bộ tài liệu kỹ thuật                        |

**Trách nhiệm kỹ thuật và điều phối:**

1. Thiết kế, triển khai và tối ưu các phiên bản Segmented Sieve và Cache-oriented.
2. Chủ trì tích hợp các module của nhóm vào repository thống nhất.
3. Rà soát và xử lý các vấn đề về interface, build, memory management, timing và benchmark.
4. Kiểm tra comparison matrix, cách tính Speedup, Efficiency, paired ratio và tính hợp lệ của kết quả thống kê.
5. Chủ trì hoàn thiện hệ thống kiểm thử tích hợp, CI và khả năng tái lập CTest.
6. Review các thay đổi trước khi merge, xử lý xung đột và duy trì chất lượng nhánh chính.
7. Tổng hợp dữ liệu thực nghiệm, biểu đồ và tài liệu kỹ thuật.
8. Điều phối tiến độ, phân chia công việc phát sinh và hỗ trợ xử lý các vấn đề kỹ thuật ngoài phạm vi phân công ban đầu.

## 2. Thành viên Đanh – Sequential/OpenMP và Correctness

| File/module                    | Công việc                               |
| ------------------------------ | --------------------------------------- |
| `sequential_sieve.cpp`         | Triển khai V1 – Sequential baseline     |
| `openmp_sieve.cpp`             | Triển khai V2 – OpenMP                  |
| `sequential.hpp`, `openmp.hpp` | Xây dựng và duy trì interface V1/V2     |
| `test_v1_v2.cpp`               | Kiểm thử đối chiếu kết quả V1/V2        |
| `docs/testing.md`              | Soạn thảo và cập nhật tài liệu kiểm thử |

**Trách nhiệm:**

1. Triển khai thuật toán tuần tự V1 làm baseline.
2. Triển khai phiên bản V2 sử dụng OpenMP.
3. Kiểm tra tính đúng đắn và đối chiếu kết quả giữa các phiên bản được giao.
4. Phối hợp kiểm chứng kết quả với các phiên bản Segmented Sieve.
5. Sửa lỗi trong phạm vi module được phân công và phối hợp cross-review khi tích hợp.

| Bài toán A1 (Code Owner) | `a1_dot_product/` (`dot_product.h`, `dot_product_seq.cpp`, `dot_product_omp.cpp`, `main.cpp`, `tests/`, `benchmarks/`, `README.md`) | Thiết kế và triển khai trọn bộ bài toán chung A1 (tích vô hướng 2 vector tuần tự & OpenMP `reduction` + `schedule(runtime)`), bộ kiểm thử 5 CTest (biên, sai số Kahan `long double`, stress test, smoke), runner benchmark có `executable_sha256`, script thống kê/vẽ biểu đồ Effective Memory Bandwidth (GB/s) và gói bàn giao kỹ thuật cho báo cáo A1 |

## 3. Thành viên Hiền – Scheduling và Benchmark Execution

| File/module                        | Công việc                                                |
| ---------------------------------- | -------------------------------------------------------- |
| `scheduling.hpp`, `scheduling.cpp` | Triển khai và khảo sát scheduling policy, OpenMP runtime |
| `run_benchmarks.py`                | Phối hợp tổ chức và thực thi các cấu hình benchmark      |
| `benchmarks/results/`              | Thu thập, lưu trữ và bàn giao dữ liệu thực nghiệm        |
| `docs/experiments.md`              | Phối hợp tổng hợp phương pháp và kết quả thực nghiệm     |

**Trách nhiệm:**

1. Triển khai và khảo sát các chính sách Static/Dynamic scheduling.
2. Thực hiện các cấu hình benchmark được phân công theo thread count và chunk size.
3. Thu thập, kiểm tra sơ bộ và bàn giao dữ liệu thực nghiệm.
4. Phối hợp đánh giá ảnh hưởng của scheduling, chunk size và phân hoạch công việc đến hiệu năng.
5. Phối hợp hoàn thiện nội dung phương pháp thực nghiệm và kết quả trong tài liệu.

## 4. Nguyên tắc ghi nhận đóng góp

- Phân công ban đầu và khối lượng công việc thực tế được ghi nhận riêng biệt.
- Các công việc phát sinh ngoài phạm vi ban đầu được ghi nhận theo module và sản phẩm thực tế.
- Công việc tích hợp, sửa lỗi, kiểm thử và review được tính đến khi đánh giá đóng góp.
- Không mặc định tỷ lệ đóng góp bằng nhau giữa các thành viên.
- Việc xác nhận đóng góp cuối cùng căn cứ vào mã nguồn, nội dung thay đổi, lịch sử Git và kết quả công việc thực tế.

**Ghi chú:** Bảng trên phản ánh phạm vi công việc và trách nhiệm trong quá trình thực hiện dự án; không sử dụng riêng số lượng file hoặc commit để kết luận tỷ lệ đóng góp.
