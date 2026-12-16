from django.urls import path
from .admin_views import (
    AdminDeliveryAssignView, AdminDeliveryListView, AdminNotificationView,
    AdminOrderListView, AdminOrderStatusView, AdminOverviewView,
    AdminPaymentListView, AdminProductListView, AdminProductStatusView,
    AdminReportsView, AdminUserListView, AdminUserStatusView, AdminUserCreateView,
    AdminCategoryListView, AdminCategoryDetailView, AdminProductManageView, AdminProductDetailView, AdminUserDetailView,
)
from .views import SellerDashboardView

urlpatterns = [
    # Seller-facing dashboard
    path("", SellerDashboardView.as_view(), name="seller-dashboard"),

    # Super Admin APIs (staff/superuser or role=admin)
    path("admin/overview/", AdminOverviewView.as_view(), name="admin-overview"),
    path("admin/users/", AdminUserListView.as_view(), name="admin-users"),
    path("admin/users/create/", AdminUserCreateView.as_view(), name="admin-user-create"),
    path("admin/users/<int:pk>/", AdminUserDetailView.as_view(), name="admin-user-detail"),
    path("admin/users/<int:pk>/status/", AdminUserStatusView.as_view(), name="admin-user-status"),
    path("admin/products/", AdminProductListView.as_view(), name="admin-products"),
    path("admin/products/manage/", AdminProductManageView.as_view(), name="admin-product-create"),
    path("admin/products/<int:pk>/", AdminProductDetailView.as_view(), name="admin-product-detail"),
    path("admin/categories/", AdminCategoryListView.as_view(), name="admin-categories"),
    path("admin/categories/<int:pk>/", AdminCategoryDetailView.as_view(), name="admin-category-detail"),
    path("admin/products/<int:pk>/status/", AdminProductStatusView.as_view(), name="admin-product-status"),
    path("admin/orders/", AdminOrderListView.as_view(), name="admin-orders"),
    path("admin/orders/<int:pk>/status/", AdminOrderStatusView.as_view(), name="admin-order-status"),
    path("admin/payments/", AdminPaymentListView.as_view(), name="admin-payments"),
    path("admin/deliveries/", AdminDeliveryListView.as_view(), name="admin-deliveries"),
    path("admin/deliveries/assign/", AdminDeliveryAssignView.as_view(), name="admin-delivery-assign"),
    path("admin/notifications/", AdminNotificationView.as_view(), name="admin-notifications"),
    path("admin/reports/", AdminReportsView.as_view(), name="admin-reports"),
]
