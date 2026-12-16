from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db.models import Count, Sum, Q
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
from products.serializers import ProductSerializer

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
            qs = qs.filter(Q(username__icontains=search) | Q(email__icontains=search) | Q(phone__icontains=search) | Q(first_name__icontains=search))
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
            return Response({"detail": "You cannot change your own account status."}, status=400)
        if (user.is_staff or user.is_superuser or user.role == "admin") and not request.user.is_superuser:
            return Response({"detail": "Only a superuser can change a privileged account."}, status=403)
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
            "category": p.category.name, "description": p.description, "price": p.price, "stock": p.stock,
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
        delivery = Delivery.objects.filter(order=order).first()
        if delivery and delivery.status in {"picked_up", "out_for_delivery", "delivered"}:
            return Response({"detail": "A delivery that is in progress or completed cannot be reassigned."}, status=409)
        if delivery:
            delivery.delivery_partner = partner
            delivery.status = "assigned"
            delivery.save(update_fields=["delivery_partner", "status"])
            created = False
        else:
            delivery = Delivery.objects.create(order=order, delivery_partner=partner, status="assigned")
            created = True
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


class AdminUserCreateView(AdminAPIView):
    def post(self, request):
        data = request.data
        role = str(data.get("role", "")).strip()
        if role not in {"customer", "seller", "delivery", "admin"}:
            return Response({"detail": "Choose a valid account role."}, status=400)
        if role == "admin" and not request.user.is_superuser:
            return Response({"detail": "Only a superuser can create administrator accounts."}, status=403)
        email = str(data.get("email", "")).strip().lower()
        first_name = str(data.get("first_name", "")).strip()
        phone = str(data.get("phone", "")).strip() or None
        password = str(data.get("password", ""))
        if not email or not first_name or len(password) < 8:
            return Response({"detail": "Name, email and a password of at least 8 characters are required."}, status=400)
        try:
            validate_email(email)
        except ValidationError:
            return Response({"detail": "Enter a valid email address."}, status=400)
        if User.objects.filter(email__iexact=email).exists():
            return Response({"detail": "An account with this email already exists."}, status=400)
        if phone and User.objects.filter(phone=phone).exists():
            return Response({"detail": "An account with this phone number already exists."}, status=400)
        user = User(
            username=email, email=email, first_name=first_name, phone=phone,
            role=role, is_active=data.get("is_active", True) is True,
            is_verified=data.get("is_verified", True) is True,
        )
        user.set_password(password)
        user.is_staff = role == "admin"
        user.save()
        return Response({
            "id": user.id, "name": user.get_full_name() or user.username,
            "username": user.username, "email": user.email, "phone": user.phone,
            "role": user.role, "is_active": user.is_active,
            "is_verified": user.is_verified, "joined_at": user.date_joined,
        }, status=201)


class AdminCategoryListView(AdminAPIView):
    def get(self, request):
        categories = Category.objects.all().order_by("name")
        return Response([{
            "id": item.id, "name": item.name,
            "image": request.build_absolute_uri(item.image.url) if item.image else None,
            "product_count": item.products.count(),
        } for item in categories])

    def post(self, request):
        name = str(request.data.get("name", "")).strip()
        if not name:
            return Response({"detail": "Category name is required."}, status=400)
        if Category.objects.filter(name__iexact=name).exists():
            return Response({"detail": "This category already exists."}, status=400)
        category = Category.objects.create(name=name, image=request.FILES.get("image"))
        return Response({
            "id": category.id, "name": category.name,
            "image": request.build_absolute_uri(category.image.url) if category.image else None,
            "product_count": 0,
        }, status=201)


class AdminCategoryDetailView(AdminAPIView):
    def patch(self, request, pk):
        try:
            category = Category.objects.get(pk=pk)
        except Category.DoesNotExist:
            return Response({"detail": "Category not found."}, status=404)
        name = str(request.data.get("name", category.name)).strip()
        if not name:
            return Response({"detail": "Category name is required."}, status=400)
        if Category.objects.filter(name__iexact=name).exclude(pk=pk).exists():
            return Response({"detail": "This category name is already in use."}, status=400)
        category.name = name
        if request.FILES.get("image"):
            category.image = request.FILES["image"]
        category.save()
        return Response({"id": category.id, "name": category.name,
                         "image": request.build_absolute_uri(category.image.url) if category.image else None,
                         "product_count": category.products.count()})

    def delete(self, request, pk):
        try:
            category = Category.objects.get(pk=pk)
        except Category.DoesNotExist:
            return Response({"detail": "Category not found."}, status=404)
        if category.products.exists():
            return Response({"detail": "Move or remove this category's products before deleting it."}, status=409)
        category.delete()
        return Response(status=204)


class AdminProductManageView(AdminAPIView):
    def post(self, request):
        serializer = ProductSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        seller = serializer.validated_data.get("seller")
        if not seller or seller.role != "seller":
            return Response({"detail": "Select a valid seller account."}, status=400)
        product = serializer.save()
        return Response(ProductSerializer(product, context={"request": request}).data, status=201)


class AdminProductDetailView(AdminAPIView):
    def patch(self, request, pk):
        try:
            product = Product.objects.get(pk=pk)
        except Product.DoesNotExist:
            return Response({"detail": "Product not found."}, status=404)
        serializer = ProductSerializer(product, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        if "seller" in serializer.validated_data and serializer.validated_data["seller"].role != "seller":
            return Response({"detail": "Select a valid seller account."}, status=400)
        product = serializer.save()
        return Response(ProductSerializer(product, context={"request": request}).data)

    def delete(self, request, pk):
        try:
            product = Product.objects.get(pk=pk)
        except Product.DoesNotExist:
            return Response({"detail": "Product not found."}, status=404)
        product.delete()
        return Response(status=204)


class AdminUserDetailView(AdminAPIView):
    def patch(self, request, pk):
        try:
            user = User.objects.get(pk=pk)
        except User.DoesNotExist:
            return Response({"detail": "User not found."}, status=404)
        if (user.is_staff or user.is_superuser or user.role == "admin") and not request.user.is_superuser:
            return Response({"detail": "Only a superuser can edit a privileged account."}, status=403)
        first_name = str(request.data.get("first_name", user.first_name)).strip()
        email = str(request.data.get("email", user.email)).strip().lower()
        phone = str(request.data.get("phone", user.phone or "")).strip() or None
        if not first_name or not email:
            return Response({"detail": "Name and email are required."}, status=400)
        try:
            validate_email(email)
        except ValidationError:
            return Response({"detail": "Enter a valid email address."}, status=400)
        if User.objects.filter(email__iexact=email).exclude(pk=pk).exists():
            return Response({"detail": "This email is already used by another account."}, status=400)
        if phone and User.objects.filter(phone=phone).exclude(pk=pk).exists():
            return Response({"detail": "This phone number is already used by another account."}, status=400)
        user.first_name = first_name
        user.email = email
        user.username = email
        user.phone = phone
        user.save(update_fields=["first_name", "email", "username", "phone", "updated_at"])
        return Response({
            "id": user.id, "name": user.get_full_name() or user.username,
            "username": user.username, "email": user.email, "phone": user.phone,
            "role": user.role, "is_active": user.is_active,
            "is_verified": user.is_verified, "joined_at": user.date_joined,
        })
