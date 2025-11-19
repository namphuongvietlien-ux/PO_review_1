"""
Script để backup và chạy migration database cho multi-store
"""

import mysql.connector
from mysql.connector import Error
import os
from datetime import datetime
import subprocess
import sys
import io

# Fix encoding cho Windows console
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# Cấu hình MySQL
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'user': os.getenv('DB_USER', 'root'),
    'password': os.getenv('DB_PASSWORD', ''),  # Nhập mật khẩu MySQL của bạn
    'database': os.getenv('DB_NAME', 'po'),
    'charset': 'utf8mb4'
}

def backup_database():
    """Backup database trước khi migration"""
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_file = f'backup_po_{timestamp}.sql'
    
    print(f"📦 Đang backup database '{DB_CONFIG['database']}'...")
    print(f"   File backup: {backup_file}")
    
    # Sử dụng mysqldump
    try:
        # Build command
        cmd = [
            'mysqldump',
            f'-u{DB_CONFIG["user"]}',
            f'-p{DB_CONFIG["password"]}' if DB_CONFIG['password'] else '',
            '--single-transaction',
            '--routines',
            '--triggers',
            DB_CONFIG['database']
        ]
        
        # Remove empty password argument
        if not DB_CONFIG['password']:
            cmd.remove('-p')
        
        with open(backup_file, 'w', encoding='utf-8') as f:
            result = subprocess.run(cmd, stdout=f, stderr=subprocess.PIPE, text=True)
        
        if result.returncode == 0:
            print(f"✓ Backup thành công: {backup_file}")
            return True
        else:
            print(f"✗ Lỗi khi backup: {result.stderr}")
            return False
            
    except FileNotFoundError:
        print("✗ Không tìm thấy mysqldump. Vui lòng đảm bảo MySQL đã được cài đặt và trong PATH.")
        print("   Hoặc bạn có thể backup thủ công bằng MySQL Workbench hoặc phpMyAdmin.")
        return False
    except Exception as e:
        print(f"✗ Lỗi khi backup: {e}")
        return False

def run_migration():
    """Chạy migration script"""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    sql_dir = os.path.join(os.path.dirname(script_dir), 'sql')
    migration_file = os.path.join(sql_dir, 'database_multi_store.sql')
    
    if not os.path.exists(migration_file):
        print(f"✗ Không tìm thấy file migration: {migration_file}")
        return False
    
    print(f"🔄 Đang chạy migration từ file: {migration_file}")
    
    connection = None
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        if not connection:
            print("✗ Không thể kết nối database")
            return False
        
        cursor = connection.cursor()
        
        # Đọc file SQL
        with open(migration_file, 'r', encoding='utf-8') as f:
            sql_content = f.read()
        
        # Tách các câu lệnh SQL (tạm thời dùng split đơn giản)
        # Lưu ý: Cần xử lý tốt hơn cho các stored procedures, functions
        statements = []
        current_statement = ""
        
        for line in sql_content.split('\n'):
            # Bỏ comment
            if line.strip().startswith('--'):
                continue
            
            current_statement += line + '\n'
            
            # Kết thúc statement khi gặp dấu ;
            if line.strip().endswith(';'):
                if current_statement.strip():
                    statements.append(current_statement.strip())
                current_statement = ""
        
        # Thêm statement cuối nếu có
        if current_statement.strip():
            statements.append(current_statement.strip())
        
        # Thực thi từng statement
        executed = 0
        for i, statement in enumerate(statements, 1):
            if not statement or statement.strip() == '':
                continue
            
            try:
                # Xử lý multi-statement (như CREATE TABLE với nhiều dòng)
                for sub_stmt in statement.split(';'):
                    sub_stmt = sub_stmt.strip()
                    if sub_stmt:
                        cursor.execute(sub_stmt)
                        executed += 1
            except Error as e:
                # Một số lỗi có thể bỏ qua (như table đã tồn tại)
                if 'already exists' in str(e).lower() or 'duplicate' in str(e).lower():
                    print(f"  ⚠ Bỏ qua (đã tồn tại): {statement[:50]}...")
                else:
                    print(f"  ✗ Lỗi ở statement {i}: {e}")
                    print(f"     Statement: {statement[:100]}...")
                    raise
        
        connection.commit()
        print(f"✓ Migration hoàn thành! Đã thực thi {executed} statements.")
        
        # Kiểm tra kết quả
        print("\n📊 Kiểm tra kết quả:")
        
        # Kiểm tra bảng stores
        cursor.execute("SELECT COUNT(*) FROM stores")
        store_count = cursor.fetchone()[0]
        print(f"   - Bảng stores: {store_count} records")
        
        if store_count > 0:
            cursor.execute("SELECT id, store_code, store_name FROM stores")
            stores = cursor.fetchall()
            for store in stores:
                print(f"     • {store[1]} ({store[2]}) - ID: {store[0]}")
        
        # Kiểm tra order_info có store_id chưa
        cursor.execute("SHOW COLUMNS FROM order_info LIKE 'store_id'")
        has_store_id = cursor.fetchone()
        if has_store_id:
            print("   - ✓ Bảng order_info đã có cột store_id")
        else:
            print("   - ✗ Bảng order_info chưa có cột store_id")
        
        cursor.close()
        return True
        
    except Error as e:
        if connection:
            connection.rollback()
        print(f"✗ Lỗi khi migration: {e}")
        return False
    finally:
        if connection and connection.is_connected():
            connection.close()

def main():
    """Hàm main"""
    print("=" * 80)
    print("Database Migration cho Multi-Store System")
    print("=" * 80)
    print()
    
    # Kiểm tra password
    if not DB_CONFIG['password']:
        print("⚠ Cảnh báo: Mật khẩu MySQL chưa được cấu hình.")
        print("   Vui lòng chỉnh sửa DB_CONFIG trong script này hoặc set environment variable DB_PASSWORD")
        response = input("   Bạn có muốn tiếp tục với mật khẩu rỗng? (y/n): ")
        if response.lower() != 'y':
            return
    
    # Backup
    print("\n" + "=" * 80)
    print("BƯỚC 1: BACKUP DATABASE")
    print("=" * 80)
    backup_success = backup_database()
    
    if not backup_success:
        response = input("\n⚠ Backup không thành công. Bạn có muốn tiếp tục migration? (y/n): ")
        if response.lower() != 'y':
            print("✗ Đã hủy migration.")
            return
    
    # Migration
    print("\n" + "=" * 80)
    print("BƯỚC 2: CHẠY MIGRATION")
    print("=" * 80)
    
    response = input("\n⚠ Bạn có chắc muốn chạy migration? (y/n): ")
    if response.lower() != 'y':
        print("✗ Đã hủy migration.")
        return
    
    if run_migration():
        print("\n" + "=" * 80)
        print("✓ MIGRATION HOÀN TẤT!")
        print("=" * 80)
        print("\nBước tiếp theo:")
        print("1. Kiểm tra dữ liệu trong database")
        print("2. Test upload file PDF với format GO!, BHX, Emart")
        print("3. Verify store_id được gán đúng")
    else:
        print("\n" + "=" * 80)
        print("✗ MIGRATION THẤT BẠI!")
        print("=" * 80)
        print("\nVui lòng:")
        print("1. Kiểm tra lỗi ở trên")
        print("2. Restore từ backup nếu cần")
        print("3. Sửa lỗi và thử lại")

if __name__ == '__main__':
    main()

