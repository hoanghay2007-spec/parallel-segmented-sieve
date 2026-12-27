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

- **Thời gian:** 2026-12-19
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

- **Thời gian:** 2026-12-19 (ngày chuẩn hóa nhật ký; ngày thực hiện ban đầu không xác định được).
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
- **Thời gian:** 2026-12-19 (ngày chuẩn hóa nhật ký; ngày thực hiện ban đầu không xác định được).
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
- **Thời gian:** 2026-12-19 (ngày chuẩn hóa nhật ký; ngày thực hiện ban đầu không xác định được).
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

- **Thời gian:** 2026-12-19 (ngày chuẩn hóa nhật ký; ngày thực hiện ban đầu không xác định được).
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

### 12. Mở rộng benchmark comparison matrix và sửa CTest reproducibility

- **Thời gian:** 2026-12-21
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích sử dụng:** Bổ sung các phép so sánh V1/V3-S, V1/V3-P và các cặp Cache; sửa lỗi BenchmarkSmoke tái sử dụng tên CSV cố định.
- **Tóm tắt Prompt:** Rà soát benchmark driver, analyzer, CMake/CTest và tài liệu; giữ nguyên thuật toán nếu chưa có lỗi cụ thể; bảo đảm smoke test chạy lặp lại không cần xóa file thủ công.
- **Phần kết quả tiếp nhận:** Matrix benchmark được mở rộng thành bảy cặp: V1/V2, V1/V3-S, V3-S/V3-P, V1/V3-P, Cache-S/Cache-P, V3-S/Cache-S và V3-P/Cache-P. CTest smoke dùng Python harness tạo TemporaryDirectory mới ở mỗi lần chạy. Analyzer kiểm tra baseline/candidate theo từng cặp; chỉ tính parallel efficiency khi baseline tuần tự và candidate song song.
- **Kiểm tra ghép cặp và metric:** Analyzer yêu cầu V3-P/Cache-P có cùng `actual_threads` theo từng repeat. Nó xuất `compute_ratio/total_ratio` cho mọi cặp; chỉ gắn nhãn `compute_speedup/total_speedup` và tính Efficiency cho cặp baseline tuần tự và candidate song song. Cặp serial/serial và parallel/parallel chỉ là Baseline/Candidate Ratio.
- **Giới hạn phần cứng:** Chưa có Hardware Performance Counters. Chỉ được báo cáo thời gian thực thi trên cấu hình đã đo; không suy ra cache miss/hit rate hoặc khẳng định Cache-P nhanh hơn V3-P nếu dữ liệu không chứng minh.
- **Kiểm chứng tại thời điểm đó:** CI sau đó xác nhận Debug/Release build và CTest; chi tiết được ghi tại PR #5 và PR #6. CSV legacy vẫn được giữ nguyên và analyzer tiếp tục từ chối schema cũ.

### 13. Sửa warm-up và đồng bộ tài liệu theo audit mới

- **Thời gian:** 2026-12-22
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích sử dụng:** Xử lý phát hiện warm-up lặp không đồng đều; làm sạch AI_USAGE.md, docs/requirements.md và CONTRIBUTIONS.md.
- **Tóm tắt Prompt:** Review warm-up trong benchmark driver, kiểm tra số lượng record theo schema bảy cặp, rà soát lịch sử khai báo AI, sửa Markdown/LaTeX và ký tự newline literal.
- **Phần kết quả tiếp nhận & Lưu ý kiểm chứng:** Chuyển warm-up sang danh sách sáu thuật toán duy nhất (V1, V2, V3-S, V3-P, Cache-S, Cache-P), mỗi thuật toán chạy warm-up một lần cho mỗi N trước vòng benchmark comparisons. Mỗi cặp ghi hai dòng cho mỗi repeat; ma trận 7 cặp × 3 N × 15 repeats dự kiến tạo 630 record. Hợp nhất ghi nhận Cache thành tiểu mục có cấu trúc; đánh dấu benchmark 3 cặp/270 record là lịch sử theo schema cũ; sửa công thức Speedup/Efficiency và bảng phiên bản; sửa chuỗi newline literal trong bảng CONTRIBUTIONS; bổ sung kiểm tra runner để từ chối dữ liệu thiếu/sai ma trận 630 dòng trước khi ghi metadata.
- **Kiểm chứng:** Chưa có build Release hoặc benchmark đủ 630 record tại thời điểm ghi mục này. Không có CSV/JSON mới được tạo và không có biểu đồ mới được xác nhận. Chưa có Hardware Performance Counters; không kết luận Cache Miss giảm. Cần kiểm tra CI và chạy benchmark thực tế với metadata đầy đủ trước khi đưa số liệu vào báo cáo.
- **Commit/issue liên quan:** Branch `fix/warmup-and-docs-audit`; bổ sung SHA/PR sau khi CI hoàn tất.


### 14. Review dữ liệu benchmark Release và phân loại metric

- **Thời gian:** 2026-12-22
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích sử dụng:** Rà soát branch `benchmark/final-results`, kiểm tra dữ liệu benchmark thực tế và tính đúng đắn của các metric được xuất.
- **Tóm tắt Prompt:** Khớp branch mới với `main`, kiểm tra diff, CSV/metadata, số dòng, ma trận so sánh, kết quả analyzer và tài liệu trước khi tích hợp.
- **Phần kết quả tiếp nhận:** Xác nhận CSV Release có 630 record, 7 cặp, 3 giá trị N, 15 repeats, CountOnly, Static, cấu hình 12 requested threads/32 KiB/1/1; mọi record có `valid=1` và prime_count khớp giữa hai phía của từng cặp. Metadata ghi Windows 11, GCC 16.2.0 (MSYS2 UCRT64), 10 physical cores, 12 logical processors, Release và commit nguồn `31a6765...`.
- **Lưu ý kiểm chứng:** Phát hiện analyzer trước đó phân loại `V1 vs V3-P` thành Parallel Speedup/Efficiency chỉ vì baseline tuần tự và candidate song song, trong khi hai phía đồng thời thay đổi thuật toán. Đã sửa phân loại: chỉ `V1 vs V2`, `V3-S vs V3-P`, `Cache-S vs Cache-P` được tính Parallel Speedup/Efficiency; `V1 vs V3-P` chỉ là Baseline/Candidate Ratio. Cần chạy lại analyzer để tái sinh CSV thống kê/metric và biểu đồ. Chưa có Hardware Performance Counters; không kết luận Cache Miss giảm. Dữ liệu được xác nhận cấu trúc và metadata qua GitHub; không tự chạy lại benchmark.
- **Commit/issue liên quan:** Branch `benchmark/final-results`, commit `bd63a3a...`; review-fix branch `fix/final-results-metric-review`.

### 15. Tối ưu nền tảng, sweep và phân tích mở rộng

- **Thời gian:** 2026-12-22
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** Copilot SDK trong VS Code
- **Mục đích sử dụng:** Hoàn thiện CTest, tối ưu V2, rà false sharing/buffer reuse, bổ sung boundary test, chạy sweep và final benchmark.
- **Tóm tắt Prompt:** Sửa false-positive CTest, tối ưu implementation V2 không đổi semantic thuật toán, thay false-positive legacy-test bằng harness tạo CSV âm tạm thời, tăng test biên, thêm IQR/outlier, paired ratio và Amdahl estimate, chạy sweep segment/thread/schedule/chunk và cấu hình cuối.
- **Phần kết quả tiếp nhận:** CTest Release 9/9 pass. CTest legacy CSV hiện là test âm thật thay cho `WILL_FAIL`. V2 có đường chạy serial khi một thread, pre-reserve CollectPrimes buffer trong Init và bỏ worksharing cho marking ít việc. V3 dùng cache-line-aligned segment counters. Analyzer bổ sung paired ratio IQR, outlier count và Amdahl estimate chỉ cho `V3-S vs V3-P`. Các sweep và benchmark cuối đã chạy 15 repeats/cấu hình.
- **Hạn chế đã xác nhận:** MinGW/MSYS2 hiện tại không cung cấp `libasan.a`/`libubsan.a`, nên ASan/UBSan không thể link; CMake từ chối cấu hình sanitizer sớm bằng thông báo rõ ràng thay vì để CTest không chạy. ThreadSanitizer chưa được chạy. Hardware counters chưa được chạy; không kết luận cache miss/hit.


### 16. Chuẩn hóa phase timing giữa V3 và Cache

- **Thời gian:** 2026-12-22
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích sử dụng:** Sửa sai lệch ranh giới Init/Compute giữa V3 và Cache để Compute ratio phản ánh cùng phạm vi chi phí.
- **Tóm tắt Prompt:** Rà soát và chỉnh implementation V3-S/V3-P, Cache-S/Cache-P; thống nhất phase timing, cập nhật tài liệu trước khi nhóm chạy lại benchmark.
- **Phần kết quả tiếp nhận & Lưu ý kiểm chứng:** Chuyển việc cấp phát và zero-initialize marker buffers của Cache-S/Cache-P từ Init sang đầu Compute. V3 vốn cấp phát marker vector cho từng segment trong Compute; sau chỉnh sửa, cả V3 và Cache đều tính marker-buffer allocation/initialization trong Compute. Cache vẫn giữ chiến lược reuse một buffer cho mỗi thread qua các segment. Init vẫn bao gồm Base Primes và metadata/cấu trúc phụ trợ; Total tiếp tục được đo độc lập quanh lời gọi thuật toán.
- **Kiểm chứng:** Đây là thay đổi phase accounting, không thay đổi thuật toán marking hoặc kết quả kỳ vọng. Cần CI build/CTest xác nhận correctness. Benchmark cũ không còn phù hợp để so sánh Compute giữa V3 và Cache; nhóm phải chạy lại benchmark và phân tích lại CSV/biểu đồ sau khi merge. Không tự tạo số liệu benchmark mới.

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


### 17. Khắc phục nguy cơ Integer Overflow trong ngưỡng phân công marking của V2

- **Thời gian:** 2026-12-22
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích sử dụng:** Sửa phép nhân có nguy cơ signed integer overflow trong điều kiện quyết định dùng OpenMP worksharing hay xử lý marking bằng một thread.
- **Tóm tắt Prompt:** Rà soát phép nhân trong các implementation và sửa vị trí `team_size * v2_mark_chunk_size` tại `src/openmp/openmp_sieve.cpp`.
- **Phần kết quả tiếp nhận & Lưu ý kiểm chứng:** Chuyển cả hai toán hạng sang `std::int64_t` trước khi nhân, lưu vào `parallel_threshold`, sau đó so sánh với `steps`. Không chỉ cast kết quả sau phép nhân vì khi đó phép nhân kiểu `int` đã có thể overflow.
- **Kiểm chứng:** Thay đổi chỉ điều chỉnh kiểu tính toán của ngưỡng, không đổi điều kiện toán học với các cấu hình nằm trong miền biểu diễn. Cần chạy Debug/Release CTest và UBSan nếu toolchain hỗ trợ. Chưa có kết quả kiểm thử tại thời điểm ghi nhật ký.


### 18. Review và tích hợp V2-Domain theo Phương án 2

- **Thời gian:** 2026-12-24
- **Mục đích sử dụng:** Review implementation V2-Domain, unit tests, benchmark schema và quy trình tích hợp trước khi đưa vào `main`.
- **Tóm tắt Prompt:** Đối chiếu PR #17 với bản review 7 MAJOR + 5 MINOR; kiểm tra ownership của block, first odd multiple, alignment, CountOnly/CollectPrimes, benchmark runner/analyzer và provenance của artifact.
- **Phần kết quả tiếp nhận:** Tích hợp implementation V2-Domain và test vào nhánh sạch dựa trên `main`; bổ sung include chuẩn `<algorithm>` cho unit test; sửa README từ 7 thành 9 cặp benchmark; thêm kiểm tra working tree sạch trước khi runner ghi metadata.
- **Lưu ý kiểm chứng:** Không đưa 16 bộ artifact i7-10750H từ PR #17 vào `main`, vì metadata của chúng ghi `git_branch=docs/v2-algorithm-review` và `commit_hash=c6ae1648dc11b6056efd9ab76c77e64a11960e27`, không phải commit implementation V2-Domain được benchmark. Các số liệu đó không được coi là artifact tái lập cho commit code hiện tại. Không có GitHub Actions run cho head commit PR #17; kết quả 11/11 Debug và Release là báo cáo local của thành viên, chưa được xác minh độc lập trong môi trường này. Cần chạy lại CTest và benchmark sau khi checkout commit sạch.

### 19. Khắc phục audit artifact và provenance benchmark

- **Thời gian:** 2026-12-24
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** Copilot SDK trong VS Code
- **Mục đích sử dụng:** Đóng các finding M01–M07 và m01–m03 trong audit benchmark/repository.
- **Tóm tắt Prompt:** Kiểm tra 9-cặp/810-record benchmark, executable provenance, artifact validator, tài liệu schema, known-answer tests, lịch sử AI, contribution ownership, scheduling ICV và CI.
- **Phần kết quả tiếp nhận:** Thêm executable SHA-256 cho runner; tăng cường validator kiểm tra ma trận, prime count, timing, repeat và metadata; bổ sung known-answer tests tại \(N=10^7,10^8\); đồng bộ README/docs/requirements; bổ sung guard khôi phục OpenMP scheduling ICV; bổ sung nhánh benchmark vào workflow.
- **Kiểm chứng:** Sau thay đổi phải chạy lại CMake build, CTest đầy đủ và benchmark chính thức mới trước khi ghi nhận provenance cuối.

### 20. Sửa metric V1/V2-Domain và benchmark trên HEAD mới

- **Thời gian:** 2026-12-24
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** Copilot SDK trong VS Code
- **Mục đích sử dụng:** Khắc phục sai phân loại speedup/efficiency và chạy lại các cấu hình V2-Domain trên source HEAD cuối.
- **Phần kết quả tiếp nhận:** Chỉnh `V1 vs V2-Domain` thành baseline/candidate ratio không có Parallel Speedup/Efficiency; giữ `V1 vs V2` trong danh sách Parallel Speedup/Efficiency; bổ sung assertion trong benchmark smoke; đồng bộ ví dụ chạy và danh sách sweep; chạy lại sáu cấu hình V2-Domain (bpt = 1, 2, 4, 8, 16 và bộ chính 12-thread).
- **Kiểm chứng cuối:** Đã sửa metadata CPU trên Windows để ưu tiên tên đầy đủ lấy từ registry; đã chạy lại 5 cấu hình sweep `bpt=1,2,4,8,16` và bộ chính 12-thread. Toàn bộ 6 CSV đều có 810 bản ghi. Bộ chính trỏ tới commit `4248e7d2b357c370faf9960e3c4d847c1c686358`, executable SHA-256 `07414996fe026a7e04233b0028e59ae91a11e3fc0499dbfcee04c0abe905fc00`, CPU `12th Gen Intel(R) Core(TM) i5-1235U`, GCC/libgomp OpenMP 5.2. Analyzer xác nhận `V1 vs V2-Domain` không có Speedup/Efficiency và `V1 vs V2` vẫn có các metric này. CTest Release cuối đạt 11/11 tests passed; artifact validator xác nhận toàn bộ triplet benchmark hiện có hợp lệ.

### 21. Khắc phục finding metric, validator và tài liệu cuối

- **Thời gian:** 2026-12-24
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** Copilot SDK trong VS Code
- **Mục đích sử dụng:** Loại metric Speedup/Efficiency khỏi các cặp thay đổi implementation, bắt buộc executable provenance trong validator, đồng bộ danh sách artifact và đổi tên biểu đồ theo ratio/speedup.
- **Phần kết quả tiếp nhận:** `V1 vs V2` và `V1 vs V2-Domain` dùng `total_ratio`; Compute ratio bị loại do khác phase boundary. `V3-S vs V3-P` và `Cache-S vs Cache-P` giữ speedup/efficiency; validator bắt buộc `executable_sha256` dạng 64 ký tự hex và `executable_size_bytes`; biểu đồ không-Speedup được lưu bằng tên `*_ratio_*`.
- **Kiểm chứng:** Không rerun benchmark vì C++ source/timing không thay đổi. Chạy lại analyzer cho 6 CSV còn lại, Debug CTest 11/11, Release CTest 11/11 và artifact validator xác nhận 6 triplet hợp lệ.

### 22. Sửa phase-incompatible Compute metrics và tăng cường benchmark validation

- **Thời gian:** 2026-12-24
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích sử dụng:** Khắc phục việc analyzer vẫn xuất Compute ratio cho các cặp có ranh giới Init/Compute không tương ứng; tăng độ chặt của kiểm tra benchmark artifacts trước merge.
- **Tóm tắt Prompt:** Sửa analyzer để chỉ tính Compute ratio khi hai implementation có cùng phạm vi phase; bổ sung regression tests, kiểm tra identity của từng record, cập nhật tài liệu metric và nhật ký AI.
- **Phần kết quả tiếp nhận:** Thêm danh sách `COMPUTE_RATIO_COMPATIBLE_PAIRS`; các cặp baseline V1 chỉ còn `total_ratio`, không xuất `compute_ratio`, paired Compute ratio hoặc biểu đồ Compute ratio. Smoke test kiểm tra các cột này phải null và Total ratio vẫn tồn tại. Artifact validator kiểm tra duy nhất của khóa pair/algorithm/N/configuration/repeat và yêu cầu repeat IDs 1–15 đúng một lần cho từng nhóm; kiểm tra executable size phải là số nguyên dương. Cập nhật `docs/experiments.md` về phase compatibility và sửa mô tả metric ở mục 21.
- **Chỉnh sửa của nhóm:** Nhóm cần rà soát thay đổi analyzer, xác nhận phase contract từ source implementation và giữ nguyên raw benchmark CSV/metadata/log. Không sửa hoặc tái tạo số liệu benchmark thô.
- **Kiểm chứng:** GitHub Actions Debug và Release build/CTest đều PASS trên HEAD PR `6dc7966ac880c3d647c3788a4a0cc968720dc1b5` (workflow runs `51574998576` và `51575031861`). Artifact validator và analyzer smoke được chạy trong CTest; chưa chạy lại analyzer trên sáu CSV chính thức trong môi trường này. Các `speedup.csv` đã lưu được cập nhật để xóa Compute ratio không hợp lệ; raw CSV/metadata/log không thay đổi. Không rerun C++ benchmark vì không thay đổi C++ source hoặc timing boundaries. Chưa chạy sanitizer hoặc Hardware Performance Counters.
- **Commit/issue liên quan:** PR #19; merge commit `2fc73d35d79ae3d57233794500e6f0ec0cb77db8`.

### 23. Dọn dẹp tài liệu review V2 cũ và analysis artifacts có thể tái tạo

- **Thời gian:** 2026-12-24
- **Người sử dụng:** Nguyễn Thị Minh Hằng
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích sử dụng:** Loại bỏ tài liệu review đã lỗi thời và file phân tích sinh tự động không cần lưu trong repository; giữ nguyên dữ liệu benchmark gốc.
- **Tóm tắt Prompt:** Kiểm tra toàn bộ repository, xác định file thừa/không còn được tham chiếu, xóa hai tài liệu review V2 cũ và dọn các analysis artifacts có thể tái tạo.
- **Phần kết quả tiếp nhận:** Xóa `docs/v2_algorithm_review.md`, `docs/v2_option2_implementation_review.md` và 150 file trong `benchmark_analysis/` (biểu đồ PNG, `speedup.csv`, `timing_statistics.csv`). Thêm `benchmark_analysis/` vào `.gitignore`; cập nhật `CONTRIBUTIONS.md` để phân biệt raw benchmark data với analysis output sinh lại bằng script. Giữ nguyên toàn bộ source code, tests, scripts, raw benchmark CSV, metadata JSON và log.
- **Chỉnh sửa của nhóm:** Không thay đổi benchmark measurements hoặc source implementation. Khi cần biểu đồ/bảng phân tích, chạy lại `benchmarks/analyze_benchmark.py` từ CSV gốc trong `benchmarks/results/`.
- **Kiểm chứng:** Đã kiểm tra trên branch cleanup: hai tài liệu V2 không còn, `benchmark_analysis/` không còn file được track; `benchmarks/results/` được giữ nguyên. PR #21 đang chờ CI Debug/Release + CTest; chưa merge vào main tại thời điểm ghi nhật ký.
- **Commit/issue liên quan:** PR #21; cleanup commit `acdda573ec7adc643e2850a7e1de9fcb0ede2b5f`.


### 24. Chuẩn hóa nguồn benchmark chính thức và bổ sung đo marker-buffer

- **Thời gian:** 2026-12-26
- **Người sử dụng:** Nhóm Segmented Sieve
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích sử dụng:** Tách bộ dữ liệu benchmark chính thức ngày 22/12 khỏi các lần chạy 24/12; mở rộng sweep segment size và đo riêng chi phí cấp phát/khởi tạo marker buffer.
- **Tóm tắt Prompt:** Giữ dữ liệu 22/12 làm baseline chính thức, loại dữ liệu 24/12 khỏi phân tích báo cáo nhưng không xóa raw artifacts; bổ sung segment sizes 1, 4, 8, 16, 32, 64, 128 KiB, 1 MiB và 4 MiB; đo allocation riêng và cập nhật analyzer.
- **Phần kết quả tiếp nhận:** Tạo branch `work/a2-benchmark-cleanup-segment-allocation`; thêm `benchmarks/results/RESULTS_POLICY.md`; sao chép CSV/metadata/log baseline 22/12 từ branch `benchmark/final-rerun-20261222`; cập nhật default segment sweep; thêm các trường `marker_alloc_ms`, `marker_init_ms`, `marker_alloc_count`, `marker_reuse_count` vào `SieveResult` và benchmark CSV; cập nhật analyzer để sinh thống kê/biểu đồ allocation và initialization.
- **Lưu ý kiểm chứng:** `marker_alloc_ms` đo thời gian bên trong `vector::reserve()`; `marker_init_ms` đo `vector::resize(..., 0)`. Với V3-P, hai thời lượng là tổng worker operation time, không phải wall-clock latency. Cache-P cấp phát buffer trước vòng OpenMP và reuse theo worker; số buffer cấp phát phản ánh requested workers, còn reuse count dùng actual team size. `resize` và `reserve` không tách tuyệt đối chi phí allocator với page commitment trên mọi OS. Các thao tác `std::fill` để reset buffer ở mỗi segment của Cache vẫn nằm trong Compute và chưa được đo thành metric riêng. Chưa chạy build, CTest hoặc benchmark trên máy Windows của nhóm; không có số liệu/biểu đồ mới được tạo. Cần kiểm thử Debug/Release, correctness tests và chạy benchmark thật trước khi dùng kết quả.
- **Commit/issue liên quan:** Branch `work/a2-benchmark-cleanup-segment-allocation`; các commit được ghi trong Git history của branch.



### 25. Điều chỉnh artifact validator cho baseline benchmark lịch sử

- **Thời gian:** 2026-12-26
- **Người sử dụng:** Nhóm Segmented Sieve
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích sử dụng:** Khắc phục lỗi CTest `BenchmarkArtifactTriplets` do metadata baseline ngày 22/12 không có hai trường executable provenance được bổ sung ở schema mới.
- **Tóm tắt Prompt:** Giữ nguyên CSV/metadata/log baseline 22/12; chỉ tạo ngoại lệ validator cho đúng artifact lịch sử, không nới lỏng kiểm tra các benchmark mới.
- **Phần kết quả tiếp nhận:** Sửa `tests/verify_benchmark_artifacts.py`: chỉ nhận diện ngoại lệ khi CSV có tên `rerun_20261222_final.csv` và `commit_hash` đúng bằng `8d9fa921488b4d9abc533416ad0cc7a2280db9a6`. Với đúng baseline này, validator không bắt buộc `executable_sha256` và `executable_size_bytes`; nếu một trong hai trường hiện diện thì vẫn kiểm tra định dạng/giá trị. Tất cả artifact khác vẫn bắt buộc đủ hai trường.
- **Lưu ý kiểm chứng:** Không sửa hoặc tái tạo dữ liệu lịch sử và không điền hash/kích thước executable suy đoán. Commit thay đổi validator: `6fefe605af6672532685b6ee18c79e858d53b26c`. Cần pull commit về máy, chạy lại toàn bộ CTest (không loại trừ test nào) và xác nhận `BenchmarkArtifactTriplets` PASS. Chưa có kết quả kiểm chứng sau thay đổi tại thời điểm ghi mục này.


### 26. Khắc phục CI: metadata timestamp và benchmark log triplets

- **Thời gian:** 2026-12-26
- **Người sử dụng:** Nhóm Segmented Sieve
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích sử dụng:** Sửa hai lỗi CTest trên GitHub Actions Debug/Release trong PR #28.
- **Tóm tắt Prompt:** Bổ sung validation ISO-8601 có timezone cho metadata benchmark và phục hồi các log gốc tương ứng với 9 CSV segment sweep ngày 26/12.
- **Phần kết quả tiếp nhận & Lưu ý kiểm chứng:** Cập nhật `benchmarks/analyze_benchmark.py` để parse `timestamp_utc` bằng `datetime.fromisoformat`, chấp nhận hậu tố `Z` và từ chối timestamp sai định dạng hoặc thiếu timezone. Bổ sung 9 file `.log` nguyên bản từ branch benchmark nguồn vào `benchmarks/results/`, không tạo log giả và không thay đổi CSV/metadata. Cần CI Debug/Release chạy lại toàn bộ CTest; đặc biệt xác nhận `AnalyzerRejectsMalformedMetadata` và `BenchmarkArtifactTriplets` PASS. Chưa có kết quả CI sau commit tại thời điểm ghi mục này.
- **Commit/issue liên quan:** PR #28, branch `integration/segment-allocation-validation`.


### 27. Tổ chức phân tích scheduling, thread scaling và segment-size theo provenance

- **Thời gian:** 2026-12-26
- **Người sử dụng:** Nhóm Segmented Sieve
- **Công cụ/mô hình:** ChatGPT – GPT-6
- **Mục đích sử dụng:** Xây dựng pipeline phân tích các benchmark scheduling, thread scaling và segment-size theo đúng phạm vi dữ liệu đã thống nhất.
- **Tóm tắt Prompt:** Chỉ dùng V2 baseline, scheduling và thread scaling ngày 22/12; ghép segment-size ngày 22/12 với các segment bổ sung ngày 26/12; tuyệt đối loại ngày 24/12.
- **Phần kết quả tiếp nhận:** Thêm `benchmarks/analysis/analyze_campaign_comparison.py`, `plot_campaign_comparison.py` và tài liệu `campaign_comparison/README.md`. Sao chép CSV, log và metadata gốc ngày 22/12 vào `benchmarks/results/campaign_20261222/`. Pipeline xuất thống kê Median, Min/Max, Q1/Q3, IQR, Std; tách Init/Compute/I/O/Total; tính speedup/efficiency thread scaling V2 dựa trên baseline V2 một luồng và actual thread count. Segment-size giữ campaign ngày 22/12 và 26/12 thành hai nhóm độc lập, không gộp repetitions.
- **Lưu ý kiểm chứng:** Không sử dụng dữ liệu ngày 24/12. Hai campaign segment-size khác schedule/chunk/provenance nên không được kết luận khác biệt thời gian chỉ do segment size. Không có số liệu mới được tự tạo. Cần chạy script phân tích và plotting trên checkout đầy đủ, kiểm tra output CSV/PNG, sau đó đối chiếu các summary với raw CSV. CI Debug/Release không thay thế việc chạy pipeline phân tích dữ liệu.
- **Commit/issue liên quan:** PR #29, branch `analysis/scheduling-thread-scaling-segment-merged`.


## 2026-12-26 — Sửa và bổ sung kiểm chứng pipeline phân tích campaign (PR #29)
- **Mục đích sử dụng:** Rà soát lỗi còn sót trong script phân tích/plot sau khi CI C++ báo thành công.
- **Tóm tắt Prompt:** Kiểm tra toàn bộ pipeline V2 scheduling, thread scaling và segment-size; sửa lỗi cú pháp, baseline lookup và tăng kiểm chứng dữ liệu.
- **Phần kết quả tiếp nhận & Lưu ý kiểm chứng:** Sửa literal `\\n` còn sót trong hai script; sửa khóa tra cứu baseline 1-thread từ chuỗi `"1"` thành số nguyên `1`; bổ sung kiểm tra repeat index đủ 1..15 và không trùng; thêm bước `py_compile`, chạy analyzer và plotting vào CI. Chỉ coi pipeline được xác nhận khi CI mới chạy qua bước này. Không tạo số liệu benchmark mới; dữ liệu 24/12 vẫn bị loại trừ.


### A1 – Rà soát PR và chuẩn hóa kiểm chứng
- **Mục đích sử dụng:** Tách A1 khỏi các artifact A2 bị lẫn trong PR #24 và tăng độ độc lập của kiểm chứng số học.
- **Tóm tắt Prompt:** Rà soát mergeability, diff, source, tests, benchmark, metadata và CI; tích hợp A1 trên nhánh mới từ main.
- **Kết quả tiếp nhận & Lưu ý kiểm chứng:** Benchmark dùng Kahan `long double` làm oracle độc lập thay vì Seq warm-up; làm rõ timing contract. Phải chạy lại CI Debug/Release, CTest và benchmark trước khi dùng số liệu mới; các kết quả benchmark cũ vẫn thuộc executable hash cũ.
