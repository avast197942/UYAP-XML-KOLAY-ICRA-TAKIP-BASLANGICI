const CACHE = 'uyap-xml-pwa-v43';
const ASSETS = ['./', './index.html', './uets.js?v=43', './donemsel_faiz.js?v=43', './manuel_faiz.js?v=43', './takip_talebi.js?v=43', './coklu_evrak.js?v=43', './app.js?v=43', './ilam.js?v=43', './ek_takipler.js?v=43', './rehin.js?v=43', './v122.js?v=43', './v125.js?v=43', './v130.js?v=43', './v129.js?v=43', './v135.js?v=43', './v136.js?v=43', './v138.js?v=43', './v139.js?v=43', './pdfjs/pdf.min.js?v=39', './pdfjs/pdf.worker.min.js?v=39', './v137.js?v=43', './v140.js?v=43', './manifest.json', './icon-192.png', './icon-512.png', './tcmb_guncel.json'];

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
