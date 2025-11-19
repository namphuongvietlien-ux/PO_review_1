#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script cập nhật mật khẩu và thông tin user admin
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

# Đọc cấu hình từ config.py hoặc environment variables
try:
    from config import DB_CONFIG
except ImportError:
    DB_CONFIG = {
        'host': os.getenv('DB_HOST', 'localhost'),
        'user': os.getenv('DB_USER', 'root'),
        'password': os.getenv('DB_PASSWORD', ''),
        'database': os.getenv('DB_NAME', 'po_review'),
        'charset': 'utf8mb4'
    }

def update_admin_user():
    """Cập nhật thông tin user admin"""
    connection = None
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        cursor = connection.cursor(dictionary=True)
        
        # Thông tin mới cho admin
        username = 'admin'
        new_password = 'admin@123'
        full_name = 'SUPER ADMIN'
        
        # Hash password mới
        password_hash = generate_password_hash(new_password)
        
        print("="*60)
        print("Cập nhật thông tin Super Admin")
        print("="*60)
        print(f"Username: {username}")
        print(f"Full Name: {full_name}")
        print(f"Password: {new_password}")
        print()
        
        # Kiểm tra user có tồn tại không
        cursor.execute("SELECT id, username, full_name FROM users WHERE username = %s", (username,))
        user = cursor.fetchone()
        
        if not user:
            print(f"✗ User '{username}' không tồn tại!")
            print("Đang tạo user mới...")
            cursor.execute("""
                INSERT INTO users (username, password_hash, full_name, email, role, status)
                VALUES (%s, %s, %s, %s, 'super_admin', 'active')
            """, (username, password_hash, full_name, 'admin@example.com'))
            print(f"✓ Đã tạo user '{username}' mới")
        else:
            print(f"✓ Tìm thấy user: {user['username']} (ID: {user['id']})")
            print(f"  Full name cũ: {user['full_name']}")
            print("Đang cập nhật...")
            
            # Update user
            cursor.execute("""
                UPDATE users 
                SET password_hash = %s,
                    full_name = %s,
                    updated_at = NOW()
                WHERE username = %s
            """, (password_hash, full_name, username))
            print(f"✓ Đã cập nhật user '{username}'")
        
        connection.commit()
        
        # Xác nhận lại
        cursor.execute("SELECT username, full_name, role FROM users WHERE username = %s", (username,))
        updated_user = cursor.fetchone()
        
        print()
        print("="*60)
        print("✅ Hoàn thành!")
        print("="*60)
        print(f"Username: {updated_user['username']}")
        print(f"Full Name: {updated_user['full_name']}")
        print(f"Role: {updated_user['role']}")
        print(f"Password: {new_password}")
        print()
        print("Bạn có thể đăng nhập với:")
        print(f"  Username: {username}")
        print(f"  Password: {new_password}")
        
    except Error as e:
        print(f"✗ Lỗi: {e}")
        return False
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()
    
    return True

if __name__ == '__main__':
    update_admin_user()

