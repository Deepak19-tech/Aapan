from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.decorators import user_passes_test
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST

from .context import account_context, render_storefront
from .forms import (
    EmailLoginForm,
    RegistrationForm,
    SellerApplicationForm,
    SocialSignupIntentForm,
)
from .models import AccountProfile


def _safe_next_url(request, candidate, fallback):
    if candidate and url_has_allowed_host_and_scheme(
        candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return fallback


def _post_login_destination(request, user, candidate=""):
    fallback = reverse("account_profile")
    profile = getattr(user, "aapan_profile", None)
    if profile and profile.account_type == AccountProfile.SELLER:
        fallback = reverse("seller_dashboard")
    return _safe_next_url(request, candidate, fallback)


def _auth_page_context(request, *, form, page, next_url=""):
    return {
        "form": form,
        "page": page,
        "next_url": next_url,
        "social_providers": getattr(settings, "AAPAN_SOCIAL_PROVIDERS", {}),
    }


def sign_up(request):
    if request.user.is_authenticated:
        return redirect("account_profile")

    next_url = request.POST.get("next", request.GET.get("next", ""))
    form = RegistrationForm(
        request.POST or None,
        initial={"account_type": request.GET.get("account_type", AccountProfile.CUSTOMER)},
    )
    if request.method == "POST" and form.is_valid():
        try:
            user = form.create_account()
        except IntegrityError:
            form.add_error("email", "An account already uses this email. Sign in instead.")
        except ValidationError as error:
            form.add_error(None, error)
        else:
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            messages.success(request, "Your Aapan account is ready.")
            return redirect(_post_login_destination(request, user, next_url))

    return render(
        request,
        "authentication/sign_up.html",
        _auth_page_context(request, form=form, page="sign_up", next_url=next_url),
    )


def sign_in(request):
    if request.user.is_authenticated:
        return redirect("account_profile")

    next_url = request.POST.get("next", request.GET.get("next", ""))
    form = EmailLoginForm(request, request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        login(request, user)
        messages.success(request, "Welcome back.")
        return redirect(_post_login_destination(request, user, next_url))

    return render(
        request,
        "authentication/sign_in.html",
        _auth_page_context(request, form=form, page="sign_in", next_url=next_url),
    )


@require_POST
def sign_out(request):
    logout(request)
    messages.success(request, "You have signed out.")
    return redirect("home")


@login_required
def account_profile(request):
    return render(
        request,
        "authentication/profile.html",
        account_context(request.user),
    )


@ensure_csrf_cookie
@login_required
def checkout(request):
    return render_storefront(request, open_checkout=True)


@ensure_csrf_cookie
@login_required
def seller_dashboard(request):
    profile = getattr(request.user, "aapan_profile", None)
    if not profile or profile.account_type != AccountProfile.SELLER:
        return redirect("become_seller")
    if not getattr(request.user, "seller_application", None):
        return redirect("become_seller")
    return render_storefront(request, show_seller_workspace=True)


@ensure_csrf_cookie
@user_passes_test(lambda user: user.is_staff, login_url="sign_in")
def marketplace_admin(request):
    return render_storefront(request, show_admin_workspace=True)


@login_required
def become_seller(request):
    application = getattr(request.user, "seller_application", None)
    if application:
        return redirect("seller_dashboard")

    form = SellerApplicationForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.submit()
        messages.success(
            request,
            "Your shop application is submitted. We’ll let you know when it’s approved.",
        )
        return redirect("seller_dashboard")

    return render(
        request,
        "authentication/become_seller.html",
        {
            "form": form,
            **account_context(request.user),
        },
    )


@require_POST
def begin_social_login(request, provider):
    if request.user.is_authenticated:
        return redirect("account_profile")

    if provider not in getattr(settings, "AAPAN_SOCIAL_PROVIDERS", {}):
        messages.error(request, f"{provider.title()} sign-in has not been configured yet.")
        return redirect("sign_up")

    form = SocialSignupIntentForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choose an account type and complete the shop details first.")
        return redirect("sign_up")

    intent = {
        "account_type": form.cleaned_data["account_type"],
        "shop_name": form.cleaned_data["shop_name"].strip(),
        "shop_category": form.cleaned_data["shop_category"],
    }
    request.session["social_signup_intent"] = intent

    next_url = _safe_next_url(request, request.POST.get("next", ""), "")
    provider_url = reverse(f"{provider}_login")
    if next_url:
        provider_url = f"{provider_url}?{urlencode({'next': next_url})}"
    return redirect(provider_url)
