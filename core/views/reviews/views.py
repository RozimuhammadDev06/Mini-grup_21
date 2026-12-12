from django.db.models import Avg, Count, Q
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from core.models import Review, ReviewStatus

from core.filters.reviews.filters import ReviewFilter
from core.permissions.reviews.permissions import IsModerator, IsOwnerOrModerator, is_moderator
from core.serializers.reviews.serializers import ReviewSerializer, ReviewSummarySerializer


@extend_schema(tags=["sharhlar"])
class ReviewViewSet(viewsets.ModelViewSet):
    serializer_class = ReviewSerializer
    permission_classes = [IsAuthenticatedOrReadOnly, IsOwnerOrModerator]
    filterset_class = ReviewFilter
    search_fields = ["body", "pros", "cons"]
    ordering_fields = ["created_at", "rating"]

    def get_queryset(self):
        qs = Review.objects.select_related("user", "product").prefetch_related("images").order_by("-created_at")
        user = self.request.user
        if is_moderator(user):
            return qs
        if user.is_authenticated:
            return qs.filter(Q(status=ReviewStatus.APPROVED) | Q(user=user))
        return qs.filter(status=ReviewStatus.APPROVED)

    def _moderate(self, status):
        review = self.get_object()
        review.status = status
        review.save(update_fields=["status"])
        return Response(self.get_serializer(review).data)

    @extend_schema(request=None, responses=ReviewSerializer)
    @action(detail=True, methods=["post"], permission_classes=[IsModerator])
    def approve(self, request, pk=None):
        return self._moderate(ReviewStatus.APPROVED)

    @extend_schema(request=None, responses=ReviewSerializer)
    @action(detail=True, methods=["post"], permission_classes=[IsModerator])
    def reject(self, request, pk=None):
        return self._moderate(ReviewStatus.REJECTED)

    @extend_schema(parameters=[OpenApiParameter("product", int, required=True)], responses=ReviewSummarySerializer)
    @action(detail=False, methods=["get"], permission_classes=[AllowAny], pagination_class=None, filter_backends=[])
    def summary(self, request):
        product = request.query_params.get("product")
        if not product or not product.isdigit():
            raise ValidationError({"product": "Mahsulot ID si kerak."})
        approved = Review.objects.filter(product_id=int(product), status=ReviewStatus.APPROVED)
        stats = approved.aggregate(count=Count("id"), average=Avg("rating"))
        by_rating = dict(approved.values_list("rating").annotate(n=Count("id")))
        return Response(
            {
                "count": stats["count"],
                "average": round(stats["average"], 2) if stats["average"] is not None else None,
                "distribution": {str(i): by_rating.get(i, 0) for i in range(1, 6)},
            }
        )
