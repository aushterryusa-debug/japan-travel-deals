/* Cache only static app assets. Quote-bearing HTML and JSON need a network response. */
const CACHE_NAME = "jp-family-deals-static-v3";
const STATIC_ASSETS = ["/manifest.webmanifest", "/icon.svg"];
const OFFLINE_PAGE = '<!doctype html><html lang="zh-Hant-HK"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>無法載入最新報價</title><main><h1>目前離線</h1><p>機票及住宿報價需要連線更新。請重新連線後再載入此頁。</p></main></html>';

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.addAll(STATIC_ASSETS)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const previous = (await caches.keys()).filter((name) => name.startsWith("jp-family-deals-") && name !== CACHE_NAME);
    await Promise.all(previous.map((name) => caches.delete(name)));
    if (previous.length) {
      const windows = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
      for (const client of windows) {
        const url = new URL(client.url);
        if (url.origin === self.location.origin && ["/", "/index", "/index.html"].includes(url.pathname)) {
          // Do not await navigation while activation must finish before it can complete.
          client.navigate(client.url).catch((error) => console.warn("Refresh cached dashboard", error.message));
        }
      }
    }
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", (event) => {
  const req = event.request, url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== self.location.origin) return;
  if (req.mode === "navigate" || req.headers.get("accept")?.includes("text/html")) {
    event.respondWith(fetch(req, { cache: "no-store" }).catch(() =>
      new Response(OFFLINE_PAGE, { headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store" } })));
  } else if (url.pathname === "/deals_live.json" || url.pathname.startsWith("/api/")) {
    event.respondWith(fetch(req, { cache: "no-store" }));
  } else if (STATIC_ASSETS.includes(url.pathname)) {
    event.respondWith(caches.match(req).then((cached) => cached || fetch(req)));
  }
});
