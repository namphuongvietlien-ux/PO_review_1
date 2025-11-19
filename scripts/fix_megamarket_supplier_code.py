#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script để sửa database schema cho phép supplier_code NULL
"""

import mysql.connector
from config import DB_CONFIG

def fix_supplier_code():
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        print("→ Đang sửa supplier_code cho phép NULL...")
        cursor.execute("ALTER TABLE order_info MODIFY COLUMN supplier_code VARCHAR(50) NULL")
        conn.commit()
        
        print("✓ Đã sửa supplier_code cho phép NULL thành công!")
        
        cursor.close()
        conn.close()
        
    except mysql.connector.Error as err:
        print(f"✗ Lỗi MySQL: {err}")
    except Exception as e:
        print(f"✗ Lỗi: {e}")

if __name__ == '__main__':
    fix_supplier_code()

