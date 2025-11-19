-- ============================================
-- Database Indexes Optimization
-- Tối ưu queries bằng cách thêm indexes
-- ============================================

USE po;

-- Indexes cho order_info table
-- Index cho order_date (thường dùng để sort và filter)
CREATE INDEX IF NOT EXISTS idx_order_date ON order_info(order_date);

-- Composite index cho store_id và order_no (thường query cùng nhau)
CREATE INDEX IF NOT EXISTS idx_store_order ON order_info(store_id, order_no);

-- Index cho supplier_code (thường filter theo supplier)
CREATE INDEX IF NOT EXISTS idx_supplier ON order_info(supplier_code);

-- Index cho is_hidden (filter ẩn/hiện)
CREATE INDEX IF NOT EXISTS idx_hidden ON order_info(is_hidden);

-- Composite index cho filter thường dùng: store_id + order_date + is_hidden
CREATE INDEX IF NOT EXISTS idx_store_date_hidden ON order_info(store_id, order_date, is_hidden);

-- Indexes cho order_parties table
CREATE INDEX IF NOT EXISTS idx_parties_store_order ON order_parties(store_id, order_no);

-- Indexes cho order_items table
CREATE INDEX IF NOT EXISTS idx_items_store_order ON order_items(store_id, order_no);

-- Indexes cho order_summary table
CREATE INDEX IF NOT EXISTS idx_summary_store_order ON order_summary(store_id, order_no);

-- Index cho stores table (đã có một số, nhưng thêm thêm)
-- store_code đã có UNIQUE index
-- status đã có index
-- Không cần thêm gì

-- ============================================
-- Kiểm tra indexes đã tạo
-- ============================================
-- Chạy lệnh sau để xem tất cả indexes:
-- SHOW INDEXES FROM order_info;
-- SHOW INDEXES FROM order_parties;
-- SHOW INDEXES FROM order_items;
-- SHOW INDEXES FROM order_summary;

