from django.core.cache import cache

from homepage_api.selectors import HomepageSelectors
from homepage_api.serializers import (
    BannerItemSerializer,
    BrandCardSerializer,
    CategoryCardSerializer,
    ProductCardSerializer,
    SellerDiscountOfferSerializer,
)

DEFAULT_SECTION_LIMIT = 8
MAX_SECTION_LIMIT = 20
HOMEPAGE_CACHE_TTL_SECONDS = 120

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


class HomepageService:
    """Yagona Homepage API javobini yig'uvchi va keshlovchi servis."""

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

        # Shaxsiylashtirilgan recommended_products dan tashqari umumiy bo'limlarni keshlash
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
