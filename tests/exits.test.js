"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const ROOT = path.resolve(__dirname, "..");
const read = rel => fs.readFileSync(path.join(ROOT, rel), "utf8");

function makeDom() {
  const byId = new Map();
  class Node {
    constructor(tag, cls = "", ...children) {
      this.tagName = tag.toUpperCase();
      this.className = cls || "";
      this.children = [];
      this.childNodes = this.children;
      this.dataset = {};
      this.attrs = {};
      this.style = { setProperty() {} };
      this.disabled = false;
      this.hidden = false;
      this.checked = false;
      this.open = false;
      this.value = "";
      this._id = "";
      this.href = "";
      this.options = [];
      this.length = 0;
      this.parent = null;
      this._text = "";
      this.classList = {
        add: (...cs) => { const s = new Set(this.className.split(/\s+/).filter(Boolean)); cs.forEach(c => s.add(c)); this.className = [...s].join(" "); },
        remove: (...cs) => { const s = new Set(this.className.split(/\s+/).filter(Boolean)); cs.forEach(c => s.delete(c)); this.className = [...s].join(" "); },
        toggle: (c, force) => {
          const s = new Set(this.className.split(/\s+/).filter(Boolean));
          const on = force !== undefined ? !!force : !s.has(c);
          if (on) s.add(c); else s.delete(c);
          this.className = [...s].join(" ");
          return on;
        },
        contains: c => this.className.split(/\s+/).includes(c),
      };
      this.append(...children);
    }
    set id(v) {
      if (this._id) byId.delete(this._id);
      this._id = v;
      if (v) byId.set(v, this);
    }
    get id() { return this._id; }
    get firstChild() { return this.children[0] || null; }
    get lastChild() { return this.children[this.children.length - 1] || null; }
    get textContent() {
      return this.children.map(c => (typeof c === "string" ? c : c.textContent)).join("");
    }
    set textContent(v) {
      this.children = v == null || v === "" ? [] : [String(v)];
      this.childNodes = this.children;
    }
    setAttribute(k, v) { this.attrs[k] = String(v); }
    getAttribute(k) { return this.attrs[k]; }
    addEventListener() {}
    focus() { this.focused = true; }
    select() { this.selected = true; }
    scrollIntoView() {}
    add(opt) { this.options.push(opt); this.length = this.options.length; }
    append(...items) {
      for (const it of items.flat(Infinity)) {
        if (it == null || it === false || it === "") continue;
        if (typeof it === "string" || typeof it === "number") this.children.push(String(it));
        else { it.parent = this; this.children.push(it); }
      }
      this.childNodes = this.children;
    }
    replaceChildren(...items) {
      this.children = [];
      this.childNodes = this.children;
      this.append(...items);
    }
    replaceWith(next) {
      if (!this.parent) return;
      const idx = this.parent.children.indexOf(this);
      if (idx >= 0) {
        this.parent.children[idx] = next;
        if (next && typeof next === "object") next.parent = this.parent;
      }
    }
    contains(target) {
      if (target === this) return true;
      return this.children.some(c => typeof c === "object" && c.contains(target));
    }
    querySelectorAll(sel) {
      const out = [];
      const match = n => {
        if (!n || typeof n !== "object") return false;
        if (typeof sel === "function") return sel(n);
        if (sel.startsWith(".")) return n.className.split(/\s+/).includes(sel.slice(1));
        if (sel.startsWith("#")) return n.id === sel.slice(1);
        return sel.split(",").map(s => s.trim().toUpperCase()).includes(n.tagName);
      };
      const walk = n => {
        for (const c of n.children || []) {
          if (c && typeof c === "object") {
            if (match(c)) out.push(c);
            walk(c);
          }
        }
      };
      walk(this);
      return out;
    }
    querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
  }
  const doc = {
    createElement: tag => new Node(tag),
    getElementById: id => byId.get(id) || null,
    documentElement: { lang: "es" },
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
  const row = (...c) => el("div", "row", ...c);
  const box = (...c) => el("article", "card", ...c);
  const info = text => el("small", "muted small", text);
  const input = (ph, value = "", multi = false, attrs = {}) => {
    const n = el(multi ? "textarea" : "input", "");
    n.value = value;
    n.placeholder = ph;
    if (attrs.id) n.id = attrs.id;
    if (attrs.type) n.type = attrs.type;
    return n;
  };
  const select = (label, opts, value, onchange, attrs = {}) => {
    const n = el("select", "");
    n.setAttribute("aria-label", label);
    if (attrs.id) n.id = attrs.id;
    n.options = opts.map(([k, v]) => ({ value: k, text: v }));
    n.length = n.options.length;
    n.value = value;
    n.onchange = () => onchange(n.value);
    return n;
  };
  const Option = function (text, value) { this.text = text; this.value = value; };
  return { doc, el, btn, row, box, info, input, select, Option, byId, Node };
}

function loadAI(lang, fetchImpl) {
  const dom = makeDom();
  const sandbox = {
    window: {},
    document: dom.doc,
    location: { pathname: "/portable/index.html", search: "" },
    StudyFlow: { copy: async txt => { sandbox._copied = txt; return true; } },
    AbortController,
    AbortSignal,
    Option: dom.Option,
    setTimeout,
    clearTimeout,
    fetch: fetchImpl || (async () => ({ ok: false, status: 403, json: async () => ({ error: "signin" }) })),
    TypeError,
    _copied: "",
  };
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(read("core/web/portable/ai.js"), sandbox);
  const t = (en, es) => (lang === "es" ? es : en);
  const ai = sandbox.StudyAI(t, async () => ({ ai: false, sources: [] }), h => dom.el("div", "src", h.title + ": " + h.text));
  return { ai, dom, sandbox, t };
}

test("StudyAI.buildPrompt builds ES/EN prompts, masks secrets, and formats conflicts", () => {
  const es = loadAI("es").ai;
  const pEs = es.buildPrompt({
    mode: "review",
    task: "Configura permisos 640",
    question: "¿Está bien mi orden?",
    work: "chmod 640 app.conf password=secreto123 token=" + "sk-" + "abcdefghijklmnopqrstuvwxyz",
    check: "Falta dueño root",
    excerpts: [{ title: "Permisos", text: "Usa chown antes de chmod." }],
  });
  assert.match(pEs, /Revisa lo que he hecho/);
  assert.match(pEs, /Configura permisos 640/);
  assert.match(pEs, /Falta dueño root/);
  assert.match(pEs, /Permisos/);
  const hidden = es.buildPrompt({ question: 'mysql --password  "abc\\"def" y redis://:clave9@host/0 y https://ana:pw@7@sitio/x' });
  assert.doesNotMatch(hidden, /abc|def|clave9|pw@|7@/);
  assert.doesNotMatch(pEs, /secreto123/);
  assert.ok(!pEs.includes("abcdefghijklmnopqrstuvwxyz"));

  const en = loadAI("en").ai;
  const pEn = en.buildPrompt({
    mode: "conflict",
    topic: "Containers",
    conflict: {
      a: { text: "Use docker compose", title: "Docker Docs", kindLabel: "Official documentation", date: "2025" },
      b: { text: "Use docker-compose", title: "Old notes", kindLabel: "Personal notes", date: "", old: "docker-compose → docker compose" },
    },
  });
  assert.match(pEn, /Two sources in my course disagree/);
  assert.match(pEn, /Option A \(Docker Docs · Official documentation · 2025\)/);
  assert.match(pEn, /Option B \(Old notes · Personal notes · no date · outdated: docker-compose → docker compose\)/);
});

test("StudyAI.reply offers Copy for a free AI, material warning, preview and clickable suggestions", async () => {
  const { ai, sandbox } = loadAI("es");
  const picked = [];
  const node = ai.reply(
    {
      ai: false,
      sources: [{ title: "Systemd", text: "systemctl enable --now nginx" }],
      answer: "Compara tu resultado con las fuentes.",
      suggestions: ["systemd", "nginx"],
      connect: true,
    },
    "review",
    null,
    { query: "¿Cómo activo nginx?", work: "service nginx start", onSuggest: w => picked.push(w) }
  );
  const text = node.textContent;
  assert.match(text, /Copiar para una IA gratuita/);
  assert.match(text, /Lleva fragmentos de tu material y lo que has escrito/);
  assert.match(text, /Ver texto que se copia/);
  assert.match(text, /Conectar una IA aquí/);

  const chips = node.querySelectorAll(".fchip");
  assert.equal(chips.length, 2);
  chips[0].onclick();
  assert.deepEqual(picked, ["systemd"]);

  const copyBtn = node.querySelectorAll("button").find(b => b.textContent.includes("Copiar para una IA gratuita"));
  assert.ok(copyBtn);
  await copyBtn.onclick();
  assert.match(sandbox._copied, /service nginx start/);
  assert.match(sandbox._copied, /systemctl enable --now nginx/);
});

test("StudyAI.settings guides users on open servers and when codex/claude have no machines", async () => {
  const open = loadAI("es", async () => ({ ok: false, status: 403, json: async () => ({ error: "signin" }) }));
  const wrapOpen = open.ai.settings({
    input: open.dom.input,
    select: open.dom.select,
    box: open.dom.box,
    head: x => open.dom.el("h2", "", x),
    kicker: x => open.dom.el("div", "", x),
    icon: () => open.dom.el("span", "ic"),
    lang: () => "es",
    catalog: { courses: [] },
  });
  await new Promise(r => setTimeout(r, 15));
  assert.match(wrapOpen.textContent, /STUDY_API_TOKEN/);
  assert.match(wrapOpen.textContent, /Copiar para una IA gratuita/);
  assert.match(wrapOpen.textContent, /Volver a la academia/);

  const noMachine = loadAI("es", async () => ({
    ok: true,
    status: 200,
    json: async () => ({ kind: "codex", model: "Codex", limit: 100, used: 0, saved: false, presets: { OpenAI: "https://api.openai.com/v1" }, machines: [] }),
  }));
  const wrapNoMachine = noMachine.ai.settings({
    input: noMachine.dom.input,
    select: noMachine.dom.select,
    box: noMachine.dom.box,
    head: x => noMachine.dom.el("h2", "", x),
    kicker: x => noMachine.dom.el("div", "", x),
    icon: () => noMachine.dom.el("span", "ic"),
    lang: () => "es",
    catalog: { courses: [{ id: "linux-es", native: false }] },
  });
  await new Promise(r => setTimeout(r, 15));
  const link = wrapNoMachine.querySelectorAll("a").find(a => a.textContent.includes("Ir a Máquinas"));
  assert.ok(link);
  assert.equal(link.href, "/portable/index.html?view=target&provider=codex");

  const withLabs = loadAI("es", async () => ({
    ok: true,
    status: 200,
    json: async () => ({ kind: "codex", model: "Codex", limit: 100, used: 0, saved: false, presets: { OpenAI: "https://api.openai.com/v1" }, machines: [] }),
  }));
  const wrapWithLabs = withLabs.ai.settings({
    input: withLabs.dom.input,
    select: withLabs.dom.select,
    box: withLabs.dom.box,
    head: x => withLabs.dom.el("h2", "", x),
    kicker: x => withLabs.dom.el("div", "", x),
    icon: () => withLabs.dom.el("span", "ic"),
    lang: () => "es",
    catalog: { courses: [
      { id: "linux-es", native: false, hasLabs: false, labProvider: "theory" },
      { id: "openshift", native: false, hasLabs: true, labProvider: "openshift" },
    ] },
  });
  await new Promise(r => setTimeout(r, 15));
  const linkLabs = wrapWithLabs.querySelectorAll("a").find(a => a.textContent.includes("Ir a Máquinas"));
  assert.ok(linkLabs);
  assert.equal(linkLabs.href, "/portable/index.html?view=target&provider=codex");

  const ocpNoLabs = loadAI("es", async () => ({
    ok: true,
    status: 200,
    json: async () => ({ kind: "codex", model: "Codex", limit: 100, used: 0, saved: false, presets: { OpenAI: "https://api.openai.com/v1" }, machines: [] }),
  }));
  const wrapOcp = ocpNoLabs.ai.settings({
    input: ocpNoLabs.dom.input,
    select: ocpNoLabs.dom.select,
    box: ocpNoLabs.dom.box,
    head: x => ocpNoLabs.dom.el("h2", "", x),
    kicker: x => ocpNoLabs.dom.el("div", "", x),
    icon: () => ocpNoLabs.dom.el("span", "ic"),
    lang: () => "es",
    catalog: { courses: [
      { id: "linux-es", native: false, hasLabs: false, labProvider: "theory" },
      { id: "openshift", native: false, hasLabs: false, labProvider: "openshift" },
    ] },
  });
  await new Promise(r => setTimeout(r, 15));
  const linkOcp = wrapOcp.querySelectorAll("a").find(a => a.textContent.includes("Ir a Máquinas"));
  assert.ok(linkOcp);
  assert.equal(linkOcp.href, "/portable/index.html?view=target&provider=codex");

  const allTheory = loadAI("es", async () => ({
    ok: true,
    status: 200,
    json: async () => ({ kind: "codex", model: "Codex", limit: 100, used: 0, saved: false, presets: { OpenAI: "https://api.openai.com/v1" }, machines: [] }),
  }));
  const wrapTheory = allTheory.ai.settings({
    input: allTheory.dom.input,
    select: allTheory.dom.select,
    box: allTheory.dom.box,
    head: x => allTheory.dom.el("h2", "", x),
    kicker: x => allTheory.dom.el("div", "", x),
    icon: () => allTheory.dom.el("span", "ic"),
    lang: () => "es",
    catalog: { courses: [
      { id: "linux-es", native: false, hasLabs: false, labProvider: "theory" },
    ] },
  });
  await new Promise(r => setTimeout(r, 15));
  const linkTheory = wrapTheory.querySelectorAll("a").find(a => a.textContent.includes("Ir a Máquinas"));
  assert.ok(linkTheory);
  assert.equal(linkTheory.href, "/portable/index.html?view=target&provider=codex");
});

test("StudySurvey.report shows free tool guides and per-file reload controls", () => {
  const runReport = lang => {
    const dom = makeDom();
    const sandbox = {
      window: {},
      document: dom.doc,
      StudyAcademy: { iso: () => "2026-12-27" },
    };
    sandbox.window = sandbox;
    sandbox.globalThis = sandbox;
    vm.createContext(sandbox);
    vm.runInContext(read("core/web/survey.js"), sandbox);
    const t = (en, es) => (lang === "es" ? es : en);
    const survey = sandbox.StudySurvey({
      el: dom.el,
      btn: dom.btn,
      row: dom.row,
      info: dom.info,
      box: dom.box,
      head: x => dom.el("h2", "", x),
      icon: () => dom.el("span", "ic"),
      t,
      lang: () => lang,
      catalog: () => ({ ai: "offline", transcribe: false }),
    });
    const draft = {
      plan: sandbox.StudySurvey.DEFAULTS,
      inventory: {
        files: 4,
        reasons: { scanned: 1, image: 1, transcript: 1, convert: 1 },
        problems: [
          { file: "escaneado.pdf", reason: "scanned" },
          { file: "diagrama.png", reason: "image" },
          { file: "clase.mp4", reason: "transcript" },
          { file: "temario.docx", reason: "convert" },
        ],
      },
      report: {
        chapters: 1,
        sources: 1,
        language: lang === "es" ? "en" : "es",
        conflicts: 0,
        extra: 0,
        alone: [
          { id: "theory", n: 1, total: 1 },
          { id: "examples", n: 0, total: 1 },
          { id: "practice", n: 0, total: 1 },
          { id: "assessment", n: 0, total: 1 },
          { id: "compared", n: 0, total: 1 },
        ],
        ai: [{ id: "diagrams", n: 1 }],
        missing: [{ id: "language", n: 1 }],
        outline: [{ id: "u1", title: "Intro", required: true, reading: 10, minutes: { summary: 0, examples: 0, videos: 0, exercises: 0, tries: 0, tests: 0 }, has: { summary: 0, examples: 0, videos: 0, exercises: 0, tests: 0 } }],
        sample: null,
      },
    };
    return survey.report(draft, { edit() {}, keep() {}, next() {}, back() {}, add() {}, reload: async () => {}, busy: false });
  };

  const es = runReport("es");
  assert.match(es.textContent, /OCRmyPDF/);
  assert.match(es.textContent, /PowerToys/);
  assert.match(es.textContent, /Whisper/);
  assert.match(es.textContent, /LibreOffice/);
  assert.match(es.textContent, /Calibre/);
  assert.match(es.textContent, /LibreTranslate/);
  assert.match(es.textContent, /Volver a cargar este archivo/);
  assert.match(es.textContent, /Mermaid/);
  assert.match(es.textContent, /4 archivos necesitan atención/);

  const en = runReport("en");
  assert.match(en.textContent, /Reload this file/);
  assert.match(en.textContent, /How to fix it step by step/);
  assert.match(en.textContent, /Add a translated copy/);
});

test("A long chapter prompt is previewed and copied whole with a warning in both languages", async () => {
  for (const lang of ["en", "es"]) {
    const { ai, sandbox } = loadAI(lang);
    const prompt = "Chapter [1] " + "abc ".repeat(2600);
    const handoff = ai.handoff({ prompt, connect: false });
    assert.ok(handoff.textContent.includes(prompt));
    assert.match(handoff.textContent, lang === "es" ? /Lleva fragmentos/ : /Includes excerpts/);
    await handoff.querySelectorAll("button")[0].onclick();
    assert.equal(sandbox._copied, prompt);
  }
});

test("StudyModules.review helps decide source conflicts and offers AI handoff", async () => {
  const { ai, dom, sandbox } = loadAI("es");
  sandbox.StudyAcademy = { stage() {} };
  sandbox.StudyMachines = () => ({ handsOn: () => null });
  vm.runInContext(read("core/web/portable/modules.js"), sandbox);
  const mod = sandbox.StudyModules({
    el: dom.el,
    icon: () => dom.el("span", "ic"),
    btn: dom.btn,
    box: dom.box,
    row: dom.row,
    ai,
    p: x => dom.el("p", "", x),
    info: dom.info,
    detail: (l, ...c) => dom.el("details", "", dom.el("summary", "", l), ...c),
    select: dom.select,
    input: dom.input,
    t: (en, es) => es,
    excerpt: () => null,
    copyBox: x => dom.el("pre", "", x),
    kicker: x => dom.el("div", "", x),
    ring: () => dom.el("div", "ring"),
    refresh() {},
  });
  const draft = {
    id: "docker-es",
    title: "Docker",
    lang: "es",
    labs: [],
    units: [{
      id: "u1",
      title: "Compose",
      rev: 1,
      hidden: false,
      required: true,
      minutes: 10,
      theory: { text: "", origin: "source", source: "s1", sources: [] },
      examples: [],
      alternatives: [],
      nuances: [],
      conflicts: [{
        id: "c1",
        choice: "",
        a: { text: "Usa docker compose up", source: "s1" },
        b: { text: "Usa docker-compose up", source: "s2" },
      }],
      gaps: [{ kind: "theory", blocking: true, accepted: false }],
      matrix: [
        { source: "s1", total: 0.9, role: "canonical", reasons: [["kind", "official"], ["date", "2025"]] },
        { source: "s2", total: 0.3, role: "alt", reasons: [["kind", "notes"], ["old", "docker-compose → docker compose"]] },
      ],
      duplicates: 0,
      cards: [],
    }],
    review: {
      sources: {
        s1: { title: "Docker Docs", kind: "official", date: "2025" },
        s2: { title: "Apuntes viejos", kind: "notes", date: "" },
      },
      decisions: { kinds: {}, dates: {} },
      blockers: [{ unit: "u1", kind: "conflict", id: "c1" }, { unit: "u1", kind: "gap", id: "theory" }],
      weak: [],
      update: false,
      included: false,
    },
  };
  draft.plan = { parts: ["exercises", "examples"] };
  draft.review.missing = { u1: ["labs", "cards", "theory"] };
  const node = mod.review(draft, Object.assign(async () => true, { token: "tk-1", apply: async () => {} }), false);
  assert.ok(dom.byId.get("fill-labs").checked);
  assert.ok(!dom.byId.get("fill-cards").checked);
  assert.ok(dom.byId.get("fill-examples").disabled);
  const txt = node.textContent;
  assert.match(txt, /Documentación oficial/);
  assert.match(txt, /2025/);
  assert.match(txt, /Sin fecha/);
  assert.match(txt, /La opción A viene de documentación oficial/);
  assert.match(txt, /Copiar duda para una IA gratuita/);
  assert.match(txt, /Completar capítulo/);
  assert.match(txt, /Editar el texto aquí/);
  const copyBtn = node.querySelectorAll("button").find(b => b.textContent.includes("Copiar duda para una IA gratuita"));
  assert.ok(copyBtn);
  await copyBtn.onclick();
  assert.match(sandbox._copied, /docker compose up/);
  assert.match(sandbox._copied, /docker-compose up/);
  assert.match(sandbox._copied, /Docker Docs/);
});

test("StudyMachines.handsOn offers Connect or paper when no machine is connected", () => {
  const { dom, sandbox } = loadAI("es");
  vm.runInContext(read("core/web/portable/machines.js"), sandbox);
  const shown = [];
  const machines = sandbox.StudyMachines(
    {
      el: dom.el, btn: dom.btn, box: dom.box, row: dom.row, p: x => dom.el("p", "", x),
      info: dom.info, detail: (l, ...c) => dom.el("details", "", dom.el("summary", "", l), ...c),
      select: dom.select, input: dom.input, t: (en, es) => es, copyBox: x => dom.el("pre", "", x),
      state: () => ({}), page: () => "mock", show: v => shown.push(v), refresh() {}, save() {},
    },
    {
      env: () => ({ machine: null, config: { mode: "theory", caps: [] }, canConnect: true }),
      load: async () => null,
      api: async () => ({}),
      labs: () => [{ id: "l1", title: "Lab 1", minutes: 10, checks: [{ type: "file", label: "Existe" }] }],
      stateOf: () => ({ state: "ready", missing: [] }),
      solve() {}, results: () => dom.el("div"), rich: x => dom.el("p", "", x),
      pill: x => dom.el("span", "", x), CAPS: {}, many: (n, a) => n + " " + a,
      manual: () => dom.el("div"), done: () => false, open() {},
    }
  );
  const card = machines.handsOn(() => {});
  assert.ok(card);
  assert.equal(card.id, "hands-on-no-machine");
  assert.match(card.textContent, /Conectar una máquina/);
  assert.match(card.textContent, /Hacer ejercicios en papel/);
  card.querySelectorAll("button").find(b => b.textContent.includes("Hacer ejercicios en papel")).onclick();
  assert.deepEqual(shown, ["labs"]);
});

test("StudyMachines preserves deviceCard and gearForm status after act()", async () => {
  const { dom, sandbox } = loadAI("es");
  const view = dom.el("div", "");
  sandbox.fetch = async (url, opts) => {
    const body = opts?.body ? JSON.parse(opts.body) : null;
    if (url === "/api/machines") {
      return { ok: true, status: 200, json: async () => ({ machines: [], key: "", command: "", bundled: false, plan: [], catalogue: { software: [], groups: [], systems: [] }, proxmox: null }) };
    }
    if (url === "/api/devices" && !body) {
      return {
        ok: true, status: 200,
        json: async () => ({
          devices: [{ id: "dev1", platform: "fortios", name: "FW Lab", host: "192.0.2.10", port: 22, user: "ro", seen: true, fingerprint: "SHA256:abc" }],
          catalogue: { groups: ["firewall"], platforms: [{ id: "fortios", group: "firewall", name: "FortiGate", reach: "ssh", port: 22, user: "ro" }] },
        }),
      };
    }
    if (url === "/api/devices" && body?.action === "test") {
      return { ok: true, status: 200, json: async () => ({ ok: true }) };
    }
    if (url === "/api/devices" && body?.action === "scan") {
      return { ok: false, status: 500, json: async () => ({ error: "machine-unreachable" }) };
    }
    return { ok: true, status: 200, json: async () => ({}) };
  };
  vm.runInContext(read("core/web/portable/machines.js"), sandbox);
  const machines = sandbox.StudyMachines(
    {
      el: dom.el, btn: dom.btn, box: dom.box, row: dom.row, p: x => dom.el("p", "", x),
      info: dom.info, detail: (l, ...c) => dom.el("details", "", dom.el("summary", "", l), ...c),
      select: dom.select, input: dom.input, t: (en, es) => es, copyBox: x => dom.el("pre", "", x),
      state: () => ({}), page: () => "target", view, show(p) { if (p === "target") { view.replaceChildren(); machines.targetView(); } },
      refresh() { view.replaceChildren(); machines.targetView(); }, save() {},
    },
    {
      env: () => ({ machine: null, config: { mode: "theory", caps: [], devices: {} }, canConnect: true }),
      load: async () => null,
      api: async () => ({}),
      labs: () => [],
      stateOf: () => ({ state: "ready", missing: [] }),
      solve() {}, results: () => dom.el("div"), rich: x => dom.el("p", "", x),
      pill: x => dom.el("span", "", x), CAPS: {}, many: (n, a) => n + " " + a,
      manual: () => dom.el("div"), done: () => false, open() {},
    }
  );
  machines.targetView();
  await new Promise(r => setTimeout(r, 25));
  assert.match(view.textContent, /FW Lab/);
  const testBtn = view.querySelectorAll("button").find(b => b.textContent === "Probar");
  assert.ok(testBtn);
  testBtn.onclick();
  await new Promise(r => setTimeout(r, 25));
  assert.match(view.textContent, /Funciona\./);

  const fwTile = view.querySelectorAll("button").find(b => b.dataset.gear === "firewall");
  assert.ok(fwTile);
  fwTile.onclick();
  const scanBtn = dom.byId.get("gear-scan");
  assert.ok(scanBtn);
  scanBtn.onclick();
  await new Promise(r => setTimeout(r, 25));
  assert.match(view.textContent, /No responde\./);
});

test("modules.js offers paper and connect-machine exits in variant, unavailable, and ready-without-machine states", () => {
  const mod = read("core/web/portable/modules.js");
  assert.match(mod, /Hacerlo en papel aquí/);
  assert.match(mod, /function paperBox\(l, redraw\)/);
  assert.match(mod, /else if \(at\.state === "variant"\) \{/);
  assert.match(mod, /const byHand = \["ssh", "vm", "container"\]\.includes\(env\?\.config\?\.mode\) && !!env\?\.config\?\.configured && !env\?\.machine;/);
  assert.match(mod, /else if \(l\.checks\.some\(c => c\.type !== "manual"\) && noMachine\)/);
  assert.match(mod, /t\("On paper", "En papel"\)/);
});

test("StudyFinder empty results offer single words, Search in English, and Retry", async () => {
  const dom = makeDom();
  const seenLangs = [];
  const sandbox = { document: dom.doc, setTimeout, globalThis: null, TypeError };
  sandbox.globalThis = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(read("core/web/finder.js"), sandbox);
  const finder = sandbox.StudyFinder({
    el: dom.el, btn: dom.btn, row: dom.row, info: dom.info, input: dom.input,
    t: (en, es) => es, lang: () => "es",
    api: async (action, body) => {
      if (action === "found") return { job: null };
      seenLangs.push([body.text, body.lang]);
      return { results: [], failed: ["PeerTube"] };
    },
    done: async () => {},
  });
  const flat = finder.view("kubernetes despliegue", true, { flat: true });
  const form = flat.querySelectorAll("form")[0];
  form.onsubmit({ preventDefault() {} });
  await new Promise(r => setTimeout(r, 20));
  assert.match(flat.textContent, /Prueba con una sola palabra/);
  assert.match(flat.textContent, /Buscar en inglés/);
  assert.match(flat.textContent, /Reintentar búsqueda/);
  const enBtn = flat.querySelectorAll("button").find(b => b.textContent === "Buscar en inglés");
  enBtn.onclick();
  await new Promise(r => setTimeout(r, 20));
  assert.equal(seenLangs.at(-1)[1], "en");
});

test("StudyModules.review shows See all chapters when pending filter is empty on small course", () => {
  const { dom, sandbox } = loadAI("es");
  sandbox.StudyAcademy = { stage() {} };
  sandbox.StudyMachines = () => ({ handsOn: () => null });
  vm.runInContext(read("core/web/portable/modules.js"), sandbox);
  const mod = sandbox.StudyModules({
    el: dom.el, icon: () => dom.el("span", "ic"), btn: dom.btn, box: dom.box, row: dom.row,
    p: x => dom.el("p", "", x), info: dom.info, detail: (l, ...c) => dom.el("details", "", dom.el("summary", "", l), ...c),
    select: dom.select, input: dom.input, t: (en, es) => es, excerpt: () => null, copyBox: x => dom.el("pre", "", x),
    kicker: x => dom.el("div", "", x), ring: () => dom.el("div", "ring"), refresh() {},
  });
  const draft = {
    id: "small", title: "Small", lang: "es", labs: [],
    units: [{ id: "u1", title: "Intro", rev: 1, hidden: false, required: true, minutes: 5,
      theory: { text: "Texto", origin: "source", source: "s1", sources: [] }, examples: [], alternatives: [], nuances: [], conflicts: [], gaps: [], matrix: [], duplicates: 0, cards: [] }],
    review: { sources: { s1: { title: "Manual", kind: "official", date: "2025" } }, decisions: { kinds: {}, dates: {} }, blockers: [], weak: [], update: false, included: false },
  };
  const node = mod.review(draft, Object.assign(async () => true, { token: "t-small-empty", apply: async () => {} }), false);
  const pendChip = node.querySelectorAll("button").find(b => b.dataset.keep === "rv-scope:pending");
  pendChip.onclick();
  assert.match(node.textContent, /Ver todos los capítulos/);
});

test("StudyUpdates and StudyBackup provide actionable exits on 403 and nogit", async () => {
  const dom = makeDom();
  const refused = async () => ({ ok: false, status: 403, json: async () => ({ error: "Login required" }) });
  const ctxU = { window: {}, console, fetch: refused, AbortSignal, setTimeout, clearTimeout, document: dom.doc };
  ctxU.globalThis = ctxU;
  vm.createContext(ctxU);
  vm.runInContext(read("core/web/portable/updates.js"), ctxU);
  const drawU = ctxU.window.StudyUpdates({
    el: dom.el, btn: dom.btn, box: dom.box, row: dom.row, p: x => dom.el("p", "", x), info: dom.info,
    t: (en, es) => es, copyBox: x => dom.el("pre", "", x), show() {}, page: () => "updates",
  });
  drawU();
  await new Promise(r => setTimeout(r, 10));
  const uOut = drawU().map(n => n.textContent).join(" ");
  assert.match(uOut, /git pull/);
  assert.match(uOut, /STUDY_API_TOKEN/);
  assert.match(uOut, /Volver a la academia/);

  const ctxB = { window: {}, console, fetch: async () => ({ ok: true, status: 200, json: async () => ({ available: false }) }), AbortSignal, setTimeout, clearTimeout, document: dom.doc };
  ctxB.globalThis = ctxB;
  vm.createContext(ctxB);
  vm.runInContext(read("core/web/portable/backup.js"), ctxB);
  const drawB = ctxB.window.StudyBackup({
    el: dom.el, btn: dom.btn, box: dom.box, row: dom.row, p: x => dom.el("p", "", x), info: dom.info,
    detail: (l, ...c) => dom.el("details", "", dom.el("summary", "", l), ...c), input: dom.input,
    t: (en, es) => es, copyBox: x => dom.el("pre", "", x), view: dom.el("div"), show() {}, page: () => "backup", reload: async () => {},
  });
  drawB();
  await new Promise(r => setTimeout(r, 10));
  const bOut = drawB().map(n => n.textContent).join(" ");
  assert.match(bOut, /apt install git/);
  assert.match(bOut, /Reintentar/);
  assert.match(bOut, /Volver a la academia/);
});

test("StudySurvey.report timing offers actions for past date and no-date/no-minutes", () => {
  const dom = makeDom();
  const sandbox = { window: {}, document: dom.doc, StudyAcademy: { iso: () => "2026-12-27" } };
  sandbox.window = sandbox;
  sandbox.globalThis = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(read("core/web/survey.js"), sandbox);
  const survey = sandbox.StudySurvey({
    el: dom.el, btn: dom.btn, row: dom.row, info: dom.info, box: dom.box,
    head: x => dom.el("h2", "", x), icon: () => dom.el("span", "ic"),
    t: (en, es) => es, lang: () => "es", catalog: () => ({ ai: "offline", transcribe: false }),
  });
  const mkDraft = plan => ({
    plan,
    inventory: { files: 1, reasons: {}, problems: [] },
    report: {
      chapters: 1, sources: 1, language: "es", conflicts: 0, extra: 0,
      alone: [{ id: "theory", n: 1, total: 1 }, { id: "examples", n: 0, total: 1 }, { id: "practice", n: 0, total: 1 }, { id: "assessment", n: 0, total: 1 }, { id: "compared", n: 0, total: 1 }],
      ai: [], missing: [], sample: null,
      outline: [{ id: "u1", title: "Intro", required: true, reading: 30, minutes: { summary: 0, examples: 0, videos: 0, exercises: 0, tries: 0, tests: 0 }, has: { summary: 0, examples: 0, videos: 0, exercises: 0, tests: 0 } }],
    },
  });
  const edited = [];
  const past = survey.report(mkDraft({ ...sandbox.StudySurvey.DEFAULTS, date: "2026-12-01", minutes: 30 }), { edit: patch => edited.push(patch), keep() {}, next() {}, busy: false });
  assert.match(past.textContent, /Quitar la fecha/);
  past.querySelectorAll("button").find(b => b.textContent === "Quitar la fecha").onclick();
  assert.deepEqual(JSON.parse(JSON.stringify(edited[0])), { date: null });

  const open = survey.report(mkDraft({ ...sandbox.StudySurvey.DEFAULTS, date: null, minutes: null }), { edit: patch => edited.push(patch), keep() {}, next() {}, busy: false });
  assert.match(open.textContent, /Probar 30 min al día/);
});

test("StudyPWA insecure context offers copy current address and login distinguishes errors", () => {
  const dom = makeDom();
  const bar = dom.el("div", "");
  const head = dom.el("head", "");
  dom.doc.head = head;
  dom.doc.querySelector = () => null;
  const ctx = {
    window: { isSecureContext: false, addEventListener() {}, StudyAcademy: { icon: () => null } },
    document: dom.doc,
    location: { pathname: "/portable/index.html", search: "", href: "http://192.0.2.1/portable/index.html", origin: "http://192.0.2.1" },
    navigator: { userAgent: "Mozilla/5.0" },
    StudyFlow: { copy: async () => true },
    URLSearchParams,
    matchMedia: () => ({ matches: false }),
  };
  ctx.window.window = ctx.window;
  vm.createContext(ctx);
  vm.runInContext(read("core/web/portable/pwa.js"), ctx);
  ctx.window.StudyPWA.mount({ id: "", catalog: { courses: [] }, lang: "es", bar, color: "#0d0e11" });
  assert.match(bar.textContent, /Copiar dirección actual/);
  assert.match(bar.textContent, /https:\/\//);

  // The shared edition has its own door, kept apart where this file is written.
  const loginHtml = read(fs.existsSync(path.join(ROOT, "distribution/login.html")) ? "distribution/login.html" : "core/web/login.html");
  assert.match(loginHtml, /r\.status===401/);
  assert.match(loginHtml, /La clave no es correcta/);
  assert.match(loginHtml, /STUDY_AUTO_KEY=1/);
  assert.match(loginHtml, /No se llega al servidor de Study Lab/);
});

test("freeId stays within 40 characters and avoids trailing hyphen before suffix", () => {
  const src = read("core/web/portable/app.js");
  const freeMatch = src.match(/function freeId\(name\) \{[\s\S]*?\n\}/);
  const slugMatch = src.match(/function slugifyFolder\(name\) \{[\s\S]*?\n\}/);
  assert.ok(freeMatch && slugMatch, "Expected freeId and slugifyFolder in portable/app.js");
  const longBase = "a".repeat(40);
  const hyphBase = "b".repeat(37) + "-xy";
  const catalog = { courses: [{ id: longBase }, { id: hyphBase }, { id: "b".repeat(37) + "-2" }], aside: [] };
  const ctx = { catalog };
  vm.createContext(ctx);
  vm.runInContext(slugMatch[0] + "\n" + freeMatch[0], ctx);
  const r1 = ctx.freeId(longBase);
  assert.ok(r1.length <= 40, `Expected <= 40 chars, got ${r1.length}: ${r1}`);
  assert.match(r1, /^[a-z0-9][a-z0-9-]{0,39}$/);
  assert.equal(r1, "a".repeat(38) + "-2");
  const r2 = ctx.freeId("b".repeat(37) + "---");
  assert.ok(r2.length <= 40);
  assert.match(r2, /^[a-z0-9][a-z0-9-]{0,39}$/);
  const r3 = ctx.freeId(hyphBase);
  assert.equal(r3, "b".repeat(37) + "-3");
  assert.ok(r3.length <= 40);
  assert.match(r3, /^[a-z0-9][a-z0-9-]{0,39}$/);
  assert.ok(!/--/.test(r3), `Unexpected double hyphen in ${r3}`);
});

test("a course opens when there is no room to rename its old safety copies", () => {
  const old = JSON.stringify([{ state: { notes: "x" } }]);
  const store = new Map([["study-v1:demo", '{"notes":"x"}'], ["study-v1:demo-sync", '{"dirty":true}'], ["study-v1:demo-backup", old]]);
  const sum = () => [...store].reduce((n, [k, v]) => n + k.length + v.length, 0), room = sum() + 5;
  let full = (k, v) => sum() + k.length + v.length > room && k.endsWith(":backup");
  const ctx = { addEventListener() {}, matchMedia: () => ({ addEventListener() {} }), localStorage: {
    getItem: k => store.get(k) ?? null, removeItem: k => store.delete(k),
    setItem(k, v) { if (full(k, String(v))) throw Error("QuotaExceededError"); store.set(k, v); } } };
  ctx.window = ctx;
  vm.runInNewContext(read("core/web/academy.js"), ctx);
  assert.equal(ctx.StudyAcademy.progressKey("demo"), "study-v1:demo");
  assert.equal(store.get("study-v1:demo:sync"), '{"dirty":true}');
  assert.equal(store.get("study-v1:demo:backup"), old, "it fits once the old name is gone");
  store.delete("study-v1:demo:backup");
  store.set("study-v1:demo-backup", old);
  full = k => k.endsWith(":backup");
  ctx.StudyAcademy.progressKey("demo");
  assert.equal(store.get("study-v1:demo-backup"), old, "nothing is lost");
  full = () => false;
  ctx.StudyAcademy.progressKey("demo");
  assert.equal(store.get("study-v1:demo:backup"), old);
  assert.equal(store.has("study-v1:demo-backup"), false);
  // Unsent work is different: it must never be skipped in silence.
  store.set("study-v1:two-sync", '{"dirty":true}');
  full = k => k.endsWith(":sync");
  assert.throws(() => ctx.StudyAcademy.progressKey("two"));
});

test("StudyAcademy.forgetCourseStorage clears only the deleted course keys", () => {
  const dom = makeDom();
  const store = new Map([
    ["study-v1:demo", '{"notes":"x"}'],
    ["study-v1:demo-sync", '{"dirty":true}'],
    ["study-v1:demo-backup", "[]"],
    ["study-v1:demo:pending", "1"],
    ["study-v1:demo-pending", '{"notes":"separate"}'],
    ["study-clock:demo", "{}"],
    ["cover:demo", '{"short":"Demo"}'],
    ["study-download:demo", "{}"],
    ["study-active-course", "demo"],
    ["study-glance", JSON.stringify({ demo: { id: "demo" }, openshift: { id: "openshift" } })],
    ["study-v1:openshift", '{"notes":"keep"}'],
    ["cover:openshift", '{"short":"OCP"}'],
  ]);
  const cleared = [];
  const localStorage = {
    getItem: k => store.has(k) ? store.get(k) : null,
    setItem: (k, v) => store.set(k, String(v)),
    removeItem: k => store.delete(k),
  };
  const ctx = {
    window: {},
    document: dom.doc,
    localStorage,
    StudyIcons: {},
    StudyPWA: { clear: async cid => { cleared.push(cid); } },
    CSS: { escape: x => x },
    matchMedia: () => ({ matches: false, addEventListener() {} }),
    addEventListener() {},
    requestAnimationFrame: fn => fn(),
  };
  ctx.window = ctx;
  ctx.globalThis = ctx;
  vm.createContext(ctx);
  vm.runInContext(read("core/web/academy.js"), ctx);
  const key = ctx.StudyAcademy.progressKey("demo");
  assert.equal(store.get(key + ":sync"), '{"dirty":true}');
  assert.equal(store.get(key + ":backup"), "[]");
  store.set(key + "-sync", '{"notes":"sibling sync"}');
  store.set(key + "-backup", '{"notes":"sibling backup"}');
  ctx.StudyAcademy.forgetCourseStorage("demo");
  assert.equal(store.get(key + "-pending"), '{"notes":"separate"}');
  assert.equal(store.get(key + "-sync"), '{"notes":"sibling sync"}');
  assert.equal(store.get(key + "-backup"), '{"notes":"sibling backup"}');
  for (const k of ["study-v1:demo", "study-v1:demo:pending", "study-v1:demo:sync", "study-v1:demo:backup", "study-clock:demo", "cover:demo", "study-download:demo", "study-active-course"]) {
    assert.equal(store.has(k), false, `Expected ${k} to be removed`);
  }
  assert.equal(store.get("study-v1:openshift"), '{"notes":"keep"}');
  assert.equal(store.get("cover:openshift"), '{"short":"OCP"}');
  assert.deepEqual(JSON.parse(store.get("study-glance")), { openshift: { id: "openshift" } });
  assert.deepEqual(cleared, ["demo"]);
});

test("deleting a course removes an older backup even when its text differs", () => {
  const dom = makeDom();
  const oldBackup = '[\n  {"state": {"notes": "old"}}\n]';
  const store = new Map([
    ["study-v1:gone", '{"notes":"current"}'],
    ["study-v1:gone:backup", JSON.stringify([{ state: { notes: "new" } }])],
    ["study-v1:gone-backup", oldBackup],
    ["study-v1:gone-sync", '{ "dirty": true, "base": "h" }'],
    ["study-v1:gone-backup-course", '{"notes":"other course"}'],
  ]);
  const localStorage = {
    getItem: k => store.has(k) ? store.get(k) : null,
    setItem: (k, v) => store.set(k, String(v)),
    removeItem: k => store.delete(k),
  };
  const ctx = {
    window: {}, document: dom.doc, localStorage, StudyIcons: {},
    CSS: { escape: x => x }, matchMedia: () => ({ matches: false, addEventListener() {} }),
    addEventListener() {}, requestAnimationFrame: fn => fn(),
  };
  ctx.window = ctx;
  ctx.globalThis = ctx;
  vm.createContext(ctx);
  vm.runInContext(read("core/web/academy.js"), ctx);
  ctx.StudyAcademy.forgetCourseStorage("gone");
  assert.equal(store.has("study-v1:gone"), false);
  assert.equal(store.has("study-v1:gone:backup"), false);
  assert.equal(store.has("study-v1:gone-backup"), false);
  assert.equal(store.has("study-v1:gone-sync"), false);
  assert.equal(store.get("study-v1:gone-backup-course"), '{"notes":"other course"}');
  ctx.StudyAcademy.progressKey("gone");
  assert.equal(store.get("study-v1:gone:backup") ?? null, null);
  assert.equal(store.get("study-v1:gone-backup") ?? null, null);
});

test("an ungraded mock keeps the last score, and a rejected check leaves a manual path",async()=>{
  const dom=makeDom(), view=dom.el("div",""), shown=[], saved=[];
  const exam={items:["one"],answers:{0:"unsure"},finished:true,results:[{verdict:"unsure",reason:"Check"}]};
  const state={score:"80%",exam};
  const source=read("core/web/portable/app.js").match(/function mock\(\) \{[\s\S]*?\n\}/)[0];
  const ctx={...dom,view,state,id:"demo",page:"mock",cards:[{key:"one",question:"Task",answer:"Answer"}],exercises:[],
    catalog:{ai:"api"},t:en=>en,head:dom.info,p:dom.info,isTemplateQ:()=>false,save:()=>saved.push(state.score),
    StudyGrade:require("../core/web/grade"),StudyAcademy:{said:dom.info,solution:x=>x,ticks:x=>[x],points:()=>0,askGrade:async()=>{throw Error("offline");}},
    show:page=>shown.push(page),grade:()=>assert.fail("unsure was counted")};
  vm.createContext(ctx);
  vm.runInContext(source,ctx);
  ctx.mock();
  await new Promise(resolve=>setImmediate(resolve));
  assert.deepEqual(shown,["mock"]);
  view.replaceChildren();
  ctx.mock();
  assert.match(view.textContent,/Copy for a free AI/);
  const finish=view.querySelectorAll("button").find(b=>b.textContent==="Close without a score");
  assert.ok(!finish.disabled);
  finish.onclick();
  assert.equal(saved.at(-1),"80%");
  assert.equal(state.exam,undefined);
  assert.equal(shown.at(-1),"plan");
});

test("the speed round accepts a check submitted before the deadline",{skip:!fs.existsSync(path.join(ROOT,"core/web/app.js")) && "Only in the full edition"},async()=>{
  let now=1, submit, reply;
  const r={deadline:2,items:[{id:"one",answer:"ls"}],i:0,typed:"dir",hits:0,unsure:0};
  const noop=()=>{};
  const ctx={Date:{now:()=>now},coach:{round:r},S:{drills:{}},CATALOG:{ai:"api"},currentCourseId:"demo",
    h:(tag,attrs)=>{ if(tag==="form") submit=attrs.onsubmit; return {}; },
    save:noop,render:noop,document:{getElementById:noop},fmtClock:noop,tt:en=>en,contextualTutor:noop,
    StudyFlow:{live:()=>false},StudyLanguage:{current:()=>"en"},StudyGrade:{grade:()=>({verdict:"unsure"})},
    StudyAcademy:{given:noop,terminal:noop,askGrade:()=>new Promise(resolve=>{reply=resolve;})}};
  vm.runInNewContext(read("core/web/app.js").match(/function drillPanel\(r\) \{[\s\S]*?\n\}/)[0],ctx);
  ctx.drillPanel(r);
  const request=submit({type:"submit",preventDefault:noop});
  now=3;
  ctx.drillPanel(r);
  assert.ok(!r.recorded);
  reply([{verdict:"right"}]);
  await request;
  ctx.drillPanel(r);
  assert.equal(ctx.S.drills.one.tries,1);
  assert.equal(ctx.S.speedrun.best,1);
});

test("VM checks explain SSH errors and empty results", {skip:!fs.existsSync(path.join(ROOT,"core/web/app.js"))}, async()=>{
  const dom=makeDom();
  let reply,graded;
  const ctx={apiOnline:true,lab:{data:{chosen:true}},tt:en=>en,uiText:x=>x,apiUrl:x=>x,
    apiPost:async()=>reply,h:(tag,attrs,...kids)=>Object.assign(dom.el(tag,"",...kids),attrs)};
  vm.runInNewContext(read("core/web/app.js").match(/function vmCheckError[\s\S]*?function checkButton[\s\S]*?\n\}/)[0],ctx);
  const {btn,out}=ctx.checkButton("lab","demo",ok=>{graded=ok;});
  for (const [result,expected] of [[{reason:"login"},/SSH user/],[{reason:"sudo"},/sudo/],
    [{output:null},/no details/],[{ok:true,output:"OK"},/PASS/]]) {
    reply={ok:false,target:"study@lab",...result};
    await btn.onclick();
    assert.match(out.textContent,expected);
    assert.doesNotMatch(out.textContent,/null|undefined/);
    assert.equal(graded,reply.reason ? undefined : reply.ok);
  }
});

test("a failed VM recheck warns before reusing an earlier result",{skip:!fs.existsSync(path.join(ROOT,"core/web/app.js")) && "Only in the full edition"},async()=>{
  const run={start:Date.now(),ticked:{one:true}}, state={running:run};
  const buttons={},alerts=[],noop=()=>{};
  const ctx={apiOnline:true,mState:()=>state,apiPost:async()=>{throw Error("offline");},apiUrl:noop,
    tt:en=>en,render:noop,save:noop,fmtClock:noop,labStrip:noop,rebootChecklist:noop,
    checkButton:()=>({}),cmdBox:noop,weakAdd:noop,h:(tag,attrs,...children)=>{
      if(tag==="button") buttons[children[0]]=attrs;
      if(attrs.role==="alert") alerts.push(children.join(""));
      return attrs;
    }};
  vm.runInNewContext(read("core/web/app.js").match(/const pendingMocks =[\s\S]*?function mockRun\(m\) \{[\s\S]*?\n\}/)[0],ctx);
  const mock={minutes:1,tasks:[{id:"one",points:1}]};
  ctx.mockRun(mock);
  const check=buttons["Check all on VM"].onclick();
  ctx.mockRun(mock);
  assert.equal(buttons["Finish and save score"].disabled,true);
  await check;
  ctx.mockRun(mock);
  assert.equal(run.ticked.one,true);
  assert.match(alerts[0],/earlier results.*one/);
  ctx.apiPost=async()=>({ok:false,reason:"login",exit:255});
  await buttons["Check all on VM"].onclick();
  assert.equal(run.ticked.one,true);
  ctx.apiPost=async()=>({ok:false});
  await buttons["Check all on VM"].onclick();
  assert.equal(run.ticked.one,false);
  assert.equal(run.stale.length,0);
});

test("practical exams stop when progress changes during preparation", async () => {
  for (const change of ["replace", "exam", "hands"]) {
    const { dom, sandbox, t } = loadAI("es");
    const alerts = [];
    sandbox.confirm = () => true;
    sandbox.window.alert = message => alerts.push(message);
    vm.runInContext(read("core/web/portable/machines.js"), sandbox);
    const original = { score: "82%" };
    let state = original, calls = 0, saves = 0, release;
    const pauseAt = change === "replace" ? 1 : 2;
    const ctx = { ...dom, t, p: dom.info, state: () => state, id: () => "course", page: () => "mock",
      save() { saves++; }, show() {} };
    const hub = {
      env: () => ({ machine: { id: "m", name: "Box" }, selection: { one: "a", two: "b" } }),
      labs: () => ["one", "two"].map(id => ({ id, title: id, minutes: 5,
        checks: [{ type: "file" }], setup: [{ type: "dir", path: "/" + id }] })),
      stateOf: () => ({ state: "ready" }), done: () => false,
      api: async () => {
        if (++calls === pauseAt) await new Promise(resolve => { release = resolve; });
        return { ok: true };
      }
    };
    const card = sandbox.StudyMachines(ctx, hub).handsOn(() => {});
    const start = card.querySelectorAll("button").find(b => b.id === "hands-short");
    const pending = start.onclick();
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(start.disabled, true);
    if (change === "replace") state = { score: "95%" };
    else state[change] = { items: ["other"] };
    const expected = structuredClone(state);
    release();
    await pending;
    assert.equal(calls, pauseAt);
    assert.equal(saves, 0);
    assert.deepEqual(state, expected);
    if (change === "replace") assert.deepEqual(original, { score: "82%" });
    assert.equal(start.disabled, false);
    assert.match(alerts[0], /El progreso ha cambiado/);
  }
});

test("practical exams keep the previous mark when a check is unavailable", async () => {
  const { dom, sandbox, t } = loadAI("es");
  Object.assign(sandbox,{confirm:()=>true,setInterval:()=>0,setTimeout:()=>0});
  vm.runInContext(read("core/web/portable/machines.js"), sandbox);
  const state = {score:"82%",hands:{items:["one"],end:Date.now()+60000,at:"m",selection:{one:"shown"}}};
  const ctx = {...dom,t,state:()=>state,id:()=>"course",page:()=>"mock",save(){},show(){},
    copyBox:dom.info,detail:dom.info,ring:()=>assert.fail("no score expected")};
  const hub = {
    env:()=>({machine:{id:"m",name:"Box"},selection:{one:"shown",two:"other"}}),
    labs:()=>[{id:"one",title:"Test",statement:"Task",tasks:[],checks:[{id:"a"}]}],
    rich:dom.info, results:()=>dom.info(""), many:n=>String(n),
    api:async body=>{
      assert.equal(body.selection,"shown");
      return {result:"incomplete",steps:[{state:"unverified"}]};
    }
  };
  const machines = sandbox.StudyMachines(ctx,hub);
  machines.handsOn(()=>{}).querySelectorAll("button").find(b=>b.id==="hands-finish").onclick();
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(state.score,"82%");
  const report=machines.handsOn(()=>{});
  assert.match(report.textContent,/No se ha guardado nota/);
  report.querySelectorAll("button").find(b=>b.textContent==="Volver a comprobar").onclick();
  assert.equal(state.hands.late,false,"retry before the deadline keeps automatic grading enabled");
  assert.equal(state.hands.results,null);
  state.hands.selection.one="changed";
  const blocked=machines.handsOn(()=>{});
  assert.match(blocked.textContent,/equipos o permisos/);
  assert.ok(blocked.querySelectorAll("button").find(b=>b.id==="hands-finish").disabled);
  state.hands.selection={one:"shown",two:"other"};
  state.hands.items.push("two");
  hub.labs=()=>state.hands.items.map(id=>({id,title:id,statement:id,tasks:[],checks:[{id:"a"},{id:"b"}]}));
  assert.match(machines.handsOn(()=>{}).textContent,/Ha cambiado el curso/);
  delete state.hands.checks; // A different, older exam without a saved checklist.
  hub.api=async body=>({result:"incomplete",steps:body.lab==="one"?[{id:"a",state:"pass"}]:[]});
  machines.handsOn(()=>{}).querySelectorAll("button").find(b=>b.id==="hands-finish").onclick();
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(state.score,"82%");
  assert.match(machines.handsOn(()=>{}).textContent,/No se ha guardado nota/);
  state.hands.results=null;
  hub.labs=()=>state.hands.items.map(id=>({id,title:id,statement:id,tasks:[],checks:[{id:"a"},{id:"b",type:"manual"}]}));
  assert.match(machines.handsOn(()=>{}).textContent,/Ha cambiado el curso/);
  delete state.hands.checks; // New fixture with a manual check.
  hub.api=async()=>({result:"incomplete",steps:[{id:"a",state:"pass"},{id:"b",state:"unverified"}]});
  machines.handsOn(()=>{}).querySelectorAll("button").find(b=>b.id==="hands-finish").onclick();
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(state.score,"100%");
  state.hands.results=null;
  delete state.hands.selection;
  state.hands.end=0;
  state.hands.late=false;
  let prompt="";
  sandbox.confirm=msg=>{prompt=msg;return false;};
  sandbox.setTimeout=f=>f();
  machines.handsOn(()=>{}).querySelectorAll("button").find(b=>b.id==="hands-finish").onclick();
  await new Promise(resolve=>setImmediate(resolve));
  assert.match(prompt,/Box/);
  assert.equal(state.hands.results,null);
});

test("prefixed exercises, repeated keys and cards from two sources count once", () => {
  const js=read("core/web/portable/app.js"), env={};
  vm.runInNewContext(js.match(/const normalizeTextAnswer = .*;/)[0]+"\n"+
    js.match(/function mockPool\(pool\) \{[\s\S]*?\n\}/)[0],env);
  const card={key:"a",question:"Show files",answer:"ls"};
  const exercise={key:"b",question:"Unit · Shell · Show files",task:"Shell · Show files",answer:"ls"};
  const other={key:"c",question:"Another task",answer:"ls"};
  assert.deepEqual(Array.from(env.mockPool([card,{...card,key:"d"},exercise,other,other]),x=>x.key),["a","c"]);
  assert.equal(env.mockPool([card,{key:"e",question:"Unit · Show files",answer:"ls"}]).length,1);
  assert.equal(env.mockPool([{...card,question:"install"},{...exercise,question:"Unit · uninstall",task:"uninstall"}]).length,2);
});

test("an interrupted academy grade survives reopening and cannot clear another writer", async () => {
  const store = new Map(), key = "study-v1:demo";
  const storage = {
    getItem: k => store.get(k) ?? null, setItem: (k,v) => store.set(k,v), removeItem: k => store.delete(k)
  };
  const src = read("core/web/academy.js").replace("theme, setTheme, paintTheme, syncTheme, sidebar,",
    "persistCoverGrade, fetchCourseProgress, theme, setTheme, paintTheme, syncTheme, sidebar,");
  function tab(fetch) {
    const ctx = {localStorage:storage,addEventListener(){},matchMedia:()=>({addEventListener(){}}),fetch};
    ctx.window = ctx;
    vm.runInNewContext(src,ctx);
    return ctx.StudyAcademy;
  }
  for (const conflict of [false,true]) {
    store.clear();
    let finish, ready, posts = 0;
    const started = new Promise(resolve => { ready = resolve; });
    const grade = tab(async (url,opt) => {
      const current = {hash:"original",state:{stats:{},reviews:[]}};
      if (opt.method !== "POST") return {ok:true,json:async()=>current};
      if (++posts === 1 && conflict) return {status:409,json:async()=>({...current,hash:"new"})};
      return new Promise(resolve => { finish = resolve; ready(); });
    }).persistCoverGrade({id:"demo"},{key:"q"},true);
    await started;
    const meta = JSON.parse(store.get(key+":sync"));
    assert.equal(meta.dirty,true);
    assert.equal(meta.base,conflict ? "new" : "original");
    const reopened = await tab().fetchCourseProgress("demo");
    assert.equal(reopened.state.stats.q.level,1);
    if (conflict) store.set(key,JSON.stringify({...reopened.state,notes:"other"}));
    finish({ok:true,json:async()=>({hash:"saved"})});
    await grade;
    assert.equal(JSON.parse(store.get(key+":sync")).dirty,conflict);
  }
});

test("a grade already stored by the other tab is not counted twice", async () => {
  const store = new Map(), key = "study-v1:demo";
  const storage = {
    getItem: k => store.get(k) ?? null, setItem: (k, v) => store.set(k, v), removeItem: k => store.delete(k)
  };
  const src = read("core/web/academy.js").replace("theme, setTheme, paintTheme, syncTheme, sidebar,",
    "persistCoverGrade, fetchCourseProgress, theme, setTheme, paintTheme, syncTheme, sidebar,");
  const reorder = v => Array.isArray(v) ? v.map(reorder)
    : v && typeof v === "object" ? Object.fromEntries(Object.keys(v).sort().reverse().map(k => [k, reorder(v[k])]))
    : v;
  let posts = 0;
  const ctx = { localStorage: storage, addEventListener() {}, matchMedia: () => ({ addEventListener() {} }), fetch: async (url, opt) => {
    if (opt?.method !== "POST") return { ok: true, json: async () => ({ hash: "original", state: { stats: {}, reviews: [] } }) };
    posts++;
    const sent = JSON.parse(opt.body).state;
    return { status: 409, json: async () => ({ hash: "saved", state: reorder(sent) }) };
  } };
  ctx.window = ctx;
  vm.runInNewContext(src, ctx);
  const result = await ctx.StudyAcademy.persistCoverGrade({ id: "demo" }, { key: "q" }, true);
  assert.equal(posts, 1);
  assert.equal(result.level, 1);
  assert.equal(result.savedRemote, true);
  assert.equal(JSON.parse(store.get(key)).stats.q.level, 1);
  const meta = JSON.parse(store.get(key + ":sync"));
  assert.equal(meta.dirty, false);
  assert.equal(meta.base, "saved");
});

test("an exam confirmation names equipment that will only be read", () => {
  const { dom, sandbox, t } = loadAI("es");
  let prompt = "";
  sandbox.confirm = msg => { prompt = msg; return false; };
  vm.runInContext(read("core/web/portable/machines.js"), sandbox);
  const ctx = { ...dom, t, p: dom.info, state: () => ({}), id: () => "course", page: () => "mock", save() {}, show() {} };
  const hub = {
    env: () => ({ machine: { id: "m", name: "Box", host: "192.0.2.10", port: 22 },
      devices: { postgresql: { id: "db", name: "Registros", host: "192.0.2.20", port: 5432 } },
      selection: { one: "a", two: "b" } }),
    labs: () => ["one", "two"].map(id => ({ id, title: id, minutes: 5, checks: [{ id: "q", type: "query", on: "postgresql" }], setup: [] })),
    stateOf: () => ({ state: "ready" }), done: () => false,
  };
  sandbox.StudyMachines(ctx, hub).handsOn(() => {}).querySelectorAll("button").find(b => b.id === "hands-short").onclick();
  assert.match(prompt, /Registros \(192\.0\.2\.20:5432\)/);
  assert.match(prompt, /Solo se consultarán/);
});

test("an exam keeps the check definitions and refuses a rewritten command", async () => {
  const { dom, sandbox, t } = loadAI("es");
  sandbox.confirm = () => true;
  vm.runInContext(read("core/web/portable/machines.js"), sandbox);
  const labs = ["one", "two"].map(id => ({ id, title: id, minutes: 5, checks: [{ id: "a", type: "look", command: "show vlan" }], setup: [] }));
  const state = {};
  const ctx = { ...dom, t, p: dom.info, state: () => state, id: () => "course", page: () => "mock", save() {}, show() {} };
  const hub = {
    env: () => ({ machine: { id: "m", name: "Box", host: "192.0.2.10", port: 22 }, selection: { one: "a", two: "b" }, devices: {} }),
    labs: () => labs,
    stateOf: () => ({ state: "ready" }), done: () => false,
    api: async () => ({ ok: true }),
  };
  const machines = sandbox.StudyMachines(ctx, hub);
  await machines.handsOn(() => {}).querySelector("#hands-short").onclick();
  assert.match(state.hands.checks, /show vlan/);
  labs[0].checks[0] = { ...labs[0].checks[0], command: "show ip route" };
  assert.match(machines.handsOn(() => {}).textContent, /Ha cambiado el curso/);
});

test("an exam does not start or store a missing equipment hash", async () => {
  for (const selection of [{ one: "a" }, { one: "a", two: null }]) {
  const { dom, sandbox, t } = loadAI("es");
  sandbox.confirm = () => { throw Error("should not confirm"); };
  vm.runInContext(read("core/web/portable/machines.js"), sandbox);
  const state = {};
  const ctx = { ...dom, t, p: dom.info, state: () => state, id: () => "course", page: () => "mock", save() {}, show() {} };
  const hub = {
    env: () => ({ machine: { id: "m", name: "Box" }, selection }),
    labs: () => ["one", "two"].map(id => ({ id, title: id, minutes: 5, checks: [{ id: "a", type: "file" }], setup: [] })),
    stateOf: () => ({ state: "ready" }), done: () => false,
  };
  const card = sandbox.StudyMachines(ctx, hub).handsOn(() => {});
  await card.querySelector("#hands-short").onclick();
  assert.equal(state.hands, undefined);
  assert.match(card.textContent, /Recarga y comprueba el destino/);
  }
});

test("an exam grades a dropped hash when nothing was prepared on another device", async () => {
  const { dom, sandbox, t } = loadAI("es");
  sandbox.confirm = () => true;
  sandbox.setInterval = () => 0;
  vm.runInContext(read("core/web/portable/machines.js"), sandbox);
  const sent = [];
  const labs = [
    { id: "one", title: "Uno", statement: "a", tasks: [], checks: [{ id: "a" }], setup: [] },
    { id: "two", title: "Dos", statement: "b", tasks: [], checks: [{ id: "b" }], setup: [] },
  ];
  const state = { hands: { items: ["one", "two"], end: Date.now() + 60000, at: "m", selection: { one: "shown" } } };
  const ctx = { ...dom, t, state: () => state, id: () => "course", page: () => "mock", save() {}, show() {},
    copyBox: dom.info, detail: dom.info, ring: () => null };
  const hub = {
    env: () => ({ machine: { id: "m", name: "Box" }, selection: { one: "shown", two: "live" }, devices: {} }),
    labs: () => labs,
    rich: dom.info, results: () => dom.info(""), many: n => String(n),
    api: async body => { sent.push(body.selection); return { result: "passed", steps: [{ id: body.lab === "one" ? "a" : "b", state: "pass" }] }; },
  };
  const machines = sandbox.StudyMachines(ctx, hub);
  const open = machines.handsOn(() => {});
  assert.equal(open.querySelector("#hands-finish").disabled, false);
  labs[1].setup = [{ type: "table", on: "db" }];
  const blocked = machines.handsOn(() => {});
  assert.equal(blocked.querySelector("#hands-finish").disabled, true);
  assert.match(blocked.textContent, /equipos o permisos/);
  labs[1].setup = [];
  machines.handsOn(() => {}).querySelector("#hands-finish").onclick();
  await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual(sent, ["shown", "live"]);
});

test("a VM check shows concrete output and never the word null", {skip:!fs.existsSync(path.join(ROOT,"core/web/app.js")) && "Only in the full edition"}, async () => {
  const app = read("core/web/app.js");
  const src = app.slice(app.indexOf("function vmCheckError("), app.indexOf("// Keep the command selectable"));
  const textOf = node => {
    if (node == null || typeof node === "boolean") return "";
    if (typeof node !== "object") return String(node);
    return (node.children || []).map(textOf).join("");
  };
  const h = (tag, attrs = {}, ...children) => {
    const node = { tag, attrs, children: children.flat(Infinity), className: attrs.class || "" };
    node.append = (...extra) => node.children.push(...extra);
    node.replaceChildren = (...extra) => { node.children = extra; };
    return node;
  };
  const run = async (response, lang = "es") => {
    const ctx = { apiOnline: true, uiText: s => s, tt: (en, es) => lang === "es" ? es : en, h, apiUrl: p => p, apiPost: async () => response };
    vm.runInNewContext(src, ctx);
    const view = ctx.checkButton("lab", "lab-shared-dir-umask-acl");
    view.btn.textContent = "";
    await view.btn.attrs.onclick();
    return textOf(view.out);
  };
  const empty = await run({ ok: false, output: null, exit: 1 });
  assert.match(empty, /no devolvió detalles/);
  assert.match(empty, /código 1/);
  assert.match(empty, /Compara cada requisito/);
  assert.doesNotMatch(empty, /null/);
  const ssh = await run({ ok: false, output: "", exit: 255 });
  assert.match(ssh, /conexión SSH/);
  assert.doesNotMatch(ssh, /null/);
  const detail = await run({ ok: false, output: "Revisar / Check: umask 0022\nFAIL\n", exit: 1 });
  assert.match(detail, /Revisar: umask 0022/);
  const english = await run({ ok: false, output: "Revisar / Check: a\nRevisar / Check: b\nFAIL", exit: 1 }, "en");
  assert.match(english, /Check: a\nCheck: b\nFAIL/);
  assert.doesNotMatch(english, /Revisar/);
  assert.doesNotMatch(detail, /null|código 1/);
});

test("progress sends notes already stored by another tab and keeps a newer copy after a conflict", {skip:!fs.existsSync(path.join(ROOT,"core/web/app.js")) && "Only in the full edition"}, async () => {
  const app = read("core/web/app.js");
  const src = app.slice(app.indexOf("const storedBase"), app.indexOf("function syncMeta(")) +
    app.slice(app.indexOf("function adoptPersisted("), app.indexOf("async function leave("));
  const store = new Map();
  const ctx = {
    sync: { online: true, busy: false, base: "h0", timer: null },
    S: { notes: "old" },
    localWriteOk: true,
    recallCache: null,
    localStorage: { getItem: k => store.get(k) ?? null, setItem: (k, v) => store.set(k, v) },
    storageKey: suffix => suffix ? "k:" + suffix : "k",
    migrate: s => s,
    apiUrl: u => u,
    setSyncMeta(m) { ctx.meta = m; },
    schedulePush() { ctx.scheduled = true; },
    setSyncDot() {},
    showBanner(m) { ctx.banner = m; },
    render() { ctx.rendered = true; },
    adoptServer(state, hash) { ctx.adopted = { state, hash }; ctx.S = state; store.set("k", JSON.stringify(state)); ctx.localWriteOk = true; },
    uiText: s => s,
  };
  vm.runInNewContext(src, ctx);
  store.set("k", JSON.stringify({ notes: "newer" }));
  ctx.fetch = async (_u, opt) => { ctx.posted = JSON.parse(opt.body).state; return { ok: true, status: 200, json: async () => ({ hash: "h1" }) }; };
  await ctx.pushState();
  assert.equal(ctx.posted.notes, "newer");
  assert.equal(ctx.meta.dirty, false);
  assert.equal(ctx.meta.base, "h1");

  ctx.sync.busy = false;
  ctx.S = { notes: "memory" };
  ctx.localWriteOk = false;
  store.set("k", JSON.stringify({ notes: "older" }));
  ctx.posted = null;
  await ctx.pushState();
  assert.equal(ctx.posted.notes, "memory");

  ctx.sync.busy = false;
  ctx.localWriteOk = true;
  ctx.S = { notes: "sent" };
  store.set("k", JSON.stringify({ notes: "sent" }));
  ctx.fetch = async () => {
    store.set("k", JSON.stringify({ notes: "during" }));
    return { status: 409, ok: false, json: async () => ({ state: { notes: "server" }, hash: "h9" }) };
  };
  await ctx.pushState();
  assert.match(store.get("k:backup"), /during/);
  assert.equal(ctx.adopted.state.notes, "server");

  // An edit of this same tab while the POST travels: nothing is loaded again and the clock goes on.
  ctx.migrate = s => ({ ...s, timer: { running: false } });
  ctx.sync.busy = ctx.rendered = false;
  ctx.S = { notes: "a", timer: { running: true } };
  store.set("k", JSON.stringify(ctx.S));
  ctx.fetch = async () => {
    ctx.S.notes = "b";
    store.set("k", JSON.stringify(ctx.S));
    return { ok: true, status: 200, json: async () => ({ hash: "h10" }) };
  };
  await ctx.pushState();
  assert.equal(ctx.S.timer.running, true);
  assert.equal(ctx.rendered, false);
  assert.equal(ctx.meta.dirty, true);

  // The clock runs in another tab. Its copy is taken once, not sent over and over.
  ctx.sync.busy = false;
  ctx.S = { notes: "b", timer: { running: false } };
  store.set("k", JSON.stringify({ notes: "c", timer: { running: true } }));
  ctx.fetch = async () => ({ ok: true, status: 200, json: async () => ({ hash: "h11" }) });
  await ctx.pushState();
  assert.equal(ctx.S.notes, "c");
  assert.equal(ctx.meta.dirty, false);

  // Without room to save, the older stored copy never replaces this tab nor loops.
  ctx.sync.busy = false;
  ctx.localWriteOk = false;
  ctx.S = { notes: "newest" };
  store.set("k", JSON.stringify({ notes: "older" }));
  await ctx.pushState();
  assert.equal(ctx.S.notes, "newest");
  assert.equal(ctx.meta.dirty, false);
  // On the next visit the older stored copy must not pass for the one the server has.
  const action = require("../core/web/logic.js").syncAction({ state: {}, hash: "h11" }, ctx.meta.base, ctx.meta.dirty);
  assert.equal(action, "adopt");
});

test("once there is room again the stored copy is tied to the server copy it comes from", {skip:!fs.existsSync(path.join(ROOT,"core/web/app.js")) && "Only in the full edition"}, () => {
  const app = read("core/web/app.js");
  const src = app.slice(app.indexOf("function save("), app.indexOf("function schedulePush("));
  const store = new Map();
  let full = true;
  const ctx = {
    S: { time: {}, notes: "new" }, iso: () => "d", schedulePush() {}, showBanner() {},
    storageKey: suffix => suffix ? "k:" + suffix : "k",
    localStorage: { getItem: k => store.get(k) ?? null, setItem(k, v) { if (full && k === "k") throw new Error("quota"); store.set(k, v); } },
  };
  vm.runInNewContext(src + "; sync.online = true; sync.base = 'h1';", ctx);
  ctx.save();
  assert.equal(vm.runInNewContext("storedBase('h1')", ctx), "");
  ctx.setSyncMeta({ base: "", dirty: false });
  full = false;
  ctx.save();
  assert.deepEqual(JSON.parse(store.get("k:sync")), { base: "h1", dirty: true });
});

test("the hint button never cycles into the reference answer", () => {
  const {ai,sandbox} = loadAI("es");
  sandbox.StudyCoach = require("../core/web/coach.js");
  const item = {question:"01 - cheatsheet · p. 3 · Completa: ____: [Concrete deliverable] WHERE: [File paths]",answer:"WHAT"};
  const panel = ai.help(item);
  panel.closest = () => null;
  const hint = panel.querySelector("button");
  for (let i=0; i<4; i++) {
    hint.onclick();
    assert.doesNotMatch(panel.querySelector(".ai-reply").textContent, /WHAT/i);
  }
  assert.ok(hint.disabled);
});
