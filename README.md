# Aapan

Aapan is an e-commerce application focused on neighborhood shopping, built with Django, SQLite, HTML, CSS, and JavaScript.

## Run locally

From this directory, install dependencies, create the SQLite schema, seed the sample storefront, and start Django:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8765
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). The storefront is responsive across mobile, tablet, and desktop screens. The local SQLite database is `db.sqlite3`.

To manage products, orders, seller applications, and complaints with Django's admin, create an admin account and sign in:

```sh
python manage.py createsuperuser
```

Then visit [http://127.0.0.1:8765/admin/](http://127.0.0.1:8765/admin/). Seller approvals, complaint resolution, and marketplace administration require an authenticated staff session.

## Included flows

- Search products and filter by category; sort by price or rating.
- Browse products on separate category pages instead of displaying every category on the home page.
- Explore approved, location-sharing shops on an OpenStreetMap-powered map; sellers can place or remove their shop pin from the seller workspace.
- Optionally add a delivery pin during checkout, then view the destination and participating shop locations from the customer's order history.
- Get product recommendations from recent category browsing, saved items, cart activity, and prior orders.
- Save wishlist items and manage a server-session cart.
- Place a cash-on-delivery order; order details and stock changes are committed to SQLite.
- Register with email as a customer or seller; sign-up validates unique email, matching passwords, and Django's configured password rules.
- Apply to sell, then manage inventory and orders after a staff member approves the application.
- Add products from the seller workspace; each listing is linked to its seller account.
- Review marketplace orders, approve seller applications, and resolve customer-care cases.

Products, orders, inventory, seller applications, complaints, and admin actions are backed by Django models. Cart and wishlist contents are stored in Django sessions. Browser-side category interests are saved per account on that device; signed-in customers also receive recommendations based on order history. `seed_demo` can be run again safely; it adds sample catalog entries until each category has 100 products. These sample listings use illustrative Unsplash photos, ratings are left empty, and sellers should replace the sample details and photos with accurate inventory before taking orders.

## Accounts and social sign-in

The storefront and categories are public. Checkout, seller tools, and account features require sign-in. Email registration and sign-in work without third-party credentials. Google and Apple sign-in are provided through django-allauth and stay unavailable until their provider credentials are configured.

Copy `.env.example` to `.env`, add the credentials from each provider, then load them in the shell before starting Django:

```sh
cp .env.example .env
# Edit .env with your provider values, then:
source .env
```

Configure these callback URLs in the provider consoles:

- Google: `https://<your-domain>/oauth/google/login/callback/`
- Apple: `https://<your-domain>/oauth/apple/login/callback/`

Google credentials use `GOOGLE_OAUTH_CLIENT_ID` and `GOOGLE_OAUTH_CLIENT_SECRET`. Apple uses `APPLE_OAUTH_CLIENT_ID`, `APPLE_OAUTH_TEAM_ID`, `APPLE_OAUTH_KEY_ID`, and `APPLE_OAUTH_PRIVATE_KEY_FILE` (the path to the downloaded private key). Keep `.env` and the Apple key out of version control. Apple requires a verified domain and HTTPS callback URL.

## Scaling beyond local development

The local configuration intentionally uses SQLite. It is suitable for development, but it is not the database configuration for a 1,500-concurrent-customer launch. Production mode refuses to start without PostgreSQL, shared Redis, a production secret, and allowed hosts. Production settings can be supplied through environment variables:

- `DATABASE_URL`: PostgreSQL connection URL. The app enables 60-second persistent connections and connection health checks.
- `REDIS_URL`: shared Redis endpoint for catalog and order-category recommendation caches, plus cached database sessions shared across app workers.
- `AAPAN_SECRET_KEY`, `AAPAN_DEBUG=0`, `AAPAN_ALLOWED_HOSTS`, and `AAPAN_CSRF_TRUSTED_ORIGINS`: required production security configuration. Secure session and CSRF cookies are enabled when debug mode is off.

Example values are commented in `.env.example`; set production secrets in the hosting provider rather than committing them.

The application separates the public catalog from per-customer session data, compresses responses, and caches catalog data for 60 seconds and the public catalog response for 30 seconds. Checkout/product changes clear the server-side catalog caches. Customer order-category summaries are cached for five minutes and cleared after checkout. `collectstatic` prepares compressed static assets; use a CDN/object store for public static and product images at scale.

Maps use Leaflet with OpenStreetMap-based tiles from the OpenStreetMap Germany tile service. Browser location is requested only after the shopper or seller chooses “Use my location”; a shopper can also place a pin manually. Delivery coordinates are optional and are only included in the order details returned to that customer and the sellers fulfilling that order. Order maps show saved shop and drop-off locations, not courier GPS or a driving route. The public tile service is for prototype/moderate use; for a commercial high-volume launch, use a tile service or hosted map provider whose usage policy and capacity match the deployment.

The application code is configured for PostgreSQL, shared Redis, and multi-worker deployment, but this is not a measured guarantee of 1,500 concurrent users. Capacity depends on hosting CPU/RAM, database connection limits and pooling, Redis, catalog size, external image hosting, and traffic pattern. Before launch, deploy those services, run migrations and `collectstatic`, use a production WSGI/ASGI server behind a load balancer, and load-test realistic browse/cart/checkout traffic to at least 1,500 virtual users while monitoring latency, error rate, database connections, and stock contention. SQLite local test results do not prove production concurrency.

For an initial read-only browse test, install k6 and run `k6 run -e BASE_URL=https://<staging-domain> loadtest/browse.js`. It ramps to 1,500 virtual users and checks the storefront, shopper state, and shared catalog endpoints against starter latency/error thresholds. This does not load-test sign-in or checkout; test those separately in an isolated staging environment with dedicated accounts and stock.

## Current scope

The project uses SQLite locally and supports cash on delivery. Digital payment gateways, delivery-partner integrations, live courier GPS, and road-route guidance require external provider setup and are not enabled yet.
