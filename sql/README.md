# SQL - Các File SQL

Thư mục này chứa tất cả các file SQL cho hệ thống.

## File SQL Chính

### Database Setup
- **`database.sql`** - SQL tạo database ban đầu (single-store)
  ```bash
  mysql -u root -p po < sql/database.sql
  ```

- **`database_multi_store.sql`** - SQL migration cho hệ thống multi-store
  ```bash
  mysql -u root -p po < sql/database_multi_store.sql
  ```

- **`database_admin.sql`** - SQL tạo bảng admin và users

### Migrations & Fixes
- **`fix_supplier_code_null.sql`** - Sửa lỗi cho phép supplier_code NULL
- **`add_hidden_column.sql`** - Thêm cột ẩn vào database

## Sử dụng

### Chạy trực tiếp với MySQL
```bash
mysql -u root -p po < sql/database.sql
```

### Chạy qua Python script
```bash
python scripts/setup_database.py sql/database.sql
```

## Lưu ý

- Luôn backup database trước khi chạy migration
- Kiểm tra kỹ nội dung SQL trước khi chạy
- Các file migration nên được chạy theo thứ tự thời gian

