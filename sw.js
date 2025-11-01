const CACHE_VERSION = 'v3';
const CACHE_NAME = `ftfl-static-${CACHE_VERSION}`;

const TOPICS_DATA_URL = './data/topics.js?v=20251101-03';

const PRECACHE_URLS = [
  './',
  './index.html',
  './topic.html',
  './manifest.json',
  './styles/main.css',
  './styles/print.css',
  './data/topics.js',
  TOPICS_DATA_URL
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => cache.addAll(PRECACHE_URLS))
      .then(() => self.skipWaiting())
      .catch((error) => {
        console.error('[ftfl-sw] Precache failed:', error);
      })
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys.map((key) => {
            if (key !== CACHE_NAME && key.startsWith('ftfl-static-')) {
              return caches.delete(key);
            }
            return null;
          })
        )
      )
      .then(() => self.clients.claim())
  );
});

function shouldHandleFetch(request) {
  if (request.method !== 'GET') return false;
  const url = new URL(request.url);
  return url.origin === self.location.origin;
}

self.addEventListener('fetch', (event) => {
  if (!shouldHandleFetch(event.request)) {
    return;
  }

  event.respondWith(
    caches.match(event.request).then((cachedResponse) => {
      const networkFetch = fetch(event.request)
        .then((response) => {
          const cloned = response.clone();
          caches.open(CACHE_NAME).then((cache) => {
            cache.put(event.request, cloned);
          });
          return response;
        })
        .catch(() => {
          if (cachedResponse) {
            return cachedResponse;
          }
          if (event.request.mode === 'navigate') {
            const requestURL = new URL(event.request.url);
            if (requestURL.pathname.endsWith('topic.html')) {
              return caches.match('./topic.html');
            }
            return caches.match('./index.html');
          }
          throw new Error('Network error and no cache available');
        });

      return cachedResponse || networkFetch;
    })
  );
});
