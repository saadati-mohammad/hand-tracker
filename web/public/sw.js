const CACHE_NAME = "air-violin-shell-v2";
const SHELL = ["/", "/icon.svg", "/site.webmanifest"];

async function precacheShell() {
  const cache = await caches.open(CACHE_NAME);
  const response = await fetch("/");
  if (!response.ok) throw new Error(`Unable to cache the app shell (${response.status}).`);
  await cache.put("/", response.clone());

  const html = await response.text();
  const assets = new Set(SHELL.slice(1).map((path) => new URL(path, self.location.origin).href));
  for (const [, reference] of html.matchAll(/(?:src|href)\s*=\s*["']([^"']+)["']/gi)) {
    try {
      const url = new URL(reference, self.location.origin);
      if (url.origin === self.location.origin && /\.(?:js|css|svg|webmanifest)$/.test(url.pathname)) {
        assets.add(url.href);
      }
    } catch {
      // Ignore malformed or non-URL asset references in the document.
    }
  }
  await cache.addAll([...assets]);

  // Pre-cache self-hosted font files referenced by the production stylesheet;
  // CSS assets are fingerprinted by Vite, so discover the current URLs here.
  const fonts = new Set();
  for (const stylesheet of assets) {
    if (!new URL(stylesheet).pathname.endsWith(".css")) continue;
    const cssResponse = await cache.match(stylesheet, { ignoreVary: true });
    if (!cssResponse) continue;
    const css = await cssResponse.text();
    for (const [, reference] of css.matchAll(/url\(\s*["']?([^"')]+)["']?\s*\)/gi)) {
      try {
        const url = new URL(reference, stylesheet);
        if (url.origin === self.location.origin && /\.(?:woff2?|ttf|otf)$/.test(url.pathname)) {
          fonts.add(url.href);
        }
      } catch {
        // Ignore data URLs or malformed font references.
      }
    }
  }
  if (fonts.size) await cache.addAll([...fonts]);
  await self.skipWaiting();
}

self.addEventListener("install", (event) => {
  event.waitUntil(precacheShell());
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  if (request.destination === "document") {
    event.respondWith(fetch(request).then((response) => {
      const copy = response.clone();
      void caches.open(CACHE_NAME).then((cache) => cache.put("/", copy));
      return response;
    }).catch(async () => (await caches.match("/", { ignoreVary: true })) || Response.error()));
    return;
  }
  if (url.pathname.startsWith("/models/") || url.pathname.startsWith("/wasm/") || /\.(?:js|css|svg|webmanifest|woff2?)$/.test(url.pathname)) {
    event.respondWith(caches.match(request, { ignoreVary: true }).then((cached) => {
      if (cached) return cached;
      return fetch(request).then((response) => {
        if (response.ok) {
          const copy = response.clone();
          void caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
        }
        return response;
      });
    }));
  }
});
