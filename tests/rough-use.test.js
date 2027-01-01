"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const ROOT = path.resolve(__dirname, "..");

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
    remove() {
      if (this.parent) this.parent.children = this.parent.children.filter(c => c !== this);
      if (this._id) byId.delete(this._id);
    }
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
  const doc = { activeElement: null, getElementById: id => byId.get(id) || null };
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

test("StudyFinder hides raw Failed to fetch errors in Spanish", async () => {
  const dom = makeDom();
  const sandbox = { document: dom.doc, setTimeout, globalThis: null, TypeError };
  sandbox.globalThis = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(fs.readFileSync(path.join(ROOT, "core/web/finder.js"), "utf8"), sandbox);
  const finder = sandbox.StudyFinder({
    el: dom.el,
    btn: dom.btn,
    row: dom.row,
    info: dom.info,
    input: dom.input,
    t: (_en, es) => es,
    lang: () => "es",
    api: async action => {
      if (action === "found") return { job: null };
      throw new TypeError("Failed to fetch");
    },
    done: async () => {},
  });
  const flat = finder.view("docker", true, { flat: true });
  const inputEl = dom.byId.get("find-text");
  inputEl.value = "docker";
  inputEl.oninput();
  const form = flat.querySelectorAll(n => n.tagName === "FORM")[0];
  form.onsubmit({ preventDefault() {} });
  const errEl = await new Promise(resolve => setTimeout(() => resolve(dom.byId.get("find-error")), 20));
  assert.ok(errEl, "expected #find-error element");
  assert.equal(errEl.textContent, "Sin conexión con el servidor.");
  assert.doesNotMatch(errEl.textContent, /Failed to fetch/i);
});

test("topicCard submits on Enter and disables seek checkboxes while busy", () => {
  const app = fs.readFileSync(path.join(ROOT, "core/web/portable/app.js"), "utf8");
  assert.match(app, /field\.onkeydown\s*=\s*e\s*=>\s*\{\s*if\s*\(e\.key\s*===\s*"Enter"\s*&&\s*!createState\.busy\s*&&\s*!chosen\.has\("none"\)\)/);
  assert.match(app, /c\.disabled\s*=\s*createState\.busy;/);
  assert.match(app, /querySelectorAll\?\.\("#seek-question input"\)/);
});

test("submitStep1 does not block a selected learning path on topicCard seek options", () => {
  const app = fs.readFileSync(path.join(ROOT, "core/web/portable/app.js"), "utf8");
  assert.match(app, /if \(!adding && !createState\.selectedPath && !\(createState\.seek \|\| \[\]\)\.length\)/);
});

test("mock cleans template questions and auto-grades answers with optional AI check", () => {
  const app = fs.readFileSync(path.join(ROOT, "core/web/portable/app.js"), "utf8");
  assert.match(app, /const mockQuestion = c =>/);
  assert.match(app, /StudyAcademy.assess/);
  assert.match(app, /Copiar para una IA gratuita/);
  assert.match(app, /StudyAcademy.askGrade/);
});

test("file inputs reset after import and AI proposal hides raw SyntaxError", () => {
  const app = fs.readFileSync(path.join(ROOT, "core/web/portable/app.js"), "utf8");
  const mod = fs.readFileSync(path.join(ROOT, "core/web/portable/modules.js"), "utf8");
  assert.match(app, /Archivo de copia no válido\."?\);\s*\}\s*finally\s*\{\s*file\.value\s*=\s*"";\s*\}/);
  assert.match(mod, /e instanceof SyntaxError \? Error\(t\("Invalid file\.", "Archivo no válido\."\)\) : e/);
  assert.match(mod, /finally\s*\{\s*file\.value\s*=\s*"";\s*\}/);
});

test("backup offers retry on network failure and ai wraps retry button in stack", () => {
  const backup = fs.readFileSync(path.join(ROOT, "core/web/portable/backup.js"), "utf8");
  const ai = fs.readFileSync(path.join(ROOT, "core/web/portable/ai.js"), "utf8");
  assert.match(backup, /id:\s*"backup-retry"/);
  assert.match(backup, /Login required/);
  assert.match(ai, /node\("div", "stack", warning\(/);
});

test("Spanish time agreement and chapter pluralization are correct", () => {
  const survey = fs.readFileSync(path.join(ROOT, "core/web/survey.js"), "utf8");
  const academy = fs.readFileSync(path.join(ROOT, "core/web/academy.js"), "utf8");
  const mod = fs.readFileSync(path.join(ROOT, "core/web/portable/modules.js"), "utf8");
  assert.match(survey, /const approx = \(min, cap = false\) =>/);
  assert.doesNotMatch(survey, /Unas " \+ time\(total\)/);
  assert.match(academy, /c\.total === 1 \? t\("chapter lit", "capítulo encendido"\)/);
  assert.match(mod, /all\.length === 1 \? t\("chapter lit", "capítulo encendido"\)/);
});

test("details.card summary rule applies outside main to keep chevron aligned", () => {
  const css = fs.readFileSync(path.join(ROOT, "core/web/portable/style.css"), "utf8");
  assert.match(css, /^details\.card>summary,details\.panel>summary\{display:flex;align-items:center;/m);
  assert.doesNotMatch(css, /^main details\.card>summary\{/m);
});

test("manual lab grading validates empty output before sending request", () => {
  const mod = fs.readFileSync(path.join(ROOT, "core/web/portable/modules.js"), "utf8");
  const matches = mod.match(/Paste the output of the checker first\./g) || [];
  assert.equal(matches.length, 2);
});

const readFile = rel => fs.readFileSync(path.join(ROOT, rel), "utf8");

test("checkCommand handles OpenShift and EX280 aliases, quoted values and negative cases", () => {
  const check=(input,answer)=>require("../core/web/grade").grade(input,{answer,kind:"cmd"}).verdict==="right";

  // Positive cases
  assert.equal(check("oc get deployments --namespace=study-ocp", "oc get deploy -n study-ocp"), true);
  assert.equal(check("oc get cm study-ocp -n study-ocp -o=yaml", "oc get configmap study-ocp -n study-ocp -o yaml"), true);
  assert.equal(check("oc get cm study-ocp -n study-ocp -oyaml", "oc get configmap study-ocp -n study-ocp -o yaml"), true);
  assert.equal(check("oc get -n study-ocp deploy", "oc get deployments -n study-ocp"), true);
  assert.equal(check("oc get route/shop -n study-ocp", "oc get route shop -n study-ocp"), true);
  assert.equal(check("oc project --short", "oc project -q"), true);
  assert.equal(check("oc get route shop -n study-ocp -o jsonpath='{.metadata.name} {.spec.to.name}'", "oc get route shop --namespace=study-ocp --output=jsonpath=\"{.metadata.name} {.spec.to.name}\""), true);
  assert.equal(check("oc get pods --show-labels -n study-ocp", "oc get po -n study-ocp --show-labels"), true);

  assert.equal(check("kubectl get deployments -n study-ocp", "oc get deployments -n study-ocp"), true);
  // Negative cases
  assert.equal(check("oc get deployments -n other-ns", "oc get deployments -n study-ocp"), false);
  assert.equal(check("oc get pods -n study-ocp", "oc get deployments -n study-ocp"), false);
});

test("mock, recall, session.css, academy and flow handle edge cases cleanly", () => {
  const app = readFile("core/web/portable/app.js");
  const sessionCss = readFile("core/web/session.css");
  const styleCss = readFile("core/web/style.css");
  const flow = readFile("core/web/flow.js");
  const academy = readFile("core/web/academy.js");
  const mod = readFile("core/web/portable/modules.js");

  // mock polish: dedup, abandon, labels, no manual score, one AI pass
  assert.match(app, /if \(keys\.has\(ex\.key\)\) continue;/);
  assert.match(app, /t\("Abandon", "Abandonar"\)/);
  assert.match(app, /t\("Your answer", "Tu respuesta"\)/);
  assert.match(app, /t\("Reference", "Referencia"\)/);
  assert.doesNotMatch(app, /mock-manual|Ajustar nota a mano/);
  assert.match(app, /!exam.asked/);

  // direct view=target and drill pill color
  assert.match(app, /reqView === "target" && !available\.some/);
  assert.match(app, /hits === answered \? "ok" : hits \? "warn" : "bad"/);
  assert.match(app, /recall: \(\) => Array\.isArray\(q\) \? drill\(q\) :/);

  // session.css dark panel + safe flex alignment
  assert.match(sessionCss, /\.session-study\s*\{[^}]*--panel:\s*#10161b;/);
  assert.match(sessionCss, /align-items:\s*safe center;/);
  assert.match(sessionCss, /align-items:\s*safe end;/);

  // academy & flow edge cases
  assert.match(styleCss, /\.ac-card-status\.bad\s*\{\s*color:\s*var\(--bad\);\s*\}/);
  assert.match(academy, /openMenu\(false\);/);
  assert.match(academy, /const today = day \|\| iso\(\);/);
  assert.match(academy, /\boc \|/);
  assert.match(flow, /\boc \|/);

  // solution fold stays open across redraws
  assert.match(mod, /sol\.open = ui\.open\.has\("sol:" \+ l\.id\);/);
});
