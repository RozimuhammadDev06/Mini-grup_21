# Admin 9 guruhga bo'lingan (modellar bilan bir xil nomlar).
from django.apps import apps
from django.contrib import admin

from .wishlist import wishlist  # noqa: F401
from .catalog import katalog
from .common import umumiy
from .discount import chegirmalar
from .order import buyurtmalar
from .address import manzillar
from .reviews import sharhlar
from .profile import profil

# Alohida sozlanmagan modellar oddiy ko'rinishda qo'shiladi
for model in apps.get_app_config("core").get_models():
    if not admin.site.is_registered(model):
        admin.site.register(model)
