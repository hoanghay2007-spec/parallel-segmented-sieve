# AI_USAGE.md

Tệp này ghi nhận việc sử dụng công cụ AI trong quá trình thực hiện Bài tập lớn môn **Lập trình tính toán song song**.

Nhóm cam kết khai báo trung thực các nội dung được AI hỗ trợ. Mọi mã nguồn, thuật toán, kết quả thực nghiệm và tài liệu do AI đề xuất đều phải được thành viên kiểm tra, điều chỉnh và chịu trách nhiệm trước khi sử dụng.

## Lịch sử sử dụng AI

### 1. Thiết kế cấu trúc repository và README.md

- **Thời gian:** 2026-11-30
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích sử dụng:** Hỗ trợ xây dựng cấu trúc repository và tài liệu hướng dẫn ban đầu cho dự án Segmented Sieve.
- **Tóm tắt Prompt:** Đề xuất cấu trúc thư mục, tổ chức module và nội dung README cho dự án C++17 sử dụng OpenMP.
- **Kết quả tiếp nhận:** Nhận đề xuất cấu trúc thư mục và bản khung README.md gồm giới thiệu dự án, mục tiêu, công nghệ, các phiên bản thuật toán, PCAM, hướng dẫn build, kiểm thử và thực nghiệm.
- **Phần đã sử dụng:** Bản khung README.md và đề xuất tổ chức repository sau khi nhóm rà soát.
- **Chỉnh sửa của nhóm:** Điều chỉnh tên thư mục, tên module, nội dung mô tả và hướng dẫn để khớp với cấu trúc repository thực tế.
- **Kiểm chứng:** Đối chiếu với yêu cầu B.1, B.2 và Chủ đề 3 trong đề bài.
- **Commit/issue liên quan:** Bổ sung sau khi commit.

### 2. Thiết kế, triển khai và kiểm thử Base Primes

- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích sử dụng:** Hỗ trợ thiết kế và triển khai module sinh các số nguyên tố cơ sở đến \(\lfloor\sqrt{N}\rfloor\), phục vụ thuật toán Segmented Sieve.
- **Tóm tắt Prompt:** Thiết kế Odd-only Sieve, sử dụng `uint8_t` làm marker, thống nhất kiểu dữ liệu với `common.hpp` và xây dựng test cho các trường hợp biên.
- **Kết quả tiếp nhận:** Nhận hướng triển khai và hỗ trợ hoàn thiện `src/common/base_primes.cpp`, cùng bộ kiểm thử `test_base_primes`.
- **Phần đã sử dụng:** Ý tưởng Odd-only Sieve, cách ánh xạ chỉ số sang số lẻ, cách đánh dấu hợp số bắt đầu từ \(p^2\) và cấu trúc kiểm thử.
- **Chỉnh sửa của nhóm:** Rà soát và điều chỉnh code theo interface chung của dự án; bổ sung kiểm tra các giá trị nhỏ, tính đầy đủ, thứ tự tăng dần và giới hạn kiểu dữ liệu.
- **Kiểm chứng:** Người thực hiện xác nhận target `test_base_primes` build thành công và các test hiện tại PASS. Cần tiếp tục duy trì kiểm thử khi tích hợp với các module khác.
- **Lưu ý:** Chưa thực hiện benchmark riêng cho module Base Primes.

### 3. Thiết kế, triển khai và kiểm thử V3-S/V3-P

- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích sử dụng:** Hỗ trợ triển khai hai phiên bản Segmented Sieve tuần tự và song song bằng OpenMP.
- **Tóm tắt Prompt:** Xây dựng thuật toán Odd-only Segmented Sieve; sử dụng Base Primes dùng chung; hỗ trợ OpenMP Static/Dynamic Scheduling và hai chế độ `CountOnly`, `CollectPrimes`.
- **Kết quả tiếp nhận:** Nhận hỗ trợ thiết kế và triển khai `src/segmented/segmented_sieve.cpp`, cùng interface trong `include/sieve/segmented.hpp`.
- **Phần đã sử dụng:** Cách phân đoạn miền số, đánh dấu hợp số trong từng segment, tái sử dụng danh sách Base Primes, phân phối segment bằng OpenMP và tổ chức kết quả theo từng segment.
- **Chỉnh sửa của nhóm:** Điều chỉnh implementation theo `SieveConfig`, `SieveResult` và các interface chung. Xử lý lỗi thiếu số nguyên tố 2 trong chế độ `CollectPrimes` tại trường hợp \(N=2\).
- **Kiểm chứng:** Xây dựng và chạy `test_segmented`, đối chiếu V3-S và V3-P với Reference Sieve; kiểm tra Static/Dynamic Scheduling, hai output modes và các trường hợp biên. Người thực hiện xác nhận toàn bộ test hiện tại PASS.
- **Lưu ý:** Các kết quả trên xác nhận tính đúng đắn theo bộ test hiện có, chưa chứng minh hiệu năng song song tốt hơn tuần tự. Chưa thực hiện benchmark.

### 4. Thiết kế, triển khai và kiểm thử Cache-oriented Segmented Sieve

- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích sử dụng:** Hỗ trợ xây dựng phiên bản Cache-oriented cho Segmented Sieve tuần tự và song song.
- **Tóm tắt Prompt:** Thiết kế `cache_opt.cpp` theo hướng tái sử dụng marker buffer, giảm cấp phát bộ nhớ lặp lại; hỗ trợ OpenMP Static/Dynamic Scheduling và hai output modes.
- **Kết quả tiếp nhận:** Nhận hỗ trợ triển khai `src/segmented/cache_opt.cpp` và interface `include/sieve/cache_opt.hpp`.
- **Phần đã sử dụng:** Cơ chế tái sử dụng marker buffer, cấp phát buffer riêng cho từng thread, xử lý segment và tổng hợp kết quả theo thứ tự.
- **Chỉnh sửa của nhóm:** Rà soát việc quản lý bộ nhớ, xử lý segment cuối, kiểm tra số lượng thread và loại bỏ tham số không sử dụng để tránh cảnh báo compiler.
- **Kiểm chứng:** Xây dựng và chạy `test_cache_opt`; kiểm tra Cache-S, Cache-P, Static/Dynamic Scheduling, hai output modes và các trường hợp biên. Người thực hiện xác nhận toàn bộ test hiện tại PASS.
- **Lưu ý:** Tái sử dụng buffer là một hướng tối ưu nhằm giảm overhead cấp phát và cải thiện locality, nhưng chưa có dữ liệu đo để kết luận cache miss giảm hoặc tốc độ được cải thiện. Chưa thực hiện benchmark.

### 5. Cấu hình build và tích hợp CTest

- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích sử dụng:** Hỗ trợ rà soát cấu hình CMake và tổ chức kiểm thử tập trung cho các module đã triển khai.
- **Tóm tắt Prompt:** Kiểm tra cấu hình C++17, GCC, Ninja, OpenMP; hướng dẫn đăng ký các test executable và tích hợp CTest.
- **Kết quả tiếp nhận:** Hướng dẫn bổ sung các test targets `test_base_primes`, `test_segmented`, `test_cache_opt` và đăng ký kiểm thử bằng CTest trong `CMakeLists.txt`.
- **Phần đã sử dụng:** Cấu hình build và các lệnh chạy kiểm thử tập trung.
- **Chỉnh sửa của nhóm:** Điều chỉnh `CMakeLists.txt` theo cấu trúc file thực tế của repository.
- **Kiểm chứng:** Người thực hiện xác nhận CMake configure/generate thành công, OpenMP được phát hiện, clean build thành công và CTest đạt **3/3 tests passed**.
- **Lưu ý:** Thời gian chạy CTest chỉ phản ánh thời gian kiểm thử, không được sử dụng làm số liệu benchmark hoặc căn cứ tính Speedup/Efficiency.

## Tuyên bố về tính trung thực và trách nhiệm

1. Nhóm chịu trách nhiệm về tính đúng đắn, bản quyền, số liệu thực nghiệm và mọi nội dung trong sản phẩm cuối cùng.
2. Mã nguồn do AI đề xuất phải được thành viên đọc hiểu, rà soát và kiểm thử trước khi tích hợp.
3. Các vấn đề cần đặc biệt kiểm tra gồm race condition, sai lệch kết quả, xử lý trường hợp biên, quản lý bộ nhớ và lỗi đồng bộ trong chương trình song song.
4. Nhóm không sử dụng AI để tạo số liệu thực nghiệm, log chạy thử, biểu đồ hoặc kết quả benchmark giả.
5. Mọi số liệu hiệu năng trong báo cáo phải được thu thập từ quá trình chạy thực tế và lưu trữ bằng CSV/JSON kèm thông tin cấu hình môi trường.
6. Các nội dung AI hỗ trợ có thể được nhóm điều chỉnh, thay thế hoặc loại bỏ sau quá trình kiểm chứng.

**Lưu ý về trạng thái thực nghiệm:** Tại thời điểm ghi nhận, các test correctness đã đạt 3/3. Nhóm chưa hoàn thành benchmark hiệu năng, khảo sát kích thước segment, phân tích cache miss bằng hardware counters hoặc kết luận mức cải thiện hiệu năng của Cache-oriented Sieve.

### 6. Rà soát và bổ sung kiểm thử V1/V2

- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích sử dụng:** Rà soát PR triển khai Sequential Sieve (V1) và OpenMP Sieve (V2), kiểm tra khả năng tích hợp và phát hiện lỗi trước khi merge.
- **Tóm tắt Prompt:** Đọc diff và các interface liên quan; đánh giá thuật toán, OpenMP synchronization, cấu hình build và kiểm thử; sửa các thiếu sót có thể xác minh.
- **Kết quả tiếp nhận:** Phát hiện CMake chưa biên dịch hoặc đăng ký kiểm thử hai implementation V1/V2. Bổ sung `tests/test_v1_v2.cpp` đối chiếu cả count và prime list với reference sieve độc lập; kiểm tra biên, hai output modes, Static/Dynamic scheduling, nhiều thread/chunk size và cấu hình không hợp lệ. Bổ sung target và CTest tương ứng trong `CMakeLists.txt`.
- **Phần kết quả tiếp nhận & Lưu ý kiểm chứng:** Các thay đổi đã được commit lên nhánh `feat/v1-v2-sieve`. Không chạy build cục bộ. GitHub Actions run `50747535085` đã xác nhận Debug và Release build + CTest đều PASS; run này được kích hoạt sau khi bổ sung target/test V1/V2. Chưa có benchmark hiệu năng; chưa chạy ThreadSanitizer/AddressSanitizer hoặc hardware-counter profiling. CI PASS xác nhận build và bộ test hiện có, không thay thế kiểm thử race chuyên dụng hay đo hiệu năng.
