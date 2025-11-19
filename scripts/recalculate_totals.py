#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script để tính lại tổng giá trị và tổng số lượng cho các đơn hàng cũ
Dựa trên dữ liệu items thực tế trong database
"""

import mysql.connector
from mysql.connector import Error
import sys
import os

# Thêm thư mục hiện tại vào path để import
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pdf_to_db import DB_CONFIG, clean_currency_value

def recalculate_order_totals():
    """
    Tính lại tổng giá trị và tổng số lượng cho tất cả đơn hàng
    """
    connection = None
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        if not connection:
            print("✗ Không thể kết nối database")
            return False
        
        cursor = connection.cursor(dictionary=True)
        
        # Lấy tất cả các đơn hàng
        cursor.execute("""
            SELECT DISTINCT store_id, order_no 
            FROM order_info 
            ORDER BY store_id, order_no
        """)
        orders = cursor.fetchall()
        
        print(f"================================================================================\n")
        print(f"TÍNH LẠI TỔNG GIÁ TRỊ VÀ TỔNG SỐ LƯỢNG CHO {len(orders)} ĐƠN HÀNG\n")
        print(f"================================================================================\n")
        
        updated_count = 0
        error_count = 0
        
        for order in orders:
            store_id = order['store_id']
            order_no = order['order_no']
            
            try:
                # Lấy tất cả items của đơn hàng này
                cursor.execute("""
                    SELECT ou_qty, total_net_purchase_price 
                    FROM order_items 
                    WHERE store_id = %s AND order_no = %s
                """, (store_id, order_no))
                items = cursor.fetchall()
                
                if not items:
                    print(f"⚠ Đơn hàng {order_no} (Store ID: {store_id}) không có items - bỏ qua")
                    continue
                
                # Tính lại tổng giá trị và tổng số lượng
                calculated_total_price = 0.0
                calculated_total_qty = 0
                
                for item in items:
                    # Cộng tổng giá trị
                    item_total = clean_currency_value(item.get('total_net_purchase_price'))
                    if item_total is not None:
                        calculated_total_price += item_total
                    
                    # Cộng tổng số lượng
                    item_qty = item.get('ou_qty')
                    if item_qty is not None:
                        try:
                            calculated_total_qty += float(item_qty)
                        except (ValueError, TypeError):
                            pass
                
                # Lấy giá trị cũ để so sánh
                cursor.execute("""
                    SELECT total_qty, total_net_purchase_price 
                    FROM order_summary 
                    WHERE store_id = %s AND order_no = %s
                """, (store_id, order_no))
                old_summary = cursor.fetchone()
                
                old_total_price = old_summary.get('total_net_purchase_price') if old_summary else None
                old_total_qty = old_summary.get('total_qty') if old_summary else None
                
                # Cập nhật order_summary
                cursor.execute("""
                    UPDATE order_summary 
                    SET total_qty = %s, 
                        total_net_purchase_price = %s
                    WHERE store_id = %s AND order_no = %s
                """, (int(calculated_total_qty), calculated_total_price, store_id, order_no))
                
                # Kiểm tra xem có thay đổi không
                changed = False
                if old_total_price is None or abs(float(old_total_price or 0) - calculated_total_price) > 0.01:
                    changed = True
                if old_total_qty != int(calculated_total_qty):
                    changed = True
                
                if changed:
                    print(f"✓ Đơn hàng {order_no} (Store ID: {store_id}):")
                    if old_total_price is not None:
                        print(f"  - Tổng giá trị: {old_total_price:,.0f} → {calculated_total_price:,.0f}")
                    else:
                        print(f"  - Tổng giá trị: (null) → {calculated_total_price:,.0f}")
                    if old_total_qty is not None:
                        print(f"  - Tổng số lượng: {old_total_qty} → {int(calculated_total_qty)}")
                    else:
                        print(f"  - Tổng số lượng: (null) → {int(calculated_total_qty)}")
                    print(f"  - Số items: {len(items)}")
                    updated_count += 1
                else:
                    print(f"  Đơn hàng {order_no} (Store ID: {store_id}): Không thay đổi ({calculated_total_price:,.0f}, {int(calculated_total_qty)} items)")
                
            except Exception as e:
                print(f"✗ Lỗi khi xử lý đơn hàng {order_no} (Store ID: {store_id}): {e}")
                error_count += 1
                continue
        
        # Commit tất cả thay đổi
        connection.commit()
        
        print(f"\n================================================================================\n")
        print(f"KẾT QUẢ:\n")
        print(f"  ✓ Đã cập nhật: {updated_count} đơn hàng\n")
        print(f"  ⚠ Không thay đổi: {len(orders) - updated_count - error_count} đơn hàng\n")
        if error_count > 0:
            print(f"  ✗ Lỗi: {error_count} đơn hàng\n")
        print(f"================================================================================\n")
        
        return True
        
    except Error as e:
        if connection:
            connection.rollback()
        print(f"✗ Lỗi database: {e}")
        return False
    except Exception as e:
        if connection:
            connection.rollback()
        print(f"✗ Lỗi: {e}")
        return False
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()


if __name__ == '__main__':
    print("Đang tính lại tổng giá trị và tổng số lượng cho tất cả đơn hàng...\n")
    
    # Xác nhận từ người dùng
    confirm = input("Bạn có chắc muốn cập nhật tất cả đơn hàng? (yes/no): ")
    if confirm.lower() not in ['yes', 'y']:
        print("Đã hủy.")
        sys.exit(0)
    
    success = recalculate_order_totals()
    
    if success:
        print("✓ Hoàn thành!")
    else:
        print("✗ Có lỗi xảy ra!")
        sys.exit(1)

