-- ============================================
-- Database Schema cho Multi-Store System
-- Hỗ trợ: GO!, BHX, Emart
-- ============================================

USE po;

-- ============================================
-- Bảng 1: stores - Quản lý các cửa hàng
-- ============================================
CREATE TABLE IF NOT EXISTS stores (
    id INT AUTO_INCREMENT PRIMARY KEY,
    store_code VARCHAR(50) UNIQUE NOT NULL COMMENT 'Mã cửa hàng: GO, BHX, EMART',
    store_name VARCHAR(255) NOT NULL COMMENT 'Tên cửa hàng: GO!, BHX, Emart',
    pdf_format VARCHAR(50) COMMENT 'Format PDF: GO_PURCHASE_NOTE, BHX_PO, EMART_PO',
    description TEXT COMMENT 'Mô tả',
    status ENUM('active', 'inactive') DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_store_code (store_code),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- Bảng 2: store_pdf_config - Cấu hình mapping trường cho từng format
-- ============================================
CREATE TABLE IF NOT EXISTS store_pdf_config (
    id INT AUTO_INCREMENT PRIMARY KEY,
    store_id INT NOT NULL,
    field_name VARCHAR(100) NOT NULL COMMENT 'Tên trường trong DB: order_no, supplier_code, etc.',
    pdf_label_pattern VARCHAR(255) COMMENT 'Pattern để tìm trong PDF: Order No, PO No, etc.',
    field_type ENUM('string', 'number', 'date', 'currency') DEFAULT 'string',
    is_required BOOLEAN DEFAULT TRUE,
    mapping_rule TEXT COMMENT 'JSON rule để map giá trị (optional)',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
    UNIQUE KEY unique_store_field (store_id, field_name),
    INDEX idx_store_id (store_id),
    INDEX idx_field_name (field_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- Bảng 3: order_info - Thông tin đơn hàng (CẬP NHẬT)
-- ============================================
-- Lưu ý: Chạy ALTER TABLE nếu bảng đã tồn tại
ALTER TABLE order_info 
ADD COLUMN IF NOT EXISTS store_id INT NOT NULL DEFAULT 1 AFTER id,
ADD COLUMN IF NOT EXISTS pdf_format VARCHAR(50) AFTER store_id;

-- Xóa constraint cũ nếu có
ALTER TABLE order_info DROP INDEX IF EXISTS idx_order_no;

-- Thêm foreign key và constraint mới
ALTER TABLE order_info 
ADD CONSTRAINT fk_order_info_store FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
ADD UNIQUE KEY unique_store_order (store_id, order_no),
ADD INDEX idx_store_id (store_id);

-- ============================================
-- Bảng 4: order_parties - Thông tin các bên (CẬP NHẬT)
-- ============================================
ALTER TABLE order_parties 
ADD COLUMN IF NOT EXISTS store_id INT NOT NULL DEFAULT 1 AFTER id,
ADD CONSTRAINT fk_order_parties_store FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
ADD INDEX idx_store_id (store_id);

-- ============================================
-- Bảng 5: order_items - Chi tiết mặt hàng (CẬP NHẬT)
-- ============================================
ALTER TABLE order_items 
ADD COLUMN IF NOT EXISTS store_id INT NOT NULL DEFAULT 1 AFTER id,
ADD CONSTRAINT fk_order_items_store FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
ADD INDEX idx_store_id (store_id);

-- ============================================
-- Bảng 6: order_summary - Tóm tắt đơn hàng (CẬP NHẬT)
-- ============================================
ALTER TABLE order_summary 
DROP INDEX IF EXISTS idx_order_no;

ALTER TABLE order_summary 
ADD COLUMN IF NOT EXISTS store_id INT NOT NULL DEFAULT 1 AFTER id,
ADD CONSTRAINT fk_order_summary_store FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
ADD UNIQUE KEY unique_store_order (store_id, order_no),
ADD INDEX idx_store_id (store_id);

-- ============================================
-- INSERT dữ liệu mẫu: Tạo các cửa hàng mặc định
-- ============================================
INSERT INTO stores (store_code, store_name, pdf_format, description, status) VALUES
('GO', 'GO!', 'GO_PURCHASE_NOTE', 'Cửa hàng GO! - Format Purchase Note', 'active'),
('BHX', 'BHX', 'BHX_PO', 'Cửa hàng BHX - Format Purchase Order', 'active'),
('EMART', 'Emart', 'EMART_PO', 'Cửa hàng Emart - Format Purchase Order', 'active'),
('COOP', 'Co.op', 'COOP_PO', 'Cửa hàng Coop - JDA Purchase Order', 'active'),
('GUARDIAN', 'Guardian', 'GUARDIAN_PO', 'Cửa hàng Guardian - Purchase Order', 'active'),
('KINGFOODMART', 'Kingfoodmart', 'KINGFOODMART_PO', 'Cửa hàng Kingfoodmart - Đơn Đặt Hàng', 'active'),
('ANNAM', 'Ân Nam', 'ANNAM_PO', 'Cửa hàng Ân Nam - Công ty Cổ phần Sài Gòn HD', 'active'),
('MEGAMARKET', 'MegaMarket', 'MEGAMARKET_PO', 'Cửa hàng MegaMarket - MMVN Export Order', 'active'),
('LOTTE', 'Lotte Mart', 'LOTTE_PO', 'Cửa hàng Lotte Mart - Đơn đặt hàng nội bộ', 'active')
ON DUPLICATE KEY UPDATE 
    store_name = VALUES(store_name),
    pdf_format = VALUES(pdf_format),
    description = VALUES(description);

-- ============================================
-- INSERT cấu hình mapping cho GO!
-- ============================================
INSERT INTO store_pdf_config (store_id, field_name, pdf_label_pattern, field_type, is_required) VALUES
((SELECT id FROM stores WHERE store_code = 'GO'), 'order_no', 'Order No|Order Number', 'string', TRUE),
((SELECT id FROM stores WHERE store_code = 'GO'), 'order_date', 'Order Date|Order By / Date', 'date', TRUE),
((SELECT id FROM stores WHERE store_code = 'GO'), 'supplier_code', 'Vendor|Supplier Code', 'string', TRUE),
((SELECT id FROM stores WHERE store_code = 'GO'), 'com_contract', 'Com.Contract', 'string', FALSE),
((SELECT id FROM stores WHERE store_code = 'GO'), 'ad_ch', 'Ad.Ch', 'string', FALSE),
((SELECT id FROM stores WHERE store_code = 'GO'), 'delivered_to', 'Delivered To', 'string', TRUE),
((SELECT id FROM stores WHERE store_code = 'GO'), 'for_store', 'For Store', 'string', FALSE)
ON DUPLICATE KEY UPDATE 
    pdf_label_pattern = VALUES(pdf_label_pattern);

-- ============================================
-- INSERT cấu hình mapping cho BHX
-- ============================================
INSERT INTO store_pdf_config (store_id, field_name, pdf_label_pattern, field_type, is_required) VALUES
((SELECT id FROM stores WHERE store_code = 'BHX'), 'order_no', 'PO No|Purchase Order No|PO Number', 'string', TRUE),
((SELECT id FROM stores WHERE store_code = 'BHX'), 'order_date', 'Date|Order Date|PO Date', 'date', TRUE),
((SELECT id FROM stores WHERE store_code = 'BHX'), 'supplier_code', 'Supplier|Vendor|Vendor Code', 'string', TRUE),
((SELECT id FROM stores WHERE store_code = 'BHX'), 'delivered_to', 'Delivery To|Ship To|Delivered To', 'string', TRUE),
((SELECT id FROM stores WHERE store_code = 'BHX'), 'for_store', 'Store|For Store', 'string', FALSE)
ON DUPLICATE KEY UPDATE 
    pdf_label_pattern = VALUES(pdf_label_pattern);

-- ============================================
-- INSERT cấu hình mapping cho Emart
-- ============================================
INSERT INTO store_pdf_config (store_id, field_name, pdf_label_pattern, field_type, is_required) VALUES
((SELECT id FROM stores WHERE store_code = 'EMART'), 'order_no', 'Purchase Order|PO No|Order Number', 'string', TRUE),
((SELECT id FROM stores WHERE store_code = 'EMART'), 'order_date', 'Order Date|Date|Order By / Date', 'date', TRUE),
((SELECT id FROM stores WHERE store_code = 'EMART'), 'supplier_code', 'Vendor|Supplier|Vendor Code', 'string', TRUE),
((SELECT id FROM stores WHERE store_code = 'EMART'), 'delivered_to', 'Delivery to|Ship to|Delivered To', 'string', TRUE),
((SELECT id FROM stores WHERE store_code = 'EMART'), 'for_store', 'Store|For Store|Department', 'string', FALSE)
ON DUPLICATE KEY UPDATE 
    pdf_label_pattern = VALUES(pdf_label_pattern);

-- ============================================
-- INSERT cấu hình mapping cho Coop
-- ============================================
INSERT INTO store_pdf_config (store_id, field_name, pdf_label_pattern, field_type, is_required) VALUES
((SELECT id FROM stores WHERE store_code = 'COOP'), 'order_no', 'P/O Number', 'string', TRUE),
((SELECT id FROM stores WHERE store_code = 'COOP'), 'order_date', 'Date:', 'date', TRUE),
((SELECT id FROM stores WHERE store_code = 'COOP'), 'supplier_code', 'Vendor:', 'string', TRUE),
((SELECT id FROM stores WHERE store_code = 'COOP'), 'delivered_to', 'Ship To:', 'string', TRUE),
((SELECT id FROM stores WHERE store_code = 'COOP'), 'for_store', 'Bill To:|P/O Location', 'string', FALSE),
((SELECT id FROM stores WHERE store_code = 'COOP'), 'by_supplier', 'Vendor:', 'string', TRUE)
ON DUPLICATE KEY UPDATE 
    pdf_label_pattern = VALUES(pdf_label_pattern);

-- ============================================
-- INSERT cấu hình mapping cho Guardian
-- ============================================
INSERT INTO store_pdf_config (store_id, field_name, pdf_label_pattern, field_type, is_required) VALUES
((SELECT id FROM stores WHERE store_code = 'GUARDIAN'), 'order_no', 'PO No|Mã Đơn Hàng', 'string', TRUE),
((SELECT id FROM stores WHERE store_code = 'GUARDIAN'), 'order_date', 'Ngày Duyệt|Confirmed Date', 'date', TRUE),
((SELECT id FROM stores WHERE store_code = 'GUARDIAN'), 'supplier_code', 'NCC|Vendor', 'string', TRUE),
((SELECT id FROM stores WHERE store_code = 'GUARDIAN'), 'delivered_to', 'Phân Phối Đến|Delivery To', 'string', TRUE),
((SELECT id FROM stores WHERE store_code = 'GUARDIAN'), 'for_store', 'CH (Store)', 'string', TRUE),
((SELECT id FROM stores WHERE store_code = 'GUARDIAN'), 'by_supplier', 'NCC|Vendor', 'string', TRUE)
ON DUPLICATE KEY UPDATE 
    pdf_label_pattern = VALUES(pdf_label_pattern);

-- ============================================
-- Migration: Gán store_id = 1 (GO!) cho tất cả dữ liệu cũ
-- ============================================
UPDATE order_info SET store_id = (SELECT id FROM stores WHERE store_code = 'GO') WHERE store_id = 1 OR store_id IS NULL;
UPDATE order_parties SET store_id = (SELECT id FROM stores WHERE store_code = 'GO') WHERE store_id = 1 OR store_id IS NULL;
UPDATE order_items SET store_id = (SELECT id FROM stores WHERE store_code = 'GO') WHERE store_id = 1 OR store_id IS NULL;
UPDATE order_summary SET store_id = (SELECT id FROM stores WHERE store_code = 'GO') WHERE store_id = 1 OR store_id IS NULL;

-- ============================================
-- Xóa DEFAULT sau khi migration xong
-- ============================================
ALTER TABLE order_info ALTER COLUMN store_id DROP DEFAULT;
ALTER TABLE order_parties ALTER COLUMN store_id DROP DEFAULT;
ALTER TABLE order_items ALTER COLUMN store_id DROP DEFAULT;
ALTER TABLE order_summary ALTER COLUMN store_id DROP DEFAULT;

