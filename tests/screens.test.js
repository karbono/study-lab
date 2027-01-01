"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const ROOT = path.resolve(__dirname, "..");
const read = rel => fs.readFileSync(path.join(ROOT, rel), "utf8");

test("1. publish-bar and flow stay in normal layout without overlapping content; seek-dock is compact single-line", () => {
  const pcss = read("core/web/portable/style.css");
  const css = read("core/web/style.css");
  const flow = read("core/web/flow.js");
  const app = read("core/web/portable/app.js");

  assert.match(pcss, /\.publish-bar\{position:static;/);
  assert.doesNotMatch(pcss, /\.publish-bar\{[^}]*position:sticky/);

  assert.match(css, /\.flow\s*\{[^}]*\}/);
  const flowRule = css.match(/^\.flow\s*\{[^}]*\}/m)?.[0] || "";
  assert.ok(flowRule, "expected top-level .flow rule");
  assert.doesNotMatch(flowRule, /position:\s*fixed/);
  assert.doesNotMatch(css, /\.has-flow\s*\{\s*--above:/);
  assert.doesNotMatch(css, /\.has-dock\s+\.flow\s*\{\s*bottom:/);
  assert.match(flow, /const header = document\.querySelector\("\.main-col > header"\);/);

  const seekDockRule = pcss.match(/\.seek-dock\{[^}]*\}/)?.[0] || "";
  assert.match(seekDockRule, /position:sticky/);
  assert.match(seekDockRule, /display:flex/);
  assert.doesNotMatch(seekDockRule, /max-height:40vh/);
  assert.doesNotMatch(seekDockRule, /overflow-y:auto/);
  assert.match(pcss, /\.seek-picked-menu\{/);
  assert.match(app, /function seekBasket\(\)/);
  assert.match(app, /data-keep = "seek-item:"|dataset\.keep = "seek-item:"/);
  assert.match(app, /const anchorKey = btnEl\?\.dataset\?\.keep \|\| "";/);
  assert.match(app, /many\(count, t\("source chosen", "fuente elegida"\), t\("sources chosen", "fuentes elegidas"\)\)/);
  assert.match(app, /function openSourcePreview\(/);
  assert.match(app, /id: "seek-goal"/);
  assert.match(app, /\["theory", "code", "ssh", "docker", "kubernetes", "openshift", "proxmox"\]/);
});

test("2. Crear curso renders modesBar at top of all modes, hides topicCard in selectedPath/own/ready, and preserves state", () => {
  const app = read("core/web/portable/app.js");
  assert.match(app, /const activePath = \(\) => createState\.mode === "path" \? createState\.selectedPath : null;/);
  // modesBar appears first in path, ready, and own
  assert.match(app, /if \(!adding && !answers && createState\.mode === "path"\) \{\s*root\.append\(\.\.\.\[savedDrafts\(false\), modesBar\(\)\]\.filter\(Boolean\)\);\s*if \(!createState\.selectedPath\) root\.append\(topicCard\(false, submitStep1\), createOr\(\)\);/);
  assert.match(app, /if \(!adding && !answers && createState\.mode === "ready"\) \{\s*root\.append\(\.\.\.\[savedDrafts\(false\), modesBar\(\)\]\.filter\(Boolean\)\);/);
  assert.match(app, /if \(!adding\) root\.append\(\.\.\.\[savedDrafts\(false\), modesBar\(\)\]\.filter\(Boolean\)\);/);
  // pickPath does not wipe brought or picked
  const pickFn = app.match(/function pickPath\(item\)[\s\S]*?\n\}/)?.[0] || "";
  assert.doesNotMatch(pickFn, /brought:\s*\[\]/);
  assert.doesNotMatch(pickFn, /picked:\s*false/);
  // modesBar click does not wipe brought, selectedPath (on mode switch), objectives or finder
  const modesFn = app.match(/const modesBar = \(\) => \{[\s\S]*?\n  \};/)?.[0] || "";
  assert.doesNotMatch(modesFn, /finder\.suggest\(\[\]/);
  assert.doesNotMatch(modesFn, /brought:\s*\[\]/);
  assert.doesNotMatch(modesFn, /objectives:\s*\[\]/);
  // submitStep1 skips topicCard seek checks in own mode
  assert.match(app, /if \(!adding && createState\.mode !== "own"\)/);
});

function makeMiniDoc() {
  class El {
    constructor(tag) {
      this.tagName = tag.toUpperCase();
      this.className = "";
      this.children = [];
      this.attrs = {};
      this.textContent = "";
    }
    setAttribute(k, v) { this.attrs[k] = String(v); }
    getAttribute(k) { return this.attrs[k]; }
    append(...items) {
      for (const it of items.flat(Infinity)) {
        if (it == null || it === false) continue;
        if (typeof it === "string" || typeof it === "number") {
          this.textContent += String(it);
          this.children.push(String(it));
        } else {
          this.children.push(it);
          this.textContent += it.textContent || "";
        }
      }
    }
    replaceChildren(...items) {
      this.children = [];
      this.textContent = "";
      this.append(...items);
    }
    querySelectorAll(tag) {
      const out = [];
      const walk = n => {
        if (!n || typeof n !== "object") return;
        if (n.tagName === tag.toUpperCase()) out.push(n);
        for (const c of n.children || []) walk(c);
      };
      walk(this);
      return out;
    }
  }
  return { createElement: tag => new El(tag), documentElement: { lang: "es" } };
}

test("3. StudyAI.rich renders inline, multiline, indented and truncated code fences with no backticks or XSS", () => {
  const doc = makeMiniDoc();
  const sandbox = { window: {}, document: doc, location: { pathname: "/portable/index.html", search: "" } };
  vm.createContext(sandbox);
  vm.runInContext(read("core/web/portable/ai.js"), sandbox);
  const ai = sandbox.window.StudyAI((_en, es) => es, async () => ({}), () => doc.createElement("div"));

  const flat = "Fragmento de referencia · Asigna un fichero ```sh sudo chown root:appops /srv/app/app.conf sudo chmod 640 /srv/app/app.conf ```";
  const flatNode = ai.rich(flat);
  assert.doesNotMatch(flatNode.textContent, /```|~~~/);
  const flatPre = flatNode.querySelectorAll("pre");
  assert.equal(flatPre.length, 1);
  assert.equal(flatPre[0].textContent, "sudo chown root:appops /srv/app/app.conf sudo chmod 640 /srv/app/app.conf");

  const multi = "<script>alert(1)</script>\n   ```bash\n   lsblk -f\n   ```\n- Prueba **mount -a**";
  const multiNode = ai.rich(multi);
  assert.doesNotMatch(multiNode.textContent, /```/);
  assert.equal(multiNode.querySelectorAll("pre")[0].textContent, "lsblk -f");
  assert.equal(multiNode.querySelectorAll("script").length, 0);

  const trunc = "Texto antes ```sh sudo chmod 640 /srv/app";
  const truncNode = ai.rich(trunc);
  assert.doesNotMatch(truncNode.textContent, /```/);
  assert.equal(truncNode.querySelectorAll("pre")[0].textContent, "sudo chmod 640 /srv/app");

  const app = read("core/web/portable/app.js");
  assert.match(app, /box\(kicker\(formatSource\(hit\) \+ time\), head\(hit\.title\), ai\.rich\(hit\.text\)/);
  const fmtMatch = app.match(/function formatSource\(hit\) \{[\s\S]*?\n\}/)?.[0] || "";
  const makeFmt = lang => {
    const s = { lang, t: (en, es) => lang === "es" ? es : en };
    vm.createContext(s);
    return vm.runInContext(fmtMatch + "; formatSource;", s);
  };
  assert.equal(makeFmt("es")({ source: "notes/linux.md" }), "Apuntes · Linux");
  assert.equal(makeFmt("en")({ source: "notes/linux.md" }), "Notes · Linux");
  assert.equal(makeFmt("es")({ source: "docs/compose.md" }), "Documentación · Compose");
});

test("a block of code keeps its command whole, and the name of the language stays out", () => {
  const sandbox = {};
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(read("core/web/portable/ai.js"), sandbox);
  const code = text => Array.from(sandbox.StudyAI.fences(text)).filter(x => x.code).map(x => x.text);
  assert.deepEqual(code("a ```python script.py``` b"), ["python script.py"]);
  assert.deepEqual(code("```go run main.go```"), ["go run main.go"]);
  assert.deepEqual(code("x ```bash mount -a``` y"), ["mount -a"]);
  assert.deepEqual(code("```bash title=x\r\nls -l\r\n```\r\nfin"), ["ls -l"]);
  assert.deepEqual(code("```sh\necho '```' > f.md\n```\nluego"), ["echo '```' > f.md"]);
  assert.deepEqual(code("- uno\n  ```yaml\n  a:\n    b: 1\n  ```"), ["a:\n  b: 1"]);
  assert.deepEqual(code("usa ``` para abrir un bloque"), []);
  assert.deepEqual(code("```\nsin cierre"), ["sin cierre"]);
});

test("4. review shows filter + pending checkbox only for >30 chapters and filters 312 chapters in place", () => {
  const byId = new Map();
  class El {
    constructor(tag) {
      this.tagName = tag.toUpperCase();
      this.className = "";
      this.dataset = {};
      this.children = [];
      this.childNodes = this.children;
      this.attrs = {};
      this.style = {};
      this.textContent = "";
      this._id = "";
      this.value = "";
      this.checked = false;
      this.open = false;
      this.disabled = false;
    }
    set id(v) { if (this._id) byId.delete(this._id); this._id = v; if (v) byId.set(v, this); }
    get id() { return this._id; }
    setAttribute(k, v) { this.attrs[k] = String(v); }
    addEventListener() {}
    focus() {}
    append(...items) {
      for (const it of items.flat(Infinity)) {
        if (it == null || it === false) continue;
        if (typeof it === "string" || typeof it === "number") { this.textContent += String(it); this.children.push(String(it)); }
        else { this.children.push(it); this.textContent += it.textContent || ""; }
      }
    }
    replaceChildren(...items) { this.children = []; this.childNodes = this.children; this.textContent = ""; this.append(...items); }
    querySelectorAll(pred) {
      const out = [];
      const walk = n => { if (!n || typeof n !== "object") return; if (pred(n)) out.push(n); for (const c of n.children || []) walk(c); };
      walk(this);
      return out;
    }
  }
  const el = (tag, cls, ...children) => { const n = new El(tag); n.className = cls || ""; n.append(...children); return n; };
  const btn = (label, fn, _p, attrs = {}) => { const b = el("button", "", label); if (attrs.id) b.id = attrs.id; if (attrs.disabled) b.disabled = true; if (fn) b.onclick = fn; return b; };
  const sandbox = { window: { StudyAcademy: { stage() {} } }, StudyAcademy: { stage() {} }, StudyMachines: () => ({ handsOn: () => null }), document: { createElement: tag => new El(tag), getElementById: id => byId.get(id) || null } };
  vm.createContext(sandbox);
  vm.runInContext(read("core/web/portable/ai.js"), sandbox);
  vm.runInContext(read("core/web/portable/modules.js"), sandbox);
  let refreshes = 0;
  const ctx = {
    el, icon: () => el("span", "ic"), btn, box: (...c) => el("div", "card", ...c), row: (...c) => el("div", "row", ...c),
    p: x => el("p", "", x), info: x => el("small", "", x), detail: (l, ...c) => el("details", "", el("summary", "", l), ...c),
    select: () => el("select", ""), input: (ph, val, _m, attrs = {}) => { const i = el("input", ""); i.value = val || ""; if (attrs.id) i.id = attrs.id; if (attrs.type) i.type = attrs.type; return i; },
    t: (en, es) => es, excerpt: () => null, copyBox: x => el("pre", "", x), kicker: x => el("div", "", x), ring: () => el("div", "ring"),
    refresh: () => { refreshes++; },
  };
  const mod = sandbox.window.StudyModules(ctx);
  const mkDraft = n => {
    const units = [], blockers = [];
    for (let i = 1; i <= n; i++) {
      const uid = "u-" + i, pend = i % 25 === 0;
      if (pend) blockers.push({ unit: uid, kind: "gap" });
      units.push({ id: uid, title: i === 77 ? "Redes overlay Docker" : "Capítulo " + i, rev: 1, hidden: false, required: true, minutes: 5,
        theory: { text: "Texto " + i, origin: "source", source: "s1", sources: [] }, examples: [], alternatives: [], nuances: [], conflicts: [],
        gaps: pend ? [{ kind: "example", blocking: true, accepted: false }] : [], matrix: [], duplicates: 0, cards: [] });
    }
    return { id: "d", title: "D", lang: "es", units, labs: [], review: { sources: { s1: { title: "Manual", kind: "official", date: "2026" } }, decisions: { kinds: {}, dates: {} }, blockers, weak: [], update: false, included: false } };
  };
  const send = Object.assign(async () => true, { token: "t-small", apply: async () => {} });
  mod.review(mkDraft(30), send, false);
  assert.equal(byId.get("review-filter"), undefined, "no toolbar for <=30 chapters");

  const t0 = Date.now();
  mod.review(mkDraft(312), Object.assign(async () => true, { token: "t-312", apply: async () => {} }), false);
  const filter = byId.get("review-filter");
  const pendChk = byId.get("review-pending-only");
  const listWrap = byId.get("review-units");
  assert.ok(filter && pendChk && listWrap);
  assert.equal(pendChk.checked, true);
  assert.equal(listWrap.children.length, 12);

  pendChk.checked = false;
  pendChk.onchange();
  assert.equal(refreshes, 0);
  assert.equal(byId.get("review-filter"), filter, "same filter node");
  // 40 chapters + 1 row of show more buttons
  assert.equal(listWrap.children.filter(c => c.tagName === "DETAILS").length, 40);
  assert.ok(byId.get("review-more"));

  byId.get("review-more").onclick();
  assert.equal(listWrap.children.filter(c => c.tagName === "DETAILS").length, 80);

  filter.value = "overlay docker";
  filter.oninput();
  assert.equal(refreshes, 0);
  assert.equal(listWrap.children.filter(c => c.tagName === "DETAILS").length, 1);
  assert.ok(Date.now() - t0 < 3000, "312-chapter review filter must stay fast");
});

test("5. problem() formats empty file messages with filename in ES and EN", () => {
  const app = read("core/web/portable/app.js");
  const m = app.match(/const problem = text => \{[\s\S]*?\n\};/)?.[0] || "";
  assert.ok(m, "expected block problem()");
  const makeProblem = lang => {
    const s = { t: (en, es) => lang === "es" ? es : en };
    vm.createContext(s);
    return vm.runInContext(m + "; problem;", s);
  };
  assert.equal(makeProblem("es")("Empty file: vacio.md"), "El archivo está vacío o no tiene texto. (vacio.md)");
  assert.equal(makeProblem("en")("Empty file: empty.md"), "The file is empty or has no text. (empty.md)");
  assert.match(app, /stop\(problem\("Empty file: " \+ emptyNames\.join\(", "\)\)\)/);
  const emptyRe = new RegExp(app.match(/const emptyErr = \/(.+)\/i/)[1], "i");
  assert.equal(emptyRe.test("El archivo está vacío o no tiene texto. (vacio.md)"), true);
  assert.equal(emptyRe.test("The file is empty or has no text. (empty.md)"), true);
  assert.equal(emptyRe.test("No se ha encontrado texto legible."), true);
  assert.equal(emptyRe.test("No readable text was found."), true);
  assert.equal(emptyRe.test("Indica qué examen estás preparando. No puede quedar vacío ni con solo espacios."), false);
  assert.equal(emptyRe.test("Specify which exam you are preparing for. It cannot be empty or spaces only."), false);
});

test("6. academy.js and updates.js skip /api/update when catalog.updates is false", () => {
  const academy = read("core/web/academy.js");
  assert.match(academy, /if \(ctx\.catalog\(\)\.offline \|\| ctx\.catalog\(\)\.updates === false\) return;/);

  const runNews = updatesFlag => {
    const calls = [];
    const doc = makeMiniDoc();
    doc.createElementNS = (_ns, tag) => doc.createElement(tag);
    doc.body = doc.createElement("body");
    doc.getElementById = () => null;
    const origCreate = doc.createElement;
    doc.createElement = tag => {
      const n = origCreate(tag);
      n.addEventListener = () => {};
      n.querySelector = () => null;
      n.classList = { add() {}, remove() {}, toggle() {} };
      return n;
    };
    const icons = new Proxy({}, { get: () => "" });
    const win = {
      document: doc,
      StudyIcons: icons,
      StudyPhotos: {},
      matchMedia: () => ({ matches: false, addEventListener() {} }),
      fetch: url => { calls.push(url); return Promise.resolve({ ok: true, json: async () => ({}) }); },
      localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
    };
    const sandbox = { window: win, StudyIcons: icons, document: doc, fetch: win.fetch, localStorage: win.localStorage, matchMedia: win.matchMedia, URLSearchParams, CSS: { escape: x => x } };
    vm.createContext(sandbox);
    vm.runInContext(read("core/web/academy.js"), sandbox);
    win.StudyAcademy.setup({ lang: () => "es", leave: async () => {}, catalog: () => ({ courses: [], updates: updatesFlag }) });
    const foot = doc.createElement("div");
    win.StudyAcademy.foot(foot, { language: "es", theme: "dark", setLanguage() {}, setTheme() {} });
    return calls;
  };
  assert.deepEqual(runNews(false), []);
  assert.deepEqual(runNews(true), ["/api/update"]);

  const app = read("core/web/portable/app.js");
  const updates = read("core/web/portable/updates.js");
  assert.match(app, /StudyUpdates\(\{[^}]*catalog:\s*\(\)\s*=>\s*catalog/);
  assert.match(updates, /if \(catalog\?\.\(\)\.updates === false\)/);
});

test("7. doubts step marks Confirm without touching Report label and published card shows course title", () => {
  const app = read("core/web/portable/app.js");
  assert.match(app, /createState\.draft\?\.doubts\?\.length \? t\("Confirm material", "Confirmar material"\)/);
  const stepsFn = app.match(/function steps\(\) \{[\s\S]*?\n\}/)?.[0] || "";
  assert.ok(stepsFn, "expected steps()");
  assert.match(stepsFn, /names\.splice\(2, 0, t\("Confirm", "Confirmar"\)\)/);
  const doc = makeMiniDoc();
  const makeSteps = (lang, state) => {
    const s = {
      createState: state,
      t: (en, es) => lang === "es" ? es : en,
      el: (tag, cls, ...children) => { const n = doc.createElement(tag); n.className = cls || ""; n.append(...children); return n; },
    };
    vm.createContext(s);
    return vm.runInContext(stepsFn + "; steps();", s);
  };
  const doubtsEs = makeSteps("es", { draft: { doubts: [{ file: "a.md" }] }, stage: "report" });
  const nowEs = doubtsEs.children.find(c => c.className === "now");
  assert.equal(doubtsEs.className, "steps-line has-five");
  assert.match(nowEs.textContent, /Confirmar/);
  assert.doesNotMatch(nowEs.textContent, /Informe/);
  const doubtsEn = makeSteps("en", { draft: { doubts: [{ file: "a.md" }] }, stage: "report" });
  assert.match(doubtsEn.children.find(c => c.className === "now").textContent, /Confirm/);

  assert.match(app, /const pubTitle = pubMeta\?\.title \|\| createState\.publishedTitle \|\| createState\.publishedId;/);
  assert.match(app, /publishedTitle:\s*pubTitle/);
  assert.match(app, /publishedTitle:\s*ex\.title \|\| j\.title \|\| j\.id/);
});

test("8. applying or resetting colour in Settings keeps user on Settings with status feedback", () => {
  const app = read("core/web/portable/app.js");
  const start = app.indexOf("function settings() {");
  const end = app.indexOf("colorFold.dataset.keep = \"settings-color\";", start);
  assert.ok(start >= 0 && end > start, "expected colorFold inside settings()");
  const block = app.slice(start, end);
  assert.doesNotMatch(block, /show\("plan"\)/);
  assert.match(block, /id:"color-apply"/);
  assert.match(block, /id:"color-reset"/);
  assert.match(block, /colorStatus\.id = "color-status"/);

  const runColorFold = lang => {
    const doc = makeMiniDoc();
    const writes = [];
    const shows = [];
    let chromes = 0;
    const defaults = { color: "#1f8a70", icon: "LX", short: "Linux" };
    let appearance = { ...defaults };
    const mkEl = (tag, cls, ...children) => {
      const n = doc.createElement(tag);
      n.className = cls || "";
      n.dataset = {};
      n.attrs = {};
      n.setAttribute = (k, v) => { n.attrs[k] = v; };
      n.getAttribute = k => n.attrs[k] || "";
      n.append(...children);
      return n;
    };
    const sandbox = {
      id: "linux-es",
      courseMeta: { appearance: defaults },
      get appearance() { return appearance; },
      t: (en, es) => lang === "es" ? es : en,
      input: (label, val, _req, extra) => {
        const n = mkEl("input");
        n.value = val;
        n.setAttribute("aria-label", label);
        Object.assign(n, extra);
        return n;
      },
      info: text => { const n = mkEl("p", "muted"); n.textContent = text; return n; },
      detail: (title, ...children) => mkEl("details", "", mkEl("summary", "", title), ...children),
      el: mkEl,
      row: (...children) => mkEl("div", "row", ...children),
      btn: (label, onclick, _pri, extra) => {
        const n = mkEl("button", "", label);
        n.onclick = onclick;
        Object.assign(n, extra);
        return n;
      },
      write: (k, v) => {
        writes.push([k, v]);
        appearance = v === "null" ? { ...defaults } : JSON.parse(v);
      },
      chrome: () => { chromes++; },
      show: p => { shows.push(p); },
    };
    const snippet = block.slice(block.indexOf("  const color=")) + 'colorFold.dataset.keep = "settings-color";\n({ colorFold, color, mono, short, colorStatus });';
    vm.createContext(sandbox);
    const out = vm.runInContext(snippet, sandbox);
    const findById = (node, target) => {
      if (node?.id === target) return node;
      for (const c of node?.children || []) {
        const hit = findById(c, target);
        if (hit) return hit;
      }
      return null;
    };
    return { ...out, apply: findById(out.colorFold, "color-apply"), reset: findById(out.colorFold, "color-reset"), writes, shows, get chromes() { return chromes; } };
  };

  const es = runColorFold("es");
  es.color.value = "#aa2244";
  es.mono.value = "LN";
  es.short.value = "Linux Lab";
  es.apply.onclick();
  assert.deepEqual(es.shows, []);
  assert.equal(es.chromes, 1);
  assert.equal(es.colorStatus.textContent, "Aplicado.");
  assert.deepEqual(JSON.parse(es.writes[0][1]), { color: "#aa2244", icon: "LN", short: "Linux Lab" });

  es.reset.onclick();
  assert.deepEqual(es.shows, []);
  assert.equal(es.chromes, 2);
  assert.equal(es.writes[1][1], "null");
  assert.equal(es.color.value, "#1f8a70");
  assert.equal(es.mono.value, "LX");
  assert.equal(es.short.value, "Linux");
  assert.equal(es.colorStatus.textContent, "Restablecido.");

  const en = runColorFold("en");
  en.apply.onclick();
  assert.equal(en.colorStatus.textContent, "Applied.");
  en.reset.onclick();
  assert.equal(en.colorStatus.textContent, "Reset to default.");
});

test("9. mobile academy separates course title from + button and chapter tabs show scroll cues", () => {
  const academy = read("core/web/academy.js");
  const webCss = read("core/web/style.css");
  const modules = read("core/web/portable/modules.js");
  const portableCss = read("core/web/portable/style.css");
  const app = read("core/web/portable/app.js");

  assert.match(academy, /const syncOthers = \(\) => \{/);
  assert.match(academy, /tabs\.classList\.toggle\("can-left", max > 4 && tabs\.scrollLeft > 4\)/);
  assert.match(academy, /tabs\.classList\.toggle\("can-right", max > 4 && tabs\.scrollLeft < max - 4\)/);
  assert.match(academy, /tabs\.addEventListener\("scroll", syncOthers, \{ passive: true \}\)/);
  assert.match(academy, /if \(!wide\(\)\) \{ syncOthers\(\); return; \}/);

  assert.match(webCss, /@media \(max-width: 1099px\) \{[\s\S]*?body\.academy-live \.top-course \{ gap: 0; \}[\s\S]*?\.ac-others \{ padding-right: 1rem; \}[\s\S]*?\.ac-others\.can-right \{[\s\S]*?mask-image:[\s\S]*?\.ac-create \{ flex: none; min-width: 44px; justify-content: center; margin-left: 0; border-left: 1px solid var\(--wire\); padding-inline: \.7rem; \}/);
  assert.match(webCss, /@media \(min-width: 1100px\) \{[\s\S]*?\.ac-others \{ overflow: hidden; padding-right: 0; -webkit-mask-image: none; mask-image: none; \}[\s\S]*?\.ac-create \{ margin-left: auto; border-left: 0; \}/);

  assert.match(modules, /const syncTabs = \(\) => \{/);
  assert.match(modules, /bar\.classList\.toggle\("can-left", max > 4 && row1\.scrollLeft > 4\)/);
  assert.match(modules, /bar\.classList\.toggle\("can-right", max > 4 && row1\.scrollLeft < max - 4\)/);
  assert.match(modules, /row1\.addEventListener\("scroll", syncTabs, \{ passive: true \}\)/);
  assert.match(modules, /new ResizeObserver\(syncTabs\)\.observe\(row1\)/);
  assert.match(modules, /b\.scrollIntoView\?\.\(\{ behavior: window\.StudyFlow\?\.calm\?\.\(\) \? "auto" : "smooth", block: "nearest", inline: "nearest" \}\)/);

  assert.match(portableCss, /\.tab\.can-left::before,\.tab\.can-right::after\{[^}]*pointer-events:none/);
  assert.match(portableCss, /\.tab\.can-left::before\{content:"‹"/);
  assert.match(portableCss, /\.tab\.can-right::after\{content:"›"/);
  assert.match(portableCss, /@media\(max-width:600px\)\{\.tab button\{padding:0 \.65rem;font-size:\.92rem\}\}/);

  assert.match(app, /t\("Prometheus, bread, Rome…", "Prometheus, pan, Roma…"\)/);
});







test("unfinished drafts keep their title and actions without a second subtitle", () => {
  const app = read("core/web/portable/app.js");
  const el = (tag, cls, ...children) => ({ tag, children: children.flat() });
  const ctx = {
    createState: { saved: [{ title: "Linux", id: "linux", pending: 2 }, { id: "other" }] },
    el, box: (...children) => el("article", "", ...children), head: text => text,
    info: text => text, btn: text => text, t: (en, es) => es,
  };
  vm.runInNewContext(app.slice(app.indexOf("function savedDrafts("), app.indexOf("function netError(")), ctx);
  const text = node => typeof node === "string" ? [node] : node?.children?.flatMap(text) || [];
  assert.deepEqual(text(ctx.savedDrafts(false)), [
    "Borradores sin terminar", "Linux", "Continuar", "Borrar", "other", "Continuar", "Borrar"
  ]);
});
