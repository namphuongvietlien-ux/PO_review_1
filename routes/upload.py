"""
Upload routes - Xử lý upload và phân tích PDF
"""
from flask import Blueprint, request, jsonify, current_app
from werkzeug.utils import secure_filename
import os

# Import từ app (lazy import để tránh circular dependency)
def get_db_connection():
    """Import get_db_connection từ app module"""
    from app import get_db_connection as _get_db_connection
    return _get_db_connection()

def allowed_file(filename):
    """Import allowed_file từ app module"""
    from app import allowed_file as _allowed_file
    return _allowed_file(filename)

def validate_file_size(file):
    """Import validate_file_size từ app module"""
    from app import validate_file_size as _validate_file_size
    return _validate_file_size(file)

from pdf_to_db import read_pdf, extract_data_with_gpt, save_to_database
from pdf_format_detector import detect_pdf_format, get_store_id_from_code

upload_bp = Blueprint('upload', __name__)

@upload_bp.route('/upload-pdf', methods=['POST'])
def upload_pdf():
    """Upload và phân tích PDF"""
    if 'pdf' not in request.files:
        current_app.logger.warning("Upload request without file")
        return jsonify({'error': 'Không có file được upload'}), 400
    
    file = request.files['pdf']
    if file.filename == '':
        current_app.logger.warning("Upload request with empty filename")
        return jsonify({'error': 'Không có file được chọn'}), 400
    
    if not allowed_file(file.filename):
        current_app.logger.warning(f"Invalid file type: {file.filename}")
        return jsonify({'error': 'File phải là định dạng PDF hoặc TXT'}), 400
    
    # Validate file size
    if not validate_file_size(file):
        current_app.logger.warning(f"File too large: {file.filename}")
        return jsonify({'error': f'File quá lớn. Kích thước tối đa: {current_app.config["MAX_CONTENT_LENGTH"] / 1024 / 1024}MB'}), 400
    
    try:
        filename = secure_filename(file.filename)
        filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        # Đọc PDF
        current_app.logger.info(f"Đang đọc PDF: {filename}")
        pdf_text = read_pdf(filepath)
        if not pdf_text:
            current_app.logger.error(f"Không thể đọc file PDF: {filename}")
            # Xóa file tạm
            if os.path.exists(filepath):
                os.remove(filepath)
            return jsonify({'error': 'Không thể đọc file PDF. File có thể bị hỏng hoặc là PDF dạng ảnh (cần OCR).'}), 400
        
        current_app.logger.info(f"Đã đọc PDF thành công: {len(pdf_text)} ký tự")
        
        # Detect format và store
        format_type, store_code = detect_pdf_format(pdf_text, filename)
        
        # Trích xuất dữ liệu với format đã detect
        current_app.logger.info(f"Đang trích xuất dữ liệu với GPT (format: {format_type}, store: {store_code})...")
        try:
            data = extract_data_with_gpt(pdf_text, filename, format_type, store_code)
        except Exception as gpt_error:
            current_app.logger.error(f"Lỗi GPT khi trích xuất: {gpt_error}")
            import traceback
            error_trace = traceback.format_exc()
            current_app.logger.error(f"Chi tiết lỗi: {error_trace}")
            # Xóa file tạm
            if os.path.exists(filepath):
                os.remove(filepath)
            return jsonify({'error': f'Lỗi khi trích xuất dữ liệu từ PDF: {str(gpt_error)}. Vui lòng kiểm tra API key OpenAI.'}), 500
        
        if not data:
            current_app.logger.error(f"GPT không trích xuất được dữ liệu từ PDF: {filename}")
            # Xóa file tạm
            if os.path.exists(filepath):
                os.remove(filepath)
            return jsonify({'error': 'Không thể trích xuất dữ liệu từ PDF. Vui lòng kiểm tra API key OpenAI hoặc định dạng PDF.'}), 400
        
        current_app.logger.info(f"Đã trích xuất dữ liệu thành công: Order No = {data.get('order_info', {}).get('order_no', 'N/A')}")
        
        # Lấy store_id
        connection = get_db_connection()
        store_id = None
        if connection:
            try:
                cursor = connection.cursor()
                store_id = get_store_id_from_code(store_code, connection)
                if store_id is None:
                    cursor.execute("SELECT id FROM stores WHERE store_code = %s", ('GO',))
                    result = cursor.fetchone()
                    store_id = result[0] if result else 1
                cursor.close()
            except Exception as e:
                store_id = 1
            finally:
                if connection.is_connected():
                    connection.close()
        else:
            store_id = 1
        
        # Kiểm tra Order No đã tồn tại chưa (theo store_id)
        order_no = data.get('order_info', {}).get('order_no')
        if order_no:
            connection = get_db_connection()
            if connection:
                try:
                    cursor = connection.cursor()
                    cursor.execute("SELECT order_no FROM order_info WHERE store_id = %s AND order_no = %s", (store_id, order_no))
                    existing_order = cursor.fetchone()
                    cursor.close()
                    connection.close()
                    
                    if existing_order:
                        # Xóa file tạm
                        os.remove(filepath)
                        return jsonify({
                            'error': f'Order No "{order_no}" đã tồn tại trong hệ thống cho cửa hàng {store_code}. Vui lòng kiểm tra lại hoặc xóa đơn hàng cũ trước khi upload.'
                        }), 400
                except Exception as e:
                    if connection.is_connected():
                        connection.close()
        
        # Lưu vào database với store_id
        if save_to_database(data, store_id):
            # Xóa file tạm
            os.remove(filepath)
            return jsonify({
                'success': True,
                'message': f'Đã thêm đơn hàng {data.get("order_info", {}).get("order_no", "N/A")} thành công!'
            })
        else:
            return jsonify({'error': 'Không thể lưu vào database'}), 500
            
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        current_app.logger.error(f"Lỗi khi xử lý PDF: {error_trace}")
        # Xóa file tạm nếu có
        if 'filepath' in locals() and os.path.exists(filepath):
            os.remove(filepath)
        return jsonify({'error': f'Lỗi khi xử lý PDF: {str(e)}'}), 500

@upload_bp.route('/upload-megamarket', methods=['POST'])
def upload_megamarket():
    """
    Upload và xử lý PDF MegaMarket sử dụng OCR
    Chỉ xử lý file có tên bắt đầu bằng "MMVN"
    """
    if 'pdf' not in request.files:
        current_app.logger.warning("MegaMarket upload request without file")
        return jsonify({'error': 'Không có file được upload'}), 400
    
    file = request.files['pdf']
    if file.filename == '':
        current_app.logger.warning("MegaMarket upload request with empty filename")
        return jsonify({'error': 'Không có file được chọn'}), 400
    
    if not allowed_file(file.filename):
        current_app.logger.warning(f"Invalid file type for MegaMarket: {file.filename}")
        return jsonify({'error': 'File phải là định dạng PDF'}), 400
    
    # Validate file size
    if not validate_file_size(file):
        current_app.logger.warning(f"MegaMarket file too large: {file.filename}")
        return jsonify({'error': f'File quá lớn. Kích thước tối đa: {current_app.config["MAX_CONTENT_LENGTH"] / 1024 / 1024}MB'}), 400
    
    # Kiểm tra tên file có bắt đầu bằng MMVN không
    filename_upper = file.filename.upper()
    if not filename_upper.startswith('MMVN'):
        return jsonify({
            'error': f'File không phải MegaMarket. Tên file phải bắt đầu bằng "MMVN". File hiện tại: {file.filename}'
        }), 400
    
    try:
        filename = secure_filename(file.filename)
        filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        current_app.logger.info(f"→ Đang xử lý file MegaMarket: {filename}")
        
        # Đọc PDF (tự động dùng OCR nếu cần)
        pdf_text = read_pdf(filepath)
        if not pdf_text:
            # Xóa file tạm
            if os.path.exists(filepath):
                os.remove(filepath)
            return jsonify({'error': 'Không thể đọc file PDF'}), 400
        
        current_app.logger.info(f"✓ Đã đọc PDF: {len(pdf_text)} ký tự")
        
        # Detect format và store (MegaMarket)
        format_type = 'MEGAMARKET_PO'
        store_code = 'MEGAMARKET'
        
        # Trích xuất dữ liệu với GPT
        current_app.logger.info(f"→ Đang trích xuất dữ liệu với GPT...")
        data = extract_data_with_gpt(pdf_text, filename, format_type, store_code)
        if not data:
            # Xóa file tạm
            if os.path.exists(filepath):
                os.remove(filepath)
            return jsonify({'error': 'Không thể trích xuất dữ liệu từ PDF'}), 400
        
        # Lấy store_id
        connection = get_db_connection()
        store_id = None
        if connection:
            try:
                cursor = connection.cursor()
                store_id = get_store_id_from_code(store_code, connection)
                if store_id is None:
                    cursor.execute("SELECT id FROM stores WHERE store_code = %s", ('MEGAMARKET',))
                    result = cursor.fetchone()
                    store_id = result[0] if result else 1
                cursor.close()
            except Exception as e:
                store_id = 1
            finally:
                if connection.is_connected():
                    connection.close()
        else:
            store_id = 1
        
        # Kiểm tra Order No đã tồn tại chưa
        order_no = data.get('order_info', {}).get('order_no')
        if order_no:
            connection = get_db_connection()
            if connection:
                try:
                    cursor = connection.cursor()
                    cursor.execute("SELECT order_no FROM order_info WHERE store_id = %s AND order_no = %s", (store_id, order_no))
                    existing_order = cursor.fetchone()
                    cursor.close()
                    connection.close()
                    
                    if existing_order:
                        # Xóa file tạm
                        if os.path.exists(filepath):
                            os.remove(filepath)
                        return jsonify({
                            'error': f'Order No "{order_no}" đã tồn tại trong hệ thống cho cửa hàng {store_code}. Vui lòng kiểm tra lại hoặc xóa đơn hàng cũ trước khi upload.'
                        }), 400
                except Exception as e:
                    if connection.is_connected():
                        connection.close()
        
        # Lưu vào database
        if save_to_database(data, store_id):
            # Xóa file tạm
            if os.path.exists(filepath):
                os.remove(filepath)
            return jsonify({
                'success': True,
                'message': f'Đã thêm đơn hàng {data.get("order_info", {}).get("order_no", "N/A")} thành công!'
            })
        else:
            # Xóa file tạm nếu lưu thất bại
            if os.path.exists(filepath):
                os.remove(filepath)
            return jsonify({'error': 'Không thể lưu vào database'}), 500
            
    except Exception as db_error:
        import traceback
        error_trace = traceback.format_exc()
        current_app.logger.error(f"✗ Lỗi database chi tiết: {error_trace}")
        # Xóa file tạm
        if 'filepath' in locals() and os.path.exists(filepath):
            os.remove(filepath)
        return jsonify({
            'error': f'Lỗi khi lưu vào database: {str(db_error)}',
            'store_id': store_id
        }), 500
        
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        current_app.logger.error(f"✗ Lỗi khi xử lý MegaMarket: {error_trace}")
        # Xóa file tạm nếu có
        if 'filepath' in locals() and os.path.exists(filepath):
            os.remove(filepath)
        return jsonify({'error': f'Lỗi khi xử lý file: {str(e)}'}), 500

