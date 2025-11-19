"""
Script migration đơn giản cho multi-store
Thực hiện từng bước một cách an toàn
"""

import mysql.connector
from mysql.connector import Error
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

def check_column_exists(cursor, table, column):
    """Kiểm tra cột đã tồn tại chưa"""
    cursor.execute(f"SHOW COLUMNS FROM {table} LIKE '{column}'")
    return cursor.fetchone() is not None

def migrate():
    """Chạy migration"""
    connection = None
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        cursor = connection.cursor()
        
        print("=" * 80)
        print("MIGRATION: Multi-Store System")
        print("=" * 80)
        print()
        
        # Bước 1: Tạo bảng stores nếu chưa có
        print("Bước 1: Tạo bảng stores...")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS stores (
                id INT AUTO_INCREMENT PRIMARY KEY,
                store_code VARCHAR(50) UNIQUE NOT NULL,
                store_name VARCHAR(255) NOT NULL,
                pdf_format VARCHAR(50),
                description TEXT,
                status ENUM('active', 'inactive') DEFAULT 'active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                INDEX idx_store_code (store_code),
                INDEX idx_status (status)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)
        print("  ✓ Bảng stores đã sẵn sàng")
        
        # Bước 2: INSERT stores (GO, BHX, Emart, Coop)
        print("\nBước 2: Thêm dữ liệu stores...")
        stores_data = [
            ('GO', 'GO!', 'GO_PURCHASE_NOTE', 'Cửa hàng GO! - Format Purchase Note'),
            ('BHX', 'BHX', 'BHX_PO', 'Cửa hàng BHX - Format Purchase Order'),
            ('EMART', 'Emart', 'EMART_PO', 'Cửa hàng Emart - Format Purchase Order'),
            ('COOP', 'Co.op', 'COOP_PO', 'Cửa hàng Coop - JDA Purchase Order'),
            ('GUARDIAN', 'Guardian', 'GUARDIAN_PO', 'Cửa hàng Guardian - Purchase Order'),
            ('KINGFOODMART', 'Kingfoodmart', 'KINGFOODMART_PO', 'Cửa hàng Kingfoodmart - Đơn Đặt Hàng'),
            ('ANNAM', 'Ân Nam', 'ANNAM_PO', 'Cửa hàng Ân Nam - Công ty Cổ phần Sài Gòn HD'),
            ('MEGAMARKET', 'MegaMarket', 'MEGAMARKET_PO', 'Cửa hàng MegaMarket - MMVN Export Order'),
            ('LOTTE', 'Lotte Mart', 'LOTTE_PO', 'Cửa hàng Lotte Mart - Đơn đặt hàng nội bộ')
        ]
        
        for store_code, store_name, pdf_format, description in stores_data:
            cursor.execute("""
                INSERT INTO stores (store_code, store_name, pdf_format, description, status)
                VALUES (%s, %s, %s, %s, 'active')
                ON DUPLICATE KEY UPDATE
                    store_name = VALUES(store_name),
                    pdf_format = VALUES(pdf_format),
                    description = VALUES(description)
            """, (store_code, store_name, pdf_format, description))
            print(f"  ✓ {store_name} (ID: {cursor.lastrowid if cursor.lastrowid else 'đã tồn tại'})")
        
        # Lấy store_id của GO (mặc định = 1)
        cursor.execute("SELECT id FROM stores WHERE store_code = 'GO'")
        go_store_id = cursor.fetchone()[0]
        print(f"\n  → Store ID của GO!: {go_store_id}")
        
        # Bước 3: Thêm cột store_id vào các bảng (nếu chưa có)
        print("\nBước 3: Thêm cột store_id vào các bảng...")
        
        tables = ['order_info', 'order_parties', 'order_items', 'order_summary']
        for table in tables:
            if not check_column_exists(cursor, table, 'store_id'):
                try:
                    cursor.execute(f"ALTER TABLE {table} ADD COLUMN store_id INT NOT NULL DEFAULT {go_store_id} AFTER id")
                    print(f"  ✓ Đã thêm store_id vào {table}")
                except Error as e:
                    print(f"  ✗ Lỗi khi thêm store_id vào {table}: {e}")
            else:
                print(f"  ⚠ {table} đã có cột store_id")
        
        # Bước 4: Update dữ liệu cũ với store_id = go_store_id
        print("\nBước 4: Cập nhật dữ liệu cũ với store_id...")
        for table in tables:
            cursor.execute(f"UPDATE {table} SET store_id = %s WHERE store_id IS NULL OR store_id = 0", (go_store_id,))
            affected = cursor.rowcount
            if affected > 0:
                print(f"  ✓ Đã cập nhật {affected} records trong {table}")
        
        # Bước 5: Thêm cột pdf_format vào order_info (nếu chưa có)
        print("\nBước 5: Thêm cột pdf_format...")
        if not check_column_exists(cursor, 'order_info', 'pdf_format'):
            cursor.execute("ALTER TABLE order_info ADD COLUMN pdf_format VARCHAR(50) AFTER store_id")
            print("  ✓ Đã thêm pdf_format vào order_info")
        else:
            print("  ⚠ order_info đã có cột pdf_format")
        
        # Bước 6: Thêm foreign key constraints (nếu chưa có)
        print("\nBước 6: Thêm foreign key constraints...")
        
        # Kiểm tra và thêm FK cho order_info
        cursor.execute("""
            SELECT CONSTRAINT_NAME 
            FROM information_schema.KEY_COLUMN_USAGE 
            WHERE TABLE_SCHEMA = %s 
            AND TABLE_NAME = 'order_info' 
            AND CONSTRAINT_NAME = 'fk_order_info_store'
        """, (DB_CONFIG['database'],))
        if not cursor.fetchone():
            try:
                cursor.execute("""
                    ALTER TABLE order_info 
                    ADD CONSTRAINT fk_order_info_store 
                    FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE
                """)
                print("  ✓ Đã thêm FK cho order_info")
            except Error as e:
                print(f"  ⚠ Lỗi FK order_info (có thể đã tồn tại): {e}")
        
        # Tương tự cho các bảng khác
        fk_mappings = [
            ('order_parties', 'fk_order_parties_store'),
            ('order_items', 'fk_order_items_store'),
            ('order_summary', 'fk_order_summary_store')
        ]
        
        for table, fk_name in fk_mappings:
            cursor.execute("""
                SELECT CONSTRAINT_NAME 
                FROM information_schema.KEY_COLUMN_USAGE 
                WHERE TABLE_SCHEMA = %s 
                AND TABLE_NAME = %s 
                AND CONSTRAINT_NAME = %s
            """, (DB_CONFIG['database'], table, fk_name))
            if not cursor.fetchone():
                try:
                    cursor.execute(f"""
                        ALTER TABLE {table} 
                        ADD CONSTRAINT {fk_name} 
                        FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE
                    """)
                    print(f"  ✓ Đã thêm FK cho {table}")
                except Error as e:
                    print(f"  ⚠ Lỗi FK {table} (có thể đã tồn tại): {e}")
        
        # Bước 7: Thêm indexes và unique constraints
        print("\nBước 7: Thêm indexes và unique constraints...")
        
        # Index cho store_id
        for table in tables:
            cursor.execute(f"SHOW INDEX FROM {table} WHERE Key_name = 'idx_store_id'")
            if not cursor.fetchone():
                try:
                    cursor.execute(f"CREATE INDEX idx_store_id ON {table}(store_id)")
                    print(f"  ✓ Đã thêm index idx_store_id cho {table}")
                except Error as e:
                    print(f"  ⚠ Index {table} (có thể đã tồn tại): {e}")
        
        # Unique constraint (store_id, order_no) cho order_info
        cursor.execute("""
            SELECT CONSTRAINT_NAME 
            FROM information_schema.TABLE_CONSTRAINTS 
            WHERE TABLE_SCHEMA = %s 
            AND TABLE_NAME = 'order_info' 
            AND CONSTRAINT_NAME = 'unique_store_order'
        """, (DB_CONFIG['database'],))
        if not cursor.fetchone():
            try:
                # Xóa unique cũ nếu có
                cursor.execute("ALTER TABLE order_info DROP INDEX IF EXISTS idx_order_no")
                cursor.execute("""
                    ALTER TABLE order_info 
                    ADD UNIQUE KEY unique_store_order (store_id, order_no)
                """)
                print("  ✓ Đã thêm unique constraint (store_id, order_no) cho order_info")
            except Error as e:
                print(f"  ⚠ Unique constraint order_info: {e}")
        
        # Tương tự cho order_summary
        cursor.execute("""
            SELECT CONSTRAINT_NAME 
            FROM information_schema.TABLE_CONSTRAINTS 
            WHERE TABLE_SCHEMA = %s 
            AND TABLE_NAME = 'order_summary' 
            AND CONSTRAINT_NAME = 'unique_store_order'
        """, (DB_CONFIG['database'],))
        if not cursor.fetchone():
            try:
                cursor.execute("ALTER TABLE order_summary DROP INDEX IF EXISTS idx_order_no")
                cursor.execute("""
                    ALTER TABLE order_summary 
                    ADD UNIQUE KEY unique_store_order (store_id, order_no)
                """)
                print("  ✓ Đã thêm unique constraint (store_id, order_no) cho order_summary")
            except Error as e:
                print(f"  ⚠ Unique constraint order_summary: {e}")
        
        connection.commit()
        
        # Kiểm tra kết quả
        print("\n" + "=" * 80)
        print("KIỂM TRA KẾT QUẢ")
        print("=" * 80)
        
        cursor.execute("SELECT id, store_code, store_name FROM stores")
        stores = cursor.fetchall()
        print(f"\nStores ({len(stores)}):")
        for store in stores:
            print(f"  • {store[2]} ({store[1]}) - ID: {store[0]}")
        
        for table in tables:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            count = cursor.fetchone()[0]
            cursor.execute(f"SELECT COUNT(DISTINCT store_id) FROM {table}")
            distinct_stores = cursor.fetchone()[0]
            print(f"\n{table}: {count} records, {distinct_stores} stores")
        
        print("\n" + "=" * 80)
        print("✓ MIGRATION HOÀN TẤT!")
        print("=" * 80)
        
        return True
        
    except Error as e:
        if connection:
            connection.rollback()
        print(f"\n✗ Lỗi: {e}")
        return False
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()

if __name__ == '__main__':
    migrate()

