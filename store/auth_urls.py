from django.urls import path

from . import auth_views


urlpatterns = [
    path("sign-up/", auth_views.sign_up, name="sign_up"),
    path("sign-in/", auth_views.sign_in, name="sign_in"),
    path("sign-out/", auth_views.sign_out, name="sign_out"),
    path("profile/", auth_views.account_profile, name="account_profile"),
    path("become-a-seller/", auth_views.become_seller, name="become_seller"),
    path("social/<str:provider>/", auth_views.begin_social_login, name="begin_social_login"),
]
