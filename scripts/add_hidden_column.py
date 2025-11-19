#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script để thêm cột is_hidden vào bảng order_info
"""

import mysql.connector
from mysql.connector import Error
import sys
import os

# Thêm thư mục hiện tại vào path để import
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pdf_to_db import DB_CONFIG

def add_hidden_column():
    """Thêm cột is_hidden vào order_info"""
    connection = None
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        if not connection:
            print("✗ Không thể kết nối database")
            return False
        
        cursor = connection.cursor()
        
        # Kiểm tra xem cột đã tồn tại chưa
        cursor.execute("""
            SELECT COLUMN_NAME 
            FROM INFORMATION_SCHEMA.COLUMNS 
            WHERE TABLE_SCHEMA = %s 
            AND TABLE_NAME = 'order_info' 
            AND COLUMN_NAME = 'is_hidden'
        """, (DB_CONFIG['database'],))
        
        if cursor.fetchone():
            print("✓ Cột is_hidden đã tồn tại trong order_info")
        else:
            # Thêm cột is_hidden
            cursor.execute("""
                ALTER TABLE order_info 
                ADD COLUMN is_hidden TINYINT(1) DEFAULT 0 COMMENT '0 = hiển thị, 1 = ẩn'
            """)
            print("✓ Đã thêm cột is_hidden vào order_info")
        
        # Kiểm tra và tạo index
        cursor.execute("""
            SELECT INDEX_NAME 
            FROM INFORMATION_SCHEMA.STATISTICS 
            WHERE TABLE_SCHEMA = %s 
            AND TABLE_NAME = 'order_info' 
            AND INDEX_NAME = 'idx_order_info_is_hidden'
        """, (DB_CONFIG['database'],))
        
        if not cursor.fetchone():
            cursor.execute("""
                CREATE INDEX idx_order_info_is_hidden ON order_info(is_hidden)
            """)
            print("✓ Đã tạo index cho cột is_hidden")
        else:
            print("✓ Index idx_order_info_is_hidden đã tồn tại")
        
        connection.commit()
        print("\n✓ Hoàn thành!")
        return True
        
    except Error as e:
        if connection:
            connection.rollback()
        print(f"✗ Lỗi database: {e}")
        return False
    except Exception as e:
        if connection:
            connection.rollback()
        print(f"✗ Lỗi: {e}")
        return False
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()


if __name__ == '__main__':
    print("Đang thêm cột is_hidden vào bảng order_info...\n")
    success = add_hidden_column()
    
    if not success:
        sys.exit(1)

