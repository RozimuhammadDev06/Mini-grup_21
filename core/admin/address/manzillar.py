# 5.5 Yetkazib berish manzillari
from django.contrib import admin

from core.models import Address


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ("user", "region", "city", "district", "street", "house", "is_default")
    list_filter = ("region", "city", "is_default")
    search_fields = ("user__username", "region", "city", "street")
