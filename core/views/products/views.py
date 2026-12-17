from django.db.models import Count, Q
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from core.filters.products.filters import BrandFilter, ProductFilter
from core.models import Brand, ComparisonItem
from core.serializers.products.comparison import comparison_payload
from core.serializers.products.serializers import (
    BrandSerializer,
    CategoryDetailSerializer,
    CategorySerializer,
    CategoryTreeSerializer,
    ProductDetailSerializer,
    ProductListSerializer,
)
from core.services.products import (
    MAX_COMPARE_PRODUCTS,
    MIN_COMPARE_PRODUCTS,
    descendant_category_ids,
    get_category_index,
    product_compare_queryset,
    product_detail_queryset,
    product_list_queryset,
)


class ProductQueryMixin:
    """3.1 / 3.3: ro'yxat, tartiblash, qidiruv, filter, pagination (hamma uchun ochiq)."""

    permission_classes = [AllowAny]
    filterset_class = ProductFilter
    search_fields = ["name_uz", "name_ru", "name_en", "sku", "short_description", "brand__name"]
    ordering_fields = ["price", "name_uz", "name_ru", "created_at", "rating", "reviews_count"]
    ordering = ["-created_at"]

    def get_serializer_context(self):
        context = super().get_serializer_context()
        user = self.request.user
        context["comparison_ids"] = (
            set(ComparisonItem.objects.filter(user=user).values_list("product_id", flat=True))
            if user.is_authenticated
            else set()
        )
        return context

    def filter_queryset(self, queryset):
        qs = super().filter_queryset(queryset)
        # Narxlar bir xil bo'lganda pagination barqaror bo'lishi uchun
        return qs.order_by(*qs.query.order_by, "-id")


@extend_schema(tags=["mahsulotlar"])
class ProductViewSet(ProductQueryMixin, viewsets.ReadOnlyModelViewSet):
    """
    list: mahsulotlar ro'yxati.
    Filter: `min_price`, `max_price`, `category` (ichki kategoriyalar bilan), `category_slug`,
    `brand` (1,2,3), `min_rating`, `in_stock`, `is_hit`, `is_new`.
    Tartiblash: `ordering=price|-price|name_ru|-rating|-created_at`. Qidiruv: `search=`.
    retrieve: mahsulotning to'liq ma'lumoti.
    """

    def get_queryset(self):
        if self.action == "retrieve":
            return product_detail_queryset()
        if self.action == "compare":
            return product_compare_queryset()
        return product_list_queryset()

    def get_serializer_class(self):
        return ProductDetailSerializer if self.action == "retrieve" else ProductListSerializer

    @extend_schema(
        tags=["taqqoslash"],
        parameters=[OpenApiParameter("ids", str, description="Mahsulot id lari: 1,2,3 (2–4 ta)")],
        responses=OpenApiTypes.OBJECT,
    )
    @action(detail=False, methods=["get"], url_path="compare", filter_backends=[], pagination_class=None)
    def compare(self, request):
        """Login talab qilinmaydigan solishtirish: /products/compare/?ids=1,2,3"""
        raw = request.query_params.get("ids", "")
        try:
            ids = list(dict.fromkeys(int(x) for x in raw.split(",") if x.strip()))
        except ValueError:
            raise ValidationError({"ids": "Id lar butun son bo'lishi kerak (masalan: 1,2,3)."})
        if not MIN_COMPARE_PRODUCTS <= len(ids) <= MAX_COMPARE_PRODUCTS:
            raise ValidationError(
                {"ids": f"Solishtirish uchun {MIN_COMPARE_PRODUCTS} tadan {MAX_COMPARE_PRODUCTS} tagacha mahsulot kerak."}
            )
        found = {p.id: p for p in self.get_queryset().filter(pk__in=ids)}
        missing = [i for i in ids if i not in found]
        if missing:
            raise ValidationError({"ids": f"Mahsulotlar topilmadi: {', '.join(map(str, missing))}."})
        products = [found[i] for i in ids]
        return Response(comparison_payload(products, self.get_serializer_context()))


@extend_schema(tags=["kategoriyalar"])
class CategoryViewSet(viewsets.ViewSet):
    """
    list: kategoriyalar daraxti (bolalari `children` ichida).
    `?flat=true` — tekis ro'yxat, `?parent=<id>` — shu kategoriyaning bevosita ichki kategoriyalari.
    retrieve: kategoriya, ichki kategoriyalari va yo'li (breadcrumbs).
    """

    permission_classes = [AllowAny]
    lookup_value_regex = r"\d+"

    @extend_schema(
        parameters=[
            OpenApiParameter("parent", int, description="Shu kategoriyaning ichki kategoriyalari"),
            OpenApiParameter("flat", bool, description="Daraxt o'rniga tekis ro'yxat"),
        ],
        responses=CategoryTreeSerializer(many=True),
    )
    def list(self, request):
        index = get_category_index()
        parent = request.query_params.get("parent")
        if parent not in (None, ""):
            try:
                node = index.by_id.get(int(parent))
            except ValueError:
                raise ValidationError({"parent": "Butun son bo'lishi kerak."})
            if node is None:
                raise NotFound("Kategoriya topilmadi.")
            return Response(CategorySerializer(node.child_nodes, many=True).data)
        if request.query_params.get("flat", "").lower() in ("1", "true"):
            nodes = sorted(index.by_id.values(), key=lambda c: (c.sort_order, c.name_ru, c.id))
            return Response(CategorySerializer(nodes, many=True).data)
        return Response(CategoryTreeSerializer(index.roots, many=True).data)

    @extend_schema(responses=CategoryDetailSerializer)
    def retrieve(self, request, pk=None):
        index = get_category_index()
        node = index.by_id.get(int(pk))
        if node is None:
            raise NotFound("Kategoriya topilmadi.")
        chain, current = [], node
        while current is not None:
            chain.append(current)
            current = index.by_id.get(current.parent_id)
        node.breadcrumb_nodes = list(reversed(chain))
        return Response(CategoryDetailSerializer(node).data)


@extend_schema(tags=["kategoriyalar"])
class CategoryProductsView(ProductQueryMixin, generics.ListAPIView):
    """Kategoriya (va uning ichki kategoriyalari) bo'yicha mahsulotlar. Barcha filterlar ishlaydi."""

    serializer_class = ProductListSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return product_list_queryset()
        ids = descendant_category_ids(self.kwargs["category_id"])
        if ids is None:
            raise NotFound("Kategoriya topilmadi.")
        return product_list_queryset().filter(category_id__in=ids)


@extend_schema(tags=["brendlar"])
class BrandViewSet(viewsets.ReadOnlyModelViewSet):
    """Brendlar (filter paneli uchun). `?category=<id>` — shu kategoriyada mahsuloti bor brendlar."""

    permission_classes = [AllowAny]
    serializer_class = BrandSerializer
    filterset_class = BrandFilter
    search_fields = ["name", "country"]
    ordering_fields = ["name", "products_count"]
    ordering = ["name"]

    def get_queryset(self):
        return Brand.objects.filter(is_active=True).annotate(
            products_count=Count("products", filter=Q(products__is_active=True))
        )
