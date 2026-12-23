const CACHE_NAME = "smartbill-static-v1";
const STATIC_ASSETS = [
  "/static/css/smartbill.css",
  "/static/css/smartbill-premium.css",
  "/static/js/smartbill.js",
  "/static/js/billing.js",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.addAll(STATIC_ASSETS)));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET" || new URL(request.url).origin !== self.location.origin) {
    return;
  }
  if (request.destination === "style" || request.destination === "script") {
    event.respondWith(
      caches.match(request).then((cached) => cached || fetch(request))
    );
  }
});
