// MiParking: funciona sin conexión (por ejemplo, en un parking subterráneo).
// La página se pide siempre primero a internet, así las actualizaciones llegan al momento;
// si no hay red, se abre la última versión guardada.
const CACHE = 'miparking-v6';
const PROPIOS = ['./', './index.html', './manifest.webmanifest', './icon-192.png', './icon-512.png', './icon.svg', './apple-touch-icon.png', './portada.jpg'];
const EXTERNOS = [
  'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css',
  'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js'
];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then(async (c) => {
    await c.addAll(PROPIOS);
    await Promise.all(EXTERNOS.map((u) => c.add(u).catch(() => {})));
  }).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys()
    .then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);

  // La versión de prueba (/beta/) no se guarda ni sustituye a la app
  if (url.pathname.includes('/beta/')) return;

  // La app: primero internet, si no hay, la copia guardada
  if (req.mode === 'navigate') {
    e.respondWith(fetch(req).then((r) => {
      const copia = r.clone();
      caches.open(CACHE).then((c) => c.put('./index.html', copia));
      return r;
    }).catch(() => caches.match('./index.html')));
    return;
  }

  // Precios de gasolina: siempre los más nuevos; sin red, los últimos guardados
  if (url.origin === location.origin && url.pathname.endsWith('/precios.json')) {
    e.respondWith(fetch(req).then((r) => {
      if (r.ok) { const copia = r.clone(); caches.open(CACHE).then((c) => c.put(req, copia)); }
      return r;
    }).catch(() => caches.match(req)));
    return;
  }

  // Iconos, manifiesto y Leaflet: copia guardada y se refresca por detrás
  if (url.origin === location.origin || EXTERNOS.includes(req.url)) {
    e.respondWith(caches.match(req).then((guardada) => {
      const red = fetch(req).then((r) => {
        if (r.ok) { const copia = r.clone(); caches.open(CACHE).then((c) => c.put(req, copia)); }
        return r;
      }).catch(() => guardada);
      return guardada || red;
    }));
  }
  // El resto (mapas, calles, parkings, radio) va directo a internet
});
