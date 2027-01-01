"use strict";
// The academy: every course at a glance, the visual course switcher and the one menu all courses share.
window.StudyAcademy = (() => {
  const NS = "http://www.w3.org/2000/svg";
  let ctx = { lang: () => "en", leave: async () => {}, brand: () => "Study Lab", catalog: () => ({ courses: [] }) };
  let rows = null, day = "", aside = [];
  const t = (en, es) => ctx.lang() === "es" ? es : en;
  const modified = e => e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey;
  function el(tag, cls, ...children) {
    const x = document.createElement(tag);
    if (cls) x.className = cls;
    x.append(...children.flat(Infinity).filter(c => c != null && c !== false && c !== ""));
    return x;
  }
  function svg(tag, attrs, ...children) {
    const x = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) x.setAttribute(k, v);
    x.append(...children.flat());
    return x;
  }
  const icon = name => svg("svg", { class: "ic", viewBox: "0 0 24 24", "aria-hidden": "true" }, svg("path", { d: StudyIcons[name] || StudyIcons.spark }));
  function read(key) {
    try { return JSON.parse(localStorage.getItem(key)); } catch { return null; }
  }
  const iso = (d = new Date()) => [d.getFullYear(), d.getMonth() + 1, d.getDate()].map(n => String(n).padStart(2, "0")).join("-");
  // Adds studied seconds to each day they fall on: a session may cross midnight.
  function spread(time, from, seconds) {
    for (const end = from + seconds * 1000; from < end;) {
      const d = new Date(from), next = Math.min(end, new Date(d.getFullYear(), d.getMonth(), d.getDate() + 1).getTime());
      time[iso(d)] = (time[iso(d)] || 0) + (next - from) / 1000;
      from = next;
    }
  }
  const shift = (date, n) => { const [y, m, d] = date.split("-").map(Number); return iso(new Date(y, m - 1, d + n)); };
  const gap = (from, to) => Math.round((Date.UTC(...split(to)) - Date.UTC(...split(from))) / 86400000);
  const split = s => { const [y, m, d] = s.split("-").map(Number); return [y, m - 1, d]; };
  const many = (n, one, more) => n + " " + (n === 1 ? one : more);

  // ---- the menu ----
  // [group, view, icon, colour, label, subtitle]. Every course uses this list and hides what it lacks.
  function nav(own = {}) {
    const study = t("Study", "Estudiar"), practise = t("Practise", "Practicar"), you = t("Progress", "Progreso"), rest = t("Course", "Curso");
    return [
      [study, "plan", "today", "#f0564e", t("Today", "Hoy"), t("One thing at a time.", "Una cosa cada vez.")],
      [study, "path", "chapters", "#4f9cf0", t("Topics", "Temas"), t("Each topic explained once, with examples and practice.", "Cada tema explicado una vez, con ejemplos y práctica.")],
      [study, "lessons", "folder", "#9b7cf4", own.lessons || t("Source material", "Material original"), t("What you imported, in its original order.", "Lo que importaste, en su orden original.")],
      [study, "videos", "sander", "#9b7cf4", own.videos || t("Videos", "Vídeos"), t("One video per topic when you need it.", "Un vídeo por tema cuando lo necesites.")],
      [study, "find", "tutor", "#2fbf88", t("Search & tutor", "Buscar y tutor"), t("Answers with their source.", "Respuestas con su fuente.")],
      [study, "reference", "reference", "#3fb6a8", t("Reference", "Referencia"), t("Cheat sheets.", "Chuletas.")],
      [practise, "labs", "labs", "#f0803c", t("Labs", "Labs"), t("Exercises, incidents and projects checked by their result.", "Ejercicios, incidentes y proyectos que se comprueban por el resultado.")],
      [practise, "scenarios", "scenarios", "#21b8b8", t("Scenarios", "Escenarios"), t("Realistic problems to work through.", "Problemas realistas para resolver.")],
      [practise, "practice", "practice", "#e8a93c", t("Drills", "Ejercicios"), t("Short command practice.", "Práctica corta de comandos.")],
      [practise, "recall", "recall", "#c56cf0", t("Recall", "Repaso"), t("Answer from memory, then look.", "Responde de memoria y luego mira.")],
      [practise, "target", "server", "#36a3c9", t("Machines", "Máquinas"), t("Where you practise and what it can do.", "Dónde practicas y qué permite.")],
      [practise, "exam", "exam", "#ee5f8b", t("Exam simulator", "Simulador de examen"), t("A new exam every time, prepared and graded on your VM.", "Un examen nuevo cada vez, preparado y corregido en tu VM.")],
      [practise, "mock", "mocks", "#ef6060", t("Mock exams", "Simulacros"), t("Timed, with a score at the end.", "Con reloj y nota al final.")],
      [you, "coverage", "coverage", "#2fbf88", t("Objectives map", "Mapa de objetivos"), t("What each objective has and what it lacks.", "Qué tiene cada objetivo y qué le falta.")],
      [you, "weak", "weak", "#e8a93c", t("Weak points", "Puntos débiles"), t("What was hard, until it is not.", "Lo que cuesta, hasta que deje de costar.")],
      [you, "notes", "notebook", "#c56cf0", t("Notebook", "Cuaderno"), t("Your notes and copies.", "Tus notas y copias.")],
      [you, "sessions", "sessions", "#4f9cf0", t("Calendar", "Calendario"), t("Days studied, chapters reviewed and tests.", "Días estudiados, capítulos revisados y pruebas.")],
      [rest, "settings", "settings", "#95a1b8", t("Settings", "Ajustes"), t("Cover, time, content and export.", "Portada, tiempo, contenido y exportación.")],
      [rest, "help", "howto", "#95a1b8", t("How to", "Guía"), t("How it works.", "Cómo funciona.")],
    ];
  }

  // ---- data ----
  const style = c => ({ icon: "SL", color: "#3b6fe0", short: c.title, ...c.appearance, ...read("cover:" + c.id) });
  // The name somebody gave the course on this device, or its whole title. Never a cut one.
  const named = c => { const mine = read("cover:" + c.id)?.short; return mine && mine !== c.appearance?.short ? mine : c.title; };
  const url = (c, extra = {}) => (c.native ? "/index.html?" : "/portable/index.html?") + new URLSearchParams({ course: c.id, ...extra });
  // The last figures seen on this device. They keep the academy useful without connection.
  const glance = c => ({ done: 0, total: 0, due: 0, weak: 0, labs: [0, 0], next: null, exam: null, last: null, days: {}, pieces: [], prompts: [], opener: null, ...c });
  async function load(catalog) {
    day = iso();
    if (Array.isArray(catalog.aside)) aside = catalog.aside.filter(c => c && typeof c.id === "string" && typeof c.title === "string");
    if (catalog.offline) {
      const seen = read("study-glance") || {};
      return rows = catalog.courses.map(c => glance({ ...seen[c.id], ...c }));
    }
    const r = await fetch("/api/academy?today=" + day, { cache: "no-store" });
    if (!r.ok) throw Error("HTTP " + r.status);
    rows = (await r.json()).courses.map(glance);
    try {
      localStorage.setItem("study-glance", JSON.stringify(Object.fromEntries(rows.map(({ title, appearance, ...c }) => [c.id, c]))));
    } catch {}
    return rows;
  }
  const percent = c => c.total ? Math.round(100 * c.done / c.total) : 0;
  const started = c => !!(c.last || c.done);
  const finished = c => c.total > 0 && c.done === c.total;
  function when(date) {
    const n = gap(date, day);
    return n <= 0 ? t("today", "hoy") : n === 1 ? t("yesterday", "ayer") : n < 14 ? t(n + " days ago", "hace " + n + " días")
      : n < 60 ? t(Math.round(n / 7) + " weeks ago", "hace " + Math.round(n / 7) + " semanas") : t(Math.round(n / 30) + " months ago", "hace " + Math.round(n / 30) + " meses");
  }
  // Exam close first, then what was studied last. New courses keep the catalog order.
  function sorted(list) {
    const today = day || iso();
    const near = c => { const n = c.exam ? gap(today, c.exam) : -1; return n >= 0 && n <= 45 && !finished(c) ? n : 999; };
    return [...list].sort((a, b) => near(a) - near(b) || (b.last || "").localeCompare(a.last || ""));
  }
  function week(list) {
    const start = shift(day, -((new Date(...split(day)).getDay() + 6) % 7)), days = {};
    for (const c of list) for (const [d, min] of Object.entries(c.days)) days[d] = (days[d] || 0) + min;
    let streak = 0;
    for (let d = (day in days) ? day : shift(day, -1); d in days; d = shift(d, -1)) streak++;
    const bars = Array.from({ length: 7 }, (_, i) => ({ date: shift(start, i), on: shift(start, i) in days, minutes: days[shift(start, i)] || 0 }));
    return { bars, streak, minutes: bars.reduce((n, x) => n + x.minutes, 0) };
  }
  const time = min => min < 60 ? Math.round(min) + " min" : Math.floor(min / 60) + " h" + (Math.round(min % 60) ? " " + Math.round(min % 60) + " min" : "");

  // ---- pieces ----
  function button(cls, go, ...children) {
    const b = el("button", cls, ...children);
    b.type = "button";
    b.onclick = go;
    return b;
  }
  // A box with a photo behind its text. The text always sits on a dark or plain ground of its own.
  function photo(node, picture, options) {
    node.classList.add("f");
    node.prepend(StudyPhotos.img(picture, options));
    return node;
  }
  function monogram(c, cls = "") {
    const s = style(c), x = el("span", "monogram " + cls, s.icon);
    studyPaint(s.color, x);
    x.setAttribute("aria-hidden", "true");
    return x;
  }
  function bar(value, cls = "") {
    const x = el("span", "bar " + cls, el("i"));
    x.firstChild.style.width = Math.max(0, Math.min(100, value)) + "%";
    x.setAttribute("aria-hidden", "true");
    return x;
  }
  // One segment per chapter. Each one opens its chapter.
  // rows: {title, done, now, warn, go}
  const segments = rows => el("div", "segs", rows.map((x, i) => {
    const b = button("seg-one" + (x.done ? " done" : "") + (x.warn ? " warn" : "") + (x.now ? " now" : ""), x.go, el("i"));
    b.title = x.title;
    b.setAttribute("aria-label", (i + 1) + ". " + x.title + (x.done ? " · " + t("done", "hecho") : ""));
    return b;
  }));
  function open(c, extra) {
    ctx.leave().finally(() => {
      try { localStorage.setItem("study-active-course", c.id); } catch {}
      location.assign(url(c, extra));
    });
  }
  // Real links, so a long press or the middle button work. A plain click saves first.
  function anchor(cls, c, extra, ...children) {
    const a = el("a", cls, ...children);
    a.href = url(c, extra);
    studyPaint(style(c).color, a);
    a.dataset.course = c.id;
    a.addEventListener("click", e => {
      if (modified(e)) return;
      e.preventDefault();
      open(c, extra);
    });
    return a;
  }
  function plain(cls, href, ...children) {
    const a = el("a", cls, ...children);
    a.href = href;
    a.addEventListener("click", e => {
      if (modified(e)) return;
      e.preventDefault();
      ctx.leave().finally(() => location.assign(href));
    });
    return a;
  }
  const state = c => finished(c) ? t("Finished", "Terminado") : !started(c) ? t("Not started", "Sin empezar")
    : c.due ? many(c.due, t("review", "repaso"), t("reviews", "repasos")) : percent(c) + " %";
  const nice = date => new Date(date + "T12:00").toLocaleDateString(ctx.lang(), { day: "numeric", month: "long" });
  // The one date that matters: the exam, or the goal of a course without one.
  function target(c) {
    const left = c.exam ? gap(day || iso(), c.exam) : -1, own = c.plan && c.plan.goal !== "exam" && !c.native;
    if (left < 0) return "";
    if (!left) return own ? t("Goal today", "Meta hoy") : t("Exam today", "Examen hoy");
    return (own ? t("Goal on ", "Meta el ") : t("Exam on ", "Examen el ")) + nice(c.exam);
  }
  function next(c) {
    if (finished(c)) return c.due ? many(c.due, t("card to keep it fresh", "tarjeta para no olvidarlo"), t("cards to keep it fresh", "tarjetas para no olvidarlo")) : t("Everything done", "Todo hecho");
    if (!c.next) return c.total ? "" : t("No chapters yet", "Sin capítulos todavía");
    return (started(c) ? t("Next: ", "Sigue: ") : t("Starts with: ", "Empieza por: ")) + c.next.title;
  }
  function card(c, { small = false, current = false } = {}) {
    const a = photo(anchor("k course-card" + (small ? " small" : ""), c, {},
      el("span", "chip", current ? t("Here", "Aquí") : state(c)),
      el("span", "k-text", el("strong", "k-name", c.title), small ? null : el("span", "k-next", next(c)),
        small || !target(c) ? null : el("span", "k-next", target(c)), bar(percent(c)))), StudyPhotos.cover(c));
    if (current) a.setAttribute("aria-current", "true");
    return a;
  }
  function createCard(small) {
    return plain("btn quiet wide add" + (small ? " small" : ""), "/portable/index.html?view=create", icon("create"), t("Create a course with your material", "Crear un curso con tu material"));
  }

  // ---- the top of every page ----
  // size: full (a course or the academy), mid (a chapter) or slim (everything else).
  // A separator never starts a line.
  const whole = text => String(text).replace(/ ([·/–—-]) /g, "\u00a0$1 ");
  let stageLivingHandle = null, stageLivingSig = "";
  function stage({ size = "slim", picture, living: livingOpts, livingOverlay = false, title, sub = "", more = [], back, vtClass = "" }) {
    step = null;  // Only the front page of the academy turns.
    const node = document.getElementById("stage");
    const head = document.getElementById("page-title");
    const line = document.getElementById("page-sub");
    const extra = document.getElementById("stage-more");
    const isStill = document.body.classList.contains("still");

    if (livingOpts && window.living) {
      for (const img of node.querySelectorAll(":scope > img")) img.remove();
      const cls = "stage stage-living" + (livingOverlay ? " is-overlay" : "") + (vtClass ? " " + vtClass : "");
      if (node.className !== cls) node.className = cls;
      let livingHost = node.querySelector(":scope > .stage-living-host");
      if (!livingHost) {
        livingHost = el("div", "stage-living-host living-vt-course");
        if (livingOverlay) node.prepend(livingHost); else node.append(livingHost);
      } else {
        livingHost.classList.add("living-vt-course");
        if (livingOverlay && node.firstChild !== livingHost) node.prepend(livingHost);
      }
      const nextSig = JSON.stringify([livingOpts.photo, livingOpts.color, livingOpts.title, livingOpts.current, livingOpts.lang, (livingOpts.pieces || []).map(x => [x.id, x.done, x.fading, x.state, x.due, x.title])]);
      if (stageLivingHandle && livingHost.firstChild) {
        if (nextSig !== stageLivingSig) {
          stageLivingSig = nextSig;
          stageLivingHandle.update({ ...livingOpts, size: "band" });
        }
      } else {
        stageLivingHandle?.destroy?.();
        stageLivingSig = nextSig;
        stageLivingHandle = window.living(livingHost, { ...livingOpts, size: "band" });
      }
    } else {
      stageLivingHandle?.destroy?.();
      stageLivingHandle = null;
      stageLivingSig = "";
      node.querySelector(":scope > .stage-living-host")?.remove();
      const old = [...node.querySelectorAll(":scope > img")].at(-1);
      const cls = "f stage " + size + (vtClass ? " " + vtClass : "");
      if (node.className !== cls) node.className = cls;
      const photo = StudyPhotos.img(picture, { big: size !== "slim", lang: size === "full" ? ctx.lang() : "" });
      // The same photo stays in place, so moving between pages does not blink.
      if (!old || new URL(old.src).pathname !== new URL(photo.src).pathname || old.style.objectPosition !== photo.style.objectPosition) {
        if (old && !StudyFlow.calm() && !isStill) {
          // The new photo fades in over the old one, once it is there.
          old.after(photo);
          photo.style.opacity = 0;
          const show = () => {
            photo.style.opacity = "";
            const clear = () => { for (let x = photo.previousElementSibling; x?.tagName === "IMG"; x = photo.previousElementSibling) x.remove(); };
            photo.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 420, easing: "ease-out" }).finished.then(clear, clear);
          };
          photo.decode().then(show, show);
        } else { old?.remove(); node.prepend(photo); }
      }
    }
    const nextTitle = whole(title);
    if (head.textContent !== nextTitle) head.textContent = nextTitle;
    const headCls = title.length > 44 ? "long vast" : title.length > 16 ? "long" : "";
    if (head.className !== headCls) head.className = headCls;
    const subNodes = [sub].flat().filter(Boolean);
    const sameSub = subNodes.length === 1 && typeof subNodes[0] === "string" && line.childNodes.length === 1 && line.firstChild.nodeType === 3 && line.textContent === subNodes[0];
    if (!sameSub) line.replaceChildren(...subNodes);
    line.hidden = !line.childNodes.length;
    const moreNodes = more.filter(Boolean);
    if (moreNodes.length || extra.childNodes.length) extra.replaceChildren(...moreNodes);
    way = back;
    paintHome();
  }
  // Top left: one step back inside a course, or the academy.
  let way = null, homeSig = "";
  function paintHome() {
    const node = document.getElementById("top-home");
    const sig = way ? "back:" + way.label : document.body.dataset.page === "academy" ? "brand:" + ctx.brand() : "home:" + t("Academy", "Academia");
    if (sig === homeSig && node.firstChild) {
      if (way && node.firstChild.tagName === "BUTTON") node.firstChild.onclick = way.go;
      return;
    }
    homeSig = sig;
    if (way) return node.replaceChildren(button("top-back", way.go, icon("back"), way.label));
    if (document.body.dataset.page === "academy") {
      const name = ctx.brand();
      const title = name === "Study Lab" ? ["Study ", el("span", "brand-lab", "Lab")] : [name];
      return node.replaceChildren(el("span", "top-brand", el("span", "", ...title)));
    }
    const a = plain("", "/portable/index.html", icon("back"), t("Academy", "Academia"));
    a.id = "academy-home";
    node.replaceChildren(a);
  }
  // The four places of a course. Below on the phone, above on a wide screen.
  function dock(items, current) {
    const node = document.getElementById("dock");
    node.hidden = !items.length;
    document.body.classList.toggle("has-dock", !!items.length);
    node.setAttribute("aria-label", t("Course", "Curso"));
    // The mark stays in the page and moves to the new place.
    let mark = node.querySelector("i");
    if (!mark) node.append(mark = el("i", ""));
    const at = items.findIndex(x => x[0] === current);
    mark.style.setProperty("--n", items.length || 1);
    mark.style.setProperty("--at", Math.max(0, at));
    mark.classList.toggle("off", at < 0);
    for (const x of [...node.children]) if (x !== mark) x.remove();
    node.append(...items.map(([key, name, label, go]) => {
      const b = button("", go, icon(name), label);
      b.dataset.dock = key;
      if (key === current) b.setAttribute("aria-current", "page");
      return b;
    }));
  }

  // ---- the academy ----
  let shown = null;
  function sentence(c) {
    const budget = StudyFlow.limit();
    const cards = c.due ? many(Math.min(c.due, budget || 20), t("card", "tarjeta"), t("cards", "tarjetas")) : "", quiz = cards && t("a quick review of ", "un repaso corto de ") + cards;
    const upper = s => s.charAt(0).toUpperCase() + s.slice(1);
    if (c.next && !finished(c)) {
      const step = budget === 10 ? t("the start of ", "el principio de ") : "";
      if (!started(c)) return upper(step ? step + "«" + c.next.title + "»." : t("the first chapter: ", "el primer capítulo: ") + c.next.title + ".");
      if (quiz) return upper(quiz) + t(" and ", " y ") + step + "«" + c.next.title + "».";
      return step ? upper(step) + "«" + c.next.title + "»." : t("Today it is time for ", "Hoy toca ") + "«" + c.next.title + "».";
    }
    if (quiz) return upper(quiz) + t(" so it stays.", " para no olvidarlo.");
    return c.total ? t("Nothing pending. Come back whenever you like.", "Nada pendiente. Vuelve cuando quieras.") : t("This course has no chapters yet.", "Este curso no tiene capítulos todavía.");
  }
  let step = null, refit = null, keysBound = false, coverState = { revealed: false, answered: 0, hits: 0, status: "", statusBad: false, busy: false, progressCache: new Map(), openerDone: false };
  const freshCard = () => Object.assign(coverState, { feedback: null, revealed: false, answered: 0, hits: 0, status: "", statusBad: false, openerDone: false, aside: [], draft: null });
  const cardInterval = level => [0, 1, 3, 7, 16, 35][level] * 86400000;
  function saveGlanceCache() {
    if (!rows) return;
    try {
      localStorage.setItem("study-glance", JSON.stringify(Object.fromEntries(rows.map(({ title, appearance, ...c }) => [c.id, c]))));
    } catch {}
  }
  function piecesOf(c) {
    const list = Array.isArray(c.pieces) ? c.pieces : [];
    return list.map(p => ({
      ...p,
      onOpen: (slice, e, sliceEl) => {
        if (c.native) return open(c, { view: "chapters" });
        const targetId = p.id || slice.id;
        if (sliceEl && window.StudyLiving) {
          document.querySelectorAll(".living-vt-course").forEach(x => x.classList.remove("living-vt-course"));
          sliceEl.classList.add("living-vt-slice");
        }
        open(c, c.total && p.id && !/^\[/.test(String(p.id)) ? { view: "path", item: targetId } : { view: "lessons" });
      },
      href: c.native ? url(c, { view: "chapters" }) : url(c, c.total && p.id && !/^\[/.test(String(p.id)) ? { view: "path", item: p.id } : { view: "lessons" }),
    }));
  }
  function looksCode(text) {
    const s = String(text || "").trim();
    return s.includes("\n") || /^[$#]|^(sudo |systemctl |ip |ls |cd |grep |kubectl |oc |helm |ansible|terraform |virsh |pct |qm |semanage |restorecon |lvcreate |vgcreate |pvcreate |mkfs|mount |umount |useradd |usermod |groupadd |crontab |docker |podman |firewall-cmd |dnf |apt |git |nmcli |find |chmod |chown |tar |ssh |curl |SELECT |INSERT |UPDATE )/i.test(s);
  }
  // Course IDs can contain hyphens but never colons. Migrate only
  // recognisable metadata. A plain object at "-backup" might be a course.
  function progressKey(cid, forgetting = false) {
    const key = "study-v1:" + cid;
    function move(prefix, suffix) {
      const legacy = prefix + "-" + suffix;
      const recognizable = raw => suffix === "sync"
        ? !!raw && typeof raw.dirty === "boolean" && !Array.isArray(raw)
          && Object.keys(raw).every(k => ["dirty", "base", "parent", "inFlight"].includes(k))
        : Array.isArray(raw) && raw.every(e => e?.state && typeof e.state === "object");
      const value = read(legacy);
      // A spaced or reordered copy is still this course. A course object is not.
      if (!recognizable(value)) return;
      if (forgetting && prefix === key) {
        if (recognizable(read(legacy))) localStorage.removeItem(legacy);
        return;
      }
      const target = prefix + ":" + suffix;
      const raw = JSON.stringify(value);
      // An older tab can save offline after a newer tab cached a clean hash.
      const current = read(target);
      if (localStorage.getItem(target) === null ||
          (suffix === "sync" && value.dirty && current?.dirty === false))
        try { localStorage.setItem(target, raw); }
        catch (error) {
          // Up to ten old copies may not fit twice. Both names have the same length,
          // so once the old one goes there is room for the new one.
          const kept = localStorage.getItem(legacy);
          if (suffix !== "backup" || localStorage.getItem(target) !== null) throw error;
          localStorage.removeItem(legacy);
          try { localStorage.setItem(target, raw); }
          catch { localStorage.setItem(legacy, kept); }
        }
      // A newer copy or an edit by another tab must not be discarded.
      if (localStorage.getItem(target) === raw && localStorage.getItem(legacy) === raw)
        localStorage.removeItem(legacy);
    }
    const match = key.match(/^(.+)-(sync|backup)$/);
    if (match) move(match[1], match[2]);
    move(key, "sync");
    move(key, "backup");
    return key;
  }
  async function fetchCourseProgress(cid) {
    const key = progressKey(cid);
    // Work that has not been sent yet is only here: the copy of the server would erase it.
    const unsent = !!read(key + ":sync")?.dirty;
    const cached = coverState.progressCache.get(cid), base = read(key + ":sync")?.base;
    // The course itself may have saved since this copy was taken.
    if (cached && !unsent && (base ?? cached.hash) === cached.hash) return cached;
    let st = null, hash = null, known = false;
    if (!unsent && !ctx.catalog().offline) {
      try {
        const r = await fetch("/api/progress?course=" + encodeURIComponent(cid), { cache: "no-store" });
        if (r.ok) {
          const j = await r.json();
          st = j.state && typeof j.state === "object" ? j.state : null;
          hash = j.hash ?? null;
          known = true;
        }
      } catch {}
    }
    if (!st) st = read(key);
    // Nothing here and no answer: an empty record would look like lost progress later.
    if (!st && !known) throw new Error("Unknown progress");
    if (!st || typeof st !== "object") st = { version: 1, kind: "portable", stats: {}, read: {}, notes: "", extra: [], minutes: 25, score: "", scenarios: {}, reviews: [], units: {}, labs: {}, hidden: [], sessions: [], time: {}, timer: { running: false, start: null, acc: 0 } };
    st.stats = st.stats && typeof st.stats === "object" ? st.stats : {};
    st.reviews = Array.isArray(st.reviews) ? st.reviews : [];
    st.time = st.time && typeof st.time === "object" ? st.time : {};
    // Without knowing what the server has, nothing is sent: the course does it when it opens.
    const entry = { state: st, hash, known };
    if (known) coverState.progressCache.set(cid, entry); else coverState.progressCache.delete(cid);
    return entry;
  }
  function applyGradeMutation(st, item, ok) {
    const now = Date.now();
    st.reviews = Array.isArray(st.reviews) ? st.reviews : [];
    let rev = st.reviews.at(-1);
    if (!rev || now - rev.end > 1800000) {
      rev = { start: now, end: now, count: 0, correct: 0 };
      st.reviews.push(rev);
      st.reviews = st.reviews.slice(-90);
    }
    rev.end = now;
    rev.count++;
    if (ok) rev.correct++;
    st.stats = st.stats && typeof st.stats === "object" ? st.stats : {};
    const level = ok ? Math.min(5, (st.stats[item.key]?.level || 0) + 1) : 0;
    st.stats[item.key] = { level, due: now + cardInterval(level) };
    st.time = st.time && typeof st.time === "object" ? st.time : {};
    st.time[iso()] ??= 0;
    return level;
  }
  async function persistCoverGrade(c, item, ok) {
    const key = progressKey(c.id);
    const before = localStorage.getItem(key), syncKey = key + ":sync";
    const previousMeta = localStorage.getItem(syncKey);
    const entry = await fetchCourseProgress(c.id);
    // A course tab can edit while the academy is waiting for its GET.
    if (localStorage.getItem(key + ":pending") || before !== localStorage.getItem(key) || previousMeta !== localStorage.getItem(syncKey)) {
      coverState.progressCache.delete(c.id);
      throw Error("Progress changed");
    }
    let level = applyGradeMutation(entry.state, item, ok);
    const online = entry.known && !ctx.catalog().offline && !c.native;
    let written, marker;
    function stage() {
      const old = localStorage.getItem(syncKey);
      const next = JSON.stringify(entry.state);
      const pending = JSON.stringify(online ? { dirty: true, base: entry.hash, inFlight: entry.state }
        : { ...read(syncKey), dirty: true });
      // A closed tab cannot run a catch handler. Mark pending before the POST.
      localStorage.setItem(syncKey, pending);
      try { localStorage.setItem(key, next); }
      catch (error) {
        if (localStorage.getItem(syncKey) === pending)
          old === null ? localStorage.removeItem(syncKey) : localStorage.setItem(syncKey, old);
        throw error;
      }
      written = next;
      marker = pending;
    }
    const unchanged = () => !localStorage.getItem(key + ":pending") &&
      localStorage.getItem(key) === written && localStorage.getItem(syncKey) === marker;
    const sameState = (a, b) => {
      const stable = v => Array.isArray(v) ? "[" + v.map(stable).join(",") + "]"
        : v && typeof v === "object" ? "{" + Object.keys(v).sort().map(k => JSON.stringify(k) + ":" + stable(v[k])).join(",") + "}"
        : JSON.stringify(v);
      return stable(a) === stable(b);
    };
    coverState.progressCache.delete(c.id);
    stage();
    let savedRemote = false;
    if (online) {
      const send = async (st, base) => fetch("/api/progress?course=" + encodeURIComponent(c.id), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ state: st, base }),
      });
      try {
        let r = await send(entry.state, entry.hash);
        let j = await r.json().catch(() => null);
        if (r.status === 409 && j && j.state && typeof j.state === "object" && !Array.isArray(j.state) && unchanged()) {
          // The other tab can commit this exact grade before our response arrives.
          if (sameState(j.state, entry.state) && typeof j.hash === "string") {
            savedRemote = true;
            if (unchanged()) localStorage.setItem(syncKey, JSON.stringify({ base: j.hash, dirty: false }));
          } else {
            entry.state = j.state;
            entry.hash = j.hash ?? null;
            level = applyGradeMutation(entry.state, item, ok);
            stage();
            r = await send(entry.state, entry.hash);
            j = await r.json().catch(() => null);
          }
        }
        if (r.ok && typeof j?.hash === "string") {
          savedRemote = true;
          if (unchanged()) localStorage.setItem(syncKey, JSON.stringify({ base: j.hash, dirty: false }));
        }
      } catch {}
    }
    if (!savedRemote && !unchanged()) throw Error("Progress changed");
    return { level, savedRemote };
  }
  const promptKey=x=>x.key || JSON.stringify([x.unitId,x.unitTitle,x.question,x.answer]);
  function activePrompt(c) {
    // What could not be judged here steps aside, or the same card would come back for ever.
    const seen = x => coverState.aside?.includes(promptKey(x)), next = Array.isArray(c.prompts) && c.prompts.find(x => !seen(x));
    if (next) return { item: next, isDue: true };
    if (c.opener && !coverState.openerDone && !seen(c.opener)) return { item: c.opener, isDue: false };
    return null;
  }
  function heroSentence(c) {
    if (!c.total) return t("Ready to add chapters.", "Listo para añadir capítulos.");
    const litWord = c.total === 1 ? t("chapter lit", "capítulo encendido") : t("chapters lit", "capítulos encendidos");
    const fadingCount = Array.isArray(c.pieces) ? c.pieces.filter(p => p.state === "fading" || (p.done >= 0.99 && p.fading > 0.02)).length : 0;
    const dueCount = c.due || 0;
    if (finished(c)) {
      if (dueCount) return t(`${c.done} of ${c.total} ${litWord} · ${dueCount} ${dueCount === 1 ? "card asks" : "cards ask"} for review`, `${c.done} de ${c.total} ${litWord} · ${dueCount} ${dueCount === 1 ? "pide repaso" : "piden repaso"}`);
      return t(`${c.done} of ${c.total} ${litWord} · the whole course in colour`, `${c.done} de ${c.total} ${litWord} · todo el curso a color`);
    }
    if (!started(c)) {
      return c.next
        ? t(`${c.total} chapters waiting · start with “${c.next.title}”`, `${c.total} capítulos por encender · empieza por «${c.next.title}»`)
        : t(`${c.total} chapters waiting to light up`, `${c.total} capítulos por encender`);
    }
    if (fadingCount > 0) {
      if (fadingCount === c.done) return t(`${c.done} of ${c.total} ${litWord} (${fadingCount === 1 ? "fading" : "all fading"})`, `${c.done} de ${c.total} ${litWord} (${fadingCount === 1 ? "se está apagando" : "se están apagando"})`);
      return t(`${c.done} of ${c.total} ${litWord} · ${fadingCount} ${fadingCount === 1 ? "is fading" : "are fading"}`, `${c.done} de ${c.total} ${litWord} · ${fadingCount === 1 ? "1 se está apagando" : fadingCount + " se están apagando"}`);
    }
    if (dueCount > 0) {
      return t(`${c.done} of ${c.total} ${litWord} · ${dueCount} ${dueCount === 1 ? "review today" : "reviews today"}`, `${c.done} de ${c.total} ${litWord} · ${dueCount === 1 ? "1 repaso hoy" : dueCount + " repasos hoy"}`);
    }
    return c.next
      ? t(`${c.done} of ${c.total} ${litWord} · next “${c.next.title}”`, `${c.done} de ${c.total} ${litWord} · sigue «${c.next.title}»`)
      : t(`${c.done} of ${c.total} ${litWord}`, `${c.done} de ${c.total} ${litWord}`);
  }
  function forgetCourseStorage(courseId) {
    if (!courseId) return;
    try {
      const key = progressKey(courseId, true);
      for (const k of [key, key + ":sync", key + ":backup", key + ":pending", "study-clock:" + courseId, "cover:" + courseId, "study-download:" + courseId]) {
        localStorage.removeItem(k);
      }
      if (localStorage.getItem("study-active-course") === courseId) localStorage.removeItem("study-active-course");
      const seen = read("study-glance");
      if (seen && typeof seen === "object" && !Array.isArray(seen) && courseId in seen) {
        delete seen[courseId];
        localStorage.setItem("study-glance", JSON.stringify(seen));
      }
    } catch {}
    coverState.progressCache.delete(courseId);
    try { window.StudyPWA?.clear?.(courseId)?.catch?.(() => {}); } catch {}
  }
  function bringAside(row) {
    const netMsg = e => e instanceof TypeError || /Failed to fetch|Load failed|NetworkError/i.test(String(e?.message || ""))
      ? t("No connection to the server. Try again when it is back.", "Sin conexión con el servidor. Vuelve a probar cuando responda.")
      : (e.message || t("Action could not be completed.", "No se ha podido completar la acción."));
    const restoreBtn = button("btn quiet", async () => {
      try {
        const r = await fetch("/api/import/restore", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: row.id }) });
        const j = await r.json().catch(() => ({}));
        if (!r.ok) throw Error(j.error || "HTTP " + r.status);
        location.assign("/portable/index.html?course=" + encodeURIComponent(row.id) + "&view=settings");
      } catch (e) {
        alert(netMsg(e) || t("It could not be brought back.", "No se ha podido recuperar."));
      }
    }, t("Bring back ", "Recuperar ") + row.title);
    const deleteBtn = button("danger small", async () => {
      const ask = t(
        `Delete “${row.title}” permanently? The course, its progress, notes and cover will be removed and cannot be undone. Original files in inbox/ stay untouched.`,
        `¿Borrar definitivamente «${row.title}»? Se eliminarán el curso, su progreso, sus notas y su portada y no se podrá deshacer. Los archivos originales en inbox/ no se tocan.`
      );
      if (!confirm(ask)) return;
      deleteBtn.disabled = true;
      restoreBtn.disabled = true;
      try {
        const r = await fetch("/api/import/delete", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: row.id, confirm: row.id }) });
        const j = await r.json().catch(() => ({}));
        // A login page also answers 200: only the server's own word empties this browser.
        if (!r.ok || j.deleted !== true) throw Error(j.error || "HTTP " + r.status);
        forgetCourseStorage(row.id);
        aside = aside.filter(c => c.id !== row.id);
        if (Array.isArray(ctx.catalog().aside)) ctx.catalog().aside = ctx.catalog().aside.filter(c => c.id !== row.id);
        const holder = wrap.parentElement;
        wrap.remove();
        if (!aside.length && holder) {
          const sec = holder.closest(".ac-aside-sec");
          if (sec) sec.remove();
          else if (holder.classList?.contains("ac-aside")) holder.remove();
        }
      } catch (e) {
        deleteBtn.disabled = false;
        restoreBtn.disabled = false;
        alert(netMsg(e));
      }
    }, t("Delete", "Borrar"));
    deleteBtn.dataset.deleteAside = row.id;
    deleteBtn.setAttribute("aria-label", t("Delete permanently ", "Borrar definitivamente ") + row.title);
    const wrap = el("span", "ac-aside-item", restoreBtn, deleteBtn);
    return wrap;
  }
  function view(list = rows) {
    const all = sorted(list), first = all[0], w = week(list);
    document.body.classList.toggle("academy-live", !!first);
    if (!first) {
      studyPaint("#3b6fe0");
      stage({ size: "full", picture: { id: "library" }, title: t("Your academy is ready", "Tu academia está lista"),
        sub: t("Add notes, books, web pages or videos and turn them into your first course.", "Añade apuntes, libros, webs o vídeos y conviértelos en tu primer curso."),
        more: [plain("btn academy-empty", "/portable/index.html?view=create", t("Create my first course", "Crear mi primer curso"))] });
      const make = "/portable/index.html?view=create";
      const steps = [
        ["folder", t("Gather your material", "Reúne tu material"), t("Notes, PDF, EPUB, saved web pages or subtitles. If you have none, the app looks for free material with you.", "Apuntes, PDF, EPUB, webs guardadas o subtítulos. Si no tienes nada, la app busca contigo material libre.")],
        ["coverage", t("Say what it is for", "Cuenta para qué lo quieres"), t("An exam, work or curiosity, the time you have and what you already know. “I do not know” is a good answer.", "Un examen, el trabajo o curiosidad, el tiempo que tienes y lo que ya sabes. «No lo sé» también vale.")],
        ["reference", t("Read the report", "Lee el informe"), t("What your sources cover, what repeats, what they contradict and what is missing.", "Qué cubren tus fuentes, qué se repite, en qué se contradicen y qué falta.")],
        ["check", t("Review, publish and study", "Revisa, publica y estudia"), t("Nothing enters the course until you approve it. You can add more material later without losing your progress.", "Nada entra en el curso hasta que lo apruebas. Luego puedes añadir más material sin perder el progreso.")]];
      return [el("section", "sec", el("h2", "", t("How a course is made", "Así se crea un curso")),
        el("ol", "pan pas guide guide-grid", steps.map(([ic, title, text], i) => el("li", "", el("span", "n ic-box", icon(ic)), el("span", "", el("b", "", (i + 1) + ". " + title), el("small", "muted", text)))))),
      el("div", "g2-equal",
        el("section", "pan", el("h2", "", t("Would you rather see it first?", "¿Prefieres verlo antes?")),
          el("p", "", t("The app brings a small Linux course of its own. Leave the folder “Example · linux-en” selected and go through the whole path in a few minutes. Its exercises are prepared and corrected on a practice machine if you connect one.", "La app trae un pequeño curso de Linux propio. Deja elegida la carpeta «Ejemplo · linux-es» y recorre el proceso entero en unos minutos. Sus ejercicios se preparan y corrigen en una máquina de prácticas si conectas una.")),
          plain("btn quiet", make + "&mode=own", t("Try the example", "Probar con el ejemplo"))),
        el("section", "pan", el("h2", "", t("Did you already have a Study Lab?", "¿Ya tenías un Study Lab?")),
          el("p", "", t("Bring your courses, your progress and your notes from your private copy.", "Trae tus cursos, tu progreso y tus notas desde tu copia privada.")),
          plain("btn quiet", "/portable/index.html?view=backup", t("Recover my copy", "Recuperar mi copia")))),
        aside.length ? el("section", "pan ac-aside-sec", el("h2", "", t("Set aside", "Apartados")),
          el("p", "", t("Bring a course back to the front page, or delete it permanently if you no longer need it.", "Recupera un curso para volver a verlo en la portada, o bórralo definitivamente si ya no lo necesitas.")),
          el("div", "row", aside.map(bringAside))) : null].filter(Boolean);
    }

    // The cover has no way back, whatever page was here before.
    way = null;
    paintHome();
    let at = Math.max(0, all.findIndex(c => c.id === shown));
    if (coverState.course !== all[at].id) freshCard();
    const shell = el("div", "ac-cover"), front = el("section", "ac-front"), art = el("div", "ac-photo-bg"), leadHost = el("header", "ac-lead"), studyHost = el("aside", "ac-card");
    front.append(art, leadHost);
    shell.append(front, studyHost);
    const top = document.getElementById("top-course"), tabs = el("nav", "ac-others");
    tabs.setAttribute("aria-label", t("Courses", "Cursos"));
    const syncOthers = () => {
      if (wide()) {
        tabs.classList.remove("can-left", "can-right");
        return;
      }
      const max = tabs.scrollWidth - tabs.clientWidth;
      tabs.classList.toggle("can-left", max > 4 && tabs.scrollLeft > 4);
      tabs.classList.toggle("can-right", max > 4 && tabs.scrollLeft < max - 4);
    };
    tabs.addEventListener("scroll", syncOthers, { passive: true });
    const every = button("ac-all", () => choose(ctx.catalog(), all[at].id, true), icon("academy"), el("span", ""));
    const create = plain("ac-create", "/portable/index.html?view=create", icon("create"), el("span", "", t("Create course", "Crear curso")));
    top.replaceChildren(tabs, every, create);
    // Every name is whole: the courses that do not fit wait behind one button. The one on screen always shows.
    const fit = () => {
      const list = [...tabs.children];
      for (const x of list) x.hidden = false;
      every.hidden = true;
      if (!wide()) { syncOthers(); return; }
      if (tabs.scrollWidth <= tabs.clientWidth + 1) { syncOthers(); return; }
      every.hidden = false;
      every.lastChild.textContent = t("All ", "Los ") + list.length;
      every.setAttribute("aria-label", t("All the courses: ", "Todos los cursos: ") + list.length);
      const size = list.map(x => x.offsetWidth);
      let left = tabs.clientWidth - size[at];
      list.forEach((x, i) => { if (i === at) return; if (size[i] <= left) left -= size[i]; else x.hidden = true; });
      syncOthers();
    };
    refit = fit;

    const pick = (n, focus) => {
      if (n === at) return;
      at = n;
      freshCard();
      paintAll();
      if (focus) tabs.children[at]?.focus({ preventScroll: true });
    };
    const renderOthers = () => {
      tabs.replaceChildren(...all.map((x, i) => {
        const text = named(x), due = x.due ? many(x.due, t("review", "repaso"), t("reviews", "repasos")) : "";
        const tab = button("ac-other", () => pick(i, true), el("i"), el("span", "ac-other-title", text), x.total ? el("small", "ac-other-meta", x.done + "/" + x.total) : null);
        studyPaint(style(x).color, tab);
        tab.dataset.course = x.id;
        tab.setAttribute("aria-pressed", String(i === at));
        tab.setAttribute("aria-label", [text, x.total ? t(`${x.done} of ${x.total} chapters`, `${x.done} de ${x.total} capítulos`) : "", due].filter(Boolean).join(" · "));
        return tab;
      }));
      fit();
      if (!wide()) tabs.children[at]?.scrollIntoView?.({ block: "nearest", inline: "center" });
      requestAnimationFrame(() => { if (tabs.isConnected) syncOthers(); });
      document.fonts?.ready?.then(() => { if (tabs.isConnected) syncOthers(); });
    };

    // The label over the photo says something true of this course, or is not there.
    const KIND = { exercise: t("Next practice", "Siguiente práctica"), incident: t("Next incident", "Siguiente incidente"), project: t("Next project", "Siguiente proyecto") };
    const pin = c => {
      const x = c.spot, machine = c.machine && (c.machine.source === "lab" && c.machine.name === "Practice machine" ? t("Practice machine", "Máquina de prácticas") : c.machine.name);
      const card = (view, kicker, main, foot) => anchor("ac-pin", c, view, el("small", "", kicker), el("b", main.length > 26 ? "is-long" : "", main), foot ? el("em", "", foot, " →") : null);
      if (x?.state === "next") return machine
        ? card({ view: "labs", item: x.id }, t("Connected machine", "Máquina conectada"), machine, x.title)
        : card({ view: "labs", item: x.id }, KIND[x.kind] || KIND.exercise, x.title, x.minutes ? x.minutes + " min" : t("Open", "Abrir"));
      if (x?.state === "checked") return card({ view: "labs", item: x.id }, t("Last check", "Última comprobación"), x.title, t("Right", "Correcta") + (x.at ? " · " + when(x.at) : ""));
      const left = c.exam ? gap(day, c.exam) : -1;
      if (left >= 0) return card({ view: "plan" }, c.plan && c.plan.goal !== "exam" && !c.native ? t("Goal", "Meta") : t("Exam", "Examen"), nice(c.exam), left ? t(left === 1 ? "1 day left" : left + " days left", left === 1 ? "Queda 1 día" : "Quedan " + left + " días") : t("Today", "Hoy"));
      if (c.labs[1]) return card({ view: "labs" }, t("Labs", "Laboratorios"), c.labs[0] + t(" of ", " de ") + c.labs[1], t("Practise", "Practicar"));
      return null;
    };
    const renderArt = c => {
      const picture = StudyPhotos.img(StudyPhotos.cover(c), { big: true }), grid = el("div", "ac-grid"), label = pin(c);
      grid.setAttribute("aria-hidden", "true");
      art.style.setProperty("--lit", percent(c) / 100);
      // The new photo is there before the old one leaves.
      const old = [...art.querySelectorAll("img")].at(-1);
      art.replaceChildren(...[old, picture, grid].filter(Boolean));
      front.querySelector(".ac-pin")?.remove();
      if (label) front.append(label);
      const clear = () => old?.remove();
      if (!old || StudyFlow.calm() || document.body.classList.contains("still")) return clear();
      picture.style.opacity = 0;
      const show = () => { picture.style.opacity = ""; picture.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 320, easing: "ease-out" }).finished.then(clear, clear); };
      picture.decode().then(show, show);
    };

    // The first words in white and the rest in the colour of the course.
    const twoTone = title => {
      const words = whole(title).split(" ");
      let n = 1;
      while (n < words.length - 1 && words.slice(0, n).join(" ").length < 4) n++;
      return [words.slice(0, n).join(" "), words.slice(n).join(" ")];
    };
    const renderLead = c => {
      const noChapters = !c.native && !c.total && !c.next && !ctx.catalog().offline;
      const go = noChapters
        ? plain("btn ac-go", "/portable/index.html?course=" + encodeURIComponent(c.id) + "&view=add", t("Add material", "Añadir material"), el("span", "", "→"))
        : anchor("btn ac-go", c, {}, started(c) ? t("Continue", "Continuar") : t("Start", "Empezar"), el("span", "", "→"));
      go.id = "go-on";
      const syllabus = anchor("ac-lead-link", c, c.native ? { view: "chapters" } : { view: "path" }, t("See the topics", "Ver temario"));
      const manage = !c.native && !ctx.catalog().offline ? anchor("ac-lead-link ac-lead-quiet", c, { view: "settings" }, t("Settings", "Ajustes")) : null;
      const [first, rest] = twoTone(c.title), n = c.title.length;
      const h1 = el("h1", "ac-display" + (n > 44 ? " is-vast" : n > 22 ? " is-long" : ""), first, rest ? " " : null, rest ? el("span", "", rest) : null);
      const pieces = piecesOf(c), at = pieces.find(p => p.id === c.next?.item) || pieces.find(p => p.title === c.next?.title);
      const bar = pieces.length ? el("nav", "ac-segs" + (pieces.length > 60 ? " is-many" : pieces.length > 16 ? " is-tight" : ""), pieces.map((p, i) => {
        const a = plain("", p.href, el("i"));
        a.style.setProperty("--read", Math.round(100 * (p.done || 0)) + "%");
        a.title = (c.native ? "" : i + 1 + ". ") + p.title;
        a.setAttribute("aria-label", a.title + (p.done >= .99 ? " · " + (p.fading ? t("asks for review", "pide repaso") : t("done", "hecho")) : ""));
        a.className = p === at ? "now" : p.fading ? "fading" : "";
        return a;
      })) : null;
      bar?.setAttribute("aria-label", t("Chapters", "Capítulos"));
      const minutes = c.next && at?.minutes, active = w.bars.filter(x => x.on).length, goal = target(c);
      leadHost.replaceChildren(...[
        el("p", "ac-eyebrow", c.total ? t(`${c.done} of ${c.total} ${c.total === 1 ? "chapter" : "chapters"}`, `${c.done} de ${c.total} ${c.total === 1 ? "capítulo" : "capítulos"}`) : t("No chapters yet", "Sin capítulos todavía"), goal ? el("span", "", goal) : null),
        h1, bar,
        el("p", "ac-sentence", next(c), minutes ? el("small", "", minutes + " min") : null),
        el("div", "ac-lead-row", go, syllabus, manage),
        el("p", "ac-quiet", t(`This week: ${time(w.minutes)}, ${active} of 7 days`, `Esta semana: ${time(w.minutes)}, ${active} de 7 días`)),
        aside.length ? el("div", "ac-aside", aside.map(bringAside)) : null].filter(Boolean));
    };

    const handleGrade = async (c, item, isDue, ok) => {
      if (coverState.busy) return;
      coverState.busy = true;
      renderStudy(c);
      try {
        const res = await persistCoverGrade(c, item, ok);
        coverState.answered++;
        if (ok) coverState.hits++;
        const days = [0, 1, 3, 7, 16, 35][res.level] || 0;
        coverState.statusBad = false;
        coverState.status = ok
          ? (res.savedRemote ? t(`Saved · back in ${days === 1 ? "1 day" : days + " days"}`, `Guardado · vuelve en ${days === 1 ? "1 día" : days + " días"}`) : t(`Saved here · back in ${days === 1 ? "1 day" : days + " days"}`, `Guardado aquí · vuelve en ${days === 1 ? "1 día" : days + " días"}`))
          : t("Saved · comes back today", "Guardado · vuelve hoy");
        if (isDue) {
          c.prompts = (c.prompts || []).filter(p => p.key !== item.key);
          if (ok) {
            c.due = Math.max(0, (c.due || 0) - 1);
            if (item.unitId && Array.isArray(c.pieces)) {
              const targetPiece = c.pieces.find(p => p.id === item.unitId);
              if (targetPiece) {
                targetPiece.due = Math.max(0, (targetPiece.due || 0) - 1);
                if (targetPiece.due === 0 && targetPiece.done >= 0.99) {
                  targetPiece.fading = 0;
                  targetPiece.state = "done";
                } else if (targetPiece.done >= 0.99 && targetPiece.fading > 0) {
                  targetPiece.fading = Math.max(0.22, Math.round((targetPiece.fading * 0.65) * 100) / 100);
                }
              }
            }
          } else {
            c.prompts = [...(c.prompts || []), { ...item, level: 0 }];
          }
        } else {
          coverState.openerDone = true;
          // Answered once: going to another course and back must not ask it again.
          c.opener = null;
        }
        c.last = day;
        c.days = c.days || {};
        c.days[day] = c.days[day] || 0;
        saveGlanceCache();
        // Another course is on screen by now: this one is saved, and that is all.
        if (all[at] !== c) { coverState.answered = coverState.hits = 0; coverState.status = ""; return renderOthers(); }
        coverState.revealed = false;
        renderLead(c);
        renderOthers();
      } catch {
        coverState.statusBad = true;
        coverState.status = t("Could not save it. Try again.", "No se pudo guardar. Vuelve a intentarlo.");
      } finally {
        coverState.busy = false;
        renderStudy(all[at]);
      }
    };

    const renderStudy = c => {
      studyHost.setAttribute("aria-label", t("Study right now", "Estudiar ahora"));
      const cur = coverState.feedback || activePrompt(c);
      if (!cur) {
        const nextChapter = c.next;
        if (c.due && (!c.native || !coverState.answered)) {
          // The rest of the cards live in the review page of the course.
          studyHost.replaceChildren(
            el("div", "ac-card-kicker", t(`${c.due} to review today`, `${c.due} ${c.due === 1 ? "repaso" : "repasos"} hoy`)),
            el("p", "ac-card-done", t("From memory, a few minutes. What you remember stays lit.", "De memoria, unos minutos. Lo que recuerdas sigue encendido.")),
            anchor("btn ac-study-next", c, { view: "recall" }, icon("recall"), t("Review now", "Repasar ahora")));
          return;
        }
        const doneLine = coverState.answered
          ? t(`${coverState.hits} of ${coverState.answered} remembered.`, `${coverState.hits} de ${coverState.answered} recordadas.`)
          : finished(c)
            ? t("Every chapter is lit and up to date.", "Todo el curso está encendido y al día.")
            : t("No reviews pending right now.", "Sin repasos pendientes ahora.");
        const nextBtn = nextChapter
          ? anchor("btn ac-study-next", c, c.native ? { view: "chapters" } : (nextChapter.item ? { view: "path", item: nextChapter.item } : { view: nextChapter.view || "path" }),
              icon("play"), t("Continue with ", "Seguir con ") + "«" + nextChapter.title + "»")
          : anchor("btn ac-study-next", c, c.native ? { view: "chapters" } : { view: "path" }, icon("chapters"), t("Open course", "Abrir curso"));
        const finishExtra = finished(c)
          ? el("div", "row",
              anchor("btn quiet", c, { view: "mock" }, t("Take a mock", "Hacer un simulacro")),
              anchor("btn quiet", c, { view: "recall" }, t("Review cards", "Repasar tarjetas")))
          : null;
        studyHost.replaceChildren(...[
          el("div", "ac-card-kicker is-ok", t("Up to date", "Al día")),
          el("p", "ac-card-done", doneLine),
          coverState.status ? el("p", "ac-card-status" + (coverState.statusBad ? " bad" : ""), coverState.status) : null,
          nextBtn,
          finishExtra,
        ].filter(Boolean));
        return;
      }

      const { item, isDue } = cur;
      const kickerText = isDue
        ? t(`Live review · ${c.due} left`, `Repaso en vivo · ${c.due} ${c.due === 1 ? "pendiente" : "pendientes"}`)
        : t("Quick check", "Pregunta rápida");
      const chapterLink = item.unitTitle
        ? anchor("ac-card-unit", c, c.native ? { view: "chapters" } : (item.unitId ? { view: "path", item: item.unitId } : { view: "path" }), item.unitTitle)
        : null;
      const feedback=coverState.feedback;
      const ansBlock=feedback ? el("div","ac-ans"+(looksCode(feedback.item.answer)?" is-code":""),
        said(feedback.verdict,feedback.reason,feedback.item,feedback.response),el("div","ac-ans-text",solution(feedback.item.answer,feedback.form))) : null;
      const controls=el("div","ac-card-actions",feedback
        ? button("btn ac-next",()=>{ coverState.feedback=null; renderStudy(c); },t("Next","Siguiente"))
        : reviewField({...item,kind:item.answerKind||item.kind},c.prompts||[],(r,response)=>{
          coverState.draft=null;
          coverState.feedback={...r,item,isDue,response};
          if(item.key && !c.native && r.verdict!=="unsure") handleGrade(c,item,isDue,r.verdict==="right");
          else { (coverState.aside ||= []).push(promptKey(item)); renderStudy(c); }
        },coverState.draft?.key===promptKey(item)?coverState.draft.value:"",c.id));
      if(!feedback) controls.addEventListener("input",e=>{
        if(e.target.matches(".grade-input")) coverState.draft={key:promptKey(item),value:e.target.value};
      });
      if(coverState.busy) controls.inert=true;

      const statusNode = coverState.status ? el("p", "ac-card-status" + (coverState.statusBad ? " bad" : ""), coverState.status) : null;
      if (statusNode) statusNode.setAttribute("role", "status");

      studyHost.replaceChildren(...[
        el("div", "ac-card-top",
          el("span", "ac-card-kicker" + (isDue ? " is-due" : ""), kickerText),
          chapterLink),
        el("p", "ac-q", ticks(item.question)),
        ansBlock,
        controls,
        statusNode,
      ].filter(Boolean));
    };

    const paintAll = () => {
      const c = all[at];
      shown = c.id;
      studyPaint(style(c).color);
      renderLead(c);
      renderArt(c);
      renderStudy(c);
      renderOthers();
      coverState.course = c.id;
      step = all.length > 1 ? n => {
        pick((at + n + all.length) % all.length);
      } : null;
    };

    if (all.length > 1) StudyFlow.swipe(front, { left: () => step?.(1), right: () => step?.(-1) });
    if (!keysBound) {
      keysBound = true;
      document.addEventListener("keydown", e => {
        if (e.defaultPrevented || document.body.dataset.page !== "academy" || e.ctrlKey || e.metaKey || e.altKey) return;
        if (e.target.closest?.("input, textarea, select, dialog")) return;
        const c = rows && sorted(rows).find(x => x.id === shown);
        if (!c) return;
        // The tabs are painted again: the keyboard stays on the one that is open.
        const move = by => { const mine = document.activeElement?.closest(".ac-others"); step(by); if (mine) document.querySelector('.ac-other[aria-pressed="true"]')?.focus({ preventScroll: true }); };
        if (e.key === "ArrowLeft" && step) { e.preventDefault(); move(-1); }
        else if (e.key === "ArrowRight" && step) { e.preventDefault(); move(1); }
      });
    }

    paintAll();
    return [shell];
  }
  // Around 25 seconds a card, never more than a quarter of an hour in one sitting.
  const minutesFor = cards => Math.min(15, Math.max(1, Math.round(cards * .4)));
  const streak = () => rows ? week(rows).streak : 0;

  // The courses again, as short links for the side menu.
  const links = (list = rows || (ctx.catalog().courses || []).map(c => glance({ ...(read("study-glance") || {})[c.id], ...c }))) => sorted(list).map(c => anchor("nav-link nav-course", c, {}, monogram(c), el("span", "nav-name", named(c)), el("span", "nav-badge", percent(c) + " %")));

  // ---- the switcher ----
  let sheet = null;
  async function choose(catalog, current, front = false) {
    if (sheet) return;
    openMenu(false);
    const close = () => sheet?.close();
    const grid = el("div", "course-grid small");
    const x = button("icon-btn", close, icon("close"));
    x.setAttribute("aria-label", t("Close", "Cerrar"));
    const all = plain("btn quiet wide academy-link", "/portable/index.html", icon("academy"), t("See the whole academy", "Ver toda la academia"));
    const title = el("h2", "", front ? t("All the courses", "Todos los cursos") : t("Switch course", "Cambiar de curso"));
    title.id = "switcher-title";
    sheet = el("dialog", "switcher", el("div", "hd", title, x));
    sheet.id = "switcher";
    sheet.setAttribute("aria-labelledby", "switcher-title");
    let find = null;
    const paint = (list, q = "") => {
      const words = q.toLowerCase().trim();
      const matched = sorted(list).filter(c => (c.title + " " + c.id).toLowerCase().includes(words));
      const empty = !matched.length && words
        ? el("div", "pan stack tight",
            el("p", "plain", t(`No courses match “${q.trim()}”.`, `Ningún curso coincide con «${q.trim()}».`)),
            el("div", "row", button("btn", () => { if (find) { find.value = ""; find.focus(); } paint(list, ""); }, t("See all courses", "Ver todos los cursos"))))
        : null;
      grid.replaceChildren(...[empty].filter(Boolean), ...matched.map(c => {
        const cardNode = card(c, { small: true, current: c.id === current });
        if (c.native || catalog.offline) return cardNode;
        const settingsLink = plain("btn quiet small switcher-settings", "/portable/index.html?course=" + encodeURIComponent(c.id) + "&view=settings", icon("settings"), t("Settings", "Ajustes"));
        settingsLink.setAttribute("aria-label", t("Settings for ", "Ajustes de ") + named(c));
        return el("div", "switcher-course", cardNode, settingsLink);
      }), createCard(true));
    };
    let list = catalog.courses.map(c => glance({ ...(read("study-glance") || {})[c.id], ...c })), q = "";
    if (list.length > 6) {
      find = el("input", "");
      find.type = "search";
      find.placeholder = t("Find a course", "Buscar un curso");
      find.setAttribute("aria-label", find.placeholder);
      find.oninput = () => paint(list, q = find.value);
      sheet.append(find);
    }
    sheet.append(grid, ...(front ? [] : [all]));
    sheet.addEventListener("click", e => { if (e.target === sheet) close(); });
    sheet.addEventListener("close", () => { sheet.remove(); sheet = null; });
    day = iso();
    paint(list);
    document.body.append(sheet);
    sheet.showModal();
    try {
      await ctx.leave();
      list = await load(catalog);
      const at = document.activeElement?.dataset?.course;
      if (sheet) { paint(list, q); if (at) grid.querySelector(`[data-course="${CSS.escape(at)}"]`)?.focus(); }
    } catch {}
  }

  // ---- the page of a course, the same in all of them ----
  function gradeLabel(v) {
    return ({right:t("Right","Bien"),almost:t("Almost","Casi"),wrong:t("Wrong","Mal"),
      empty:t("Unanswered","Sin responder"),unsure:t("Ungraded","Sin puntuar")})[v];
  }
  // The verdict and its reason. What goes between backticks is code.
  // A text with its `code` shown as code. An odd mark leaves it as it came.
  function ticks(text) {
    const parts=String(text??"").split("\x60");
    return parts.length%2 ? parts.map((x,i)=>i%2?el("code","",x):x) : [String(text)];
  }
  function said(v, reason="", item, response) {
    return el("p","grade-feedback is-"+v,el("strong","",gradeLabel(v)),
      el("span","",ticks(reason)), item && window.StudyReports?.unfair(v,item,response));
  }
  // What the exercise takes for granted, so nobody has to guess it.
  function given(c) {
    const list=StudyGrade.given(c);
    return list.length?el("p","grade-given",t("Use: ","Usa: "),list.flatMap((x,i)=>[i?", ":"",el("code","",x)])):null;
  }
  // An almost is half a point, the same everywhere.
  const POINTS={right:1,almost:.5,wrong:0,empty:0};
  const points=list=>list.reduce((n,v)=>n+(POINTS[v]||0),0);
  function answerField(form, value, change, label=t("Your answer","Tu respuesta")) {
    const node=el("div","grade-field");
    if (form.type==="choice") {
      node.setAttribute("role","group");
      node.setAttribute("aria-label",label);
      for (const x of form.choices) {
        const b=button("grade-choice",()=>{
          for(const other of node.children) other.setAttribute("aria-pressed",String(other===b));
          change(x);
        },x);
        b.setAttribute("aria-pressed",String(x===value));
        node.append(b);
      }
    } else {
      if(form.type==="gap") node.append(el("p","grade-gap"+(form.whole?" is-code":""),form.gap));
      const field=el(form.type==="command"?"textarea":"input","grade-input");
      field.value=value;
      field.rows=2;
      field.setAttribute("aria-label",label);
      field.placeholder=form.type==="gap"?t("Missing term","Término que falta"):label;
      field.maxLength=4000;
      field.autocomplete="off";
      field.autocapitalize="none";
      field.setAttribute("autocorrect","off");
      field.spellcheck=false;
      field.oninput=()=>change(field.value);
      node.append(field);
    }
    return node;
  }
  // Use the exact gap shown on this attempt, including repeated terms.
  function solution(answer,form) {
    if(form?.type!=="gap" || StudyGrade.responseFor(form,form.answer)!==String(answer).trim())
      return el("mark","grade-solution",answer);
    return form.gap.split("____").flatMap((part,i)=>i?[el("mark","grade-solution is-gap",form.answer),part]:[part]);
  }
  function assess(c, form, value) {
    if(form.type==="choice" && value && value!==c.answer) return {verdict:"wrong",reason:t("The selected answer belongs to another question.","La opción elegida responde a otra pregunta.")};
    if(form.type!=="gap") return StudyGrade.grade(value,c,ctx.lang());
    const full=StudyGrade.grade(StudyGrade.responseFor(form,value),c,ctx.lang());
    if(full.verdict!=="unsure") return full;
    if(form.whole) {
      // Only a flag or a subcommand can fill a generated command gap.
      const gapLine=form.gap.split("\n").find(line=>line.includes("____"))||"";
      const lead=/^\s*(?:sudo\s+)?(?:\/(?:usr\/)?s?bin\/)?([\w.-]+)\s/.exec(gapLine)?.[1]||"";
      const isKube=lead==="oc" || lead==="kubectl";
      const dashFlags=new Set(["oc","kubectl","docker","podman","git","systemctl","journalctl","curl","wget","ssh","scp","rsync","grep","sed","awk","find","ls","cp","mv","rm","mkdir","chmod","chown","ln","dnf","yum","apt","rpm","useradd","usermod","userdel","groupadd","groupmod","gpasswd","passwd","chage","lvcreate","lvextend","lvresize","vgcreate","mount","umount","swapon","df","du","lsblk","ss","dig","python","python3","pip","pip3","ansible","ansible-playbook","ansible-vault","ansible-galaxy","terraform","tofu","firewall-cmd","semanage","restorecon","setfacl","getfacl","crontab","visudo","sort","cut","head","tail","wc","uniq"]);
      const bare=/^[\p{L}\d_]+$/u.test(value.trim());
      // oc and kubectl have no numeric shorthand flags. Restrict this to
      // the first option so negative arguments to other programs stay open.
      const numericFlag=form.answer.startsWith("-") && /^-\d+(?:\s|$)/.test(value.trim()) &&
        isKube && /^\s*(?:sudo\s+)?\S+\s+\S+\s+____(?:\s|$)/.test(gapLine);
      if(numericFlag || bare && (isKube || form.answer.startsWith("-") && dashFlags.has(lead)))
        return {verdict:"wrong",reason:t("The missing part was ","Faltaba ")+form.answer+"."};
      return full;
    }
    // A synonym can fill an ordinary gap. Uppercase or punctuation alone
    // is not evidence that an unrecognised answer was a mistake.
    const term=StudyGrade.grade(value,{answer:form.answer,kind:"text"},ctx.lang());
    return term.verdict==="right" && !StudyGrade.isCommand(c) ? term : full;
  }
  function reviewField(c,pool,submit,value="",course=new URLSearchParams(location.search).get("course")) {
    const touch=matchMedia("(pointer: coarse)").matches, seed=(c.key||c.id)+new Date().toDateString();
    const form=touch && StudyGrade.piece(c,seed) || StudyGrade.form(c,pool,c.key||c.id), node=el("div","grade-review");
    const check=button("btn grade-check",()=>send(value),t("Check","Comprobar"));
    async function send(x,shown=false) {
      if(node.inert) return;
      node.inert=true;
      let r=assess(c,form,x);
      if(r.verdict==="unsure" && !shown && course && ctx.catalog()?.ai==="api" && !ctx.catalog().offline) {
        check.textContent=t("Checking with AI…","Consultando a la IA…");
        const [reply]=await askGrade(course,[{...c,question:c.question||c.front,response:StudyGrade.responseFor(form,x)}]);
        if(!node.isConnected) return;  // another card is on screen by now
        if(reply && reply.verdict!=="unsure") r=reply;
      }
      submit({...r,form},x);
    }
    const field=answerField(form,value,x=>{
      value=x; check.disabled=!x.trim();
      if(form.type==="choice") send(x);
    });
    check.disabled=!value.trim();
    field.onkeydown=e=>{
      if(e.repeat && e.key==="Enter") { e.preventDefault();return; }
      if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing && e.target.matches("input,textarea")) {
        e.preventDefault(); check.click();
      }
    };
    const reveal=button("btn quiet session-reveal recall-show",()=>send(value,true),t("Show answer","Ver respuesta"));
    node.append(...[form.whole?null:given(c),field].filter(Boolean),el("div","row grade-actions",form.type!=="choice"?check:null,reveal));
    return node;
  }
  async function askGrade(course,items) {
    // One answer too long for the server stays to be checked, without taking the others with it.
    const rows=items.map(c=>({question:c.question,reference:c.answer,alt:c.alt,ideas:c.ideas,response:c.response}));
    const fits=rows.flatMap((r,i)=>JSON.stringify(r).length<2000 && String(r.response||"").trim()?[i]:[]), out=items.map(()=>({verdict:"unsure",reason:""}));
    if(!fits.length) return out;
    try {
      const response=await fetch("/api/study",{method:"POST",headers:{"Content-Type":"application/json"},
        signal:AbortSignal.timeout(90000),body:JSON.stringify({course,lang:ctx.lang(),action:"tutor",mode:"grade",
          items:fits.map(i=>rows[i])},(_,v)=>typeof v==="string"?StudyGrade.redact(v):v)});
      if(response.ok) {
        const r=await response.json();
        if(r.ai && !r.small) StudyGrade.read(r.answer,fits.map(i=>items[i])).forEach((v,k)=>{out[fits[k]]=v;});
      }
    } catch {}
    return out;
  }
  function ring(n, total, pct = total ? Math.round(100 * n / total) : 0, label = n + "/" + total) {
    const r = 40, c = 2 * Math.PI * r;
    return el("div", "ring",
      svg("svg", { viewBox: "0 0 92 92", width: 92, height: 92, "aria-hidden": "true" },
        svg("circle", { cx: 46, cy: 46, r, class: "ring-bg" }),
        ...(pct ? [svg("circle", { cx: 46, cy: 46, r, class: "ring-fg", "stroke-dasharray": `${c * pct / 100} ${c}`, transform: "rotate(-90 46 46)" })] : [])),
      el("div", "ring-text", el("strong", "", pct + "%"), el("span", "", label)));
  }
  // Up to four figures: [value, label]. The first ones that exist win.
  const nums = list => el("div", "nums", list.filter(x => x && x[0] !== "" && x[0] != null).slice(0, 4).map(([v, k]) => el("div", "", el("b", "", String(v)), el("span", "", k))));
  // steps: {key, icon, title, note, minutes, go}. Three at most, the first one clearly ahead. Any of them can be the first.
  const STEP_ICON = { lab: "labs", scenario: "scenarios", chapter: "chapters", recall: "recall" };
  function session({ steps, changed, more }) {
    const live = StudyFlow.live(), shown = steps.slice(0, 3);
    if (!shown.length) return el("section", "hoy-seq hoy-empty up-next",
      el("div", "hoy-seq-head", el("h2", "", t("Up to date", "Al día")), StudyFlow.pace(changed)),
      el("p", "hoy-empty-text", t("Nothing pending today. Pick any topic or review what you like.", "Nada pendiente hoy. Abre cualquier tema o repasa lo que quieras.")), more);
    const cards = shown.map((x, i) => {
      const kind = String(x.key || "").split(":")[0], go = button("btn " + (i ? "quiet hoy-go-alt" : "hoy-go"), () => StudyFlow.start(x), i ? t("Start here", "Empezar por aquí") : live ? t("Continue", "Seguir") : t("Start", "Empezar"));
      if (i) go.setAttribute("aria-label", t("Start here", "Empezar por aquí") + ": " + x.title); else go.id = "session-start";
      const meta = [x.minutes ? time(x.minutes) : "", x.note || ""].filter(Boolean).join(" · ");
      return el("article", "hoy-step" + (i ? "" : " is-first"),
        el("div", "hoy-step-top", el("span", "hoy-num", String(i + 1).padStart(2, "0")),
          el("span", "hoy-step-ic", icon(StudyIcons[x.icon] ? x.icon : StudyIcons[STEP_ICON[kind]] ? STEP_ICON[kind] : "play")), meta ? el("span", "hoy-step-meta", meta) : null),
        el("h3", "hoy-step-title", x.title), el("div", "hoy-step-act", go));
    });
    return el("section", "hoy-seq up-next",
      el("div", "hoy-seq-head", el("h2", "", t("Today's session", "Sesión de hoy")), StudyFlow.pace(changed)),
      el("div", "hoy-steps" + (cards.length === 1 ? " is-single" : cards.length === 2 ? " is-pair" : ""), cards), more);
  }
  // A line of a terminal. The keys that are hard to find on a phone are one tap away. Nothing runs here.
  const KEYS = ["-", "/", "|", "~", "*", "=", ">", "\"", "'", "$", "_", "\\"];
  function terminal(field, { ok, said, answer } = {}) {
    const node = el("div", "term" + (said ? ok ? " ok" : " bad" : "")), line = (sign, x, cls = "") => el("div", "term-line " + cls, el("span", "term-sign", sign), x);
    if (said) {
      node.append(line("$", el("code", "", field)), el("div", "term-said", icon(ok ? "check" : "close"), said));
      if (answer) node.append(line("$", el("code", "", answer), "term-ref"));
      return node;
    }
    field.classList.add("term-field");
    field.placeholder ||= t("Type the command", "Escribe el comando");
    const keys = el("div", "term-keys", KEYS.map(k => {
      const b = button("", () => { field.setRangeText(k, field.selectionStart, field.selectionEnd, "end"); field.dispatchEvent(new Event("input", { bubbles: true })); field.focus(); }, k);
      b.type = "button";
      // The keyboard of the phone stays open.
      b.onpointerdown = e => e.preventDefault();
      b.setAttribute("aria-label", t("Type ", "Escribir ") + k);
      return b;
    }));
    node.append(line("$", field), keys);
    return node;
  }
  // rows: {title, value, go}. A bar per topic or objective.
  const progress = ({ title, note, rows: list, more }) => el("section", "pan", el("div", "hd", el("h2", "", title), note ? el("span", "muted small", note) : null),
    el("div", "obj", list.map(x => {
      const done = x.value >= 100, icName = done ? "check" : (window.StudyTopicIcon ? StudyTopicIcon(x.title, "chapters") : "chapters");
      const b = button(done ? "obj-done" : "", x.go, icon(icName), el("span", "", x.title), el("b", "", x.value + " %"), bar(x.value, x.value > 75 ? "good" : x.value > 40 ? "fair" : "low"));
      return b;
    })), more);
  // rows: {title, note, value, picture, go, now}
  const topics = list => el("div", "tem", list.map(x => photo(button("te" + (x.value >= 100 ? " done" : "") + (x.now ? " now" : "") + (x.value || x.now ? "" : " idle"), x.go,
    el("span", "te-text", el("b", "", x.title), el("span", "", x.note), bar(x.value))), x.picture)));
  // rows: {title, note, picture, go, icon}
  const doors = list => el("div", "pra", list.map(x => {
    const ic = x.icon && StudyIcons[x.icon] ? x.icon : StudyIcons[x.key] ? x.key : null;
    const b = photo(button("pr", x.go, el("span", "pr-body", ic ? el("span", "pr-ic", icon(ic)) : null, el("b", "", x.title), el("span", "", x.note))), x.picture);
    if (x.key) b.dataset.door = x.key;
    return b;
  }));
  const section = (title, ...children) => el("section", "sec", el("h2", "", title), ...children);

  // Theme, language and the quiet actions: «More» on a desk, the foot of the menu on a phone.
  // Asked once per page. It only shows up when there is something to install.
  let version;
  function news(node, row) {
    if (ctx.catalog().offline || ctx.catalog().updates === false) return;
    version ||= fetch("/api/update", { cache: "no-store" }).then(r => r.ok ? r.json() : {}).catch(() => ({}));
    version.then(v => {
      const current = node.querySelector('.foot-more a[href$="?view=updates"] .nav-label');
      if (current && v.privateVersion) current.textContent = t("Updates", "Actualizaciones") + " · " + v.privateVersion;
      if (!v.latest || node.querySelector(".foot-news") || !node.firstChild) return;
      const x = row("updates", "updates", t("Version ", "Versión ") + v.latest.version + t(" is ready", " disponible"));
      x.classList.add("foot-news");
      node.prepend(x);
    });
  }
  // theme is the saved choice: "light", "dark" or "auto" (follow the system). "light" and "dark" stay as they were.
  function foot(node, { language, setLanguage, theme, setTheme, id = "study-language", extra }) {
    const focusId = document.activeElement?.id || "";
    const choice = theme === "light" || theme === "dark" || theme === "auto" ? theme : "dark";
    const radios = (groupId, label, current, options, onPick) => {
      const kicker = el("div", "foot-kicker", label);
      kicker.id = groupId + "-label";
      const group = el("div", "choice");
      group.id = groupId;
      group.setAttribute("role", "radiogroup");
      group.setAttribute("aria-labelledby", kicker.id);
      const buttons = options.map(opt => {
        const on = opt.value === current;
        const b = button("choice-opt" + (on ? " on" : ""), () => { if (b.getAttribute("aria-checked") !== "true") onPick(opt.value); }, ...(opt.icon ? [icon(opt.icon)] : []), ...opt.nodes);
        b.id = groupId + "-" + opt.value;
        b.setAttribute("role", "radio");
        b.setAttribute("aria-checked", String(on));
        b.tabIndex = on ? 0 : -1;
        if (opt.tip) b.title = opt.tip;
        return b;
      });
      group.addEventListener("keydown", e => {
        const dir = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : 0;
        if (!dir) return;
        const i = buttons.indexOf(document.activeElement);
        if (i < 0) return;
        e.preventDefault();
        const next = buttons[(i + dir + buttons.length) % buttons.length];
        next.focus();
        next.click();
      });
      group.append(...buttons);
      return el("div", "foot-block", kicker, group);
    };
    const themePick = radios("btn-theme", t("Theme", "Tema"), choice, [
      { value: "light", icon: "sun", nodes: [el("span", "choice-label", t("Light", "Claro"))], tip: t("Light", "Claro") },
      { value: "dark", icon: "moon", nodes: [el("span", "choice-label", t("Dark", "Oscuro"))], tip: t("Dark", "Oscuro") },
      { value: "auto", icon: "desktop", nodes: [el("span", "choice-label", "Auto")], tip: t("Automatic, follows the system", "Automático, según el sistema") },
    ], setTheme);
    const langPick = radios(id, t("Language", "Idioma"), language === "es" ? "es" : "en", [
      { value: "es", nodes: [el("span", "choice-short", "ES")], tip: "Español" },
      { value: "en", nodes: [el("span", "choice-short", "EN")], tip: "English" },
    ], setLanguage);
    const out = button("foot-row", async () => {
      try {
        await Promise.resolve(ctx.leave()).catch(() => {});
        const r = await fetch("/api/logout", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
        if (!r.ok) throw Error();
        try { localStorage.removeItem("study-glance"); } catch {}
        // The session is already closed: a failed cleanup must not leave this page open.
        try { await StudyPWA.clear(); } catch {}
        location.replace("/login.html");
      } catch { alert(t("Could not sign out. Check your connection.", "No se pudo cerrar la sesión. Comprueba la conexión.")); }
    }, el("span", "nav-ic", icon("power")), el("span", "nav-label", t("Sign out", "Salir")));
    out.id = "btn-signout";
    const slot = el("div", "foot-install");
    slot.id = "foot-install";
    const row = (view, name, text) => plain("foot-row", "/portable/index.html?view=" + view, el("span", "nav-ic", icon(name)), el("span", "nav-label", text));
    const received = row("inbox","archive",t("Received reports","Fallos recibidos"));
    received.className += " reports-inbox";
    received.hidden = !window.StudyReports?.inbox();
    const guideBtn = button("foot-row", () => {
      if (window.StudyGuide?.open) window.StudyGuide.open({ lang: () => language, catalog: ctx.catalog() });
      else location.assign("/portable/index.html?view=faq");
    }, el("span", "nav-ic", icon("academy")), el("span", "nav-label", t("Welcome guide", "Guía de bienvenida")));
    guideBtn.id = "btn-welcome-guide";
    const myCourses = button("foot-row", () => choose(mountedCatalog || ctx.catalog(), mountedCurrent || "", true), el("span", "nav-ic", icon("academy")), el("span", "nav-label", t("My courses", "Mis cursos")));
    myCourses.id = "btn-my-courses";
    const activeCat = mountedCatalog || ctx.catalog();
    const importCourse = plain("foot-row", "/portable/index.html?view=create&import=1", el("span", "nav-ic", icon("download")), el("span", "nav-label", t("Import course", "Importar curso")));
    importCourse.id = "btn-import-course";
    const more = el("div", "foot-more", myCourses, activeCat.offline ? null : [importCourse, row("ai", "spark", t("Your AI", "Tu IA")), row("target", "practice", t("Machines", "Máquinas")), row("telegram", "chat", "Telegram"), row("updates", "updates", t("Updates", "Actualizaciones")), row("backup", "archive", t("Private copy", "Copia privada")), guideBtn, row("faq", "howto", t("FAQ & guide", "FAQ y guía")), row("reports","reference",t("Error reports","Avisos de fallos")), received, row("credits", "reference", t("Credits", "Créditos"))], slot, out);
    node.replaceChildren(...[el("div", "foot-picks", themePick, langPick), extra, more].filter(Boolean));
    news(node, row);
    if (focusId) node.querySelector("#" + (window.CSS && CSS.escape ? CSS.escape(focusId) : focusId))?.focus({ preventScroll: true });
  }
  // The cover of a course is kept on the server, the same for every device.
  function coverCard({ id, meta, title, saved }) {
    const said = el("p", "muted small"), area = el("div", "stack");
    said.setAttribute("role", "status");
    const send = async body => {
      said.textContent = t("Saving…", "Guardando…");
      try {
        const r = await fetch("/api/cover?course=" + encodeURIComponent(id), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
        if (!r.ok) throw Error();
        const j = await r.json();
        meta.cover = j.cover;
        paint(j);
        saved();
        said.textContent = t("Cover saved.", "Portada guardada.");
      } catch { said.textContent = t("Could not save it. Check your connection.", "No se pudo guardar. Comprueba la conexión."); }
    };
    // Phones take huge photos. This keeps what a cover needs.
    const shrink = async file => {
      const picture = await createImageBitmap(file, { imageOrientation: "from-image" }), k = Math.min(1, 1600 / Math.max(picture.width, picture.height)), c = document.createElement("canvas");
      c.width = Math.round(picture.width * k);
      c.height = Math.round(picture.height * k);
      const paper = c.getContext("2d");
      // JPEG has no transparency: without a background it would turn black.
      paper.fillStyle = "#fff";
      paper.fillRect(0, 0, c.width, c.height);
      paper.drawImage(picture, 0, 0, c.width, c.height);
      for (const quality of [.8, .6, .4]) {
        const data = c.toDataURL("image/jpeg", quality).split(",")[1];
        if (data.length < 1900000) return data;
      }
      throw Error();
    };
    const file = el("input", "");
    file.type = "file";
    file.accept = "image/*";
    file.hidden = true;
    file.id = "cover-file";
    file.onchange = async () => {
      if (!file.files[0]) return;
      try { await send({ image: await shrink(file.files[0]) }); }
      catch { said.textContent = t("That picture could not be read. Try a JPG or PNG.", "No se pudo leer esa imagen. Prueba con un JPG o PNG."); }
      file.value = "";
    };
    function paint(j) {
      const now = StudyPhotos.cover(meta), chosen = meta.cover || {};
      const shot = el("div", "f cover-now", el("b", "", title));
      shot.prepend(StudyPhotos.img(now, { big: true }));
      shot.onclick = e => {
        const box = shot.getBoundingClientRect(), at = [(e.clientX - box.left) / box.width, (e.clientY - box.top) / box.height].map(n => Math.round(100 * Math.max(0, Math.min(1, n))) + "%").join(" ");
        send(now.file ? { file: now.file, focus: at } : { photo: now.id, focus: at });
      };
      const option = (picture, on, label, body) => {
        const b = button("", () => send(body), StudyPhotos.img(picture));
        b.setAttribute("aria-label", label);
        b.setAttribute("aria-pressed", String(on));
        return b;
      };
      const photosFold = el("details", "card", el("summary", "", t("Photos of the app", "Fotos de la app")), el("div", "covers", Object.entries(StudyPhotos.list).map(([k, x]) => option({ id: k }, now.id === k, x[ctx.lang() === "es" ? 2 : 1], { photo: k }))));
      photosFold.dataset.keep = "cover-photos";
      const nodes = [shot, el("p", "muted small", t("Tap the part of the photo you want to keep in view.", "Toca la parte de la foto que quieras que se vea.")),
        el("div", "row", button("btn", () => file.click(), t("Upload a picture", "Subir una imagen")), button("", () => send({}), t("Automatic", "Automática"))), file,
        j.pictures.length ? el("div", "stack", el("h3", "", t("From your material", "De tu material")), el("div", "covers", j.pictures.map((x, i) => option({ file: x }, chosen.file === x, t("Picture ", "Imagen ") + (i + 1), { file: x })))) : null,
        photosFold].filter(Boolean);
      if (area.childNodes.length && window.StudyFlow?.still) window.StudyFlow.still(area, () => nodes);
      else area.replaceChildren(...nodes);
    }
    paint({ pictures: meta.cover?.file ? [meta.cover.file] : [] });
    fetch("/api/cover?course=" + encodeURIComponent(id), { cache: "no-store" }).then(r => r.ok ? r.json() : null).then(j => { if (j && area.isConnected) { meta.cover = j.cover; paint(j); } }).catch(() => {});
    const card = el("section", "card stack", el("h2", "", t("Cover", "Portada")), area, said);
    card.id = "cover-card";
    return card;
  }

  // Who made each photo and under which licence.
  function credits() {
    const outside = (text, href) => { const a = el("a", "", text); a.href = href; a.target = "_blank"; a.rel = "noopener noreferrer"; return a; };
    // Material with a free licence that a course uses. Whoever wrote it asks to be named.
    const used = ctx.catalog().courses.filter(c => c.credits?.length);
    return [used.length ? el("section", "pan", el("h2", "", t("Free material in your courses", "Material libre de tus cursos")), used.map(c => el("div", "", el("h3", "", c.title), el("ul", "", c.credits.map(x => el("li", "",
      outside(x.title, x.url), x.author ? " · " + x.author : "", " · ", x.terms ? outside(x.licence, x.terms) : x.licence)))))) : null,
    el("p", "", t("The photos come from Wikimedia Commons. They are cropped and reduced. Each one keeps the licence of its author. Logos belong to their owners and only identify the subject of a course.",
      "Las fotos vienen de Wikimedia Commons. Están recortadas y reducidas. Cada una conserva la licencia de su autor. Los logos son de sus dueños y solo identifican el tema de un curso.")),
    el("div", "credits", Object.entries(StudyPhotos.list).map(([id, [, en, es, title, by, licence, page]]) => el("figure", "", StudyPhotos.img({ id }),
      el("figcaption", "", el("b", "", t(en, es)), el("span", "", by), el("span", "", outside(title, page)), el("span", "muted", licence === "Public domain" ? t("Public domain", "Dominio público") : licence))))),
    el("section", "pan", el("h2", "", t("Fonts", "Tipografías")), el("p", "", "Archivo · ", outside("The Archivo Project Authors", "https://github.com/Omnibus-Type/Archivo"), " · SIL Open Font License 1.1"),
      el("p", "", "Spline Sans Mono · ", outside("The Spline Sans Mono Project Authors", "https://github.com/SorkinType/SplineSansMono"), " · SIL Open Font License 1.1"))].filter(Boolean);
  }

  // The same controls in every course: the way back to the academy, the course itself and the switcher.
  let mountedCatalog = null, mountedCurrent = "";
  function mount({ catalog, current, bar: side, top }) {
    mountedCatalog = catalog;
    mountedCurrent = current || "";
    const c = catalog.courses.find(x => x.id === current);
    paintHome();
    if (!c) {
      side.replaceChildren();
      // The front page keeps its courses up there.
      if (document.body.dataset.page !== "academy") top.replaceChildren();
      return;
    }
    const make = (cls, id, ...children) => {
      const b = button(cls, () => choose(catalog, current), ...children);
      b.id = id;
      b.setAttribute("aria-haspopup", "dialog");
      b.setAttribute("aria-label", t("Switch course", "Cambiar de curso") + " · " + c.title);
      return b;
    };
    const s = style(c);
    // Repainting must not lose the keyboard focus.
    const at = document.activeElement?.id;
    side.replaceChildren(make("course-now", "course-switch", monogram(c), el("span", "grow", el("span", "side-title", named(c)), el("span", "side-sub", t("Switch course", "Cambiar de curso"))), icon("swap")));
    top.replaceChildren(make("round", "course-switch-top", icon("swap")));
    if (["course-switch", "course-switch-top"].includes(at)) document.getElementById(at).focus({ preventScroll: true });
  }
  // An import goes on without its page. Wherever the learner is, this says how it ends.
  const JOB = "/api/import/job";
  const ask = async body => {
    const r = await fetch(JOB, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(15000) });
    if (!r.ok) throw Error("HTTP " + r.status);
    return (await r.json()).job;
  };
  const jobLink = job => "/portable/index.html?" + (job.update ? "course=" + encodeURIComponent(job.id) + "&view=add" : "view=create") + "&ready=1";
  let watching = false;
  // The page has something to show (style.css, .opening).
  // The dots are the page before its first content, or one that is leaving for another. «Loading» waits less: its answer is usually on its way.
  function opened(main) {
    if (document.documentElement.dataset.missing) return;
    const start = performance.now();
    const look = () => {
      const said = main?.textContent.trim(), limit = said === "…" ? 8000 : said === "Loading…" || said === "Cargando…" ? 600 : 0;
      if (performance.now() - start < limit) setTimeout(look, 16);
      else {
        document.documentElement.classList.remove("opening");
        try { sessionStorage.removeItem("study-retry"); } catch {}
      }
    };
    look();
  }
  async function watch(here = () => false) {
    if (watching) return;
    watching = true;
    const strip = el("div", "job-strip");
    strip.setAttribute("role", "status");
    const dot = el("span", "job-dot"), workingText = el("span", "grow", "");
    const put = (...children) => { strip.replaceChildren(...children); if (!strip.isConnected) document.body.append(strip); };
    try {
      for (let misses = 0; misses < 20;) {
        let job;
        try { job = await ask({}); misses = 0; } catch { misses++; if (!strip.isConnected && misses > 3) return; await new Promise(r => setTimeout(r, 3000)); continue; }
        // The page that prepares courses shows this itself.
        if (!job || here()) return strip.remove();
        if (job.state === "working") {
          const msg = t("Preparing ", "Preparando ") + job.title + t(". You can keep studying.", ". Puedes seguir estudiando.");
          if (workingText.textContent !== msg) workingText.textContent = msg;
          if (!dot.isConnected || strip.children.length !== 2) put(dot, workingText);
          else if (!strip.isConnected) document.body.append(strip);
          await new Promise(r => setTimeout(r, 3000));
          continue;
        }
        const close = el("button", "small", t("Close", "Cerrar"));
        close.type = "button";
        close.onclick = () => { ask({ seen: job.key }).catch(() => {}); strip.remove(); };
        const go = el("a", "job-go", job.state === "done" ? t("See the report", "Ver el informe") : t("See why", "Ver qué ha pasado"));
        go.href = jobLink(job);
        strip.classList.toggle("bad", job.state !== "done");
        put(el("span", "grow", job.title + (job.state === "done" ? t(" is ready to review.", " está listo para revisar.") : t(" could not be prepared.", " no se ha podido preparar."))), go, close);
        return;
      }
      strip.remove();  // No connection: better nothing than an old answer.
    } finally { watching = false; }
  }
  // The look of this device and the menu beside the page, the same for every course.
  // The saved theme is "light", "dark" or "auto" (follow the system).
  const themes = ["light", "dark", "auto"], keep = (key, value) => { try { localStorage.setItem(key, value); } catch {} };
  const saved = key => { try { return localStorage.getItem(key); } catch { return null; } };
  const theme = () => { const x = saved("study-theme") || document.documentElement.dataset.themeChoice; return themes.includes(x) ? x : "dark"; };
  function paintTheme(choice = theme()) {
    const root = document.documentElement;
    root.dataset.themeChoice = choice;
    return root.dataset.theme = choice === "auto" ? matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark" : choice;
  }
  function setTheme(choice) { keep("study-theme", choice); return paintTheme(choice); }
  function syncTheme(choice = theme()) {
    const group = at("btn-theme");
    if (!group) return;
    for (const b of group.querySelectorAll(".choice-opt")) {
      const on = b.id === "btn-theme-" + choice;
      b.classList.toggle("on", on);
      b.setAttribute("aria-checked", String(on));
      b.tabIndex = on ? 0 : -1;
    }
  }
  const wide = () => matchMedia("(min-width: 1100px)").matches, folded = () => document.documentElement.dataset.nav === "icons", at = id => document.getElementById(id);
  function openMenu(open) {
    document.body.classList.toggle("nav-open", open && !wide());
    document.body.classList.toggle("more-open", open && wide());
    at("btn-menu").setAttribute("aria-expanded", String(open));
    // The same button may have been painted on another page.
    for (const b of document.querySelectorAll("#foot [data-view]")) b.dataset.view === document.body.dataset.page ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current");
  }
  function fold(icons, store = true) {
    document.documentElement.dataset.nav = icons ? "icons" : "wide";
    if (store) keep("study-nav", icons ? "icons" : "wide");
    const b = at("btn-side"), name = icons ? t("Show the names", "Mostrar los nombres") : t("Icons only", "Solo iconos");
    b.setAttribute("aria-expanded", String(!icons));
    b.setAttribute("aria-keyshortcuts", "Control+M");
    b.setAttribute("aria-label", b.dataset.tip = name + " (Ctrl+M)");
    b.replaceChildren(icon(icons ? "chevron" : "sidebar"), el("span", "side-collapse-label", name), el("kbd", "nav-key", "Ctrl+M"));
  }
  // Called with every change of language.
  function sideNames() {
    at("side").setAttribute("aria-label", t("Main menu", "Menú principal"));
    at("btn-menu").setAttribute("aria-label", wide() ? t("More: theme, language and account", "Más: tema, idioma y cuenta") : t("Open the menu", "Abrir el menú"));
    at("btn-menu").replaceChildren(icon("menu"), el("span", "menu-word", t("More", "Más")));
    fold(folded(), false);
  }
  function sidebar(repaint) {
    const side = at("side"), tip = el("div", "side-tip"), rowOf = x => x?.closest?.("button, a, summary, .ssh-dot"), hide = () => { tip.hidden = true; };
    document.documentElement.dataset.nav = saved("study-nav") === "icons" ? "icons" : "wide";
    tip.id = "side-tip";
    tip.setAttribute("role", "tooltip");
    tip.hidden = true;
    document.body.append(tip);
    const show = host => {
      if (!host || !wide() || !folded() || host.closest("#foot")) return hide();
      const text = (host.dataset.tip || host.querySelector(".nav-label, .nav-name, .choice-label, .side-title")?.textContent || host.getAttribute("aria-label") || host.title || "").replace(/\s+/g, " ").trim();
      if (!text) return hide();
      const r = host.getBoundingClientRect();
      tip.textContent = text;
      tip.hidden = false;
      tip.style.left = Math.round(r.right + 10) + "px";
      tip.style.top = Math.round(r.top + r.height / 2) + "px";
    };
    side.addEventListener("pointerover", e => show(rowOf(e.target)));
    side.addEventListener("pointerout", e => { if (rowOf(e.target) !== rowOf(e.relatedTarget)) hide(); });
    side.addEventListener("focusin", e => show(rowOf(e.target)));
    side.addEventListener("focusout", hide);
    // On a desk the menu of a course only has the course. The rest opens from the top right.
    const pop = el("div", "more-pop"), home = side.querySelector(".side-foot"), shut = () => openMenu(false), isOpen = () => ["nav-open", "more-open"].some(x => document.body.classList.contains(x));
    pop.id = "more";
    at("btn-menu").after(pop);
    const place = () => { openMenu(false); (wide() ? pop : home).append(at("foot")); at("btn-menu").setAttribute("aria-controls", wide() ? "more" : "side"); sideNames(); refit?.(); };
    place();
    matchMedia("(min-width: 1100px)").addEventListener("change", place);
    addEventListener("resize", () => refit?.());
    document.fonts?.ready.then(() => refit?.());
    document.addEventListener("pointerdown", e => { if (document.body.classList.contains("more-open") && !e.target.closest("#more, #btn-menu")) shut(); });
    for (const x of [pop, at("btn-menu")]) x.addEventListener("focusout", e => { if (document.body.classList.contains("more-open") && e.relatedTarget && !e.relatedTarget.closest("#more, #btn-menu")) shut(); });
    at("btn-menu").onclick = () => openMenu(!isOpen());
    at("btn-side").onclick = () => fold(!folded());
    at("scrim").onclick = () => openMenu(false);
    document.addEventListener("keydown", e => {
      if (e.key === "Escape" && isOpen()) { shut(); at("btn-menu").focus({ preventScroll: true }); }
      const typing = ["INPUT", "TEXTAREA", "SELECT"].includes(e.target.tagName) || e.target.isContentEditable;
      if (!typing && e.ctrlKey && !e.altKey && !e.metaKey && !e.shiftKey && e.key.toLowerCase() === "m" && wide()) { e.preventDefault(); fold(!folded()); }
    });
    addEventListener("storage", e => {
      if (e.key === "study-theme" && themes.includes(e.newValue)) { paintTheme(e.newValue); repaint(); }
      if (e.key === "study-nav" && ["icons", "wide"].includes(e.newValue)) fold(e.newValue === "icons", false);
    });
    matchMedia("(prefers-color-scheme: light)").addEventListener("change", () => { if (theme() === "auto") { paintTheme(); repaint(); } });
    const scrolled = () => document.body.classList.toggle("scrolled", scrollY > 40);
    addEventListener("scroll", scrolled, { passive: true });
    scrolled();
  }
    return {
      theme, setTheme, paintTheme, syncTheme, sidebar, sideNames, openMenu, ask, watch, opened, setup: more => { ctx = { ...ctx, ...more }; }, nav, load, view, links, mount, choose, stage, dock, nums, session, terminal, progress, topics, doors, section, segments, credits, coverCard, streak, target, minutesFor, time, piecesOf, heroSentence, progressKey, forgetCourseStorage,
      gradeLabel, ticks, said, solution, given, points, answerField, reviewField, assess, askGrade, ring, foot, iso, spread, icon, style, el, button, t, photo
    };
})();
