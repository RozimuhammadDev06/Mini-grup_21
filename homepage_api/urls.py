from django.urls import path

from homepage_api.views import (
    BestSellingProductsListView,
    CategoriesListView,
    DiscountedProductsListView,
    FeaturedProductsListView,
    HomepageView,
    LatestNewsListView,
    NewArrivalsListView,
    PopularProductsListView,
    RecommendedProductsListView,
    SpecialOffersListView,
    TopBrandsListView,
)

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
