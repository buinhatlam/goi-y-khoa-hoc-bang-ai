# SkillPath AI Python Flask

## Mô tả
Đây là phiên bản Python Flask của đề tài **Hệ thống gợi ý khóa học bằng AI**.

Hệ thống gồm:
- Đăng nhập / đăng ký riêng
- Phân quyền Student / Teacher / Admin
- AI Assistant
- AI Onboarding
- My AI Plan
- Gợi ý khóa học
- Skill Gap Analysis
- AI Action Assistant
- AI chấm câu trả lời tự luận
- Teacher Studio
- Admin Control Center
- AI Smart Report

## Công nghệ
- Python Flask
- HTML/CSS/JavaScript
- JSON database

## Cách cài đặt

### Bước 1: Cài Python
Cài Python 3.10 trở lên.

### Bước 2: Mở terminal trong thư mục dự án

```bash
cd skillpath_ai_python_flask
```

### Bước 3: Cài thư viện

```bash
pip install -r requirements.txt
```

### Bước 4: Chạy web

```bash
python app.py
```

Sau đó mở trình duyệt:

```text
http://localhost:5000
```

## Tài khoản demo

| Vai trò | Email | Mật khẩu |
|---|---|---|
| Người học | student@demo.com | 123456 |
| Giảng viên | teacher@demo.com | 123456 |
| Admin | admin@demo.com | 123456 |

## Luồng demo tốt nhất
1. Đăng nhập Người học.
2. Vào AI Onboarding.
3. Hoàn tất để AI tạo My AI Plan.
4. Hỏi AI: "Tôi nên học gì?"
5. Bấm Lưu vào My AI Plan.
6. Vào Đang học, thử AI chấm tự luận.
7. Đăng nhập Giảng viên, vào Teacher Studio.
8. Thêm chương/quiz cho khóa học.
9. Đăng nhập Admin, vào Admin Control Center.
10. Xem AI Smart Report.

## Vì sao dùng Python?
Python phù hợp với đề tài AI vì có hệ sinh thái mạnh về xử lý dữ liệu, machine learning và recommendation system. Flask giúp xây dựng backend web đơn giản, dễ hiểu và phù hợp để demo đồ án.


## Professional Upgrade

Bản này đã nâng cấp thêm: mã hóa mật khẩu, Learning Room, hoàn thành bài học, quiz thật, chứng chỉ hoàn thành, AI gợi ý khóa liên quan, Admin xuất CSV và file deploy Render. Xem `docs/NANG_CAP_PROFESSIONAL.md`.


## Real Platform Upgrade

Bản mới đã nâng cấp thêm Dashboard theo vai trò, Notifications, Learning Notes, Course Reviews, Audit Logs và System Settings để hệ thống nhìn giống nền tảng E-learning thật hơn. Xem `docs/REAL_PLATFORM_UPGRADE.md`.

## Tích hợp AI thật bằng OpenAI

Bản này đã được thêm lớp tích hợp AI thật cho:

- AI Assistant trả lời tự nhiên hơn.
- My AI Plan có nút **Tạo lộ trình bằng AI thật**.
- Hệ thống tự fallback về AI nội bộ nếu chưa có API key hoặc chưa cài thư viện OpenAI.

### Cách bật AI thật

1. Sao chép file `.env.example` thành `.env`.
2. Mở file `.env` và điền API key:

```env
OPENAI_API_KEY=sk-your_api_key_here
OPENAI_MODEL=gpt-4o-mini
```

3. Cài thư viện:

```bash
pip install -r requirements.txt
```

4. Chạy lại web:

```bash
python app.py
```

Khi đã cấu hình đúng, trong AI Assistant sẽ hiển thị trạng thái dùng AI thật. Nếu chưa cấu hình, hệ thống vẫn chạy bình thường bằng Recommendation Engine nội bộ.

### Cách trình bày khi bảo vệ

Có thể nói: hệ thống sử dụng kết hợp **Recommendation Engine nội bộ** để tính điểm khóa học phù hợp và **AI ngôn ngữ lớn** để giải thích, tư vấn, tạo lộ trình học 8 tuần cho từng người học.


## Tích hợp Gemini API

Dự án đã hỗ trợ Gemini làm AI thật. Tạo file `.env` trong thư mục gốc:

```env
AI_PROVIDER=gemini
GEMINI_API_KEY=key_gemini_cua_ban
GEMINI_MODEL=gemini-2.5-flash
GEMINI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
```

Kiểm tra trạng thái tại:

```text
http://127.0.0.1:5000/api/real-ai/status
```

Xem hướng dẫn chi tiết trong `docs/TICH_HOP_GEMINI_AI.md`.
