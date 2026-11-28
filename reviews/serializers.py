from rest_framework import serializers

from core.models import Product, Review, ReviewStatus, User


class ReviewAuthorSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "username", "first_name", "last_name", "avatar_url"]


class ReviewSerializer(serializers.ModelSerializer):
    user = ReviewAuthorSerializer(read_only=True)
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.filter(is_active=True))
    rating = serializers.IntegerField(min_value=1, max_value=5)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Review
        fields = [
            "id", "user", "product", "rating", "pros", "cons", "body",
            "status", "status_display", "is_verified_purchase", "created_at",
        ]
        read_only_fields = ["id", "status", "is_verified_purchase", "created_at"]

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

    def create(self, validated_data):
        return Review.objects.create(
            user=self.context["request"].user, status=ReviewStatus.PENDING, **validated_data
        )

    def update(self, instance, validated_data):
        validated_data.pop("product", None)
        validated_data["status"] = ReviewStatus.PENDING
        return super().update(instance, validated_data)
