# Đặc tả thuật toán Segmented Sieve

## 1. Phạm vi

Đặc tả nền tảng cho V3-S, V3-P, Cache-S và Cache-P; chưa thay thế
mã nguồn hoặc kiểm thử.

## 2. Sieve of Eratosthenes

Khởi tạo các số từ 2 đến N là ứng viên prime. Với mỗi p chưa bị đánh dấu
và `p*p <= N`, đánh dấu các bội của p bắt đầu từ `p*p`. Các giá trị còn
lại là prime.

Chỉ cần xét p đến `floor(sqrt(N))`: mọi hợp số x có ít nhất một ước
nguyên tố không vượt quá `sqrt(x)`. Độ phức tạp thời gian thường là
`O(N log log N)`, bộ nhớ `O(N)`.

## 3. Segmented Sieve

Chia `[2, N+1)` thành các segment nhỏ. Với từng segment: 1. Tạo marker
cục bộ. 2. Dùng base primes đến `floor(sqrt(N))` để đánh dấu hợp số. 3.
Đếm hoặc thu thập các giá trị còn lại. 4. Chuyển sang segment tiếp theo.

Cách này giảm marker working set đang hoạt động và có thể cải thiện
cache locality; không đảm bảo nhanh hơn trong mọi cấu hình.

Trong implementation này, marker sử dụng odd-only representation:
chỉ lưu các số lẻ từ 3 trở đi. Số 2 được xử lý riêng.

Cách biểu diễn này giảm gần một nửa số phần tử marker so với cách lưu
cả số chẵn và số lẻ. Tuy nhiên, việc tính first multiple và ánh xạ
index phải tuân theo miền số lẻ.

## 4. Base primes

Sinh prime đến `L=floor(sqrt(N))`, không phải đến N. Tránh overflow khi
kiểm tra bình phương: thay `p*p <= N` bằng `p <= N/p` khi phù hợp.

## 5. Quy ước segment

Dùng khoảng nửa mở `[low, high)`: low được tính, high không được tính.
Segment liên tiếp không chồng lấn và phủ hết miền cần xử lý. Segment
cuối có thể ngắn hơn.

Implementation sử dụng odd-only representation:

- Số 2 được xử lý riêng.
- Marker index i ánh xạ đến số lẻ value(i) = 2*i + 3.
- Chỉ số marker tương ứng với số lẻ x là index(x) = (x - 3)/2.
- Với giới hạn N >= 3, số ứng viên lẻ từ 3 đến N là
  (N - 1)/2.

segment_bytes biểu thị dung lượng marker theo byte, không phải độ dài
miền số học của segment.

## 6. First multiple

Với base prime lẻ p, bội đầu tiên cần đánh dấu trong segment phải
không nhỏ hơn cả p*p và low:

\[
m = \max\left(p^2,\left\lceil\frac{low}{p}\right\rceil p\right)
\]

Trong odd-only representation:

1. Nếu m là số chẵn, tăng m thêm p để chuyển đến bội lẻ tiếp theo.
2. Đánh dấu từ m với bước nhảy 2*p.
3. Không đánh dấu chính p khi p nằm trong segment.
4. Bỏ qua p = 2 vì marker chỉ chứa số lẻ.

Cần tính ceiling division và các phép nhân/cộng an toàn, tránh integer
overflow. Có thể dùng phép chia và phần dư thay cho biểu thức
(low + p - 1)/p khi cần tránh overflow.

## 7. Pseudocode

### Sinh base primes

generate_base_primes(N):
    limit = floor_sqrt(N)
    sieve các số trong [2, limit]
    return primes

### Đánh dấu một segment

mark_segment(low, high, base_primes):
    xác định các số lẻ thuộc [low, high)
    tạo marker cho các số lẻ đó
    for p in base_primes:
        bỏ qua p = 2
        tìm first multiple lẻ hợp lệ, không nhỏ hơn p*p
        đánh dấu các bội với bước nhảy 2*p
    return marker

### V3-S

segmented_sieve_serial(N):
    base_primes = generate_base_primes(N)
    for mỗi segment liên tiếp:
        marker = mark_segment(segment, base_primes)
        đếm hoặc thu thập prime
    return result

### V3-P

segmented_sieve_parallel(N):
    base_primes = generate_base_primes(N)
    tạo các segment độc lập
    parallel for mỗi segment:
        worker dùng marker riêng
        mark_segment(segment, base_primes)
        tạo kết quả cục bộ
    combine kết quả theo thứ tự segment
    return result


## 8. Edge cases

-   N = 0, 1, 2, 3.
-   Segment chứa 0 hoặc 1.
-   N là số chính phương của prime.
-   N nằm ngay biên segment.
-   Segment cuối ngắn.
-   Segment size rất nhỏ.
-   Threads nhiều hơn số segment.
-   N vượt miền kiểu `Prime`.

Nếu `Prime=uint32_t`, phải kiểm tra giới hạn N tương thích; `Limit` rộng
hơn không có nghĩa toàn bộ `uint64_t` được hỗ trợ.

## 9. Hiệu năng

Segmented sieve có thêm chi phí quản lý segment và thu thập kết quả.
Marker giảm theo segment size, nhưng base primes và output vẫn cần bộ
nhớ. Hiệu năng còn phụ thuộc allocation, scheduling overhead, marker
representation và cache. Không kết luận segment lớn hơn luôn nhanh hơn.

## 10. Cache-oriented variants

Cache-S và Cache-P sử dụng cùng nguyên tắc đánh dấu của Segmented
Sieve, nhưng thay đổi vòng đời của marker buffer.

### Cache-S

- Sử dụng một marker buffer.
- Tái sử dụng buffer qua các segment.
- Reset trạng thái marker trước khi xử lý segment tiếp theo.
- Xử lý tuần tự và tích lũy count hoặc prime output.

### Cache-P

- Mỗi OpenMP worker sở hữu một marker buffer riêng.
- Tái sử dụng buffer đó qua các segment được phân công.
- Base primes được chia sẻ ở chế độ chỉ đọc.
- Kết quả cục bộ được tổng hợp sau khi xử lý.

### Mục tiêu tối ưu

Việc tái sử dụng marker buffer nhằm giảm chi phí cấp phát bộ nhớ
lặp lại và duy trì working set có kích thước phù hợp với cấu hình
segment.

Không mặc định kết luận Cache-S hoặc Cache-P giảm cache miss hay
nhanh hơn V3-S/V3-P. Cần kiểm chứng bằng benchmark và hardware
performance counters nếu muốn đưa ra kết luận về cache behavior.