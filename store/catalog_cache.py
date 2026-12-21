from django.core.cache import cache


PRODUCT_CATALOG_CACHE_KEY = "store:active-products:v1"
PRODUCT_CATALOG_RESPONSE_CACHE_KEY = "store:active-products-response:v1"
APPROVED_SHOPS_CACHE_KEY = "store:approved-shops:v1"


def invalidate_product_catalog():
    cache.delete(PRODUCT_CATALOG_CACHE_KEY)
    cache.delete(PRODUCT_CATALOG_RESPONSE_CACHE_KEY)


def invalidate_approved_shops():
    cache.delete(APPROVED_SHOPS_CACHE_KEY)
