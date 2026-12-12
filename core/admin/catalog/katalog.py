# Katalog, narxlar, ombor
from django.contrib import admin

from core.models import Category, Product, ProductImage, ProductVariant, Stock


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name_ru", "name_uz", "parent", "sort_order", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name_ru", "name_uz", "slug")
    prepopulated_fields = {"slug": ("name_ru",)}


class ProductVariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 0


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 0


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name_ru", "sku", "category", "brand", "is_hit", "is_new", "is_active")
    list_filter = ("is_active", "is_hit", "is_new", "category", "brand")
    search_fields = ("name_ru", "name_uz", "sku", "barcode")
    prepopulated_fields = {"slug": ("name_ru",)}
    inlines = [ProductVariantInline, ProductImageInline]


@admin.register(Stock)
class StockAdmin(admin.ModelAdmin):
    list_display = ("variant", "warehouse", "quantity", "reserved_quantity", "low_stock_threshold")
    list_filter = ("warehouse",)
    search_fields = ("variant__sku", "variant__product__name_ru")
