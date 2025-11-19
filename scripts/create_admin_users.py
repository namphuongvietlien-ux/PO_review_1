"""
Script tạo users admin với password hash đúng
"""

import mysql.connector
from mysql.connector import Error
from werkzeug.security import generate_password_hash
import sys
import io
import os

# Fix encoding
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'user': os.getenv('DB_USER', 'root'),
    'password': os.getenv('DB_PASSWORD', ''),
    'database': os.getenv('DB_NAME', 'po'),
    'charset': 'utf8mb4'
}

def create_admin_users():
    """Tạo users admin"""
    connection = None
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        cursor = connection.cursor()
        
        # Tạo bảng users nếu chưa có
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(100) UNIQUE NOT NULL,
                password_hash VARCHAR(255) NOT NULL,
                full_name VARCHAR(255),
                email VARCHAR(255),
                store_id INT,
                role ENUM('super_admin', 'store_admin') DEFAULT 'store_admin',
                status ENUM('active', 'inactive') DEFAULT 'active',
                last_login TIMESTAMP NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE SET NULL,
                INDEX idx_username (username),
                INDEX idx_store_id (store_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)
        print("✓ Bảng users đã sẵn sàng")
        
        # Lấy map store_code -> store_id
        cursor.execute("SELECT store_code, id FROM stores")
        store_map = {code.upper(): sid for code, sid in cursor.fetchall()}

        # Tạo users (store_code được map sang store_id)
        users = [
            ('admin', 'admin123', 'Super Admin', 'admin@example.com', None, 'super_admin'),
            ('go_admin', 'go123', 'GO! Admin', 'go@example.com', 'GO', 'store_admin'),
            ('bhx_admin', 'bhx123', 'BHX Admin', 'bhx@example.com', 'BHX', 'store_admin'),
            ('emart_admin', 'emart123', 'Emart Admin', 'emart@example.com', 'EMART', 'store_admin'),
            ('coop_admin', 'coop123', 'Coop Admin', 'coop@example.com', 'COOP', 'store_admin'),
            ('guardian_admin', 'guardian123', 'Guardian Admin', 'guardian@example.com', 'GUARDIAN', 'store_admin'),
            ('kingfoodmart_admin', 'kfm123', 'Kingfoodmart Admin', 'kfm@example.com', 'KINGFOODMART', 'store_admin'),
            ('annam_admin', 'annam123', 'Ân Nam Admin', 'annam@example.com', 'ANNAM', 'store_admin'),
            ('megamarket_admin', 'mm123', 'MegaMarket Admin', 'megamarket@example.com', 'MEGAMARKET', 'store_admin'),
            ('lotte_admin', 'lotte123', 'Lotte Mart Admin', 'lotte@example.com', 'LOTTE', 'store_admin')
        ]
        
        print("\nĐang tạo users...")
        for username, password, full_name, email, store_code, role in users:
            password_hash = generate_password_hash(password)
            store_id = store_map.get(store_code.upper()) if store_code else None
            try:
                cursor.execute("""
                    INSERT INTO users (username, password_hash, full_name, email, store_id, role, status)
                    VALUES (%s, %s, %s, %s, %s, %s, 'active')
                    ON DUPLICATE KEY UPDATE
                        password_hash = VALUES(password_hash),
                        full_name = VALUES(full_name),
                        email = VALUES(email),
                        store_id = VALUES(store_id),
                        role = VALUES(role)
                """, (username, password_hash, full_name, email, store_id, role))
                print(f"  ✓ {username} ({full_name}) - Password: {password}")
            except Error as e:
                print(f"  ✗ Lỗi khi tạo {username}: {e}")
        
        connection.commit()
        print("\n✓ Hoàn thành!")
        print("\nThông tin đăng nhập:")
        print("  Super Admin: admin / admin123")
        print("  GO! Admin: go_admin / go123")
        print("  BHX Admin: bhx_admin / bhx123")
        print("  Emart Admin: emart_admin / emart123")
        print("  Coop Admin: coop_admin / coop123")
        print("  Guardian Admin: guardian_admin / guardian123")
        print("  Kingfoodmart Admin: kingfoodmart_admin / kfm123")
        print("  Ân Nam Admin: annam_admin / annam123")
        print("  MegaMarket Admin: megamarket_admin / mm123")
        print("  Lotte Mart Admin: lotte_admin / lotte123")
        
    except Error as e:
        print(f"✗ Lỗi: {e}")
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()

if __name__ == '__main__':
    create_admin_users()

