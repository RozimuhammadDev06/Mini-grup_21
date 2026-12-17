# 5.4 Wishlist, savat va mahsulotlarni solishtirish
from django.db import models

from core.models.base.asosiy import CustomerType, TimestampedUpdatedModel
from core.models.catalog.katalog import Product, ProductVariant
from core.models.profile.profil import User


class Cart(TimestampedUpdatedModel):
    user = models.OneToOneField(
        User, null=True, blank=True, on_delete=models.CASCADE, related_name="cart"
    )
    session_id = models.CharField(max_length=64, unique=True, null=True, blank=True)
    customer_type = models.CharField(max_length=16, choices=CustomerType.choices, default=CustomerType.RETAIL)


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE, related_name="cart_items")
    quantity = models.DecimalField(max_digits=12, decimal_places=3, default=1)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("cart", "variant")


class WishlistItem(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="wishlist")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="wishlisted_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "product")


class ComparisonItem(models.Model):
    """Foydalanuvchi solishtirish uchun tanlagan mahsulot (3.5 Product Comparison)."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="comparison_items")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="compared_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "product")
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.user} — {self.product}"
