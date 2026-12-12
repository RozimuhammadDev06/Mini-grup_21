from decimal import Decimal

from rest_framework.test import APITestCase

from core.models import Category, Order, OrderItem, Product, ProductVariant, Review, Unit, User

URL = "/api/v1/reviews/"


class ReviewTestBase(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user("ali", password="x-12345678", first_name="Ali")
        self.other = User.objects.create_user("vali", password="x-12345678")
        self.manager = User.objects.create_user("menejer", password="x-12345678", role="manager")
        self.staff = User.objects.create_user("xodim", password="x-12345678", is_staff=True)
        category = Category.objects.create(slug="cat", name_uz="Kat", name_ru="Kat")
        unit = Unit.objects.create(code="qop", name_ru="qop")
        self.product = Product.objects.create(sku="SKU1", category=category, unit=unit, name_uz="Sement", name_ru="Sement", slug="sement")
        self.product2 = Product.objects.create(sku="SKU2", category=category, unit=unit, name_uz="G'isht", name_ru="G'isht", slug="gisht")
        self.inactive = Product.objects.create(sku="SKU3", category=category, unit=unit, name_uz="Eski", name_ru="Eski", slug="eski", is_active=False)

    def review(self, user, product=None, rating=5, status="approved", **kwargs):
        return Review.objects.create(user=user, product=product or self.product, rating=rating, status=status, **kwargs)


class ReviewTests(ReviewTestBase):

    def test_list_is_public_and_hides_unapproved(self):
        self.review(self.user)
        self.review(self.other, status="pending")
        r = self.client.get(URL)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["count"], 1)
        self.assertEqual(r.data["results"][0]["user"]["username"], "ali")
        self.assertNotIn("phone", r.data["results"][0]["user"])

    def test_owner_sees_own_pending_moderator_sees_all(self):
        self.review(self.other, status="pending")
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(URL).data["count"], 1)
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.get(URL).data["count"], 0)
        self.client.force_authenticate(self.manager)
        self.assertEqual(self.client.get(URL).data["count"], 1)

    def test_create_requires_login(self):
        self.assertIn(self.client.post(URL, {"product": self.product.pk, "rating": 5}).status_code, (401, 403))

    def test_create_is_pending(self):
        self.client.force_authenticate(self.user)
        r = self.client.post(URL, {"product": self.product.pk, "rating": 4, "pros": " arzon ", "status": "approved"})
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual((r.data["status"], r.data["pros"], r.data["user"]["id"]), ("pending", "arzon", self.user.pk))

    def test_validation(self):
        self.client.force_authenticate(self.user)
        for bad in (0, 6, "x"):
            self.assertEqual(self.client.post(URL, {"product": self.product.pk, "rating": bad}).status_code, 400)
        self.assertEqual(self.client.post(URL, {"product": self.inactive.pk, "rating": 5}).status_code, 400)
        self.assertEqual(self.client.post(URL, {"product": 99999, "rating": 5}).status_code, 400)

    def test_one_review_per_product(self):
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.post(URL, {"product": self.product.pk, "rating": 4}).status_code, 201)
        self.assertEqual(self.client.post(URL, {"product": self.product.pk, "rating": 5}).status_code, 400)
        self.assertEqual(self.client.post(URL, {"product": self.product2.pk, "rating": 5}).status_code, 201)

    def test_only_owner_edits_and_edit_goes_to_moderation(self):
        review = self.review(self.user, rating=3)
        url = f"{URL}{review.pk}/"
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.patch(url, {"rating": 1}).status_code, 403)
        self.client.force_authenticate(self.manager)
        self.assertEqual(self.client.patch(url, {"rating": 1}).status_code, 403)
        self.client.force_authenticate(self.user)
        r = self.client.patch(url, {"rating": 1})
        self.assertEqual((r.status_code, r.data["rating"], r.data["status"]), (200, 1, "pending"))

    def test_cannot_move_review_to_other_product(self):
        review = self.review(self.user)
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.patch(f"{URL}{review.pk}/", {"product": self.product2.pk}).status_code, 400)

    def test_delete_permissions(self):
        review = self.review(self.user)
        url = f"{URL}{review.pk}/"
        self.assertIn(self.client.delete(url).status_code, (401, 403))
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.delete(url).status_code, 403)
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.delete(url).status_code, 204)
        review2 = self.review(self.other)
        self.client.force_authenticate(self.staff)
        self.assertEqual(self.client.delete(f"{URL}{review2.pk}/").status_code, 204)

    def test_filters_search_ordering_pagination(self):
        self.review(self.user, rating=5, body="ajoyib sement")
        self.review(self.other, rating=2, body="yomon")
        self.review(self.user, product=self.product2, rating=4, pros="arzon")
        self.assertEqual(self.client.get(URL, {"product": self.product.pk}).data["count"], 2)
        self.assertEqual(self.client.get(URL, {"min_rating": 4}).data["count"], 2)
        self.assertEqual(self.client.get(URL, {"search": "ajoyib"}).data["count"], 1)
        self.assertEqual(self.client.get(URL, {"ordering": "rating"}).data["results"][0]["rating"], 2)
        self.assertEqual(len(self.client.get(URL, {"page_size": 2}).data["results"]), 2)


class ReviewExtraTests(ReviewTestBase):
    def purchase(self, user, product, status="delivered"):
        variant, _ = ProductVariant.objects.get_or_create(product=product, sku=f"VAR-{product.pk}", defaults={"is_default": True})
        order = Order.objects.create(order_number=f"ZK-{Order.objects.count() + 1:06d}", user=user, status=status,
                                     subtotal=Decimal("100"), total=Decimal("100"), delivery_method="courier")
        return OrderItem.objects.create(order=order, variant=variant, product_name_snapshot=product.name_uz,
                                        sku_snapshot=variant.sku, quantity=1, unit_price=Decimal("100"), line_total=Decimal("100"))

    def test_verified_purchase_is_detected(self):
        item = self.purchase(self.user, self.product)
        self.client.force_authenticate(self.user)
        r = self.client.post(URL, {"product": self.product.pk, "rating": 5})
        self.assertTrue(r.data["is_verified_purchase"])
        self.assertEqual(Review.objects.get(pk=r.data["id"]).order_item, item)

    def test_undelivered_order_is_not_verified(self):
        self.purchase(self.user, self.product, status="new")
        self.client.force_authenticate(self.user)
        self.assertFalse(self.client.post(URL, {"product": self.product.pk, "rating": 5}).data["is_verified_purchase"])

    def test_images(self):
        self.client.force_authenticate(self.user)
        r = self.client.post(URL, {"product": self.product.pk, "rating": 5, "image_urls": ["https://img.example.com/1.jpg"]}, format="json")
        self.assertEqual(r.data["images"], ["https://img.example.com/1.jpg"])
        r = self.client.patch(f"{URL}{r.data['id']}/", {"image_urls": ["https://img.example.com/2.jpg"]}, format="json")
        self.assertEqual(r.data["images"], ["https://img.example.com/2.jpg"])
        too_many = [f"https://img.example.com/{i}.jpg" for i in range(6)]
        self.assertEqual(self.client.post(URL, {"product": self.product2.pk, "rating": 5, "image_urls": too_many}, format="json").status_code, 400)
        self.assertEqual(self.client.post(URL, {"product": self.product2.pk, "rating": 5, "image_urls": ["rasm"]}, format="json").status_code, 400)

    def test_moderation(self):
        review = self.review(self.user, status="pending")
        url = f"{URL}{review.pk}/"
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.post(f"{url}approve/").status_code, 403)
        self.client.force_authenticate(self.manager)
        self.assertEqual(self.client.post(f"{url}approve/").data["status"], "approved")
        self.assertEqual(self.client.post(f"{url}reject/").data["status"], "rejected")

    def test_summary(self):
        self.review(self.user, rating=5)
        self.review(self.other, rating=4)
        self.review(self.manager, rating=1, status="pending")
        r = self.client.get(f"{URL}summary/", {"product": self.product.pk})
        self.assertEqual((r.status_code, r.data["count"], r.data["average"]), (200, 2, 4.5))
        self.assertEqual((r.data["distribution"]["5"], r.data["distribution"]["1"]), (1, 0))
        self.assertEqual(self.client.get(f"{URL}summary/").status_code, 400)
