// Only cache application assets. Never cache API responses, credentials or photos.
const cacheName = 'pets-shell-v1';
const assets = [
  '/',
  '/style.css',
  '/fonts/intake-kai.woff2',
  '/cover.js',
  '/cover.jpg',
  '/fonts/cover-kai.woff2',
  '/eye-guide.svg',
  '/tongue-guide.svg',
  '/app.js?v=intake-v1',
  '/intake.js',
  '/health-advice.js',
  '/test-results.js',
  '/questionnaire.js',
];
self.addEventListener('install', (event) =>
  event.waitUntil(
    (async () => {
      const cache = await caches.open(cacheName);
      await cache.addAll(assets);
      await self.skipWaiting();
    })(),
  ),
);
self.addEventListener('activate', (event) => event.waitUntil(self.clients.claim()));
self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);
  if (
    event.request.method !== 'GET' ||
    url.origin !== self.location.origin ||
    !assets.includes(url.pathname + url.search)
  )
    return;
  event.respondWith(
    (async () => {
      const cache = await caches.open(cacheName);
      try {
        const response = await fetch(event.request);
        if (response.ok) await cache.put(event.request, response.clone());
        return response;
      } catch {
        return (await cache.match(event.request)) || Response.error();
      }
    })(),
  );
});
