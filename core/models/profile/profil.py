# 5.1 Parol va 5.2 Profil: foydalanuvchi, kompaniya, tokenlar
from django.contrib.auth.models import AbstractUser
from django.db import models

from core.models.base.asosiy import CustomerType, TimestampedModel, UserRole


class User(AbstractUser):
    """Maxsus foydalanuvchi modeli. settings.py da: AUTH_USER_MODEL = 'core.User'."""

    phone = models.CharField("Telefon", max_length=20, unique=True, null=True, blank=True, help_text="Format: +998XXXXXXXXX")
    email = models.EmailField("Email", unique=True, null=True, blank=True)
    role = models.CharField(max_length=32, choices=UserRole.choices, default=UserRole.CUSTOMER)
    customer_type = models.CharField(max_length=16, choices=CustomerType.choices, default=CustomerType.RETAIL)
    avatar_url = models.URLField("Profil rasmi", max_length=500, blank=True)
    language = models.CharField(max_length=5, default="uz")
    is_phone_verified = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True)

    REQUIRED_FIELDS = []

    class Meta:
        indexes = [
            models.Index(fields=["role"]),
            models.Index(fields=["customer_type"]),
        ]

    def save(self, *args, **kwargs):
        if not self.phone:
            self.phone = None
        if not self.email:
            self.email = None
        super().save(*args, **kwargs)


class Company(TimestampedModel):
    name = models.CharField(max_length=255)
    inn = models.CharField("STIR (INN)", max_length=20, unique=True, null=True, blank=True)
    bank_account = models.CharField(max_length=50, blank=True)
    bank_name = models.CharField(max_length=255, blank=True)
    legal_address = models.TextField(blank=True)
    contact_person = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="contact_for_companies"
    )
    credit_limit = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    payment_term_days = models.PositiveIntegerField(default=0)
    is_verified = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class CompanyMember(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="company_memberships")
    position = models.CharField(max_length=100, blank=True)
    is_primary = models.BooleanField(default=False)

    class Meta:
        unique_together = ("company", "user")


class RefreshToken(TimestampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="refresh_tokens")
    token_hash = models.CharField(max_length=255)
    user_agent = models.CharField(max_length=255, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)


class OtpCode(TimestampedModel):
    phone = models.CharField(max_length=20, db_index=True)
    code_hash = models.CharField(max_length=255)
    attempts = models.PositiveIntegerField(default=0)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
