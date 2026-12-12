from django.db import transaction
from rest_framework import serializers

from core.models import OrderItem, OrderStatus, Product, Review, ReviewImage, ReviewStatus, User

MAX_IMAGES = 5


class ReviewAuthorSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "username", "first_name", "last_name", "avatar_url"]


class ReviewSerializer(serializers.ModelSerializer):
    user = ReviewAuthorSerializer(read_only=True)
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.filter(is_active=True))
    rating = serializers.IntegerField(min_value=1, max_value=5)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    images = serializers.SerializerMethodField()
    image_urls = serializers.ListField(
        child=serializers.URLField(max_length=500), required=False, write_only=True, max_length=MAX_IMAGES
    )

    class Meta:
        model = Review
        fields = [
            "id", "user", "product", "rating", "pros", "cons", "body", "images", "image_urls",
            "status", "status_display", "is_verified_purchase", "created_at",
        ]
        read_only_fields = ["id", "status", "is_verified_purchase", "created_at"]

    def get_images(self, obj) -> list[str]:
        return [image.image_url for image in obj.images.all()]

    def validate(self, attrs):
        for field in ("pros", "cons", "body"):
            if field in attrs:
                attrs[field] = attrs[field].strip()
        if self.instance is None:
            user = self.context["request"].user
            if Review.objects.filter(user=user, product=attrs["product"]).exists():
                raise serializers.ValidationError("Siz bu mahsulotga allaqachon sharh qoldirgansiz.")
        elif "product" in attrs and attrs["product"] != self.instance.product:
            raise serializers.ValidationError({"product": "Sharh mahsulotini o'zgartirib bo'lmaydi."})
        return attrs

    @staticmethod
    def _replace_images(review, urls):
        review.images.all().delete()
        ReviewImage.objects.bulk_create([ReviewImage(review=review, image_url=url) for url in urls])

    @transaction.atomic
    def create(self, validated_data):
        user = self.context["request"].user
        urls = validated_data.pop("image_urls", [])
        purchase = (
            OrderItem.objects.filter(
                order__user=user, order__status=OrderStatus.DELIVERED, variant__product=validated_data["product"]
            )
            .order_by("-order__created_at")
            .first()
        )
        review = Review.objects.create(
            user=user,
            order_item=purchase,
            is_verified_purchase=purchase is not None,
            status=ReviewStatus.PENDING,
            **validated_data,
        )
        self._replace_images(review, urls)
        return review

    @transaction.atomic
    def update(self, instance, validated_data):
        urls = validated_data.pop("image_urls", None)
        validated_data.pop("product", None)
        validated_data["status"] = ReviewStatus.PENDING
        review = super().update(instance, validated_data)
        if urls is not None:
            self._replace_images(review, urls)
        return review


class ReviewSummarySerializer(serializers.Serializer):
    count = serializers.IntegerField()
    average = serializers.FloatField(allow_null=True)
    distribution = serializers.DictField(child=serializers.IntegerField())
