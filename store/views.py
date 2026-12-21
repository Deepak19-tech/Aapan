import json
from decimal import Decimal, InvalidOperation

from django.core.cache import cache
from django.db import transaction
from django.db.models import Count, Prefetch, Q, Sum
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import render
from django.utils.text import slugify
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from .catalog_cache import (
    APPROVED_SHOPS_CACHE_KEY,
    PRODUCT_CATALOG_CACHE_KEY,
    PRODUCT_CATALOG_RESPONSE_CACHE_KEY,
    invalidate_approved_shops,
    invalidate_product_catalog,
)
from .context import render_storefront
from .models import Complaint, Order, OrderItem, Product, SellerApplication


DELIVERY_FEE = 100
PURCHASE_CATEGORY_CACHE_PREFIX = "store:purchase-categories:"
PRODUCT_CATALOG_CACHE_SECONDS = 60
PURCHASE_CATEGORY_CACHE_SECONDS = 300
PUBLIC_CATALOG_CACHE_SECONDS = 30
ORDER_ITEMS_WITH_SHOP = Prefetch(
    "items",
    queryset=OrderItem.objects.select_related("product__seller__seller_application"),
)


@ensure_csrf_cookie
def home(request):
    return render_storefront(request)


def category_page(request, category_slug):
    categories = {
        slugify(name): name
        for name, _ in Product.CATEGORIES
    }
    category_name = categories.get(category_slug)
    if category_name is None:
        raise Http404("Product category not found.")
    return render_storefront(
        request,
        category_page=category_name,
        category_slug=category_slug,
    )


def _read_json(request):
    try:
        return json.loads(request.body)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError("Request body must be valid JSON.") from None


def _product_data(product):
    return {
        "id": str(product.pk),
        "name": product.name,
        "category": product.category,
        "price": product.price,
        "oldPrice": product.old_price,
        "rating": float(product.rating),
        "reviews": product.reviews,
        "shop": product.shop,
        "stock": product.stock,
        "badge": product.badge,
        "image": product.image,
        "description": product.description,
    }


def _coordinates(data, latitude_key, longitude_key):
    latitude_value = data.get(latitude_key)
    longitude_value = data.get(longitude_key)
    if latitude_value in (None, "") and longitude_value in (None, ""):
        return None, None
    if latitude_value in (None, "") or longitude_value in (None, ""):
        raise ValueError("Choose both latitude and longitude, or clear the map pin.")
    try:
        latitude = Decimal(str(latitude_value))
        longitude = Decimal(str(longitude_value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("Map coordinates must be valid numbers.") from None
    if (
        not latitude.is_finite()
        or not longitude.is_finite()
        or not Decimal("-90") <= latitude <= Decimal("90")
        or not Decimal("-180") <= longitude <= Decimal("180")
    ):
        raise ValueError("Map coordinates are outside the valid latitude/longitude range.")
    return latitude, longitude


def _order_data(order, *, include_delivery_location=False, seller_id=None):
    if "items" in getattr(order, "_prefetched_objects_cache", {}):
        items = list(order.items.all())
    else:
        items = list(
            order.items.select_related("product__seller__seller_application")
        )
    item_count = sum(item.quantity for item in items)
    result = {
        "id": f"AP-{order.pk:04d}",
        "customer": order.customer,
        "items": f"{item_count} {'item' if item_count == 1 else 'items'}",
        "total": order.total,
        "status": order.status,
    }
    if include_delivery_location or seller_id is not None:
        result["deliveryLocation"] = (
            {
                "latitude": float(order.delivery_latitude),
                "longitude": float(order.delivery_longitude),
            }
            if order.delivery_latitude is not None
            and order.delivery_longitude is not None
            else None
        )
        shops = {}
        for item in items:
            seller = item.product.seller
            application = getattr(seller, "seller_application", None)
            if (
                application
                and (seller_id is None or seller.pk == seller_id)
                and application.status == "Approved"
                and application.latitude is not None
                and application.longitude is not None
            ):
                shops[application.pk] = {
                    "name": application.shop,
                    "latitude": float(application.latitude),
                    "longitude": float(application.longitude),
                }
        result["shops"] = list(shops.values())
    return result


def _active_product_data():
    products = cache.get(PRODUCT_CATALOG_CACHE_KEY)
    if products is None:
        products = [
            _product_data(product)
            for product in Product.objects.filter(is_active=True)
            .only(
                "id",
                "name",
                "category",
                "price",
                "old_price",
                "rating",
                "reviews",
                "shop",
                "stock",
                "badge",
                "image",
                "description",
            )
            .order_by("id")
        ]
        cache.set(
            PRODUCT_CATALOG_CACHE_KEY,
            products,
            PRODUCT_CATALOG_CACHE_SECONDS,
        )
    return products


def _purchase_categories(user):
    cache_key = f"{PURCHASE_CATEGORY_CACHE_PREFIX}{user.pk}"
    categories = cache.get(cache_key)
    if categories is None:
        purchases = (
            OrderItem.objects.filter(order__user_id=user.pk)
            .values("product__category")
            .annotate(quantity=Sum("quantity"))
            .order_by("-quantity", "product__category")[:3]
        )
        categories = [purchase["product__category"] for purchase in purchases]
        cache.set(cache_key, categories, PURCHASE_CATEGORY_CACHE_SECONDS)
    return categories


@require_GET
def catalog(request):
    response_body = cache.get(PRODUCT_CATALOG_RESPONSE_CACHE_KEY)
    if response_body is None:
        response_body = JsonResponse({"products": _active_product_data()}).content
        cache.set(
            PRODUCT_CATALOG_RESPONSE_CACHE_KEY,
            response_body,
            PUBLIC_CATALOG_CACHE_SECONDS,
        )
    response = HttpResponse(response_body, content_type="application/json")
    response["Cache-Control"] = f"public, max-age={PUBLIC_CATALOG_CACHE_SECONDS}"
    return response


@require_GET
def bootstrap(request):
    stored_cart = request.session.get("cart", {})
    stored_wishlist = request.session.get("wishlist", [])
    if not isinstance(stored_cart, dict):
        stored_cart = {}
    if not isinstance(stored_wishlist, list):
        stored_wishlist = []
    candidate_ids = {
        int(product_id)
        for product_id in [*stored_cart, *stored_wishlist]
        if str(product_id).isdecimal()
    }
    valid_ids = {
        str(product_id)
        for product_id in Product.objects.filter(
            is_active=True,
            pk__in=candidate_ids,
        ).values_list("pk", flat=True)
    }
    cart = {
        str(product_id): quantity
        for product_id, quantity in stored_cart.items()
        if str(product_id) in valid_ids and isinstance(quantity, int) and quantity > 0
    }
    wishlist = [
        str(product_id)
        for product_id in stored_wishlist
        if str(product_id) in valid_ids
    ]
    if cart != stored_cart:
        request.session["cart"] = cart
    if wishlist != stored_wishlist:
        request.session["wishlist"] = wishlist

    profile = getattr(request.user, "aapan_profile", None)
    application = getattr(request.user, "seller_application", None)
    seller_products = (
        Product.objects.filter(is_active=True, seller=request.user)
        if application
        else Product.objects.none()
    )
    if request.user.is_staff:
        orders = Order.objects.prefetch_related(ORDER_ITEMS_WITH_SHOP)[:20]
    elif application:
        orders = (
            Order.objects.filter(items__product__seller=request.user)
            .distinct()
            .prefetch_related(ORDER_ITEMS_WITH_SHOP)[:20]
        )
    elif request.user.is_authenticated:
        orders = (
            Order.objects.filter(user=request.user)
            .prefetch_related(ORDER_ITEMS_WITH_SHOP)[:20]
        )
    else:
        orders = Order.objects.none()
    applications = (
        SellerApplication.objects.values("id", "shop", "owner", "category", "applied", "status")
        if request.user.is_staff
        else SellerApplication.objects.none()
    )
    complaints = (
        Complaint.objects.values("id", "title", "detail", "status")
        if request.user.is_staff
        else Complaint.objects.none()
    )
    account = None
    include_delivery_location = (
        request.user.is_authenticated
        and not request.user.is_staff
        and not application
    )
    seller_view_id = (
        request.user.pk
        if request.user.is_authenticated and not request.user.is_staff and application
        else None
    )
    if request.user.is_authenticated:
        account = {
            "type": profile.account_type if profile else "",
            "name": request.user.get_full_name() or request.user.email,
            "email": request.user.email,
            "phone": profile.phone if profile else "",
            "shop": application.shop if application else "",
            "sellerStatus": application.status if application else "",
            "shopLatitude": (
                float(application.latitude)
                if application and application.latitude is not None
                else None
            ),
            "shopLongitude": (
                float(application.longitude)
                if application and application.longitude is not None
                else None
            ),
        }
    return JsonResponse(
        {
            "cart": cart,
            "wishlist": wishlist,
            "orders": [
                _order_data(
                    order,
                    include_delivery_location=include_delivery_location
                    and order.user_id == request.user.pk,
                    seller_id=seller_view_id,
                )
                for order in orders
            ],
            "sellerProducts": [_product_data(product) for product in seller_products],
            "purchaseCategories": (
                _purchase_categories(request.user)
                if request.user.is_authenticated and not request.user.is_staff
                else []
            ),
            "account": account,
            "applications": list(applications),
            "complaints": list(complaints),
        }
    )


@require_GET
def nearby_shops(request):
    shops = cache.get(APPROVED_SHOPS_CACHE_KEY)
    if shops is None:
        shops = list(
            SellerApplication.objects.filter(
                status="Approved",
                latitude__isnull=False,
                longitude__isnull=False,
            )
            .annotate(
                product_count=Count(
                    "user__aapan_products",
                    filter=Q(user__aapan_products__is_active=True),
                    distinct=True,
                )
            )
            .order_by("shop")
            .values("id", "shop", "category", "latitude", "longitude", "product_count")
        )
        shops = [
            {
                "id": shop["id"],
                "name": shop["shop"],
                "category": shop["category"],
                "latitude": float(shop["latitude"]),
                "longitude": float(shop["longitude"]),
                "productCount": shop["product_count"],
            }
            for shop in shops
        ]
        cache.set(APPROVED_SHOPS_CACHE_KEY, shops, PRODUCT_CATALOG_CACHE_SECONDS)
    return JsonResponse({"shops": shops})


@require_POST
def update_seller_location(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Sign in to update your shop location."}, status=401)
    application = getattr(request.user, "seller_application", None)
    if application is None:
        return JsonResponse({"error": "A seller application is required."}, status=403)
    try:
        data = _read_json(request)
        latitude, longitude = _coordinates(data, "latitude", "longitude")
    except (ValueError, AttributeError) as error:
        return JsonResponse({"error": str(error)}, status=400)

    application.latitude = latitude
    application.longitude = longitude
    application.save(update_fields=["latitude", "longitude"])
    invalidate_approved_shops()
    return JsonResponse(
        {
            "latitude": float(latitude) if latitude is not None else None,
            "longitude": float(longitude) if longitude is not None else None,
        }
    )


@require_POST
def update_cart(request):
    try:
        data = _read_json(request)
        submitted_cart = data.get("cart")
        if not isinstance(submitted_cart, dict):
            raise ValueError("Cart must be an object of product IDs and quantities.")
        products = {str(item.pk): item for item in Product.objects.filter(is_active=True)}
        cart = {}
        for product_id, quantity in submitted_cart.items():
            if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity < 0:
                raise ValueError("Item quantities must be positive whole numbers.")
            if quantity == 0:
                continue
            product = products.get(str(product_id))
            if product is None:
                raise ValueError("A product in your cart is no longer available.")
            if quantity > product.stock:
                raise ValueError(f"Only {product.stock} of {product.name} are in stock.")
            cart[str(product.pk)] = quantity
    except (ValueError, AttributeError) as error:
        return JsonResponse({"error": str(error)}, status=400)

    request.session["cart"] = cart
    return JsonResponse({"cart": cart})


@require_POST
def update_wishlist(request):
    try:
        data = _read_json(request)
        submitted_ids = data.get("wishlist")
        if not isinstance(submitted_ids, list):
            raise ValueError("Wishlist must be a list of product IDs.")
        wishlist = list(dict.fromkeys(str(product_id) for product_id in submitted_ids))
        if any(not product_id.isdecimal() for product_id in wishlist):
            raise ValueError("Wishlist contains an invalid product ID.")
        valid_ids = {
            str(product_id)
            for product_id in Product.objects.filter(
                is_active=True,
                pk__in=[int(product_id) for product_id in wishlist],
            ).values_list("pk", flat=True)
        }
        if any(product_id not in valid_ids for product_id in wishlist):
            raise ValueError("A product in your wishlist is no longer available.")
    except (ValueError, AttributeError) as error:
        return JsonResponse({"error": str(error)}, status=400)

    request.session["wishlist"] = wishlist
    return JsonResponse({"wishlist": wishlist})


@require_POST
def create_order(request):
    if not request.user.is_authenticated:
        return JsonResponse(
            {"error": "Sign in or create an account before placing an order."},
            status=401,
        )
    try:
        data = _read_json(request)
        customer = str(data.get("name", "")).strip()
        phone = str(data.get("phone", "")).strip()
        address = str(data.get("address", "")).strip()
        city = str(data.get("city", "")).strip()
        if not customer or not address or not city or not phone.isdigit() or not 7 <= len(phone) <= 15:
            raise ValueError("Enter your name, a valid phone number, delivery address, and city.")
        delivery_latitude, delivery_longitude = _coordinates(
            data,
            "deliveryLatitude",
            "deliveryLongitude",
        )

        cart = request.session.get("cart", {})
        if not cart:
            raise ValueError("Your cart is empty.")

        with transaction.atomic():
            entries = []
            subtotal = 0
            for product_id, quantity in cart.items():
                if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
                    raise ValueError("Your cart contains an invalid quantity.")
                product = Product.objects.select_for_update().filter(pk=product_id, is_active=True).first()
                if product is None:
                    raise ValueError("A product in your cart is no longer available.")
                if quantity > product.stock:
                    raise ValueError(f"Only {product.stock} of {product.name} are in stock.")
                entries.append((product, quantity))
                subtotal += product.price * quantity

            order = Order.objects.create(
                user=request.user,
                customer=customer,
                phone=phone,
                address=address,
                city=city,
                delivery_latitude=delivery_latitude,
                delivery_longitude=delivery_longitude,
                total=subtotal + (0 if subtotal >= 2000 else DELIVERY_FEE),
            )
            for product, quantity in entries:
                OrderItem.objects.create(
                    order=order,
                    product=product,
                    quantity=quantity,
                    unit_price=product.price,
                )
                product.stock -= quantity
                product.save(update_fields=["stock"])

    except (ValueError, AttributeError) as error:
        return JsonResponse({"error": str(error)}, status=400)

    request.session["cart"] = {}
    invalidate_product_catalog()
    cache.delete(f"{PURCHASE_CATEGORY_CACHE_PREFIX}{request.user.pk}")
    return JsonResponse({"order": _order_data(order, include_delivery_location=True)})


@require_POST
def create_product(request):
    if request.user.is_staff:
        application = None
    elif request.user.is_authenticated:
        application = getattr(request.user, "seller_application", None)
        if not application or application.status != "Approved":
            return JsonResponse(
                {"error": "An approved seller account is required to add products."},
                status=403,
            )
    else:
        return JsonResponse(
            {"error": "Sign in with an approved seller account to add products."},
            status=401,
        )
    try:
        data = _read_json(request)
        name = str(data.get("name", "")).strip()
        category = str(data.get("category", "")).strip()
        shop = application.shop if application else str(data.get("shop", "")).strip()
        image = str(data.get("image", "")).strip()
        description = str(data.get("description", "")).strip()
        try:
            price = int(data.get("price"))
            stock = int(data.get("stock"))
            rating = Decimal(str(data.get("rating", "5")))
        except (TypeError, ValueError, InvalidOperation):
            raise ValueError("Price, stock, and rating must be valid numbers.") from None

        valid_categories = {value for value, _ in Product.CATEGORIES}
        if not name or len(name) > 160 or not shop or len(shop) > 120:
            raise ValueError("Enter a product name and shop name.")
        if category not in valid_categories:
            raise ValueError("Choose a valid product category.")
        if price <= 0 or stock < 0 or rating < 0 or rating > 5:
            raise ValueError("Price must be positive, stock non-negative, and rating between 0 and 5.")
        if not image.startswith(("https://", "http://")):
            raise ValueError("Product image must be an http or https URL.")

        product = Product.objects.create(
            name=name,
            category=category,
            shop=shop,
            seller=request.user if application else None,
            image=image,
            description=description,
            price=price,
            stock=stock,
            rating=rating,
            badge="JUST ADDED",
        )
    except (ValueError, AttributeError) as error:
        return JsonResponse({"error": str(error)}, status=400)

    invalidate_product_catalog()
    invalidate_approved_shops()
    return JsonResponse({"product": _product_data(product)}, status=201)


@require_POST
def approve_seller(request, seller_id):
    if not request.user.is_staff:
        return JsonResponse({"error": "Admin sign-in is required to approve sellers."}, status=403)
    updated = SellerApplication.objects.filter(pk=seller_id).update(status="Approved")
    if not updated:
        return JsonResponse({"error": "Seller application not found."}, status=404)
    invalidate_approved_shops()
    return JsonResponse({"status": "Approved"})


@require_POST
def resolve_complaint(request, complaint_id):
    if not request.user.is_staff:
        return JsonResponse({"error": "Admin sign-in is required to resolve complaints."}, status=403)
    updated = Complaint.objects.filter(pk=complaint_id).update(status="Resolved")
    if not updated:
        return JsonResponse({"error": "Customer-care case not found."}, status=404)
    return JsonResponse({"status": "Resolved"})
