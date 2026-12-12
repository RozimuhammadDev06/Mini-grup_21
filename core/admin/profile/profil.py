# 5.1 Parol va 5.2 Profil
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from core.models import Company, CompanyMember, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ("-created_at",)
    list_display = ("username", "phone", "email", "first_name", "last_name", "role", "is_active")
    list_filter = ("role", "customer_type", "is_active", "is_phone_verified")
    search_fields = ("username", "phone", "email", "first_name", "last_name")
    readonly_fields = ("last_login", "date_joined", "created_at", "updated_at")
    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Shaxsiy ma'lumotlar", {"fields": ("first_name", "last_name", "phone", "email", "avatar_url", "language", "is_phone_verified")}),
        ("Rol", {"fields": ("role", "customer_type")}),
        ("Huquqlar", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Sanalar", {"fields": ("last_login", "date_joined", "created_at", "updated_at")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("username", "phone", "email", "role", "customer_type", "password1", "password2")}),
    )


class CompanyMemberInline(admin.TabularInline):
    model = CompanyMember
    extra = 0


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "inn", "credit_limit", "is_verified")
    list_filter = ("is_verified",)
    search_fields = ("name", "inn")
    inlines = [CompanyMemberInline]
