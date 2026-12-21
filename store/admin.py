from django.contrib import admin

from .catalog_cache import invalidate_approved_shops, invalidate_product_catalog
from .models import AccountProfile, Complaint, Order, OrderItem, Product, SellerApplication


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "city", "total", "status", "created_at")
    list_filter = ("status", "city", "created_at")
    search_fields = ("customer", "phone", "address")
    inlines = [OrderItemInline]


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "shop", "price", "stock", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("name", "shop")

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        invalidate_product_catalog()
        invalidate_approved_shops()

    def delete_model(self, request, obj):
        super().delete_model(request, obj)
        invalidate_product_catalog()
        invalidate_approved_shops()

    def delete_queryset(self, request, queryset):
        super().delete_queryset(request, queryset)
        invalidate_product_catalog()
        invalidate_approved_shops()


@admin.register(SellerApplication)
class SellerApplicationAdmin(admin.ModelAdmin):
    list_display = ("shop", "owner", "category", "status", "latitude", "longitude")
    list_filter = ("status", "category")
    search_fields = ("shop", "owner")

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        invalidate_approved_shops()

    def delete_model(self, request, obj):
        super().delete_model(request, obj)
        invalidate_approved_shops()

    def delete_queryset(self, request, queryset):
        super().delete_queryset(request, queryset)
        invalidate_approved_shops()


admin.site.register(Complaint)
admin.site.register(AccountProfile)
