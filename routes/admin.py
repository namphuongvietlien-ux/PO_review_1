"""
Admin routes - Xử lý tất cả routes liên quan đến admin panel
"""
from flask import Blueprint, request, jsonify, session, redirect, url_for, render_template, flash, current_app
from mysql.connector import Error
from datetime import datetime
from werkzeug.security import check_password_hash

# Import từ app (lazy import để tránh circular dependency)
def get_db_connection():
    """Import get_db_connection từ app module"""
    from app import get_db_connection as _get_db_connection
    return _get_db_connection()

def get_cache():
    """Import cache từ app module"""
    from app import cache
    return cache

def invalidate_stores_cache():
    """Xóa cache stores nếu cache hoạt động"""
    try:
        cache = get_cache()
        cache.delete('stores_list')
        current_app.logger.debug("Stores cache invalidated")
    except Exception as cache_error:
        current_app.logger.warning(f"Could not invalidate stores cache: {cache_error}")

from pdf_to_db import clean_currency_value
from routes.utils import login_required, admin_required

admin_bp = Blueprint('admin', __name__)

@admin_bp.route('/login', methods=['GET', 'POST'])
def admin_login():
    """Trang đăng nhập admin"""
    if request.method == 'POST':
        data = request.get_json()
        username = data.get('username')
        password = data.get('password')
        
        if not username or not password:
            return jsonify({'error': 'Vui lòng nhập đầy đủ thông tin'}), 400
        
        connection = get_db_connection()
        if not connection:
            return jsonify({'error': 'Không thể kết nối database'}), 500
        
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute("""
                SELECT u.*, s.store_name, s.store_code 
                FROM users u 
                LEFT JOIN stores s ON u.store_id = s.id 
                WHERE u.username = %s AND u.status = 'active'
            """, (username,))
            user = cursor.fetchone()
            cursor.close()
            connection.close()
            
            # Kiểm tra password hash có hợp lệ không
            if not user or not user.get('password_hash'):
                return jsonify({'error': 'Tên đăng nhập hoặc mật khẩu không đúng'}), 401
            
            # Kiểm tra password
            try:
                password_valid = check_password_hash(user['password_hash'], password)
            except (ValueError, TypeError) as e:
                current_app.logger.error(f"Lỗi kiểm tra password hash cho user {username}: {e}")
                return jsonify({'error': 'Lỗi xác thực mật khẩu. Vui lòng liên hệ quản trị viên.'}), 500
            
            if password_valid:
                # Đăng nhập thành công
                session['user_id'] = user['id']
                session['username'] = user['username']
                session['full_name'] = user['full_name']
                session['role'] = user['role']
                session['store_id'] = user['store_id']
                session['store_name'] = user.get('store_name', 'All Stores' if user['role'] == 'super_admin' else '')
                
                # Cập nhật last_login
                connection = get_db_connection()
                if connection:
                    cursor = connection.cursor()
                    cursor.execute("UPDATE users SET last_login = NOW() WHERE id = %s", (user['id'],))
                    connection.commit()
                    cursor.close()
                    connection.close()
                
                return jsonify({
                    'success': True,
                    'message': 'Đăng nhập thành công',
                    'user': {
                        'id': user['id'],
                        'username': user['username'],
                        'full_name': user['full_name'],
                        'role': user['role'],
                        'store_id': user['store_id'],
                        'store_name': session['store_name']
                    }
                })
            else:
                return jsonify({'error': 'Tên đăng nhập hoặc mật khẩu không đúng'}), 401
                
        except Error as e:
            if connection:
                connection.close()
            return jsonify({'error': str(e)}), 500
    
    # GET request - render login page
    return render_template('admin/login.html')

@admin_bp.route('/logout', methods=['POST'])
def admin_logout():
    """Đăng xuất"""
    session.clear()
    return jsonify({'success': True, 'message': 'Đã đăng xuất thành công'})

@admin_bp.route('')
@admin_bp.route('/dashboard')
@login_required
def admin_dashboard():
    """Trang dashboard admin"""
    return render_template('admin/dashboard.html')

@admin_bp.route('/stores')
@login_required
def admin_stores_page():
    """Trang quản lý cửa hàng (chỉ super_admin)"""
    if session.get('role') != 'super_admin':
        flash('Bạn không có quyền truy cập trang này', 'error')
        return redirect(url_for('admin.admin_dashboard'))
    return render_template('admin/stores.html')

@admin_bp.route('/api/stats', methods=['GET'])
@admin_required
def admin_stats():
    """API lấy thống kê"""
    connection = get_db_connection()
    if not connection:
        return jsonify({'error': 'Không thể kết nối database'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        user_store_id = session.get('store_id')
        role = session.get('role')
        
        # Build query với filter theo store_id nếu không phải super_admin
        if role == 'super_admin':
            # Super admin xem tất cả
            query = """
                SELECT 
                    s.id as store_id,
                    s.store_name,
                    s.store_code,
                    COUNT(DISTINCT oi.order_no) as total_orders,
                    COUNT(DISTINCT oi.id) as total_items,
                    COALESCE(SUM(os.total_net_purchase_price), 0) as total_revenue
                FROM stores s
                LEFT JOIN order_info oi ON s.id = oi.store_id
                LEFT JOIN order_summary os ON s.id = os.store_id AND oi.order_no = os.order_no
                GROUP BY s.id, s.store_name, s.store_code
                ORDER BY s.id
            """
            cursor.execute(query)
        else:
            # Store admin chỉ xem cửa hàng của mình
            query = """
                SELECT 
                    s.id as store_id,
                    s.store_name,
                    s.store_code,
                    COUNT(DISTINCT oi.order_no) as total_orders,
                    COUNT(DISTINCT oi.id) as total_items,
                    COALESCE(SUM(os.total_net_purchase_price), 0) as total_revenue
                FROM stores s
                LEFT JOIN order_info oi ON s.id = oi.store_id
                LEFT JOIN order_summary os ON s.id = os.store_id AND oi.order_no = os.order_no
                WHERE s.id = %s
                GROUP BY s.id, s.store_name, s.store_code
            """
            cursor.execute(query, (user_store_id,))
        
        stats = cursor.fetchall()
        
        # Format revenue
        for stat in stats:
            if stat['total_revenue']:
                stat['total_revenue'] = float(stat['total_revenue'])
            else:
                stat['total_revenue'] = 0
        
        return jsonify({'success': True, 'data': stats})
        
    except Error as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()

@admin_bp.route('/api/orders', methods=['GET'])
@admin_required
def admin_orders():
    """API lấy danh sách đơn hàng (có filter theo store)"""
    connection = get_db_connection()
    if not connection:
        return jsonify({'error': 'Không thể kết nối database'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        user_store_id = session.get('store_id')
        role = session.get('role')
        
        # Filter theo store_id nếu không phải super_admin
        store_id_filter = request.args.get('store_id', type=int)
        if role != 'super_admin':
            store_id_filter = user_store_id  # Force filter theo store của user
        
        # Filter theo order_no
        order_no_filter = request.args.get('order_no', type=str)
        
        # Build query
        query = """
            SELECT oi.*, 
                   s.store_name, s.store_code,
                   op.ordered_by, op.delivered_to, op.delivered_to_address, op.for_store, op.by_supplier,
                   os.delivery_date_to_store, os.total_qty, os.total_net_purchase_price
            FROM order_info oi
            LEFT JOIN stores s ON oi.store_id = s.id
            LEFT JOIN order_parties op ON oi.store_id = op.store_id AND oi.order_no = op.order_no
            LEFT JOIN order_summary os ON oi.store_id = os.store_id AND oi.order_no = os.order_no
        """
        
        params = []
        conditions = []
        
        if store_id_filter:
            conditions.append("oi.store_id = %s")
            params.append(store_id_filter)
        
        if order_no_filter:
            # Tìm kiếm theo Order No (có thể là một phần hoặc toàn bộ)
            conditions.append("oi.order_no LIKE %s")
            params.append(f"%{order_no_filter}%")
        
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        
        query += " ORDER BY oi.order_date DESC LIMIT 100"
        
        cursor.execute(query, params)
        orders = cursor.fetchall()
        
        # Lấy items cho mỗi order
        for order in orders:
            store_id = order.get('store_id', 1)
            cursor.execute("SELECT * FROM order_items WHERE store_id = %s AND order_no = %s", 
                         (store_id, order['order_no']))
            order['items'] = cursor.fetchall()
        
        return jsonify({'success': True, 'data': orders})
        
    except Error as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()

@admin_bp.route('/api/orders/<order_no>', methods=['PUT'])
@admin_required
def admin_update_order(order_no):
    """API cập nhật đơn hàng"""
    connection = get_db_connection()
    if not connection:
        return jsonify({'error': 'Không thể kết nối database'}), 500
    
    try:
        data = request.get_json()
        store_id = request.args.get('store_id', type=int)
        
        # Kiểm tra quyền: store admin chỉ có thể sửa đơn hàng của store mình
        user_store_id = session.get('store_id')
        role = session.get('role')
        if role != 'super_admin' and store_id != user_store_id:
            return jsonify({'error': 'Không có quyền chỉnh sửa đơn hàng này'}), 403
        
        cursor = connection.cursor()
        
        # Xác định store_id để update
        if not store_id:
            # Nếu không có store_id, lấy từ order_no
            cursor.execute("SELECT store_id FROM order_info WHERE order_no = %s LIMIT 1", (order_no,))
            result = cursor.fetchone()
            if not result:
                return jsonify({'error': 'Không tìm thấy đơn hàng'}), 404
            store_id = result[0]
        
        # Cập nhật order_info
        order_info = data.get('order_info', {})
        if order_info:
            order_date = None
            if order_info.get('order_date'):
                try:
                    # Parse datetime-local format: YYYY-MM-DDTHH:mm
                    order_date = datetime.strptime(order_info['order_date'], '%Y-%m-%dT%H:%M')
                except:
                    pass
            
            cursor.execute("""
                UPDATE order_info 
                SET order_date = %s, 
                    supplier_code = %s, 
                    com_contract = %s, 
                    ad_ch = %s
                WHERE store_id = %s AND order_no = %s
            """, (
                order_date or None,
                order_info.get('supplier_code'),
                order_info.get('com_contract'),
                order_info.get('ad_ch'),
                store_id,
                order_no
            ))
        
        # Cập nhật order_parties
        parties = data.get('parties', {})
        if parties:
            cursor.execute("""
                UPDATE order_parties 
                SET ordered_by = %s, 
                    delivered_to = %s, 
                    delivered_to_address = %s, 
                    for_store = %s, 
                    by_supplier = %s
                WHERE store_id = %s AND order_no = %s
            """, (
                parties.get('ordered_by'),
                parties.get('delivered_to'),
                parties.get('delivered_to_address'),
                parties.get('for_store'),
                parties.get('by_supplier'),
                store_id,
                order_no
            ))
        
        # Cập nhật order_summary
        summary = data.get('summary', {})
        if summary:
            delivery_date = None
            if summary.get('delivery_date_to_store'):
                try:
                    delivery_date = datetime.strptime(summary['delivery_date_to_store'], '%Y-%m-%d').date()
                except:
                    pass
            
            cursor.execute("""
                UPDATE order_summary 
                SET delivery_date_to_store = %s, 
                    total_qty = %s, 
                    total_net_purchase_price = %s
                WHERE store_id = %s AND order_no = %s
            """, (
                delivery_date,
                summary.get('total_qty'),
                summary.get('total_net_purchase_price'),
                store_id,
                order_no
            ))
        
        connection.commit()
        return jsonify({'success': True, 'message': 'Đã cập nhật đơn hàng thành công'})
        
    except Error as e:
        if connection:
            connection.rollback()
        return jsonify({'error': str(e)}), 500
    except Exception as e:
        if connection:
            connection.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()

@admin_bp.route('/api/orders/<order_no>', methods=['DELETE'])
@admin_required
def admin_delete_order(order_no):
    """API xóa đơn hàng (xóa vĩnh viễn khỏi database)"""
    connection = get_db_connection()
    if not connection:
        return jsonify({'error': 'Không thể kết nối database'}), 500
    
    try:
        store_id = request.args.get('store_id', type=int)
        
        # Kiểm tra quyền: store admin chỉ có thể xóa đơn hàng của store mình
        user_store_id = session.get('store_id')
        role = session.get('role')
        if role != 'super_admin' and store_id != user_store_id:
            return jsonify({'error': 'Không có quyền xóa đơn hàng này'}), 403
        
        cursor = connection.cursor()
        
        # Xác định store_id để xóa
        if not store_id:
            # Nếu không có store_id, lấy từ order_no
            cursor.execute("SELECT store_id FROM order_info WHERE order_no = %s LIMIT 1", (order_no,))
            result = cursor.fetchone()
            if not result:
                return jsonify({'error': 'Không tìm thấy đơn hàng'}), 404
            store_id = result[0]
        
        # Xóa theo thứ tự để tránh lỗi foreign key
        # 1. Xóa order_items (có foreign key đến order_info)
        cursor.execute("DELETE FROM order_items WHERE store_id = %s AND order_no = %s", (store_id, order_no))
        
        # 2. Xóa order_summary
        cursor.execute("DELETE FROM order_summary WHERE store_id = %s AND order_no = %s", (store_id, order_no))
        
        # 3. Xóa order_parties
        cursor.execute("DELETE FROM order_parties WHERE store_id = %s AND order_no = %s", (store_id, order_no))
        
        # 4. Xóa order_info (cuối cùng)
        cursor.execute("DELETE FROM order_info WHERE store_id = %s AND order_no = %s", (store_id, order_no))
        
        if cursor.rowcount == 0:
            return jsonify({'error': 'Không tìm thấy đơn hàng'}), 404
        
        connection.commit()
        return jsonify({'success': True, 'message': 'Đã xóa đơn hàng vĩnh viễn khỏi database'})
        
    except Error as e:
        if connection:
            connection.rollback()
        return jsonify({'error': str(e)}), 500
    except Exception as e:
        if connection:
            connection.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()

@admin_bp.route('/api/orders/batch-hide', methods=['POST'])
@admin_required
def admin_batch_hide_orders():
    """Ẩn nhiều đơn hàng cùng lúc"""
    data = request.get_json() or {}
    orders = data.get('orders', [])

    if not orders:
        return jsonify({'error': 'Không có đơn hàng nào được chọn'}), 400

    role = session.get('role')
    session_store_id = session.get('store_id')

    if role == 'store_admin' and not session_store_id:
        return jsonify({'error': 'Không xác định được cửa hàng của bạn'}), 400

    connection = get_db_connection()
    if not connection:
        return jsonify({'error': 'Không thể kết nối database'}), 500

    try:
        cursor = connection.cursor()
        success_count = 0
        failed_orders = []

        for order_data in orders:
            order_no = (order_data or {}).get('order_no')
            store_id = (order_data or {}).get('store_id')

            if not order_no:
                failed_orders.append({'order_no': order_no, 'error': 'Thiếu order_no'})
                continue

            effective_store_id = store_id
            if role != 'super_admin':
                effective_store_id = session_store_id

            try:
                if effective_store_id:
                    cursor.execute("""
                        UPDATE order_info
                        SET is_hidden = 1
                        WHERE store_id = %s AND order_no = %s
                    """, (effective_store_id, order_no))
                else:
                    cursor.execute("""
                        UPDATE order_info
                        SET is_hidden = 1
                        WHERE order_no = %s
                    """, (order_no,))

                if cursor.rowcount > 0:
                    success_count += 1
                else:
                    failed_orders.append({'order_no': order_no, 'error': 'Không tìm thấy đơn hàng'})
            except Exception as e:
                failed_orders.append({'order_no': order_no, 'error': str(e)})

        connection.commit()
        message = f'Đã ẩn {success_count} đơn hàng'
        return jsonify({
            'success': True,
            'message': message,
            'success_count': success_count,
            'failed_orders': failed_orders
        })
    except Error as e:
        if connection:
            connection.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()

@admin_bp.route('/api/stores', methods=['GET'])
@admin_required
def admin_stores():
    """API lấy danh sách stores"""
    role = session.get('role')
    store_id = session.get('store_id')
    
    if role == 'super_admin':
        cache = None
        try:
            cache = get_cache()
        except Exception as cache_error:
            current_app.logger.warning(f"Cache unavailable for stores_list: {cache_error}")
        
        # Lấy từ cache trước
        cached_stores = cache.get('stores_list') if cache else None
        if cached_stores is not None:
            current_app.logger.debug("Stores list retrieved from cache")
            return jsonify({'success': True, 'data': cached_stores, 'cached': True})
        
        # Nếu không có trong cache, query từ database
        connection = get_db_connection()
        if not connection:
            return jsonify({'error': 'Không thể kết nối database'}), 500
        
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute("SELECT * FROM stores ORDER BY id")
            stores = cursor.fetchall()
            
            # Lưu vào cache (1 giờ)
            if cache:
                cache.set('stores_list', stores, timeout=3600)
                current_app.logger.debug("Stores list cached for 1 hour")
            else:
                current_app.logger.debug("Cache unavailable, returning fresh stores list")
            
            return jsonify({'success': True, 'data': stores, 'cached': False})
        except Error as e:
            return jsonify({'error': str(e)}), 500
        finally:
            if connection and connection.is_connected():
                cursor.close()
                connection.close()
    
    elif role == 'store_admin':
        if not store_id:
            return jsonify({'error': 'Không xác định được cửa hàng của bạn'}), 400
        
        connection = get_db_connection()
        if not connection:
            return jsonify({'error': 'Không thể kết nối database'}), 500
        
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute("SELECT * FROM stores WHERE id = %s", (store_id,))
            store = cursor.fetchone()
            if not store:
                return jsonify({'error': 'Không tìm thấy cửa hàng của bạn'}), 404
            return jsonify({'success': True, 'data': [store], 'cached': False})
        except Error as e:
            return jsonify({'error': str(e)}), 500
        finally:
            if connection and connection.is_connected():
                cursor.close()
                connection.close()
    
    return jsonify({'error': 'Không có quyền truy cập'}), 403

@admin_bp.route('/api/stores', methods=['POST'])
@admin_required
def admin_create_store():
    """API tạo store mới (chỉ super_admin)"""
    if session.get('role') != 'super_admin':
        return jsonify({'error': 'Không có quyền truy cập'}), 403
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'error': 'Không thể kết nối database'}), 500
    
    try:
        data = request.get_json()
        cursor = connection.cursor()
        
        cursor.execute("""
            INSERT INTO stores (store_code, store_name, pdf_format, description, status)
            VALUES (%s, %s, %s, %s, %s)
        """, (
            data.get('store_code'),
            data.get('store_name'),
            data.get('pdf_format'),
            data.get('description'),
            data.get('status', 'active')
        ))
        
        connection.commit()
        
        invalidate_stores_cache()
        
        return jsonify({'success': True, 'message': 'Đã tạo cửa hàng thành công'})
    except Error as e:
        connection.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()

@admin_bp.route('/api/stores/<int:store_id>', methods=['PUT'])
@admin_required
def admin_update_store(store_id):
    """API cập nhật store (chỉ super_admin)"""
    if session.get('role') != 'super_admin':
        return jsonify({'error': 'Không có quyền truy cập'}), 403
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'error': 'Không thể kết nối database'}), 500
    
    try:
        data = request.get_json()
        cursor = connection.cursor()
        
        cursor.execute("""
            UPDATE stores 
            SET store_code = %s, 
                store_name = %s, 
                pdf_format = %s, 
                description = %s, 
                status = %s
            WHERE id = %s
        """, (
            data.get('store_code'),
            data.get('store_name'),
            data.get('pdf_format'),
            data.get('description'),
            data.get('status'),
            store_id
        ))
        
        if cursor.rowcount == 0:
            return jsonify({'error': 'Không tìm thấy cửa hàng'}), 404
        
        connection.commit()
        
        invalidate_stores_cache()
        
        return jsonify({'success': True, 'message': 'Đã cập nhật cửa hàng thành công'})
    except Error as e:
        connection.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()

@admin_bp.route('/api/stores/<int:store_id>', methods=['DELETE'])
@admin_required
def admin_delete_store(store_id):
    """API xóa store (chỉ super_admin)"""
    if session.get('role') != 'super_admin':
        return jsonify({'error': 'Không có quyền truy cập'}), 403
    
    connection = get_db_connection()
    if not connection:
        return jsonify({'error': 'Không thể kết nối database'}), 500
    
    try:
        cursor = connection.cursor()
        
        # Kiểm tra xem store có đơn hàng không
        cursor.execute("SELECT COUNT(*) as count FROM order_info WHERE store_id = %s", (store_id,))
        result = cursor.fetchone()
        if result and result[0] > 0:
            return jsonify({'error': 'Không thể xóa cửa hàng đã có đơn hàng'}), 400
        
        cursor.execute("DELETE FROM stores WHERE id = %s", (store_id,))
        
        if cursor.rowcount == 0:
            return jsonify({'error': 'Không tìm thấy cửa hàng'}), 404
        
        connection.commit()
        
        invalidate_stores_cache()
        
        return jsonify({'success': True, 'message': 'Đã xóa cửa hàng thành công'})
    except Error as e:
        connection.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()

@admin_bp.route('/api/user-info', methods=['GET'])
@login_required
def admin_user_info():
    """API lấy thông tin user hiện tại"""
    return jsonify({
        'success': True,
        'user': {
            'id': session.get('user_id'),
            'username': session.get('username'),
            'full_name': session.get('full_name'),
            'role': session.get('role'),
            'store_id': session.get('store_id'),
            'store_name': session.get('store_name')
        }
    })

