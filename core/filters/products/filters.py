from django.db.models import Exists, OuterRef
from django_filters import rest_framework as filters

from core.models import Brand, Product
from core.services.products import descendant_category_ids


class NumberInFilter(filters.BaseInFilter, filters.NumberFilter):
    """?brand=1,2,3"""


class ProductFilter(filters.FilterSet):
    # Narx bo'yicha oraliq (annotatsiya qilingan `price` bo'yicha)
    min_price = filters.NumberFilter(field_name="price", lookup_expr="gte")
    max_price = filters.NumberFilter(field_name="price", lookup_expr="lte")
    # Kategoriya (ichki kategoriyalar bilan birga)
    category = filters.NumberFilter(method="filter_category")
    category_slug = filters.CharFilter(method="filter_category_slug")
    # Brend: bitta yoki bir nechta (?brand=1,2)
    brand = NumberInFilter(field_name="brand_id", lookup_expr="in")
    # Reyting (tasdiqlangan sharhlarning o'rtachasi)
    min_rating = filters.NumberFilter(field_name="rating", lookup_expr="gte")
    # Mavjudlik
    in_stock = filters.BooleanFilter(method="filter_in_stock")

    class Meta:
        model = Product
        fields = ["is_hit", "is_new"]

    def filter_category(self, queryset, name, value):
        ids = descendant_category_ids(int(value))
        return queryset.filter(category_id__in=ids) if ids else queryset.none()

    def filter_category_slug(self, queryset, name, value):
        from core.models import Category

        category = Category.objects.filter(slug=value, is_active=True).values_list("id", flat=True).first()
        ids = descendant_category_ids(category) if category else None
        return queryset.filter(category_id__in=ids) if ids else queryset.none()

    def filter_in_stock(self, queryset, name, value):
        return queryset.filter(in_stock=bool(value))


class BrandFilter(filters.FilterSet):
    category = filters.NumberFilter(method="filter_category")

    class Meta:
        model = Brand
        fields = ["country"]

    def filter_category(self, queryset, name, value):
        ids = descendant_category_ids(int(value))
        if not ids:
            return queryset.none()
        products = Product.objects.filter(brand=OuterRef("pk"), is_active=True, category_id__in=ids)
        return queryset.filter(Exists(products))
