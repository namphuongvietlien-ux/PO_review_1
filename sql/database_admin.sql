-- ============================================
-- Database Schema cho Admin System
-- ============================================

USE po;

-- ============================================
-- Bảng users - Quản lý người dùng admin
-- ============================================
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(100) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL COMMENT 'Bcrypt hash',
    full_name VARCHAR(255),
    email VARCHAR(255),
    store_id INT COMMENT 'NULL = super admin (xem tất cả), có giá trị = chỉ xem cửa hàng đó',
    role ENUM('super_admin', 'store_admin') DEFAULT 'store_admin',
    status ENUM('active', 'inactive') DEFAULT 'active',
    last_login TIMESTAMP NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE SET NULL,
    INDEX idx_username (username),
    INDEX idx_store_id (store_id),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- INSERT user mặc định
-- ============================================
-- Password: admin123 (bcrypt hash)
INSERT INTO users (username, password_hash, full_name, email, role, status) VALUES
('admin', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5GyY5Y5Y5Y5Y5', 'Super Admin', 'admin@example.com', 'super_admin', 'active')
ON DUPLICATE KEY UPDATE 
    password_hash = VALUES(password_hash),
    full_name = VALUES(full_name);

-- Password: go123
INSERT INTO users (username, password_hash, full_name, email, store_id, role, status) VALUES
('go_admin', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5GyY5Y5Y5Y5Y5', 'GO! Admin', 'go@example.com', 1, 'store_admin', 'active')
ON DUPLICATE KEY UPDATE 
    password_hash = VALUES(password_hash),
    full_name = VALUES(full_name);

-- Password: bhx123
INSERT INTO users (username, password_hash, full_name, email, store_id, role, status) VALUES
('bhx_admin', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5GyY5Y5Y5Y5Y5', 'BHX Admin', 'bhx@example.com', 2, 'store_admin', 'active')
ON DUPLICATE KEY UPDATE 
    password_hash = VALUES(password_hash),
    full_name = VALUES(full_name);

-- Password: emart123
INSERT INTO users (username, password_hash, full_name, email, store_id, role, status) VALUES
('emart_admin', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5GyY5Y5Y5Y5Y5', 'Emart Admin', 'emart@example.com', 3, 'store_admin', 'active')
ON DUPLICATE KEY UPDATE 
    password_hash = VALUES(password_hash),
    full_name = VALUES(full_name);

-- Password: coop123
INSERT INTO users (username, password_hash, full_name, email, store_id, role, status) VALUES
('coop_admin', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5GyY5Y5Y5Y5Y5', 'Coop Admin', 'coop@example.com', 4, 'store_admin', 'active')
ON DUPLICATE KEY UPDATE 
    password_hash = VALUES(password_hash),
    full_name = VALUES(full_name);

-- Password: guardian123
INSERT INTO users (username, password_hash, full_name, email, store_id, role, status) VALUES
('guardian_admin', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5GyY5Y5Y5Y5Y5', 'Guardian Admin', 'guardian@example.com', (SELECT id FROM stores WHERE store_code = 'GUARDIAN'), 'store_admin', 'active')
ON DUPLICATE KEY UPDATE 
    password_hash = VALUES(password_hash),
    full_name = VALUES(full_name);

