# Hướng dẫn tích hợp AI thật vào SkillPath AI

## 1. Mục tiêu nâng cấp

Dự án ban đầu đã có AI nội bộ gồm Content-based Recommendation, Skill Gap Analysis và Rule-based Assistant. Bản nâng cấp này bổ sung thêm OpenAI để hệ thống trả lời tự nhiên hơn và tạo lộ trình học cá nhân hóa 8 tuần.

## 2. Các file đã chỉnh

| File | Nội dung chỉnh |
|---|---|
| `app.py` | Thêm cấu hình `.env`, OpenAI client, hàm gọi AI thật, fallback AI nội bộ |
| `requirements.txt` | Thêm `openai`, `python-dotenv` |
| `.env.example` | Mẫu cấu hình API key |
| `templates/index.html` | Thêm nút tạo lộ trình bằng AI thật |
| `static/app.js` | Gọi API tạo plan bằng AI thật và hiển thị trạng thái AI |
| `static/style.css` | Thêm style nút nổi bật |

## 3. Cách bật AI thật

Tạo file `.env` trong thư mục gốc dự án:

```env
OPENAI_API_KEY=sk-your_api_key_here
OPENAI_MODEL=gpt-4o-mini
```

Sau đó chạy:

```bash
pip install -r requirements.txt
python app.py
```

## 4. Cơ chế hoạt động

```text
Người dùng nhập câu hỏi
→ Flask nhận request
→ Recommendation Engine nội bộ phân tích hồ sơ + khóa học
→ Nếu có OPENAI_API_KEY: gửi ngữ cảnh sang OpenAI
→ OpenAI trả lời bằng tiếng Việt
→ Nếu lỗi hoặc chưa có key: dùng câu trả lời AI nội bộ
```

## 5. Điểm hay khi demo

1. Demo không có API key vẫn chạy ổn.
2. Có API key thì chatbot trả lời tự nhiên hơn.
3. My AI Plan có thể tạo bằng AI thật.
4. Phần gợi ý khóa học vẫn dựa trên thuật toán nội bộ nên bài không bị phụ thuộc hoàn toàn vào API bên ngoài.
