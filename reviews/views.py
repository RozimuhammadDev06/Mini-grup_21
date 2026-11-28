from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticatedOrReadOnly

from core.models import Review, ReviewStatus

from .filters import ReviewFilter
from .permissions import IsOwnerOrModerator, is_moderator
from .serializers import ReviewSerializer


@extend_schema(tags=["sharhlar"])
class ReviewViewSet(viewsets.ModelViewSet):
    serializer_class = ReviewSerializer
    permission_classes = [IsAuthenticatedOrReadOnly, IsOwnerOrModerator]
    filterset_class = ReviewFilter
    search_fields = ["body", "pros", "cons"]
    ordering_fields = ["created_at", "rating"]

    def get_queryset(self):
        qs = Review.objects.select_related("user", "product").order_by("-created_at")
        user = self.request.user
        if is_moderator(user):
            return qs
        if user.is_authenticated:
            return qs.filter(Q(status=ReviewStatus.APPROVED) | Q(user=user))
        return qs.filter(status=ReviewStatus.APPROVED)
