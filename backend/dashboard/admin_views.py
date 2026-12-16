from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Count, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from delivery.models import Delivery
from notifications.models import Notification
from orders.models import Order
from payments.models import Payment
from products.models import Category, Product

User = get_user_model()


class IsMarketplaceAdmin(IsAuthenticated):
    """Allow only Django staff/superusers or accounts explicitly assigned admin role."""

    def has_permission(self, request, view):
        user = request.user
        return bool(super().has_permission(request, view) and (
            user.is_staff or user.is_superuser or getattr(user, "role", None) == "admin"
        ))


class AdminAPIView(APIView):
    permission_classes = [IsMarketplaceAdmin]


class AdminOverviewView(AdminAPIView):
    def get(self, request):
        today = timezone.now().date()
        month_start = today.replace(day=1)
        paid = Payment.objects.filter(status="Success")
        return Response({
            "users": User.objects.count(),
            "customers": User.objects.filter(role="customer").count(),
            "sellers": User.objects.filter(role="seller").count(),
            "delivery_partners": User.objects.filter(role="delivery").count(),
            "active_sellers": User.objects.filter(role="seller", is_active=True).count(),
            "inactive_sellers": User.objects.filter(role="seller", is_active=False).count(),
            "products": Product.objects.count(),
            "available_products": Product.objects.filter(is_available=True).count(),
            "orders": Order.objects.count(),
            "pending_orders": Order.objects.filter(status="pending").count(),
            "revenue": paid.aggregate(total=Sum("amount"))["total"] or Decimal("0.00"),
            "month_revenue": paid.filter(created_at__date__gte=month_start).aggregate(total=Sum("amount"))["total"] or Decimal("0.00"),
            "payments_success": paid.count(),
            "payments_pending": Payment.objects.filter(status="Pending").count(),
            "deliveries": Delivery.objects.count(),
            "unread_notifications": Notification.objects.filter(user=request.user, is_read=False).count(),
            "recent_orders": list(Order.objects.select_related("customer").order_by("-created_at").values(
                "id", "customer__username", "total_amount", "status", "created_at"
            )[:8]),
        })


class AdminUserListView(AdminAPIView):
    def get(self, request):
        qs = User.objects.all().order_by("-date_joined")
        role = request.query_params.get("role")
        search = request.query_params.get("search")
        if role in {"customer", "seller", "delivery", "admin"}:
            qs = qs.filter(role=role)
        if search:
            qs = qs.filter(username__icontains=search) | qs.filter(email__icontains=search) | qs.filter(phone__icontains=search)
        return Response([{
            "id": u.id, "name": u.get_full_name() or u.username, "username": u.username,
            "email": u.email, "phone": u.phone, "role": u.role,
            "is_active": u.is_active, "is_verified": u.is_verified,
            "joined_at": u.date_joined,
        } for u in qs])


class AdminUserStatusView(AdminAPIView):
    def patch(self, request, pk):
        try:
            user = User.objects.get(pk=pk)
        except User.DoesNotExist:
            return Response({"detail": "User not found."}, status=404)
        if user.pk == request.user.pk:
            return Response({"detail": "You cannot deactivate your own admin account."}, status=400)
        if "is_active" not in request.data or not isinstance(request.data["is_active"], bool):
            return Response({"detail": "is_active must be true or false."}, status=400)
        user.is_active = request.data["is_active"]
        user.save(update_fields=["is_active"])
        return Response({"id": user.id, "is_active": user.is_active})


class AdminProductListView(AdminAPIView):
    def get(self, request):
        qs = Product.objects.select_related("seller", "category").order_by("-created_at")
        search = request.query_params.get("search")
        if search:
            qs = qs.filter(name__icontains=search)
        return Response([{
            "id": p.id, "name": p.name, "seller_id": p.seller_id,
            "seller": p.seller.username, "category_id": p.category_id,
            "category": p.category.name, "price": p.price, "stock": p.stock,
            "weight": p.weight, "image": request.build_absolute_uri(p.image.url) if p.image else None,
            "is_available": p.is_available, "created_at": p.created_at,
        } for p in qs])


class AdminProductStatusView(AdminAPIView):
    def patch(self, request, pk):
        try:
            product = Product.objects.get(pk=pk)
        except Product.DoesNotExist:
            return Response({"detail": "Product not found."}, status=404)
        value = request.data.get("is_available")
        if not isinstance(value, bool):
            return Response({"detail": "is_available must be true or false."}, status=400)
        product.is_available = value
        product.save(update_fields=["is_available", "updated_at"])
        return Response({"id": product.id, "is_available": product.is_available})


class AdminOrderListView(AdminAPIView):
    def get(self, request):
        qs = Order.objects.select_related("customer").prefetch_related("items__product").order_by("-created_at")
        state = request.query_params.get("status")
        search = request.query_params.get("search")
        if state:
            qs = qs.filter(status=state)
        if search:
            qs = qs.filter(customer__username__icontains=search)
        data = []
        for order in qs:
            data.append({
                "id": order.id, "customer": order.customer.get_full_name() or order.customer.username,
                "customer_email": order.customer.email, "total_amount": order.total_amount,
                "status": order.status, "created_at": order.created_at,
                "items": [{"product": item.product.name, "quantity": item.quantity, "price": item.price} for item in order.items.all()],
            })
        return Response(data)


class AdminOrderStatusView(AdminAPIView):
    def patch(self, request, pk):
        allowed = {choice[0] for choice in Order.STATUS_CHOICES}
        value = request.data.get("status")
        if value not in allowed:
            return Response({"detail": "Invalid order status.", "allowed": sorted(allowed)}, status=400)
        try:
            order = Order.objects.get(pk=pk)
        except Order.DoesNotExist:
            return Response({"detail": "Order not found."}, status=404)
        order.status = value
        order.save(update_fields=["status", "updated_at"])
        return Response({"id": order.id, "status": order.status})


class AdminPaymentListView(AdminAPIView):
    def get(self, request):
        qs = Payment.objects.select_related("user", "order").order_by("-created_at")
        return Response([{
            "id": p.id, "user": p.user.username, "user_email": p.user.email,
            "order_id": p.order_id, "amount": p.amount, "status": p.status,
            "razorpay_order_id": p.razorpay_order_id,
            "razorpay_payment_id": p.razorpay_payment_id, "created_at": p.created_at,
        } for p in qs])


class AdminDeliveryListView(AdminAPIView):
    def get(self, request):
        qs = Delivery.objects.select_related("order", "order__customer", "delivery_partner").order_by("-assigned_at")
        return Response([{
            "id": d.id, "order_id": d.order_id, "customer": d.order.customer.username,
            "delivery_partner_id": d.delivery_partner_id, "delivery_partner": d.delivery_partner.username,
            "status": d.status, "remarks": d.remarks, "assigned_at": d.assigned_at,
            "picked_up_at": d.picked_up_at, "delivered_at": d.delivered_at,
        } for d in qs])


class AdminDeliveryAssignView(AdminAPIView):
    def post(self, request):
        order_id = request.data.get("order_id")
        partner_id = request.data.get("delivery_partner_id")
        try:
            order = Order.objects.get(pk=order_id)
            partner = User.objects.get(pk=partner_id, role="delivery", is_active=True)
        except (Order.DoesNotExist, User.DoesNotExist, TypeError, ValueError):
            return Response({"detail": "A valid order and active delivery partner are required."}, status=400)
        delivery, created = Delivery.objects.update_or_create(
            order=order, defaults={"delivery_partner": partner, "status": "assigned"}
        )
        return Response({"id": delivery.id, "order_id": order.id, "delivery_partner": partner.username, "status": delivery.status},
                        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class AdminNotificationView(AdminAPIView):
    def get(self, request):
        qs = Notification.objects.select_related("user").order_by("-created_at")
        return Response([{
            "id": n.id, "user_id": n.user_id, "user": n.user.username,
            "title": n.title, "message": n.message, "notification_type": n.notification_type,
            "is_read": n.is_read, "created_at": n.created_at,
        } for n in qs[:300]])

    def post(self, request):
        title = str(request.data.get("title", "")).strip()
        message = str(request.data.get("message", "")).strip()
        kind = request.data.get("notification_type", "system")
        if not title or not message:
            return Response({"detail": "title and message are required."}, status=400)
        if kind not in {choice[0] for choice in Notification.TYPE_CHOICES}:
            return Response({"detail": "Invalid notification_type."}, status=400)
        audience = request.data.get("audience", "all")
        users = User.objects.filter(is_active=True)
        if audience in {"customer", "seller", "delivery", "admin"}:
            users = users.filter(role=audience)
        elif audience != "all":
            return Response({"detail": "Invalid audience."}, status=400)
        rows = [Notification(user=user, title=title, message=message, notification_type=kind) for user in users.iterator()]
        Notification.objects.bulk_create(rows, batch_size=500)
        return Response({"created": len(rows)}, status=201)


class AdminReportsView(AdminAPIView):
    def get(self, request):
        days = request.query_params.get("days", "30")
        try:
            days = max(1, min(int(days), 365))
        except (TypeError, ValueError):
            return Response({"detail": "days must be an integer from 1 to 365."}, status=400)
        start = timezone.now() - timedelta(days=days)
        orders = Order.objects.filter(created_at__gte=start)
        payments = Payment.objects.filter(created_at__gte=start, status="Success")
        revenue_by_day = list(payments.extra(select={"day": "date(created_at)"}).values("day").annotate(total=Sum("amount")).order_by("day"))
        orders_by_status = list(orders.values("status").annotate(count=Count("id")).order_by("status"))
        return Response({
            "period_days": days,
            "orders_count": orders.count(),
            "payments_count": payments.count(),
            "revenue": payments.aggregate(total=Sum("amount"))["total"] or Decimal("0.00"),
            "revenue_by_day": revenue_by_day,
            "orders_by_status": orders_by_status,
            "products_by_category": list(Product.objects.values("category__name").annotate(count=Count("id")).order_by("category__name")),
        })
