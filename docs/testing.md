# Kế hoạch kiểm thử

## 1. Mục tiêu

Kiểm chứng V1, V2, V3-S, V3-P; phát hiện lỗi biên, truy cập bộ nhớ sai,
race condition và khác biệt output mode. Bộ test chính do thành viên
được phân công quản lý.

## 2. Oracle

-   Dùng V1 làm reference.
-   Với N nhỏ/vừa: so sánh toàn bộ danh sách prime.
-   Với N lớn: so sánh count và các tính chất kiểm chứng bổ sung.
-   Không dùng timing để thay correctness test.

## 3. Test cases

  Nhóm               Giá trị/cấu hình        Kỳ vọng
  ------------------ ----------------------- -------------------------------------
  N nhỏ              0, 1                    count = 0
  N nhỏ              2                       chứa 2
  N nhỏ              3                       chứa 2, 3
  Segment boundary   N trước/đúng/sau biên   Không thiếu/lặp
  Last segment       Phần dư ngắn            Không OOB
  Prime square       N = p²                  p² không là prime
  Tiny segment       Segment rất nhỏ         Vòng lặp vẫn tiến triển
  Threads            Threads \> số segment   Kết quả đúng
  CountOnly          Chỉ đếm                 primes rỗng
  CollectPrimes      Thu thập                Danh sách tăng dần, count khớp size

## 4. Kiểm thử segmented

-   V3-S đối chiếu V1.
-   V3-P đối chiếu V3-S và V1.
-   Thử nhiều segment size, số threads, schedule.
-   Kiểm tra segment không chồng lấn và phủ miền.

## 5. Kiểm tra song song

Rà soát race khi ghi marker, ghi container kết quả, scratch buffer dùng
chung, thiếu barrier, worksharing order, false sharing, deadlock, thoát
sớm khỏi parallel region và rò rỉ bộ nhớ.

Dùng sanitizer/công cụ phù hợp nếu môi trường hỗ trợ; không ghi đã chạy
công cụ nếu chưa chạy thật.

GCC/Clang có thể kiểm tra ASan/UBSan bằng build riêng:

```text
-DSANITIZER=address,undefined
```

Build sanitizer không dùng timing smoke làm kết quả hiệu năng.

## 6. Điều kiện trước benchmark

Cấu hình chỉ được benchmark khi build thành công, correctness pass,
không có lỗi runtime đã biết, output khớp oracle và cấu hình được ghi
lại.

## 7. Báo cáo test

Lưu lệnh build/test, compiler/flags, N, segment size, threads, schedule,
pass/fail, log lỗi và commit hash. Không ghi kết quả chưa chạy thành
pass.
