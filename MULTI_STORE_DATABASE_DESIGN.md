# Thiết kế Database cho Multi-Store (BHX, Emart, GO!)

## 📋 Phân tích yêu cầu

### Các cửa hàng cần hỗ trợ:
1. **GO!** (hiện tại) - Format PDF: Purchase Note
2. **BHX** - Format PDF: BHX Purchase Order
3. **Emart** - Format PDF: Emart Purchase Order

### Vấn đề cần giải quyết:
- Mỗi cửa hàng có format PDF khác nhau
- Tên trường có thể khác nhau (ví dụ: "PO No" vs "Order No")
- Cấu trúc dữ liệu có thể khác nhau
- Cần nhận diện tự động format PDF khi upload

---

## 🗄️ Thiết kế Database

### **Bảng 1: stores** (MỚI)
Quản lý thông tin các cửa hàng:

```sql
CREATE TABLE IF NOT EXISTS stores (
    id INT AUTO_INCREMENT PRIMARY KEY,
    store_code VARCHAR(50) UNIQUE NOT NULL,  -- 'GO', 'BHX', 'EMART'
    store_name VARCHAR(255) NOT NULL,        -- 'GO!', 'BHX', 'Emart'
    pdf_format VARCHAR(50),                  -- 'GO_PURCHASE_NOTE', 'BHX_PO', 'EMART_PO'
    description TEXT,
    status ENUM('active', 'inactive') DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_store_code (store_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

### **Bảng 2: store_pdf_config** (MỚI)
Cấu hình mapping trường cho từng format PDF:

```sql
CREATE TABLE IF NOT EXISTS store_pdf_config (
    id INT AUTO_INCREMENT PRIMARY KEY,
    store_id INT NOT NULL,
    field_name VARCHAR(100) NOT NULL,       -- 'order_no', 'supplier_code', etc.
    pdf_label_pattern VARCHAR(255),          -- Pattern để tìm trong PDF: 'Order No', 'PO No', etc.
    field_type ENUM('string', 'number', 'date', 'currency') DEFAULT 'string',
    is_required BOOLEAN DEFAULT TRUE,
    mapping_rule TEXT,                       -- JSON rule để map giá trị
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
    UNIQUE KEY unique_store_field (store_id, field_name),
    INDEX idx_store_id (store_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

### **Bảng 3: order_info** (CẬP NHẬT)
Thêm `store_id` và `pdf_format`:

```sql
ALTER TABLE order_info 
ADD COLUMN store_id INT NOT NULL AFTER id,
ADD COLUMN pdf_format VARCHAR(50) AFTER store_id,
ADD FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
DROP INDEX idx_order_no,
ADD UNIQUE KEY unique_store_order (store_id, order_no),
ADD INDEX idx_store_id (store_id);
```

### **Bảng 4: order_parties** (CẬP NHẬT)
Thêm `store_id`:

```sql
ALTER TABLE order_parties 
ADD COLUMN store_id INT NOT NULL AFTER id,
ADD FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
ADD INDEX idx_store_id (store_id);
```

### **Bảng 5: order_items** (CẬP NHẬT)
Thêm `store_id`:

```sql
ALTER TABLE order_items 
ADD COLUMN store_id INT NOT NULL AFTER id,
ADD FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
ADD INDEX idx_store_id (store_id);
```

### **Bảng 6: order_summary** (CẬP NHẬT)
Thêm `store_id`:

```sql
ALTER TABLE order_summary 
ADD COLUMN store_id INT NOT NULL AFTER id,
ADD FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
ADD INDEX idx_store_id (store_id),
DROP INDEX idx_order_no,
ADD UNIQUE KEY unique_store_order (store_id, order_no);
```

---

## 🔍 Phân tích Format PDF

### **Format 1: GO! Purchase Note** (hiện tại)
- **Order No**: "Order No" hoặc "Order Number"
- **Order Date**: "Order Date" hoặc "Order By / Date"
- **Supplier Code**: "Vendor" hoặc "Supplier Code"
- **Delivered To**: "Delivered To"
- **For Store**: "For Store"
- **Cấu trúc**: Có Com.Contract, Ad.Ch

### **Format 2: BHX Purchase Order**
- **File mẫu**: `BHX_BDI_QNH - Kho DC Quy Nhon-14365PO2510284154_18102025095701.pdf`
- **Có thể có**:
  - PO No: "PO No" hoặc "Purchase Order No"
  - Date: Format khác
  - Supplier: Tên trường có thể khác
  - Delivery: Cấu trúc khác

### **Format 3: Emart Purchase Order**
- **File mẫu**: `Purchase Order (4500498069).PDF`
- **Có thể có**:
  - PO No: "Purchase Order" hoặc số trong ngoặc
  - Vendor: "Vendor" hoặc "Supplier"
  - Delivery Address: Cấu trúc khác
  - Items: Cấu trúc bảng khác

---

## 🎯 Chiến lược nhận diện Format

### **Cách 1: Nhận diện tự động từ nội dung PDF**
- Phân tích header/title của PDF
- Tìm keywords đặc trưng:
  - GO!: "Purchase Note", "GO!", "Com.Contract"
  - BHX: "BHX", "BDI", "Kho DC"
  - Emart: "Emart", "Purchase Order", "SAP"

### **Cách 2: Nhận diện từ tên file**
- Pattern matching:
  - BHX: `BHX_*` hoặc `*BHX*`
  - Emart: `Purchase Order (*).PDF` hoặc `*EMART*`
  - GO!: Các file còn lại

### **Cách 3: User chọn format khi upload**
- Dropdown chọn cửa hàng trước khi upload
- Tự động detect và confirm

---

## 📝 Prompt GPT động theo Format

### **Cấu trúc Prompt chung:**
1. **Nhận diện format** (nếu chưa biết)
2. **Load prompt template** tương ứng
3. **Trích xuất dữ liệu** theo format
4. **Map về cấu trúc chung**

### **Prompt Template cho từng format:**

#### **GO! Format:**
```json
{
  "order_info": {
    "order_no": "từ 'Order No'",
    "order_date": "từ 'Order Date'",
    "supplier_code": "từ 'Vendor'",
    "com_contract": "từ 'Com.Contract'",
    "ad_ch": "từ 'Ad.Ch'"
  }
}
```

#### **BHX Format:**
```json
{
  "order_info": {
    "order_no": "từ 'PO No' hoặc số trong filename",
    "order_date": "từ 'Date' hoặc 'Order Date'",
    "supplier_code": "từ 'Supplier' hoặc 'Vendor Code'",
    "com_contract": null,  // Có thể không có
    "ad_ch": null
  }
}
```

#### **Emart Format:**
```json
{
  "order_info": {
    "order_no": "từ 'Purchase Order' hoặc số trong ngoặc",
    "order_date": "từ 'Order Date' hoặc 'Date'",
    "supplier_code": "từ 'Vendor'",
    "com_contract": null,
    "ad_ch": null
  }
}
```

---

## 🔄 Flow xử lý PDF

### **Bước 1: Upload PDF**
```
User upload PDF → System nhận file
```

### **Bước 2: Nhận diện Format**
```
Đọc PDF text → Phân tích header/keywords → Xác định format
Hoặc: User chọn store → Load format config
```

### **Bước 3: Load Prompt Template**
```
Format đã xác định → Load prompt template tương ứng
→ Merge với PDF text
```

### **Bước 4: Trích xuất với GPT**
```
GPT nhận prompt + PDF text → Trả về JSON
→ Validate và normalize
```

### **Bước 5: Lưu vào Database**
```
JSON data + store_id → Save vào các bảng
→ Check duplicate (store_id, order_no)
```

---

## 📊 Cấu trúc Database hoàn chỉnh

### **ERD:**
```
stores (1) ──< (N) order_info
stores (1) ──< (N) store_pdf_config
order_info (1) ──< (1) order_parties
order_info (1) ──< (N) order_items
order_info (1) ──< (1) order_summary
```

### **Quan hệ:**
- Mỗi store có nhiều orders
- Mỗi store có config riêng cho PDF format
- Mỗi order thuộc về 1 store
- Order No chỉ unique trong cùng 1 store

---

## 🛠️ Implementation Plan

### **Phase 1: Database Migration**
1. Tạo bảng `stores`
2. Tạo bảng `store_pdf_config`
3. Thêm `store_id` vào các bảng orders
4. Update foreign keys và indexes
5. Migrate dữ liệu cũ: Gán `store_id = 1` (GO!)

### **Phase 2: Format Detection**
1. Tạo hàm `detect_pdf_format(pdf_text, filename)`
2. Tạo hàm `get_store_from_format(format)`
3. Test với 3 file mẫu

### **Phase 3: Dynamic Prompt**
1. Tạo prompt templates cho từng format
2. Tạo hàm `get_prompt_template(store_id)`
3. Merge prompt với PDF text

### **Phase 4: Backend Update**
1. Update `extract_data_with_gpt()`: Nhận `store_id`
2. Update `save_to_database()`: Thêm `store_id`
3. Update API: Auto-detect hoặc user chọn store

### **Phase 5: Frontend Update**
1. Thêm dropdown chọn store (optional)
2. Hiển thị store name trong order list
3. Filter theo store

---

## 📋 Data Mapping cho từng Format

### **GO! Format:**
| Database Field | PDF Label | Notes |
|---------------|-----------|-------|
| order_no | "Order No" | |
| order_date | "Order Date" | Format: dd/mm/yy HH:MM |
| supplier_code | "Vendor" | |
| com_contract | "Com.Contract" | |
| ad_ch | "Ad.Ch" | |
| delivered_to | "Delivered To" | |
| for_store | "For Store" | |

### **BHX Format:**
| Database Field | PDF Label | Notes |
|---------------|-----------|-------|
| order_no | "PO No" hoặc từ filename | Pattern: *PO* |
| order_date | "Date" hoặc "Order Date" | Format có thể khác |
| supplier_code | "Supplier" hoặc "Vendor" | |
| com_contract | NULL | Có thể không có |
| ad_ch | NULL | Có thể không có |
| delivered_to | "Delivery To" hoặc "Ship To" | |
| for_store | "Store" hoặc từ filename | "BHX_BDI_QNH" |

### **Emart Format:**
| Database Field | PDF Label | Notes |
|---------------|-----------|-------|
| order_no | "Purchase Order" hoặc số trong ngoặc | Pattern: (4500498069) |
| order_date | "Order Date" hoặc "Date" | |
| supplier_code | "Vendor" | |
| com_contract | NULL | Có thể không có |
| ad_ch | NULL | Có thể không có |
| delivered_to | "Delivery to" hoặc "Ship to" | |
| for_store | "Emart" hoặc từ header | |

---

## 🎨 Giao diện người dùng

### **Option 1: Auto-detect (Khuyến nghị)**
- Upload PDF → System tự detect format
- Hiển thị: "Đã nhận diện: BHX Purchase Order"
- User có thể sửa nếu sai

### **Option 2: User chọn**
- Dropdown: "Chọn cửa hàng: [GO! | BHX | Emart]"
- Upload PDF → System dùng format đã chọn

### **Option 3: Hybrid**
- Auto-detect trước
- Hiển thị kết quả và cho user confirm/sửa

---

## ⚠️ Lưu ý quan trọng

### **1. Order No uniqueness:**
- **Trước**: `order_no` UNIQUE toàn bộ
- **Sau**: `(store_id, order_no)` UNIQUE
- → Cùng Order No có thể tồn tại ở các store khác nhau

### **2. Migration dữ liệu cũ:**
- Tất cả orders hiện tại → `store_id = 1` (GO!)
- Tạo store GO! với `store_code = 'GO'`

### **3. Prompt GPT:**
- Cần test kỹ với từng format
- Có thể cần fine-tune prompt cho từng format
- Có thể cần thêm examples trong prompt

### **4. Error handling:**
- Nếu không detect được format → Báo lỗi, yêu cầu user chọn
- Nếu GPT không trích xuất được → Thử format khác hoặc báo lỗi

---

## 🚀 Next Steps

1. **Phân tích chi tiết 2 file PDF mẫu** (BHX và Emart)
2. **Tạo database migration script**
3. **Implement format detection**
4. **Tạo prompt templates**
5. **Test với từng format**
6. **Update frontend**

---

## ❓ Câu hỏi cần trả lời

1. **Order No format khác nhau?**
   - GO!: Format như thế nào?
   - BHX: Có pattern gì đặc biệt?
   - Emart: Có pattern gì đặc biệt?

2. **Có trường nào chỉ có ở 1 format không?**
   - Com.Contract, Ad.Ch chỉ có ở GO!?

3. **Cấu trúc items có khác nhau không?**
   - Số cột, tên cột có khác?

4. **User có cần chọn store khi upload không?**
   - Hay hoàn toàn auto-detect?

