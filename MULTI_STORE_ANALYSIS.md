# Phân tích mở rộng hệ thống cho nhiều cửa hàng (Multi-Store)

## 📊 Hiện trạng hệ thống

### Cấu trúc hiện tại:
- **Database**: 1 database duy nhất (`po`)
- **Dữ liệu**: Tất cả đơn hàng lưu chung, không phân biệt cửa hàng
- **Authentication**: Không có (mở cho tất cả)
- **Phân quyền**: Không có
- **Store info**: Chỉ lưu trong `order_parties.for_store` (text, không có quan hệ)

### Vấn đề khi mở rộng:
1. Không thể phân biệt đơn hàng của cửa hàng nào
2. Không có cơ chế phân quyền truy cập
3. Dữ liệu lẫn lộn giữa các cửa hàng
4. Không thể báo cáo theo từng cửa hàng

---

## 🎯 Các phương án mở rộng

### **Phương án 1: Multi-Tenant với Store ID (Khuyến nghị)**

#### Cách hoạt động:
- Thêm `store_id` vào tất cả các bảng
- Mỗi cửa hàng có một `store_id` duy nhất
- Tất cả dữ liệu lưu trong cùng 1 database nhưng được phân tách bằng `store_id`

#### Ưu điểm:
✅ **Dễ triển khai**: Chỉ cần thêm cột `store_id`
✅ **Chi phí thấp**: 1 database, 1 server
✅ **Báo cáo tập trung**: Dễ so sánh giữa các cửa hàng
✅ **Backup đơn giản**: Chỉ cần backup 1 database
✅ **Hiệu năng tốt**: Không cần join nhiều database

#### Nhược điểm:
❌ **Rủi ro dữ liệu**: Nếu có bug, có thể lộ dữ liệu giữa các cửa hàng
❌ **Khó scale**: Khi có quá nhiều cửa hàng, database sẽ lớn
❌ **Khó tách riêng**: Nếu cửa hàng muốn tách ra sau này

#### Cấu trúc Database:
```
stores (bảng mới)
├── id (PK)
├── store_code (UNIQUE)
├── store_name
├── address
├── phone
├── email
└── status (active/inactive)

order_info
├── id
├── store_id (FK) ← THÊM
├── order_no (UNIQUE với store_id)
├── ...
```

#### Cần thay đổi:
1. **Database Schema**:
   - Tạo bảng `stores`
   - Thêm `store_id` vào: `order_info`, `order_parties`, `order_items`, `order_summary`
   - Thay đổi UNIQUE constraint: `order_no` → `(store_id, order_no)`

2. **Authentication**:
   - Thêm hệ thống login (username/password hoặc token)
   - Lưu `store_id` trong session/token
   - Mỗi user thuộc về 1 cửa hàng

3. **API**:
   - Tất cả API phải filter theo `store_id` từ session
   - `GET /api/orders` → chỉ lấy orders của store hiện tại
   - `POST /api/upload-pdf` → tự động gán `store_id` từ session

4. **Frontend**:
   - Thêm trang login
   - Hiển thị tên cửa hàng ở header
   - Tất cả queries tự động filter theo store

5. **Business Logic**:
   - Kiểm tra Order No trùng: `(store_id, order_no)` thay vì chỉ `order_no`
   - Upload PDF: Tự động gán `store_id` từ user đang login

---

### **Phương án 2: Multi-Database (Mỗi cửa hàng 1 database)**

#### Cách hoạt động:
- Mỗi cửa hàng có database riêng: `po_store1`, `po_store2`, ...
- Khi login, kết nối đến database tương ứng
- Dữ liệu hoàn toàn tách biệt

#### Ưu điểm:
✅ **Bảo mật cao**: Dữ liệu hoàn toàn tách biệt
✅ **Dễ tách riêng**: Có thể move database sang server khác
✅ **Hiệu năng tốt**: Mỗi database nhỏ, query nhanh
✅ **Backup riêng**: Có thể backup từng cửa hàng

#### Nhược điểm:
❌ **Phức tạp**: Phải quản lý nhiều database
❌ **Chi phí cao**: Nhiều database = nhiều tài nguyên
❌ **Khó báo cáo**: Khó so sánh giữa các cửa hàng
❌ **Migration khó**: Khi thay đổi schema, phải update tất cả databases

#### Cấu trúc:
```
Database: po_store1
├── order_info
├── order_parties
├── order_items
└── order_summary

Database: po_store2
├── order_info
├── order_parties
├── order_items
└── order_summary
```

#### Cần thay đổi:
1. **Database Management**:
   - Tạo script tự động tạo database khi thêm cửa hàng mới
   - Quản lý danh sách databases trong bảng `stores`

2. **Connection Pooling**:
   - Dynamic database connection dựa trên store
   - Cache connections để tối ưu

3. **Authentication**:
   - Lưu `database_name` trong user profile
   - Khi login, kết nối đến database tương ứng

4. **Migration Scripts**:
   - Script để tạo database mới
   - Script để migrate schema cho tất cả databases

---

### **Phương án 3: Hybrid (Kết hợp)**

#### Cách hoạt động:
- Database chung cho metadata (stores, users)
- Mỗi cửa hàng có schema riêng trong cùng database
- Hoặc: Database chung + partition theo store_id

#### Khi nào dùng:
- Cần báo cáo tập trung nhưng vẫn muốn tách biệt dữ liệu
- Có cửa hàng lớn cần database riêng, cửa hàng nhỏ dùng chung

---

## 🔐 Authentication & Authorization

### Cần thiết cho tất cả phương án:

#### 1. **User Management**:
```
users (bảng mới)
├── id
├── username (UNIQUE)
├── password (hashed)
├── store_id (FK)
├── role (admin/store_manager/viewer)
├── email
└── status
```

#### 2. **Roles**:
- **Super Admin**: Xem tất cả cửa hàng
- **Store Manager**: Quản lý cửa hàng của mình
- **Store User**: Chỉ xem và upload, không xóa

#### 3. **Session Management**:
- JWT token hoặc Flask session
- Lưu `store_id`, `user_id`, `role` trong token
- Mỗi request phải validate token

---

## 📋 Checklist thay đổi theo từng phương án

### Phương án 1 (Multi-Tenant với Store ID):

#### Database:
- [ ] Tạo bảng `stores`
- [ ] Tạo bảng `users`
- [ ] Thêm `store_id` vào `order_info`
- [ ] Thêm `store_id` vào `order_parties`
- [ ] Thêm `store_id` vào `order_items`
- [ ] Thêm `store_id` vào `order_summary`
- [ ] Thay đổi UNIQUE constraint: `(store_id, order_no)`
- [ ] Thêm indexes: `idx_store_id`, `idx_store_order`

#### Backend (app.py):
- [ ] Thêm route `/api/login`
- [ ] Thêm route `/api/logout`
- [ ] Thêm middleware check authentication
- [ ] Thêm middleware lấy `store_id` từ session
- [ ] Sửa `GET /api/orders`: Filter theo `store_id`
- [ ] Sửa `POST /api/upload-pdf`: Tự động gán `store_id`
- [ ] Sửa `GET /api/orders/<order_no>`: Check `store_id`
- [ ] Sửa `DELETE /api/orders/<order_no>`: Check `store_id`

#### Backend (pdf_to_db.py):
- [ ] Thêm parameter `store_id` vào `save_to_database()`
- [ ] Sửa tất cả INSERT queries: Thêm `store_id`
- [ ] Sửa check Order No trùng: `(store_id, order_no)`

#### Frontend:
- [ ] Tạo trang login (`/login.html`)
- [ ] Thêm authentication check trong `script.js`
- [ ] Lưu token trong localStorage
- [ ] Thêm header với tên cửa hàng
- [ ] Thêm nút logout
- [ ] Redirect về login nếu chưa đăng nhập

#### Migration:
- [ ] Script migrate dữ liệu cũ: Gán `store_id = 1` cho tất cả
- [ ] Script tạo store mặc định
- [ ] Script tạo admin user mặc định

---

### Phương án 2 (Multi-Database):

#### Database:
- [ ] Tạo database master: `po_master` (chứa stores, users)
- [ ] Script tạo database cho mỗi store
- [ ] Script migrate schema cho database mới

#### Backend:
- [ ] Dynamic database connection dựa trên store
- [ ] Connection pool manager
- [ ] Sửa tất cả queries: Không cần `store_id` filter

#### Migration:
- [ ] Script tạo database mới khi thêm store
- [ ] Script backup/restore từng database

---

## 🎨 Giao diện người dùng

### Trang Login:
- Form đăng nhập: username/password
- Dropdown chọn cửa hàng (nếu user có nhiều cửa hàng)
- Remember me
- Forgot password

### Trang chủ:
- Header hiển thị: Tên cửa hàng, User name, Nút logout
- Sidebar (nếu có nhiều cửa hàng): Switch store
- Danh sách đơn hàng: Chỉ hiển thị đơn hàng của cửa hàng hiện tại

### Admin Panel (nếu có Super Admin):
- Quản lý cửa hàng: CRUD stores
- Quản lý users: Assign user vào store
- Báo cáo tổng hợp: So sánh giữa các cửa hàng

---

## 🔄 Migration Strategy

### Bước 1: Chuẩn bị
1. Backup database hiện tại
2. Tạo branch mới cho multi-store
3. Test trên môi trường dev

### Bước 2: Database Migration
1. Tạo bảng `stores`, `users`
2. Tạo store mặc định (ID = 1)
3. Thêm cột `store_id` vào các bảng
4. Gán `store_id = 1` cho tất cả dữ liệu cũ
5. Thêm foreign keys và constraints

### Bước 3: Code Migration
1. Thêm authentication
2. Sửa tất cả queries
3. Thêm frontend login
4. Test kỹ với dữ liệu cũ

### Bước 4: Deploy
1. Deploy lên staging
2. Test với user thật
3. Deploy lên production
4. Monitor errors

---

## 📊 So sánh các phương án

| Tiêu chí | Phương án 1 (Multi-Tenant) | Phương án 2 (Multi-DB) |
|----------|---------------------------|------------------------|
| **Độ phức tạp** | ⭐⭐ Dễ | ⭐⭐⭐⭐ Khó |
| **Chi phí** | ⭐ Rẻ | ⭐⭐⭐ Đắt |
| **Bảo mật** | ⭐⭐⭐ Tốt (nếu code đúng) | ⭐⭐⭐⭐⭐ Rất tốt |
| **Hiệu năng** | ⭐⭐⭐⭐ Tốt | ⭐⭐⭐⭐⭐ Rất tốt |
| **Báo cáo** | ⭐⭐⭐⭐⭐ Dễ | ⭐⭐ Khó |
| **Scale** | ⭐⭐⭐ Trung bình | ⭐⭐⭐⭐⭐ Tốt |
| **Maintenance** | ⭐⭐⭐⭐ Dễ | ⭐⭐ Khó |

---

## 💡 Khuyến nghị

### Chọn Phương án 1 (Multi-Tenant) nếu:
- Số lượng cửa hàng < 50
- Cần báo cáo tập trung
- Team nhỏ, ít kinh nghiệm
- Budget hạn chế
- Cần deploy nhanh

### Chọn Phương án 2 (Multi-DB) nếu:
- Số lượng cửa hàng > 50
- Cửa hàng lớn, cần tách biệt hoàn toàn
- Có yêu cầu compliance cao
- Có thể tách ra server riêng sau này
- Team có kinh nghiệm

---

## 🚀 Lộ trình triển khai (Phương án 1)

### Phase 1: Foundation (1-2 tuần)
1. Tạo bảng `stores`, `users`
2. Thêm authentication cơ bản
3. Thêm `store_id` vào database
4. Migration dữ liệu cũ

### Phase 2: Backend (1 tuần)
1. Sửa tất cả API endpoints
2. Thêm middleware authentication
3. Test API với Postman

### Phase 3: Frontend (1 tuần)
1. Tạo trang login
2. Thêm authentication check
3. Update UI hiển thị store info

### Phase 4: Testing & Deploy (1 tuần)
1. Test toàn bộ flow
2. Fix bugs
3. Deploy production

**Tổng thời gian: 4-5 tuần**

---

## ❓ Câu hỏi cần trả lời trước khi triển khai

1. **Số lượng cửa hàng dự kiến?**
   - < 10: Phương án 1
   - 10-50: Phương án 1 hoặc 2
   - > 50: Phương án 2

2. **Cửa hàng có cần tách biệt hoàn toàn không?**
   - Có: Phương án 2
   - Không: Phương án 1

3. **Có cần báo cáo so sánh giữa cửa hàng không?**
   - Có: Phương án 1
   - Không: Cả 2 đều được

4. **Có Super Admin xem tất cả không?**
   - Có: Cần thêm role management
   - Không: Đơn giản hơn

5. **Order No có thể trùng giữa các cửa hàng không?**
   - Có: Cần check `(store_id, order_no)`
   - Không: Giữ nguyên check `order_no`

