# Đặc tả thuật toán và ánh xạ implementation

## 1. Interface và giới hạn

Các entry points:
- V1: `sequential_sieve` — `src/sequential/sequential_sieve.cpp`
- V2: `openmp_sieve` — `src/openmp/openmp_sieve.cpp`
- V3-S/V3-P: `segmented_sieve_serial`, `segmented_sieve_omp` — `src/segmented/segmented_sieve.cpp`
- Cache-S/Cache-P: `segmented_sieve_cache_serial`, `segmented_sieve_cache_omp` — `src/segmented/cache_opt.cpp`

`Limit` là uint64_t nhưng `Prime` là uint32_t; hiện implementation từ chối N lớn hơn `UINT32_MAX`. Không hiểu Limit rộng hơn là toàn bộ miền đầu vào được hỗ trợ.

## 2. Odd-only representation

Trong V1, V2, V3 và Cache, số 2 được xử lý riêng. Marker index (i) đại diện:

\[
value(i)=2i+3
\]

Với segment chỉ số ([begin,end)), miền số học tương ứng là:

\[
[2begin+3,\;2end+3)
\]

Mỗi phần tử marker tương ứng một số lẻ, nên `segment_bytes` là số byte marker (với uint8_t là số odd candidates), không phải số nguyên liên tiếp trong miền số học.

## 3. Base Primes

V3/Cache gọi `generate_base_primes(N)`; hàm tự tính (L=\lfloor\sqrt N\rfloor) và trả các prime đến L. V2 tự sinh odd base primes đến `integer_sqrt(N)`. Sinh base primes thuộc Init, không thuộc Compute.

## 4. Công thức đánh dấu trong segment

Với base prime lẻ (p), segment số học ([low,high)), bội đầu tiên cần đánh dấu:

\[
first=\max\left(p^2,\;\left\lceil\frac{low}{p}\right\rceil p\right)
\]

Nếu `first` chẵn thì cộng thêm p để chuyển sang bội lẻ kế tiếp. Nếu `first >= high` thì không có bội cần đánh dấu trong segment.

Odd-index tương ứng:

\[
index=(first-low)/2
\]

Các index tiếp theo cách nhau p vị trí, vì các bội lẻ liên tiếp cách nhau (2p) theo giá trị số học nhưng marker chỉ lưu số lẻ.

Không đánh dấu p vì `first >= p*p`. p=2 bị bỏ qua trong vòng đánh dấu odd-only.

Implementation V3 tính ceiling bằng `(low + p - 1) / p * p`; Cache tính remainder để làm tròn lên. Với giới hạn N hiện tại <= UINT32_MAX, các trung gian này không gần giới hạn uint64_t. Nếu mở rộng kiểu N, phải thay bằng phép chia ceiling tránh overflow.

## 5. V1 – Sequential Sieve

- Init: cấp phát và zero marker odd-only.
- Compute: đánh dấu từ p² với stride p trong index space; đếm hoặc thu thập.
- 2 được thêm riêng khi N>=2.
- Prime output theo thứ tự tăng dần.

## 6. V2 – OpenMP Base Sieve

V2 duyệt lần lượt từng odd base prime. Với mỗi p, OpenMP worksharing phân phối các vị trí bội lẻ bắt đầu tại p²; mỗi iteration ghi một index duy nhất. Implicit barrier cuối mỗi `omp for` hoàn tất việc đánh dấu p trước khi sang p tiếp theo. Vì vậy không có hai prime loop chạy đồng thời ghi marker; không suy ra race chỉ từ việc các p khác nhau có thể đánh dấu cùng một composite.

CountOnly dùng reduction. CollectPrimes dùng vector riêng từng thread, sau đó merge theo thread order; loop thu thập dùng static scheduling nên các dải index tăng dần được ghép theo thứ tự. Actual team size lấy trong parallel region; nếu N<2 không tạo region và kết quả mặc định 1.

## 7. V3-S/V3-P

V3 tạo Base Primes một lần, tạo segment index không chồng lấn và xử lý từng segment bằng marker cục bộ mới. V3-P dùng OpenMP static/dynamic schedule trên segment; base primes chỉ đọc; mỗi iteration ghi vào slot kết quả riêng của segment. Merge count/prime list sau parallel region, theo thứ tự segment.

## 8. Cache-S/Cache-P

Cache-S cấp phát một marker buffer và tái sử dụng cho tất cả segment; mỗi segment chỉ fill phần length đang dùng trước khi đánh dấu.

Cache-P cấp phát buffer riêng cho mỗi thread trong Init; thread lấy buffer bằng `omp_get_thread_num()` và tái sử dụng qua các segment được schedule cho thread đó. Base Primes dùng chung read-only. Bộ đếm riêng theo thread được cộng sau parallel region. Với CollectPrimes, mỗi segment có vector riêng và merge theo thứ tự segment.

`alignas(64)` trên thread counter là giả định tối ưu theo cache line 64 byte, không phải bảo đảm portable rằng cache line của mọi CPU đúng 64 byte. Chưa có hardware counters thì không kết luận cache miss giảm.

## 9. Edge cases và giới hạn

- N<2: count=0, không tạo parallel region.
- N=2: chỉ có prime 2; segmented odd_count=0.
- N=3: odd-only có một candidate là 3.
- Perfect square p²: p được đánh dấu từ p².
- Segment cuối: xử lý end ngắn hơn segment_bytes.
- Segment size nhỏ: vẫn phải dương; mỗi segment có ít nhất một candidate khi còn dữ liệu.
- Threads > segments: một số thread không nhận iteration; actual_threads phản ánh team tạo ra, không phải số worker có việc.
- N>UINT32_MAX: bị từ chối theo kiểu Prime hiện tại.

## 10. Độ phức tạp và giới hạn diễn giải

Sieve of Eratosthenes có độ phức tạp thời gian (O(N\log\log N)) và bộ nhớ (O(N)); odd-only giảm gần một nửa candidate. Segmentation giảm marker working set xuống cỡ segment, nhưng vẫn giữ Base Primes và output. Cache-P có chi phí marker buffer theo số thread. Không kết luận Cache-P nhanh hơn V3-P nếu chưa có benchmark cùng điều kiện.
