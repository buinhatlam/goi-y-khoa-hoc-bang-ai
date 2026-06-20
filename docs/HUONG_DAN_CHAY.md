# Hướng dẫn chạy SkillPath AI Python Flask

## Cài thư viện

```bash
pip install -r requirements.txt
```

## Chạy server

```bash
python app.py
```

## Mở website

```text
http://localhost:5000
```

## Nếu lỗi Flask chưa được cài

```bash
pip install flask
```

## Nếu cổng 5000 bị chiếm
Mở `app.py`, đổi dòng cuối:

```python
app.run(host="0.0.0.0", port=5000, debug=True)
```

thành:

```python
app.run(host="0.0.0.0", port=8000, debug=True)
```
