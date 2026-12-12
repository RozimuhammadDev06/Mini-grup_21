# Chegirmalar va promokodlar
from django.contrib import admin

from core.models import PlatformPromoCode, SellerDiscount


@admin.register(SellerDiscount)
class SellerDiscountAdmin(admin.ModelAdmin):
    list_display = ("name", "discount_type", "value", "starts_at", "ends_at", "is_active")
    list_filter = ("discount_type", "is_active")
    search_fields = ("name",)


@admin.register(PlatformPromoCode)
class PlatformPromoCodeAdmin(admin.ModelAdmin):
    list_display = ("code", "discount_type", "value", "used_count", "max_uses", "valid_to", "is_active")
    list_filter = ("discount_type", "is_active")
    search_fields = ("code",)
