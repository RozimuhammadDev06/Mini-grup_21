# 5.5 Yetkazib berish manzillari
from django.db import models

from core.models.base.asosiy import TimestampedModel
from core.models.profile.profil import User


class Address(TimestampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="addresses")
    region = models.CharField(max_length=100)
    city = models.CharField(max_length=100)
    district = models.CharField(max_length=100, blank=True)
    street = models.CharField(max_length=255)
    house = models.CharField(max_length=50, blank=True)
    apartment = models.CharField(max_length=50, blank=True)
    entrance = models.CharField(max_length=20, blank=True)
    floor = models.CharField(max_length=20, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    comment = models.TextField(blank=True)
    is_default = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.region}, {self.city}, {self.street} {self.house}".strip()
