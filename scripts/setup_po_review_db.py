#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script thiết lập database po_review
Tạo database và chạy tất cả các file SQL cần thiết
"""

import mysql.connector
from mysql.connector import Error
import sys
import io
import os
import re

# Fix encoding for Windows
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# Đọc cấu hình từ config.py hoặc environment variables
try:
    from config import DB_CONFIG
    db_config = DB_CONFIG.copy()
    # Xóa database để có thể tạo mới
    db_config.pop('database', None)
except ImportError:
    db_config = {
        'host': os.getenv('DB_HOST', 'localhost'),
        'user': os.getenv('DB_USER', 'root'),
        'password': os.getenv('DB_PASSWORD', ''),
        'charset': 'utf8mb4'
    }

DATABASE_NAME = 'po_review'

def create_database():
    """Tạo database nếu chưa tồn tại"""
    try:
        connection = mysql.connector.connect(**db_config)
        cursor = connection.cursor()
        
        # Kiểm tra database có tồn tại không
        cursor.execute(f"SHOW DATABASES LIKE '{DATABASE_NAME}'")
        result = cursor.fetchone()
        
        if not result:
            print(f"⚠ Database '{DATABASE_NAME}' chưa tồn tại. Đang tạo...")
            cursor.execute(f"CREATE DATABASE {DATABASE_NAME} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
            connection.commit()
            print(f"✓ Đã tạo database '{DATABASE_NAME}'")
        else:
            print(f"✓ Database '{DATABASE_NAME}' đã tồn tại")
        
        cursor.close()
        connection.close()
        return True
    except Error as e:
        print(f"✗ Lỗi tạo database: {e}")
        return False

def execute_sql_file(filename, database=DATABASE_NAME):
    """Chạy file SQL"""
    if not os.path.exists(filename):
        print(f"⚠ File không tồn tại: {filename}")
        return False
    
    try:
        # Kết nối với database cụ thể
        connection_config = db_config.copy()
        connection_config['database'] = database
        connection = mysql.connector.connect(**connection_config)
        cursor = connection.cursor()
        
        print(f"✓ Đã kết nối với database: {database}")
        
        # Đọc file SQL
        with open(filename, 'r', encoding='utf-8') as file:
            sql_script = file.read()
        
        # Thay thế USE po; hoặc USE po_review; bằng USE po_review;
        sql_script = re.sub(r'USE\s+po\s*;', f'USE {database};', sql_script, flags=re.IGNORECASE)
        sql_script = re.sub(r'USE\s+po_review\s*;', f'USE {database};', sql_script, flags=re.IGNORECASE)
        
        # Loại bỏ các dòng comment
        lines = []
        for line in sql_script.split('\n'):
            line = line.strip()
            # Bỏ qua dòng trống và comment
            if line and not line.startswith('--'):
                # Loại bỏ comment ở cuối dòng
                if '--' in line:
                    line = line[:line.index('--')].strip()
                if line:
                    lines.append(line)
        
        # Ghép lại thành một chuỗi
        full_script = ' '.join(lines)
        
        # Tách các câu lệnh SQL (tách theo dấu ;)
        statements = []
        current_statement = []
        for line in lines:
            if line:
                current_statement.append(line)
                if line.endswith(';'):
                    statement = ' '.join(current_statement).rstrip(';').strip()
                    # Bỏ qua USE statement vì đã kết nối trực tiếp
                    if statement and not statement.upper().startswith('USE '):
                        statements.append(statement)
                    current_statement = []
        
        # Nếu còn statement chưa kết thúc bằng ;
        if current_statement:
            statement = ' '.join(current_statement).strip()
            if statement and not statement.upper().startswith('USE '):
                statements.append(statement)
        
        # Chạy từng câu lệnh
        success_count = 0
        for i, statement in enumerate(statements, 1):
            if statement:
                try:
                    # Xử lý ALTER TABLE với IF NOT EXISTS (MySQL không hỗ trợ trực tiếp)
                    if 'ADD COLUMN IF NOT EXISTS' in statement.upper():
                        # Lấy tên bảng và cột
                        match = re.search(r'ALTER\s+TABLE\s+(\w+)\s+ADD\s+COLUMN\s+IF\s+NOT\s+EXISTS\s+(\w+)', statement, re.IGNORECASE)
                        if match:
                            table_name = match.group(1)
                            column_name = match.group(2)
                            # Kiểm tra cột đã tồn tại chưa
                            cursor.execute(f"""
                                SELECT COUNT(*) 
                                FROM INFORMATION_SCHEMA.COLUMNS 
                                WHERE TABLE_SCHEMA = '{database}' 
                                AND TABLE_NAME = '{table_name}' 
                                AND COLUMN_NAME = '{column_name}'
                            """)
                            if cursor.fetchone()[0] == 0:
                                # Thay thế IF NOT EXISTS bằng câu lệnh thông thường
                                statement = re.sub(r'IF\s+NOT\s+EXISTS\s+', '', statement, flags=re.IGNORECASE)
                                cursor.execute(statement)
                                print(f"✓ Đã thêm cột {column_name} vào bảng {table_name}")
                            else:
                                print(f"⚠ Cột {column_name} đã tồn tại trong bảng {table_name} (bỏ qua)")
                        else:
                            cursor.execute(statement)
                    else:
                        cursor.execute(statement)
                    
                    success_count += 1
                    
                    # Lấy tên bảng từ CREATE TABLE hoặc ALTER TABLE
                    if 'CREATE TABLE' in statement.upper():
                        match = re.search(r'CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)', statement, re.IGNORECASE)
                        table_name = match.group(1) if match else 'unknown'
                        print(f"✓ Đã tạo bảng: {table_name}")
                    elif 'INSERT INTO' in statement.upper():
                        match = re.search(r'INSERT\s+INTO\s+(\w+)', statement, re.IGNORECASE)
                        table_name = match.group(1) if match else 'unknown'
                        print(f"✓ Đã insert dữ liệu vào: {table_name}")
                    elif i % 10 == 0:
                        print(f"✓ Đã chạy {i}/{len(statements)} câu lệnh...")
                        
                except Error as e:
                    # Bỏ qua lỗi nếu bảng/cột đã tồn tại
                    error_msg = str(e).lower()
                    if any(code in str(e) for code in ['1050', '1060', '1061', '1062']) or \
                       'already exists' in error_msg or \
                       'duplicate' in error_msg:
                        print(f"⚠ {e} (bỏ qua)")
                    else:
                        print(f"✗ Lỗi ở câu lệnh {i}: {e}")
                        print(f"  Câu lệnh: {statement[:200]}...")
        
        connection.commit()
        print(f"\n✓ Hoàn thành! Đã chạy {success_count}/{len(statements)} câu lệnh thành công trong file {os.path.basename(filename)}")
        
    except Error as e:
        print(f"✗ Lỗi kết nối MySQL: {e}")
        print("\nVui lòng kiểm tra:")
        print("1. MySQL đang chạy")
        print(f"2. Database '{database}' đã tồn tại")
        print("3. Thông tin kết nối MySQL (host, user, password)")
        return False
    finally:
        if 'connection' in locals() and connection.is_connected():
            cursor.close()
            connection.close()
    
    return True

def main():
    print("="*60)
    print("Thiết lập Database MySQL: po_review")
    print("="*60 + "\n")
    
    # Bước 1: Tạo database
    print("📋 Bước 1: Kiểm tra và tạo database...")
    if not create_database():
        print("✗ Không thể tạo database. Dừng script.")
        sys.exit(1)
    print()
    
    # Bước 2: Chạy các file SQL theo thứ tự
    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_dir = os.path.dirname(script_dir)
    sql_dir = os.path.join(project_dir, 'sql')
    
    sql_files = [
        'database.sql',              # 1. Tạo bảng cơ bản
        'database_multi_store.sql',  # 2. Migration multi-store
        'database_admin.sql',        # 3. Tạo bảng admin
        'add_indexes.sql',           # 4. Thêm indexes
        'add_hidden_column.sql',     # 5. Thêm cột hidden (nếu có)
        'fix_supplier_code_null.sql' # 6. Sửa lỗi supplier_code (nếu có)
    ]
    
    print("📋 Bước 2: Chạy các file SQL...\n")
    
    for i, sql_file in enumerate(sql_files, 1):
        file_path = os.path.join(sql_dir, sql_file)
        if os.path.exists(file_path):
            print(f"[{i}/{len(sql_files)}] Đang chạy: {sql_file}")
            print("-" * 60)
            execute_sql_file(file_path, DATABASE_NAME)
            print()
        else:
            print(f"[{i}/{len(sql_files)}] ⚠ File không tồn tại: {sql_file} (bỏ qua)\n")
    
    print("="*60)
    print("✅ Hoàn thành thiết lập database po_review!")
    print("="*60)

if __name__ == '__main__':
    main()

