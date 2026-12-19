// Funziona anche senza rete: l'app resta in memoria, i dati si prendono freschi quando c'è connessione.
const VERSIONE = "pit-v1";
const FILE = ["./", "index.html", "manifest.webmanifest", "icona-192.png", "icona-180.png"];
self.addEventListener("install", (e) => { e.waitUntil(caches.open(VERSIONE).then((c) => c.addAll(FILE))); self.skipWaiting(); });
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((k) => Promise.all(k.filter((n) => n !== VERSIONE).map((n) => caches.delete(n)))));
  self.clients.claim();
});
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  // prima la rete (dati e pagina sempre aggiornati), la copia salvata solo se manca la connessione
  e.respondWith(fetch(e.request).then((r) => {
    const copia = r.clone();
    caches.open(VERSIONE).then((c) => c.put(e.request.url.split("?")[0], copia));
    return r;
  }).catch(() => caches.match(e.request.url.split("?")[0]).then((r) => r || caches.match("index.html"))));
});
