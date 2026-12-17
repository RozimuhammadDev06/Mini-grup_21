from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from core.models import (
    Brand,
    Category,
    Product,
    ProductAttributeValue,
    ProductDocument,
    ProductImage,
    ProductVariant,
)
from core.services.products import (
    MAX_COMPARE_PRODUCTS,
    attribute_display,
    pick_current_price,
    variant_available_stock,
)


# ----------------------------- Kategoriya / brend ----------------------------- #
class CategoryShortSerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "slug", "name_uz", "name_ru", "name_en"]


class CategorySerializer(serializers.ModelSerializer):
    products_count = serializers.IntegerField(source="total_products_count", read_only=True)
    children_count = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = [
            "id", "parent", "slug", "name_uz", "name_ru", "name_en", "description_ru",
            "image_url", "sort_order", "products_count", "children_count",
        ]

    def get_children_count(self, obj) -> int:
        return len(obj.child_nodes)


class CategoryTreeSerializer(CategorySerializer):
    children = serializers.SerializerMethodField()

    class Meta(CategorySerializer.Meta):
        fields = CategorySerializer.Meta.fields + ["children"]

    @extend_schema_field(OpenApiTypes.OBJECT)
    def get_children(self, obj):
        return CategoryTreeSerializer(obj.child_nodes, many=True, context=self.context).data


class CategoryDetailSerializer(CategorySerializer):
    children = CategorySerializer(source="child_nodes", many=True, read_only=True)
    breadcrumbs = CategoryShortSerializer(source="breadcrumb_nodes", many=True, read_only=True)

    class Meta(CategorySerializer.Meta):
        fields = CategorySerializer.Meta.fields + ["children", "breadcrumbs"]


class BrandShortSerializer(serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = ["id", "name", "slug", "logo_url", "country"]


class BrandSerializer(BrandShortSerializer):
    products_count = serializers.IntegerField(read_only=True)

    class Meta(BrandShortSerializer.Meta):
        fields = BrandShortSerializer.Meta.fields + ["products_count"]


# ----------------------------- Mahsulot (ro'yxat) ----------------------------- #
class ProductListSerializer(serializers.ModelSerializer):
    category = CategoryShortSerializer(read_only=True)
    brand = BrandShortSerializer(read_only=True)
    unit = serializers.CharField(source="unit.code", read_only=True)
    main_image = serializers.SerializerMethodField()
    price = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True, allow_null=True)
    old_price = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True, allow_null=True)
    discount_percent = serializers.SerializerMethodField()
    rating = serializers.SerializerMethodField()
    reviews_count = serializers.IntegerField(read_only=True)
    in_stock = serializers.BooleanField(read_only=True)
    is_in_comparison = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            "id", "sku", "slug", "name_uz", "name_ru", "name_en", "short_description",
            "category", "brand", "unit", "main_image",
            "price", "old_price", "discount_percent",
            "rating", "reviews_count", "in_stock",
            "is_hit", "is_new", "is_in_comparison", "created_at",
        ]

    def get_main_image(self, obj) -> str | None:
        images = list(obj.images.all())
        if not images:
            return None
        main = next((i for i in images if i.is_main), images[0])
        return main.image_url

    def get_discount_percent(self, obj) -> int | None:
        if obj.price and obj.old_price and obj.old_price > obj.price:
            return int(round((obj.old_price - obj.price) / obj.old_price * 100))
        return None

    def get_rating(self, obj) -> float | None:
        return round(obj.rating, 2) if obj.rating is not None else None

    def get_is_in_comparison(self, obj) -> bool:
        return obj.id in self.context.get("comparison_ids", ())


# ----------------------------- Mahsulot (batafsil) ----------------------------- #
class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ["id", "image_url", "alt_text", "is_main", "variant"]


class ProductDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductDocument
        fields = ["id", "title", "file_url", "doc_type"]


class ProductAttributeSerializer(serializers.ModelSerializer):
    """Mahsulot xususiyati (Specifications)."""

    code = serializers.CharField(source="attribute.code", read_only=True)
    name_uz = serializers.SerializerMethodField()
    name_ru = serializers.CharField(source="attribute.name_ru", read_only=True)
    unit = serializers.SerializerMethodField()
    value = serializers.SerializerMethodField()
    value_uz = serializers.SerializerMethodField()

    class Meta:
        model = ProductAttributeValue
        fields = ["code", "name_uz", "name_ru", "unit", "value", "value_uz"]

    def get_name_uz(self, obj) -> str:
        return obj.attribute.name_uz or obj.attribute.name_ru

    def get_unit(self, obj) -> str | None:
        return obj.attribute.unit.code if obj.attribute.unit_id else None

    @extend_schema_field(OpenApiTypes.ANY)
    def get_value(self, obj):
        return attribute_display(obj)[0]

    @extend_schema_field(OpenApiTypes.ANY)
    def get_value_uz(self, obj):
        return attribute_display(obj)[1]


class ProductVariantSerializer(serializers.ModelSerializer):
    price = serializers.SerializerMethodField()
    old_price = serializers.SerializerMethodField()
    stock_available = serializers.SerializerMethodField()
    in_stock = serializers.SerializerMethodField()
    wholesale_tiers = serializers.SerializerMethodField()

    class Meta:
        model = ProductVariant
        fields = [
            "id", "sku", "barcode", "name_suffix", "is_default",
            "price", "old_price", "in_stock", "stock_available", "wholesale_tiers",
        ]

    @extend_schema_field(OpenApiTypes.DECIMAL)
    def get_price(self, obj):
        p = pick_current_price(obj.prices.all())
        return p.price if p else None

    @extend_schema_field(OpenApiTypes.DECIMAL)
    def get_old_price(self, obj):
        p = pick_current_price(obj.prices.all())
        return p.old_price if p else None

    @extend_schema_field(OpenApiTypes.DECIMAL)
    def get_stock_available(self, obj):
        return variant_available_stock(obj.stocks.all())

    def get_in_stock(self, obj) -> bool:
        return variant_available_stock(obj.stocks.all()) > 0

    @extend_schema_field(OpenApiTypes.OBJECT)
    def get_wholesale_tiers(self, obj):
        return [{"min_qty": t.min_qty, "price": t.price} for t in obj.wholesale_tiers.all() if t.is_active]


class ProductDetailSerializer(ProductListSerializer):
    breadcrumbs = serializers.SerializerMethodField()
    images = ProductImageSerializer(many=True, read_only=True)
    variants = ProductVariantSerializer(many=True, read_only=True)
    attributes = ProductAttributeSerializer(source="attribute_values", many=True, read_only=True)
    documents = ProductDocumentSerializer(many=True, read_only=True)
    stock_quantity = serializers.DecimalField(max_digits=14, decimal_places=3, read_only=True)

    class Meta(ProductListSerializer.Meta):
        fields = ProductListSerializer.Meta.fields + [
            "barcode", "description_uz", "description_ru", "specs", "attributes",
            "weight_kg", "length_cm", "width_cm", "height_cm", "warranty_months",
            "stock_quantity", "breadcrumbs", "images", "variants", "documents",
            "meta_title", "meta_description", "updated_at",
        ]

    @extend_schema_field(OpenApiTypes.OBJECT)
    def get_breadcrumbs(self, obj):
        chain, seen, node = [], set(), obj.category
        while node is not None and node.id not in seen:
            seen.add(node.id)
            chain.append(node)
            node = node.parent
        return CategoryShortSerializer(list(reversed(chain)), many=True).data


class ComparisonAddSerializer(serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.filter(is_active=True, category__is_active=True)
    )
