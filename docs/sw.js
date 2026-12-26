const CACHE = 'uyap-xml-pwa-v4';
const ASSETS = ['./', './index.html', './app.js', './ilam.js', './manifest.json', './icon-192.png', './icon-512.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(ASSETS)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});

self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  const url = new URL(e.request.url);
  if (url.origin !== location.origin) return;
  if (url.pathname.endsWith('/tcmb_guncel.json')) {
    // TCMB verisi asla eski önbellekten verilmez: önce ağ, yalnızca çevrimdışıysa önbellek
    e.respondWith(
      fetch(url.origin + url.pathname, { cache: 'no-store' }).then(res => {
        const copy = res.clone();
        caches.open(CACHE).then(c => c.put('./tcmb_guncel.json', copy));
        return res;
      }).catch(() => caches.match('./tcmb_guncel.json'))
    );
    return;
  }
  e.respondWith(
    fetch(e.request).then(res => {
      const copy = res.clone();
      caches.open(CACHE).then(c => c.put(e.request, copy));
      return res;
    }).catch(() => caches.match(e.request))
  );
});

self.addEventListener('message', e => { if (e.data && e.data.tip === 'SKIP_WAITING') self.skipWaiting(); });
