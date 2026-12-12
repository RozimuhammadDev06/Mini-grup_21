# 6.1 Sharhlar
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models

from core.models.base.asosiy import ReviewStatus, TimestampedModel
from core.models.order.buyurtmalar import OrderItem
from core.models.catalog.katalog import Product
from core.models.profile.profil import User


class Review(TimestampedModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reviews")
    order_item = models.ForeignKey(
        OrderItem, null=True, blank=True, on_delete=models.SET_NULL, related_name="reviews",
        help_text="Faqat sotib olgan mijozning sharhi",
    )
    rating = models.PositiveSmallIntegerField(
        help_text="1..5", validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    pros = models.TextField(blank=True)
    cons = models.TextField(blank=True)
    body = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=ReviewStatus.choices, default=ReviewStatus.PENDING)
    is_verified_purchase = models.BooleanField(default=False)

    class Meta:
        indexes = [models.Index(fields=["product", "status"])]
        constraints = [
            models.UniqueConstraint(fields=["user", "product"], name="unique_review_per_user_product")
        ]

    def __str__(self):
        return f"{self.product} — {self.rating}"


class ReviewImage(models.Model):
    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name="images")
    image_url = models.URLField(max_length=500)


class ProductQuestion(TimestampedModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="questions")
    user = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="product_questions"
    )
    question = models.TextField()
    answer = models.TextField(blank=True)
    answered_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="answered_questions"
    )
    is_published = models.BooleanField(default=False)
    answered_at = models.DateTimeField(null=True, blank=True)
