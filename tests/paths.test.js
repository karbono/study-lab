"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

function makeDom() {
  const byId = new Map();
  class Node {
    constructor(tag, cls = "", ...children) {
      this.tagName = tag.toUpperCase();
      this.className = cls;
      this.children = [];
      this.attrs = {};
      this.style = {};
      this.disabled = false;
      this.checked = false;
      this.open = false;
      this.value = "";
      this.textContent = "";
      this._id = "";
      this.parent = null;
      this.append(...children);
    }
    set id(v) {
      if (this._id) byId.delete(this._id);
      this._id = v;
      if (v) byId.set(v, this);
    }
    get id() { return this._id; }
    setAttribute(k, v) { this.attrs[k] = String(v); }
    getAttribute(k) { return this.attrs[k]; }
    append(...items) {
      for (const item of items.flat(Infinity)) {
        if (item == null || item === false) continue;
        if (typeof item === "string" || typeof item === "number") {
          this.textContent += String(item);
          this.children.push(String(item));
        } else {
          item.parent = this;
          this.children.push(item);
        }
      }
    }
    replaceChildren(...items) {
      for (const ch of this.children) {
        if (ch && typeof ch === "object" && ch.id) byId.delete(ch.id);
      }
      this.children = [];
      this.textContent = "";
      this.append(...items);
    }
    contains(target) {
      if (target === this) return true;
      return this.children.some(c => c && typeof c === "object" && c.contains(target));
    }
    focus() {}
    scrollIntoView() {}
    querySelectorAll(pred) {
      const out = [];
      const walk = n => {
        if (!n || typeof n !== "object") return;
        if (pred(n)) out.push(n);
        for (const c of n.children) walk(c);
      };
      walk(this);
      return out;
    }
  }
  const doc = {
    activeElement: null,
    getElementById: id => byId.get(id) || null,
  };
  const el = (tag, cls, ...children) => new Node(tag, cls, ...children);
  const btn = (label, fn, primary = false, attrs = {}) => {
    const b = el("button", primary ? "primary" : "", label);
    b.type = attrs.type || "button";
    if (attrs.id) b.id = attrs.id;
    if (attrs.disabled) b.disabled = true;
    if (fn) b.onclick = fn;
    return b;
  };
  const row = (...args) => el("div", "row", ...args);
  const info = text => el("small", "muted small", text);
  const input = (ph, value = "", multi = false, attrs = {}) => {
    const n = el(multi ? "textarea" : "input", "");
    n.value = value;
    n.placeholder = ph;
    if (attrs.id) n.id = attrs.id;
    if (attrs.type) n.type = attrs.type;
    return n;
  };
  return { doc, el, btn, row, info, input, byId };
}

function loadFinder(api) {
  const dom = makeDom();
  const sandbox = {
    document: dom.doc,
    setTimeout,
    globalThis: null,
  };
  sandbox.globalThis = sandbox;
  vm.createContext(sandbox);
  const code = fs.readFileSync(path.join(__dirname, "..", "core", "web", "finder.js"), "utf8");
  vm.runInContext(code, sandbox);
  const doneCalls = [];
  const finder = sandbox.StudyFinder({
    el: dom.el,
    btn: dom.btn,
    row: dom.row,
    info: dom.info,
    input: dom.input,
    t: (_en, es) => es,
    lang: () => "es",
    api,
    done: async folder => { doneCalls.push(folder); },
  });
  return { finder, dom, doneCalls };
}

test("StudyFinder.suggest auto-searches once, never auto-collects, and keeps flat/details modes", async () => {
  const calls = [];
  const api = async (action, body) => {
    calls.push({ action, body });
    if (action === "found") return { job: null };
    if (action === "find") {
      return {
        failed: [],
        results: [{
          site: "wikibooks",
          ref: "linux-1",
          title: "Guía libre de Linux",
          author: "Comunidad",
          where: "Wikibooks",
          kind: "book",
          lang: "es",
          year: "2024",
          licence: "CC BY-SA 4.0",
          terms: "https://creativecommons.org/licenses/by-sa/4.0/",
          url: "https://es.wikibooks.org/wiki/Linux",
          note: "Resumen de prueba.",
        }],
      };
    }
    if (action === "collect") {
      return { job: { key: "j1", state: "done", done: 1, total: 1, folder: "Libre - linux", brought: [{ title: "Guía libre de Linux" }], failed: [] } };
    }
    throw new Error("unexpected action " + action);
  };

  const { finder, dom } = loadFinder(api);

  // Default view stays a collapsible <details>
  const fold = finder.view("", false);
  assert.equal(fold.tagName, "DETAILS");
  assert.equal(fold.id, "finder");

  // Flat view for Route Studio uses <section id="finder">
  const flat = finder.view("linux terminal comandos", true, { flat: true });
  assert.equal(flat.tagName, "SECTION");
  assert.equal(flat.id, "finder");

  const queries = ["linux terminal comandos", "permisos archivos bash"];
  finder.suggest(queries, { auto: true, open: true });
  await new Promise(r => setImmediate(r));

  const findCalls = calls.filter(c => c.action === "find");
  const collectCalls = calls.filter(c => c.action === "collect");
  assert.equal(findCalls.length, 1);
  assert.equal(findCalls[0].body.text, "linux terminal comandos");
  assert.equal(collectCalls.length, 0);

  // Repeating suggest with the same list must not trigger a duplicate search.
  finder.suggest(queries, { auto: true, open: true });
  await new Promise(r => setImmediate(r));
  assert.equal(calls.filter(c => c.action === "find").length, 1);

  // Suggestion chips exist and clicking the second triggers find only.
  const chips = flat.querySelectorAll(n => n.className && n.className.includes("fchip"));
  assert.equal(chips.length, 2);
  chips[1].onclick();
  await new Promise(r => setImmediate(r));
  assert.equal(calls.filter(c => c.action === "find").length, 2);
  assert.equal(calls.filter(c => c.action === "find")[1].body.text, "permisos archivos bash");
  assert.equal(calls.filter(c => c.action === "collect").length, 0);

  // Only after explicit checkbox selection + button click does collect run.
  const chk = flat.querySelectorAll(n => n.tagName === "INPUT" && n.type === "checkbox")[0];
  assert.ok(chk, "Expected result checkbox");
  chk.checked = true;
  chk.onchange();
  const addBtn = dom.byId.get("find-add");
  assert.equal(addBtn.disabled, false);
  await addBtn.onclick();
  assert.equal(calls.filter(c => c.action === "collect").length, 1);
  assert.deepEqual(JSON.parse(JSON.stringify(calls.filter(c => c.action === "collect")[0].body.picks)), [{ site: "wikibooks", ref: "linux-1" }]);
});
