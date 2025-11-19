import sys
import io
import os
from openai import OpenAI
from pypdf import PdfReader
import mysql.connector
from mysql.connector import Error
from datetime import datetime
import re
import json
from typing import Optional
from pdf_format_detector import (
    detect_pdf_format,
    extract_order_no_from_filename,
    extract_order_no_from_text,
    get_store_id_from_code,
)

# OCR imports (optional - chỉ import khi cần)
try:
    from pdf2image import convert_from_path
    from PIL import Image
    import easyocr
    import numpy as np
    # Đường dẫn Poppler cho Windows (có thể override bằng biến môi trường POPPLER_PATH)
    POPPLER_PATH = os.getenv('POPPLER_PATH', r"C:\\Tools\\poppler-25.07.0\\Library\\bin")
    if POPPLER_PATH and not os.path.isdir(POPPLER_PATH):
        # Nếu đường dẫn mặc định không tồn tại, bỏ qua để dùng PATH hệ thống
        POPPLER_PATH = None
    OCR_AVAILABLE = True
    # Cache EasyOCR reader để tránh khởi tạo lại mỗi lần (tăng tốc đáng kể)
    _OCR_READER = None
    _OCR_READER_INITIALIZED = False
except ImportError:
    POPPLER_PATH = None
    np = None
    OCR_AVAILABLE = False
    _OCR_READER = None
    _OCR_READER_INITIALIZED = False
    print("⚠ OCR libraries chưa được cài đặt. Chạy: pip install pdf2image Pillow easyocr")


# Fix encoding for Windows terminal (chỉ khi chạy script trực tiếp, không khi import)
# Không fix encoding khi import vào Flask app để tránh lỗi "I/O operation on closed file"
if sys.platform == 'win32' and __name__ == '__main__':
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    except (AttributeError, ValueError):
        # Nếu stdout đã bị đóng hoặc không có buffer, bỏ qua
        pass

# Import cấu hình tập trung (nếu có)
try:
    from config import OPENAI_API_KEY, OPENAI_BASE_URL, DB_CONFIG
except ImportError:
    # Fallback: Cấu hình trực tiếp trong file này
    OPENAI_API_KEY = os.getenv('OPENAI_API_KEY', "sk-6FduuWR74l0ZgboirxTM8PWunl9nqeGhrT0pT55NqheSLkiz")
    OPENAI_BASE_URL = os.getenv('OPENAI_BASE_URL', "https://api.chatanywhere.tech/v1")
    DB_CONFIG = {
        'host': os.getenv('DB_HOST', 'localhost'),
        'user': os.getenv('DB_USER', 'root'),
        'password': os.getenv('DB_PASSWORD', ''),
        'database': os.getenv('DB_NAME', 'po'),
        'charset': 'utf8mb4'
    }

# Khởi tạo OpenAI client
client = OpenAI(
    api_key=OPENAI_API_KEY,
    base_url=OPENAI_BASE_URL
)


def read_pdf_with_ocr(file_path: str, use_ocr: bool = True) -> str:
    """
    Đọc nội dung từ file PDF, tự động dùng OCR nếu PDF là dạng ảnh
    
    Args:
        file_path: Đường dẫn file PDF
        use_ocr: Có sử dụng OCR khi PDF không có text không (default: True)
    
    Returns:
        Text content từ PDF
    """
    try:
        ext = os.path.splitext(file_path)[1].lower()
        if ext == '.txt':
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()

        # Bước 1: Thử extract text thông thường
        reader = PdfReader(file_path)
        text = ""
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
        
        text = text.strip()
        
        # Bước 2: Kiểm tra xem có đủ text không
        # Nếu text rỗng hoặc quá ít (< 50 ký tự) = có thể là PDF ảnh
        if (not text or len(text.strip()) < 50) and use_ocr:
            print(f"⚠ PDF có ít/không có text ({len(text) if text else 0} ký tự), có thể là PDF scan.")
            
            # Thử OCR nếu available
            if OCR_AVAILABLE:
                print(f"   Đang thử dùng OCR để đọc text từ ảnh...")
                try:
                    ocr_text = extract_text_with_ocr(file_path)
                    if ocr_text and len(ocr_text.strip()) > len(text.strip() if text else ""):
                        print(f"✓ OCR đã extract được {len(ocr_text)} ký tự (tốt hơn text gốc)")
                        return ocr_text.strip()
                    elif ocr_text:
                        print(f"⚠ OCR extract được {len(ocr_text)} ký tự nhưng không tốt hơn text gốc")
                        # Vẫn dùng OCR text nếu text gốc quá ít
                        if len(text.strip() if text else "") < 20:
                            return ocr_text.strip()
                    else:
                        print(f"⚠ OCR không extract được text")
                except Exception as ocr_error:
                    print(f"⚠ Lỗi OCR: {ocr_error}")
                    print(f"   Dùng text gốc (nếu có)")
        
        # Nếu không có text và không dùng OCR được, trả về None
        if not text or len(text.strip()) == 0:
            if not OCR_AVAILABLE:
                print("⚠ PDF không có text và OCR chưa được cài đặt")
                print("   Cài đặt OCR: pip install pdf2image Pillow easyocr")
            return None
        
        return text if text else None
    except Exception as e:
        print(f"Lỗi khi đọc PDF: {e}")
        return None


def _get_ocr_reader():
    """
    Lấy hoặc khởi tạo EasyOCR reader (cache để tăng tốc)
    
    Returns:
        EasyOCR Reader instance hoặc None nếu lỗi
    """
    global _OCR_READER, _OCR_READER_INITIALIZED
    
    if not OCR_AVAILABLE:
        return None
    
    # Nếu đã khởi tạo, trả về reader đã cache
    if _OCR_READER_INITIALIZED and _OCR_READER is not None:
        return _OCR_READER
    
    # Khởi tạo reader lần đầu
    print("  → Đang khởi tạo OCR reader (chỉ 1 lần, sẽ cache lại)...")
    try:
        # Thử dùng GPU nếu có, nếu không thì dùng CPU
        use_gpu = os.getenv('OCR_USE_GPU', 'auto').lower()
        if use_gpu == 'auto':
            # Tự động phát hiện GPU
            try:
                import torch
                use_gpu = torch.cuda.is_available()
            except:
                use_gpu = False
        else:
            use_gpu = use_gpu == 'true'
        
        if use_gpu:
            print("  → Sử dụng GPU để tăng tốc OCR")
        else:
            print("  → Sử dụng CPU (chậm hơn, nhưng ổn định)")
        
        # Khởi tạo với settings tối ưu
        _OCR_READER = easyocr.Reader(
            ['vi', 'en'], 
            gpu=use_gpu,
            verbose=False  # Tắt log để nhanh hơn
        )
        _OCR_READER_INITIALIZED = True
        print("  ✓ OCR reader đã sẵn sàng (đã cache)")
        return _OCR_READER
    except Exception as ocr_init_error:
        print(f"  ✗ Lỗi khởi tạo OCR: {ocr_init_error}")
        _OCR_READER = None
        _OCR_READER_INITIALIZED = False
        return None


def extract_text_with_ocr(file_path: str, max_pages: int = 1, dpi: int = 200) -> str:
    """
    Extract text từ PDF dạng ảnh bằng OCR (đã tối ưu tốc độ)
    
    Args:
        file_path: Đường dẫn file PDF
        max_pages: Số trang tối đa để OCR (default: 1 - chỉ trang đầu, nhanh nhất)
        dpi: Độ phân giải ảnh (default: 200 - cân bằng giữa tốc độ và chất lượng)
    
    Returns:
        Text đã được OCR
    """
    if not OCR_AVAILABLE:
        print("  ✗ OCR libraries chưa được cài đặt")
        print("  → Chạy: pip install pdf2image Pillow easyocr")
        return ""
    
    try:
        # Chuyển PDF thành images với DPI thấp hơn để nhanh hơn
        print(f"  → Đang chuyển PDF thành ảnh (DPI: {dpi})...")
        try:
            convert_kwargs = {'dpi': dpi}  # Giảm từ 300 xuống 200 để nhanh hơn
            if POPPLER_PATH:
                convert_kwargs['poppler_path'] = POPPLER_PATH
                print(f"  → Sử dụng poppler ở: {POPPLER_PATH}")
            images = convert_from_path(file_path, **convert_kwargs)
        except Exception as poppler_error:
            print(f"  ⚠ Lỗi poppler: {poppler_error}")
            print("  → Cần cài đặt Poppler. Xem OCR_SETUP.md")
            return ""
        
        if not images:
            print("  ✗ Không thể chuyển PDF thành ảnh")
            return ""
        
        print(f"  → Đã chuyển thành {len(images)} trang ảnh")
        
        # Lấy OCR reader (đã cache)
        reader = _get_ocr_reader()
        if reader is None:
            return ""
        
        # OCR chỉ số trang cần thiết (mặc định chỉ trang đầu)
        pages_to_ocr = min(len(images), max_pages)
        if len(images) > max_pages:
            print(f"  ⚠ PDF có {len(images)} trang, chỉ OCR {pages_to_ocr} trang đầu (để tăng tốc)")
        
        all_text = []
        for i, image in enumerate(images[:pages_to_ocr], 1):
            print(f"  → Đang OCR trang {i}/{pages_to_ocr}...")
            try:
                image_np = np.array(image)
                # Tối ưu: chỉ lấy text, bỏ qua confidence và bbox để nhanh hơn
                results = reader.readtext(
                    image_np,
                    paragraph=False,  # Tắt paragraph để nhanh hơn
                    detail=0  # Chỉ lấy text, không lấy bbox và confidence
                )
                
                # Kết hợp tất cả text từ OCR
                # detail=0 trả về list of strings
                if isinstance(results, list):
                    page_text = "\n".join([str(r) for r in results if r])
                else:
                    page_text = str(results) if results else ""
                all_text.append(page_text)
            except Exception as page_error:
                print(f"  ⚠ Lỗi OCR trang {i}: {page_error}")
                continue
        
        final_text = "\n\n".join(all_text)
        print(f"  ✓ OCR hoàn thành: {len(final_text)} ký tự")
        return final_text
        
    except Exception as e:
        print(f"  ✗ Lỗi OCR: {e}")
        import traceback
        traceback.print_exc()
        return ""


def read_pdf(file_path: str) -> str:
    """
    Đọc nội dung từ file PDF (wrapper function, tự động dùng OCR nếu cần)
    
    Args:
        file_path: Đường dẫn file PDF
    """
    return read_pdf_with_ocr(file_path, use_ocr=True)


def clean_currency_value(value):
    """Chuyển đổi giá trị tiền tệ từ string sang số"""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            return None

        # Loại bỏ ký tự tiền tệ và khoảng trắng đặc biệt
        cleaned = (
            cleaned.replace('đ', '')
            .replace('Đ', '')
            .replace('₫', '')
            .replace('VND', '')
            .replace('vnd', '')
        )
        cleaned = re.sub(r'\s+', '', cleaned)

        # Giữ lại chỉ số, dấu chấm, dấu phẩy và dấu âm
        cleaned = re.sub(r'[^0-9,\.\-]', '', cleaned)
        if not cleaned:
            return None

        # Xác định cách xử lý dấu phân cách
        dot_count = cleaned.count('.')
        comma_count = cleaned.count(',')

        if dot_count > 1 and comma_count == 0:
            # Trường hợp 1.416.000
            cleaned = cleaned.replace('.', '')
        elif comma_count > 1 and dot_count == 0:
            # Trường hợp 1,416,000
            cleaned = cleaned.replace(',', '')
        elif dot_count >= 1 and comma_count >= 1:
            # Trường hợp 1,728,000.00 hoặc 1.728.000,00
            if cleaned.rfind('.') > cleaned.rfind(','):
                # 1,728,000.00 -> giữ . làm decimal
                cleaned = cleaned.replace(',', '')
            else:
                # 1.728.000,00 -> chuyển , thành decimal
                cleaned = cleaned.replace('.', '')
                cleaned = cleaned.replace(',', '.')
        else:
            # Chỉ có một dấu
            if dot_count == 1:
                decimal_part = cleaned.split('.')[-1]
                if len(decimal_part) == 3:
                    # 1.416 => thousand separator
                    cleaned = cleaned.replace('.', '')
            if comma_count == 1:
                decimal_part = cleaned.split(',')[-1]
                if len(decimal_part) == 3:
                    cleaned = cleaned.replace(',', '')
                else:
                    cleaned = cleaned.replace(',', '.')

        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def clean_number_value(value):
    """Làm sạch giá trị số (không phải tiền tệ) từ string sang float"""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    
    # Loại bỏ dấu phẩy phân cách hàng nghìn, giữ lại dấu chấm cho số thập phân
    cleaned = str(value).replace(',', '').replace(' ', '').strip()
    
    try:
        return float(cleaned)
    except (ValueError, TypeError):
        return None

def calculate_kingfoodmart_item_total(item: dict) -> Optional[float]:
    """
    Tính tổng giá trị cho item của Kingfoodmart theo công thức DUY NHẤT:
    total_net_purchase_price = Số lượng * Đơn giá cuối (-VAT)
    """
    try:
        so_luong = clean_number_value(item.get('ou_qty') or item.get('so_luong') or item.get('số_lượng'))
        don_gia = clean_currency_value(item.get('net_purchase_price') or item.get('don_gia_cuoi') or item.get('đơn_giá_cuối'))

        if so_luong is None or don_gia is None:
            return None

        return so_luong * don_gia

    except Exception as e:
        print(f"⚠ Lỗi khi tính tổng Kingfoodmart: {e}")
        return None

def normalize_date_string(date_str: str) -> Optional[str]:
    """Chuẩn hóa chuỗi ngày dạng dd/mm/yy hoặc dd/mm/yyyy"""
    if not date_str:
        return None
    parts = date_str.strip().split('/')
    if len(parts) != 3:
        return None
    day, month, year = parts
    day = day.zfill(2)
    month = month.zfill(2)
    year = year.strip()
    if len(year) == 2:
        year = '20' + year
    elif len(year) == 4:
        year = year
    else:
        return None
    return f"{day}/{month}/{year} 00:00"


def extract_coop_order_date(pdf_text: str) -> Optional[str]:
    """Trích xuất ngày đặt hàng từ Coop PO"""
    if not pdf_text:
        return None
    lines = pdf_text.splitlines()
    for line in lines:
        upper = line.upper()
        if 'DATE' in upper:
            # Bỏ qua các dòng không phải ngày chính
            if any(keyword in upper for keyword in ['ENTRY DATE', 'EXPECTED RECEIPT', 'CANCEL DATE', 'RECEIPT DATE', 'TIME']):
                continue
            match = re.search(r'DATE[:\s-]*([0-9]{1,2}/[0-9]{1,2}/[0-9]{2,4})', line, re.IGNORECASE)
            if match:
                return match.group(1)
    return None


def extract_guardian_order_date(pdf_text: str) -> Optional[str]:
    """Trích xuất ngày đặt hàng từ Guardian PO"""
    if not pdf_text:
        return None
    # Ưu tiên tìm "Ngày Duyệt" hoặc "Confirmed Date"
    patterns = [
        r'Ngày\s+Duyệt\s*\(.*?\)\s*:\s*([0-9]{1,2}/[0-9]{1,2}/[0-9]{2,4})',
        r'Confirmed\s+Date\s*[:\-]\s*([0-9]{1,2}/[0-9]{1,2}/[0-9]{2,4})',
        r'Date\s*[:\-]\s*([0-9]{1,2}/[0-9]{1,2}/[0-9]{2,4})'
    ]
    for pattern in patterns:
        match = re.search(pattern, pdf_text, re.IGNORECASE)
        if match:
            return match.group(1) + " 00:00"
    return None

def extract_kingfoodmart_order_date(pdf_text: str) -> Optional[str]:
    """
    Trích xuất ngày đặt hàng từ PDF Kingfoodmart
    Format: "Ngày Đặt Hàng: 06-11-2025" -> "06/11/2025 00:00"
    """
    if not pdf_text:
        return None
    # Tìm "Ngày Đặt Hàng: dd-mm-yyyy"
    match = re.search(r'Ngày\s+Đặt\s+Hàng\s*:\s*(\d{2})-(\d{2})-(\d{4})', pdf_text, re.IGNORECASE)
    if match:
        day, month, year = match.groups()
        return f"{day}/{month}/{year} 00:00"
    return None

def extract_annam_order_date(pdf_text: str) -> Optional[str]:
    """
    Trích xuất ngày đặt hàng từ PDF Ân Nam
    Format: "Ngày tạo đơn: 05/11/2025 13:00" -> "05/11/2025 13:00"
    """
    if not pdf_text:
        return None
    # Tìm "Ngày tạo đơn: dd/mm/yyyy HH:MM"
    match = re.search(r'Ngày\s+tạo\s+đơn\s*:\s*(\d{2})/(\d{2})/(\d{4})\s+(\d{2}):(\d{2})', pdf_text, re.IGNORECASE)
    if match:
        day, month, year, hour, minute = match.groups()
        return f"{day}/{month}/{year} {hour}:{minute}"
    return None

def extract_lotte_order_date(pdf_text: str) -> Optional[str]:
    """Trích xuất ngày đặt hàng từ Lotte PO (Ord dt : dd/mm/yyyy)"""
    if not pdf_text:
        return None
    match = re.search(r'Ord\s+dt\s*:\s*(\d{1,2})/(\d{1,2})/(\d{2,4})', pdf_text, re.IGNORECASE)
    if match:
        day, month, year = match.groups()
        if len(year) == 2:
            year = f"20{year}"
        return f"{day.zfill(2)}/{month.zfill(2)}/{year} 00:00"
    return None


def extract_lotte_delivery_date(pdf_text: str) -> Optional[str]:
    """Trích xuất ngày giao hàng từ cụm 'Khẩn cấp' hoặc 'Sply dt'"""
    if not pdf_text:
        return None
    match = re.search(r'(?:Kh[ảa]n\s*c[ấa]p|Sply\s*dt)\s*:?[ \t]*?(\d{2}/\d{2}/\d{4})\s*(\d{2}:\d{2})', pdf_text, re.IGNORECASE)
    if match:
        date_part, time_part = match.groups()
        return f"{date_part} {time_part}"
    return None

def get_prompt_template(format_type: str, pdf_text: str, filename: str = "") -> str:
    """
    Tạo prompt template động theo format PDF
    
    Args:
        format_type: 'GO_PURCHASE_NOTE', 'BHX_PO', 'EMART_PO'
        pdf_text: Nội dung PDF
        filename: Tên file (để extract Order No nếu cần)
    
    Returns:
        Prompt string
    """
    # Base prompt cho số tiền (chung cho tất cả format)
    currency_instructions = """QUAN TRỌNG VỀ SỐ TIỀN - ĐỌC KỸ:
- net_purchase_price: Là ĐƠN GIÁ (giá mua cho 1 đơn vị sản phẩm). Ví dụ: nếu giá là 36.000 đồng/1 cái thì net_purchase_price = 36000
- total_net_purchase_price: Là TỔNG GIÁ (đơn giá x số lượng). Ví dụ: nếu đơn giá 36.000 và số lượng 24 thì total_net_purchase_price = 864000
- Tất cả số tiền phải là SỐ THUẦN (loại bỏ dấu chấm, phẩy, khoảng trắng). Ví dụ: "36.000" -> 36000, "1.416.000" -> 1416000
- Trong PDF, thường có cột "Net Purchase Price" (đơn giá) và "Total Net Purchase Price" (tổng giá) - hãy đọc chính xác từng cột"""

    # Base prompt cho Delivered To (chung)
    delivered_to_instructions = """QUAN TRỌNG VỀ TRƯỜNG "Delivered To":
- "delivered_to": Phải lấy CHÍNH XÁC giá trị từ cột/trường "Delivered To" hoặc "Delivery To" hoặc "Ship To" trong PDF
- Chỉ lấy TÊN/TÊN CỬA HÀNG, không bao gồm địa chỉ chi tiết
- Ví dụ: Nếu PDF có "Delivered To: GO! DONG NAI" thì delivered_to = "GO! DONG NAI"
- Nếu có địa chỉ đi kèm, chỉ lấy phần tên, địa chỉ đầy đủ đưa vào "delivered_to_address"
- Hãy tìm chính xác label "Delivered To" hoặc "Delivery To" hoặc "Ship To" trong PDF và lấy giá trị ngay sau đó"""

    # Format-specific instructions
    if format_type == 'GO_PURCHASE_NOTE':
        format_instructions = """ĐÂY LÀ PDF CỦA GO! (Purchase Note):
- Tìm "Order No" hoặc "Order Number" để lấy số đơn hàng
- Tìm "Order By / Date" hoặc "Order Date" để lấy ngày đặt hàng
- Tìm "Vendor:" và lấy mã nhà cung cấp trong ngoặc (ví dụ: (100070))
- Tìm "Com.Contract" (có thể có hoặc không)
- Tìm "Ad.Ch" (có thể có hoặc không)
- Tìm "Delivered To:" để lấy thông tin giao hàng
- Tìm "For Store:" để lấy tên cửa hàng"""
    
    elif format_type == 'BHX_PO':
        format_instructions = """ĐÂY LÀ PDF CỦA BHX (Purchase Order):
- Order No có thể nằm trong filename hoặc trong PDF (tìm "PO No" hoặc pattern sốPOsố)
- Tìm "Ngày NCC giao hàng" hoặc "Date" để lấy ngày
- Tìm "NCC:" hoặc "Tên NCC:" để lấy thông tin nhà cung cấp (mã và tên)
- Tìm "Kho NCC giao hàng:" để lấy thông tin kho/địa chỉ giao hàng
- Tìm "Tên chi nhánh" để lấy thông tin cửa hàng
- Có thể không có "Com.Contract" và "Ad.Ch" (để null)"""
        # Thử extract Order No từ filename
        order_no_from_file = extract_order_no_from_filename(filename, format_type)
        if order_no_from_file:
            format_instructions += f"\n- LƯU Ý: Order No từ filename là: {order_no_from_file} (ưu tiên sử dụng nếu không tìm thấy trong PDF)"
    
    elif format_type == 'EMART_PO':
        format_instructions = """ĐÂY LÀ PDF CỦA EMART (Purchase Order):
- Tìm "PO No." hoặc "PO No" để lấy số đơn hàng (có thể có dấu chấm)
- Tìm "Order By / Date" hoặc "Order Date" để lấy ngày đặt hàng
- Tìm "Vendor:" và lấy mã nhà cung cấp trong ngoặc (ví dụ: (100070))
- Tìm "Delivery to:" hoặc "Delivered To:" để lấy thông tin giao hàng
- Tìm "Department:" để lấy thông tin phòng ban/cửa hàng
- Có thể không có "Com.Contract" và "Ad.Ch" (để null)"""
        # Thử extract Order No từ filename
        order_no_from_file = extract_order_no_from_filename(filename, format_type)
        if order_no_from_file:
            format_instructions += f"\n- LƯU Ý: Order No từ filename là: {order_no_from_file} (ưu tiên sử dụng nếu không tìm thấy trong PDF)"
    
    elif format_type == 'COOP_PO':
        format_instructions = """ĐÂY LÀ PURCHASE ORDER CỦA COOP (JDA System):
- Tìm dòng "P/O Number" để lấy số đơn hàng
- Tìm dòng "Date:" để lấy ngày đặt hàng (format: dd/mm/yy hoặc dd/mm/yyyy)
- Tìm phần "Vendor:" và tên công ty để lấy thông tin nhà cung cấp (mã và tên)
- Tìm phần "Buyer" để lấy người đặt hàng
- Tìm phần "Bill To:" hoặc "P/O Location" để lấy thông tin cửa hàng / for_store
- Tìm phần "Ship To:" để lấy thông tin giao hàng (delivered_to)
- Bảng items có cột "SKU Number", "Description", "Buy Cost", "Net Buy Cost", "Qty Ord/CS", "Qty Ord/Pcs", "Extended Cost"
- Sử dụng "SKU Number" làm article, "Description" làm article_desc
- Sử dụng "Qty Ord/Pcs" làm ou_qty, "Net Buy Cost" làm net_purchase_price, "Extended Cost" làm total_net_purchase_price
- Tổng giá trị nằm ở dòng \"Total\" hoặc \"Sub Total\"; tổng số lượng là tổng của \"Qty Ord/Pcs\"
- Nếu không có "Com.Contract" hoặc "Ad.Ch" thì để null
- Hãy trả về CHỈ JSON, không có text giải thích."""
    
    elif format_type == 'GUARDIAN_PO':
        format_instructions = """ĐÂY LÀ PURCHASE ORDER CỦA GUARDIAN:
- Tìm "Mã Đơn Hàng (PO No.)" hoặc "PO No." để lấy số đơn hàng chính xác
- Ngày đặt hàng lấy từ "Ngày Duyệt (Confirmed Date)" và chuẩn hóa về định dạng dd/mm/yyyy 00:00
- Tìm "NCC (Vendor)" để lấy thông tin nhà cung cấp (bao gồm mã và tên)
- Tìm "CH (Store)" để lấy thông tin cửa hàng / for_store
- Tìm "Phân Phối Đến (Delivery To)" để lấy delivered_to (chỉ tên), địa chỉ đầy đủ đưa vào delivered_to_address
- Tìm "Tạo Bởi (Issued By)" để lấy ordered_by
- Bảng items có các cột \"PRODUCT CODE\", \"DESCRIPTION\", \"ORDER QTY\", \"CURRENT COST\", \"TOTAL COST\", \"VAT AMOUNT\"
- Sử dụng \"PRODUCT CODE\" làm article, \"DESCRIPTION\" làm article_desc
- Sử dụng \"ORDER QTY\" làm ou_qty, \"CURRENT COST\" làm net_purchase_price, \"TOTAL COST\" làm total_net_purchase_price (loại bỏ dấu phân cách)
- Tổng số lượng (summary.total_qty) là tổng ORDER QTY, tổng giá trị (summary.total_net_purchase_price) là tổng TOTAL COST
- Các dòng có giá trị 0 (ví dụ quà tặng) vẫn phải xuất hiện trong danh sách items với tổng giá trị 0
- Hãy trả về CHỈ JSON, không có text giải thích."""
    
    elif format_type == 'KINGFOODMART_PO':
        format_instructions = """ĐÂY LÀ ĐƠN ĐẶT HÀNG CỦA KINGFOODMART (KFM):
        - Tìm "PO Number:" hoặc "PO      Number:" để lấy số đơn hàng (format: PO1002265541)
        - Tìm "Ngày Đặt Hàng:" để lấy ngày đặt hàng (format: dd-mm-yyyy, ví dụ: 06-11-2025) và chuẩn hóa về dd/mm/yyyy HH:MM
        - Tìm "Mã nhà cung cấp:" hoặc "Nhà cung cấp:" để lấy thông tin nhà cung cấp (mã và tên)
        - Tìm "Nơi giao:" hoặc "Địa chỉ giao hàng:" để lấy delivered_to (chỉ tên kho/cửa hàng), địa chỉ đầy đủ đưa vào delivered_to_address
        - Tìm "Bộ phận đặt hàng" để lấy for_store
        - Tìm "Nhân viên đặt hàng:" để lấy ordered_by
        - Tìm "Quá cảnh:" để lấy by_supplier (tên công ty quá cảnh)
        - Bảng items có các cột: "STT", "Barcode", "Tên sản phẩm", "ĐVT", "Số lượng", "Quy cách Thùng/Pack", "Số lượng Thùng/Pack", "Đơn giá chào (-VAT)", "Đơn giá cuối (-VAT)", "Thành tiền (-VAT)", "Thành tiền (+VAT)"
        - Sử dụng "Barcode" làm article, "Tên sản phẩm" làm article_desc
        - Sử dụng "Số lượng" làm ou_qty, "Đơn giá cuối (-VAT)" làm net_purchase_price
        - QUAN TRỌNG: Hệ thống sẽ TỰ ĐỘNG tính "total_net_purchase_price" cho KFM theo CÔNG THỨC DUY NHẤT:
          total_net_purchase_price = Số lượng * Đơn giá cuối (-VAT)
          (Không dùng Quy cách hay Số lượng Thùng/Pack để tính tổng giá trị)
        - Nếu trong PDF có sẵn cột "Thành tiền (-VAT)" vẫn lưu lại để tham chiếu, nhưng hệ thống sẽ ưu tiên công thức trên
        - Tổng số lượng (summary.total_qty) là tổng "Số lượng"; tổng giá trị (summary.total_net_purchase_price) là tổng của các giá trị đã tính theo công thức trên
        - Nếu không có "Com.Contract" hoặc "Ad.Ch" thì để null
        - Hãy trả về CHỈ JSON, không có text giải thích."""
        # Thử extract Order No từ filename
        order_no_from_file = extract_order_no_from_filename(filename, format_type)
        if order_no_from_file:
            format_instructions += f"\n- LƯU Ý: Order No từ filename là: {order_no_from_file} (ưu tiên sử dụng nếu không tìm thấy trong PDF)"
    
    elif format_type == 'ANNAM_PO':
        format_instructions = """ĐÂY LÀ ĐƠN ĐẶT HÀNG CỦA ÂN NAM (CÔNG TY CỔ PHẦN SÀI GÒN HD):
- Tìm "Số đơn hàng:" để lấy số đơn hàng (format: AD030000071016)
- Tìm "Ngày tạo đơn:" để lấy ngày đặt hàng (format: dd/mm/yyyy HH:MM, ví dụ: 05/11/2025 13:00) và chuẩn hóa về dd/mm/yyyy HH:MM
- Tìm "Mã NCC:" để lấy mã nhà cung cấp
- Tìm "Đơn vị giao hàng:" để lấy tên nhà cung cấp
- Tìm "Địa chỉ giao hàng:" để lấy địa chỉ nhà cung cấp
- Tìm "Mã kho:" để lấy for_store
- Tìm "Đơn vị đặt hàng:" để lấy delivered_to (chỉ tên), địa chỉ đầy đủ đưa vào delivered_to_address
- Tìm "Người tạo đơn:" để lấy ordered_by
- Tìm "Ngày giao hàng:" để lấy delivery_date_to_store (format: dd/mm/yyyy HH:MM, chuyển sang dd/mm/yyyy)
- Bảng items có các cột: "STT", "Mã vật tư (Mã nội bộ)", "Mã hàng", "Tên hàng hóa", "Đơn vị tính", "Số lượng", "Đơn giá", "Thành tiền chưa CK", "CK ĐH", "Tiền CK ĐH", "Thành tiền đã CK", "Thuế GTGT", "Tiền thuế", "Thành tiền"
- Sử dụng "Mã hàng" làm article, "Tên hàng hóa" làm article_desc
- Sử dụng "Số lượng" làm ou_qty, "Đơn giá" làm net_purchase_price, "Thành tiền đã CK" làm total_net_purchase_price (loại bỏ dấu phân cách và chuyển thành số)
- Tổng số lượng (summary.total_qty) là tổng "Số lượng" ở dòng "Tổng cộng", tổng giá trị (summary.total_net_purchase_price) là "Thành tiền đã CK" ở dòng "Tổng cộng"
- Nếu không có "Com.Contract" hoặc "Ad.Ch" thì để null
- Hãy trả về CHỈ JSON, không có text giải thích."""
        # Thử extract Order No từ filename
        order_no_from_file = extract_order_no_from_filename(filename, format_type)
        if order_no_from_file:
            format_instructions += f"\n- LƯU Ý: Order No từ filename là: {order_no_from_file} (ưu tiên sử dụng nếu không tìm thấy trong PDF)"
    
    elif format_type == 'MEGAMARKET_PO':
        format_instructions = """ĐÂY LÀ ĐƠN ĐẶT HÀNG CỦA MEGAMARKET (MMVN):
- Tìm "Order No", "Order Number", "Order ID" hoặc tiếng Việt "Số thứ tự đơn đặt hàng" để lấy số đơn hàng (có thể là số dài, ví dụ: 1763005395978)
- Tìm "Order Date" hoặc "Date" hoặc "Ngày đặt hàng" để lấy ngày đặt hàng (chuẩn hóa về dd/mm/yyyy hoặc dd/mm/yyyy HH:MM)
- Tìm "Supplier Code" hoặc "Vendor Code" hoặc "Mã nhà cung cấp" để lấy mã nhà cung cấp
- Tìm "Supplier Name" hoặc "Vendor Name" hoặc "Tên nhà cung cấp" để lấy tên nhà cung cấp
- Tìm "Supplier Address" hoặc "Địa chỉ nhà cung cấp" để lấy địa chỉ nhà cung cấp
- Tìm "Store Code" hoặc "For Store" hoặc "Mã cửa hàng" để lấy for_store
- Tìm "Delivered To" hoặc "Delivery To" hoặc "Ship To" hoặc "Giao đến" để lấy delivered_to (chỉ tên), địa chỉ đầy đủ đưa vào delivered_to_address
- Tìm "Ordered By" hoặc "Người đặt hàng" để lấy ordered_by
- Tìm "Delivery Date" hoặc "Ngày giao hàng" để lấy delivery_date_to_store (chuẩn hóa về dd/mm/yyyy)
- Bảng items có thể có các cột: "Article", "Article Desc", "SKU", "Quantity", "Unit", "Unit Price", "Total Price", "Net Purchase Price", "Total Net Purchase Price"
- Sử dụng "Article" hoặc "SKU" làm article, "Article Desc" làm article_desc
- Sử dụng "Quantity" hoặc "Số lượng" làm ou_qty, "Unit Price" hoặc "Net Purchase Price" làm net_purchase_price, "Total Price" hoặc "Total Net Purchase Price" làm total_net_purchase_price (loại bỏ dấu phân cách và chuyển thành số)
- Tổng số lượng (summary.total_qty) là tổng số lượng ở dòng tổng, tổng giá trị (summary.total_net_purchase_price) là tổng giá trị ở dòng tổng
- Nếu không có "Com.Contract" hoặc "Ad.Ch" thì để null
- Hãy trả về CHỈ JSON, không có text giải thích."""
        # Thử extract Order No từ filename
        order_no_from_file = extract_order_no_from_filename(filename, format_type)
        if order_no_from_file:
            format_instructions += f"\n- LƯU Ý: Order No từ filename là: {order_no_from_file} (ưu tiên sử dụng nếu không tìm thấy trong PDF)"
    
    elif format_type == 'LOTTE_PO':
        format_instructions = """ĐÂY LÀ ĐƠN ĐẶT HÀNG CỦA LOTTE MART:
        - Tìm “Ord sheet” ở đầu trang hoặc “Ord slip no” để lấy số đơn hàng (có thể là dạng 2511100101200135 hoặc 251110-01012-00135)
        - Ngày đặt hàng lấy từ “Ord dt : dd/mm/yyyy” và chuẩn hóa về dd/mm/yyyy 00:00
        - Cột bên trái (SPLY) chứa thông tin nhà cung cấp: “Ven cd” là mã nhà cung cấp → supplier_code; “Comp nm” là tên nhà cung cấp → by_supplier
        - Cột bên phải (RECE) chứa thông tin cửa hàng nhận: “Comp nm” là tên cửa hàng (ví dụ: CONG TY CP TRUNG TAM THUONG MAI LOTTE VIET) → delivered_to, chỉ lấy tên cửa hàng; dòng tiếp theo (ví dụ: Go Vap) → delivered_to_address
        - Trường “Who :” chứa tên người liên hệ → ordered_by
        - “Route” hoặc thông tin tương tự có thể bỏ qua nếu không cần
        - Bảng items có các cột: “Prod cd”, “BarCode”, “Prod nm”, “Uom”, “Ord qty”, “Sply prc”, “Sply amt”.
          + Dùng “Prod cd” làm article
          + Dùng “Prod nm” làm article_desc
          + Dùng “Seq” (nếu có) làm lv, “Ord unit” làm sku_ou (nếu trích xuất được)
          + Dùng “Uom” làm unit
          + Dùng “Ord qty” làm ou_qty (giữ dạng số)
          + Dùng “Sply prc” làm net_purchase_price (loại bỏ dấu phân cách)
          + Dùng “Sply amt” làm total_net_purchase_price (loại bỏ dấu phân cách)
        - Phần cuối trang có bảng tổng: “Sply amt” (ví dụ 2,200,000) là tổng giá trị trước thuế → summary.total_net_purchase_price; dòng “120 120” là tổng số lượng → summary.total_qty (lấy giá trị đầu tiên)
        - Ngày giao hàng (summary.delivery_date_to_store) lấy từ cụm “Khẩn cấp …” hoặc giá trị sau “Sply dt” (ví dụ: Khẩn cấp12/11/2025 00:00 → 12/11/2025 00:00)
        - Nếu không có “Com.Contract” hoặc “Ad.Ch” thì để null
        - Hãy trả về CHỈ JSON, không có text giải thích."""
        order_no_from_file = extract_order_no_from_filename(filename, format_type)
        if order_no_from_file:
            format_instructions += f"\n- LƯU Ý: Order No từ filename là: {order_no_from_file} (ưu tiên sử dụng nếu không tìm thấy trong PDF)"

    else:
        format_instructions = "Đọc và trích xuất tất cả thông tin từ PDF"

    # JSON structure (chung cho tất cả)
    json_structure = """Cấu trúc JSON:

{{
    "order_info": {{
        "order_no": "số đơn hàng",
        "order_date": "ngày đặt hàng (format: dd/mm/yy HH:MM hoặc dd/mm/yyyy HH:MM)",
        "supplier_code": "mã nhà cung cấp",
        "com_contract": "hợp đồng thương mại (có thể null nếu không có)",
        "ad_ch": "ad.ch (có thể null nếu không có)"
    }},
    "parties": {{
        "ordered_by": "người đặt hàng",
        "delivered_to": "GIÁ TRỊ CHÍNH XÁC từ trường 'Delivered To' hoặc 'Delivery To' trong PDF - chỉ lấy tên/tên cửa hàng, không bao gồm địa chỉ",
        "delivered_to_address": "địa chỉ giao hàng đầy đủ (số nhà, đường, phường/xã, quận/huyện, tỉnh/thành phố)",
        "for_store": "cửa hàng",
        "by_supplier": "nhà cung cấp"
    }},
    "items": [
        {{
            "article": "mã hàng",
            "article_desc": "mô tả hàng",
            "ou_type": "loại đơn vị",
            "lv": số,
            "sku_ou": "SKU/OU",
            "ou_qty": số,
            "free_qty": số,
            "net_purchase_price": số_thuần_đơn_giá,
            "unit": "đơn vị",
            "total_net_purchase_price": số_thuần_tổng_giá,
            "so": "SO"
        }}
    ],
    "summary": {{
        "delivery_date_to_store": "ngày giao hàng (format: dd/mm/yy hoặc dd/mm/yyyy)",
        "total_qty": số,
        "total_net_purchase_price": số
    }}
}}"""

    # Combine tất cả
    prompt = f"""{format_instructions}

{currency_instructions}

{delivered_to_instructions}

{json_structure}

Nội dung PDF:
{pdf_text}

Hãy trả về CHỈ JSON, không có text nào khác."""
    
    return prompt

def extract_data_with_gpt(pdf_text: str, filename: str = "", format_type: str = None, store_code: str = None) -> dict:
    """
    Trích xuất dữ liệu từ PDF bằng GPT và trả về dạng JSON
    
    Args:
        pdf_text: Nội dung PDF
        filename: Tên file (để extract Order No nếu cần)
        format_type: Format PDF ('GO_PURCHASE_NOTE', 'BHX_PO', 'EMART_PO')
        store_code: Store code ('GO', 'BHX', 'EMART')
    
    Returns:
        dict: Dữ liệu đã trích xuất
    """
    # Auto-detect format nếu chưa có
    if not format_type or not store_code:
        detected_format, detected_store = detect_pdf_format(pdf_text, filename)
        format_type = format_type or detected_format
        store_code = store_code or detected_store
    
    # Tạo prompt động theo format
    prompt = get_prompt_template(format_type, pdf_text, filename)
    
    # System message động theo format
    system_messages = {
        'GO_PURCHASE_NOTE': 'Bạn là một trợ lý AI chuyên trích xuất dữ liệu từ tài liệu PDF Purchase Note của GO!. QUAN TRỌNG: 1) Phân biệt rõ "Net Purchase Price" (đơn giá) và "Total Net Purchase Price" (tổng giá). 2) Tất cả số tiền phải là số thuần (không có dấu chấm, phẩy). 3) Trường "Delivered To" phải lấy CHÍNH XÁC giá trị từ label "Delivered To" trong PDF, chỉ lấy tên/tên cửa hàng, không bao gồm địa chỉ chi tiết. Hãy trả về CHỈ JSON, không có text giải thích.',
        'BHX_PO': 'Bạn là một trợ lý AI chuyên trích xuất dữ liệu từ tài liệu PDF Purchase Order của BHX. QUAN TRỌNG: 1) Phân biệt rõ "Net Purchase Price" (đơn giá) và "Total Net Purchase Price" (tổng giá). 2) Tất cả số tiền phải là số thuần (không có dấu chấm, phẩy). 3) Order No có thể nằm trong filename (pattern: sốPOsố). 4) Tìm "NCC" hoặc "Tên NCC" để lấy thông tin nhà cung cấp. 5) Trường "Delivered To" hoặc "Delivery To" phải lấy CHÍNH XÁC giá trị, chỉ lấy tên/tên cửa hàng. Hãy trả về CHỈ JSON, không có text giải thích.',
        'EMART_PO': 'Bạn là một trợ lý AI chuyên trích xuất dữ liệu từ tài liệu PDF Purchase Order của Emart. QUAN TRỌNG: 1) Phân biệt rõ "Net Purchase Price" (đơn giá) và "Total Net Purchase Price" (tổng giá). 2) Tất cả số tiền phải là số thuần (không có dấu chấm, phẩy). 3) Tìm "PO No." hoặc "PO No" để lấy số đơn hàng (có thể có dấu chấm). 4) Trường "Delivery to" hoặc "Delivered To" phải lấy CHÍNH XÁC giá trị, chỉ lấy tên/tên cửa hàng. Hãy trả về CHỈ JSON, không có text giải thích.',
        'COOP_PO': 'Bạn là một trợ lý AI chuyên trích xuất dữ liệu từ tài liệu Purchase Order của Coop (JDA). QUAN TRỌNG: 1) Lấy chính xác "P/O Number" làm order_no. 2) Tất cả số tiền phải là số thuần (giữ phần thập phân nếu có). 3) Trường "Ship To" dùng cho delivered_to (chỉ tên địa điểm giao). 4) Trường "Bill To" hoặc "P/O Location" dùng cho for_store. 5) Bảng items: dùng "SKU Number", "Description", "Qty Ord/Pcs", "Net Buy Cost", "Extended Cost". 6) Tổng giá trị lấy từ dòng "Total" hoặc "Sub Total". Hãy trả về CHỈ JSON, không có text giải thích.',
        'GUARDIAN_PO': 'Bạn là một trợ lý AI chuyên trích xuất dữ liệu từ tài liệu Purchase Order của Guardian. QUAN TRỌNG: 1) Lấy chính xác "Mã Đơn Hàng (PO No.)" làm order_no. 2) Ngày đặt hàng lấy từ "Ngày Duyệt (Confirmed Date)" và chuẩn hóa dd/mm/yyyy 00:00. 3) Trường "Phân Phối Đến (Delivery To)" chỉ lấy tên cửa hàng cho delivered_to, địa chỉ đầy đủ đưa vào delivered_to_address. 4) Bảng items dùng "PRODUCT CODE", "DESCRIPTION", "ORDER QTY", "CURRENT COST", "TOTAL COST" để tính số liệu. 5) Tổng số lượng = tổng ORDER QTY, tổng giá trị = tổng TOTAL COST. 6) Các dòng khuyến mãi giá trị 0 vẫn phải xuất hiện. Hãy trả về CHỈ JSON, không có text giải thích.',
        'KINGFOODMART_PO': 'Bạn là một trợ lý AI chuyên trích xuất dữ liệu từ tài liệu PDF của Kingfoodmart. QUAN TRỌNG: 1) Tìm "PO Number:" hoặc "PO      Number:" để lấy số đơn hàng (format: PO1002265541). 2) Tìm "Ngày Đặt Hàng:" để lấy ngày đặt hàng (format: dd-mm-yyyy, ví dụ: 06-11-2025) và chuẩn hóa về dd/mm/yyyy HH:MM. 3) Tìm "Mã nhà cung cấp:" hoặc "Nhà cung cấp:" để lấy thông tin nhà cung cấp (mã và tên). 4) Tìm "Nơi giao:" hoặc "Địa chỉ giao hàng:" để lấy delivered_to (chỉ tên kho/cửa hàng), địa chỉ đầy đủ đưa vào delivered_to_address. 5) Tìm "Bộ phận đặt hàng" để lấy for_store. 6) Tìm "Nhân viên đặt hàng:" để lấy ordered_by. 7) Tìm "Quá cảnh:" để lấy by_supplier (tên công ty quá cảnh). 8) Bảng items có các cột: "STT", "Barcode", "Tên sản phẩm", "ĐVT", "Số lượng", "Quy cách Thùng/Pack", "Số lượng Thùng/Pack", "Đơn giá chào (-VAT)", "Đơn giá cuối (-VAT)", "Thành tiền (-VAT)", "Thành tiền (+VAT)". 9) Sử dụng "Barcode" làm article, "Tên sản phẩm" làm article_desc. 10) Sử dụng "Số lượng" làm ou_qty, "Đơn giá cuối (-VAT)" làm net_purchase_price. 11) QUAN TRỌNG: Hệ thống sẽ TỰ ĐỘNG tính "total_net_purchase_price" cho KFM theo CÔNG THỨC DUY NHẤT: total_net_purchase_price = Số lượng * Đơn giá cuối (-VAT). 12) Nếu trong PDF có sẵn cột "Thành tiền (-VAT)" vẫn lưu lại để tham chiếu, nhưng hệ thống sẽ ưu tiên công thức trên. 13) Tổng số lượng (summary.total_qty) là tổng "Số lượng"; tổng giá trị (summary.total_net_purchase_price) là tổng của các giá trị đã tính theo công thức trên. 14) Nếu không có "Com.Contract" hoặc "Ad.Ch" thì để null. 15) Hãy trả về CHỈ JSON, không có text giải thích.',
        'ANNAM_PO': 'Bạn là một trợ lý AI chuyên trích xuất dữ liệu từ đơn đặt hàng Ân Nam (Công ty Cổ phần Sài Gòn HD). QUAN TRỌNG: 1) Tìm "Số đơn hàng:" để lấy số đơn hàng (format: AD030000071016). 2) Tìm "Ngày tạo đơn:" để lấy ngày đặt hàng (format: dd/mm/yyyy HH:MM, ví dụ: 05/11/2025 13:00) và chuẩn hóa về dd/mm/yyyy HH:MM. 3) Tìm "Mã NCC:" để lấy mã nhà cung cấp. 4) Tìm "Đơn vị giao hàng:" để lấy tên nhà cung cấp. 5) Tìm "Địa chỉ giao hàng:" để lấy địa chỉ nhà cung cấp. 6) Tìm "Mã kho:" để lấy for_store. 7) Tìm "Đơn vị đặt hàng:" để lấy delivered_to (chỉ tên), địa chỉ đầy đủ đưa vào delivered_to_address. 8) Tìm "Người tạo đơn:" để lấy ordered_by. 9) Tìm "Ngày giao hàng:" để lấy delivery_date_to_store (format: dd/mm/yyyy HH:MM, chuyển sang dd/mm/yyyy). 10) Bảng items có các cột: "STT", "Mã vật tư (Mã nội bộ)", "Mã hàng", "Tên hàng hóa", "Đơn vị tính", "Số lượng", "Đơn giá", "Thành tiền chưa CK", "CK ĐH", "Tiền CK ĐH", "Thành tiền đã CK", "Thuế GTGT", "Tiền thuế", "Thành tiền". 11) Sử dụng "Mã hàng" làm article, "Tên hàng hóa" làm article_desc. 12) Sử dụng "Số lượng" làm ou_qty, "Đơn giá" làm net_purchase_price, "Thành tiền đã CK" làm total_net_purchase_price (loại bỏ dấu phân cách và chuyển thành số). 13) Tổng số lượng (summary.total_qty) là tổng "Số lượng" ở dòng "Tổng cộng", tổng giá trị (summary.total_net_purchase_price) là "Thành tiền đã CK" ở dòng "Tổng cộng". 14) Nếu không có "Com.Contract" hoặc "Ad.Ch" thì để null. 15) Hãy trả về CHỈ JSON, không có text giải thích.',
        'MEGAMARKET_PO': 'Bạn là một trợ lý AI chuyên trích xuất dữ liệu từ tài liệu PDF của MegaMarket. QUAN TRỌNG: 1) Lấy chính xác Order No từ “Order No/Order Number/Số thứ tự đơn đặt hàng”. 2) Lấy nhà cung cấp từ phần “Supplier Code/Name”, cửa hàng nhận từ “Delivered To/Delivery To/Ship To”. 3) Bảng items dùng “Quantity”, “Unit Price”, “Total Price”. 4) Tổng số lượng lấy từ dòng tổng hoặc tổng của từng item, tổng giá trị lấy từ dòng tổng giá trị. 5) Tất cả số tiền phải ở dạng số thuần. Hãy trả về CHỈ JSON, không có text giải thích.',
        'LOTTE_PO': 'Bạn là một trợ lý AI chuyên trích xuất dữ liệu từ đơn đặt hàng LOTTE MART. QUAN TRỌNG: 1) Order No lấy từ “Ord sheet” hoặc “Ord slip no”. 2) Ngày đặt hàng lấy từ “Ord dt : dd/mm/yyyy”. 3) Nhà cung cấp ở cột SPLY (Ven cd, Comp nm). 4) Cửa hàng nhận ở cột RECE (Comp nm, địa chỉ). 5) “Who :” là người đặt hàng. 6) Bảng items dùng Prod cd, Prod nm, Uom, Ord qty, Sply prc, Sply amt. 7) Tổng số lượng và tổng giá trị ở phần “Tot / Sply amt”. 8) Tất cả số tiền phải là số thuần. Hãy trả về CHỈ JSON, không có text giải thích.'
    }
    
    system_message = system_messages.get(format_type, system_messages['GO_PURCHASE_NOTE'])

    messages = [
        {'role': 'system', 'content': system_message},
        {'role': 'user', 'content': prompt}
    ]
    
    try:
        completion = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=messages,
            response_format={"type": "json_object"}
        )
        
        import json
        response_text = completion.choices[0].message.content
        data = json.loads(response_text)
        
        # Xử lý và làm sạch số tiền
        # Xử lý items
        if 'items' in data:
            for item in data['items']:
                item['net_purchase_price'] = clean_currency_value(item.get('net_purchase_price'))
                item['total_net_purchase_price'] = clean_currency_value(item.get('total_net_purchase_price'))
        
        # Xử lý summary
        if 'summary' in data:
            data['summary']['total_net_purchase_price'] = clean_currency_value(
                data['summary'].get('total_net_purchase_price')
            )
        
        # Thử extract Order No từ filename nếu không có trong data (cho BHX, Emart)
        if not data.get('order_info', {}).get('order_no'):
            order_no_from_file = extract_order_no_from_filename(filename, format_type)
            if order_no_from_file:
                if 'order_info' not in data:
                    data['order_info'] = {}
                data['order_info']['order_no'] = order_no_from_file
                print(f"✓ Đã lấy Order No từ filename: {order_no_from_file}")

        # Nếu vẫn chưa có order_no, thử lấy từ nội dung (cho Coop)
        if not data.get('order_info', {}).get('order_no'):
            order_no_from_text = extract_order_no_from_text(pdf_text, format_type)
            if order_no_from_text:
                if 'order_info' not in data:
                    data['order_info'] = {}
                data['order_info']['order_no'] = order_no_from_text
                print(f"✓ Đã lấy Order No từ nội dung: {order_no_from_text}")

        # Chuẩn hóa ngày đặt hàng cho Coop
        if format_type == 'COOP_PO':
            coop_date_raw = data.get('order_info', {}).get('order_date')
            coop_date_from_text = extract_coop_order_date(pdf_text)
            selected_date = coop_date_raw or coop_date_from_text
            normalized_date = normalize_date_string(selected_date) if selected_date else None
            if normalized_date:
                if 'order_info' not in data:
                    data['order_info'] = {}
                data['order_info']['order_date'] = normalized_date
                print(f"✓ Đã chuẩn hóa Coop Order Date: {normalized_date}")
        elif format_type == 'GUARDIAN_PO':
            guardian_date_raw = data.get('order_info', {}).get('order_date')
            guardian_date_from_text = extract_guardian_order_date(pdf_text)
            selected_date = guardian_date_raw or guardian_date_from_text
            normalized_date = normalize_date_string(selected_date) if selected_date else None
            if normalized_date:
                if 'order_info' not in data:
                    data['order_info'] = {}
                data['order_info']['order_date'] = normalized_date
                print(f"✓ Đã chuẩn hóa Guardian Order Date: {normalized_date}")
        elif format_type == 'KINGFOODMART_PO':
            # Xử lý ngày cho Kingfoodmart (format: dd-mm-yyyy -> dd/mm/yyyy HH:MM)
            kingfoodmart_date_raw = data.get('order_info', {}).get('order_date')
            kingfoodmart_date_from_text = extract_kingfoodmart_order_date(pdf_text)
            selected_date = kingfoodmart_date_raw or kingfoodmart_date_from_text
            
            # Nếu date từ text có format dd-mm-yyyy, chuyển sang dd/mm/yyyy
            if kingfoodmart_date_from_text:
                normalized_date = kingfoodmart_date_from_text
            elif selected_date:
                # Thử normalize nếu có format khác
                normalized_date = normalize_date_string(selected_date)
            else:
                normalized_date = None
            
            if normalized_date:
                if 'order_info' not in data:
                    data['order_info'] = {}
                data['order_info']['order_date'] = normalized_date
                print(f"✓ Đã chuẩn hóa Kingfoodmart Order Date: {normalized_date}")
        elif format_type == 'ANNAM_PO':
            # Xử lý ngày cho Ân Nam (format: dd/mm/yyyy HH:MM)
            annam_date_raw = data.get('order_info', {}).get('order_date')
            annam_date_from_text = extract_annam_order_date(pdf_text)
            selected_date = annam_date_raw or annam_date_from_text
            
            # Nếu date từ text có format dd/mm/yyyy HH:MM, giữ nguyên
            if annam_date_from_text:
                normalized_date = annam_date_from_text
            elif selected_date:
                # Thử normalize nếu có format khác
                normalized_date = normalize_date_string(selected_date)
            else:
                normalized_date = None
            
            if normalized_date:
                if 'order_info' not in data:
                    data['order_info'] = {}
                data['order_info']['order_date'] = normalized_date
                print(f"✓ Đã chuẩn hóa Ân Nam Order Date: {normalized_date}")
        elif format_type == 'LOTTE_PO':
            lotte_order_date = extract_lotte_order_date(pdf_text)
            if lotte_order_date:
                if 'order_info' not in data:
                    data['order_info'] = {}
                data['order_info']['order_date'] = lotte_order_date
                print(f"✓ Đã chuẩn hóa Lotte Order Date: {lotte_order_date}")

            lotte_delivery = extract_lotte_delivery_date(pdf_text)
            if lotte_delivery:
                if 'summary' not in data:
                    data['summary'] = {}
                data['summary']['delivery_date_to_store'] = lotte_delivery.split()[0]
                print(f"✓ Đã chuẩn hóa Lotte Delivery Date: {lotte_delivery}")
        
        # Tính lại tổng giá trị và tổng số lượng từ items (tối ưu hóa)
        if 'items' in data and isinstance(data['items'], list) and len(data['items']) > 0:
            calculated_total_price = 0.0
            calculated_total_qty = 0
            
            # Đặc biệt cho Kingfoodmart: tính lại total_net_purchase_price theo công thức
            if format_type == 'KINGFOODMART_PO':
                print("\n📊 Tính toán tổng giá trị cho Kingfoodmart:")
            
            for idx, item in enumerate(data['items'], 1):
                if format_type == 'KINGFOODMART_PO':
                    # Tính lại total_net_purchase_price theo công thức đặc biệt
                    item_total = calculate_kingfoodmart_item_total(item)
                    if item_total is not None:
                        item['total_net_purchase_price'] = item_total
                        calculated_total_price += item_total
                        print(f"  Item {idx}: {item_total:,.0f} VNĐ")
                    else:
                        # Fallback: dùng giá trị từ GPT nếu không tính được
                        item_total = clean_currency_value(item.get('total_net_purchase_price'))
                        if item_total is not None:
                            calculated_total_price += item_total
                            print(f"  Item {idx}: {item_total:,.0f} VNĐ (từ PDF)")
                else:
                    # Các cửa hàng khác: dùng giá trị từ GPT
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
            
            # Cập nhật vào summary
            if 'summary' not in data:
                data['summary'] = {}
            
            # Chỉ cập nhật nếu tính được giá trị hợp lệ
            if calculated_total_price > 0:
                data['summary']['total_net_purchase_price'] = calculated_total_price
                if format_type == 'KINGFOODMART_PO':
                    print(f"  ✓ Tổng giá trị đã tính: {calculated_total_price:,.0f} VNĐ")
                else:
                    print(f"✓ Đã tính lại tổng giá trị từ items: {calculated_total_price:,.0f}")
            
            if calculated_total_qty > 0:
                data['summary']['total_qty'] = int(calculated_total_qty) if calculated_total_qty == int(calculated_total_qty) else calculated_total_qty
                if format_type == 'KINGFOODMART_PO':
                    print(f"  ✓ Tổng số lượng: {calculated_total_qty}")
                else:
                    print(f"✓ Đã tính lại tổng số lượng từ items: {calculated_total_qty}")
        
        # Thêm metadata
        data['_metadata'] = {
            'format_type': format_type,
            'store_code': store_code,
            'filename': filename
        }
        
        return data
    except Exception as e:
        print(f"Lỗi khi trích xuất dữ liệu: {e}")
        return None


def save_to_database(data: dict, store_id: int = None):
    """
    Lưu dữ liệu vào MySQL database
    
    Args:
        data: Dữ liệu đã trích xuất
        store_id: Store ID (nếu None, sẽ lấy từ metadata hoặc default = 1)
    """
    connection = None
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        if not connection:
            print("✗ Không thể kết nối database")
            return False
        cursor = connection.cursor()
        
        # Lấy store_id
        if store_id is None:
            metadata = data.get('_metadata', {})
            store_code = metadata.get('store_code', 'GO')
            store_id = get_store_id_from_code(store_code, connection)
            if store_id is None:
                # fallback: lấy store_id của GO!
                fallback_code = 'GO'
                cursor.execute("SELECT id FROM stores WHERE store_code = %s", (fallback_code,))
                result = cursor.fetchone()
                store_id = result[0] if result else 1
        
        order_info = data.get('order_info', {})
        order_no = order_info.get('order_no')
        format_type = data.get('_metadata', {}).get('format_type', 'GO_PURCHASE_NOTE')
        
        # Kiểm tra order_no có tồn tại không
        if not order_no:
            print(f"✗ Lỗi: Không có order_no trong dữ liệu!")
            print(f"  order_info: {order_info}")
            cursor.close()
            connection.close()
            return False
        
        # Kiểm tra Order No đã tồn tại chưa (theo store_id)
        cursor.execute("SELECT order_no FROM order_info WHERE store_id = %s AND order_no = %s", (store_id, order_no))
        existing_order = cursor.fetchone()
        if existing_order:
            print(f"✗ Lỗi: Order No '{order_no}' đã tồn tại trong database cho store_id={store_id}!")
            cursor.close()
            connection.close()
            return False
        
        parties = data.get('parties', {})
        items = data.get('items', [])
        summary = data.get('summary', {})
        
        # Kiểm tra items có tồn tại không
        if not items or len(items) == 0:
            print(f"⚠ Cảnh báo: Không có items trong dữ liệu!")
            print(f"  data keys: {list(data.keys())}")
            # Vẫn tiếp tục lưu nhưng không có items
        
        # Chuyển đổi order_date
        order_date = None
        if order_info.get('order_date'):
            try:
                order_date = datetime.strptime(order_info['order_date'], '%d/%m/%y %H:%M')
            except:
                try:
                    order_date = datetime.strptime(order_info['order_date'], '%d/%m/%Y %H:%M')
                except:
                    order_date = datetime.now()
        
        # 1. Lưu order_info (với store_id)
        # Đảm bảo supplier_code không null (set default nếu không có)
        supplier_code = order_info.get('supplier_code') or 'UNKNOWN'
        if not supplier_code or supplier_code.strip() == '':
            supplier_code = 'UNKNOWN'
        
        cursor.execute("""
            INSERT INTO order_info (store_id, pdf_format, order_no, order_date, supplier_code, com_contract, ad_ch)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                order_date = VALUES(order_date),
                supplier_code = VALUES(supplier_code),
                com_contract = VALUES(com_contract),
                ad_ch = VALUES(ad_ch)
        """, (store_id, format_type, order_info.get('order_no'), order_date, supplier_code,
              order_info.get('com_contract'), order_info.get('ad_ch')))
        
        # 2. Lưu order_parties (với store_id)
        cursor.execute("""
            INSERT INTO order_parties (store_id, order_no, ordered_by, delivered_to, delivered_to_address, for_store, by_supplier)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                ordered_by = VALUES(ordered_by),
                delivered_to = VALUES(delivered_to),
                delivered_to_address = VALUES(delivered_to_address),
                for_store = VALUES(for_store),
                by_supplier = VALUES(by_supplier)
        """, (store_id, order_info.get('order_no'), parties.get('ordered_by'), parties.get('delivered_to'),
              parties.get('delivered_to_address'), parties.get('for_store'), parties.get('by_supplier')))
        
        # 3. Xóa items cũ và thêm mới (với store_id) - đồng thời tính lại tổng
        cursor.execute("DELETE FROM order_items WHERE store_id = %s AND order_no = %s", (store_id, order_info.get('order_no')))
        
        # Tính lại tổng giá trị và tổng số lượng từ items (đảm bảo chính xác)
        calculated_total_price = 0.0
        calculated_total_qty = 0
        
        # Đặc biệt cho Kingfoodmart: tính lại total_net_purchase_price trước khi lưu
        if format_type == 'KINGFOODMART_PO':
            print("\n📊 Tính toán lại tổng giá trị cho Kingfoodmart trước khi lưu DB:")
        
        for idx, item in enumerate(items, 1):
            # Đảm bảo số tiền được làm sạch trước khi lưu
            net_price = clean_currency_value(item.get('net_purchase_price'))
            
            # Đặc biệt cho Kingfoodmart: tính lại total_net_purchase_price
            if format_type == 'KINGFOODMART_PO':
                item_total = calculate_kingfoodmart_item_total(item)
                if item_total is not None:
                    item['total_net_purchase_price'] = item_total
                    total_price = item_total
                    print(f"  Item {idx}: {total_price:,.0f} VNĐ")
                else:
                    total_price = clean_currency_value(item.get('total_net_purchase_price'))
            else:
                total_price = clean_currency_value(item.get('total_net_purchase_price'))
            
            # Cộng vào tổng giá trị
            if total_price is not None:
                calculated_total_price += total_price
            
            # Cộng vào tổng số lượng
            item_qty = item.get('ou_qty')
            if item_qty is not None:
                try:
                    calculated_total_qty += float(item_qty)
                except (ValueError, TypeError):
                    pass
            
            cursor.execute("""
                INSERT INTO order_items (store_id, order_no, article, article_desc, ou_type, lv, sku_ou,
                                        ou_qty, free_qty, net_purchase_price, unit, 
                                        total_net_purchase_price, so)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (store_id, order_info.get('order_no'), item.get('article'), item.get('article_desc'),
                  item.get('ou_type'), item.get('lv'), item.get('sku_ou'),
                  item.get('ou_qty'), item.get('free_qty', 0), net_price,
                  item.get('unit'), total_price, item.get('so')))
        
        # 4. Lưu order_summary (với store_id) - sử dụng giá trị đã tính lại
        delivery_date = None
        if summary.get('delivery_date_to_store'):
            try:
                delivery_date = datetime.strptime(summary['delivery_date_to_store'], '%d/%m/%y').date()
            except:
                try:
                    delivery_date = datetime.strptime(summary['delivery_date_to_store'], '%d/%m/%Y').date()
                except:
                    pass
        
        # Ưu tiên sử dụng giá trị đã tính lại từ items, nếu không có thì dùng từ summary
        final_total_price = calculated_total_price if calculated_total_price > 0 else clean_currency_value(summary.get('total_net_purchase_price'))
        final_total_qty = int(calculated_total_qty) if calculated_total_qty > 0 else summary.get('total_qty')
        
        if final_total_price is None:
            final_total_price = 0.0
        
        print(f"✓ Tổng giá trị đã tính: {final_total_price:,.0f} (từ {len(items)} items)")
        print(f"✓ Tổng số lượng đã tính: {final_total_qty}")
        
        cursor.execute("""
            INSERT INTO order_summary (store_id, order_no, delivery_date_to_store, total_qty, total_net_purchase_price)
            VALUES (%s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                delivery_date_to_store = VALUES(delivery_date_to_store),
                total_qty = VALUES(total_qty),
                total_net_purchase_price = VALUES(total_net_purchase_price)
        """, (store_id, order_info.get('order_no'), delivery_date, final_total_qty, final_total_price))
        
        connection.commit()
        print(f"✓ Đã lưu đơn hàng {order_info.get('order_no')} vào database thành công!")
        return True
        
    except Error as e:
        if connection:
            connection.rollback()
        import traceback
        error_trace = traceback.format_exc()
        print(f"✗ Lỗi khi lưu vào database: {e}")
        print(f"  Chi tiết lỗi: {error_trace}")
        return False
    except Exception as e:
        if connection:
            connection.rollback()
        import traceback
        error_trace = traceback.format_exc()
        print(f"✗ Lỗi không mong đợi khi lưu vào database: {e}")
        print(f"  Chi tiết lỗi: {error_trace}")
        return False
    finally:
        if connection and connection.is_connected():
            cursor.close()
            connection.close()


def main():
    """Hàm main"""
    if len(sys.argv) < 2:
        print("Sử dụng: python pdf_to_db.py <đường_dẫn_file_pdf>")
        return
    
    pdf_path = sys.argv[1]
    
    if not os.path.exists(pdf_path):
        print(f"✗ Không tìm thấy file: {pdf_path}")
        return
    
    filename = os.path.basename(pdf_path)
    print(f"Đang đọc PDF: {pdf_path}")
    pdf_text = read_pdf(pdf_path)
    
    if not pdf_text:
        print("✗ Không thể đọc PDF")
        return
    
    # Detect format
    format_type, store_code = detect_pdf_format(pdf_text, filename)
    print(f"✓ Đã nhận diện: {format_type} ({store_code})")
    
    print("Đang trích xuất dữ liệu với GPT...")
    data = extract_data_with_gpt(pdf_text, filename, format_type, store_code)
    
    if not data:
        print("✗ Không thể trích xuất dữ liệu")
        return
    
    # Lấy store_id
    connection = mysql.connector.connect(**DB_CONFIG)
    store_id = get_store_id_from_code(store_code, connection) or 1
    if connection:
        connection.close()
    
    print("Đang lưu vào database...")
    if save_to_database(data, store_id):
        print("✓ Hoàn thành!")
    else:
        print("✗ Có lỗi xảy ra")


if __name__ == '__main__':
    main()

