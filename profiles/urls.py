from django.urls import path

from .views import PasswordChangeView, ProfileView

urlpatterns = [
    path("me/", ProfileView.as_view(), name="profile"),
    path("me/password/", PasswordChangeView.as_view(), name="password-change"),
]