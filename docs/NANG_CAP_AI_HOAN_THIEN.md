# Nâng cấp hoàn thiện hệ thống gợi ý khóa học bằng AI

## 1. Các chức năng đã bổ sung

1. AI Learning Analysis: phân tích hồ sơ, mục tiêu nghề nghiệp, kỹ năng đã có, kỹ năng còn thiếu và mức sẵn sàng.
2. Recommendation Engine có giải thích: AI không chỉ đưa khóa học mà còn nêu rõ lý do gợi ý.
3. Entry Quiz: tạo quiz đầu vào, chấm điểm và cập nhật trình độ người học.
4. My AI Plan: tạo lộ trình học cá nhân hóa theo tuần.
5. AI Mentor: gợi ý bài học nên học hôm nay dựa trên tiến độ hiện tại.
6. Teacher Studio nâng cấp: tạo khóa học, nhập ảnh, mô tả, tags, outcomes, chương học, quiz.
7. Admin Analytics: thống kê khóa học, tiến độ, top khóa học.
8. AI Weights: Admin cấu hình trọng số thuật toán AI.
9. Recommendation History: lưu lịch sử gợi ý và tính tỷ lệ đăng ký theo gợi ý.
10. Certificate Verification: chứng chỉ có mã xác thực và trang kiểm tra.

## 2. Thuật toán AI Recommendation

Hệ thống sử dụng Content-based Recommendation kết hợp rule scoring. Điểm AI được tính từ các yếu tố:

| Yếu tố | Ý nghĩa |
|---|---|
| semantic | Độ tương đồng giữa hồ sơ người học và nội dung khóa học |
| category | Khóa học có cùng lĩnh vực với người học hay không |
| level | Mức phù hợp giữa trình độ người học và cấp độ khóa học |
| rating | Đánh giá trung bình của khóa học |
| popularity | Độ phổ biến dựa trên số học viên |
| skillMatch | Mức trùng khớp giữa kỹ năng/sở thích và tags khóa học |

Admin có thể chỉnh trọng số các yếu tố này trong màn hình Admin Control.

## 3. Hướng nâng cấp database

Ứng dụng vẫn đọc/ghi JSON để dễ chạy demo. Tuy nhiên dự án đã có file SQLite export:

```bash
python tools/export_to_sqlite.py
```

Kết quả sinh ra:

```text
data/skillpath.sqlite
```

Khi trình bày báo cáo, có thể nêu hướng phát triển tiếp theo là chuyển hẳn data layer từ JSON sang SQLite/PostgreSQL bằng SQLAlchemy.
