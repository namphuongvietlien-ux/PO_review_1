# Phân tích Format PDF cho Multi-Store

## 📄 Format 1: GO! Purchase Note (Hiện tại)

### Đặc điểm:
- Header: "Purchase Note" hoặc "Purchase Order (PO Type: Standard PO)"
- Logo: GO! logo
- Có các trường: Com.Contract, Ad.Ch

### Trường dữ liệu:
- **Order No**: "Order No: 2537050855767"
- **Order Date**: "Order By / Date: 06.01.2021 / Ha Thanh Phu"
- **Vendor**: "Vendor: CONG TY TNHH VIET LIEN (100070)"
- **Delivered To**: "Delivered To: 366 PHAN VAN TRI, PHUONG 5, ..."
- **For Store**: "For Store: GO! DONG NAI"
- **Delivery Date**: "Delivery Date: 09.01.2021"
- **VAT**: "VAT: 10%"
- **Department**: "Department: HOME IMPROVEMENT (4060000000)"

### Cấu trúc Items:
- Article Code
- Unit Barcode
- Unit Barcode Description
- PO Unit
- PO Qty.
- PO Qty. in Box
- Pur. Price (-VAT)
- Amount (-VAT)
- Free PO

---

## 📄 Format 2: BHX Purchase Order

### File mẫu:
`BHX_BDI_QNH - Kho DC Quy Nhon-14365PO2510284154_18102025095701.pdf`

### Đặc điểm nhận diện:
- Tên file có pattern: `BHX_*` hoặc `*BHX*`
- Có thể có: "BDI", "QNH", "Kho DC"
- PO No trong filename: `*PO*`

### Trường dữ liệu (dự đoán):
- **PO No**: Từ filename hoặc "PO No: 14365PO2510284154"
- **Date**: Format có thể khác
- **Supplier**: Tên nhà cung cấp
- **Store**: "BHX_BDI_QNH" hoặc "Kho DC Quy Nhon"
- **Delivery**: Địa chỉ giao hàng

### Cần phân tích:
- Cấu trúc header
- Tên các cột trong bảng items
- Format ngày tháng
- Format số tiền

---

## 📄 Format 3: Emart Purchase Order

### File mẫu:
`Purchase Order (4500498069).PDF`

### Đặc điểm nhận diện:
- Tên file: "Purchase Order (*).PDF"
- Header: "Emart-Vietnam" hoặc "Purchase Order"
- Có thể có: "SAP NetWeaver" trong metadata

### Trường dữ liệu (từ file mẫu):
- **PO No**: "PO No.: 4500498069" (từ filename hoặc header)
- **Order By / Date**: "06.01.2021 / Ha Thanh Phu"
- **Vendor**: "Vendor: CONG TY TNHH VIET LIEN (100070)"
- **Delivery to**: "Delivery to: 366 PHAN VAN TRI, PHUONG 5, ..."
- **Delivery Date**: "Delivery Date: 09.01.2021"
- **VAT**: "VAT: 10%"
- **Department**: "Department: HOME IMPROVEMENT (4060000000)"

### Cấu trúc Items:
- Article Code
- Unit Barcode
- Unit Barcode Description
- PO Unit
- PO Qty.
- PO Qty. in Box
- Pur. Price (-VAT)
- Amount (-VAT)
- Free PO

### So sánh với GO!:
- **Giống**: Cấu trúc tương tự, có thể cùng hệ thống SAP
- **Khác**: Header/title, có thể thiếu Com.Contract, Ad.Ch

---

## 🔍 Chiến lược nhận diện Format

### **Method 1: Filename Pattern Matching**
```python
def detect_format_from_filename(filename):
    if 'BHX' in filename.upper():
        return 'BHX_PO'
    elif 'EMART' in filename.upper() or 'PURCHASE ORDER' in filename.upper():
        return 'EMART_PO'
    else:
        return 'GO_PURCHASE_NOTE'  # Default
```

### **Method 2: Content Analysis**
```python
def detect_format_from_content(pdf_text):
    # Tìm keywords đặc trưng
    if 'BHX' in pdf_text or 'BDI' in pdf_text:
        return 'BHX_PO'
    elif 'EMART' in pdf_text.upper() or 'SAP NETWEAVER' in pdf_text.upper():
        return 'EMART_PO'
    elif 'GO!' in pdf_text or 'COM.CONTRACT' in pdf_text:
        return 'GO_PURCHASE_NOTE'
    else:
        return None  # Không xác định được
```

### **Method 3: Hybrid (Khuyến nghị)**
```python
def detect_pdf_format(pdf_text, filename):
    # 1. Thử filename trước (nhanh)
    format_from_file = detect_format_from_filename(filename)
    
    # 2. Verify bằng content
    format_from_content = detect_format_from_content(pdf_text)
    
    # 3. Nếu khớp → return
    if format_from_file == format_from_content:
        return format_from_file
    
    # 4. Nếu không khớp → ưu tiên content
    return format_from_content or format_from_file
```

---

## 📋 Mapping Table chi tiết

### **GO! Purchase Note:**

| DB Field | PDF Labels | Example | Notes |
|----------|------------|---------|-------|
| order_no | "Order No", "Order Number" | "2537050855767" | |
| order_date | "Order By / Date", "Order Date" | "06.01.2021 / Ha Thanh Phu" | Parse date part |
| supplier_code | "Vendor" | "CONG TY TNHH VIET LIEN (100070)" | Extract code in () |
| com_contract | "Com.Contract" | "..." | Có thể null |
| ad_ch | "Ad.Ch" | "..." | Có thể null |
| delivered_to | "Delivered To" | "GO! DONG NAI" | Chỉ lấy tên |
| delivered_to_address | "Delivered To" | "366 PHAN VAN TRI..." | Lấy địa chỉ |
| for_store | "For Store" | "GO! DONG NAI" | |
| by_supplier | "Vendor" | "CONG TY TNHH VIET LIEN" | Tên đầy đủ |
| delivery_date | "Delivery Date" | "09.01.2021" | Format: dd.mm.yyyy |
| vat | "VAT" | "10%" | Extract số |
| department | "Department" | "HOME IMPROVEMENT (4060000000)" | |

### **BHX Purchase Order:**

| DB Field | PDF Labels | Example | Notes |
|----------|------------|---------|-------|
| order_no | "PO No", "Purchase Order No", từ filename | "14365PO2510284154" | Từ filename pattern |
| order_date | "Date", "Order Date", "PO Date" | "..." | Format cần xác định |
| supplier_code | "Supplier", "Vendor", "Vendor Code" | "..." | |
| delivered_to | "Delivery To", "Ship To" | "..." | |
| for_store | "Store", từ filename | "BHX_BDI_QNH" | Có thể từ filename |
| delivery_date | "Delivery Date", "Ship Date" | "..." | |

### **Emart Purchase Order:**

| DB Field | PDF Labels | Example | Notes |
|----------|------------|---------|-------|
| order_no | "PO No.", "Purchase Order", từ filename | "4500498069" | Từ filename (4500498069) |
| order_date | "Order By / Date", "Order Date" | "06.01.2021 / Ha Thanh Phu" | Parse date |
| supplier_code | "Vendor" | "CONG TY TNHH VIET LIEN (100070)" | Extract code |
| delivered_to | "Delivery to" | "..." | |
| for_store | "Store", "Department" | "HOME IMPROVEMENT" | |
| delivery_date | "Delivery Date" | "09.01.2021" | |

---

## 🎯 Prompt Template cho từng Format

### **Template GO!:**
```
Bạn hãy trích xuất dữ liệu từ PDF Purchase Note của GO! với các trường:
- Order No: Tìm "Order No" hoặc "Order Number"
- Order Date: Tìm "Order By / Date" hoặc "Order Date"
- Vendor: Tìm "Vendor:" và lấy mã trong ngoặc (100070)
- Com.Contract: Tìm "Com.Contract"
- Ad.Ch: Tìm "Ad.Ch"
- Delivered To: Tìm "Delivered To:" (chỉ lấy tên, không lấy địa chỉ)
...
```

### **Template BHX:**
```
Bạn hãy trích xuất dữ liệu từ PDF Purchase Order của BHX với các trường:
- PO No: Tìm "PO No" hoặc lấy từ filename (pattern: *PO*)
- Date: Tìm "Date" hoặc "Order Date"
- Supplier: Tìm "Supplier" hoặc "Vendor"
- Delivery To: Tìm "Delivery To" hoặc "Ship To"
...
```

### **Template Emart:**
```
Bạn hãy trích xuất dữ liệu từ PDF Purchase Order của Emart với các trường:
- PO No: Tìm "PO No." hoặc lấy số trong ngoặc từ filename
- Order Date: Tìm "Order By / Date" hoặc "Order Date"
- Vendor: Tìm "Vendor:" và lấy mã trong ngoặc
- Delivery to: Tìm "Delivery to"
...
```

---

## ⚠️ Lưu ý Implementation

1. **Test kỹ với từng format PDF thật**
2. **Có thể cần điều chỉnh prompt sau khi test**
3. **Xử lý trường hợp không detect được format**
4. **Cho phép user chọn format nếu auto-detect fail**
5. **Log format detected để debug**

