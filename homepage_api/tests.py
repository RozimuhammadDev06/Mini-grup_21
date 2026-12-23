from datetime import timedelta
from decimal import Decimal

from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APITestCase

from core.models import (
    Banner, Brand, Category, Order, OrderItem, Price, Product, ProductImage, ProductVariant,
    Review, SellerDiscount, Stock, Unit, User, Warehouse, WishlistItem,
)
from homepage_api.selectors import HomepageSelectors

URL = "/api/v1/homepage/"
PATHS = [
    "", "categories/", "popular-products/", "best-selling/", "new-arrivals/", "discounted-products/",
    "latest-news/", "special-offers/", "featured-products/", "top-brands/", "recommended-products/",
]


class HomepageTests(APITestCase):
    def setUp(self):
        cache.clear()
        now = timezone.now()
        self.users = [User.objects.create_user(f"u{i}", password="x-12345678") for i in range(4)]
        root = Category.objects.create(slug="root", name_uz="Ildiz", name_ru="Root")
        self.child = Category.objects.create(slug="child", name_uz="Bola", name_ru="Child", parent=root)
        self.unit = Unit.objects.create(code="qop", name_ru="qop")
        self.brand = Brand.objects.create(name="Brend", slug="brend")
        self.wh = Warehouse.objects.create(name="Asosiy")
        self.a = self.make_product("A", "100000", qty=10, old="150000")
        self.b = self.make_product("B", "50000", qty=0)
        for i in range(3):
            Review.objects.create(user=self.users[i], product=self.a, rating=5, status="approved")
        Review.objects.create(user=self.users[3], product=self.a, rating=1, status="pending")
        self.order = self.make_order("ZK-1", "delivered", self.a, "3")
        WishlistItem.objects.create(user=self.users[0], product=self.a)
        WishlistItem.objects.create(user=self.users[1], product=self.a)
        Banner.objects.create(title="Yangilik", image_url="https://x.example/a.jpg", position="news")
        Banner.objects.create(title="Aksiya", image_url="https://x.example/b.jpg", position="home_top")
        SellerDiscount.objects.create(
            name="10%", discount_type="percent", value=10, product=self.b, starts_at=now - timedelta(days=1)
        )

    def make_product(self, name, price, qty, old=None):
        product = Product.objects.create(
            sku=name, category=self.child, brand=self.brand, unit=self.unit,
            name_uz=name, name_ru=name, slug=name.lower(), is_hit=True,
        )
        variant = ProductVariant.objects.create(product=product, sku=f"V{name}", is_default=True)
        Price.objects.create(variant=variant, price=Decimal(price), old_price=Decimal(old) if old else None)
        Stock.objects.create(variant=variant, warehouse=self.wh, quantity=Decimal(qty))
        ProductImage.objects.create(product=product, image_url="https://x.example/p.jpg", is_main=True)
        return product

    def make_order(self, number, status, product, qty):
        order = Order.objects.create(
            order_number=number, user=self.users[0], status=status, subtotal=1, total=1, delivery_method="courier"
        )
        OrderItem.objects.create(
            order=order, variant=product.variants.first(), product_name_snapshot=product.name_uz,
            sku_snapshot="x", quantity=Decimal(qty), unit_price=1, line_total=1,
        )
        return order

    def test_all_endpoints_are_public_and_ok(self):
        for path in PATHS:
            self.assertEqual(self.client.get(URL + path).status_code, 200, path)

    def test_best_selling_not_multiplied_by_reviews_and_skips_cancelled(self):
        self.make_order("ZK-2", "cancelled", self.a, "5")
        sold = {p.sku: p.sold_quantity for p in HomepageSelectors.get_best_selling_products()}
        self.assertEqual(sold["A"], Decimal("3"))
        self.assertNotIn("B", sold)

    def test_popular_counts_only_approved_reviews(self):
        product = next(p for p in HomepageSelectors.get_popular_products() if p.sku == "A")
        self.assertEqual((product.reviews_count, product.wishlist_count), (3, 2))
        self.assertEqual(float(product.avg_rating), 5.0)

    def test_prices_and_discounts(self):
        data = self.client.get(URL).data
        card_a = next(x for x in data["popular_products"] if x["sku"] == "A")
        self.assertEqual((card_a["price"], card_a["old_price"], card_a["discount_percent"]), ("100000.00", "150000.00", 33))
        self.assertTrue(card_a["in_stock"])
        card_b = next(x for x in data["discounted_products"] if x["sku"] == "B")
        self.assertEqual((card_b["price"], card_b["discount_percent"]), ("45000.00", 10))
        self.assertFalse(card_b["in_stock"])

    def test_sections_and_limit_params(self):
        data = self.client.get(URL, {"sections": "categories,top_brands,bogus", "limit": "abc"}).data
        self.assertEqual(sorted(data), ["categories", "top_brands"])
        self.assertEqual(self.client.get(URL, {"sections": "bogus"}).status_code, 200)

    def test_top_brands_counts(self):
        brand = HomepageSelectors.get_top_brands().get(slug="brend")
        self.assertEqual((brand.sold_count, brand.products_count), (Decimal("3"), 2))

    def test_categories_have_children_and_counts(self):
        data = self.client.get(URL, {"sections": "categories"}).data["categories"]
        self.assertEqual(data[0]["slug"], "root")
        self.assertEqual(data[0]["children"][0]["slug"], "child")

    def test_special_offers_and_news(self):
        data = self.client.get(URL, {"sections": "latest_news,special_offers"}).data
        self.assertEqual(data["latest_news"][0]["title"], "Yangilik")
        self.assertEqual(data["special_offers"]["banners"][0]["title"], "Aksiya")
        self.assertEqual(len(data["special_offers"]["discounts"]), 1)

    def test_section_endpoints_are_paginated(self):
        data = self.client.get(URL + "new-arrivals/", {"page_size": 1}).data
        self.assertEqual((data["count"], len(data["results"])), (2, 1))

    def test_recommended_for_user_prefers_wishlist_category(self):
        self.client.force_authenticate(self.users[0])
        data = self.client.get(URL + "recommended-products/").data
        self.assertEqual(data["results"][0]["sku"], "A")

    def test_cache_hit(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        self.client.get(URL, {"sections": "popular_products"})
        with CaptureQueriesContext(connection) as queries:
            self.client.get(URL, {"sections": "popular_products"})
        self.assertEqual(len(queries), 0)
