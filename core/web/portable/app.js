"use strict";
(() => {
const $ = id => document.getElementById(id);
const view = $("view"), params = new URLSearchParams(location.search);
let lang = "en", theme = "light", course, courseMeta = null, id, catalog = { courses: [], lang: "en" }, key, state, cards, exercises, scenarios = [], page = "plan", timer, keyFn = null, epoch = 0;
let sheets = [];
let syncBase = null, syncOnline = false, syncTimer = null, syncBusy = false, syncPending = false, pendingNotice = "";
const createState = {
  loaded: false, loading: false, folders: [], free: [], examples: [], saved: [], folder: "", id: "", idTouched: false,
  title: "", lang: "", lab: "theory", ai: false, transcribe: false,
  step: "material", scan: null, plan: null, stage: "review",
  busy: false, publishing: false, revising: false, error: "", draft: null, token: "", publishedId: "",
  made: "", previous: null,
};
const t = (en, es) => lang === "es" ? es : en;
function el(tag, cls, ...children) {
  const x = document.createElement(tag);
  if (cls) x.className = cls;
  x.append(...children.flat(Infinity).filter(c => c != null && c !== false));
  return x;
}
const svg = (tag, attrs, ...children) => {
  const x = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) x.setAttribute(k, v);
  x.append(...children.filter(Boolean));
  return x;
};
const icon = name => svg("svg", { class: "ic", viewBox: "0 0 24 24", "aria-hidden": "true" }, svg("path", { d: StudyIcons[name] || StudyIcons.spark }));
const row = (...args) => el("div", "row", ...args);
const box = (...args) => el("article", "card", ...args);
const head = text => el("h2", "", text);
const p = text => el("p", "plain", text);
const put = (...rest) => view.append(...rest.flat(Infinity).filter(c => c != null && c !== false));
const info = text => el("small", "muted small", text);
const kicker = text => el("div", "kicker", text);
const detail = (label, ...rest) => el("details", "card", el("summary", "", label), ...rest);
const ring = (n, total) => StudyAcademy.ring(n, total);
function copyBox(text) {
  const b = btn(t("Copy", "Copiar"), async () => {
    try { await navigator.clipboard.writeText(text); b.textContent = t("Copied", "Copiado"); }
    catch { getSelection().selectAllChildren(b.previousSibling); b.textContent = t("Selected", "Seleccionado"); }
  });
  b.className = "copy small";
  // Columns and indentation mean something: those lines scroll sideways instead of breaking.
  const pre = el("pre", /\n[ \t]+\S|\S {2,}\S.*\n|\n.*\S {2,}\S/.test(text) ? "wide" : "", text);
  if (pre.className) pre.tabIndex = 0;
  return el("div", "cmd", pre, b);
}
function btn(label, fn, primary = false, attrs = {}) {
  const x = el("button", primary ? "primary" : "", label);
  x.type = attrs.type || "button";
  if (attrs.id) x.id = attrs.id;
  if (attrs.disabled) x.disabled = true;
  if (attrs.hidden) x.hidden = true;
  if (fn) x.onclick = fn;
  return x;
}
function link(text, href) {
  const a = el("a", "", text);
  a.href = href;
  return a;
}
function select(label, options, value, change, attrs = {}) {
  const x = el("select", "");
  if (attrs.id) x.id = attrs.id;
  if (attrs.disabled) x.disabled = true;
  x.setAttribute("aria-label", label);
  for (const [k, v] of options) x.add(new Option(v, k));
  x.value = value;
  x.onchange = () => change(x.value);
  return x;
}
function input(label, value = "", multiline = false, attrs = {}) {
  const x = el(multiline ? "textarea" : "input", "");
  if (attrs.id) x.id = attrs.id;
  if (attrs.type && !multiline) x.type = attrs.type;
  if (attrs.pattern) x.pattern = attrs.pattern;
  if (attrs.required) x.required = true;
  x.placeholder = label;
  x.setAttribute("aria-label", label);
  x.value = value;
  return x;
}
function read(k) {
  try { return localStorage.getItem(k); } catch { return null; }
}
function write(k, v) {
  try { localStorage.setItem(k, v); }
  catch { $("notice").textContent = t("Browser storage unavailable. Changes may be lost.", "Sin almacenamiento en el navegador. Puedes perder los cambios."); }
}
function isPlainObj(v) {
  return !!v && typeof v === "object" && !Array.isArray(v);
}
function freshState() {
  return { version: 1, kind: "portable", stats: {}, read: {}, notes: "", extra: [], minutes: 25, score: "", scenarios: {}, reviews: [], units: {}, labs: {}, hidden: [], sessions: [], time: {}, timer: { running: false, start: null, acc: 0 } };
}
// The session lengths of older versions. They are kept so those still read this progress. Now each device has its own.
const slot = n => n > 0 && n <= 15 ? 10 : n > 30 ? 45 : 25;
function normalizeState(raw) {
  const src = isPlainObj(raw) ? raw : {};
  const base = { ...freshState(), ...src };
  base.reviews = Array.isArray(src.reviews) ? src.reviews.filter(r => isPlainObj(r) && Number.isFinite(r.start) && Number.isFinite(r.end) && Number.isInteger(r.count) && Number.isInteger(r.correct)).slice(-90) : [];
  base.stats = isPlainObj(src.stats) ? src.stats : {};
  base.read = isPlainObj(src.read) ? src.read : {};
  base.scenarios = isPlainObj(src.scenarios) ? src.scenarios : {};
  base.sessions = Array.isArray(src.sessions) ? src.sessions.filter(x => isPlainObj(x) && /^\d{4}-\d\d-\d\d$/.test(x.date) && Number.isFinite(x.minutes)).slice(-400) : [];
  base.time = isPlainObj(src.time) ? Object.fromEntries(Object.entries(src.time).filter(([d, n]) => /^\d{4}-\d\d-\d\d$/.test(d) && Number.isFinite(n)).slice(-400)) : {};
  base.timer = isPlainObj(src.timer) && Number.isFinite(src.timer.acc) && (!src.timer.running || Number.isFinite(src.timer.start)) ? { running: !!src.timer.running, start: src.timer.start ?? null, acc: src.timer.acc } : { running: false, start: null, acc: 0 };
  for (const k of ["units", "labs"]) base[k] = isPlainObj(src[k]) ? Object.fromEntries(Object.entries(src[k]).filter(([, v]) => isPlainObj(v))) : {};
  base.hidden = Array.isArray(src.hidden) ? src.hidden.filter(x => typeof x === "string").slice(0, 30) : [];
  base.notes = typeof src.notes === "string" ? src.notes : "";
  base.extra = Array.isArray(src.extra) ? src.extra.filter(c => isPlainObj(c) &&
    typeof c.question === "string" && typeof c.answer === "string").slice(-100) : [];
  if (!isPlainObj(src.exam) || !Array.isArray(src.exam.items) || !isPlainObj(src.exam.answers) ||
      !isPlainObj(src.exam.marks) || !Number.isFinite(src.exam.end)) delete base.exam;
  if (!isPlainObj(src.hands) || !Array.isArray(src.hands.items) || !Number.isFinite(src.hands.end)) delete base.hands;
  base.minutes = slot(src.minutes);
  base.score = typeof src.score === "string" ? src.score : "";
  return base;
}
function hasLocalProgress(s) {
  return !!(s.notes || Object.keys(s.stats).length || Object.keys(s.read).length || s.extra.length || s.sessions.length || Object.keys(s.time).length || s.timer.running || s.timer.acc ||
    ["scenarios", "units", "labs"].some(k => Object.keys(s[k]).length));
}
function stableJson(v) {
  if (Array.isArray(v)) return "[" + v.map(stableJson).join(",") + "]";
  if (isPlainObj(v)) return "{" + Object.keys(v).sort().map(k => JSON.stringify(k) + ":" + stableJson(v[k])).join(",") + "}";
  return JSON.stringify(v);
}
const syncKey = () => key + "-sync";
const backupKey = () => key + "-backup";
function backups() {
  const raw = localStorage.getItem(backupKey());
  if (!raw) return [];
  const data = JSON.parse(raw);
  // Old browsers stored just one state, without a timestamp.
  const entries = Array.isArray(data) ? data : [{ at: null, state: data }];
  if (!entries.every(e => isPlainObj(e) && isPlainObj(e.state))) throw Error("Invalid history");
  return entries;
}
function preserveLocal() {
  try {
    const history = backups();
    history.unshift({ at: Date.now(), state });
    localStorage.setItem(backupKey(), JSON.stringify(history.slice(0, 10)));
    return true;
  } catch {
    pendingNotice = t("Backup failed. Local progress kept. Export it from Notebook before reloading.",
      "No se pudo guardar la copia. Conservas el progreso local. Expórtalo desde Cuaderno antes de recargar.");
    $("notice").textContent = pendingNotice;
    return false;
  }
}
function getSyncMeta() {
  try {
    const m = JSON.parse(read(syncKey()) || "{}");
    return isPlainObj(m) ? m : {};
  } catch { return {}; }
}
function setSyncMeta(patch) {
  write(syncKey(), JSON.stringify({ ...getSyncMeta(), ...patch }));
  paintSync();
}
// Same signal as the RHCSA course: where the progress is right now.
function paintSync() {
  const dot = $("sync-dot"), dirty = !!getSyncMeta().dirty;
  const [text, cls, title] = catalog.offline || !syncOnline ? [t("Only here", "Solo aquí"), "off", t("No server now. Progress stays in this browser and is sent later.", "Sin servidor ahora. El progreso queda en este navegador y se envía después.")]
    : dirty ? [t("Saving…", "Guardando…"), "", t("Sending your progress.", "Enviando tu progreso.")] : [t("Synced", "Sincronizado"), "on", t("Progress is saved on the server.", "El progreso está guardado en el servidor.")];
  dot.textContent = text;
  dot.className = "ssh-dot " + cls;
  dot.title = title;
  $("sync-row").hidden = false;
}
const conflictNotice = () => t(
  "Server progress loaded. Recover local changes in Notebook → Local copies.",
  "Se cargó la versión del servidor. Recupera tus cambios en Cuaderno → Copias locales.",
);
// Settings are saved too, but only studying counts as a day of activity.
function save(studied = true) {
  if (studied) state.time[StudyAcademy.iso()] ??= 0;
  write(key, JSON.stringify(state));
  setSyncMeta({ dirty: true });
  if (syncOnline && id) {
    clearTimeout(syncTimer);
    syncTimer = setTimeout(() => { pushProgress(); }, 800);
  }
}
// Before leaving the page, so the academy never shows old figures. Never blocks for long.
async function leave() {
  if (!syncOnline || !id || !state || !getSyncMeta().dirty) return;
  await Promise.race([pushProgress(), new Promise(done => setTimeout(done, 1500))]);
}
async function pushProgress() {
  if (!syncOnline || !id) return false;
  if (syncBusy) {
    syncPending = true;
    return false;
  }
  syncBusy = true;
  clearTimeout(syncTimer);
  const snapshot = JSON.stringify(state);
  const payload = JSON.parse(snapshot);
  const base = syncBase;
  try {
    const r = await fetch(`/api/progress?course=${encodeURIComponent(id)}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ state: payload, base }),
    });
    const j = await r.json().catch(() => null);
    if (r.ok && j) {
      syncBase = j.hash ?? syncBase;
      const stillDirty = JSON.stringify(state) !== snapshot;
      setSyncMeta({ base: syncBase, dirty: stillDirty });
      if (stillDirty) syncPending = true;
      return true;
    }
    if (r.status === 409 && j) {
      if (!preserveLocal()) return false;
      state = normalizeState(j.state);
      syncBase = j.hash ?? null;
      write(key, JSON.stringify(state));
      setSyncMeta({ base: syncBase, dirty: false });
      buildDeck();
      const msg = conflictNotice();
      if (page !== "create") show(page);
      $("notice").textContent = msg;
      return false;
    }
  } catch {}
  finally {
    syncBusy = false;
    if (syncPending && getSyncMeta().dirty) {
      syncPending = false;
      syncTimer = setTimeout(() => { pushProgress(); }, 300);
    }
  }
  return false;
}
async function pullProgress(first = false) {
  try {
    const r = await fetch(`/api/progress?course=${encodeURIComponent(id)}`, { cache: "no-store" });
    if (!r.ok) return false;
    const j = await r.json();
    syncOnline = true;
    const meta = getSyncMeta();
    const prevBase = first ? (meta.base ?? null) : syncBase;
    const dirty = !!meta.dirty;
    const srvHash = j.hash ?? null;
    const srvState = j.state;
    if (srvState == null) {
      syncBase = srvHash;
      if (dirty || hasLocalProgress(state)) {
        await pushProgress();
      } else {
        setSyncMeta({ base: srvHash, dirty: false });
      }
      return false;
    }
    if (srvHash === prevBase) {
      syncBase = srvHash;
      if (dirty) await pushProgress();
      return false;
    }
    if (dirty) {
      const normalizedSrv = normalizeState(srvState);
      if (stableJson(normalizedSrv) === stableJson(state)) {
        syncBase = srvHash;
        setSyncMeta({ base: srvHash, dirty: false });
        return false;
      }
      if (!preserveLocal()) return false;
      state = normalizedSrv;
      syncBase = srvHash;
      write(key, JSON.stringify(state));
      setSyncMeta({ base: srvHash, dirty: false });
      pendingNotice = conflictNotice();
      return true;
    }
    const normalizedSrv = normalizeState(srvState);
    if (prevBase == null && hasLocalProgress(state) && !hasLocalProgress(normalizedSrv)) {
      const merged = { ...normalizedSrv };
      if (state.notes) merged.notes = state.notes;
      if (Object.keys(state.stats).length) merged.stats = state.stats;
      if (Object.keys(state.read).length) merged.read = state.read;
      if (state.extra.length) merged.extra = state.extra;
      if (state.reviews.length) merged.reviews = state.reviews;
      for (const k of ["scenarios", "units", "labs"]) if (Object.keys(state[k]).length) merged[k] = state[k];
      if (state.hidden.length) merged.hidden = state.hidden;
      if (state.sessions.length) merged.sessions = state.sessions;
      if (Object.keys(state.time).length) merged.time = state.time;
      if (state.timer.running || state.timer.acc) merged.timer = state.timer;
      if (state.score) merged.score = state.score;
      merged.minutes = state.minutes;
      state = merged;
      syncBase = srvHash;
      write(key, JSON.stringify(state));
      setSyncMeta({ base: srvHash, dirty: true });
      await pushProgress();
      return true;
    }
    if (prevBase == null && hasLocalProgress(state) && stableJson(state) !== stableJson(normalizedSrv)) {
      if (!preserveLocal()) return false;
      pendingNotice = conflictNotice();
    }
    state = normalizedSrv;
    syncBase = srvHash;
    write(key, JSON.stringify(state));
    setSyncMeta({ base: srvHash, dirty: false });
    return true;
  } catch {
    return false;
  }
}
async function fetchScenarios(cid) {
  try {
    const r = await fetch(`/courses/${encodeURIComponent(cid)}/data/scenarios.json`, { cache: "no-store" });
    if (!r.ok) return [];
    const data = await r.json();
    return Array.isArray(data) ? data.filter(x => isPlainObj(x) && x.title) : [];
  } catch {
    return StudyPWA.request(cid,"scenarios").catch(()=>[]);
  }
}
async function studyRequest(action, opts = {}) {
  let result;
  try { result = await fetch("/api/study", action ? {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ course: id, action, lang, ...opts }), signal: AbortSignal.timeout(120000),
  } : { cache: "no-store" });
  } catch (e) { if (e instanceof TypeError) return StudyPWA.request(id,action,opts); throw e; }
  if (!result.ok) throw Error(`HTTP ${result.status}`);
  return result.json();
}
async function fetchCatalog() {
  try {
    const r = await fetch("/api/courses", { cache: "no-store" });
    if (r.ok) {
      const j = await r.json().catch(()=>({}));
      if (Array.isArray(j?.courses)) {
        catalog = j;
        return catalog;
      }
    }
  } catch (e) {
    if (e instanceof TypeError) {
      const cached = await StudyPWA.catalog();
      if (cached) return catalog = cached;
    }
    throw e;
  }
  const fallback = await studyRequest();
  catalog = { courses: fallback.courses || [], lang: fallback.lang || "en" };
  return catalog;
}
async function fetchCourseOverview(cid) {
  try {
    return await studyRequest("overview");
  } catch {
    const loadJson = async (path, def) => {
      try {
        const r = await fetch(path, { cache: "no-store" });
        if (!r.ok) return def;
        return await r.json();
      } catch { return def; }
    };
    const base = `/courses/${encodeURIComponent(cid)}`;
    const meta = await loadJson(`${base}/course-meta.json`, { id: cid, title: cid, lang: "en", labProvider: "theory" });
    const [lessons, cardsData, objectives, exercisesData] = await Promise.all([
      loadJson(`${base}/data/lessons.json`, []),
      loadJson(`${base}/data/cards.json`, []),
      loadJson(`${base}/data/objectives.json`, []),
      loadJson(`${base}/data/exercises.json`, []),
    ]);
    return {
      title: meta.title || cid,
      lang: meta.lang || "en",
      lab: meta.labProvider || "theory",
      examCode: meta.examCode || "",
      lessons: Array.isArray(lessons) ? lessons : [],
      cards: Array.isArray(cardsData) ? cardsData : [],
      objectives: Array.isArray(objectives) ? objectives : [],
      exercises: Array.isArray(exercisesData) ? exercisesData : [],
      warnings: [],
    };
  }
}
const retry = () => t("Unable to load. Check your connection and sign-in, then retry.", "No se pudo cargar. Comprueba la conexión y la sesión e inténtalo de nuevo.");
const NAV = () => StudyAcademy.nav(course?.units?.length ? {} : { lessons: t("Topics", "Temas") });
const REQUIRED = ["plan", "path", "lessons", "notes", "settings", "help"];
// What this course has. The learner can hide the optional modules in Settings.
function modulesOf() {
  if (!id || !course || courseMeta?.native) return [];
  const has = {
    videos: false, exam: false, path: course.units?.length, lessons: !course.units?.length || course.merged, reference: sheets.length, labs: course.labs?.length,
    scenarios: scenarios.length, practice: exercises.length, target: course.labs?.length, mock: cards.length + exercises.length + (course.labs?.length || 0),
    coverage: course.merged,
  };
  return NAV().filter(([, k]) => !(k in has) || has[k]);
}
const shown = k => modulesOf().some(x => x[1] === k) && (REQUIRED.includes(k) || !state.hidden.includes(k));
// No button when the learner has hidden that page: it would only lead back to Today.
const tutor = (question, label = t("Ask tutor", "Consultar al tutor")) => shown("find") ? btn(label, () => show("find", question)) : null;
function applyTheme(next) {
  theme = next === "dark" ? "dark" : "light";
  document.documentElement.dataset.theme = theme;
}
function initialTheme() {
  const saved = read("study-theme");
  if (saved === "dark" || saved === "light") return saved;
  return "dark";
}
function setMenu(open) {
  document.body.classList.toggle("nav-open", open);
  $("btn-menu").setAttribute("aria-expanded", String(open));
}
function formatSource(hit) {
  const raw = String(hit.source || "");
  if (!raw) return lang === "es" ? "Material del curso" : "Course material";
  let m;
  if ((m = raw.match(/^(rh\d+)\.json#(\d+)$/i)))
    return m[1].toUpperCase() + (lang === "es" ? " · Cap. " : " · Ch. ") + m[2];
  if ((m = raw.match(/^cheats\.json#(.+)$/i)))
    return (lang === "es" ? "Chuleta · " : "Cheat sheet · ") + m[1].replace(/[-_]+/g, " ");
  if (/^recall\.json#/i.test(raw)) return lang === "es" ? "Repaso" : "Recall";
  if (/^scenarios\.json#/i.test(raw)) return lang === "es" ? "Escenario" : "Scenario";
  if ((m = raw.match(/^ex200-objectives\.json#(.+)$/i))) return "EX200 · " + m[1];
  if ((m = raw.match(/^(L\d+-\d+)(?:\.(?:en|es))?\.vtt$/i)))
    return (lang === "es" ? "Vídeo " : "Video ") + m[1];
  const clean = raw.replace(/\.(?:json|md|txt|rst|html?|vtt|srt|pdf)$/i, "").replace(/#.*$/, "");
  return clean.replace(/\s*\/\s*/g, " · ").replace(/[_]+/g, " ").trim() || (lang === "es" ? "Fuente" : "Source");
}
function tokenizeCmd(s) {
  const out = [];
  const rx = /"([^"]*)"|'([^']*)'|(\S+)/g;
  let m;
  while ((m = rx.exec(s))) {
    const tok = m[1] ?? m[2] ?? m[3];
    if (tok.startsWith("--") && tok.includes("=")) {
      const idx = tok.indexOf("=");
      out.push(tok.slice(0, idx), tok.slice(idx + 1));
    } else out.push(tok);
  }
  if (out[0] === "sudo") out.shift();
  return out;
}
function expandShortFlags(tokens) {
  if (!tokens.length || tokens[0] === "tar" || tokens[0] === "find") return tokens;
  const out = [tokens[0]];
  for (let i = 1; i < tokens.length; i++) {
    const tok = tokens[i];
    if (/^-[a-zA-Z]{2,}$/.test(tok)) {
      const next = tokens[i + 1];
      const noArgCmd = tokens[0] === "ls";
      if (noArgCmd || !next || next.startsWith("-")) {
        for (const ch of tok.slice(1)) out.push("-" + ch);
        continue;
      }
    }
    out.push(tok);
  }
  return out;
}
function checkCommand(typed, ref) {
  const a = tokenizeCmd(String(typed || "").trim());
  const b = tokenizeCmd(String(ref || "").trim());
  if (!a.length || !b.length) return false;
  if (a.length === b.length && a.every((v, i) => v === b[i])) return true;
  if (a[0] !== b[0]) return false;
  const ea = expandShortFlags(a), eb = expandShortFlags(b);
  if (ea.length === eb.length && ea.every((v, i) => v === eb[i])) return true;
  const splitParts = arr => {
    const flags = [], rest = [];
    for (let i = 1; i < arr.length; i++) {
      const tok = arr[i];
      if (/^-[a-zA-Z]$/.test(tok) && (!arr[i + 1] || arr[i + 1].startsWith("-"))) flags.push(tok);
      else rest.push(tok);
    }
    return { flags: flags.sort(), rest };
  };
  if (a[0] === "tar") return false;
  const pa = splitParts(ea), pb = splitParts(eb);
  return pa.rest.length === pb.rest.length && pa.rest.every((v, i) => v === pb.rest[i]) &&
    pa.flags.length === pb.flags.length && pa.flags.every((v, i) => v === pb.flags[i]);
}
function switchCourse(newId) {
  if (!newId) return;
  write("study-active-course", newId);
  if (catalog.courses.find(c => c.id === newId)?.native) location.assign(`../index.html?course=${encodeURIComponent(newId)}`);
  else location.assign(`index.html?course=${encodeURIComponent(newId)}`);
}
let appearance;
const privacy = () => t("Check personal data, secrets and sharing rights before exchanging material. Progress is excluded.",
  "Revisa datos personales, secretos y derechos del material antes de compartirlo. Se excluye el progreso.");
const inside = () => page !== "academy" && !!id && !courseMeta?.native;
function chrome() {
  let prefs;
  try { prefs = JSON.parse(read("cover:"+id)); } catch {}
  document.body.dataset.page = page;
  if (page !== "academy") appearance = studyStyle(id ? courseMeta : null, id ? prefs : null);
  document.documentElement.lang = lang;
  $("skip").textContent = t("Skip to the content", "Saltar al contenido");
  $("side").setAttribute("aria-label", t("Main menu", "Menú principal"));
  $("btn-menu").setAttribute("aria-label", t("Open the menu", "Abrir el menú"));
  $("btn-menu").replaceChildren(icon("menu"));
  StudyAcademy.mount({ catalog, current: page !== "academy" && id || "", bar: $("bar"), top: $("top-course") });
  if (inside() && key && state) paintSync();
  const foot = $("foot");
  StudyAcademy.foot(foot, { language: lang, theme,
    setLanguage: l => {
      lang = l;
      write("study-language", lang);
      chrome();
      if (page === "academy") academy(); else if (course) refresh();
    },
    setTheme: next => {
      applyTheme(next);
      write("study-theme", theme);
      chrome();
    } });
  StudyPWA.mount({ id: inside() ? id : "", catalog, lang, bar: foot, color: theme === "dark" ? "#0d0e11" : "#f3f4f7" });
}
const cover = () => StudyPhotos.cover(courseMeta);
// The four places of a course. A place with a single page opens it, and one with none is left out.
const PLACES = { practise: ["labs", "scenarios", "practice", "recall"], exams: ["mock", "coverage", "weak"] };
const inPlace = k => PLACES[k].filter(shown);
function places(current) {
  const at = current === "plan" ? "plan" : ["path", "lessons", "videos"].includes(current) ? "path" : ["practise", ...PLACES.practise, "target"].includes(current) ? "practise" : ["exams", ...PLACES.exams].includes(current) ? "exams" : "";
  const topics = course.units?.length ? "path" : "lessons";
  StudyAcademy.dock([
    ["plan", "today", t("Today", "Hoy"), () => show("plan")],
    ["path", "chapters", t("Topics", "Temas"), () => show(topics, "")],
    inPlace("practise").length ? ["practise", "practise", t("Practise", "Practicar"), () => show("practise")] : null,
    inPlace("exams").some(k => k !== "weak") ? ["exams", "exam", courseMeta?.plan?.goal && courseMeta.plan.goal !== "exam" ? t("Check", "Comprobar") : t("Exam", "Examen"), () => show("exams")] : null,
  ].filter(Boolean), at);
}
function navigation(current) {
  if (!inside()) { StudyAcademy.dock([]); return academyMenu(page); }
  places(current);
  const out = [], badge = {
    path: course?.units?.length ? course.units.filter(modules.done).length + "/" + course.units.length : "",
    labs: course?.labs?.length ? course.labs.filter(l => state.labs[l.id]?.done).length + "/" + course.labs.length : "",
    recall: due().length || "", weak: misses().length || "",
  };
  let group = "";
  for (const [g, k, ic, color, label] of modulesOf().filter(x => shown(x[1]))) {
    if (g !== group) out.push(el("div", "nav-group", group = g));
    const mark = el("span", "nav-ic", icon(ic)), b = btn("", () => show(k, k === "path" ? "" : undefined));
    mark.setAttribute("aria-hidden", "true");
    b.append(mark, el("span", "nav-label", label));
    if (badge[k]) {
      const n = el("span", "nav-badge", String(badge[k]));
      n.setAttribute("aria-hidden", "true");
      b.append(n);
    }
    b.dataset.view = k;
    b.style.setProperty("--c", color);
    if (k === current) b.setAttribute("aria-current", "true");
    out.push(b);
  }
  if (courseMeta) {
    const b = btn("", () => location.assign("index.html?course=" + encodeURIComponent(id) + "&view=add"), false, { id: "add-material" });
    b.append(el("span", "nav-ic", icon("create")), t("Add material", "Añadir material"));
    b.style.setProperty("--c", "#2fbf88");
    if (current === "create" && params.get("view") === "add") b.setAttribute("aria-current", "true");
    out.push(b);
  }
  $("nav").replaceChildren(...out);
}
// The menu outside any course.
function academyMenu(current) {
  const link = (name, ic, color, href, on) => {
    const a = el("a", "nav-link", el("span", "nav-ic", icon(ic)), name);
    a.href = href;
    a.style.setProperty("--c", color);
    if (on) a.setAttribute("aria-current", "true");
    return a;
  };
  const create = link(t("Create course", "Crear curso"), "create", "#2fbf88", "index.html?view=create", current === "create");
  create.id = "btn-create-course";
  const list = StudyAcademy.links();
  $("nav").replaceChildren(link(t("Academy", "Academia"), "academy", "#4f9cf0", "index.html", current === "academy"), create,
    ...(list.length ? [el("div", "nav-group", t("Courses", "Cursos")), ...list] : []));
}
// The front door: every course, how it goes and what to do today.
async function academy() {
  page = "academy";
  chrome();
  StudyAcademy.dock([]);
  academyMenu("academy");
  document.title = catalog.brand || "Study Lab";
  try {
    await StudyAcademy.load(catalog);
    if (page !== "academy") return;
    view.replaceChildren(...StudyAcademy.view());
    const days = StudyAcademy.streak();
    $("top-course").replaceChildren(...days > 1 ? [el("span", "chip", t(`${days} days in a row`, `${days} días seguidos`))] : []);
    academyMenu("academy");
  } catch {
    if (!view.querySelector(".course-card, .pan")) view.replaceChildren(info(retry()), btn(t("Retry", "Reintentar"), academy));
  }
}
const EXTRA = {
  practise: () => ["practise", t("Practise", "Practicar"), t("What you do stays longer than what you read.", "Lo que haces se queda más que lo que lees.")],
  exams: () => ["exams", t("Exam", "Examen"), t("Find out where you are before the day comes.", "Mira cómo vas antes de que llegue el día.")],
  credits: () => ["credits", t("Credits", "Créditos"), t("Who made what you see and read.", "De quién es lo que ves y lo que lees.")],
  backup: () => ["backup", t("Your private copy", "Tu copia privada"), t("Courses, progress and notes in a repository that is only yours.", "Cursos, progreso y notas en un repositorio solo tuyo.")],
};
// Each page has its photo. The ones without their own use the cover of the course.
const SCENES = { labs: "servers", scenarios: "cables", practice: "keyboard", recall: "desk", mock: "lecture", target: "datacenter", find: "library", coverage: "map", weak: "blackboard", lessons: "library", reference: "library", create: "library", backup: "datacenter" };
const HANDS = new Set(["labs", "scenarios", "practice", "target"]);
const scene = k => SCENES[k] && (!HANDS.has(k) || StudyPhotos.subject(courseMeta)) ? { id: SCENES[k] } : cover();
function show(next, q, still = false) {
  if (next === "exam" || next === "practise" || next === "exams") {
    const place = next === "practise" ? "practise" : "exams", all = id && !courseMeta?.native ? inPlace(place) : [];
    next = all.length > 1 ? place : all[0] || "plan";
  }
  if (!["create", ...Object.keys(EXTRA)].includes(next) && !shown(next)) next = id && !courseMeta?.native ? "plan" : "create";
  epoch++;
  clearInterval(timer);
  keyFn = null;
  page = next;
  if (createState.busy && page !== "create") StudyAcademy.watch(() => page === "create");
  view.replaceChildren();
  $("notice").textContent = "";
  setMenu(false);
  document.body.dataset.page = next;
  navigation(next);
  const [, label, sub] = EXTRA[next]?.() || (([, k, , , name, text]) => [k, name, text])(NAV().find(x => x[1] === next) || ["", "", "", "",
    createState.draft ? t("Review draft", "Revisar borrador") : params.get("view") === "add" ? t("Add material", "Añadir material") : t("Create a course", "Crear un curso"),
    t("Several sources in, one course out. You decide what is published.", "Entran varias fuentes y sale un curso. Tú decides qué se publica.")]);
  if (!["plan", "path"].includes(next)) StudyAcademy.stage({ picture: scene(next), title: label, sub });
  document.title = label + " · " + (course?.title || "Study Lab");
  ({ plan, path: () => modules.path(q), lessons, scenarios: scenariosView, practice, recall: () => drill(due()), mock, find: () => find(q || ""), notes, weak,
    sessions, reference, settings, help, create, labs: modules.labs, target: modules.target, coverage: modules.coverage,
    practise: () => put(StudyAcademy.doors(doors("practise"))), exams: () => put(StudyAcademy.doors(doors("exams"))), credits: () => put(StudyAcademy.credits()), backup: () => put(backup()) })[next]();
  if (pendingNotice) {
    $("notice").textContent = pendingNotice;
    pendingNotice = "";
  }
  window.scrollTo(0, 0);
  StudyFlow.paint();
  if (!still) StudyFlow.enter(view);
}
// Ways to practise and to check yourself, each with where you are.
function doors(place) {
  const count = (done, all, what) => done + t(" of ", " de ") + all + " " + what;
  const text = {
    labs: () => count(course.labs.filter(l => state.labs[l.id]?.done).length, course.labs.length, t("solved", "resueltos")),
    scenarios: () => count(scenarios.filter(x => state.scenarios[x.id || x.title]).length, scenarios.length, t("solved", "resueltos")),
    practice: () => many(exercises.length, t("exercise", "ejercicio"), t("exercises", "ejercicios")),
    recall: () => due().length ? many(due().length, t("card waiting", "tarjeta pendiente"), t("cards waiting", "tarjetas pendientes")) : t("Up to date", "Al día"),
    mock: () => state.score ? t("Last one: ", "Último: ") + state.score : t("Timed, with a score at the end", "Con reloj y nota al final"),
    coverage: () => t("What each objective has and what it lacks", "Qué tiene cada objetivo y qué le falta"),
    weak: () => misses().length ? many(misses().length, t("miss to repeat", "fallo por repetir"), t("misses to repeat", "fallos por repetir")) : t("Nothing pending", "Nada pendiente"),
  };
  const all = NAV();
  return inPlace(place).map(k => ({ key: k, title: all.find(x => x[1] === k)[4], note: text[k](), picture: scene(k), go: () => show(k) }));
}
const many = (n, one, more) => n + " " + (n === 1 ? one : more);
// Repaint the current page without losing the reading position or the keyboard focus.
function refresh() {
  const y = window.scrollY, same = "button,input,select,textarea,summary", at = document.activeElement;
  const label = x => x.id || x.getAttribute("aria-label") || x.textContent, name = view.contains(at) ? label(at) : "";
  const nth = name ? [...view.querySelectorAll(same)].filter(x => label(x) === name).indexOf(at) : -1;
  const menu = document.body.classList.contains("nav-open");
  show(page, undefined, true);
  setMenu(menu);
  window.scrollTo(0, y);
  if (nth >= 0) {
    const like = [...view.querySelectorAll(same)].filter(x => label(x) === name);
    (like[nth] || like[0])?.focus({ preventScroll: true });
  }
}
function pct(n, total) { return total ? Math.round(n * 100 / total) + "%" : "—"; }
function due() {
  return cards.filter(c => (state.stats[c.key]?.due || 0) <= Date.now())
    .sort((a, b) => (state.stats[a.key]?.due || 0) - (state.stats[b.key]?.due || 0));
}
function misses() { return [...cards, ...exercises].filter(c => state.stats[c.key]?.level === 0); }
function weak() {
  const items = misses();
  if (!items.length) return view.append(p(t("No missed questions yet.", "Aún no tienes fallos pendientes.")));
  view.append(btn(t("Retry misses", "Repetir fallos"), () => { if (shown("recall")) show("recall"); drill(items); }, true));
  for (const item of items) view.append(box(p(item.question), tutor(item.question)));
}
function sessions() {
  const days = new Map(), at = d => days.get(d) || days.set(d, { log: [], count: 0, correct: 0 }).get(d);
  for (const x of state.sessions) at(x.date).log.push(x);
  for (const r of state.reviews) { const x = at(StudyAcademy.iso(new Date(r.start))); x.count += r.count; x.correct += r.correct; }
  put(sessionCard());
  if (!days.size && shown("recall")) put(btn(t("Start a review", "Empezar un repaso"), () => show("recall")));
  for (const [day, x] of [...days].sort((a, b) => b[0].localeCompare(a[0]))) {
    const min = x.log.reduce((n, y) => n + y.minutes, 0);
    put(box(el("div", "row space", head(new Date(day + "T12:00").toLocaleDateString(lang, { weekday: "long", day: "numeric", month: "long" })), min ? el("span", "pill", icon("clock"), min + " min") : null),
      x.log.filter(y => y.what).map(y => p(y.what)), x.count ? info(x.correct + "/" + x.count + t(" correct", " aciertos")) : null));
  }
}
function reference() {
  for (const sheet of sheets) {
    const section = box(head(sheet.title));
    for (const item of sheet.rows) section.append(p(item.t), el("code", "", item.c));
    view.append(section);
  }
}
// The answers given when the course was created. They set the pace, never the content.
function planCard() {
  const plan = { ...StudySurvey.DEFAULTS, ...courseMeta.plan }, said = info("");
  said.setAttribute("role", "status");
  const card = detail(t("Your plan: goal, date and time", "Tu plan: objetivo, fecha y tiempo"), survey.planQuestions(plan), row(btn(t("Save plan", "Guardar plan"), async () => {
    try {
      courseMeta.plan = (await importApi("plan", { id, plan })).plan;
      said.textContent = t("Saved.", "Guardado.");
    } catch (e) { said.textContent = e.message; }
  }, true, { id: "plan-save" })), said);
  card.id = "plan-card";
  return card;
}
// The cover belongs to the course and is the same on every device. It is only shown here, never exported.
function settings() {
  const color=input(t("Color","Color"),appearance.color,false,{type:"color"});
  const mono=input(t("Initials","Iniciales"),appearance.icon);
  const short=input(t("Short name","Nombre corto"),appearance.short);
  mono.maxLength=2;
  short.maxLength=20;
  put(
    StudyAcademy.coverCard({ id, meta: courseMeta, title: course.title, saved: () =>
      StudyAcademy.stage({ picture: cover(), title: $("page-title").textContent, sub: $("page-sub").textContent }) }),
    detail(t("Colour and short name on this device","Color y nombre corto en este dispositivo"),
      el("div","create-grid",[mono,short,color].map(x=>el("label","create-field",info(x.getAttribute("aria-label")),x))),
      row(btn(t("Apply","Aplicar"),()=>{
        write("cover:"+id,JSON.stringify({color:color.value,icon:mono.value.trim()||appearance.icon,short:short.value.trim()||appearance.short}));
        chrome(); show("plan");
      }),btn(t("Reset","Restablecer"),()=>{write("cover:"+id,"null"); chrome();show("plan");}))),
    planCard(),
    box(head(t("Modules", "Módulos")), info(t("Turn off what you do not need. Nothing is deleted.", "Apaga lo que no necesites. No se borra nada.")), el("div", "create-grid",
      modulesOf().filter(x => !REQUIRED.includes(x[1])).map(([, k, ic, , label]) => {
        const x = el("input", "");
        x.type = "checkbox";
        x.checked = !state.hidden.includes(k);
        x.onchange = () => {
          state.hidden = x.checked ? state.hidden.filter(y => y !== k) : [...state.hidden, k];
          save(false);
          navigation(page);
        };
        return el("label", "toggle", x, icon(ic), label);
      }))),
    course.units?.length ? box(head(t("Course content", "Contenido del curso")), info(t("Change sources, texts and decisions, or load an AI proposal. Progress stays.", "Cambia fuentes, textos y decisiones, o carga una propuesta de IA. El progreso se conserva.")),
      btn(t("Review this course", "Revisar este curso"), revise, false, { id: "revise-from-settings" })) : null,
    box(head(t("Portable course","Curso portable")),info(privacy()),btn(t("Export course","Exportar curso"),async()=>{
      try {
        const r=await fetch("/api/package?course="+encodeURIComponent(id));
        if(!r.ok) throw Error();
        const a=link("",URL.createObjectURL(await r.blob()));
        a.download=id+".study.json"; a.click(); setTimeout(()=>URL.revokeObjectURL(a.href),30000);
      } catch {alert(t("Check access, sensitive content and size.","Revisa el acceso, los datos sensibles y el tamaño."));}
    })),
    box(head(t("Tutor", "Tutor")), info(catalog.ai === "api"
      ? t("Configured API · questions and excerpts may leave this server.", "API configurada · las consultas y los fragmentos pueden salir del servidor.")
      : catalog.ai === "local" ? t("Local model","Modelo local") : t("Offline search","Búsqueda sin IA"))),
    box(head(t("Course progress", "Progreso del curso")), btn(t("Export or import JSON", "Exportar o importar JSON"), () => show("notes"))));
}
function help() {
  const part = (name, text) => box(head(name), p(text));
  put(
    part(t("1 · Study", "1 · Estudia"), t("Today suggests what to do with the time you have. Each chapter explains a topic once and shows where it comes from.", "Hoy te propone qué hacer con el tiempo que tienes. Cada capítulo explica un tema una sola vez y dice de dónde sale.")),
    part(t("2 · Practise", "2 · Practica"), t("Labs go from guided to open: exercise, incident and project. Ask for one hint at a time. The checker only reads the final state.", "Los labs van de guiado a libre: ejercicio, incidente y proyecto. Pide las pistas de una en una. El comprobador solo lee el estado final.")),
    part(t("3 · Review", "3 · Repasa"), t("Answer before revealing the solution and grade yourself. Misses come back sooner.", "Responde antes de ver la solución y puntúate. Los fallos vuelven antes.")),
    course.merged ? part(t("4 · Update", "4 · Actualiza"), t("Add material when you find something better. Chapters that change are marked and your progress stays.", "Añade material cuando encuentres algo mejor. Los capítulos que cambian quedan marcados y tu progreso se conserva.")) : null);
}
function grade(item, ok) {
  const now = Date.now();
  let r = state.reviews.at(-1);
  if (!r || now - r.end > 1800000) {
    r = {start: now, end: now, count: 0, correct: 0};
    state.reviews.push(r);
    state.reviews = state.reviews.slice(-90);
  }
  r.end = now;
  r.count++;
  if (ok) r.correct++;
  const level = ok ? Math.min(5, (state.stats[item.key]?.level || 0) + 1) : 0;
  state.stats[item.key] = { level, due: Date.now() + [0, 1, 3, 7, 16, 35][level] * 86400000 };
  save();
}
// A timer forgotten overnight is not a day of study.
const LONGEST = 4 * 3600;
const elapsed = () => state.timer.acc + (state.timer.running ? Math.min(LONGEST, Math.max(0, Date.now() - state.timer.start) / 1000) : 0);
function toggleTimer() {
  const now = elapsed();
  if (state.timer.running) StudyAcademy.spread(state.time, state.timer.start, now - state.timer.acc);
  state.timer = state.timer.running ? { running: false, start: null, acc: now } : { running: true, start: Date.now(), acc: now };
  save();
  if (page === "sessions") refresh();
}
// The bar of the session does the rest: pause, what comes next and the line about what you did.
const sessionCard = () => StudyFlow.live() ? null : box(head(t("Studying away from here?", "¿Estudias fuera de aquí?")),
  info(t("With a book or at a computer. The clock runs until you finish it.", "Con un libro o en el ordenador. El reloj corre hasta que tú lo termines.")),
  row(btn(t("Start the clock", "Poner el reloj"), StudyFlow.open, true, { id: "session-open" })));
// What a session of this course is made of.
const flow = () => ({
  id, elapsed, running: () => state.timer.running, toggle: toggleTimer, home: () => show("plan"), picture: cover,
  steps: (seen, limit) => agenda(limit, seen),
  later: ms => { state.timer.start = Math.min(Date.now(), state.timer.start + ms); save(false); },
  forget: () => { state.timer = { running: false, start: null, acc: 0 }; save(false); },
  save: (what, minutes) => {
    state.sessions.push({ id: Date.now().toString(36), date: StudyAcademy.iso(), minutes, what });
    state.timer = { running: false, start: null, acc: 0 };
    save();
  },
  counts: () => ({ chapters: course.units?.length ? course.units.filter(modules.done).length : course.lessons.filter(l => state.read[lessonKey(l)]).length,
    cards: state.reviews.reduce((n, r) => n + r.count, 0), labs: (course.labs || []).filter(l => state.labs[l.id]?.done).length + Object.values(state.scenarios).filter(Boolean).length }),
});
// After a round: on with the session, or back to Today.
const onward = () => StudyFlow.live() ? btn(t("Next", "Siguiente"), StudyFlow.forward, true) : btn(t("Back to plan", "Volver al plan"), () => show("plan"), true);
function lessonKey(l) { return JSON.stringify([l.title, l.sources?.[0]]); }
// Cards of what was already read. Reviewing a chapter that nobody opened yet makes no sense.
function studied() {
  const read = (course.units || []).filter(modules.done), text = new Set(read.flatMap(u => (u.cards || []).map(c => c.question)));
  const own = new Set([...read.flatMap(u => u.chunks || []), ...course.lessons.filter(l => state.read[lessonKey(l)]).flatMap(l => l.sources || [])]);
  return c => !!state.stats[c.key] || own.has(c.source) || text.has(c.question);
}
// First what is about to be forgotten, then something new and practice. With a limit, only what fits. seen: done in this session.
function agenda(limit, seen = []) {
  const units = course.units || [], steps = [], later = misses();
  let left = limit || Infinity;
  const step = x => { steps.push(x); left -= x.minutes; };
  const chapter = units.length ? modules.nextUnit(seen) : course.lessons.find(l => !state.read[lessonKey(l)] && !seen.includes("chapter:" + lessonKey(l)));
  const queue = [...new Set([...later, ...due().filter(chapter ? studied() : () => true)])];
  if (queue.length && (shown("recall") || shown("weak"))) {
    // Without a chapter to read, the whole time is for reviewing.
    const most = !limit ? 8 : !chapter ? limit : limit <= 15 ? 4 : limit <= 30 ? 5 : 8;
    const minutes = Math.min(most, StudyAcademy.minutesFor(queue.length)), n = Math.min(queue.length, Math.max(1, Math.round(minutes / .4)));
    step({ key: "recall", icon: "recall", photo: scene("recall"), title: t("Review: ", "Repaso: ") + many(n, t("card", "tarjeta"), t("cards", "tarjetas")), minutes,
      note: later.length ? t("What you miss most goes first", "Lo que más fallas, primero") : t("The ones due today", "Las que tocan hoy"), go: () => { show(shown("recall") ? "recall" : "weak"); drill(queue.slice(0, n)); } });
  }
  const lab = (!limit || limit > 10) && shown("labs") && modules.nextLab(seen, left - 5);
  const quiz = (!limit || limit >= 40) && shown("recall") && cards.length + exercises.length > 4;
  if (lab) left -= lab.minutes;
  if (quiz) left -= 3;
  if (chapter) {
    const whole = chapter.minutes || 0, minutes = whole && whole < left ? whole : limit ? Math.max(1, left) : 0;
    step({ key: "chapter:" + (units.length ? chapter.id : lessonKey(chapter)), picture: units.length ? modules.photo(chapter) : cover(), photo: units.length && modules.themeOf(chapter) ? null : scene("lessons"), title: chapter.title, minutes,
      note: units.length && modules.updated(chapter) ? t("This chapter has changed", "Este capítulo ha cambiado") : whole > minutes ? t("As far as you get. The whole takes about ", "Hasta donde llegues. Entero, unos ") + StudyAcademy.time(whole) : t("Next chapter", "Siguiente capítulo"),
      go: () => units.length ? show("path", chapter.id) : show("lessons") });
  }
  if (lab) steps.push({ key: "lab:" + lab.id, picture: scene("labs"), title: lab.title, minutes: lab.minutes, note: t("Practice", "Práctica"), go: () => modules.openLab(lab.id) });
  if (quiz) steps.push({ key: "quiz", icon: "clock", photo: scene("recall"), title: t("Five questions against the clock", "Cinco preguntas a contrarreloj"), minutes: 3, note: t("To check that it stays", "Para comprobar que se queda"), go: () => {
    show("recall");
    drill([...new Set([...due(), ...exercises, ...cards])].slice(0, 5), false, 180);
  } });
  return steps;
}
function plan() {
  const units = course.units || [], byUnit = units.length > 0;
  const total = byUnit ? units.length : course.lessons.length;
  const done = byUnit ? units.filter(modules.done).length : course.lessons.filter(l => state.read[lessonKey(l)]).length;
  const solid = cards.filter(c => state.stats[c.key]?.level >= 2).length, count = due().length;
  const pace = survey.status(courseMeta?.plan, units.filter(u => !modules.done(u)).reduce((n, u) => n + (u.minutes || 0), 0));
  const goal = courseMeta?.plan?.date, left = goal ? Math.round((Date.parse(goal) - Date.parse(StudyAcademy.iso())) / 86400000) : -1;
  const chapters = [done + "/" + total, t("chapters", "capítulos")], week = Object.entries(state.time).filter(([d]) => Date.now() - Date.parse(d) < 7 * 86400000).reduce((n, [, s]) => n + s / 60, 0);
  StudyAcademy.stage({ size: "course", picture: cover(), title: course.title,
    sub: [pace?.[1] || courseMeta?.plan?.target || (total && done === total ? t("You have finished it. A short review now and then is enough.", "Lo has terminado. Basta con un repaso de vez en cuando.")
      : done || state.reviews.length ? t("Pick up where you left off.", "Sigue donde lo dejaste.") : t("Everything starts with the first chapter.", "Todo empieza por el primer capítulo."))],
    more: [left >= 0 ? el("span", "chip", StudyAcademy.target({ ...courseMeta, exam: goal })) : null] });
  const themes = byUnit ? modules.themes() : null;
  put(StudyAcademy.nums([left >= 0 ? [left, t(left === 1 ? "day" : "days", left === 1 ? "día" : "días")] : null, total ? [Math.round(100 * done / total) + " %", t("syllabus", "temario")] : null,
    cards.length ? [count, t(count === 1 ? "review" : "reviews", count === 1 ? "repaso" : "repasos")] : null, state.score ? [state.score, t("last mock", "simulacro")] : null,
    total ? chapters : null, cards.length ? [solid + "/" + cards.length, t("learnt", "aprendidas")] : null, [StudyAcademy.time(week), t("this week", "esta semana")]]),
  el("div", "g2", StudyAcademy.session({ steps: agenda(StudyFlow.limit()), changed: refresh }),
    StudyAcademy.progress(themes ? { title: courseMeta?.plan?.goal === "exam" ? t("Ready for the exam", "Listo para el examen") : t("How it is going", "Cómo lo llevas"), note: t("By topic", "Por tema"),
      rows: themes.map(x => ({ title: t(x.en, x.es), value: Math.round(100 * x.units.filter(modules.done).length / x.units.length), go: () => modules.openTheme(x) })) }
    : { title: t("How it is going", "Cómo lo llevas"), rows: [
      total ? { title: t("Chapters done", "Capítulos hechos"), value: Math.round(100 * done / total), go: () => show(byUnit ? "path" : "lessons", "") } : null,
      cards.length ? { title: t("Cards learnt", "Tarjetas aprendidas"), value: Math.round(100 * solid / cards.length), go: () => show("recall") } : null,
      course.labs?.length ? { title: t("Practice solved", "Prácticas resueltas"), value: Math.round(100 * course.labs.filter(l => state.labs[l.id]?.done).length / course.labs.length), go: () => show("labs") } : null].filter(Boolean) })),
  themes ? StudyAcademy.section(t("Topics", "Temas"), StudyAcademy.topics(themes.map(modules.themeCard))) : null);
  const ways = inPlace("practise").length ? [...doors("practise"), ...doors("exams").filter(x => x.key === "mock")] : [];
  if (ways.length) put(StudyAcademy.section(t("Practise", "Practicar"), StudyAcademy.doors(ways)));
  if (!byUnit && course.objectives?.length) put(detail(t("Objectives", "Objetivos"), el("ul", "", course.objectives.map(o => el("li", "", o)))));
  if (course.warnings?.length) put(detail(t("Import notes", "Avisos de importación"), course.warnings.map(info)));
}
function sourceLink(hit) {
  try {
    const url = new URL(hit.url, location.origin);
    if (!hit.url || !["http:", "https:"].includes(url.protocol) || url.username || url.password) return null;
    const a = link(t("Open source ↗", "Abrir fuente ↗"), url.href);
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    return a;
  } catch { return null; }
}
function jot(text) {
  state.notes += (state.notes ? "\n\n" : "") + text;
  save();
  show("notes");
}
function source(hit) {
  const time = hit.seconds == null ? "" : " · " + Math.floor(hit.seconds / 60) + ":" + String(Math.floor(hit.seconds % 60)).padStart(2, "0");
  return box(kicker(formatSource(hit) + time), head(hit.title), p(hit.text),
    row(sourceLink(hit), btn(t("Save excerpt", "Guardar fragmento"), () => jot(hit.title + time + "\n" + hit.text))));
}
function excerpt(ids) {
  if (!ids?.length) return null;
  let seq = 0;
  const area = el("div", "stack");
  const load = async i => {
    const n = ++seq;
    area.replaceChildren(info("…"));
    try {
      const r = await studyRequest("source", { source: ids[i] });
      if (seq !== n) return;
      area.replaceChildren(...r.sources.map(source), row(
        i ? btn("← " + t("Previous", "Anterior"), () => load(i - 1)) : null,
        info((i + 1) + " / " + ids.length),
        i + 1 < ids.length ? btn(t("Next", "Siguiente") + " →", () => load(i + 1)) : null));
    } catch { area.replaceChildren(info(retry()), btn(t("Retry", "Reintentar"), () => load(i))); }
  };
  area.append(btn(t("Read source", "Leer fuente") + " · " + ids.length, () => load(0)));
  return area;
}
function lessons() {
  const first = course.lessons.find(l => !state.read[lessonKey(l)]);
  let currentMod = null;
  for (const l of course.lessons) {
    if (l.module && l.module !== currentMod) {
      currentMod = l.module;
      view.append(el("h2", "module-head", currentMod[0].toUpperCase() + currentMod.slice(1)));
    }
    const k = lessonKey(l), done = state.read[k];
    const d = detail((done ? "✓ " : "") + l.title, p(l.summary), excerpt(l.sources), row(
      btn(done ? t("Mark unread", "Marcar pendiente") : t("Mark complete", "Completar"), () => {
        state.read[k] = !done; save(); show("lessons");
      }, true), tutor(l.title)));
    d.open = l === first;
    view.append(d);
  }
  if (!course.lessons.length) view.append(info(t("No lessons available.", "No hay lecciones.")));
}
function scenariosView() {
  if (!scenarios.length) {
    view.append(info(t("No scenarios available.", "No hay escenarios.")));
    return;
  }
  for (const sc of scenarios) {
    const scKey = sc.id || sc.title;
    const done = !!state.scenarios[scKey];
    const tags = [sc.kind === "theory" ? t("On paper", "En papel") : sc.kind ? String(sc.kind).toUpperCase() : null, sc.minutes ? sc.minutes + " min" : null, done ? t("Solved", "Resuelto") : null].filter(Boolean).join(" · ");
    const tasks = Array.isArray(sc.tasks) ? sc.tasks.filter(x => x && x !== sc.statement) : [];
    const list = tasks.length ? el("ul", "", tasks.map(x => el("li", "", String(x)))) : null;
    const sol = sc.solution ? detail(t("Solution", "Solución"), el("p", "answer", String(sc.solution))) : null;
    view.append(box(
      tags ? kicker(tags) : null,
      head((done ? "✓ " : "") + String(sc.title || scKey)),
      sc.statement ? p(String(sc.statement)) : null,
      list,
      sol,
      row(
        btn(done ? t("Mark pending", "Marcar pendiente") : t("Mark solved", "Marcar resuelto"), () => {
          state.scenarios[scKey] = !done;
          save();
          show("scenarios");
        }, !done),
        tutor(`${sc.title || ""} ${sc.statement || ""}`.trim()),
        btn(t("Save to notebook", "Guardar en el cuaderno"), () => jot(`${sc.title || scKey}\n${sc.statement || ""}`)),
      ),
    ));
  }
}
function practice() {
  drill(exercises, true);
}
function drill(queue, commands = false, seconds = 0) {
  clearInterval(timer);
  keyFn = null;
  const area = el("div", "stack");
  const clockEl = seconds ? el("div", "clock", info(t("Time left", "Tiempo restante")), el("strong", "")) : null;
  const deadline = seconds ? Date.now() + seconds * 1000 : 0;
  if (commands) view.append(
    info(t("Compare your answer with the reference and grade yourself. Commands never run.", "Compara tu respuesta con la referencia y puntúate. Los comandos no se ejecutan.")));
  else {
    view.replaceChildren(...seconds ? [head(t("Speedrun · 3 min", "Contrarreloj · 3 min"))] : []);
    if (!seconds) view.append(row(
      btn(t("All cards", "Todas") + " · " + cards.length, () => drill(cards)),
      btn(t("Review misses", "Revisar fallos") + " · " + misses().length, () => drill(misses())),
      btn(t("Generate cards", "Generar tarjetas"), () => generate())));
    if (clockEl) view.append(clockEl);
  }
  view.append(area);
  let index = 0, hits = 0, ended = false;
  const finishTime = () => {
    if (ended) return;
    ended = true;
    clearInterval(timer);
    keyFn = null;
    area.replaceChildren(box(head(t("Time is up", "Se acabó el tiempo")),
      p(hits + " / " + queue.length + " " + t("correct", "aciertos")), onward()));
  };
  if (deadline) {
    const tick = () => {
      const s = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
      if (!s) return finishTime();
      clockEl.querySelector("strong").textContent = Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
    };
    timer = setInterval(tick, 500);
    tick();
  }
  const next = () => {
    if (ended) return;
    const c = queue[index];
    if (!c) {
      clearInterval(timer);
      keyFn = null;
      area.replaceChildren(box(head(index ? t("Round complete", "Ronda completada") : t("Nothing pending", "Nada pendiente")),
        index ? p(hits + " / " + queue.length + " " + t("correct", "aciertos")) : null, onward()));
      if (index && hits === queue.length) StudyFlow.burst();
      return;
    }
    const field = input(commands ? t("Your command", "Tu comando") : t("Your answer (optional)", "Tu respuesta (opcional)"), "", !commands);
    if (commands) {
      field.autocomplete = "off";
      field.autocapitalize = "none";
      field.spellcheck = false;
    }
    const verdict = el("div", "visually-hidden"), asked = commands ? StudyAcademy.terminal(field) : field;
    verdict.setAttribute("role", "status");
    let revealed = false;
    const mark = ok => { grade(c, ok); if (ok) hits++; index++; next(); };
    const showAnswer = () => {
      if (revealed) return;
      revealed = true;
      const ansEl = el("p", "answer", c.answer);
      const actions = row(btn(t("Missed", "He fallado"), () => mark(false)), btn(t("Got it", "He acertado"), () => mark(true), true));
      reveal.replaceWith(ansEl, actions);
      checkBtn?.remove();
      const card = area.firstChild;
      if (!commands) StudyFlow.flip(card);
      StudyFlow.swipe(card, { left: () => mark(false), right: () => mark(true), no: t("Missed", "He fallado"), yes: t("Got it", "He acertado") });
    };
    const checkBtn = commands ? btn(t("Check command", "Comprobar comando"), () => {
      const ok = checkCommand(field.value, c.answer);
      const said = ok ? t("Matched", "Coincide") : t("Different from the reference", "Difiere de la referencia");
      asked.replaceWith(StudyAcademy.terminal(field.value, { ok, said }));
      verdict.textContent = said;
      showAnswer();
    }, true) : null;
    const reveal = btn(t("Reveal answer", "Ver respuesta"), showAnswer, !commands);
    if (commands) field.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); checkBtn.click(); } };
    keyFn = e => {
      if (commands || e.ctrlKey || e.metaKey || e.altKey) return;
      if (["INPUT", "TEXTAREA", "SELECT", "BUTTON", "SUMMARY", "A"].includes(e.target.tagName)) return;
      if (e.key === " " && !revealed) { e.preventDefault(); showAnswer(); }
      else if (revealed && e.key === "1") { e.preventDefault(); mark(false); }
      else if (revealed && e.key === "2") { e.preventDefault(); mark(true); }
    };
    area.replaceChildren(box(kicker((index + 1) + " / " + queue.length), head(c.question), asked, verdict,
      row(checkBtn, reveal),
      row(tutor(c.question, t("Find help", "Buscar ayuda")),
        btn(t("Save to notebook", "Guardar en el cuaderno"), () => jot(c.question + "\n" + field.value))),
      c.source ? excerpt([c.source]) : null,
      commands ? null : el("p", "muted keys-hint", t("Shortcuts: Space to reveal · 1 Missed · 2 Got it", "Atajos: Espacio ver respuesta · 1 Fallo · 2 Acierto")),
      commands ? null : el("p", "muted touch-hint", t("After the answer, swipe right if you knew it and left if not.", "Tras ver la respuesta, desliza a la derecha si la sabías y a la izquierda si no."))));
    if (index) StudyFlow.slide(area.firstChild);
  };
  next();
}
async function generate() {
  const token = epoch;
  view.replaceChildren(info(t("Preparing cards…", "Preparando tarjetas…")));
  try {
    const r = await studyRequest("generate");
    if (token !== epoch) return;
    const all = new Map(state.extra.map(c => [c.question, c]));
    for (const c of r.cards) all.set(c.question, c);
    state.extra = [...all.values()].slice(-100);
    save(); buildDeck();
    drill(cards.filter(c => r.cards.some(x => x.question === c.question)));
  } catch { if (token === epoch) view.replaceChildren(info(retry())); }
}
function notes() {
  const area = input(t("Notes", "Notas"), state.notes, true);
  area.rows = 15;
  area.oninput = () => { state.notes = area.value; save(); };
  const exp = btn(t("Export JSON", "Exportar JSON"), () => {
    const blob = new Blob([JSON.stringify({ course: id, exported: new Date().toISOString(), state }, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `study-${id}.json`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  });
  const file = el("input", "");
  file.type = "file";
  file.accept = "application/json";
  file.hidden = true;
  file.onchange = async () => {
    const f = file.files?.[0];
    if (!f) return;
    try {
      const parsed = JSON.parse(await f.text());
      if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) throw Error();
      const src = parsed.state && typeof parsed.state === "object" && !Array.isArray(parsed.state) ? parsed.state : null;
      if (!src || typeof src.stats !== "object" || !src.stats || typeof src.read !== "object" || !src.read) throw Error();
      if (parsed.course && parsed.course !== id) {
        $("notice").textContent = t("Backup belongs to another course.", "La copia pertenece a otro curso.");
        return;
      }
      if ((state.notes || Object.keys(state.stats).length || Object.keys(state.read).length || Object.keys(state.scenarios).length || Object.keys(state.units).length || Object.keys(state.labs).length) &&
          !confirm(t("Replace current progress and notes for this course?", "¿Sustituir el progreso y las notas actuales de este curso?"))) return;
      const next = normalizeState({ ...state, stats: src.stats, read: src.read });
      for (const k of ["scenarios", "units", "labs", "hidden"]) if (k in src) next[k] = normalizeState(src)[k];
      if (typeof src.notes === "string") next.notes = src.notes;
      if (Array.isArray(src.extra)) next.extra = normalizeState(src).extra;
      if (Number.isFinite(src.minutes)) next.minutes = slot(src.minutes);
      if (typeof src.score === "string") next.score = src.score;
      if (!preserveLocal()) return;
      state = next;
      save(); buildDeck(); show("notes");
    } catch { $("notice").textContent = t("Invalid backup file.", "Archivo de copia no válido."); }
  };
  const imp = el("label", "btn file-btn", t("Import JSON", "Importar JSON"), file);
  view.append(box(
    info(t("Autosaved per course. Keep credentials out of your notes.", "Guardado automático por curso. Evita anotar credenciales.")),
    area,
    row(exp, imp)));
  let history;
  try { history = backups(); }
  catch { view.append(info(t("Local copies unavailable.", "Copias locales no disponibles."))); return; }
  if (!history.length) return;
  const panel = box(head(t("Local copies", "Copias locales")),
    info(t("Up to 10 copies on this device. Restoring saves the current version first.",
      "Hasta 10 copias en este dispositivo. Antes de restaurar se guarda la versión actual.")));
  for (const entry of history) {
    const copy = normalizeState(entry.state);
    const date = entry.at ? new Date(entry.at).toLocaleString(lang) : t("Previous copy", "Copia anterior");
    const restore = btn(t("Restore", "Restaurar"), () => {
      if (!confirm(t("Restore this course’s notes and progress and sync them?", "¿Restaurar y sincronizar las notas y el progreso de este curso?"))) return;
      if (!preserveLocal()) return;
      for (const field of ["notes","stats","read","reviews","scenarios","units","labs","hidden","score","minutes","extra","exam","hands"]) {
        if (field in copy) state[field] = copy[field];
        else delete state[field];
      }
      save(); buildDeck(); show("notes");
    });
    panel.append(box(info(date), p(copy.notes.slice(0, 140) || t("No notes", "Sin notas")),
      info(Object.values(copy.units).filter(x => x.rev > 0).length + t(" chapters · ", " capítulos · ") + Object.keys(copy.read).length + t(" lessons", " lecciones")), restore));
  }
  panel.id = "local-copies";
  view.append(panel);
}
function mock() {
  const pool = [...cards, ...exercises];
  // The hands-on exam takes the whole page while it is open.
  const hands = state.exam ? null : modules.handsOn(x => { timer = x; });
  if (hands) view.append(hands);
  if (hands && state.hands) return;
  if (!pool.length) {
    if (!hands) view.append(info(t("No questions yet.", "No hay preguntas todavía.")));
    return;
  }
  if (!state.exam) {
    const n = Math.min(10, pool.length);
    view.append(box(head(n + " " + t("questions", "preguntas") + " · " + n + " min"),
      p(t("The clock keeps running if you leave. Compare your answers and grade them at the end.", "El reloj sigue en marcha si sales. Al final podrás comparar tus respuestas y puntuarlas.")),
      btn(t("Start mock", "Empezar simulacro"), () => {
        const items = [];
        while (items.length < n) items.push(pool.splice(Math.floor(Math.random() * pool.length), 1)[0].key);
        state.exam = { items, answers: {}, marks: {}, end: Date.now() + 60000 * n };
        save(); show("mock");
      }, true)));
    return;
  }
  const exam = state.exam;
  const items = exam.items.map(k => pool.find(c => c.key === k));
  if (items.some(c => !c)) {
    view.append(box(p(t("Course content changed.", "Ha cambiado el contenido.")), btn(t("Reset mock", "Reiniciar simulacro"), () => {
      delete state.exam; save(); show("mock");
    })));
    return;
  }
  const time = () => Math.max(0, Math.ceil((exam.end - Date.now()) / 1000));
  const finished = exam.finished || !time();
  const clock = el("strong", "");
  if (!finished) {
    const tick = () => {
      const s = time();
      if (!s) return show("mock");
      clock.textContent = Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
    };
    timer = setInterval(tick, 500);
    tick();
    view.append(el("div", "clock", info(t("Time left", "Tiempo restante")), clock));
  } else view.append(info(t("Compare and grade each answer.", "Compara y puntúa cada respuesta.")));
  items.forEach((c, i) => {
    const question = head((i + 1) + ". " + c.question);
    const field = input(t("Your answer", "Tu respuesta") + " " + (i + 1), exam.answers[i] || "", true);
    field.oninput = () => { if (time()) { exam.answers[i] = field.value; save(); } };
    if (!finished) view.append(box(question, field));
    else view.append(box(question, p(field.value || "—"), el("p", "answer", c.answer),
      select(t("Score", "Nota") + " " + (i + 1), [["", "—"], ["0", t("Missed", "Fallo")], ["1", t("Correct", "Acierto")]],
        exam.marks[i] || "", v => { exam.marks[i] = v; save(); })));
  });
  view.append(btn(finished ? t("Save result", "Guardar resultado") : t("Finish and review", "Terminar y revisar"), () => {
    if (!finished) { exam.finished = true; save(); show("mock"); return; }
    if (items.some((c, i) => !exam.marks[i])) {
      Array.from(view.querySelectorAll("select")).find(x => !x.value)?.focus();
      return;
    }
    const hits = items.filter((c, i) => exam.marks[i] === "1").length;
    items.forEach((c, i) => grade(c, exam.marks[i] === "1"));
    state.score = pct(hits, items.length);
    delete state.exam;
    save(); show("plan");
  }, true));
}
function find(q) {
  const field = input(t("Topic, command or question", "Tema, comando o pregunta"), q);
  field.maxLength = 2000;
  field.required = true;
  const mode = select(t("Tutor mode", "Modo del tutor"), [
    ["explain", t("Explain", "Explícame")], ["hint", t("Hint", "Pista")],
    ["quiz", t("Quiz me", "Pregúntame")], ["exercise", t("Similar exercise", "Ejercicio similar")],
  ], "explain", () => {});
  const search = el("button", "primary", t("Search", "Buscar"));
  const results = el("div", "stack");
  let seq = 0;
  async function ask(action) {
    const query = field.value.trim();
    if (!query) { field.focus(); return; }
    const n = ++seq;
    results.replaceChildren(info(t("Looking through this course…", "Consultando el curso…")));
    try {
      const r = await studyRequest(action, { query, mode: mode.value });
      if (n !== seq) return;
      results.replaceChildren();
      if (r.answer) {
        const note = query + "\n" + r.answer + "\n" + r.sources.map(s => s.title).join(" · ");
        results.append(box(kicker(r.ai ? t("AI · verify against sources", "IA · contrasta las fuentes") : t("Source guide", "Guía de referencia")),
          p(r.answer), btn(t("Save to notebook", "Guardar en el cuaderno"), () => jot(note))));
      }
      const list = r.sources.map(source);
      if (list.length) {
        if (action === "tutor") {
          const refs = detail(t("Sources", "Fuentes") + " · " + list.length, list);
          refs.open = mode.value === "explain";
          results.append(refs);
        } else results.append(...list);
      } else if (!r.answer) results.append(info(t("No matches. Try another term.", "No hay resultados. Prueba otro término.")));
    } catch { if (n === seq) results.replaceChildren(info(retry())); }
  }
  const form = el("form", "stack", field, row(search, mode, btn(t("Ask tutor", "Consultar al tutor"), () => ask("tutor"))));
  form.onsubmit = e => { e.preventDefault(); ask("search"); };
  view.append(box(form, info(t("Use course topics only. Requests may reach the configured model. Omit private data.", "Usa solo temas del curso. Las consultas pueden llegar al modelo configurado. Evita datos privados."))), results);
  if (q) ask("search");
}
function slugifyFolder(name) {
  return String(name || "")
    .normalize("NFD").replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 40);
}
async function loadInbox() {
  createState.loading = true;
  createState.error = "";
  if (page === "create") show("create");
  try {
    const [r] = await Promise.all([fetch("/api/import/inbox", { cache: "no-store" }), loadSaved()]);
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw Error(j.error || `HTTP ${r.status}`);
    createState.folders = Array.isArray(j.folders) ? j.folders.filter(x => typeof x === "string") : [];
    createState.free = Array.isArray(j.free) ? j.free.filter(x => typeof x === "string") : [];
    // The Linux example exists in two languages: only the one of the reader is offered.
    createState.examples = Array.isArray(j.examples) ? j.examples.filter(x => typeof x === "string" && x !== (lang === "es" ? "linux-en" : "linux-es")) : [];
    createState.loaded = true;
    const all = [...createState.folders, ...createState.free, ...createState.examples];
    if (!createState.folder || !all.includes(createState.folder)) {
      createState.folder = all[0] || "";
      if (!createState.idTouched && createState.folder) createState.id = slugifyFolder(createState.folder);
    }
  } catch (e) {
    createState.loaded = true;
    createState.folders = [];
    createState.error = e.message || t("Could not load inbox.", "No se pudo cargar inbox/.");
  } finally {
    createState.loading = false;
    if (page === "create") show("create");
    resume();
  }
}
async function upload(file) {
  const data = await new Promise((ok,fail) => {
    const reader = new FileReader();
    reader.onload = () => ok(reader.result.split(",")[1]);
    reader.onerror = () => fail(Error("File read error"));
    reader.readAsDataURL(file);
  });
  return { name:file.name, data };
}
const problem = text => ({
  "Too many drafts": t("You already have four unfinished drafts. Finish or delete one under Create course.", "Ya tienes cuatro borradores sin terminar. Termina o borra uno en Crear curso."),
  "Draft not saved": t("The server could not save the draft. Check its free space. Nothing has changed.", "El servidor no ha podido guardar el borrador. Revisa su espacio libre. No ha cambiado nada."),
  "Already added": t("This material is already in the course.", "Ese material ya está en el curso."),
  "Course already exists": t("That course ID is taken.", "Ese ID de curso ya existe."),
  "No usable content": t("No readable text was found.", "No se ha encontrado texto legible."),
  "Interrupted": t("The server restarted while it was reading the material. Nothing was published. Try again.", "El servidor se reinició mientras leía el material. No se ha publicado nada. Inténtalo otra vez."),
  "Import failed": t("The material could not be read. Nothing was published. Try with fewer files.", "No se ha podido leer el material. No se ha publicado nada. Prueba con menos archivos."),
  "Import in progress": t("Another import is running. Try again in a moment.", "Hay otra importación en marcha. Prueba en un momento."),
  "Unknown or expired draft": t("The draft expired. Generate it again.", "El borrador ha caducado. Vuelve a generarlo."),
  "Review pending": t("There are decisions left before publishing.", "Quedan decisiones pendientes antes de publicar."),
  "The course changed meanwhile. Prepare the update again": t("The course changed meanwhile. Prepare the update again.", "El curso ha cambiado mientras tanto. Prepara la actualización otra vez."),
  "Unreadable files": t("Study Lab cannot read some files in that folder. Check their permissions.", "Study Lab no puede leer algunos archivos de esa carpeta. Revisa sus permisos."),
  "Sensitive content": t("Something in the material looks like a real password or key. Change or remove it and analyse again.", "Algo del material parece una contraseña o clave de verdad. Cámbiala o quítala y vuelve a analizar."),
  "Check folder, course ID and source files": t("Check the folder, course ID and files.", "Revisa la carpeta, el ID del curso y los archivos."),
}[text] || text);
// Drafts wait on the server, so closing the page or restarting does not lose a review.
async function loadSaved() {
  // A failed request says nothing about the drafts, so the last known list stays on screen.
  await importApi("drafts", {}).then(j => {
    Object.assign(createState, { saved: Array.isArray(j.drafts) ? j.drafts : [], savedError: "" });
  }, e => { createState.savedError = e.message; });
}
function savedDrafts(adding) {
  const here = createState.saved.filter(d => adding ? d.update && d.id === id : true);
  const failed = createState.savedError ? el("div", "note", t("Unfinished drafts could not be loaded: ", "No se han podido cargar los borradores sin terminar: ") + createState.savedError) : null;
  if (!here.length) return failed;
  const act = async (fn) => {
    createState.busy = true; createState.error = ""; refresh();
    try { await fn(); } catch (e) { createState.error = e.message; await loadSaved(); }
    createState.busy = false; show("create");
  };
  const card = box(head(t("Unfinished drafts", "Borradores sin terminar")), failed, here.map(d => el("div", "row", el("div", "grow", el("strong", "", d.title || d.id),
    info(d.id + " · " + (d.update ? t("update", "actualización") : t("new course", "curso nuevo")) + " · " + (d.pending ? d.pending + t(" pending", d.pending === 1 ? " pendiente" : " pendientes") : t("ready to publish", "listo para publicar")))),
    el("div", "row", btn(t("Continue", "Continuar"), () => {
      if (d.update && d.id !== id || d.update && !adding) return location.assign("index.html?course=" + encodeURIComponent(d.id) + "&view=add");
      act(async () => { await importApi("open", { token: d.token }); createState.made = ""; createState.previous = null; createState.revising = !!d.revising; createState.stage = "review"; });
    }, false, { disabled: createState.busy }),
    btn(t("Delete", "Borrar"), () => {
      if (confirm(t("Delete this draft? The published course is not affected.", "¿Borrar este borrador? El curso publicado no cambia."))) act(async () => { await importApi("discard", { token: d.token }); await loadSaved(); });
    }, false, { disabled: createState.busy })))));
  card.id = "saved-drafts";
  return card;
}
async function importApi(action, body) {
  const r = await fetch("/api/import/" + action, { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body), signal: AbortSignal.timeout(120000) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw Error(problem(j.error) || `HTTP ${r.status}`);
  if (["revise", "review", "proposal", "open"].includes(action) && (!j.draft || !j.token)) throw Error(t("Incomplete answer from the server.", "Respuesta incompleta del servidor."));
  if (j.draft) { createState.draft = j.draft; createState.token = j.token; }
  return j;
}
async function revise() {
  try {
    await importApi("revise", { id });
    Object.assign(createState, { revising: true, publishedId: "", error: "" });
    show("create");
  } catch (e) { $("notice").textContent = e.message; }
}
// Every decision is stored in the draft and recalculated by the server.
async function change(action, body) {
  createState.busy = true;
  if (action !== "plan") createState.touched = true;
  refresh();
  try { await importApi(action, { token: createState.token, ...body }); createState.error = ""; }
  finally { createState.busy = false; refresh(); }
}
async function publish() {
  if (createState.publishing) return;
  Object.assign(createState, { publishing: true, error: "" });
  refresh();
  try {
    // Somebody who asked for more material is shown where to look for it.
    createState.wanted = !!createState.draft.plan && createState.draft.plan.search !== "no" && !!createState.draft.report?.missing?.some(x => ["theory", "single", "official"].includes(x.id));
    const j = await importApi("publish", { token: createState.token });
    createState.saved = createState.saved.filter(d => d.token !== createState.token);
    Object.assign(createState, { publishedId: j.id, links: "", notes: "", files: [], draft: null, token: "", revising: false, step: "material", plan: null, title: "", id: "", idTouched: false, stage: "review", made: "", previous: null, unsaved: j.plan === false });
    await fetchCatalog();
    chrome();
  } catch (e) { createState.error = e.message; }
  createState.publishing = false;
  if (createState.publishedId) show("create"); else refresh();
}
function draftView(draft, adding) {
  const { busy, publishing } = createState;
  const list = (name, items, line) => items?.length ? el("div", "", el("h3", "", name + " · " + items.length), el("ul", "", items.slice(0, 40).map(x => el("li", "", line(x))))) : null;
  const root = el("div", "stack");
  root.id = "draft-preview";
  const stat = (n, name) => el("div", "draft-stat", el("strong", "", String(n)), info(name));
  const total = x => (draft[x] || []).length;
  root.append(box(head(draft.title || draft.id), info(`${draft.id} · ${String(draft.lang || "").toUpperCase()}`), el("div", "draft-stats",
    draft.review ? [stat(Object.keys(draft.review.sources).length, t("Sources", "Fuentes")), stat(total("units"), t("Chapters", "Capítulos")), stat(total("labs"), "Labs")]
      : stat(total("lessons"), t("Lessons", "Lecciones")), createState.revising ? null : stat(total("cards"), t("Flashcards", "Tarjetas")))));
  if (total("warnings")) root.append(el("div", "note", el("strong", "", t("Import warnings", "Avisos de importación")), el("ul", "", draft.warnings.map(w => el("li", "", w)))));
  if (draft.report && !createState.revising) root.append(row(btn(t("See the report", "Ver el informe"), () => { createState.stage = "report"; show("create"); }, false, { id: "see-report", disabled: busy || publishing })));
  if (draft.review) {
    const send = decisions => change("review", { decisions }).then(() => true, e => { createState.error = e.message; refresh(); return false; });
    root.append(modules.review(draft, Object.assign(send, { token: createState.token, apply: change }), busy || publishing));
  }
  if (!createState.revising) root.append(detail(t("Imported material", "Material importado"),
    list(t("Lessons", "Lecciones"), draft.lessons, l => l.title), list(t("Objectives", "Objetivos"), draft.objectives, o => o),
    list(t("Flashcards", "Tarjetas"), draft.cards, c => c.question), list(t("Exercises", "Ejercicios"), draft.exercises, x => x.title)));
  const left = draft.review?.blockers.length || 0;
  root.append(el("div", "publish-bar row",
    btn(publishing ? t("Publishing…", "Publicando…") : createState.revising ? t("Save changes", "Guardar cambios") : adding ? t("Add to course", "Añadir al curso") : t("Publish course", "Publicar curso"),
      publish, true, { id: "create-publish-btn", disabled: publishing || busy || left > 0 }),
    btn(t("Discard draft", "Descartar borrador"), async () => {
      const gone = importApi("discard", { token: createState.token }).catch(() => {});
      Object.assign(createState, { draft: null, token: "", error: "" });
      if (createState.revising) { createState.revising = false; show("plan"); } else show("create");
      await gone; await loadSaved();
      if (page === "create" && !createState.draft) show("create");
    }, false, { id: "create-discard-btn", disabled: publishing || busy }),
    left ? info(left + t(" pending", left === 1 ? " pendiente" : " pendientes")) : null));
  return root;
}
const hasMaterial = () => !!(createState.links?.trim() || createState.notes?.trim() || createState.files?.length || createState.folder);
// Where the learner is on the way to a course.
function steps() {
  const at = createState.publishedId ? 4 : createState.draft ? createState.stage === "report" ? 2 : 3 : createState.step === "answers" ? 1 : 0;
  return el("ol", "steps-line", [t("Material", "Material"), t("Questions", "Preguntas"), t("Report", "Informe"), t("Review", "Revisión")].map((name, i) => {
    const x = el("li", i < at ? "done" : i === at ? "now" : "", el("span", "", i < at ? "✓" : String(i + 1)), name);
    if (i === at) x.setAttribute("aria-current", "step");
    return x;
  }));
}
// Reads the material and prepares the draft. AI is off unless the learner asks for it from the report.
// Waits for the import on the server. Losing the connection for a while does not stop it.
async function finished(key) {
  for (let misses = 0;;) {
    let job;
    try { job = await StudyAcademy.ask({}); misses = 0; }
    catch (e) { if (++misses > 40) throw Error(t("No connection with the server. It goes on by itself: come back later.", "Sin conexión con el servidor. Él sigue solo: vuelve más tarde.")); }
    // Another device may have seen it first, or started a different one.
    if (job === null || job && job.key !== key) throw Error(t("This import is no longer the last one. Look for it in your drafts.", "Esta importación ya no es la última. Búscala en tus borradores."));
    if (job && job.state !== "working") {
      if (job.state === "done") await importApi("open", { token: job.token });
      // Seen only by who is here. On another page the notice tells it.
      if (page === "create") StudyAcademy.ask({ seen: job.key }).catch(() => {});
      if (job.state !== "done") throw Error(problem(job.error));
      return;
    }
    await new Promise(r => setTimeout(r, 1000));
  }
}
// Back on this page while an import runs, or from the notice that it ended.
async function resume() {
  const job = await StudyAcademy.ask({}).catch(() => null);
  if (!job || createState.busy || createState.draft || job.update !== (params.get("view") === "add") || job.update && job.id !== id) return;
  if (job.state === "done" && !params.has("ready")) return;
  createState.busy = true;
  createState.waiting = job.title;
  if (page === "create") show("create");
  try {
    await finished(job.key);
    Object.assign(createState, { made: "", touched: false, stage: "report" });
    await loadSaved();
  } catch (e) { createState.error = e.message; }
  Object.assign(createState, { busy: false, waiting: "" });
  if (page === "create") show("create"); else StudyAcademy.watch(() => page === "create");
}
async function analyse(adding, ai, replaces) {
  const direct = !!(createState.links?.trim() || createState.notes?.trim() || createState.files?.length);
  Object.assign(createState, { busy: true, error: "", publishedId: "" });
  show("create");
  try {
    const selected = createState.files || [];
    if (selected.length > 12 || selected.reduce((n, f) => n + f.size, 0) > 16000000)
      throw Error(t("Maximum 12 files and 16 MB", "Máximo 12 archivos y 16 MB"));
    const { job } = await importApi("draft", {
      append: adding,
      folder: direct ? "" : createState.folder,
      links: (createState.links || "").split(/\r?\n/).map(x => x.trim()).filter(Boolean),
      notes: createState.notes || "",
      files: await Promise.all(selected.map(upload)),
      id: createState.id,
      title: createState.title.trim(),
      lang: createState.lang === "es" ? "es" : "en",
      lab: createState.lab,
      ai,
      background: true,
      ...(replaces ? { replaces } : {}),
      transcribe: !!createState.transcribe,
      ...(adding ? {} : { plan: createState.plan, videos: createState.plan.videos !== false }),
    });
    createState.waiting = createState.title.trim() || createState.id;
    if (page === "create") show("create");
    await finished(job.key);
    createState.made = createState.token;
    createState.touched = false;
    createState.stage = "report";
    createState.previous = null;
  } catch (err) {
    createState.error = err.message || t("Could not generate draft.", "No se pudo generar el borrador.");
  } finally {
    createState.busy = false;
    createState.waiting = "";
    if (page === "create") show("create");
  }
}
function create() {
  const adding = !!id && params.get("view") === "add";
  if (!createState.lang) createState.lang = lang;
  if (!createState.loaded && !createState.loading) { loadInbox(); return; }
  // No form until the folders are known. Drawing it twice would lose what is typed in between.
  if (!createState.loaded) return void view.append(info(t("Loading…", "Cargando…")));

  const root = el("div", "stack");
  root.id = "create-course-view";
  view.append(root);

  if (createState.waiting) {
    const wait = el("div", "note row", el("span", "job-dot"), el("span", "grow", t("Reading the material of ", "Leyendo el material de ") + createState.waiting + t(". A long course takes a few minutes. You can leave this page: it goes on, and you will be told how it ends.", ". Un curso largo tarda unos minutos. Puedes salir de esta página: sigue solo y te aviso de cómo acaba.")));
    wait.id = "create-waiting";
    wait.setAttribute("role", "status");
    root.append(wait);
  }
  if (createState.error) {
    const alertBox = el("div", "note", createState.error);
    alertBox.setAttribute("role", "alert");
    root.append(alertBox);
  }
  if (createState.publishedId) {
    const pubCard = box(
      head(createState.publishedId === id ? t("Course updated", "Curso actualizado") : t("Course published", "Curso publicado")),
      info(createState.publishedId === id ? t("Your progress is untouched. Chapters that changed are marked.", "Tu progreso sigue igual. Los capítulos que han cambiado quedan marcados.") : createState.publishedId),
      createState.unsaved ? el("p", "note", t("The course is ready, but your plan could not be saved. Set it again in Settings.", "El curso está listo, pero no se ha podido guardar tu plan. Vuelve a ponerlo en Ajustes.")) : null,
      row(
        btn(t("Open course", "Abrir curso"), () => switchCourse(createState.publishedId), true, { id: "create-open-btn" }),
        createState.wanted ? btn(t("Search for free material", "Buscar material libre"), () => { location.href = "index.html?course=" + encodeURIComponent(createState.publishedId) + "&view=add&find"; }, false, { id: "create-find" }) : null,
        btn(t("Create another", "Crear otro"), () => { createState.publishedId = ""; createState.idTouched = false; show("create"); }),
      ),
    );
    pubCard.id = "create-published";
    root.append(pubCard);
  }
  if (!adding && !createState.revising) root.prepend(steps());
  // Only the material this draft was made from can make it again, not whatever is selected now.
  // Its decisions belong to it, so making it again starts the review from zero.
  const sure = () => !createState.touched || confirm(t("The draft will be prepared again and what you decided in the review will be lost. Continue?", "El borrador se preparará de nuevo y se perderá lo que has decidido en la revisión. ¿Seguir?"));
  const own = !adding && createState.made === createState.token && hasMaterial();
  if (createState.draft?.report && createState.stage === "report" && !createState.revising) return void root.append(survey.report(createState.draft, {
    busy: createState.busy,
    edit: patch => change("plan", { plan: { ...createState.plan, ...createState.draft.plan, ...patch } }).catch(e => { createState.error = e.message; show("create"); }),
    next: () => { createState.stage = "review"; show("create"); },
    // Without its material at hand a draft could not be made again, so there is no way back from it.
    back: !own ? null : () => {
      if (!sure()) return;
      // The material is read again with the new answers. This draft stays saved until the next one is ready.
      createState.previous = { token: createState.token, id: createState.draft.id };
      Object.assign(createState, { plan: { ...StudySurvey.DEFAULTS, ...createState.draft.plan }, title: createState.draft.title, id: createState.draft.id, idTouched: true, lang: createState.draft.lang, lab: createState.draft.lab, draft: null, token: "", step: "answers" });
      show("create");
    },
    again: own ? () => {
      if (!sure()) return;
      if (catalog.ai === "api" && !confirm(t("Excerpts of your material will be sent to the configured AI service. It may charge for it. Continue?", "Se enviarán fragmentos de tu material al servicio de IA configurado, que puede cobrarlo. ¿Seguir?"))) return;
      const token = createState.token;
      analyse(adding, true, token);
    } : null,
  }));
  if (createState.draft) return void root.append(draftView(createState.draft, adding));
  if (!createState.plan) createState.plan = { ...StudySurvey.DEFAULTS };

  if (adding) {
    createState.id = id;
    createState.idTouched = true;
  }
  const idInput = input("linux-basics", createState.id, false, { id: "create-id", type: "text", pattern: "[a-z0-9][a-z0-9\\-]{0,39}", required: true });
  idInput.required = false;
  idInput.oninput = () => { createState.id = idInput.value; createState.idTouched = true; };
  const titleInput = input(t("Course title", "Título del curso"), createState.title, false, { id: "create-title", type: "text" });
  titleInput.oninput = () => {
    createState.title = titleInput.value;
    if (!createState.idTouched) idInput.value = createState.id = slugifyFolder(titleInput.value);
  };
  const folderSel = select(
    t("Inbox folder", "Carpeta en inbox/"),
    createState.folders.length + createState.free.length + createState.examples.length ? [...createState.folders.map(f => [f, f]), ...createState.free.map(f => [f, f]), ...createState.examples.map(f => [f, t("Example · ", "Ejemplo · ") + f])] : [["", t("No folders found in inbox/.", "No hay carpetas en inbox/.")]],
    createState.folder,
    val => {
      createState.folder = val;
      if (!createState.idTouched) {
        createState.id = slugifyFolder(val);
        idInput.value = createState.id;
      }
      if ($("free-delete")) $("free-delete").hidden = !createState.free.includes(val);
    },
    { id: "create-folder", disabled: !(createState.folders.length + createState.free.length + createState.examples.length) || createState.busy },
  );
  const langSel = select(t("Course language", "Idioma del curso"), [["es", "Español (es)"], ["en", "English (en)"]], createState.lang, v => { createState.lang = v; }, { id: "create-lang" });
  const labSel = select(t("Lab provider", "Proveedor de laboratorio"), [
    ["theory", t("Theory only", "Solo teoría")], ["ssh", "SSH"], ["docker", "Docker"],
    ["kubernetes", "Kubernetes"], ["openshift", "OpenShift"], ["proxmox", "Proxmox"],
  ], createState.lab, v => { createState.lab = v; }, { id: "create-lab" });

  const aiChk = el("input", ""); aiChk.type = "checkbox"; aiChk.id = "create-ai"; aiChk.checked = createState.ai;
  aiChk.onchange = () => { createState.ai = aiChk.checked; };
  const trChk = el("input", ""); trChk.type = "checkbox"; trChk.id = "create-transcribe"; trChk.checked = createState.transcribe;
  trChk.onchange = () => { createState.transcribe = trChk.checked; };

  const field = (forId, labelText, ctrl) => {
    const lbl = el("label", "", labelText);
    lbl.htmlFor = forId;
    return el("div", "create-field", lbl, ctrl);
  };
  const links = input("https://…", createState.links || "", true, {id:"source-links"});
  links.oninput = () => { createState.links = links.value; };
  const queue = el("div", "stack");
  const jobKey = "study-download:" + (adding ? id : "new");
  async function checkJob() {
    try {
      const job = JSON.parse(read(jobKey) || "null");
      if (!job) return;
      const r = await fetch("/api/import/jobs/" + encodeURIComponent(job.job));
      if (!r.ok) throw Error();
      const {status} = await r.json();
      if (status === "ready") {
        createState.folder = job.folder;
        write(jobKey, "");
        createState.links = "";
        await loadInbox();
      } else queue.append(info(job.provider + " · " + (status === "pending" ? t("Pending", "Pendiente") : t("Failed", "Ha fallado"))));
    } catch { queue.append(info(t("Job unavailable", "Solicitud no disponible"))); }
  }
  if (catalog.downloaders?.length) {
    queue.append(info(catalog.downloaders.join(" · ")),row(btn(t("Request download", "Solicitar descarga"), async () => {
      if (!confirm(t("Send one authorised link to your configured downloader?", "¿Enviar un enlace autorizado al descargador configurado?"))) return;
      try {
        const r = await fetch("/api/import/download", {method:"POST",headers:{"Content-Type":"application/json"},
          body:JSON.stringify({url:links.value.trim()})});
        if (!r.ok) throw Error();
        write(jobKey, JSON.stringify(await r.json()));
        await checkJob();
      } catch { queue.append(info(t("Unsupported link or missing adapter", "Enlace incompatible o conector ausente"))); }
    }),btn(t("Check download","Consultar descarga"),checkJob)));
  }
  const notesField = input(t("Paste your notes", "Pega tus apuntes"), createState.notes || "", true, {id:"source-notes"});
  notesField.oninput = () => { createState.notes = notesField.value; };
  const files = el("input","");
  files.id = "source-files";
  files.type = "file";
  files.multiple = true;
  const names = info((createState.files || []).map(f => f.name).join(" · "));
  files.onchange = () => {
    createState.files = [...files.files];
    names.textContent = createState.files.map(f => f.name).join(" · ");
  };
  const answers = !adding && createState.step === "answers", busy = createState.busy;
  const checks = [adding && catalog.ai !== "offline" ? el("label", "", aiChk, catalog.ai === "api" ? t("Send excerpts to the configured AI API", "Enviar fragmentos a la API de IA configurada") : t("Use local AI", "Usar IA local")) : null,
    catalog.transcribe && (adding || createState.scan?.silent) ? el("label", "", trChk, t("Transcribe audio/video", "Transcribir audio/vídeo")) : null].filter(Boolean);
  const form = answers ? el("form", "stack",
    box(head(t("Your course", "Tu curso")), el("div", "create-grid",
      field("create-title", t("Course title", "Título del curso"), titleInput),
      field("create-lang", t("Course language", "Idioma del curso"), langSel),
      field("create-lab", t("Where will you practise?", "¿Dónde vas a practicar?"), labSel),
      field("create-id", t("Short name for the address", "Nombre corto para la dirección"), idInput))),
    box(head(t("You and your time", "Tú y tu tiempo")), survey.planQuestions(createState.plan)),
    box(head(t("Material and help", "Material y ayuda")), survey.sourceQuestions(createState.plan, createState.scan), checks.length ? el("div", "create-checks", checks) : null),
    row(btn(busy ? t("Reading your material…", "Leyendo tu material…") : t("Analyse the material", "Analizar el material"), null, true, { id: "create-draft-btn", type: "submit", disabled: busy }),
      btn(t("Back", "Volver"), () => { createState.step = "material"; show("create"); }, false, { id: "create-back", disabled: busy })),
  ) : el("form", "stack",
    adding ? head(courseMeta.title) : null,
    field("source-files", t("Files · 16 MB total", "Archivos · 16 MB en total"), files), names,
    field("source-notes", t("Notes", "Apuntes"), notesField),
    field("source-links", t("Links · one per line", "Enlaces · uno por línea"), links),
    info(t("Links are references. Upload the document to study its contents.", "Los enlaces son referencias. Sube el documento para estudiar su contenido.")),
    queue,
    field("create-folder", t("Or a folder on the server, for books and videos", "O una carpeta del servidor, para libros y vídeos"), folderSel),
    info(t("Files, notes and links take priority over the folder.", "Los archivos, apuntes y enlaces tienen prioridad sobre la carpeta.")),
    checks.length ? el("div", "create-checks", checks) : null,
    row(btn(busy ? t("Reading your material…", "Leyendo tu material…") : adding ? t("Generate draft", "Generar borrador") : t("Next", "Siguiente"), null, true, {
      id: adding ? "create-draft-btn" : "create-next", type: "submit", disabled: busy,
    })),
  );
  form.id = "create-course-form";
  form.onsubmit = async e => {
    e.preventDefault();
    const stop = text => { createState.error = text; show("create"); };
    if (!hasMaterial()) return stop(t("Add some material first: files, notes, links or a folder.", "Añade antes algo de material: archivos, apuntes, enlaces o una carpeta."));
    if (adding) return analyse(true, !!createState.ai);
    if (!answers) {
      const direct = !!(createState.links?.trim() || createState.notes?.trim() || createState.files?.length);
      createState.error = "";
      const kind = name => /\.(vtt|srt)$/i.test(name) ? "subtitles" : /\.(mp4|webm|mkv|mov)$/i.test(name) ? "video" : /\.(mp3|wav|m4a)$/i.test(name) ? "audio" : "other";
      if (direct) {
        const kinds = {};
        for (const f of createState.files || []) kinds[kind(f.name)] = (kinds[kind(f.name)] || 0) + 1;
        const stem = f => f.name.replace(/(?:\.[a-z]{2})?\.[^.]+$/i, "");
        const told = new Set((createState.files || []).filter(f => kind(f.name) === "subtitles").map(stem));
        createState.scan = { kinds, silent: (createState.files || []).filter(f => ["audio", "video"].includes(kind(f.name)) && !told.has(stem(f))).length };
      } else {
        const folder = createState.folder;
        if (createState.scanning) return;
        createState.scanning = true;
        try { createState.scan = await importApi("scan", { folder }); } catch (err) { return stop(err.message); } finally { createState.scanning = false; }
        if (createState.folder !== folder || page !== "create") return;
      }
      if (!createState.title && !direct) createState.title = (createState.folder[0].toUpperCase() + createState.folder.slice(1)).replace(/[-_]+/g, " ");
      createState.step = "answers";
      return show("create");
    }
    createState.id = (createState.id.trim() || slugifyFolder(createState.title)).toLowerCase();
    if (!/^[a-z0-9][a-z0-9-]{0,39}$/.test(createState.id)) return stop(t("Give the course a title and a short name with lowercase letters, numbers and hyphens.", "Pon un título y un nombre corto con minúsculas, números y guiones."));
    const old = createState.previous;
    analyse(false, false, old?.id === createState.id ? old.token : "");
  };
  if (answers) return void root.append(form);
  root.append(...[savedDrafts(adding)].filter(Boolean), box(
    adding ? null : head(t("What do you want to learn from?", "¿Con qué material quieres aprender?")),
    adding ? info(t("Review additions before saving. Your progress stays intact.", "Revisa las novedades antes de guardar. Tu progreso se conserva.")) : null,
    form,
    createState.examples.includes(createState.folder) ? info(t("Invented material to try the whole flow. It contains no real courses.", "Material inventado para probar el recorrido completo. No contiene cursos reales.")) : null,
    row(btn(t("Refresh folders", "Actualizar carpetas"), loadInbox, false, { disabled: createState.loading || busy }),
      createState.free.length ? btn(t("Delete this folder", "Borrar esta carpeta"), async () => {
        if (!confirm(t("The material brought to this folder will be deleted. Courses that already use it keep their text. Continue?", "Se borrará el material traído a esta carpeta. Los cursos que ya lo usan conservan su texto. ¿Seguir?"))) return;
        try { await importApi("remove", { folder: createState.folder }); createState.folder = ""; await loadInbox(); }
        catch (e) { createState.error = e.message; show("create"); }
      }, false, { id: "free-delete", disabled: busy, hidden: !createState.free.includes(createState.folder) }) : null),
  ), finder.view(adding ? courseMeta.title : createState.title, params.has("find")));
  if (!adding) {
    const file=input("*.study.json","",false,{type:"file",id:"package-file"});
    file.accept=".json";
    root.append(detail(t("Import portable course","Importar curso portable"),info(privacy()),file,
      btn(t("Review package","Revisar paquete"),async()=>{
        if(createState.busy || !file.files.length) return;
        createState.busy=true;
        createState.error=""; createState.token=""; createState.draft=null;
        const src=file.files[0];
        show("create");
        try {
          if(src.size>16000000) throw Error();
          await importApi("draft",{package:JSON.parse(await src.text()),id:createState.id.trim()||undefined});
        } catch {createState.error=t("Check package (16 MB) and choose an unused course ID.","Revisa el paquete (16 MB) y elige un ID de curso libre.");}
        finally {createState.busy=false;show("create");}
      })));
  }
}
function buildDeck() {
  const unique = new Map();
  for (const c of [...(course.cards || []), ...(state.extra || [])]) {
    const k = JSON.stringify(["card", c.source, c.question]);
    unique.set(k, { ...c, key: k });
  }
  cards = [...unique.values()];
  exercises = (course.exercises || []).map(c => ({
    question: c.title + " · " + c.task,
    answer: c.answer,
    key: JSON.stringify(["exercise", c.title, c.task]),
  }));
}
StudyAcademy.setup({ lang: () => lang, leave, catalog: () => catalog });
const finder = StudyFinder({ el, btn, row, info, input, t, lang: () => lang, api: importApi, done: async folder => {
  createState.folder = folder;
  // "Libre - Kubernetes (2)": the name of a folder, not of a course.
  const name = folder.replace(/^\w+ - | \(\d+\)$/g, "");
  if (name && !createState.title) createState.title = name[0].toUpperCase() + name.slice(1);
  if (!createState.idTouched) createState.id = slugifyFolder(name);
  await loadInbox();
} });
const survey = StudySurvey({ el, btn, row, info, box, head, icon, t, lang: () => lang, catalog: () => catalog });
const modules = StudyModules({ el, icon, btn, box, row, tutor, p, info, detail, select, input, t, excerpt, copyBox, kicker, ring, view, show, refresh, save, jot, lessonKey, revise,
  course: () => course, meta: () => courseMeta, cover, cards: () => cards, grade, many, state: () => state, page: () => page, id: () => id });
const backup = StudyBackup({ el, btn, box, row, p, info, detail, input, t, copyBox, view, show, page: () => page, reload: fetchCatalog });
async function boot() {
  document.addEventListener("keydown", e => { if (e.key === "Escape") setMenu(false); if (keyFn) keyFn(e); });
  $("btn-menu").onclick = () => setMenu(!document.body.classList.contains("nav-open"));
  $("scrim").onclick = () => setMenu(false);
  const scrolled = () => document.body.classList.toggle("scrolled", scrollY > 40);
  addEventListener("scroll", scrolled, { passive: true });
  scrolled();
  window.addEventListener("storage", e => {
    if (e.key === "study-theme" && (e.newValue === "light" || e.newValue === "dark")) applyTheme(e.newValue);
  });
  try {
    try {
      const auth = await fetch("/api/auth", { cache: "no-store" });
      if (auth.ok) {
        const aj = await auth.json();
        if (aj.required && !aj.ok) { location.replace("/login.html"+(params.has("course")?"?course="+encodeURIComponent(params.get("course")):"")); return; }
      }
    } catch {}
    await fetchCatalog();
    const available = catalog.courses;
    createState.lab=catalog.defaultLab || "theory";
    const preferred = read("study-language") || (catalog.autoLang ? navigator.language.slice(0, 2).toLowerCase() : catalog.lang);
    lang = preferred === "es" ? "es" : "en";
    applyTheme(initialTheme());
    const reqCourse = params.get("course");
    const reqView = params.get("view");
    // Links made for the RHCSA front page still open their scenario.
    if (!reqCourse && !reqView && /^#scenario=/.test(location.hash) && available.some(c => c.native)) return location.replace("../index.html?course=rhcsa" + location.hash);
    if (!reqView && !params.get("q") && !available.some(c => c.id === reqCourse)) {
      await academy();
      window.addEventListener("focus", academy);
      window.addEventListener("pageshow", e => { if (e.persisted) academy(); });
      return;
    }
    const savedCourse = read("study-active-course");
    id = available.find(c => c.id === reqCourse)?.id
      || available.find(c => c.id === savedCourse && c.id !== "rhcsa")?.id
      || available.find(c => c.id !== "rhcsa")?.id
      || available[0]?.id;
    if (available.find(c => c.id === id)?.native && !["create","add"].includes(params.get("view"))) {
      location.replace(`../index.html?course=rhcsa`);
      return;
    }
    // Creating a course is not part of any other course. The credits and the copy belong to all of them.
    if (["create", "credits", "backup"].includes(reqView)) id = undefined;
    if (id) write("study-active-course", id);
    courseMeta = available.find(c => c.id === id) || null;
    chrome();
    if (!id || courseMeta?.native) {
      course = { title: "Study Lab", lang, lessons: [], cards: [], exercises: [], warnings: [] };
      state = freshState();
      cards = []; exercises = [];
      show(["credits", "backup"].includes(reqView) ? reqView : "create");
      return;
    }
    const [loadedCourse, loadedScenarios] = await Promise.all([fetchCourseOverview(id), fetchScenarios(id), modules.loadEnv()]);
    try {
      const result = await fetch("/courses/" + encodeURIComponent(id) + "/data/cheats.json");
      if (result.ok) sheets = (await result.json()).sheets.filter(s => s.title && Array.isArray(s.rows));
    } catch { sheets = await StudyPWA.request(id,"sheets").catch(()=>[]); }
    course = loadedCourse;
    scenarios = loadedScenarios;
    if (!scenarios.length && !course.labs?.length) {
      const provider=course.lab || courseMeta.labProvider || "theory";
      const sandbox={
        docker:t("disposable container","contenedor desechable"),
        ssh:t("test VM","VM de pruebas"),proxmox:t("isolated VM clone","clon aislado de VM"),
        kubernetes:t("test namespace","namespace de pruebas"),openshift:t("test project","proyecto de pruebas")
      }[provider] || t("paper simulation","simulación sobre papel");
      scenarios=course.lessons.slice(0,12).map((lesson,i)=>({
        id:"guide-"+lessonKey(lesson),title:lesson.title,kind:provider,minutes:20,
        statement:lesson.summary || course.objectives?.[i] || lesson.title,
        tasks:[
          t("Describe the initial state and rollback in a ","Describe el estado inicial y la vuelta atrás en un ")+sandbox+".",
          course.exercises?.[i]?.task || t("Design a minimal example for ","Diseña un ejemplo mínimo para ")+lesson.title,
          t("Predict the result, test a failure case and record evidence.","Predice el resultado, prueba un caso de fallo y guarda evidencias."),
          t("Explain how to restore the initial state. Nothing runs automatically.","Explica cómo restaurar el estado inicial. Nada se ejecuta automáticamente.")
        ],solution:course.exercises?.[i]?.answer
      }));
    }
    key = "study-v1:" + id;
    state = freshState();
    try { state = normalizeState(JSON.parse(read(key) || "{}")); } catch {}
    syncBase=getSyncMeta().base ?? null;
    await pullProgress(true);
    paintSync();
    buildDeck();
    const refreshFromServer = async () => {
      if (syncBusy || (syncOnline && getSyncMeta().dirty)) return;
      if (await pullProgress(false)) {
        buildDeck();
        if (page !== "create") refresh();
      }
    };
    window.addEventListener("online", async()=>{ if (!syncBusy && await pullProgress(false)) {buildDeck(); if (page !== "create") refresh();} });
    window.addEventListener("focus", refreshFromServer);
    document.addEventListener("visibilitychange", () => { if (!document.hidden) refreshFromServer(); });
    const q = (params.get("q") || "").slice(0, 2000);
    // The academy starts the session itself. Once taken, a reload does not start another one.
    const begin = params.has("start");
    if (begin) {
      params.delete("start");
      history.replaceState(null, "", "?" + params);
    }
    StudyFlow.setup(flow());
    show(["add","create"].includes(reqView) ? "create" : reqView || (q ? "find" : "plan"), q);
    if (begin && agenda(0).length) StudyFlow.start();
  } catch {
    view.replaceChildren(info(retry()), btn(t("Retry", "Reintentar"), boot));
  }
}
// The language is known once it has started.
boot().finally(() => StudyAcademy.watch(() => page === "create"));
})();
