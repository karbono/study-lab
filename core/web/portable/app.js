"use strict";
(() => {
const $ = id => document.getElementById(id);
const viewEl = $("view"), params = new URLSearchParams(location.search);
let view = viewEl;
let lang = "en", theme = "light", course, courseMeta = null, id, catalog = { courses: [], lang: "en" }, key, state, cards, exercises, scenarios = [], page = "plan", timer, keyFn = null, epoch = 0;
let renderedSpot = "", navSig = "", dockSig = "";
let sheets = [];
let deletingCourse = false;
let syncBase = null, syncOnline = false, syncTimer = null, syncBusy = false, syncPending = false, syncHeld = false, pendingNotice = "";
const createState = {
  loaded: false, loading: false, folders: [], free: [], examples: [], saved: [], folder: "", id: "", idTouched: false,
  title: "", lang: "", lab: "theory", ai: false, transcribe: false,
  step: "material", scan: null, plan: null, stage: "review",
  busy: false, publishing: false, revising: false, error: "", draft: null, token: "", publishedId: "", publishedTitle: "",
  made: "", previous: null,
  mode: "path", modeInit: false, pathsData: null, pathsError: "", pathArea: "", pathQuery: "",
  selectedPath: null, objectives: [], pathId: "", brought: [], picked: false, none: false, usedFolders: [], kept: null, topicOf: "", publishingExample: "",
  topic: "", seek: [], found: null, keep: [], omit: [], answers: {}, later: [],
  publishedLab: "", publishedPath: "", readyLang: "", readyOpen: "",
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
    if (await StudyFlow.copy(text)) b.textContent = t("Copied", "Copiado");
    else { getSelection().selectAllChildren(b.previousSibling); b.textContent = t("Selected", "Seleccionado"); }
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
// Another site opens apart: what is half done here stays.
function outside(text, href) {
  const a = link(text, href);
  a.target = "_blank";
  a.rel = "noopener noreferrer";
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
  if (attrs.autocomplete) x.autocomplete = attrs.autocomplete;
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
let storageWarning = "";
function paintSync() {
  const dot = $("sync-dot"), dirty = !!getSyncMeta().dirty;
  const [text, cls, title] = catalog.offline || !syncOnline ? [t("Only here", "Solo aquí"), "off", t("No server now. Progress stays in this browser and is sent later.", "Sin servidor ahora. El progreso queda en este navegador y se envía después.")]
    : storageWarning ? [t("Disk full", "Disco lleno"), "off", storageWarning]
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
  if (syncOnline && id && !syncHeld) {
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
  if (deletingCourse || syncHeld || !syncOnline || !id) return false;
  if (syncBusy) {
    syncPending = true;
    return false;
  }
  syncBusy = true;
  clearTimeout(syncTimer);
  const snapshot = JSON.stringify(state);
  const payload = JSON.parse(snapshot);
  const base = syncBase;
  let held = false;
  try {
    const r = await fetch(`/api/progress?course=${encodeURIComponent(id)}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ state: payload, base }),
    });
    const j = await r.json().catch(() => null);
    if (r.status === 507) {
      storageWarning = t("Progress could not be saved. Free up space on the server and keep this tab open.",
        "No se ha podido guardar el progreso. Libera espacio en el servidor y mantén abierta esta pestaña.");
      $("notice").textContent = storageWarning;
      paintSync();
      return false;
    }
    if (storageWarning && (r.ok || r.status === 409)) {
      if ($("notice").textContent === storageWarning) $("notice").textContent = "";
      storageWarning = "";
    }
    // A course set aside or deleted must not be written back into existence.
    if (r.status === 410) {
      held = true;
      syncHeld = true;
      $("notice").textContent = j?.error === "This course no longer exists"
        ? t("This course no longer exists. What you study here stays only on this device.",
          "Este curso ya no existe. Lo que estudies aquí se queda solo en este dispositivo.")
        : t("This course has been set aside. What you study now stays only on this device. You can bring it back from the academy.",
          "Este curso está apartado. Lo que estudies ahora se queda solo en este dispositivo. Puedes recuperarlo desde la academia.");
      return false;
    }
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
      if (page !== "create") refresh();
      $("notice").textContent = msg;
      return false;
    }
  } catch (err) {
    if (!navigator.onLine || err instanceof TypeError) {
      syncOnline = false;
      paintSync();
    }
  }
  finally {
    syncBusy = false;
    if (!held && syncPending && getSyncMeta().dirty) {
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
async function studyRequest(action, opts = {}, signal) {
  let result;
  try { result = await fetch("/api/study", action ? {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ course: id, action, lang, ...opts }), signal: signal || AbortSignal.timeout(120000),
  } : { cache: "no-store" });
  } catch (e) { if (e instanceof TypeError) return StudyPWA.request(id,action,opts); throw e; }
  if (!result.ok) throw Object.assign(Error(`HTTP ${result.status}`), {code:[401,403].includes(result.status) ? "signin" : [429,503].includes(result.status) ? "busy" : "invalid"});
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
// The pages that go with each thing the learner may leave out of a course.
const PART_OF = { labs: "exercises", scenarios: "exercises", practice: "exercises", target: "exercises", recall: "tests", mock: "tests", weak: "tests" };
// What this course has. The learner can hide the optional modules in Settings.
function videoLessons(index) {
  const clips = course.recordings;
  const current = clips[index] ? Number(index) : clips.findIndex(c => c.file === state.lastClip);
  const pos = Math.max(0, current), clip = clips[pos];
  const url = file => "/recordings/" + encodeURIComponent(file) + "?course=" + encodeURIComponent(id);
  const stamp = sec => Math.floor(sec / 60) + ":" + String(Math.floor(sec % 60)).padStart(2, "0");
  const player = el("video", "course-player");
  player.controls = player.playsInline = true;
  player.preload = "metadata";
  player.setAttribute("aria-label", clip.title);
  const cues = el("div", "clip-cues");
  if (clip.track) {
    const track = el("track", "");
    track.kind = "subtitles";
    track.srclang = course.lang;
    track.default = true;
    track.onload = () => {
      for (const cue of track.track.cues || []) {
        const jump = btn(stamp(cue.startTime) + "  " + cue.text, () => { player.currentTime = cue.startTime; });
        cues.append(jump);
      }
    };
    track.src = url(clip.track);
    player.append(track);
  }
  if (!isPlainObj(state.clips)) state.clips = {};
  let last = Number(state.clips[clip.file]) || 0;
  player.onloadedmetadata = () => { if (last > 0 && last < player.duration) player.currentTime = last; };
  const remember = () => {
    if (!player.isConnected || !player.readyState) return;
    state.lastClip = clip.file;
    state.clips[clip.file] = last = player.ended ? -1 : Math.round(player.currentTime);
    save(false);
  };
  player.ontimeupdate = () => { if (Math.abs(player.currentTime - last) >= 5) remember(); };
  player.onpause = player.onseeking = player.onseeked = player.onended = remember;
  player.src = url(clip.file);
  const list = el("div", "clip-list", ...clips.map((item, i) => {
    const mark = state.clips[item.file];
    const label = (mark === -1 ? "✓ " : (i + 1) + ". ") + item.title;
    const link = btn(label, () => show("videos", i), pos === i);
    link.append(info((mark > 0 ? stamp(mark) + " / " : "") + stamp(item.seconds)));
    if (pos === i) link.setAttribute("aria-current", "true");
    return link;
  }));
  put(el("div", "course-cinema",
    box(kicker(t("Video ", "Vídeo ") + (pos + 1) + " / " + clips.length), head(clip.title), player,
      row(pos > 0 && btn(t("Previous", "Anterior"), () => show("videos", pos - 1)),
        pos + 1 < clips.length && btn(t("Next video", "Siguiente vídeo"), () => show("videos", pos + 1), true)),
      clip.track && detail(t("Search by timestamp", "Ir a un momento de la transcripción"), cues)),
    box(head(t("Playlist", "Lista de reproducción")), list)));
}
function modulesOf() {
  if (!id || !course || courseMeta?.native) return [];
  const has = {
    videos: course.recordings?.length, exam: false, path: course.units?.length, lessons: !course.units?.length || course.merged, reference: sheets.length, labs: course.labs?.length,
    scenarios: scenarios.length, practice: exercises.length || course.units?.length, target: course.labs?.length, mock: cards.length + exercises.length + (course.labs?.length || 0),
    coverage: course.merged,
  };
  const on = StudySurvey.wanted(courseMeta?.plan);
  return NAV().filter(([, k]) => (!(k in has) || has[k]) && (!PART_OF[k] || on.includes(PART_OF[k])));
}
const shown = k => modulesOf().some(x => x[1] === k) && (REQUIRED.includes(k) || !state.hidden.includes(k));
const ai = StudyAI(t, (opts,signal) => opts.mode === "excerpts" ? studyRequest("search",{query:opts.query},signal) : studyRequest("tutor",opts,signal), source);
const tutor = (task, result) => ai.help(task, typeof result === "function" ? result : null, null, null, catalog.ai === "api");
const setMenu = open => StudyAcademy.openMenu(open);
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
  const SOURCE_PREFIX = {
    notes: () => t("Notes", "Apuntes"),
    references: () => t("References", "Referencias"),
    docs: () => t("Documentation", "Documentación"),
    slides: () => t("Slides", "Diapositivas"),
    examples: () => t("Examples", "Ejemplos"),
    "pasted notes": () => t("Pasted notes", "Apuntes pegados"),
    "apuntes pegados": () => t("Pasted notes", "Apuntes pegados"),
  };
  const clean = raw.replace(/\.(?:json|md|txt|rst|html?|vtt|srt|pdf)$/i, "").replace(/#.*$/, "");
  const parts = clean.split(/\s*\/\s*/).map(s => s.replace(/[_]+/g, " ").trim()).filter(Boolean);
  if (!parts.length) return lang === "es" ? "Fuente" : "Source";
  const cap = s => s ? s[0].toUpperCase() + s.slice(1) : s;
  const first = parts[0].toLowerCase();
  parts[0] = SOURCE_PREFIX[first] ? SOURCE_PREFIX[first]() : cap(parts[0]);
  for (let i = 1; i < parts.length; i++) parts[i] = cap(parts[i]);
  return parts.join(" · ");
}
const normalizeTextAnswer = s => String(s || "").trim().toLowerCase().replace(/\s+/g, " ").replace(/[.!?]+$/, "");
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
function syncTheme() {
  const choice = StudyAcademy.theme();
  theme = StudyAcademy.paintTheme(choice);
  StudyAcademy.syncTheme?.(choice);
  let meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.content = theme === "dark" ? "#10151e" : "#eef4fc";
}
function chrome() {
  let prefs;
  try { prefs = JSON.parse(read("cover:"+id)); } catch {}
  document.body.dataset.page = page;
  document.body.classList.toggle("no-side", !inside());
  if (page !== "academy") appearance = studyStyle(id ? courseMeta : null, id ? prefs : null);
  document.documentElement.lang = lang;
  $("skip").textContent = t("Skip to the content", "Saltar al contenido");
  StudyAcademy.sideNames();
  StudyAcademy.mount({ catalog, current: page !== "academy" && id || "", bar: $("bar"), top: $("top-course") });
  if (inside() && key && state) paintSync();
  const foot = $("foot");
  StudyAcademy.foot(foot, { language: lang, theme: StudyAcademy.theme(),
    extra: inside() ? el("div", "foot-more", NAV().filter(x => ABOUT.includes(x[1])).map(([, k, ic, , label]) => {
      const b = btn("", () => { show(k, undefined, { top: true }); setMenu(false); });
      b.className = "foot-row";
      b.dataset.view = k;
      b.append(el("span", "nav-ic", icon(ic)), el("span", "nav-label", label));
      return b;
    })) : null,
    setLanguage: l => {
      lang = l;
      write("study-language", lang);
      navSig = "";
      dockSig = "";
      chrome();
      if (page === "academy") academy(); else if (course) refresh({ chrome: true });
    },
    setTheme: next => {
      theme = StudyAcademy.setTheme(next);
      syncTheme();
    } });
  StudyPWA.mount({ id: inside() ? id : "", catalog, lang, bar: foot, color: theme === "dark" ? "#10151e" : "#eef4fc" });
}
const cover = () => StudyPhotos.cover(courseMeta);
// The four places of a course. A place with a single page opens it, and one with none is left out.
const PLACES = { practise: ["labs", "scenarios", "practice", "recall"], exams: ["mock", "coverage", "weak"] };
const ABOUT = ["settings", "help"];
const inPlace = k => PLACES[k].filter(shown);
function places(current) {
  const at = current === "plan" ? "plan" : ["path", "lessons", "videos"].includes(current) ? "path" : ["practise", ...PLACES.practise, "target"].includes(current) ? "practise" : ["exams", ...PLACES.exams].includes(current) ? "exams" : "";
  const topics = course.units?.length ? "path" : "lessons";
  const items = [
    ["plan", "today", t("Today", "Hoy"), () => show("plan", undefined, { top: true })],
    ["path", "chapters", t("Topics", "Temas"), () => show(topics, "", { top: true })],
    inPlace("practise").length ? ["practise", "practise", t("Practise", "Practicar"), () => show("practise", undefined, { top: true })] : null,
    inPlace("exams").some(k => k !== "weak") ? ["exams", "exam", courseMeta?.plan?.goal && courseMeta.plan.goal !== "exam" ? t("Check", "Comprobar") : t("Exam", "Examen"), () => show("exams", undefined, { top: true })] : null,
  ].filter(Boolean);
  const sig = JSON.stringify([lang, at, items.map(x => [x[0], x[2]])]);
  if (sig === dockSig) return;
  dockSig = sig;
  StudyAcademy.dock(items, at);
}
function navigation(current) {
  if (!inside()) { dockSig = ""; navSig = ""; StudyAcademy.dock([]); return academyMenu(page); }
  places(current);
  const out = [], badge = {
    path: course?.units?.length ? course.units.filter(modules.done).length + "/" + course.units.length : "",
    labs: course?.labs?.length ? course.labs.filter(l => state.labs[l.id]?.done).length + "/" + course.labs.length : "",
    recall: due().length || "", weak: misses().length || "",
  };
  const visible = modulesOf().filter(x => shown(x[1]) && !ABOUT.includes(x[1]));
  const sig = JSON.stringify([lang, current, placeAdd, badge, visible.map(x => [x[1], x[4]])]);
  if (sig === navSig) return;
  navSig = sig;
  let group = "";
  const add = [];
  if (courseMeta) {
    const b = btn("", () => location.assign("index.html?course=" + encodeURIComponent(id) + "&view=add"), false, { id: "add-material" });
    const added = t("Add material", "Añadir material");
    b.append(el("span", "nav-ic", icon("create")), el("span", "nav-label", added));
    b.dataset.tip = added;
    b.style.setProperty("--c", "#2fbf88");
    if (current === "create" && placeAdd) b.setAttribute("aria-current", "true");
    add.push(b);
  }
  // Settings and help open from «More», like the theme.
  for (const [g, k, ic, color, label] of visible) {
    // What you study ends with a way to bring more of it.
    if (g !== group && group) out.push(...add.splice(0));
    if (g !== group) out.push(el("div", "nav-group", group = g));
    const mark = el("span", "nav-ic", icon(ic)), b = btn("", () => { show(k, k === "path" ? "" : undefined, { top: true }); setMenu(false); });
    mark.setAttribute("aria-hidden", "true");
    b.append(mark, el("span", "nav-label", label));
    b.dataset.tip = label;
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
  $("nav").replaceChildren(...out, ...add);
}
// The menu outside any course.
function academyMenu(current) {
  const link = (name, ic, color, href, on) => {
    const a = el("a", "nav-link", el("span", "nav-ic", icon(ic)), el("span", "nav-label", name));
    a.dataset.tip = name;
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
function offlineFallback(host, retryFn) {
  const showBox = saved => {
    const courses = saved?.courses || [];
    const cards = courses.map(c => Object.assign(
      link(c.title || c.id, "index.html?course=" + encodeURIComponent(c.id)),
      { className: "btn" }
    ));
    host.replaceChildren(box(
      head(t("No connection to the server", "Sin conexión con el servidor")),
      p(courses.length
        ? t("You can still open the courses you saved on this device, or try again.", "Puedes abrir igualmente los cursos que guardaste en este dispositivo, o volver a intentarlo.")
        : t("No courses are saved on this device yet. When the connection is back, open a course and use “Save lessons offline” in the menu.", "Aún no hay cursos guardados en este dispositivo. Cuando vuelva la conexión, abre un curso y pulsa «Guardar lecciones sin conexión» en el menú.")),
      row(...cards, btn(t("Retry", "Reintentar"), retryFn, !courses.length)),
    ));
  };
  if (typeof StudyPWA !== "undefined" && StudyPWA.catalog) {
    StudyPWA.catalog().then(showBox, () => showBox(null));
  } else {
    showBox(null);
  }
}
// The front door: every course, how it goes and what to do today.
async function academy() {
  page = "academy";
  renderedSpot = "";
  dockSig = "";
  navSig = "";
  chrome();
  StudyAcademy.dock([]);
  academyMenu("academy");
  document.title = catalog.brand || "Study Lab";
  try {
    await StudyAcademy.load(catalog);
    if (page !== "academy") return;
    if (viewEl.querySelector(".ac-cover, .course-card, .pan")) {
      StudyFlow.still(viewEl, () => StudyAcademy.view());
    } else {
      viewEl.replaceChildren(...StudyAcademy.view());
    }
    academyMenu("academy");
    window.StudyGuide?.maybeAuto({ lang: () => lang, catalog });
  } catch {
    if (!viewEl.querySelector(".course-card, .pan, .ac-cover")) offlineFallback(viewEl, academy);
  }
}
const EXTRA = {
  reports: () => ["reference", t("Error reports","Avisos de fallos"), t("Review what is saved on this device.","Revisa lo que se guarda en este equipo.")],
  inbox: () => ["archive", t("Received reports","Fallos recibidos"), t("Review and resolve issues.","Revisa y resuelve los fallos.")],
  target: () => ["practice", t("Machines", "Máquinas"), id ? t("Choose where to practise.", "Elige dónde practicar.") : t("Connect and test computers and equipment.", "Conecta y prueba tus equipos.")],
  practise: () => ["practise", t("Practise", "Practicar"), t("What you do stays longer than what you read.", "Lo que haces se queda más que lo que lees.")],
  exams: () => ["exams", t("Exam", "Examen"), t("Find out where you are before the day comes.", "Mira cómo vas antes de que llegue el día.")],
  credits: () => ["credits", t("Credits", "Créditos"), t("Who made what you see and read.", "De quién es lo que ves y lo que lees.")],
  faq: () => ["howto", t("FAQ & guide", "FAQ y guía"), t("Answers about courses, folders, downloaders, AI, machines, SSH, Proxmox, keys, cloud backups, and Telegram bots.", "Respuestas sobre cursos, carpetas, descargadores, IA, máquinas, SSH, Proxmox, claves, copia en la nube y bots de Telegram.")],
  ai: () => ["spark", t("Your AI", "Tu IA"), t("Choose who helps you study.", "Elige quién te ayuda a estudiar.")],
  updates: () => ["updates", t("Updates", "Actualizaciones"), t("Your version and what the new ones bring.", "Tu versión y lo que traen las nuevas.")],
  backup: () => ["backup", t("Your private copy", "Tu copia privada"), t("Courses, progress and notes in a repository that is only yours.", "Cursos, progreso y notas en un repositorio solo tuyo.")],
};
// Each page has its photo. The ones without their own use the cover of the course.
const SCENES = { labs: "servers", scenarios: "cables", practice: "keyboard", recall: "desk", mock: "lecture", target: "datacenter", find: "library", coverage: "map", weak: "blackboard", lessons: "library", reference: "library", create: "library", backup: "datacenter" };
const HANDS = new Set(["labs", "scenarios", "practice", "target"]);
const scene = k => SCENES[k] && (!HANDS.has(k) || StudyPhotos.subject(courseMeta)) ? { id: SCENES[k] } : cover();
// The address of the page. A tab, a filter or typing never reaches here.
let placeItem = "", placeLab = "", placeQuery = "", placeAdd = false;
let historyReady = false, historyQuiet = false, navigating = false, ignorePop = false, overlayWas = false;
let restoreScroll = false, restoreY = 0, heldAside = false, asideTitle = "", openSettingsCard = "";
function holdNav() {
  navigating = true;
  queueMicrotask(() => { navigating = false; });
}
function layerOpen() {
  return document.body.classList.contains("session-on") || !!document.querySelector("dialog[open]");
}
function destination(next, q) {
  const viewName = next === "create" && placeAdd ? "add" : next === "academy" ? "" : (next || "");
  const item = viewName === "path" ? (q === undefined ? placeItem : String(q || "")) : viewName === "labs" ? placeLab : "";
  const query = viewName === "find" ? (q === undefined ? placeQuery : String(q || "")) : "";
  const loose = !id && ["create", "add", "credits", "faq", "backup", "reports", "inbox", "updates", "ai", "target", ""].includes(viewName);
  return StudyPlaces.place({ course: loose ? "" : (id || ""), view: viewName, item, q: query });
}
function hrefOf(dest) {
  const href = location.pathname + (StudyPlaces.address(dest) || "");
  const provider = params.get("provider");
  return dest.view==="target" && !dest.course && ["codex","claude"].includes(provider) ? href+"&provider="+provider : href;
}
function recordPlace(next, q, prevScrollY = window.scrollY) {
  if (!window.StudyPlaces || historyQuiet) return;
  const dest = destination(next, q);
  const href = hrefOf(dest);
  try {
    if (!historyReady) {
      historyReady = true;
      history.replaceState({ kind: "place", ...dest, y: 0 }, "", href);
      return;
    }
    if (history.state?.kind === "overlay") {
      history.replaceState({ kind: "place", ...dest, y: 0 }, "", href);
      overlayWas = false;
      return;
    }
    const from = history.state?.kind === "place" ? history.state : {};
    const entry = StudyPlaces.step(from, dest, "view");
    if (!entry) return;
    if (history.state?.kind === "place") history.replaceState(StudyPlaces.leave(history.state, prevScrollY), "", location.href);
    history.pushState(entry, "", href);
  } catch {}
}
function closeLayer() {
  document.querySelectorAll("dialog[open]").forEach(d => { try { d.close(); } catch {} });
  if (window.StudyFlow?.dismiss) StudyFlow.dismiss();
}
function applyHistory() {
  const st = history.state;
  if (!st || st.kind !== "place" || !window.StudyPlaces) return;
  const dest = StudyPlaces.place(st);
  if ((dest.course || "") !== (id || "")) { location.reload(); return; }
  placeAdd = dest.view === "add";
  restoreScroll = true;
  restoreY = Number(st.y) || 0;
  historyQuiet = true;
  const next = dest.view === "add" ? "create" : (dest.view || (id ? "plan" : "create"));
  const arg = ["path", "labs"].includes(dest.view) ? dest.item || "" : dest.view === "find" ? dest.q : undefined;
  show(next, arg, { quiet: true, history: true });
  if (page === "labs" && arg && course?.labs?.some(l => l.id === arg)) modules.openLab(arg);
  historyQuiet = false;
}
function bindHistory() {
  if (!window.StudyPlaces || bindHistory.done) return;
  bindHistory.done = true;
  try { history.scrollRestoration = "manual"; } catch {}
  let scrollFrame = 0;
  window.addEventListener("scroll", () => {
    if (scrollFrame || historyQuiet || restoreScroll || history.state?.kind !== "place") return;
    scrollFrame = requestAnimationFrame(() => {
      scrollFrame = 0;
      if (navigating || historyQuiet || history.state?.kind !== "place") return;
      const y = Math.max(0, Math.round(window.scrollY));
      if (history.state.y === y) return;
      try { history.replaceState({ ...history.state, y }, "", location.href); } catch {}
    });
  }, { passive: true });
  const watch = new MutationObserver(() => {
    const open = layerOpen();
    if (open === overlayWas) return;
    overlayWas = open;
    if (navigating) return;
    try {
      if (open && history.state?.kind !== "overlay") history.pushState({ kind: "overlay" }, "", location.href);
      else if (!open && history.state?.kind === "overlay") { ignorePop = true; history.back(); }
    } catch {}
  });
  watch.observe(document.body, { subtree: true, attributes: true, attributeFilter: ["class", "open"] });
  window.addEventListener("popstate", () => {
    if (ignorePop) { ignorePop = false; overlayWas = layerOpen(); return; }
    if (layerOpen()) {
      navigating = true;
      closeLayer();
      overlayWas = false;
      queueMicrotask(() => { navigating = false; });
      return;
    }
    if (history.state?.kind === "overlay") { history.back(); return; }
    applyHistory();
  });
}
function spotOf(next, nextItem, nextLab, nextQuery) {
  if (next === "path") return "path|" + nextItem;
  if (next === "labs") return "labs|" + nextLab;
  if (next === "find") return "find|" + nextQuery;
  if (next === "create") {
    const phase = createState.publishedId ? "pub:" + createState.publishedId
      : createState.draft ? (createState.draft.doubts?.length ? "doubts" : createState.stage) + ":" + createState.token
      : createState.step;
    return ["create", placeAdd ? "add" : "new", phase, activePath()?.id || ""].join("|");
  }
  if (next === "mock") {
    const m = state?.exam ? (state.exam.finished ? "exam-review" : "exam")
      : state?.hands ? (state.hands.results ? "hands-results" : "hands") : "idle";
    return "mock|" + m;
  }
  if (next === "settings") return "settings|" + (heldAside ? "aside" : "ok");
  return next;
}
function show(next, q, opts = false) {
  const opt = typeof opts === "object" && opts ? opts : { quiet: !!opts };
  if (next === "exam" || next === "practise" || next === "exams") {
    const place = next === "practise" ? "practise" : "exams", all = id && !courseMeta?.native ? inPlace(place) : [];
    next = all.length > 1 ? place : all[0] || "plan";
  }
  if (!["create", ...Object.keys(EXTRA)].includes(next) && !shown(next)) next = id && !courseMeta?.native ? "plan" : "create";
  holdNav();
  if (next === "path") {
    if (q !== undefined) placeItem = String(q || "");
    else if (!opt.quiet && !opt.stay) placeItem = "";
  }
  // The exercise that was opened by its address stays in it until another page is opened.
  if (next === "labs") {
    if (q !== undefined) placeLab = String(q || "");
    else if (!opt.quiet && !opt.stay && page !== "labs") placeLab = "";
  }
  if (next === "find") {
    if (q !== undefined) placeQuery = String(q || "");
    else if (!opt.quiet && !opt.stay) placeQuery = "";
  }
  const nextSpot = spotOf(next, placeItem, placeLab, placeQuery);
  const sameSpot = !!renderedSpot && renderedSpot === nextSpot && !["recall", "practice"].includes(next);
  if (sameSpot && opt.top) {
    StudyFlow.still.clear(viewEl);
    setMenu(false);
    window.scrollTo(0, 0);
    return;
  }
  const stay = !opt.top && !opt.history && !restoreScroll && (sameSpot || (!!opt.stay && page === next && !["recall", "practice"].includes(next)));
  const prevScrollY = window.scrollY;
  if (!stay && !opt.quiet && !vtActive && !document.body.classList.contains("nav-open") && window.StudyLiving && ["plan", "path"].includes(page) && ["plan", "path"].includes(next) && page !== next && !q) {
    vtActive = true;
    const vt = StudyLiving.transition(() => { show(next, q, { quiet: true }); });
    if (vt && vt.finished) vt.finished.catch(() => {}).finally(() => { vtActive = false; });
    else vtActive = false;
    return;
  }
  const myEpoch = ++epoch;
  clearInterval(timer);
  keyFn = null;
  if (!stay && !opt.quiet && window.StudyFlow?.dismiss) StudyFlow.dismiss();
  // The same page painted again, once its data arrives, leaves an open menu alone.
  if (page !== next) setMenu(false);
  page = next;
  document.body.classList.remove("academy-live");
  if (createState.busy && page !== "create") StudyAcademy.watch(() => page === "create");
  if (!stay || pendingNotice) $("notice").textContent = "";
  document.body.dataset.page = next;
  navigation(next);
  const [, label, sub] = EXTRA[next]?.() || (([, k, , , name, text]) => [k, name, text])(NAV().find(x => x[1] === next) || ["", "", "", "",
    createState.draft?.doubts?.length ? t("Confirm material", "Confirmar material") : createState.draft ? t("Review draft", "Revisar borrador") : placeAdd ? t("Add material", "Añadir material") : t("Create a course", "Crear un curso"),
    t("Several sources in, one course out. You decide what is published.", "Entran varias fuentes y sale un curso. Tú decides qué se publica.")]);
  if ((!stay || opt.chrome) && !["plan", "path"].includes(next)) StudyAcademy.stage({ picture: scene(next), title: label, sub });
  document.title = label + " · " + (course?.title || "Study Lab");
  const handlers = {
    plan, videos: () => videoLessons(q), path: () => modules.path(q !== undefined ? q : (stay || opt.quiet ? undefined : "")), lessons, scenarios: scenariosView, practice, recall: () => Array.isArray(q) ? drill(q) : q && Array.isArray(q.queue) ? drill(q.queue, false, q.seconds || 0) : drill(due()), mock, find: () => find(q || ""), notes, weak,
    sessions, reference, settings, help, create, labs: modules.labs, target: modules.target, coverage: modules.coverage,
    practise: () => put(StudyAcademy.doors(doors("practise"))), exams: () => put(StudyAcademy.doors(doors("exams"))), credits: () => put(StudyAcademy.credits()), faq: () => put(StudyGuide.faq({ lang: () => lang, catalog, openGuide: () => StudyGuide.open({ lang: () => lang, catalog }) })), ai: () => put(ai.settings({input,select,box,head,kicker,icon,lang:()=>lang,catalog,params})), reports: () => put(StudyReports.page()), inbox: () => put(StudyReports.page(true)), backup: () => put(backup()), updates: () => put(updates())
  };
  const renderIntoFrag = () => {
    const frag = document.createDocumentFragment();
    const prevView = view;
    view = frag;
    try { handlers[next](); }
    finally { view = prevView; }
    if (epoch !== myEpoch) return null;
    return frag;
  };
  if (stay) {
    StudyFlow.still(viewEl, renderIntoFrag);
    if (epoch !== myEpoch) return;
  } else {
    StudyFlow.still.clear(viewEl);
    if (next === "recall" || next === "practice") {
      view = viewEl;
      viewEl.replaceChildren();
      handlers[next]();
      if (epoch !== myEpoch) return;
    } else {
      const frag = renderIntoFrag();
      if (epoch !== myEpoch) return;
      if (frag) viewEl.replaceChildren(frag);
    }
  }
  if (!stay) StudyFlow.still.fresh(viewEl);
  renderedSpot = nextSpot;
  if (pendingNotice) {
    $("notice").textContent = pendingNotice;
    pendingNotice = "";
  }
  recordPlace(next, q, prevScrollY);
  if (!stay) {
    if (restoreScroll) {
      const y = restoreY;
      restoreScroll = false;
      window.scrollTo(0, y);
      requestAnimationFrame(() => { if (!restoreScroll) window.scrollTo(0, y); });
    } else window.scrollTo(0, 0);
  }
  StudyFlow.paint();
  if (!stay && !opt.quiet) StudyFlow.enter(viewEl);
}
// Ways to practise and to check yourself, each with where you are.
function doors(place) {
  const count = (done, all, what) => done + t(" of ", " de ") + all + " " + what;
  const text = {
    labs: () => count(course.labs.filter(l => state.labs[l.id]?.done).length, course.labs.length, t("solved", "resueltos")),
    scenarios: () => count(scenarios.filter(x => state.scenarios[x.id || x.title]).length, scenarios.length, t("solved", "resueltos")),
    practice: () => exercises.length ? many(exercises.length, t("exercise", "ejercicio"), t("exercises", "ejercicios")) : t("None yet. You can create them", "Aún no hay. Puedes crearlos"),
    recall: () => due().length ? many(due().length, t("card waiting", "tarjeta pendiente"), t("cards waiting", "tarjetas pendientes")) : t("Up to date", "Al día"),
    mock: () => state.score ? t("Last one: ", "Último: ") + state.score : t("Timed, with a score at the end", "Con reloj y nota al final"),
    coverage: () => t("What each objective has and what it lacks", "Qué tiene cada objetivo y qué le falta"),
    weak: () => misses().length ? many(misses().length, t("miss to repeat", "fallo por repetir"), t("misses to repeat", "fallos por repetir")) : t("Nothing pending", "Nada pendiente"),
  };
  const all = NAV();
  return inPlace(place).map(k => { const found = all.find(x => x[1] === k); return { key: k, icon: found[2], title: found[4], note: text[k](), picture: scene(k), go: () => show(k) }; });
}
const many = (n, one, more) => n + " " + (n === 1 ? one : more);
// Repaint the current page without losing the reading position or the keyboard focus.
function refresh(opts) {
  const menu = ["nav-open", "more-open"].some(x => document.body.classList.contains(x));
  const was = page, prevY = window.scrollY;
  show(page, undefined, { quiet: true, ...opts });
  if (page === was && ["recall", "practice"].includes(page)) window.scrollTo(0, prevY);
  setMenu(menu);
}
function pct(n, total) { return total ? Math.round(n * 100 / total) + "%" : "—"; }
function due() {
  return cards.filter(c => (state.stats[c.key]?.due || 0) <= Date.now())
    .sort((a, b) => (state.stats[a.key]?.due || 0) - (state.stats[b.key]?.due || 0));
}
function misses() { return [...cards, ...exercises].filter(c => state.stats[c.key]?.level === 0); }
function weak() {
  const items = misses();
  if (!items.length) return view.append(box(
    head(t("No missed questions yet", "Aún no tienes fallos pendientes")),
    p(t("When you miss a card or exercise, it appears here so you can reinforce it.", "Cuando falles una tarjeta o un ejercicio, saldrá aquí para reforzarlo.")),
    row(
      shown("recall") && cards.length ? btn(t("Start a review", "Empezar un repaso"), () => show("recall"), true) : null,
      shown("mock") ? btn(t("Take a mock", "Hacer un simulacro"), () => show("mock")) : null,
      btn(t("Back to Today", "Volver a Hoy"), () => show("plan")),
    ),
  ));
  view.append(btn(t("Retry misses", "Repetir fallos"), () => { if (shown("recall")) show("recall", items); else drill(items); }, true));
  for (const item of items) view.append(box(p(item.question), tutor(item)));
}
function sessions() {
  const days = new Map(), at = d => days.get(d) || days.set(d, { log: [], count: 0, correct: 0 }).get(d);
  for (const x of state.sessions) at(x.date).log.push(x);
  for (const r of state.reviews) { const x = at(StudyAcademy.iso(new Date(r.start))); x.count += r.count; x.correct += r.correct; }
  const totalMin = state.sessions.reduce((n, y) => n + y.minutes, 0);
  const totalRev = state.reviews.reduce((n, r) => n + r.count, 0), totalOk = state.reviews.reduce((n, r) => n + r.correct, 0);
  const list = [...days].sort((a, b) => b[0].localeCompare(a[0])).map(([day, x]) => {
    const min = x.log.reduce((n, y) => n + y.minutes, 0);
    return box(el("div", "row space", head(new Date(day + "T12:00").toLocaleDateString(lang, { weekday: "long", day: "numeric", month: "long" }).replace(/^./, x => x.toUpperCase())), min ? el("span", "pill", icon("clock"), min + " min") : null),
      x.log.filter(y => y.what).map(y => p(y.what)), x.count ? info(t("Correct: ", "Aciertos: ") + x.correct + "/" + x.count) : null);
  });
  const stats = (totalMin || totalRev) ? box(head(t("Summary", "Resumen")), StudyAcademy.nums([
    [days.size, t(days.size === 1 ? "day" : "days", days.size === 1 ? "día" : "días")],
    totalMin ? [StudyAcademy.time(totalMin), t("logged", "registrado")] : null,
    totalRev ? [Math.round(100 * totalOk / totalRev) + " %", t("accuracy", "acierto")] : null,
  ])) : null;
  const side = el("div", "stack", stats, sessionCard());
  const timeline = list.length ? el("div", "stack", ...list) : box(
    head(t("No sessions yet", "Aún no hay sesiones")),
    p(t("Start a study session or review cards to build your log.", "Empieza una sesión o repasa tarjetas para ir creando tu registro.")),
    row(
      shown("recall") && cards.length
        ? btn(t("Start a review", "Empezar un repaso"), () => show("recall"), true)
        : btn(t("Start session", "Empezar sesión"), () => StudyFlow.start(), true),
      btn(t("Start the clock", "Poner el reloj"), () => StudyFlow.open()),
    ),
  );
  put(el("div", "sessions-grid", timeline, side));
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
// What is seen of the course. It is saved as it is chosen and nothing of the course is deleted.
function formatCard() {
  const plan = { ...StudySurvey.DEFAULTS, ...courseMeta.plan }, said = info(""), units = course.units || [], of = id;
  said.setAttribute("role", "status");
  const have = { summary: units.filter(u => u.essential?.lines.length).length, examples: units.reduce((n, u) => n + u.examples.length + u.alternatives.length, 0),
    videos: units.reduce((n, u) => n + (u.talks?.length || 0), 0), exercises: (course.labs || []).length, tests: cards.length };
  let turn = Promise.resolve(), mine = { ...StudySurvey.DEFAULTS, ...courseMeta.plan };
  const card = detail(t("What you want to see of the course", "Qué quieres ver del curso"), survey.formatChoice(plan, have, patch => {
    turn = turn.then(async () => {
      try {
        const kept = (await importApi("plan", { id: of, plan: { ...mine, ...id === of ? courseMeta.plan : null, ...patch } })).plan;
        mine = kept;
        if (id === of) { courseMeta.plan = kept; chrome(); navigation(page); said.textContent = t("Saved.", "Guardado."); }
      } catch (e) { said.textContent = e.message; }
    });
  }), said);
  card.id = "format-card";
  return card;
}
// The cover belongs to the course and is the same on every device. It is only shown here, never exported.
function asidePanel(title, courseId) {
  put(box(head(t("Set aside. Nothing was deleted.", "Apartado. No se ha borrado nada.")),
    p(t(`“${title}” is off the front page. The course, the progress and the notes are kept.`,
      `«${title}» ya no está en la portada. El curso, el progreso y las notas se conservan.`)),
    row(
      btn(t("Bring it back", "Recuperarlo"), () => restoreAside(courseId), true, { id: "aside-restore" }),
      Object.assign(btn(t("Delete permanently", "Borrar definitivamente"), () => deleteCourse(courseId, title), false, { id: "aside-delete" }), { className: "danger" }),
    )));
}
function deleteCourse(courseId, courseTitle) {
  const which = courseId || id;
  const title = courseTitle || course?.title || which;
  const ask = t(
    `Delete “${title}” permanently? The course, its progress, notes and cover will be removed and cannot be undone. Original files in inbox/ stay untouched.`,
    `¿Borrar definitivamente «${title}»? Se eliminarán el curso, su progreso, sus notas y su portada y no se podrá deshacer. Los archivos originales en inbox/ no se tocan.`
  );
  if (deletingCourse || !confirm(ask)) return;
  if (which===id) {
    deletingCourse=true;
    clearTimeout(syncTimer);
  }
  importApi("delete", { id: which, confirm: which }).then(() => {
    syncHeld = true;
    clearTimeout(syncTimer);
    StudyAcademy.forgetCourseStorage?.(which);
    location.replace("/portable/index.html");
  }, e => {
    if(which===id) {
      deletingCourse=false;
      if(getSyncMeta().dirty) pushProgress();
    }
    $("notice").textContent = e.message;
  });
}
async function restoreAside(courseId) {
  const which = courseId || id;
  try {
    await importApi("restore", { id: which });
    location.assign("index.html?course=" + encodeURIComponent(which) + "&view=settings");
  } catch (e) { $("notice").textContent = e.message; }
}
function asideCourse() {
  const title = course?.title || id;
  const ask = t(
    `Set “${title}” aside? You can bring it back from this page or the academy. The original material stays in the inbox.`,
    `¿Quitar «${title}»? Podrás recuperarlo desde esta página o desde la academia. El material original sigue en la bandeja.`);
  if (!confirm(ask)) return;
  importApi("aside", { id }).then(async () => {
    heldAside = true;
    asideTitle = title;
    await fetchCatalog().catch(() => {});
    show("settings");
  }, e => { $("notice").textContent = e.message; });
}
function settings() {
  if (heldAside) return asidePanel(asideTitle || course?.title || id, id);
  const color=input(t("Color","Color"),appearance.color,false,{type:"color"});
  const mono=input(t("Initials","Iniciales"),appearance.icon);
  const short=input(t("Short name","Nombre corto"),appearance.short);
  mono.maxLength=2;
  short.maxLength=20;
    const colorStatus = info("");
    colorStatus.id = "color-status";
    colorStatus.setAttribute("role", "status");
    const syncColorFields = () => {
      if (/^#[a-f0-9]{6}$/i.test(appearance.color)) color.value = appearance.color;
      else color.value = courseMeta?.appearance?.color || "#3b6fe0";
      mono.value = appearance.icon;
      short.value = appearance.short;
    };
    const colorFold = detail(t("Colour and short name on this device","Color y nombre corto en este dispositivo"),
      el("div","create-grid",[mono,short,color].map(x=>el("label","create-field",info(x.getAttribute("aria-label")),x))),
      row(btn(t("Apply","Aplicar"),()=>{
        write("cover:"+id,JSON.stringify({color:color.value,icon:mono.value.trim()||appearance.icon,short:short.value.trim()||appearance.short}));
        chrome();
        if (/^#[a-f0-9]{6}$/i.test(appearance.color)) color.value = appearance.color;
        mono.value = appearance.icon;
        short.value = appearance.short;
        colorStatus.textContent = t("Applied.","Aplicado.");
      },false,{id:"color-apply"}),btn(t("Reset","Restablecer"),()=>{
        write("cover:"+id,"null");
        chrome();
        syncColorFields();
        colorStatus.textContent = t("Reset to default.","Restablecido.");
      },false,{id:"color-reset"})),
      colorStatus);
    colorFold.dataset.keep = "settings-color";
    const planFold = planCard();
    if (openSettingsCard === "plan") {
      planFold.open = true;
      openSettingsCard = "";
      requestAnimationFrame(() => planFold.scrollIntoView?.({ block: "nearest" }));
    }
    const left = el("div", "stack",
    StudyAcademy.coverCard({ id, meta: courseMeta, title: course.title, saved: () =>
      StudyAcademy.stage({ picture: cover(), title: $("page-title").textContent, sub: $("page-sub").textContent }) }),
    colorFold,
    course.units?.length && !courseMeta.native ? formatCard() : "", planFold);
  const right = el("div", "stack",
    box(head(t("Modules", "Módulos")), info(t("Turn off what you do not need. Nothing is deleted.", "Apaga lo que no necesites. No se borra nada.")), el("div", "settings-mods",
      modulesOf().filter(x => !REQUIRED.includes(x[1])).map(([, k, ic, , label]) => {
        const x = el("input", "");
        x.type = "checkbox";
        x.checked = !state.hidden.includes(k);
        x.onchange = () => {
          state.hidden = x.checked ? state.hidden.filter(y => y !== k) : [...state.hidden, k];
          save(false);
          navigation(page);
        };
        return el("label", "toggle mod-toggle", x, icon(ic), label);
      }))),
    course.units?.length ? box(head(t("Course content", "Contenido del curso")), info(t("Change sources, texts and decisions, or complete the course. Progress stays.", "Cambia fuentes, textos y decisiones, o completa el curso. El progreso se conserva.")),
      btn(t("Review this course", "Revisar este curso"), revise, false, { id: "revise-from-settings" })) : null,
    courseMeta && !courseMeta.native ? box(head(t("Remove or delete this course", "Quitar o borrar este curso")),
      info(t("Setting it aside removes it from the front page while keeping progress and notes. Deleting permanently removes the course, its progress, notes and cover, and frees its ID. Original files in inbox/ are never deleted.",
        "Apartarlo lo quita de la portada pero conserva el progreso y las notas. Borrarlo definitivamente elimina el curso, su progreso, sus notas y su portada, y libera su ID. Los archivos originales en inbox/ nunca se borran.")),
      row(
        btn(t("Set aside", "Apartar curso"), asideCourse, false, { id: "aside-course" }),
        Object.assign(btn(t("Delete permanently", "Borrar definitivamente"), () => deleteCourse(id, course?.title || id), false, { id: "delete-course" }), { className: "danger" }),
      )) : null,
    box(head(t("Data & tutor", "Datos y tutor")),
      (() => {
        const expStatus = info("");
        expStatus.setAttribute("role", "status");
        return el("div", "settings-group",
          el("strong", "", t("Portable course", "Curso portable")),
          info(privacy()),
          row(btn(t("Export course", "Exportar curso"), async () => {
            expStatus.textContent = "";
            try {
              const r = await fetch("/api/package?course=" + encodeURIComponent(id));
              if (!r.ok) throw Error();
              const a = link("", URL.createObjectURL(await r.blob()));
              a.download = id + ".study.json"; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 30000);
            } catch {
              expStatus.textContent = t("Could not export the course. Check access, sensitive content and size, or export your progress JSON from Notebook.",
                "No se ha podido exportar el curso. Revisa el acceso, los datos sensibles y el tamaño, o exporta tu progreso JSON desde Cuaderno.");
            }
          }), btn(t("Export or import JSON", "Exportar o importar JSON"), () => show("notes"))),
          expStatus);
      })(),
      el("div", "settings-group",
        el("strong", "", t("Tutor", "Tutor")),
        info(catalog.ai === "api"
          ? t("Configured API · questions and excerpts may leave this server.", "API configurada · las consultas y los fragmentos pueden salir del servidor.")
          : catalog.ai === "local" ? t("Local model", "Modelo local")
          : t("Offline search. You can also use “Copy for a free AI” in Search & tutor and in every exercise.", "Búsqueda sin IA. También puedes usar «Copiar para una IA gratuita» en Buscar y tutor y en cada ejercicio.")),
        row(Object.assign(link(t("Configure Your AI", "Configurar Tu IA"), "/portable/index.html?view=ai"), { className: "btn" })))));
  put(el("div", "settings-grid", left, right));
}
function help() {
  const part = (name, text) => box(head(name), p(text));
  put(
    part(t("1 · Study", "1 · Estudia"), t("Today suggests what to do with the time you have. Each chapter explains a topic once and shows where it comes from.", "Hoy te propone qué hacer con el tiempo que tienes. Cada capítulo explica un tema una sola vez y dice de dónde sale.")),
    part(t("2 · Practise", "2 · Practica"), t("Labs go from guided to open: exercise, incident and project. Ask for one hint at a time. The checker only reads the final state.", "Los labs van de guiado a libre: ejercicio, incidente y proyecto. Pide las pistas de una en una. El comprobador solo lee el estado final.")),
    part(t("3 · Review", "3 · Repasa"), t("Check your answer or reveal the solution. Misses come back sooner.", "Comprueba tu respuesta o mira la solución. Los fallos vuelven antes.")),
    course.merged ? part(t("4 · Update", "4 · Actualiza"), t("Add material when you find something better. Chapters that change are marked and your progress stays.", "Añade material cuando encuentres algo mejor. Los capítulos que cambian quedan marcados y tu progreso se conserva.")) : null,
    box(head(t("More help", "Más ayuda")),
      p(t("Read the full FAQ (AI, folders, Udemy/O'Reilly downloaders, machines, SSH, Proxmox, keys, backups, Telegram bots) or reopen the welcome guide.", "Consulta las FAQ completas (IA, carpetas, descargadores Udemy/O'Reilly, máquinas, SSH, Proxmox, claves, copias y bots de Telegram) o reabre la guía de bienvenida.")),
      row(
        Object.assign(link(t("Open FAQ", "Abrir FAQ"), "index.html?view=faq"), { className: "btn primary" }),
        btn(t("Open welcome guide", "Abrir guía de bienvenida"), () => StudyGuide?.open({ lang: () => lang, catalog })))));
}
function grade(item, ok) {
  const now = Date.now();
  if (ok === null) {  // nobody could judge it: that is not a miss
    state.stats[item.key] = { level: state.stats[item.key]?.level ?? null, due: now + 86400000 };
    save();
    return;
  }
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
  focus: () => cover()?.focus || "", title: () => course?.title || "", color: () => appearance?.color || "", lang: () => lang, pieces: coursePieces,
  lights: () => Object.fromEntries(coursePieces().map(p => [p.id, { done: p.done, light: StudySession.light(p) }])),
  chapterOf: item => {
    const units = (course.units || []).filter(u => u && !u.hidden);
    if (units.length) return units.find(u => unitDeck(u).some(c => c.key === item?.key))?.id || "";
    const lesson = (course.lessons || []).find(l => (l.sources || []).includes(item?.source));
    return lesson ? lessonKey(lesson) : "";
  },
  photoOf: item => {
    const u = (course.units || []).find(u => u && !u.hidden && unitDeck(u).some(c => c.key === item?.key));
    return u ? modules.photo(u) : cover();
  },
  tutor,
  chapterTitle: item => {
    const units = (course.units || []).filter(u => u && !u.hidden);
    if (units.length) return units.find(u => unitDeck(u).some(c => c.key === item?.key))?.title || "";
    const lesson = (course.lessons || []).find(l => (l.sources || []).includes(item?.source));
    return lesson ? lesson.title || "" : "";
  },
  hook: pieces => StudySession.hook(chapterList(pieces)),
  openHook,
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
function unitDeck(u) {
  const own = new Set(u.chunks || []), text = new Set((u.cards || []).map(c => c.question));
  return cards.filter(c => c && (own.has(c.source) || text.has(c.question)));
}
function cardsFor(chapterId) {
  const units = (course.units || []).filter(u => u && !u.hidden);
  if (units.length) {
    const u = units.find(x => x.id === chapterId);
    return u ? unitDeck(u).slice() : [];
  }
  const lesson = (course.lessons || []).find(l => lessonKey(l) === chapterId);
  const sources = new Set(lesson?.sources || []);
  return cards.filter(c => sources.has(c.source));
}
const isTemplateQ = q => /^(Resume el punto clave de |Summarise the key point of )/i.test(String(q || "").trim()) || /\.\.\.|…/.test(String(q || ""));
function cleanQuestionsFor(title, rawList) {
  const real = rawList.map(q => String(q || "").trim()).filter(q => q && !isTemplateQ(q));
  if (real.length) return real;
  if (!title) return [];
  const cleanTitle = String(title).replace(/[.…]+$/, "").trim();
  return [lang === "es" ? `¿Qué es lo esencial de «${cleanTitle}»?` : `What is the core idea of “${cleanTitle}”?`];
}
function chapterList(pieces) {
  const byId = new Map((pieces || coursePieces()).map(p => [p.id, p]));
  const units = (course.units || []).filter(u => u && !u.hidden);
  if (units.length) return units.map(u => {
    const own = (u.cards || []).map(c => c.question).filter(q => typeof q === "string" && q.trim());
    const raw = own.length ? own : unitDeck(u).map(c => c.question);
    return { id: u.id, title: u.title || "", done: byId.get(u.id)?.done || 0, questions: cleanQuestionsFor(u.title, raw) };
  });
  return (course.lessons || []).map(l => {
    const id = lessonKey(l), sources = new Set(l.sources || []);
    const raw = cards.filter(c => sources.has(c.source)).map(c => c.question);
    return { id, title: l.title || "", done: byId.get(id)?.done || 0, questions: cleanQuestionsFor(l.title, raw) };
  });
}
function openHook(hook) {
  if (!hook) return;
  const deck = cardsFor(hook.id);
  const at = deck.findIndex(c => c.question === hook.question);
  if (at > 0) deck.unshift(deck.splice(at, 1)[0]);
  if ((course.units || []).length) show("path", hook.id); else show("lessons");
  if (deck.length) StudyFlow.round({ items: deck, pool:cards, grade, label: t("Next chapter", "Siguiente capítulo") });
}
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
      note: later.length ? t("What you miss most goes first", "Lo que más fallas, primero") : t("The ones due today", "Las que tocan hoy"), go: () => { if (shown("recall")) show("recall", queue.slice(0, n)); else { show("weak"); drill(queue.slice(0, n)); } } });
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
    show("recall", { queue: [...new Set([...due(), ...exercises, ...cards])].slice(0, 5), seconds: 180 });
  } });
  return steps;
}
let vtActive = false;
function openChapterTransition(unitId, sliceEl) {
  if (!unitId) return;
  holdNav();
  StudyFlow.dismiss();
  if (!sliceEl || StudyFlow.calm() || typeof document.startViewTransition !== "function") {
    show("path", unitId);
    return;
  }
  const vtHosts = [...document.querySelectorAll(".living-vt-course")];
  vtHosts.forEach(x => x.classList.remove("living-vt-course"));
  sliceEl.classList.add("living-vt-slice");
  vtActive = true;
  let vt;
  try {
    vt = document.startViewTransition(() => {
      show("path", unitId, true);
    });
  } catch {
    vtActive = false;
    sliceEl.classList.remove("living-vt-slice");
    vtHosts.forEach(x => x.classList.add("living-vt-course"));
    show("path", unitId);
    return;
  }
  vt.finished.catch(() => {}).finally(() => {
    vtActive = false;
    sliceEl.classList.remove("living-vt-slice");
    document.getElementById("stage")?.classList.remove("stage-vt-chapter");
  });
}
function coursePieces() {
  const units = (course?.units || []).filter(u => u && !u.hidden);
  const now = Date.now();
  const labs = course?.labs || [];
  const deckList = cards || [];
  if (!units.length) {
    const lessons = course?.lessons || [];
    const nextL = lessons.find(l => !state.read[lessonKey(l)]);
    return lessons.map(l => {
      const ok = !!state.read[lessonKey(l)];
      return {
        id: lessonKey(l),
        title: l.title,
        minutes: l.minutes || 15,
        done: ok ? 1 : 0,
        fading: 0,
        state: ok ? "done" : (l === nextL ? "next" : "todo"),
        due: 0,
        onOpen: () => { StudyFlow.dismiss(); show("lessons"); },
      };
    });
  }
  const nextU = modules.nextUnit();
  return units.map(u => {
    const uChunks = new Set(u.chunks || []);
    const uQs = new Set((u.cards || []).map(c => c.question));
    const uCards = deckList.filter(c => uChunks.has(c.source) || uQs.has(c.question));
    let uDue = 0, uSeen = 0, maxOverdue = 0;
    for (const c of uCards) {
      const mark = state.stats[c.key];
      if (mark) {
        uSeen++;
        if (mark.due && mark.due <= now) {
          uDue++;
          maxOverdue = Math.max(maxOverdue, (now - mark.due) / 86400000);
        }
      }
    }
    const uLabs = labs.filter(l => l.unit === u.id);
    const uLabsDone = uLabs.filter(l => state.labs[l.id]?.done).length;
    const isDone = modules.done(u);
    const isUpd = modules.updated(u);
    let pdone = 0, pfade = 0, pstate = "todo";
    if (isUpd) {
      pdone = 0.68; pfade = 0.45; pstate = "updated";
    } else if (isDone) {
      pdone = 1;
      if (uDue > 0) {
        pfade = Math.round(Math.min(1, 0.30 + 0.50 * (uDue / Math.max(1, uCards.length)) + 0.20 * Math.min(1, maxOverdue / 14)) * 100) / 100;
        pstate = "fading";
      } else pstate = "done";
    } else {
      const ratios = [];
      if (uLabs.length) ratios.push(uLabsDone / uLabs.length);
      if (uCards.length && uSeen) ratios.push(uSeen / uCards.length);
      const partial = ratios.length ? ratios.reduce((a, b) => a + b, 0) / ratios.length : 0;
      if (partial > 0) {
        pdone = Math.round(Math.min(0.85, Math.max(0.18, partial)) * 100) / 100;
        pstate = "partial";
      } else if (nextU && u.id === nextU.id) {
        pstate = "next";
      }
    }
    const group = modules.themeOf(u);
    return {
      id: u.id,
      title: u.title,
      minutes: u.minutes || 15,
      done: pdone,
      fading: pfade,
      state: pstate,
      due: uDue,
      topic: group ? t(group.en, group.es) : "",
      onOpen: (slice, e, sliceEl) => openChapterTransition(u.id, sliceEl),
    };
  });
}
function plan() {
  const units = course.units || [], byUnit = units.length > 0;
  const total = byUnit ? units.length : course.lessons.length;
  const done = byUnit ? units.filter(modules.done).length : course.lessons.filter(l => state.read[lessonKey(l)]).length;
  const count = due().length;
  const goal = courseMeta?.plan?.date, left = goal ? Math.round((Date.parse(goal) - Date.parse(StudyAcademy.iso())) / 86400000) : -1;
  const nextU = byUnit ? modules.nextUnit() : null;
  const livePieces = coursePieces();
  const statusLine = StudyAcademy.heroSentence
    ? StudyAcademy.heroSentence({ done, total, due: count, pieces: livePieces, next: nextU ? { title: nextU.title } : null })
    : (done + " / " + total + " " + t("chapters", "capítulos"));
  const subParts = [statusLine + (left >= 0 ? " · " + StudyAcademy.target({ ...courseMeta, exam: goal }) : "")];
  StudyAcademy.stage({
    size: "course",
    picture: cover(),
    living: {
      photo: cover(),
      color: StudyAcademy.style(courseMeta || { title: course.title }).color,
      title: course.title,
      pieces: livePieces,
      current: nextU?.id,
      lang,
    },
    livingOverlay: true,
    title: course.title,
    sub: subParts,
  });

  const openPlanSettings = () => { openSettingsCard = "plan"; show("settings"); };
  const todaySteps = agenda(StudyFlow.limit());
  const emptyMore = !todaySteps.length ? row(
    !total && !catalog.offline ? btn(t("Add material", "Añadir material"), () => location.assign("index.html?course=" + encodeURIComponent(id) + "&view=add"), true) : null,
    total ? btn(t("Open topics", "Abrir temas"), () => show(byUnit ? "path" : "lessons"), true) : null,
    shown("recall") && cards.length ? btn(t("Review all cards", "Repasar todas las tarjetas"), () => show("recall", cards)) : null,
    shown("mock") ? btn(t("Take a mock", "Hacer un simulacro"), () => show("mock")) : null,
  ) : null;
  const seqNode = StudyAcademy.session({ steps: todaySteps, changed: refresh, more: emptyMore });

  // The session above already says what comes next. Only a date that went by needs a word.
  const pastGoal = !courseMeta?.native && !!goal && left < 0;
  const nextStrip = pastGoal ? el("section", "card next-step-strip stack tight",
    el("strong", "", t("Target date has passed", "La fecha objetivo ya ha pasado")),
    info(t("Update or remove your date to adjust the study pace.", "Actualiza o quita la fecha para ajustar tu ritmo de estudio.")),
    row(btn(t("Change date", "Cambiar fecha"), openPlanSettings, true))) : null;

  const themes = byUnit ? modules.themes() : null;
  put(seqNode, nextStrip, themes ? StudyAcademy.section(t("Topics", "Temas"), StudyAcademy.topics(themes.map(modules.themeCard))) : null);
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
  return box(kicker(formatSource(hit) + time), head(hit.title), ai.rich(hit.text),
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
    const toggle = btn(done ? t("Mark unread", "Marcar pendiente") : t("Mark complete", "Completar"), () => {
      state.read[k] = !done; save(); show("lessons");
    }, true);
    toggle.dataset.keep = "lesson-toggle:" + k;
    const clip = course.recordings?.findIndex(c => c.refs.some(ref => l.sources.includes(ref))) ?? -1;
    const d = detail((done ? "✓ " : "") + l.title, p(l.summary), excerpt(l.sources),
      row(clip >= 0 && btn(t("Watch video", "Ver vídeo"), () => show("videos", clip)), toggle, tutor(l.title)));
    d.dataset.keep = "lesson:" + k;
    d.open = l === first;
    view.append(d);
  }
  if (!course.lessons.length) view.append(box(
    head(t("No lessons available", "No hay lecciones")),
    p(t("Add material to create lessons in this course.", "Añade material para crear lecciones en este curso.")),
    row(
      !catalog.offline ? btn(t("Add material", "Añadir material"), () => location.assign("index.html?course=" + encodeURIComponent(id) + "&view=add"), true) : null,
      btn(t("Back to Today", "Volver a Hoy"), () => show("plan")),
    ),
  ));
}
function scenariosView() {
  if (!scenarios.length) {
    view.append(box(
      head(t("No scenarios available", "No hay escenarios")),
      p(t("Add material with realistic problems or practise with the course labs.", "Añade material con problemas realistas o practica con los labs del curso.")),
      row(
        !catalog.offline ? btn(t("Add material", "Añadir material"), () => location.assign("index.html?course=" + encodeURIComponent(id) + "&view=add"), true) : null,
        shown("labs") ? btn(t("Go to Labs", "Ir a Labs"), () => show("labs")) : null,
        btn(t("Back to Today", "Volver a Hoy"), () => show("plan")),
      ),
    ));
    return;
  }
  for (const sc of scenarios) {
    const scKey = sc.id || sc.title;
    const done = !!state.scenarios[scKey];
    const tags = [sc.kind === "theory" ? t("On paper", "En papel") : sc.kind ? String(sc.kind).toUpperCase() : null, sc.minutes ? sc.minutes + " min" : null, done ? t("Solved", "Resuelto") : null].filter(Boolean).join(" · ");
    const tasks = Array.isArray(sc.tasks) ? sc.tasks.filter(x => x && x !== sc.statement) : [];
    const list = tasks.length ? el("ul", "", tasks.map(x => el("li", "", String(x)))) : null;
    const sol = sc.solution ? detail(t("Solution", "Solución"), el("p", "answer", String(sc.solution))) : null;
    if (sol) sol.dataset.keep = "scenario-sol:" + scKey;
    const toggle = btn(done ? t("Mark pending", "Marcar pendiente") : t("Mark solved", "Marcar resuelto"), () => {
      state.scenarios[scKey] = !done;
      save();
      show("scenarios");
    }, !done);
    toggle.dataset.keep = "scenario-toggle:" + scKey;
    view.append(box(
      tags ? kicker(tags) : null,
      head((done ? "✓ " : "") + String(sc.title || scKey)),
      sc.statement ? p(String(sc.statement)) : null,
      list,
      sol,
      tutor({...sc,question:[sc.title,sc.statement,...tasks].filter(Boolean).join(" "),answer:sc.solution}),
      row(
        toggle,
        btn(t("Save to notebook", "Guardar en el cuaderno"), () => jot(`${sc.title || scKey}\n${sc.statement || ""}`)),
      ),
    ));
  }
}
function createQuestions() {
  return course.units?.length && !catalog.offline ? btn(t("Create questions", "Crear preguntas"), () => revise("cards")) : null;
}
function practice() {
  if (course.units?.length && !catalog.offline) view.append(row(btn(t("Create exercises", "Crear ejercicios"), () => revise("labs")),
    course.labs?.length ? btn(t("Chapter exercises", "Ejercicios de los capítulos"), () => show("labs")) : null));
  drill(exercises, true);
}
function recallRound(queue, seconds = 0) {
  clearInterval(timer);
  keyFn = null;
  const label = seconds ? t("Against the clock", "A contrarreloj") : t("Review", "Repaso");
  const resume = left => {
    if (page !== "recall" && page !== "weak") return;
    const modeBar = seconds ? null : el("div", "recall-modes",
      Object.assign(btn(t("Due today", "Las de hoy") + " · " + due().length, () => recallRound(due())), { className: "btn quiet recall-mode-btn" }),
      Object.assign(btn(t("Misses", "Fallos") + " · " + misses().length, () => recallRound(misses())), { className: "btn quiet recall-mode-btn" }),
      Object.assign(btn(t("All cards", "Todas") + " · " + cards.length, () => recallRound(cards)), { className: "btn quiet recall-mode-btn" }),
      Object.assign(btn(t("Generate cards", "Generar tarjetas"), () => generate()), { className: "btn quiet recall-mode-btn" }));
    const noCards = !cards.length;
    const again = left.length
      ? btn(t("Start review", "Empezar repaso"), () => StudyFlow.round({ items: left, pool:cards, seconds, grade, label, onLeave: resume }), true)
      : noCards
        ? btn(t("Generate cards", "Generar tarjetas"), () => generate(), true)
        : onward();
    const extraBtns = noCards ? [
      !catalog.offline ? btn(t("Add material", "Añadir material"), () => location.assign("index.html?course=" + encodeURIComponent(id) + "&view=add")) : null,
      btn(t("Go to topics", "Ir a los temas"), () => show(course.units?.length ? "path" : "lessons")),
    ] : [];
    view.replaceChildren(el("div", "session-rest stack",
      head(left.length
        ? t(`${left.length} ${left.length === 1 ? "card ready" : "cards ready"}`, `${left.length} ${left.length === 1 ? "tarjeta lista" : "tarjetas listas"}`)
        : noCards ? t("No review cards yet", "Aún no hay tarjetas de repaso") : t("All caught up", "Al día")),
      p(left.length
        ? t("One card at a time over the living photo. Leave with Esc whenever you want.", "Una tarjeta cada vez sobre la foto viva. Sales con Esc cuando quieras.")
        : noCards
          ? t("This course has no flashcards yet. Generate some from its excerpts or add more material.", "Este curso todavía no tiene tarjetas. Puedes generarlas desde sus fragmentos o añadir más material.")
          : t("Nothing pending right now. You can review misses or the whole deck below.", "Nada pendiente ahora. Puedes repasar fallos o todas las tarjetas abajo.")),
      row(again, ...extraBtns, createQuestions()),
      modeBar));
  };
  if (!queue.length) { resume([]); return; }
  resume(queue);
  StudyFlow.round({ items: queue, pool:cards, seconds, grade, label, onLeave: resume });
}
function drill(queue, commands = false, seconds = 0) {
  if (!commands) return recallRound(queue, seconds);
  clearInterval(timer);
  keyFn=null;
  const area=el("div","stack"), headBar=el("div","drill-head"), outcomes=[];
  view.append(headBar,area);
  let index=0;
  function paint() {
    const done=outcomes.filter(Boolean), answered=done.filter(v=>v!=="unsure").length, hits=StudyAcademy.points(done);
    const prog=el("span","bar",el("i"));
    prog.firstChild.style.width=Math.round(100*done.length/Math.max(queue.length,1))+"%";
    headBar.replaceChildren(...[
      el("span","drill-count",t("Exercise ","Ejercicio ")+Math.min(index+1,queue.length)+" / "+queue.length),prog,
      answered?el("span","pill "+(hits === answered ? "ok" : hits ? "warn" : "bad"),hits.toLocaleString(lang)+"/"+answered+" "+t("correct","aciertos")):null,
      el("span","muted small drill-note",t("Commands never run.","Los comandos no se ejecutan."))].filter(Boolean));
  }
  function next(value="") {
    const c=queue[index], at=index;
    paint();
    if(!c) {
      const judged=outcomes.filter(v=>v && v!=="unsure");
      area.replaceChildren(box(head(queue.length?t("Round complete","Ronda completada"):t("Nothing pending","Nada pendiente")),
        judged.length?p(StudyAcademy.points(judged).toLocaleString(lang)+" / "+judged.length+" "+t("correct","aciertos")):null,
        row(onward(),!queue.length?btn(t("Go to topics","Ir a los temas"),()=>show(course.units?.length?"path":"lessons")):null)));
      return;
    }
    const field=input(t("Your answer","Tu respuesta"),value,String(c.answer||"").includes("\n"));
    field.autocomplete="off"; field.autocapitalize="none"; field.spellcheck=false; field.maxLength=4000;
    field.setAttribute("autocorrect","off");
    const result=el("div","stack-sm");
    result.setAttribute("role","status");
    let checked=false;
    const submit=async (raw,shown=false)=>{
      if(checked) return;
      checked=true;
      let r=StudyGrade.grade(raw,c,lang);
      field.disabled=check.disabled=reveal.disabled=true;
      if(r.verdict==="unsure" && !shown && catalog.ai==="api" && !catalog.offline) {
        result.textContent=t("Checking with AI…","Consultando a la IA…");
        const answer=(await StudyAcademy.askGrade(id,[{...c,response:raw}]).catch(()=>[]))?.[0];
        if(answer && answer.verdict!=="unsure") r=answer;
      }
      if(!area.isConnected || index!==at || !result.isConnected) return;
      const first=!outcomes[at];  // the answer is on screen after the first try
      if(first) {
        outcomes[at]=r.verdict;
        grade(c,r.verdict==="unsure"?null:r.verdict==="right");
      }
      const current=list.querySelector(".now"), saved=outcomes[at];
      if(current) {
        current.classList.toggle("ok",saved==="right");
        current.classList.toggle("bad",["wrong","empty"].includes(saved));
        current.querySelector(".drill-dot").textContent=({right:"✓",wrong:"✗",empty:"✗",almost:"½"})[saved]||"?";
      }
      paint();
      const move=btn(t("Next","Siguiente"),()=>{
        const later=queue.findIndex((_,i)=>i>at && !outcomes[i]), left=later<0?queue.findIndex((_,i)=>!outcomes[i]):later;
        index=left<0?queue.length:left; next();
      },true);
      result.replaceChildren(StudyAcademy.said(r.verdict,r.reason,c,raw),el("p","answer",StudyAcademy.solution(c.answer)),
        ...(c.source ? [excerpt([c.source])] : []),
        row(r.verdict==="almost"?btn(t("Try again","Volver a intentarlo"),()=>next(raw)):null,move));
      actions.remove();
      area.querySelector(".ai-help")?.refreshCheck?.();
      move.focus({preventScroll:true});
      result.scrollIntoView({block:"nearest"});
    };
    const check=btn(t("Check","Comprobar"),()=>submit(field.value),true);
    check.disabled=!value.trim();
    field.oninput=()=>{check.disabled=!field.value.trim();};
    field.onkeydown=e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();check.click();}};
    const reveal=btn(t("Show answer","Ver respuesta"),()=>submit(field.value,true));
    const actions=row(check,reveal);
    actions.classList.add("grade-actions");
    const list=el("ol","drill-list",queue.map((q,i)=>{
      const st=outcomes[i], cur=i===index, good=st==="right", missed=["wrong","empty"].includes(st);
      const b=el("button","drill-item"+(cur?" now":"")+(good?" ok":missed?" bad":""),
        el("span","drill-dot",good?"✓":missed?"✗":st==="almost"?"½":st?"?":String(i+1)),
        el("span","drill-item-t",q.kind==="command" ? q.question : q.task||q.question));
      b.type="button";
      if(cur) b.setAttribute("aria-current","step");
      b.onclick=()=>{index=i; next();};
      return el("li","",b);
    }));
    const brief=el("section","pan drill-brief",modules.exerciseContext(c),c.title && !(c.kind==="command" && /^[\w.-]+ · /.test(c.title))?kicker(c.title):null,el("h2","",c.task||c.question),StudyAcademy.given(c),
      tutor({...c,attempt:()=>field.value}),
      row(btn(t("Save to notebook","Guardar en el cuaderno"),()=>jot(c.question+"\n"+field.value))),
      queue.length>1?el("div","drill-queue",el("h3","",t("Exercises in this round","Ejercicios de esta ronda")),list):null);
    const pane=el("section","pan drill-term-pane",
      el("div","term-bar",icon("practice"),el("strong","",t("Your answer","Tu respuesta"))),
      StudyGrade.isCommand(c)?StudyAcademy.terminal(field):field,actions,result);
    area.replaceChildren(el("div","drill-split",brief,pane));
    if(matchMedia("(hover: hover) and (pointer: fine)").matches) field.focus({preventScroll:true});
  }
  next();
}
async function generate() {
  StudyFlow.dismiss();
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
  } catch {
    if (token === epoch) view.replaceChildren(box(
      p(retry()),
      row(btn(t("Retry", "Reintentar"), generate, true), btn(t("Back to recall", "Volver al repaso"), () => show("recall"))),
    ));
  }
}
// The course to print or read anywhere: what is essential of each chapter, its commands and the learner's own notes.
function notesText() {
  const plain = s => String(s).replace(/\r/g, "").trim();
  const chapters = (course.units || []).map(u => {
    const e = u.essential || { lines: [], codes: [] };
    // A short chapter has no summary: it is already one.
    const said = e.lines.length ? e.lines.map(l => "- " + plain(l)).join("\n") : u.theory.aloud ? "" : plain(u.theory.text).slice(0, 1200);
    const codes = e.codes.map(c => "```\n" + c.code + "\n```").join("\n\n");
    return said || codes ? ["## " + u.title, said, codes].filter(Boolean).join("\n\n") : "";
  }).filter(Boolean);
  const own = state.notes.trim();
  return ["# " + course.title, ...chapters, own ? "## " + t("My notes", "Mis notas") + "\n\n" + own : ""].filter(Boolean).join("\n\n") + "\n";
}
function saveFile(name, text, type) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function saveNotes() { saveFile(id + (lang === "es" ? "-apuntes.md" : "-notes.md"), notesText(), "text/markdown"); }
// The course in the programs the learner already uses. Everything is made here, nothing is sent.
function takeCard() {
  const plan = { ...StudySurvey.DEFAULTS, ...courseMeta.plan }, said = info(""), units = (course.units || []).filter(u => !u.hidden);
  said.setAttribute("role", "status");
  const pending = units.filter(u => !modules.done(u));
  const of = new Map(units.flatMap(u => (u.cards || []).map(c => [c.question + "\n" + c.answer, u.title])));
  const whole = cards.filter(c => c.question && c.answer && !isTemplateQ(c.question));
  const way = (mark, title, text, ...more) => el("div", "take", icon(mark), el("div", "stack tight", el("strong", "", title), text ? info(text) : null, ...more));
  const start = input(t("Time to start", "Hora de empezar"), "19:00", false, { type: "time", id: "take-time" });
  // Today counts only while the hour to start has not passed.
  const share = () => {
    const now = new Date(), late = start.value <= now.toTimeString().slice(0, 5);
    return StudyTake.sessions(pending, plan, StudyAcademy.iso(new Date(now.getFullYear(), now.getMonth(), now.getDate() + (late ? 1 : 0))));
  };
  const nice = d => new Date(d + "T12:00").toLocaleDateString(lang, { day: "numeric", month: "long" });
  const pace = `${plan.minutes || 45} min · ${plan.days === 1 ? t("1 day a week", "1 día a la semana") : plan.days + t(" days a week", " días a la semana")}`;
  const when = info(""), get = btn(t("Download calendar", "Descargar calendario"), () => {
    if (!/^\d\d:\d\d$/.test(start.value)) return start.focus();
    saveFile(id + ".ics", StudyTake.calendar({ id, title: course.title, rows: share(), start: start.value, exam: plan.date && plan.date >= StudyAcademy.iso() ? plan.date : null,
      stamp: new Date().toISOString().slice(0, 19).replace(/[-:]/g, "") + "Z", words: { exam: t("Target date", "Fecha objetivo") } }), "text/calendar");
    said.textContent = t("Import the file into a calendar of its own, in Google, Apple, Outlook or Thunderbird. If your plan changes, you delete that calendar and import the new one.",
      "Importa el archivo en un calendario aparte, en Google, Apple, Outlook o Thunderbird. Si cambias el plan, borras ese calendario e importas el nuevo.");
  }, false, { id: "take-calendar" });
  const tell = () => {
    const days = pending.length ? share() : [], last = days.at(-1)?.date, endless = days.length >= StudyTake.MOST;
    get.disabled = endless;
    when.textContent = pace + ". " + (endless ? t("At this pace it would take years: study more minutes or more days.", "A este ritmo tardarías años: estudia más minutos o más días.")
      : last ? t("The last one would be on ", "El último sería el ") + nice(last) + "." + (plan.date && last > plan.date ? " " + t("That is after your date: study more minutes or more days.", "Es después de tu fecha: estudia más minutos o más días.") : "") : "");
  };
  start.onchange = tell;
  tell();
  const ways = [
    units.length ? way("notebook", t("Notes", "Apuntes"), t("The essential of each chapter and your own notes, to read or print.", "Lo esencial de cada capítulo y tus notas, para leer o imprimir."),
      row(btn(t("Download notes", "Descargar apuntes"), saveNotes))) : null,
    whole.length ? way("recall", t("Cards for Anki", "Tarjetas para Anki"), t("In Anki: File → Import, and choose this file.", "En Anki: Archivo → Importar, y elige este archivo."),
      row(btn(t("Download cards", "Descargar tarjetas") + " · " + whole.length, () => saveFile(id + "-anki.txt", StudyTake.anki(whole.map(c => ({ question: c.question, answer: c.answer, tag: of.get(c.question + "\n" + c.answer) || "" })), course.title), "text/plain"), false, { id: "take-anki" }))) : null,
    pending.length ? way("schedule", t("Study days in your calendar", "Días de estudio en tu calendario"), "", when,
      row(el("label", "take-time", t("Start at", "Empezar a las"), start), get,
        btn(t("Change my plan", "Cambiar mi plan"), () => { openSettingsCard = "plan"; show("settings"); })), said) : null,
  ].filter(Boolean);
  if (!ways.length) return null;
  const card = box(head(t("Take the course with you", "Llévate el curso")), el("div", "takes", ways));
  card.id = "take-card";
  return card;
}
function notes() {
  const area = input(t("Notes", "Notas"), state.notes, true);
  area.dataset.keep = "notes-area";
  area.rows = 15;
  area.oninput = () => { state.notes = area.value; if (state.notes.trim() && starter) starter.hidden = true; save(); };
  const exp = btn(t("Save my progress", "Guardar mi progreso"), () => {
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
    finally { file.value = ""; }
  };
  const imp = el("label", "btn quiet file-btn", t("Load saved progress", "Cargar progreso guardado"), file);
  const starter = !state.notes.trim() ? el("div", "notes-starter stack tight",
    info(t("No notes yet. Jot down doubts, useful commands or save excerpts from any chapter.", "Sin notas todavía. Anota dudas, comandos útiles o guarda fragmentos desde cualquier capítulo.")),
    row(
      btn(t("Create quick template", "Crear plantilla rápida"), () => {
        area.value = t("## Questions\n\n## Key commands\n\n## Summary\n", "## Dudas\n\n## Comandos clave\n\n## Resumen\n");
        state.notes = area.value;
        if (starter) starter.hidden = true;
        save();
        area.focus();
      }, true),
      btn(t("Go to next chapter", "Ir al siguiente capítulo"), () => {
        const nxt = course.units?.length ? modules.nextUnit() : null;
        if (nxt) show("path", nxt.id);
        else show(course.units?.length ? "path" : "lessons");
      }),
    )) : null;
  const editor = box(
    starter,
    info(t("Autosaved per course. Keep credentials out of your notes.", "Guardado automático por curso. Evita anotar credenciales.")),
    area,
    row(exp, imp)), take = takeCard();
  let history;
  try { history = backups(); }
  catch { view.append(el("div", "notes-single", editor, take || ""), info(t("Local copies unavailable.", "Copias locales no disponibles."))); return; }
  if (!history.length) { view.append(el("div", "notes-single", editor, take || "")); return; }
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
      info(many(Object.values(copy.units).filter(x => x.rev > 0).length, t("chapter", "capítulo"), t("chapters", "capítulos")) + " · " + many(Object.keys(copy.read).length, t("lesson", "lección"), t("lessons", "lecciones"))), restore));
  }
  panel.id = "local-copies";
  view.append(el("div", "notes-grid", el("div", "stack", editor, take || ""), panel));
}
function mock() {
  const pool = [...cards, ...exercises];
  // The hands-on exam takes the whole page while it is open.
  const hands = state.exam ? null : modules.handsOn(x => { timer = x; });
  if (hands) view.append(hands);
  if (hands && state.hands) return;
  const addQuestions = !state.exam && createQuestions();
  if (addQuestions) view.append(row(addQuestions));
  if (!pool.length) {
    if (!hands || hands.id === "hands-on-no-machine") view.append(box(
      head(t("No questions yet", "No hay preguntas todavía")),
      p(t("Generate flashcards from the course excerpts or add more material to start a mock.", "Genera tarjetas desde los fragmentos del curso o añade más material para hacer un simulacro.")),
      row(
        btn(t("Generate cards", "Generar tarjetas"), () => { show("recall"); generate(); }, true),
        !catalog.offline ? btn(t("Add material", "Añadir material"), () => location.assign("index.html?course=" + encodeURIComponent(id) + "&view=add")) : null,
        btn(t("Back to Today", "Volver a Hoy"), () => show("plan")),
      ),
    ));
    return;
  }
  if (!state.exam) {
    const pickPool = [...cards];
    const cardEntries = cards.map(c => ({
      ans: normalizeTextAnswer(c.answer),
      q: normalizeTextAnswer(c.question),
    }));
    for (const ex of exercises) {
      const exAns = normalizeTextAnswer(ex.answer);
      const exQ = normalizeTextAnswer(ex.question);
      const dup = cardEntries.some(ce => ce.ans && ce.ans === exAns && (exQ === ce.q || (ce.q && exQ.endsWith(ce.q))));
      if (!dup) pickPool.push(ex);
    }
    const n = Math.min(10, pickPool.length);
    view.append(box(head(n + " " + t("questions", "preguntas") + " · " + n + " min"),
      p(t("The clock keeps running if you leave. Answers are auto-graded when you finish.", "El reloj sigue en marcha si sales. Al terminar se corrige automáticamente.")),
      btn(t("Start mock", "Empezar simulacro"), () => {
        const items = [];
        while (items.length < n) items.push(pickPool.splice(Math.floor(Math.random() * pickPool.length), 1)[0].key);
        state.exam = { items, answers: {}, marks: {}, end: Date.now() + 60000 * n };
        state.exam.forms=items.map(k=>StudyGrade.form(pool.find(c=>c.key===k),pool,state.exam.end));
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
  }
  const mockQuestion = c => {
    const raw = String(c.question || "").trim();
    if (!isTemplateQ(raw)) return raw;
    const stripped = raw.replace(/^(Resume el punto clave de |Summarise the key point of )/i, "").trim();
    const subject = stripped.split(" · ")[0].replace(/[.…]+$/, "").trim();
    return subject ? t(`What is the core idea of “${subject}”?`, `¿Qué es lo esencial de «${subject}»?`) : raw;
  };
  const forms=exam.forms || items.map(c=>({type:StudyGrade.isCommand(c)?"command":"text"}));
  const status=el("p","machine-note");
  status.setAttribute("role","status");
  const pending=()=>items.flatMap((c,i)=>exam.results[i].verdict==="unsure"?[{...c,i,question:mockQuestion(c),response:StudyGrade.responseFor(forms[i],exam.answers[i])}]:[]);
  const total=()=>StudyAcademy.points(exam.results.map(r=>r.verdict));
  const finish=btn(finished?t("Save result","Guardar resultado"):t("Grade the exam","Corregir el examen"),()=>{
    if(!finished) { exam.finished=true; save(); show("mock"); return; }
    const count=items.length-pending().length;
    if(count) state.score=pct(total(),count);  // closed without a score, the last one stays
    items.forEach((c,i)=>{
      const v=exam.results[i].verdict;
      if(v!=="unsure") grade(c,v==="right");
    });
    delete state.exam;
    save(); show("plan");
  },true);
  if(finished) {
    if(!exam.results) {
      exam.finished=true;
      exam.results=items.map((c,i)=>{
        const old=exam.auto?.[i];
        // Without that record the mark was set by hand in an earlier version: it stays.
        if((!old || ["manual","ai"].includes(old.method)) && ["1","0"].includes(exam.marks?.[i]))
          return {verdict:exam.marks[i]==="1"?"right":"wrong",reason:t("Score saved with this exam.","Nota guardada con este examen.")};
        const {verdict,reason}=StudyAcademy.assess(c,forms[i],exam.answers[i]||"");
        return {verdict,reason};
      });
      save();
    }
    const waiting=pending(), n=items.length-waiting.length;
    if(!n) finish.textContent=t("Close without a score","Cerrar sin nota");
    const summary=el("div","summary",n?ring(total(),n,undefined,total().toLocaleString(lang)+"/"+n):null,el("div","summary-text",
      el("p","lead",n?t(`${total()} of ${n} right`,`${total().toLocaleString(lang)} de ${n} bien`):t("No score yet","Aún sin nota")),
      waiting.length?info(t(`${waiting.length} to check. They do not lower your score.`,`${waiting.length} por comprobar. No bajan la nota.`)):null));
    summary.setAttribute("aria-live","polite");
    view.append(summary);
    const apply=rows=>{
      if(state.exam!==exam) return;
      let changed=false;
      waiting.forEach(({i},k)=>{
        const r=rows?.[k];
        if(r && r.verdict!=="unsure" && r.reason && exam.results[i].verdict==="unsure") { exam.results[i]=r; changed=true; }
      });
      if(changed) save();
      if(page==="mock") show("mock");
    };
    if(waiting.length && catalog.ai==="api" && !catalog.offline && !exam.asked) {
      exam.asked=true;
      save();
      finish.disabled=true;
      status.textContent=t("Checking the remaining answers with AI…","La IA está comprobando las respuestas pendientes…");
      StudyAcademy.askGrade(id,waiting).then(apply,()=>apply([]));
    } else if(waiting.length) {
      const field=input(t("Paste the AI reply here","Pega aquí la respuesta de la IA"),"",true);
      field.maxLength=12000;
      const copy=btn(t("Copy for a free AI","Copiar para una IA gratuita"),async()=>{
        const text=StudyGrade.prompt(waiting.map(c=>({...c,response:ai.redact(c.response)})),lang);
        if(await StudyFlow.copy(text)) copy.textContent=t("Copied","Copiado");
        else { field.value=text; field.focus(); field.select(); }
      });
      const read=btn(t("Read reply","Leer respuesta"),()=>{
        const rows=StudyGrade.read(field.value,waiting);
        if(rows.some(r=>r.verdict!=="unsure")) apply(rows);
        else status.textContent=t("No clear verdicts found.","No se han encontrado resultados claros.");
      });
      view.append(box(head(t("Answers to check","Respuestas por comprobar")),
        p(t("They may be right in another way. If you want to know, copy them, paste them into any free AI and bring its reply here.","Pueden estar bien de otra forma. Si quieres saberlo, cópialas, pégalas en cualquier IA gratuita y trae aquí su respuesta.")),row(copy),field,row(read)));
    }
    view.append(status);
    items.forEach((c,i)=>{
      const r=exam.results[i];
      view.append(box(head([(i+1)+". ",...StudyAcademy.ticks(mockQuestion(c))]),
        Object.assign(StudyAcademy.said(r.verdict,r.reason,{...c,question:mockQuestion(c)},exam.answers[i]),{title:r.verdict==="almost"?t("Half a point","Medio punto"):""}),
        info(t("Your answer", "Tu respuesta")),el("p","answer",exam.answers[i]||"—"),
        info(t("Reference", "Referencia")),el("p","answer",StudyAcademy.solution(c.answer,forms[i]))));
    });
  } else {
    items.forEach((c,i)=>{
      const field=StudyAcademy.answerField(forms[i],exam.answers[i]||"",value=>{
        if(time()) { exam.answers[i]=value; save(); }
      },t("Your answer","Tu respuesta")+" "+(i+1));
      view.append(box(head([(i+1)+". ",...StudyAcademy.ticks(mockQuestion(c))]),StudyAcademy.given(c),field));
    });
  }
  const abandonBtn = btn(t("Abandon", "Abandonar"), () => {
    if (confirm(t("Abandon this mock without saving the score?", "¿Abandonar este simulacro sin guardar la nota?"))) {
      delete state.exam;
      save();
      show("mock");
    }
  });
  view.append(row(finish,abandonBtn));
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
  const findStatus = el("p", "machine-note", "");
  findStatus.dataset.keep = "course-find-status";
  findStatus.setAttribute("role", "status");
  const results = el("div", "stack");
  let seq = 0, asking = false;
  async function ask(action) {
    const query = field.value.trim();
    if (!query) { field.focus(); return; }
    // An answer on its way can be stopped with its button: neither a second question nor a search takes its place.
    if (asking) return;
    const n = ++seq;
    if (action === "tutor") {
      asking = true;
      findStatus.className = "machine-note";
      findStatus.textContent = "";
      const out = el("div", "stack");
      results.replaceChildren(out);
      return ai.run(out, async signal => {
        const r = await studyRequest(action, {query,mode:mode.value},signal);
        signal.throwIfAborted();
        const note = query + "\n" + r.answer + "\n" + r.sources.map(s => s.title).join(" · ");
        out.replaceChildren(ai.reply(r, mode.value, r.answer && btn(t("Save to notebook", "Guardar en el cuaderno"), () => jot(note)),
          { query, onSuggest: w => { field.value = w; ask("tutor"); } }));
      }, true, () => ({ mode: mode.value, question: query })).finally(() => { asking = false; });
    }
    findStatus.className = "machine-note working";
    findStatus.textContent = t("Looking through this course…", "Consultando el curso…");
    try {
      const r = await studyRequest(action, { query });
      if (n !== seq) return;
      findStatus.className = "machine-note";
      findStatus.textContent = "";
      const noHitsCard = () => {
        const rawWords = [...new Set(query.split(/\s+/).map(w => w.replace(/[^\p{L}\p{N}_-]+/gu, "")).filter(w => w.length > 2))];
        const simpler = r.simpler?.length ? r.simpler : (rawWords.length > 1 ? rawWords.slice(0, 4) : []);
        const sug = r.suggestions || [];
        const topics = r.topics?.length ? r.topics : (course.units?.length ? course.units.slice(0, 4).map(u => u.title) : course.lessons.slice(0, 4).map(l => l.title));
        const tryTerm = w => () => { field.value = w; ask("search"); };
        return box(
          head(t(`No matches for “${query}”`, `No hay resultados para «${query}»`)),
          simpler.length ? el("div", "stack tight", info(t("Try fewer words:", "Prueba con menos palabras:")), row(simpler.map(w => Object.assign(btn(w, tryTerm(w)), { className: "fchip" })))) : null,
          sug.length ? el("div", "stack tight", info(t("Terms that appear in this course:", "Palabras que sí aparecen en este curso:")), row(sug.map(w => Object.assign(btn(w, tryTerm(w)), { className: "fchip" })))) : null,
          topics.length && !sug.length ? el("div", "stack tight", info(t("Or explore a topic:", "O explora un tema:")), row(topics.map(tp => Object.assign(btn(tp, tryTerm(tp)), { className: "fchip" })))) : null,
          row(
            btn(t("Ask tutor", "Consultar al tutor"), () => ask("tutor"), true),
            !catalog.offline ? btn(t("Add material on this", "Añadir material sobre esto"), () => location.assign("index.html?course=" + encodeURIComponent(id) + "&view=add&find")) : null,
            btn(t("See the topics", "Ver los temas"), () => show(course.units?.length ? "path" : "lessons")),
          ),
        );
      };
      const nodes = r.sources.length ? r.sources.map(source) : [Object.assign(noHitsCard(), { className: "card empty-guide" })];
      StudyFlow.still(results, () => nodes);
    } catch {
      if (n === seq) {
        findStatus.className = "machine-note bad";
        findStatus.textContent = retry();
        results.replaceChildren();  // what was found before does not answer this question
      }
    }
  }
  const form = el("form", "stack", field, row(search, mode, btn(t("Ask tutor", "Consultar al tutor"), () => ask("tutor"))));
  form.onsubmit = e => { e.preventDefault(); ask("search"); };
  view.append(box(form, info(t("Questions may reach your chosen model. Omit private data.", "Las consultas pueden llegar al modelo que elijas. Evita datos privados.")), findStatus), results);
  if (q) ask("search");
}
// The next free one, so that a second course on the same topic does not stop at the end.
function freeId(name) {
  const base = slugifyFolder(name), taken = new Set([...(catalog.courses || []), ...(catalog.aside || [])].map(c => c.id));
  if (!base || !taken.has(base)) return base;
  let n = 2;
  const next = k => `${base.slice(0, 39 - String(k).length).replace(/-+$/, "") || "c"}-${k}`;
  while (taken.has(next(n))) n++;
  return next(n);
}
function slugifyFolder(name) {
  return String(name || "")
    .normalize("NFD").replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 40);
}
async function loadInbox(opts) {
  const isOpts = opts && typeof opts === "object" && !("target" in opts);
  const startPaint = !!(isOpts && opts.startPaint);
  const endPaint = !(isOpts && opts.endPaint === false);
  createState.loading = true;
  createState.error = "";
  if (startPaint && page === "create") show("create");
  try {
    const [r, pr] = await Promise.all([
      fetch("/api/import/inbox", { cache: "no-store" }),
      fetch("/api/import/paths", { cache: "no-store" }).catch(() => null),
      loadSaved(),
    ]);
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw Error(j.error || `HTTP ${r.status}`);
    createState.folders = Array.isArray(j.folders) ? j.folders.filter(x => typeof x === "string") : [];
    createState.free = Array.isArray(j.free) ? j.free.filter(x => typeof x === "string") : [];
    // Opposite-language ready courses stay hidden in the fallback folder picker.
    const otherSuffix = lang === "es" ? "-en" : "-es";
    createState.examples = Array.isArray(j.examples) ? j.examples.filter(x => typeof x === "string" && !x.endsWith(otherSuffix)) : [];
    if (pr && pr.ok) {
      const pj = await pr.json().catch(() => null);
      if (pj && Array.isArray(pj.paths)) {
        createState.pathsData = pj;
        createState.pathsError = "";
      }
    } else if (!createState.pathsData) {
      createState.pathsError = t("Could not load learning paths.", "No se han podido cargar las rutas.");
    }
    createState.loaded = true;
    const all = folderNames();
    createState.brought = createState.brought.filter(x => all.includes(x));
    if (!createState.folder || !all.includes(createState.folder)) {
      createState.folder = createState.none ? "" : all[0] || "";
      if (!createState.idTouched && createState.folder && !createState.pathId) createState.id = freeId(createState.folder);
    }
  } catch (e) {
    createState.loaded = true;
    createState.folders = [];
    createState.error = netError(e) || t("Could not load inbox.", "No se pudo cargar inbox/.");
  } finally {
    createState.loading = false;
    if (endPaint && page === "create") show("create");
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
const problem = text => {
  if (typeof text === "string" && text.startsWith("Empty file:")) {
    const name = text.slice("Empty file:".length).trim();
    const msg = t("The file is empty or has no text.", "El archivo está vacío o no tiene texto.");
    return name ? `${msg} (${name})` : msg;
  }
  return ({
  "Video space": t("Not enough space for this upload. Try fewer videos.", "Falta espacio para la subida. Prueba con menos vídeos."),
  "Video limit": t("Check sizes and match each subtitle file to its video.", "Revisa los tamaños y usa el mismo nombre para el vídeo y sus subtítulos."),
  "Invalid video": t("Cannot read the video. Check the format and the video stream.", "No se puede leer el vídeo. Comprueba el formato y que contiene una pista de vídeo."),
  "Invalid subtitles": t("Use timed UTF-8 subtitles.", "Usa subtítulos UTF-8 con códigos de tiempo."),
  "Duplicate video": t("Use unique video names and one subtitle file each.", "Usa nombres distintos y un solo archivo de subtítulos por vídeo."),
  "Video offset": t("Upload interrupted. Try again.", "Se ha interrumpido la subida. Vuelve a intentarlo."),
  "Incomplete video": t("Incomplete video. Try again.", "Vídeo incompleto. Vuelve a intentarlo."),
  "Too many drafts": t("You already have four unfinished drafts. Finish or delete one under Create course.", "Ya tienes cuatro borradores sin terminar. Termina o borra uno en Crear curso."),
  "Draft not saved": t("The server could not save the draft. Check its free space. Nothing has changed.", "El servidor no ha podido guardar el borrador. Revisa su espacio libre. No ha cambiado nada."),
  "page address": t("That is not the address of a page. It starts with https://", "Eso no es la dirección de una página. Empieza por https://"),
  "page unknown": t("No site answers at that address. Check that it is written well.", "No hay ninguna web en esa dirección. Comprueba que está bien escrita."),
  "page private": t("That address is inside a private network, and from here only public pages are read. Copy its text and paste it below.", "Esa dirección es de una red privada y desde aquí solo se leen páginas públicas. Copia su texto y pégalo abajo."),
  "page refused": t("That site does not let its text be read from here. Open it, copy what helps you and paste it below.", "Esa web no deja leer su texto desde aquí. Ábrela, copia lo que te sirva y pégalo abajo."),
  "page reddit": t("Reddit does not let its text be read from here. Open the conversation, copy what helps you and paste it below.", "Reddit no deja leer su texto desde aquí. Abre la conversación, copia lo que te sirva y pégalo abajo."),
  "page empty": t("That page has hardly any text to read. Open it, copy what helps you and paste it below.", "Esa página casi no tiene texto que leer. Ábrela, copia lo que te sirva y pégalo abajo."),
  "page missing": t("That page no longer exists.", "Esa página ya no existe."),
  "page kind": t("That address is a file, not a page. Download it and add it below, under your files.", "Esa dirección es un archivo y no una página. Descárgalo y añádelo abajo, en tus archivos."),
  "page large": t("It is too long. Bring only the part you need.", "Es demasiado largo. Trae solo la parte que necesites."),
  "page down": t("That site does not answer now. Try later, or copy its text and paste it below.", "Esa web no responde ahora. Prueba más tarde, o copia su texto y pégalo abajo."),
  "reddit shape": t("Check both boxes: they are copied from the page of your application in Reddit.", "Revisa las dos casillas: se copian de la página de tu aplicación en Reddit."),
  "reddit key": t("Reddit does not accept that key. Check the ID and the secret.", "Reddit no acepta esa clave. Revisa el identificador y el secreto."),
  "reddit refused": t("The key is right, but Reddit has not approved that application for searching.", "La clave es correcta, pero Reddit no ha aprobado esa aplicación para buscar."),
  "reddit wait": t("Reddit asks to wait a little. Try again in a few minutes.", "Reddit pide esperar un poco. Prueba en unos minutos."),
  "reddit down": t("Reddit does not answer now. Try later.", "Reddit no responde ahora. Prueba más tarde."),
  "Already working": t("Other material is still coming. Wait for it to end.", "Todavía se está trayendo otro material. Espera a que acabe."),
  "No space": t("The server is short of space. Nothing was brought.", "Al servidor le queda poco espacio. No se ha traído nada."),
  "Nothing brought": t("It could not be brought: the site does not answer or there is no text inside. Try another one.", "No se ha podido traer: la web no responde o no tiene texto dentro. Prueba con otro."),
  "Could not save": t("The server could not save the material.", "El servidor no ha podido guardar el material."),
  "Two subjects": t("Those subjects do not belong together. Make one course of each.", "Esos temas no van juntos. Haz un curso de cada uno."),
  "Invalid search": t("Write a subject in a few words, without personal data.", "Escribe el tema en pocas palabras y sin datos personales."),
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
  "This course is part of the installation": t("This course is part of the installation.", "Este curso forma parte de la instalación."),
  "Already set aside": t("This course is already set aside.", "Este curso ya está apartado."),
  "Nothing to bring back": t("There is nothing to bring back.", "No hay nada que recuperar."),
  "Could not bring it back": t("It could not be brought back.", "No se ha podido recuperar."),
  "This course was set aside": t("This course was set aside.", "Este curso se apartó."),
  "Confirmation required": t("Confirmation is required to delete this course.", "Hace falta confirmación para borrar este curso."),
  "Unknown course": t("This course was not found.", "No se ha encontrado este curso."),
  "This course no longer exists": t("This course no longer exists.", "Este curso ya no existe."),
})[text] || text;
};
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
function netError(e) {
  if (e?.name === "TimeoutError") return t("It takes too long. Try again in a moment.", "Tarda demasiado. Prueba otra vez en un momento.");
  const msg = String(e?.message || "");
  if (e instanceof TypeError || e?.name === "AbortError" || /Failed to fetch|Load failed|NetworkError/i.test(msg)) {
    return t("No connection to the server. Try again when it is back.", "Sin conexión con el servidor. Vuelve a probar cuando responda.");
  }
  return msg || t("Could not connect to the server.", "No se pudo conectar con el servidor.");
}
async function importApi(action, body) {
  let r;
  try {
    r = await fetch("/api/import/" + action, { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body), signal: AbortSignal.timeout(120000) });
  } catch (e) { throw Error(netError(e)); }
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw Error(problem(j.error) || `HTTP ${r.status}`);
  if (["revise", "review", "proposal", "open"].includes(action) && (!j.draft || !j.token)) throw Error(t("Incomplete answer from the server.", "Respuesta incompleta del servidor."));
  if (action === "fill" && body.token === createState.token && (j.added || j.running)) createState.touched = true;
  // The answer for a draft that is no longer open does not bring it back.
  if (j.draft && !(["plan", "reload", "fill"].includes(action) && body.token && body.token !== createState.token)) { createState.draft = j.draft; createState.token = j.token; }
  return j;
}
async function revise(kind, unit) {
  if (catalog.offline) { $("notice").textContent = t("This needs the server. Try again when the connection is back.", "Esto necesita el servidor. Vuelve a probar cuando haya conexión."); return; }
  try {
    await importApi("revise", { id });
    if (typeof kind === "string") modules.openFill(createState.token, kind, unit);
    Object.assign(createState, { revising: true, publishedId: "", publishedTitle: "", error: "" });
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
  const pubBtn = $("create-publish-btn");
  if (pubBtn) { pubBtn.disabled = true; pubBtn.textContent = t("Publishing…", "Publicando…"); }
  const discBtn = $("create-discard-btn");
  if (discBtn) discBtn.disabled = true;
  try {
    // Somebody who asked for more material is shown where to look for it.
    createState.wanted = !!createState.draft.plan && createState.draft.plan.search !== "no" && !!createState.draft.report?.missing?.some(x => ["theory", "single", "official"].includes(x.id));
    const j = await importApi("publish", { token: createState.token });
    createState.saved = createState.saved.filter(d => d.token !== createState.token);
    const pubLab = createState.draft?.lab || createState.lab || "theory";
    const pubPath = createState.draft?.path || createState.pathId || "";
    const pubTitle = createState.draft?.title || createState.title || j.id;
    Object.assign(createState, { publishedId: j.id, publishedTitle: pubTitle, publishedLab: pubLab, publishedPath: pubPath, links: "", notes: "", files: [], draft: null, token: "", revising: false, step: "material", plan: null, title: "", id: "", idTouched: false, stage: "review", made: "", previous: null, unsaved: j.plan === false, selectedPath: null, pathId: "", objectives: [], usedFolders: foldersInUse(), kept: createState.later?.length ? { files: createState.files, notes: createState.notes, links: createState.links } : null, seek: [], ...clean() });
    await fetchCatalog();
    await loadInbox({ startPaint: false, endPaint: false });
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
  const onTopic = scopeCard(draft);
  if (onTopic) root.append(onTopic);
  const nothingLeft = !createState.revising && !total("chunks");
  if (draft.report && !createState.revising) root.append(row(btn(t("See the report", "Ver el informe"), () => { createState.stage = "report"; show("create"); }, false, { id: "see-report", disabled: busy || publishing })));
  if (draft.review) {
    const send = decisions => change("review", { decisions }).then(() => true, e => { createState.error = e.message; refresh(); return false; });
    root.append(modules.review(draft, Object.assign(send, { token: createState.token, apply: change }), busy || publishing));
  }
  if (!createState.revising) root.append(detail(t("Imported material", "Material importado"),
    list(t("Lessons", "Lecciones"), draft.lessons, l => l.title), list(t("Objectives", "Objetivos"), draft.objectives, o => o),
    list(t("Flashcards", "Tarjetas"), draft.cards, c => c.question), list(t("Exercises", "Ejercicios"), draft.exercises, x => x.title)));
  if (nothingLeft) {
    const picker = el("input", "");
    picker.type = "file";
    picker.accept = ".pdf,.epub,.docx,.pptx,.odt,.odp,.apkg,.md,.txt,.rst,.html,.htm,.vtt,.srt,.url";
    picker.hidden = true;
    const uploadBtn = btn(t("Upload another file", "Subir otro archivo"), () => picker.click(), false, { disabled: publishing || busy });
    picker.onchange = async () => {
      const f = picker.files?.[0];
      if (!f) return;
      try { await reloadDraftFile("", f); }
      catch (err) { createState.error = err.message; show("create"); }
      finally { picker.value = ""; }
    };
    root.append(el("div", "note row", el("span", "grow", t("Nothing on topic is left, so this cannot be published yet.", "No queda material del tema, así que aún no se puede publicar.")), picker, uploadBtn,
      !adding && createState.made === createState.token ? btn(t("Choose material again", "Volver a elegir material"), () => { Object.assign(createState, { draft: null, token: "", error: "", step: "material", keep: [], omit: [], later: [], answers: {} }); show("create"); }, false, { disabled: publishing || busy }) : null));
  }
  const left = draft.review?.blockers.length || 0;
  root.append(el("div", "publish-bar row",
    btn(publishing ? t("Publishing…", "Publicando…") : createState.revising ? t("Save changes", "Guardar cambios") : adding ? t("Add to course", "Añadir al curso") : t("Publish course", "Publicar curso"),
      publish, true, { id: "create-publish-btn", disabled: publishing || busy || left > 0 || nothingLeft }),
    btn(t("Discard draft", "Descartar borrador"), async () => {
      const gone = importApi("discard", { token: createState.token }).catch(() => {});
      Object.assign(createState, { draft: null, token: "", error: "", keep: [], omit: [], later: [], answers: {} });
      if (createState.revising) { createState.revising = false; show("plan"); } else show("create");
      await gone; await loadSaved();
      if (page === "create" && !createState.draft) show("create");
    }, false, { id: "create-discard-btn", disabled: publishing || busy }),
    left ? info(left + t(" pending", left === 1 ? " pendiente" : " pendientes")) : null,
    nothingLeft ? info(t("Nothing on topic is left, so this cannot be published.", "No queda material del tema, así que no se puede publicar.")) : null));
  return root;
}
function sourceInfoFor(raw, draft) {
  const cleanRaw = String(raw || "").trim();
  const [path] = cleanRaw.split(/#(.*)/s);
  const sources = draft?.review?.sources || {};
  let match = sources[cleanRaw] || sources[path] || null;
  if (!match) {
    const leaf = path.replace(/\/$/, "").split("/").pop().toLowerCase();
    match = Object.entries(sources).find(([k]) => {
      const kl = k.toLowerCase();
      return kl === leaf || kl.endsWith("/" + leaf) || path.toLowerCase().endsWith("/" + kl) || (leaf && kl.includes(leaf));
    })?.[1] || null;
  }
  const url = typeof match?.url === "string" && /^https:\/\//i.test(match.url) ? match.url : "";
  let title = match?.title || "";
  if (!title) {
    const base = path === "/" ? t("All the lessons of the folder", "Todas las lecciones de la carpeta") : path.replace(/\/$/, "").split("/").pop();
    const cleaned = base.replace(/^\d+[-_\s]+/, "").replace(/\.[a-z0-9]{1,5}$/i, "").replace(/[-_]+/g, " ").trim();
    title = cleaned ? cleaned[0].toUpperCase() + cleaned.slice(1) : base;
  }
  return { title, url };
}
// Whatever may not belong to the course is confirmed by the learner before anything is made with it.
function doubtsCard(draft) {
  const doubts = draft?.doubts || [];
  if (!doubts.length) return null;
  const topic = draft.scope.topic || draft.title, busy = createState.busy;
  const said = createState.answers ||= {};
  const options = [["keep", t("Yes, it belongs here", "Sí, es de este curso")], ["omit", t("No, leave it out", "No, déjalo fuera")], ["other", t("Keep it for another course", "Guárdalo para otro curso")]];
  const left = doubts.filter(d => !said[d.file]).length;
  const all = value => () => { doubts.forEach(d => { said[d.file] = value; }); show("create", undefined, true); };
  const card = box(
    head(t("Before creating the course: does this belong?", "Antes de crear el curso: ¿esto va dentro?")),
    el("p", "plain", many(doubts.length, t("document may not be about", "documento puede que no sea de"), t("documents may not be about", "documentos puede que no sean de")) + " «" + topic + "». "
      + t("Nothing is created until you answer. Your files are never deleted.", "No se crea nada hasta que contestes. Tus ficheros no se borran.")),
    doubts.length > 2 ? row(btn(t("Yes to all", "Sí a todos"), all("keep"), false, { disabled: busy }), btn(t("No to all", "No a todos"), all("omit"), false, { disabled: busy })) : null,
    ...doubts.map((d, n) => {
      const [path, part] = d.file.split(/#(.*)/s), src = sourceInfoFor(d.file, draft), url = (typeof d.url === "string" && /^https:\/\//i.test(d.url)) ? d.url : src.url;
      const label = part ? `${part} · ${src.title}` : src.title;
      const set = el("fieldset", "doubt", el("legend", "", label),
        el("p", "plain", d.why + (d.suggest ? " " + t("I suggest leaving it out.", "Te sugiero dejarlo fuera.") : "")),
        url ? el("div", "doubt-link", outside(t("Open original material", "Abrir material original"), url)) : null,
        d.excerpt ? el("blockquote", "doubt-excerpt", d.excerpt) : null,
        el("div", "doubt-options", ...options.map(([value, label]) => {
          const pick = el("input", "");
          Object.assign(pick, { type: "radio", name: "doubt-" + n, value, checked: said[d.file] === value, disabled: busy });
          pick.onchange = () => {
            said[d.file] = value;
            const missing = doubts.filter(x => !said[x.file]).length;
            const go = $("doubts-confirm");
            go.disabled = missing > 0;
            $("doubts-left").textContent = pending(missing);
          };
          return el("label", "", pick, el("span", "", label));
        })));
      return set;
    }),
  );
  const pending = n => n ? n + " " + t("to answer", "sin contestar") : t("All answered", "Todo contestado");
  const note = info(pending(left));
  note.id = "doubts-left";
  card.append(el("div", "publish-bar row", btn(t("Confirm and continue", "Confirmar y seguir"), async () => {
    const pickOf = (...values) => doubts.filter(d => values.includes(said[d.file])).map(d => d.file);
    const keep = pickOf("keep"), omit = pickOf("omit", "other"), other = pickOf("other");
    try {
      await change("confirm", { keep, omit });
      createState.keep = [...new Set([...(createState.keep || []), ...keep])];
      createState.omit = [...new Set([...(createState.omit || []), ...omit])];
      createState.later = [...new Set([...(createState.later || []), ...other])];
      Object.assign(createState, { answers: {}, touched: false });
    } catch (e) { createState.error = e.message; }
    show("create");
  }, true, { id: "doubts-confirm", disabled: busy || left > 0 }), note));
  card.id = "create-doubts";
  return card;
}
function scopeCard(draft) {
  const scope = draft?.scope;
  if (!scope || draft.doubts?.length) return null;
  const items = scope.items || [], out = items.filter(i => !i.included), near = items.filter(i => i.included && i.as);
  const inside = items.filter(i => i.included && !i.as && !i.file.includes("#"));
  if (!out.length && !scope.contrast) return null;
  const renderItem = (it, extra = "") => {
    const src = sourceInfoFor(it.file, draft);
    const label = src.title + (extra ? ` (${extra})` : "");
    return el("li", "", src.url ? outside(label, src.url) : el("span", "", label));
  };
  const section = (title, list, extraFn) => list.length ? el("div", "scope-group stack tight",
    el("strong", "", title + " · " + list.length),
    el("ul", "scope-list", list.slice(0, 12).map(it => renderItem(it, extraFn?.(it) || ""))),
    list.length > 12 ? info(t("and ", "y ") + (list.length - 12) + t(" more", " más")) : null) : null;
  const card = box(head(t("What goes into the course", "Qué entra en el curso")),
    scope.contrast ? el("p", "plain", scope.contrast) : null,
    section(t("Included", "Dentro"), inside),
    section(t("Related, also included", "Relacionado, también entra"), near, i => i.as),
    section(t("Left out", "Fuera"), out));
  card.id = "create-scope";
  return card;
}
const seekKinds = () => (createState.seek || []).filter(k => k !== "none");
async function runSeek(query = "") {
  const topic = (createState.topic || "").trim();
  const kinds = seekKinds();
  if (!topic) throw Error(t("Write the topic first.", "Escribe antes el tema."));
  if (!kinds.length) throw Error(t("Choose what to look for, or “No, only mine”.", "Elige qué buscar, o «No, solo lo mío»."));
  const asked = (query || topic).trim();
  // The results of before stay in sight only while they answer the same words.
  if (createState.found && createState.foundFor !== asked) createState.found = null;
  const found = await importApi("seek", { topic: asked, lang: createState.lang === "es" ? "es" : "en", kinds, ...(createState.together === asked ? { together: true } : {}) });
  createState.theme = "";
  // The subject or the places changed meanwhile: these results belong to another question.
  if ((createState.topic || "").trim() === topic && seekKinds().join() === kinds.join()) Object.assign(createState, { found, foundFor: asked });
}
// What belongs to one course and must not reach the next one.
const clean = () => ({ together: "", theme: "", taken: null, spare: [], told: "", paste: null, brought: [], picked: false, none: false, keep: [], omit: [], answers: {}, topic: "", found: null });
const folderNames = () => [...createState.folders, ...createState.free, ...createState.examples];
const activePath = () => createState.mode === "path" ? createState.selectedPath : null;
// The folders this course is made from: the ones brought for it, and the one of the list when it was chosen or there is nothing else.
function foldersInUse() {
  const { brought, picked, folder } = createState;
  const base = !activePath() && folder && (picked || !hasOwnInput() && !brought.length) ? [folder] : [];
  return [...new Set([...base, ...brought])];
}
const bringFolder = folder => { if (!createState.picked) createState.folder = folder; createState.brought = [...new Set([...createState.brought, folder])]; };
const leaveFolder = folder => { createState.brought = createState.brought.filter(x => x !== folder); if (createState.folder === folder) Object.assign(createState, { folder: "", picked: false, none: true }); };
const folderItemCount = folder => {
  let n = 0;
  if (createState.taken) for (const f of createState.taken.values()) if (f === folder) n++;
  return n;
};
const folderLabel = folder => {
  const n = folderItemCount(folder);
  return "«" + folder + "»" + (n > 1 ? ` · ${n}` : "");
};
function inUse() {
  const list = foldersInUse(), own = [createState.files?.length ? t("your files", "tus archivos") : "", createState.notes?.trim() ? t("your notes", "tus apuntes") : "", createState.links?.trim() ? t("your links", "tus enlaces") : ""].filter(Boolean);
  if (!createState.brought.length && list.length + own.length < 2) return null;
  const box = el("div", "note stack path-brought", el("span", "", t("This course will be made from:", "Este curso se hará con:")),
    ...list.map(x => el("div", "row", el("span", "grow", folderLabel(x)), btn(t("Leave out", "Quitar"), () => { leaveFolder(x); show("create"); }, false, { disabled: createState.busy }))),
    own.length ? el("span", "", t("And ", "Y ") + own.join(", ") + ".") : null);
  box.id = "create-in-use";
  return box;
}
// Free books, courses and documentation come whole. From a forum comes the answer when its licence allows it, and otherwise its link.
async function bringRows(rows) {
  const topic = (createState.topic || "").trim(), language = createState.lang === "es" ? "es" : "en";
  const whole = rows.filter(r => r.ref && r.copy !== false).slice(0, 10), loose = rows.filter(r => !whole.includes(r)).slice(0, 10);
  const course = createState.topicOf, taken = (list, folder) => {
    // Another course was opened meanwhile: this is not for it.
    if (createState.topicOf !== course) return;
    bringFolder(folder);
    for (const r of list) (createState.taken ||= new Map()).set(r.url, folder);
  };
  let failed = null;
  const missed = names => whole.filter(r => names.includes(r.ref.slice(r.ref.indexOf(":") + 1)));
  if (whole.length) {
    let { job } = await importApi("collect", { text: topic, lang: language, picks: whole.map(r => ({ site: r.site, ref: r.ref })) });
    for (let misses = 0; job?.state === "working";) {
      createState.bringing = job.total > 1 ? t(`Bringing ${job.done + 1} of ${job.total}…`, `Trayendo ${job.done + 1} de ${job.total}…`) : t("Bringing it…", "Trayéndolo…");
      const line = $("seek-status");
      if (line) line.textContent = createState.bringing;
      await new Promise(go => setTimeout(go, 700));
      try { const now = (await importApi("found", {})).job; if (!now || now.key !== job.key) throw Error("Interrupted"); job = now; misses = 0; }
      catch (e) { if (e.message === "Interrupted" || ++misses > 20) throw Error(t("It stopped halfway. Try again.", "Se ha quedado a medias. Inténtalo otra vez.")); }
    }
    createState.bringing = "";
    if (createState.topicOf !== course) return;
    createState.spare = missed(job?.failed || []);
    if (job?.state !== "done") failed = Error(problem(job?.error || "Nothing brought"));
    else taken(whole.filter(r => !createState.spare.includes(r)), job.folder);
    if (!failed) {
      const reasonText = code => ({
        rate_limit: t("site asked to wait", "el sitio pidió esperar"),
        http: t("site refused the request", "el sitio rechazó la petición"),
        licence: t("no free licence confirmed", "sin licencia libre confirmada"),
        too_large: t("too large", "demasiado grande"),
        empty: t("no readable text", "sin texto legible"),
        network: t("did not answer", "no respondió"),
      }[code] || "");
      const failedLabel = r => {
        const refId = r.ref.slice(r.ref.indexOf(":") + 1);
        const why = reasonText(job?.reasons?.[refId]);
        return why ? `${r.title} (${why})` : r.title;
      };
      createState.told = job.failed?.length ? t("Some could not be brought: ", "Algunos no se han podido traer: ") + createState.spare.map(failedLabel).join(", ") + "."
        : job.brought.some(b => b.left) ? t("Brought. It was so long that part of it was left out.", "Traído. Era tan largo que se ha quedado fuera una parte.") : t("Brought, with its text.", "Traído, con su texto.");
    }
  }
  if (loose.length) {
    const saved = await importApi("bring", {
      topic, lang: language,
      rows: loose.map(r => ({
        title: r.title || "", url: r.url, author: r.author || "", licence: r.licence || "",
        terms: r.terms || "", copy: !!r.copy, kind: r.kind || "notes", date: r.date || "",
        excerpt: r.copy ? String(r.excerpt || "").slice(0, 4000) : "",
      })),
    });
    taken(loose, saved.folder);
  }
  await loadInbox({ startPaint: false, endPaint: false });
  if (failed) throw failed;
}
// What was understood, before any result. When it does not make one course nothing was looked for, and there is always a way on.
function understoodCard(f, look) {
  const u = f?.understood;
  if (!u) return null;
  const pick = words => btn(words, () => { if (createState.busy) return; createState.topic = words; look(words); }, false, { disabled: createState.busy });
  if (u.verdict === "nothing") return el("div", "note stack seek-stop", el("b", "", t("I do not see any subject there", "Ahí no veo ningún tema")),
    el("p", "", t("Say what the course is about in a few words: “Kubernetes”, “home-made bread”, “history of Rome”.", "Di de qué es el curso en pocas palabras: «Kubernetes», «pan casero», «historia de Roma».")));
  if (u.verdict === "link") return el("div", "note stack seek-stop", el("b", "", t("That is an address, not a subject", "Eso es una dirección, no un tema")),
    row(btn(t("Bring that page", "Traer esa página"), () => { createState.paste = { url: createState.topic, text: "", title: "" }; createState.topic = ""; createState.found = { groups: {}, about: [], notices: [], reddit: null }; show("create"); }, true)));
  if (u.verdict !== "ok" && !f.about?.length) {
    const names = u.sides.join(t(" and ", " y "));
    return el("div", "note stack seek-stop", el("b", "", u.verdict === "apart" ? names + t(" do not belong together", " no van juntos") : t("Do ", "¿Van juntos ") + names + t(" go together?", "?")),
      el("p", "", u.verdict === "apart" ? t("They are different courses, so I have not looked for anything. Choose which one goes first.", "Son cursos distintos, así que no he buscado nada. Elige con cuál empiezas.")
        : t("They look like different courses. Choose one, or tell me that you do want both in the same one.", "Parecen cursos distintos. Elige uno, o dime que sí los quieres en el mismo.")),
      row(...u.sides.map(pick), u.verdict === "doubt" ? btn(t("Yes, together", "Sí, juntos"), () => { if (createState.busy) return; const words = (createState.topic || "").trim(); createState.together = words; look(words); }, false, { disabled: createState.busy }) : null));
  }
  const fixed = Object.entries(u.fixed || {}), parts = [];
  if (fixed.length) parts.push(info(fixed.map(([was, now]) => t(`You wrote “${was}”: I have looked for ${now}.`, `Has escrito «${was}»: he buscado ${now}.`)).join(" ")));
  if (u.themes.length > 1) {
    const chip = (key, words) => { const b = btn(words, () => { createState.theme = key; show("create"); }); b.className = "fchip" + ((createState.theme || "") === key ? " on" : ""); b.setAttribute("aria-pressed", String((createState.theme || "") === key)); b.dataset.keep = "theme-" + (key || "all"); return b; };
    parts.push(el("div", "row seek-themes", el("span", "", t(`I see ${u.themes.length} subjects:`, `Veo ${u.themes.length} temas:`)), chip("", t("All", "Todos")), ...u.themes.map(x => chip(x, x))));
  }
  if (u.left?.length) parts.push(el("div", "row seek-themes", el("span", "", t("Left for another search:", "Quedan para otra búsqueda:")), ...u.left.map(pick)));
  if (u.parts?.length) parts.push(el("div", "row seek-themes", el("span", "", t("It is a wide subject. Only one part:", "Es un tema amplio. Solo una parte:")), ...u.parts.map(pick)));
  return parts.length ? el("div", "stack seek-understood", ...parts) : null;
}
const isTaken = r => foldersInUse().includes(createState.taken?.get(r.url));
function readable(url) {
  const bare = String(url).replace(/^https:\/\//, "");
  try { return decodeURI(bare); } catch { return bare; }
}
const waitingEl = (() => {
  const dot = el("span", "job-dot"), txt = el("span", "grow", "");
  const box = el("div", "note row", dot, txt);
  box.id = "create-waiting";
  box.setAttribute("role", "status");
  return box;
})();
const syncWaiting = text => {
  const txt = waitingEl.querySelector(".grow");
  if (txt && txt.textContent !== text) txt.textContent = text;
};
const readyStatusEl = (() => {
  const x = el("p", "machine-note", "");
  x.id = "ready-status";
  x.setAttribute("role", "status");
  return x;
})();
let seekPickedCleanup = null;
function seekBasket() {
  const list = foldersInUse(), own = [createState.files?.length ? t("your files", "tus archivos") : "", createState.notes?.trim() ? t("your notes", "tus apuntes") : "", createState.links?.trim() ? t("your links", "tus enlaces") : ""].filter(Boolean);
  if (!createState.brought.length && list.length + own.length < 2) return null;
  const count = list.reduce((sum, x) => sum + (folderItemCount(x) || 1), 0);
  const label = count
    ? many(count, t("source chosen", "fuente elegida"), t("sources chosen", "fuentes elegidas"))
    : t("Your material", "Tu material");
  const menu = el("div", "seek-picked-menu stack",
    el("span", "small muted", t("This course will be made from:", "Este curso se hará con:")),
    ...list.map(x => el("div", "seek-picked-item", el("span", "grow", folderLabel(x)), btn(t("Leave out", "Quitar"), () => { leaveFolder(x); show("create"); }, false, { disabled: createState.busy }))),
    own.length ? el("span", "small muted", t("And ", "Y ") + own.join(", ") + ".") : null);
  const picked = el("details", "seek-picked", el("summary", "", label), menu);
  picked.dataset.keep = "seek-picked";
  const close = () => { if (picked.open) picked.open = false; };
  const onDocKey = e => { if (!picked.isConnected) return cleanup(); if (e.key === "Escape" && picked.open) { e.preventDefault(); close(); picked.querySelector("summary")?.focus({ preventScroll: true }); } };
  const onDocDown = e => { if (!picked.isConnected) return cleanup(); if (picked.open && !picked.contains(e.target)) close(); };
  const cleanup = () => {
    document.removeEventListener("keydown", onDocKey);
    document.removeEventListener("pointerdown", onDocDown);
  };
  seekPickedCleanup?.();
  seekPickedCleanup = cleanup;
  document.addEventListener("keydown", onDocKey);
  document.addEventListener("pointerdown", onDocDown);
  const basket = el("div", "seek-basket", el("div", "row seek-basket-row", picked));
  basket.id = "create-in-use";
  return basket;
}
async function working(fn, trigger, label) {
  if (createState.busy) return;
  Object.assign(createState, { busy: true, error: "", told: "", bad: false, spare: [] });
  const text = label || t("Working…", "Trabajando…");
  const statusEl = $("seek-status");
  if (statusEl) {
    statusEl.className = "seek-status working";
    statusEl.textContent = text;
  }
  const btnEl = trigger instanceof Element ? trigger : null;
  const anchorKey = btnEl?.dataset?.keep || "";
  const anchorTop = btnEl ? btnEl.getBoundingClientRect().top : null;
  const startY = window.scrollY;
  if (btnEl) {
    btnEl.disabled = true;
    btnEl.setAttribute("aria-busy", "true");
    if (btnEl.id === "seek-go") btnEl.textContent = t("Searching…", "Buscando…");
  }
  const seekGo = $("seek-go"), topicNext = $("topic-next");
  if (seekGo && seekGo !== btnEl) seekGo.disabled = true;
  if (topicNext) topicNext.disabled = true;
  const seekInputs = document.querySelectorAll?.("#seek-question input") || [];
  for (const x of seekInputs) x.disabled = true;
  try { await fn(); }
  catch (e) { createState.told = netError(e); createState.bad = true; }
  createState.busy = false; createState.bringing = "";
  if (page !== "create") return;
  show("create");
  if (anchorKey && anchorTop !== null && Math.abs(window.scrollY - startY) <= 2) {
    const esc = typeof CSS !== "undefined" && CSS.escape ? CSS.escape(anchorKey) : anchorKey.replace(/["\\]/g, "\\$&");
    const nowBtn = viewEl.querySelector('[data-keep="' + esc + '"]');
    if (nowBtn) {
      const delta = nowBtn.getBoundingClientRect().top - anchorTop;
      if (Math.abs(delta) > 0.5) window.scrollTo(window.scrollX, Math.max(0, Math.round(window.scrollY + delta)));
    }
  }
}
// What a machine may not read, a person can: open it, copy and paste.
function ownPage(found) {
  const s = createState.paste ||= { url: "", text: "", title: "" };
  const url = input("https://…", s.url, false, { id: "page-url", type: "url" }), text = input(t("Paste here what helps you", "Pega aquí lo que te sirva"), s.text, true, { id: "page-text" });
  url.maxLength = 1500; url.oninput = () => { s.url = url.value; };
  text.rows = 4; text.oninput = () => { s.text = text.value; };
  const label = (words, node) => { const l = el("label", "", words); l.htmlFor = node.id; return el("div", "stack tight", l, node); };
  const go = btn(t("Bring that page", "Traer esa página"), e => working(async () => {
    if (!s.url.trim()) throw Error(t("Paste the address of the page first.", "Pega antes la dirección de la página."));
    const j = await importApi("page", { url: s.url, text: s.text, topic: (createState.topic || "").trim(), lang: createState.lang === "es" ? "es" : "en" });
    if (createState.paste !== s) return;  // another course was opened meanwhile
    bringFolder(j.folder);
    createState.told = t("Brought: ", "Traída: ") + j.title;
    createState.paste = null;
    await loadInbox({ startPaint: false, endPaint: false });
  }, e?.currentTarget, t("Bringing it…", "Trayéndolo…")), false, { id: "page-go", disabled: createState.busy });
  const card = el("details", "seek-own", el("summary", "", t("Have you found something yourself? Bring any page", "¿Has encontrado algo por tu cuenta? Trae cualquier página")),
    el("div", "stack",
      label(t("Address", "Dirección"), url),
      label(t("Its text, only if the page does not let it be read", "Su texto, solo si la página no deja leerlo"), text),
      el("div", "row", go, info(t("It is for you to study: do not share a course with texts of others.", "Es para que estudies tú: no compartas un curso con textos de otros.")))));
  card.open = !!(s.url || s.text || createState.pasteOpen);
  card.ontoggle = () => { createState.pasteOpen = card.open; };
  return card;
}
function redditCard(place) {
  if (!place) return null;
  const out = outside(t("Search in Reddit", "Buscar en Reddit"), place.url);
  out.className = "btn";
  const forget = btn(t("Disconnect", "Desconectar"), e => working(async () => { await importApi("reddit", { forget: true }); place.connected = false; }, e?.currentTarget, t("Disconnecting…", "Desconectando…")), false, { disabled: createState.busy });
  if (place.connected) return el("div", "seek-reddit row", el("span", "grow", t("Reddit is connected: its conversations come with the forums.", "Reddit está conectado: sus conversaciones salen con los foros.")), out, forget);
  const ident = input(t("Identifier", "Identificador"), "", false, { id: "reddit-id", autocomplete: "off" }), secret = input(t("Secret", "Secreto"), "", false, { id: "reddit-secret", type: "password", autocomplete: "off" });
  const label = (words, node) => { const l = el("label", "", words); l.htmlFor = node.id; return el("div", "stack tight", l, node); };
  return el("div", "seek-reddit stack",
    el("div", "row", el("span", "grow", t("Reddit only lets people search, not apps. Open it with your account, and bring here the conversations that help you.", "Reddit solo deja buscar a personas, no a aplicaciones. Ábrelo con tu cuenta y trae aquí las conversaciones que te sirvan.")), out),
    el("details", "", el("summary", "", t("I have an application approved by Reddit", "Tengo una aplicación aprobada por Reddit")),
      el("div", "stack",
        el("p", "plain", t("Since November 2025 Reddit approves each application by hand, and it does not always say yes. If you have one of type “script”, its key makes the conversations come out here.", "Desde noviembre de 2025 Reddit aprueba cada aplicación a mano y no siempre dice que sí. Si tienes una de tipo «script», con su clave las conversaciones salen aquí.")),
        label(t("Identifier (client ID)", "Identificador (client ID)"), ident), label(t("Secret", "Secreto"), secret),
        el("div", "row", btn(t("Try and connect", "Probar y conectar"), e => { const body = { id: ident.value, secret: secret.value }; return working(async () => { await importApi("reddit", body); place.connected = true; await runSeek(); }, e?.currentTarget, t("Connecting…", "Conectando…")); }, false, { id: "reddit-go", disabled: createState.busy }),
          outside(t("My applications in Reddit", "Mis aplicaciones en Reddit"), "https://www.reddit.com/prefs/apps"),
          info(t("The key stays on your server.", "La clave se queda en tu servidor."))))));
}
// next: goes on with what is already chosen, where the form with its own button is not below.
function topicCard(adding = false, next = null) {
  // Adding to a course: its subject is known, and looking for more is only an offer.
  if (adding && createState.topicOf !== id) Object.assign(createState, clean(), { selectedPath: null, pathId: "", objectives: [], topicOf: id, topic: (courseMeta?.title || "").slice(0, 80) });
  if (!adding && createState.topicOf) Object.assign(createState, clean(), { topicOf: "" });
  const field = input(t("Prometheus, bread, Rome…", "Prometheus, pan, Roma…"), createState.topic || "", false, { id: "create-topic" });
  field.maxLength = 80;
  field.oninput = () => { createState.topic = field.value; createState.found = null; field.closest(".create-topic")?.querySelector(".seek-results")?.remove(); };
  field.onkeydown = e => { if (e.key === "Enter" && !createState.busy && !chosen.has("none")) { e.preventDefault(); search.click(); } };
  const options = [
    ["official", "reference", t("Official documentation", "Documentación oficial")],
    ["free", "chapters", t("Free material", "Material libre")],
    ["community", "users", t("Forums and community", "Foros y comunidad")],
    ...(adding ? [] : [["none", "lock", t("No, only mine", "No, solo lo mío")]]),
  ];
  const chosen = new Set(createState.seek || []);
  const boxes = options.map(([key, ic, label]) => {
    const c = el("input", "");
    c.type = "checkbox";
    c.id = "seek-" + key;
    c.checked = chosen.has(key);
    c.disabled = createState.busy;
    c.onchange = () => {
      if (createState.busy) return;
      const next = new Set(createState.seek || []);
      if (key === "none") createState.seek = c.checked ? ["none"] : [];
      else {
        next.delete("none");
        if (c.checked) next.add(key); else next.delete(key);
        createState.seek = [...next];
      }
      createState.found = null;
      show("create");
    };
    const lab = el("label", "seek-opt", c, icon(ic), el("span", "seek-opt-label", label));
    return lab;
  });
  const goalPlan = createState.plan ||= { ...StudySurvey.DEFAULTS };
  const examBar = !adding ? (() => {
    const { matched, all } = StudySurvey.examsFor(createState.topic || "");
    const goalSel = select(t("Goal", "Objetivo"), [
      ["learn", t("Learn the topic", "Aprender el tema")],
      ["exam", t("Pass an exam", "Aprobar un examen")],
    ], goalPlan.goal === "exam" ? "exam" : "learn", v => {
      goalPlan.goal = v;
      if (v !== "exam") goalPlan.target = "";
      show("create");
    }, { id: "seek-goal", disabled: createState.busy });
    if (goalPlan.goal !== "exam") return el("div", "seek-exam-bar", goalSel);
    const exOpts = [["", t("Choose an exam…", "Elige un examen…")], ...(matched.length ? matched : all).map(x => [x.id, x.label])];
    const currentEx = StudySurvey.EXAMS.find(x => x.label === goalPlan.target) || null;
    const exSel = select(t("Exam", "Examen"), exOpts, currentEx?.id || "", v => {
      const picked = StudySurvey.EXAMS.find(x => x.id === v) || null;
      goalPlan.target = picked ? picked.label : "";
      if (picked && !createState.topic?.trim()) createState.topic = picked.query.slice(0, 80);
      show("create");
    }, { id: "seek-exam", disabled: createState.busy });
    const searchExam = currentEx ? btn(t("Search exam material", "Buscar material del examen"), e => {
      createState.topic = currentEx.query.slice(0, 80);
      if (!createState.seek?.length || createState.seek.includes("none")) createState.seek = ["official", "free", "community"];
      working(() => runSeek(currentEx.query.slice(0, 80)), e?.currentTarget, t("Searching…", "Buscando…"));
    }, false, { id: "seek-exam-go", disabled: createState.busy }) : null;
    const matchedPath = currentEx?.pathId && createState.pathsData?.paths?.find(x => x.id === currentEx.pathId);
    const openPath = matchedPath ? btn(t("Suggested path", "Ver ruta sugerida"), () => pickPath(matchedPath), false, { id: "seek-exam-path", disabled: createState.busy }) : null;
    return el("div", "seek-exam-bar", goalSel, exSel, searchExam, openPath);
  })() : null;
  const ask = el("fieldset", "seek-ask", el("legend", "", adding ? t("Where I look", "Dónde busco") : t("Shall I look for more material on this?", "¿Busco más material sobre esto?")), el("div", "seek-grid", boxes));
  ask.id = "seek-question";
  const groups = createState.found?.groups && { ...createState.found.groups };
  if (groups && createState.theme) for (const key of Object.keys(groups)) groups[key] = groups[key].filter(r => r.theme === createState.theme);
  const names = [["official", t("Official", "Oficial")], ["free", t("Free", "Libre")], ["link", t("Free, link only", "Gratis, solo enlace")], ["forums", t("Forums", "Foros")], ["aside", t("This does not seem on topic", "No parece del tema")]];
  const f = createState.found || {}, total = groups ? names.reduce((n, [key]) => n + (key === "aside" ? 0 : (groups[key] || []).length), 0) : 0;
function openSourcePreview(r, key, trigger) {
  const taken = isTaken(r), only = r.copy === false || !r.ref && !r.excerpt;
  const groupNames = {
    official: t("Official documentation", "Documentación oficial"),
    free: t("Free material", "Material libre"),
    link: t("Free, link only", "Gratis, solo enlace"),
    forums: t("Forum / community", "Foro / comunidad"),
    aside: t("Not clearly on topic", "No parece del tema"),
  };
  const groupLabel = groupNames[key] || key || "";
  const meta = [r.where || r.site, r.author, r.licence, r.date || r.year].filter(Boolean).join(" · ");
  const whatIsKept = only
    ? t("Only its title, metadata and link are kept. Its text is not copied.", "Solo se guarda el título, los datos y el enlace. No se copia su texto.")
    : r.site === "github" || r.kind === "book" || r.kind === "course"
      ? t("Its text is brought into your draft folder. When you continue, Study Lab analyses it and shows its full outline and chapters before publishing.", "Se trae su texto a tu borrador. Al continuar, Study Lab lo analiza y te enseña el temario y los capítulos antes de publicar.")
      : t("Its text is brought into your draft folder so it can be reviewed before publishing.", "Se trae su texto a tu borrador para poder revisarlo antes de publicar.");
  const excerpt = String(r.excerpt || "").trim();
  const note = [r.note, r.why && r.why !== r.note ? r.why : ""].filter(Boolean).join(" ");
  document.querySelector("dialog.seek-preview-dialog")?.remove();
  const dlg = el("dialog", "seek-preview-dialog");
  dlg.setAttribute("aria-labelledby", "seek-preview-title");
  const titleEl = el("h3", "", r.title || r.url || t("Preview", "Vista previa"));
  titleEl.id = "seek-preview-title";
  const close = () => {
    if (dlg.open && typeof dlg.close === "function") dlg.close();
    else dlg.remove();
  };
  const closeBtn = btn(t("Close", "Cerrar"), close, false, { id: "seek-preview-close" });
  const addBtn = btn(taken ? t("Added", "Añadido") : only ? t("Add its link", "Añadir su enlace") : t("Add this one", "Añadir este"), () => {
    close();
    working(() => bringRows([r]), trigger, t("Bringing it…", "Trayéndolo…"));
  }, true, { id: "seek-preview-add", disabled: createState.busy || taken });
  const body = el("div", "stack seek-preview-body",
    el("div", "seek-preview-head",
      el("div", "row path-meta-pills",
        groupLabel ? el("span", "chip", groupLabel) : null,
        r.theme ? el("span", "chip", r.theme) : null,
        r.lang ? el("span", "chip", String(r.lang).toUpperCase()) : null,
        only ? el("span", "chip warn", t("Link only", "Solo enlace")) : null),
      titleEl,
      meta ? el("small", "muted", meta) : null),
    el("div", "note stack tight",
      el("strong", "", t("What will be added", "Qué se va a añadir")),
      el("p", "plain small", whatIsKept)),
    note ? el("div", "stack tight", el("strong", "", t("Summary", "Resumen")), el("p", "plain", note)) : null,
    excerpt ? el("div", "stack tight", el("strong", "", t("Excerpt", "Extracto")), el("p", "seek-preview-excerpt", excerpt.slice(0, 1200) + (excerpt.length > 1200 ? "…" : ""))) : null,
    r.scope ? el("p", "muted small", r.scope) : null,
    r.url ? el("div", "seek-item-url", outside(readable(r.url), r.url)) : null,
    el("div", "row seek-preview-actions", addBtn, closeBtn),
  );
  dlg.append(body);
  dlg.addEventListener("click", e => { if (e.target === dlg) close(); });
  dlg.addEventListener("close", () => { dlg.remove(); trigger?.focus?.({ preventScroll: true }); });
  document.body.append(dlg);
  if (typeof dlg.showModal === "function") dlg.showModal();
  else dlg.setAttribute("open", "");
  closeBtn.focus({ preventScroll: true });
}
const item = (r, key) => {
    const taken = isTaken(r), only = r.copy === false || !r.ref && !r.excerpt;
    const addBtn = btn(taken ? t("Added", "Añadido") : only ? t("Add its link", "Añadir su enlace") : t("Add this one", "Añadir este"), e => working(() => bringRows([r]), e?.currentTarget, t("Bringing it…", "Trayéndolo…")), false, { disabled: createState.busy || taken });
    addBtn.dataset.keep = "seek-item:" + (r.url || r.title);
    const prevBtn = btn(t("Preview", "Vista previa"), e => openSourcePreview(r, key, e?.currentTarget), false);
    prevBtn.dataset.keep = "seek-prev:" + (r.url || r.title);
    return el("li", "seek-item",
      el("div", "seek-item-copy",
        el("strong", "", r.title || r.url),
        r.url ? el("div", "seek-item-url", outside(readable(r.url), r.url)) : null,
        r.theme && !createState.theme ? el("small", "seek-theme", r.theme) : null,
        info([r.author, r.licence, r.date || r.year, r.why || r.note].filter(Boolean).join(" · ")),
        only && key !== "aside" ? el("small", "seek-only", t("Only its link is kept", "Solo se guarda su enlace")) : null),
      el("div", "row seek-item-actions", addBtn, prevBtn));
  };
  const list = (rows, key) => {
    const more = rows.slice(8);
    return [el("ul", "seek-list", rows.slice(0, 8).map(r => item(r, key))),
      more.length ? el("details", "seek-more", el("summary", "", t(`See ${more.length} more`, `Ver ${more.length} más`)), el("ul", "seek-list", more.map(r => item(r, key)))) : null];
  };
  const results = groups ? el("div", "seek-results",
    understoodCard(f, words => working(() => runSeek(words), null, t("Searching…", "Buscando…"))),
    !f.about?.length || f.understood?.themes?.length > 1 ? null : el("p", "plain seek-about", t("I have looked for: ", "He buscado: ") + (f.about || []).join(", ") + (f.english?.length ? t(" · in English: ", " · en inglés: ") + f.english.join(", ") : "") + "."),
    ...(f.notices || []).map(n => info(n)),
    ...names.map(([key, label]) => {
      const rows = groups[key] || [];
      if (!rows.length) return null;
      if (key === "aside") return el("details", "seek-more", el("summary", "", label + " · " + rows.length), ...list(rows, key));
      return el("div", "seek-group",
        el("div", "seek-group-head",
          el("h3", "", label + " · " + rows.length),
          rows.length > 1 && rows.length < 9 ? (() => {
            const gb = btn(t("Add this group", "Añadir este grupo"), e => working(() => bringRows(rows.filter(r => !isTaken(r))), e?.currentTarget, t("Bringing them…", "Trayéndolos…")), false, { disabled: createState.busy || rows.every(isTaken) });
            gb.dataset.keep = "seek-group:" + key;
            return gb;
          })() : null),
        ...list(rows, key));
    }).filter(Boolean),
    total || !f.about?.length ? null : el("div", "note stack seek-empty",
      el("b", "", t("There is nothing free with those words", "No hay nada libre con esas palabras")),
      el("p", "", t("Try simpler words, widen the sources, bring a page you like, or add your own files below.", "Prueba con palabras más sencillas, amplía las fuentes, trae una página que te guste o añade abajo tus archivos.")),
      row(
        seekKinds().length < 3 ? btn(t("Search all sources", "Ampliar a todas las fuentes"), e => {
          createState.seek = ["official", "free", "community"];
          working(() => runSeek(), e?.currentTarget, t("Searching…", "Buscando…"));
        }, true, { disabled: createState.busy }) : null,
        f.english?.length && f.english[0].toLowerCase() !== (createState.topic || "").trim().toLowerCase()
          ? btn(t("Search in English: ", "Buscar en inglés: ") + f.english[0], e => working(() => runSeek(f.english[0]), e?.currentTarget, t("Searching…", "Buscando…")), false, { disabled: createState.busy })
          : null,
        btn(t("Bring a page by address", "Traer una página por su dirección"), () => {
          createState.pasteOpen = true;
          show("create");
          setTimeout(() => $("page-url")?.focus(), 0);
        }, false, { disabled: createState.busy }),
        !adding ? btn(t("Use your own material", "Usar tu propio material"), () => {
          createState.mode = "own";
          show("create");
        }, false, { disabled: createState.busy }) : null,
      )),
    f.simpler?.length ? el("div", "row seek-simpler", el("span", "", t("Look only for:", "Buscar solo:")), ...f.simpler.map(w => btn(w, e => working(() => runSeek(w), e?.currentTarget, t("Searching…", "Buscando…")), false, { disabled: createState.busy }))) : null,
    redditCard(f.reddit),
    ownPage(),
  ) : null;
  const search = btn(createState.busy && !createState.bringing ? t("Searching…", "Buscando…") : t("Search", "Buscar"), e => working(() => runSeek(), e?.currentTarget, t("Searching…", "Buscando…")), true, { id: "seek-go", disabled: createState.busy || chosen.has("none") });
  const spare = createState.spare, basket = next && createState.brought.length ? seekBasket() : null;
  const nextBtn = basket ? btn(t("Go on with this", "Seguir con esto"), next, true, { id: "topic-next", disabled: createState.busy }) : null;
  const status = el("p", "seek-status" + (createState.busy ? " working" : "") + (createState.bad ? " bad" : ""), createState.bringing || createState.told || "");
  status.id = "seek-status";
  status.dataset.keepNode = "";
  status.setAttribute("role", "status");
  const spareRow = spare?.length && !createState.busy ? el("div", "row seek-spare", btn(t("Keep only the link", "Guardar solo el enlace"), e => working(() => bringRows(spare.map(r => ({ ...r, copy: false }))), e?.currentTarget, t("Saving…", "Guardando…")))) : null;
  const seekDock = el("div", "seek-dock", basket, status, spareRow, nextBtn);
  return el("section", "card create-topic",
    el("div", "topic-head",
      ...(adding ? [] : [el("span", "topic-kicker", t("Step 1 · Your subject", "Paso 1 · Tu tema"))]),
      el("h2", "", adding ? t("Shall I look for more material?", "¿Busco más material?") : t("What should the course be about?", "¿De qué quieres el curso?")),
      info(adding ? t("Optional. Say what is missing and where I should look. You choose what goes in.", "Opcional. Di qué falta y dónde busco. Tú eliges lo que entra.") : t("Any subject, whether it is about computers or not. With your own material, with what I find, or with both.", "Cualquier tema, sea o no de informática. Con tu material, con lo que yo encuentre o con las dos cosas."))),
    el("div", "create-topic-bar", field, search),
    examBar,
    ask,
    results,
    seekDock,
  );
}
const hasOwnInput = () => !!(createState.links?.trim() || createState.notes?.trim() || createState.files?.length);
const hasMaterial = () => hasOwnInput() || !!foldersInUse().length;
const labName = key => ({
  theory: t("Theory only", "Solo teoría"), code: t("Code editor / terminal", "Editor / terminal de código"),
  ssh: "SSH", docker: "Docker", kubernetes: "Kubernetes", openshift: "OpenShift", proxmox: "Proxmox",
}[key] || key || t("Theory only", "Solo teoría"));
const foldText = s => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const isAsideCourse = cid => (catalog.aside || []).some(c => c.id === cid);
const pathExample = (item, preferred) => {
  const exMap = item?.example;
  if (!exMap) return null;
  const folder = exMap[preferred] || exMap.es || exMap.en;
  if (!folder) return null;
  return (createState.pathsData?.examples || []).find(x => x.folder === folder) || null;
};
function pickPath(item) {
  const l = lang === "es" ? "es" : "en";
  const objs = (item.objectives?.[l] || item.objectives?.en || []).map(text => ({ text, on: true }));
  Object.assign(createState, {
    mode: "path",
    selectedPath: item,
    pathId: item.id,
    objectives: objs,
    title: item.title?.[l] || item.title?.en || item.id,
    id: freeId(item.id),
    idTouched: true,
    lang: l,
    lab: item.lab || "theory",
    keep: [], omit: [], answers: {},
    error: "",
    publishedId: "",
    publishedTitle: "",
  });
  show("create");
}
async function publishExample(ex, trigger) {
  if (!ex || createState.publishingExample || createState.busy) return;
  Object.assign(createState, { publishingExample: ex.folder, error: "", publishedId: "", publishedTitle: "" });
  const btnEl = trigger instanceof Element ? trigger : null;
  if (btnEl) { btnEl.disabled = true; btnEl.textContent = t("Publishing…", "Publicando…"); }
  readyStatusEl.className = "machine-note working";
  readyStatusEl.textContent = t("Publishing ", "Publicando ") + ex.title + "…";
  try {
    const j = await importApi("example", { folder: ex.folder, id: ex.id });
    readyStatusEl.className = "machine-note";
    readyStatusEl.textContent = "";
    Object.assign(createState, {
      publishedId: j.id,
      publishedTitle: ex.title || j.title || j.id,
      publishedLab: ex.lab || "theory",
      publishedPath: ex.path || "",
      wanted: false,
      unsaved: false,
      publishingExample: "",
    });
    await fetchCatalog();
    await loadInbox({ startPaint: false, endPaint: false });
    chrome();
  } catch (e) {
    const msg = e.message || t("Could not publish course.", "No se pudo publicar el curso.");
    createState.error = msg;
    createState.publishingExample = "";
    readyStatusEl.className = "machine-note bad";
    readyStatusEl.textContent = msg;
  }
  if (page === "create") show("create");
}
// Where the learner is on the way to a course.
function steps() {
  const hasDoubts = !!createState.draft?.doubts?.length;
  const names = [t("Material", "Material"), t("Questions", "Preguntas"), t("Preview", "Vista previa"), t("Review", "Revisión")];
  if (hasDoubts) names.splice(2, 0, t("Confirm", "Confirmar"));
  const at = createState.publishedId ? names.length : hasDoubts ? 2 : createState.draft ? createState.stage === "report" ? 2 : 3 : createState.step === "answers" ? 1 : 0;
  return el("ol", "steps-line" + (hasDoubts ? " has-five" : ""), names.map((name, i) => {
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
function focusImportError() {
  const alert = document.querySelector('#create-course-view [role="alert"]');
  if (alert) {
    alert.tabIndex = -1;
    alert.focus();
    alert.scrollIntoView({ block: "center" });
  }
}
const isRecording = f => /\.(mp4|mov|webm|mkv)$/i.test(f.name);
const isCaption = f => /\.(vtt|srt)$/i.test(f.name);
function splitFiles(files, adding) {
  const stems = new Set(adding ? [] : files.filter(isRecording).map(f => f.name.toLowerCase().replace(/\.[^.]+$/, "")));
  const media = [], docs = [];
  for (const f of files) {
    const paired = isCaption(f) && stems.has(f.name.toLowerCase().replace(/(?:\.(?:es|en)(?:[-_]\w+)?)?\.[^.]+$/, ""));
    (paired || (!adding && isRecording(f)) ? media : docs).push(f);
  }
  return { media, docs };
}
async function uploadMedia(media) {
  const total = media.reduce((n, f) => n + f.size, 0);
  let sent = 0;
  const { batch, block } = await importApi("video", { files: media.map(({ name, size }) => ({ name, size })) });
  for (const [index, file] of media.entries()) {
    for (let offset = 0; offset < file.size; offset += block) {
      syncWaiting(t("Keep this tab open · Uploading ", "Mantén esta pestaña abierta · Subiendo ") +
        file.name + " · " + Math.floor(100 * sent / total) + "%");
      const chunk = file.slice(offset, offset + block);
      const { data } = await upload(chunk);
      await importApi("video", { batch, index, offset, data });
      sent += chunk.size;
    }
  }
  return batch;
}
function uploadLimit(all, adding) {
  const { media, docs: files } = splitFiles(all, adding);
  if (media.some(f => !f.size || (isCaption(f) && f.size > 16000000))) return problem("Video limit");
  return files.length > 12 || files.reduce((n, f) => n + f.size, 0) > 16000000
    ? t("Maximum 12 files and 16 MB", "Máximo 12 archivos y 16 MB") : "";
}
async function analyse(adding, ai, replaces) {
  if (createState.busy) return;
  const folders = foldersInUse();
  const onPath = !adding && !!activePath();
  const cleanObjs = onPath ? (createState.objectives || []).filter(o => o.on && o.text.trim()).map(o => o.text.trim()) : [];
  Object.assign(createState, { busy: true, error: "", publishedId: "", publishedTitle: "" });
  const label = createState.title.trim() || createState.id;
  syncWaiting(t("Reading the material of ", "Leyendo el material de ") + label + t(". A long course takes a few minutes. You can leave this page: it goes on, and you will be told how it ends.", ". Un curso largo tarda unos minutos. Puedes salir de esta página: sigue solo y te aviso de cómo acaba."));
  const host = $("create-course-view");
  if (host && !waitingEl.isConnected) {
    const line = host.querySelector(":scope > .steps-line");
    if (line) line.after(waitingEl); else host.prepend(waitingEl);
  }
  // What the attempt before said is over.
  for (const x of host?.querySelectorAll('[role="alert"], #create-published') || []) x.remove();
  if (page === "create" && !waitingEl.isConnected) show("create");
  for (const idName of ["create-draft-btn", "create-next", "create-back"]) {
    const x = $(idName);
    if (x) x.disabled = true;
  }
  try {
    const selected = createState.files || [];
    const limit = uploadLimit(selected, adding);
    if (limit) throw Error(limit);
    const { media, docs } = splitFiles(selected, adding);
    const videoBatch = media.length ? await uploadMedia(media) : undefined;
    const { job } = await importApi("draft", {
      videoBatch, append: adding,
      folder: folders[0] || "",
      ...(folders.length > 1 ? { also: folders.slice(1) } : {}),
      links: (createState.links || "").split(/\r?\n/).map(x => x.trim()).filter(Boolean),
      notes: createState.notes || "",
      files: await Promise.all(docs.map(upload)),
      id: createState.id,
      title: createState.title.trim(),
      lang: createState.lang === "es" ? "es" : "en",
      lab: createState.lab,
      ai,
      background: true,
      ...(replaces ? { replaces } : {}),
      transcribe: !!createState.transcribe,
      ...(adding ? {} : { plan: createState.plan, videos: createState.plan.videos !== false }),
      ...(onPath && createState.pathId ? { path: createState.pathId } : {}),
      ...(cleanObjs.length ? { objectives: cleanObjs } : {}),
      ...(!adding && (createState.topic || "").trim() ? { topic: createState.topic.trim() } : {}),
      ...(createState.keep?.length ? { keep: createState.keep } : {}),
      ...(createState.omit?.length ? { omit: createState.omit } : {}),
    });
    createState.waiting = label;
    syncWaiting(t("Reading the material of ", "Leyendo el material de ") + createState.waiting + t(". A long course takes a few minutes. You can leave this page: it goes on, and you will be told how it ends.", ". Un curso largo tarda unos minutos. Puedes salir de esta página: sigue solo y te aviso de cómo acaba."));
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
    if (page === "create") {
      show("create");
      if (createState.error) focusImportError();
    }
  }
}
async function reloadDraftFile(replaceName, fileObj) {
  if (createState.busy || !createState.token) return;
  if (fileObj.size > 16000000) throw Error(t("Maximum 16 MB per file.", "Máximo 16 MB por archivo."));
  const token = createState.token;
  createState.busy = true;
  createState.error = "";
  try {
    const uploaded = await upload(fileObj);
    await importApi("reload", { token, file: uploaded, replace: replaceName || "" });
  } finally {
    createState.busy = false;
  }
  if (page === "create") show("create");
}
// A course that is being updated keeps its own plan. One request after another, so the last answer is the one that stays.
function sendPlan(plan) {
  const { draft, token } = createState, of = draft?.review?.update ? draft.id : null;
  const sent = (createState.keeping || Promise.resolve()).then(() => importApi("plan", of ? { id: of, plan } : { token, plan }))
    .then(j => { if (of && of === id && j?.plan && courseMeta) courseMeta.plan = j.plan; return j; });
  createState.keeping = sent.catch(() => {});
  return sent;
}
// Answers of the preview: one request at a time and in order. Each one carries the ones still on their way.
function keepPlan(patch) {
  const token = createState.token, wish = createState.wish?.token === token ? createState.wish.plan : null;
  const plan = { ...createState.plan, ...createState.draft.plan, ...createState.unkept?.token === token ? createState.unkept.plan : null, ...wish, ...patch };
  createState.draft.plan = plan;
  createState.wish = { token, plan };
  createState.keeping = sendPlan(plan).then(() => { if (createState.unkept?.token === token) createState.unkept = null; }, () => { createState.unkept = { token, plan }; })
    .then(() => { if (createState.wish?.plan === plan) createState.wish = null; });
}
function create() {
  const adding = !!id && placeAdd;
  if (catalog.offline) {
    return void view.append(box(
      head(t("Offline", "Sin conexión")),
      p(t("Creating courses needs the server. You can keep studying the courses saved on this device.", "Crear cursos necesita el servidor. Puedes seguir estudiando los cursos guardados en este dispositivo.")),
      row(Object.assign(link(t("Go to academy", "Ir a la academia"), "/portable/index.html"), { className: "btn" })),
    ));
  }
  if (!createState.lang) createState.lang = lang;
  if (!createState.readyLang) createState.readyLang = lang;
  if (!createState.modeInit) {
    createState.modeInit = true;
    const reqMode = params.get("mode");
    if (params.has("find") || reqMode === "own") createState.mode = "own";
    else if (reqMode === "ready") createState.mode = "ready";
    else createState.mode = "path";
  }
  if (!createState.loaded && !createState.loading) loadInbox({ startPaint: false, endPaint: true });
  // No form until the folders are known. Drawing it twice would lose what is typed in between.
  if (!createState.loaded) return void view.append(info(t("Loading…", "Cargando…")));

  const root = el("div", "stack");
  root.id = "create-course-view";
  view.append(root);

  if (createState.waiting) {
    syncWaiting(t("Reading the material of ", "Leyendo el material de ") + createState.waiting + t(". A long course takes a few minutes. You can leave this page: it goes on, and you will be told how it ends.", ". Un curso largo tarda unos minutos. Puedes salir de esta página: sigue solo y te aviso de cómo acaba."));
    root.append(waitingEl);
  }
  if (createState.error) {
    const emptyErr = /vacío|empty|no se ha encontrado texto|no readable text/i.test(createState.error);
    const loadErr = /inbox|conexión|connection|cargar/i.test(createState.error);
    const alertBox = el("div", "note row", el("span", "grow", createState.error),
      emptyErr && !createState.draft ? btn(t("Choose other files", "Elegir otros archivos"), () => {
        createState.step = "material";
        createState.error = "";
        if (createState.mode === "path" && !createState.selectedPath) createState.mode = "own";
        show("create");
        const input = $("source-files");
        if (input) {
          input.focus();
          input.click();
        } else $("source-notes")?.focus();
      }) : null,
      loadErr && !createState.draft ? btn(t("Retry", "Reintentar"), loadInbox) : null);
    alertBox.setAttribute("role", "alert");
    root.prepend(alertBox);
  }
  if (createState.publishedId) {
    const pubMeta = catalog.courses.find(c => c.id === createState.publishedId);
    const pubTitle = pubMeta?.title || createState.publishedTitle || createState.publishedId;
    const showMachine = (pubMeta && !pubMeta.native && (pubMeta.labProvider !== "theory" || pubMeta.path))
      || !!createState.publishedPath || (createState.publishedLab && createState.publishedLab !== "theory");
    const pubCard = box(
      head(createState.publishedId === id ? t("Course updated", "Curso actualizado") : t("Course published", "Curso publicado")),
      info(createState.publishedId === id ? t("Your progress is untouched. Chapters that changed are marked.", "Tu progreso sigue igual. Los capítulos que han cambiado quedan marcados.") : pubTitle),
      createState.unsaved ? el("p", "note", t("The course is ready, but your plan could not be saved. Set it again in Settings.", "El curso está listo, pero no se ha podido guardar tu plan. Vuelve a ponerlo en Ajustes.")) : null,
      row(
        btn(t("Open course", "Abrir curso"), () => switchCourse(createState.publishedId), true, { id: "create-open-btn" }),
        showMachine ? btn(t("Configure machine", "Configurar máquina"), () => location.assign("index.html?course=" + encodeURIComponent(createState.publishedId) + "&view=target"), false, { id: "create-machine-btn" }) : null,
        createState.wanted ? btn(t("Search for free material", "Buscar material libre"), () => { location.href = "index.html?course=" + encodeURIComponent(createState.publishedId) + "&view=add&find"; }, false, { id: "create-find" }) : null,
        createState.later?.length ? btn(t("Create the other course", "Crear el otro curso"), () => {
          const topic = createState.later[0].split(/[#/]/).pop().replace(/\.[^.]+$/, "");
          Object.assign(createState, { publishedId: "", publishedTitle: "", publishedLab: "", publishedPath: "", idTouched: false, title: "", id: "", selectedPath: null, pathId: "", objectives: [], mode: "own", step: "material", later: [], ...clean(), ...(createState.kept || {}), kept: null, topic, brought: createState.usedFolders.filter(x => folderNames().includes(x)) });
          show("create");
        }, false, { id: "create-later" }) : null,
        btn(t("Create another", "Crear otro"), () => { Object.assign(createState, { publishedId: "", publishedTitle: "", publishedLab: "", publishedPath: "", idTouched: false, later: [], kept: null }); show("create"); }),
      ),
    );
    pubCard.id = "create-published";
    pubCard.className = "card stack pub-done";
    root.append(pubCard);
    return;
  }
  if (!adding && !createState.revising) root.prepend(steps());
  // Only the material this draft was made from can make it again, not whatever is selected now.
  // Its decisions belong to it, so making it again starts the review from zero.
  const sure = () => !createState.touched || confirm(t("The draft will be prepared again and what you decided in the review will be lost. Continue?", "El borrador se preparará de nuevo y se perderá lo que has decidido en la revisión. ¿Seguir?"));
  const own = !adding && createState.made === createState.token && hasMaterial();
  if (createState.draft?.doubts?.length) {
    return void root.append(doubtsCard(createState.draft), row(btn(t("Discard draft", "Descartar borrador"), async () => {
      const gone = importApi("discard", { token: createState.token }).catch(() => {});
      Object.assign(createState, { draft: null, token: "", error: "", keep: [], omit: [], later: [], answers: {} });
      await gone; await loadSaved();
      show("create");
    }, false, { disabled: createState.busy })));
  }
  const again = (step, nextLang) => {
    if (!sure()) return;
    // The material is read again with the new answers. This draft stays saved until the next one is ready.
    createState.previous = { token: createState.token, id: createState.draft.id };
    Object.assign(createState, { plan: { ...StudySurvey.DEFAULTS, ...createState.draft.plan }, title: createState.draft.title, id: createState.draft.id, idTouched: true, lang: nextLang || createState.draft.lang, lab: createState.draft.lab, draft: null, token: "", step });
    show("create");
  };
  if (createState.draft?.report && createState.stage === "report" && !createState.revising) return void root.append(...[scopeCard(createState.draft)].filter(Boolean), survey.report(createState.draft, {
    busy: createState.busy,
    reload: reloadDraftFile,
    edit: patch => {
      const plan = { ...createState.plan, ...createState.draft.plan, ...patch };
      if (createState.draft?.review?.update) {
        const draft = createState.draft;
        createState.busy = true;
        refresh();
        return sendPlan(plan).then(j => { draft.plan = j?.plan || plan; createState.unkept = null; createState.error = ""; }, e => { createState.error = e.message; })
          .finally(() => { createState.busy = false; show("create"); });
      }
      return change("plan", { plan }).then(() => { createState.unkept = null; }, e => { createState.error = e.message; show("create"); });
    },
    // The page has already changed. The server only keeps the last answer, one request at a time.
    keep: patch => keepPlan(patch),
    next: async focus => {
      const token = createState.token;
      // Something else may be chosen while the last one is being saved. What was chosen decides the course, so nothing goes on without it.
      const settled = async () => { for (let last; last !== createState.keeping;) { last = createState.keeping; await last; } };
      await settled();
      if (createState.token !== token || page !== "create") return;
      if (createState.unkept?.token === token) { keepPlan({}); await settled(); }
      if (createState.token !== token || page !== "create") return;
      if (createState.unkept?.token === token) {
        createState.error = t("Your last choice could not be saved. Check the connection and press Continue again.", "No se ha podido guardar tu última elección. Comprueba la conexión y vuelve a pulsar Seguir.");
        return show("create");
      }
      createState.error = "";
      createState.stage = "review"; if (focus === "sources") modules.openReviewSources?.(); if (focus === "fill") modules.openFill(createState.token); show("create"); },
    // Without its material at hand a draft could not be made again, so there is no way back from it.
    back: !own ? null : (step = "answers", nextLang) => again(step, nextLang),
    add: !own ? null : () => again("material"),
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
    if (!createState.idTouched) idInput.value = createState.id = freeId(titleInput.value);
  };
  const folderSel = select(
    t("Inbox folder", "Carpeta en inbox/"),
    createState.folders.length + createState.free.length + createState.examples.length ? [["", t("None", "Ninguna")], ...createState.folders.map(f => [f, f]), ...createState.free.map(f => [f, f]), ...createState.examples.map(f => [f, t("Example · ", "Ejemplo · ") + f])] : [["", t("No folders found in inbox/.", "No hay carpetas en inbox/.")]],
    foldersInUse().includes(createState.folder) ? createState.folder : "",
    val => {
      Object.assign(createState, { folder: val, picked: !!val, none: !val, keep: [], omit: [], answers: {} });
      if (hasOwnInput() || createState.brought.length) return show("create");
      if (!createState.idTouched) {
        createState.id = freeId(val);
        idInput.value = createState.id;
      }
      if ($("free-delete")) $("free-delete").hidden = !createState.free.includes(val);
    },
    { id: "create-folder", disabled: !(createState.folders.length + createState.free.length + createState.examples.length) || createState.busy },
  );
  const langSel = select(t("Course language", "Idioma del curso"), [["es", "Español (es)"], ["en", "English (en)"]], createState.lang, v => { createState.lang = v; }, { id: "create-lang" });
  const labNote = el("small", "muted small");
  const syncLabNote = () => {
    labNote.textContent = createState.lab === "code"
      ? t("No built-in IDE runs inside Study Lab yet. Practise in your own editor/terminal (e.g. VS Code) or connect a Docker/SSH machine to check exercises automatically.", "Study Lab todavía no incluye un IDE interno. Practica en tu editor/terminal (p. ej. VS Code) o conecta una máquina Docker/SSH para comprobar ejercicios automáticamente.")
      : "";
  };
  syncLabNote();
  const labSel = select(t("Lab provider", "Proveedor de laboratorio"), [
    ["theory", t("Theory only", "Solo teoría")],
    ["code", t("Code editor / terminal (local IDE)", "Editor / terminal de código (IDE local)")],
    ["ssh", "SSH"], ["docker", "Docker"],
    ["kubernetes", "Kubernetes"], ["openshift", "OpenShift"], ["proxmox", "Proxmox"],
  ], createState.lab, v => { createState.lab = v; syncLabNote(); }, { id: "create-lab" });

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
  const queue = el("div", "stack"), queueMsg = el("div", "stack-sm");
  queueMsg.id = "dl-queue-msg";
  const jobKey = "study-download:" + (adding ? id : "new");
  const getQueueMsg = () => document.getElementById("dl-queue-msg") || queueMsg;
  const focusVideos = () => {
    const inp = document.getElementById("source-videos");
    if (inp) inp.click();
    else { createState.mode = "own"; show("create"); requestAnimationFrame(() => document.getElementById("source-videos")?.click()); }
  };
  const focusDocs = () => {
    const inp = document.getElementById("source-files");
    if (inp) inp.click();
    else { createState.mode = "own"; show("create"); requestAnimationFrame(() => document.getElementById("source-files")?.click()); }
  };
  const focusFolder = () => {
    const sel = document.getElementById("create-folder");
    if (sel) { sel.scrollIntoView({ behavior: "smooth", block: "center" }); sel.focus(); return; }
    createState.mode = "own";
    show("create");
    requestAnimationFrame(() => {
      const next = document.getElementById("create-folder");
      if (next) { next.scrollIntoView({ behavior: "smooth", block: "center" }); next.focus(); }
    });
  };
  const showConnectorNotice = (providerName, lead) => {
    const nice = providerName ? providerName.charAt(0).toUpperCase() + providerName.slice(1) : t("this platform", "esta plataforma");
    getQueueMsg().replaceChildren(el("div", "guide-dl-alert stack-sm",
      p(lead || t(`${nice} has no connector installed in this container yet.`, `${nice} todavía no tiene un conector instalado en este contenedor.`)),
      row(
        btn(t("Upload videos", "Subir vídeos"), focusVideos, true),
        btn(t("Upload documents", "Subir documentos"), focusDocs),
        btn(t("Choose server folder", "Elegir carpeta"), focusFolder),
        btn(t("How to configure connector", "Cómo configurar conector"), () => StudyGuide?.connectorHelp(providerName, { lang: () => lang, onUploadVideos: focusVideos, onUploadDocs: focusDocs, onFolder: focusFolder })))));
  };
  async function cancelJob() {
    try {
      const job = JSON.parse(read(jobKey) || "null");
      if (!job?.job) { write(jobKey, ""); getQueueMsg().replaceChildren(); return; }
      const r = await fetch("/api/import/jobs/" + encodeURIComponent(job.job) + "/cancel", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
      if (r.status === 404) {
        write(jobKey, "");
        getQueueMsg().replaceChildren(info(t("The request was already removed.", "La solicitud ya no estaba en la cola.")));
        return;
      }
      if (!r.ok) {
        getQueueMsg().replaceChildren(info(t("Could not cancel the request right now. Check your session and try again.", "No se pudo cancelar la solicitud ahora mismo. Comprueba tu sesión e inténtalo de nuevo.")));
        return;
      }
      const data = await r.json().catch(() => ({}));
      if (!data.cancelled) {
        getQueueMsg().replaceChildren(info(t("Could not cancel the request right now.", "No se pudo cancelar la solicitud ahora mismo.")));
        return;
      }
      write(jobKey, "");
      getQueueMsg().replaceChildren(info(t("Download request cancelled.", "Solicitud de descarga cancelada.")));
    } catch {
      getQueueMsg().replaceChildren(info(t("Could not cancel the request right now.", "No se pudo cancelar la solicitud ahora mismo.")));
    }
  }
  async function checkJob() {
    try {
      const job = JSON.parse(read(jobKey) || "null");
      if (!job) { getQueueMsg().replaceChildren(); return; }
      const r = await fetch("/api/import/jobs/" + encodeURIComponent(job.job));
      if (!r.ok) {
        if (r.status === 404) { write(jobKey, ""); getQueueMsg().replaceChildren(); return; }
        throw Error();
      }
      const data = await r.json();
      const name = data.provider || job.provider || "";
      const nice = name ? name.charAt(0).toUpperCase() + name.slice(1) : "";
      if (data.status === "ready") {
        write(jobKey, "");
        createState.links = "";
        await loadInbox();
        if (foldersInUse().includes(job.folder)) {
          Object.assign(createState, { folder: job.folder, picked: true });
          getQueueMsg().replaceChildren(info(t("Download ready. Folder selected.", "Descarga lista. Carpeta seleccionada.")));
        } else {
          getQueueMsg().replaceChildren(info(t("Download finished, but the folder is not visible in inbox/. Check your Docker volume mounts.", "La descarga terminó, pero la carpeta no aparece en inbox/. Revisa los volúmenes montados.")));
        }
      } else if (data.status === "pending" && data.adapterReady === false) {
        showConnectorNotice(name, t(
          `${nice} · Pending pickup, and this container has no connector installed for ${nice}. Resolve it directly below:`,
          `${nice} · Pendiente de recogida, y este contenedor no tiene conector instalado para ${nice}. Puedes resolverlo aquí mismo:`
        ));
      } else {
        getQueueMsg().replaceChildren(info(nice + " · " + (data.status === "pending" ? t("Pending", "Pendiente") : t("Failed", "Ha fallado"))));
      }
    } catch { getQueueMsg().replaceChildren(info(t("Job unavailable", "Solicitud no disponible"))); }
  }
  if (catalog.downloaders?.length) {
    const dlStatus = catalog.downloaderStatus || {};
    const summary = catalog.downloaders.map(n => {
      const nice = n.charAt(0).toUpperCase() + n.slice(1);
      return `${nice} (${dlStatus[n] ? t("ready", "listo") : t("no connector", "sin conector")})`;
    }).join(" · ");
    queue.append(
      info(t("Downloaders: ", "Descargadores: ") + summary),
      row(
        btn(t("Request download", "Solicitar descarga"), async () => {
          const url = links.value.trim();
          if (!url) { getQueueMsg().replaceChildren(info(t("Paste a course link first.", "Pega primero un enlace de curso."))); return; }
          try {
            const r = await fetch("/api/import/download", {method:"POST",headers:{"Content-Type":"application/json"},
              body:JSON.stringify({url})});
            if (r.status === 409) {
              const j = await r.json().catch(() => ({}));
              showConnectorNotice(j.provider || "");
              return;
            }
            if (!r.ok) throw Error();
            write(jobKey, JSON.stringify(await r.json()));
            await checkJob();
          } catch {
            getQueueMsg().replaceChildren(info(t("Unsupported link or missing adapter.", "Enlace incompatible o conector ausente.")));
          }
        }),
        btn(t("Check download", "Consultar descarga"), checkJob),
        btn(t("Cancel request", "Cancelar solicitud"), cancelJob)),
      queueMsg);
    if (read(jobKey)) checkJob();
  }
  const notesField = input(t("Paste your notes", "Pega tus apuntes"), createState.notes || "", true, {id:"source-notes"});
  notesField.oninput = () => { createState.notes = notesField.value; };
  // Leaving a field tells again what the course will be made from.
  for (const x of [notesField, links]) x.addEventListener("change", () => { const now = inUse(), old = $("create-in-use"); if (now && old) old.replaceWith(now); });
  const files = el("input","");
  files.id = "source-files";
  files.type = "file";
  files.multiple = true;
  const videoInput = el("input", "");
  videoInput.type = "file";
  videoInput.accept = ".mp4,.mov,.webm,.mkv,.srt,.vtt";
  videoInput.multiple = true;
  videoInput.hidden = true;
  videoInput.id = "source-videos";
  const names = info(""), videoNames = info("");
  const clearVideos = btn(t("Remove selection", "Quitar selección"), () => {
    createState.files = splitFiles(createState.files || [], adding).docs;
    videoInput.value = "";
    selection();
  });
  function selection() {
    const { media, docs } = splitFiles(createState.files || [], adding);
    names.textContent = docs.map(f => f.name).join(" · ");
    videoNames.textContent = media.map(f => f.name).join(" · ");
    clearVideos.hidden = !media.length;
  }
  selection();
  files.onchange = () => {
    createState.files = [...splitFiles(createState.files || [], adding).media, ...files.files];
    selection();
  };
  videoInput.onchange = () => {
    if (!videoInput.files.length) return;
    const chosen = [...videoInput.files];
    if (chosen.some(f => !isRecording(f) && !isCaption(f))) {
      videoNames.textContent = problem("Invalid video");
      return;
    }
    const { media, docs } = splitFiles(createState.files || [], adding);
    const stemOf = f => f.name.toLowerCase().replace(isCaption(f) ? /(?:\.(?:es|en)(?:[-_]\w+)?)?\.[^.]+$/ : /\.[^.]+$/, "");
    if (chosen.some(isRecording)) {
      createState.files = [...docs, ...chosen];
    } else {
      const replaced = new Set(chosen.map(stemOf));
      const keepSubs = media.filter(f => isCaption(f) && !replaced.has(stemOf(f)));
      createState.files = [...docs, ...media.filter(isRecording), ...keepSubs, ...chosen];
    }
    selection();
  };
  const uploadField = () => el("div", "create-src-slot path-own-files",
    !adding && el("div", "video-upload",
      btn(t("Upload my video course", "Subir mi curso en vídeo"), () => videoInput.click(), true), videoInput,
      info(t("MP4, WebM, MOV, MKV · Video size depends on available disk space.", "MP4, WebM, MOV, MKV · El tamaño del vídeo depende del espacio libre en el servidor.")),
      info(t("Add matching subtitles for study material (Linux.mp4 + Linux.srt or .vtt, up to 16 MB).", "Añade subtítulos para estudiar el contenido (Linux.mp4 + Linux.srt o .vtt, hasta 16 MB).")),
      videoNames, clearVideos),
    field("source-files", t("Documents · 16 MB total", "Documentos · 16 MB en total"), files), names);
  const answers = !adding && createState.step === "answers", busy = createState.busy;
  const createOr = () => el("p", "create-or", t("Or choose a learning path", "O elige una ruta"));
  const modesBar = () => {
    const data = createState.pathsData;
    const tabs = [
      ["path", "compass", t("Topic or path", "Tema o ruta"), data ? String(data.paths.length) : ""],
      ["own", "folder", t("Your material", "Tu material"), ""],
      ["ready", "check", t("A ready-made course", "Un curso ya hecho"), data ? String(data.examples.length) : ""],
    ];
    const bar = el("div", "create-modes", tabs.map(([key, ic, label, count]) => {
      const b = btn("", () => {
        if (createState.mode === key && !(key === "path" && createState.selectedPath)) return;
        if (key === "path" && createState.mode === "path" && createState.selectedPath) {
          createState.selectedPath = null;
        } else {
          createState.mode = key;
        }
        createState.error = "";
        show("create", undefined, { stay: true });
      }, false, { id: "create-mode-" + key });
      b.className = "create-mode" + (createState.mode === key ? " on" : "");
      b.setAttribute("role", "tab");
      b.setAttribute("aria-selected", createState.mode === key ? "true" : "false");
      b.append(...[icon(ic), el("span", "create-mode-label", label), count ? el("span", "create-mode-count", count) : null].filter(Boolean));
      return b;
    }));
    bar.setAttribute("role", "tablist");
    bar.setAttribute("aria-label", t("How to create a course", "Cómo crear un curso"));
    return bar;
  };
  const pillNames = (ids, map) => (ids || []).map(x => el("span", "chip small", map?.[x] || x));
  const combinedPills = (sw, pl, data) => {
    const seen = new Set();
    const out = [];
    for (const [ids, map] of [[sw, data?.software], [pl, data?.platforms]]) {
      for (const x of ids || []) {
        const label = map?.[x] || x;
        const k = label.toLowerCase();
        if (seen.has(k)) continue;
        seen.add(k);
        out.push(el("span", "chip small", label));
      }
    }
    return out;
  };
  const stop = text => {
    createState.error = text;
    show("create");
    focusImportError();
  };
  const submitStep1 = async e => {
    e.preventDefault();
    if (!adding && createState.mode !== "own") {
      if (!adding && !createState.selectedPath && !(createState.seek || []).length) return stop(t("Say whether I should look for more material.", "Di si busco más material."));
      if (!activePath() && seekKinds().length && (createState.topic || "").trim() && !createState.found) {
        return working(() => runSeek(), e?.submitter, t("Searching…", "Buscando…"));
      }
      if (!activePath() && seekKinds().length && createState.found?.understood && !createState.found.about?.length && (createState.topic || "").trim()) return stop(createState.found.understood.verdict === "nothing" || createState.found.understood.verdict === "link"
        ? t("Say first what the course is about.", "Di antes de qué es el curso.") : t("Choose first which of those subjects the course is about.", "Elige antes de cuál de esos temas es el curso."));
    }
    if (!hasMaterial()) return stop(activePath()
      ? t("Bring free material above or add your own files, notes or links first.", "Trae antes material libre arriba o añade tus propios archivos, apuntes o enlaces.")
      : t("Add some material first: files, notes, links or a folder. Or approve a search result.", "Añade antes algo de material: archivos, apuntes, enlaces o una carpeta. O aprueba un resultado de la búsqueda."));
    const ownFiles = createState.files || [];
    const limit = uploadLimit(ownFiles, adding);
    if (limit) return stop(limit);
    if (ownFiles.length && !foldersInUse().length && !createState.notes?.trim() && !createState.links?.trim()) {
      const emptyNames = [];
      let allEmpty = true;
      for (const f of ownFiles) {
        if (f.size === 0) emptyNames.push(f.name);
        else if (/\.(md|txt|rst|vtt|srt|html?|csv|log)$/i.test(f.name || "")) {
          const raw = await f.text().catch(() => null);
          if (raw === null) return stop(t("That file can no longer be read: ", "Ese archivo ya no se puede leer: ") + f.name);
          if (!raw.trim()) emptyNames.push(f.name);
          else allEmpty = false;
        } else allEmpty = false;
      }
      if (allEmpty && emptyNames.length) return stop(problem("Empty file: " + emptyNames.join(", ")));
    }
    if (!createState.title && (createState.topic || "").trim()) createState.title = createState.topic.trim().replace(/^./, x => x.toUpperCase());
    if (adding) return analyse(true, !!createState.ai);
    const direct = hasOwnInput(), folders = foldersInUse();
    createState.error = "";
    const kind = name => /\.(vtt|srt)$/i.test(name) ? "subtitles" : /\.(mp4|webm|mkv|mov)$/i.test(name) ? "video" : /\.(mp3|wav|m4a)$/i.test(name) ? "audio" : "other";
    if (createState.scanning) return;
    const kinds = {};
    let silent = 0;
    if (direct) {
      for (const f of createState.files || []) kinds[kind(f.name)] = (kinds[kind(f.name)] || 0) + 1;
      const stem = f => f.name.replace(/(?:\.[a-z]{2})?\.[^.]+$/i, "");
      const told = new Set((createState.files || []).filter(f => kind(f.name) === "subtitles").map(stem));
      silent = (createState.files || []).filter(f => ["audio", "video"].includes(kind(f.name)) && !told.has(stem(f))).length;
    }
    if (folders.length) {
      createState.scanning = true;
      try {
        for (const folder of folders) {
          const found = await importApi("scan", { folder });
          for (const [k, n] of Object.entries(found.kinds || {})) kinds[k] = (kinds[k] || 0) + n;
          silent += found.silent || 0;
        }
      } catch (err) { return stop(err.message); } finally { createState.scanning = false; }
      if (page !== "create") return;
      // Something was added or left out while it was being read: it is read again.
      if (foldersInUse().join("\0") !== folders.join("\0")) return submitStep1(e);
    }
    createState.scan = { kinds, silent };
    if (!createState.idTouched && createState.title && (direct || createState.brought.length)) createState.id = freeId(createState.title);
    if (!createState.title && !direct && folders.length) createState.title = (folders[0][0].toUpperCase() + folders[0].slice(1)).replace(/[-_]+/g, " ");
    createState.step = "answers";
    return show("create");
  };
  if (!adding && !answers && createState.mode === "path") {
    root.append(...[savedDrafts(false), modesBar()].filter(Boolean));
    if (!createState.selectedPath) root.append(topicCard(false, submitStep1), createOr());
    const data = createState.pathsData;
    if (!data) {
      root.append(box(head(t("Learning paths", "Rutas de aprendizaje")),
        info(createState.pathsError || t("The catalogue of learning paths could not be loaded.", "No se ha podido cargar el catálogo de rutas.")),
        row(btn(t("Retry", "Reintentar"), loadInbox, true))));
      return;
    }
    const l = lang === "es" ? "es" : "en";
    if (createState.selectedPath) {
      const item = createState.selectedPath;
      const ex = pathExample(item, l);
      const areaObj = data.areas.find(a => a.id === item.area);
      const backBtn = btn("", () => { createState.selectedPath = null; createState.error = ""; show("create"); }, false, { id: "path-back" });
      backBtn.className = "path-back";
      backBtn.append(icon("back"), el("span", "", t("Back to paths", "Volver a rutas")));
      const exAside = !!(ex && !ex.installed && isAsideCourse(ex.id));
      const header = box(
        row(areaObj ? el("span", "chip", icon(areaObj.icon), areaObj.title[l] || areaObj.title.en) : null,
          el("span", "chip", labName(item.lab)),
          ex ? el("span", exAside ? "chip warn" : "chip ok", ex.installed ? t("Already installed", "Ya instalado") : exAside ? t("Set aside", "Apartado") : t("Ready-made course", "Curso listo")) : null),
        head(item.title[l] || item.title.en),
        p(item.audience[l] || item.audience.en),
      );
      header.className = "card path-picked";
      const readyBanner = ex ? box(
        el("div", "row path-ready-row",
          el("div", "grow",
            el("strong", "", ex.installed ? t("This course is already in your academy", "Este curso ya está en tu academia") : exAside ? t("This course is set aside", "Este curso está apartado") : t("Ready to start without setup", "Listo para empezar sin preguntas")),
            info(`${ex.title} · ${ex.chapters} ${t("chapters", "capítulos")} · ${ex.labs} labs · ${ex.lang.toUpperCase()}`)),
          row(
            ex.installed
              ? btn(t("Open course", "Abrir curso"), () => switchCourse(ex.id), true, { id: "path-ready-open" })
              : exAside
                ? btn(t("Bring back", "Recuperar curso"), () => restoreAside(ex.id), true, { id: "path-ready-restore" })
                : btn(createState.publishingExample === ex.folder ? t("Publishing…", "Publicando…") : t("Publish now", "Publicar ya"), e => publishExample(ex, e?.currentTarget), true, { id: "path-ready-publish", disabled: !!createState.publishingExample || busy }),
          ))) : null;
      if (readyBanner) { readyBanner.className = "card path-ready-banner"; readyBanner.append(readyStatusEl); }
      const ownForm = el("form", "stack",
        head(t("Your own material (optional if you bring free material)", "Tu propio material (opcional si traes material libre)")),
        inUse(),
        el("div", "create-sources path-own-sources",
          uploadField(),
          el("div", "create-src-slot", field("source-notes", t("Notes", "Apuntes"), notesField)),
          el("div", "create-src-slot", field("source-links", t("Links · one per line", "Enlaces · uno por línea"), links), queue)),
        info(t("Brought free material is combined with your files, notes and links. Nothing enters the course until you review the report.", "El material libre traído se combina con tus archivos, apuntes y enlaces. Nada entra en el curso hasta que revises el informe.")),
        row(btn(busy ? t("Reading your material…", "Leyendo tu material…") : t("Next", "Siguiente"), null, true, { id: "create-next", type: "submit", disabled: busy })),
      );
      ownForm.id = "create-course-form";
      ownForm.className = "card stack";
      ownForm.onsubmit = submitStep1;
      const qList = item.queries?.[l] || item.queries?.en || [];
      const finderNode = finder.view(qList[0] || item.title[l] || "", true, { flat: true });
      const leftCol = el("div", "stack", finderNode, ownForm);
      const countBadge = el("small", "muted small");
      const updateCount = () => {
        const on = createState.objectives.filter(o => o.on && o.text.trim()).length;
        countBadge.textContent = `${on}/${createState.objectives.length} ${t("active objectives", "objetivos activos")}`;
      };
      const objList = el("ul", "path-objs-list");
      const fitObj = ta => { ta.style.height = "auto"; ta.style.height = ta.scrollHeight + "px"; };
      const renderObjs = () => {
        objList.replaceChildren(...createState.objectives.map((o, idx) => {
          const chk = el("input", "");
          chk.type = "checkbox";
          chk.checked = o.on;
          chk.setAttribute("aria-label", t("Include objective", "Incluir objetivo") + " " + (idx + 1));
          const txt = el("textarea", "path-obj-text");
          txt.rows = 1;
          txt.placeholder = t("Objective", "Objetivo");
          txt.value = o.text;
          txt.maxLength = 200;
          txt.oninput = () => { o.text = txt.value; fitObj(txt); updateCount(); };
          chk.onchange = () => { o.on = chk.checked; updateCount(); };
          return el("li", "path-obj" + (o.on ? "" : " off"), chk, txt);
        }));
        requestAnimationFrame(() => objList.querySelectorAll("textarea.path-obj-text").forEach(fitObj));
        updateCount();
      };
      renderObjs();
      const newObjInput = input(t("Add your own objective", "Añade un objetivo propio"), "", false, { id: "path-obj-new", type: "text" });
      newObjInput.maxLength = 200;
      const addObjForm = el("form", "path-obj-add", newObjInput, btn(t("Add", "Añadir"), null, false, { type: "submit" }));
      addObjForm.onsubmit = e => {
        e.preventDefault();
        const val = newObjInput.value.trim();
        if (!val || createState.objectives.length >= 40) return;
        createState.objectives.push({ text: val, on: true });
        newObjInput.value = "";
        renderObjs();
      };
      const objsCard = box(
        el("div", "row", head(t("Learning objectives", "Objetivos de aprendizaje")), countBadge),
        info(t("Uncovered objectives show up as gaps in the report; Study Lab never invents missing lessons.", "Los objetivos sin material aparecen como huecos en el informe; Study Lab nunca inventa lecciones.")),
        objList,
        addObjForm,
      );
      objsCard.className = "card stack path-objs";
      const envParts = [
        head(t("Proposed environment", "Entorno propuesto")),
        el("div", "row path-meta-pills", el("span", "chip", labName(item.lab))),
      ];
      if (item.software?.length) envParts.push(el("div", "stack-sm", el("small", "muted", t("Software packages", "Software")), el("div", "row path-meta-pills", pillNames(item.software, data.software))));
      if (item.platforms?.length) envParts.push(el("div", "stack-sm", el("small", "muted", t("Platforms", "Plataformas")), el("div", "row path-meta-pills", pillNames(item.platforms, data.platforms))));
      envParts.push(info(t("After publishing, open Configure machine to install this software on a connected host.", "Al publicar, abre Configurar máquina para instalar este software en un equipo conectado.")));
      const envCard = box(...envParts);
      envCard.className = "card stack path-env";
      const rightCol = el("div", "stack", objsCard, envCard);
      const studio = el("div", "stack path-studio", row(backBtn), header, readyBanner, el("div", "path-workspace", leftCol, rightCol));
      root.append(studio);
      finder.suggest(qList, { auto: true, open: true });
      return;
    }
    const searchInput = input(t("Filter paths by topic or tool…", "Filtrar rutas por tema o herramienta…"), createState.pathQuery, false, { id: "paths-search", type: "search" });
    const countLabel = el("small", "muted small paths-count");
    const grid = el("div", "paths-grid");
    const areaStrip = el("div", "paths-areas");
    const more = row();
    const renderPaths = () => {
      const q = foldText(createState.pathQuery).trim();
      const areaId = createState.pathArea;
      const filtered = data.paths.filter(item => {
        if (areaId && item.area !== areaId) return false;
        if (!q) return true;
        const hay = foldText([
          item.title?.es, item.title?.en, item.audience?.es, item.audience?.en,
          item.id, ...(item.objectives?.es || []), ...(item.objectives?.en || []),
          ...(item.software || []).map(s => data.software?.[s] || s),
          ...(item.platforms || []).map(pName => data.platforms?.[pName] || pName),
        ].join(" "));
        return hay.includes(q);
      });
      countLabel.textContent = filtered.length === data.paths.length
        ? `${filtered.length} ${t("paths", "rutas")}`
        : `${filtered.length} ${t("of", "de")} ${data.paths.length} ${t("paths", "rutas")}`;
      if (!filtered.length) {
        more.replaceChildren();
        const rawQ = createState.pathQuery.trim();
        grid.replaceChildren(box(head(t("No matching paths", "No hay rutas que coincidan")),
          info(t("Try another word, switch back to all areas, or search for free material on that topic.", "Prueba con otra palabra, vuelve a todas las áreas o busca material libre sobre ese tema.")),
          row(
            rawQ ? btn(t(`Search free material for “${rawQ}”`, `Buscar material libre sobre «${rawQ}»`), e => {
              createState.topic = rawQ;
              createState.pathArea = "";
              createState.pathQuery = "";
              createState.seek = ["official", "free"];
              working(() => runSeek(rawQ), e?.currentTarget, t("Searching…", "Buscando…"));
            }, true) : null,
            btn(t("Create course with your material", "Crear curso con tu material"), () => {
              createState.mode = "own";
              if (rawQ && !createState.title) createState.title = rawQ;
              show("create");
            }),
            btn(t("Clear filters", "Limpiar filtros"), () => {
              createState.pathArea = ""; createState.pathQuery = ""; searchInput.value = "";
              renderAreas(); renderPaths();
            }))));
        return;
      }
      // A dozen is enough to choose from without a filter. The rest, one button away.
      const all = createState.pathAll || createState.pathArea || q || filtered.length <= 15;
      more.replaceChildren(...(all ? [] : [btn(t(`See all ${filtered.length}`, `Ver las ${filtered.length}`), () => { createState.pathAll = true; renderPaths(); }, false, { id: "paths-all" })]));
      grid.replaceChildren(...(all ? filtered : filtered.slice(0, 12)).map(item => {
        const areaObj = data.areas.find(a => a.id === item.area);
        const ex = pathExample(item, l);
        const exAside = !!(ex && !ex.installed && isAsideCourse(ex.id));
        const objsCount = (item.objectives?.[l] || item.objectives?.en || []).length;
        const pills = combinedPills(item.software, item.platforms, data).slice(0, 5);
        const card = el("article", "card path-card",
          el("div", "path-card-top",
            areaObj ? el("span", "path-area-tag", icon(areaObj.icon), areaObj.title[l] || areaObj.title.en) : null,
            ex ? el("span", exAside ? "chip warn small" : "chip ok small", ex.installed ? t("Installed", "Instalado") : exAside ? t("Set aside", "Apartado") : t("Ready course", "Curso listo")) : null),
          el("h3", "", item.title[l] || item.title.en),
          el("p", "plain small", item.audience[l] || item.audience.en),
          pills.length ? el("div", "row path-meta-pills", pills) : null,
          el("div", "path-card-meta",
            el("span", "muted small", `${objsCount} ${t("objectives", "objetivos")}`),
            el("span", "muted small", "· " + labName(item.lab))),
          el("div", "row path-card-actions",
            btn(t("Choose path", "Elegir esta ruta"), () => pickPath(item), !ex || ex.installed),
            ex ? (ex.installed
              ? btn(t("Open course", "Abrir curso"), () => switchCourse(ex.id), false)
              : exAside
                ? btn(t("Bring back", "Recuperar curso"), () => restoreAside(ex.id), true)
                : btn(createState.publishingExample === ex.folder ? t("Publishing…", "Publicando…") : t("Publish now", "Publicar ya"), () => publishExample(ex), true, { disabled: !!createState.publishingExample || busy })) : null),
        );
        return card;
      }));
    };
    const renderAreas = () => {
      const chip = (idVal, ic, label, count) => {
        const active = createState.pathArea === idVal;
        const b = btn("", () => {
          createState.pathArea = idVal;
          renderAreas();
          renderPaths();
        }, false);
        b.className = "fchip" + (active ? " on" : "");
        b.setAttribute("aria-pressed", active ? "true" : "false");
        b.append(...[ic ? icon(ic) : null, el("span", "", label), el("span", "chip-n", String(count))].filter(Boolean));
        return b;
      };
      areaStrip.replaceChildren(
        chip("", "compass", t("All", "Todas"), data.paths.length),
        ...data.areas.map(a => chip(a.id, a.icon, a.title[l] || a.title.en, a.count)),
      );
    };
    searchInput.oninput = () => { createState.pathQuery = searchInput.value; renderPaths(); };
    const toolbar = el("div", "paths-bar", searchInput, countLabel);
    renderAreas();
    renderPaths();
    root.append(toolbar, areaStrip, grid, more);
    return;
  }
  if (!adding && !answers && createState.mode === "ready") {
    root.append(...[savedDrafts(false), modesBar()].filter(Boolean));
    const data = createState.pathsData;
    if (!data) {
      root.append(box(head(t("Ready-made courses", "Cursos ya hechos")),
        info(createState.pathsError || t("The ready-made catalogue could not be loaded.", "No se ha podido cargar el catálogo de cursos hechos.")),
        row(btn(t("Retry", "Reintentar"), loadInbox, true))));
      return;
    }
    const filterLang = createState.readyLang || lang;
    const allReady = data.examples || [];
    const shown = filterLang === "all" ? allReady : allReady.filter(ex => ex.lang === filterLang);
    const langBtns = el("div", "row", [["es", "Español"], ["en", "English"], ["all", t("All", "Todos")]].map(([code, label]) => {
      const b = btn(label, () => { createState.readyLang = code; show("create"); }, false);
      b.dataset.keep = "ready-lang:" + code;
      b.className = "fchip" + (filterLang === code ? " on" : "");
      b.setAttribute("aria-pressed", filterLang === code ? "true" : "false");
      return b;
    }));
    if (!createState.publishingExample && !createState.error) {
      readyStatusEl.className = "machine-note";
      readyStatusEl.textContent = "";
    }
    root.append(el("div", "ready-toolbar", langBtns, el("small", "muted small", `${shown.length} ${t("available", shown.length === 1 ? "disponible" : "disponibles")}`)), readyStatusEl);
    if (!shown.length) {
      root.append(box(head(t("No ready-made courses in this language", "No hay cursos listos en este idioma")),
        row(btn(t("Show all languages", "Ver todos los idiomas"), () => { createState.readyLang = "all"; show("create"); }))));
      return;
    }
    const cardsGrid = el("div", "ready-grid", shown.map(ex => {
      const photo = StudyPhotos.cover({ id: ex.id, title: ex.title });
      const imgEl = StudyPhotos.img(photo, { big: false, lang });
      const exAside = !ex.installed && isAsideCourse(ex.id);
      const coverBox = el("div", "ready-cover", imgEl,
        el("div", "ready-cover-body",
          el("div", "row ready-cover-tags",
            el("span", "ready-tag", ex.lang.toUpperCase()),
            el("span", "ready-tag", labName(ex.lab)),
            ex.installed ? el("span", "ready-tag ok", t("Installed", "Instalado")) : exAside ? el("span", "ready-tag", t("Set aside", "Apartado")) : null),
          el("h3", "", ex.title)));
      const pills = combinedPills(ex.software, ex.platforms, data);
      const chaptersFold = ex.chapter_titles?.length ? el("details", "ready-chapters",
        el("summary", "", t("See chapters", "Ver capítulos") + " · " + ex.chapter_titles.length),
        el("ol", "", ex.chapter_titles.map(ct => el("li", "", ct)))) : null;
      if (chaptersFold) chaptersFold.dataset.keep = "ready-ch:" + ex.folder;
      const busyThis = createState.publishingExample === ex.folder;
      return el("article", "card ready-card",
        coverBox,
        el("div", "ready-body",
          ex.subtitle ? el("p", "plain small", ex.subtitle) : null,
          el("div", "ready-stats",
            el("span", "", `${ex.chapters} ${t("chapters", "capítulos")}`),
            el("span", "", `${ex.labs} labs`),
            ex.objectives ? el("span", "", `${ex.objectives} ${t("objectives", "objetivos")}`) : null),
          pills.length ? el("div", "row path-meta-pills", pills) : null,
          chaptersFold,
          el("div", "row ready-actions",
            ex.installed
              ? [btn(t("Open course", "Abrir curso"), () => switchCourse(ex.id), true),
                ex.lab !== "theory" ? btn(t("Configure machine", "Configurar máquina"), () => location.assign("index.html?course=" + encodeURIComponent(ex.id) + "&view=target"), false) : null]
              : exAside
                ? btn(t("Bring back", "Recuperar curso"), () => restoreAside(ex.id), true)
                : btn(busyThis ? t("Publishing…", "Publicando…") : t("Publish course", "Publicar curso"), e => publishExample(ex, e?.currentTarget), true, { disabled: !!createState.publishingExample || busy }))));
    }));
    root.append(cardsGrid);
    return;
  }
  const checks = [adding && catalog.ai !== "offline" ? el("label", "", aiChk, catalog.ai === "api" ? t("Send excerpts to the configured AI API", "Enviar fragmentos a la API de IA configurada") : t("Use local AI", "Usar IA local")) : null,
    catalog.transcribe && (adding || createState.scan?.silent) ? el("label", "", trChk, t("Transcribe audio/video", "Transcribir audio/vídeo")) : null].filter(Boolean);
  const form = answers ? el("form", "stack",
    el("div", "create-answers-grid",
      el("div", "stack",
        box(head(t("Your course", "Tu curso")), el("div", "create-grid",
          field("create-title", t("Course title", "Título del curso"), titleInput),
          field("create-lang", t("Course language", "Idioma del curso"), langSel),
          el("div", "create-field", (() => { const l = el("label", "", t("Where will you practise?", "¿Dónde vas a practicar?")); l.htmlFor = "create-lab"; return l; })(), labSel, labNote),
          field("create-id", t("Short name for the address", "Nombre corto para la dirección"), idInput))),
        box(head(t("Material and help", "Material y ayuda")), survey.sourceQuestions(createState.plan, createState.scan), checks.length ? el("div", "create-checks", checks) : null)),
      box(head(t("You and your time", "Tú y tu tiempo")), survey.planQuestions(createState.plan, () => {}, { topic: createState.title || createState.topic || createState.selectedPath?.id || "" }))),
    el("div", "publish-bar row", btn(busy ? t("Reading your material…", "Leyendo tu material…") : t("Analyse the material", "Analizar el material"), null, true, { id: "create-draft-btn", type: "submit", disabled: busy }),
      btn(t("Back", "Volver"), () => { createState.step = "material"; show("create"); }, false, { id: "create-back", disabled: busy })),
  ) : el("form", "stack",
    adding ? head(courseMeta.title) : null,
    inUse(),
    el("div", "create-sources",
      uploadField(),
      el("div", "create-src-slot", field("create-folder", t("Or a folder on the server, for books and videos", "O una carpeta del servidor, para libros y vídeos"), folderSel),
        info(t("A folder you choose here is added to your files, notes and links.", "Si eliges una carpeta aquí, se suma a tus archivos, apuntes y enlaces.")),
        row(btn(t("Refresh folders", "Actualizar carpetas"), loadInbox, false, { disabled: createState.loading || busy }),
          createState.free.length ? btn(t("Delete this folder", "Borrar esta carpeta"), async () => {
            if (!confirm(t("The material brought to this folder will be deleted. Courses that already use it keep their text. Continue?", "Se borrará el material traído a esta carpeta. Los cursos que ya lo usan conservan su texto. ¿Seguir?"))) return;
            const gone = createState.folder;
            try { await importApi("remove", { folder: gone }); leaveFolder(gone); createState.none = false; await loadInbox(); }
            catch (e) { createState.error = e.message; show("create"); }
          }, false, { id: "free-delete", disabled: busy, hidden: !createState.free.includes(createState.folder) }) : null)),
      el("div", "create-src-slot", field("source-notes", t("Notes", "Apuntes"), notesField)),
      el("div", "create-src-slot", field("source-links", t("Links · one per line", "Enlaces · uno por línea"), links),
        info(t("Links are references. Upload the document to study its contents.", "Los enlaces son referencias. Sube el documento para estudiar su contenido.")),
        queue)),
    checks.length ? el("div", "create-checks", checks) : null,
    createState.examples.includes(createState.folder) ? info(t("Invented material to try the whole flow. It contains no real courses.", "Material inventado para probar el recorrido completo. No contiene cursos reales.")) : null,
    row(btn(busy ? t("Reading your material…", "Leyendo tu material…") : adding ? t("Generate draft", "Generar borrador") : t("Next", "Siguiente"), null, true, {
      id: adding ? "create-draft-btn" : "create-next", type: "submit", disabled: busy,
    })),
  );
  form.id = "create-course-form";
  form.onsubmit = async e => {
    if (!answers) return submitStep1(e);
    e.preventDefault();
    if (!hasMaterial()) return stop(t("Add some material first: files, notes, links or a folder.", "Añade antes algo de material: archivos, apuntes, enlaces o una carpeta."));
    createState.id = (createState.id.trim() || slugifyFolder(createState.title)).toLowerCase();
    if (!/^[a-z0-9][a-z0-9-]{0,39}$/.test(createState.id)) return stop(t("Give the course a title and a short name with lowercase letters, numbers and hyphens.", "Pon un título y un nombre corto con minúsculas, números y guiones."));
    const old = createState.previous;
    analyse(false, false, old?.id === createState.id ? old.token : "");
  };
  if (answers) return void root.append(form);
  const mainCard = box(
    adding ? null : head(t("What do you want to learn from?", "¿Con qué material quieres aprender?")),
    adding ? info(t("Review additions before saving. Your progress stays intact.", "Revisa las novedades antes de guardar. Tu progreso se conserva.")) : null,
    form);
  const pkgFold = !adding ? (() => {
    const file = input("*.study.json", "", false, { type: "file", id: "package-file" });
    file.accept = ".json";
    const pkg = detail(t("Import portable course", "Importar curso portable"), info(privacy()), file,
      btn(t("Review package", "Revisar paquete"), async () => {
        if (createState.busy || !file.files.length) return;
        createState.busy = true;
        createState.error = ""; createState.token = ""; createState.draft = null;
        const src = file.files[0];
        show("create");
        try {
          if (src.size > 16000000) throw Error();
          await importApi("draft", { package: JSON.parse(await src.text()), id: createState.id.trim() || undefined });
        } catch { createState.error = t("Check package (16 MB) and choose an unused course ID.", "Revisa el paquete (16 MB) y elige un ID de curso libre."); }
        finally { createState.busy = false; show("create"); }
      }));
    pkg.dataset.keep = "create-pkg";
    return pkg;
  })() : null;
  const sideCol = el("div", "stack create-side", ...[adding ? topicCard(true) : null, adding ? savedDrafts(true) : null, params.has("find") ? finder.view(adding ? courseMeta.title : createState.title, true) : null, pkgFold].filter(Boolean));
  if (!adding) root.append(...[savedDrafts(false), modesBar()].filter(Boolean));
  root.append(el("div", "create-layout", mainCard, sideCol));
}
function buildDeck() {
  const unique = new Map();
  const written = new Set((course.units || []).flatMap(u => (u.cards || []).map(c => JSON.stringify(["card", c.source, c.question]))));
  for (const c of [...(course.cards || []), ...(state.extra || [])]) {
    if (!StudySession.usableCard(c)) continue;
    const k = JSON.stringify(["card", c.source, c.question]);
    unique.set(k, { ...c, key: k, written: written.has(k) });
  }
  cards = [...unique.values()];
  exercises = (course.exercises || []).filter(StudySession.usableCommand).map(c => ({ ...c,
    question: c.title + " · " + c.task,
    answer: c.answer,
    key: JSON.stringify(["exercise", c.title, c.task]),
  }));
}
StudyAcademy.setup({ lang: () => lang, leave, catalog: () => catalog });
const finder = StudyFinder({ el, btn, row, info, input, t, lang: () => lang, api: importApi, done: async folder => {
  bringFolder(folder);
  // "Libre - Kubernetes (2)": the name of a folder, not of a course.
  const name = folder.replace(/^\w+ - | \(\d+\)$/g, "");
  if (name && !createState.title) createState.title = name[0].toUpperCase() + name.slice(1);
  if (!createState.idTouched) createState.id = freeId(name);
  await loadInbox({ startPaint: false, endPaint: true });
} });
const survey = StudySurvey({ el, btn, row, info, box, head, icon, t, lang: () => lang, catalog: () => catalog });
const modules = StudyModules({ params, fillRequest: body => importApi("fill", body), el, icon, btn, box, row, tutor, ai, p, info, detail, select, input, t, excerpt, copyBox, kicker, ring, get view() { return view; }, show, refresh, save, jot, lessonKey, revise,
  offline: () => !!catalog.offline, course: () => course, meta: () => courseMeta, cover, cards: () => cards, grade, many, state: () => state, page: () => page, id: () => id, lang: () => lang, coursePieces, openChapterTransition, saveNotes,
  ask: deck => deck?.length && StudyFlow.round({ items: deck, pool:cards, grade, label: t("This chapter", "Este capítulo") }) });
const updates = StudyUpdates({ el, btn, box, row, p, info, t, copyBox, show, page: () => page, catalog: () => catalog });
const backup = StudyBackup({ el, btn, box, row, p, info, detail, input, t, copyBox, view: viewEl, show, page: () => page, reload: fetchCatalog, catalog: () => catalog });
async function boot() {
  bindHistory();
  document.addEventListener("keydown", e => { if (keyFn) keyFn(e); });
  StudyAcademy.sidebar(() => { syncTheme(); });
  try {
    const listing = fetchCatalog();
    listing.catch(() => {});  // whoever is not signed in goes to the login first
    try {
      const auth = await fetch("/api/auth", { cache: "no-store" });
      if (auth.ok) {
        const aj = await auth.json();
        if (aj.required && !aj.ok) { location.replace("/login.html"+(params.has("course")?"?course="+encodeURIComponent(params.get("course")):"")); return; }
      }
    } catch {}
    await listing;
    const available = catalog.courses;
    createState.lab=catalog.defaultLab || "theory";
    const preferred = read("study-language") || (catalog.autoLang ? navigator.language.slice(0, 2).toLowerCase() : catalog.lang);
    lang = preferred === "es" ? "es" : "en";
    theme = StudyAcademy.paintTheme();
    const reqCourse = params.get("course");
    const reqView = params.get("view");
    // Links made for the RHCSA front page still open their scenario.
    if (!reqCourse && !reqView && /^#scenario=/.test(location.hash) && available.some(c => c.native)) return location.replace("../index.html?course=rhcsa" + location.hash);
    placeAdd = reqView === "add";
    const retired = (catalog.aside || []).find(c => c.id === reqCourse);
    if (retired && !["create", "credits", "faq", "backup", "reports", "inbox", "updates", "ai"].includes(reqView)) {
      id = retired.id;
      course = { title: retired.title, lang, lessons: [], cards: [], exercises: [], warnings: [] };
      state = freshState();
      cards = [];
      exercises = [];
      asideTitle = retired.title;
      heldAside = true;
      chrome();
      show("settings");
      return;
    }
    if (!reqView && !params.get("q") && !available.some(c => c.id === reqCourse)) {
      await academy();
      recordPlace("academy");
      window.addEventListener("focus", academy);
      window.addEventListener("pageshow", e => { if (e.persisted) academy(); });
      return;
    }
    const savedCourse = read("study-active-course");
    id = available.find(c => c.id === reqCourse)?.id
      || available.find(c => c.id === savedCourse && c.id !== "rhcsa")?.id
      || available.find(c => c.id !== "rhcsa")?.id
      || available[0]?.id;
    const general = ["credits", "faq", "backup", "reports", "inbox", "updates", "ai"].includes(reqView)
      || reqView === "target" && !available.some(c => c.id === reqCourse && !c.native);
    if (general || reqView === "create") id = undefined;
    if (available.find(c => c.id === id)?.native && !["create","add","ai"].includes(params.get("view"))) {
      location.replace(`../index.html?course=rhcsa`);
      return;
    }
    // Creating a course is not part of any other course. The credits and the copy belong to all of them.
    if (id) write("study-active-course", id);
    courseMeta = available.find(c => c.id === id) || null;
    chrome();
    if (!id || courseMeta?.native) {
      course = { title: "Study Lab", lang, lessons: [], cards: [], exercises: [], warnings: [] };
      state = freshState();
      cards = []; exercises = [];
      show(general ? reqView : "create");
      return;
    }
    const [loadedCourse, loadedScenarios] = await Promise.all([fetchCourseOverview(id), fetchScenarios(id),
      // The page does not wait for the practice machine to answer. The pages that need it ask for it.
      Promise.race([modules.loadEnv(), new Promise(done => setTimeout(done, 400))])]);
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
    const itemParam = ["path", "labs"].includes(reqView) ? (params.get("item") || "").slice(0, 200) : "";
    // The academy starts the session itself. Once taken, a reload does not start another one.
    const begin = params.has("start");
    if (begin) {
      params.delete("start");
      history.replaceState(null, "", "?" + params);
    }
    StudyFlow.setup(flow());
    show(["add","create"].includes(reqView) ? "create" : reqView || (q ? "find" : "plan"), itemParam || (reqView === "labs" ? undefined : q));
    if (page === "labs" && course.labs?.some(l => l.id === itemParam)) modules.openLab(itemParam);
    if (begin && agenda(0).length) StudyFlow.start();
  } catch {
    offlineFallback(view, boot);
  }
}
// The language is known once it has started.
boot().finally(() => {
  StudyAcademy.opened(viewEl);
  StudyAcademy.watch(() => page === "create");
});
})();
