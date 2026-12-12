from decimal import Decimal

from rest_framework.test import APITestCase

from core.models import (
    Address,
    Category,
    Order,
    OrderItem,
    OrderStatusHistory,
    Payment,
    Price,
    Product,
    ProductImage,
    ProductVariant,
    Unit,
    User,
    WishlistItem,
)


class PasswordTests(APITestCase):
    url = "/api/v1/users/me/password/"

    def setUp(self):
        self.user = User.objects.create_user("ali", password="Old-pass-123")
        self.client.force_authenticate(self.user)

    def test_success(self):
        r = self.client.post(self.url, {"old_password": "Old-pass-123", "new_password": "New-pass-456!", "confirm_password": "New-pass-456!"})
        self.assertEqual(r.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("New-pass-456!"))

    def test_wrong_old_password(self):
        r = self.client.post(self.url, {"old_password": "bad", "new_password": "New-pass-456!", "confirm_password": "New-pass-456!"})
        self.assertEqual(r.status_code, 400)

    def test_mismatch_weak_and_same(self):
        post = lambda n, c: self.client.post(self.url, {"old_password": "Old-pass-123", "new_password": n, "confirm_password": c})
        self.assertEqual(post("New-pass-456!", "boshqa").status_code, 400)
        self.assertEqual(post("123", "123").status_code, 400)
        self.assertEqual(post("Old-pass-123", "Old-pass-123").status_code, 400)

    def test_requires_login(self):
        self.client.force_authenticate(None)
        self.assertIn(self.client.post(self.url, {}).status_code, (401, 403))


class ProfileTests(APITestCase):
    url = "/api/v1/users/me/"

    def setUp(self):
        self.user = User.objects.create_user("ali", password="x-12345678", phone="+998901112233", is_phone_verified=True)
        User.objects.create_user("vali", password="x-12345678", phone="+998909998877", email="band@example.com")
        User.objects.create_user("bek", password="x-12345678")
        self.client.force_authenticate(self.user)

    def test_get(self):
        r = self.client.get(self.url)
        self.assertEqual(r.data["username"], "ali")
        self.assertNotIn("password", r.data)

    def test_patch(self):
        r = self.client.patch(self.url, {"first_name": "Aziz", "email": "YANGI@Example.com", "language": "ru",
                                         "avatar_url": "https://img.example.com/me.png"}, format="json")
        self.assertEqual(r.status_code, 200, r.data)
        self.user.refresh_from_db()
        self.assertEqual((self.user.first_name, self.user.email, self.user.language), ("Aziz", "yangi@example.com", "ru"))

    def test_phone_change_resets_verification(self):
        self.client.patch(self.url, {"phone": "+998905556677"}, format="json")
        self.user.refresh_from_db()
        self.assertEqual(self.user.phone, "+998905556677")
        self.assertFalse(self.user.is_phone_verified)

    def test_clear_phone(self):
        self.assertEqual(self.client.patch(self.url, {"phone": ""}, format="json").status_code, 200)
        self.assertEqual(self.client.patch(self.url, {"phone": None}, format="json").status_code, 200)
        self.user.refresh_from_db()
        self.assertIsNone(self.user.phone)

    def test_read_only_fields(self):
        self.client.patch(self.url, {"username": "hack", "role": "admin"}, format="json")
        self.user.refresh_from_db()
        self.assertEqual((self.user.username, self.user.role), ("ali", "customer"))

    def test_validation_errors(self):
        self.assertEqual(self.client.patch(self.url, {"phone": "123"}, format="json").status_code, 400)
        self.assertEqual(self.client.patch(self.url, {"phone": "+998909998877"}, format="json").status_code, 400)
        self.assertEqual(self.client.patch(self.url, {"email": "BAND@example.com"}, format="json").status_code, 400)
        self.assertEqual(self.client.patch(self.url, {"language": "de"}, format="json").status_code, 400)


class AddressTests(APITestCase):
    url = "/api/v1/users/me/addresses/"
    data = {"region": "Toshkent", "city": "Toshkent", "district": "Chilonzor", "street": "Bunyodkor", "house": "1"}

    def setUp(self):
        self.user = User.objects.create_user("ali", password="x-12345678")
        self.other = User.objects.create_user("vali", password="x-12345678")
        self.client.force_authenticate(self.user)

    def test_crud_and_first_is_default(self):
        r = self.client.post(self.url, self.data)
        self.assertEqual(r.status_code, 201)
        self.assertTrue(r.data["is_default"])
        pk = r.data["id"]
        self.assertEqual(self.client.patch(f"{self.url}{pk}/", {"street": "Navoiy"}).data["street"], "Navoiy")
        self.assertEqual(self.client.get(self.url).data["count"], 1)
        self.assertEqual(self.client.delete(f"{self.url}{pk}/").status_code, 204)

    def test_set_default_keeps_single_default(self):
        a = self.client.post(self.url, self.data).data["id"]
        b = self.client.post(self.url, {**self.data, "street": "Boshqa"}).data["id"]
        self.assertFalse(Address.objects.get(pk=b).is_default)
        self.assertEqual(self.client.post(f"{self.url}{b}/set-default/").status_code, 200)
        self.assertTrue(Address.objects.get(pk=b).is_default)
        self.assertFalse(Address.objects.get(pk=a).is_default)

    def test_cannot_unset_default_directly(self):
        a = self.client.post(self.url, self.data).data["id"]
        self.assertEqual(self.client.patch(f"{self.url}{a}/", {"is_default": False}).status_code, 400)

    def test_deleting_default_promotes_another(self):
        a = self.client.post(self.url, self.data).data["id"]
        b = self.client.post(self.url, {**self.data, "street": "Boshqa"}).data["id"]
        self.client.delete(f"{self.url}{a}/")
        self.assertTrue(Address.objects.get(pk=b).is_default)

    def test_other_users_address_hidden(self):
        addr = Address.objects.create(user=self.other, **self.data)
        self.assertEqual(self.client.get(f"{self.url}{addr.pk}/").status_code, 404)
        self.assertEqual(self.client.delete(f"{self.url}{addr.pk}/").status_code, 404)

    def test_validation(self):
        self.assertEqual(self.client.post(self.url, {"region": "x"}).status_code, 400)
        self.assertEqual(self.client.post(self.url, {**self.data, "latitude": "95"}).status_code, 400)


class WishlistTests(APITestCase):
    url = "/api/v1/users/me/wishlist/"

    def setUp(self):
        self.user = User.objects.create_user("ali", password="x-12345678")
        self.other = User.objects.create_user("vali", password="x-12345678")
        category = Category.objects.create(slug="cat", name_uz="Kat", name_ru="Kat")
        unit = Unit.objects.create(code="sht", name_ru="sht")
        self.product = Product.objects.create(sku="SKU1", category=category, unit=unit, name_uz="Sement", name_ru="Sement", slug="sement")
        variant = ProductVariant.objects.create(product=self.product, sku="VAR1", is_default=True)
        Price.objects.create(variant=variant, price=Decimal("150000"))
        ProductImage.objects.create(product=self.product, image_url="https://img.example.com/a.jpg", is_main=True)
        self.inactive = Product.objects.create(sku="SKU2", category=category, unit=unit, name_uz="Eski", name_ru="Eski", slug="eski", is_active=False)
        self.client.force_authenticate(self.user)

    def test_add_list_remove_and_duplicate(self):
        self.assertEqual(self.client.post(self.url, {"product_id": self.product.pk}).status_code, 201)
        self.assertEqual(self.client.post(self.url, {"product_id": self.product.pk}).status_code, 400)
        item = self.client.get(self.url).data["results"][0]
        self.assertEqual(item["product"]["image_url"], "https://img.example.com/a.jpg")
        self.assertEqual(Decimal(str(item["product"]["price"])), Decimal("150000"))
        self.assertEqual(self.client.delete(f"{self.url}{self.product.pk}/").status_code, 204)
        self.assertEqual(WishlistItem.objects.count(), 0)

    def test_unknown_or_inactive_product(self):
        self.assertEqual(self.client.post(self.url, {"product_id": 99999}).status_code, 400)
        self.assertEqual(self.client.post(self.url, {"product_id": self.inactive.pk}).status_code, 400)

    def test_other_users_items_hidden(self):
        WishlistItem.objects.create(user=self.other, product=self.product)
        self.assertEqual(self.client.get(self.url).data["count"], 0)
        self.assertEqual(self.client.delete(f"{self.url}{self.product.pk}/").status_code, 404)


class OrderTests(APITestCase):
    url = "/api/v1/users/me/orders/"

    def setUp(self):
        self.user = User.objects.create_user("ali", password="x-12345678")
        self.other = User.objects.create_user("vali", password="x-12345678")
        category = Category.objects.create(slug="cat", name_uz="Kat", name_ru="Kat")
        unit = Unit.objects.create(code="qop", name_ru="qop")
        cement = Product.objects.create(sku="SKU1", category=category, unit=unit, name_uz="Sement", name_ru="Sement", slug="sement")
        brick = Product.objects.create(sku="SKU2", category=category, unit=unit, name_uz="G'isht", name_ru="G'isht", slug="gisht")
        self.delivered = self.make_order(self.user, cement, "delivered", "ZK-000001")
        self.new = self.make_order(self.user, brick, "new", "ZK-000002")
        self.foreign = self.make_order(self.other, cement, "new", "ZK-000003")
        self.client.force_authenticate(self.user)

    @staticmethod
    def make_order(user, product, status, number):
        variant = ProductVariant.objects.create(product=product, sku=f"VAR-{number}", is_default=True)
        order = Order.objects.create(order_number=number, user=user, status=status, subtotal=Decimal("200000"),
                                     total=Decimal("200000"), delivery_method="courier")
        OrderItem.objects.create(order=order, variant=variant, product_name_snapshot=product.name_uz, sku_snapshot=variant.sku,
                                 quantity=2, unit_price=Decimal("100000"), line_total=Decimal("200000"))
        return order

    def test_only_own_orders(self):
        r = self.client.get(self.url)
        self.assertEqual(r.data["count"], 2)
        self.assertNotIn("ZK-000003", [o["order_number"] for o in r.data["results"]])

    def test_list_fields(self):
        row = self.client.get(self.url, {"status": "delivered"}).data["results"][0]
        self.assertEqual(row["status_display"], "Yetkazildi")
        self.assertEqual(row["items_count"], 1)
        self.assertEqual(Decimal(row["total"]), Decimal("200000"))

    def test_filters_and_search(self):
        self.assertEqual(self.client.get(self.url, {"status": "new"}).data["count"], 1)
        self.assertEqual(self.client.get(self.url, {"search": "Sement"}).data["count"], 1)
        self.assertEqual(self.client.get(self.url, {"search": "ZK-000002"}).data["count"], 1)
        self.assertEqual(self.client.get(self.url, {"date_from": "2999-01-01"}).data["count"], 0)

    def test_detail(self):
        Payment.objects.create(order=self.delivered, method="click", amount=Decimal("200000"), status="paid")
        OrderStatusHistory.objects.create(order=self.delivered, to_status="delivered")
        r = self.client.get(f"{self.url}{self.delivered.pk}/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["items"][0]["product_name"], "Sement")
        self.assertEqual(r.data["payments"][0]["method"], "click")
        self.assertEqual(r.data["status_history"][0]["to_status"], "delivered")

    def test_foreign_order_hidden_and_read_only(self):
        self.assertEqual(self.client.get(f"{self.url}{self.foreign.pk}/").status_code, 404)
        self.assertEqual(self.client.delete(f"{self.url}{self.delivered.pk}/").status_code, 405)
        self.assertEqual(self.client.post(self.url, {}).status_code, 405)
