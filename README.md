# Hệ thống Quản lý Đơn hàng từ PDF

Hệ thống trích xuất thông tin từ file PDF (Purchase Note) và lưu vào database MySQL, quản lý qua giao diện web.

## Tính năng

- ✅ Upload và phân tích PDF tự động bằng GPT-3.5-turbo
- ✅ **Upload nhiều file PDF cùng lúc** (batch upload)
- ✅ Progress bar cho từng file khi upload
- ✅ Trích xuất chính xác số tiền (Net Purchase Price, Total Net Purchase Price)
- ✅ Lưu vào MySQL database với 4 bảng
- ✅ Giao diện web đẹp, responsive
- ✅ Xem, tìm kiếm, xóa đơn hàng
- ✅ API RESTful đầy đủ

## Cấu trúc Database

- **order_info**: Thông tin đơn hàng chính (Order No, Order Date, Supplier Code, Com.Contract, Ad.Ch)
- **order_parties**: Thông tin các bên (Ordered By, Delivered To, For Store, By Supplier)
- **order_items**: Chi tiết mặt hàng (Article, Article Desc, OU Type, LV, SKU/OU, OU Qty, Free Qty, Net Purchase Price, Unit, Total Net Purchase Price, SO)
- **order_summary**: Tóm tắt đơn hàng (Delivery Date To Store, Total Qty, Total Net Purchase Price)

## Cài đặt

### 1. Cài đặt thư viện
```bash
pip install -r requirements.txt
```

### 2. Tạo database và bảng
```bash
python scripts/setup_database.py
```

Hoặc chạy SQL trực tiếp:
```bash
mysql -u root -p po < sql/database.sql
```

### 3. Cấu hình MySQL
Sửa thông tin kết nối trong `config.py` (hoặc tạo từ `config.py.example`):
```python
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '',  # Mật khẩu MySQL
    'database': 'po',
    'charset': 'utf8mb4'
}
```

Hoặc sử dụng environment variables:
```bash
export DB_HOST=localhost
export DB_USER=root
export DB_PASSWORD=your_password
export DB_NAME=po
```

## Sử dụng

### Chạy server Flask
```bash
python app.py
```

Truy cập: http://localhost:5000

### Upload PDF qua web
1. Mở http://localhost:5000
2. Click "Thêm đơn hàng từ PDF"
3. Chọn file PDF (có thể chọn nhiều file bằng cách giữ Ctrl/Cmd)
4. Click "Tải lên và phân tích"
5. Xem progress bar cho từng file và kết quả upload

### Sử dụng command line
```bash
python pdf_to_db.py "pdf/your_file.pdf"
```

## Cấu trúc thư mục

```
.
├── app.py                 # Flask server chính
├── pdf_to_db.py          # Module trích xuất PDF
├── pdf_format_detector.py # Module phát hiện định dạng PDF
├── config.py             # Cấu hình tập trung
├── wsgi.py               # WSGI cho Apache
├── requirements.txt      # Dependencies
├── scripts/              # Các script Python tiện ích
│   ├── setup_database.py      # Script setup database
│   ├── migrate_multi_store.py # Script migration
│   ├── create_admin_users.py  # Tạo user admin
│   └── ...               # Các script khác
├── sql/                  # Các file SQL
│   ├── database.sql           # SQL tạo database
│   ├── database_multi_store.sql # SQL migration multi-store
│   └── ...               # Các file SQL khác
├── templates/            # HTML templates
│   ├── index.html
│   └── admin/
├── static/               # Static files (CSS, JS)
│   ├── style.css
│   └── script.js
├── uploads/              # Thư mục upload PDF
└── pdf/                  # PDF mẫu để test
```

## API Endpoints

- `GET /api/orders` - Lấy danh sách đơn hàng
- `GET /api/orders/<order_no>` - Lấy chi tiết đơn hàng
- `POST /api/orders` - Tạo đơn hàng (JSON)
- `POST /api/upload-pdf` - Upload và phân tích PDF
- `DELETE /api/orders/<order_no>` - Xóa đơn hàng

## Lưu ý

- Đảm bảo MySQL đang chạy trước khi start server
- File PDF phải có định dạng Purchase Note
- API key GPT đã được cấu hình sẵn
- Số tiền được tự động làm sạch (loại bỏ dấu chấm, phẩy)

## Tối ưu đã áp dụng

- ✅ **Logging System:** File log với rotation (logs/app.log)
- ✅ **Database Connection Pooling:** Tăng tốc độ 2-5x
- ✅ **Security:** CORS giới hạn, SECRET_KEY validation
- ✅ **Input Validation:** File type và size validation
- ✅ **Environment Variables:** Support .env file

Xem chi tiết: `OPTIMIZATION_RECOMMENDATIONS.md`
