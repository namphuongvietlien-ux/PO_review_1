# Hướng dẫn sử dụng API Key

## Tổng quan

Project này sử dụng **OpenAI API Key** cho:
- GPT để extract dữ liệu từ PDF (`pdf_to_db.py`)

## API Key hiện tại

Project đang sử dụng API key được cấu hình sẵn trong code. API key này sẽ được **tự động sử dụng** cho GPT.

## Cách quản lý API Key

### 1. Sử dụng API Key mặc định (hiện tại)

API key đã được cấu hình sẵn trong `pdf_to_db.py` hoặc `config.py`. Không cần làm gì thêm, hệ thống sẽ tự động sử dụng.

### 2. Thay đổi API Key qua Environment Variable (Khuyến nghị)

Đặt biến môi trường `OPENAI_API_KEY`:

```bash
# Windows PowerShell
$env:OPENAI_API_KEY="your-new-api-key-here"

# Windows CMD
set OPENAI_API_KEY=your-new-api-key-here

# Linux/macOS
export OPENAI_API_KEY="your-new-api-key-here"
```

Sau đó restart ứng dụng. Hệ thống sẽ tự động sử dụng API key từ environment variable.

### 3. Thay đổi API Key trong code

Chỉnh sửa file `config.py` (hoặc `pdf_to_db.py` nếu không có `config.py`):

```python
OPENAI_API_KEY = "your-new-api-key-here"
```

## Kiểm tra API Key đang sử dụng

Chạy script test:

```python
from pdf_to_db import OPENAI_API_KEY
print(f"API Key đang sử dụng: {OPENAI_API_KEY[:10]}...")
```

Hoặc kiểm tra trong code:

```python
import os
from pdf_to_db import OPENAI_API_KEY

# Kiểm tra API key
if OPENAI_API_KEY:
    print(f"✓ API Key đã được cấu hình: {OPENAI_API_KEY[:15]}...")
else:
    print("✗ API Key chưa được cấu hình")
```

## Lưu ý bảo mật

⚠️ **Quan trọng**: 
- Không commit API key vào Git
- Sử dụng environment variables cho production
- File `config.py` nên được thêm vào `.gitignore` nếu chứa API key thật

## Troubleshooting

### Lỗi: "OPENAI_API_KEY not provided"
- Kiểm tra biến môi trường: `echo $OPENAI_API_KEY` (Linux/macOS) hoặc `echo %OPENAI_API_KEY%` (Windows)
- Hoặc kiểm tra trong `config.py` hoặc `pdf_to_db.py`

### OCR không hoạt động
- Đảm bảo đã cài đặt: `pip install pdf2image Pillow easyocr`
- Kiểm tra Poppler đã được cài đặt và cấu hình đúng
- Xem log chi tiết trong console

