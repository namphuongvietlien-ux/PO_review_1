"""
Orders routes - Xử lý tất cả routes liên quan đến đơn hàng
"""
from flask import Blueprint, request, jsonify, current_app, send_file
from mysql.connector import Error
from datetime import datetime
import os
import tempfile

# Import từ app (lazy import để tránh circular dependency)
def get_db_connection():
    """Import get_db_connection từ app module"""
    from app import get_db_connection as _get_db_connection
    return _get_db_connection()

from pdf_to_db import clean_currency_value

orders_bp = Blueprint('orders', __name__)

@orders_bp.route('/orders', methods=['GET'])
def get_orders():
    """Lấy danh sách tất cả đơn hàng"""
    connection = get_db_connection()
    if not connection:
        return jsonify({'error': 'Không thể kết nối database'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        # Lấy store_id filter từ query params (nếu có)
        store_id_filter = request.args.get('store_id', type=int)
        
        # Build query với JOIN stores và filter is_hidden = 0
        query = """
            SELECT oi.*, 
                   s.store_name, s.store_code,
                   op.ordered_by, op.delivered_to, op.delivered_to_address, op.for_store, op.by_supplier,
                   os.delivery_date_to_store, os.total_qty, os.total_net_purchase_price
            FROM order_info oi
            LEFT JOIN stores s ON oi.store_id = s.id
            LEFT JOIN order_parties op ON oi.store_id = op.store_id AND oi.order_no = op.order_no
            LEFT JOIN order_summary os ON oi.store_id = os.store_id AND oi.order_no = os.order_no
            WHERE (oi.is_hidden = 0 OR oi.is_hidden IS NULL)
        """
        
        params = []
        if store_id_filter:
            query += " AND oi.store_id = %s"
            params.append(store_id_filter)
        
        query += " ORDER BY oi.order_date DESC"
        
        cursor.execute(query, params)
        orders = cursor.fetchall()
        
        # Lấy chi tiết mặt hàng cho mỗi đơn hàng và đảm bảo delivered_to có trong order object
        for order in orders:
            store_id = order.get('store_id', 1)
            cursor.execute("SELECT * FROM order_items WHERE store_id = %s AND order_no = %s", (store_id, order['order_no']))
            order['items'] = cursor.fetchall()
            # Đảm bảo delivered_to có sẵn ở cấp order để dễ tìm kiếm
            if 'delivered_to' not in order or not order['delivered_to']:
                order['delivered_to'] = order.get('delivered_to') or ''
            # Đảm bảo store_name có giá trị mặc định
            if not order.get('store_name'):
                order['store_name'] = order.get('store_code', 'GO!')
        
        return jsonify({'success': True, 'data': orders})
    except Error as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

@orders_bp.route('/orders/<order_no>', methods=['GET'])
def get_order(order_no):
    """Lấy thông tin chi tiết một đơn hàng"""
    connection = get_db_connection()
    if not connection:
        return jsonify({'error': 'Không thể kết nối database'}), 500
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        # Lấy thông tin đơn hàng (có thể cần store_id nếu có duplicate)
        # Tạm thời lấy bất kỳ order nào với order_no này (sau này có thể thêm store_id vào URL)
        cursor.execute("""
            SELECT oi.*, s.store_name, s.store_code
            FROM order_info oi
            LEFT JOIN stores s ON oi.store_id = s.id
            WHERE oi.order_no = %s
            LIMIT 1
        """, (order_no,))
        order = cursor.fetchone()
        
        if not order:
            return jsonify({'error': 'Không tìm thấy đơn hàng'}), 404
        
        store_id = order.get('store_id', 1)
        
        # Lấy thông tin các bên
        cursor.execute("SELECT * FROM order_parties WHERE store_id = %s AND order_no = %s", (store_id, order_no))
        order['parties'] = cursor.fetchone()
        
        # Lấy chi tiết mặt hàng
        cursor.execute("SELECT * FROM order_items WHERE store_id = %s AND order_no = %s", (store_id, order_no))
        order['items'] = cursor.fetchall()
        
        # Lấy tóm tắt
        cursor.execute("SELECT * FROM order_summary WHERE store_id = %s AND order_no = %s", (store_id, order_no))
        order['summary'] = cursor.fetchone()
        
        return jsonify({'success': True, 'data': order})
    except Error as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

@orders_bp.route('/orders', methods=['POST'])
def create_order():
    """Tạo đơn hàng mới"""
    connection = get_db_connection()
    if not connection:
        return jsonify({'error': 'Không thể kết nối database'}), 500
    
    try:
        data = request.json
        cursor = connection.cursor()
        
        # Chuyển đổi order_date từ string sang datetime
        order_date = datetime.strptime(data['order_date'], '%d/%m/%y %H:%M')
        
        # 1. Thêm vào order_info
        cursor.execute("""
            INSERT INTO order_info (order_no, order_date, supplier_code, com_contract, ad_ch)
            VALUES (%s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                order_date = VALUES(order_date),
                supplier_code = VALUES(supplier_code),
                com_contract = VALUES(com_contract),
                ad_ch = VALUES(ad_ch)
        """, (data['order_no'], order_date, data['supplier_code'], 
              data.get('com_contract'), data.get('ad_ch')))
        
        # 2. Thêm vào order_parties
        parties = data.get('parties', {})
        cursor.execute("""
            INSERT INTO order_parties (order_no, ordered_by, delivered_to, delivered_to_address, for_store, by_supplier)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                ordered_by = VALUES(ordered_by),
                delivered_to = VALUES(delivered_to),
                delivered_to_address = VALUES(delivered_to_address),
                for_store = VALUES(for_store),
                by_supplier = VALUES(by_supplier)
        """, (data['order_no'], parties.get('ordered_by'), parties.get('delivered_to'),
              parties.get('delivered_to_address'), parties.get('for_store'), 
              parties.get('by_supplier')))
        
        # 3. Xóa các mặt hàng cũ và thêm mới
        cursor.execute("DELETE FROM order_items WHERE order_no = %s", (data['order_no'],))
        items = data.get('items', [])
        for item in items:
            # Đảm bảo số tiền được làm sạch
            net_price = clean_currency_value(item.get('net_purchase_price'))
            total_price = clean_currency_value(item.get('total_net_purchase_price'))
            
            cursor.execute("""
                INSERT INTO order_items (order_no, article, article_desc, ou_type, lv, sku_ou,
                                        ou_qty, free_qty, net_purchase_price, unit, 
                                        total_net_purchase_price, so)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (data['order_no'], item.get('article'), item.get('article_desc'),
                  item.get('ou_type'), item.get('lv'), item.get('sku_ou'),
                  item.get('ou_qty'), item.get('free_qty', 0), net_price,
                  item.get('unit'), total_price, item.get('so')))
        
        # 4. Thêm vào order_summary
        summary = data.get('summary', {})
        delivery_date = None
        if summary.get('delivery_date_to_store'):
            delivery_date = datetime.strptime(summary['delivery_date_to_store'], '%d/%m/%y').date()
        
        # Đảm bảo tổng giá được làm sạch
        total_summary_price = clean_currency_value(summary.get('total_net_purchase_price'))
        
        cursor.execute("""
            INSERT INTO order_summary (order_no, delivery_date_to_store, total_qty, total_net_purchase_price)
            VALUES (%s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                delivery_date_to_store = VALUES(delivery_date_to_store),
                total_qty = VALUES(total_qty),
                total_net_purchase_price = VALUES(total_net_purchase_price)
        """, (data['order_no'], delivery_date, summary.get('total_qty'),
              total_summary_price))
        
        connection.commit()
        return jsonify({'success': True, 'message': 'Đơn hàng đã được lưu thành công'})
        
    except Error as e:
        connection.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

@orders_bp.route('/orders/<order_no>', methods=['DELETE'])
def delete_order(order_no):
    """Ẩn đơn hàng (không xóa khỏi database)"""
    connection = get_db_connection()
    if not connection:
        return jsonify({'error': 'Không thể kết nối database'}), 500
    
    try:
        cursor = connection.cursor()
        # Lấy store_id từ query params hoặc tìm trong database
        store_id = request.args.get('store_id', type=int)
        
        if store_id:
            # Nếu có store_id, cập nhật theo store_id và order_no
            cursor.execute("""
                UPDATE order_info 
                SET is_hidden = 1 
                WHERE store_id = %s AND order_no = %s
            """, (store_id, order_no))
        else:
            # Nếu không có store_id, cập nhật tất cả các store có order_no này
            cursor.execute("""
                UPDATE order_info 
                SET is_hidden = 1 
                WHERE order_no = %s
            """, (order_no,))
        
        if cursor.rowcount == 0:
            return jsonify({'error': 'Không tìm thấy đơn hàng'}), 404
        
        connection.commit()
        return jsonify({'success': True, 'message': 'Đơn hàng đã được ẩn khỏi danh sách'})
    except Error as e:
        connection.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

@orders_bp.route('/orders/batch-hide', methods=['POST'])
def batch_hide_orders():
    """Ẩn nhiều đơn hàng cùng lúc"""
    connection = get_db_connection()
    if not connection:
        return jsonify({'error': 'Không thể kết nối database'}), 500
    
    try:
        data = request.get_json()
        orders = data.get('orders', [])
        
        if not orders:
            return jsonify({'error': 'Không có đơn hàng nào được chọn'}), 400
        
        cursor = connection.cursor()
        success_count = 0
        failed_orders = []
        
        for order_data in orders:
            order_no = order_data.get('order_no')
            store_id = order_data.get('store_id')
            
            if not order_no:
                failed_orders.append({'order_no': order_no, 'error': 'Thiếu order_no'})
                continue
            
            try:
                if store_id:
                    cursor.execute("""
                        UPDATE order_info 
                        SET is_hidden = 1 
                        WHERE store_id = %s AND order_no = %s
                    """, (store_id, order_no))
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
        
        return jsonify({
            'success': True,
            'message': f'Đã ẩn {success_count} đơn hàng',
            'success_count': success_count,
            'failed_orders': failed_orders
        })
    except Error as e:
        connection.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

@orders_bp.route('/orders/export-excel', methods=['GET'])
def export_orders_excel():
    """Export danh sách đơn hàng ra file Excel"""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, Alignment, PatternFill
        
        connection = get_db_connection()
        if not connection:
            return jsonify({'error': 'Không thể kết nối database'}), 500
        
        # Lấy filters từ query params
        store_id_filter = request.args.get('store_id', type=int)
        date_from = request.args.get('date_from')
        date_to = request.args.get('date_to')
        
        # Build query
        query = """
            SELECT oi.order_no, oi.order_date, oi.supplier_code,
                   s.store_name, s.store_code,
                   op.delivered_to, op.by_supplier,
                   os.total_qty, os.total_net_purchase_price
            FROM order_info oi
            LEFT JOIN stores s ON oi.store_id = s.id
            LEFT JOIN order_parties op ON oi.store_id = op.store_id AND oi.order_no = op.order_no
            LEFT JOIN order_summary os ON oi.store_id = os.store_id AND oi.order_no = os.order_no
            WHERE (oi.is_hidden = 0 OR oi.is_hidden IS NULL)
        """
        
        params = []
        if store_id_filter:
            query += " AND oi.store_id = %s"
            params.append(store_id_filter)
        if date_from:
            query += " AND oi.order_date >= %s"
            params.append(date_from)
        if date_to:
            query += " AND oi.order_date <= %s"
            params.append(date_to)
        
        query += " ORDER BY oi.order_date DESC"
        
        cursor = connection.cursor(dictionary=True)
        cursor.execute(query, params)
        orders = cursor.fetchall()
        
        # Tạo Excel workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "Đơn hàng"
        
        # Headers với styling
        headers = ['Order No', 'Ngày đặt', 'Cửa hàng', 'Nhà cung cấp', 'Giao đến', 'Tổng SL', 'Tổng giá trị']
        header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF")
        
        for col_idx, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal='center', vertical='center')
        
        # Data rows
        for row_idx, order in enumerate(orders, 2):
            ws.cell(row=row_idx, column=1, value=order.get('order_no', ''))
            ws.cell(row=row_idx, column=2, value=order.get('order_date', ''))
            ws.cell(row=row_idx, column=3, value=order.get('store_name', ''))
            ws.cell(row=row_idx, column=4, value=order.get('by_supplier', ''))
            ws.cell(row=row_idx, column=5, value=order.get('delivered_to', ''))
            ws.cell(row=row_idx, column=6, value=order.get('total_qty', 0))
            ws.cell(row=row_idx, column=7, value=order.get('total_net_purchase_price', 0))
        
        # Auto-adjust column widths
        for col in ws.columns:
            max_length = 0
            col_letter = col[0].column_letter
            for cell in col:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[col_letter].width = adjusted_width
        
        # Save to temporary file
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'orders_export_{timestamp}.xlsx'
        temp_path = os.path.join(tempfile.gettempdir(), filename)
        wb.save(temp_path)
        
        cursor.close()
        connection.close()
        
        # Send file
        return send_file(
            temp_path,
            as_attachment=True,
            download_name=filename,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        
    except ImportError:
        return jsonify({'error': 'Thư viện openpyxl chưa được cài đặt. Chạy: pip install openpyxl'}), 500
    except Exception as e:
        current_app.logger.error(f"Lỗi export Excel: {e}")
        return jsonify({'error': f'Lỗi khi export Excel: {str(e)}'}), 500
