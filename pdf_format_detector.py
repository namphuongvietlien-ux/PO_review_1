"""
Module nhận diện format PDF và store type
"""

import re
from typing import Optional, Tuple

def detect_format_from_filename(filename: str) -> Optional[str]:
    """
    Nhận diện format từ tên file
    
    Returns:
        'BHX_PO', 'EMART_PO', 'COOP_PO', 'GUARDIAN_PO', 'KINGFOODMART_PO', 'ANNAM_PO', hoặc 'GO_PURCHASE_NOTE' (default)
    """
    filename_upper = filename.upper()
    
    # BHX: có "BHX" trong tên file
    if 'BHX' in filename_upper:
        return 'BHX_PO'
    
    # Emart: có "PURCHASE ORDER" và số trong ngoặc, hoặc "EMART"
    if 'EMART' in filename_upper:
        return 'EMART_PO'
    if 'PURCHASE ORDER' in filename_upper and '(' in filename and ')' in filename:
        return 'EMART_PO'

    # Coop: có "COOP" hoặc "POM" trong tên file
    if 'COOP' in filename_upper or 'POM' in filename_upper:
        return 'COOP_PO'

    # Guardian: có "GUARDIAN" hoặc pattern "PURCHASE ORDER_" trong tên file
    if 'GUARDIAN' in filename_upper or 'PURCHASE ORDER_' in filename_upper:
        return 'GUARDIAN_PO'
    
    # Kingfoodmart: có "KSL" hoặc "KINGFOOD" trong tên file
    if 'KSL' in filename_upper or 'KINGFOOD' in filename_upper:
        return 'KINGFOODMART_PO'
    
    # An Nam: có "AD" ở đầu filename (pattern: AD030000071016_...)
    if filename_upper.startswith('AD') and len(filename_upper) > 2 and filename_upper[2:3].isdigit():
        return 'ANNAM_PO'
    
    # MegaMarket: có "MMVN" hoặc "MEGAMARKET" hoặc "EXPORT_ORDER" trong filename
    if 'MMVN' in filename_upper or 'MEGAMARKET' in filename_upper or 'EXPORT_ORDER' in filename_upper:
        return 'MEGAMARKET_PO'

    # LOTTE: tên file thường là OrderDocument_yyyyMMddHHMMSS.pdf
    if 'LOTTE' in filename_upper or 'ORDERDOCUMENT' in filename_upper:
        return 'LOTTE_PO'
    
    # GO!: default (các file còn lại)
    return 'GO_PURCHASE_NOTE'


def detect_format_from_content(pdf_text: str) -> Optional[str]:
    """
    Nhận diện format từ nội dung PDF
    
    Returns:
        'BHX_PO', 'EMART_PO', 'COOP_PO', 'GUARDIAN_PO', 'KINGFOODMART_PO', 'ANNAM_PO', 'GO_PURCHASE_NOTE', hoặc None
    """
    pdf_text_upper = pdf_text.upper()
    
    # BHX: có keywords đặc trưng
    if 'BHX' in pdf_text_upper or 'BDI' in pdf_text_upper or 'KHO DC' in pdf_text_upper:
        return 'BHX_PO'
    
    # Emart: có "EMART" hoặc "SAP NETWEAVER"
    if 'EMART' in pdf_text_upper or 'SAP NETWEAVER' in pdf_text_upper:
        return 'EMART_PO'
    
    # Coop: có "JDA SOFTWARE" hoặc "P/O NUMBER"
    if 'JDA SOFTWARE' in pdf_text_upper or 'P/O NUMBER' in pdf_text_upper or 'BILL TO:' in pdf_text_upper:
        return 'COOP_PO'

    # Guardian: có "GUARDIAN" hoặc "PHÂN PHỐI ĐẾN"
    if 'GUARDIAN' in pdf_text_upper or 'PHÂN PHỐI ĐẾN' in pdf_text_upper:
        return 'GUARDIAN_PO'

    # Kingfoodmart: có "KING FOOD MARKET" hoặc "KINGFOOD" hoặc "ĐƠN ĐẶT HÀNG" với "PO Number"
    if 'KING FOOD MARKET' in pdf_text_upper or 'KINGFOOD' in pdf_text_upper or ('ĐƠN ĐẶT HÀNG' in pdf_text_upper and 'PO NUMBER' in pdf_text_upper):
        return 'KINGFOODMART_PO'

    # An Nam: có "CÔNG TY CỔ PHẦN SÀI GÒN HD" hoặc "Mã kho: Vista Verde"
    if 'CÔNG TY CỔ PHẦN SÀI GÒN HD' in pdf_text_upper or 'MÃ KHO: VISTA VERDE' in pdf_text_upper or ('ĐƠN ĐẶT HÀNG' in pdf_text_upper and 'SỐ ĐƠN HÀNG:' in pdf_text_upper):
        return 'ANNAM_PO'
    
    # MegaMarket: có "MEGAMARKET" hoặc "MMVN" hoặc "EXPORT ORDER"
    if 'MEGAMARKET' in pdf_text_upper or 'MMVN' in pdf_text_upper or 'EXPORT ORDER' in pdf_text_upper:
        return 'MEGAMARKET_PO'

    # LOTTE: có "LOTTE MART" hoặc "ORD SHEET" hoặc "Ord slip no"
    if 'LOTTE MART' in pdf_text_upper or 'ORD SHEET' in pdf_text_upper or 'ORD SLIP NO' in pdf_text_upper:
        return 'LOTTE_PO'
    
    # GO!: có "GO!" hoặc "COM.CONTRACT" hoặc "AD.CH"
    if 'GO!' in pdf_text or 'COM.CONTRACT' in pdf_text or 'AD.CH' in pdf_text:
        return 'GO_PURCHASE_NOTE'
    
    return None


def detect_pdf_format(pdf_text: str, filename: str) -> Tuple[str, str]:
    """
    Nhận diện format PDF (hybrid: filename + content)
    
    Returns:
        (format, store_code): ('BHX_PO', 'BHX'), ('EMART_PO', 'EMART'), ('COOP_PO', 'COOP'), ('GUARDIAN_PO', 'GUARDIAN'), ('KINGFOODMART_PO', 'KINGFOODMART'), ('ANNAM_PO', 'ANNAM'), ('MEGAMARKET_PO', 'MEGAMARKET'), ('GO_PURCHASE_NOTE', 'GO')
    """
    # 1. Nhận diện từ filename
    format_from_file = detect_format_from_filename(filename)
    
    # 2. Nhận diện từ content
    format_from_content = detect_format_from_content(pdf_text)
    
    # 3. Nếu khớp → return
    if format_from_file == format_from_content:
        format_type = format_from_file
    else:
        # Ưu tiên content nếu có, nếu không thì dùng filename
        format_type = format_from_content or format_from_file
    
    # 4. Map format → store_code
    format_to_store = {
        'BHX_PO': 'BHX',
        'EMART_PO': 'EMART',
        'COOP_PO': 'COOP',
        'GUARDIAN_PO': 'GUARDIAN',
        'KINGFOODMART_PO': 'KINGFOODMART',
        'ANNAM_PO': 'ANNAM',
        'MEGAMARKET_PO': 'MEGAMARKET',
        'LOTTE_PO': 'LOTTE',
        'GO_PURCHASE_NOTE': 'GO'
    }
    
    store_code = format_to_store.get(format_type, 'GO')
    
    return format_type, store_code


def extract_order_no_from_filename(filename: str, format_type: str) -> Optional[str]:
    """
    Trích xuất Order No từ filename (cho BHX)
    
    Args:
        filename: Tên file PDF
        format_type: Format PDF ('BHX_PO', 'EMART_PO', 'COOP_PO', 'GUARDIAN_PO', 'GO_PURCHASE_NOTE')
    
    Returns:
        Order No hoặc None
    """
    filename_upper = filename.upper()

    if format_type == 'BHX_PO':
        # Pattern: *PO* (ví dụ: 14365PO2510284154)
        match = re.search(r'(\d+PO\d+)', filename.upper())
        if match:
            return match.group(1)
    
    elif format_type == 'EMART_PO':
        # Pattern: Purchase Order (4500498069)
        match = re.search(r'\((\d+)\)', filename)
        if match:
            return match.group(1)

    elif format_type == 'GUARDIAN_PO':
        # Pattern: Purchase Order_359010026914
        match = re.search(r'PURCHASE[\s_-]?ORDER[\s_-]?(\d+)', filename_upper)
        if match:
            return match.group(1)
    
    elif format_type == 'KINGFOODMART_PO':
        # Pattern: KSL-PO1002265541 hoặc PO1002265541
        match = re.search(r'PO\s*(\d+)', filename_upper)
        if match:
            return f"PO{match.group(1)}"
    
    elif format_type == 'ANNAM_PO':
        # Pattern: AD030000071016_20251108073109.pdf -> AD030000071016
        match = re.search(r'^(AD\d+)', filename_upper)
        if match:
            return match.group(1)
    
    elif format_type == 'MEGAMARKET_PO':
        # Pattern: MMVN_export_order_1763005395978 1.pdf -> 1763005395978
        # Hoặc tìm số sau "export_order_" hoặc "order_"
        match = re.search(r'(?:export_)?order[_\s]*(\d+)', filename_upper)
        if match:
            return match.group(1)
        # Pattern khác: tìm số dài (có thể là order no)
        match = re.search(r'(\d{10,})', filename_upper)
        if match:
            return match.group(1)
    
    elif format_type == 'LOTTE_PO':
        # Ord sheet number (dòng đầu tiên)
        match = re.search(r'Ord\s+sheet\s+(\d+)', filename_upper, re.IGNORECASE)
        if match:
            return match.group(1)
        # Hoặc "Ord slip no" với định dạng 251110-01012-00135
        match = re.search(r'Ord\s+slip\s+no\s*[:\-]?\s*([A-Z0-9\-]+)', filename_upper, re.IGNORECASE)
        if match:
            return match.group(1)
    
    return None


def extract_order_no_from_text(pdf_text: str, format_type: str) -> Optional[str]:
    """
    Trích xuất Order No từ nội dung PDF
    """
    if format_type == 'COOP_PO':
        match = re.search(r'P/O\s+Number:\s*([A-Z0-9\-]+)', pdf_text, re.IGNORECASE)
        if match:
            return match.group(1)
    elif format_type == 'GUARDIAN_PO':
        match = re.search(r'PO\s*No\.?\s*[:\-]\s*([A-Z0-9\-]+)', pdf_text, re.IGNORECASE)
        if match:
            return match.group(1)
        match = re.search(r'MÃ\s+ĐƠN\s+HÀNG\s*\(PO\s+No\.\)\s*:\s*([A-Z0-9\-]+)', pdf_text, re.IGNORECASE)
        if match:
            return match.group(1)
    elif format_type == 'KINGFOODMART_PO':
        # Pattern: PO Number: PO1002265541 hoặc PO      Number: PO1002265541
        match = re.search(r'PO\s+Number\s*:\s*(PO\d+)', pdf_text, re.IGNORECASE)
        if match:
            return match.group(1)
        # Pattern khác: PO Number: 1002265541
        match = re.search(r'PO\s+Number\s*:\s*(\d+)', pdf_text, re.IGNORECASE)
        if match:
            return f"PO{match.group(1)}"
    elif format_type == 'ANNAM_PO':
        # Pattern: Số đơn hàng: AD030000071016
        match = re.search(r'Số\s+đơn\s+hàng\s*:\s*([A-Z0-9]+)', pdf_text, re.IGNORECASE)
        if match:
            return match.group(1)
    elif format_type == 'MEGAMARKET_PO':
        # Pattern: Order No: 1763005395978 hoặc Order Number: 1763005395978
        match = re.search(r'Order\s+(?:No|Number)\s*[:\-]?\s*(\d+)', pdf_text, re.IGNORECASE)
        if match:
            return match.group(1)
        # Vietnamese label: "Số thứ tự đơn đặt hàng"
        match = re.search(r'Số\s+thứ\s+tự\s+đơn\s+đặt\s+hàng\s*[:\-]?\s*([A-Z0-9\-/\.]+)', pdf_text, re.IGNORECASE)
        if match:
            return match.group(1)
        # Pattern khác: tìm số dài trong text
        match = re.search(r'(\d{10,})', pdf_text)
        if match:
            return match.group(1)
    elif format_type == 'LOTTE_PO':
        # Ord sheet number (dòng đầu tiên)
        match = re.search(r'Ord\s+sheet\s+(\d+)', pdf_text, re.IGNORECASE)
        if match:
            return match.group(1)
        # Hoặc "Ord slip no" với định dạng 251110-01012-00135
        match = re.search(r'Ord\s+slip\s+no\s*[:\-]?\s*([A-Z0-9\-]+)', pdf_text, re.IGNORECASE)
        if match:
            return match.group(1)
    return None


def get_store_id_from_code(store_code: str, db_connection=None) -> Optional[int]:
    """
    Lấy store_id từ store_code
    
    Args:
        store_code: 'GO', 'BHX', 'EMART'
        db_connection: MySQL connection (optional)
    
    Returns:
        store_id hoặc None
    """
    if not db_connection:
        # Default mapping nếu không có DB connection
        default_mapping = {
            'GO': 1,
            'BHX': 2,
            'EMART': 3
        }
        return default_mapping.get(store_code.upper())
    
    try:
        cursor = db_connection.cursor()
        cursor.execute("SELECT id FROM stores WHERE store_code = %s", (store_code.upper(),))
        result = cursor.fetchone()
        cursor.close()
        
        if result:
            return result[0]
    except Exception as e:
        print(f"Lỗi khi lấy store_id: {e}")
    
    return None

