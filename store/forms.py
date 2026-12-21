import re

from django import forms
from django.contrib.auth import authenticate, get_user_model, password_validation
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from .models import AccountProfile, Product, SellerApplication


User = get_user_model()


class RegistrationForm(forms.Form):
    first_name = forms.CharField(max_length=150, label="First name")
    last_name = forms.CharField(max_length=150, label="Last name")
    email = forms.EmailField(max_length=150)
    phone = forms.CharField(max_length=20, label="Phone number")
    account_type = forms.ChoiceField(
        choices=AccountProfile.ACCOUNT_TYPES,
        widget=forms.RadioSelect,
        initial=AccountProfile.CUSTOMER,
        label="I want to",
    )
    shop_name = forms.CharField(max_length=120, required=False, label="Shop name")
    shop_category = forms.ChoiceField(
        choices=[("", "Choose a category"), *Product.CATEGORIES],
        required=False,
        label="Main product category",
    )
    password1 = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    password2 = forms.CharField(
        label="Confirm password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("An account already uses this email. Sign in instead.")
        return email

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        digits = re.sub(r"\D", "", phone)
        if not 7 <= len(digits) <= 15:
            raise ValidationError("Enter a phone number with 7 to 15 digits.")
        return f"+{digits}" if phone.startswith("+") else digits

    def clean(self):
        cleaned_data = super().clean()
        account_type = cleaned_data.get("account_type")
        if account_type == AccountProfile.SELLER:
            if not cleaned_data.get("shop_name"):
                self.add_error("shop_name", "Enter the name customers know your shop by.")
            if not cleaned_data.get("shop_category"):
                self.add_error("shop_category", "Choose the category that best fits your shop.")

        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", "The passwords do not match.")

        if password1:
            user = User(
                username=cleaned_data.get("email", ""),
                email=cleaned_data.get("email", ""),
                first_name=cleaned_data.get("first_name", ""),
                last_name=cleaned_data.get("last_name", ""),
            )
            try:
                password_validation.validate_password(password1, user)
            except ValidationError as error:
                self.add_error("password1", error)
        return cleaned_data

    @transaction.atomic
    def create_account(self):
        data = self.cleaned_data
        email = data["email"]
        try:
            user = User.objects.create_user(
                username=email,
                email=email,
                password=data["password1"],
                first_name=data["first_name"].strip(),
                last_name=data["last_name"].strip(),
            )
        except IntegrityError:
            raise ValidationError("An account already uses this email. Sign in instead.") from None

        AccountProfile.objects.create(
            user=user,
            account_type=data["account_type"],
            phone=data["phone"],
        )
        if data["account_type"] == AccountProfile.SELLER:
            SellerApplication.objects.create(
                user=user,
                shop=data["shop_name"].strip(),
                owner=user.get_full_name(),
                category=data["shop_category"],
            )
        return user


class EmailLoginForm(forms.Form):
    email = forms.EmailField(max_length=150)
    password = forms.CharField(
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user = None
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()
        email = cleaned_data.get("email", "").strip().lower()
        password = cleaned_data.get("password")
        if email and password:
            self.user = authenticate(self.request, username=email, password=password)
            if self.user is None:
                raise ValidationError("That email and password combination was not recognized.")
        return cleaned_data

    def get_user(self):
        return self.user


class SellerApplicationForm(forms.Form):
    shop_name = forms.CharField(max_length=120, label="Shop name")
    shop_category = forms.ChoiceField(
        choices=[("", "Choose a category"), *Product.CATEGORIES],
        label="Main product category",
    )

    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    @transaction.atomic
    def submit(self):
        shop = self.cleaned_data["shop_name"].strip()
        category = self.cleaned_data["shop_category"]
        application, created = SellerApplication.objects.get_or_create(
            user=self.user,
            defaults={
                "shop": shop,
                "owner": self.user.get_full_name(),
                "category": category,
            },
        )
        if not created:
            application.shop = shop
            application.category = category
            application.status = SellerApplication.STATUS_CHOICES[0][0]
            application.save(update_fields=["shop", "category", "status"])
        AccountProfile.objects.update_or_create(
            user=self.user,
            defaults={
                "account_type": AccountProfile.SELLER,
                "phone": getattr(getattr(self.user, "aapan_profile", None), "phone", ""),
            },
        )
        return application


class SocialSignupIntentForm(forms.Form):
    account_type = forms.ChoiceField(choices=AccountProfile.ACCOUNT_TYPES)
    shop_name = forms.CharField(max_length=120, required=False)
    shop_category = forms.ChoiceField(
        choices=[("", "Choose a category"), *Product.CATEGORIES],
        required=False,
    )

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("account_type") == AccountProfile.SELLER:
            if not cleaned_data.get("shop_name"):
                self.add_error("shop_name", "Enter your shop name.")
            if not cleaned_data.get("shop_category"):
                self.add_error("shop_category", "Choose a product category.")
        return cleaned_data
