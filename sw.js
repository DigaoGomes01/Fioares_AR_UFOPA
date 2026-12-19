/*! © 2026 Diego Gomes Simões (Digão Gomes) · Rede FioAres Brasil · Lei 9.609/1998 · sw-rev: p4x9-3l8m */
const CACHE_NAME = 'fioares-pwa-v12';
const ASSETS = [
  './',
  './index.html',
  './cache_dados.js',
  './story_bgs.js',
  './og-cover-fioares.png',
  './manifest.json',
  './favicon.ico',
  './favicon-32x32.png',
  './icon-192.png',
  './icon-512.png',
  './apple-touch-icon.png',
  './icon.svg'
];

self.addEventListener('install', event => {
  self.skipWaiting();
  event.waitUntil(
    caches.open(CACHE_NAME).then(cache => cache.addAll(ASSETS).catch(() => {}))
  );
});

self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys().then(keys => Promise.all(
      keys.filter(k => k !== CACHE_NAME).map(k => caches.delete(k))
    )).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', event => {
  if (
    event.request.url.includes('monitorar-backend.mma.gov.br') ||
    event.request.url.includes('/api-fioares/') ||
    event.request.url.includes('/api-metricas/')
  ) {
    // Sempre busca dados frescos da API e não intercepta telemetria
    event.respondWith(fetch(event.request));
    return;
  }
  event.respondWith(
    fetch(event.request).catch(() => caches.match(event.request))
  );
});
