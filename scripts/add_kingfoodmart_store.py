#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script để thêm cửa hàng Kingfoodmart vào database
"""

import mysql.connector
from mysql.connector import Error
import sys
import os

# Thêm thư mục hiện tại vào path để import
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pdf_to_db import DB_CONFIG

def add_kingfoodmart_store():
    """Thêm cửa hàng Kingfoodmart vào database"""
    connection = None
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        if not connection:
            print("✗ Không thể kết nối database")
            return False
        
        cursor = connection.cursor()
        
        # Thêm store Kingfoodmart
        cursor.execute("""
            INSERT INTO stores (store_code, store_name, pdf_format, description, status)
            VALUES ('KINGFOODMART', 'Kingfoodmart', 'KINGFOODMART_PO', 'Cửa hàng Kingfoodmart - Đơn Đặt Hàng', 'active')
            ON DUPLICATE KEY UPDATE
                store_name = VALUES(store_name),
                pdf_format = VALUES(pdf_format),
                description = VALUES(description)
        """)
        
        connection.commit()
        print("✓ Đã thêm cửa hàng Kingfoodmart vào database")
        
        # Kiểm tra
        cursor.execute("SELECT id, store_code, store_name FROM stores WHERE store_code = 'KINGFOODMART'")
        result = cursor.fetchone()
        if result:
            print(f"  → Store ID: {result[0]}, Code: {result[1]}, Name: {result[2]}")
        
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
    print("Đang thêm cửa hàng Kingfoodmart vào database...\n")
    success = add_kingfoodmart_store()
    
    if not success:
        sys.exit(1)

