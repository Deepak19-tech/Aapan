from django.shortcuts import render


def account_context(user):
    context = {
        "profile": None,
        "account_type": "",
        "seller_application": None,
        "is_seller_approved": False,
    }
    if not user.is_authenticated:
        return context

    profile = getattr(user, "aapan_profile", None)
    context["profile"] = profile
    if profile is not None:
        context["account_type"] = profile.account_type
    application = getattr(user, "seller_application", None)
    if application is not None:
        context["seller_application"] = application
        context["is_seller_approved"] = application.status == "Approved"
    return context


def render_storefront(request, **page_context):
    return render(
        request,
        "storefront/home.html",
        {
            **account_context(request.user),
            "open_checkout": False,
            "show_seller_workspace": False,
            "show_admin_workspace": False,
            **page_context,
        },
    )
