#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script để thêm cửa hàng MegaMarket vào database
"""

import mysql.connector
from mysql.connector import Error
import sys
import os

# Thêm thư mục hiện tại vào path để import
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pdf_to_db import DB_CONFIG

def add_megamarket_store():
    """Thêm cửa hàng MegaMarket vào database"""
    connection = None
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        if not connection:
            print("✗ Không thể kết nối database")
            return False
        
        cursor = connection.cursor()
        
        # Thêm store MegaMarket
        cursor.execute("""
            INSERT INTO stores (store_code, store_name, pdf_format, description, status)
            VALUES ('MEGAMARKET', 'MegaMarket', 'MEGAMARKET_PO', 'Cửa hàng MegaMarket - MMVN Export Order', 'active')
            ON DUPLICATE KEY UPDATE 
                store_name = VALUES(store_name),
                pdf_format = VALUES(pdf_format),
                description = VALUES(description);
        """)
        connection.commit()
        print("✓ Đã thêm MegaMarket vào database")
        return True
    except Error as e:
        print(f"✗ Lỗi khi thêm MegaMarket vào database: {e}")
        return False
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()

if __name__ == "__main__":
    add_megamarket_store()

