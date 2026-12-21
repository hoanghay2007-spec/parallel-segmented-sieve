# AI_USAGE.md

Tệp này ghi nhận việc sử dụng công cụ AI trong quá trình thực hiện Bài tập lớn môn **Lập trình tính toán song song**, chủ đề Segmented Sieve.

Nhóm cam kết khai báo trung thực các nội dung được AI hỗ trợ. Mọi mã nguồn, thuật toán, kết quả thực nghiệm và tài liệu do AI đề xuất đều phải được thành viên kiểm tra, điều chỉnh và chịu trách nhiệm trước khi sử dụng.

## Lịch sử sử dụng AI

### 1. Thiết kế cấu trúc repository và README.md

- **Thời gian:** 2026-11-30
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích:** Hỗ trợ xây dựng cấu trúc repository và tài liệu hướng dẫn ban đầu cho dự án Segmented Sieve.
- **Prompt hoặc tóm tắt prompt:** Đề xuất cấu trúc thư mục, tổ chức module và nội dung README cho dự án C++17 sử dụng OpenMP.
- **Kết quả:** Nhận đề xuất cấu trúc thư mục và bản khung README.md gồm giới thiệu dự án, mục tiêu, công nghệ, các phiên bản thuật toán, PCAM, hướng dẫn build, kiểm thử và thực nghiệm.
- **Phần đã sử dụng:** Bản khung README.md và đề xuất tổ chức repository sau khi nhóm rà soát.
- **Chỉnh sửa của nhóm:** Điều chỉnh tên thư mục, tên module, nội dung mô tả và hướng dẫn theo cấu trúc repository thực tế.
- **Kiểm chứng:** Đối chiếu với yêu cầu B.1, B.2 và chủ đề được giao.
- **Commit/issue liên quan:** [Cần đối chiếu Git history để điền commit hash chính xác].

### 2. Thiết kế, triển khai và kiểm thử Base Primes

- **Thời gian:** [Bổ sung ngày thực hiện]
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích:** Hỗ trợ thiết kế module sinh các số nguyên tố cơ sở đến \(\lfloor\sqrt{N}\rfloor\), phục vụ Segmented Sieve.
- **Prompt hoặc tóm tắt prompt:** Thiết kế Odd-only Sieve, sử dụng `uint8_t` làm marker, thống nhất kiểu dữ liệu với `common.hpp` và xây dựng test cho các trường hợp biên.
- **Kết quả:** Hỗ trợ hoàn thiện `src/common/base_primes.cpp` và bộ kiểm thử `test_base_primes`.
- **Phần đã sử dụng:** Ý tưởng Odd-only Sieve, ánh xạ chỉ số sang số lẻ, bắt đầu đánh dấu từ \(p^2\) và cấu trúc kiểm thử.
- **Chỉnh sửa của nhóm:** Điều chỉnh code theo interface chung; bổ sung kiểm tra giá trị nhỏ, tính đầy đủ, thứ tự tăng dần và giới hạn kiểu dữ liệu.
- **Kiểm chứng:** Build target `test_base_primes`; kiểm tra các trường hợp biên và xác nhận test PASS.
- **Lưu ý:** Chưa thực hiện benchmark riêng cho module Base Primes.
- **Commit/issue liên quan:** Không gắn được commit cụ thể từ nội dung nhật ký hiện có; cần đối chiếu Git history.

### 3. Thiết kế, triển khai và kiểm thử V3-S/V3-P

- **Thời gian:** 2026-3-12
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích:** Hỗ trợ triển khai Segmented Sieve tuần tự và song song bằng OpenMP.
- **Prompt hoặc tóm tắt prompt:** Xây dựng Odd-only Segmented Sieve; sử dụng Base Primes dùng chung; hỗ trợ Static/Dynamic Scheduling và hai chế độ `CountOnly`, `CollectPrimes`.
- **Kết quả:** Hỗ trợ triển khai `src/segmented/segmented_sieve.cpp` và interface `include/sieve/segmented.hpp`.
- **Phần đã sử dụng:** Cách phân đoạn miền số, đánh dấu hợp số trong từng segment, tái sử dụng danh sách Base Primes, phân phối segment bằng OpenMP và tổ chức kết quả theo từng segment.
- **Chỉnh sửa của nhóm:** Điều chỉnh implementation theo `SieveConfig`, `SieveResult` và interface chung. Xử lý lỗi thiếu số nguyên tố 2 trong chế độ `CollectPrimes` tại trường hợp \(N=2\).
- **Kiểm chứng:** Chạy `test_segmented`, đối chiếu V3-S và V3-P với Reference Sieve; kiểm tra Static/Dynamic Scheduling, hai output modes và các trường hợp biên. Test hiện tại PASS.
- **Lưu ý:** Kết quả kiểm thử xác nhận tính đúng đắn theo bộ test hiện có, không tự chứng minh hiệu năng song song.
- **Commit/issue liên quan:** `c04c4b1` – `feat: implement segmented sieve and cache optimization`.

### 4. Thiết kế, triển khai và kiểm thử Cache-oriented Segmented Sieve

- **Thời gian:** 2026-4-12
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích:** Hỗ trợ xây dựng phiên bản Cache-oriented cho Segmented Sieve tuần tự và song song.
- **Prompt hoặc tóm tắt prompt:** Thiết kế `cache_opt.cpp` theo hướng tái sử dụng marker buffer, giảm cấp phát bộ nhớ lặp lại; hỗ trợ Static/Dynamic Scheduling và hai output modes.
- **Kết quả:** Hỗ trợ triển khai `src/segmented/cache_opt.cpp` và interface `include/sieve/cache_opt.hpp`.
- **Phần đã sử dụng:** Cơ chế tái sử dụng marker buffer, cấp phát buffer riêng cho từng thread, xử lý segment và tổng hợp kết quả theo thứ tự.
- **Chỉnh sửa của nhóm:** Rà soát quản lý bộ nhớ, xử lý segment cuối, kiểm tra số lượng thread và loại bỏ tham số không sử dụng.
- **Kiểm chứng:** Chạy `test_cache_opt`; kiểm tra Cache-S, Cache-P, Static/Dynamic Scheduling, hai output modes và các trường hợp biên. Test hiện tại PASS.
- **Lưu ý:** Tái sử dụng buffer là một hướng tối ưu nhằm giảm overhead cấp phát và cải thiện locality. Không mặc định kết luận Cache Miss giảm hoặc tốc độ tăng nếu số liệu thực nghiệm không chứng minh điều đó.
- **Commit/issue liên quan:** `c04c4b1`.

### 5. Cấu hình build, tích hợp CTest và rà soát V1/V2

- **Thời gian:** 2026-10-12
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích:** Hỗ trợ rà soát cấu hình CMake, tích hợp kiểm thử tập trung và kiểm tra khả năng tích hợp V1/V2.
- **Prompt hoặc tóm tắt prompt:** Kiểm tra cấu hình C++17, GCC, Ninja, OpenMP; đăng ký test executable; đọc diff và interface của Sequential Sieve, OpenMP Sieve.
- **Kết quả:** Hỗ trợ cấu hình các test targets, phát hiện thiếu kiểm thử V1/V2 và bổ sung `tests/test_v1_v2.cpp` cùng đăng ký CTest tương ứng.
- **Phần đã sử dụng:** Cấu hình build, lệnh kiểm thử tập trung và bộ test đối chiếu count/prime list với Reference Sieve.
- **Chỉnh sửa của nhóm:** Điều chỉnh `CMakeLists.txt` theo cấu trúc repository thực tế.
- **Kiểm chứng:** Các lần kiểm thử tích hợp gần nhất đạt **4/4 CTest passed**. GitHub Actions run `50747535085` cũng xác nhận Debug và Release build cùng CTest PASS cho thay đổi V1/V2.
- **Lưu ý:** CTest xác nhận build và bộ test hiện có, không thay thế ThreadSanitizer, AddressSanitizer hoặc kiểm tra race chuyên dụng.
- **Commit/issue liên quan:** Nhánh `feat/v1-v2-sieve`; Không xác minh được commit cụ thể từ nhật ký hiện tại; cần đối chiếu PR/commit liên quan.

### 6. Rà soát phạm vi đo thời gian Init/Compute

- **Thời gian:** Không xác minh được ngày gốc từ Git history; không tự suy đoán.
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích:** Kiểm tra tính nhất quán của phạm vi đo thời gian giữa các phiên bản Sieve.
- **Prompt hoặc tóm tắt prompt:** Rà soát vị trí bắt đầu/kết thúc Init và Compute; kiểm tra các thao tác cấp phát bộ nhớ, sinh Base Primes và khởi tạo buffer có bị tính nhầm vào Compute hay không.
- **Kết quả:** Phát hiện và điều chỉnh vị trí đo thời gian ở V2 và Cache-S/Cache-P. Việc sinh Base Primes của V2 và cấp phát `thread_counts` của Cache được đưa về Init. V3-S/V3-P được rà soát và đánh giá là phù hợp với phạm vi đo đã thống nhất.
- **Phần đã sử dụng:** Các đề xuất điều chỉnh ranh giới timing và cách phân biệt Init, Compute, I/O, Validation, Total.
- **Chỉnh sửa của nhóm:** Cập nhật code đo thời gian; giữ I/O và Total do benchmark harness quản lý độc lập.
- **Kiểm chứng:** Build Release thành công và CTest đạt 4/4 tests passed.
- **Lưu ý:** Speedup phải so sánh cùng phạm vi đo, ví dụ Compute với Compute hoặc Total với Total. Không lấy thời gian CTest làm benchmark.
- **Commit/issue liên quan:** Không xác minh được commit cụ thể từ nhật ký hiện tại; không tự suy đoán.

### 7. Xây dựng và hoàn thiện Benchmark Driver

- **Trạng thái lịch sử:** Mô tả này phản ánh matrix ba cặp và schema cũ, không phải cấu hình benchmark hiện hành.
- **Thời gian:** Không xác minh được ngày gốc từ Git history; không tự suy đoán.
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích:** Hỗ trợ xây dựng chương trình benchmark so sánh các phiên bản Sieve.
- **Prompt hoặc tóm tắt prompt:** Xây dựng benchmark driver đo riêng Init, Compute, I/O và Total; chạy ba kích thước dữ liệu, nhiều lần lặp; so sánh các cặp tuần tự/song song và xuất CSV.
- **Kết quả:** Hoàn thiện benchmark driver cho ba cặp:
  - V1 Sequential và V2 OpenMP.
  - V3-S Sequential và V3-P OpenMP.
  - Cache-S Sequential và Cache-P OpenMP.
- **Phần đã sử dụng:** Cơ chế chạy xen kẽ thứ tự tuần tự/song song, warm-up, đo thời gian, kiểm tra số lượng prime và xuất dữ liệu CSV.
- **Chỉnh sửa của nhóm:** Sử dụng ba kích thước \(N=10^6,10^7,10^8\), 15 lần lặp cho mỗi cấu hình; ghi nhận các trường timing, cấu hình và trạng thái validation.
- **Kiểm chứng:** Benchmark chạy thành công và tạo 270 bản ghi. Script phân tích xác nhận dữ liệu hợp lệ và số lượng prime nhất quán giữa các phiên bản.
- **Lưu ý:** Benchmark chạy từng phiên bản lần lượt; các phiên bản song song tự sử dụng OpenMP threads. Không chạy đồng thời sáu thuật toán để so sánh.
- **Commit/issue liên quan:** Không gắn được commit cụ thể từ nội dung nhật ký hiện có; cần đối chiếu Git history.

### 8. Phân tích Benchmark Release

- **Trạng thái lịch sử:** Bộ dữ liệu 270 bản ghi thuộc schema cũ; analyzer hiện tại từ chối schema này. Các con số dưới đây chỉ là kết quả lịch sử, không thay thế benchmark mới.
- **Thời gian:** Không xác minh được ngày gốc từ Git history; không tự suy đoán.
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích:** Phân tích dữ liệu thực nghiệm của V1, V2, V3-S, V3-P, Cache-S và Cache-P trong cấu hình Release.
- **Prompt hoặc tóm tắt prompt:** Kiểm tra dữ liệu benchmark trên ba kích thước N, 15 lần lặp; tính Median, Min-Max, IQR, Std và Speedup; đánh giá biến động giữa các lần chạy.
- **Kết quả:** Phân tích bộ dữ liệu Release gồm 270 bản ghi. Các kết quả chính được ghi nhận:
  - V3-P đạt Speedup khoảng **4.979 lần** tại \(N=10^8\), tính theo Median Compute.
  - Cache-P đạt Speedup khoảng **4.214 lần** tại \(N=10^8\), tính theo Median Compute.
  - V2 không thể hiện lợi thế Speedup rõ ràng so với V1 trên toàn bộ các kích thước dữ liệu.
- **Phần đã sử dụng:** Cách kiểm tra dữ liệu, tính thống kê mô tả và tính Speedup theo từng cặp thuật toán.
- **Chỉnh sửa của nhóm:** Ưu tiên dữ liệu Release; phân biệt Compute Speedup với Total Speedup; không sử dụng kết quả benchmark cấu hình build không xác định làm kết quả chính thức.
- **Kiểm chứng:** Script phân tích xác nhận 270/270 bản ghi hợp lệ và `prime_count` nhất quán giữa các phiên bản. Các thống kê Median, Min-Max, IQR và Std được sử dụng để đánh giá độ phân tán.
- **Lưu ý:** Các kết quả trên là Speedup theo Median Compute, không phải Speedup Total. Cache-P không nhanh hơn V3-P trong bộ dữ liệu Release được phân tích. Chưa có Hardware Performance Counters để xác nhận nguyên nhân hoặc định lượng mức thay đổi Cache Miss.
- **Commit/issue liên quan:** Không gắn được commit cụ thể từ nội dung nhật ký hiện có; cần đối chiếu Git history.

### 9. Kiểm tra số OpenMP threads thực tế

- **Thời gian:** Không xác minh được ngày gốc từ Git history; không tự suy đoán.
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích:** Xác nhận các phiên bản song song thực sự tạo đủ số OpenMP threads được cấu hình.
- **Prompt hoặc tóm tắt prompt:** Bổ sung instrumentation sử dụng `omp_get_num_threads()` trong V2, V3-P và Cache-P; kiểm tra số thread thực tế trong quá trình chạy.
- **Kết quả:** Bổ sung cơ chế ghi nhận số thread thực tế cho các phiên bản song song.
- **Phần đã sử dụng:** Ghi nhận `actual_threads` trong parallel region bằng OpenMP `single`.
- **Chỉnh sửa của nhóm:** Chỉ bật instrumentation trong lần kiểm tra cấu hình; tắt instrumentation khi chạy benchmark chính thức để tránh ảnh hưởng thời gian đo Total.
- **Kiểm chứng:** Log kiểm tra xác nhận V2, V3-P và Cache-P đều sử dụng **12/12 threads** tại cả ba kích thước \(N=10^6,10^7,10^8\).
- **Lưu ý:** Lần chạy có instrumentation chỉ dùng để xác minh cấu hình threads, không dùng làm dữ liệu benchmark hiệu năng chính thức.
- **Commit/issue liên quan:** Không gắn được commit cụ thể từ nội dung nhật ký hiện có; cần đối chiếu Git history.

### 10. Rà soát timing và benchmark instrumentation

- **Thời gian:** 2026-12-21
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích:** Rà soát branch `feature/v3-cache-benchmark` theo quy ước timing đã chốt; sửa cách ghi nhận thread thực tế và tách Compute Speedup/Total Speedup.
- **Prompt hoặc tóm tắt prompt:** Review toàn bộ thay đổi benchmark, kiểm tra Init/Compute/I/O/Validation/Total, OpenMP team size, CTest và tài liệu thí nghiệm.
- **Kết quả:** Loại bỏ console instrumentation khỏi các hàm sieve; thêm `actual_threads` vào `SieveResult`; ghi riêng thread yêu cầu và thread thực tế; bổ sung test thread count; cập nhật phân tích Compute/Total Speedup và tham số benchmark segment/schedule.
- **Phần đã sử dụng:** Các thay đổi ở `common.hpp`, V2/V3/Cache implementations, benchmark driver, tests và `docs/experiments.md`.
- **Chỉnh sửa của nhóm:** Thành viên cần review lại API field `actual_threads`, xác nhận các ngày/commit lịch sử trong log AI và kiểm chứng metadata môi trường.
- **Kiểm chứng:** Chờ GitHub Actions chạy Debug/Release và CTest trên commit sửa. Chưa tuyên bố local build, sanitizer hoặc benchmark mới.
- **Commit/issue liên quan:** Các commit sửa trên branch `feature/v3-cache-benchmark`; bổ sung SHA sau khi CI hoàn tất.

### 11. Audit tích hợp repository sau các lần merge

- **Thời gian:** 2026-12-21
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích sử dụng:** Audit dependency, interface, benchmark schema, analyzer, scripts, tests, CMake và tài liệu trên branch `audit/full-repository-integration`.
- **Tóm tắt Prompt:** Kiểm tra toàn repository; sửa lỗi có bằng chứng; đồng bộ CSV/metadata/analyzer; hoàn thiện runner; cập nhật PCAM/docs; chạy Debug/Release/CTest/smoke trước khi xem xét merge.
- **Phần kết quả tiếp nhận:** Đã sửa benchmark schema tách `actual_threads`/`requested_threads`, thêm output_mode, từ chối ghi đè CSV; viết analyzer strict config-aware; viết runner one-factor sweep với CSV/JSON metadata/log riêng; thêm smoke mode và CTest hooks; cập nhật docs; loại bỏ file TODO không được tham chiếu.
- **Lưu ý kiểm chứng:** GitHub Actions run `50847897029` trên commit `9e3b9512c6647b4d7809dc5e8a74d9da7692ae25` xác nhận Debug build + toàn bộ CTest PASS và Release build + toàn bộ CTest PASS; bao gồm correctness tests, benchmark smoke, analyzer smoke, runner dry-run và legacy CSV rejection. Chưa chạy local build, AddressSanitizer/UBSan, ThreadSanitizer/Archer, hardware counters hoặc benchmark performance mới. Các CSV cũ được giữ nguyên và analyzer mới từ chối schema cũ.
- **Commit/issue liên quan:** Branch `audit/full-repository-integration`; CI run `50847897029`; PR #4. Các thay đổi chỉ được đưa vào `main` sau khi xử lý branch `feature/benchmark` còn tồn tại và hoàn tất review.

## Tuyên bố về tính trung thực và trách nhiệm

1. Nhóm chịu trách nhiệm về tính đúng đắn, bản quyền, số liệu thực nghiệm và mọi nội dung trong sản phẩm cuối cùng.
2. Mã nguồn do AI đề xuất phải được thành viên đọc hiểu, rà soát và kiểm thử trước khi tích hợp.
3. Các vấn đề cần đặc biệt kiểm tra gồm race condition, sai lệch kết quả, xử lý trường hợp biên, quản lý bộ nhớ và lỗi đồng bộ trong chương trình song song.
4. Nhóm không sử dụng AI để tạo số liệu thực nghiệm, log chạy thử, biểu đồ hoặc kết quả benchmark giả.
5. Mọi số liệu hiệu năng trong báo cáo phải được thu thập từ quá trình chạy thực tế và lưu trữ bằng CSV/JSON kèm thông tin cấu hình môi trường.
6. Không kết luận giảm Cache Miss nếu chưa có Hardware Performance Counters hoặc bằng chứng đo đạc phù hợp.
7. Việc sử dụng AI chỉ mang tính hỗ trợ. Thành viên thực hiện phải hiểu và có khả năng giải thích, bảo vệ các phần mã nguồn đã tiếp nhận và chỉnh sửa.

## Tuyên bố

Nhóm chịu trách nhiệm về tính đúng đắn, bản quyền, số liệu thực nghiệm và mọi nội dung đã nộp. Các nội dung AI hỗ trợ đã được hoặc sẽ được nhóm rà soát, kiểm thử và xác nhận trước khi đưa vào sản phẩm cuối cùng.


### 12. Mở rộng benchmark comparison matrix và sửa CTest reproducibility

- **Thời gian:** 2026-12-21
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích sử dụng:** Bổ sung các phép so sánh V1/V3-S, V1/V3-P và các cặp Cache; sửa lỗi BenchmarkSmoke tái sử dụng tên CSV cố định.
- **Tóm tắt Prompt:** Rà soát benchmark driver, analyzer, CMake/CTest và tài liệu; giữ nguyên thuật toán nếu chưa có lỗi cụ thể; bảo đảm smoke test chạy lặp lại không cần xóa file thủ công.
- **Phần kết quả tiếp nhận:** Matrix benchmark được mở rộng thành bảy cặp: V1/V2, V1/V3-S, V3-S/V3-P, V1/V3-P, Cache-S/Cache-P, V3-S/Cache-S và V3-P/Cache-P. CTest smoke dùng Python harness tạo TemporaryDirectory mới ở mỗi lần chạy. Analyzer kiểm tra baseline/candidate theo từng cặp; chỉ tính parallel efficiency khi baseline tuần tự và candidate song song.
- **Kiểm tra ghép cặp và metric:** Analyzer yêu cầu V3-P/Cache-P có cùng `actual_threads` theo từng repeat. Nó xuất `compute_ratio/total_ratio` cho mọi cặp; chỉ gắn nhãn `compute_speedup/total_speedup` và tính Efficiency cho cặp tuần tự/sang song song. Cặp serial/serial và parallel/parallel chỉ là Baseline/Candidate Ratio.
- **Giới hạn phần cứng:** Chưa có Hardware Performance Counters. Chỉ được báo cáo thời gian thực thi trên cấu hình đã đo; không suy ra cache miss/hit rate hoặc khẳng định Cache-P nhanh hơn V3-P nếu dữ liệu không chứng minh.
- **Kiểm chứng tại thời điểm đó:** CI sau đó xác nhận Debug/Release build và CTest; chi tiết được ghi tại PR #5 và PR #6. CSV legacy vẫn được giữ nguyên và analyzer tiếp tục từ chối schema cũ.

### 13. Sửa warm-up và đồng bộ tài liệu theo audit mới

- **Thời gian:** 2026-12-22
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích sử dụng:** Xử lý phát hiện warm-up lặp không đồng đều; làm sạch AI_USAGE.md, docs/requirements.md và CONTRIBUTIONS.md.
- **Tóm tắt Prompt:** Review warm-up trong benchmark driver, kiểm tra số lượng record theo schema bảy cặp, rà soát lịch sử khai báo AI, sửa Markdown/LaTeX và ký tự newline literal.
- **Phần kết quả tiếp nhận & Lưu ý kiểm chứng:** Chuyển warm-up sang danh sách sáu thuật toán duy nhất (V1, V2, V3-S, V3-P, Cache-S, Cache-P), mỗi thuật toán chạy warm-up một lần cho mỗi N trước vòng benchmark comparisons. Mỗi cặp ghi hai dòng cho mỗi repeat; ma trận 7 cặp × 3 N × 15 repeats dự kiến tạo 630 record. Hợp nhất ghi nhận Cache thành tiểu mục có cấu trúc; đánh dấu benchmark 3 cặp/270 record là lịch sử theo schema cũ; sửa công thức Speedup/Efficiency và bảng phiên bản; sửa chuỗi newline literal trong bảng CONTRIBUTIONS.
- **Kiểm chứng:** Chưa có build Release hoặc benchmark đủ 630 record tại thời điểm ghi mục này. Không có CSV/JSON mới được tạo và không có biểu đồ mới được xác nhận. Chưa có Hardware Performance Counters; không kết luận Cache Miss giảm. Cần kiểm tra CI và chạy benchmark thực tế với metadata đầy đủ trước khi đưa số liệu vào báo cáo.
- **Commit/issue liên quan:** Branch `fix/warmup-and-docs-audit`; bổ sung SHA/PR sau khi CI hoàn tất.


## Tuyên bố về tính trung thực và trách nhiệm

1. Nhóm chịu trách nhiệm về tính đúng đắn, bản quyền, số liệu thực nghiệm và mọi nội dung trong sản phẩm cuối cùng.
2. Mã nguồn do AI đề xuất phải được thành viên đọc hiểu, rà soát và kiểm thử trước khi tích hợp.
3. Các vấn đề cần đặc biệt kiểm tra gồm race condition, sai lệch kết quả, xử lý trường hợp biên, quản lý bộ nhớ và lỗi đồng bộ trong chương trình song song.
4. Nhóm không sử dụng AI để tạo số liệu thực nghiệm, log chạy thử, biểu đồ hoặc kết quả benchmark giả.
5. Mọi số liệu hiệu năng trong báo cáo phải được thu thập từ quá trình chạy thực tế và lưu trữ bằng CSV/JSON kèm thông tin cấu hình môi trường.
6. Không kết luận giảm Cache Miss nếu chưa có Hardware Performance Counters hoặc bằng chứng đo đạc phù hợp.
7. Việc sử dụng AI chỉ mang tính hỗ trợ. Thành viên thực hiện phải hiểu và có khả năng giải thích, bảo vệ các phần mã nguồn đã tiếp nhận và chỉnh sửa.

## Tuyên bố

Nhóm chịu trách nhiệm về tính đúng đắn, bản quyền, số liệu thực nghiệm và mọi nội dung đã nộp. Các nội dung AI hỗ trợ đã được hoặc sẽ được nhóm rà soát, kiểm thử và xác nhận trước khi đưa vào sản phẩm cuối cùng.

### 12. Mở rộng benchmark comparison matrix và sửa CTest reproducibility

- **Thời gian:** 2026-12-21
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích sử dụng:** Bổ sung phép so sánh V1/V3-S và V1/V3-P theo yêu cầu đề tài; sửa lỗi BenchmarkSmoke tái sử dụng tên CSV cố định.
- **Tóm tắt Prompt:** Rà soát benchmark driver, analyzer, CMake/CTest và tài liệu; giữ nguyên thuật toán nếu chưa có lỗi cụ thể; bảo đảm smoke test chạy lặp lại không cần xóa file thủ công.
- **Phần kết quả tiếp nhận & Lưu ý kiểm chứng:** Đã sửa benchmark matrix thành V1/V2, V1/V3-S, V3-S/V3-P, V1/V3-P và Cache-S/Cache-P. Analyzer kiểm tra baseline/candidate theo từng cặp và không tính parallel efficiency cho V1/V3-S vì cả hai đều tuần tự. CTest smoke sử dụng Python harness tạo TemporaryDirectory mới ở mỗi lần chạy, tự dọn CSV. **Chưa xác nhận build/CTest sau thay đổi tại thời điểm ghi log**; chờ CI Debug/Release. Không tạo dữ liệu benchmark giả; CSV legacy vẫn được giữ nguyên và analyzer tiếp tục từ chối schema cũ.


- **Bổ sung kiểm tra trực tiếp Cache:** thêm cặp V3-S/Cache-S và V3-P/Cache-P để cô lập khác biệt giữa segmented thường và cache-oriented ở cùng chế độ thực thi. Analyzer chỉ tính parallel efficiency khi baseline tuần tự và candidate song song; các cặp serial/serial hoặc parallel/parallel chỉ là tỷ số thời gian.
- **Giới hạn phần cứng:** chưa có kết quả Hardware Performance Counters. Chỉ được kết luận về thời gian thực thi trên cấu hình đã đo; không suy ra cache miss/hit rate hoặc khẳng định Cache-P nhanh hơn V3-P nếu chưa có dữ liệu.

- **Kiểm tra ghép cặp song song:** analyzer bổ sung điều kiện V3-P/Cache-P phải có cùng actual_threads theo từng repeat; nếu OpenMP tạo team size khác nhau giữa hai phía thì dừng phân tích thay vì so sánh cấu hình không tương đương.
- **Phân biệt metric:** analyzer xuất `compute_ratio/total_ratio` cho mọi cặp; chỉ điền `compute_speedup/total_speedup` và Efficiency khi baseline tuần tự, candidate song song. Biểu đồ các cặp còn lại ghi rõ Baseline/Candidate Ratio, tránh gọi nhầm là parallel speedup.
