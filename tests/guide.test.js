"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

function makeNode(tag, cls = "") {
  const attrs = new Map();
  const listeners = new Map();
  const children = [];
  const node = {
    tagName: String(tag).toUpperCase(),
    className: cls,
    children,
    parentNode: null,
    open: false,
    hidden: false,
    value: "",
    type: "",
    href: "",
    placeholder: "",
    id: "",
    setAttribute(k, v) { attrs.set(k, String(v)); },
    getAttribute(k) { return attrs.get(k) ?? null; },
    addEventListener(ev, fn) {
      if (!listeners.has(ev)) listeners.set(ev, []);
      listeners.get(ev).push(fn);
    },
    dispatch(ev, extra = {}) {
      for (const fn of listeners.get(ev) || []) fn({ target: node, preventDefault() {}, ...extra });
    },
    append(...items) {
      for (const it of items) {
        if (it == null || it === false) continue;
        if (typeof it === "object") it.parentNode = node;
        children.push(it);
      }
    },
    replaceChildren(...items) {
      children.length = 0;
      node.append(...items);
    },
    showModal() { node.open = true; },
    close() { node.open = false; },
    remove() {
      if (node.parentNode) {
        const i = node.parentNode.children.indexOf(node);
        if (i >= 0) node.parentNode.children.splice(i, 1);
        node.parentNode = null;
      }
    },
    get textContent() {
      return children.map(c => (typeof c === "string" ? c : c.textContent ?? "")).join("");
    },
    set textContent(v) {
      children.length = 0;
      if (v !== "") children.push(String(v));
    },
    click() { node.dispatch("click"); },
  };
  return node;
}

function findAll(root, pred, out = []) {
  if (!root || typeof root === "string") return out;
  if (pred(root)) out.push(root);
  for (const c of root.children || []) findAll(c, pred, out);
  return out;
}

function loadGuide(search = "") {
  const storage = new Map();
  const body = makeNode("body");
  const document = {
    body,
    createElement(tag) {
      const node = makeNode(tag);
      node.focus = () => { document.activeElement = node; };
      return node;
    },
    createElementNS: (_ns, tag) => makeNode(tag),
    createTextNode: txt => String(txt),
    querySelector: sel => {
      if (sel === "dialog.guide-modal") {
        return findAll(body, n => n.tagName === "DIALOG" && n.className.includes("guide-modal"))[0] || null;
      }
      return null;
    },
  };
  const ctx = {
    window: null,
    document,
    navigator: { clipboard: { writeText: async () => {} } },
    location: { search, hash: "", assign() {} },
    URLSearchParams,
    localStorage: {
      getItem: k => (storage.has(k) ? storage.get(k) : null),
      setItem: (k, v) => storage.set(k, String(v)),
      removeItem: k => storage.delete(k),
    },
    setTimeout: () => 0,
    StudyIcons: { academy: "M0 0", spark: "M0 0", folder: "M0 0", practice: "M0 0", chapters: "M0 0", check: "M0 0" },
  };
  ctx.window = ctx;
  const code = fs.readFileSync(path.join(__dirname, "../core/web/portable/guide.js"), "utf8");
  vm.runInNewContext(code, ctx, { filename: "guide.js" });
  return { StudyGuide: ctx.window.StudyGuide, body, storage, document };
}

test("Welcome guide auto-opens once, navigates steps, and persists completion", () => {
  const { StudyGuide, body, storage } = loadGuide();
  const catalog = { ai: "off", downloaders: ["udemy", "oreilly"], downloaderStatus: { udemy: false, oreilly: true } };

  assert.equal(StudyGuide.maybeAuto({ lang: () => "es", catalog }), true);
  assert.equal(StudyGuide.maybeAuto({ lang: () => "es", catalog }), false); // already open

  const dlg = findAll(body, n => n.tagName === "DIALOG")[0];
  assert.ok(dlg && dlg.open);
  assert.match(dlg.textContent, /Te damos la bienvenida a Study Lab/);

  // Advance through all 6 steps to verify AI, folders/downloaders, machines, quick tour, ready
  const nextText = () => findAll(dlg, n => n.tagName === "BUTTON" && /Siguiente|Empezar/.test(n.textContent))[0];
  nextText().click();
  assert.match(dlg.textContent, /Prepara tu IA/);
  nextText().click();
  assert.match(dlg.textContent, /Prepara tus carpetas y material/);
  assert.match(dlg.textContent, /Udemy/);
  assert.match(dlg.textContent, /Sin conector/);
  assert.match(dlg.textContent, /Preparado/);
  nextText().click();
  assert.match(dlg.textContent, /Máquinas, SSH y Proxmox/);
  nextText().click();
  assert.match(dlg.textContent, /Dónde está cada cosa/);
  nextText().click();
  assert.match(dlg.textContent, /Ya está todo listo para empezar/);
  nextText().click();

  assert.equal(dlg.open, false);
  assert.equal(storage.get("study-onboarding-v1"), "1");
  assert.equal(StudyGuide.maybeAuto({ lang: () => "es", catalog }), false);
});

test("Welcome guide respects ?noGuide=1", () => {
  const { StudyGuide, body } = loadGuide("?noGuide=1");
  assert.equal(StudyGuide.maybeAuto({ lang: () => "es", catalog: {} }), false);
  assert.equal(findAll(body, n => n.tagName === "DIALOG").length, 0);
});

test("FAQ covers all requested topics and filters by search and category", () => {
  const { StudyGuide } = loadGuide();
  const root = StudyGuide.faq({ lang: () => "es", catalog: { downloaders: ["udemy"], downloaderStatus: { udemy: false } } });
  const text = root.textContent;
  for (const term of ["Udemy", "STUDY_DOWNLOADERS_DIR", "Ollama", "Proxmox", "SSH", ".access-key", "@studylabnewsbot", "Copia privada", "Telegram"]) {
    assert.match(text, new RegExp(term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "i"));
  }

  const search = findAll(root, n => n.id === "faq-search")[0];
  search.value = "studylabnewsbot";
  search.dispatch("input");
  const visibleAfterSearch = findAll(root, n => n.tagName === "DETAILS");
  assert.equal(visibleAfterSearch.length, 1);
  assert.match(visibleAfterSearch[0].textContent, /Telegram/);

  search.value = "";
  search.dispatch("input");
  const secBtn = findAll(root, n => n.tagName === "BUTTON" && n.textContent.includes("Claves y seguridad"))[0];
  assert.ok(secBtn);
  secBtn.click();
  const secItems = findAll(root, n => n.tagName === "DETAILS");
  const security = secItems.map(item => item.textContent).join(" ");
  assert.match(security, /\.access-key/);
  assert.doesNotMatch(security, /@studylabnewsbot/);
});

test("connectorHelp renders separate video/doc upload, folder and sidecar options", () => {
  let videos = false, docs = false, picked = false;
  const { StudyGuide, body } = loadGuide();
  StudyGuide.connectorHelp("udemy", {
    lang: () => "es",
    onUploadVideos: () => { videos = true; },
    onUploadDocs: () => { docs = true; },
    onFolder: () => { picked = true; },
  });
  const dlg = findAll(body, n => n.tagName === "DIALOG")[0];
  assert.ok(dlg && dlg.open);
  assert.match(dlg.textContent, /No hay conector instalado para Udemy/);
  assert.match(dlg.textContent, /compose\.downloaders\.yml/);
  findAll(dlg, n => n.tagName === "BUTTON" && n.textContent === "Subir vídeos")[0].click();
  assert.equal(videos, true);
  assert.equal(dlg.open, false);

  StudyGuide.connectorHelp("udemy", { lang: () => "es", onUploadDocs: () => { docs = true; }, onFolder: () => { picked = true; } });
  const dlg2 = findAll(body, n => n.tagName === "DIALOG")[0];
  findAll(dlg2, n => n.tagName === "BUTTON" && n.textContent === "Subir documentos")[0].click();
  assert.equal(docs, true);

  StudyGuide.connectorHelp("udemy", { lang: () => "en", onFolder: () => { picked = true; } });
  const dlg3 = findAll(body, n => n.tagName === "DIALOG")[0];
  assert.match(dlg3.textContent, /No connector installed for Udemy/);
  findAll(dlg3, n => n.tagName === "BUTTON" && n.textContent === "Choose server folder")[0].click();
  assert.equal(picked, true);
});

test("Welcome guide works in English and restores focus on step change", () => {
  const { StudyGuide, body, document } = loadGuide();
  assert.equal(StudyGuide.open({ lang: () => "en", catalog: { ai: "off" } }), true);
  const dlg = findAll(body, n => n.tagName === "DIALOG")[0];
  assert.match(dlg.textContent, /Welcome to Study Lab/);
  findAll(dlg, n => n.tagName === "BUTTON" && n.textContent === "Next")[0].click();
  const h2 = findAll(dlg, n => n.tagName === "H2")[0];
  assert.equal(document.activeElement, h2);
  assert.equal(h2.tabIndex, -1);
  assert.match(h2.textContent, /Set up your AI/);
  const btnNext = findAll(dlg, n => n.tagName === "BUTTON" && n.textContent === "Next")[0];
  assert.ok(btnNext);
  btnNext.click();
  const h2b = findAll(dlg, n => n.tagName === "H2")[0];
  assert.equal(h2b.tabIndex, -1);
  assert.match(h2b.textContent, /Prepare your folders/);
  assert.equal(document.activeElement, h2b);
});

test("The mounted queue replaces local connector instructions", () => {
  const { StudyGuide, body } = loadGuide();
  StudyGuide.open({lang:"es", catalog:{downloaders:["oreilly","udemy"], downloaderStatus:{oreilly:true,udemy:true}, queuedProviders:["oreilly","udemy"]}});
  const next = () => findAll(body, n => n.tagName === "BUTTON" && n.textContent === "Siguiente")[0].click();
  next(); next();
  assert.equal(body.textContent.match(/Cola activa/g)?.length, 2);
  assert.doesNotMatch(body.textContent, /Sin conector|sidecar/);
});
