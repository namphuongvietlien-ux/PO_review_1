-- Thêm cột is_hidden vào bảng order_info để đánh dấu đơn hàng đã bị ẩn
-- Giá trị mặc định là 0 (hiển thị), 1 = ẩn

USE po;

ALTER TABLE order_info 
ADD COLUMN IF NOT EXISTS is_hidden TINYINT(1) DEFAULT 0 COMMENT '0 = hiển thị, 1 = ẩn';

-- Tạo index để tối ưu query
CREATE INDEX IF NOT EXISTS idx_order_info_is_hidden ON order_info(is_hidden);

