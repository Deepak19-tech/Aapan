from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class AccountProfile(models.Model):
    CUSTOMER = "customer"
    SELLER = "seller"
    ACCOUNT_TYPES = [
        (CUSTOMER, "Customer"),
        (SELLER, "Local seller"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="aapan_profile",
    )
    account_type = models.CharField(max_length=12, choices=ACCOUNT_TYPES, default=CUSTOMER)
    phone = models.CharField(max_length=20)

    def __str__(self):
        return f"{self.user.email} ({self.get_account_type_display()})"


class Product(models.Model):
    CATEGORIES = [
        ("Groceries", "Groceries"),
        ("Home & Living", "Home & Living"),
        ("Fashion", "Fashion"),
        ("Beauty", "Beauty"),
        ("Electronics", "Electronics"),
        ("Gifts", "Gifts"),
    ]

    name = models.CharField(max_length=160)
    category = models.CharField(max_length=32, choices=CATEGORIES)
    price = models.PositiveIntegerField()
    old_price = models.PositiveIntegerField(null=True, blank=True)
    rating = models.DecimalField(max_digits=2, decimal_places=1, default=5)
    reviews = models.PositiveIntegerField(default=0)
    shop = models.CharField(max_length=120)
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="aapan_products",
        null=True,
        blank=True,
    )
    stock = models.PositiveIntegerField(default=0)
    badge = models.CharField(max_length=48, blank=True)
    image = models.URLField(max_length=500)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        indexes = [
            models.Index(fields=["is_active", "id"], name="product_active_id_idx"),
        ]

    def __str__(self):
        return self.name


class Order(models.Model):
    STATUS_CHOICES = [
        ("New order", "New order"),
        ("Preparing", "Preparing"),
        ("Ready for pickup", "Ready for pickup"),
        ("Delivered", "Delivered"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="aapan_orders",
        null=True,
        blank=True,
    )
    customer = models.CharField(max_length=120)
    phone = models.CharField(max_length=20)
    address = models.CharField(max_length=300)
    city = models.CharField(max_length=80)
    delivery_latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    delivery_longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    total = models.PositiveIntegerField()
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="New order")
    payment_method = models.CharField(max_length=32, default="Cash on delivery")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["user", "-created_at"],
                name="order_user_created_idx",
            ),
        ]

    def clean(self):
        super().clean()
        if (self.delivery_latitude is None) != (self.delivery_longitude is None):
            raise ValidationError(
                "Delivery latitude and longitude must be provided together."
            )

    def __str__(self):
        return f"AP-{self.pk:04d} · {self.customer}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="order_items")
    quantity = models.PositiveIntegerField()
    unit_price = models.PositiveIntegerField()


class SellerApplication(models.Model):
    STATUS_CHOICES = [
        ("Pending", "Pending"),
        ("Approved", "Approved"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="seller_application",
        null=True,
        blank=True,
    )
    shop = models.CharField(max_length=120)
    owner = models.CharField(max_length=120)
    category = models.CharField(max_length=50)
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    applied = models.CharField(max_length=32, default="Today")
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="Pending")

    def clean(self):
        super().clean()
        if (self.latitude is None) != (self.longitude is None):
            raise ValidationError("Shop latitude and longitude must be provided together.")

    def __str__(self):
        return self.shop


class Complaint(models.Model):
    STATUS_CHOICES = [
        ("Open", "Open"),
        ("Resolved", "Resolved"),
    ]

    title = models.CharField(max_length=180)
    detail = models.CharField(max_length=240)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="Open")

    def __str__(self):
        return self.title
