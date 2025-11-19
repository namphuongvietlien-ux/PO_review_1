-- Fix: Cho phép supplier_code NULL trong order_info
-- Chạy script này để sửa lỗi "Column 'supplier_code' cannot be null"

USE po;

-- Sửa column supplier_code để cho phép NULL
ALTER TABLE order_info 
MODIFY COLUMN supplier_code VARCHAR(50) NULL;

-- Nếu muốn set default value thay vì NULL, có thể dùng:
-- ALTER TABLE order_info 
-- MODIFY COLUMN supplier_code VARCHAR(50) DEFAULT 'UNKNOWN';

