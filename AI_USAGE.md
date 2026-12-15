# AI_USAGE.md

Tệp này ghi nhận việc sử dụng công cụ AI trong quá trình thực hiện Bài tập lớn môn Lập trình tính toán song song.

Nhóm cam kết khai báo trung thực các nội dung được AI hỗ trợ. Mọi mã nguồn, thuật toán, kết quả thực nghiệm và tài liệu do nhóm tiếp nhận đều phải được thành viên kiểm tra và chịu trách nhiệm.

## Lịch sử

### 1. Thiết kế cấu trúc repository và README.md

- **Thời gian:** 2026-11-30
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích:** Hỗ trợ xây dựng cấu trúc repository và soạn thảo tài liệu README.md ban đầu.
- **Prompt hoặc tóm tắt prompt:** Đề xuất cấu trúc thư mục, nội dung README và hướng dẫn tổ chức dự án Segmented Sieve sử dụng C++17 và OpenMP.
- **Kết quả:** Đề xuất cấu trúc thư mục dự án; soạn thảo README.md gồm giới thiệu, mục tiêu, công nghệ, các phiên bản thuật toán, PCAM, build, kiểm thử và thực nghiệm.
- **Phần đã sử dụng:** Bản khung README.md và đề xuất tổ chức thư mục, sau khi nhóm rà soát và điều chỉnh.
- **Chỉnh sửa của nhóm:** Nhóm kiểm tra lại tên thư mục, tên module, công nghệ và các hướng dẫn để phù hợp với cấu trúc repository thực tế.
- **Kiểm chứng:** Đối chiếu với yêu cầu B.1, B.2 và Chủ đề 3 trong đề bài; kiểm tra các nội dung hướng dẫn không khẳng định những chức năng chưa được triển khai.
- **Commit/issue liên quan:** [Bổ sung sau khi commit]

### 2. Cài đặt cấu hình OpenMP scheduling

- **Thời gian:** 2026-12-05
- **Người sử dụng:** Lê Thị Thu Hiền
- **Công cụ/mô hình:** Claude Code – Claude Sonnet 5.5
- **Mục đích:** Cài đặt hàm `configure_openmp_schedule` theo interface trong `include/sieve/scheduling.hpp`.
- **Prompt hoặc tóm tắt prompt:** Làm phần việc scheduling được phân công theo kế hoạch từng bước nhỏ: viết mã, build, chạy thử và giải thích.
- **Kết quả:** AI viết mã trong `src/common/scheduling.cpp`: kiểm tra `chunk_size >= 1`, đặt lịch static/dynamic bằng `omp_set_schedule`.
- **Phần đã sử dụng:** Toàn bộ mã của `src/common/scheduling.cpp`.
- **Chỉnh sửa của nhóm:** Không
- **Kiểm chứng:** AI build bằng g++ 16.2.0 (`-std=c++17 -O2 -fopenmp -Wall -Wextra -Wpedantic`), không có cảnh báo; chương trình thử tạm (không đưa vào repo) đạt: `omp_get_schedule` đúng policy và chunk, vòng lặp `schedule(runtime)` với static chunk 3 và 4 thread chia đúng, chunk 0 và -1 bị từ chối. Chưa thử phân phối của dynamic và chưa tích hợp với V2/V3-P.
- **Commit/issue liên quan:** 2b81335

### 3. Ma trận thí nghiệm và môi trường đo

- **Thời gian:** 2026-12-07
- **Người sử dụng:** Lê Thị Thu Hiền
- **Công cụ/mô hình:** Claude Code – Claude Sonnet 5.5
- **Mục đích:** Bổ sung `docs/experiments.md` trước khi viết benchmark.
- **Prompt hoặc tóm tắt prompt:** Làm bước tiếp theo trong kế hoạch: ghi môi trường đo và ma trận thí nghiệm.
- **Kết quả:** AI soạn ma trận E1-E6 (mục 3.1), đề xuất ranh giới đo (5.1), bảng môi trường (8.1) và quy tắc đo trên nhiều máy (8.2).
- **Phần đã sử dụng:** Các mục 3.1, 5.1, 8.1, 8.2.
- **Chỉnh sửa của nhóm:** Không
- **Kiểm chứng:** AI lấy thông số máy và phiên bản công cụ bằng lệnh trên máy đo. Ma trận và ranh giới đo là đề xuất, chưa chạy thử và chưa được nhóm xác nhận.
- **Commit/issue liên quan:** b2e2884

### 4. Đọc tham số dòng lệnh cho chương trình benchmark

- **Thời gian:** 2026-12-16
- **Người sử dụng:** Lê Thị Thu Hiền
- **Công cụ/mô hình:** Claude Code – Claude Opus 5.5
- **Mục đích:** Viết bước đầu tiên của `benchmarks/benchmark.cpp`.
- **Prompt hoặc tóm tắt prompt:** Làm tiếp phần benchmark theo từng bước nhỏ, bắt đầu từ đọc tham số.
- **Kết quả:** AI viết mã đọc và kiểm tra variant, N, threads, segment, schedule, chunk, output mode; in lại cấu hình. Chưa gọi hàm sàng và chưa đo thời gian.
- **Phần đã sử dụng:** Toàn bộ mã của `benchmarks/benchmark.cpp`.
- **Chỉnh sửa của nhóm:** [Hiền bổ sung sau khi rà soát; ghi "Không" nếu không sửa]
- **Kiểm chứng:** AI build bằng MSVC (`/std:c++17 /W4 /permissive-`), không có cảnh báo từ trình biên dịch; chạy thử 3 cấu hình hợp lệ và 11 trường hợp sai tham số, kết quả đúng như mong đợi. Chưa build bằng g++ và chưa thêm vào CMake.
- **Commit/issue liên quan:** 0bcea77

### 5. Hoàn thiện công cụ benchmark

- **Thời gian:** 2026-12-16
- **Người sử dụng:** Lê Thị Thu Hiền
- **Công cụ/mô hình:** Claude Code – Claude Opus 5.5
- **Mục đích:** Viết phần đo thời gian, chạy ma trận thí nghiệm, thống kê và vẽ biểu đồ.
- **Prompt hoặc tóm tắt prompt:** Làm hoàn thiện phần benchmark còn lại.
- **Kết quả:** AI viết phần đo và xuất CSV trong `benchmarks/benchmark.cpp`, target `benchmark` trong `CMakeLists.txt`, `run_benchmarks.py`, `analyze_results.py`, `plot_results.py` và bổ sung `docs/experiments.md` (mục 3.1, 5.1, 7).
- **Phần đã sử dụng:** Toàn bộ các phần trên.
- **Chỉnh sửa của nhóm:** [Hiền bổ sung sau khi rà soát; ghi "Không" nếu không sửa]
- **Kiểm chứng:** AI build bằng g++ 16.2.0 và chạy thử toàn bộ quy trình trên máy Intel i7-3770K với mã sàng tạm do AI viết (không đưa vào repo). Số liệu thử đã loại bỏ, không phải kết quả thực nghiệm. Chưa chạy với V1-V3 của nhóm vì chưa có mã.
- **Commit/issue liên quan:** [Bổ sung sau khi commit]

## Tuyên bố

Nhóm chịu trách nhiệm về tính đúng đắn, bản quyền, số liệu thực nghiệm và mọi nội dung đã nộp.

Mọi nội dung do AI đề xuất đều phải được nhóm xem xét, chỉnh sửa khi cần thiết và kiểm chứng trước khi sử dụng trong sản phẩm cuối cùng.

Nhóm không sử dụng AI để tạo số liệu thực nghiệm, log chạy thử, biểu đồ hoặc trích dẫn giả.

## Mục đích sử dụng:
Kiểm tra cấu hình build nền.

## Tóm tắt Prompt: 
Đánh giá log CMake, GCC, Ninja và OpenMP.

## Kết quả tiếp nhận & Lưu ý kiểm chứng: 
CMake configure/generate thành công, OpenMP được phát hiện. Build chưa biên dịch thuật toán vì chưa có executable target.