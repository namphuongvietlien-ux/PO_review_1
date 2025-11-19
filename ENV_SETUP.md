# Hướng dẫn cấu hình Environment Variables

## Tạo file .env

Tạo file `.env` trong thư mục gốc của project với nội dung:

```bash
# Flask Configuration
FLASK_ENV=development
SECRET_KEY=your-secret-key-here-change-in-production
ALLOWED_ORIGINS=http://localhost:5000,http://127.0.0.1:5000

# Database Configuration
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=po
DB_POOL_SIZE=5

# OpenAI API Configuration
OPENAI_API_KEY=your-api-key-here
OPENAI_BASE_URL=https://api.chatanywhere.tech/v1

# Poppler Configuration (for OCR)
POPPLER_PATH=C:\Tools\poppler-25.07.0\Library\bin

# OCR Configuration
OCR_USE_GPU=auto
```

## Giải thích các biến

### Flask Configuration
- `FLASK_ENV`: `development` hoặc `production`
- `SECRET_KEY`: **Bắt buộc trong production** - Dùng để mã hóa session
- `ALLOWED_ORIGINS`: Danh sách domain được phép gọi API (phân cách bằng dấu phẩy)

### Database Configuration
- `DB_HOST`: Địa chỉ MySQL server
- `DB_USER`: Username MySQL
- `DB_PASSWORD`: Password MySQL
- `DB_NAME`: Tên database
- `DB_POOL_SIZE`: Số connection trong pool (mặc định: 5)

### OpenAI API
- `OPENAI_API_KEY`: API key cho OpenAI
- `OPENAI_BASE_URL`: Base URL cho API (mặc định: chatanywhere.tech)

### OCR Configuration
- `POPPLER_PATH`: Đường dẫn đến Poppler bin
- `OCR_USE_GPU`: `auto`, `true`, hoặc `false`

## Cách sử dụng

### Windows PowerShell
```powershell
$env:FLASK_ENV="production"
$env:SECRET_KEY="your-secret-key"
python app.py
```

### Linux/Mac
```bash
export FLASK_ENV=production
export SECRET_KEY=your-secret-key
python app.py
```

### Hoặc dùng python-dotenv (khuyến nghị)
```bash
pip install python-dotenv
```

Sau đó tạo file `.env` và Flask sẽ tự động load.

## Lưu ý bảo mật

⚠️ **KHÔNG commit file `.env` vào Git!**
- File `.env` đã được thêm vào `.gitignore`
- Dùng `config.py.example` làm template
- Trong production, luôn set `SECRET_KEY` từ environment

