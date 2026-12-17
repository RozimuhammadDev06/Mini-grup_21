from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.models import ComparisonItem
from core.serializers.products.comparison import comparison_payload
from core.serializers.products.serializers import ComparisonAddSerializer
from core.services.products import MAX_COMPARE_PRODUCTS, product_compare_queryset, user_comparison_items


def _payload(request):
    ids = list(user_comparison_items(request.user).values_list("product_id", flat=True))
    found = {p.id: p for p in product_compare_queryset().filter(pk__in=ids)}
    products = [found[i] for i in ids if i in found]
    return comparison_payload(products, {"request": request, "comparison_ids": set(ids)})


@extend_schema(tags=["taqqoslash"])
class ComparisonView(APIView):
    """Foydalanuvchining saqlangan solishtirish ro'yxati."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response(_payload(request))

    @extend_schema(request=ComparisonAddSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        """Mahsulotni solishtirishga qo'shish: {"product": id}. Eng ko'pi bilan 4 ta."""
        serializer = ComparisonAddSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product = serializer.validated_data["product"]
        items = user_comparison_items(request.user)
        created = False
        if not items.filter(product=product).exists():
            if items.count() >= MAX_COMPARE_PRODUCTS:
                raise ValidationError(
                    {"product": f"Solishtirish ro'yxatida eng ko'pi bilan {MAX_COMPARE_PRODUCTS} ta mahsulot bo'lishi mumkin."}
                )
            ComparisonItem.objects.create(user=request.user, product=product)
            created = True
        return Response(_payload(request), status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    @extend_schema(operation_id="comparison_clear", responses={204: None})
    def delete(self, request):
        """Ro'yxatni tozalash."""
        ComparisonItem.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(tags=["taqqoslash"])
class ComparisonItemView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(operation_id="comparison_remove_item", responses={204: None})
    def delete(self, request, product_id):
        """Bitta mahsulotni ro'yxatdan olib tashlash."""
        deleted, _ = ComparisonItem.objects.filter(user=request.user, product_id=product_id).delete()
        if not deleted:
            raise NotFound("Bu mahsulot solishtirish ro'yxatida yo'q.")
        return Response(status=status.HTTP_204_NO_CONTENT)
