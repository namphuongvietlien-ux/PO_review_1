# Hướng dẫn cài đặt OCR cho PDF dạng ảnh

## Vấn đề
Khi file PDF có đuôi `.pdf` nhưng thực chất là file ảnh (scan), `pypdf` không thể extract text được. Hệ thống sẽ tự động sử dụng OCR để đọc text từ ảnh.

## Cài đặt

### 1. Cài đặt Python packages
```bash
pip install pdf2image Pillow easyocr
```

### 2. Cài đặt Poppler (cần cho pdf2image)

#### Windows:
1. Tải Poppler từ: https://github.com/oschwartz10612/poppler-windows/releases/
2. Giải nén và thêm vào PATH, hoặc:
3. Đặt đường dẫn trong code (xem bên dưới)

#### Linux (Ubuntu/Debian):
```bash
sudo apt-get install poppler-utils
```

#### macOS:
```bash
brew install poppler
```

### 3. Cấu hình Poppler path (nếu cần)

Nếu Poppler không trong PATH, thêm vào `pdf_to_db.py`:
```python
from pdf2image import convert_from_path

# Windows example
POPPLER_PATH = r"C:\path\to\poppler\bin"
images = convert_from_path(file_path, dpi=300, poppler_path=POPPLER_PATH)
```

## Cách hoạt động

1. **Bước 1**: Thử extract text thông thường bằng `pypdf`
2. **Bước 2**: Nếu text < 50 ký tự → Tự động dùng OCR
3. **Bước 3**: OCR sẽ:
   - Chuyển PDF thành ảnh (300 DPI)
   - Dùng EasyOCR để đọc text (hỗ trợ tiếng Việt và tiếng Anh)
   - Trả về text đã được OCR

## Lưu ý

- **Lần đầu chạy**: EasyOCR sẽ tự động download model (~100MB), có thể mất vài phút
- **Hiệu suất**: OCR chậm hơn extract text thông thường, đặc biệt với file nhiều trang
- **Độ chính xác**: Phụ thuộc vào chất lượng scan (độ phân giải, độ rõ nét)
- **GPU**: Nếu có GPU, có thể set `gpu=True` trong `easyocr.Reader()` để tăng tốc

## Tắt OCR (nếu không cần)

Nếu không muốn dùng OCR, có thể:
1. Không cài đặt các thư viện OCR
2. Hoặc set `use_ocr=False` khi gọi `read_pdf_with_ocr()`

