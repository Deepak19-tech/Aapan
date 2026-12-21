const categories = [
  {
    name: "Groceries",
    slug: "groceries",
    count: "18 local shops",
    image:
      "https://images.unsplash.com/photo-1542838132-92c53300491e?auto=format&fit=crop&w=600&q=80",
  },
  {
    name: "Home & Living",
    slug: "home-living",
    count: "24 local shops",
    image:
      "https://images.unsplash.com/photo-1616486338812-3dadae4b4ace?auto=format&fit=crop&w=600&q=80",
  },
  {
    name: "Fashion",
    slug: "fashion",
    count: "16 local shops",
    image:
      "https://images.unsplash.com/photo-1483985988355-763728e1935b?auto=format&fit=crop&w=600&q=80",
  },
  {
    name: "Beauty",
    slug: "beauty",
    count: "12 local shops",
    image:
      "https://images.unsplash.com/photo-1596462502278-27bfdc403348?auto=format&fit=crop&w=600&q=80",
  },
  {
    name: "Electronics",
    slug: "electronics",
    count: "9 local shops",
    image:
      "https://images.unsplash.com/photo-1498049794561-7780e7231661?auto=format&fit=crop&w=600&q=80",
  },
  {
    name: "Gifts",
    slug: "gifts",
    count: "21 local shops",
    image:
      "https://images.unsplash.com/photo-1513201099705-a9746e1e201f?auto=format&fit=crop&w=600&q=80",
  },
];
const money = (amount) => `Rs. ${Number(amount).toLocaleString("en-IN")}`;
const escapeHtml = (value) =>
  String(value).replace(
    /[&<>"']/g,
    (char) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        char
      ],
  );
const INTEREST_STORAGE_KEY = `aapan:category-interest:v1:${document.body.dataset.shopperKey || "guest"}`;
let applications = [];
let complaints = [];
let products = [];
let sellerProducts = [];
let cart = {};
let wishlist = [];
let orders = [];
let account = null;
let purchaseCategories = [];
let categoryInterests = readCategoryInterests();
let selectedCategory = "All";
let searchTerm = "";
let currentView = "home";
let toastTimer;
const DEFAULT_MAP_CENTER = [27.7172, 85.324];
const MAP_TILE_URL = "https://tile.openstreetmap.de/{z}/{x}/{y}.png";
let nearbyMap = null;
let nearbyShops = null;
let nearbyShopMarkers = [];
let nearbyUserMarker = null;
let sellerMap = null;
let sellerLocationMarker = null;
let selectedSellerLocation = null;
let deliveryMap = null;
let deliveryLocationMarker = null;
let orderTrackingMap = null;
const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];
const heartIcon =
  '<svg class="ui-icon heart-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78Z" /></svg>';
const cartIcon =
  '<svg class="ui-icon cart-icon" viewBox="0 0 24 24" aria-hidden="true"><circle cx="9" cy="21" r="1.25" /><circle cx="19" cy="21" r="1.25" /><path d="M2 3h2l2.7 12.2a2 2 0 0 0 2 1.6h9.5a2 2 0 0 0 2-1.6L22 8H5" /></svg>';

function readCategoryInterests() {
  try {
    const saved = JSON.parse(localStorage.getItem(INTEREST_STORAGE_KEY) || "{}");
    return Object.fromEntries(
      categories.map(({ name }) => {
        const score = Number(saved[name]);
        return [name, Number.isFinite(score) ? Math.max(0, Math.min(score, 20)) : 0];
      }),
    );
  } catch (error) {
    console.warn("Aapan could not read saved shopping preferences.", error);
    return {};
  }
}

function saveCategoryInterests() {
  try {
    localStorage.setItem(INTEREST_STORAGE_KEY, JSON.stringify(categoryInterests));
  } catch (error) {
    console.warn("Aapan could not save shopping preferences on this device.", error);
  }
}

function recordInterest(category, points = 1) {
  if (!categories.some((item) => item.name === category)) return;
  categoryInterests[category] = Math.min(
    20,
    (categoryInterests[category] || 0) + points,
  );
  saveCategoryInterests();
  renderPersonalizedProducts();
}

function recordProductInterest(productId, points = 1) {
  const product = products.find((item) => item.id === productId);
  if (product) recordInterest(product.category, points);
}

async function apiRequest(url, method = "GET", data) {
  const headers = {};
  if (data) {
    headers["Content-Type"] = "application/json";
    const csrf = document.cookie
      .split("; ")
      .find((item) => item.startsWith("csrftoken="))
      ?.split("=")[1];
    if (csrf) headers["X-CSRFToken"] = decodeURIComponent(csrf);
  }
  const response = await fetch(url, {
    method,
    headers,
    body: data ? JSON.stringify(data) : undefined,
  });
  const result = await response
    .json()
    .catch(() => ({ error: "The server returned an unreadable response." }));
  if (!response.ok)
    throw new Error(result.error || `Request failed (${response.status}).`);
  return result;
}
const postJson = (url, data) => apiRequest(url, "POST", data);
async function saveCart(nextCart) {
  const previous = cart;
  cart = nextCart;
  renderCart();
  try {
    const result = await postJson("/api/cart/", { cart });
    cart = result.cart;
    renderCart();
    return true;
  } catch (error) {
    cart = previous;
    renderCart();
    showToast(error.message);
    return false;
  }
}
function showToast(message) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 2400);
}
function openLayer(layer) {
  $("#overlay").classList.remove("hidden");
  layer.classList.remove("hidden");
  document.body.style.overflow = "hidden";
}
function closeLayers() {
  $$(".drawer,.modal").forEach((el) => el.classList.add("hidden"));
  $("#overlay").classList.add("hidden");
  document.body.style.overflow = "";
  if (orderTrackingMap) {
    orderTrackingMap.remove();
    orderTrackingMap = null;
  }
}
function setCategory(category) {
  searchTerm = "";
  $("#search-input").value = "";
  if (category !== "All") {
    const selected = categories.find((item) => item.name === category);
    if (selected) window.location.assign(`/categories/${selected.slug}/`);
    return;
  }
  if (document.body.dataset.categoryPage) {
    window.location.assign("/");
    return;
  }
  selectedCategory = "All";
  currentView = "home";
  $("#category-list-section").classList.remove("hidden");
  $("#featured-section").classList.add("hidden");
  renderProducts();
  $("#category-list-section").scrollIntoView({
    behavior: "smooth",
    block: "start",
  });
}
function filteredProducts() {
  let result = products.filter(
    (p) =>
      (selectedCategory === "All" || p.category === selectedCategory) &&
      (!searchTerm ||
        `${p.name} ${p.category} ${p.shop} ${p.description}`
          .toLowerCase()
          .includes(searchTerm)),
  );
  const sort = $("#sort-select").value;
  if (sort === "price-low") result.sort((a, b) => a.price - b.price);
  if (sort === "price-high") result.sort((a, b) => b.price - a.price);
  if (sort === "rating") result.sort((a, b) => b.rating - a.rating);
  return result;
}
function renderCategories() {
  $("#category-cards").innerHTML = categories
    .map(
      (c) =>
        `<a class="category-card" href="/categories/${c.slug}/"><img src="${c.image}" alt="${c.name}" loading="lazy"><span class="category-info"><span><strong>${c.name}</strong><small>${c.count}</small></span><span>↗</span></span></a>`,
    )
    .join("");
}
function productCardMarkup(p) {
  return `<article class="product-card"><div class="product-image-wrap" data-product="${p.id}"><img src="${p.image}" alt="${p.name}" loading="lazy"><span class="product-badge ${p.oldPrice ? "sale" : ""}">${p.badge || "LOCAL FIND"}</span><button class="heart-button ${wishlist.includes(p.id) ? "active" : ""}" data-wish="${p.id}" aria-label="${wishlist.includes(p.id) ? "Remove from" : "Add to"} wishlist">${heartIcon}</button></div><div class="product-details"><span class="shop-label"><i></i>${p.shop}</span><span class="product-name" data-product="${p.id}">${p.name}</span><div class="product-rating">★ ${p.rating} <span>(${p.reviews} reviews)</span></div><div class="product-bottom"><span class="product-price">${money(p.price)} ${p.oldPrice ? `<del>${money(p.oldPrice)}</del>` : ""}</span><button class="add-cart" data-add="${p.id}" aria-label="Add ${p.name} to cart">＋</button></div></div></article>`;
}
function renderProducts() {
  const list =
    currentView === "wishlist"
      ? products.filter((product) => wishlist.includes(product.id))
      : filteredProducts();
  $("#product-grid").innerHTML = list.map(productCardMarkup).join("");
  $("#empty-state").classList.toggle("hidden", list.length > 0);
  $("#product-grid").classList.toggle("hidden", list.length === 0);
}
function renderPersonalizedProducts() {
  const scores = { ...categoryInterests };
  purchaseCategories.forEach((category, index) => {
    scores[category] = (scores[category] || 0) + Math.max(1, 5 - index);
  });
  wishlist.forEach((id) => {
    const product = products.find((item) => item.id === id);
    if (product) scores[product.category] = (scores[product.category] || 0) + 2;
  });
  Object.keys(cart).forEach((id) => {
    const product = products.find((item) => item.id === id);
    if (product) scores[product.category] = (scores[product.category] || 0) + 1;
  });
  const recommendations = products
    .filter((product) => (scores[product.category] || 0) > 0 && !cart[product.id])
    .sort(
      (a, b) =>
        (scores[b.category] || 0) - (scores[a.category] || 0) ||
        b.rating - a.rating ||
        b.reviews - a.reviews,
    )
    .slice(0, 4);
  $("#personalized-section").classList.toggle(
    "hidden",
    recommendations.length === 0,
  );
  $("#personalized-products").innerHTML = recommendations
    .map(productCardMarkup)
    .join("");
}
function handleProductClick(event) {
  const wish = event.target.closest("[data-wish]");
  if (wish) {
    toggleWishlist(wish.dataset.wish);
    return;
  }
  const add = event.target.closest("[data-add]");
  if (add) {
    addToCart(add.dataset.add);
    return;
  }
  const product = event.target.closest("[data-product]");
  if (product) {
    recordProductInterest(product.dataset.product, 1);
    showProduct(product.dataset.product);
  }
}
async function addToCart(id) {
  const next = { ...cart, [id]: (cart[id] || 0) + 1 };
  if (await saveCart(next)) {
    recordProductInterest(id, 1);
    showToast(`${products.find((p) => p.id === id).name} added to your cart`);
  }
}
async function toggleWishlist(id) {
  const previous = [...wishlist];
  const isAdding = !wishlist.includes(id);
  wishlist = wishlist.includes(id)
    ? wishlist.filter((item) => item !== id)
    : [...wishlist, id];
  renderProducts();
  renderWishlistCount();
  try {
    const result = await postJson("/api/wishlist/", { wishlist });
    wishlist = result.wishlist;
    renderProducts();
    renderWishlistCount();
    if (isAdding) recordProductInterest(id, 3);
    showToast(
      wishlist.includes(id)
        ? "Saved to your wishlist"
        : "Removed from your wishlist",
    );
  } catch (error) {
    wishlist = previous;
    renderProducts();
    renderWishlistCount();
    showToast(error.message);
  }
}
function renderWishlistCount() {
  $("#wishlist-count").textContent = wishlist.length;
  $("#wishlist-count").classList.toggle("hidden", wishlist.length === 0);
  renderPersonalizedProducts();
}
function cartCount() {
  return Object.values(cart).reduce((a, b) => a + b, 0);
}
function cartTotal() {
  return Object.entries(cart).reduce(
    (sum, [id, qty]) =>
      sum + (products.find((p) => p.id === id)?.price || 0) * qty,
    0,
  );
}
function renderCart() {
  const entries = Object.entries(cart).filter(([, qty]) => qty > 0);
  $("#cart-count").textContent = cartCount();
  $("#mobile-cart-count").textContent = cartCount() > 9 ? "9+" : cartCount();
  $("#drawer-item-count").textContent = `(${cartCount()})`;
  renderPersonalizedProducts();
  if (!entries.length) {
    $("#cart-items").innerHTML =
      `<div class="cart-empty"><span>${cartIcon}</span><strong>Your cart is taking a little break.</strong><p>When something catches your eye, you can find it right here.</p></div>`;
    $("#cart-footer").classList.add("hidden");
    return;
  }
  $("#cart-footer").classList.remove("hidden");
  $("#cart-items").innerHTML = entries
    .map(([id, qty]) => {
      const p = products.find((item) => item.id === id);
      if (!p) return "";
      return `<div class="cart-line"><img src="${p.image}" alt=""><div><div class="cart-line-name">${p.name}</div><div class="cart-line-shop">${p.shop}</div><div class="cart-line-price">${money(p.price)}</div><div class="quantity-control"><button data-qty="${id}" data-delta="-1" aria-label="Decrease quantity">−</button><span>${qty}</span><button data-qty="${id}" data-delta="1" aria-label="Increase quantity">＋</button></div></div><button class="remove-line" data-remove="${id}" aria-label="Remove item">×</button></div>`;
    })
    .join("");
  $("#cart-subtotal").textContent = money(cartTotal());
  const remaining = Math.max(0, 2000 - cartTotal());
  $("#free-delivery-remaining").textContent = remaining
    ? money(remaining)
    : "all set";
  $("#delivery-progress-bar").style.width =
    `${Math.min(100, (cartTotal() / 2000) * 100)}%`;
  $$("[data-qty]").forEach((b) =>
    b.addEventListener("click", () => {
      const id = b.dataset.qty;
      const next = {
        ...cart,
        [id]: Math.max(0, (cart[id] || 0) + Number(b.dataset.delta)),
      };
      if (!next[id]) delete next[id];
      saveCart(next);
    }),
  );
  $$("[data-remove]").forEach((b) =>
    b.addEventListener("click", () => {
      const next = { ...cart };
      delete next[b.dataset.remove];
      saveCart(next);
    }),
  );
}
function showProduct(id) {
  const p = products.find((item) => item.id === id);
  if (!p) return;
  $("#product-modal").innerHTML =
    `<div class="product-modal-image"><img src="${p.image}" alt="${p.name}"></div><div class="product-modal-copy"><button class="close-button" data-close aria-label="Close">×</button><span class="eyebrow muted-eyebrow">${p.category.toUpperCase()} · ${p.badge || "LOCAL FIND"}</span><h2>${p.name}</h2><div class="product-rating">★ ${p.rating} <span>(${p.reviews} neighborhood reviews)</span></div><p>${p.description}</p><span class="shop-label"><i></i>Sold by ${p.shop} · ${p.stock} in stock</span><div class="detail-price">${money(p.price)} ${p.oldPrice ? `<del>${money(p.oldPrice)}</del>` : ""}</div><button class="button button-dark detail-add" data-detail-add="${p.id}">Add to cart <span>＋</span></button></div>`;
  openLayer($("#product-modal"));
  $("#product-modal [data-detail-add]").addEventListener("click", () => {
    addToCart(id);
    closeLayers();
  });
  $("#product-modal [data-close]").addEventListener("click", closeLayers);
}
function renderOrders() {
  $("#orders-body").innerHTML =
    orders
      .slice(0, 5)
      .map(
        (o, index) =>
          `<tr><td>${escapeHtml(o.id)}</td><td>${escapeHtml(o.customer)}</td><td>${escapeHtml(o.items)}</td><td>${money(o.total)}</td><td><span class="order-state ${o.status === "New order" ? "pending" : ""}">${escapeHtml(o.status)}</span></td><td>${o.deliveryLocation ? `<button class="text-link" type="button" data-track-seller-order="${index}">View map</button>` : "—"}</td></tr>`,
      )
      .join("") ||
    '<tr><td colspan="6">No orders yet. Your next customer is just around the corner.</td></tr>';
  $("#seller-order-count").textContent = String(
    orders.filter((o) => o.status !== "Delivered").length,
  ).padStart(2, "0");
}
function renderTopProducts() {
  $("#top-products").innerHTML =
    sellerProducts
      .slice(0, 4)
      .map(
        (p) =>
          `<div class="top-product"><img src="${p.image}" alt=""><div><strong>${p.name}</strong><small class="${p.stock < 6 ? "stock-warning" : ""}">${p.stock < 6 ? "Low stock · " : ""}${p.stock} in stock</small></div><b>${money(p.price)}</b></div>`,
      )
      .join("") ||
    '<p class="panel-heading">Your first products will show up here.</p>';
  $("#seller-product-count").textContent = String(sellerProducts.length);
}
function renderAdmin() {
  const pending = applications.filter(
    (item) => item.status === "Pending",
  ).length;
  $("#pending-seller-count").textContent = String(pending).padStart(2, "0");
  $(".admin-content .admin-count").textContent = `${pending} pending`;
  $("#approved-seller-count").textContent = String(
    118 + applications.filter((item) => item.status === "Approved").length,
  );
  $("#seller-approval-list").innerHTML =
    applications
      .map(
        (item) =>
          `<tr><td>${escapeHtml(item.shop)}</td><td>${escapeHtml(item.owner)}</td><td>${escapeHtml(item.category)}</td><td>${escapeHtml(item.applied)}</td><td><span class="approval-status ${item.status === "Approved" ? "approved" : ""}">${escapeHtml(item.status)}</span></td><td>${item.status === "Pending" ? `<button class="approve-button" data-approve="${item.id}">Approve</button>` : ""}</td></tr>`,
      )
      .join("") || '<tr><td colspan="6">No new seller applications.</td></tr>';
  $("#open-complaint-count").textContent =
    `${complaints.filter((item) => item.status === "Open").length} open`;
  $("#complaint-list").innerHTML =
    complaints
      .map(
        (item) =>
          `<div class="complaint-item"><div><strong>${escapeHtml(item.title)}</strong><small>${escapeHtml(item.detail)}</small></div>${item.status === "Open" ? `<button class="resolve-button" data-resolve="${item.id}">Resolve</button>` : '<span class="resolved-label">Resolved ✓</span>'}</div>`,
      )
      .join("") ||
    '<p class="panel-heading">No customer care cases. Lovely.</p>';
  const activity = orders.slice(0, 5);
  $("#admin-orders-body").innerHTML = activity
    .map(
      (order) =>
        `<tr><td>${escapeHtml(order.id)}</td><td>${escapeHtml(order.customer)}</td><td>Neighborhood shop</td><td>${money(order.total)}</td><td><span class="order-state ${order.status === "New order" ? "pending" : ""}">${escapeHtml(order.status)}</span></td></tr>`,
    )
    .join("");
  $("#admin-order-count").textContent = orders.length.toLocaleString("en-IN");
  $$("[data-approve]").forEach((button) =>
    button.addEventListener("click", async () => {
      const seller = applications.find(
        (item) => String(item.id) === button.dataset.approve,
      );
      if (!seller) return;
      try {
        await postJson(`/api/sellers/${seller.id}/approve/`, {});
        seller.status = "Approved";
        renderAdmin();
        showToast(`${seller.shop} is now part of Aapan`);
      } catch (error) {
        showToast(`${error.message} Sign in at /admin/ first.`);
      }
    }),
  );
  $$("[data-resolve]").forEach((button) =>
    button.addEventListener("click", async () => {
      const complaint = complaints.find(
        (item) => String(item.id) === button.dataset.resolve,
      );
      if (!complaint) return;
      try {
        await postJson(`/api/complaints/${complaint.id}/resolve/`, {});
        complaint.status = "Resolved";
        renderAdmin();
        showToast("Customer-care case resolved");
      } catch (error) {
        showToast(`${error.message} Sign in at /admin/ first.`);
      }
    }),
  );
}
function setMapStatus(id, message) {
  const status = $(`#${id}`);
  if (status) status.textContent = message;
}
function makeLeafletMap(elementId, center = DEFAULT_MAP_CENTER, zoom = 13) {
  if (!window.L) throw new Error("The map library did not load.");
  const map = window.L.map(elementId, {
    scrollWheelZoom: false,
    updateWhenIdle: true,
    updateWhenZooming: false,
  }).setView(center, zoom);
  window.L.tileLayer(MAP_TILE_URL, {
    maxZoom: 19,
    attribution:
      '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(map);
  return map;
}
function circleMarker(map, coordinates, color, label) {
  return window.L.circleMarker(coordinates, {
    radius: 8,
    color,
    fillColor: color,
    fillOpacity: 0.9,
    weight: 2,
  }).addTo(map).bindPopup(label);
}
function formatCoordinates(point) {
  return `${point[0].toFixed(5)}, ${point[1].toFixed(5)}`;
}
function distanceInKm(start, end) {
  const radians = (value) => (value * Math.PI) / 180;
  const latitudeDifference = radians(end[0] - start[0]);
  const longitudeDifference = radians(end[1] - start[1]);
  const value =
    Math.sin(latitudeDifference / 2) ** 2 +
    Math.cos(radians(start[0])) *
      Math.cos(radians(end[0])) *
      Math.sin(longitudeDifference / 2) ** 2;
  return 6371 * 2 * Math.atan2(Math.sqrt(value), Math.sqrt(1 - value));
}
function locateWithPermission(statusId, onLocated) {
  if (!navigator.geolocation) {
    setMapStatus(statusId, "Location access is not available in this browser.");
    return;
  }
  setMapStatus(statusId, "Waiting for location permission…");
  navigator.geolocation.getCurrentPosition(
    ({ coords }) => onLocated([coords.latitude, coords.longitude]),
    (error) => {
      const message =
        error.code === error.PERMISSION_DENIED
          ? "Location permission was declined. You can still place a pin on the map."
          : "Could not get your location. You can still place a pin on the map.";
      setMapStatus(statusId, message);
    },
    { enableHighAccuracy: false, maximumAge: 60000, timeout: 10000 },
  );
}
function renderNearbyShopMarkers() {
  nearbyShopMarkers.forEach((marker) => marker.remove());
  nearbyShopMarkers = nearbyShops.map((shop) => {
    const point = [shop.latitude, shop.longitude];
    const userPoint = nearbyUserMarker?.getLatLng();
    const distance = userPoint
      ? `<br><small>${distanceInKm([userPoint.lat, userPoint.lng], point).toFixed(1)} km away</small>`
      : "";
    const popup = `<strong>${escapeHtml(shop.name)}</strong><br><small>${escapeHtml(shop.category)} · ${shop.productCount} ${shop.productCount === 1 ? "product" : "products"}</small>${distance}`;
    return circleMarker(nearbyMap, point, "#537451", popup);
  });
}
async function loadNearbyMap() {
  const mapElement = $("#nearby-shops-map");
  if (!mapElement) return;
  if (!window.L) {
    setMapStatus("nearby-shops-status", "The map could not load. Check your connection and refresh.");
    return;
  }
  if (!nearbyMap) {
    nearbyMap = makeLeafletMap("nearby-shops-map");
    setTimeout(() => nearbyMap?.invalidateSize(), 100);
  }
  try {
    if (nearbyShops === null) {
      const result = await apiRequest("/api/shops/");
      nearbyShops = result.shops;
    }
    renderNearbyShopMarkers();
    if (nearbyShops.length) {
      setMapStatus(
        "nearby-shops-status",
        `${nearbyShops.length} approved ${nearbyShops.length === 1 ? "shop has" : "shops have"} shared a map location.`,
      );
      if (!nearbyUserMarker) {
        const bounds = window.L.latLngBounds(
          nearbyShops.map((shop) => [shop.latitude, shop.longitude]),
        );
        nearbyMap.fitBounds(bounds.pad(0.18), { maxZoom: 14 });
      }
    } else {
      setMapStatus(
        "nearby-shops-status",
        "No approved shops have pinned their location yet. Please check back soon.",
      );
      nearbyMap.setView(DEFAULT_MAP_CENTER, 12);
    }
  } catch (error) {
    setMapStatus("nearby-shops-status", `Could not load local shops: ${error.message}`);
  }
}
function initializeNearbyMapOnView() {
  const section = $("#nearby-shops-section");
  if (!section) return;
  if (!("IntersectionObserver" in window)) {
    loadNearbyMap();
    return;
  }
  const observer = new IntersectionObserver(
    ([entry]) => {
      if (entry.isIntersecting) {
        loadNearbyMap();
        observer.disconnect();
      }
    },
    { rootMargin: "200px" },
  );
  observer.observe(section);
}
function useShopperLocation() {
  loadNearbyMap().then(() => {
    if (!nearbyMap) return;
    locateWithPermission("nearby-shops-status", (point) => {
      if (nearbyUserMarker) nearbyUserMarker.remove();
      nearbyUserMarker = circleMarker(
        nearbyMap,
        point,
        "#d3764b",
        "<strong>Your location</strong>",
      );
      nearbyMap.setView(point, 13);
      renderNearbyShopMarkers();
      setMapStatus(
        "nearby-shops-status",
        "Showing your location and nearby shops. Your location is not saved to your account.",
      );
    });
  });
}
function updateSellerLocation(point, message) {
  selectedSellerLocation = point;
  if (sellerLocationMarker) {
    sellerLocationMarker.remove();
    sellerLocationMarker = null;
  }
  if (point && sellerMap) {
    sellerLocationMarker = circleMarker(
      sellerMap,
      point,
      "#537451",
      `<strong>${escapeHtml(account?.shop || "Your shop")}</strong>`,
    );
    sellerMap.setView(point, 16);
    $("#seller-location-label").textContent = formatCoordinates(point);
  } else {
    $("#seller-location-label").textContent = "No location saved";
  }
  setMapStatus("seller-location-status", message);
}
function initializeSellerMap() {
  const mapElement = $("#seller-shop-map");
  if (!mapElement) return;
  if (!window.L) {
    setMapStatus("seller-location-status", "The map could not load. Check your connection and refresh.");
    return;
  }
  const hasSavedPoint =
    account?.shopLatitude !== null &&
    account?.shopLatitude !== undefined &&
    account?.shopLongitude !== null &&
    account?.shopLongitude !== undefined;
  const point = hasSavedPoint
    ? [Number(account.shopLatitude), Number(account.shopLongitude)]
    : null;
  if (!sellerMap) {
    sellerMap = makeLeafletMap("seller-shop-map", point || DEFAULT_MAP_CENTER, point ? 16 : 13);
    sellerMap.on("click", (event) => {
      updateSellerLocation(
        [event.latlng.lat, event.latlng.lng],
        "Pin selected. Save to publish this shop location.",
      );
    });
  }
  if (point) {
    updateSellerLocation(point, "Your saved shop location.");
  }
  setTimeout(() => sellerMap?.invalidateSize(), 100);
}
function locateSellerShop() {
  initializeSellerMap();
  if (!sellerMap) return;
  locateWithPermission("seller-location-status", (point) => {
    updateSellerLocation(point, "Location selected. Save to publish this shop location.");
  });
}
function initializeDeliveryMap() {
  const mapElement = $("#delivery-map");
  if (!mapElement) return;
  if (!window.L) {
    setMapStatus("delivery-location-status", "The map could not load. You can still place your order without a pin.");
    return;
  }
  if (!deliveryMap) {
    deliveryMap = makeLeafletMap("delivery-map", DEFAULT_MAP_CENTER, 13);
    deliveryMap.on("click", (event) => {
      setDeliveryLocation([event.latlng.lat, event.latlng.lng]);
    });
  }
  const latitude = $("#delivery-latitude").value;
  const longitude = $("#delivery-longitude").value;
  if (latitude && longitude) {
    setDeliveryLocation([Number(latitude), Number(longitude)]);
  }
  setTimeout(() => deliveryMap?.invalidateSize(), 100);
}
function setDeliveryLocation(point) {
  $("#delivery-latitude").value = point[0].toFixed(6);
  $("#delivery-longitude").value = point[1].toFixed(6);
  if (deliveryLocationMarker) deliveryLocationMarker.remove();
  deliveryLocationMarker = circleMarker(
    deliveryMap,
    point,
    "#d3764b",
    "<strong>Your delivery pin</strong>",
  );
  deliveryMap.setView(point, 16);
  setMapStatus(
    "delivery-location-status",
    `Delivery pin set at ${formatCoordinates(point)}. It will be shared with shops fulfilling this order.`,
  );
}
function clearDeliveryLocation() {
  const latitude = $("#delivery-latitude");
  const longitude = $("#delivery-longitude");
  if (!latitude || !longitude) return;
  latitude.value = "";
  longitude.value = "";
  if (deliveryLocationMarker) {
    deliveryLocationMarker.remove();
    deliveryLocationMarker = null;
  }
  setMapStatus(
    "delivery-location-status",
    "Delivery pin cleared. The address above will still be used for delivery.",
  );
}
function locateDelivery() {
  initializeDeliveryMap();
  if (!deliveryMap) return;
  locateWithPermission("delivery-location-status", setDeliveryLocation);
}
function renderOrderHistory() {
  const section = $("#order-history-section");
  if (!section) return;
  const customerOrders = account?.type === "customer" ? orders : [];
  section.classList.toggle("hidden", customerOrders.length === 0);
  $("#order-history-list").innerHTML = customerOrders
    .map(
      (order, index) =>
        `<article class="order-history-card"><div><h3>${escapeHtml(order.id)}</h3><p>${escapeHtml(order.items)} · ${escapeHtml(order.status)}</p></div><div class="order-history-meta"><strong>${money(order.total)}</strong><span class="order-history-status">${escapeHtml(order.deliveryLocation ? "Delivery pin saved" : "Address only")}</span><button class="button button-dark" data-track-order="${index}" type="button">View update</button></div></article>`,
    )
    .join("");
}
function renderOrderTrackingMap(order) {
  const destination = order.deliveryLocation;
  if (!destination) return;
  if (!window.L) {
    setMapStatus("order-map-status", "The map could not load. Your delivery address is still on the order.");
    return;
  }
  if (orderTrackingMap) orderTrackingMap.remove();
  orderTrackingMap = makeLeafletMap("order-tracking-map", [
    destination.latitude,
    destination.longitude,
  ]);
  const destinationPoint = [destination.latitude, destination.longitude];
  const points = [destinationPoint];
  (order.shops || []).forEach((shop) => {
    const point = [shop.latitude, shop.longitude];
    points.push(point);
    circleMarker(
      orderTrackingMap,
      point,
      "#537451",
      `<strong>${escapeHtml(shop.name)}</strong><br><small>Shop location</small>`,
    );
    window.L.polyline([point, destinationPoint], {
      color: "#80956f",
      dashArray: "5 7",
      opacity: 0.65,
      weight: 2,
    }).addTo(orderTrackingMap);
  });
  circleMarker(
    orderTrackingMap,
    destinationPoint,
    "#d3764b",
    "<strong>Delivery destination</strong>",
  );
  if (points.length > 1) {
    orderTrackingMap.fitBounds(window.L.latLngBounds(points).pad(0.2), {
      maxZoom: 14,
    });
  }
  setMapStatus(
    "order-map-status",
    "Shop and drop-off locations only. This is not a live courier position or a road route.",
  );
  setTimeout(() => orderTrackingMap?.invalidateSize(), 120);
}
function setMobileTab(id) {
  $$(".mobile-tab").forEach((tab) =>
    tab.classList.toggle("active", tab.id === id),
  );
}
function showSeller() {
  closeLayers();
  document.body.classList.add("dashboard-open");
  $("#shop-view").classList.add("hidden");
  $("#admin-view").classList.add("hidden");
  $("#seller-view").classList.remove("hidden");
  renderOrders();
  renderTopProducts();
  setTimeout(initializeSellerMap, 100);
  window.scrollTo({ top: 0, behavior: "smooth" });
}
function showAdmin() {
  closeLayers();
  document.body.classList.add("dashboard-open");
  $("#shop-view").classList.add("hidden");
  $("#seller-view").classList.add("hidden");
  $("#admin-view").classList.remove("hidden");
  renderAdmin();
  window.scrollTo({ top: 0, behavior: "smooth" });
}
function showShop() {
  document.body.classList.remove("dashboard-open");
  $("#seller-view").classList.add("hidden");
  $("#admin-view").classList.add("hidden");
  $("#shop-view").classList.remove("hidden");
  setMobileTab("mobile-home");
  window.scrollTo({ top: 0, behavior: "smooth" });
}
function showCheckout() {
  if (!cartCount()) {
    showToast("Your cart is waiting for a little something");
    return;
  }
  if (!account) {
    window.location.assign(
      `/accounts/sign-in/?next=${encodeURIComponent("/checkout/")}`,
    );
    return;
  }
  closeLayers();
  $("#checkout-total").textContent = money(
    cartTotal() + (cartTotal() >= 2000 ? 0 : 100),
  );
  $("#checkout-form [name=name]").value = account.name || "";
  $("#checkout-form [name=phone]").value = account.phone || "";
  openLayer($("#checkout-modal"));
  setTimeout(initializeDeliveryMap, 120);
}
function showOrder(order) {
  const statuses = ["New order", "Preparing", "Ready for pickup", "Delivered"];
  const currentStatus = statuses.indexOf(order.status);
  const steps = statuses
    .map(
      (status, index) =>
        `<div class="tracking-step ${index > currentStatus ? "pending" : ""}"><i></i><div><strong>${escapeHtml(status)}</strong><small>${index === currentStatus ? "Current status" : index < currentStatus ? "Complete" : "Waiting for update"}</small></div></div>`,
    )
    .join("");
  const deliveryMap = order.deliveryLocation
    ? `<div class="order-map-wrap"><strong>Delivery location overview</strong><div class="map-container order-tracking-map" id="order-tracking-map" role="region" aria-label="Map showing the delivery destination and shop locations"></div><p class="map-status" id="order-map-status">Loading map…</p></div>`
    : '<div class="order-map-wrap"><p>No delivery pin was added. The address on your order will be used for delivery.</p></div>';
  const isSeller = account?.type === "seller";
  const customerName = escapeHtml(order.customer.split(" ")[0]);
  const intro = isSeller
    ? `Delivery for ${customerName}. Current status: ${escapeHtml(order.status)}.`
    : `Thanks, ${customerName}. Current status: ${escapeHtml(order.status)}.`;
  if (orderTrackingMap) {
    orderTrackingMap.remove();
    orderTrackingMap = null;
  }
  $("#order-modal").innerHTML =
    `<div class="order-success-icon">✓</div><span class="eyebrow muted-eyebrow">${order.status === "Delivered" ? "ORDER DELIVERED" : "ORDER UPDATE"}</span><h2 id="order-title">${order.status === "Delivered" ? "Delivered with care." : "It's in good hands."}</h2><p>${intro}</p><div class="order-number">ORDER NUMBER <strong>${escapeHtml(order.id)}</strong></div>${deliveryMap}<div class="tracking-steps">${steps}</div><button class="button button-dark checkout-button" data-close>Back to browsing <span>→</span></button>`;
  openLayer($("#order-modal"));
  $("#order-modal [data-close]").addEventListener("click", closeLayers);
  renderOrderTrackingMap(order);
}

async function initialize() {
  const [state, catalog] = await Promise.all([
    apiRequest("/api/bootstrap/"),
    apiRequest("/api/catalog/"),
  ]);
  products = catalog.products;
  sellerProducts = state.sellerProducts;
  cart = state.cart;
  wishlist = state.wishlist;
  orders = state.orders;
  purchaseCategories = state.purchaseCategories || [];
  applications = state.applications;
  complaints = state.complaints;
  account = state.account;
  const categoryPage = document.body.dataset.categoryPage;
  if (categoryPage) {
    selectedCategory = categoryPage;
    currentView = "catalog";
    $("#featured-section").classList.remove("hidden");
    $("#product-heading").innerHTML =
      `${escapeHtml(categoryPage)}, <em>nearby.</em>`;
    $("#product-subtitle").textContent =
      `Lovely things from neighborhood ${categoryPage.toLowerCase()} shops.`;
    recordInterest(categoryPage, 2);
  }
  renderCategories();
  renderProducts();
  renderCart();
  renderWishlistCount();
  renderOrders();
  renderTopProducts();
  renderOrderHistory();
  initializeNearbyMapOnView();
  $("#product-grid").addEventListener("click", handleProductClick);
  $("#personalized-products").addEventListener("click", handleProductClick);
  $("#search-form").addEventListener("submit", (e) => {
    e.preventDefault();
    searchTerm = $("#search-input").value.trim().toLowerCase();
    if (!searchTerm) {
      setCategory("All");
      return;
    }
    selectedCategory = "All";
    currentView = "catalog";
    $("#category-list-section").classList.add("hidden");
    $("#featured-section").classList.remove("hidden");
    $("#product-heading").innerHTML =
      `Search results for <em>“${$("#search-input").value.trim()}”</em>`;
    $("#product-subtitle").textContent =
      "Across the shops in your neighborhood.";
    renderProducts();
    $("#featured-section").scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  });
  $("#search-input").addEventListener("input", () => {
    if (!$("#search-input").value) setCategory("All");
  });
  $("#sort-select").addEventListener("change", renderProducts);
  $("#view-all").addEventListener("click", () => setCategory("All"));
  $("#clear-filters").addEventListener("click", () => setCategory("All"));
  $("#all-categories").addEventListener("click", () => {
    setCategory("All");
    $("#category-cards").scrollIntoView({
      behavior: "smooth",
      block: "center",
    });
  });
  $("#explore-button").addEventListener("click", () =>
    $("#category-cards").scrollIntoView({
      behavior: "smooth",
      block: "center",
    }),
  );
  $("#map-nav-button")?.addEventListener("click", () => {
    if ($("#shop-view").classList.contains("hidden")) showShop();
    $("#nearby-shops-section").scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
    loadNearbyMap();
  });
  $("#locate-shops-button")?.addEventListener("click", useShopperLocation);
  $$(".category-nav [data-category]").forEach((b) =>
    b.addEventListener("click", () => setCategory(b.dataset.category)),
  );
  $("#cart-button").addEventListener("click", () => {
    renderCart();
    openLayer($("#cart-drawer"));
  });
  $("#wishlist-button").addEventListener("click", () => {
    searchTerm = "";
    selectedCategory = "All";
    currentView = "wishlist";
    $("#category-list-section").classList.add("hidden");
    $("#featured-section").classList.remove("hidden");
    $("#product-heading").innerHTML = "Your <em>wishlist.</em>";
    $("#product-subtitle").textContent = "The local finds you saved for later.";
    $("#search-input").value = "";
    renderProducts();
    $("#featured-section").scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  });
  $("#checkout-button").addEventListener("click", showCheckout);
  $("#checkout-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.currentTarget;
    try {
      const result = await postJson(
        "/api/orders/",
        Object.fromEntries(new FormData(form).entries()),
      );
      orders.unshift(result.order);
      cart = {};
      renderCart();
      renderOrders();
      renderOrderHistory();
      closeLayers();
      showOrder(result.order);
      form.reset();
      clearDeliveryLocation();
    } catch (error) {
      showToast(error.message);
    }
  });
  $("#back-to-shop").addEventListener("click", showShop);
  $("#order-history-list")?.addEventListener("click", (event) => {
    const button = event.target.closest("[data-track-order]");
    if (!button) return;
    const order = orders[Number(button.dataset.trackOrder)];
    if (order) showOrder(order);
  });
  $("#orders-body").addEventListener("click", (event) => {
    const button = event.target.closest("[data-track-seller-order]");
    if (!button) return;
    const order = orders[Number(button.dataset.trackSellerOrder)];
    if (order) showOrder(order);
  });
  $("#locate-delivery-button")?.addEventListener("click", locateDelivery);
  $("#clear-delivery-location")?.addEventListener("click", clearDeliveryLocation);
  $("#locate-seller-button")?.addEventListener("click", locateSellerShop);
  $("#clear-seller-location")?.addEventListener("click", () => {
    updateSellerLocation(null, "Pin cleared. Save to remove the published shop location.");
  });
  $("#save-seller-location")?.addEventListener("click", async () => {
    const payload = selectedSellerLocation
      ? {
          latitude: selectedSellerLocation[0],
          longitude: selectedSellerLocation[1],
        }
      : { latitude: null, longitude: null };
    try {
      const result = await postJson("/api/seller/location/", payload);
      account.shopLatitude = result.latitude;
      account.shopLongitude = result.longitude;
      const savedPoint =
        result.latitude === null ? null : [result.latitude, result.longitude];
      updateSellerLocation(
        savedPoint,
        savedPoint
          ? "Shop location saved. Customers can see it after approval."
          : "Shop location removed from the public map.",
      );
      nearbyShops = null;
      if (nearbyMap) loadNearbyMap();
    } catch (error) {
      setMapStatus("seller-location-status", error.message);
    }
  });
  $("#admin-link")?.addEventListener("click", showAdmin);
  $("#admin-back").addEventListener("click", showShop);
  $("#mobile-home").addEventListener("click", () => setCategory("All"));
  $("#mobile-categories").addEventListener("click", () => {
    setMobileTab("mobile-categories");
    if ($("#shop-view").classList.contains("hidden")) showShop();
    setMobileTab("mobile-categories");
    setTimeout(() => {
      const target = document.body.dataset.categoryPage
        ? $("#category-nav")
        : $("#category-cards");
      target.scrollIntoView({
          behavior: "smooth",
          block: "start",
        });
    }, 60);
  });
  $("#mobile-cart").addEventListener("click", () => {
    setMobileTab("mobile-cart");
    $("#cart-button").click();
  });
  $("#mobile-wishlist").addEventListener("click", () => {
    setMobileTab("mobile-wishlist");
    $("#wishlist-button").click();
  });
  $("#add-product-button")?.addEventListener("click", () =>
    openLayer($("#add-modal")),
  );
  $("#add-product-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.currentTarget;
    const data = Object.fromEntries(new FormData(form).entries());
    data.image =
      "https://images.unsplash.com/photo-1490312278390-ab64016e0aa9?auto=format&fit=crop&w=700&q=80";
    data.description = `A lovely new find from ${account?.shop || "your shop"}, a neighborhood shop on Aapan.`;
    try {
      const result = await postJson("/api/products/", data);
      products.unshift(result.product);
      sellerProducts.unshift(result.product);
      nearbyShops = null;
      renderProducts();
      renderTopProducts();
      form.reset();
      closeLayers();
      showToast(`${result.product.name} added to your shop`);
    } catch (error) {
      showToast(error.message);
    }
  });
  $("#inventory-link").addEventListener("click", () =>
    showToast("Your inventory is up to date"),
  );
  $("#orders-link").addEventListener("click", () =>
    showToast(`${orders.length} orders in your shop`),
  );
  $("#overlay").addEventListener("click", closeLayers);
  $$("[data-close]").forEach((button) =>
    button.addEventListener("click", closeLayers),
  );
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeLayers();
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      $("#search-input").focus();
    }
  });
  if (document.body.dataset.openCheckout === "true") showCheckout();
  if (document.body.dataset.dashboard === "seller") showSeller();
  if (document.body.dataset.dashboard === "admin") showAdmin();
}
initialize().catch((error) => {
  console.error("Aapan failed to load from the Django backend.", error);
  const message = document.createElement("div");
  message.className = "app-error";
  message.setAttribute("role", "alert");
  message.textContent =
    "Aapan could not load its data. Start the Django server, then refresh.";
  document.body.prepend(message);
});
