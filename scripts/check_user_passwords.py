#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script kiểm tra password hash của tất cả users
"""

import mysql.connector
from mysql.connector import Error
from werkzeug.security import check_password_hash, generate_password_hash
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

def check_users():
    """Kiểm tra password hash của tất cả users"""
    connection = None
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        cursor = connection.cursor(dictionary=True)
        
        cursor.execute("SELECT id, username, password_hash, full_name, role FROM users")
        users = cursor.fetchall()
        
        print("="*60)
        print("Kiểm tra password hash của tất cả users")
        print("="*60)
        print()
        
        for user in users:
            user_id = user['id']
            username = user['username']
            password_hash = user['password_hash']
            full_name = user['full_name']
            role = user['role']
            
            print(f"User ID: {user_id}")
            print(f"  Username: {username}")
            print(f"  Full Name: {full_name}")
            print(f"  Role: {role}")
            
            if not password_hash:
                print(f"  ✗ Password hash: NULL hoặc rỗng!")
            elif len(password_hash) < 20:
                print(f"  ✗ Password hash quá ngắn: {password_hash[:50]}")
            elif not password_hash.startswith(('pbkdf2:', 'scrypt:', 'argon2:')):
                print(f"  ✗ Password hash không đúng format: {password_hash[:50]}...")
            else:
                print(f"  ✓ Password hash: {password_hash[:50]}... (length: {len(password_hash)})")
            
            print()
        
    except Error as e:
        print(f"✗ Lỗi: {e}")
        return False
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()
    
    return True

if __name__ == '__main__':
    check_users()

