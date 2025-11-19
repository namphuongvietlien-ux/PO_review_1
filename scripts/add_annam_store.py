#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script để thêm cửa hàng Ân Nam vào database
"""

import mysql.connector
from mysql.connector import Error
import sys
import os

# Thêm thư mục hiện tại vào path để import
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pdf_to_db import DB_CONFIG

def add_annam_store():
    """Thêm cửa hàng Ân Nam vào database"""
    connection = None
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        if not connection:
            print("✗ Không thể kết nối database")
            return False
        
        cursor = connection.cursor()
        
        # Thêm store Ân Nam
        cursor.execute("""
            INSERT INTO stores (store_code, store_name, pdf_format, description, status)
            VALUES ('ANNAM', 'Ân Nam', 'ANNAM_PO', 'Cửa hàng Ân Nam - Công ty Cổ phần Sài Gòn HD', 'active')
            ON DUPLICATE KEY UPDATE 
                store_name = VALUES(store_name),
                pdf_format = VALUES(pdf_format),
                description = VALUES(description),
                status = VALUES(status)
        """)
        
        connection.commit()
        print("✓ Đã thêm Ân Nam vào database")
        
        cursor.close()
        return True
        
    except Error as e:
        print(f"✗ Lỗi: {e}")
        return False
    finally:
        if connection and connection.is_connected():
            connection.close()

if __name__ == '__main__':
    add_annam_store()

