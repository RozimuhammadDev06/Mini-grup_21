# 5.3 Buyurtmalar
from django.contrib import admin

from core.models import Order, OrderItem, OrderStatusHistory, Payment


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


class OrderStatusHistoryInline(admin.TabularInline):
    model = OrderStatusHistory
    extra = 0


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("order_number", "user", "customer_type", "status", "total", "delivery_method", "created_at")
    list_filter = ("status", "customer_type", "delivery_method", "created_at")
    search_fields = ("order_number", "user__username", "user__phone", "guest_phone", "guest_name")
    inlines = [OrderItemInline, OrderStatusHistoryInline, PaymentInline]
