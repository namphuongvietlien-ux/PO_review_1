"""
Routes package - Tổ chức các routes thành modules riêng biệt
"""
from flask import Blueprint

# Import các blueprints
from routes.main import main_bp
from routes.orders import orders_bp
from routes.upload import upload_bp
from routes.admin import admin_bp

def register_blueprints(app):
    """Đăng ký tất cả blueprints với app"""
    app.register_blueprint(main_bp)
    app.register_blueprint(orders_bp, url_prefix='/api')
    app.register_blueprint(upload_bp, url_prefix='/api')
    app.register_blueprint(admin_bp, url_prefix='/admin')

