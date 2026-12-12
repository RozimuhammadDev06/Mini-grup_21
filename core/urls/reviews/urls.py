from rest_framework.routers import DefaultRouter

from core.views.reviews.views import ReviewViewSet

router = DefaultRouter()
router.register("", ReviewViewSet, basename="review")

urlpatterns = router.urls
