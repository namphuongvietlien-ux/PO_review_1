from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_cors import CORS
from flask_caching import Cache
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
import mysql.connector
from mysql.connector import Error
from mysql.connector.pooling import MySQLConnectionPool
from datetime import datetime
import sys
import io
import os
import logging
from logging.handlers import RotatingFileHandler
from werkzeug.utils import secure_filename
from werkzeug.security import check_password_hash, generate_password_hash
from functools import wraps
from pdf_to_db import read_pdf, extract_data_with_gpt, save_to_database, clean_currency_value
from pdf_format_detector import detect_pdf_format, get_store_id_from_code

# Load environment variables từ .env file (nếu có)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv không bắt buộc

# Không cần fix encoding ở đây vì Flask tự xử lý

app = Flask(__name__)

# Cấu hình Logging (luôn bật, kể cả trong debug mode)
os.makedirs('logs', exist_ok=True)

# File handler với rotation
file_handler = RotatingFileHandler(
    'logs/app.log', 
    maxBytes=10240000,  # 10MB
    backupCount=10
)
file_handler.setFormatter(logging.Formatter(
    '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
))
file_handler.setLevel(logging.INFO)

# Console handler (cho development)
# Sử dụng StreamHandler với encoding='utf-8' và errors='replace' để tránh lỗi encoding trên Windows
console_handler = logging.StreamHandler(sys.stdout)
# Cấu hình để xử lý encoding errors gracefully
if hasattr(console_handler.stream, 'reconfigure'):
    try:
        console_handler.stream.reconfigure(encoding='utf-8', errors='replace')
    except (AttributeError, ValueError):
        pass  # Nếu không thể reconfigure, bỏ qua
console_handler.setLevel(logging.DEBUG if app.debug else logging.INFO)
console_handler.setFormatter(logging.Formatter(
    '%(asctime)s - %(levelname)s - %(message)s'
))

app.logger.addHandler(file_handler)
if app.debug:
    app.logger.addHandler(console_handler)
app.logger.setLevel(logging.DEBUG if app.debug else logging.INFO)
app.logger.info('Application startup')

# Cấu hình CORS - Giới hạn cho security
CORS(app, resources={
    r"/api/*": {
        "origins": os.getenv('ALLOWED_ORIGINS', '*').split(','),
        "methods": ["GET", "POST", "DELETE", "PUT"],
        "allow_headers": ["Content-Type", "Authorization"]
    }
})

# Secret key - Bắt buộc từ environment trong production
secret_key = os.getenv('SECRET_KEY')
if not secret_key:
    if os.getenv('FLASK_ENV') == 'production':
        raise ValueError("SECRET_KEY environment variable is required in production!")
    secret_key = 'dev-secret-key-change-in-production-2024'
    app.logger.warning("WARNING: Using default SECRET_KEY. Change this in production!")

app.secret_key = secret_key

# ============================================
# Cấu hình Caching
# ============================================
cache_config = {
    'CACHE_TYPE': 'simple',  # 'simple' cho development, 'redis' cho production
    'CACHE_DEFAULT_TIMEOUT': 3600  # 1 giờ
}

# Nếu có Redis URL trong env, dùng Redis
redis_url = os.getenv('REDIS_URL')
if redis_url:
    cache_config['CACHE_TYPE'] = 'redis'
    cache_config['CACHE_REDIS_URL'] = redis_url

cache = Cache(app, config=cache_config)
app.logger.info(f"Cache initialized: {cache_config['CACHE_TYPE']}")

# ============================================
# Cấu hình Rate Limiting
# ============================================
limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"],
    storage_uri=os.getenv('REDIS_URL', 'memory://'),  # Dùng Redis nếu có, không thì memory
    strategy="fixed-window"
)
app.logger.info("Rate limiter initialized")

# Cấu hình upload
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'pdf', 'txt'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max

# Tạo thư mục upload nếu chưa có
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    """Kiểm tra file extension có được phép không"""
    if not filename or '.' not in filename:
        return False
    ext = filename.rsplit('.', 1)[1].lower()
    return ext in ALLOWED_EXTENSIONS

def validate_file_size(file):
    """Validate file size"""
    if file.content_length and file.content_length > app.config['MAX_CONTENT_LENGTH']:
        return False
    return True

# ============================================
# Admin Authentication Decorators
# ============================================
def login_required(f):
    """Decorator yêu cầu đăng nhập"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('admin.admin_login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    """Decorator yêu cầu quyền admin"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('admin.admin_login'))
        if session.get('role') != 'super_admin' and session.get('role') != 'store_admin':
            return jsonify({'error': 'Không có quyền truy cập'}), 403
        return f(*args, **kwargs)
    return decorated_function

# Cấu hình MySQL (có thể đọc từ environment variables)
try:
    from config import DB_CONFIG
except ImportError:
    DB_CONFIG = {
        'host': os.getenv('DB_HOST', 'localhost'),
        'user': os.getenv('DB_USER', 'root'),
        'password': os.getenv('DB_PASSWORD', ''),
        'database': os.getenv('DB_NAME', 'po'),
        'charset': 'utf8mb4'
    }

# Database Connection Pool (Tối ưu performance)
_db_pool = None

def init_db_pool():
    """Khởi tạo connection pool"""
    global _db_pool
    if _db_pool is None:
        try:
            pool_config = DB_CONFIG.copy()
            pool_config['pool_name'] = 'mypool'
            pool_config['pool_size'] = int(os.getenv('DB_POOL_SIZE', '5'))
            pool_config['pool_reset_session'] = True
            
            _db_pool = MySQLConnectionPool(**pool_config)
            app.logger.info(f"Database connection pool initialized (size: {pool_config['pool_size']})")
        except Error as e:
            app.logger.error(f"✗ Failed to create connection pool: {e}")
            _db_pool = None
    return _db_pool

def get_db_connection():
    """Lấy connection từ pool (hoặc tạo mới nếu pool không có)"""
    try:
        pool = init_db_pool()
        if pool:
            return pool.get_connection()
        else:
            # Fallback: tạo connection thông thường
            return mysql.connector.connect(**DB_CONFIG)
    except Error as e:
        app.logger.error(f"Lỗi kết nối MySQL: {e}")
        return None

# ============================================
# Register Blueprints (Routes)
# ============================================
from routes import register_blueprints
register_blueprints(app)

# Apply rate limiting cho upload endpoints sau khi register blueprints
# Rate limiting sẽ được apply tự động thông qua default_limits (200/day, 50/hour)
# Override cho upload endpoints: 10 files/phút
try:
    limiter.limit("10 per minute")(app.view_functions.get('upload.upload_pdf'))
    limiter.limit("10 per minute")(app.view_functions.get('upload.upload_megamarket'))
except (KeyError, AttributeError) as e:
    app.logger.warning(f"Could not apply rate limiting to upload endpoints: {e}")

# ============================================
# Application Entry Point
# ============================================
if __name__ == '__main__':
    # Debug mode: True trong development, False trong production
    debug_mode = os.getenv('FLASK_ENV') != 'production'
    app.run(debug=debug_mode, host='0.0.0.0', port=5000)
