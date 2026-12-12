# 5.3 Buyurtmalar, to'lovlar, yetkazish, qaytarish
from django.db import models

from core.models.base.asosiy import CustomerType, DeliveryMethod, OrderStatus, PaymentMethod, PaymentStatus, ReturnStatus, TimestampedModel, TimestampedUpdatedModel
from core.models.catalog.katalog import ProductVariant
from core.models.address.manzillar import Address
from core.models.profile.profil import Company, User


class DeliveryZone(models.Model):
    region = models.CharField(max_length=100)
    city = models.CharField(max_length=100, blank=True)
    base_fee = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    free_from_total = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    delivery_method = models.CharField(max_length=20, choices=DeliveryMethod.choices)
    is_active = models.BooleanField(default=True)


class Order(TimestampedUpdatedModel):
    order_number = models.CharField(max_length=20, unique=True, help_text="Masalan: ZK-000123")
    user = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="orders"
    )
    company = models.ForeignKey(
        Company, null=True, blank=True, on_delete=models.SET_NULL, related_name="orders"
    )
    guest_name = models.CharField(max_length=255, blank=True)
    guest_phone = models.CharField(max_length=20, blank=True)
    customer_type = models.CharField(max_length=16, choices=CustomerType.choices, default=CustomerType.RETAIL)
    status = models.CharField(max_length=20, choices=OrderStatus.choices, default=OrderStatus.NEW)
    subtotal = models.DecimalField(max_digits=14, decimal_places=2)
    discount_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    delivery_fee = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=14, decimal_places=2)
    promo_code = models.ForeignKey(
        "PlatformPromoCode", null=True, blank=True, on_delete=models.SET_NULL, related_name="orders"
    )
    delivery_method = models.CharField(max_length=20, choices=DeliveryMethod.choices)
    delivery_address = models.ForeignKey(
        Address, null=True, blank=True, on_delete=models.SET_NULL, related_name="orders"
    )
    delivery_address_snapshot = models.JSONField("Buyurtma paytidagi manzil", null=True, blank=True)
    delivery_date = models.DateField(null=True, blank=True)
    delivery_time_slot = models.CharField(max_length=50, blank=True)
    customer_comment = models.TextField(blank=True)
    manager = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="managed_orders"
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        return self.order_number


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey(
        ProductVariant, null=True, on_delete=models.SET_NULL, related_name="order_items"
    )
    product_name_snapshot = models.CharField(max_length=255)
    sku_snapshot = models.CharField(max_length=64)
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)
    discount_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    line_total = models.DecimalField(max_digits=14, decimal_places=2)


class OrderStatusHistory(TimestampedModel):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="status_history")
    from_status = models.CharField(max_length=20, choices=OrderStatus.choices, blank=True)
    to_status = models.CharField(max_length=20, choices=OrderStatus.choices)
    changed_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="order_status_changes"
    )
    comment = models.TextField(blank=True)


class Payment(TimestampedModel):
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="payments")
    method = models.CharField(max_length=20, choices=PaymentMethod.choices)
    status = models.CharField(max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.PENDING)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=3, default="UZS")
    provider_transaction_id = models.CharField(max_length=255, unique=True, null=True, blank=True)
    provider_payload = models.JSONField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)


class Invoice(TimestampedModel):
    order = models.OneToOneField(Order, on_delete=models.PROTECT, related_name="invoice")
    invoice_number = models.CharField(max_length=50, unique=True)
    company = models.ForeignKey(
        Company, null=True, blank=True, on_delete=models.SET_NULL, related_name="invoices"
    )
    total = models.DecimalField(max_digits=14, decimal_places=2)
    due_date = models.DateField(null=True, blank=True)
    is_paid = models.BooleanField(default=False)
    pdf_url = models.URLField(max_length=500, blank=True)


class Shipment(TimestampedModel):
    class Status(models.TextChoices):
        PLANNED = "planned", "Rejalashtirilgan"
        IN_TRANSIT = "in_transit", "Yo'lda"
        DELIVERED = "delivered", "Yetkazildi"
        FAILED = "failed", "Yetkazilmadi"

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="shipments")
    courier = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="shipments"
    )
    vehicle_number = models.CharField(max_length=20, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PLANNED)
    planned_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    recipient_name = models.CharField(max_length=255, blank=True)
    recipient_signature_url = models.URLField(max_length=500, blank=True)


class Return(TimestampedUpdatedModel):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="returns")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="returns")
    status = models.CharField(max_length=20, choices=ReturnStatus.choices, default=ReturnStatus.REQUESTED)
    reason = models.TextField(blank=True)
    refund_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)


class ReturnItem(models.Model):
    return_request = models.ForeignKey(Return, on_delete=models.CASCADE, related_name="items")
    order_item = models.ForeignKey(OrderItem, on_delete=models.PROTECT, related_name="return_items")
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    condition = models.CharField(max_length=50, blank=True, help_text="new, opened, damaged")
