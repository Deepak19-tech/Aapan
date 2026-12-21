import http from "k6/http";
import { check, sleep } from "k6";

const baseUrl = (__ENV.BASE_URL || "http://127.0.0.1:8765").replace(/\/$/, "");

export const options = {
  stages: [
    { duration: "2m", target: 1500 },
    { duration: "5m", target: 1500 },
    { duration: "1m", target: 0 },
  ],
  thresholds: {
    http_req_duration: ["p(95)<1000"],
    http_req_failed: ["rate<0.01"],
  },
};

export default function () {
  const home = http.get(`${baseUrl}/`);
  check(home, { "storefront responds": (response) => response.status === 200 });

  const bootstrap = http.get(`${baseUrl}/api/bootstrap/`);
  check(bootstrap, {
    "shopper state responds": (response) => response.status === 200,
  });

  const catalog = http.get(`${baseUrl}/api/catalog/`);
  check(catalog, {
    "catalog responds with products": (response) =>
      response.status === 200 && Array.isArray(response.json("products")),
  });

  const shops = http.get(`${baseUrl}/api/shops/`);
  check(shops, {
    "shop locations respond": (response) =>
      response.status === 200 && Array.isArray(response.json("shops")),
  });

  sleep(2);
}
