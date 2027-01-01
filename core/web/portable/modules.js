"use strict";
// Course path, practice, target and merge review. Each view hides itself when a course has nothing for it.
window.StudyModules = ctx => {
  const { el, icon, btn, box, row, p, info, detail, select, input, t, excerpt, copyBox, kicker } = ctx;
  const ui = { unit: "", tab: "theory", sideLab: "", kind: "", script: {}, output: {}, result: {}, fault: {}, target: null, open: new Set(), paper: new Set(), draft: {}, scope: "pending", text: {} };
  const turns = {}, running = new Set();
  let env = null, chKey = null;

  const KIND = {
    exercise: () => t("Exercise", "Ejercicio"), incident: () => t("Incident", "Incidente"), project: () => t("Project", "Proyecto"),
  };
  const LEVEL = [null, () => t("Basic", "Básico"), () => t("Intermediate", "Intermedio"), () => t("Advanced", "Avanzado")];
  const LEVEL_CLASS = [null, "d-easy", "d-medium", "d-hard"];
  const CAPS = {
    files: () => t("Files", "Ficheros"), network: () => t("Ports", "Puertos"), http: () => t("HTTP requests", "Peticiones HTTP"),
    systemd: () => "systemd", docker: () => "Docker", kubernetes: () => "Kubernetes", root: () => t("Administrator", "Administrador"),
    reboot: () => t("Reboot", "Reinicio"),
    fortios: () => "FortiGate", panos: () => "PAN-OS", opnsense: () => "OPNsense", checkpoint: () => "Check Point",
    "cisco-ios": () => "Cisco IOS", "cisco-nxos": () => "Cisco NX-OS", junos: () => "Junos", "arista-eos": () => "Arista EOS",
    mikrotik: () => "MikroTik", vyos: () => "VyOS", srlinux: () => "SR Linux", "aruba-cx": () => "Aruba CX",
    comware: () => "Comware", "huawei-vrp": () => "Huawei VRP", "dell-os10": () => "Dell OS10",
    windows: () => "Windows", postgresql: () => "PostgreSQL", mysql: () => "MySQL", mssql: () => "SQL Server",
    oracle: () => "Oracle", mongodb: () => "MongoDB", redis: () => "Redis", frr: () => "FRRouting",
    aws: () => "AWS", azure: () => "Azure", gcloud: () => "Google Cloud",
    git: () => "Git", helm: () => "Helm", tofu: () => "OpenTofu", storage: () => t("Storage", "Almacenamiento"),
    python: () => "Python", node: () => "Node.js", go: () => "Go", c: () => "C", java: () => "Java", julia: () => "Julia",
  };
  // Checkboxes of a Linux machine. Equipment (FortiGate, Cisco, …) is connected, not ticked.
  function linuxCaps() {
    if (!env) return [];
    if (env.machineCaps) return env.machineCaps;
    if (env.remedy) return env.caps.filter(k => env.remedy[k]?.do !== "connect");
    return env.caps;
  }
  const GAP = {
    theory: () => t("explanation", "explicación"), example: () => t("example", "ejemplo"),
    practice: () => t("practice", "práctica"), assessment: () => t("way to check it", "forma de comprobarlo"),
  };
  const SOURCE_KIND = {
    official: () => t("Official documentation", "Documentación oficial"), book: () => t("Book", "Libro"), course: () => t("Course", "Curso"),
    notes: () => t("Personal notes", "Apuntes"), community: () => t("Forum / community", "Foro / comunidad"), unknown: () => t("Not specified", "Sin indicar"),
  };
  const stage = window.StudyAcademy.stage;
  const many = (n, en, es) => n + " " + t(...[en, es].map(x => x.split("|")[+n === 1 ? 0 : 1] ?? x));
  const pill = (text, cls = "") => el("span", "pill " + cls, text);
  const units = () => ctx.course().units || [];
  // Same order as the chapters, easier first.
  const plan = () => ctx.meta()?.plan, sees = k => StudySurvey.wanted(plan()).includes(k);
  const labs = () => {
    if (!sees("exercises")) return [];
    const at = new Map(units().map((u, i) => [u.id, i]));
    return [...ctx.course().labs || []].sort((a, b) => (at.get(a.unit) ?? 999) - (at.get(b.unit) ?? 999) || a.level - b.level);
  };
  // Folds inside a repainted page stay as the reader left them.
  function keep(key, d) {
    d.dataset.keep = "mod:" + key;
    d.dataset.stillSkipOpen = "1";
    d.open = ui.open.has(key);
    d.addEventListener("toggle", () => ui.open[d.open ? "add" : "delete"](key));
    return d;
  }
  const sourceName = key => ctx.course().sources?.[key]?.title || key;
  const saved = id => ctx.state().units[id];
  const labState = id => ctx.state().labs[id] || {};

  // Short text with paragraphs, lists, links, code and **bold**. Never interpreted as HTML.
  function rich(text) {
    const inline = line => line.split(/(`[^`\n]+`|\*\*[^*\n]+\*\*|\[[^\]\n]+\]\(https?:\/\/[^\s)]+\))/).filter(Boolean).map(part =>
      part.length > 2 && part[0] === "`" ? el("code", "", part.slice(1, -1)) :
      part.length > 4 && part.startsWith("**") ? el("strong", "", part.slice(2, -2)) :
      /^\[[^\]]+\]\(https?:/.test(part) ? link(part) : part);
    const link = part => {
      const [, name, url] = part.match(/^\[([^\]]+)\]\((.+)\)$/), a = el("a", "", name);
      a.href = url; a.target = "_blank"; a.rel = "noopener noreferrer";
      return a;
    };
    const blocks = window.StudyAI.fences(text).flatMap(x => x.code ? [{ code: x.text }] : x.text.split(/\n{2,}/).filter(y => y.trim()).map(y => y.replace(/^\n|\n$/g, "")));
    return el("div", "rich", blocks.flatMap(block => {
      if (block.code !== undefined) return [copyBox(block.code)];
      // A list may follow its introduction without an empty line.
      const runs = [], item = l => /^\s*[-*] /.test(l);
      for (const l of block.split("\n")) {
        if (runs.length && item(runs.at(-1)[0]) === item(l)) runs.at(-1).push(l); else runs.push([l]);
      }
      return runs.map(lines => item(lines[0]) ? el("ul", "", lines.map(l => el("li", "", inline(l.replace(/^\s*[-*] /, ""))))) :
        el("p", "", lines.flatMap((l, i) => i ? [el("br"), ...inline(l)] : inline(l))));
    }));
  }

  function done(u) {
    const mark = saved(u.id);
    if (mark) return mark.rev > 0;
    // Lessons completed before units existed still count.
    const own = new Set(u.chunks || []);
    const lessons = ctx.course().lessons.filter(l => own.has(l.sources?.[0]));
    return !!lessons.length && lessons.every(l => ctx.state().read[ctx.lessonKey(l)]);
  }
  const updated = u => done(u) && saved(u.id) && saved(u.id).rev < u.rev;
  const nextUnit = (seen = []) => { const list = units().filter(u => !seen.includes("chapter:" + u.id)); return list.find(u => !done(u)) || list.find(updated); };
  // Practice that is still open, better if it belongs to what was read a moment ago.
  function nextLab(seen, minutes) {
    const list = labs().filter(l => !labState(l.id).done && !seen.includes("lab:" + l.id) && l.minutes <= minutes);
    return list.find(l => seen.slice(-3).includes("chapter:" + l.unit)) || list[0];
  }

  // ---- topics and chapters ----
  // Chapters grouped by what they are about, when their titles make it clear.
  let grouped = null;
  function themes() {
    const list = units();
    if (grouped?.list !== list) grouped = { list, value: StudyPhotos.topics(list, ctx.meta()) };
    return grouped.value;
  }
  const themeOf = u => themes()?.find(x => x.units.includes(u));
  const photo = u => themeOf(u)?.photo || ctx.cover();
  const name = x => t(x.en, x.es);
  function themeCard(x) {
    const count = x.units.filter(done).length, now = x.units.includes(nextUnit());
    return { title: name(x), picture: x.photo, value: Math.round(100 * count / x.units.length), now, go: () => openTheme(x),
      note: count === x.units.length ? t("Done", "Hecho") : (now ? t("Next, ", "Ahora, ") : "") + (count ? count + t(" of ", " de ") + x.units.length : many(x.units.length, "chapter|chapters", "capítulo|capítulos")) };
  }
  function openTheme(x) {
    if (x.units.length === 1) return ctx.show("path", x.units[0].id);
    ctx.show("path", "");
    document.getElementById("topic-" + x.id)?.scrollIntoView({ block: "start" });
  }
  function unitMeta(u) {
    const mine = labs().filter(l => l.unit === u.id), count = k => mine.filter(l => l.kind === k).length;
    const parts = [
      u.examples.length ? many(u.examples.length, "example|examples", "ejemplo|ejemplos") : "",
      u.alternatives.length ? many(u.alternatives.length, "alternative|alternatives", "alternativa|alternativas") : "",
      count("exercise") ? KIND.exercise() : "",
      count("incident") ? KIND.incident() : "",
      count("project") ? KIND.project() : "",
    ].filter(Boolean);
    return parts.join(" · ");
  }
  function chapterRow(u) {
    const at = units().indexOf(u), fresh = updated(u), ok = done(u) && !fresh, isNext = u === nextUnit(), seen = !ok && !fresh && !!ctx.state().read?.["seen:" + u.id];
    const meta = unitMeta(u);
    const noteRow = (fresh || meta)
      ? el("span", "ch-meta",
          fresh ? pill(t("Updated since you read it", "Actualizado desde que lo leíste"), "warn") : null,
          meta ? el("span", "ch-meta-txt", meta) : null)
      : null;
    const b = el("button", "chapter unit-tile" + (ok ? " done" : fresh ? " warn" : "") + (isNext ? " now" : "") + (seen ? " seen" : ""),
      el("span", "n", fresh ? "!" : ok ? "✓" : String(at + 1)),
      el("span", "ch-body", el("b", "", u.title), noteRow),
      el("span", "ch-end", seen ? pill(t("Viewed", "Visto"), "quiet") : null, isNext ? pill(t("Next", "Siguiente"), "accent") : null, u.minutes ? el("span", "t", StudyAcademy.time(u.minutes)) : null, el("span", "ch-arrow", icon("chevron"))));
    b.type = "button";
    b.onclick = () => ctx.show("path", u.id);
    if (ok) b.setAttribute("aria-label", u.title + " · " + t("done", "hecho"));
    return b;
  }
  function settingsLink() {
    const b = btn(t("Course settings", "Ajustes del curso"), () => ctx.show("settings"));
    b.className = "btn stage-ghost chapter-settings";
    b.prepend(icon("settings"));
    return b;
  }
  function path(id, shell) {
    if (id !== undefined) { ui.unit = id; ui.tab = "first"; ui.sideLab = ""; }
    const u = units().find(x => x.id === ui.unit);
    if (u) return unitView(u, shell);
    const all = units(), count = all.filter(done).length, next = nextUnit(), groups = themes();
    const go = next ? btn("", () => ctx.openChapterTransition ? ctx.openChapterTransition(next.id, null) : ctx.show("path", next.id), true, { id: "next-chapter" }) : null;
    if (go) { go.className = "btn"; go.append(icon("play"), count ? t("Continue", "Seguir") : t("Start", "Empezar")); }
    const litWord = all.length === 1 ? t("chapter lit", "capítulo encendido") : t("chapters lit", "capítulos encendidos");
    const subText = count === all.length
      ? t("Every chapter is lit.", "Todos los capítulos encendidos.")
      : `${count} ${t("of", "de")} ${all.length} ${litWord}` + (next ? t(" · next “", " · sigue «") + next.title + (t("”", "»")) : "");
    stage({
      size: "mid",
      picture: ctx.cover(),
      living: ctx.coursePieces ? {
        photo: ctx.cover(),
        color: window.StudyAcademy?.style(ctx.meta() || { title: ctx.course().title }).color,
        title: ctx.course().title,
        pieces: ctx.coursePieces(),
        current: next?.id,
        lang: ctx.lang ? ctx.lang() : "es",
      } : null,
      livingOverlay: true,
      title: t("Topics", "Temas"),
      more: [go, sees("summary") ? btn(t("Download notes", "Descargar apuntes"), () => ctx.saveNotes(), false, { id: "save-notes" }) : null, settingsLink()],
      sub: [subText],
    });
    if (!groups) return ctx.view.append(el("div", "chapters", all.map(chapterRow)));
    const jump = el("nav", "topic-jump", groups.map(x => {
      const n = x.units.filter(done).length, isNow = x.units.includes(next), isDone = n === x.units.length;
      const b = el("button", "tj-btn" + (isDone ? " done" : isNow ? " now" : ""), icon(isDone ? "check" : StudyTopicIcon(name(x), "chapters")), el("span", "", name(x)), el("span", "tj-count", n + "/" + x.units.length));
      b.type = "button";
      b.onclick = () => document.getElementById("topic-" + x.id)?.scrollIntoView({ behavior: StudyFlow.calm() ? "auto" : "smooth", block: "start" });
      return b;
    }));
    jump.setAttribute("aria-label", t("Jump to topic", "Ir al tema"));
    ctx.view.append(jump, el("div", "topics-list", groups.map(x => {
      const n = x.units.filter(done).length, head = el("div", "f theme-photo", el("div", "", el("h2", "", name(x)), el("p", "", n + t(" of ", " de ") + many(x.units.length, "chapter|chapters", "capítulo|capítulos"))));
      head.prepend(StudyPhotos.img(x.photo));
      const box = el("section", "theme" + (x.units.length === 1 ? " single" : x.units.length === 2 ? " few" : ""), head,
        x.units.length > 1 ? StudyAcademy.segments(x.units.map(u => ({ title: u.title, done: done(u) && !updated(u), warn: updated(u), now: u === next, go: () => ctx.show("path", u.id) }))) : null,
        el("div", "chapters", x.units.map(chapterRow)));
      box.id = "topic-" + x.id;
      return box;
    })));
  }
  function unitPills(u) {
    const mine = labs().filter(l => l.unit === u.id), count = k => mine.filter(l => l.kind === k).length;
    return [updated(u) ? pill(t("Updated since you read it", "Actualizado desde que lo leíste"), "warn") : null,
      u.examples.length ? pill(many(u.examples.length, "example|examples", "ejemplo|ejemplos")) : null,
      u.alternatives.length ? pill(many(u.alternatives.length, "alternative|alternatives", "alternativa|alternativas")) : null,
      count("exercise") ? pill(KIND.exercise()) : null, count("incident") ? pill(KIND.incident(), "warn") : null,
      count("project") ? pill(KIND.project(), "info") : null];
  }
  function buildChapterIndex(all, current) {
    const doneCount = all.filter(done).length, pctDone = all.length ? Math.round(100 * doneCount / all.length) : 0;
    const groups = themes();
    const item = x => {
      const i = all.indexOf(x), fresh = updated(x), ok = done(x) && !fresh, cur = x === current;
      const b = el("button", "ch-idx-item" + (ok ? " done" : fresh ? " warn" : "") + (cur ? " now" : ""),
        el("span", "ch-idx-n", fresh ? "!" : ok ? "✓" : String(i + 1)),
        el("span", "ch-idx-t", x.title));
      b.type = "button";
      b.dataset.unit = x.id;
      if (cur) b.setAttribute("aria-current", "page");
      b.onclick = () => {
        if (b.hasAttribute("aria-current")) {
          const menu = b.closest("details");
          if (menu) menu.open = false;
          return;
        }
        ctx.show("path", x.id);
      };
      return b;
    };
    const bar = el("span", "bar", el("i"));
    bar.firstChild.style.width = pctDone + "%";
    const body = el("div", "ch-idx-body", groups ? groups.map(g => el("div", "ch-idx-group", el("div", "ch-idx-gname", name(g)), g.units.map(item))) : all.map(item));
    return el("div", "ch-idx-inner",
      el("div", "ch-idx-head", el("strong", "", t("Course index", "Índice del curso")), el("span", "muted small", doneCount + "/" + all.length)),
      bar, body);
  }
  function unitView(u, shell) {
    if (ctx.state().read && !ctx.state().read["seen:" + u.id]) {
      ctx.state().read["seen:" + u.id] = true;
      ctx.save(false);
    }
    const all = units(), at = all.indexOf(u), group = themeOf(u), mine = k => labs().filter(l => l.unit === u.id && l.kind === k), exam = ctx.meta()?.plan?.goal === "exam";
    const prev = all[at - 1], after = all[at + 1];
    stage({ size: "mid", picture: photo(u), vtClass: "stage-vt-chapter", title: u.title, back: { label: t("Topics", "Temas"), go: () => window.StudyLiving ? window.StudyLiving.transition(() => ctx.show("path", "")) : ctx.show("path", "") },
      sub: [[group ? name(group) : "", (group ? t("chapter ", "capítulo ") : t("Chapter ", "Capítulo ")) + (at + 1) + t(" of ", " de ") + all.length, u.minutes ? StudyAcademy.time(u.minutes) : "",
        done(u) && !updated(u) ? t("Complete", "Completado") : updated(u) ? "" : t("Viewed", "Visto"),
        updated(u) ? t("Updated since you read it", "Actualizado desde que lo leíste") : "",
        u.required ? (exam ? t("On the exam", "Entra en el examen") : t("Essential", "Imprescindible")) : ""].filter(Boolean).join(" · ")],
      more: [settingsLink()] });
    const before = (u.prereqs || []).map(id => all.find(x => x.id === id)).filter(Boolean);
    const prereqs = before.length ? el("div", "chip-row ch-prereqs", info(t("It helps to know", "Conviene saber antes")), before.map(x => {
      const b = btn(x.title, () => ctx.show("path", x.id));
      b.className = "fchip";
      return b;
    })) : null;
    const tabs = [["theory", t("Explanation", "Explicación")],
      sees("examples") && u.examples.length + u.alternatives.length ? ["examples", t("Examples", "Ejemplos") + " · " + (u.examples.length + u.alternatives.length)] : null,
      sees("videos") && u.talks?.length ? ["talks", t("Class", "Clase")] : null,
      sees("exercises") && mine("exercise").length ? ["exercise", t("Practice", "Práctica") + " · " + mine("exercise").length] : null,
      sees("exercises") && mine("incident").length ? ["incident", KIND.incident()] : null, sees("exercises") && mine("project").length ? ["project", KIND.project()] : null,
      u.matrix.length ? ["sources", t("Sources", "Fuentes") + " · " + u.matrix.length] : null].filter(Boolean);
    const lead = { examples: "examples", videos: "talks", exercises: "exercise" }[plan()?.main];
    if (ui.tab === "first") ui.tab = lead || "theory";
    if (!tabs.some(x => x[0] === ui.tab)) ui.tab = "theory";
    // What the learner wants first goes first, also for whoever goes along the tabs.
    if (tabs.some(x => x[0] === lead)) tabs.unshift(tabs.splice(tabs.findIndex(x => x[0] === lead), 1)[0]);
    const openQuestionsDialog = () => {
      const dlg = el("dialog", "ch-q-dialog");
      dlg.setAttribute("aria-labelledby", "ch-q-dialog-title");
      const xBtn = el("button", "icon-btn", icon("close"));
      xBtn.type = "button";
      xBtn.setAttribute("aria-label", t("Close", "Cerrar"));
      xBtn.onclick = () => dlg.close();
      const cancelBtn = btn(t("Close", "Cerrar"), () => dlg.close(), false);
      let cancelled = false;
      const goBtn = btn(t("Open question creator", "Abrir creador de preguntas"), async () => {
        goBtn.disabled = true;
        try {
          await ctx.revise("cards", u.id, () => cancelled);
        } finally {
          if (dlg.open) dlg.close();
        }
      }, true);
      const heading = el("h2", "", t("Create questions", "Crear preguntas"));
      heading.id = "ch-q-dialog-title";
      dlg.append(
        el("div", "row space", heading, xBtn),
        p(t("Generate new flashcards and review questions for this chapter.", "Genera nuevas fichas y preguntas de repaso para este capítulo.")),
        el("p", "muted small", u.title),
        row(goBtn, cancelBtn),
      );
      dlg.addEventListener("click", e => { if (e.target === dlg) dlg.close(); });
      dlg.addEventListener("close", () => { cancelled = true; dlg.remove(); });
      document.body.append(dlg);
      dlg.showModal();
    };
    const area = el("div", "lee"), row1 = el("div", "", [
      ...tabs.map(([k, label]) => {
        const b = btn(label, () => {
          ui.tab = k;
          paint();
          b.scrollIntoView?.({ behavior: window.StudyFlow?.calm?.() ? "auto" : "smooth", block: "nearest", inline: "nearest" });
          const top = area.getBoundingClientRect().top - bar.offsetHeight + scrollY - (innerWidth < 900 ? 0 : 68);
          if (scrollY > top) scrollTo(0, top);
        });
        b.dataset.tab = k;
        return b;
      }),
      sees("tests") && !ctx.offline() ? Object.assign(btn(t("Create questions", "Crear preguntas"), openQuestionsDialog), { className: "tab-action" }) : null,
    ].filter(Boolean)), bar = el("div", "tab seg-tabs", row1);
    const syncTabs = () => {
      const max = row1.scrollWidth - row1.clientWidth;
      bar.classList.toggle("can-left", max > 4 && row1.scrollLeft > 4);
      bar.classList.toggle("can-right", max > 4 && row1.scrollLeft < max - 4);
    };
    row1.addEventListener("scroll", syncTabs, { passive: true });
    // It goes away with the bar. A listener on the window would stay.
    if (window.ResizeObserver) new ResizeObserver(syncTabs).observe(row1);
    requestAnimationFrame(() => { if (bar.isConnected) syncTabs(); });
    document.fonts?.ready?.then(() => { if (bar.isConnected) syncTabs(); });
    function paint() {
      const render = () => {
        for (const b of row1.children) {
          if (!b.dataset.tab) continue;
          b.classList.toggle("on", b.dataset.tab === ui.tab);
          b.setAttribute("aria-pressed", String(b.dataset.tab === ui.tab));
        }
        const main = el("div", "stack lec", ({ theory: () => theoryTab(u), examples: () => examplesTab(u), talks: () => talksTab(u), sources: () => [matrix(u)] }[ui.tab] ||
          (() => mine(ui.tab).map(l => labCard(l, mine(ui.tab).length < 3))))());
        const aside = ui.tab === "theory" ? sideOf(u, mine, paint) : null;
        area.classList.toggle("two", !!aside);
        return [main, aside].filter(Boolean);
      };
      if (area.children.length && window.StudyFlow?.still) window.StudyFlow.still(area, render);
      else area.replaceChildren(...render());
      requestAnimationFrame(() => { if (bar.isConnected) syncTabs(); });
    }
    paint();
    if (!env) loadEnv().then(x => { if (x && area.isConnected) paint(); });
    const actions = row(
      btn(done(u) && !updated(u) ? t("Mark as pending", "Marcar pendiente") : t("Mark complete", "Completar"), () => {
        const nextRev = done(u) && !updated(u) ? 0 : u.rev;
        const now = Date.now();
        ctx.state().units[u.id] = { rev: nextRev, at: now };
        if (nextRev > 0 && Array.isArray(ctx.state().sessions)) {
          const today = StudyAcademy.iso(new Date(now));
          const already = ctx.state().sessions.some(x => x.date === today && x.kind === "chapter" && (x.unit ? x.unit === u.id : x.what === u.title));
          if (!already) ctx.state().sessions.push({ id: now.toString(36), date: today, minutes: 0, what: u.title, kind: "chapter", unit: u.id });
        }
        ctx.save();
        if (!done(u)) return ctx.show("path", u.id);
        const count = all.filter(done).length, whole = count === all.length;
        StudyFlow.cheer(whole ? t("Every chapter is complete", "Has completado todos los capítulos") : t("Chapter complete", "Capítulo completado"), whole ? ctx.meta()?.title || "" : count + t(" of ", " de ") + all.length, whole);
        if (StudyFlow.live()) StudyFlow.forward(); else ctx.show("path", after ? after.id : u.id);
      }, true, { id: "unit-done" }),
      ctx.tutor(u.title),
      btn(t("Save to notebook", "Guardar en el cuaderno"), () => ctx.jot(u.title + "\n" + u.theory.text.slice(0, 400))));
    const between = (prev || after) ? el("nav", "between ch-between",
      prev ? btn("", () => ctx.show("path", prev.id)) : el("span", ""),
      after ? Object.assign(btn("", () => ctx.show("path", after.id)), { className: "next" }) : el("span", "")) : null;
    if (between) {
      if (prev) between.children[0].append(el("small", "muted", "← " + t("Previous", "Anterior")), el("b", "", prev.title));
      if (after) between.children[1].append(el("small", "muted", t("Next", "Siguiente") + " →"), el("b", "", after.title));
      between.setAttribute("aria-label", t("Chapter navigation", "Navegación de capítulos"));
    }
    const foot = el("div", "ch-foot", actions, between, (prev || after) ? el("p", "muted small keys-hint ch-keys", t("Shortcuts: ", "Atajos: "), el("kbd", "", "←"), " / ", el("kbd", "", "→"), " " + t("to move between chapters", "para cambiar de capítulo")) : null);
    const label = t("Course index", "Índice del curso") + " · " + (at + 1) + "/" + all.length;
    const content = el("div","chapter-content",prereqs,bar,area,foot);
    if (shell) {
      const mobile = shell.querySelector(".ch-index-mobile");
      const wasOpen = mobile.open;
      mobile.open = false;
      const summary = mobile.querySelector("summary");
      summary.textContent = label;
      if (wasOpen) summary.focus({preventScroll:true});
      const count = all.filter(done).length;
      const byId = new Map(all.map((unit,i)=>[String(unit.id),{unit,i}]));
      for (const index of shell.querySelectorAll(".ch-idx-inner")) {
        const buttons = [...index.querySelectorAll(".ch-idx-item")];
        if (buttons.length !== all.length || buttons.some(b => !byId.has(b.dataset.unit))) {
          index.replaceWith(buildChapterIndex(all,u));
          continue;
        }
        index.querySelector(".ch-idx-head span").textContent = count+"/"+all.length;
        index.querySelector(".bar i").style.width = Math.round(count*100/all.length)+"%";
        for (const button of buttons) {
          const {unit,i} = byId.get(button.dataset.unit);
          const fresh = updated(unit), ok = done(unit) && !fresh;
          button.classList.toggle("now",unit===u);
          button.classList.toggle("done",ok);
          button.classList.toggle("warn",fresh);
          if (unit===u) button.setAttribute("aria-current","page");
          else button.removeAttribute("aria-current");
          const number = button.firstChild, text = fresh ? "!" : ok ? "✓" : String(i+1);
          if (number.textContent!==text) number.textContent=text;
        }
      }
      shell.querySelector(".chapter-content").replaceWith(content);
      const rail = shell.querySelector(".ch-index-rail"), current = rail.querySelector(".now");
      if (current && rail.clientHeight) {
        const rect = current.getBoundingClientRect(), bounds = rail.getBoundingClientRect();
        rail.scrollTop += Math.min(0,rect.top-bounds.top)+Math.max(0,rect.bottom-bounds.bottom);
      }
    } else {
      const rail = el("aside", "pan ch-index-rail", buildChapterIndex(all, u));
      const mobile = el("details", "card ch-index-mobile", el("summary", "", label), buildChapterIndex(all, u));
      mobile.addEventListener("toggle", () => {
        if (mobile.open) mobile.querySelector(".now")?.scrollIntoView({block:"nearest"});
      });
      ctx.view.append(el("div", "ch-shell", rail, el("div", "ch-main", mobile, content)));
    }
    if (chKey) document.removeEventListener("keydown", chKey);
    chKey = e => {
      if (!area.isConnected || ctx.page() !== "path") return document.removeEventListener("keydown", chKey);
      // Alt with an arrow is the way back of the browser. Alone, and with nothing else in use, it turns the page.
      const rail = e.target.closest?.(".ch-index-rail");
      if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey || (!rail && e.target !== document.body) || document.body.classList.contains("session-on")) return;
      const target = e.key === "ArrowLeft" ? prev : e.key === "ArrowRight" ? after : null;
      if (!target) return;
      e.preventDefault();
      ctx.show("path", target.id);
      rail?.querySelector(".now")?.focus({preventScroll:true});
    };
    document.addEventListener("keydown", chKey);
  }
  // The examples of the chapter beside its text. A word that is in both lights up in both, with what the chapter says of it.
  function bench(u) {
    const list = [...u.examples, ...u.alternatives].filter(e => e.code);
    if (!list.length) return null;
    const node = el("section", "pb"), say = el("p", "pb-say"), now = el("p", "pb-now"), code = el("div", "pb-code"), head = el("div", "pb-head"), rack = el("div", "pb-rack", now);
    rack.prepend(StudyPhotos.img(photo(u), { big: false }));
    say.setAttribute("role", "status");
    let at = Math.min(ui.bench?.[u.id] || 0, list.length - 1), word = "";
    const mark = () => {
      for (const x of document.querySelectorAll(".pb-word")) x.setAttribute("aria-pressed", String(x.dataset.word === word));
      now.replaceChildren(word || list[at].title);
      node.classList.toggle("no-word", !word);
      now.classList.toggle("is-long", word.length > 16);
      const line = word ? StudySession.says(u.theory.text, word) : list[at].text || "";
      say.replaceChildren(...StudySession.cut(line, word ? [word] : []).map(x => x.word ? el("b", "", x.text) : x.text));
      say.hidden = !line;
    };
    const token = x => {
      const b = el("span", "pb-word", x.text), go = () => { word = word === x.word ? "" : x.word; mark(); };
      b.dataset.word = x.word;
      b.setAttribute("role", "button");
      b.tabIndex = 0;
      b.onclick = go;
      b.onkeydown = e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); e.stopPropagation(); go(); } };
      return b;
    };
    const light = (root, words) => {
      for (const x of root.querySelectorAll(".pb-word")) x.replaceWith(x.textContent);
      root.normalize();
      const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, { acceptNode: n => n.parentElement.closest("a, button, .cmd") ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT }), texts = [];
      while (walk.nextNode()) texts.push(walk.currentNode);
      for (const n of texts) {
        const bits = StudySession.cut(n.nodeValue, words);
        if (bits.some(x => x.word)) n.replaceWith(...bits.map(x => x.word ? token(x) : x.text));
      }
    };
    const draw = () => {
      const e = list[at], words = StudySession.shared(u.theory.text, e.code), wide = /\n[ \t]+\S/.test(e.code);
      word = words[0] || "";
      const pre = el("pre", wide ? "wide" : "", StudySession.cut(e.code, words).map(x => x.word ? token(x) : x.text));
      if (wide) pre.tabIndex = 0;
      const copy = btn(t("Copy", "Copiar"), async () => {
        if (await StudyFlow.copy(e.code)) copy.textContent = t("Copied", "Copiado"); else { getSelection().selectAllChildren(pre); copy.textContent = t("Selected", "Seleccionado"); }
      });
      head.replaceChildren(el("span", "pb-mark", ">_"), el("strong", "", e.title), copy);
      const shortTitle = s => {
        const clean = String(s || "").trim();
        return clean.length > 26 ? clean.slice(0, 25).trimEnd() + "…" : clean;
      };
      const tabBar = list.length > 1 ? el("div", "pb-tabs-wrap",
        el("small", "pb-tabs-label", t(`Example ${at + 1} of ${list.length}`, `Ejemplo ${at + 1} de ${list.length}`)),
        el("div", "pb-tabs", list.map((x, i) => {
          const b = btn(`${i + 1} · ${shortTitle(x.title)}`, () => { at = i; (ui.bench ||= {})[u.id] = i; draw(); code.querySelectorAll(".pb-tabs button")[i]?.focus({ preventScroll: true }); });
          b.setAttribute("aria-pressed", String(i === at));
          b.setAttribute("aria-label", x.title);
          b.title = x.title;
          return b;
        }))) : null;
      code.replaceChildren(...[tabBar, pre].filter(Boolean));
      const text = document.querySelector(".reading > .rich");
      if (text) light(text, words);
      mark();
    };
    const intro = el("div", "pb-intro",
      el("strong", "", t("Interactive code examples", "Ejemplos interactivos de código")),
      el("small", "", t("Switch between this chapter's code examples and click any highlighted term to see where it is used in the reading.", "Cambia entre los ejemplos de este capítulo y pulsa cualquier término resaltado para ver dónde se usa en el texto.")));
    node.append(intro, rack, say, el("div", "pb-screen", head, code));
    // The text beside it is on the page by then.
    queueMicrotask(draw);
    return node;
  }
  // Right workbench beside theory: live practice (or first example), quick recall card, and sources.
  function sideOf(u, mine, redraw = () => ctx.refresh()) {
    const unitLabs = ["exercise", "incident", "project"].flatMap(mine);
    const activeLab = unitLabs.find(l => l.id === ui.sideLab) || unitLabs[0];
    const probe = bench(u);
    let workbench = null;
    if (activeLab) {
      ui.sideLab = activeLab.id;
      const expand = btn(t("Full width", "Ampliar"), () => { ui.open.add(activeLab.id); document.querySelector(`[data-tab="${activeLab.kind}"]`)?.click(); });
      expand.className = "small ch-expand";
      const picker = unitLabs.length > 1 ? el("div", "chip-row", unitLabs.map((l, i) => {
        const b = btn((i + 1) + ". " + KIND[l.kind](), () => { ui.sideLab = l.id; redraw(); });
        b.className = "fchip" + (l.id === activeLab.id ? " on" : "");
        b.setAttribute("aria-pressed", String(l.id === activeLab.id));
        return b;
      })) : null;
      const st = labState(activeLab.id);
      workbench = el("section", "pan ch-workbench",
        el("div", "hd ch-wb-head", el("h2", "", icon("practice"), " ", t("Practice alongside", "Práctica del capítulo")), expand),
        picker,
        where(activeLab),
        el("div", "ch-wb-title", el("span", "fh-mark" + (st.done ? " ok" : ""), st.done ? "✓" : ""), el("strong", "", activeLab.title), pill(activeLab.minutes + " min")),
        el("div", "stack ch-wb-body", ...labBody(activeLab, stateOf(activeLab), redraw)));
    } else if (sees("examples") && u.examples.length && !probe) {
      const ex = u.examples[0], seeAll = btn(t("All examples", "Ver todos"), () => document.querySelector(`[data-tab="examples"]`)?.click());
      seeAll.className = "small ch-expand";
      workbench = el("section", "pan ch-workbench",
        el("div", "hd ch-wb-head", el("h2", "", icon("examples"), " ", t("Example", "Ejemplo")), seeAll),
        el("strong", "", ex.title),
        ex.origin === "ai" ? info(t("Written with AI", "Escrito con IA")) : null,
        ex.text ? rich(ex.text) : null,
        ex.code ? copyBox(ex.code) : null);
    }
    const own = new Set(u.chunks || []), text = new Set((u.cards || []).map(c => c.question));
    const deck = ctx.cards().filter(c => own.has(c.source) || text.has(c.question)).sort((a, b) => (ctx.state().stats[a.key]?.due || 0) - (ctx.state().stats[b.key]?.due || 0));
    const quiz = el("section", "pan res");
    if (deck.length && ctx.ask && sees("tests")) {
      const isTpl = q => /^(Resume el punto clave de |Summarise the key point of )/i.test(String(q || "").trim()) || /\.\.\.|…/.test(String(q || ""));
      const best = deck.find(c => !isTpl(c.question)) || deck[0];
      const qText = isTpl(best.question)
        ? t(`What is the core idea of “${u.title}”?`, `¿Qué es lo esencial de «${u.title}»?`)
        : best.question;
      const ordered = best === deck[0] ? deck : [best, ...deck.filter(c => c !== best)];
      quiz.replaceChildren(el("h2", "", t("Do you have it?", "¿Lo tienes?")), el("p", "", qText), ...best.written ? [info(t("Written with AI", "Escrito con IA"))] : [], btn(t("Answer it", "Responder"), () => ctx.ask(ordered), true));
    }
    const from = u.matrix.length ? u.matrix.map(m => [sourceName(m.source), m.role === "canonical"]) : [...new Set([u.theory.source].filter(Boolean))].map(k => [sourceName(k), true]);
    const none = !sees("exercises") || probe || ctx.course().labs?.some(l => l.unit === u.id && l.kind === "exercise") ? null : el("section", "pan",
      el("p", "", t("This chapter has no exercises.", "Este capítulo no tiene ejercicios.")),
      row(ctx.offline() ? null : btn(t("Create", "Crear"), () => ctx.revise("labs", u.id)),
        btn(t("Add material", "Añadir material"), () => location.assign("index.html?course=" + encodeURIComponent(ctx.id()) + "&view=add"))));
    const sourcesCard = from.length ? el("details", "card ch-sources-fold", el("summary", "", t("Where it comes from", "De dónde sale") + " · " + from.length), el("ul", "fu", from.map(([k, main]) => el("li", main ? "main" : "", el("span", "", k))))) : null;
    const all = [probe, workbench, deck.length && ctx.ask && sees("tests") ? quiz : null, none, sourcesCard].filter(Boolean);
    return all.length ? el("aside", "lat", all) : null;
  }
  // From here to the machine that answers, and what it said last. Without one, how to get it.
  function where(l) {
    if (!env?.canConnect || !l.checks.length || l.checks.every(c => c.type === "manual")) return null;
    const r = ui.result[l.id], name = env.machine && machines.named(env.machine), good = r?.steps.filter(s => s.state === "pass").length;
    if (!name) return el("div", "wire is-off", el("span", "", t("No machine", "Sin máquina")), el("i"),
      row(btn(t("Connect one", "Conectar una"), () => machines.openAdd()),
        btn(t("On paper", "En papel"), () => { ui.paper.add(l.id); ui.open.add(l.id); ctx.show("labs", l.id); })));
    return el("div", "wire" + (r ? r.result === "passed" ? " is-ok" : " is-half" : ""), el("span", "", "Study Lab"), el("i"), el("b", "", name),
      r ? el("small", "", t(`${good} of ${r.steps.length} right`, `${good} de ${r.steps.length} bien`)) : null);
  }
  const talksTab = u => [box(el("h3", "", t("Recorded lessons", "Clases grabadas")), info(t("What the teacher says, minute by minute.", "Lo que cuenta el profesor, minuto a minuto.")),
    el("div", "stack talks", u.talks.map(x => {
      const clip = ctx.course().recordings?.findIndex(c => c.refs.some(ref => x.sources.includes(ref))) ?? -1;
      const d = detail(x.title + " · " + x.minutes + " min",
        clip >= 0 ? btn(t("Watch video", "Ver vídeo"), () => ctx.show("videos", clip)) : null, el("span"));
      d.addEventListener("toggle", () => { if (d.open && !d.dataset.ready) { d.dataset.ready = "1"; d.lastChild.replaceWith(excerpt(x.sources)); } });
      return d;
    })))];
  function origin(item) {
    if (item.origin === "ai") return t("Written with AI and reviewed before publishing.", "Escrito con IA y revisado antes de publicarlo.");
    if (item.origin === "manual") return t("Written by you.", "Redactado por ti.");
    return t("Taken from ", "Tomado de ") + sourceName(item.source) + ".";
  }
  // Sentences of the chapter itself, for a first look and to go over it later.
  function essentialCard(u) {
    const e = u.essential;
    if (!sees("summary") || !e?.lines.length) return null;
    const b = box(el("h2", "", t("The essential", "Lo esencial")), el("ul", "", e.lines.map(l => el("li", "", rich(l)))), sees("examples") ? null : e.codes.map(c => copyBox(c.code)));
    b.classList.add("essential");
    return b;
  }
  function theoryTab(u) {
    const settled = u.conflicts.filter(c => c.choice), brief = essentialCard(u);
    const noTheory = !u.theory.text ? box(
      p(t("No explanation yet for this chapter.", "Aún no hay explicación para este capítulo.")),
      row(
        btn(t("Add material", "Añadir material"), () => location.assign("index.html?course=" + encodeURIComponent(ctx.id()) + "&view=add&find"), true),
        btn(t("Write in Review", "Redactar en Revisión"), () => ctx.revise()),
      ),
      btn(t("Create explanation", "Crear explicación"), () => ctx.revise("theory", u.id)),
    ) : null;
    const text = u.theory.text || "";
    const lines = text.split("\n");
    const fragmented = lines.length >= 10 && lines.filter(l => l.trim() && l.length < 45).length > lines.length/2;
    const whole = el("div", "stack reading", text ? el("h2","",t("Chapter text","Texto del capítulo")) : null, text ? rich(text) : noTheory,
      u.theory.text ? info(origin(u.theory)) : null, u.theory.sources.length ? excerpt(u.theory.sources) : null);
    const first = brief && (fragmented || plan()?.main === "summary");
    return [brief, first ? detail(t("Read the whole explanation", "Leer la explicación completa"), whole) : whole,
    u.nuances.length ? box(el("h3", "", t("Other sources add", "Otras fuentes añaden")), el("ul", "", u.nuances.map(n =>
      el("li", "", n.text, " ", el("span", "muted small", "· " + sourceName(n.source)))))) : null,
    settled.length ? detail(t("Sources that disagreed", "Fuentes que no coincidían") + " · " + settled.length, settled.map(conflictText)) : null].filter(Boolean);
  }
  function conflictText(c) {
    const line = (side, other) => el("p", c.choice === other ? "discarded" : "", (c.choice === other ? "✗ " : "✓ ") + c[side].text,
      " ", el("span", "muted small", "· " + sourceName(c[side].source)));
    return el("div", "stack", line("a", "b"), line("b", "a"),
      c.choice === "both" ? info(t("Both hold, depending on the context.", "Las dos valen, según el contexto.")) : null);
  }
  function examplesTab(u) {
    const card = (e, extra) => box(el("div", "chip-row", e.level && !extra ? pill(LEVEL[e.level](), LEVEL_CLASS[e.level]) : null, pill(e.approach)),
      el("h3", "", e.title), extra, e.text ? rich(e.text) : null, e.code ? copyBox(e.code) : null,
      info(origin(e) + (e.also?.length ? t(" Also in ", " También en ") + e.also.map(sourceName).join(", ") + "." : "")));
    return [...u.examples.map(e => card(e)),
      u.alternatives.length ? el("h3", "alt-head", t("Another way to do it", "Otra forma de hacerlo")) : null,
      ...u.alternatives.map(a => card(a, a.when ? el("p", "note", el("strong", "", t("When to choose it: ", "Cuándo elegirla: ")), a.when) : null))].filter(Boolean);
  }
  const REASON = {
    kind: v => SOURCE_KIND[v](), date: v => v === "?" ? t("no date", "sin fecha") : v,
    old: v => t("outdated: ", "anticuado: ") + v, words: v => many(v, "word of explanation|words of explanation", "palabra de explicación|palabras de explicación"),
    code: v => many(v, "code sample|code samples", "ejemplo de código|ejemplos de código"), hands: v => many(v, "hands-on section|hands-on sections", "sección práctica|secciones prácticas"),
    wrong: () => t("contradiction decided against it", "contradicción resuelta en su contra"),
  };
  function score(m) {
    const bar = el("div", "progress", el("span"));
    bar.firstChild.style.width = Math.round(m.total * 100) + "%";
    return el("div", "source-score", bar, info(m.reasons.map(([k, v]) => REASON[k]?.(v)).filter(Boolean).join(" · ")));
  }
  function matrix(u) {
    return box(el("h3", "", t("Where this chapter comes from", "De dónde sale este capítulo")), u.matrix.map(m =>
      el("div", "source-row", el("div", "row", el("strong", "grow", sourceName(m.source)),
        m.role === "canonical" ? pill(t("Main source", "Fuente principal"), "ok") : null, pill(Math.round(m.total * 100) + "/100")),
      score(m), info(m.sections.map(s => s.title).join(" · ")))),
    u.duplicates ? info(many(u.duplicates, "repeated passage was folded.|repeated passages were folded.", "repetición agrupada.|repeticiones agrupadas.")) : null,
    info(t("The score compares clarity, date, type of source and practice. It does not prove a source is right.",
      "La nota compara claridad, fecha, tipo de fuente y práctica. No demuestra que una fuente tenga razón.")));
  }

  // ---- objectives map ----
  function coverage() {
    const mark = (ok, label) => {
      const x = el("td", ok ? "cov-ok" : "cov-gap", ok ? "✓" : "–");
      x.setAttribute("aria-label", label + ": " + (ok ? t("covered", "cubierto") : t("missing", "falta")));
      return x;
    };
    const all = units(), missing = all.filter(u => u.gaps.length);
    ctx.view.append(el("div", "summary", ctx.ring(all.length - missing.length, all.length), el("div", "summary-text",
      el("p", "lead", missing.length ? many(missing.length, "objective has gaps|objectives have gaps", "objetivo tiene lagunas|objetivos tienen lagunas") : t("Every objective is covered.", "Todos los objetivos están cubiertos.")),
      info(t("A complete objective has an explanation, an example, practice and a way to check the result.", "Un objetivo completo tiene explicación, ejemplo, práctica y una forma de comprobar el resultado.")),
      btn(t("Review this course", "Revisar este curso"), () => ctx.revise(), false, { id: "revise-course" }))));
    const heads = [["theory", t("Theory", "Teoría")], ["example", t("Example", "Ejemplo")], ["practice", t("Practice", "Práctica")], ["assessment", t("Check", "Prueba")]];
    ctx.view.append(box(el("div", "table-wrap", el("table", "cov-table", el("thead", "", el("tr", "", el("th", "", t("Objective", "Objetivo")), heads.map(h => el("th", "", h[1])))),
      el("tbody", "", all.map(u => {
        const b = btn(u.title, () => ctx.show("path", u.id));
        b.className = "link";
        return el("tr", "", el("td", "", b), heads.map(([k, label]) => mark(!u.gaps.some(g => g.kind === k), label)));
      }))))));
  }

  // ---- practice ----
  let asking = null;
  // Everybody who needs it at the same time waits for the same answer.
  function loadEnv() {
    return asking ||= (async () => {
      try {
        const r = await fetch("/api/labs?course=" + encodeURIComponent(ctx.id()), { cache: "no-store" });
        env = r.ok ? await r.json() : null;
      } catch { env = null; }
      asking = null;
      return env;
    })();
  }
  const netMsg = e => {
    if (e?.name === "TimeoutError") return t("It takes too long. Try again in a moment.", "Tarda demasiado. Prueba otra vez en un momento.");
    const msg = String(e?.message || "");
    if (e instanceof TypeError || e?.name === "AbortError" || /Failed to fetch|Load failed|NetworkError/i.test(msg)) {
      return t("No connection to the server. Try again when it is back.", "Sin conexión con el servidor. Vuelve a probar cuando responda.");
    }
    return msg;
  };
  async function labApi(body) {
    if (body.action === "configure" && env) body = { previous: env.config, ...body };
    let r;
    try {
      r = await fetch("/api/labs?course=" + encodeURIComponent(ctx.id()), { method: "POST",
        headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(body.action === "prepare" ? 620000 : 240000) });
    } catch (e) { throw Error(netMsg(e)); }
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw Error(j.error || `HTTP ${r.status}`);
    return j;
  }
  const stateOf = l => env?.labs?.[l.id] || { state: "ready", missing: [] };
  function solve(l, how) {
    ctx.state().labs[l.id] = { ...labState(l.id), done: how, at: Date.now() };
    ctx.save();
  }
  function labsView() {
    const all = labs();
    if (!env) loadEnv().then(x => { if (x && ctx.page() === "labs") ctx.show("labs"); });
    const count = all.filter(l => labState(l.id).done).length;
    const kinds = ["", ...Object.keys(KIND).filter(k => all.some(l => l.kind === k))];
    const chips = kinds.length > 2 ? el("div", "chip-row", kinds.map(k => {
      const b = btn(k ? KIND[k]() : t("All", "Todos"), () => { ui.kind = k; ctx.show("labs"); });
      b.dataset.keep = "lab-filter:" + k;
      b.className = "fchip" + (ui.kind === k ? " on" : "");
      b.setAttribute("aria-pressed", String(ui.kind === k));
      return b;
    })) : null;
    ctx.view.append(el("div", "labs-top summary", ctx.ring(count, all.length), el("div", "summary-text",
      el("p", "lead", count + " / " + all.length + t(" solved", " resueltos")),
      info(t("The checker looks at the result, not at the commands you used.", "El comprobador mira el resultado, no los comandos que has usado.")),
      env ? info(t("Environment: ", "Entorno: ") + MODE[env.config.mode][0]()) : null),
      el("div", "labs-top-actions",
        units().length ? btn(t("Create exercises", "Crear ejercicios"), () => ctx.revise("labs")) : null,
        row(
          btn(env?.canConnect ? env.machine ? t("Machines", "Máquinas") : t("Connect a machine", "Conectar una máquina") : t("Set up the environment", "Configurar el entorno"),
            () => env?.canConnect && !env.machine ? machines.openAdd() : ctx.show("target"), !!env?.canConnect && !env.machine),
          env && !env.machine && env.config.mode !== "theory" ? btn(t("Practise on paper", "Practicar en papel"), async () => {
            if (env.config.configured && !confirm(t("The environment you set up will be replaced. Continue?", "Se sustituirá el entorno que tienes configurado. ¿Continuar?"))) return;
            try { env = await labApi({ action: "configure", config: { mode: "theory", caps: [] } }); Object.assign(ui, { target: null, script: {}, output: {}, result: {}, fault: {} }); ctx.show("labs"); }
            catch { ctx.view.prepend(el("p", "note", t("It could not be changed. Try again.", "No se ha podido cambiar. Vuelve a intentarlo."))); }
          }) : null),
        chips)));
    const list = all.filter(l => !ui.kind || l.kind === ui.kind), title = new Map(units().map(u => [u.id, u.title]));
    list.forEach((l, i) => {
      if (list.length > 6 && title.has(l.unit) && l.unit !== list[i - 1]?.unit) ctx.view.append(el("h2", "lab-chapter", title.get(l.unit)));
      ctx.view.append(labCard(l, false));
    });
  }
  function labCard(l, open) {
    const body = el("div", "stack fold-content"), st = labState(l.id), at = stateOf(l);
    const d = el("details", "card lab-card" + (st.done ? " lab-done" : ""), el("summary", "", el("span", "fh",
      el("span", "fh-mark" + (st.done ? " ok" : ""), st.done ? "✓" : ""), el("span", "tile-title grow", l.title),
      pill(KIND[l.kind](), l.kind === "incident" ? "warn" : l.kind === "project" ? "info" : ""), pill(LEVEL[l.level](), LEVEL_CLASS[l.level]),
      pill(l.minutes + " min"))), body);
    d.dataset.lab = l.id;
    const fill = () => { if (!body.childNodes.length) body.append(...labBody(l, stateOf(l), () => ctx.refresh())); };
    d.ontoggle = () => { if (d.open) fill(); if (!open) ui.open[d.open ? "add" : "delete"](l.id); };
    if (open || ui.open.has(l.id)) { d.open = true; fill(); }
    return d;
  }
  function fixRow(l, missing, redraw) {
    const status = info("");
    status.setAttribute("role", "status");
    let created = false;
    const linux = new Set(linuxCaps());
    const say = e => ({
      noroot: t("Study Lab is not an administrator of that machine, so it cannot install anything.", "Study Lab no es administrador de esa máquina, así que no puede instalar nada."),
      busy: t("It is busy with something else. Try again in a moment.", "Está ocupada con otra cosa. Inténtalo dentro de un momento."),
      nosystemd: t("That needs a virtual machine: this one has no services.", "Eso necesita una máquina virtual: esta no tiene servicios."),
      install: t("It could not be installed.", "No se ha podido instalar."),
    })[e.message] || e.message;
    const buttons = missing.map(cap => {
      const name = (CAPS[cap] || (() => cap))();
      const how = env?.remedy?.[cap] || { do: linux.has(cap) ? "create" : "connect" };
      const machine = env?.machine;
      if (how.do === "install" && machine?.seen && machine.caps?.includes("root")) {
        return btn(t("Install ", "Instalar ") + name, async () => {
          if (!confirm(t("Install ", "Instalar ") + name + t(" on ", " en ") + machines.named(machine) + "?")) return;
          status.textContent = t("Installing…", "Instalando…");
          try {
            await machines.installOne(machine.id, how.software, () => status.isConnected);
            if (status.isConnected) redraw();
          } catch (e) { if (status.isConnected) status.textContent = say(e); }
        }, true, { id: "fix-" + l.id + "-" + cap });
      }
      if (!linux.has(cap) || how.do === "connect") {
        return btn(t("Connect ", "Conectar ") + name, () => machines.connectGear(how.platform || cap), true, { id: "fix-" + l.id + "-" + cap });
      }
      if (created) return null;
      created = true;
      return btn(t("Create a machine", "Crear una máquina"), () => machines.openAdd(), true, { id: "fix-" + l.id + "-machine" });
    });
    return el("div", "stack", row(...buttons), status);
  }
  function paperBox(l, redraw) {
    const field = input(t("Write your commands, steps or answer here", "Escribe aquí tus comandos, pasos o respuesta"), ui.draft[l.id] || "", true, { id: "paper-" + l.id });
    field.rows = 5;
    field.oninput = () => { ui.draft[l.id] = field.value; };
    const st = labState(l.id);
    return box(
      el("h3", "", t("On paper", "En papel")),
      info(t("Write your commands or steps here, compare them with the solution and mark it when ready.", "Escribe aquí tus comandos o pasos, compáralos con la solución y márcalo cuando lo tengas.")),
      l.variant ? rich(l.variant) : null,
      field,
      row(
        btn(t("Save to notebook", "Guardar en el cuaderno"), () => ctx.jot([l.title, field.value || l.statement].filter(Boolean).join("\n"))),
        l.solution ? btn(t("Compare with solution", "Comparar con la solución"), () => {
          ui.open.add("sol:" + l.id);
          const sol = ctx.view?.querySelector?.(`[data-keep="lab-sol:${l.id}"]`) || document.querySelector?.(`[data-keep="lab-sol:${l.id}"]`);
          if (sol) { sol.open = true; sol.scrollIntoView?.({ block: "nearest" }); }
        }) : null,
        !st.done ? btn(t("Mark solved on paper", "Marcar resuelto en papel"), () => { solve(l, "self"); redraw(); }, true) : null,
      ),
    );
  }
  function exerciseContext(item) {
    const { topic, before, explanation, tool, slash, model, claude } = StudySession.exerciseContext(ctx.course(), item);
    if (!topic && !before.length && !explanation) return null;
    let situation;
    if (model) situation = t(
      `Which slash command switches the current ${claude ? "Claude Code " : ""}session to ${model}?`,
      `¿Qué comando con / cambia el modelo a ${model} en la sesión actual${claude ? " de Claude Code" : ""}?`);
    else if (slash) situation = t(
      `In your current session, enter the slash command for this task.`,
      `En la sesión actual, escribe el comando que empieza por / para esta tarea.`);
    else if (tool) situation = t(
      `In the terminal, write the command using ${tool}.`, `En la terminal, escribe la orden con ${tool}.`);
    return el("div", "note stack tight",
      topic ? kicker(t("Topic", "Tema") + " · " + topic) : null,
      situation ? p(situation) : null,
      explanation ? p(explanation) : null,
      before.length ? info(t("It helps to know", "Conviene saber antes") + " · " + before.join(", ")) : null);
  }
  function labBody(l, at, redraw) {
    const st = labState(l.id), out = [];
    const context = l.kind === "exercise" && exerciseContext(l);
    if (context) out.push(context);
    const byPaper = l.checks.length && l.checks.every(c => c.type === "manual");
    if (l.origin === "ai") out.push(info(t("Written with AI", "Escrito con IA")));
    const hasGear = l.checks.some(c => (c.type === "look" || c.type === "query") && env?.devices?.[c.on]);
    const byHand = ["ssh", "vm", "container"].includes(env?.config?.mode) && !!env?.config?.configured && !env?.machine;
    const noMachine = !byPaper && !env?.machine && !byHand && !hasGear;
    if (at.state !== "ready") {
      const names = at.missing.map(c => (CAPS[c] || (() => c))()).join(", ");
      out.push(el("div", "note", at.state === "variant"
        ? t("Your environment lacks: ", "A tu entorno le falta: ") + names + t(". Use the paper version below or connect a machine.", ". Usa la versión en papel de abajo o conecta una máquina.")
        : t("Not available in your environment. It needs: ", "No disponible en tu entorno. Necesita: ") + names + "."));
      if (at.state === "unavailable") {
        out.push(fixRow(l, at.missing, redraw));
        if (!ui.paper.has(l.id)) {
          out.push(row(btn(t("Do it on paper here", "Hacerlo en papel aquí"), () => { ui.paper.add(l.id); redraw(); })));
        }
      } else if (at.state === "variant") {
        if (at.missing.length) out.push(fixRow(l, at.missing, redraw));
        if (!ui.paper.has(l.id)) out.push(row(btn(t("Do it on paper here", "Hacerlo en papel aquí"), () => { ui.paper.add(l.id); redraw(); })));
      }
    } else if (l.checks.some(c => c.type !== "manual") && noMachine) {
      const paperBtn = !ui.paper.has(l.id) ? btn(t("Do it on paper here", "Hacerlo en papel aquí"), () => { ui.paper.add(l.id); redraw(); }, true) : null;
      const connectBtn = env?.canConnect ? btn(t("Connect a machine", "Conectar una máquina"), () => machines.openAdd(), !paperBtn) : btn(t("Set up the environment", "Configurar el entorno"), () => ctx.show("target"), !paperBtn);
      out.push(el("div", "note lab-no-machine stack tight",
        el("span", "", t("No machine connected: do it on paper right here, or connect one for automatic checks.", "Sin máquina conectada: hazlo en papel aquí mismo o conecta una para comprobarlo automáticamente.")),
        row(paperBtn, connectBtn)));
    }
    const read = [l.id.startsWith("paper-") ? el("pre", "paper-lines", l.statement) : rich(l.statement)];
    if (l.tasks.length) read.push(el("ol", "tasks", l.tasks.map(x => el("li", "", x))));
    if (ui.paper.has(l.id)) {
      const pNode = paperBox(l, redraw);
      pNode.classList.add("paper-work");
      read.push(pNode);
    } else if (l.variant && at.state === "variant") read.push(box(el("h3", "", t("Paper version", "Versión en papel")), rich(l.variant)));
    // Offline the environment is unknown, so both ways stay at hand.
    else if (l.variant && !env) read.push(detail(t("Without a machine", "Sin máquina"), rich(l.variant)));
    const hints=StudyCoach.safeHints(l);
    const shown = Math.min(st.hints || 0, hints.length);
    read.push(...hints.slice(0, shown).map((h, i) => el("div", "hint open", el("span", "hint-num", String(i + 1)), el("p", "", h))));
    if (shown < hints.length) {
      const hb = btn(t("Give me a hint", "Dame una pista") + ` · ${shown + 1}/${hints.length}`, () => {
        ctx.state().labs[l.id] = { ...labState(l.id), hints: shown + 1 };
        ctx.save(); redraw();
      });
      hb.dataset.keep = "lab-hint:" + l.id;
      read.push(hb);
    }
    const work = [];
    if (at.state === "ready") {
      const prep = machines.prepareBox(l);
      if (prep) work.push(prep);
      if (byPaper) read.push(...l.checks.map(c => info(c.label)));
      else if (l.checks.length) work.push(checker(l, redraw));
    }
    // On a desk the statement stays beside the checks. On a phone they stack.
    if (work.length) out.push(el("div", "lab-work", el("div", "stack lab-read", read), el("div", "stack lab-do", work)));
    else out.push(...read);
    const manual = btn(st.done ? t("Mark as pending", "Marcar pendiente") : l.checks.length ? t("I solved it without the checker", "Lo he resuelto sin comprobador") : t("I solved it", "Lo he resuelto"), () => {
      if (st.done) { ctx.state().labs[l.id] = { ...st, done: "" }; ctx.save(); } else solve(l, "self");
      redraw();
    }, !l.checks.length && !st.done);
    manual.dataset.keep = "lab-done:" + l.id;
    if (l.solution) {
      const sol = detail(t("Solution", "Solución"), solution(l));
      sol.dataset.keep = "lab-sol:" + l.id;
      sol.open = ui.open.has("sol:" + l.id);
      sol.addEventListener("toggle", () => ui.open[sol.open ? "add" : "delete"]("sol:" + l.id));
      out.push(sol);
    }
    if (["source", "ai"].includes(l.origin) && l.sources.length) out.push(excerpt(l.sources));
    if (l.rollback) {
      const roll = detail(t("Start again", "Volver a empezar"), copyBox(l.rollback));
      roll.dataset.keep = "lab-roll:" + l.id;
      out.push(roll);
    }
    out.push(ctx.tutor({...l,question:[l.title,l.statement,...(l.tasks||[])].join(" "),answer:l.solution,attempt:ui.paper.has(l.id) ? () => ui.draft[l.id] : null},
      () => ui.result[l.id] && results(ui.result[l.id]).textContent),row(manual));
    return out;
  }
  // One answer per task, the text of the source, or commands to copy.
  function solution(l) {
    const lines = l.solution.split("\n").map(x => x.match(/^\d+\. (.+)$/)?.[1]);
    if (l.tasks.length > 1 && lines.length === l.tasks.length && lines.every(Boolean)) return el("ol", "tasks", lines.map(x => el("li", "", el("code", "", x))));
    return /^(```|~~~)/m.test(l.solution) ? rich(l.solution) : copyBox(l.solution);
  }
  function checker(l, redraw) {
    const area = el("div", "stack check-result"), status = info(ui.fault[l.id] || "");
    status.dataset.keep = "lab-status:" + l.id;
    status.setAttribute("role", "status");
    // A hint asked for meanwhile draws this again: what went wrong is kept with the exercise, not with the line on the page.
    const fail = e => { ui.fault[l.id] = e.message === "Unexpected host"
      ? t("That output comes from another machine. Check the expected hostname.", "Esa salida viene de otra máquina. Revisa el hostname esperado.") : e.message === "Output belongs to another lab"
      ? t("That output is not from this exercise. Copy it from the @@STUDY lines.", "Esa salida no es de este ejercicio. Cópiala desde las líneas @@STUDY.")
      : e.message === "Direct checks are disabled on this server" ? t("Direct checks are disabled. Reload and check the selected machine and permissions.", "Las comprobaciones directas están desactivadas. Recarga y revisa la máquina seleccionada y los permisos.")
      : e.message === "machine-selection" ? t("The selected equipment changed. Reload and verify the destination.", "Han cambiado los equipos seleccionados. Recarga y comprueba el destino.")
      : e.message === "machine-driver" ? t("The connector is missing on this server.", "Falta el conector en este servidor.")
      : /^machine-/.test(e.message) ? t("The machine does not answer or does not let Study Lab in. Look at it in Machines.", "La máquina no responde o no deja entrar a Study Lab. Míralo en Máquinas.")
      : t("Could not check: ", "No se pudo comprobar: ") + e.message; redraw(); };
    const finish = r => {
      ui.result[l.id] = r;
      if (r.result === "passed") solve(l, "checked");
      redraw();
    };
    // Asking for a hint draws the button again: only the last check asked for counts.
    const ask = async (body, ended) => {
      const turn = turns[l.id] = (turns[l.id] || 0) + 1, on = ui.result, last = () => turn === turns[l.id] && on === ui.result;
      delete ui.fault[l.id];
      try {
        const r = await labApi(body);
        ended?.();
        if (last()) finish(r); else if (ended) redraw();
      } catch (e) { ended?.(); if (last()) { delete ui.result[l.id]; fail(e); } else if (ended) redraw(); }
    };
    area.append(el("h3", "", t("Check the result", "Comprobar el resultado")));
    if (ui.result[l.id]) area.append(results(ui.result[l.id]));
    const runs = l.checks.some(c => c.type === "program");
    const gearLabs = l.checks.some(c => c.type === "look" || c.type === "query");
    const byHand = ["ssh", "vm", "container"].includes(env?.config?.mode) && !!env?.config?.configured && !env?.machine;
    const linked = !!(env?.machine || byHand || (env?.devices && Object.keys(env.devices).length));
    if (env?.direct && env.config.configured && (env.config.mode !== "theory" || gearLabs) && linked) {
      const gear = l.checks.filter(c => c.type !== "manual").map(c => c.type === "look" || c.type === "query" ? env.devices?.[c.on]?.name : "");
      const onlyGear = gear.length > 0 && gear.every(Boolean), names = [...new Set(gear)];
      const where = onlyGear ? names.length === 1 ? names[0] : t("the equipment", "el equipo") : env.machine && machines.named(env.machine) || byHand && (env.config.guest || env.config.container) || t("the equipment", "el equipo");
      const selection = env.selection?.[l.id];
      area.append(btn(t("Check on ", "Comprobar en ") + where, async e => {
        const button = e.currentTarget;
        // A machine or a piece of equipment connected for this needs no second question: the checks only read.
        if (byHand && !onlyGear && !confirm(t("Run the read-only checks on ", "¿Ejecutar las comprobaciones de solo lectura en ") + where + (runs ? t(", and your program?", " y tu programa?") : "?"))) return;
        button.disabled = true;
        status.textContent = t("Checking…", "Comprobando…");
        running.add(l.id);
        try { await ask({ action: "run", selection, lab: l.id, confirm: ctx.id() + ":" + l.id }, () => running.delete(l.id)); } finally { button.disabled = false; }
      }, true, { id: "run-" + l.id }));
      // A hint draws the button again, and the program is still running there.
      if (running.has(l.id)) { area.lastChild.disabled = true; status.textContent = t("Checking…", "Comprobando…"); }
      if (runs) area.append(info(t("It also runs your program there, without network and only inside the exercise folder.", "También ejecuta allí tu programa, sin red y solo dentro de la carpeta del ejercicio.")));
    }
    const loose = l.checks.filter(c => (c.type === "look" || c.type === "query") && !(env?.config?.caps || []).includes(c.on) && !env?.devices?.[c.on]);
    if (loose.length) {
      const field = input(t("Paste the screen of the equipment", "Pega la pantalla del equipo"), ui.output[l.id + ":gear"] || "", true, { id: "gear-" + l.id });
      field.oninput = () => { ui.output[l.id + ":gear"] = field.value; };
      area.append(info(t("Type these read-only orders on the equipment and paste the whole screen.", "Escribe estas órdenes de solo lectura en el equipo y pega toda la pantalla.")),
        ...loose.map(c => copyBox(c.dir ? "cd " + c.dir + "\n" + (c.command || c.sql) : (c.command || c.sql))), field,
        btn(t("Assess the screen", "Evaluar la pantalla"), async () => {
          if (!field.value.trim()) {
            status.textContent = t("Paste the output of the checker first.", "Pega antes la salida del comprobador.");
            field.focus();
            return;
          }
          await ask({ action: "grade", lab: l.id, output: field.value });
        }, true, { id: "assess-gear-" + l.id }));
    }
    if (!ui.script[l.id]) area.append(btn(t("Show the checker", "Ver el comprobador"), async () => {
      const held = ui.script;
      delete ui.fault[l.id];
      // Another machine may have been chosen meanwhile: that answer was for the one before.
      try { const { script } = await labApi({ action: "script", lab: l.id }); held[l.id] = script; if (held === ui.script) redraw(); } catch (e) { if (held === ui.script) fail(e); }
    }, !env?.direct, { id: "show-" + l.id }));
    else {
      const field = input(t("Paste the output here", "Pega aquí la salida"), ui.output[l.id] || "", true, { id: "output-" + l.id });
      field.oninput = () => { ui.output[l.id] = field.value; };
      area.append(info(t("1. Run this on the practice machine. It only reads" + (runs ? ", and runs your program." : "."), "1. Ejecuta esto en la máquina de prácticas. Solo lee" + (runs ? " y ejecuta tu programa." : "."))), copyBox(ui.script[l.id]),
        info(t("2. Paste what it prints.", "2. Pega lo que escriba.")), field,
        btn(t("Assess", "Evaluar"), async () => {
          if (!field.value.trim()) {
            status.textContent = t("Paste the output of the checker first.", "Pega antes la salida del comprobador.");
            field.focus();
            return;
          }
          await ask({ action: "grade", lab: l.id, output: field.value });
        }, true, { id: "assess-" + l.id }));
    }
    area.append(status);
    return area;
  }
  // What the checker saw, said for a person. A value of the machine is shown as it is.
  const SEEN = {
    "not-there": () => t("it is not there", "no aparece"), "still-there": () => t("it is still there", "sigue estando"), missing: () => t("it does not exist", "no existe"),
    mismatch: () => t("the result is another one", "el resultado es otro"), timeout: () => t("it took too long", "ha tardado demasiado"), "not-a-file": () => t("it is not a file", "no es un fichero"),
    "not-a-link": () => t("it is not a link", "no es un enlace"), "not-mounted": () => t("it is not mounted", "no está montado"), "other-type": () => t("it is of another type", "es de otro tipo"),
    "no-user": () => t("that user does not exist", "ese usuario no existe"), "no-volume": () => t("that volume does not exist", "ese volumen no existe"), "no-access": () => t("no permission to look", "sin permiso para mirarlo"),
    unreadable: () => t("it cannot be read", "no se puede leer"), "too-big": () => t("it is too big to look at", "es demasiado grande para mirarlo"), "too-long": () => t("the answer is too long", "la respuesta es demasiado larga"),
    rejected: () => t("the order was not accepted", "no ha aceptado la orden"), manual: () => t("you check this one", "esto lo compruebas tú"), nothing: () => t("nothing", "nada"),
    "no-answer": () => t("no answer: it may not exist yet, or its service may be stopped", "sin respuesta: puede que aún no exista o que su servicio esté parado"), "not-run": () => t("it was not run", "no se ha ejecutado"),
    given: () => t("the exercises bring code of their own, and this system cannot run it apart from your files. Run it yourself and look at what it prints", "los ejercicios traen código propio, y este sistema no puede ejecutarlo separado de tus archivos. Ejecútalo tú y mira lo que imprime"),
    "other-value": () => t("the value is another one", "el valor es otro"),
    "no-folder": () => t("the study-lab folder does not exist yet: create it with mkdir -p ~/study-lab", "aún no existe la carpeta study-lab: créala con mkdir -p ~/study-lab"),
    "two-places": () => t("this order is asked in two places and the screen does not say which one answered", "esta orden se pide en dos sitios y la pantalla no dice cuál ha respondido"),
  };
  const saw = s => Object.hasOwn(SEEN, s) ? SEEN[s]() : /^curl-\d+$/.test(s) ? t("the page does not answer", "la página no responde") : /^no-[a-z]+$/.test(s) ? t("this machine does not have what is needed to look: ", "a esta máquina le falta lo necesario para mirarlo: ") + s.slice(3) : /^\d+ rows$/.test(s) ? parseInt(s) + t(" rows", " filas") : s;
  function results(r) {
    const mark = { pass: "✓", fail: "✗", unverified: "?" }, cls = { pass: "ok", fail: "bad", unverified: "" };
    return el("div", "stack lab-result " + r.result, el("strong", "big-status", {
      passed: t("Solved. The final state is right.", "Resuelto. El estado final es correcto."),
      failed: t("Not yet. Look at the hints.", "Todavía no. Mira las pistas."),
      incomplete: t("Part of it could not be checked. That is not a failure.", "Hay partes que no se han podido comprobar. No cuenta como fallo."),
    }[r.result]), el("ul", "steps", r.steps.map(s => el("li", cls[s.state], el("span", "mark", mark[s.state]), el("div", "",
      s.label, s.seen ? el("span", "muted small", " · " + (s.state === "pass" ? s.seen : saw(s.seen))) : null,
      s.hint && s.state !== "pass" ? el("p", "step-hint", s.hint) : null,
      s.state === "unverified" && s.seen !== "no-answer" ? info(t("Could not be verified", "No se pudo verificar")) : null)))));
  }

  // ---- practice target ----
  const MODE = {
    machine: [() => env?.machine ? machines.named(env.machine) : t("Machine", "Máquina"), () => ""],
    theory: [() => t("Theory only", "Solo teoría"), () => t("Paper exercises. Nothing to install.", "Ejercicios en papel. No hay que instalar nada.")],
    ssh: [() => "SSH", () => t("A machine you already have, reached with a study- alias from ~/.ssh/config.", "Una máquina que ya tienes, con un alias study- de ~/.ssh/config.")],
    vm: [() => t("Virtual machine", "Máquina virtual"), () => t("A disposable VM with a clean snapshot to go back to.", "Una VM desechable con un snapshot limpio al que volver.")],
    container: [() => t("Container", "Contenedor"), () => t("Fast and disposable. No systemd or reboot unless your image provides it.", "Rápido y desechable. Sin systemd ni reinicio salvo que tu imagen los traiga.")],
  };
  const FIELDS = {
    guest: [() => t("SSH alias", "Alias SSH"), "study-linux"], hostname: [() => t("Expected hostname", "Hostname esperado"), "lab1"],
    template: [() => t("VM template", "Plantilla de VM"), "rocky10-base"], snapshot: [() => "Snapshot", "clean"],
    context: [() => t("Docker context", "Contexto de Docker"), "study-docker"], container: [() => t("Container name", "Nombre del contenedor"), "study-demo"],
  };
  const NEEDS = { theory: [], machine: [], ssh: ["guest", "hostname"], vm: ["guest", "hostname", "template", "snapshot"], container: ["context", "container"] };
  // Aliases, contexts and capabilities by hand, for whoever already has them configured.
  function manualTarget() {
    const view = el("div", "stack");
    manualView({ view });
    return view;
  }
  function targetView() {
    if (ctx.id()) ctx.view.append(row(btn(t("Manage all machines", "Gestionar todas las máquinas"), () => location.assign("?view=target"))));
    if (!ctx.id() || env?.canConnect) machines.targetView();
    else manualView(ctx);
  }
  function manualView({ view }) {
    if (!env) {
      view.append(info("…"));
      loadEnv().then(x => {
        if (ctx.page() !== "target") return;
        if (x) return ctx.show("target");
        ctx.view.replaceChildren(box(p(t("Needs a connection to the server.", "Necesita conexión con el servidor.")),
          row(btn(t("Retry", "Reintentar"), () => ctx.show("target"), true),
            btn(t("Practise on paper", "Practicar en papel"), () => ctx.show("labs")))));
      });
      return;
    }
    const c = ui.target ||= structuredClone(env.config);
    const tiles = el("div", "tiles", Object.entries(MODE).filter(([k]) => k !== "machine").map(([k, [name, text]]) => {
      const b = el("button", "tile compact" + (c.mode === k ? " chosen" : ""), el("span", "tile-title", name()), el("span", "tile-text", text()));
      b.type = "button";
      b.dataset.mode = k;
      b.dataset.keep = "mode:" + k;
      b.setAttribute("aria-pressed", String(c.mode === k));
      b.onclick = () => { if (k !== c.mode) ui.target = k === env.config.mode ? null : { mode: k, caps: [...env.defaults[k]] }; ctx.show("target"); };
      return b;
    }));
    const fields = NEEDS[c.mode].map(k => {
      const x = input(FIELDS[k][1], c[k] || "", false, { id: "target-" + k, type: "text" });
      x.oninput = () => { c[k] = x.value.trim(); };
      const l = el("label", "", FIELDS[k][0]());
      l.htmlFor = x.id;
      return el("div", "create-field", l, x);
    });
    if (c.mode !== "theory") c.caps = c.caps.filter(k => linuxCaps().includes(k));
    const caps = c.mode === "theory" ? null : el("div", "create-checks", linuxCaps().map(k => {
      const x = el("input", "");
      x.type = "checkbox";
      x.checked = c.caps.includes(k);
      x.onchange = () => { c.caps = x.checked ? [...c.caps, k] : c.caps.filter(y => y !== k); };
      return el("label", "", x, (CAPS[k] || (() => k))());
    }));
    const status = info("");
    status.setAttribute("role", "status");
    status.id = "target-status";
    const tally = { ready: 0, variant: 0, unavailable: 0 };
    for (const l of labs()) tally[stateOf(l).state]++;
    view.append(tiles, box(el("h3", "", MODE[c.mode][0]()), fields.length ? el("div", "create-grid", fields) : null,
      caps ? el("div", "stack", info(t("What this machine can do. Exercises that need more switch to their paper version.", "Qué puede hacer esta máquina. Los ejercicios que pidan más pasan a su versión en papel.")), caps) : null,
      row(btn(t("Save environment", "Guardar entorno"), async () => {
        try {
          const { configured, ...config } = c;
          env = await labApi({ action: "configure", config });
          // Checkers and results belong to the previous machine.
          Object.assign(ui, { target: null, script: {}, output: {}, result: {}, fault: {} });
          ctx.show("target");
          document.getElementById("target-status").textContent = t("Saved.", "Guardado.");
        } catch (e) { status.textContent = !/^Invalid/.test(e.message) ? t("Could not save: ", "No se pudo guardar: ") + e.message : t("Check the names. Aliases start with study- and never include passwords.", "Revisa los nombres. Los alias empiezan por study- y nunca llevan contraseñas."); }
      }, true, { id: "save-target" })), status),
    box(el("h3", "", t("With the saved environment", "Con el entorno guardado")), el("div", "chip-row",
      pill(tally.ready + t(" ready", " listos"), "ok"), tally.variant ? pill(tally.variant + t(" on paper", " en papel"), "warn") : null,
      tally.unavailable ? pill(tally.unavailable + t(" unavailable", " no disponibles")) : null),
    info(env.direct ? t("This server can run the read-only checks after you confirm each one.", "Este servidor puede ejecutar las comprobaciones de solo lectura, con tu confirmación en cada una.")
      : t("The app does not connect to any machine. You run the checker and paste its output.", "La app no se conecta a ninguna máquina. Tú ejecutas el comprobador y pegas la salida.")),
    info(t("Saving never creates, starts or changes machines. No passwords or keys are stored here.", "Guardar no crea, arranca ni cambia máquinas. Aquí no se guardan contraseñas ni claves."))));
  }

  const machines = StudyMachines(ctx, { env: () => env, load: loadEnv, api: async body => { const j = await labApi(body); if (body.action === "configure") { env = j; Object.assign(ui, { target: null, script: {}, output: {}, result: {}, fault: {} }); } return j; },
    labs, stateOf, solve, results, rich, pill, CAPS, many, manual: manualTarget, done: l => labState(l.id).done, open: k => ui.open.add(k) });

  // ---- merge review ----
  function review(draft, send, busy) {
    const PAGE = 40;
    const r = draft.review, root = el("div", "stack");
    root.id = "review";
    const fold = s => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
    const blockersByUnit = new Map();
    for (const b of r.blockers) {
      let arr = blockersByUnit.get(b.unit);
      if (!arr) { arr = []; blockersByUnit.set(b.unit, arr); }
      arr.push(b);
    }
    const of = u => blockersByUnit.get(u.id) || [];
    const name = k => r.sources[k]?.title || k;
    const pending = draft.units.filter(u => of(u).length);
    const large = draft.units.length > 30;
    root.append(el("div", "summary", ctx.ring(draft.units.length - pending.length, draft.units.length), el("div", "summary-text",
      el("p", "lead", r.blockers.length ? many(r.blockers.length, "decision left before publishing|decisions left before publishing", "decisión pendiente antes de publicar|decisiones pendientes antes de publicar")
        : t("Nothing pending. You can publish.", "Nada pendiente. Ya puedes publicar.")),
      info(t("Grouping, scores and gaps are automatic. Whether something is true is your call.", "Agrupar, puntuar y buscar lagunas es automático. Decidir si algo es cierto te toca a ti.")))));

    root.append(keep("rv-sources", detail(t("Sources", "Fuentes") + " · " + Object.keys(r.sources).length, info(t("Type and date affect which explanation is proposed first.", "El tipo y la fecha influyen en qué explicación se propone primero.")),
      Object.entries(r.sources).map(([k, s]) => {
        const curDate = r.decisions.dates?.[k] ?? s.date;
        const yr = /^\d{4}$/.test(String(curDate || "").trim()) ? Number(String(curDate).trim()) : 0;
        const old = yr > 0 && new Date().getFullYear() - yr > 3;
        const kind = select(t("Type of source", "Tipo de fuente") + " · " + s.title, Object.entries(SOURCE_KIND).map(([v, f]) => [v, f()]),
          r.decisions.kinds?.[k] || s.kind, v => send({ kinds: { [k]: v } }), { disabled: busy });
        const date = input(t("Year", "Año"), curDate, false, { type: "text" });
        date.inputMode = "numeric";
        date.className = "year";
        date.onchange = () => send({ dates: { [k]: date.value.trim() } });
        return el("div", "source-row" + (old ? " source-old" : ""),
          el("div", "row", el("strong", "", s.title), old ? pill(t("Older than 3 years · ", "Más de 3 años · ") + yr, "warn") : null),
          row(kind, date, r.update && !draft.chunks?.length && Object.keys(r.sources).length > 1 ?
            btn(t("Remove source", "Quitar fuente"), () => {
              if (confirm(t("Remove from this draft? The original files stay intact. Publish to apply.", "¿Quitar del borrador? Los archivos originales se conservan. Publica para aplicar el cambio.") + "\n" + s.title))
                send({removeSource:k});
            }, false, {disabled:busy}) : null));
      }))));

    root.append(fillPanel(draft, send.token, busy));
    root.append(aiPanel(draft, send.token, send.apply));

    const scopes = [["pending", t("Pending", "Pendientes") + " · " + pending.length], r.update ? ["changed", t("What is new", "Novedades") + " · " + draft.units.filter(u => u.change || u.suggest).length] : null,
      ["all", t("All", "Todas") + " · " + draft.units.length]].filter(Boolean);
    if (!scopes.some(s => s[0] === ui.scope)) ui.scope = "pending";
    if (ui.rvToken !== send.token) {
      ui.rvToken = send.token;
      ui.rvQuery = "";
      ui.rvLimit = PAGE;
      ui.rvPendingOnly = !!(pending.length && ui.scope === "pending");
    }
    let scope = !pending.length && ui.scope === "pending" ? (r.update ? "changed" : "all") : ui.scope;
    const hay = new Map(draft.units.map(u => [u.id, fold([u.title, u.id, u.theory?.text?.slice(0, 160) || ""].join(" "))]));
    const nodeCache = new Map();
    const chipBtns = new Map();
    let pendingChk = null, filterInput = null, countEl = null;
    const listWrap = el("div", "stack");
    listWrap.id = "review-units";

    const syncChips = () => {
      for (const [k, b] of chipBtns) {
        const on = k === scope;
        b.className = "fchip" + (on ? " on" : "");
        b.setAttribute("aria-pressed", String(on));
      }
    };
    const paintList = () => {
      const q = fold(ui.rvQuery).trim();
      if (!pending.length && scope !== "pending") { ui.rvPendingOnly = false; if (pendingChk) pendingChk.checked = false; }
      const onlyPend = large ? !!ui.rvPendingOnly : scope === "pending";
      const matched = draft.units.filter(u => {
        if (onlyPend && !of(u).length) return false;
        if (!onlyPend && scope === "changed" && !(u.change || u.suggest)) return false;
        if (q && !hay.get(u.id).includes(q)) return false;
        return true;
      });
      const shown = large ? matched.slice(0, ui.rvLimit) : matched;
      if (countEl) {
        countEl.textContent = matched.length > shown.length
          ? t(`Showing ${shown.length} of ${matched.length} chapters`, `Mostrando ${shown.length} de ${matched.length} capítulos`)
          : matched.length === draft.units.length
            ? `${matched.length} ${matched.length === 1 ? t("chapter", "capítulo") : t("chapters", "capítulos")}`
            : t(`${matched.length} of ${draft.units.length} chapters`, `${matched.length} de ${draft.units.length} capítulos`);
      }
      const out = [];
      for (const u of shown) {
        let node = nodeCache.get(u.id);
        if (!node) {
          node = reviewUnit(u, shown[0] === u && (onlyPend || scope === "pending") && !matched.some(x => ui.open.has("rv:" + x.id)));
          nodeCache.set(u.id, node);
        }
        out.push(node);
      }
      if (!matched.length) {
        const msg = onlyPend ? t("No pending chapters.", "No hay capítulos pendientes.")
          : q ? t("No chapters match this filter.", "Ningún capítulo coincide con el filtro.")
          : t("Nothing here.", "Nada por aquí.");
        out.push(el("p", "muted", msg));
        if (onlyPend || q) {
          out.push(row(btn(onlyPend ? t("See all chapters", "Ver todos los capítulos") : t("Clear filter", "Limpiar filtro"), () => {
            ui.rvQuery = "";
            ui.rvPendingOnly = false;
            ui.rvLimit = PAGE;
            scope = "all";
            ui.scope = "all";
            if (filterInput) filterInput.value = "";
            if (pendingChk) pendingChk.checked = false;
            syncChips();
            paintList();
            filterInput?.focus();
          })));
        }
      } else if (large && matched.length > shown.length) {
        const rem = matched.length - shown.length, step = Math.min(PAGE, rem);
        out.push(row(
          btn(t(`Show ${step} more (${rem} left)`, `Mostrar ${step} más (quedan ${rem})`), () => {
            ui.rvLimit += PAGE;
            paintList();
          }, false, { id: "review-more" }),
          btn(t(`Show all (${matched.length})`, `Ver todos (${matched.length})`), () => {
            ui.rvLimit = matched.length;
            paintList();
          }, false, { id: "review-all" }),
        ));
      }
      listWrap.replaceChildren(...out);
    };

    root.append(el("div", "chip-row", scopes.map(([k, label]) => {
      const b = btn(label, () => {
        ui.scope = k;
        scope = k;
        ui.rvLimit = PAGE;
        if (pendingChk) {
          ui.rvPendingOnly = k === "pending";
          pendingChk.checked = ui.rvPendingOnly;
        }
        syncChips();
        paintList();
      });
      b.dataset.keep = "rv-scope:" + k;
      b.className = "fchip" + (scope === k ? " on" : "");
      b.setAttribute("aria-pressed", String(scope === k));
      chipBtns.set(k, b);
      return b;
    })));
    if (large) {
      filterInput = input(t("Filter chapters…", "Filtrar capítulos…"), ui.rvQuery || "", false, { id: "review-filter", type: "search" });
      filterInput.oninput = () => {
        ui.rvQuery = filterInput.value;
        ui.rvLimit = PAGE;
        paintList();
      };
      pendingChk = el("input", "");
      pendingChk.type = "checkbox";
      pendingChk.id = "review-pending-only";
      pendingChk.checked = !!ui.rvPendingOnly;
      pendingChk.onchange = () => {
        ui.rvPendingOnly = pendingChk.checked;
        scope = pendingChk.checked ? "pending" : "all";
        ui.scope = scope;
        ui.rvLimit = PAGE;
        syncChips();
        paintList();
      };
      countEl = el("small", "muted small", "");
      countEl.id = "review-count";
      countEl.setAttribute("role", "status");
      root.append(el("div", "review-toolbar", filterInput, el("label", "toggle review-pending-toggle", pendingChk, el("span", "", t("Only pending", "Solo lo pendiente"))), countEl));
    }
    paintList();
    root.append(listWrap);
    return root;

    function reviewUnit(u, openFirst = false) {
      const todo = of(u), body = el("div", "stack fold-content"), key = "rv:" + u.id;
      const change = { new: t("New", "Nuevo"), theory: t("Text changes", "Cambia el texto"), more: t("Gains material", "Gana material") }[u.change];
      const d = el("details", "card review-unit", el("summary", "", el("span", "fh",
        el("span", "fh-mark" + (todo.length ? " warn" : " ok"), todo.length ? "!" : "✓"), el("span", "tile-title grow", u.title),
        change ? pill(change, "info") : null, u.suggest ? pill(t("Better source found", "Hay una fuente mejor"), "warn") : null,
        todo.length ? pill(many(todo.length, "pending|pending", "pendiente|pendientes"), "warn") : null)), body);
      d.dataset.unit = u.id;
      const open = ui.open.has(key) || openFirst;
      d.ontoggle = () => { if (d.open) { ui.open.add(key); if (!body.childNodes.length) fill(); } else ui.open.delete(key); };
      if (open) { d.open = true; fill(); }
      return d;

      function fill() {
        const openSources = () => {
          ui.open.add("rv-sources");
          const elSources = root.querySelector('[data-keep="mod:rv-sources"]');
          if (elSources) { elSources.open = true; elSources.scrollIntoView?.({ block: "nearest" }); }
        };
        const sourceMeta = srcKey => {
          const raw = r.sources[srcKey] || {};
          const kind = r.decisions.kinds?.[srcKey] || raw.kind || "unknown";
          const date = String(r.decisions.dates?.[srcKey] ?? raw.date ?? "").trim();
          const mRow = (u.matrix || []).find(m => m.source === srcKey);
          const oldEntry = (mRow?.reasons || []).find(([rk]) => rk === "old");
          return {
            title: name(srcKey),
            kind,
            kindLabel: (SOURCE_KIND[kind] || SOURCE_KIND.unknown)(),
            date,
            year: Number(date.match(/(?<!\d)(?:19|20)\d{2}/)?.[0]) || 0,
            old: oldEntry ? oldEntry[1] : "",
          };
        };
        const compareHint = (ma, mb) => {
          if (ma.kind === "official" && mb.kind !== "official") {
            return [t("Option A comes from official documentation; it is usually the primary reference.", "La opción A viene de documentación oficial; suele ser la referencia principal."), false];
          }
          if (mb.kind === "official" && ma.kind !== "official") {
            return [t("Option B comes from official documentation; it is usually the primary reference.", "La opción B viene de documentación oficial; suele ser la referencia principal."), false];
          }
          if (ma.year && mb.year && ma.year !== mb.year) {
            const newer = ma.year > mb.year ? "A" : "B";
            return [t(`Option ${newer} is more recent (${Math.max(ma.year, mb.year)} vs ${Math.min(ma.year, mb.year)}).`, `La opción ${newer} es más reciente (${Math.max(ma.year, mb.year)} frente a ${Math.min(ma.year, mb.year)}).`), false];
          }
          if (ma.old && !mb.old) {
            return [t(`Option A mentions outdated syntax (${ma.old}).`, `La opción A menciona sintaxis antigua (${ma.old}).`), false];
          }
          if (mb.old && !ma.old) {
            return [t(`Option B mentions outdated syntax (${mb.old}).`, `La opción B menciona sintaxis antigua (${mb.old}).`), false];
          }
          if (ma.kind === "unknown" && mb.kind === "unknown" && !ma.year && !mb.year) {
            return [t("Neither source has a type or date yet. Set them in Sources to compare better.", "Ninguna fuente tiene tipo ni fecha indicados. Ponlos en Fuentes para comparar mejor."), true];
          }
          return [t("If both apply to different versions or tools, you can choose “Both are right”.", "Si aplican a versiones o herramientas distintas, puedes elegir «Las dos valen»."), false];
        };
        for (const c of u.conflicts) {
          const ma = sourceMeta(c.a.source), mb = sourceMeta(c.b.source);
          const [hintText, needsMeta] = compareHint(ma, mb);
          const side = (k, choice, meta) => {
            const metaRow = el("span", "conflict-meta",
              el("span", "muted small", meta.title),
              pill(meta.kindLabel, meta.kind === "official" ? "ok" : ""),
              pill(meta.date || t("No date", "Sin fecha"), meta.date ? "" : "warn"),
              meta.old ? pill(t("Outdated: ", "Anticuado: ") + meta.old, "warn") : null);
            const b = el("button", "hint conflict-side" + (c.choice === choice ? " open" : " locked"),
              el("span", "hint-num", c.choice === choice ? "✓" : k.toUpperCase()),
              el("span", "conflict-copy", el("span", "", c[k].text), metaRow));
            b.type = "button";
            b.disabled = busy;
            b.dataset.side = c[k].source;
            b.onclick = () => send({ conflicts: { [c.id]: choice } });
            return b;
          };
          const handoff = ctx.ai?.handoff ? ctx.ai.handoff({
            mode: "conflict",
            topic: u.title,
            label: t("Copy doubt for a free AI", "Copiar duda para una IA gratuita"),
            conflict: { a: { text: c.a.text, ...ma }, b: { text: c.b.text, ...mb } },
            connect: false,
            primary: false,
          }) : null;
          body.append(box(el("h3", "", t("Do these agree? Pick the right one", "¿Coinciden? Elige la correcta")),
            el("p", "conflict-help", hintText),
            needsMeta ? row(btn(t("Set type and date in Sources", "Indicar tipo y fecha en Fuentes"), openSources, false, { disabled: busy })) : null,
            side("a", "a", ma), side("b", "b", mb),
            btn(t("Both are right, depending on the context", "Las dos valen, según el contexto"), () => send({ conflicts: { [c.id]: "both" } }), false, { disabled: busy }),
            handoff));
        }
        const editBox = detail(t("Edit the text", "Editar el texto"), (() => {
          const field = input(t("Explanation", "Explicación"), u.theory.text, true);
          field.rows = 8;
          // A repaint after another decision must not lose what is being written.
          field.value = ui.text[send.token + u.id] ?? u.theory.text;
          field.oninput = () => { ui.text[send.token + u.id] = field.value; };
          // The text stays here until the server has it.
          const own = async text => {
            const key = send.token + u.id, sent = ui.text[key];
            // Anything typed while it was being saved also stays.
            if (await send({ theory: { [u.id]: text } }) && ui.text[key] === sent) { delete ui.text[key]; ctx.refresh(); }
          };
          return el("div", "stack", field, row(btn(t("Use my text", "Usar mi texto"), () => own(field.value.trim() || null), false, { disabled: busy }),
            u.theory.origin === "manual" ? btn(t("Undo my text", "Deshacer mi texto"), () => own(null), false, { disabled: busy }) : null));
        })());
        const gaps = u.gaps.filter(g => g.blocking && !g.accepted);
        if (gaps.length) body.append(box(el("h3", "", t("Something is missing", "Falta algo")), p(t("This required objective has no ", "Este objetivo obligatorio no tiene ") + gaps.map(g => GAP[g.kind]()).join(t(" or ", " ni ")) + "."),
          info(t("Add material, complete the course or accept the gap for now.", "Añade material, completa el curso o acepta la laguna por ahora.")),
          row(btn(t("Accept for now", "Aceptar por ahora"), () => send({ accept: { [u.id]: [...u.gaps.filter(g => g.accepted), ...gaps].map(g => g.kind) } }), false, { disabled: busy }),
            btn(t("Complete chapter", "Completar capítulo"), () => {
              openFill(send.token, null, u.id);
              ctx.refresh();
            }, false, { disabled: busy }),
            btn(t("Edit text here", "Editar el texto aquí"), () => {
              editBox.open = true;
              editBox.scrollIntoView?.({ block: "nearest" });
              editBox.querySelector("textarea")?.focus();
            }, false, { disabled: busy }))));
        body.append(box(kicker(t("Explanation students will see", "Explicación que se verá")), u.theory.text ? rich(u.theory.text) : info("—"),
          info(u.theory.origin === "source" ? t("Main source: ", "Fuente principal: ") + name(u.theory.source) : u.review && u.review !== "done" ? t("Written with AI. Not reviewed yet.", "Escrito con IA. Sin revisar.") : origin(u.theory)),
          r.weak.some(w => w.unit === u.id) ? el("p", "note", t("Little overlap with the cited excerpts. Read it with care.", "Se parece poco a los fragmentos que cita. Léelo con atención.")) : null,
          u.review && u.review !== "done" ? btn(t("I have read it. Approve the AI content", "Lo he leído. Aprobar lo escrito con IA"), () => send({ reviewed: { [u.id]: u.review } }), true, { disabled: busy }) : null,
          editBox));
        if (u.matrix.length > 1) body.append(box(el("h3", "", t("Compare sources", "Comparar fuentes")), u.matrix.map(m => el("div", "source-row",
          el("div", "row", el("strong", "grow", name(m.source)), m.source === u.suggest ? pill(t("Scores higher", "Puntúa más"), "warn") : null, pill(Math.round(m.total * 100) + "/100"),
            m.role === "canonical" ? pill(t("Main source", "Fuente principal"), "ok") : m.theory ? btn(t("Use this one", "Usar esta"), () => send({ canonical: { [u.id]: m.source } }), false, { disabled: busy }) : null),
          score(m)))));
        const extra = draft.labs.filter(l => l.unit === u.id);
        body.append(info([many(u.examples.length, "example|examples", "ejemplo|ejemplos"), many(u.alternatives.length, "alternative|alternatives", "alternativa|alternativas"),
          many(extra.length, "practice|practices", "práctica|prácticas"), many(u.duplicates, "repeat folded|repeats folded", "repetición agrupada|repeticiones agrupadas")].join(" · ")));
        // Everything the approval covers has to be readable here.
        const written = [...[...u.examples, ...u.alternatives].filter(e => e.origin === "ai").map(e => el("div", "stack", el("strong", "", e.title),
          e.when ? p(t("When to choose it: ", "Cuándo elegirla: ") + e.when) : null, e.text ? rich(e.text) : null, e.code ? copyBox(e.code) : null)),
        ...extra.filter(l => l.origin === "ai").map(aiLab),
        u.cards.length ? el("div", "stack", el("strong", "", t("Cards", "Tarjetas")), u.cards.map(c => el("div", "", p(c.question), info(c.answer)))) : null].filter(Boolean);
        if (u.review && u.review !== "done" && written.length) body.append(detail(t("Read examples, practice and cards", "Leer ejemplos, práctica y tarjetas"), written));
        const need = el("input", "");
        need.type = "checkbox";
        need.checked = u.required;
        need.disabled = busy;
        need.onchange = () => send({ required: { [u.id]: need.checked } });
        body.append(el("div", "create-checks", el("label", "", need, t("Required objective", "Objetivo obligatorio"))));
      }
    }
  }
  function aiLab(l) {
    const list = (title, rows) => rows.length ? [info(title), el("ul", "tasks", rows.map(x => el("li", "", x)))] : [];
    return el("div", "stack", el("strong", "", KIND[l.kind]() + " · " + l.title), rich(l.statement), list(t("Tasks", "Tareas"), l.tasks), list(t("Hints", "Pistas"), StudyCoach.safeHints(l)),
      list(t("Checks", "Comprobaciones"), l.checks.map(({ id, type, label, hint, ...what }) => [label, [type, ...Object.values(what)].join(" "), hint].filter(Boolean).join(" · "))),
      [[t("Solution", "Solución"), l.solution], [t("Start again", "Volver a empezar"), l.rollback]].flatMap(([title, x]) => x ? [info(title), copyBox(x)] : []),
      l.variant ? [info(t("Paper version", "Versión en papel")), rich(l.variant)] : null);
  }
  let filling;
  function openFill(token, kind, unit) {
    filling = { token, unit, want: kind ? [kind] : null, index: 1, focus: true };
    ui.open.add("fill");
    ui.scope = "pending";
  }
  function fillPanel(draft, token, busy) {
    if (filling?.token !== token) {
      filling = { token, index: 1, ...draft.review.resumeFill };
      if (draft.review.resumeFill) ui.open.add("fill");
      else ui.open.delete("fill");
    }
    const f = filling, panel = keep("fill", detail(t("Complete the course", "Completar el curso")));
    panel.id = "course-fill";
    const content = el("div", "stack fill-content");
    panel.append(content);
    const group = draft.units.filter(u => !u.hidden && (!f.unit || u.id === f.unit));
    const missing = (u, k) => draft.review.missing?.[u.id]?.includes(k);
    const choices = [
      ["labs", "exercises", t("Exercises", "Ejercicios")],
      ["cards", "tests", t("Questions", "Preguntas")],
      ["examples", "examples", t("Examples", "Ejemplos")],
      ["theory", "summary", t("Explanation", "Explicación")],
    ];
    const parts = draft.plan?.parts || (draft.review.update && ctx.meta()?.plan?.parts);
    f.want ||= choices.filter(([k,part]) => (!parts || parts.includes(part)) && group.some(u => missing(u, k))).map(x => x[0]);
    const status = el("div", "small", f.note || "");
    status.setAttribute("role", "status");
    const ways = el("div", "stack");
    const request = (op, more) => ctx.fillRequest({ token, op, want: f.want, unit: f.unit, index: f.index, ...more });
    let sequence = 0;
    async function run(op, more) {
      const current = ++sequence;
      try {
        const data = await request(op, more);
        if (!panel.isConnected || current !== sequence) return;
        if (data.running) {
          f.preview = null;
          options.disabled = true;
          status.textContent = t("Chapters processed", "Capítulos procesados") + " · " + data.done + "/" + data.total;
          if (!ways.querySelector("#fill-stop") || data.stop) StudyFlow.still(ways, () => [
            data.stop ? info(t("Stopping after this chapter.", "Se parará al acabar este capítulo.")) :
              btn(t("Stop", "Parar"), () => run("stop"), false, { id: "fill-stop" })]);
          setTimeout(() => { if (panel.isConnected && current === sequence) run("poll"); }, 1300);
        } else if (op === "preview") {
          f.preview = data;
          StudyFlow.still(ways, () => render(data));
        } else {
          const notes = [...(data.issues || [])];
          if (data.error) notes.push(ctx.ai.why(data.error));
          if (op === "paper" && !data.added) notes.push(t("Your material does not say what its commands do, or its examples are too short to make exercises. Try with an AI.", "Tu material no explica qué hace cada comando, o sus ejemplos son muy cortos para sacar ejercicios. Prueba con una IA."));
          if (data.stop) f.stopped = true;
          if (data.added || data.done && !data.issues?.length) {
            if (op === "paste") f.index++;
            f.answer = "";
            notes.unshift(op === "paper" ? t("Exercises added", "Ejercicios añadidos") + " · " + data.added :
              t("Saved in your draft. Read and approve the AI content below.", "Guardado en tu borrador. Lee y aprueba más abajo lo escrito con IA."));
          }
          if (data.stop) notes.unshift(t("Stopped.", "Parado."));
          f.preview = null;
          f.note = notes.map(x => /[.!?…]$/.test(x) ? x : x + ".").join(" ");
          ctx.refresh();
        }
      } catch (e) {
        if (current === sequence) {
          status.textContent = e.message;
          options.disabled = busy;
          StudyFlow.still(ways, () => [btn(t("Try again", "Volver a intentar"), () => run("preview"))]);
        }
      }
    }
    function submit(op, more) {
      options.disabled = true;
      ways.querySelectorAll("button").forEach(b => b.disabled = true);
      run(op, more);
    }
    function render(data) {
      const items = [];
      if (f.want.includes("labs") && group.some(u => missing(u, "labs"))) items.push(
        row(btn(t("Create exercises without AI", "Crear ejercicios sin IA"), () => submit("paper"), false, { disabled: busy, id: "fill-paper" }),
          info(t("Uses the examples and commands in your material.", "A partir de los ejemplos y comandos de tu material."))));
      if (data.skipped) items.push(info(t("Chapters without excerpts", "Capítulos sin fragmentos") + " · " + data.skipped));
      if (!data.count) return [...items, info(!group.length ? t("Add material first.", "Añade material primero.") :
        f.want.length ? t("No more chapters to complete with this selection.", "No quedan capítulos que completar con esta selección.") :
          t("Choose what to create.", "Elige qué quieres crear."))];
      items.push(el("div", "stack tight", el("strong", "", t("With your AI", "Con tu IA")),
        data.connected ? row(info(t("Chapters", "Capítulos") + " · " + data.count + " · " + t("Queries", "Consultas") + " · " + data.count +
          " · " + t("Left today", "Quedan hoy") + " · " + data.remaining),
          btn(f.stopped ? t("Resume with your AI", "Seguir con tu IA") : t("Write them with your AI", "Escribirlos con tu IA"), () => submit("start", { count: data.count }), false,
            { disabled: busy || !data.remaining, id: "fill-start" })) :
          row(Object.assign(el("a", "btn quiet", t("Connect it in More → Your AI", "Conéctala en Más → Tu IA")), { href: "/portable/index.html?view=ai" })),
        data.connected ? info(t("Sends excerpts to your AI. Your service may charge you. You can stop and resume with the remaining chapters.",
          "Envía fragmentos a tu IA. Tu servicio puede cobrarte. Puedes parar y seguir con los capítulos pendientes.")) : null));
      const answer = el("textarea", "");
      Object.assign(answer, { id: "fill-answer", rows: 4, maxLength: 500000, value: f.answer || "" });
      const paste = btn(t("Review answer", "Revisar respuesta"), () => submit("paste", { answer: answer.value, prompt: data.prompt }),
        true, { id: "fill-read", disabled: busy || !answer.value.trim() });
      const later = btn(t("Continue later", "Seguir después"), async () => {
        try {
          await request("later");
          status.textContent = t("Saved. Reopen this draft to continue.", "Guardado. Abre este borrador para seguir.");
          later.textContent = t("Saved", "Guardado");
        } catch (e) { status.textContent = e.message; }
      });
      answer.oninput = () => { f.answer = answer.value; paste.disabled = busy || !answer.value.trim(); };
      items.push(el("div", "stack tight", el("strong", "", t("With a free AI", "Con una IA gratuita") + " · " +
        t(`Part ${f.index} of ${f.index + data.parts - 1}`, `Parte ${f.index} de ${f.index + data.parts - 1}`)),
        info(t("ChatGPT, Gemini, Claude and Copilot have free versions. Paste the text into your chat. You can continue later from your draft.",
          "ChatGPT, Gemini, Claude y Copilot tienen versión gratuita. Pega el texto en tu chat. Puedes seguir después desde tu borrador.")),
        ctx.ai.handoff({ prompt: data.prompt, connect: false, label: t("Copy the text for AI", "Copiar el texto para la IA") }),
        el("label", "stack tight", t("Paste its answer here", "Pega aquí su respuesta"), answer), row(paste, later)));
      return items;
    }
    const options = el("fieldset", "create-checks", el("legend", "", t("What is missing, and in how many chapters", "Qué falta y en cuántos capítulos")));
    options.disabled = busy;
    for (const [k,,label] of choices) {
      const n = group.filter(u => missing(u, k)).length;
      const check = Object.assign(el("input", ""), { type: "checkbox", checked: !!n && f.want.includes(k), disabled: !n, id: "fill-" + k });
      check.onchange = () => {
        f.want = check.checked ? [...f.want,k] : f.want.filter(x => x !== k);
        f.index = 1;
        f.note = f.answer = status.textContent = "";
        ways.querySelectorAll("button, textarea").forEach(b => b.disabled = true);
        run("preview");
      };
      options.append(el("label", "", check, label + " · " + n));
    }
    if (f.unit) content.append(row(el("strong", "", group[0]?.title), btn(t("All chapters", "Todos los capítulos"), () => {
      openFill(token); ctx.refresh();
    })));
    content.append(options, status, ways);
    if (draft.review.spoken && !f.unit) content.append(notesBlock(draft, token, busy, panel));
    if (panel.open && f.preview) ways.append(...render(f.preview));
    const load = () => {
      if (!panel.open) { if (!ways.querySelector("#fill-stop")) sequence = 0; return; }
      if (panel.isConnected && !sequence) run("preview");
    };
    panel.addEventListener("toggle", load);
    if (panel.open) requestAnimationFrame(() => {
      load();
      if (f.focus && panel.isConnected) { f.focus = false; panel.scrollIntoView({ block: "start" }); }
    });
    return panel;
  }
  // Chapters that only carry what the teacher said: the AI turns them into notes, to be approved as the rest.
  function notesBlock(draft, token, busy, panel) {
    const box_ = el("div", "stack tight"), note = el("div", "small");
    note.setAttribute("role", "status");
    const go = btn(t("Write notes with your AI", "Redactar apuntes con tu IA"), () => run("start"), false, { disabled: true, id: "notes-start" });
    const extra = el("div", "small muted");
    box_.append(el("strong", "", t("Chapters that are only the class as spoken", "Capítulos que son la clase tal como se habló") + " · " + draft.review.spoken), extra, row(go), note);
    const send = op => ctx.fillRequest({ token, op, clean: true });
    async function run(op) {
      try {
        if (op === "start") go.disabled = true;
        const data = await send(op);
        if (!box_.isConnected) return;
        if (data.running) {
          go.disabled = true;
          note.textContent = t("Chapters processed", "Capítulos procesados") + " · " + data.done + "/" + data.total;
          if (!box_.querySelector("#notes-stop")) box_.append(btn(t("Stop", "Parar"), () => send("stop"), false, { id: "notes-stop" }));
          setTimeout(() => { if (box_.isConnected) run("poll"); }, 1500);
        } else if (op === "preview") {
          go.disabled = busy || !data.connected || !data.remaining || !data.count;
          extra.textContent = data.connected
            ? t("Queries", "Consultas") + " · " + data.queries + " · " + t("Left today", "Quedan hoy") + " · " + data.remaining + ". " +
              t("Sends the transcripts to your AI; free services may keep them to train their models.", "Envía las transcripciones a tu IA; los servicios gratuitos pueden guardarlas para entrenar sus modelos.")
            : t("Connect an AI in More → Your AI. Gemini, Groq and OpenRouter have free keys, and Ollama runs on your own machine.",
              "Conecta una IA en Más → Tu IA. Gemini, Groq y OpenRouter dan claves gratuitas, y Ollama funciona en tu propio equipo.");
        } else {
          if (data.error) ui.notesNote = ctx.ai.why(data.error);
          ctx.refresh();
        }
      } catch (e) { note.textContent = e.message; }
    }
    if (ui.notesNote) { note.textContent = ui.notesNote; ui.notesNote = ""; }
    const load = () => { if (panel.open && box_.isConnected && !box_.dataset.loaded) { box_.dataset.loaded = "1"; run("preview"); } };
    panel.addEventListener("toggle", load);
    if (panel.open) requestAnimationFrame(load);
    return box_;
  }
  function aiPanel(draft, token, apply) {
    const status = info(ui.note || "");
    status.setAttribute("role", "status");
    const fail = (name, e) => { ui.note = name + netMsg(e); ctx.refresh(); };
    const file = el("input", "");
    file.type = "file";
    file.accept = ".json,application/json";
    file.id = "proposal-file";
    file.setAttribute("aria-label", t("AI answer", "Respuesta de la IA"));
    file.onchange = async () => {
      const f = file.files[0];
      if (!f) return;
      try {
        if (f.size > 3500000) throw Error(t("File too large", "Archivo demasiado grande"));
        const raw = (await f.text()).trim().replace(/^```(?:json)?\s*|\s*```$/g, "");
        ui.note = "";
        await apply("proposal", { proposal: JSON.parse(raw) });
        ui.open.delete("rv-ai");
        ctx.refresh();
      } catch (e) {
        const err = e instanceof SyntaxError ? Error(t("Invalid file.", "Archivo no válido.")) : e;
        fail(t("Answer rejected. ", "Respuesta rechazada. "), err);
      } finally { file.value = ""; }
    };
    return keep("rv-ai", detail(t("Advanced · Exchange files", "Avanzado · Intercambiar archivos"),
      p(t("Download the file and load the answer here.",
        "Descarga el archivo y carga aquí la respuesta.")),
      draft.review.included ? row(btn(t("Use the answer included with the material", "Usar la respuesta incluida con el material"), async () => {
        try { ui.note = ""; await apply("proposal", { included: true }); ui.open.delete("rv-ai"); ctx.refresh(); }
        catch (e) { fail(t("Answer rejected. ", "Respuesta rechazada. "), e); }
      }, false, { id: "use-included" })) : null,
      info(t("The file contains excerpts of your material. Share it only where you may.", "El archivo contiene fragmentos de tu material. Compártelo solo donde puedas.")),
      row(btn(t("Download file", "Descargar archivo"), async () => {
        try {
          const r = await fetch("/api/import/brief", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token }) });
          if (!r.ok) throw Error(`HTTP ${r.status}`);
          const a = el("a", "");
          a.href = URL.createObjectURL(await r.blob());
          a.download = draft.id + ".brief.json";
          a.click();
          setTimeout(() => URL.revokeObjectURL(a.href), 30000);
        } catch (e) { fail("", e); }
      }, false, { id: "download-brief" })), el("label", "small muted", t("Load the answer", "Cargar la respuesta"), file), status));
  }

  function openLab(id) {
    ui.kind = "";
    ui.open.add(id);
    ctx.show("labs", id);
    ctx.view.querySelector(`[data-lab="${id}"]`)?.scrollIntoView({ block: "center" });
  }

  function openReviewSources() {
    ui.open.add("rv-sources");
  }

  return { exerciseContext, openFill, path, themes, themeCard, openTheme, photo, coverage, labs: labsView, target: targetView, handsOn: machines.handsOn, review, openReviewSources, loadEnv, done, updated, nextUnit, nextLab, themeOf, openLab };
};
