# Chegirmalar va promokodlar
from django.db import models

from core.models.base.asosiy import DiscountValueType, TimestampedModel, TimestampedUpdatedModel
from core.models.order.buyurtmalar import Order, OrderItem
from core.models.catalog.katalog import Brand, Category, Product


class SellerDiscount(TimestampedUpdatedModel):
    """
    Sotuvchi mahsulot, kategoriya yoki brendga beradigan chegirma.
    Foizli (%) va belgilangan summali (UZS) chegirmalarni qo'llab-quvvatlaydi.
    """
    name = models.CharField("Aksiya nomi", max_length=255)
    discount_type = models.CharField(
        "Chegirma turi",
        max_length=16,
        choices=DiscountValueType.choices,
        default=DiscountValueType.PERCENT
    )
    value = models.DecimalField(
        "Chegirma qiymati",
        max_digits=14,
        decimal_places=2,
        help_text="Foiz bo'lsa — 1 dan 100 gacha. Summa bo'lsa — so'mda (UZS)."
    )
    max_discount_amount = models.DecimalField(
        "Chegirmaning eng katta summasi (UZS)",
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Foizli chegirma belgilangan so'm chegarasidan oshib ketmasligi uchun."
    )

    product = models.ForeignKey(Product, null=True, blank=True, on_delete=models.CASCADE,
                                related_name="seller_discounts")
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.CASCADE,
                                 related_name="seller_discounts")
    brand = models.ForeignKey(Brand, null=True, blank=True, on_delete=models.CASCADE, related_name="seller_discounts")

    starts_at = models.DateTimeField("Boshlanish sanasi")
    ends_at = models.DateTimeField("Tugash sanasi", null=True, blank=True)
    is_active = models.BooleanField("Faol", default=True)

    class Meta:
        verbose_name = "Sotuvchi chegirmasi"
        verbose_name_plural = "Sotuvchi chegirmalari"

    def calculate_discount(self, base_price):
        """Sotuvchi chegirmasining yakuniy summasini so'mda hisoblaydi."""
        if not self.is_active:
            return 0

        if self.discount_type == DiscountValueType.FIXED:
            return min(self.value, base_price)
        else:
            calculated = (base_price * self.value) / 100
            if self.max_discount_amount:
                calculated = min(calculated, self.max_discount_amount)
            return min(calculated, base_price)


class PlatformPromoCode(TimestampedUpdatedModel):
    """
    Platforma (sayt) promokodi.
    Foizli yoki belgilangan summali (UZS) bo'lishi mumkin.
    """
    code = models.CharField("Promokod", max_length=50, unique=True)
    discount_type = models.CharField(
        "Chegirma turi",
        max_length=16,
        choices=DiscountValueType.choices,
        default=DiscountValueType.PERCENT
    )
    value = models.DecimalField(
        "Chegirma miqdori",
        max_digits=14,
        decimal_places=2,
        help_text="Foiz (1-100) yoki so'mdagi belgilangan summa."
    )
    max_discount_amount = models.DecimalField(
        "Eng katta chegirma, so'mda (% uchun)",
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True
    )
    min_order_total = models.DecimalField(
        "Buyurtmaning eng kam summasi (UZS)",
        max_digits=14,
        decimal_places=2,
        default=0
    )

    max_uses = models.PositiveIntegerField("Jami qo'llanishlar soni", null=True, blank=True)
    used_count = models.PositiveIntegerField("Necha marta ishlatilgan", default=0)
    per_user_limit = models.PositiveIntegerField("Bir foydalanuvchi uchun limit", default=1)

    allow_with_seller_discount = models.BooleanField(
        "Sotuvchi chegirmasi ustidan qo'llash",
        default=True,
        help_text="False bo'lsa, promokod faqat sotuvchi chegirmasi yo'q mahsulotlarga qo'llanadi."
    )

    valid_from = models.DateTimeField("Amal qilish boshlanishi", null=True, blank=True)
    valid_to = models.DateTimeField("Amal qilish tugashi", null=True, blank=True)
    is_active = models.BooleanField("Faol", default=True)

    class Meta:
        verbose_name = "Platforma promokodi"
        verbose_name_plural = "Platforma promokodlari"


class DiscountProtectionPolicy(TimestampedUpdatedModel):
    """
    Chegirmalarni hisoblash va ularning ortiqcha ustma-ust tushishidan himoya qoidalari.
    """
    name = models.CharField("Qoida nomi", max_length=100, default="Standart chegirma himoyasi")
    max_combined_discount_percent = models.DecimalField(
        "Chegirmalarning eng katta umumiy foizi",
        max_digits=5,
        decimal_places=2,
        default=70.00,
        help_text="Umumiy chegirma (sotuvchi + promokod) dastlabki narxning shu foizidan oshmasligi kerak."
    )
    min_price_margin_percent = models.DecimalField(
        "Chegirmalardan keyingi eng kam narx (chakana narxning %)",
        max_digits=5,
        decimal_places=2,
        default=30.00,
        help_text="Barcha chegirmalardan keyingi narx asl narxning 30% idan past bo'lmasligi kerak."
    )
    apply_promo_on_discounted_price = models.BooleanField(
        "Promokodni sotuvchi chegirmasidan keyingi narxdan hisoblash",
        default=True,
        help_text="True = ketma-ket hisoblash (avval sotuvchi chegirmasi, keyin qolgan summaga promokod)."
    )
    is_active = models.BooleanField("Faol qoida", default=True)

    class Meta:
        verbose_name = "Chegirma himoyasi qoidasi"
        verbose_name_plural = "Chegirma himoyasi qoidalari"


class AppliedOrderDiscount(TimestampedModel):
    """
    Buyurtmada qo'llangan barcha chegirmalarning batafsil yozuvi.
    """

    class DiscountSource(models.TextChoices):
        SELLER = "seller", "Sotuvchi chegirmasi"
        PLATFORM_PROMO = "platform_promo", "Platforma promokodi"

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="applied_discounts")
    order_item = models.ForeignKey(OrderItem, null=True, blank=True, on_delete=models.CASCADE,
                                   related_name="applied_discounts")

    source_type = models.CharField("Chegirma manbai", max_length=20, choices=DiscountSource.choices)
    seller_discount = models.ForeignKey(SellerDiscount, null=True, blank=True, on_delete=models.SET_NULL)
    promo_code = models.ForeignKey(PlatformPromoCode, null=True, blank=True, on_delete=models.SET_NULL)

    discount_amount = models.DecimalField("Qo'llangan chegirma summasi (UZS)", max_digits=14, decimal_places=2)
    note = models.CharField("Izoh / hisob-kitob jurnali", max_length=255, blank=True)

    class Meta:
        verbose_name = "Buyurtmadagi qo'llangan chegirma"
        verbose_name_plural = "Buyurtmalardagi qo'llangan chegirmalar"
