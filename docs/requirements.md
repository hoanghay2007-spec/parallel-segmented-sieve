# Yêu cầu kỹ thuật và tiêu chí nghiệm thu

> Phạm vi: BTL Lập trình tính toán song song -- Chủ đề 3: Sàng số nguyên
> tố phân đoạn (Segmented Sieve). Đề BTL là căn cứ ưu tiên nếu có khác
> biệt.

## 1. Mục tiêu

Tìm các số nguyên tố không vượt quá N bằng segmented sieve. So sánh
phiên bản cơ sở với phiên bản phân đoạn; khảo sát segment size, phân
hoạch công việc và ảnh hưởng cache.

## 2. Các phiên bản

  -----------------------------------------------------------------------
  Mã                      Phiên bản               Mục đích
  ----------------------- ----------------------- -----------------------
  V1                      Sequential Sieve        Baseline tuần tự

  V2                      OpenMP Sieve            Đánh giá OpenMP trên
                                                  sàng cơ sở

  V3-S                    Serial Segmented Sieve  Đánh giá tác động phân
                                                  đoạn

  V3-P                    Parallel Segmented      Đánh giá song song hóa
                          Sieve                   segmented sieve
  -----------------------------------------------------------------------

So sánh V1/V2, V1/V3-S, V3-S/V3-P và V1/V3-P; phải giải thích đúng ý
nghĩa của từng phép so sánh.

## 3. Yêu cầu chức năng

-   Đầu vào là N và cấu hình chạy.
-   Đầu ra là số lượng prime; tùy `OutputMode` có thể thu thập danh
    sách.
-   Danh sách prime phải tăng dần, không trùng.
-   V3-S và V3-P phải khớp phiên bản tham chiếu.
-   Quy ước segment hiện tại là khoảng nửa mở `[low, high)`.
-   `segment_bytes` là dung lượng buffer đánh dấu, không phải độ rộng
    miền số học.

## 4. Yêu cầu song song

-   Phân tích PCAM: Partitioning, Communication, Agglomeration, Mapping.
-   Có phiên bản tuần tự và song song.
-   Phân tích load balancing và chi phí đồng bộ.
-   Kiểm tra race condition, false sharing, deadlock.
-   Base primes được chia sẻ chỉ đọc sau khởi tạo; các thread không ghi
    chung marker.
-   Không bỏ barrier hoặc dùng `nowait` nếu chưa chứng minh an toàn.

## 5. Yêu cầu thực nghiệm

Theo đề BTL: - Ít nhất 03 kích thước dữ liệu, có một kích thước đủ
lớn. - Mỗi cấu hình chạy ít nhất 05 lần. - Báo cáo median và độ phân tán
bằng min-max, IQR hoặc standard deviation. - Ghi CPU/GPU (nếu có), số
lõi, RAM, OS, compiler, flags và phiên bản thư viện. - Có thể tách thời
gian compute, initialization và I/O.

Quy ước nhóm: - Tách `Init`, `Compute`, `I/O`, `Total`, định nghĩa rõ
ranh giới. - Không đưa I/O vào compute khi tính speedup nếu phạm vi đo
không tương đương. - Lưu dữ liệu thô CSV/JSON; chỉ vẽ từ dữ liệu chạy
thật. - Ghi N, threads, segment size, schedule, chunk size và output
mode.

## 6. Chỉ số

Với cùng N, output mode và timing scope: \[
S(P)=T\_{baseline}/T_P,`\qquad `{=tex}E(P)=S(P)/P \] Dùng V3-S làm
baseline khi đánh giá tác động song song hóa V3-P; dùng V1 khi đánh giá
tác động tổng thể. Không trộn phạm vi timing.

## 7. Deliverables

-   [ ] Git history có ý nghĩa; mỗi thành viên dùng tài khoản riêng.
-   [ ] Mã nguồn tuần tự và song song.
-   [ ] Script build/run.
-   [ ] Bộ test và dữ liệu mẫu nhỏ.
-   [ ] README tái lập.
-   [ ] Báo cáo PDF/Word và slide.
-   [ ] CSV/JSON và script biểu đồ.
-   [ ] AI_USAGE.md.
-   [ ] CONTRIBUTIONS.md.

## 8. Tiêu chí nghiệm thu

Module chỉ hoàn thành khi có interface, build thành công, correctness
được kiểm chứng, không còn lỗi truy cập ngoài biên/race/tài nguyên đã
biết, có commit phù hợp và thay đổi interface đã được review.
