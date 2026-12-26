"use strict";
// Addresses of the course pages, and what the Back button should do.
window.StudyPlaces = (() => {
  const KEYS = ["course", "view", "item", "q"];
  const place = p => Object.fromEntries(KEYS.map(k => [k, String(p?.[k] || "")]));
  function address(p) {
    const x = place(p);
    const u = new URLSearchParams();
    if (x.course) u.set("course", x.course);
    if (x.view) u.set("view", x.view);
    if (x.item) u.set("item", x.item);
    if (x.q) u.set("q", x.q);
    const s = u.toString();
    return s ? "?" + s : "";
  }
  function parse(search) {
    const u = new URLSearchParams(String(search || "").replace(/^\?/, ""));
    return place({ course: u.get("course"), view: u.get("view"), item: u.get("item"), q: u.get("q") });
  }
  function same(a, b) {
    const x = place(a), y = place(b);
    return KEYS.every(k => x[k] === y[k]);
  }
  // A view or a chapter is a step. A tab, a filter or typing is not.
  function step(from, to, kind) {
    if (kind === "tab" || kind === "filter" || kind === "type") return null;
    const next = place(to);
    if (same(from, next)) return null;
    return { kind: "place", ...next, y: 0 };
  }
  function leave(entry, y) {
    if (!entry || entry.kind !== "place") return entry || null;
    const n = Number(y);
    return { ...entry, y: Number.isFinite(n) && n > 0 ? Math.round(n) : 0 };
  }
  // An open session or dialog closes first. The page and its scroll stay.
  function back(entry, open) {
    if (open) return { close: true, leave: false, entry: entry || null };
    if (!entry) return { close: false, leave: true, entry: null };
    return { close: false, leave: false, entry };
  }
  return { place, address, parse, same, step, leave, back };
})();
