from django.urls import include, path
from rest_framework.routers import DefaultRouter

from core.views.profile.views import AddressViewSet, OrderViewSet, PasswordChangeView, ProfileView, WishlistViewSet

router = DefaultRouter()
router.register("me/addresses", AddressViewSet, basename="my-addresses")
router.register("me/wishlist", WishlistViewSet, basename="my-wishlist")
router.register("me/orders", OrderViewSet, basename="my-orders")

urlpatterns = [
    path("me/", ProfileView.as_view(), name="profile"),
    path("me/password/", PasswordChangeView.as_view(), name="password-change"),
    path("", include(router.urls)),
]
