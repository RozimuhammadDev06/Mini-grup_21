# Mahsulotlar bo'limi uchun yordamchi funksiyalar:
# narx, reyting, ombor, kategoriya daraxti va mahsulotlarni solishtirish.
import json
from collections import defaultdict
from decimal import Decimal

from django.db.models import (
    Avg,
    Count,
    DecimalField,
    Exists,
    F,
    FloatField,
    IntegerField,
    OuterRef,
    Prefetch,
    Q,
    Subquery,
    Sum,
    Value,
)
from django.db.models.functions import Coalesce
from django.utils import timezone

from core.models import (
    Category,
    ComparisonItem,
    Price,
    PriceType,
    Product,
    ProductAttributeValue,
    ProductImage,
    ProductVariant,
    Review,
    ReviewStatus,
    Stock,
)

MIN_COMPARE_PRODUCTS = 2
MAX_COMPARE_PRODUCTS = 4


# --------------------------------------------------------------------------- #
# Mahsulotlar querysetlari
# --------------------------------------------------------------------------- #
def _price_subquery(field):
    """
    Mahsulotning hozirgi chakana narxi (yoki old_price).
    Avval asosiy (default) variant, keyin eng yangi valid_from olinadi.
    """
    now = timezone.now()
    prices = (
        Price.objects.filter(
            variant__product=OuterRef("pk"),
            variant__is_active=True,
            price_type=PriceType.RETAIL,
            valid_from__lte=now,
        )
        .filter(Q(valid_to__isnull=True) | Q(valid_to__gte=now))
        .order_by("-variant__is_default", "-valid_from", "price")
    )
    return Subquery(prices.values(field)[:1], output_field=DecimalField(max_digits=14, decimal_places=2))


def annotate_products(queryset):
    """Mahsulotlarga price, old_price, rating, reviews_count, stock_quantity, in_stock qo'shadi."""
    approved_reviews = (
        Review.objects.filter(product=OuterRef("pk"), status=ReviewStatus.APPROVED).order_by().values("product")
    )
    stocks = Stock.objects.filter(variant__product=OuterRef("pk"), variant__is_active=True)
    return queryset.annotate(
        price=_price_subquery("price"),
        old_price=_price_subquery("old_price"),
        rating=Subquery(approved_reviews.annotate(v=Avg("rating")).values("v"), output_field=FloatField()),
        reviews_count=Coalesce(
            Subquery(approved_reviews.annotate(v=Count("pk")).values("v"), output_field=IntegerField()),
            Value(0),
            output_field=IntegerField(),
        ),
        stock_quantity=Coalesce(
            Subquery(
                stocks.order_by()
                .values("variant__product")
                .annotate(v=Sum(F("quantity") - F("reserved_quantity")))
                .values("v"),
                output_field=DecimalField(max_digits=14, decimal_places=3),
            ),
            Value(Decimal("0")),
            output_field=DecimalField(max_digits=14, decimal_places=3),
        ),
        in_stock=Exists(stocks.filter(quantity__gt=F("reserved_quantity"))),
    )


def _specs_prefetch():
    return Prefetch(
        "attribute_values",
        queryset=ProductAttributeValue.objects.select_related(
            "attribute", "attribute__unit", "attribute_value"
        ).order_by("attribute__sort_order", "attribute_id"),
    )


def product_list_queryset():
    """Ro'yxat uchun: faol mahsulotlar (faol kategoriyada)."""
    qs = (
        Product.objects.filter(is_active=True, category__is_active=True)
        .select_related("category", "brand", "unit")
        .prefetch_related(
            Prefetch("images", queryset=ProductImage.objects.order_by("-is_main", "sort_order", "id"))
        )
    )
    return annotate_products(qs)


def product_detail_queryset():
    variants = (
        ProductVariant.objects.filter(is_active=True)
        .order_by("-is_default", "id")
        .prefetch_related("prices", "stocks", "wholesale_tiers")
    )
    return product_list_queryset().prefetch_related(
        Prefetch("variants", queryset=variants),
        _specs_prefetch(),
        "documents",
    )


def product_compare_queryset():
    return product_list_queryset().prefetch_related(_specs_prefetch())


# --------------------------------------------------------------------------- #
# Narx / ombor / xususiyat yordamchilari (prefetch qilingan obyektlar bilan ishlaydi)
# --------------------------------------------------------------------------- #
def pick_current_price(prices, price_type=PriceType.RETAIL):
    """Prefetch qilingan Price ro'yxatidan hozir amal qiladigan eng yangi narxni tanlaydi."""
    now = timezone.now()
    valid = [
        p
        for p in prices
        if p.price_type == price_type and p.valid_from <= now and (p.valid_to is None or p.valid_to >= now)
    ]
    return max(valid, key=lambda p: p.valid_from, default=None)


def variant_available_stock(stocks):
    total = sum((s.quantity - s.reserved_quantity for s in stocks), Decimal("0"))
    return max(total, Decimal("0"))


def _plain_number(value):
    if value is None:
        return None
    value = Decimal(value)
    return int(value) if value == value.to_integral_value() else float(value)


def attribute_display(pav):
    """ProductAttributeValue -> (qiymat_ru, qiymat_uz)."""
    if pav.attribute_value_id:
        av = pav.attribute_value
        return av.value_ru, (av.value_uz or av.value_ru)
    if pav.value_number is not None:
        value = _plain_number(pav.value_number)
        return value, value
    if pav.value_text:
        return pav.value_text, pav.value_text
    if pav.value_bool is not None:
        return pav.value_bool, pav.value_bool
    return None, None


# --------------------------------------------------------------------------- #
# Kategoriyalar
# --------------------------------------------------------------------------- #
class CategoryIndex:
    def __init__(self, roots, by_id):
        self.roots = roots
        self.by_id = by_id


def get_category_index():
    """
    Barcha faol kategoriyalarni bitta so'rov bilan olib, daraxt quradi.
    Har bir kategoriyada: child_nodes, own_products_count, total_products_count.
    Faol bo'lmagan kategoriya ichidagi bolalar daraxtga kirmaydi.
    """
    cats = list(
        Category.objects.filter(is_active=True)
        .annotate(own_products_count=Count("products", filter=Q(products__is_active=True)))
        .order_by("sort_order", "name_ru", "id")
    )
    all_by_id = {c.id: c for c in cats}
    for c in cats:
        c.child_nodes = []
    roots = []
    for c in cats:
        if c.parent_id is None:
            roots.append(c)
        elif c.parent_id in all_by_id:
            all_by_id[c.parent_id].child_nodes.append(c)

    by_id = {}

    def walk(node):
        by_id[node.id] = node
        total = node.own_products_count
        for child in node.child_nodes:
            if child.id not in by_id:  # tsikldan himoya
                total += walk(child)
        node.total_products_count = total
        return total

    for root in roots:
        walk(root)
    return CategoryIndex(roots, by_id)


def descendant_category_ids(category_id):
    """Kategoriya va uning barcha ichki kategoriyalari id lari. Topilmasa/faol bo'lmasa None."""
    rows = dict(Category.objects.filter(is_active=True).values_list("id", "parent_id"))
    if category_id not in rows:
        return None
    seen = set()
    current = rows[category_id]
    while current is not None:  # yuqoridagi kategoriyalardan biri faol bo'lmasa — yashirin
        if current not in rows or current in seen:
            return None
        seen.add(current)
        current = rows[current]

    children = defaultdict(list)
    for cid, pid in rows.items():
        children[pid].append(cid)
    result = [category_id]
    stack = [category_id]
    while stack:
        for child in children.get(stack.pop(), []):
            result.append(child)
            stack.append(child)
    return result


# --------------------------------------------------------------------------- #
# Solishtirish
# --------------------------------------------------------------------------- #
def user_comparison_items(user):
    return ComparisonItem.objects.filter(
        user=user, product__is_active=True, product__category__is_active=True
    ).order_by("created_at", "id")


def _row(code, name_uz, name_ru, values, values_uz=None, unit=None):
    values_uz = values if values_uz is None else values_uz
    return {
        "code": code,
        "name_uz": name_uz,
        "name_ru": name_ru,
        "unit": unit,
        "values": values,
        "values_uz": values_uz,
        "is_different": len({json.dumps(v, sort_keys=True, default=str) for v in values}) > 1,
    }


def _advantages(products):
    """Har bir mahsulotning boshqalarga nisbatan afzalliklari: {product_id: [{code, label}]}."""
    result = {p.id: [] for p in products}
    if len(products) < 2:
        return result

    def mark(code, label, winners):
        for p in winners:
            result[p.id].append({"code": code, "label": label})

    prices = {p.price for p in products if p.price is not None}
    if len(prices) > 1:
        lowest = min(prices)
        mark("lowest_price", "Eng arzon narx", [p for p in products if p.price == lowest])

    ratings = {p.rating for p in products if p.rating is not None}
    if len(ratings) > 1:
        best = max(ratings)
        mark("highest_rating", "Eng yuqori reyting", [p for p in products if p.rating == best])

    warranties = {p.warranty_months for p in products}
    if len(warranties) > 1:
        longest = max(warranties)
        mark("longest_warranty", "Eng uzoq kafolat", [p for p in products if p.warranty_months == longest])

    stock_flags = {bool(p.in_stock) for p in products}
    if len(stock_flags) > 1:
        mark("in_stock", "Omborda mavjud", [p for p in products if p.in_stock])
    return result


def build_comparison(products):
    """
    Mahsulotlarni solishtirish jadvalini tuzadi.
    `products` — product_compare_queryset() dan olingan, tartiblangan ro'yxat.
    Barcha `values` ro'yxatlari `products` tartibiga mos (indeks bo'yicha).
    """
    n = len(products)

    basic = [
        _row("brand", "Brend", "Бренд", [p.brand.name if p.brand else None for p in products]),
        _row(
            "category",
            "Kategoriya",
            "Категория",
            [p.category.name_ru for p in products],
            [p.category.name_uz for p in products],
        ),
        _row("warranty_months", "Kafolat (oy)", "Гарантия (мес.)", [p.warranty_months for p in products]),
        _row("weight_kg", "Og'irligi (kg)", "Вес (кг)", [_plain_number(p.weight_kg) for p in products]),
    ]

    attr_rows = {}
    spec_rows = {}
    for idx, product in enumerate(products):
        for pav in product.attribute_values.all():
            attr = pav.attribute
            row = attr_rows.setdefault(
                attr.code,
                {
                    "code": attr.code,
                    "name_uz": attr.name_uz or attr.name_ru,
                    "name_ru": attr.name_ru,
                    "unit": attr.unit.code if attr.unit_id else None,
                    "values": [None] * n,
                    "values_uz": [None] * n,
                },
            )
            row["values"][idx], row["values_uz"][idx] = attribute_display(pav)

        specs = product.specs if isinstance(product.specs, dict) else {}
        for key, value in specs.items():
            row = spec_rows.setdefault(
                f"spec:{key}",
                {
                    "code": f"spec:{key}",
                    "name_uz": str(key),
                    "name_ru": str(key),
                    "unit": None,
                    "values": [None] * n,
                    "values_uz": [None] * n,
                },
            )
            row["values"][idx] = value
            row["values_uz"][idx] = value

    specifications = []
    for row in [*attr_rows.values(), *spec_rows.values()]:
        specifications.append(
            _row(row["code"], row["name_uz"], row["name_ru"], row["values"], row["values_uz"], row["unit"])
        )

    prices = [p.price for p in products if p.price is not None]
    cheapest = min(prices) if prices else None
    price_items = []
    for p in products:
        diff = (p.price - cheapest) if (p.price is not None and cheapest is not None) else None
        price_items.append(
            {
                "product": p.id,
                "price": p.price,
                "difference": diff,
                "difference_percent": round(float(diff / cheapest * 100), 1) if diff is not None and cheapest else None,
            }
        )
    cheapest_product = next((p.id for p in products if cheapest is not None and p.price == cheapest), None)

    return {
        "product_ids": [p.id for p in products],
        "price_comparison": {"cheapest_product": cheapest_product, "items": price_items},
        "basic": basic,
        "specifications": specifications,
        "differences": [row["code"] for row in [*basic, *specifications] if row["is_different"]],
        "advantages": _advantages(products),
    }
