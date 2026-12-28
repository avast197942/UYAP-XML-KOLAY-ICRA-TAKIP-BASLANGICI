const CACHE = 'uyap-xml-pwa-v25';
const ASSETS = ['./', './index.html', './uets.js?v=25', './donemsel_faiz.js?v=25', './manuel_faiz.js?v=25', './takip_talebi.js?v=25', './coklu_evrak.js?v=25', './app.js?v=25', './ilam.js?v=25', './ek_takipler.js?v=25', './rehin.js?v=25', './v122.js?v=25', './v125.js?v=25', './manifest.json', './icon-192.png', './icon-512.png', './tcmb_guncel.json'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => Promise.all(ASSETS.map(a => c.add(a).catch(() => {})))).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});

// HTML / JS / CSS / JSON: ÖNCE AĞ (tarayıcı HTTP önbelleği de atlanır), yalnızca çevrimdışıyken önbellek.
// Böylece yeni index.html ile eski app.js asla karışmaz.
function agOnce(req) {
  return fetch(req, { cache: 'no-store' }).then(res => {
    if (res && res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); }
    return res;
  }).catch(() => caches.match(req).then(hit => hit || caches.match(req, { ignoreSearch: true })).then(hit => hit || (req.mode === 'navigate' ? caches.match('./index.html') : undefined)));
}

self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  const url = new URL(e.request.url);
  if (url.origin !== location.origin) return;
  const p = url.pathname;
  const belge = e.request.mode === 'navigate' || /\.(html|js|css|json)$/.test(p) || p.endsWith('/');
  if (belge) { e.respondWith(agOnce(e.request)); return; }
  e.respondWith(
    fetch(e.request).then(res => {
      if (res && res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(e.request, copy)); }
      return res;
    }).catch(() => caches.match(e.request))
  );
});

self.addEventListener('message', e => { if (e.data && e.data.tip === 'SKIP_WAITING') self.skipWaiting(); });
