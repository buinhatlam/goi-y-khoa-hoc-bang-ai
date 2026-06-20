# Tích hợp Gemini API cho SkillPath AI

Bản này đã hỗ trợ Gemini thông qua lớp tương thích OpenAI của Gemini API. Dự án vẫn dùng thư viện `openai`, nhưng endpoint được đổi sang Gemini nên không cần cài thêm thư viện Google.

## 1. Lấy Gemini API key

1. Vào Google AI Studio.
2. Tạo API key mới.
3. Copy key, không gửi cho người khác và không đưa lên GitHub.

## 2. Tạo file `.env`

Trong thư mục gốc dự án, tạo file tên đúng là:

```text
.env
```

Nội dung:

```env
AI_PROVIDER=gemini
GEMINI_API_KEY=key_gemini_cua_ban
GEMINI_MODEL=gemini-2.5-flash
GEMINI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
```

File `.env.example` chỉ là file mẫu, app không dùng key thật từ file này.

## 3. Chạy lại app

```bash
pip install -r requirements.txt
python app.py
```

Mở link kiểm tra:

```text
http://127.0.0.1:5000/api/real-ai/status
```

Nếu đúng sẽ thấy:

```json
{
  "enabled": true,
  "provider": "Gemini",
  "model": "gemini-2.5-flash"
}
```

## 4. Cơ chế dự phòng

Nếu Gemini lỗi, hết quota hoặc key sai, hệ thống không bị sập. App sẽ tự dùng AI nội bộ để tiếp tục trả lời, đồng thời hiển thị lỗi trong khung chat.

## 5. Quay lại OpenAI nếu cần

Đổi file `.env` thành:

```env
AI_PROVIDER=openai
OPENAI_API_KEY=key_openai_cua_ban
OPENAI_MODEL=gpt-4o-mini
```
