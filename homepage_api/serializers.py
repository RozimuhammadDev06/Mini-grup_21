from decimal import Decimal

from rest_framework import serializers

from core.models import Banner, Brand, Category, Product, SellerDiscount


class CategoryChildSerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name_uz", "name_ru", "name_en", "slug", "image_url"]


class CategoryCardSerializer(serializers.ModelSerializer):
    products_count = serializers.IntegerField(read_only=True, default=0)
    children = CategoryChildSerializer(many=True, read_only=True)

    class Meta:
        model = Category
        fields = [
            "id",
            "name_uz",
            "name_ru",
            "name_en",
            "slug",
            "image_url",
            "sort_order",
            "products_count",
            "children",
        ]


class BrandCardSerializer(serializers.ModelSerializer):
    products_count = serializers.IntegerField(read_only=True, default=0)
    sold_count = serializers.DecimalField(max_digits=14, decimal_places=3, read_only=True, default=Decimal("0"))

    class Meta:
        model = Brand
        fields = ["id", "name", "slug", "logo_url", "country", "products_count", "sold_count"]


class ProductCardSerializer(serializers.ModelSerializer):
    category = serializers.SerializerMethodField()
    brand = serializers.SerializerMethodField()
    unit_code = serializers.CharField(source="unit.code", read_only=True)
    main_image = serializers.SerializerMethodField()
    price = serializers.SerializerMethodField()
    old_price = serializers.SerializerMethodField()
    discount_percent = serializers.SerializerMethodField()
    rating = serializers.SerializerMethodField()
    reviews_count = serializers.IntegerField(read_only=True, default=0)
    in_stock = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            "id",
            "sku",
            "slug",
            "name_uz",
            "name_ru",
            "name_en",
            "short_description",
            "category",
            "brand",
            "unit_code",
            "main_image",
            "price",
            "old_price",
            "discount_percent",
            "rating",
            "reviews_count",
            "in_stock",
            "is_hit",
            "is_new",
        ]

    def get_category(self, obj) -> dict:
        return {"id": obj.category_id, "name_uz": obj.category.name_uz, "slug": obj.category.slug}

    def get_brand(self, obj) -> dict | None:
        if not obj.brand_id:
            return None
        return {"id": obj.brand_id, "name": obj.brand.name, "slug": obj.brand.slug}

    def get_main_image(self, obj) -> str | None:
        images = getattr(obj, "prefetched_images", None)
        if images is None:
            first_img = obj.images.order_by("-is_main", "sort_order", "id").first()
            return first_img.image_url if first_img else None
        return images[0].image_url if images else None

    def _compute_pricing(self, obj) -> tuple[Decimal | None, Decimal | None, int]:
        cached = getattr(obj, "_computed_pricing", None)
        if cached is not None:
            return cached

        base_price = getattr(obj, "retail_price", None)
        if base_price is None:
            result = (None, None, 0)
            obj._computed_pricing = result
            return result

        old_price = getattr(obj, "old_price", None)
        discounts = self.context.get("active_seller_discounts", [])

        best_discount_amount = Decimal("0")
        for discount in discounts:
            applies = (
                discount.product_id == obj.id
                or discount.category_id == obj.category_id
                or (obj.brand_id and discount.brand_id == obj.brand_id)
            )
            if applies:
                amount = Decimal(str(discount.calculate_discount(base_price)))
                if amount > best_discount_amount:
                    best_discount_amount = amount

        final_price = base_price
        display_old_price = old_price
        if best_discount_amount > 0:
            final_price = max(Decimal("0"), base_price - best_discount_amount)
            display_old_price = old_price if (old_price and old_price > base_price) else base_price

        discount_percent = 0
        if display_old_price and display_old_price > final_price:
            discount_percent = int(round(((display_old_price - final_price) / display_old_price) * 100))

        result = (final_price, display_old_price, discount_percent)
        obj._computed_pricing = result
        return result

    def get_price(self, obj) -> str | None:
        price, _, _ = self._compute_pricing(obj)
        return f"{price:.2f}" if price is not None else None

    def get_old_price(self, obj) -> str | None:
        _, old_price, _ = self._compute_pricing(obj)
        return f"{old_price:.2f}" if old_price is not None else None

    def get_discount_percent(self, obj) -> int:
        _, _, percent = self._compute_pricing(obj)
        return percent

    def get_rating(self, obj) -> float | None:
        avg = getattr(obj, "avg_rating", None)
        return round(float(avg), 2) if avg is not None else None

    def get_in_stock(self, obj) -> bool:
        stock = getattr(obj, "available_stock", None)
        return bool(stock and stock > 0)


class BannerItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = Banner
        fields = ["id", "title", "image_url", "link_url", "position", "sort_order", "starts_at", "ends_at"]


class SellerDiscountOfferSerializer(serializers.ModelSerializer):
    target_type = serializers.SerializerMethodField()
    target_name = serializers.SerializerMethodField()

    class Meta:
        model = SellerDiscount
        fields = [
            "id",
            "name",
            "discount_type",
            "value",
            "max_discount_amount",
            "target_type",
            "target_name",
            "starts_at",
            "ends_at",
        ]

    def get_target_type(self, obj) -> str:
        if obj.product_id:
            return "product"
        if obj.category_id:
            return "category"
        if obj.brand_id:
            return "brand"
        return "general"

    def get_target_name(self, obj) -> str | None:
        if obj.product_id:
            return obj.product.name_uz
        if obj.category_id:
            return obj.category.name_uz
        if obj.brand_id:
            return obj.brand.name
        return None


class SpecialOffersBundleSerializer(serializers.Serializer):
    banners = BannerItemSerializer(many=True)
    discounts = SellerDiscountOfferSerializer(many=True)


class HomepageResponseSerializer(serializers.Serializer):
    categories = CategoryCardSerializer(many=True, required=False)
    popular_products = ProductCardSerializer(many=True, required=False)
    best_selling_products = ProductCardSerializer(many=True, required=False)
    new_arrivals = ProductCardSerializer(many=True, required=False)
    discounted_products = ProductCardSerializer(many=True, required=False)
    latest_news = BannerItemSerializer(many=True, required=False)
    special_offers = SpecialOffersBundleSerializer(required=False)
    featured_products = ProductCardSerializer(many=True, required=False)
    top_brands = BrandCardSerializer(many=True, required=False)
    recommended_products = ProductCardSerializer(many=True, required=False)
