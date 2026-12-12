# Asosiy: holatlar (enum) va bazaviy klasslar
from django.db import models


class UserRole(models.TextChoices):
    CUSTOMER = "customer", "Xaridor"
    WHOLESALE_CUSTOMER = "wholesale_customer", "Ulgurji xaridor"
    MANAGER = "manager", "Menejer"
    WAREHOUSE_WORKER = "warehouse_worker", "Ombor xodimi"
    ADMIN = "admin", "Administrator"


class CustomerType(models.TextChoices):
    RETAIL = "retail", "Chakana"
    WHOLESALE = "wholesale", "Ulgurji"


class OrderStatus(models.TextChoices):
    NEW = "new", "Yangi"
    CONFIRMED = "confirmed", "Tasdiqlangan"
    PACKING = "packing", "Yig'ilmoqda"
    SHIPPED = "shipped", "Jo'natilgan"
    DELIVERED = "delivered", "Yetkazildi"
    CANCELLED = "cancelled", "Bekor qilingan"
    RETURNED = "returned", "Qaytarilgan"


class PaymentStatus(models.TextChoices):
    PENDING = "pending", "To'lov kutilmoqda"
    PAID = "paid", "To'langan"
    FAILED = "failed", "Xatolik"
    REFUNDED = "refunded", "Qaytarilgan"
    PARTIALLY_REFUNDED = "partially_refunded", "Qisman qaytarilgan"


class PaymentMethod(models.TextChoices):
    CASH = "cash", "Naqd pul"
    CARD_TRANSFER = "card_transfer", "Kartaga o'tkazma"
    CLICK = "click", "Click"
    PAYME = "payme", "Payme"
    UZUM_PAY = "uzum_pay", "Uzum Pay"
    BANK_INVOICE = "bank_invoice", "Yuridik shaxs uchun hisob-faktura"


class DeliveryMethod(models.TextChoices):
    PICKUP = "pickup", "Olib ketish"
    COURIER = "courier", "Kuryer"
    COMPANY_TRUCK = "company_truck", "Kompaniya mashinasida yetkazish"


class StockMovementType(models.TextChoices):
    INCOMING = "incoming", "Kirim"
    OUTGOING = "outgoing", "Chiqim"
    RESERVATION = "reservation", "Zaxira"
    RELEASE = "release", "Zaxiradan chiqarish"
    ADJUSTMENT = "adjustment", "Tuzatish"
    RETURN_IN = "return_in", "Omborga qaytarish"


class DiscountValueType(models.TextChoices):
    PERCENT = "percent", "Foiz (%)"
    FIXED = "fixed", "Belgilangan summa (UZS)"


class ReviewStatus(models.TextChoices):
    PENDING = "pending", "Moderatsiyada"
    APPROVED = "approved", "Tasdiqlangan"
    REJECTED = "rejected", "Rad etilgan"


class ReturnStatus(models.TextChoices):
    REQUESTED = "requested", "So'ralgan"
    APPROVED = "approved", "Tasdiqlangan"
    REJECTED = "rejected", "Rad etilgan"
    RECEIVED = "received", "Omborga qabul qilingan"
    REFUNDED = "refunded", "Pul qaytarilgan"


class PriceType(models.TextChoices):
    RETAIL = "retail", "Chakana"
    WHOLESALE = "wholesale", "Ulgurji"


class TimestampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True


class TimestampedUpdatedModel(TimestampedModel):
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
