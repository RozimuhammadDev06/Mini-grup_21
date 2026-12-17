from core.services.products import MAX_COMPARE_PRODUCTS, build_comparison

from .serializers import ProductListSerializer


def comparison_payload(products, context):
    """Solishtirish javobi: mahsulotlar + narx + xususiyatlar jadvali + farqlar + afzalliklar."""
    data = build_comparison(products)
    advantages = data.pop("advantages")
    items = []
    for item in ProductListSerializer(products, many=True, context=context).data:
        item = dict(item)
        item["advantages"] = advantages.get(item["id"], [])
        items.append(item)
    return {"count": len(products), "max_items": MAX_COMPARE_PRODUCTS, "products": items, **data}
