# Scripts - Các Script Python Tiện Ích

Thư mục này chứa các script Python hỗ trợ cho hệ thống.

## Scripts Chính

### Database Setup & Migration
- **`setup_database.py`** - Script setup database ban đầu hoặc migration
  ```bash
  python scripts/setup_database.py
  python scripts/setup_database.py sql/database_multi_store.sql
  ```

- **`migrate_multi_store.py`** - Script migration cho hệ thống multi-store
  ```bash
  python scripts/migrate_multi_store.py
  ```

- **`run_migration.py`** - Chạy migration với backup tự động
  ```bash
  python scripts/run_migration.py
  ```

### User Management
- **`create_admin_users.py`** - Tạo các user admin mặc định
  ```bash
  python scripts/create_admin_users.py
  ```

### Store Management
- **`add_kingfoodmart_store.py`** - Thêm cửa hàng Kingfoodmart
- **`add_annam_store.py`** - Thêm cửa hàng Ân Nam
- **`add_megamarket_store.py`** - Thêm cửa hàng MegaMarket
- **`add_lotte_store.py`** - Thêm cửa hàng Lotte

### Utilities
- **`recalculate_totals.py`** - Tính lại tổng giá trị cho các đơn hàng
- **`analyze_pdf_formats.py`** - Phân tích định dạng PDF
- **`test_megamarket_db.py`** - Test xử lý MegaMarket
- **`fix_megamarket_supplier_code.py`** - Sửa lỗi supplier_code cho MegaMarket
- **`add_hidden_column.py`** - Thêm cột ẩn vào database

## Lưu ý

- Tất cả các script này cần được chạy từ thư mục gốc của project
- Đảm bảo MySQL đang chạy trước khi chạy các script database
- Các file SQL được lưu trong thư mục `../sql/`

