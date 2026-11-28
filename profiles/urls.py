from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import AddressViewSet, PasswordChangeView, ProfileView, WishlistViewSet

router = DefaultRouter()
router.register("me/addresses", AddressViewSet, basename="my-addresses")
router.register("me/wishlist", WishlistViewSet, basename="my-wishlist")

urlpatterns = [
    path("me/", ProfileView.as_view(), name="profile"),
    path("me/password/", PasswordChangeView.as_view(), name="password-change"),
    path("", include(router.urls)),
]
