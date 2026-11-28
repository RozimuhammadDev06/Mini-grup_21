from rest_framework.test import APITestCase

from core.models import User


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