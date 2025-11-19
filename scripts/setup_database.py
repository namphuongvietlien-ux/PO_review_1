import mysql.connector
from mysql.connector import Error
import sys
import io
import os

# Fix encoding for Windows
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# Cấu hình MySQL (có thể đọc từ environment variables)
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'user': os.getenv('DB_USER', 'root'),
    'password': os.getenv('DB_PASSWORD', ''),  # Thay đổi mật khẩu MySQL của bạn
    'charset': 'utf8mb4'
}

def execute_sql_file(filename, database='po'):
    """Chạy file SQL"""
    try:
        # Kết nối MySQL (không chỉ định database để có thể tạo database nếu cần)
        connection = mysql.connector.connect(**DB_CONFIG)
        cursor = connection.cursor()
        
        # Chọn database
        cursor.execute(f"USE {database}")
        print(f"✓ Đã kết nối với database: {database}")
        
        # Đọc file SQL
        with open(filename, 'r', encoding='utf-8') as file:
            sql_script = file.read()
        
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
        full_script = '\n'.join(lines)
        
        # Tách các câu lệnh SQL (tách theo dấu ; nhưng giữ nguyên nội dung)
        statements = []
        current_statement = []
        for line in full_script.split('\n'):
            line = line.strip()
            if line:
                current_statement.append(line)
                if line.endswith(';'):
                    # Kết thúc câu lệnh
                    statement = ' '.join(current_statement).rstrip(';').strip()
                    if statement and statement.upper() != 'USE PO':
                        statements.append(statement)
                    current_statement = []
        
        # Chạy từng câu lệnh
        for i, statement in enumerate(statements, 1):
            if statement:
                try:
                    cursor.execute(statement)
                    # Lấy tên bảng từ CREATE TABLE
                    if 'CREATE TABLE' in statement.upper():
                        import re
                        # Tìm tên bảng sau CREATE TABLE [IF NOT EXISTS]
                        match = re.search(r'CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)', statement, re.IGNORECASE)
                        table_name = match.group(1) if match else 'unknown'
                        print(f"✓ Đã tạo bảng: {table_name}")
                    else:
                        print(f"✓ Đã chạy câu lệnh {i}/{len(statements)}")
                except Error as e:
                    # Bỏ qua lỗi nếu bảng đã tồn tại
                    if "1050" in str(e) or "already exists" in str(e).lower():
                        print(f"⚠ Bảng đã tồn tại (bỏ qua)")
                    else:
                        print(f"✗ Lỗi ở câu lệnh {i}: {e}")
                        print(f"  Câu lệnh: {statement[:150]}...")
        
        connection.commit()
        print(f"\n✓ Hoàn thành! Đã tạo các bảng trong database '{database}'")
        
    except Error as e:
        print(f"✗ Lỗi kết nối MySQL: {e}")
        print("\nVui lòng kiểm tra:")
        print("1. MySQL đang chạy")
        print("2. Database 'po' đã tồn tại")
        print("3. Mật khẩu MySQL trong file setup_database.py")
        return False
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()
    
    return True

if __name__ == '__main__':
    print("="*60)
    print("Thiết lập Database MySQL")
    print("="*60 + "\n")
    
    # Kiểm tra xem database có tồn tại không
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        cursor = connection.cursor()
        cursor.execute("SHOW DATABASES LIKE 'po'")
        result = cursor.fetchone()
        
        if not result:
            print("⚠ Database 'po' chưa tồn tại. Đang tạo...")
            cursor.execute("CREATE DATABASE po CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
            connection.commit()
            print("✓ Đã tạo database 'po'")
        
        cursor.close()
        connection.close()
    except Error as e:
        print(f"✗ Lỗi: {e}")
        sys.exit(1)
    
    # Chạy file SQL
    import sys
    if len(sys.argv) > 1:
        sql_file = sys.argv[1]
        # Nếu đường dẫn là relative và không tồn tại, thử tìm trong thư mục sql/
        if not os.path.isabs(sql_file) and not os.path.exists(sql_file):
            script_dir = os.path.dirname(os.path.abspath(__file__))
            sql_dir = os.path.join(os.path.dirname(script_dir), 'sql')
            potential_path = os.path.join(sql_dir, os.path.basename(sql_file))
            if os.path.exists(potential_path):
                sql_file = potential_path
    else:
        # Mặc định: chạy migration nếu file tồn tại, nếu không thì chạy database.sql
        script_dir = os.path.dirname(os.path.abspath(__file__))
        sql_dir = os.path.join(os.path.dirname(script_dir), 'sql')
        
        if os.path.exists(os.path.join(sql_dir, 'database_multi_store.sql')):
            sql_file = os.path.join(sql_dir, 'database_multi_store.sql')
            print("\n📋 Đang chạy migration cho Multi-Store System...")
        else:
            sql_file = os.path.join(sql_dir, 'database.sql')
            print("\n📋 Đang chạy setup database ban đầu...")
    
    execute_sql_file(sql_file, 'po')

