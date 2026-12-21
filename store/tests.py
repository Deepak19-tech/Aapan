import json

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import Client
from django.test import TestCase
from django.urls import reverse

from .catalog_cache import (
    PRODUCT_CATALOG_CACHE_KEY,
    PRODUCT_CATALOG_RESPONSE_CACHE_KEY,
    invalidate_approved_shops,
    invalidate_product_catalog,
)
from .models import AccountProfile, Complaint, Order, OrderItem, Product, SellerApplication


class SeedDemoCommandTests(TestCase):
    def test_seed_demo_adds_100_products_per_category_and_is_repeatable(self):
        cache.set(PRODUCT_CATALOG_CACHE_KEY, ["stale"])
        cache.set(PRODUCT_CATALOG_RESPONSE_CACHE_KEY, b"stale")

        call_command("seed_demo", verbosity=0)

        for category, _ in Product.CATEGORIES:
            products = Product.objects.filter(category=category)
            self.assertEqual(products.count(), 100)
            self.assertEqual(
                products.filter(badge="SAMPLE").values("image").distinct().count(),
                products.filter(badge="SAMPLE").count(),
            )
        self.assertEqual(Product.objects.values("name").distinct().count(), 600)
        self.assertIsNone(cache.get(PRODUCT_CATALOG_CACHE_KEY))
        self.assertIsNone(cache.get(PRODUCT_CATALOG_RESPONSE_CACHE_KEY))

        call_command("seed_demo", verbosity=0)
        self.assertEqual(Product.objects.count(), 600)


class StoreApiTests(TestCase):
    def setUp(self):
        invalidate_product_catalog()
        invalidate_approved_shops()
        self.product = Product.objects.create(
            name="Valley coffee",
            category="Groceries",
            price=500,
            rating=4.8,
            shop="Roast Local",
            stock=3,
            image="https://example.com/coffee.jpg",
        )

    def post_json(self, url, data):
        return self.client.post(url, data=json.dumps(data), content_type="application/json")

    def test_home_lists_categories_without_rendering_every_category_shelf(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="category-list-section"')
        self.assertContains(response, 'href="/categories/groceries/"')
        self.assertNotContains(response, 'id="category-product-sections"')

    def test_category_page_has_its_own_route_and_unknown_slugs_404(self):
        response = self.client.get(
            reverse("category", kwargs={"category_slug": "groceries"})
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["category_page"], "Groceries")
        self.assertContains(response, 'data-category-page="Groceries"')
        self.assertContains(response, "<title>Groceries · Aapan</title>")
        self.assertEqual(self.client.get("/categories/not-a-category/").status_code, 404)

    def sign_in_customer(self):
        user = get_user_model().objects.create_user(
            username="asha@example.com",
            email="asha@example.com",
            password="Aapan-safe-pass-729!",
            first_name="Asha",
        )
        AccountProfile.objects.create(
            user=user,
            account_type=AccountProfile.CUSTOMER,
            phone="9812345678",
        )
        self.client.force_login(user)
        return user

    def test_bootstrap_returns_database_products_and_session_cart(self):
        response = self.client.get(reverse("bootstrap"))
        self.assertEqual(response.status_code, 200)
        catalog = self.client.get(reverse("catalog"))
        self.assertEqual(catalog.status_code, 200)
        self.assertEqual(catalog.json()["products"][0]["id"], str(self.product.pk))
        self.assertNotIn("sessionid", response.cookies)

        cart_response = self.post_json(reverse("cart"), {"cart": {str(self.product.pk): 2}})
        self.assertEqual(cart_response.status_code, 200)
        self.assertEqual(self.client.get(reverse("bootstrap")).json()["cart"], {str(self.product.pk): 2})

    def test_bootstrap_hides_customer_and_admin_records_from_guests(self):
        Order.objects.create(
            customer="Private Customer",
            phone="9812345678",
            address="Private address",
            city="Kathmandu",
            total=500,
        )
        SellerApplication.objects.create(
            shop="Juniper Pantry",
            owner="Private Seller",
            category="Groceries",
        )
        Complaint.objects.create(title="Private complaint", detail="Private case")

        payload = self.client.get(reverse("bootstrap")).json()

        self.assertEqual(payload["orders"], [])
        self.assertEqual(payload["applications"], [])
        self.assertEqual(payload["complaints"], [])

    def test_cart_rejects_quantities_above_stock(self):
        response = self.post_json(reverse("cart"), {"cart": {str(self.product.pk): 4}})
        self.assertEqual(response.status_code, 400)
        self.assertIn("Only 3", response.json()["error"])

    def test_order_persists_items_and_reduces_stock(self):
        user = self.sign_in_customer()
        self.client.get(reverse("bootstrap"))
        self.client.get(reverse("catalog"))
        self.post_json(reverse("cart"), {"cart": {str(self.product.pk): 2}})
        response = self.post_json(
            reverse("create_order"),
            {
                "name": "Asha Shrestha",
                "phone": "9812345678",
                "address": "Thamel",
                "city": "Kathmandu",
                "deliveryLatitude": "27.7172",
                "deliveryLongitude": "85.3240",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["order"]["total"], 1100)
        self.assertEqual(
            response.json()["order"]["deliveryLocation"],
            {"latitude": 27.7172, "longitude": 85.324},
        )
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 1)
        self.assertEqual(Order.objects.count(), 1)
        payload = self.client.get(reverse("bootstrap")).json()
        self.assertEqual(payload["cart"], {})
        products = self.client.get(reverse("catalog")).json()["products"]
        self.assertEqual(products[0]["stock"], 1)
        self.assertEqual(payload["purchaseCategories"], ["Groceries"])
        self.assertEqual(Order.objects.get().user, user)
        self.assertEqual(
            payload["orders"][0]["deliveryLocation"],
            {"latitude": 27.7172, "longitude": 85.324},
        )

    def test_delivery_location_rejects_partial_or_out_of_range_coordinates(self):
        self.sign_in_customer()
        self.post_json(reverse("cart"), {"cart": {str(self.product.pk): 1}})
        order_data = {
            "name": "Asha Shrestha",
            "phone": "9812345678",
            "address": "Thamel",
            "city": "Kathmandu",
        }

        partial = self.post_json(
            reverse("create_order"),
            {**order_data, "deliveryLatitude": "27.7"},
        )
        outside_range = self.post_json(
            reverse("create_order"),
            {
                **order_data,
                "deliveryLatitude": "91",
                "deliveryLongitude": "85",
            },
        )

        self.assertEqual(partial.status_code, 400)
        self.assertEqual(outside_range.status_code, 400)
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(self.product.stock, 3)

    def test_delivery_coordinates_are_visible_only_to_the_customer(self):
        seller = get_user_model().objects.create_user(
            username="seller@example.com",
            email="seller@example.com",
            password="Aapan-safe-pass-729!",
        )
        SellerApplication.objects.create(
            user=seller,
            shop="Roast Local",
            owner="Local Seller",
            category="Groceries",
            latitude="27.720000",
            longitude="85.330000",
            status="Approved",
        )
        self.product.seller = seller
        self.product.save(update_fields=["seller"])
        customer = self.sign_in_customer()
        order = Order.objects.create(
            user=customer,
            customer="Asha Shrestha",
            phone="9812345678",
            address="Private address",
            city="Kathmandu",
            delivery_latitude="27.717200",
            delivery_longitude="85.324000",
            total=500,
        )
        OrderItem.objects.create(
            order=order,
            product=self.product,
            quantity=1,
            unit_price=self.product.price,
        )

        customer_order = self.client.get(reverse("bootstrap")).json()["orders"][0]
        seller_client = Client()
        seller_client.force_login(seller)
        seller_order = seller_client.get(reverse("bootstrap")).json()["orders"][0]

        self.assertEqual(customer_order["deliveryLocation"]["latitude"], 27.7172)
        self.assertEqual(customer_order["shops"][0]["name"], "Roast Local")
        self.assertEqual(seller_order["deliveryLocation"]["latitude"], 27.7172)
        self.assertEqual(
            [shop["name"] for shop in seller_order["shops"]],
            ["Roast Local"],
        )

    def test_order_does_not_create_when_stock_has_changed(self):
        self.sign_in_customer()
        self.post_json(reverse("cart"), {"cart": {str(self.product.pk): 3}})
        self.product.stock = 1
        self.product.save(update_fields=["stock"])

        response = self.post_json(
            reverse("create_order"),
            {
                "name": "Asha Shrestha",
                "phone": "9812345678",
                "address": "Thamel",
                "city": "Kathmandu",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(self.product.order_items.count(), 0)

    def test_guest_cannot_place_order(self):
        response = self.post_json(
            reverse("create_order"),
            {
                "name": "Asha Shrestha",
                "phone": "9812345678",
                "address": "Thamel",
                "city": "Kathmandu",
            },
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(Order.objects.count(), 0)

    def test_product_creation_persists_product(self):
        self.client.get(reverse("bootstrap"))
        self.client.get(reverse("catalog"))
        data = {
            "name": "Canvas bag",
            "category": "Fashion",
            "price": "1200",
            "stock": "5",
            "shop": "Thread & Earth",
            "image": "https://example.com/bag.jpg",
        }
        denied = self.post_json(reverse("create_product"), data)
        self.assertEqual(denied.status_code, 401)

        get_user_model().objects.create_user(
            username="seller-admin",
            password="test-password-123",
            is_staff=True,
        )
        self.client.login(username="seller-admin", password="test-password-123")
        response = self.post_json(reverse("create_product"), data)

        self.assertEqual(response.status_code, 201)
        self.assertTrue(Product.objects.filter(name="Canvas bag").exists())
        self.assertIn(
            "Canvas bag",
            [
                product["name"]
                for product in self.client.get(reverse("catalog")).json()["products"]
            ],
        )

    def test_guest_has_no_personal_purchase_categories(self):
        response = self.client.get(reverse("bootstrap"))
        self.assertEqual(response.json()["purchaseCategories"], [])

    def test_purchase_categories_are_derived_from_the_customer_order_history(self):
        user = self.sign_in_customer()
        order = Order.objects.create(
            user=user,
            customer="Asha Shrestha",
            phone="9812345678",
            address="Thamel",
            city="Kathmandu",
            total=500,
        )
        OrderItem.objects.create(
            order=order,
            product=self.product,
            quantity=2,
            unit_price=self.product.price,
        )

        response = self.client.get(reverse("bootstrap"))

        self.assertEqual(response.json()["purchaseCategories"], ["Groceries"])

    def test_admin_mutations_require_staff_session(self):
        seller = SellerApplication.objects.create(
            shop="Juniper Pantry",
            owner="Kabita Thapa",
            category="Groceries",
        )
        response = self.post_json(reverse("approve_seller", args=[seller.pk]), {})
        self.assertEqual(response.status_code, 403)

        get_user_model().objects.create_user(
            username="admin",
            password="test-password-123",
            is_staff=True,
        )
        self.client.login(username="admin", password="test-password-123")
        response = self.post_json(reverse("approve_seller", args=[seller.pk]), {})
        self.assertEqual(response.status_code, 200)
        seller.refresh_from_db()
        self.assertEqual(seller.status, "Approved")

        complaint = Complaint.objects.create(title="Late order", detail="Order AP-1")
        response = self.post_json(reverse("resolve_complaint", args=[complaint.pk]), {})
        self.assertEqual(response.status_code, 200)
        complaint.refresh_from_db()
        self.assertEqual(complaint.status, "Resolved")

    def test_nearby_shops_only_lists_approved_sellers_with_pinned_locations(self):
        approved_seller = get_user_model().objects.create_user(
            username="approved@example.com",
            password="test-password-123",
        )
        approved = SellerApplication.objects.create(
            user=approved_seller,
            shop="Approved shop",
            owner="Approved owner",
            category="Groceries",
            latitude="27.717200",
            longitude="85.324000",
            status="Approved",
        )
        self.product.seller = approved_seller
        self.product.save(update_fields=["seller"])
        SellerApplication.objects.create(
            shop="Pending shop",
            owner="Pending owner",
            category="Groceries",
            latitude="27.700000",
            longitude="85.300000",
        )
        SellerApplication.objects.create(
            shop="No pin shop",
            owner="No pin owner",
            category="Groceries",
            status="Approved",
        )

        response = self.client.get(reverse("nearby_shops"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["shops"],
            [
                {
                    "id": approved.pk,
                    "name": "Approved shop",
                    "category": "Groceries",
                    "latitude": 27.7172,
                    "longitude": 85.324,
                    "productCount": 1,
                }
            ],
        )

    def test_seller_location_updates_require_owner_and_valid_coordinates(self):
        seller = get_user_model().objects.create_user(
            username="seller-location@example.com",
            password="test-password-123",
        )
        application = SellerApplication.objects.create(
            user=seller,
            shop="Seller shop",
            owner="Seller owner",
            category="Groceries",
        )

        denied = self.post_json(
            reverse("update_seller_location"),
            {"latitude": 27.7, "longitude": 85.3},
        )
        self.client.force_login(seller)
        invalid = self.post_json(
            reverse("update_seller_location"),
            {"latitude": 91, "longitude": 85.3},
        )
        saved = self.post_json(
            reverse("update_seller_location"),
            {"latitude": 27.7, "longitude": 85.3},
        )

        self.assertEqual(denied.status_code, 401)
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(saved.status_code, 200)
        application.refresh_from_db()
        self.assertEqual(str(application.latitude), "27.700000")
        self.assertEqual(str(application.longitude), "85.300000")
