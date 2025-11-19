-- Sử dụng database có sẵn
USE po_review;

-- Bảng 1: Thông tin đơn hàng chính
CREATE TABLE IF NOT EXISTS order_info (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_no VARCHAR(50) UNIQUE NOT NULL,
    order_date DATETIME NOT NULL,
    supplier_code VARCHAR(50) NOT NULL,
    com_contract VARCHAR(50),
    ad_ch VARCHAR(10),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_order_no (order_no)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Bảng 2: Thông tin các bên liên quan
CREATE TABLE IF NOT EXISTS order_parties (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_no VARCHAR(50) NOT NULL,
    ordered_by VARCHAR(255),
    delivered_to VARCHAR(255),
    delivered_to_address TEXT,
    for_store VARCHAR(255),
    by_supplier VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (order_no) REFERENCES order_info(order_no) ON DELETE CASCADE,
    INDEX idx_order_no (order_no)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Bảng 3: Chi tiết các mặt hàng (có thể nhiều dòng)
CREATE TABLE IF NOT EXISTS order_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_no VARCHAR(50) NOT NULL,
    article VARCHAR(50) NOT NULL,
    article_desc TEXT,
    ou_type VARCHAR(50),
    lv INT,
    sku_ou VARCHAR(50),
    ou_qty INT,
    free_qty INT DEFAULT 0,
    net_purchase_price DECIMAL(15, 2),
    unit VARCHAR(50),
    total_net_purchase_price DECIMAL(15, 2),
    so VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (order_no) REFERENCES order_info(order_no) ON DELETE CASCADE,
    INDEX idx_order_no (order_no),
    INDEX idx_article (article)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Bảng 4: Tóm tắt đơn hàng
CREATE TABLE IF NOT EXISTS order_summary (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_no VARCHAR(50) UNIQUE NOT NULL,
    delivery_date_to_store DATE,
    total_qty INT,
    total_net_purchase_price DECIMAL(15, 2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (order_no) REFERENCES order_info(order_no) ON DELETE CASCADE,
    INDEX idx_order_no (order_no)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

