# Yêu cầu kỹ thuật và tiêu chí nghiệm thu

> Phạm vi: BTL Lập trình tính toán song song — Chủ đề 3: Sàng số nguyên tố phân đoạn (Segmented Sieve). Đề BTL là căn cứ ưu tiên nếu có khác biệt.

## 1. Mục tiêu

Tìm các số nguyên tố không vượt quá N bằng Segmented Sieve. So sánh phiên bản cơ sở với phiên bản phân đoạn; khảo sát segment size, phân hoạch công việc và ảnh hưởng của cache.

## 2. Các phiên bản

| Mã | Phiên bản | Mục đích |
|---|---|---|
| V1 | Sequential Sieve | Baseline tuần tự |
| V2 | OpenMP Sieve | Đánh giá OpenMP trên sàng cơ sở |
| V2-Domain | Domain-partitioned OpenMP Sieve | Cải thiện V2 bằng phân hoạch miền odd-only |
| V3-S | Serial Segmented Sieve | Đánh giá tác động phân đoạn |
| V3-P | Parallel Segmented Sieve | Đánh giá song song hóa Segmented Sieve |
| Cache-S | Cache-oriented Serial Segmented Sieve | Biến thể khảo sát bổ sung: tái sử dụng marker buffer và working set ở bản tuần tự |
| Cache-P | Cache-oriented Parallel Segmented Sieve | Biến thể khảo sát bổ sung: tái sử dụng marker buffer và working set ở bản song song |

Cache-S và Cache-P là các biến thể mở rộng phục vụ khảo sát cache-oriented; chúng không thay thế bốn phiên bản V1, V2, V3-S và V3-P trong phạm vi so sánh cốt lõi.

Các phép so sánh chính:
- V1/V2: ảnh hưởng của OpenMP trên sàng cơ sở.
- V1/V2-Domain: ảnh hưởng tổng thể của implementation domain-partitioned.
- V2/V2-Domain: so sánh V2-legacy với V2-Domain trên cùng workload.
- V1/V3-S: ảnh hưởng của phân đoạn khi chạy tuần tự.
- V3-S/V3-P: ảnh hưởng của song song hóa Segmented Sieve.
- V1/V3-P: hiệu quả tổng thể so với baseline tuần tự.

Các phép so sánh bổ sung:
- Cache-S/Cache-P: ảnh hưởng của song song hóa trong hai biến thể cache-oriented.
- V3-S/Cache-S: so sánh hai implementation tuần tự.
- V3-P/Cache-P: so sánh hai implementation song song.

## 3. Yêu cầu chức năng

- Đầu vào là N và cấu hình chạy.
- Đầu ra là số lượng prime; tùy `OutputMode` có thể thu thập danh sách.
- Danh sách prime phải tăng dần, không trùng.
- V3-S và V3-P phải khớp phiên bản tham chiếu.
- Quy ước segment hiện tại là khoảng nửa mở ([low, high)).
- `segment_bytes` là dung lượng buffer đánh dấu, không phải độ rộng miền số học.

## 4. Yêu cầu song song

- Phân tích PCAM: Partitioning, Communication, Agglomeration, Mapping.
- Có phiên bản tuần tự và song song.
- Phân tích load balancing và chi phí đồng bộ.
- Kiểm tra race condition, false sharing và deadlock.
- Base primes được chia sẻ chỉ đọc sau khởi tạo; các thread không ghi chung marker.
- Không bỏ barrier hoặc dùng `nowait` nếu chưa chứng minh an toàn.

## 5. Yêu cầu thực nghiệm

Theo đề BTL:
- Ít nhất 03 kích thước dữ liệu, có một kích thước đủ lớn.
- Mỗi cấu hình chạy ít nhất 05 lần.
- Báo cáo median và độ phân tán bằng min-max, IQR hoặc standard deviation.
- Ghi CPU/GPU (nếu có), số lõi, RAM, OS, compiler, flags và phiên bản thư viện.
- Có thể tách thời gian compute, initialization và I/O.

Quy ước nhóm:
- Tách `Init`, `Compute`, `I/O`, `Total` và định nghĩa rõ ranh giới.
- Không đưa I/O vào Compute khi tính speedup nếu phạm vi đo không tương đương.
- Lưu dữ liệu thô CSV/JSON; chỉ vẽ từ dữ liệu chạy thật.
- Ghi N, threads, segment size, schedule, chunk size và output mode.
- Không kết luận Cache Miss giảm nếu chưa có Hardware Performance Counters phù hợp.

## 6. Chỉ số

Với cùng N, output mode và timing scope:

\[
S(P) = \frac{T_{baseline}}{T_P},
\qquad
E(P) = \frac{S(P)}{P}.
\]

Dùng V3-S làm baseline khi đánh giá tác động song song hóa V3-P; dùng V1 khi đánh giá tác động tổng thể. Chỉ so sánh cùng timing scope, ví dụ Compute/Compute hoặc Total/Total. Với cặp serial/serial hoặc parallel/parallel, báo cáo baseline/candidate ratio; không gọi đó là parallel speedup và không tính parallel efficiency.

## 7. Deliverables

- [ ] Git history có ý nghĩa; mỗi thành viên dùng tài khoản riêng.
- [ ] Mã nguồn tuần tự và song song.
- [ ] Script build/run.
- [ ] Bộ test và dữ liệu mẫu nhỏ.
- [ ] README tái lập.
- [ ] Báo cáo PDF/Word và slide.
- [ ] CSV/JSON và script biểu đồ.
- [ ] AI_USAGE.md.
- [ ] CONTRIBUTIONS.md.

## 8. Tiêu chí nghiệm thu

Module chỉ hoàn thành khi có interface, build thành công, correctness được kiểm chứng, không còn lỗi truy cập ngoài biên/race/tài nguyên đã biết, có commit phù hợp và thay đổi interface đã được review.
