import json
from itertools import product as cartesian_product
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from store.catalog_cache import invalidate_product_catalog
from store.models import Complaint, Order, OrderItem, Product, SellerApplication


CATALOG_VARIANTS = {
    "Groceries": {
        "items": [
            "Himalayan red rice",
            "Aromatic basmati rice",
            "Red lentils",
            "Black lentils",
            "Buckwheat flour",
            "Millet flour",
            "Rolled oats",
            "Chickpeas",
            "Kidney beans",
            "Valley-grown coffee beans",
            "Loose-leaf green tea",
            "Wildflower honey",
            "Ginger-lemon preserve",
            "Timure pepper",
            "Turmeric powder",
            "Dried apple rings",
            "Crispy beaten rice",
            "Cultured ghee",
            "Cold-pressed mustard oil",
            "Homestyle tomato achar",
        ],
        "options": ["250 g", "500 g", "750 g", "1 kg", "2 kg"],
        "shops": [
            "Juniper Pantry",
            "The Honey House",
            "Roast Local",
            "Valley Basket",
            "Aama's Pantry",
        ],
        "description": "Sample grocery listing with an illustrative product photograph.",
        "base_price": 120,
        "item_price_step": 25,
        "option_price_step": 80,
    },
    "Home & Living": {
        "items": [
            "Hand-thrown stoneware mug",
            "Woven bamboo market basket",
            "Linen cushion cover",
            "Hand-poured soy candle",
            "Oak serving board",
            "Cotton table runner",
            "Ceramic planter",
            "Wool throw blanket",
            "Rattan pendant shade",
            "Recycled glass vase",
            "Bamboo storage tray",
            "Handwoven wall hanging",
            "Linen tea towel set",
            "Wooden bedside lamp",
            "Wool felt coaster set",
            "Ceramic dinner plate",
            "Jute floor mat",
            "Woven laundry hamper",
            "Macrame plant hanger",
            "Handcrafted incense holder",
        ],
        "options": ["Natural", "Sand", "Sage", "Charcoal", "Ochre"],
        "shops": [
            "Clay & Kind",
            "Bamboo & Co.",
            "The Woven Corner",
            "Loom & Living",
            "Hearth Studio",
        ],
        "description": "Sample home listing with an illustrative product photograph.",
        "base_price": 300,
        "item_price_step": 130,
        "option_price_step": 90,
    },
    "Fashion": {
        "items": [
            "Everyday linen tote",
            "Handwoven cotton scarf",
            "Soft wool beanie",
            "Relaxed cotton shirt",
            "Leather card holder",
            "Canvas daypack",
            "Linen wrap skirt",
            "Hand-knit socks",
            "Cotton kurta",
            "Woven belt",
            "Lightweight shawl",
            "Reversible bucket hat",
            "Leather crossbody bag",
            "Organic cotton tee",
            "Warm fingerless gloves",
            "Everyday apron",
            "Embroidered pocket pouch",
            "Handloom waistcoat",
            "Soft jersey dress",
            "Market-day shoulder bag",
        ],
        "options": ["Natural", "Indigo", "Olive", "Rust", "Midnight"],
        "shops": [
            "Thread & Earth",
            "Aama's Loom",
            "Good Thread Collective",
            "Valley Stitch",
            "The Indigo Room",
        ],
        "description": "Sample fashion listing with an illustrative product photograph.",
        "base_price": 400,
        "item_price_step": 150,
        "option_price_step": 130,
    },
    "Beauty": {
        "items": [
            "Forest floor face oil",
            "Aloe daily moisturizer",
            "Gentle oat cleanser",
            "Rosewater face mist",
            "Herbal shampoo bar",
            "Nourishing hair oil",
            "Cocoa butter body balm",
            "Mineral clay mask",
            "Calendula hand cream",
            "Citrus lip balm",
            "Green tea toner",
            "Botanical bath salts",
            "Himalayan salt soap",
            "Vitamin C serum",
            "Lavender body lotion",
            "Neem face wash",
            "Honey sugar scrub",
            "Shea butter foot cream",
            "Jasmine roll-on perfume",
            "Reusable cotton face rounds",
        ],
        "options": ["15 ml", "30 ml", "50 ml", "100 ml", "Travel size"],
        "shops": [
            "Wild Fern Botanics",
            "Sapling & Sage",
            "Ritu Naturals",
            "Valley Botanics",
            "Soft Earth Care",
        ],
        "description": "Sample beauty listing with an illustrative product photograph.",
        "base_price": 300,
        "item_price_step": 100,
        "option_price_step": 80,
    },
    "Electronics": {
        "items": [
            "Pocket-size bluetooth speaker",
            "Wireless over-ear headphones",
            "Compact wireless mouse",
            "Braided USB-C charging cable",
            "Fast wall charger",
            "Portable power bank",
            "Adjustable phone stand",
            "Bluetooth keyboard",
            "Smart LED desk lamp",
            "Fitness tracker band",
            "Compact digital camera",
            "Noise-isolating earbuds",
            "USB desk microphone",
            "Laptop sleeve",
            "Wireless charging pad",
            "Multi-port travel adapter",
            "Portable reading light",
            "Rechargeable mini fan",
            "HD webcam",
            "Protective tablet case",
        ],
        "options": ["Graphite", "Silver", "Navy", "White", "Rose"],
        "shops": [
            "The Gadget Nook",
            "Smart Corner",
            "Nextdoor Tech",
            "Valley Electronics",
            "Good Plug",
        ],
        "description": "Sample electronics listing with an illustrative product photograph.",
        "base_price": 1000,
        "item_price_step": 500,
        "option_price_step": 350,
    },
    "Gifts": {
        "items": [
            "Little brass sun earrings",
            "Hand-painted ceramic bowl",
            "Lokta paper journal",
            "Carved wooden keepsake box",
            "Woven friendship bracelet",
            "Handmade beeswax candle",
            "Miniature felted yak",
            "Pressed-flower bookmark",
            "Hand-dyed silk scarf",
            "Clay incense holder",
            "Block-printed gift wrap",
            "Hand-carved tea scoop",
            "Embroidered coin purse",
            "Glass bead necklace",
            "Small-batch greeting card set",
            "Woven wool ornament",
            "Handmade pottery tea cup",
            "Natural-dye bandana",
            "Painted wooden magnet set",
            "Upcycled fabric pouch",
        ],
        "options": ["Sunrise", "Himalayan", "Fern", "Moonlight", "Wildflower"],
        "shops": [
            "Sunroom Studio",
            "Little Light Studio",
            "The Craft Shed",
            "Kathmandu Keepsakes",
            "Handprint Studio",
        ],
        "description": "Sample gift listing with an illustrative product photograph.",
        "base_price": 300,
        "item_price_step": 120,
        "option_price_step": 100,
    },
}


PRODUCTS = [
    {
        "name": "Hand-thrown Sunday mug",
        "category": "Home & Living",
        "price": 850,
        "old_price": 1050,
        "rating": 4.9,
        "reviews": 32,
        "shop": "Clay & Kind",
        "stock": 8,
        "badge": "LOCAL FAVORITE",
        "image": "https://images.unsplash.com/photo-1514228742587-6b1558fcca3d?auto=format&fit=crop&w=700&q=80",
        "description": "A little morning ritual, made by hand. This speckled stoneware mug is wheel-thrown in small batches and finished with a food-safe glaze.",
    },
    {
        "name": "Wildflower honey · 500g",
        "category": "Groceries",
        "price": 620,
        "rating": 5,
        "reviews": 18,
        "shop": "The Honey House",
        "stock": 14,
        "badge": "FROM THE HILLS",
        "image": "https://images.unsplash.com/photo-1587049352851-8d4e89133924?auto=format&fit=crop&w=700&q=80",
        "description": "Raw, unfiltered honey gathered from wildflowers in the hills above the valley. Naturally sweet, never heated, and full of the good stuff.",
    },
    {
        "name": "Everyday linen tote",
        "category": "Fashion",
        "price": 1250,
        "old_price": 1500,
        "rating": 4.8,
        "reviews": 24,
        "shop": "Thread & Earth",
        "stock": 12,
        "badge": "SMALL BATCH",
        "image": "https://images.unsplash.com/photo-1590874103328-eac38a683ce7?auto=format&fit=crop&w=700&q=80",
        "description": "Your market-day companion. A sturdy, reusable tote sewn from soft, locally sourced linen with a roomy interior and comfortable shoulder straps.",
    },
    {
        "name": "Forest floor face oil",
        "category": "Beauty",
        "price": 1450,
        "rating": 4.9,
        "reviews": 41,
        "shop": "Wild Fern Botanics",
        "stock": 6,
        "badge": "PLANT POWERED",
        "image": "https://images.unsplash.com/photo-1608248543803-ba4f8c70ae0b?auto=format&fit=crop&w=700&q=80",
        "description": "A nourishing botanical blend made with cold-pressed oils and herbs. A few drops leave skin soft and happy, without any synthetic fragrance.",
    },
    {
        "name": "Market morning basket",
        "category": "Home & Living",
        "price": 1800,
        "rating": 4.7,
        "reviews": 16,
        "shop": "Bamboo & Co.",
        "stock": 4,
        "badge": "HANDWOVEN",
        "image": "https://images.unsplash.com/photo-1591129841117-3adfd313e34f?auto=format&fit=crop&w=700&q=80",
        "description": "Handwoven from sustainably harvested bamboo by a family workshop just outside the city. Every basket has its own character.",
    },
    {
        "name": "Valley-grown coffee beans",
        "category": "Groceries",
        "price": 980,
        "rating": 4.9,
        "reviews": 53,
        "shop": "Roast Local",
        "stock": 22,
        "badge": "BESTSELLER",
        "image": "https://images.unsplash.com/photo-1559056199-641a0ac8b55e?auto=format&fit=crop&w=700&q=80",
        "description": "Bright, smooth beans grown and roasted right here in Nepal. Notes of cocoa, citrus, and a slow Sunday morning.",
    },
    {
        "name": "Little brass sun earrings",
        "category": "Gifts",
        "price": 740,
        "rating": 4.8,
        "reviews": 29,
        "shop": "Sunroom Studio",
        "stock": 9,
        "badge": "MADE BY HAND",
        "image": "https://images.unsplash.com/photo-1535632066927-ab7c9ab60908?auto=format&fit=crop&w=700&q=80",
        "description": "A tiny bit of sunshine for every day. These lightweight brass earrings are shaped and polished by hand in a small Kathmandu studio.",
    },
    {
        "name": "Pocket-size bluetooth speaker",
        "category": "Electronics",
        "price": 2400,
        "rating": 4.6,
        "reviews": 11,
        "shop": "The Gadget Nook",
        "stock": 7,
        "badge": "NEIGHBOR PICK",
        "image": "https://images.unsplash.com/photo-1608043152269-423dbba4e7e1?auto=format&fit=crop&w=700&q=80",
        "description": "Big sound, little footprint. Easy to carry from the kitchen to the balcony, with a full day's battery life and simple Bluetooth pairing.",
    },
]


class Command(BaseCommand):
    help = "Create the sample Aapan catalog, orders, seller applications, and complaints."

    def handle(self, *args, **options):
        image_catalog_path = Path(__file__).with_name("demo_product_images.json")
        try:
            with image_catalog_path.open(encoding="utf-8") as image_file:
                image_catalog = json.load(image_file)
        except (OSError, json.JSONDecodeError) as error:
            raise CommandError(f"Unable to load sample product images: {error}") from error
        if not isinstance(image_catalog, dict):
            raise CommandError("The sample product image file must contain a category mapping.")

        for category in CATALOG_VARIANTS:
            images = image_catalog.get(category, [])
            if not isinstance(images, list):
                raise CommandError(f"Expected an image list for {category}.")
            urls = [
                image.get("url")
                for image in images[:100]
                if isinstance(image, dict)
            ]
            if (
                len(urls) < 100
                or any(
                    not isinstance(url, str)
                    or not url.startswith(
                        (
                            "https://images.unsplash.com/",
                            "https://plus.unsplash.com/",
                        )
                    )
                    for url in urls
                )
                or len(set(urls)) < 100
            ):
                raise CommandError(
                    f"Expected at least 100 unique Unsplash images for {category}."
                )

        created_products = 0
        product_by_name = {}
        for data in PRODUCTS:
            product, created = Product.objects.get_or_create(name=data["name"], defaults=data)
            product_by_name[product.name] = product
            created_products += created

        existing_names = set(Product.objects.values_list("name", flat=True))
        for category, data in CATALOG_VARIANTS.items():
            images = image_catalog[category]
            category_count = Product.objects.filter(category=category).count()
            for index, (item, option) in enumerate(
                cartesian_product(data["items"], data["options"])
            ):
                if category_count >= 100:
                    break
                name = f"{item} · {option}"
                if name in existing_names:
                    continue
                image = images[index]
                item_index, option_index = divmod(index, 5)
                defaults = {
                    "category": category,
                    "price": (
                        data["base_price"]
                        + item_index * data["item_price_step"]
                        + option_index * data["option_price_step"]
                    ),
                    "rating": 0,
                    "reviews": 0,
                    "shop": data["shops"][item_index % len(data["shops"])],
                    "stock": 4 + (index * 7) % 27,
                    "badge": "SAMPLE",
                    "image": image["url"],
                    "description": (
                        f"{data['description']} Replace this sample listing with "
                        "seller-provided details and product photos before selling."
                    ),
                }
                _, created = Product.objects.get_or_create(name=name, defaults=defaults)
                if created:
                    created_products += 1
                    category_count += 1
                    existing_names.add(name)

        order_samples = [
            ("Asha Shrestha", "9812345678", "Thamel, Kathmandu", "Kathmandu", "Preparing", "Hand-thrown Sunday mug", 2),
            ("Rohan Karki", "9812345679", "Patan, Lalitpur", "Lalitpur", "Ready for pickup", "Market morning basket", 1),
            ("Mina Gurung", "9812345680", "Boudha, Kathmandu", "Kathmandu", "New order", "Wildflower honey · 500g", 3),
            ("Nisha Rai", "9812345681", "Jawalakhel, Lalitpur", "Lalitpur", "Delivered", "Everyday linen tote", 1),
        ]
        created_orders = 0
        for customer, phone, address, city, status, product_name, quantity in order_samples:
            order, created = Order.objects.get_or_create(
                customer=customer,
                phone=phone,
                address=address,
                city=city,
                defaults={
                    "total": product_by_name[product_name].price * quantity,
                    "payment_method": "Cash on delivery",
                    "status": status,
                },
            )
            if created:
                OrderItem.objects.create(
                    order=order,
                    product=product_by_name[product_name],
                    quantity=quantity,
                    unit_price=product_by_name[product_name].price,
                )
                created_orders += 1

        applications = [
            ("Juniper Pantry", "Kabita Thapa", "Groceries", "Today"),
            ("Aama's Loom", "Sujata Gurung", "Fashion", "Yesterday"),
            ("Little Light Studio", "Bikash Shahi", "Gifts & crafts", "2 days ago"),
        ]
        for shop, owner, category, applied in applications:
            SellerApplication.objects.get_or_create(shop=shop, defaults={
                "owner": owner, "category": category, "applied": applied,
            })

        complaints = [
            ("Package arrived later than expected", "Order AP-2472 · Mina G."),
            ("Item was different from the listing", "Order AP-2468 · Ravi P."),
        ]
        for title, detail in complaints:
            Complaint.objects.get_or_create(title=title, defaults={"detail": detail})

        if created_products:
            invalidate_product_catalog()

        self.stdout.write(self.style.SUCCESS(
            f"Demo data ready: {created_products} products and {created_orders} orders added."
        ))
