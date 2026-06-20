# SkillPath AI Python Flask - Professional Upgrade

## Các nâng cấp đã thêm

### 1. Bảo mật đăng nhập
- Mật khẩu được mã hóa bằng `werkzeug.security`.
- Hỗ trợ tự chuyển mật khẩu cũ dạng text sang mật khẩu mã hóa khi đăng nhập.
- Tài khoản bị khóa sẽ không đăng nhập được.

### 2. Learning Room
Người học có thể:
- Xem danh sách bài học trong khóa.
- Bấm hoàn thành từng bài.
- Tiến độ tự động cập nhật theo số bài đã hoàn thành.
- Làm quiz khóa học.
- Điểm quiz được lưu vào enrollment.

### 3. Chứng chỉ hoàn thành
Khi tiến độ đạt 100%, người học có thể:
- Mở chứng chỉ.
- In chứng chỉ.
- Xem mã chứng chỉ, tên học viên, tên khóa học, ngày cấp và điểm quiz.

### 4. AI Related Courses
Trang chi tiết khóa học có thêm:
- Khóa học liên quan do AI gợi ý.
- Điểm phù hợp AI.

### 5. Admin Export Report
Admin có thể xuất:
- `users.csv`
- `courses.csv`

### 6. Deploy Ready
Đã thêm:
- `Procfile`
- `render.yaml`
- `.gitignore`
- `gunicorn`

Có thể deploy lên Render.

## Cách chạy local

```bash
pip install -r requirements.txt
python app.py
```

Mở:

```text
http://localhost:5000
```

## Tài khoản demo

| Vai trò | Email | Mật khẩu |
|---|---|---|
| Người học | student@demo.com | 123456 |
| Giảng viên | teacher@demo.com | 123456 |
| Admin | admin@demo.com | 123456 |
