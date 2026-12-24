"use strict";
// The academy: every course at a glance, the visual course switcher and the one menu all courses share.
window.StudyAcademy = (() => {
  const NS = "http://www.w3.org/2000/svg";
  let ctx = { lang: () => "en", leave: async () => {}, brand: () => "Study Lab", catalog: () => ({ courses: [] }) };
  let rows = null, day = "";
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
    const study = t("Study", "Estudio"), practise = t("Practice", "Práctica"), exam = t("Exam", "Examen"), you = t("You", "Tú");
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
      [exam, "exam", "exam", "#ee5f8b", t("Exam simulator", "Simulador de examen"), t("A new exam every time, prepared and graded on your VM.", "Un examen nuevo cada vez, preparado y corregido en tu VM.")],
      [exam, "mock", "mocks", "#ef6060", t("Mock exams", "Simulacros"), t("Timed, with a score at the end.", "Con reloj y nota al final.")],
      [exam, "coverage", "coverage", "#2fbf88", t("Objectives map", "Mapa de objetivos"), t("What each objective has and what it lacks.", "Qué tiene cada objetivo y qué le falta.")],
      [you, "weak", "weak", "#e8a93c", t("Weak points", "Puntos débiles"), t("What was hard, until it is not.", "Lo que cuesta, hasta que deje de costar.")],
      [you, "notes", "notebook", "#c56cf0", t("Notebook", "Cuaderno"), t("Your notes and copies.", "Tus notas y copias.")],
      [you, "sessions", "sessions", "#4f9cf0", t("Sessions", "Sesiones"), t("Your study log.", "Tu registro de estudio.")],
      [you, "settings", "settings", "#95a1b8", t("Settings", "Ajustes"), t("Cover, time, content and export.", "Portada, tiempo, contenido y exportación.")],
      [you, "help", "howto", "#95a1b8", t("How to", "Guía"), t("How it works.", "Cómo funciona.")],
    ];
  }

  // ---- data ----
  const style = c => ({ icon: "SL", color: "#3b6fe0", short: c.title, ...c.appearance, ...read("cover:" + c.id) });
  const url = (c, extra = {}) => (c.native ? "/index.html?" : "/portable/index.html?") + new URLSearchParams({ course: c.id, ...extra });
  // The last figures seen on this device. They keep the academy useful without connection.
  const glance = c => ({ done: 0, total: 0, due: 0, weak: 0, labs: [0, 0], next: null, exam: null, last: null, days: {}, ...c });
  async function load(catalog) {
    day = iso();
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
    const near = c => { const n = c.exam ? gap(day, c.exam) : -1; return n >= 0 && n <= 45 && !finished(c) ? n : 999; };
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
  function stage({ size = "slim", picture, title, sub = "", more = [], back }) {
    step = null;  // Only the front page of the academy turns.
    const node = document.getElementById("stage"), old = [...node.querySelectorAll(":scope > img")].at(-1);
    node.className = "f stage " + size;
    const photo = StudyPhotos.img(picture, { big: size !== "slim", lang: size === "full" ? ctx.lang() : "" });
    // The same photo stays in place, so moving between pages does not blink.
    if (!old || new URL(old.src).pathname !== new URL(photo.src).pathname || old.style.objectPosition !== photo.style.objectPosition) {
      if (old && !StudyFlow.calm()) {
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
    const head = document.getElementById("page-title");
    head.textContent = whole(title);
    head.className = title.length > 44 ? "long vast" : title.length > 16 ? "long" : "";
    const line = document.getElementById("page-sub");
    line.replaceChildren(...[sub].flat().filter(Boolean));
    line.hidden = !line.childNodes.length;
    const extra = document.getElementById("stage-more");
    extra.replaceChildren(...more.filter(Boolean));
    way = back;
    paintHome();
  }
  // Top left: one step back inside a course, or the academy.
  let way = null;
  function paintHome() {
    const node = document.getElementById("top-home");
    if (way) return node.replaceChildren(button("top-back", way.go, icon("back"), way.label));
    if (document.body.dataset.page === "academy") return node.replaceChildren(el("span", "top-brand", ctx.brand()));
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
  let step = null, swiping = false;
  function view(list = rows) {
    const all = sorted(list), first = all[0], w = week(list);
    if (!first) {
      studyPaint("#3b6fe0");
      stage({ size: "full", picture: { id: "library" }, title: t("Your academy is ready", "Tu academia está lista"),
        sub: t("Add notes, books, web pages or videos and turn them into your first course.", "Añade apuntes, libros, webs o vídeos y conviértelos en tu primer curso."),
        more: [plain("btn academy-empty", "/portable/index.html?view=create", t("Create my first course", "Crear mi primer curso"))] });
      const make = "/portable/index.html?view=create";
      const steps = [
        ["folder", t("Gather your material", "Reúne tu material"), t("Notes, PDF, EPUB, saved web pages or subtitles. If you have none, the app looks for free material with you.", "Apuntes, PDF, EPUB, webs guardadas o subtítulos. Si no tienes nada, la app busca contigo material libre.")],
        ["coverage", t("Say what it is for", "Cuenta para qué lo quieres"), t("An exam, work or curiosity, the time you have and what you already know. «I do not know» is a good answer.", "Un examen, el trabajo o curiosidad, el tiempo que tienes y lo que ya sabes. «No lo sé» también vale.")],
        ["reference", t("Read the report", "Lee el informe"), t("What your sources cover, what repeats, what they contradict and what is missing.", "Qué cubren tus fuentes, qué se repite, en qué se contradicen y qué falta.")],
        ["check", t("Review, publish and study", "Revisa, publica y estudia"), t("Nothing enters the course until you approve it. You can add more material later without losing your progress.", "Nada entra en el curso hasta que lo apruebas. Luego puedes añadir más material sin perder el progreso.")]];
      return [el("section", "sec", el("h2", "", t("How a course is made", "Así se crea un curso")),
        el("ol", "pan pas guide", steps.map(([ic, title, text], i) => el("li", "", el("span", "n ic-box", icon(ic)), el("span", "", el("b", "", (i + 1) + ". " + title), el("small", "muted", text)))))),
      el("section", "pan", el("h2", "", t("Would you rather see it first?", "¿Prefieres verlo antes?")),
        el("p", "", t("The app brings a small Linux course of its own. Leave the folder «Example · linux-en» selected and go through the whole path in a few minutes. Its exercises are prepared and corrected on a practice machine if you connect one.", "La app trae un pequeño curso de Linux propio. Deja elegida la carpeta «Ejemplo · linux-es» y recorre el proceso entero en unos minutos. Sus ejercicios se preparan y corrigen en una máquina de prácticas si conectas una.")),
        plain("btn quiet", make, t("Try the example", "Probar con el ejemplo"))),
      el("section", "pan", el("h2", "", t("Did you already have a Study Lab?", "¿Ya tenías un Study Lab?")),
        el("p", "", t("Bring your courses, your progress and your notes from your private copy.", "Trae tus cursos, tu progreso y tus notas desde tu copia privada.")),
        plain("btn quiet", "/portable/index.html?view=backup", t("Recover my copy", "Recuperar mi copia")))];
    }
    // The course in front. The others are one swipe, one dot or one card away.
    const front = all.slice(0, 7), others = el("div", "course-grid" + (all.length > 7 ? " many" : ""));
    let at = Math.max(0, front.findIndex(c => c.id === shown));
    const paint = (side = 0) => {
      const c = front[at];
      shown = c.id;
      studyPaint(style(c).color);
      const go = anchor("btn", c, { start: 1 }, icon("play"), started(c) ? t("Continue", "Seguir") : t("Start", "Empezar"));
      go.id = "go-on";
      const dots = front.length > 1 ? el("div", "dots", front.map((x, i) => {
        const b = button(i === at ? "on" : "", () => turn(i), el("i"));
        b.setAttribute("aria-label", x.title);
        b.setAttribute("aria-pressed", String(i === at));
        return b;
      })) : null;
      if (dots) { dots.setAttribute("role", "group"); dots.setAttribute("aria-label", t("Course", "Curso")); }
      stage({ size: "full", picture: StudyPhotos.cover(c), title: c.title, sub: [sentence(c), target(c) ? el("span", "when", target(c)) : null], more: [go, StudyFlow.pace(() => paint()), dots] });
      step = front.length > 1 ? n => turn(at + n) : null;
      others.replaceChildren(...all.filter(x => x !== c).map(x => card(x)));
      if (side) StudyFlow.slide(document.querySelector("#stage > .w"), side);
    };
    const turn = i => {
      const next = (i + front.length) % front.length, side = i > at ? 1 : -1, held = document.activeElement?.closest?.(".dots");
      if (next === at) return;
      at = next;
      paint(side);
      if (held) document.querySelector(".dots .on")?.focus({ preventScroll: true });
    };
    if (!swiping) { swiping = true; StudyFlow.swipe(document.getElementById("stage"), { left: () => step?.(1), right: () => step?.(-1) }); }
    paint();
    const names = t("Mo Tu We Th Fr Sa Su", "L M X J V S D").split(" "), top = Math.max(30, ...w.bars.map(x => x.minutes));
    // Only the courses in progress count towards the weekly goal.
    const goal = list.filter(c => started(c) && !finished(c)).reduce((n, c) => n + (c.plan?.minutes ? c.plan.minutes * c.plan.days : 0), 0);
    const chart = el("div", "sem", w.bars.map((x, i) => {
      const d = el("div", (x.on ? "on" : "") + (x.date === day ? " now" : ""), el("i"), names[i]);
      d.firstChild.style.height = (x.on ? Math.max(12, Math.round(62 * x.minutes / top)) : 6) + "px";
      d.title = x.date + (x.minutes ? " · " + time(x.minutes) : "");
      return d;
    }));
    chart.setAttribute("role", "img");
    chart.setAttribute("aria-label", t("Days studied this week: ", "Días de estudio esta semana: ") + w.bars.filter(x => x.on).length);
    const due = sorted(list.filter(c => c.due)).slice(0, 5);
    const side = el("section", "sec", el("h2", "", t("Your week", "Tu semana")),
      el("div", "pan week", el("div", "hd", el("strong", "big", time(w.minutes)), goal ? el("span", "muted small", t("goal: ", "meta: ") + time(goal)) : null), chart),
      due.length ? el("div", "pan", el("h2", "", t("Before you forget", "Para no olvidar")), el("div", "pas", due.map(c => anchor("agenda", c, { view: "recall" },
        StudyPhotos.img(StudyPhotos.cover(c), { cls: "n" }),
        el("span", "", el("b", "", many(c.due, t("card", "tarjeta"), t("cards", "tarjetas")) + t(" from ", " de ") + c.title), c.last ? el("small", "muted", t("Studied ", "Estudiado ") + when(c.last)) : null),
        el("span", "t", minutesFor(c.due) + " min"))))) : null);
    return [el("div", all.length > 1 ? "dos" : "dos one", all.length > 1 ? el("section", "sec", el("h2", "", t("Your other courses", "Tus otros cursos")), others) : null, side),
    el("section", "sec", createCard())];
  }
  // Around 25 seconds a card, never more than a quarter of an hour in one sitting.
  const minutesFor = cards => Math.min(15, Math.max(1, Math.round(cards * .4)));
  const streak = () => rows ? week(rows).streak : 0;

  // The courses again, as short links for the side menu.
  const links = (list = rows || []) => sorted(list).map(c => anchor("nav-link nav-course", c, {}, monogram(c), el("span", "nav-name", style(c).short), el("span", "nav-badge", percent(c) + " %")));

  // ---- the switcher ----
  let sheet = null;
  async function choose(catalog, current) {
    if (sheet) return;
    const close = () => sheet?.close();
    const grid = el("div", "course-grid small");
    const x = button("icon-btn", close, icon("close"));
    x.setAttribute("aria-label", t("Close", "Cerrar"));
    const all = plain("btn quiet wide academy-link", "/portable/index.html", icon("academy"), t("See the whole academy", "Ver toda la academia"));
    const title = el("h2", "", t("Switch course", "Cambiar de curso"));
    title.id = "switcher-title";
    sheet = el("dialog", "switcher", el("div", "hd", title, x));
    sheet.id = "switcher";
    sheet.setAttribute("aria-labelledby", "switcher-title");
    const paint = (list, q = "") => {
      const words = q.toLowerCase().trim();
      grid.replaceChildren(...sorted(list).filter(c => (c.title + " " + c.id).toLowerCase().includes(words)).map(c => card(c, { small: true, current: c.id === current })), createCard(true));
    };
    let list = catalog.courses.map(c => glance({ ...(read("study-glance") || {})[c.id], ...c })), q = "";
    if (list.length > 6) {
      const find = el("input", "");
      find.type = "search";
      find.placeholder = t("Find a course", "Buscar un curso");
      find.setAttribute("aria-label", find.placeholder);
      find.oninput = () => paint(list, q = find.value);
      sheet.append(find);
    }
    sheet.append(grid, all);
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
  // steps: {key, icon | picture, photo, title, note, minutes, go}. The first one is in front, with the only big button.
  function session({ steps, changed, more }) {
    const [first, ...rest] = steps, live = StudyFlow.live();
    if (!first) return el("section", "pan up-next", el("h2", "", t("Up to date", "Al día")), el("p", "", t("Nothing pending. Come back tomorrow or look around the course.", "Nada pendiente. Vuelve mañana o date una vuelta por el curso.")), more);
    const start = button("btn", () => StudyFlow.start(first), icon("play"), live ? t("Continue", "Seguir") : t("Start", "Empezar"));
    start.id = "session-start";
    // One card per step. They pass by with the finger and each one can be the first.
    const cards = steps.map((x, i) => {
      const b = i ? button("btn quiet", () => StudyFlow.start(x), t("Start here", "Empezar por aquí")) : start;
      if (i) b.setAttribute("aria-label", t("Start here", "Empezar por aquí") + ": " + x.title);
      return photo(el("li", "deck-card" + (i ? "" : " first"), el("div", "", el("span", "lead-note", [x.note, x.minutes ? x.minutes + " min" : ""].filter(Boolean).join(" · ")), el("h2", "", x.title), b)), x.photo || x.picture, { big: true });
    });
    const deck = el("ol", "deck" + (rest.length ? "" : " only"), cards), at = el("span", "deck-dots", steps.map(() => el("i")));
    at.setAttribute("aria-hidden", "true");
    // The finger does it on a phone. A mouse needs something to press.
    const turn = (n, name, cls) => { const b = button("deck-turn " + cls, () => deck.scrollBy({ left: n * cards[1].offsetWidth, behavior: StudyFlow.calm() ? "auto" : "smooth" }), icon("chevron")); b.setAttribute("aria-label", name); return b; };
    const mark = () => { const n = deck.scrollLeft + deck.clientWidth >= deck.scrollWidth - 4 && deck.scrollLeft > 4 ? cards.length - 1 : Math.max(0, cards.findIndex(c => c.offsetLeft - deck.offsetLeft + c.offsetWidth / 2 > deck.scrollLeft)); [...at.children].forEach((x, i) => x.classList.toggle("on", i === n)); };
    deck.onscroll = mark;
    // On a wide screen everything may fit, and then there is nothing to turn.
    new ResizeObserver(() => at.parentElement?.classList.toggle("hidden", deck.scrollWidth <= deck.clientWidth + 1)).observe(deck);
    at.firstChild?.classList.add("on");
    return el("section", "up-next", deck, rest.length ? el("div", "deck-at", turn(-1, t("Previous card", "Tarjeta anterior"), "prev"), at, turn(1, t("Next card", "Tarjeta siguiente"), "next")) : null, StudyFlow.pace(changed), more);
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
      const b = button("", x.go, el("span", "", x.title), el("b", "", x.value + " %"), bar(x.value, x.value > 75 ? "good" : x.value > 40 ? "fair" : "low"));
      return b;
    })), more);
  // rows: {title, note, value, picture, go, now}
  const topics = list => el("div", "tem", list.map(x => photo(button("te" + (x.value >= 100 ? " done" : "") + (x.now ? " now" : "") + (x.value || x.now ? "" : " idle"), x.go,
    el("span", "te-text", el("b", "", x.title), el("span", "", x.note), bar(x.value))), x.picture)));
  // rows: {title, note, picture, go}
  const doors = list => el("div", "pra", list.map(x => {
    const b = photo(button("pr", x.go, el("span", "", el("b", "", x.title), el("span", "", x.note))), x.picture);
    if (x.key) b.dataset.door = x.key;
    return b;
  }));
  const section = (title, ...children) => el("section", "sec", el("h2", "", title), ...children);

  // Language, theme and sign out, at the foot of the menu.
  function foot(node, { language, setLanguage, theme, setTheme, id = "study-language", extra }) {
    const pick = el("select", ""), dark = button("", () => setTheme(theme === "dark" ? "light" : "dark"), theme === "dark" ? t("Light", "Claro") : t("Dark", "Oscuro")), out = button("", null, t("Sign out", "Salir"));
    pick.id = id;
    pick.setAttribute("aria-label", t("Language", "Idioma"));
    for (const x of ["en", "es"]) pick.add(new Option(x.toUpperCase(), x));
    pick.value = language;
    pick.onchange = () => setLanguage(pick.value);
    dark.id = "btn-theme";
    dark.setAttribute("aria-label", t("Toggle theme", "Cambiar tema"));
    out.onclick = async () => {
      try {
        await Promise.resolve(ctx.leave()).catch(() => {});
        const r = await fetch("/api/logout", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
        if (!r.ok) throw Error();
        try { localStorage.removeItem("study-glance"); } catch {}
        // The session is already closed: a failed cleanup must not leave this page open.
        try { await StudyPWA.clear(); } catch {}
        location.replace("/login.html");
      } catch { alert(t("Could not sign out. Check your connection.", "No se pudo cerrar la sesión. Comprueba la conexión.")); }
    };
    node.replaceChildren(...[extra, el("div", "row", pick, dark, out), ctx.catalog().offline ? null : plain("credits-link", "/portable/index.html?view=backup", t("Private copy", "Copia privada")), plain("credits-link", "/portable/index.html?view=credits", t("Credits", "Créditos"))].filter(Boolean));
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
      area.replaceChildren(...[shot, el("p", "muted small", t("Tap the part of the photo you want to keep in view.", "Toca la parte de la foto que quieras que se vea.")),
        el("div", "row", button("btn", () => file.click(), t("Upload a picture", "Subir una imagen")), button("", () => send({}), t("Automatic", "Automática"))), file,
        j.pictures.length ? el("div", "stack", el("h3", "", t("From your material", "De tu material")), el("div", "covers", j.pictures.map((x, i) => option({ file: x }, chosen.file === x, t("Picture ", "Imagen ") + (i + 1), { file: x })))) : null,
        el("details", "card", el("summary", "", t("Photos of the app", "Fotos de la app")), el("div", "covers", Object.entries(StudyPhotos.list).map(([k, x]) => option({ id: k }, now.id === k, x[ctx.lang() === "es" ? 2 : 1], { photo: k }))))].filter(Boolean));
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
  function mount({ catalog, current, bar: side, top }) {
    const c = catalog.courses.find(x => x.id === current);
    paintHome();
    if (!c) return side.replaceChildren(), top.replaceChildren();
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
    side.replaceChildren(make("course-now", "course-switch", monogram(c), el("span", "grow", el("span", "side-title", s.short), el("span", "side-sub", t("Switch course", "Cambiar de curso"))), icon("swap")));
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
  async function watch(here = () => false) {
    if (watching) return;
    watching = true;
    const strip = el("div", "job-strip");
    strip.setAttribute("role", "status");
    const put = (...children) => { strip.replaceChildren(...children); if (!strip.isConnected) document.body.append(strip); };
    try {
      for (let misses = 0; misses < 20;) {
        let job;
        try { job = await ask({}); misses = 0; } catch { misses++; if (!strip.isConnected && misses > 3) return; await new Promise(r => setTimeout(r, 3000)); continue; }
        // The page that prepares courses shows this itself.
        if (!job || here()) return strip.remove();
        if (job.state === "working") {
          put(el("span", "job-dot"), el("span", "grow", t("Preparing ", "Preparando ") + job.title + t(". You can keep studying.", ". Puedes seguir estudiando.")));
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
  return { ask, watch, setup: more => { ctx = { ...ctx, ...more }; }, nav, load, view, links, mount, choose, stage, dock, nums, session, terminal, progress, topics, doors, section, segments, credits, coverCard, streak, target, minutesFor, time,
    ring, foot, iso, spread, icon, style, el, button, t, photo };
})();
