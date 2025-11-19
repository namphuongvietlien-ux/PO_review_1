$(document).ready(function() {
    loadOrders();
    
    // Tìm kiếm nâng cao
    $('#searchInput').on('input', function() {
        const searchTerm = $(this).val().toLowerCase().trim();
        if (!searchTerm) {
            $('.order-card').show();
            return;
        }
        
        $('.order-card').each(function() {
            const $card = $(this);
            // Lấy toàn bộ text trong card (đã bao gồm Delivered To vì đã hiển thị trong card)
            const cardText = $card.text().toLowerCase();
            
            // Tìm kiếm trong toàn bộ nội dung card
            // Card đã bao gồm: Order No, Supplier Code, Delivered To, For Store, By Supplier, etc.
            const matches = cardText.includes(searchTerm);
            
            $card.toggle(matches);
        });
    });
    
    // Upload form
    $('#uploadForm').on('submit', function(e) {
        e.preventDefault();
        uploadPDF();
    });
    
    // Cập nhật số lượng đã chọn khi có thay đổi
    $(document).on('change', '.order-checkbox-input', function() {
        updateSelectedCount();
    });
});

function loadOrders() {
    // Hiển thị loading state
    const container = $('#ordersList');
    if (container.find('.order-card').length > 0) {
        // Nếu đã có đơn hàng, thêm overlay loading nhẹ
        container.prepend('<div class="loading-overlay"><i class="fas fa-spinner fa-spin"></i> Đang tải...</div>');
    } else {
        container.html(`
            <div class="loading">
                <i class="fas fa-spinner fa-spin"></i> Đang tải dữ liệu...
            </div>
        `);
    }
    
    $.ajax({
        url: '/api/orders',
        method: 'GET',
        success: function(response) {
            if (response.success) {
                displayOrders(response.data);
            } else {
                showError('Không thể tải dữ liệu');
            }
        },
        error: function() {
            showError('Lỗi kết nối server');
        },
        complete: function() {
            // Xóa loading overlay
            $('.loading-overlay').remove();
        }
    });
}

function displayOrders(orders) {
    const container = $('#ordersList');
    
    if (orders.length === 0) {
        container.html(`
            <div class="empty-state">
                <i class="fas fa-inbox"></i>
                <h3>Chưa có đơn hàng nào</h3>
                <p>Hãy thêm đơn hàng từ PDF để bắt đầu</p>
            </div>
        `);
        // Ẩn nút khi không có đơn hàng
        $('#hideSelectedBtn').hide();
        $('#selectAllBtn').hide();
        return;
    }
    
    // Hiển thị nút khi có đơn hàng
    updateSelectedCount();
    
    let html = '';
    orders.forEach(order => {
        const orderDate = new Date(order.order_date).toLocaleString('vi-VN');
        const itemsCount = order.items ? order.items.length : 0;
        const totalPrice = order.total_net_purchase_price ? 
            formatCurrency(order.total_net_purchase_price) : 'N/A';
        
        html += `
            <div class="order-card" data-order-no="${order.order_no}">
                <div class="order-header">
                    <div class="order-checkbox">
                        <input type="checkbox" class="order-checkbox-input" value="${order.order_no}" 
                               data-store-id="${order.store_id || ''}" 
                               onchange="updateSelectedCount()">
                    </div>
                    <div class="order-info">
                        <h3>Order No: ${order.order_no}</h3>
                        <p><i class="fas fa-calendar"></i> ${orderDate}</p>
                        <p><i class="fas fa-building"></i> Supplier: ${order.supplier_code}</p>
                        ${order.by_supplier ? `<p><i class="fas fa-truck"></i> ${order.by_supplier}</p>` : ''}
                    </div>
                    <div class="order-actions">
                        <button class="btn btn-primary" onclick="viewOrderDetail('${order.order_no}')">
                            <i class="fas fa-eye"></i> Chi tiết
                        </button>
                        <button class="btn btn-danger" onclick="deleteOrder('${order.order_no}')" title="Ẩn khỏi danh sách (không xóa trong database)">
                            <i class="fas fa-eye-slash"></i> Ẩn
                        </button>
                    </div>
                </div>
                <div class="order-details">
                    <div class="detail-item">
                        <label>Com.Contract</label>
                        <span>${order.com_contract || 'N/A'}</span>
                    </div>
                    <div class="detail-item">
                        <label>For Store</label>
                        <span>${order.for_store || 'N/A'}</span>
                    </div>
                    <div class="detail-item">
                        <label>Delivered To</label>
                        <span>${order.delivered_to || order.parties?.delivered_to || 'N/A'}</span>
                    </div>
                    <div class="detail-item">
                        <label>Tổng giá trị</label>
                        <span>${totalPrice}</span>
                    </div>
                    <div class="detail-item">
                        <label>Số mặt hàng</label>
                        <span>${itemsCount}</span>
                    </div>
                </div>
                ${itemsCount > 0 ? `
                    <div class="items-preview">
                        <h4>Mặt hàng:</h4>
                        <div class="items-list">
                            ${order.items.map(item => `
                                <span class="item-badge">${item.article_desc || item.article}</span>
                            `).join('')}
                        </div>
                    </div>
                ` : ''}
            </div>
        `;
    });
    
    container.html(html);
}

function viewOrderDetail(orderNo) {
    $.ajax({
        url: `/api/orders/${orderNo}`,
        method: 'GET',
        success: function(response) {
            if (response.success) {
                showOrderDetailModal(response.data);
            } else {
                alert('Không thể tải chi tiết đơn hàng');
            }
        },
        error: function() {
            alert('Lỗi kết nối server');
        }
    });
}

function showOrderDetailModal(order) {
    const orderDate = new Date(order.order_date).toLocaleString('vi-VN');
    const deliveryDate = order.summary && order.summary.delivery_date_to_store ?
        new Date(order.summary.delivery_date_to_store).toLocaleDateString('vi-VN') : 'N/A';
    
    let itemsHtml = '';
    if (order.items && order.items.length > 0) {
        itemsHtml = `
            <table class="items-table">
                <thead>
                    <tr>
                        <th>Article</th>
                        <th>Mô tả</th>
                        <th>OU Qty</th>
                        <th>Free Qty</th>
                        <th>Đơn giá</th>
                        <th>Tổng giá</th>
                        <th>Unit</th>
                    </tr>
                </thead>
                <tbody>
                    ${order.items.map(item => `
                        <tr>
                            <td>${item.article}</td>
                            <td>${item.article_desc || 'N/A'}</td>
                            <td>${item.ou_qty || 0}</td>
                            <td>${item.free_qty || 0}</td>
                            <td>${formatCurrency(item.net_purchase_price)}</td>
                            <td>${formatCurrency(item.total_net_purchase_price)}</td>
                            <td>${item.unit || 'N/A'}</td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;
    }
    
    const html = `
        <h2>Chi tiết đơn hàng: ${order.order_no}</h2>
        
        <div class="order-detail-section">
            <h3>Thông tin đơn hàng</h3>
            <div class="detail-grid">
                <div class="detail-row">
                    <label>Order No:</label>
                    <span>${order.order_no}</span>
                </div>
                <div class="detail-row">
                    <label>Order Date:</label>
                    <span>${orderDate}</span>
                </div>
                <div class="detail-row">
                    <label>Supplier Code:</label>
                    <span>${order.supplier_code}</span>
                </div>
                <div class="detail-row">
                    <label>Com.Contract:</label>
                    <span>${order.com_contract || 'N/A'}</span>
                </div>
                <div class="detail-row">
                    <label>Ad.Ch:</label>
                    <span>${order.ad_ch || 'N/A'}</span>
                </div>
            </div>
        </div>
        
        <div class="order-detail-section">
            <h3>Thông tin các bên</h3>
            <div class="detail-grid">
                <div class="detail-row">
                    <label>Ordered By:</label>
                    <span>${order.parties?.ordered_by || 'N/A'}</span>
                </div>
                <div class="detail-row">
                    <label>Delivered To:</label>
                    <span>${order.parties?.delivered_to || 'N/A'}</span>
                </div>
                <div class="detail-row">
                    <label>Địa chỉ:</label>
                    <span>${order.parties?.delivered_to_address || 'N/A'}</span>
                </div>
                <div class="detail-row">
                    <label>For Store:</label>
                    <span>${order.parties?.for_store || 'N/A'}</span>
                </div>
                <div class="detail-row">
                    <label>By Supplier:</label>
                    <span>${order.parties?.by_supplier || 'N/A'}</span>
                </div>
            </div>
        </div>
        
        <div class="order-detail-section">
            <h3>Tóm tắt đơn hàng</h3>
            <div class="detail-grid">
                <div class="detail-row">
                    <label>Delivery Date To Store:</label>
                    <span>${deliveryDate}</span>
                </div>
                <div class="detail-row">
                    <label>Total Qty:</label>
                    <span>${order.summary?.total_qty || 'N/A'}</span>
                </div>
                <div class="detail-row">
                    <label>Total Net Purchase Price:</label>
                    <span>${formatCurrency(order.summary?.total_net_purchase_price)}</span>
                </div>
            </div>
        </div>
        
        <div class="order-detail-section">
            <h3>Chi tiết mặt hàng</h3>
            ${itemsHtml || '<p>Không có mặt hàng nào</p>'}
        </div>
    `;
    
    $('#orderDetailContent').html(html);
    $('#orderDetailModal').css('display', 'block');
}

function deleteOrder(orderNo) {
    if (!confirm(`Bạn có chắc muốn ẩn đơn hàng ${orderNo} khỏi danh sách?\n\nLưu ý: Đơn hàng vẫn được lưu trong database, chỉ ẩn khỏi giao diện.`)) {
        return;
    }
    
    // Gọi API để đánh dấu ẩn trong database
    $.ajax({
        url: `/api/orders/${orderNo}`,
        method: 'DELETE',
        success: function(response) {
            if (response.success) {
                // Xóa khỏi giao diện sau khi API thành công
                $(`.order-card[data-order-no="${orderNo}"]`).fadeOut(300, function() {
                    $(this).remove();
                    
                    // Kiểm tra xem còn đơn hàng nào không
                    if ($('.order-card').length === 0) {
                        $('#ordersList').html(`
                            <div class="empty-state">
                                <i class="fas fa-inbox"></i>
                                <h3>Không có đơn hàng nào hiển thị</h3>
                                <p>Đã ẩn tất cả đơn hàng khỏi danh sách</p>
                            </div>
                        `);
                    }
                });
                
                // Hiển thị thông báo thành công
                showSuccess('Đã ẩn đơn hàng khỏi danh sách');
            } else {
                showError('Không thể ẩn đơn hàng: ' + (response.error || 'Lỗi không xác định'));
            }
        },
        error: function(xhr) {
            const errorMsg = xhr.responseJSON?.error || 'Lỗi kết nối server';
            showError('Không thể ẩn đơn hàng: ' + errorMsg);
        }
    });
}

function showAddOrderModal() {
    $('#addOrderModal').css('display', 'block');
}

function closeModal() {
    $('#addOrderModal').css('display', 'none');
    $('#uploadForm')[0].reset();
    $('#uploadStatus').hide().removeClass('success error');
    $('#uploadProgress').hide().empty();
}

function closeDetailModal() {
    $('#orderDetailModal').css('display', 'none');
}

function uploadPDF() {
    const fileInput = $('#pdfFile')[0];
    if (!fileInput.files.length) {
        alert('Vui lòng chọn file PDF');
        return;
    }
    
    const files = Array.from(fileInput.files);
    const totalFiles = files.length;
    
    // Nếu chỉ có 1 file, upload như cũ
    if (totalFiles === 1) {
        uploadSingleFile(files[0]);
        return;
    }
    
    // Upload nhiều file
    uploadMultipleFiles(files);
}

function uploadSingleFile(file) {
    const formData = new FormData();
    formData.append('pdf', file);
    
    $('#uploadStatus').html('<i class="fas fa-spinner fa-spin"></i> Đang phân tích PDF...')
        .removeClass('error').addClass('success').show();
    $('#uploadProgress').hide();
    
    fetch('/api/upload-pdf', {
        method: 'POST',
        body: formData
    })
    .then(response => {
        return response.json().then(data => {
            if (response.ok && data.success) {
                $('#uploadStatus').html('<i class="fas fa-check"></i> ' + data.message)
                    .removeClass('error').addClass('success');
                
                // Tự động reload danh sách đơn hàng ngay lập tức
                loadOrders();
                
                setTimeout(() => {
                    closeModal();
                }, 1500);
            } else {
                // Hiển thị lỗi chi tiết, đặc biệt là lỗi Order No trùng
                const errorMsg = data.error || 'Có lỗi xảy ra khi upload file';
                $('#uploadStatus').html(`<i class="fas fa-exclamation-triangle"></i> ${errorMsg}`)
                    .removeClass('success').addClass('error');
                
                // Nếu là lỗi Order No trùng, highlight và không đóng modal
                if (errorMsg.includes('đã tồn tại')) {
                    $('#uploadStatus').css({
                        'background-color': '#fff3cd',
                        'border-left': '4px solid #ffc107',
                        'padding': '15px',
                        'border-radius': '5px'
                    });
                }
            }
        });
    })
    .catch(error => {
        $('#uploadStatus').html('<i class="fas fa-times"></i> Lỗi: ' + error.message)
            .removeClass('success').addClass('error');
    });
}

function uploadMultipleFiles(files) {
    const totalFiles = files.length;
    let completed = 0;
    let successCount = 0;
    let errorCount = 0;
    const results = [];
    
    // Ẩn status cũ, hiển thị progress
    $('#uploadStatus').hide();
    $('#uploadProgress').show().html(`
        <h4><i class="fas fa-upload"></i> Đang xử lý ${totalFiles} file PDF...</h4>
        <div id="filesProgress"></div>
    `);
    
    const progressContainer = $('#filesProgress');
    
    // Tạo progress bar cho từng file
    files.forEach((file, index) => {
        const fileId = `file-${index}`;
        progressContainer.append(`
            <div class="file-progress-item" id="${fileId}">
                <div class="file-progress-header">
                    <span class="file-name"><i class="fas fa-file-pdf"></i> ${file.name}</span>
                    <span class="file-status" id="${fileId}-status">Đang chờ...</span>
                </div>
                <div class="progress-bar">
                    <div class="progress-fill" id="${fileId}-bar" style="width: 0%"></div>
                </div>
            </div>
        `);
    });
    
    // Upload từng file
    files.forEach((file, index) => {
        const fileId = `file-${index}`;
        const formData = new FormData();
        formData.append('pdf', file);
        
        // Cập nhật status
        $(`#${fileId}-status`).html('<i class="fas fa-spinner fa-spin"></i> Đang xử lý...');
        $(`#${fileId}-bar`).css('width', '30%');
        
        fetch('/api/upload-pdf', {
            method: 'POST',
            body: formData
        })
        .then(response => {
            return response.json().then(data => {
                completed++;
                
                if (response.ok && data.success) {
                    successCount++;
                    $(`#${fileId}-status`).html('<i class="fas fa-check text-success"></i> Thành công');
                    $(`#${fileId}-bar`).css('width', '100%').addClass('success');
                    results.push({file: file.name, success: true, message: data.message});
                } else {
                    errorCount++;
                    const errorMsg = data.error || 'Lỗi không xác định';
                    // Highlight lỗi Order No trùng
                    if (errorMsg.includes('đã tồn tại')) {
                        $(`#${fileId}-status`).html('<i class="fas fa-exclamation-triangle text-error"></i> Order No trùng');
                        $(`#${fileId}`).css({
                            'background-color': '#fff3cd',
                            'border-left': '3px solid #ffc107'
                        });
                    } else {
                        $(`#${fileId}-status`).html('<i class="fas fa-times text-error"></i> ' + errorMsg);
                    }
                    $(`#${fileId}-bar`).css('width', '100%').addClass('error');
                    results.push({file: file.name, success: false, error: errorMsg});
                }
                
                // Kiểm tra xem đã xong tất cả chưa
                if (completed === totalFiles) {
                    // Tự động reload danh sách nếu có file thành công
                    if (successCount > 0) {
                        loadOrders();
                    }
                    showUploadSummary(totalFiles, successCount, errorCount, results);
                }
            });
        })
        .catch(error => {
            completed++;
            errorCount++;
            $(`#${fileId}-status`).html('<i class="fas fa-times text-error"></i> Lỗi: ' + error.message);
            $(`#${fileId}-bar`).css('width', '100%').addClass('error');
            results.push({file: file.name, success: false, error: error.message});
            
            if (completed === totalFiles) {
                // Tự động reload danh sách nếu có file thành công
                if (successCount > 0) {
                    loadOrders();
                }
                showUploadSummary(totalFiles, successCount, errorCount, results);
            }
        });
    });
}

function showUploadSummary(total, success, error, results) {
    const summaryHtml = `
        <div class="upload-summary">
            <h4><i class="fas fa-info-circle"></i> Kết quả upload</h4>
            <div class="summary-stats">
                <div class="stat-item success">
                    <i class="fas fa-check-circle"></i> Thành công: ${success}/${total}
                </div>
                <div class="stat-item ${error > 0 ? 'error' : ''}">
                    <i class="fas fa-times-circle"></i> Lỗi: ${error}/${total}
                </div>
            </div>
            ${error > 0 ? `
                <div class="error-details">
                    <strong>Chi tiết lỗi:</strong>
                    <ul>
                        ${results.filter(r => !r.success).map(r => 
                            `<li>${r.file}: ${r.error}</li>`
                        ).join('')}
                    </ul>
                </div>
            ` : ''}
            <div class="summary-actions">
                <button class="btn btn-primary" onclick="closeModal();">
                    <i class="fas fa-check"></i> Đóng
                </button>
            </div>
        </div>
    `;
    
    $('#uploadProgress').append(summaryHtml);
}

function formatCurrency(amount) {
    if (!amount) return '0 đ';
    return new Intl.NumberFormat('vi-VN', {
        style: 'currency',
        currency: 'VND'
    }).format(amount);
}

function showError(message) {
    $('#ordersList').html(`
        <div class="empty-state">
            <i class="fas fa-exclamation-triangle"></i>
            <h3>Lỗi</h3>
            <p>${message}</p>
        </div>
    `);
}

function showSuccess(message) {
    // Hiển thị thông báo thành công tạm thời
    const successMsg = $(`
        <div class="success-message" style="
            position: fixed;
            top: 20px;
            right: 20px;
            background: #4caf50;
            color: white;
            padding: 15px 20px;
            border-radius: 5px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.2);
            z-index: 10000;
            animation: slideIn 0.3s ease;
        ">
            <i class="fas fa-check-circle"></i> ${message}
        </div>
    `);
    $('body').append(successMsg);
    
    // Tự động ẩn sau 3 giây
    setTimeout(function() {
        successMsg.fadeOut(300, function() {
            $(this).remove();
        });
    }, 3000);
}

function updateSelectedCount() {
    const selected = $('.order-checkbox-input:checked').length;
    $('#selectedCount').text(selected);
    
    // Hiển thị/ẩn nút "Ẩn đã chọn" và "Chọn tất cả"
    if (selected > 0 || $('.order-checkbox-input').length > 0) {
        $('#hideSelectedBtn').show();
        $('#selectAllBtn').show();
    } else {
        $('#hideSelectedBtn').hide();
        $('#selectAllBtn').hide();
    }
}

function toggleSelectAll() {
    const allChecked = $('.order-checkbox-input:checked').length === $('.order-checkbox-input').length;
    
    if (allChecked) {
        // Bỏ chọn tất cả
        $('.order-checkbox-input').prop('checked', false);
        $('#selectAllBtn').html('<i class="fas fa-check-square"></i> Chọn tất cả');
    } else {
        // Chọn tất cả
        $('.order-checkbox-input').prop('checked', true);
        $('#selectAllBtn').html('<i class="fas fa-square"></i> Bỏ chọn tất cả');
    }
    
    updateSelectedCount();
}

function hideSelectedOrders() {
    const selectedCheckboxes = $('.order-checkbox-input:checked');
    const selectedOrders = [];
    
    selectedCheckboxes.each(function() {
        const orderNo = $(this).val();
        const storeId = $(this).data('store-id');
        selectedOrders.push({
            order_no: orderNo,
            store_id: storeId || null
        });
    });
    
    if (selectedOrders.length === 0) {
        showError('Vui lòng chọn ít nhất một đơn hàng để ẩn');
        return;
    }
    
    if (!confirm(`Bạn có chắc muốn ẩn ${selectedOrders.length} đơn hàng đã chọn khỏi danh sách?\n\nLưu ý: Đơn hàng vẫn được lưu trong database, chỉ ẩn khỏi giao diện.`)) {
        return;
    }
    
    // Gọi API để ẩn hàng loạt
    $.ajax({
        url: '/api/orders/batch-hide',
        method: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({ orders: selectedOrders }),
        success: function(response) {
            if (response.success) {
                // Xóa các đơn hàng đã ẩn khỏi giao diện
                selectedCheckboxes.each(function() {
                    const orderNo = $(this).val();
                    $(`.order-card[data-order-no="${orderNo}"]`).fadeOut(300, function() {
                        $(this).remove();
                        updateSelectedCount();
                        
                        // Kiểm tra xem còn đơn hàng nào không
                        if ($('.order-card').length === 0) {
                            $('#ordersList').html(`
                                <div class="empty-state">
                                    <i class="fas fa-inbox"></i>
                                    <h3>Không có đơn hàng nào hiển thị</h3>
                                    <p>Đã ẩn tất cả đơn hàng khỏi danh sách</p>
                                </div>
                            `);
                            $('#hideSelectedBtn').hide();
                            $('#selectAllBtn').hide();
                        }
                    });
                });
                
                showSuccess(`Đã ẩn ${response.success_count || selectedOrders.length} đơn hàng khỏi danh sách`);
            } else {
                showError('Không thể ẩn đơn hàng: ' + (response.error || 'Lỗi không xác định'));
            }
        },
        error: function(xhr) {
            const errorMsg = xhr.responseJSON?.error || 'Lỗi kết nối server';
            showError('Không thể ẩn đơn hàng: ' + errorMsg);
        }
    });
}

// Đóng modal khi click bên ngoài
window.onclick = function(event) {
    const addModal = document.getElementById('addOrderModal');
    const detailModal = document.getElementById('orderDetailModal');
    if (event.target == addModal) {
        closeModal();
    }
    if (event.target == detailModal) {
        closeDetailModal();
    }
}

