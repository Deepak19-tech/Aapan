"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import include, path

from store import auth_views, views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('store.auth_urls')),
    path('oauth/', include('allauth.urls')),
    path('', views.home, name='home'),
    path('categories/<slug:category_slug>/', views.category_page, name='category'),
    path('checkout/', auth_views.checkout, name='checkout'),
    path('seller/', auth_views.seller_dashboard, name='seller_dashboard'),
    path('marketplace-admin/', auth_views.marketplace_admin, name='marketplace_admin'),
    path('api/bootstrap/', views.bootstrap, name='bootstrap'),
    path('api/catalog/', views.catalog, name='catalog'),
    path('api/shops/', views.nearby_shops, name='nearby_shops'),
    path('api/seller/location/', views.update_seller_location, name='update_seller_location'),
    path('api/cart/', views.update_cart, name='cart'),
    path('api/wishlist/', views.update_wishlist, name='wishlist'),
    path('api/orders/', views.create_order, name='create_order'),
    path('api/products/', views.create_product, name='create_product'),
    path('api/sellers/<int:seller_id>/approve/', views.approve_seller, name='approve_seller'),
    path('api/complaints/<int:complaint_id>/resolve/', views.resolve_complaint, name='resolve_complaint'),
]
