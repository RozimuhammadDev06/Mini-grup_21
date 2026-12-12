import django_filters

from core.models import Review


class ReviewFilter(django_filters.FilterSet):
    min_rating = django_filters.NumberFilter(field_name="rating", lookup_expr="gte")
    max_rating = django_filters.NumberFilter(field_name="rating", lookup_expr="lte")

    class Meta:
        model = Review
        fields = ["product", "user", "rating", "status", "is_verified_purchase", "min_rating", "max_rating"]
