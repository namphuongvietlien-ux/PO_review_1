#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script cập nhật tất cả password hash sang format werkzeug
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

# Mật khẩu mặc định cho các users
DEFAULT_PASSWORDS = {
    'admin': 'admin@123',
    'go_admin': 'go123',
    'bhx_admin': 'bhx123',
    'emart_admin': 'emart123',
    'coop_admin': 'coop123',
    'guardian_admin': 'guardian123',
    'kingfoodmart_admin': 'kfm123',
    'annam_admin': 'annam123',
    'megamarket_admin': 'mm123',
    'lotte_admin': 'lotte123'
}

def fix_all_passwords():
    """Cập nhật tất cả password hash sang format werkzeug"""
    connection = None
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        cursor = connection.cursor(dictionary=True)
        
        print("="*60)
        print("Cập nhật password hash cho tất cả users")
        print("="*60)
        print()
        
        # Lấy tất cả users
        cursor.execute("SELECT id, username, password_hash FROM users")
        users = cursor.fetchall()
        
        updated_count = 0
        for user in users:
            user_id = user['id']
            username = user['username']
            old_hash = user['password_hash']
            
            # Kiểm tra hash có đúng format werkzeug không
            is_valid_format = old_hash and old_hash.startswith(('pbkdf2:', 'scrypt:', 'argon2:'))
            
            if is_valid_format:
                print(f"✓ {username}: Password hash đã đúng format (bỏ qua)")
                continue
            
            # Lấy password mặc định hoặc yêu cầu user nhập
            password = DEFAULT_PASSWORDS.get(username)
            
            if not password:
                print(f"⚠ {username}: Không có password mặc định, bỏ qua")
                continue
            
            # Tạo hash mới với werkzeug
            new_hash = generate_password_hash(password)
            
            # Update database
            cursor.execute("""
                UPDATE users 
                SET password_hash = %s,
                    updated_at = NOW()
                WHERE id = %s
            """, (new_hash, user_id))
            
            print(f"✓ {username}: Đã cập nhật password hash (password: {password})")
            updated_count += 1
        
        connection.commit()
        
        print()
        print("="*60)
        print(f"✅ Hoàn thành! Đã cập nhật {updated_count} users")
        print("="*60)
        
    except Error as e:
        print(f"✗ Lỗi: {e}")
        return False
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()
    
    return True

if __name__ == '__main__':
    fix_all_passwords()

