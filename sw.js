// Service Worker for Supermicro AS-1115CS-TNR 19" Rack & Proxmox VE 3D PWA (v1.2.0)
// Cache-first for app shell, ALL-UASTC KTX2+Meshopt GLB & WebP assets; passes through MP4 range requests cleanly

const CACHE_NAME = "sm3d-rack-v1.2.0";

const APP_SHELL = [
  "./",
  "./index.html",
  "./styles.css?v=3",
  "./app.js?v=3",
  "./hardware_data.js",
  "./src/i18n.js",
  "./src/scene.js",
  "./src/model.js",
  "./src/airflow.js",
  "./src/proxmox-sim.js",
  "./src/schematic.js",
  "./src/tour.js",
  "./src/quiz.js",
  "./src/power-ups.js",
  "./src/storage-engine.js",
  "./src/physics-engine.js",
  "./src/audio-fx.js",
  "./src/drive-inspector.js",
  "./src/os-cockpit.js",
  "./manifest.webmanifest",
  "./assets/app-icon.svg",
  "./assets/supermicro_rack_as1115cs.glb",
  "./assets/render_rack_overview.webp",
  "./assets/render_server_assembled.webp",
  "./assets/render_server_exploded.webp",
  "./assets/render_proxmox_vms.webp",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => cache.addAll(APP_SHELL))
      .catch((err) => {
        console.warn("SW precache partial:", err);
      })
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;

  // Never intercept byte-range requests (MP4 streaming/seeking)
  if (req.headers.has("range") || req.url.endsWith(".mp4")) return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  const isNav = req.mode === "navigate" || url.pathname.endsWith(".html");
  if (isNav) {
    event.respondWith(
      fetch(req)
        .then((res) => {
          if (res && res.status === 200) {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((c) => c.put(req, copy));
          }
          return res;
        })
        .catch(() => caches.match(req).then((r) => r || caches.match("./index.html")))
    );
    return;
  }

  event.respondWith(
    caches.match(req).then((cached) => {
      if (cached) return cached;
      return fetch(req).then((res) => {
        if (res && res.status === 200 && res.type === "basic") {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((c) => c.put(req, copy));
        }
        return res;
      });
    })
  );
});
