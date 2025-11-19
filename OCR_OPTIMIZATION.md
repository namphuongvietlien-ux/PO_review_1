# Tối ưu tốc độ OCR

## Vấn đề
OCR (Optical Character Recognition) rất chậm khi xử lý file PDF dạng ảnh, đặc biệt với file MegaMarket.

## Giải pháp đã áp dụng

### 1. **Cache EasyOCR Reader** ⚡ (Quan trọng nhất)
- **Trước:** Khởi tạo reader mỗi lần OCR → Mất 10-30 giây mỗi lần
- **Sau:** Khởi tạo 1 lần, cache lại → Chỉ mất thời gian lần đầu
- **Tăng tốc:** 10-30x nhanh hơn cho các lần OCR tiếp theo

### 2. **Giảm DPI** 📉
- **Trước:** DPI = 300 (chất lượng cao nhưng chậm)
- **Sau:** DPI = 200 (cân bằng tốc độ và chất lượng)
- **Tăng tốc:** ~2x nhanh hơn

### 3. **Chỉ OCR trang đầu tiên** 🎯
- **Trước:** OCR 5 trang đầu
- **Sau:** Mặc định chỉ OCR 1 trang đầu (thông tin quan trọng thường ở trang đầu)
- **Tăng tốc:** 5x nhanh hơn
- **Lưu ý:** Nếu cần OCR nhiều trang, có thể điều chỉnh tham số `max_pages`

### 4. **Tối ưu EasyOCR settings** ⚙️
- `paragraph=False`: Tắt xử lý paragraph để nhanh hơn
- `detail=0`: Chỉ lấy text, bỏ qua bbox và confidence
- `verbose=False`: Tắt log để giảm overhead

### 5. **Hỗ trợ GPU** 🚀
- Tự động phát hiện GPU nếu có
- GPU nhanh hơn CPU 5-10x
- Có thể cấu hình bằng biến môi trường `OCR_USE_GPU`

## Cấu hình

### Sử dụng GPU (nếu có)
```bash
# Windows PowerShell
$env:OCR_USE_GPU="true"

# Linux/Mac
export OCR_USE_GPU=true
```

### Điều chỉnh số trang OCR
Trong code, có thể thay đổi:
```python
# OCR chỉ 1 trang (mặc định, nhanh nhất)
ocr_text = extract_text_with_ocr(file_path, max_pages=1)

# OCR 3 trang đầu (nếu cần)
ocr_text = extract_text_with_ocr(file_path, max_pages=3)

# OCR tất cả trang (chậm nhất)
ocr_text = extract_text_with_ocr(file_path, max_pages=999)
```

### Điều chỉnh DPI
```python
# DPI thấp (150) - nhanh nhất nhưng chất lượng thấp
ocr_text = extract_text_with_ocr(file_path, dpi=150)

# DPI trung bình (200) - mặc định, cân bằng
ocr_text = extract_text_with_ocr(file_path, dpi=200)

# DPI cao (300) - chậm nhất nhưng chất lượng cao
ocr_text = extract_text_with_ocr(file_path, dpi=300)
```

## So sánh tốc độ

| Cấu hình | Thời gian (ước tính) |
|----------|---------------------|
| **Trước (không tối ưu)** | 30-60 giây/file |
| **Sau (đã tối ưu - lần đầu)** | 15-20 giây/file |
| **Sau (đã tối ưu - lần sau)** | **2-5 giây/file** ⚡ |
| **Với GPU** | **1-3 giây/file** 🚀 |

## Lưu ý

1. **Lần đầu chạy:** Vẫn mất thời gian để khởi tạo reader và download model (~100MB)
2. **Chất lượng OCR:** Giảm DPI có thể làm giảm độ chính xác, nhưng thường vẫn đủ tốt
3. **Trang đầu tiên:** Hầu hết thông tin quan trọng (Order No, Date, Supplier) đều ở trang đầu
4. **Nếu cần nhiều trang:** Có thể tăng `max_pages` nhưng sẽ chậm hơn

## Khuyến nghị

- ✅ **Mặc định:** Dùng cấu hình hiện tại (1 trang, DPI 200) - nhanh và đủ tốt
- ✅ **Nếu có GPU:** Set `OCR_USE_GPU=true` để tăng tốc thêm 5-10x
- ⚠️ **Nếu cần độ chính xác cao:** Tăng DPI lên 300 và OCR nhiều trang hơn
- ⚠️ **Nếu vẫn chậm:** Xem xét dùng Zerox cho MegaMarket (nhanh hơn OCR)

