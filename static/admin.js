// Admin JavaScript
const ORDERS_PER_PAGE = 30;
let allOrdersData = [];
let currentOrdersPage = 1;
const selectedOrders = new Map();

// ============================================
// LOGIN
// ============================================
$(document).ready(function() {
    // Check if on login page
    if ($('.login-page').length > 0) {
        $('#loginForm').on('submit', function(e) {
            e.preventDefault();
            
            const username = $('#username').val();
            const password = $('#password').val();
            
            $.ajax({
                url: '/admin/login',
                method: 'POST',
                contentType: 'application/json',
                data: JSON.stringify({ username, password }),
                success: function(response) {
                    if (response.success) {
                        window.location.href = '/admin/dashboard';
                    }
                },
                error: function(xhr) {
                    const error = xhr.responseJSON?.error || 'Đăng nhập thất bại';
                    $('#errorMessage').text(error).show();
                }
            });
        });
    }
    
    // Dashboard và các trang admin
    if ($('.main-content').length > 0) {
        loadUserInfo();
        
        // Chỉ load stats và orders nếu ở dashboard
        if (window.location.pathname.includes('/admin/dashboard') || window.location.pathname === '/admin' || window.location.pathname === '/admin/') {
            if ($('#bulkDeleteOrders').length) {
                $('#bulkDeleteOrders').on('click', bulkDeleteOrders);
                updateBulkDeleteState();
            }
            if ($('#selectAllOrders').length) {
                $('#selectAllOrders').on('change', function() {
                    handleSelectAllOrders($(this).is(':checked'));
                });
            }
            loadStats();
            loadOrders();
            
            // Store filter change
            $('#storeFilter').on('change', function() {
                loadOrders();
            });
            
            // Order No filter
            $('#orderNoFilter').on('input', function() {
                const orderNo = $(this).val().trim();
                if (orderNo.length > 0) {
                    $('#clearOrderNoFilter').show();
                } else {
                    $('#clearOrderNoFilter').hide();
                }
                // Debounce: chỉ tìm kiếm sau khi người dùng ngừng gõ 500ms
                clearTimeout(window.orderNoFilterTimeout);
                window.orderNoFilterTimeout = setTimeout(function() {
                    loadOrders();
                }, 500);
            });
            
            // Clear Order No filter
            $('#clearOrderNoFilter').on('click', function() {
                $('#orderNoFilter').val('');
                $(this).hide();
                loadOrders();
            });

            if ($('#ordersPagination').length) {
                $('#ordersPrevPage').on('click', function() {
                    if (currentOrdersPage > 1) {
                        currentOrdersPage--;
                        renderOrdersPage();
                    }
                });

                $('#ordersNextPage').on('click', function() {
                    const totalPages = Math.ceil((allOrdersData.length || 0) / ORDERS_PER_PAGE) || 1;
                    if (currentOrdersPage < totalPages) {
                        currentOrdersPage++;
                        renderOrdersPage();
                    }
                });
            }
        }
        
        // Load stores nếu ở trang stores
        if (window.location.pathname.includes('/admin/stores')) {
            loadStores();
            
            // Add store button
            $('#addStoreBtn').on('click', function() {
                openStoreModal();
            });
            
            // Store form submit
            $('#storeForm').on('submit', function(e) {
                e.preventDefault();
                saveStore();
            });
        }
        
        // Logout (chung cho tất cả trang)
        $('#logoutBtn').on('click', function() {
            $.ajax({
                url: '/admin/logout',
                method: 'POST',
                success: function() {
                    window.location.href = '/admin/login';
                }
            });
        });
    }
});

// ============================================
// LOAD USER INFO
// ============================================
function loadUserInfo() {
    $.ajax({
        url: '/admin/api/user-info',
        method: 'GET',
        success: function(response) {
            if (response.success) {
                const user = response.user;
                $('#userFullName').text(user.full_name || user.username);
                $('#userStore').text(user.store_name || 'All Stores');
                
                // Show stores nav for super admin
                if (user.role === 'super_admin') {
                    $('#storesNav').show();
                    $('#storeFilter').show();
                    loadStoresForFilter();
                }
            }
        },
        error: function() {
            window.location.href = '/admin/login';
        }
    });
}

// ============================================
// LOAD STATS
// ============================================
function loadStats() {
    $.ajax({
        url: '/admin/api/stats',
        method: 'GET',
        success: function(response) {
            if (response.success) {
                displayStats(response.data);
            }
        },
        error: function(xhr) {
            console.error('Error loading stats:', xhr);
        }
    });
}

function displayStats(stats) {
    const grid = $('#statsGrid');
    grid.empty();
    
    if (stats.length === 0) {
        grid.html('<div class="stat-card"><p>Chưa có dữ liệu</p></div>');
        return;
    }
    
    stats.forEach(stat => {
        const card = $(`
            <div class="stat-card">
                <div class="stat-icon ${getStoreClass(stat.store_code)}">
                    <i class="fas fa-store"></i>
                </div>
                <div class="stat-info">
                    <h3>${formatNumber(stat.total_orders)}</h3>
                    <p>${stat.store_name} - Đơn hàng</p>
                </div>
            </div>
        `);
        grid.append(card);
    });
    
    // Add summary cards
    const totalOrders = stats.reduce((sum, s) => sum + (s.total_orders || 0), 0);
    const totalRevenue = stats.reduce((sum, s) => sum + (s.total_revenue || 0), 0);
    const totalItems = stats.reduce((sum, s) => sum + (s.total_items || 0), 0);
    
    grid.prepend($(`
        <div class="stat-card">
            <div class="stat-icon blue">
                <i class="fas fa-shopping-cart"></i>
            </div>
            <div class="stat-info">
                <h3>${formatNumber(totalOrders)}</h3>
                <p>Tổng đơn hàng</p>
            </div>
        </div>
    `));
    
    grid.prepend($(`
        <div class="stat-card">
            <div class="stat-icon green">
                <i class="fas fa-dollar-sign"></i>
            </div>
            <div class="stat-info">
                <h3>${formatCurrency(totalRevenue)}</h3>
                <p>Tổng doanh thu</p>
            </div>
        </div>
    `));
}

// ============================================
// LOAD ORDERS
// ============================================
function loadOrders() {
    const storeId = $('#storeFilter').val();
    const orderNo = $('#orderNoFilter').val().trim();
    
    // Build URL với các filter
    let url = '/admin/api/orders?';
    const params = [];
    
    if (storeId) {
        params.push(`store_id=${storeId}`);
    }
    
    if (orderNo) {
        params.push(`order_no=${encodeURIComponent(orderNo)}`);
    }
    
    if (params.length > 0) {
        url += params.join('&');
    } else {
        url = url.slice(0, -1); // Xóa dấu ? nếu không có params
    }
    
    $.ajax({
        url: url,
        method: 'GET',
        success: function(response) {
            if (response.success) {
                selectedOrders.clear();
                updateBulkDeleteState();
                const selectAll = $('#selectAllOrders');
                if (selectAll.length) {
                    selectAll.prop('checked', false).prop('indeterminate', false);
                }
                allOrdersData = response.data || [];
                currentOrdersPage = 1;
                renderOrdersPage();
            } else {
                showOrdersError(response.error || 'Không thể tải dữ liệu');
            }
        },
        error: function(xhr) {
            console.error('Error loading orders:', xhr);
            const errorMsg = xhr.responseJSON?.error || 'Không thể tải dữ liệu';
            showOrdersError(errorMsg);
        }
    });
}

function showOrdersError(message) {
    const tbody = $('#ordersTableBody');
    tbody.html(`<tr><td colspan="9" class="text-center text-danger">${message}</td></tr>`);
    selectedOrders.clear();
    updateBulkDeleteState();
    updateOrdersPagination(0);
    const selectAll = $('#selectAllOrders');
    if (selectAll.length) {
        selectAll.prop('checked', false).prop('indeterminate', false);
    }
}

function getOrderKey(orderNo, storeId) {
    const normalizedStoreId = normalizeStoreId(storeId);
    return `${orderNo || ''}__${normalizedStoreId ?? ''}`;
}

function normalizeStoreId(storeId) {
    if (storeId === undefined || storeId === null || storeId === '' || storeId === 'null') {
        return null;
    }
    const numberValue = Number(storeId);
    return Number.isNaN(numberValue) ? storeId : numberValue;
}

function renderOrdersPage() {
    const tbody = $('#ordersTableBody');
    const orderNo = $('#orderNoFilter').val().trim();

    if (!allOrdersData || allOrdersData.length === 0) {
        let message = 'Chưa có đơn hàng nào';
        if (orderNo) {
            message = `Không tìm thấy đơn hàng với Order No: "${orderNo}"`;
        }
        tbody.html(`<tr><td colspan="9" class="text-center">${message}</td></tr>`);
        updateOrdersPagination(0);
        return;
    }

    const totalPages = Math.ceil(allOrdersData.length / ORDERS_PER_PAGE);
    if (currentOrdersPage > totalPages) {
        currentOrdersPage = totalPages;
    }

    const startIndex = (currentOrdersPage - 1) * ORDERS_PER_PAGE;
    const paginatedOrders = allOrdersData.slice(startIndex, startIndex + ORDERS_PER_PAGE);
    displayOrders(paginatedOrders, startIndex);
    updateOrdersPagination(totalPages);
}

function updateOrdersPagination(totalPages) {
    const pagination = $('#ordersPagination');
    if (!pagination.length) {
        return;
    }

    if (!totalPages || totalPages <= 1) {
        pagination.hide();
        return;
    }

    pagination.show();
    $('#ordersPageInfo').text(`Trang ${currentOrdersPage}/${totalPages}`);
    $('#ordersPrevPage').prop('disabled', currentOrdersPage === 1);
    $('#ordersNextPage').prop('disabled', currentOrdersPage === totalPages);
}

function updateSelectAllState() {
    const selectAll = $('#selectAllOrders');
    if (!selectAll.length) return;

    const checkboxes = $('#ordersTableBody .order-select');
    if (!checkboxes.length) {
        selectAll.prop('checked', false).prop('indeterminate', false);
        return;
    }

    const checkedCount = checkboxes.filter(':checked').length;
    if (checkedCount === 0) {
        selectAll.prop('checked', false).prop('indeterminate', false);
    } else if (checkedCount === checkboxes.length) {
        selectAll.prop('checked', true).prop('indeterminate', false);
    } else {
        selectAll.prop('checked', false).prop('indeterminate', true);
    }
}

function handleSelectAllOrders(isChecked) {
    const checkboxes = $('#ordersTableBody .order-select');
    checkboxes.each(function() {
        const $checkbox = $(this);
        const orderNo = $checkbox.data('order');
        const storeId = normalizeStoreId($checkbox.data('store-id'));
        const key = getOrderKey(orderNo, storeId);

        if (isChecked) {
            $checkbox.prop('checked', true);
            selectedOrders.set(key, { order_no: orderNo, store_id: storeId });
        } else {
            $checkbox.prop('checked', false);
            selectedOrders.delete(key);
        }
    });
    updateSelectAllState();
    updateBulkDeleteState();
}

function toggleOrderSelection($checkbox) {
    const orderNo = $checkbox.data('order');
    const storeId = normalizeStoreId($checkbox.data('store-id'));
    const key = getOrderKey(orderNo, storeId);

    if ($checkbox.is(':checked')) {
        selectedOrders.set(key, { order_no: orderNo, store_id: storeId });
    } else {
        selectedOrders.delete(key);
    }

    updateSelectAllState();
    updateBulkDeleteState();
}

function updateBulkDeleteState() {
    const bulkDeleteBtn = $('#bulkDeleteOrders');
    if (!bulkDeleteBtn.length) return;

    bulkDeleteBtn.prop('disabled', selectedOrders.size === 0);
}

function displayOrders(orders, startIndex = 0) {
    const tbody = $('#ordersTableBody');
    tbody.empty();
    const selectAll = $('#selectAllOrders');
    if (selectAll.length) {
        selectAll.prop('checked', false).prop('indeterminate', false);
    }

    orders.forEach((order, index) => {
        const sttValue = startIndex + index + 1;
        const key = getOrderKey(order.order_no, order.store_id);
        const isSelected = selectedOrders.has(key);
        const row = $(`
            <tr>
                <td class="select-cell">
                    <input type="checkbox" class="order-select" data-order="${order.order_no}" data-store-id="${order.store_id || ''}" ${isSelected ? 'checked' : ''}>
                </td>
                <td class="stt-cell">${sttValue}</td>
                <td><strong>${order.order_no}</strong></td>
                <td><span class="store-badge ${getStoreClass(order.store_code)}">${order.store_name || 'N/A'}</span></td>
                <td>${formatDate(order.order_date)}</td>
                <td>${order.supplier_code || 'N/A'}</td>
                <td>${order.delivered_to || 'N/A'}</td>
                <td>${formatCurrency(order.total_net_purchase_price || 0)}</td>
                <td>
                    <div class="action-buttons">
                        <button class="btn-view" onclick="viewOrder('${order.order_no}', ${order.store_id || 'null'})" title="Xem chi tiết">
                            <i class="fas fa-eye"></i> Xem
                        </button>
                        <button class="btn-edit" onclick="editOrder('${order.order_no}', ${order.store_id || 'null'})" title="Chỉnh sửa">
                            <i class="fas fa-edit"></i> Sửa
                        </button>
                        <button class="btn-delete" onclick="deleteOrder('${order.order_no}', ${order.store_id || 'null'})" title="Xóa vĩnh viễn">
                            <i class="fas fa-trash"></i> Xóa
                        </button>
                    </div>
                </td>
            </tr>
        `);
        row.find('.order-select').on('change', function() {
            toggleOrderSelection($(this));
        });
        tbody.append(row);
    });

    updateSelectAllState();
    updateBulkDeleteState();
}

function bulkDeleteOrders() {
    if (selectedOrders.size === 0) return;

    if (!confirm('Bạn có chắc muốn xóa các đơn hàng đã chọn?')) {
        return;
    }

    const bulkDeleteBtn = $('#bulkDeleteOrders');
    bulkDeleteBtn.prop('disabled', true);

    const payload = {
        orders: Array.from(selectedOrders.values())
    };

    $.ajax({
        url: '/admin/api/orders/batch-hide',
        method: 'POST',
        contentType: 'application/json',
        data: JSON.stringify(payload),
        success: function(response) {
            if (response.success) {
                alert(response.message || 'Đã xóa đơn hàng thành công');
                selectedOrders.clear();
                loadOrders();
            } else {
                alert(response.error || 'Không thể xóa đơn hàng');
                updateBulkDeleteState();
            }
        },
        error: function(xhr) {
            const error = xhr.responseJSON?.error || 'Không thể xóa đơn hàng';
            alert(error);
            updateBulkDeleteState();
        }
    });
}

// ============================================
// LOAD STORES FOR FILTER
// ============================================
function loadStoresForFilter() {
    $.ajax({
        url: '/admin/api/stores',
        method: 'GET',
        success: function(response) {
            if (response.success) {
                const filter = $('#storeFilter');
                const sortedStores = [...response.data].sort((a, b) => {
                    const aId = Number(a.id) || 0;
                    const bId = Number(b.id) || 0;
                    return aId - bId;
                });
                filter.find('option:not(:first)').remove();
                sortedStores.forEach(store => {
                    filter.append($(`<option value="${store.id}">${store.store_name}</option>`));
                });
            }
        }
    });
}

// ============================================
// VIEW ORDER DETAIL
// ============================================
function viewOrder(orderNo, storeId) {
    // Load order detail from orders data or make new API call
    const url = storeId ? `/api/orders/${orderNo}?store_id=${storeId}` : `/api/orders/${orderNo}`;
    $.ajax({
        url: url,
        method: 'GET',
        success: function(response) {
            if (response.success) {
                displayOrderModal(response.data, 'view');
            }
        }
    });
}

function editOrder(orderNo, storeId) {
    // Load order detail for editing
    const url = storeId ? `/api/orders/${orderNo}?store_id=${storeId}` : `/api/orders/${orderNo}`;
    $.ajax({
        url: url,
        method: 'GET',
        success: function(response) {
            if (response.success) {
                displayOrderModal(response.data, 'edit', storeId);
            }
        },
        error: function(xhr) {
            alert('Không thể tải thông tin đơn hàng: ' + (xhr.responseJSON?.error || 'Lỗi không xác định'));
        }
    });
}

function deleteOrder(orderNo, storeId) {
    if (!confirm(`Bạn có chắc muốn XÓA VĨNH VIỄN đơn hàng ${orderNo}?\n\nCẢNH BÁO: Hành động này không thể hoàn tác! Tất cả dữ liệu liên quan sẽ bị xóa khỏi database.`)) {
        return;
    }
    
    // Gọi API để xóa đơn hàng
    const url = storeId ? `/admin/api/orders/${orderNo}?store_id=${storeId}` : `/admin/api/orders/${orderNo}`;
    $.ajax({
        url: url,
        method: 'DELETE',
        success: function(response) {
            if (response.success) {
                alert('Đã xóa đơn hàng thành công!');
                loadOrders(); // Reload danh sách
                loadStats(); // Reload stats
            } else {
                alert('Lỗi: ' + (response.error || 'Không thể xóa đơn hàng'));
            }
        },
        error: function(xhr) {
            const errorMsg = xhr.responseJSON?.error || 'Lỗi kết nối server';
            alert('Không thể xóa đơn hàng: ' + errorMsg);
        }
    });
}

function displayOrderModal(order, mode = 'view', storeId = null) {
    const modal = $('#orderModal');
    const body = $('#orderModalBody');
    
    // Lưu mode và storeId để dùng khi save
    modal.data('mode', mode);
    modal.data('storeId', storeId);
    modal.data('orderNo', order.order_no);
    
    if (mode === 'edit') {
        // Hiển thị form chỉnh sửa
        displayEditForm(order, storeId);
        return;
    }
    
    // Hiển thị chi tiết (view mode)
    let html = `
        <div class="order-detail-section">
            <h3>Thông tin đơn hàng</h3>
            <div class="detail-row">
                <div class="detail-label">Order No:</div>
                <div class="detail-value"><strong>${order.order_no}</strong></div>
            </div>
            <div class="detail-row">
                <div class="detail-label">Ngày đặt:</div>
                <div class="detail-value">${formatDate(order.order_date)}</div>
            </div>
            <div class="detail-row">
                <div class="detail-label">Nhà cung cấp:</div>
                <div class="detail-value">${order.supplier_code || 'N/A'}</div>
            </div>
        </div>
    `;
    
    if (order.parties) {
        html += `
            <div class="order-detail-section">
                <h3>Thông tin các bên</h3>
                <div class="detail-row">
                    <div class="detail-label">Đặt bởi:</div>
                    <div class="detail-value">${order.parties.ordered_by || 'N/A'}</div>
                </div>
                <div class="detail-row">
                    <div class="detail-label">Giao đến:</div>
                    <div class="detail-value">${order.parties.delivered_to || 'N/A'}</div>
                </div>
                <div class="detail-row">
                    <div class="detail-label">Địa chỉ:</div>
                    <div class="detail-value">${order.parties.delivered_to_address || 'N/A'}</div>
                </div>
            </div>
        `;
    }
    
    if (order.items && order.items.length > 0) {
        html += `
            <div class="order-detail-section">
                <h3>Chi tiết mặt hàng (${order.items.length})</h3>
                <table class="items-table">
                    <thead>
                        <tr>
                            <th>Article</th>
                            <th>Mô tả</th>
                            <th>Số lượng</th>
                            <th>Đơn giá</th>
                            <th>Tổng giá</th>
                        </tr>
                    </thead>
                    <tbody>
        `;
        
        order.items.forEach(item => {
            html += `
                <tr>
                    <td>${item.article || 'N/A'}</td>
                    <td>${item.article_desc || 'N/A'}</td>
                    <td>${item.ou_qty || 0}</td>
                    <td>${formatCurrency(item.net_purchase_price || 0)}</td>
                    <td>${formatCurrency(item.total_net_purchase_price || 0)}</td>
                </tr>
            `;
        });
        
        html += `
                    </tbody>
                </table>
            </div>
        `;
    }
    
    if (order.summary) {
        html += `
            <div class="order-detail-section">
                <h3>Tóm tắt</h3>
                <div class="detail-row">
                    <div class="detail-label">Tổng số lượng:</div>
                    <div class="detail-value">${order.summary.total_qty || 0}</div>
                </div>
                <div class="detail-row">
                    <div class="detail-label">Tổng giá trị:</div>
                    <div class="detail-value"><strong>${formatCurrency(order.summary.total_net_purchase_price || 0)}</strong></div>
                </div>
            </div>
        `;
    }
    
    body.html(html);
    modal.show();
}

function closeOrderModal() {
    $('#orderModal').hide();
}

// Close modal when clicking outside
$(document).on('click', '.modal', function(e) {
    if ($(e.target).hasClass('modal')) {
        closeOrderModal();
    }
});

// ============================================
// UTILITY FUNCTIONS
// ============================================
function formatNumber(num) {
    return new Intl.NumberFormat('vi-VN').format(num || 0);
}

function formatCurrency(amount) {
    return new Intl.NumberFormat('vi-VN', {
        style: 'currency',
        currency: 'VND'
    }).format(amount || 0);
}

function formatDate(dateString) {
    if (!dateString) return 'N/A';
    const date = new Date(dateString);
    return date.toLocaleDateString('vi-VN', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit'
    });
}

function getStoreClass(storeCode) {
    if (!storeCode) return '';
    const code = storeCode.toLowerCase();
    if (code === 'go') return 'go';
    if (code === 'bhx') return 'bhx';
    if (code === 'emart') return 'emart';
    if (code === 'coop') return 'coop';
    if (code === 'guardian') return 'guardian';
    if (code === 'kingfoodmart' || code === 'kfm') return 'kingfoodmart';
    if (code === 'annam' || code === 'ân nam') return 'annam';
    if (code === 'megamarket' || code === 'mmvn') return 'megamarket';
    if (code === 'lotte' || code === 'lotte mart') return 'lotte';
    return '';
}

// ============================================
// STORES MANAGEMENT (chỉ super_admin)
// ============================================
function loadStores() {
    // Chỉ load nếu đang ở trang stores
    if (!window.location.pathname.includes('/admin/stores')) {
        return;
    }
    
    $.ajax({
        url: '/admin/api/stores',
        method: 'GET',
        success: function(response) {
            if (response.success) {
                displayStores(response.data);
            } else {
                $('#storesTableBody').html('<tr><td colspan="7" class="text-center text-danger">Lỗi: ' + (response.error || 'Không thể tải dữ liệu') + '</td></tr>');
            }
        },
        error: function(xhr) {
            let errorMsg = 'Không thể tải danh sách cửa hàng';
            if (xhr.status === 403) {
                errorMsg = 'Bạn không có quyền truy cập';
            } else if (xhr.responseJSON && xhr.responseJSON.error) {
                errorMsg = xhr.responseJSON.error;
            }
            $('#storesTableBody').html('<tr><td colspan="7" class="text-center text-danger">' + errorMsg + '</td></tr>');
        }
    });
}

function displayStores(stores) {
    const tbody = $('#storesTableBody');
    tbody.empty();
    
    if (stores.length === 0) {
        tbody.html('<tr><td colspan="7" class="text-center">Chưa có cửa hàng nào</td></tr>');
        return;
    }
    
    const sortedStores = [...stores].sort((a, b) => {
        const aId = Number(a.id) || 0;
        const bId = Number(b.id) || 0;
        return aId - bId;
    });
    
    sortedStores.forEach(store => {
        const statusClass = store.status === 'active' ? 'status-active' : 'status-inactive';
        const statusText = store.status === 'active' ? 'Hoạt động' : 'Tạm ngưng';
        const statusIcon = store.status === 'active' ? 'fa-check-circle' : 'fa-pause-circle';
        
        const row = $(`
            <tr>
                <td>${store.id}</td>
                <td><strong>${store.store_code}</strong></td>
                <td>${store.store_name || 'N/A'}</td>
                <td><code>${store.pdf_format || 'N/A'}</code></td>
                <td>${store.description || '-'}</td>
                <td><span class="status-badge ${statusClass}"><i class="fas ${statusIcon}"></i> ${statusText}</span></td>
                <td>
                    <div class="action-buttons">
                        <button class="btn-edit" onclick="editStore(${store.id})" title="Sửa">
                            <i class="fas fa-edit"></i>
                        </button>
                        <button class="btn-delete" onclick="deleteStore(${store.id}, '${store.store_name}')" title="Xóa">
                            <i class="fas fa-trash-alt"></i>
                        </button>
                    </div>
                </td>
            </tr>
        `);
        tbody.append(row);
    });
}

function openStoreModal(storeId = null) {
    const modal = $('#storeModal');
    const form = $('#storeForm');
    const title = $('#storeModalTitle');
    
    if (storeId) {
        title.text('Sửa cửa hàng');
        // Load store data
        $.ajax({
            url: '/admin/api/stores',
            method: 'GET',
            success: function(response) {
                if (response.success) {
                    const store = response.data.find(s => s.id === storeId);
                    if (store) {
                        $('#storeId').val(store.id);
                        $('#storeCode').val(store.store_code);
                        $('#storeName').val(store.store_name);
                        $('#pdfFormat').val(store.pdf_format);
                        $('#storeDescription').val(store.description || '');
                        $('#storeStatus').val(store.status);
                        modal.show();
                    }
                }
            }
        });
    } else {
        title.text('Thêm cửa hàng');
        form[0].reset();
        $('#storeId').val('');
        modal.show();
    }
}

function closeStoreModal() {
    $('#storeModal').hide();
    $('#storeForm')[0].reset();
    $('#storeId').val('');
}

function saveStore() {
    const formData = {
        store_code: $('#storeCode').val().trim().toUpperCase(),
        store_name: $('#storeName').val().trim(),
        pdf_format: $('#pdfFormat').val(),
        description: $('#storeDescription').val().trim(),
        status: $('#storeStatus').val()
    };
    
    const storeId = $('#storeId').val();
    const url = storeId ? `/admin/api/stores/${storeId}` : '/admin/api/stores';
    const method = storeId ? 'PUT' : 'POST';
    
    if (storeId) {
        formData.id = parseInt(storeId);
    }
    
    $.ajax({
        url: url,
        method: method,
        contentType: 'application/json',
        data: JSON.stringify(formData),
        success: function(response) {
            if (response.success) {
                alert(response.message || 'Đã lưu thành công');
                closeStoreModal();
                loadStores();
            }
        },
        error: function(xhr) {
            let errorMsg = 'Không thể lưu cửa hàng';
            if (xhr.responseJSON && xhr.responseJSON.error) {
                errorMsg = xhr.responseJSON.error;
            }
            alert('Lỗi: ' + errorMsg);
        }
    });
}

function editStore(storeId) {
    openStoreModal(storeId);
}

function deleteStore(storeId, storeName) {
    if (!confirm(`Bạn có chắc chắn muốn xóa cửa hàng "${storeName}"?\n\nLưu ý: Chỉ có thể xóa cửa hàng chưa có đơn hàng nào.`)) {
        return;
    }
    
    $.ajax({
        url: `/admin/api/stores/${storeId}`,
        method: 'DELETE',
        success: function(response) {
            if (response.success) {
                alert(response.message || 'Đã xóa cửa hàng thành công');
                loadStores();
            }
        },
        error: function(xhr) {
            let errorMsg = 'Không thể xóa cửa hàng';
            if (xhr.responseJSON && xhr.responseJSON.error) {
                errorMsg = xhr.responseJSON.error;
            }
            alert('Lỗi: ' + errorMsg);
        }
    });
}

function displayEditForm(order, storeId) {
    const modal = $('#orderModal');
    const body = $('#orderModalBody');
    
    // Format date for input
    const orderDate = order.order_date ? new Date(order.order_date).toISOString().slice(0, 16) : '';
    const deliveryDate = order.summary?.delivery_date_to_store ? new Date(order.summary.delivery_date_to_store).toISOString().slice(0, 10) : '';
    
    let html = `
        <form id="editOrderForm" onsubmit="saveOrder(event)">
            <div class="order-detail-section">
                <h3>Thông tin đơn hàng</h3>
                <div class="form-group">
                    <label>Order No:</label>
                    <input type="text" class="form-control" value="${order.order_no}" disabled>
                    <small class="form-text">Order No không thể thay đổi</small>
                </div>
                <div class="form-group">
                    <label>Ngày đặt:</label>
                    <input type="datetime-local" class="form-control" id="editOrderDate" value="${orderDate}" required>
                </div>
                <div class="form-group">
                    <label>Nhà cung cấp (Supplier Code):</label>
                    <input type="text" class="form-control" id="editSupplierCode" value="${order.supplier_code || ''}" required>
                </div>
                <div class="form-group">
                    <label>Com.Contract:</label>
                    <input type="text" class="form-control" id="editComContract" value="${order.com_contract || ''}">
                </div>
                <div class="form-group">
                    <label>Ad.Ch:</label>
                    <input type="text" class="form-control" id="editAdCh" value="${order.ad_ch || ''}">
                </div>
            </div>
    `;
    
    if (order.parties) {
        html += `
            <div class="order-detail-section">
                <h3>Thông tin các bên</h3>
                <div class="form-group">
                    <label>Đặt bởi (Ordered By):</label>
                    <input type="text" class="form-control" id="editOrderedBy" value="${order.parties.ordered_by || ''}">
                </div>
                <div class="form-group">
                    <label>Giao đến (Delivered To):</label>
                    <input type="text" class="form-control" id="editDeliveredTo" value="${order.parties.delivered_to || ''}">
                </div>
                <div class="form-group">
                    <label>Địa chỉ giao hàng:</label>
                    <textarea class="form-control" id="editDeliveredToAddress" rows="3">${order.parties.delivered_to_address || ''}</textarea>
                </div>
                <div class="form-group">
                    <label>For Store:</label>
                    <input type="text" class="form-control" id="editForStore" value="${order.parties.for_store || ''}">
                </div>
                <div class="form-group">
                    <label>By Supplier:</label>
                    <input type="text" class="form-control" id="editBySupplier" value="${order.parties.by_supplier || ''}">
                </div>
            </div>
        `;
    }
    
    if (order.summary) {
        html += `
            <div class="order-detail-section">
                <h3>Tóm tắt</h3>
                <div class="form-group">
                    <label>Ngày giao hàng:</label>
                    <input type="date" class="form-control" id="editDeliveryDate" value="${deliveryDate}">
                </div>
                <div class="form-group">
                    <label>Tổng số lượng:</label>
                    <input type="number" class="form-control" id="editTotalQty" value="${order.summary.total_qty || 0}" min="0">
                </div>
                <div class="form-group">
                    <label>Tổng giá trị:</label>
                    <input type="number" class="form-control" id="editTotalPrice" value="${order.summary.total_net_purchase_price || 0}" step="0.01" min="0">
                </div>
            </div>
        `;
    }
    
    html += `
            <div class="form-actions">
                <button type="submit" class="btn btn-primary">
                    <i class="fas fa-save"></i> Lưu thay đổi
                </button>
                <button type="button" class="btn btn-secondary" onclick="closeOrderModal()">
                    <i class="fas fa-times"></i> Hủy
                </button>
            </div>
        </form>
    `;
    
    body.html(html);
    modal.show();
}

function saveOrder(event) {
    event.preventDefault();
    
    const modal = $('#orderModal');
    const orderNo = modal.data('orderNo');
    const storeId = modal.data('storeId');
    
    // Thu thập dữ liệu từ form
    const orderData = {
        order_info: {
            order_date: $('#editOrderDate').val(),
            supplier_code: $('#editSupplierCode').val(),
            com_contract: $('#editComContract').val() || null,
            ad_ch: $('#editAdCh').val() || null
        },
        parties: {
            ordered_by: $('#editOrderedBy').val() || null,
            delivered_to: $('#editDeliveredTo').val() || null,
            delivered_to_address: $('#editDeliveredToAddress').val() || null,
            for_store: $('#editForStore').val() || null,
            by_supplier: $('#editBySupplier').val() || null
        },
        summary: {
            delivery_date_to_store: $('#editDeliveryDate').val() || null,
            total_qty: parseInt($('#editTotalQty').val()) || 0,
            total_net_purchase_price: parseFloat($('#editTotalPrice').val()) || 0
        }
    };
    
    // Gọi API để cập nhật
    const url = storeId ? `/admin/api/orders/${orderNo}?store_id=${storeId}` : `/admin/api/orders/${orderNo}`;
    $.ajax({
        url: url,
        method: 'PUT',
        contentType: 'application/json',
        data: JSON.stringify(orderData),
        success: function(response) {
            if (response.success) {
                alert('Đã cập nhật đơn hàng thành công!');
                closeOrderModal();
                loadOrders(); // Reload danh sách
                loadStats(); // Reload stats
            } else {
                alert('Lỗi: ' + (response.error || 'Không thể cập nhật đơn hàng'));
            }
        },
        error: function(xhr) {
            const errorMsg = xhr.responseJSON?.error || 'Lỗi kết nối server';
            alert('Không thể cập nhật đơn hàng: ' + errorMsg);
        }
    });
}

