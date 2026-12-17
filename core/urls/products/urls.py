from django.urls import path
from rest_framework.routers import DefaultRouter

from core.views.products.comparison import ComparisonItemView, ComparisonView
from core.views.products.views import (
    BrandViewSet,
    CategoryProductsView,
    CategoryViewSet,
    ProductViewSet,
)

router = DefaultRouter()
router.register("products", ProductViewSet, basename="product")
router.register("categories", CategoryViewSet, basename="category")
router.register("brands", BrandViewSet, basename="brand")

urlpatterns = [
    path("categories/<int:category_id>/products/", CategoryProductsView.as_view(), name="category-products"),
    path("comparison/", ComparisonView.as_view(), name="comparison"),
    path("comparison/<int:product_id>/", ComparisonItemView.as_view(), name="comparison-item"),
    *router.urls,
]
