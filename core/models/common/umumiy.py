# Umumiy: bildirishnomalar, bannerlar, sozlamalar, audit
from django.db import models

from core.models.base.asosiy import TimestampedModel
from core.models.catalog.katalog import ProductVariant
from core.models.profile.profil import User


class Notification(TimestampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    type = models.CharField(max_length=50, help_text="order_status, promo, stock_back, price_drop")
    title = models.CharField(max_length=255)
    body = models.TextField(blank=True)
    payload = models.JSONField(null=True, blank=True)
    channel = models.CharField(max_length=20, blank=True, help_text="sms, telegram, email, push")
    is_read = models.BooleanField(default=False)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["user", "is_read"])]


class StockSubscription(TimestampedModel):
    """Mahsulot omborda paydo bo'lganda xabar berish."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="stock_subscriptions")
    variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE, related_name="stock_subscriptions")
    notified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("user", "variant")


class Banner(models.Model):
    title = models.CharField(max_length=255, blank=True)
    image_url = models.URLField(max_length=500)
    link_url = models.URLField(max_length=500, blank=True)
    position = models.CharField(max_length=50, blank=True, help_text="home_top, home_middle, category")
    sort_order = models.IntegerField(default=0)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)


class Setting(models.Model):
    key = models.CharField(max_length=100, primary_key=True)
    value = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="updated_settings"
    )


class AuditLog(models.Model):
    user = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="audit_logs"
    )
    action = models.CharField(max_length=100)
    entity_type = models.CharField(max_length=50, blank=True)
    entity_id = models.PositiveIntegerField(null=True, blank=True)
    diff = models.JSONField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["entity_type", "entity_id"]),
            models.Index(fields=["created_at"]),
        ]
