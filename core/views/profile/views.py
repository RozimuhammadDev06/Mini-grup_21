from django.contrib.auth import update_session_auth_hash
from django.db import transaction
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.generics import RetrieveUpdateAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from core.models import Address, Order, WishlistItem

from core.filters.profile.filters import OrderFilter
from core.serializers.profile.serializers import (
    AddressSerializer,
    OrderDetailSerializer,
    OrderListSerializer,
    PasswordChangeSerializer,
    ProfileSerializer,
    WishlistItemSerializer,
)


class PasswordChangeView(APIView):
    @extend_schema(request=PasswordChangeSerializer, responses={200: None}, tags=["profil"])
    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        update_session_auth_hash(request, user)
        return Response({"detail": "Parol muvaffaqiyatli yangilandi."})


@extend_schema(tags=["profil"])
class ProfileView(RetrieveUpdateAPIView):
    serializer_class = ProfileSerializer
    http_method_names = ["get", "patch", "put", "head", "options"]

    def get_object(self):
        return self.request.user


@extend_schema(tags=["manzillar"])
class AddressViewSet(viewsets.ModelViewSet):
    serializer_class = AddressSerializer
    filterset_fields = ["region", "city", "district", "is_default"]
    search_fields = ["region", "city", "district", "street", "comment"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Address.objects.none()
        return Address.objects.filter(user=self.request.user).order_by("-is_default", "-created_at")

    @transaction.atomic
    def perform_create(self, serializer):
        user = self.request.user
        make_default = serializer.validated_data.get("is_default", False) or not user.addresses.exists()
        address = serializer.save(user=user, is_default=make_default)
        if make_default:
            user.addresses.exclude(pk=address.pk).update(is_default=False)

    @transaction.atomic
    def perform_update(self, serializer):
        instance = serializer.instance
        if instance.is_default and serializer.validated_data.get("is_default") is False:
            raise serializers.ValidationError(
                {"is_default": "Asosiy manzilni o'chirish uchun boshqa manzilni asosiy qiling."}
            )
        address = serializer.save()
        if address.is_default:
            self.request.user.addresses.exclude(pk=address.pk).update(is_default=False)

    @transaction.atomic
    def perform_destroy(self, instance):
        was_default = instance.is_default
        user = self.request.user
        instance.delete()
        if was_default:
            nxt = user.addresses.order_by("-created_at").first()
            if nxt:
                nxt.is_default = True
                nxt.save(update_fields=["is_default"])

    @extend_schema(request=None, responses=AddressSerializer)
    @action(detail=True, methods=["post"], url_path="set-default")
    @transaction.atomic
    def set_default(self, request, pk=None):
        address = self.get_object()
        request.user.addresses.exclude(pk=address.pk).update(is_default=False)
        address.is_default = True
        address.save(update_fields=["is_default"])
        return Response(self.get_serializer(address).data)


@extend_schema(tags=["wishlist"])
class WishlistViewSet(
    mixins.ListModelMixin, mixins.CreateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet
):
    serializer_class = WishlistItemSerializer
    lookup_field = "product_id"
    lookup_value_regex = r"\d+"
    search_fields = ["product__name_uz", "product__name_ru", "product__sku"]
    ordering_fields = ["created_at"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return WishlistItem.objects.none()
        return (
            WishlistItem.objects.filter(user=self.request.user)
            .order_by("-created_at")
            .select_related("product")
            .prefetch_related("product__images", "product__variants__prices")
        )

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


@extend_schema(tags=["buyurtmalar"])
class OrderViewSet(viewsets.ReadOnlyModelViewSet):
    filterset_class = OrderFilter
    search_fields = ["order_number", "items__product_name_snapshot", "items__sku_snapshot"]
    ordering_fields = ["created_at", "total", "status"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Order.objects.none()
        return (
            Order.objects.filter(user=self.request.user)
            .prefetch_related("items", "payments", "status_history")
            .distinct()
        )

    def get_serializer_class(self):
        return OrderDetailSerializer if self.action == "retrieve" else OrderListSerializer
