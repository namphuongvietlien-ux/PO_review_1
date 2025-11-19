"""
Main routes - Routes chính của ứng dụng
"""
from flask import Blueprint, render_template, jsonify
from datetime import datetime
import os

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    """Trang chủ"""
    return render_template('index.html')

@main_bp.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint để monitor system status"""
    checks = {
        'database': False,
        'disk_space': True,  # Tạm thời assume OK
        'memory': True,  # Tạm thời assume OK
        'timestamp': datetime.now().isoformat()
    }
    
    # Check database
    try:
        from app import get_db_connection
        conn = get_db_connection()
        if conn:
            conn.ping(reconnect=True, attempts=1, delay=0)
            checks['database'] = True
            conn.close()
    except Exception as e:
        checks['database_error'] = str(e)
    
    # Check disk space (simple check - xem uploads folder có thể write không)
    try:
        uploads_dir = os.path.join(os.getcwd(), 'uploads')
        os.makedirs(uploads_dir, exist_ok=True)
        test_file = os.path.join(uploads_dir, '.health_check')
        with open(test_file, 'w') as f:
            f.write('test')
        os.remove(test_file)
    except Exception as e:
        checks['disk_space'] = False
        checks['disk_space_error'] = str(e)
    
    # Determine overall status
    status = 'healthy' if all([checks['database'], checks['disk_space'], checks['memory']]) else 'unhealthy'
    
    status_code = 200 if status == 'healthy' else 503
    
    return jsonify({
        'status': status,
        'checks': checks,
        'version': '1.0.0'
    }), status_code

