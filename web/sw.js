// Offline support. The app shell is precached; dictionary shards are cached
// the first time they are read (or all at once from Saved → "Use offline").
// Data URLs carry ?v=<build> so a new dataset never mixes with an old one.
// Audio and Wiktionary are left to the network.
const BUILD = "__BUILD__";              // stamped with the commit by the deploy workflow
const SHELL = `hz-shell-${BUILD}`;
const DATA = "hz-data";
const FONTS = "hz-fonts";
const SHELL_FILES = [
  "./", "index.html", "manifest.webmanifest", "css/app.css", "css/nom.css",
  "js/app.js", "js/data.js", "js/audio.js", "js/wikt.js", "js/tree.js", "js/refs.js", "js/phono.js", "js/compare.js", "js/notation.js", "js/numbers.js", "js/dict.js", "js/ja.js", "js/ja-alone.js", "js/ja-parts.js", "js/mixed.js", "js/translate.js", "js/taigi.js",
  "icons/icon-192.png", "icons/icon-512.png", "icons/apple-touch-icon.png",
];

self.addEventListener("install", (ev) => {
  // cache: "reload" skips the browser's HTTP cache, and ?v=<build> skips
  // GitHub Pages' CDN, which keeps serving the previous build's files for up to
  // 10 minutes after a deploy (max-age=600): without it a new build could
  // precache the old app.js and run old code until the next deploy
  ev.waitUntil(caches.open(SHELL)
    .then((c) => Promise.all(SHELL_FILES.map(async (u) => {
      const res = await fetch(new Request(`${u}${u.includes("?") ? "&" : "?"}v=${BUILD}`, { cache: "reload" }));
      if (!res.ok) throw new Error(`${u}: ${res.status}`);
      await c.put(new Request(u), res);
    })))
    .then(() => self.skipWaiting()));
});

self.addEventListener("activate", (ev) => {
  ev.waitUntil((async () => {
    for (const k of await caches.keys()) {
      if (k.startsWith("hz-shell-") && k !== SHELL) await caches.delete(k);
    }
    await self.clients.claim();
  })());
});

// The dictionary (data/d, x, x1, dict*.json) is versioned apart from the
// readings, so a new build of one never throws away the other's download.
const isDict = (rel) => /^data\/(d|x|x1)\/|^data\/dict/.test(rel);
const relOf = (url) => new URL(url).pathname.slice(new URL(self.registration.scope).pathname.length);
const dataVersion = {};
async function purgeOldData(v, dict) {
  const fam = dict ? "dict" : "main";
  if (v === dataVersion[fam]) return;
  dataVersion[fam] = v;
  const c = await caches.open(DATA);
  for (const req of await c.keys()) {
    if (isDict(relOf(req.url)) === dict && new URL(req.url).searchParams.get("v") !== v) await c.delete(req);
  }
}

async function cacheFirst(cacheName, req, ev) {
  const c = await caches.open(cacheName);
  // cache: "reload" (dict.js, for a file from another build): past the cache
  const hit = req.cache === "reload" ? null : await c.match(req);
  if (hit) return hit;
  const res = await fetch(req);
  if (res.ok || res.type === "opaque") {
    const put = c.put(req, res.clone());
    ev?.waitUntil(put.catch(() => {}));       // finish the write even if the page moves on
  }
  return res;
}

async function networkFirst(cacheName, req) {
  const c = await caches.open(cacheName);
  try {
    const res = await fetch(req, { cache: "no-cache" });
    if (res.ok) c.put(req, res.clone());
    return res;
  } catch (e) {
    const hit = await c.match(req);
    if (hit) return hit;
    throw e;
  }
}

async function staleWhileRevalidate(cacheName, req) {
  const c = await caches.open(cacheName);
  const hit = await c.match(req, { ignoreSearch: true });
  // refresh from this build's own URL (?v=<build>), so the CDN's copy of the
  // previous build never overwrites the files this build precached
  const u = new URL(req.url);
  u.searchParams.set("v", BUILD);
  const fresh = fetch(u, { cache: "no-cache" }).then((res) => { if (res.ok) c.put(req, res.clone()); return res; });
  if (hit) { fresh.catch(() => {}); return hit; }
  return fresh;
}

self.addEventListener("fetch", (ev) => {
  const req = ev.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);

  if (url.origin === location.origin) {
    const rel = url.pathname.slice(new URL(self.registration.scope).pathname.length);
    if (rel === "data/meta.json") { ev.respondWith(networkFirst(DATA, req)); return; }
    if (rel.startsWith("data/")) {
      const v = url.searchParams.get("v");
      if (v) ev.waitUntil(purgeOldData(v, isDict(rel)));
      ev.respondWith(cacheFirst(DATA, req, ev));
      return;
    }
    // named after their contents, so a kept copy is never out of date
    if (rel.startsWith("fonts/")) { ev.respondWith(cacheFirst(FONTS, req, ev)); return; }
    if (req.mode === "navigate") {
      ev.respondWith(staleWhileRevalidate(SHELL, new Request("index.html")).catch(() => caches.match("./")));
      return;
    }
    ev.respondWith(staleWhileRevalidate(SHELL, req));
    return;
  }
  if (url.hostname === "fonts.googleapis.com" || url.hostname === "fonts.gstatic.com") {
    ev.respondWith(cacheFirst(FONTS, req));
  }
});

// "Use offline": the page posts the list of data files; cache what's missing.
self.addEventListener("message", (ev) => {
  const msg = ev.data || {};
  if (msg.type === "clear-offline") {
    // prefixes: only those files (one dictionary language); otherwise the
    // readings download, leaving downloaded dictionaries alone
    ev.waitUntil((async () => {
      const c = await caches.open(DATA);
      for (const req of await c.keys()) {
        const rel = relOf(req.url);
        if (msg.prefixes ? msg.prefixes.some((p) => rel.startsWith(p)) : !isDict(rel)) await c.delete(req);
      }
    })());
    return;
  }
  if (msg.type !== "prefetch") return;
  ev.waitUntil((async () => {
    const c = await caches.open(DATA);
    let done = 0, failed = 0;
    const urls = msg.urls.slice();
    const report = () => ev.source?.postMessage({ type: "prefetch-progress", id: msg.id, done, failed, total: msg.urls.length });
    const worker = async () => {
      while (urls.length) {
        const u = urls.shift();
        try {
          if (!(await c.match(u))) {
            const res = await fetch(u);
            if (res.ok) await c.put(u, res);
            else failed++;
          }
        } catch { failed++; /* keep going; a retry fills the gaps */ }
        if (++done % 10 === 0 || done === msg.urls.length) report();
      }
    };
    await Promise.all(Array.from({ length: 6 }, worker));
  })());
});
