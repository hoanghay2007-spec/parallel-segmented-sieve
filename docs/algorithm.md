# Đặc tả thuật toán Segmented Sieve

## 1. Phạm vi

Đặc tả nền tảng cho V3-S và V3-P; chưa thay thế mã nguồn hoặc kiểm thử.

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

## 4. Base primes

Sinh prime đến `L=floor(sqrt(N))`, không phải đến N. Tránh overflow khi
kiểm tra bình phương: thay `p*p <= N` bằng `p <= N/p` khi phù hợp.

## 5. Quy ước segment

Dùng khoảng nửa mở `[low, high)`: low được tính, high không được tính.
Segment liên tiếp không chồng lấn và phủ hết miền cần xử lý. Segment
cuối có thể ngắn hơn.

Nếu dùng odd-only representation, xử lý số 2 riêng và ghi rõ ánh xạ chỉ
số marker sang giá trị số học.

## 6. First multiple

Với base prime p, bội đầu tiên cần đánh dấu trong segment không nhỏ hơn
`p*p` và `low`: \[
start=`\max`{=tex}(p\^2,`\lceil `{=tex}low/p`\rceil `{=tex}p) \] Cần
tính ceiling division an toàn, tránh overflow. Odd-only cần điều chỉnh
bội đầu tiên về số lẻ phù hợp; không dùng nguyên xi phép ánh xạ của
marker đầy đủ.

## 7. Pseudocode

### Sinh base primes

``` text
generate_base_primes(N):
    limit = floor_sqrt(N)
    sieve các số trong [2, limit]
    return primes
```

### Đánh dấu một segment

``` text
mark_segment(low, high, base_primes):
    tạo marker cho [low, high)
    for p in base_primes:
        tìm first multiple hợp lệ
        đánh dấu các bội trong segment
    loại 0 và 1 nếu hiện diện
    return marker
```

### V3-S

``` text
segmented_sieve_serial(N):
    base_primes = generate_base_primes(N)
    for mỗi segment liên tiếp:
        marker = mark_segment(segment, base_primes)
        đếm hoặc thu thập prime
    return result
```

### V3-P

``` text
segmented_sieve_parallel(N):
    base_primes = generate_base_primes(N)
    tạo các segment độc lập
    parallel for mỗi segment:
        worker dùng marker riêng
        mark_segment(segment, base_primes)
        tạo kết quả cục bộ
    combine kết quả theo thứ tự segment
    return result
```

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
