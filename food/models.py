
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models


class FoodItem(models.Model):
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    price = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    available = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class FoodOrder(models.Model):
    STATUS_CHOICES = [
        ("Placed", "Placed"),
        ("Preparing", "Preparing"),
        ("Ready", "Ready"),
        ("Completed", "Completed"),
        ("Cancelled", "Cancelled"),
    ]

    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="food_orders",
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="Placed",
    )
    ordered_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Order #{self.id} - {self.student.username}"

    @property
    def total_price(self):
        return sum(
            (
                item.food_item.price * item.quantity
                for item in self.items.select_related("food_item").all()
            ),
            Decimal("0.00"),
        )


class FoodOrderItem(models.Model):
    order = models.ForeignKey(
        FoodOrder,
        on_delete=models.CASCADE,
        related_name="items",
    )
    food_item = models.ForeignKey(
        FoodItem,
        on_delete=models.PROTECT,
    )
    quantity = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )

    def __str__(self):
        return f"{self.food_item.name} x {self.quantity}"
