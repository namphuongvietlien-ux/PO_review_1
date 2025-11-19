"""
Script để phân tích format PDF của các cửa hàng khác nhau
Giúp hiểu cấu trúc và thiết kế database phù hợp
"""

import sys
import os
import io
from pypdf import PdfReader

# Fix encoding cho Windows console
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

def read_pdf_text(pdf_path):
    """Đọc text từ PDF"""
    try:
        reader = PdfReader(pdf_path)
        text = ""
        for page in reader.pages:
            text += page.extract_text() + "\n"
        return text
    except Exception as e:
        print(f"Lỗi khi đọc PDF: {e}")
        return None

def analyze_pdf_format(pdf_text, filename):
    """Phân tích format PDF"""
    print(f"\n{'='*80}")
    print(f"Phân tích file: {filename}")
    print(f"{'='*80}\n")
    
    # Tìm các keywords đặc trưng
    keywords = {
        'GO!': ['GO!', 'Purchase Note', 'Com.Contract', 'Ad.Ch', 'Order No'],
        'BHX': ['BHX', 'BDI', 'Kho DC', 'PO No', 'Purchase Order'],
        'Emart': ['Emart', 'Purchase Order', 'SAP NetWeaver', 'PO No.']
    }
    
    detected_formats = []
    for store, keys in keywords.items():
        found = [key for key in keys if key.upper() in pdf_text.upper()]
        if found:
            detected_formats.append((store, found))
    
    print("📋 Keywords tìm thấy:")
    for store, found in detected_formats:
        print(f"  - {store}: {', '.join(found)}")
    
    # Tìm các trường quan trọng
    important_fields = [
        'Order No', 'PO No', 'Purchase Order',
        'Order Date', 'Date',
        'Vendor', 'Supplier',
        'Delivered To', 'Delivery To', 'Ship To',
        'For Store', 'Store',
        'Com.Contract', 'Ad.Ch',
        'Delivery Date',
        'VAT',
        'Department'
    ]
    
    print("\n📌 Các trường tìm thấy trong PDF:")
    found_fields = []
    for field in important_fields:
        if field in pdf_text:
            found_fields.append(field)
            # Tìm giá trị sau field
            idx = pdf_text.find(field)
            if idx != -1:
                snippet = pdf_text[idx:idx+100].replace('\n', ' ')
                print(f"  ✓ {field}: {snippet[:80]}...")
    
    # Hiển thị một phần text để xem cấu trúc
    print("\n📄 Mẫu nội dung PDF (500 ký tự đầu):")
    print("-" * 80)
    print(pdf_text[:500])
    print("-" * 80)
    
    # Tìm pattern Order No
    print("\n🔍 Tìm Order No / PO No:")
    patterns = [
        r'Order No[:\s]+([A-Z0-9]+)',
        r'PO No[:\s.]+([A-Z0-9]+)',
        r'Purchase Order[:\s]+([A-Z0-9]+)',
    ]
    
    import re
    for pattern in patterns:
        matches = re.findall(pattern, pdf_text, re.IGNORECASE)
        if matches:
            print(f"  Pattern '{pattern}': {matches[:5]}")
    
    return detected_formats

def main():
    """Hàm main"""
    if len(sys.argv) < 2:
        print("Sử dụng: python analyze_pdf_formats.py <file1.pdf> [file2.pdf] ...")
        print("\nVí dụ:")
        print("  python analyze_pdf_formats.py 'pdf/BHX_*.pdf' 'pdf/Purchase Order (*).PDF'")
        return
    
    pdf_files = sys.argv[1:]
    
    for pdf_path in pdf_files:
        if not os.path.exists(pdf_path):
            print(f"✗ Không tìm thấy file: {pdf_path}")
            continue
        
        filename = os.path.basename(pdf_path)
        print(f"\n{'='*80}")
        print(f"Đang phân tích: {filename}")
        print(f"{'='*80}")
        
        pdf_text = read_pdf_text(pdf_path)
        if not pdf_text:
            print(f"✗ Không thể đọc file: {pdf_path}")
            continue
        
        analyze_pdf_format(pdf_text, filename)
        
        print(f"\n📊 Thống kê:")
        print(f"  - Tổng số ký tự: {len(pdf_text)}")
        print(f"  - Số dòng: {pdf_text.count(chr(10))}")
        print(f"  - Số từ: {len(pdf_text.split())}")

if __name__ == '__main__':
    main()

