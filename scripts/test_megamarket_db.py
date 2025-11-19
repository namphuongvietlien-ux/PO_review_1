#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test script để kiểm tra lỗi database với MegaMarket
"""

import sys
import io

# Fix encoding
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from pdf_to_db import read_pdf, extract_data_with_gpt, save_to_database
from pdf_format_detector import get_store_id_from_code
import mysql.connector
from config import DB_CONFIG

def test_megamarket():
    file_path = 'pdf/MMVN_export_order_1763005395978 1.pdf'
    
    print(f"→ Đang test file: {file_path}")
    
    # Đọc PDF (tự động dùng OCR nếu cần)
    pdf_text = read_pdf(file_path)
    if not pdf_text:
        print("✗ Không thể đọc PDF")
        return
    
    print(f"✓ Đã đọc PDF: {len(pdf_text)} ký tự")
    
    # Extract data
    print("→ Đang extract dữ liệu với GPT...")
    data = extract_data_with_gpt(pdf_text, 'MMVN_export_order_1763005395978 1.pdf', 'MEGAMARKET_PO', 'MEGAMARKET')
    
    if not data:
        print("✗ Không thể extract dữ liệu")
        return
    
    print(f"✓ Đã extract dữ liệu:")
    print(f"  Order No: {data.get('order_info', {}).get('order_no')}")
    print(f"  Items: {len(data.get('items', []))}")
    print(f"  Summary: {data.get('summary', {})}")
    
    # Lấy store_id
    connection = mysql.connector.connect(**DB_CONFIG)
    store_id = get_store_id_from_code('MEGAMARKET', connection)
    if store_id is None:
        cursor = connection.cursor()
        cursor.execute("SELECT id FROM stores WHERE store_code = %s", ('MEGAMARKET',))
        result = cursor.fetchone()
        store_id = result[0] if result else 1
        cursor.close()
    connection.close()
    
    print(f"  Store ID: {store_id}")
    
    # Kiểm tra order_no đã tồn tại chưa
    connection = mysql.connector.connect(**DB_CONFIG)
    cursor = connection.cursor()
    order_no = data.get('order_info', {}).get('order_no')
    cursor.execute("SELECT order_no FROM order_info WHERE store_id = %s AND order_no = %s", (store_id, order_no))
    existing = cursor.fetchone()
    cursor.close()
    connection.close()
    
    if existing:
        print(f"⚠ Order No '{order_no}' đã tồn tại trong database!")
        print("  Bạn có muốn xóa đơn hàng cũ không? (y/n): ", end='')
        # Không hỏi, chỉ báo
        print("(Bỏ qua - cần xóa thủ công)")
        return
    
    # Thử lưu
    print("→ Đang lưu vào database...")
    try:
        result = save_to_database(data, store_id)
        if result:
            print("✓ Đã lưu thành công!")
        else:
            print("✗ Lưu thất bại (xem log trên)")
    except Exception as e:
        import traceback
        print(f"✗ Lỗi: {e}")
        print(traceback.format_exc())

if __name__ == '__main__':
    test_megamarket()

