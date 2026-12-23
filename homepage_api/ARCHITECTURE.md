# 4.1. Home Page API — Arxitektura va Texnik Loyiha

Ushbu hujjat `Mini-grup_21` (`origin/main` — `core/models/*`) modellari asosida Bosh sahifa (**Home Page API**) uchun mo'ljallangan modulli arxitektura, ma'lumotlar oqimi, API endpoint'lar va optimallashtirish strategiyasini belgilaydi.

---

## 1. Umumiy Arxitektura (Layered Architecture)

```mermaid
flowchart LR
    Client["Frontend / Mobile Client"] --> URLs["urls.py (Unified + 10 Section Endpoints)"]
    URLs --> Views["views.py (DRF APIView & ListAPIView + OpenAPI)"]
    Views --> Pagination["pagination.py (HomepageSectionPagination)"]
    Views --> Services["services.py (HomepageService, Cache, Section Filter)"]
    Services --> Selectors["selectors.py (Optimized ORM Queries)"]
    Selectors --> Models["core/models/* (Catalog, Order, Review, Discount, Common)"]
    Services --> Cache[("Django Cache")]
```

### Qatlamlar vazifasi
1. **`urls.py`** — Yagona `/api/v1/homepage/` hamda 10 ta bo'limning alohida sahifalanuvchi (paginated) endpoint'larini ulaydi.
2. **`views.py`** — `AllowAny` ruxsatiga ega read-only DRF view'lar va `drf-spectacular` (`@extend_schema`) hujjatlari.
3. **`services.py`** — Yagona homepage javobini yig'ish, `?sections=` bo'yicha qisman yuklash, `?limit=` cheklovi va anonim bo'limlarni keshlash.
4. **`selectors.py`** — `core.models` ustida `select_related`, `Prefetch`, `Subquery`, `OuterRef` va agregatsiyalar (`Count`, `Avg`, `Sum`, `Coalesce`) bilan N+1 muammosisiz so'rovlar.
5. **`serializers.py`** — Faqat bosh sahifa kartochkalari uchun kerakli maydonlarni qaytaruvchi yengil serializer'lar (`ProductCardSerializer`, `CategoryCardSerializer`, `BrandCardSerializer` va h.k.).

---

## 2. `core/models` bilan Bo'limlar Mosligi (Mapping)

| # | Bo'lim | Foydalaniladigan `core/models` | Dinamik mantiq |
|---|---|---|---|
| 1 | **Product Categories** | `Category`, `Product` | `is_active=True`, `parent__isnull=True`, `sort_order` bo'yicha saralash, faol mahsulotlar soni (`products_count`) va `children` |
| 2 | **Popular Products** | `Product`, `Review`, `WishlistItem`, `ProductImage`, `Price`, `Stock` | `is_hit`, tasdiqlangan sharhlar (`ReviewStatus.APPROVED`) soni/reytingi va `WishlistItem` soni bo'yicha reytinglash |
| 3 | **Best Selling Products** | `Product`, `OrderItem`, `Order` | Bekor qilinmagan/qaytarilmagan (`OrderStatus.DELIVERED` / faol buyurtmalar) `OrderItem.quantity` yig'indisi bo'yicha |
| 4 | **New Arrivals** | `Product` | `is_active=True`, `-is_new` va `-created_at` bo'yicha eng yangi mahsulotlar |
| 5 | **Discounted Products** | `Product`, `ProductVariant`, `Price`, `SellerDiscount` | `Price.old_price > Price.price` yoki faol `SellerDiscount` (mahsulot/kategoriya/brend bo'yicha) mavjud mahsulotlar |
| 6 | **Latest News** | `Banner` *(va kengaytirish tavsiyasi)* | `Banner` (`position__in=["news", "home_news"]`, `is_active=True`, vaqt oralig'ida). *Eslatma: `core/models` da alohida `News` modeli yo'q; boy maqola matni kerak bo'lsa `core/models/common/umumiy.py` ga `News` modeli qo'shish tavsiya etiladi.* |
| 7 | **Special Offers** | `Banner`, `SellerDiscount`, `PlatformPromoCode` | Faol aksiya bannerlari (`home_top`, `home_middle`, `special_offer`) + faol `SellerDiscount` kampaniyalari |
| 8 | **Featured Products** | `Product`, `Setting`, `Review` | `Setting(key="homepage_featured_product_ids")` dagi ID lar ustuvorligi, aks holda `is_hit=True` va yuqori reytingli mahsulotlar |
| 9 | **Top Brands** | `Brand`, `Product`, `OrderItem` | `is_active=True`, faol mahsulotlar soni va sotilgan birliklar (`sold_count`) bo'yicha saralash |
| 10 | **Recommended Products** | `Product`, `OrderItem`, `WishlistItem`, `CartItem`, `Review`, `Stock` | Avtorizatsiyadan o'tgan foydalanuvchi uchun buyurtma/wishlist/savat kategoriya va brendlariga mos + omborda mavjud mahsulotlar; mehmon uchun yuqori reytingli top mahsulotlar |

---

## 3. API Endpoint'lar Ro'yxati

### Yagona Endpoint
- `GET /api/v1/homepage/`
  - Query parametrlar:
    - `sections` (ixtiyoriy, vergul bilan): masalan `?sections=categories,popular_products,discounted_products`
    - `limit` (ixtiyoriy, default: `8`, max: `20`): har bir bo'limdagi elementlar soni

### Alohida Paginated Endpoint'lar (`page`, `page_size`)
- `GET /api/v1/homepage/categories/`
- `GET /api/v1/homepage/popular-products/`
- `GET /api/v1/homepage/best-selling/`
- `GET /api/v1/homepage/new-arrivals/`
- `GET /api/v1/homepage/discounted-products/`
- `GET /api/v1/homepage/latest-news/`
- `GET /api/v1/homepage/special-offers/`
- `GET /api/v1/homepage/featured-products/`
- `GET /api/v1/homepage/top-brands/`
- `GET /api/v1/homepage/recommended-products/`

---

## 4. Optimallashtirish Strategiyasi

1. **N+1 Query Oldini Olish**:
   - `Product` so'rovlarida `select_related("category", "brand", "unit")`.
   - Asosiy rasm (`ProductImage`), faol variant (`ProductVariant`), narx (`Price`) va ombor qoldig'i (`Stock`) uchun `Prefetch(..., to_attr=...)` va `Subquery`.
2. **DB Darajasida Hisob-kitob (Annotations & Subqueries)**:
   - `retail_price`, `old_price`, `total_available_stock`, `avg_rating`, `reviews_count`, `sold_qty` qiymatlari Python siklida emas, bitta SQL so'rovda hisoblanadi.
3. **Yengil Payload (Minimal Card Fields)**:
   - Bosh sahifa kartochkasida og'ir maydonlar (`description_ru`, `description_uz`, `specs`, `documents`, `attribute_values`) serializatsiya qilinmaydi.
4. **Pagination**:
   - Alohida endpoint'lar `HomepageSectionPagination` (`page_size=12`, `max_page_size=50`) orqali sahifalanadi; yagona endpoint esa `limit` bilan chegaralanadi.
5. **Keshlash (Caching)**:
   - Anonim so'rovlar uchun yagona homepage javobi (`homepage:unified:{limit}:{sections_key}`) 60–300 soniyaga keshlanadi (`django.core.cache`).
   - Shaxsiylashtirilgan `recommended_products` foydalanuvchi autentifikatsiya qilinganda keshdan tashqari dinamik hisoblanadi.

---

## 5. Loyihaga Ulash (Integration)

`src/urls.py` ichiga qo'shish uchun:

```python
urlpatterns = [
    ...
    path("api/v1/homepage/", include("homepage_api.urls")),
]
```

> Eslatma: Ushbu papka `origin/main` dagi `core.models` paket tuzilmasi (`core.models.catalog.katalog`, `core.models.discount.chegirmalar`, `core.models.common.umumiy`, `core.models.order.buyurtmalar`, `core.models.reviews.sharhlar`, `core.models.wishlist.wishlist`) bilan to'liq mos qilib yozilgan.
