"""
Script để thêm database indexes cho tối ưu performance
Chạy: python scripts/add_database_indexes.py
"""
import mysql.connector
from mysql.connector import Error
import os
import sys

# Thêm thư mục gốc vào path để import config
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from config import DB_CONFIG
except ImportError:
    DB_CONFIG = {
        'host': os.getenv('DB_HOST', 'localhost'),
        'user': os.getenv('DB_USER', 'root'),
        'password': os.getenv('DB_PASSWORD', ''),
        'database': os.getenv('DB_NAME', 'po'),
        'charset': 'utf8mb4'
    }

def add_indexes():
    """Thêm indexes vào database"""
    connection = None
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        cursor = connection.cursor()
        
        print("Đang thêm indexes vào database...")
        
        # Indexes cho order_info table
        indexes = [
            ("idx_order_date", "order_info", "order_date"),
            ("idx_store_order", "order_info", "store_id, order_no"),
            ("idx_supplier", "order_info", "supplier_code"),
            ("idx_hidden", "order_info", "is_hidden"),
            ("idx_store_date_hidden", "order_info", "store_id, order_date, is_hidden"),
            ("idx_parties_store_order", "order_parties", "store_id, order_no"),
            ("idx_items_store_order", "order_items", "store_id, order_no"),
            ("idx_summary_store_order", "order_summary", "store_id, order_no"),
        ]
        
        for index_name, table_name, columns in indexes:
            try:
                # Kiểm tra xem index đã tồn tại chưa
                cursor.execute(f"""
                    SELECT COUNT(*) 
                    FROM information_schema.statistics 
                    WHERE table_schema = %s 
                    AND table_name = %s 
                    AND index_name = %s
                """, (DB_CONFIG['database'], table_name, index_name))
                
                if cursor.fetchone()[0] == 0:
                    # Tạo index
                    cursor.execute(f"""
                        CREATE INDEX {index_name} ON {table_name}({columns})
                    """)
                    print(f"✓ Đã tạo index: {index_name} trên {table_name}({columns})")
                else:
                    print(f"⊘ Index đã tồn tại: {index_name}")
            except Error as e:
                print(f"✗ Lỗi khi tạo index {index_name}: {e}")
        
        connection.commit()
        print("\n✓ Hoàn thành! Tất cả indexes đã được thêm.")
        
    except Error as e:
        print(f"✗ Lỗi kết nối database: {e}")
        if connection:
            connection.rollback()
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()

if __name__ == '__main__':
    add_indexes()

