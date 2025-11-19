# Hướng dẫn triển khai Multi-Store System

## 📋 Tổng quan

Hệ thống hiện tại chỉ hỗ trợ GO!, cần mở rộng để hỗ trợ thêm:
- **BHX** (file mẫu: `BHX_BDI_QNH - Kho DC Quy Nhon-14365PO2510284154_18102025095701.pdf`)
- **Emart** (file mẫu: `Purchase Order (4500498069).PDF`)

---

## 🗄️ Bước 1: Cập nhật Database

### **1.1. Backup database hiện tại**
```bash
mysqldump -u root -p po > backup_po_$(date +%Y%m%d_%H%M%S).sql
```

### **1.2. Chạy migration script**
```bash
mysql -u root -p po < sql/database_multi_store.sql
```

Hoặc sử dụng Python:
```bash
python scripts/setup_database.py sql/database_multi_store.sql
```

### **1.3. Kiểm tra kết quả**
```sql
-- Kiểm tra bảng stores
SELECT * FROM stores;

-- Kiểm tra cấu hình
SELECT s.store_name, c.field_name, c.pdf_label_pattern 
FROM stores s 
LEFT JOIN store_pdf_config c ON s.id = c.store_id;

-- Kiểm tra dữ liệu cũ đã được gán store_id chưa
SELECT store_id, COUNT(*) as count 
FROM order_info 
GROUP BY store_id;
```

---

## 🔍 Bước 2: Phân tích PDF mẫu

### **2.1. Chạy script phân tích**
```bash
python scripts/analyze_pdf_formats.py "pdf/BHX_BDI_QNH - Kho DC Quy Nhon-14365PO2510284154_18102025095701.pdf" "pdf/Purchase Order (4500498069).PDF"
```

### **2.2. Xem kết quả phân tích**
- Keywords tìm thấy
- Các trường dữ liệu
- Pattern Order No
- Cấu trúc nội dung

### **2.3. Điều chỉnh cấu hình nếu cần**
- Cập nhật `store_pdf_config` nếu pattern khác
- Thêm/bớt trường nếu cần

---

## 💻 Bước 3: Cập nhật Code

### **3.1. Tạo module format detection**

Tạo file `pdf_format_detector.py`:
```python
def detect_pdf_format(pdf_text, filename):
    """Nhận diện format PDF"""
    # Logic nhận diện
    pass

def get_store_from_format(format):
    """Lấy store_id từ format"""
    pass
```

### **3.2. Cập nhật `pdf_to_db.py`**

#### **a. Thêm hàm load prompt template:**
```python
def get_prompt_template(store_id):
    """Load prompt template cho store"""
    # Load từ database hoặc file config
    pass
```

#### **b. Cập nhật `extract_data_with_gpt()`:**
```python
def extract_data_with_gpt(pdf_text: str, store_id: int = None) -> dict:
    """Trích xuất dữ liệu với prompt động theo store"""
    # Load prompt template
    # Merge với PDF text
    # Gọi GPT
    pass
```

#### **c. Cập nhật `save_to_database()`:**
```python
def save_to_database(data: dict, store_id: int):
    """Lưu với store_id"""
    # Thêm store_id vào tất cả bảng
    pass
```

### **3.3. Cập nhật `app.py`**

#### **a. Thêm API lấy danh sách stores:**
```python
@app.route('/api/stores', methods=['GET'])
def get_stores():
    """Lấy danh sách stores"""
    pass
```

#### **b. Cập nhật API upload:**
```python
@app.route('/api/upload-pdf', methods=['POST'])
def upload_pdf():
    """Upload với auto-detect hoặc user chọn store"""
    # Detect format
    # Extract với store_id
    # Save với store_id
    pass
```

#### **c. Cập nhật API get orders:**
```python
@app.route('/api/orders', methods=['GET'])
def get_orders():
    """Lấy orders, có thể filter theo store"""
    # Thêm filter store_id
    pass
```

---

## 🎨 Bước 4: Cập nhật Frontend

### **4.1. Thêm dropdown chọn store (optional)**

Trong `templates/index.html`:
```html
<select id="storeSelect" class="form-control">
    <option value="">Tự động nhận diện</option>
    <option value="GO">GO!</option>
    <option value="BHX">BHX</option>
    <option value="EMART">Emart</option>
</select>
```

### **4.2. Hiển thị store name trong order list**

Trong `static/script.js`:
```javascript
function displayOrder(order) {
    // Thêm badge store name
    const storeBadge = `<span class="badge badge-store">${order.store_name}</span>`;
    // ...
}
```

### **4.3. Thêm filter theo store**

```javascript
function filterByStore(storeId) {
    // Filter orders
}
```

---

## 🧪 Bước 5: Testing

### **5.1. Test với từng format**

#### **Test GO! (hiện tại):**
```bash
# Upload file GO! cũ
# Kiểm tra: store_id = 1, format = GO_PURCHASE_NOTE
```

#### **Test BHX:**
```bash
# Upload file BHX mẫu
# Kiểm tra: store_id = 2, format = BHX_PO
# Verify: Order No, Date, Supplier, etc.
```

#### **Test Emart:**
```bash
# Upload file Emart mẫu
# Kiểm tra: store_id = 3, format = EMART_PO
# Verify: Order No, Date, Supplier, etc.
```

### **5.2. Test edge cases**

- Upload file không nhận diện được format
- Upload file với Order No trùng (khác store)
- Upload file với format sai nhưng user chọn đúng
- Test với file lớn, nhiều pages

### **5.3. Test database**

- Kiểm tra foreign keys
- Kiểm tra unique constraints (store_id, order_no)
- Kiểm tra migration dữ liệu cũ

---

## 📊 Bước 6: Monitoring & Debugging

### **6.1. Log format detected**

Thêm logging:
```python
import logging
logging.info(f"PDF format detected: {format}, store_id: {store_id}, filename: {filename}")
```

### **6.2. Dashboard**

Tạo trang thống kê:
- Số orders theo store
- Format detection accuracy
- Errors theo format

---

## ⚠️ Lưu ý quan trọng

### **1. Migration dữ liệu:**
- **Backup trước khi chạy migration**
- Test trên database dev trước
- Kiểm tra dữ liệu cũ đã được gán `store_id = 1` (GO!)

### **2. Order No uniqueness:**
- **Trước**: `order_no` UNIQUE toàn bộ
- **Sau**: `(store_id, order_no)` UNIQUE
- → Cùng Order No có thể tồn tại ở các store khác nhau

### **3. Prompt GPT:**
- Cần test kỹ với từng format
- Có thể cần fine-tune prompt
- Có thể cần thêm examples

### **4. Error handling:**
- Nếu không detect được format → Báo lỗi, yêu cầu user chọn
- Nếu GPT không trích xuất được → Thử format khác hoặc báo lỗi

---

## 🚀 Checklist triển khai

### **Phase 1: Database**
- [ ] Backup database
- [ ] Chạy migration script
- [ ] Kiểm tra bảng stores
- [ ] Kiểm tra store_pdf_config
- [ ] Verify dữ liệu cũ

### **Phase 2: Format Detection**
- [ ] Tạo `pdf_format_detector.py`
- [ ] Test với 3 file mẫu
- [ ] Điều chỉnh logic nếu cần

### **Phase 3: Backend**
- [ ] Update `extract_data_with_gpt()` với store_id
- [ ] Update `save_to_database()` với store_id
- [ ] Update API upload
- [ ] Update API get orders
- [ ] Test với từng format

### **Phase 4: Frontend**
- [ ] Thêm dropdown chọn store (optional)
- [ ] Hiển thị store name
- [ ] Filter theo store
- [ ] Test UI

### **Phase 5: Testing**
- [ ] Test GO! (backward compatibility)
- [ ] Test BHX
- [ ] Test Emart
- [ ] Test edge cases
- [ ] Test performance

### **Phase 6: Documentation**
- [ ] Update README.md
- [ ] Document API changes
- [ ] Document database schema

---

## 📝 Next Steps

1. **Chạy script phân tích PDF** để hiểu rõ cấu trúc
2. **Review và điều chỉnh database design** nếu cần
3. **Implement format detection**
4. **Test với từng format**
5. **Deploy và monitor**

---

## 🔗 Tài liệu liên quan

- `MULTI_STORE_DATABASE_DESIGN.md` - Thiết kế database chi tiết
- `PDF_FORMAT_ANALYSIS.md` - Phân tích format PDF
- `database_multi_store.sql` - Migration script
- `analyze_pdf_formats.py` - Script phân tích PDF

