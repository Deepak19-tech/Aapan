import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import AccountProfile, Order, OrderItem, Product, SellerApplication


class RegistrationAndLoginTests(TestCase):
    def registration_data(self, **overrides):
        data = {
            "first_name": "Asha",
            "last_name": "Shrestha",
            "email": "asha@example.com",
            "phone": "+977 9812345678",
            "account_type": "customer",
            "shop_name": "",
            "shop_category": "",
            "password1": "Aapan-safe-pass-729!",
            "password2": "Aapan-safe-pass-729!",
        }
        data.update(overrides)
        return data

    def test_customer_can_register_with_email_and_is_signed_in(self):
        response = self.client.post(reverse("sign_up"), self.registration_data())

        self.assertRedirects(response, reverse("account_profile"))
        user = get_user_model().objects.get(email="asha@example.com")
        self.assertTrue(user.check_password("Aapan-safe-pass-729!"))
        self.assertEqual(user.aapan_profile.account_type, AccountProfile.CUSTOMER)
        self.assertEqual(user.aapan_profile.phone, "+9779812345678")
        self.assertEqual(
            int(self.client.session["_auth_user_id"]),
            user.pk,
        )

    def test_signup_reports_password_and_email_validation_errors(self):
        weak_password = self.client.post(
            reverse("sign_up"),
            self.registration_data(password1="password", password2="password"),
        )
        self.assertEqual(weak_password.status_code, 200)
        self.assertTrue(weak_password.context["form"].has_error("password1"))

        mismatch = self.client.post(
            reverse("sign_up"),
            self.registration_data(password2="Another-safe-pass-2026!"),
        )
        self.assertEqual(mismatch.status_code, 200)
        self.assertTrue(mismatch.context["form"].has_error("password2"))
        self.assertEqual(get_user_model().objects.count(), 0)

    def test_email_address_is_unique_without_case_sensitivity(self):
        get_user_model().objects.create_user(
            username="asha@example.com",
            email="asha@example.com",
            password="Aapan-safe-pass-729!",
        )
        response = self.client.post(
            reverse("sign_up"),
            self.registration_data(email="ASHA@example.com"),
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].has_error("email"))
        self.assertEqual(get_user_model().objects.count(), 1)

    def test_existing_user_can_sign_in_with_case_insensitive_email(self):
        user = get_user_model().objects.create_user(
            username="asha@example.com",
            email="asha@example.com",
            password="Aapan-safe-pass-729!",
        )
        response = self.client.post(
            reverse("sign_in"),
            {"email": "ASHA@example.com", "password": "Aapan-safe-pass-729!"},
        )

        self.assertRedirects(response, reverse("account_profile"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_invalid_login_uses_a_generic_error(self):
        get_user_model().objects.create_user(
            username="asha@example.com",
            email="asha@example.com",
            password="Aapan-safe-pass-729!",
        )
        response = self.client.post(
            reverse("sign_in"),
            {"email": "asha@example.com", "password": "incorrect-password"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["form"].non_field_errors(),
            ["That email and password combination was not recognized."],
        )

    def test_seller_registration_creates_pending_application(self):
        response = self.client.post(
            reverse("sign_up"),
            self.registration_data(
                account_type="seller",
                shop_name="Samira's Corner",
                shop_category="Home & Living",
            ),
        )

        self.assertRedirects(response, reverse("seller_dashboard"))
        application = SellerApplication.objects.get(shop="Samira's Corner")
        self.assertEqual(application.status, "Pending")
        self.assertEqual(application.owner, "Asha Shrestha")
        self.assertEqual(application.user.aapan_profile.account_type, AccountProfile.SELLER)

    def test_checkout_and_seller_pages_require_an_account(self):
        checkout = self.client.get(reverse("checkout"))
        seller = self.client.get(reverse("seller_dashboard"))

        self.assertEqual(checkout.status_code, 302)
        self.assertIn(reverse("sign_in"), checkout.url)
        self.assertEqual(seller.status_code, 302)
        self.assertIn(reverse("sign_in"), seller.url)

    def test_signed_in_customer_can_apply_to_sell(self):
        user = get_user_model().objects.create_user(
            username="asha@example.com",
            email="asha@example.com",
            password="Aapan-safe-pass-729!",
        )
        AccountProfile.objects.create(
            user=user,
            account_type=AccountProfile.CUSTOMER,
            phone="9812345678",
        )
        self.client.force_login(user)
        response = self.client.post(
            reverse("become_seller"),
            {"shop_name": "Samira's Corner", "shop_category": "Home & Living"},
        )

        self.assertRedirects(response, reverse("seller_dashboard"))
        user.aapan_profile.refresh_from_db()
        self.assertEqual(user.aapan_profile.account_type, AccountProfile.SELLER)
        self.assertEqual(user.seller_application.status, "Pending")

    def test_seller_products_require_approval_and_use_their_own_shop(self):
        user = get_user_model().objects.create_user(
            username="seller@example.com",
            email="seller@example.com",
            password="Aapan-safe-pass-729!",
            first_name="Asha",
        )
        AccountProfile.objects.create(
            user=user,
            account_type=AccountProfile.SELLER,
            phone="9812345678",
        )
        application = SellerApplication.objects.create(
            user=user,
            shop="Asha's Shop",
            owner="Asha",
            category="Fashion",
        )
        self.client.force_login(user)
        data = {
            "name": "Linen scarf",
            "category": "Fashion",
            "price": 1200,
            "stock": 5,
            "shop": "Somebody else's shop",
            "image": "https://example.com/scarf.jpg",
        }
        denied = self.client.post(
            reverse("create_product"),
            data=json.dumps(data),
            content_type="application/json",
        )
        self.assertEqual(denied.status_code, 403)

        application.status = "Approved"
        application.save(update_fields=["status"])
        created = self.client.post(
            reverse("create_product"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertEqual(created.status_code, 201)
        product = Product.objects.get(name="Linen scarf")
        self.assertEqual(product.shop, "Asha's Shop")
        self.assertEqual(product.seller, user)

    def test_seller_dashboard_only_returns_owned_products_and_related_orders(self):
        seller = get_user_model().objects.create_user(
            username="seller@example.com",
            email="seller@example.com",
            password="Aapan-safe-pass-729!",
        )
        AccountProfile.objects.create(
            user=seller,
            account_type=AccountProfile.SELLER,
            phone="9812345678",
        )
        SellerApplication.objects.create(
            user=seller,
            shop="Asha's Shop",
            owner="Asha",
            category="Fashion",
        )
        own_product = Product.objects.create(
            name="Own listing",
            category="Fashion",
            price=1200,
            shop="Asha's Shop",
            seller=seller,
            image="https://example.com/own.jpg",
        )
        Product.objects.create(
            name="Legacy listing",
            category="Fashion",
            price=900,
            shop="Old Shop",
            image="https://example.com/legacy.jpg",
        )
        other_seller = get_user_model().objects.create_user(
            username="other@example.com",
            email="other@example.com",
            password="Aapan-safe-pass-729!",
        )
        other_product = Product.objects.create(
            name="Other listing",
            category="Fashion",
            price=1000,
            shop="Other Shop",
            seller=other_seller,
            image="https://example.com/other.jpg",
        )
        own_order = Order.objects.create(
            user=seller,
            customer="Asha",
            phone="9812345678",
            address="Thamel",
            city="Kathmandu",
            total=1200,
        )
        OrderItem.objects.create(
            order=own_order,
            product=own_product,
            quantity=1,
            unit_price=1200,
        )
        other_order = Order.objects.create(
            customer="Ravi",
            phone="9812345679",
            address="Patan",
            city="Lalitpur",
            total=1000,
        )
        OrderItem.objects.create(
            order=other_order,
            product=other_product,
            quantity=1,
            unit_price=1000,
        )
        self.client.force_login(seller)

        payload = self.client.get(reverse("bootstrap")).json()

        self.assertEqual(
            [product["name"] for product in payload["sellerProducts"]],
            ["Own listing"],
        )
        self.assertEqual(payload["orders"][0]["id"], f"AP-{own_order.pk:04d}")

    def test_staff_can_open_admin_workspace_but_customers_cannot(self):
        customer = get_user_model().objects.create_user(
            username="customer@example.com",
            email="customer@example.com",
            password="Aapan-safe-pass-729!",
        )
        self.client.force_login(customer)
        self.assertEqual(self.client.get(reverse("marketplace_admin")).status_code, 302)

        staff = get_user_model().objects.create_user(
            username="admin",
            password="Aapan-safe-pass-729!",
            is_staff=True,
        )
        self.client.force_login(staff)
        response = self.client.get(reverse("marketplace_admin"))
        self.assertEqual(response.status_code, 200)
