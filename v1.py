from decimal import Decimal

from django.core.cache import cache
from django.db.models import (
    Avg,
    Case,
    Count,
    DecimalField,
    Exists,
    F,
    IntegerField,
    OuterRef,
    Prefetch,
    Q,
    Subquery,
    Sum,
    Value,
    When,
)
from django.db.models.functions import Coalesce
from django.urls import path
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, serializers
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.models import (
    Banner,
    Brand,
    CartItem,
    Category,
    OrderItem,
    OrderStatus,
    Price,
    PriceType,
    Product,
    ProductImage,
    ReviewStatus,
    SellerDiscount,
    Setting,
    Stock,
    WishlistItem,
)

DEFAULT_SECTION_LIMIT = 8
MAX_SECTION_LIMIT = 20
HOMEPAGE_CACHE_TTL_SECONDS = 120
EXCLUDED_ORDER_STATUSES = [OrderStatus.CANCELLED, OrderStatus.RETURNED]
NEWS_BANNER_POSITIONS = ["news", "home_news"]
OFFER_BANNER_POSITIONS = ["home_top", "home_middle", "special_offer"]
ALL_SECTIONS = (
    "categories",
    "popular_products",
    "best_selling_products",
    "new_arrivals",
    "discounted_products",
    "latest_news",
    "special_offers",
    "featured_products",
    "top_brands",
    "recommended_products",
)


class HomepageSectionPagination(PageNumberPagination):
    page_size = 12
    page_size_query_param = "page_size"
    max_page_size = 50


def _active_window_q(start_field: str = "starts_at", end_field: str = "ends_at", now=None) -> Q:
    now = now or timezone.now()
    return Q(**{f"{start_field}__lte": now}) & (
        Q(**{f"{end_field}__isnull": True}) | Q(**{f"{end_field}__gte": now})
    )


def _base_product_queryset(now=None):
    now = now or timezone.now()

    active_retail_prices = (
        Price.objects.filter(
            variant__product=OuterRef("pk"),
            variant__is_active=True,
            price_type=PriceType.RETAIL,
            valid_from__lte=now,
        )
        .filter(Q(valid_to__isnull=True) | Q(valid_to__gte=now))
        .order_by("-variant__is_default", "price", "-valid_from")
    )

    available_stock_subquery = (
        Stock.objects.filter(variant__product=OuterRef("pk"), variant__is_active=True)
        .values("variant__product")
        .annotate(
            total=Coalesce(
                Sum(F("quantity") - F("reserved_quantity")),
                Value(Decimal("0.000")),
                output_field=DecimalField(max_digits=14, decimal_places=3),
            )
        )
        .values("total")[:1]
    )

    main_image_prefetch = Prefetch(
        "images",
        queryset=ProductImage.objects.order_by("-is_main", "sort_order", "id"),
        to_attr="prefetched_images",
    )

    return (
        Product.objects.filter(is_active=True, category__is_active=True)
        .select_related("category", "brand", "unit")
        .prefetch_related(main_image_prefetch)
        .annotate(
            retail_price=Subquery(
                active_retail_prices.values("price")[:1],
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
            old_price=Subquery(
                active_retail_prices.values("old_price")[:1],
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
            available_stock=Coalesce(
                Subquery(
                    available_stock_subquery,
                    output_field=DecimalField(max_digits=14, decimal_places=3),
                ),
                Value(Decimal("0.000")),
                output_field=DecimalField(max_digits=14, decimal_places=3),
            ),
            avg_rating=Avg(
                "reviews__rating",
                filter=Q(reviews__status=ReviewStatus.APPROVED),
            ),
            reviews_count=Count(
                "reviews",
                filter=Q(reviews__status=ReviewStatus.APPROVED),
                distinct=True,
            ),
        )
    )


class HomepageSelectors:
    @staticmethod
    def get_categories():
        active_children = Prefetch(
            "children",
            queryset=Category.objects.filter(is_active=True).order_by("sort_order", "name_ru"),
        )
        return (
            Category.objects.filter(is_active=True, parent__isnull=True)
            .prefetch_related(active_children)
            .annotate(
                products_count=Count(
                    "products",
                    filter=Q(products__is_active=True),
                    distinct=True,
                )
            )
            .order_by("sort_order", "name_ru")
        )

    @staticmethod
    def get_popular_products():
        return (
            _base_product_queryset()
            .annotate(wishlist_count=Count("wishlisted_by", distinct=True))
            .order_by("-is_hit", "-wishlist_count", "-reviews_count", "-avg_rating", "-id")
        )

    @staticmethod
    def get_best_selling_products():
        return (
            _base_product_queryset()
            .annotate(
                sold_quantity=Coalesce(
                    Sum(
                        "variants__order_items__quantity",
                        filter=~Q(variants__order_items__order__status__in=EXCLUDED_ORDER_STATUSES),
                    ),
                    Value(Decimal("0.000")),
                    output_field=DecimalField(max_digits=14, decimal_places=3),
                )
            )
            .filter(sold_quantity__gt=0)
            .order_by("-sold_quantity", "-id")
        )

    @staticmethod
    def get_new_arrivals():
        return _base_product_queryset().order_by("-is_new", "-created_at", "-id")

    @staticmethod
    def get_discounted_products(now=None):
        now = now or timezone.now()
        active_discounts = SellerDiscount.objects.filter(is_active=True).filter(
            _active_window_q("starts_at", "ends_at", now=now)
        )
        has_seller_discount = Exists(
            active_discounts.filter(
                Q(product_id=OuterRef("pk"))
                | Q(category_id=OuterRef("category_id"))
                | Q(brand_id=OuterRef("brand_id"))
            )
        )
        return (
            _base_product_queryset(now=now)
            .annotate(has_seller_discount=has_seller_discount)
            .filter(
                Q(old_price__isnull=False, retail_price__isnull=False, old_price__gt=F("retail_price"))
                | Q(has_seller_discount=True)
            )
            .order_by("-has_seller_discount", "-updated_at", "-id")
        )

    @staticmethod
    def get_latest_news(now=None):
        now = now or timezone.now()
        return (
            Banner.objects.filter(is_active=True, position__in=NEWS_BANNER_POSITIONS)
            .filter(
                (Q(starts_at__isnull=True) | Q(starts_at__lte=now))
                & (Q(ends_at__isnull=True) | Q(ends_at__gte=now))
            )
            .order_by("sort_order", "-id")
        )

    @staticmethod
    def get_special_offer_banners(now=None):
        now = now or timezone.now()
        return (
            Banner.objects.filter(is_active=True, position__in=OFFER_BANNER_POSITIONS)
            .filter(
                (Q(starts_at__isnull=True) | Q(starts_at__lte=now))
                & (Q(ends_at__isnull=True) | Q(ends_at__gte=now))
            )
            .order_by("sort_order", "-id")
        )

    @staticmethod
    def get_special_offer_discounts(now=None):
        now = now or timezone.now()
        return (
            SellerDiscount.objects.filter(is_active=True)
            .filter(_active_window_q("starts_at", "ends_at", now=now))
            .select_related("product", "category", "brand")
            .order_by("-starts_at", "-id")
        )

    @staticmethod
    def get_featured_products():
        raw_ids = (
            Setting.objects.filter(key="homepage_featured_product_ids")
            .values_list("value", flat=True)
            .first()
        )
        curated_ids = (
            [int(item.strip()) for item in raw_ids.split(",") if item.strip().isdigit()]
            if raw_ids
            else []
        )

        qs = _base_product_queryset()
        if curated_ids:
            return (
                qs.annotate(
                    is_curated=Case(
                        When(id__in=curated_ids, then=Value(1)),
                        default=Value(0),
                        output_field=IntegerField(),
                    )
                )
                .filter(Q(id__in=curated_ids) | Q(is_hit=True))
                .order_by("-is_curated", "-is_hit", "-avg_rating", "-id")
            )

        return qs.filter(Q(is_hit=True) | Q(avg_rating__gte=4)).order_by(
            "-is_hit", "-avg_rating", "-reviews_count", "-id"
        )

    @staticmethod
    def get_top_brands():
        return (
            Brand.objects.filter(is_active=True)
            .annotate(
                products_count=Count(
                    "products",
                    filter=Q(products__is_active=True),
                    distinct=True,
                ),
                sold_count=Coalesce(
                    Sum(
                        "products__variants__order_items__quantity",
                        filter=~Q(products__variants__order_items__order__status__in=EXCLUDED_ORDER_STATUSES),
                    ),
                    Value(Decimal("0.000")),
                    output_field=DecimalField(max_digits=14, decimal_places=3),
                ),
            )
            .filter(products_count__gt=0)
            .order_by("-sold_count", "-products_count", "name")
        )

    @staticmethod
    def get_recommended_products(user=None):
        qs = _base_product_queryset().filter(available_stock__gt=0)

        if user and user.is_authenticated:
            wishlist_cats = WishlistItem.objects.filter(user=user).values_list("product__category_id", flat=True)
            order_cats = OrderItem.objects.filter(order__user=user).values_list(
                "variant__product__category_id", flat=True
            )
            cart_cats = CartItem.objects.filter(cart__user=user).values_list(
                "variant__product__category_id", flat=True
            )
            preferred_category_ids = list({*wishlist_cats, *order_cats, *cart_cats})

            if preferred_category_ids:
                return qs.annotate(
                    preference_score=Case(
                        When(category_id__in=preferred_category_ids, then=Value(1)),
                        default=Value(0),
                        output_field=IntegerField(),
                    )
                ).order_by("-preference_score", "-avg_rating", "-is_hit", "-id")

        return qs.order_by("-avg_rating", "-reviews_count", "-is_hit", "-id")

    @staticmethod
    def get_active_seller_discounts(now=None):
        now = now or timezone.now()
        return list(
            SellerDiscount.objects.filter(is_active=True).filter(
                _active_window_q("starts_at", "ends_at", now=now)
            )
        )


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


class HomepageService:
    @staticmethod
    def normalize_limit(raw_limit: str | int | None) -> int:
        try:
            limit = int(raw_limit) if raw_limit is not None else DEFAULT_SECTION_LIMIT
        except (TypeError, ValueError):
            return DEFAULT_SECTION_LIMIT
        return max(1, min(limit, MAX_SECTION_LIMIT))

    @staticmethod
    def parse_sections(raw_sections: str | None) -> tuple[str, ...]:
        if not raw_sections:
            return ALL_SECTIONS
        requested = [item.strip() for item in raw_sections.split(",") if item.strip() in ALL_SECTIONS]
        return tuple(dict.fromkeys(requested)) or ALL_SECTIONS

    @classmethod
    def get_unified_homepage(cls, user=None, raw_sections: str | None = None, raw_limit: str | int | None = None) -> dict:
        sections = cls.parse_sections(raw_sections)
        limit = cls.normalize_limit(raw_limit)
        is_authenticated = bool(user and user.is_authenticated)

        public_sections = tuple(s for s in sections if s != "recommended_products")
        payload: dict = {}

        if public_sections:
            cache_key = f"homepage:v1:limit={limit}:sections={','.join(public_sections)}"
            cached_public = cache.get(cache_key)
            if cached_public is None:
                cached_public = cls._build_public_sections(public_sections, limit)
                cache.set(cache_key, cached_public, timeout=HOMEPAGE_CACHE_TTL_SECONDS)
            payload.update(cached_public)

        if "recommended_products" in sections:
            serializer_context = {"active_seller_discounts": HomepageSelectors.get_active_seller_discounts()}
            rec_qs = HomepageSelectors.get_recommended_products(user=user if is_authenticated else None)[:limit]
            payload["recommended_products"] = ProductCardSerializer(
                rec_qs, many=True, context=serializer_context
            ).data

        return payload

    @classmethod
    def _build_public_sections(cls, sections: tuple[str, ...], limit: int) -> dict:
        serializer_context = {"active_seller_discounts": HomepageSelectors.get_active_seller_discounts()}
        result: dict = {}

        product_builders = {
            "popular_products": HomepageSelectors.get_popular_products,
            "best_selling_products": HomepageSelectors.get_best_selling_products,
            "new_arrivals": HomepageSelectors.get_new_arrivals,
            "discounted_products": HomepageSelectors.get_discounted_products,
            "featured_products": HomepageSelectors.get_featured_products,
        }

        for section in sections:
            if section == "categories":
                qs = HomepageSelectors.get_categories()[:limit]
                result["categories"] = CategoryCardSerializer(qs, many=True).data
            elif section in product_builders:
                qs = product_builders[section]()[:limit]
                result[section] = ProductCardSerializer(qs, many=True, context=serializer_context).data
            elif section == "latest_news":
                qs = HomepageSelectors.get_latest_news()[:limit]
                result["latest_news"] = BannerItemSerializer(qs, many=True).data
            elif section == "special_offers":
                banners = HomepageSelectors.get_special_offer_banners()[:limit]
                discounts = HomepageSelectors.get_special_offer_discounts()[:limit]
                result["special_offers"] = {
                    "banners": BannerItemSerializer(banners, many=True).data,
                    "discounts": SellerDiscountOfferSerializer(discounts, many=True).data,
                }
            elif section == "top_brands":
                qs = HomepageSelectors.get_top_brands()[:limit]
                result["top_brands"] = BrandCardSerializer(qs, many=True).data

        return result


class HomepageView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["homepage"],
        parameters=[
            OpenApiParameter(
                name="sections",
                type=str,
                required=False,
                description="Vergul bilan ajratilgan bo'limlar ro'yxati (masalan: categories,popular_products).",
            ),
            OpenApiParameter(
                name="limit",
                type=int,
                required=False,
                description="Har bir bo'lim uchun elementlar soni (default: 8, max: 20).",
            ),
        ],
        responses=HomepageResponseSerializer,
    )
    def get(self, request):
        data = HomepageService.get_unified_homepage(
            user=request.user,
            raw_sections=request.query_params.get("sections"),
            raw_limit=request.query_params.get("limit"),
        )
        return Response(data)


class BaseHomepageListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    pagination_class = HomepageSectionPagination
    filter_backends = []


class BaseHomepageProductListView(BaseHomepageListView):
    serializer_class = ProductCardSerializer
    selector_method = None

    def get_queryset(self):
        return getattr(HomepageSelectors, self.selector_method)()

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["active_seller_discounts"] = HomepageSelectors.get_active_seller_discounts()
        return context


@extend_schema(tags=["homepage"])
class CategoriesListView(BaseHomepageListView):
    serializer_class = CategoryCardSerializer

    def get_queryset(self):
        return HomepageSelectors.get_categories()


@extend_schema(tags=["homepage"])
class PopularProductsListView(BaseHomepageProductListView):
    selector_method = "get_popular_products"


@extend_schema(tags=["homepage"])
class BestSellingProductsListView(BaseHomepageProductListView):
    selector_method = "get_best_selling_products"


@extend_schema(tags=["homepage"])
class NewArrivalsListView(BaseHomepageProductListView):
    selector_method = "get_new_arrivals"


@extend_schema(tags=["homepage"])
class DiscountedProductsListView(BaseHomepageProductListView):
    selector_method = "get_discounted_products"


@extend_schema(tags=["homepage"])
class LatestNewsListView(BaseHomepageListView):
    serializer_class = BannerItemSerializer

    def get_queryset(self):
        return HomepageSelectors.get_latest_news()


@extend_schema(tags=["homepage"], responses=SellerDiscountOfferSerializer(many=True))
class SpecialOffersListView(APIView):
    permission_classes = [AllowAny]
    pagination_class = HomepageSectionPagination

    def get(self, request):
        paginator = self.pagination_class()
        discounts_qs = HomepageSelectors.get_special_offer_discounts()
        page = paginator.paginate_queryset(discounts_qs, request, view=self)
        banners = BannerItemSerializer(HomepageSelectors.get_special_offer_banners(), many=True).data

        if page is not None:
            response = paginator.get_paginated_response(
                SellerDiscountOfferSerializer(page, many=True).data
            )
            response.data["banners"] = banners
            return response

        return Response(
            {
                "banners": banners,
                "results": SellerDiscountOfferSerializer(discounts_qs, many=True).data,
            }
        )


@extend_schema(tags=["homepage"])
class FeaturedProductsListView(BaseHomepageProductListView):
    selector_method = "get_featured_products"


@extend_schema(tags=["homepage"])
class TopBrandsListView(BaseHomepageListView):
    serializer_class = BrandCardSerializer

    def get_queryset(self):
        return HomepageSelectors.get_top_brands()


@extend_schema(tags=["homepage"])
class RecommendedProductsListView(BaseHomepageProductListView):
    def get_queryset(self):
        return HomepageSelectors.get_recommended_products(user=self.request.user)


urlpatterns = [
    path("", HomepageView.as_view(), name="homepage-unified"),
    path("categories/", CategoriesListView.as_view(), name="homepage-categories"),
    path("popular-products/", PopularProductsListView.as_view(), name="homepage-popular-products"),
    path("best-selling/", BestSellingProductsListView.as_view(), name="homepage-best-selling"),
    path("new-arrivals/", NewArrivalsListView.as_view(), name="homepage-new-arrivals"),
    path("discounted-products/", DiscountedProductsListView.as_view(), name="homepage-discounted-products"),
    path("latest-news/", LatestNewsListView.as_view(), name="homepage-latest-news"),
    path("special-offers/", SpecialOffersListView.as_view(), name="homepage-special-offers"),
    path("featured-products/", FeaturedProductsListView.as_view(), name="homepage-featured-products"),
    path("top-brands/", TopBrandsListView.as_view(), name="homepage-top-brands"),
    path("recommended-products/", RecommendedProductsListView.as_view(), name="homepage-recommended-products"),
]
