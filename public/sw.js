/* Offline-first PWA Service Worker with network-only bypass for live deals JSON and API calls. */
const CACHE_NAME = "jp-family-deals-v9";
const PRECACHE_URLS = ["/", "/manifest.webmanifest", "/icon.svg"];

function isLiveBypassUrl(rawUrl, pathname) {
  return (
    pathname.includes("deals_live.json") ||
    pathname.includes("ski-map") ||
    pathname.endsWith(".kml") ||
    pathname.includes("/api/") ||
    rawUrl.includes("deals_live.json") ||
    rawUrl.includes("/api/")
  );
}

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(PRECACHE_URLS)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (isLiveBypassUrl(req.url, url.pathname)) {
    event.respondWith(fetch(req, { cache: "no-store" }));
    return;
  }
  if (req.mode === "navigate" || (req.headers.get("accept") || "").includes("text/html")) {
    event.respondWith(
      fetch(req).then((res) => {
        if (res && res.ok && !res.redirected) {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((c) => c.put(req, copy));
        }
        return res;
      }).catch(() => caches.match(req).then((r) => r || caches.match("/")))
    );
    return;
  }
  event.respondWith(
    caches.match(req).then((cached) => cached || fetch(req).then((res) => {
      if (res && res.ok && !res.redirected) {
        const copy = res.clone();
        caches.open(CACHE_NAME).then((c) => c.put(req, copy));
      }
      return res;
    }))
  );
});
