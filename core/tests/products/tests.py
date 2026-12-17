from datetime import timedelta
from decimal import Decimal

from django.utils import timezone
from rest_framework.test import APITestCase

from core.models import (
    Attribute, Brand, Category, Price, Product, ProductAttributeValue, ProductImage,
    ProductVariant, Review, Stock, Unit, User, Warehouse,
)

P = "/api/v1/products/"
C = "/api/v1/categories/"
B = "/api/v1/brands/"
CMP = "/api/v1/comparison/"


class ProductsBase(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user("ali", password="x-12345678")
        self.other = User.objects.create_user("vali", password="x-12345678")
        self.unit = Unit.objects.create(code="dona", name_ru="шт")
        self.wh = Warehouse.objects.create(name="Asosiy")
        self.root = Category.objects.create(slug="qurilish", name_uz="Qurilish", name_ru="Стройка")
        self.child = Category.objects.create(slug="sement", name_uz="Sement", name_ru="Цемент", parent=self.root)
        self.other_cat = Category.objects.create(slug="asbob", name_uz="Asbob", name_ru="Инструмент")
        self.hidden_cat = Category.objects.create(slug="yashirin", name_uz="Y", name_ru="Y", is_active=False)
        self.b1 = Brand.objects.create(name="Alfa", slug="alfa")
        self.b2 = Brand.objects.create(name="Beta", slug="beta")
        self.a = self.make("A", self.child, self.b1, 100, stock=5, warranty=12, specs={"rang": "kulrang"})
        self.b = self.make("B", self.child, self.b2, 200, stock=0, warranty=24, specs={"rang": "oq"})
        self.c = self.make("C", self.root, self.b1, 300, stock=3, old=400)
        self.d = self.make("D", self.other_cat, self.b2, 50, stock=1)

    def make(self, name, category, brand, price, stock=0, old=None, warranty=0, specs=None, active=True):
        product = Product.objects.create(
            sku=f"SKU-{name}", category=category, brand=brand, unit=self.unit, name_uz=name, name_ru=name,
            slug=f"p-{name.lower()}", warranty_months=warranty, specs=specs, is_active=active,
        )
        variant = ProductVariant.objects.create(product=product, sku=f"V-{name}", is_default=True)
        Price.objects.create(variant=variant, price=price, old_price=old)
        Stock.objects.create(variant=variant, warehouse=self.wh, quantity=stock)
        return product

    def review(self, product, user, rating, status="approved"):
        return Review.objects.create(product=product, user=user, rating=rating, status=status)

    def names(self, response):
        return [r["name_ru"] for r in response.data["results"]]


class ProductListTests(ProductsBase):
    def test_public_list_with_basic_data(self):
        ProductImage.objects.create(product=self.a, image_url="http://x/1.jpg", sort_order=1)
        ProductImage.objects.create(product=self.a, image_url="http://x/main.jpg", sort_order=2, is_main=True)
        r = self.client.get(P)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["count"], 4)
        item = next(x for x in r.data["results"] if x["name_ru"] == "A")
        self.assertEqual(Decimal(item["price"]), Decimal("100"))
        self.assertEqual(item["main_image"], "http://x/main.jpg")
        self.assertEqual((item["category"]["slug"], item["brand"]["name"], item["unit"]), ("sement", "Alfa", "dona"))
        self.assertTrue(item["in_stock"])
        c = next(x for x in r.data["results"] if x["name_ru"] == "C")
        self.assertEqual(c["discount_percent"], 25)

    def test_inactive_hidden(self):
        self.make("X", self.child, self.b1, 10, active=False)
        self.make("Y", self.hidden_cat, self.b1, 10)
        self.assertEqual(self.client.get(P).data["count"], 4)

    def test_pagination(self):
        r = self.client.get(P, {"page_size": 3})
        self.assertEqual((len(r.data["results"]), r.data["count"]), (3, 4))
        self.assertEqual(len(self.client.get(P, {"page_size": 3, "page": 2}).data["results"]), 1)

    def test_ordering(self):
        self.assertEqual(self.names(self.client.get(P, {"ordering": "price"})), ["D", "A", "B", "C"])
        self.assertEqual(self.names(self.client.get(P, {"ordering": "-price"})), ["C", "B", "A", "D"])
        self.assertEqual(self.names(self.client.get(P, {"ordering": "name_ru"})), ["A", "B", "C", "D"])
        self.review(self.a, self.user, 3)
        self.review(self.b, self.user, 5)
        self.assertEqual(self.names(self.client.get(P, {"ordering": "-rating"}))[:2], ["B", "A"])

    def test_price_uses_current_price_only(self):
        variant = self.a.variants.first()
        Price.objects.filter(variant=variant).update(valid_to=timezone.now() - timedelta(days=1))
        Price.objects.create(variant=variant, price=150, valid_from=timezone.now() - timedelta(hours=1))
        Price.objects.create(variant=variant, price=1, valid_from=timezone.now() + timedelta(days=5))
        r = self.client.get(P, {"search": "A", "category": self.child.pk})
        a = next(x for x in r.data["results"] if x["name_ru"] == "A")
        self.assertEqual(Decimal(a["price"]), Decimal("150"))

    def test_search(self):
        self.assertEqual(self.names(self.client.get(P, {"search": "SKU-C"})), ["C"])
        self.assertEqual(sorted(self.names(self.client.get(P, {"search": "Beta"}))), ["B", "D"])


class ProductFilterTests(ProductsBase):
    def test_price_range(self):
        self.assertEqual(sorted(self.names(self.client.get(P, {"min_price": 100, "max_price": 200}))), ["A", "B"])
        self.assertEqual(self.names(self.client.get(P, {"min_price": 250})), ["C"])
        self.assertEqual(self.names(self.client.get(P, {"max_price": 60})), ["D"])

    def test_category_includes_subcategories(self):
        r = self.client.get(P, {"category": self.root.pk})
        self.assertEqual(sorted(self.names(r)), ["A", "B", "C"])
        self.assertEqual(sorted(self.names(self.client.get(P, {"category": self.child.pk}))), ["A", "B"])
        self.assertEqual(sorted(self.names(self.client.get(P, {"category_slug": "qurilish"}))), ["A", "B", "C"])
        self.assertEqual(self.client.get(P, {"category": 9999}).data["count"], 0)

    def test_brand_single_and_multiple(self):
        self.assertEqual(sorted(self.names(self.client.get(P, {"brand": self.b1.pk}))), ["A", "C"])
        self.assertEqual(self.client.get(P, {"brand": f"{self.b1.pk},{self.b2.pk}"}).data["count"], 4)

    def test_rating_only_approved(self):
        self.review(self.a, self.user, 5)
        self.review(self.a, self.other, 3)
        self.review(self.b, self.user, 5, status="pending")
        self.review(self.c, self.user, 2)
        self.assertEqual(self.names(self.client.get(P, {"min_rating": 4})), ["A"])
        self.assertEqual(sorted(self.names(self.client.get(P, {"min_rating": 2}))), ["A", "C"])

    def test_in_stock(self):
        self.assertEqual(sorted(self.names(self.client.get(P, {"in_stock": "true"}))), ["A", "C", "D"])
        self.assertEqual(self.names(self.client.get(P, {"in_stock": "false"})), ["B"])
        Stock.objects.filter(variant__product=self.a).update(reserved_quantity=5)
        self.assertNotIn("A", self.names(self.client.get(P, {"in_stock": "1"})))

    def test_combined_filters_with_pagination(self):
        r = self.client.get(P, {"category": self.root.pk, "brand": self.b1.pk, "min_price": 100,
                                "in_stock": "true", "ordering": "-price", "page_size": 1})
        self.assertEqual(r.data["count"], 2)
        self.assertEqual(self.names(r), ["C"])
        self.assertIsNotNone(r.data["next"])

    def test_flags(self):
        Product.objects.filter(pk=self.d.pk).update(is_hit=True)
        self.assertEqual(self.names(self.client.get(P, {"is_hit": "true"})), ["D"])


class ProductDetailTests(ProductsBase):
    def test_detail(self):
        attr = Attribute.objects.create(code="power", name_ru="Мощность", name_uz="Quvvat", value_type="number", unit=self.unit)
        ProductAttributeValue.objects.create(product=self.a, attribute=attr, value_number=Decimal("1500"))
        ProductImage.objects.create(product=self.a, image_url="http://x/1.jpg", is_main=True)
        variant = self.a.variants.first()
        Price.objects.filter(variant=variant).update(old_price=120)
        r = self.client.get(f"{P}{self.a.pk}/")
        self.assertEqual(r.status_code, 200)
        d = r.data
        self.assertEqual([b["slug"] for b in d["breadcrumbs"]], ["qurilish", "sement"])
        self.assertEqual(d["attributes"][0]["value"], 1500)
        self.assertEqual(d["attributes"][0]["name_uz"], "Quvvat")
        self.assertEqual(d["specs"], {"rang": "kulrang"})
        self.assertEqual(len(d["images"]), 1)
        v = d["variants"][0]
        self.assertEqual((Decimal(str(v["price"])), v["in_stock"], Decimal(str(v["stock_available"]))), (Decimal("100"), True, Decimal("5")))
        self.assertEqual(d["warranty_months"], 12)

    def test_detail_404_for_inactive(self):
        p = self.make("Z", self.child, self.b1, 5, active=False)
        self.assertEqual(self.client.get(f"{P}{p.pk}/").status_code, 404)


class CategoryTests(ProductsBase):
    def test_tree(self):
        r = self.client.get(C)
        self.assertEqual(r.status_code, 200)
        slugs = [x["slug"] for x in r.data]
        self.assertEqual(sorted(slugs), ["asbob", "qurilish"])
        root = next(x for x in r.data if x["slug"] == "qurilish")
        self.assertEqual([c["slug"] for c in root["children"]], ["sement"])
        self.assertEqual((root["products_count"], root["children_count"]), (3, 1))

    def test_flat_and_parent(self):
        self.assertEqual(len(self.client.get(C, {"flat": "true"}).data), 3)
        r = self.client.get(C, {"parent": self.root.pk})
        self.assertEqual([x["slug"] for x in r.data], ["sement"])
        self.assertEqual(self.client.get(C, {"parent": 9999}).status_code, 404)
        self.assertEqual(self.client.get(C, {"parent": "x"}).status_code, 400)

    def test_detail(self):
        r = self.client.get(f"{C}{self.child.pk}/")
        self.assertEqual([b["slug"] for b in r.data["breadcrumbs"]], ["qurilish", "sement"])
        self.assertEqual(self.client.get(f"{C}{self.hidden_cat.pk}/").status_code, 404)

    def test_products_by_category(self):
        r = self.client.get(f"{C}{self.root.pk}/products/", {"ordering": "price"})
        self.assertEqual(self.names(r), ["A", "B", "C"])
        r = self.client.get(f"{C}{self.root.pk}/products/", {"max_price": 150})
        self.assertEqual(self.names(r), ["A"])
        self.assertEqual(self.client.get(f"{C}9999/products/").status_code, 404)

    def test_inactive_parent_hides_children(self):
        Category.objects.filter(pk=self.root.pk).update(is_active=False)
        self.assertEqual(self.client.get(f"{C}{self.child.pk}/").status_code, 404)
        self.assertEqual([x["slug"] for x in self.client.get(C).data], ["asbob"])

    def test_brands(self):
        r = self.client.get(B)
        self.assertEqual({x["name"]: x["products_count"] for x in r.data["results"]}, {"Alfa": 2, "Beta": 2})
        r = self.client.get(B, {"category": self.child.pk})
        self.assertEqual(r.data["count"], 2)
        r = self.client.get(B, {"category": self.other_cat.pk})
        self.assertEqual([x["name"] for x in r.data["results"]], ["Beta"])


class ComparisonTests(ProductsBase):
    def test_stateless_compare(self):
        attr = Attribute.objects.create(code="power", name_ru="Мощность", name_uz="Quvvat", value_type="number")
        ProductAttributeValue.objects.create(product=self.a, attribute=attr, value_number=Decimal("10"))
        ProductAttributeValue.objects.create(product=self.b, attribute=attr, value_number=Decimal("20"))
        self.review(self.a, self.user, 5)
        r = self.client.get(f"{P}compare/", {"ids": f"{self.b.pk},{self.a.pk}"})
        self.assertEqual(r.status_code, 200, r.data)
        d = r.data
        self.assertEqual(d["product_ids"], [self.b.pk, self.a.pk])
        self.assertEqual(d["price_comparison"]["cheapest_product"], self.a.pk)
        self.assertEqual(Decimal(str(d["price_comparison"]["items"][0]["difference"])), Decimal("100"))
        power = next(s for s in d["specifications"] if s["code"] == "power")
        self.assertEqual((power["values"], power["is_different"]), ([20, 10], True))
        rang = next(s for s in d["specifications"] if s["code"] == "spec:rang")
        self.assertEqual(rang["values"], ["oq", "kulrang"])
        self.assertIn("power", d["differences"])
        self.assertIn("warranty_months", d["differences"])
        adv = {p["id"]: [a["code"] for a in p["advantages"]] for p in d["products"]}
        self.assertIn("lowest_price", adv[self.a.pk])
        self.assertIn("in_stock", adv[self.a.pk])
        self.assertIn("longest_warranty", adv[self.b.pk])

    def test_stateless_validation(self):
        self.assertEqual(self.client.get(f"{P}compare/", {"ids": str(self.a.pk)}).status_code, 400)
        self.assertEqual(self.client.get(f"{P}compare/", {"ids": "1,x"}).status_code, 400)
        self.assertEqual(self.client.get(f"{P}compare/", {"ids": f"{self.a.pk},9999"}).status_code, 400)
        ids = ",".join(str(x) for x in range(1, 7))
        self.assertEqual(self.client.get(f"{P}compare/", {"ids": ids}).status_code, 400)

    def test_saved_requires_login(self):
        self.assertIn(self.client.get(CMP).status_code, (401, 403))
        self.assertIn(self.client.post(CMP, {"product": self.a.pk}).status_code, (401, 403))

    def test_saved_flow(self):
        self.client.force_authenticate(self.user)
        r = self.client.get(CMP)
        self.assertEqual((r.status_code, r.data["count"]), (200, 0))
        r = self.client.post(CMP, {"product": self.a.pk})
        self.assertEqual((r.status_code, r.data["count"]), (201, 1))
        r = self.client.post(CMP, {"product": self.a.pk})
        self.assertEqual((r.status_code, r.data["count"]), (200, 1))
        r = self.client.post(CMP, {"product": self.b.pk})
        self.assertEqual(r.data["product_ids"], [self.a.pk, self.b.pk])
        # ro'yxatda belgilanadi, boshqa foydalanuvchida esa yo'q
        flags = {x["name_ru"]: x["is_in_comparison"] for x in self.client.get(P).data["results"]}
        self.assertEqual((flags["A"], flags["C"]), (True, False))
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(CMP).data["count"], 0)
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.delete(f"{CMP}{self.a.pk}/").status_code, 204)
        self.assertEqual(self.client.delete(f"{CMP}{self.a.pk}/").status_code, 404)
        self.assertEqual(self.client.get(CMP).data["product_ids"], [self.b.pk])
        self.assertEqual(self.client.delete(CMP).status_code, 204)
        self.assertEqual(self.client.get(CMP).data["count"], 0)

    def test_limit_and_invalid(self):
        self.client.force_authenticate(self.user)
        extra = [self.make(f"E{i}", self.child, self.b1, 10 + i) for i in range(2)]
        for p in [self.a, self.b, self.c, self.d]:
            self.assertEqual(self.client.post(CMP, {"product": p.pk}).status_code, 201)
        self.assertEqual(self.client.post(CMP, {"product": extra[0].pk}).status_code, 400)
        self.assertEqual(self.client.post(CMP, {"product": 9999}).status_code, 400)
        inactive = self.make("Z", self.child, self.b1, 5, active=False)
        self.client.delete(CMP)
        self.assertEqual(self.client.post(CMP, {"product": inactive.pk}).status_code, 400)
