from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from homepage_api.pagination import HomepageSectionPagination
from homepage_api.selectors import HomepageSelectors
from homepage_api.serializers import (
    BannerItemSerializer,
    BrandCardSerializer,
    CategoryCardSerializer,
    HomepageResponseSerializer,
    ProductCardSerializer,
    SellerDiscountOfferSerializer,
)
from homepage_api.services import HomepageService


class HomepageView(APIView):
    """Yagona Home Page API: barcha 10 ta bo'limni bitta optimallashtirilgan so'rovda qaytaradi."""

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
    """Maxsus takliflar: faol bannerlar va sahifalangan chegirma kampaniyalari."""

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
