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