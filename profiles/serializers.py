import re
from decimal import Decimal

from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from core.models import (
    Address,
    Order,
    OrderItem,
    OrderStatusHistory,
    Payment,
    PriceType,
    Product,
    User,
    WishlistItem,
)

PHONE_RE = re.compile(r"^\+998\d{9}$")
LANGUAGES = ("uz", "ru", "en")


class PasswordChangeSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True)

    def validate_old_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Joriy parol noto'g'ri.")
        return value

    def validate(self, attrs):
        if attrs["new_password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": "Yangi parollar mos kelmadi."})
        if attrs["new_password"] == attrs["old_password"]:
            raise serializers.ValidationError({"new_password": "Yangi parol joriy paroldan farq qilishi kerak."})
        validate_password(attrs["new_password"], self.context["request"].user)
        return attrs

    def save(self, **kwargs):
        user = self.context["request"].user
        user.set_password(self.validated_data["new_password"])
        user.save()
        return user


class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id", "username", "phone", "email", "first_name", "last_name", "avatar_url", "language",
            "role", "customer_type", "is_phone_verified", "created_at",
        ]
        read_only_fields = ["id", "username", "role", "customer_type", "is_phone_verified", "created_at"]
        extra_kwargs = {
            "phone": {"required": False, "allow_null": True, "allow_blank": True},
            "email": {"required": False, "allow_null": True, "allow_blank": True},
            "avatar_url": {"required": False, "allow_blank": True},
        }

    def validate_phone(self, value):
        if not value:
            return None
        value = value.strip()
        if not PHONE_RE.match(value):
            raise serializers.ValidationError("Telefon raqami +998XXXXXXXXX ko'rinishida bo'lishi kerak.")
        if User.objects.filter(phone=value).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError("Bu telefon raqami allaqachon band.")
        return value

    def validate_email(self, value):
        if not value:
            return None
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError("Bu email allaqachon band.")
        return value

    def validate_language(self, value):
        if value not in LANGUAGES:
            raise serializers.ValidationError("Til quyidagilardan biri bo'lishi kerak: uz, ru, en.")
        return value

    def update(self, instance, validated_data):
        if "phone" in validated_data and validated_data["phone"] != instance.phone:
            validated_data["is_phone_verified"] = False
        return super().update(instance, validated_data)


class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Address
        fields = [
            "id", "region", "city", "district", "street", "house", "apartment", "entrance", "floor",
            "latitude", "longitude", "comment", "is_default", "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate_latitude(self, value):
        if value is not None and not -90 <= value <= 90:
            raise serializers.ValidationError("Kenglik -90 va 90 oralig'ida bo'lishi kerak.")
        return value

    def validate_longitude(self, value):
        if value is not None and not -180 <= value <= 180:
            raise serializers.ValidationError("Uzunlik -180 va 180 oralig'ida bo'lishi kerak.")
        return value


def current_retail_price(product):
    now = timezone.now()
    variants = sorted(product.variants.all(), key=lambda v: not v.is_default)
    for variant in variants:
        if not variant.is_active:
            continue
        valid = [
            p for p in variant.prices.all()
            if p.price_type == PriceType.RETAIL
            and p.valid_from <= now
            and (p.valid_to is None or p.valid_to >= now)
        ]
        if valid:
            return max(valid, key=lambda p: p.valid_from).price
    return None


class WishlistProductSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    price = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = ["id", "sku", "slug", "name_uz", "name_ru", "image_url", "price", "is_active"]

    def get_image_url(self, obj) -> str:
        images = list(obj.images.all())
        main = next((i for i in images if i.is_main), images[0] if images else None)
        return main.image_url if main else ""

    @extend_schema_field(serializers.DecimalField(max_digits=14, decimal_places=2, allow_null=True))
    def get_price(self, obj) -> Decimal | None:
        return current_retail_price(obj)


class WishlistItemSerializer(serializers.ModelSerializer):
    product = WishlistProductSerializer(read_only=True)
    product_id = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.filter(is_active=True), source="product", write_only=True
    )

    class Meta:
        model = WishlistItem
        fields = ["id", "product", "product_id", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_product_id(self, product):
        if WishlistItem.objects.filter(user=self.context["request"].user, product=product).exists():
            raise serializers.ValidationError("Bu mahsulot allaqachon wishlistda mavjud.")
        return product


class OrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product_name_snapshot", read_only=True)
    sku = serializers.CharField(source="sku_snapshot", read_only=True)

    class Meta:
        model = OrderItem
        fields = ["id", "variant", "product_name", "sku", "quantity", "unit_price", "discount_amount", "line_total"]


class PaymentSerializer(serializers.ModelSerializer):
    method_display = serializers.CharField(source="get_method_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Payment
        fields = ["id", "method", "method_display", "status", "status_display", "amount", "currency", "paid_at"]


class StatusHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderStatusHistory
        fields = ["from_status", "to_status", "comment", "created_at"]


class OrderListSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    items_count = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "id", "order_number", "status", "status_display", "items_count",
            "subtotal", "discount_total", "delivery_fee", "total", "delivery_method", "created_at",
        ]

    def get_items_count(self, obj) -> int:
        return len(obj.items.all())


class OrderDetailSerializer(OrderListSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    payments = PaymentSerializer(many=True, read_only=True)
    status_history = StatusHistorySerializer(many=True, read_only=True)

    class Meta(OrderListSerializer.Meta):
        fields = OrderListSerializer.Meta.fields + [
            "customer_comment", "delivery_address_snapshot", "delivery_date", "delivery_time_slot",
            "cancelled_at", "cancel_reason", "items", "payments", "status_history",
        ]
