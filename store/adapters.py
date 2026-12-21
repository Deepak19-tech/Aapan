from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.db import transaction

from .models import AccountProfile, SellerApplication


class AapanSocialAccountAdapter(DefaultSocialAccountAdapter):
    @transaction.atomic
    def save_user(self, request, sociallogin, form=None):
        user = super().save_user(request, sociallogin, form)
        intent = request.session.pop("social_signup_intent", {})
        account_type = intent.get("account_type", AccountProfile.CUSTOMER)

        AccountProfile.objects.get_or_create(
            user=user,
            defaults={
                "account_type": account_type,
                "phone": "",
            },
        )
        if account_type == AccountProfile.SELLER:
            SellerApplication.objects.get_or_create(
                user=user,
                defaults={
                    "shop": intent["shop_name"],
                    "owner": user.get_full_name(),
                    "category": intent["shop_category"],
                },
            )
        return user

    def pre_social_login(self, request, sociallogin):
        if sociallogin.is_existing:
            request.session.pop("social_signup_intent", None)
        return super().pre_social_login(request, sociallogin)
