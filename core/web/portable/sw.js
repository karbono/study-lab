"use strict";
// Only the executable shell is eligible. No private API response, token or progress.
const root = new URL(self.registration.scope);
const files = new Set(["index.html","app.js","places.js","takeaway.js","machines.js","report.js","backup.js","telegram.js","updates.js","ai.js","modules.js","icons.js","photos.js","academy.js","grade.js","coach.js","flow.js","living.js","session.js","survey.js","finder.js","guide.js","appearance.js","pwa.js","shell.css","style.css","living.css","session.css","icon.svg","favicon.ico"]);
self.addEventListener("install", event => event.waitUntil(self.skipWaiting()));
self.addEventListener("activate", event => event.waitUntil(self.clients.claim()));
self.addEventListener("fetch", event => {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== root.origin || !url.pathname.startsWith(root.pathname)) return;
  const file = url.pathname.slice(root.pathname.length);
  // Covers are private pictures of a course: they are only here when the learner saved it.
  const picture = /^(photos|fonts|covers\/[a-z0-9][a-z0-9_-]{0,62})\/[a-z0-9-]+\.(webp|jpg|png|woff2)$/.test(file);
  if (!files.has(file) && !picture) return;
  event.respondWith(fetch(request).catch(async error => {
    const find = name => caches.match(new URL(name,root).href,{cacheName:"study-shell-v1"});
    const cached = await find(file) || picture && await find(file.replace(/(?:-s)?\.webp$/,"-s.webp"));
    if (cached) return cached;
    throw error;
  }));
});
