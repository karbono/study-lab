"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const root = path.join(__dirname, "..");
const web = path.join(root, "core/web");

function makeMockElement(tag) {
  const attrs = new Map();
  const listeners = new Map();
  const classes = new Set();
  const styles = new Map();
  const el = {
    tagName: String(tag).toUpperCase(),
    dataset: {},
    children: [],
    parentNode: null,
    style: {
      setProperty(k, v) { styles.set(k, String(v)); },
      getPropertyValue(k) { return styles.get(k) || ""; },
      set clipPath(v) { styles.set("clip-path", v); },
      get clipPath() { return styles.get("clip-path") || ""; },
      set objectPosition(v) { styles.set("object-position", v); },
      get objectPosition() { return styles.get("object-position") || ""; },
      set left(v) { styles.set("left", v); },
      get left() { return styles.get("left") || ""; },
      set width(v) { styles.set("width", v); },
      get width() { return styles.get("width") || ""; },
    },
    classList: {
      add(...xs) { xs.forEach(x => x && classes.add(x)); },
      remove(...xs) { xs.forEach(x => classes.delete(x)); },
      toggle(x, force) {
        const next = force === undefined ? !classes.has(x) : !!force;
        if (next) classes.add(x); else classes.delete(x);
        return next;
      },
      contains(x) { return classes.has(x); },
    },
    set className(v) {
      classes.clear();
      String(v || "").split(/\s+/).filter(Boolean).forEach(x => classes.add(x));
    },
    get className() { return [...classes].join(" "); },
    setAttribute(k, v) { attrs.set(k, String(v)); },
    getAttribute(k) { return attrs.has(k) ? attrs.get(k) : null; },
    addEventListener(type, fn) {
      if (!listeners.has(type)) listeners.set(type, []);
      listeners.get(type).push(fn);
    },
    dispatch(type, event = {}) {
      for (const fn of listeners.get(type) || []) fn({ preventDefault() {}, stopPropagation() {}, ...event });
    },
    append(...nodes) {
      for (const n of nodes) {
        if (n == null) continue;
        const node = typeof n === "string" ? { tagName: "#text", textContent: n } : n;
        node.parentNode = el;
        el.children.push(node);
      }
    },
    replaceChildren(...nodes) {
      el.children = [];
      el.append(...nodes);
    },
    remove() {
      if (!el.parentNode) return;
      el.parentNode.children = el.parentNode.children.filter(c => c !== el);
      el.parentNode = null;
    },
    focus() {},
    querySelectorAll(cls) {
      const target = cls.replace(/^\./, "");
      const out = [];
      const walk = node => {
        if (!node || !node.children) return;
        for (const c of node.children) {
          if (c.classList && c.classList.contains(target)) out.push(c);
          walk(c);
        }
      };
      walk(el);
      return out;
    },
  };
  return el;
}

function loadLiving(reduced = false) {
  const rafQueue = [];
  const doc = {
    createElement: makeMockElement,
    createElementNS: (_ns, tag) => makeMockElement(tag),
  };
  const win = {
    matchMedia: () => ({ matches: reduced }),
    requestAnimationFrame: cb => { rafQueue.push(cb); return rafQueue.length; },
  };
  const box = {
    window: win,
    document: doc,
    console,
    setTimeout,
    clearTimeout,
  };
  vm.createContext(box);
  vm.runInContext(fs.readFileSync(path.join(web, "living.js"), "utf8"), box);
  return { living: box.window.living, rafQueue };
}

test("living.js exposes standalone API without app.js or StudyAcademy", () => {
  const { living } = loadLiving();
  assert.equal(typeof living, "function");
  assert.equal(typeof living.group, "function");
  assert.equal(typeof living.layout, "function");
  assert.equal(typeof living.visual, "function");
  assert.equal(typeof living.transition, "function");
});

test("layout proportions match minutes, enforce floor, and always sum to 100%", () => {
  const { living } = loadLiving();
  for (const counts of [[10], [10, 20, 30, 40], [1, 1, 200, 1, 1, 1]]) {
    const boxes = living.layout(counts.map(minutes => ({ minutes })));
    assert.equal(boxes.length, counts.length);
    const sum = boxes.reduce((n, b) => n + b.width, 0);
    assert.ok(Math.abs(sum - 100) < 1e-6, `sum was ${sum}`);
    assert.ok(Math.abs(boxes.at(-1).right - 100) < 1e-6);
    if (counts.length > 1) {
      assert.ok(boxes.every(b => b.width >= 3.19), "each slice stays clickable");
    }
  }
});

test("grouping keeps 5 chapters intact and compresses 60 chapters cleanly", () => {
  const { living } = loadLiving();
  const five = Array.from({ length: 5 }, (_, i) => ({ id: "u" + i, title: "Cap " + i, minutes: 10, done: i < 2 ? 1 : 0 }));
  assert.equal(living.group(five, 16, "es").length, 5);

  const sixty = Array.from({ length: 60 }, (_, i) => ({
    id: "u" + i,
    title: "Chapter " + (i + 1),
    minutes: 10 + (i % 3) * 5,
    done: i < 20 ? 1 : i === 20 ? 0.5 : 0,
    fading: i === 5 ? 0.8 : 0,
    topic: i < 12 ? "" : "",
  }));
  const grouped = JSON.parse(JSON.stringify(living.group(sixty, 16, "es")));
  assert.ok(grouped.length <= 16);
  const members = grouped.flatMap(g => g.memberIds);
  assert.equal(members.length, 60);
  assert.equal(new Set(members).size, 60);
  assert.ok(grouped[1].fading >= 0.79, "fading chapter surfaces on its group");
  assert.equal(grouped[0].done, 1);
  assert.equal(grouped.at(-1).done, 0);
});

test("visual states keep completed chapters radiant (>=65%) and pending slices readable", () => {
  const { living } = loadLiving();
  const todo = living.visual({ done: 0, fading: 0 }, false, false, false);
  const partial = living.visual({ done: 0.45, fading: 0 }, false, false, false);
  const done = living.visual({ done: 1, fading: 0 }, false, false, false);
  const fading = living.visual({ done: 1, fading: 1 }, false, false, false);
  const invite = living.visual({ done: 0, fading: 0 }, false, true, true);

  assert.equal(todo.kind, "todo");
  assert.ok(todo.brightness >= 0.65, "pending slices stay bright enough to enjoy the photo");
  assert.ok(todo.saturate < done.saturate);

  assert.equal(partial.kind, "partial");
  assert.equal(done.kind, "done");
  assert.ok(done.saturate >= 1.1);
  assert.equal(done.veil, 0);

  assert.equal(fading.kind, "fading");
  assert.ok(fading.saturate >= 0.65, "done+fading never drops below ~65% color");
  assert.ok(fading.brightness >= 0.82, "done+fading stays bright and encouraging");
  assert.ok(fading.saturate < done.saturate, "still distinguishable from freshly done");

  assert.equal(invite.invite, true);
  assert.ok(invite.brightness > todo.brightness);
});

test("sweepTo switches slices and caption:false hides bottom caption", () => {
  const { living } = loadLiving(false);
  const host = makeMockElement("div");
  const handle = living(host, {
    photo: "/portable/photos/containers.webp",
    color: "#1f9d6c",
    title: "DevOps",
    caption: false,
    pieces: [
      { id: "a", title: "Uno", minutes: 15, done: 1 },
      { id: "b", title: "Dos", minutes: 15, done: 0 },
    ],
  });
  assert.equal(handle.el.querySelectorAll(".living-caption").length, 0);
  assert.equal(handle.el.querySelectorAll(".living-slice").length, 2);

  handle.sweepTo({
    photo: "/portable/photos/network.webp",
    color: "#b04cc0",
    title: "Redes",
    pieces: [
      { id: "x", title: "OSPF", minutes: 20, done: 1 },
      { id: "y", title: "BGP", minutes: 20, done: 0.5 },
      { id: "z", title: "VLAN", minutes: 20, done: 0 },
    ],
  });
  assert.equal(handle.el.querySelectorAll(".living-incoming").length, 1);
  assert.equal(handle.el.querySelectorAll(".living-outgoing").length, 1);
  assert.equal(handle.el.querySelectorAll(".living-hit").length, 3);
  handle.destroy();
});

test("studyPaint guarantees WCAG AA (>=4.5:1) button contrast for all course colors", () => {
  const vars = new Map();
  const docEl = { style: { setProperty(k, v) { vars.set(k, v); } } };
  const box = { window: {}, document: { documentElement: docEl } };
  vm.createContext(box);
  vm.runInContext(fs.readFileSync(path.join(web, "portable/appearance.js"), "utf8"), box);

  const parseRgb = c => {
    if (c.startsWith("#")) {
      const h = c.length === 4 ? c.slice(1).split("").map(x => x + x).join("") : c.slice(1);
      return [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16));
    }
    return c.match(/\d+/g).slice(0, 3).map(Number);
  };
  const lum = rgb => rgb.map(v => {
    const s = v / 255;
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  }).reduce((n, v, i) => n + v * [0.2126, 0.7152, 0.0722][i], 0);
  const contrast = (a, b) => {
    const [x, y] = [lum(parseRgb(a)), lum(parseRgb(b))].sort((m, n) => n - m);
    return (x + 0.05) / (y + 0.05);
  };

  for (const hex of ["#3b6fe0", "#b04cc0", "#e8b33c", "#1b9ab5", "#1f9d6c", "#e3262b", "#e05a2b", "#c96b2c", "#2d8f8b"]) {
    vars.clear();
    box.window.studyPaint(hex, docEl);
    const fill = vars.get("--course");
    const fg = vars.get("--on-course");
    const ratio = contrast(fill, fg);
    assert.ok(ratio >= 4.5, `${hex} -> fill=${fill} fg=${fg} contrast=${ratio.toFixed(2)}`);
  }
});

test("DOM smoke test renders continuous slices, full aria-label, reveal and empty state", () => {
  const { living, rafQueue } = loadLiving(false);
  const host = makeMockElement("div");
  const fullTitle = "Diagnóstico completo de enrutamiento OSPF y redistribución";
  const handle = living(host, {
    photo: "/portable/photos/network.webp",
    color: "#b04cc0",
    title: "Redes",
    current: "u2",
    lang: "es",
    pieces: [
      { id: "u1", title: "VLANs", minutes: 20, done: 1, fading: 0.6, due: 2 },
      { id: "u2", title: fullTitle, minutes: 35, done: 0.4, fading: 0 },
      { id: "u3", title: "BGP", minutes: 25, done: 0, fading: 0 },
    ],
  });

  assert.equal(handle.el.querySelectorAll(".living-slice").length, 3);
  const hits = handle.el.querySelectorAll(".living-hit");
  assert.equal(hits.length, 3);
  assert.ok(hits[1].getAttribute("aria-label").includes(fullTitle), "full untruncated title in aria-label");
  assert.equal(hits[1].getAttribute("aria-current"), "step");
  assert.equal(handle.el.querySelectorAll(".living-fill").length, 1);

  handle.reveal(["u1"]);
  assert.ok(handle.el.querySelectorAll(".living-slice")[0].classList.contains("is-reveal-from"));
  while (rafQueue.length) rafQueue.shift()();
  assert.ok(handle.el.querySelectorAll(".living-slice")[0].classList.contains("is-reveal-to"));

  handle.update({ pieces: [] });
  assert.equal(handle.el.querySelectorAll(".living-slice").length, 0);
  handle.destroy();
  assert.equal(host.children.length, 0);
});

test("DOM smoke test renders spotlight class and sequential revealStep", () => {
  const { living } = loadLiving(false);
  const host = makeMockElement("div");
  const handle = living(host, {
    photo: "/portable/photos/network.webp",
    color: "#b04cc0",
    title: "Redes",
    spotlight: true,
    caption: false,
    reveal: ["u1", "u2"],
    revealStep: 120,
    pieces: [
      { id: "u1", title: "OSPF", minutes: 20, done: 1 },
      { id: "u2", title: "BGP", minutes: 20, done: 1 },
      { id: "u3", title: "VLAN", minutes: 20, done: 0 },
    ],
  });
  assert.ok(handle.el.classList.contains("is-spotlight"));
  const slices = handle.el.querySelectorAll(".living-slice");
  assert.ok(slices[0].classList.contains("is-reveal-from"));
  assert.ok(slices[1].classList.contains("is-reveal-from"));
  handle.destroy();
});

test("living.js and living.css are registered for server, SW, PWA and HTML", () => {
  const server = fs.readFileSync(path.join(root, "core/server.py"), "utf8");
  const sw = fs.readFileSync(path.join(web, "portable/sw.js"), "utf8");
  const pwa = fs.readFileSync(path.join(web, "portable/pwa.js"), "utf8");
  const html = fs.readFileSync(path.join(web, "portable/index.html"), "utf8");

  assert.match(server, /"\/portable\/living\.js":\["living\.js"\]/);
  assert.match(server, /"\/portable\/living\.css":\["living\.css"\]/);
  assert.match(sw, /"living\.js"/);
  assert.match(sw, /"living\.css"/);
  assert.match(pwa, /"living\.js"/);
  assert.match(pwa, /"living\.css"/);
  assert.match(html, /href="living\.css"/);
  assert.ok(html.indexOf('src="living.js"') > 0 && html.indexOf('src="living.js"') < html.indexOf('src="academy.js"'));
});
