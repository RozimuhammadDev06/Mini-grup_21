from decimal import Decimal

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
from django.utils import timezone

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

EXCLUDED_ORDER_STATUSES = [OrderStatus.CANCELLED, OrderStatus.RETURNED]
NEWS_BANNER_POSITIONS = ["news", "home_news"]
OFFER_BANNER_POSITIONS = ["home_top", "home_middle", "special_offer"]


def _active_window_q(start_field: str = "starts_at", end_field: str = "ends_at", now=None) -> Q:
    now = now or timezone.now()
    return Q(**{f"{start_field}__lte": now}) & (
        Q(**{f"{end_field}__isnull": True}) | Q(**{f"{end_field}__gte": now})
    )


def _base_product_queryset(now=None):
    """
    Bosh sahifa kartochkalari uchun optimallashtirilgan bazaviy Product QuerySet.
    N+1 so'rovlarsiz narx, eski narx, qoldiq, reyting va asosiy rasmni yuklaydi.
    """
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
    """Bosh sahifaning 10 ta bo'limi uchun ORM selector'lar."""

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
            .annotate(
                wishlist_count=Count("wishlisted_by", distinct=True),
            )
            .order_by("-is_hit", "-wishlist_count", "-reviews_count", "-avg_rating", "-id")
        )

    @staticmethod
    def get_best_selling_products():
        sold_subquery = (
            OrderItem.objects.filter(variant__product=OuterRef("pk"))
            .exclude(order__status__in=EXCLUDED_ORDER_STATUSES)
            .values("variant__product")
            .annotate(total=Sum("quantity"))
            .values("total")[:1]
        )
        return (
            _base_product_queryset()
            .annotate(
                sold_quantity=Coalesce(
                    Subquery(sold_subquery, output_field=DecimalField(max_digits=14, decimal_places=3)),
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
        curated_ids = []
        if raw_ids:
            curated_ids = [int(item.strip()) for item in raw_ids.split(",") if item.strip().isdigit()]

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

        return qs.filter(Q(is_hit=True) | Q(avg_rating__gte=4)).order_by("-is_hit", "-avg_rating", "-reviews_count", "-id")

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
        """Serializatsiya vaqtida N+1 qilmasdan chegirmalarni hisoblash uchun."""
        now = now or timezone.now()
        return list(
            SellerDiscount.objects.filter(is_active=True).filter(
                _active_window_q("starts_at", "ends_at", now=now)
            )
        )
