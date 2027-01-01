"use strict";
// A study session from the first tap until the learner says so, and the motion of the pages.
window.StudyFlow = (() => {
  const { el, button, icon, t, time } = StudyAcademy;
  const LIMITS = [0, 10, 25, 45], AWAY = 20 * 60000;
  // One mini-mock. Long enough for a block in the terminal, and an overnight
  // lab tab cannot add the whole night. Theory still uses AWAY.
  const LAB_CAP = 90 * 60000;
  const hands = () => document.body?.dataset?.clock === "lab";
  const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  let app = null, run = null, node = null, tick = 0, asked = false, ran = false;

  function get(key) { try { return JSON.parse(localStorage.getItem(key)); } catch { return null; } }
  function set(key, value) { try { value == null ? localStorage.removeItem(key) : localStorage.setItem(key, JSON.stringify(value)); } catch {} }

  // Only count an interval witnessed on this browser. Never infer study
  // time from the gap between a crash and the next visit.
  function pausedTimer(id, timer, time) {
    let acc = Number.isFinite(timer?.acc) ? Math.max(0, timer.acc) : 0;
    if (timer?.running && Number.isFinite(timer.start)) {
      const mark = get("study-clock:" + id);
      if (mark?.start === timer.start && Number.isFinite(mark.at) && mark.at > timer.start && mark.at <= Date.now()) {
        const seconds = Math.min(14400, (mark.at - timer.start) / 1000);
        StudyAcademy.spread(time, timer.start, seconds);
        acc += seconds;
      }
    }
    return { running: false, start: null, acc };
  }

  // ---- how long ----
  // 0 is "at my own pace": no countdown and no end. It is where everybody starts.
  const limit = () => LIMITS.includes(get("study-limit")) ? get("study-limit") : 0;
  const name = m => m ? m + " min" : t("At my own pace", "A mi ritmo");
  let unfolded = false;
  // One quiet line. The choices only show up when somebody asks for them.
  function pace(changed) {
    const now = limit(), box = el("div", "pace" + (unfolded ? " open" : "")), said = button("pace-now", () => { unfolded = !unfolded; box.classList.toggle("open", unfolded); said.setAttribute("aria-expanded", String(unfolded)); },
      icon("clock"), el("span", "", name(now)), el("span", "pace-more", t("Change", "Cambiar")));
    said.setAttribute("aria-expanded", String(unfolded));
    const row = el("div", "times", LIMITS.map(m => {
      const b = button(m === now ? "on" : "", () => {
        set("study-limit", m);
        unfolded = false;
        if (run) { run.limit = m; run.told = false; keep(); }
        changed();
        paint();
        document.querySelector(".pace-now")?.focus({ preventScroll: true });
      }, name(m));
      b.dataset.minutes = m;
      b.setAttribute("aria-pressed", String(m === now));
      return b;
    }));
    row.setAttribute("role", "group");
    row.setAttribute("aria-label", t("Time you have", "Tiempo que tienes"));
    box.append(said, el("div", "pace-body", row));
    return box;
  }

  // ---- the session ----
  // app: {id, steps(seen, limit), elapsed(), running(), toggle(), later(ms), save(what, minutes), forget(), home(), counts(), picture(), extra()}
  // steps: {key, title, go...}, the most urgent first. extra: more fields for the last page, {node, save()}.
  const key = () => "study-run:" + app.id, beat = () => "study-beat:" + app.id;
  const keep = () => set(key(), run);
  const live = () => !!app && (app.running() || app.elapsed() >= 1);
  const clock = s => (s >= 3600 ? Math.floor(s / 3600) + ":" + String(Math.floor(s / 60) % 60).padStart(2, "0") : String(Math.floor(s / 60))) + ":" + String(Math.floor(s) % 60).padStart(2, "0");
  function setup(hooks) {
    app = hooks;
    const old = get(key());
    run = live() ? { limit: limit(), seen: [], from: app.counts(), ...old } : null;
    // Finished on another device: nothing of it is left here.
    if (!run) { set(key(), null); set(beat(), null); }
    else if (!run.lights) run.lights = app.lights?.() || {};
    ran = app.running();
    paint();
  }
  // The time still to come. Once the limit is met it does not matter any more.
  const left = () => run?.limit ? Math.max(0, Math.round(run.limit - app.elapsed() / 60)) : 0;
  // What comes after the last thing: review, chapter, practice and round again. Nothing repeats at once.
  function pick() {
    const all = app.steps(run.seen, left()), but = n => all.filter(s => !run.seen.slice(-n).includes(s.key)), kind = s => s.split(":")[0];
    // With little left to do, it is enough not to repeat the last one.
    const steps = but(3).length ? but(3) : but(1);
    const last = run.seen.length ? steps.findIndex(s => kind(s.key) === kind(run.seen.at(-1))) : -1;
    return steps[last + 1] || steps[0];
  }
  function go(step) {
    run.seen = [...run.seen, step.key].slice(-60);
    keep();
    step.go();
    paint();
  }
  function open() {
    if (!run) run = { limit: limit(), seen: [], from: app.counts(), lights: app.lights?.() || {} };
    if (!run.lights) run.lights = app.lights?.() || {};
    if (!app.running()) app.toggle();
    keep();
    paint();
  }
  function start(step) {
    open();
    // Coming back opens what was left half done.
    step ||= app.steps([], left()).find(s => s.key === run.seen.at(-1)) || pick();
    if (step) go(step); else finish(true);
  }
  function forward() {
    const step = pick();
    if (step) go(step); else finish(true);
  }
  // The full-screen layer. One question, then the close. Esc always leaves it.
  let layer = null, cleanup = null, onLeave = null, typing = null, escapeTo = null;
  function unmount(why) {
    const leave = why === "leave" ? onLeave : null;
    onLeave = null;
    escapeTo = null;
    typing = null;
    cleanup?.();
    cleanup = null;
    dropLiving();
    layer?.remove();
    layer = null;
    document.body.classList.remove("session-on");
    document.querySelector(".shell")?.removeAttribute("inert");
    document.querySelector(".flow")?.removeAttribute("inert");
    leave?.();
    if (!layer) paint();
  }
  function mount(node, leave, extra) {
    if (layer) unmount("replace");
    layer = node;
    onLeave = leave || null;
    cleanup = extra || null;
    document.body.classList.add("session-on");
    document.body.append(node);
    paint();
    document.querySelector(".shell")?.setAttribute("inert", "");
    document.querySelector(".flow")?.setAttribute("inert", "");
  }
  function dismiss() { if (layer) unmount("leave"); }
  function trap(e) {
    if (e.key !== "Tab" || !layer) return;
    const list = [...layer.querySelectorAll("button, input, textarea, a, summary")].filter(x => !x.disabled && x.getClientRects().length);
    if (!list.length) return;
    const first = list[0], last = list.at(-1);
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  }
  document.addEventListener("keydown", e => {
    if (!layer?.isConnected) return;
    if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); if (escapeTo) escapeTo(); else unmount("leave"); return; }
    trap(e);
    if (typing && typing(e)) { e.preventDefault(); e.stopPropagation(); }
  }, true);
  const nodes = (...list) => list.flat().filter(n => n != null && n !== false && n !== "");
  let livingCtl = null;
  function dropLiving() {
    const ctl = livingCtl;
    livingCtl = null;
    try { ctl?.destroy?.(); } catch { /* the layer is going away anyway */ }
  }
  function paintLiving(host, extra) {
    const draw = window.living || (typeof window.StudyLiving === "function" ? window.StudyLiving : window.StudyLiving?.living);
    if (typeof draw !== "function" || !host) return;
    const opts = {
      photo: app?.picture?.() || "",
      focus: app?.focus?.() || "",
      color: app?.color?.() || "",
      title: app?.title?.() || "",
      lang: app?.lang?.() === "en" ? "en" : "es",
      pieces: app?.pieces?.() || [],
      size: "band",
      ...extra,
    };
    if (livingCtl?.el && host.contains(livingCtl.el)) { livingCtl.update(opts); return; }
    dropLiving();
    const made = draw(host, opts);
    livingCtl = made && typeof made.update === "function" ? made : null;
  }
  // Review and chapter questions: the photo of the chapter fills the screen and the question is written on it.
  function paintShot(host, item) {
    const picture = app?.photoOf?.(item) || app?.picture?.();
    if (!picture || !window.StudyPhotos) return host.replaceChildren();
    const shot = StudyPhotos.img(picture, { big: true }), old = host.lastElementChild;
    if (old && old.dataset.shot === shot.src) return;
    shot.dataset.shot = shot.src;
    for (const x of [...host.children]) if (x !== old) x.remove();
    host.append(shot);
    if (!old || calm()) return old?.remove();
    shot.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 260, easing: "ease-out" }).finished.catch(() => {}).then(() => old.remove());
  }
  const looksCommand = text => {
    const s = String(text || "").trim();
    if (!s) return false;
    return s.includes("\n") || /^[$#]|^\/[a-z0-9_.-]+|^(sudo |systemctl |ip |ls |cd |cp |mv |rm |mkdir |grep |awk |sed |cat |head |tail |chmod |chown |chgrp |id |groups |find |tar |ssh |scp |curl |wget |dnf |apt |rpm |git |nmcli |ss |ps |kill |journalctl |firewall-cmd |kubectl |oc |helm |ansible|terraform |virsh |pct |qm |semanage |restorecon |lvcreate |vgcreate |pvcreate |mkfs|mount |umount |useradd |usermod |groupadd |crontab |docker |podman |SELECT |INSERT |UPDATE |DELETE |show |get |set |diagnose )/i.test(s);
  };
  const isTemplateQ = q => /^(Resume el punto clave de |Summarise the key point of )/i.test(String(q || "").trim()) || /(?:\.{3}|…)\s*$/.test(String(q || "").trim());
  const displayQuestion = (item, chTitle) => {
    const raw = String(item?.question || "").trim();
    if (!raw || !isTemplateQ(raw)) return raw;
    let subject = String(chTitle || "").trim();
    if (!subject) {
      const stripped = raw.replace(/^(Resume el punto clave de |Summarise the key point of )/i, "").trim();
      subject = stripped.split(" · ")[0].replace(/[.…]+$/, "").trim();
    }
    if (subject) return t(`What is the core idea of “${subject}”?`, `¿Qué es lo esencial de «${subject}»?`);
    return raw.split(" · ")[0].replace(/[.…]+$/, "").trim() || raw;
  };
  function round(opts) {
    const items = (opts?.items || []).filter(Boolean);
    if (!items.length) { opts?.onLeave?.([]); return; }
    let pending = items.map((_, i) => i), misses = {}, hits = 0, graded = 0, missedItem = null, ended = false;
    const reduce = calm();
    const node = el("section", "session session-study");
    node.setAttribute("role", "dialog");
    node.setAttribute("aria-modal", "true");
    node.setAttribute("aria-label", opts.label || t("Study session", "Sesión de estudio"));
    const count = el("p", "session-count");
    const clock = opts.seconds ? el("span", "session-clock", "") : null;
    const line = el("div", "session-line", el("i"));
    line.setAttribute("role", "progressbar");
    line.setAttribute("aria-valuemin", "0");
    line.setAttribute("aria-valuemax", String(items.length));
    const liveText = el("div", "visually-hidden");
    liveText.setAttribute("role", "status");
    const photoHost = el("div", "session-bg");
    const scrim = el("div", "session-scrim");
    scrim.setAttribute("aria-hidden", "true");
    const panel = el("article", "session-panel");
    const rim = el("div", "session-rim", el("i"), el("i"), el("i"), el("i"));
    rim.setAttribute("aria-hidden", "true");
    const top = el("header", "session-top",
      button("session-leave", () => unmount("leave"), icon("back"), el("span", "", t("Leave", "Salir")), el("kbd", "", "Esc")),
      clock,
      count);
    const body = el("div", "session-center", panel);
    node.append(photoHost, scrim, rim, top, line, body, liveText);
    let ticker = 0;
    const stopClock = () => { clearInterval(ticker); ticker = 0; };
    const end = timeUp => {
      if (ended) return;
      ended = true;
      stopClock();
      typing = null;
      pending = [];
      line.firstChild.style.width = "100%";
      line.setAttribute("aria-valuenow", String(items.length));
      count.replaceChildren(String(items.length), el("span", "", " / " + items.length));
      const next = button("btn session-focus", () => {
        unmount("replace");
        if (live()) forward(); else app.home();
      }, live() ? t("Continue", "Seguir") : t("Back to plan", "Volver al plan"));
      const stop = live() ? button("btn quiet", () => finish(), t("Finish session", "Terminar sesión")) : null;
      panel.classList.remove("is-missed");
      panel.replaceChildren(...nodes(
        opts.label ? el("p", "session-kicker", opts.label) : null,
        el("h2", "session-q", timeUp ? t("Time is up", "Se acabó el tiempo") : graded || skipped ? t("Round complete", "Ronda completada") : t("Nothing pending", "Nada pendiente")),
        graded ? el("p", "session-end-stat", hits + " / " + (items.length-skipped) + " " + t("remembered", "recordadas")) : null,
        skipped ? el("p", "session-later", t(skipped + " to check. They come back tomorrow.", skipped + " por comprobar. Vuelven mañana.")) : null,
        el("div", "session-actions", next, stop)));
      next.focus({ preventScroll: true });
    };
    if (opts.seconds) {
      const deadline = Date.now() + opts.seconds * 1000;
      const tick = () => {
        const s = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
        if (clock) clock.textContent = Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
        if (!s) end(true);
      };
      ticker = setInterval(tick, 250);
      tick();
    }
    const paintLine = () => {
      const done = items.length - pending.length;
      line.firstChild.style.width = Math.round(100 * done / items.length) + "%";
      line.setAttribute("aria-valuenow", String(done));
      count.replaceChildren(String(Math.min(done + 1, items.length)), el("span", "", " / " + items.length));
    };
    let result=null, skipped=0;
    const scored=new Set();
    let attemptId={};
    function mark(item,r) {
      if(ended || result) return;
      result=r;
      const ok=r.verdict==="right";
      if(r.verdict==="unsure") {
        // Neither known nor missed: it keeps its level and comes back tomorrow.
        if(!scored.has(item)) { skipped++; opts.grade?.(item,null); }
        pending.shift();
      }
      else {
        if(!scored.has(item)) {
          opts.grade?.(item,ok);
          scored.add(item);
          graded++;
          if(ok) hits++;
        }
        const moved=window.StudySession?.step(pending,misses,ok) || {pending:pending.slice(1),misses};
        pending=moved.pending;
        misses=moved.misses;
      }
      missedItem=item;
      liveText.textContent=StudyAcademy.gradeLabel(r.verdict);
      draw();
    }
    function advance() {
      if(!result || ended) return;
      result=missedItem=null;
      attemptId={};
      if(pending.length) draw(); else end(false);
    }
    function handleKey(e) {
      if(ended || e.ctrlKey || e.metaKey || e.altKey || e.target.closest?.("input,textarea,button,select,.ai-help")) return false;
      if(result && (e.key===" " || e.key==="Enter")) { if(!e.repeat) advance(); return true; }
      return false;
    }
    function draw() {
      if(!missedItem) paintLine();
      const item=missedItem||items[pending[0]];
      if(!item) return end(false);
      const chTitle=app?.chapterTitle?.(item)||"", question=displayQuestion(item,chTitle);
      if(!result) paintShot(photoHost,item);
      const kickerRow=el("div","session-kicker-row",
        opts.label?el("span","session-kicker",opts.label):null,
        item.written?el("span","session-chapter",t("Written with AI","Escrito con IA")):null,
        chTitle?el("span","session-chapter",chTitle):null);
      const next=button("btn session-focus",advance,t("Continue","Seguir"));
      next.onkeydown=e=>{ if(e.repeat && (e.key==="Enter" || e.key===" ")) e.preventDefault(); };
      panel.replaceChildren(...nodes(kickerRow,el("h2","session-q"+(question.length>90?" is-long":""),...StudyAcademy.ticks(question)),
        result ? el("div","grade-review",
          StudyAcademy.said(result.verdict,result.reason,item,result.response),
          el("div","session-a"+(looksCommand(item.answer)?" is-code":""),StudyAcademy.solution(item.answer,result.form)),
          ["wrong","empty","almost"].includes(result.verdict)?el("p","session-later",t("It will come back in a bit.","Volverá en un rato.")):null,next)
          : StudyAcademy.reviewField(item,opts.pool||items,(r,value)=>mark(item,{...r,response:value})),
        app?.tutor?.({...item,attemptId,attempt:()=>result ? result.response||"" : panel.querySelector(".grade-input")?.value||""})));
      if(result) next.focus({preventScroll:true});
      else {
        body.scrollTop=0;
        if(!matchMedia("(pointer: coarse)").matches) panel.querySelector(".grade-input")?.focus({preventScroll:true});
      }
    }
    mount(node, () => { stopClock(); opts.onLeave?.(pending.map(i=>items[i])); }, stopClock);
    typing = handleKey;
    escapeTo = () => unmount("leave");
    draw();
  }
  function finish(empty = false) {
    const seconds = app.elapsed(), now = app.counts(), from = run?.from || now, was = app.running();
    const figures = [[now.chapters - from.chapters, t("chapter|chapters", "capítulo|capítulos")], [now.cards - from.cards, t("card|cards", "tarjeta|tarjetas")], [now.labs - from.labs, t("exercise|exercises", "ejercicio|ejercicios")]]
      .filter(x => x[0] > 0).map(([n, w]) => [n, w.split("|")[n === 1 ? 0 : 1]]);
    if (was) app.toggle();
    const closeRun = () => { run = null; set(key(), null); set(beat(), null); paint(); };
    // Opened by mistake, or with nothing to do: nothing to tell and nothing to save.
    if (seconds < 60 && !figures.length) {
      if (layer) unmount("replace");
      app.forget();
      closeRun();
      app.home();
      return empty && cheer(t("Nothing else pending", "No queda nada pendiente"), t("Come back whenever you like.", "Vuelve cuando quieras."));
    }
    const pieces = app.pieces?.() || [];
    const before = run?.lights || {};
    const rules = window.StudySession;
    const gain = rules ? rules.gained(before, pieces) : { fresh: [], restored: [], moved: [] };
    const hook = app.hook?.(pieces) || null;
    const reveal = rules ? rules.won(before, pieces) : [];
    const minutes = Math.max(1, Math.round(seconds / 60));
    const cardsN = Math.max(0, now.cards - from.cards);
    const earned = reveal.length;
    // Each thing by its name: finished is not the same as reviewed, nor as one card further.
    const chapters = n => n + " " + (n === 1 ? t("chapter", "capítulo") : t("chapters", "capítulos"));
    const { fresh, restored, moved } = gain;
    const lead = earned > 0
      ? t("Session complete", "Sesión completada")
      : cardsN ? t("Honest check-in", "Resumen de hoy")
      : empty ? t("Nothing else pending", "No queda nada pendiente") : t("Time logged", "Rato dedicado");
    const headline = fresh.length ? t("Today you lit ", "Hoy has encendido ") + chapters(fresh.length)
      : restored.length ? t("You brought the colour back to ", "Has devuelto el color a ") + chapters(restored.length)
      : moved.length ? t("You moved forward in ", "Has avanzado en ") + chapters(moved.length)
      : cardsN ? t(`Reviewed ${cardsN} ${cardsN === 1 ? "card" : "cards"}`, `Has repasado ${cardsN} ${cardsN === 1 ? "tarjeta" : "tarjetas"}`)
      : t(`${time(minutes)} with ${app.title?.() || "the course"}`, `${time(minutes)} con ${app.title?.() || "el curso"}`);
    const told = [[t("Finished", "Terminado"), fresh], [t("Fresh again", "Otra vez al día"), restored], [t("On the way", "En marcha"), moved]]
      .filter(([, x]) => x.length).map(([name, x]) => name + ": " + x.join(" · "));
    const summaryLine = told.length ? el("span", "", ...told.flatMap((x, i) => i ? [el("br", ""), x] : [x]))
      : cardsN
        ? t("No full chapter lit yet — a little more and the next one lights up.", "Ningún capítulo completo todavía: un poco más y se enciende el siguiente.")
        : t("No new chapter lit today yet. Pick up where you left off whenever you like.", "Hoy aún no se ha encendido ningún capítulo. Cuando quieras, sigues donde lo dejaste.");
    const own = app.extra?.();
    const what = el("input", "session-note");
    what.id = "session-what";
    what.maxLength = 300;
    what.placeholder = t("A short note for yourself", "Una nota breve para ti");
    what.setAttribute("aria-label", what.placeholder);
    const noteFold = el("details", "session-note-fold",
      el("summary", "", t("Add optional note", "Añadir nota opcional")),
      what);
    const shouldReveal = earned > 0 && !calm();
    const node = el("section", "session session-close" + (shouldReveal ? " is-revealing" : ""));
    node.setAttribute("role", "dialog");
    node.setAttribute("aria-modal", "true");
    node.setAttribute("aria-label", t("Your session", "Tu sesión"));
    const photoHost = el("div", "session-bg");
    const scrim = el("div", "session-close-scrim");
    scrim.setAttribute("aria-hidden", "true");
    const stay = () => {
      if (run && was && !app.running()) app.toggle();
      if (run) { run.lights = app.lights?.() || run.lights; keep(); }
      const next = hook;
      unmount("replace");
      if (next && app.openHook) app.openHook(next);
      else if (run) { const step = pick(); if (step) go(step); else paint(); }
      else app.home();
    };
    const stop = () => {
      own?.save();
      app.save(what.value.trim().slice(0, 300), minutes);
      closeRun();
      unmount("replace");
      app.home();
    };
    const follow = button("btn session-focus", stay, t("Continue now", "Seguir ahora"));
    follow.id = "session-next";
    const tomorrow = button("btn quiet", stop, t("Until tomorrow", "Hasta mañana"));
    tomorrow.id = "session-save";
    const hookBlock = hook ? el("div", "session-hook-card",
      el("p", "session-hook-kicker", hook.title ? t("Next chapter · ", "Siguiente capítulo · ") + hook.title : t("Next chapter", "Siguiente capítulo")),
      el("p", "session-hook-q", hook.question),
      el("div", "session-actions", follow, tomorrow),
      noteFold,
      own?.node || "") : el("div", "session-hook-card",
      el("div", "session-actions", follow, tomorrow),
      noteFold,
      own?.node || "");
    const endOverlay = el("div", "session-end-overlay",
      el("div", "session-end-copy",
        el("p", "session-close-kicker", lead),
        el("h2", "session-close-title", headline),
        el("p", "session-close-sub", summaryLine)),
      hookBlock);
    node.append(photoHost, scrim,
      el("header", "session-top", button("session-leave", stop, icon("back"), el("span", "", t("Leave", "Salir")), el("kbd", "", "Esc"))),
      endOverlay);
    let revealDoneTimer = 0;
    const finishReveal = () => {
      clearTimeout(revealDoneTimer);
      node.classList.remove("is-revealing");
      follow.focus({ preventScroll: true });
    };
    mount(node, null, () => clearTimeout(revealDoneTimer));
    escapeTo = stop;
    paintLiving(photoHost, { pieces, size: "hero", caption: false, interactive: false, parallax: false, reveal, revealStep: 220 });
    if (shouldReveal) {
      node.addEventListener("click", finishReveal, { once: true });
      revealDoneTimer = setTimeout(finishReveal, Math.min(1150, 340 + reveal.length * 220));
    } else {
      follow.focus({ preventScroll: true });
    }
  }
  // Inactivity pauses the clock automatically instead of interrupting with a dialog.
  function away() {
    if (!app || !run || !app.running() || asked) return;
    // The clock may have been started on another device, later than the last sign of life here.
    const last = get(beat()), gap = last ? Math.min(Date.now() - last, app.elapsed() * 1000) : 0;
    if (gap < AWAY) return set(beat(), Date.now());
    asked = true;
    try {
      app.later(gap);
      if (app.running()) app.toggle();
      set(beat(), Date.now());
      paint();
      cheer(
        t("Timer paused for inactivity", "Reloj en pausa por inactividad"),
        t("Away time was not counted (", "No se ha contado el tiempo sin actividad (") + time(Math.round(gap / 60000)) + ")."
      );
    } finally {
      asked = false;
    }
  }
  function face() {
    if (!node?.isConnected || !run) return;
    const s = app.elapsed(), goal = run.limit * 60;
    node.querySelector("b").textContent = clock(s);
    node.style.setProperty("--done", goal ? Math.min(1, s / goal) : 0);
    node.classList.toggle("free", !goal);
    node.classList.toggle("met", !!goal && s >= goal);
    if (goal && s >= goal && !run.told) {
      run.told = true;
      keep();
      cheer(t("That is your ", "Ya llevas tus ") + run.limit + " min", t("Stop here or keep going, as you like.", "Déjalo aquí o sigue, como quieras."));
    }
  }
  // The bar goes with the learner from page to page. It never stops anything by itself.
  function paint() {
    clearInterval(tick);
    if (run && !live()) run = null;
    if (!run && live()) { run = { limit: limit(), seen: [], from: app.counts(), lights: app.lights?.() || {}, ...get(key()) }; keep(); }
    document.body.classList.toggle("has-flow", !!run);
    if (!run) { node?.remove(); node = null; ran = false; return; }
    // However it starts again, the pause was not time away.
    if (app.running() && !ran) set(beat(), Date.now());
    ran = app.running();
    const on = ran, at = node?.contains(document.activeElement) ? document.activeElement.dataset.flow : "", fresh = !node;
    node ||= el("section", "flow");
    node.setAttribute("aria-label", t("Study session", "Sesión de estudio"));
    const play = button("flow-play", () => { app.toggle(); paint(); }, icon(on ? "pause" : "play")), next = button("flow-next", forward, t("Next", "Siguiente")), end = button("flow-stop", () => finish(), t("Finish", "Terminar"));
    play.setAttribute("aria-label", on ? t("Pause", "Pausar") : t("Resume", "Seguir"));
    for (const [k, b] of Object.entries({ play, next, end })) b.dataset.flow = k;
    node.classList.toggle("on", on);
    node.replaceChildren(play, el("span", "flow-time", el("b", ""), el("small", "", run.limit ? t("of ", "de ") + run.limit + " min" : name(0))), next, end);
    if (!node.isConnected) {
      const header = document.querySelector(".main-col > header");
      if (header) header.after(node);
      else document.body.append(node);
    }
    if (document.body.classList.contains("session-on")) node.setAttribute("inert", "");
    else node.removeAttribute("inert");
    if (at) node.querySelector(`[data-flow="${at}"]`)?.focus({ preventScroll: true });
    if (fresh && !calm() && !document.body.classList.contains("still")) node.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 180, easing: "ease-out" });
    face();
    if (on) tick = setInterval(() => {
      face();
      // Hidden on purpose: a lab beat that kept moving would never hit the cap.
      if (document.hidden || asked || !app.running()) return;
      const last = get(beat()), now = Date.now();
      // In sight next to the terminal: the beat waits, so a forgotten lab stops at the cap.
      if (hands() && last && document.hasFocus?.() === false) {
        if (now - last >= LAB_CAP) { settleLab(now); pauseClock(); }
        else witness(now);
        return;
      }
      if (hands()) settleLab(now);
      else if (last && now - last >= AWAY) return away();
      if (!last || now - last > 10000) set(beat(), now);
      witness(now);
    }, 1000);
  }
  // Drop the part of a lab gap past LAB_CAP. The clock stays running.
  function settleLab(now) {
    if (!hands() || !app?.running() || !run || asked) return;
    const last = get(beat());
    const gap = last ? Math.min(now - last, Math.max(0, app.elapsed()) * 1000) : 0;
    if (gap <= LAB_CAP) return;
    asked = true;
    // The mark moves with it: the same gap is never dropped twice.
    try { app.later(gap - LAB_CAP); set(beat(), now - LAB_CAP); }
    finally { asked = false; }
  }
  function witness(now) {
    const start = app?.started?.();
    if (app?.running() && Number.isFinite(start)) set("study-clock:" + app.id, { start, at: now });
  }
  function pauseClock() {
    if (!app?.running()) return;
    app.toggle();
    paint();
  }
  // Theory pauses as soon as the window or the tab is left. A lab does not:
  // the work is in the terminal. Closing the page always pauses, so time
  // with the app gone is not study, and the mark stops at this moment.
  window.addEventListener("blur", () => { if (!hands()) pauseClock(); });
  window.addEventListener("focus", () => {
    if (!hands() || !app?.running()) return;
    const now = Date.now();
    settleLab(now);
    set(beat(), now);
  });
  window.addEventListener("pagehide", () => {
    const now = Date.now();
    settleLab(now);
    witness(now);
    pauseClock();
  });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) { if (!hands()) pauseClock(); return; }
    if (!hands()) return;
    const now = Date.now();
    settleLab(now);
    if (app?.running() && document.hasFocus?.() !== false) set(beat(), now);
    witness(now);
    face();
  });

  // ---- quiet repaint ----
  let stillDepth = 0, stillSeq = 0, lastPressed = null, lastPressedAt = 0;
  const minHeightGuards = new WeakMap();
  const normText = s => String(s || "").replace(/\s+/g, " ").trim();
  const cssEsc = s => (typeof CSS !== "undefined" && CSS.escape) ? CSS.escape(s) : String(s).replace(/["\\]/g, "\\$&");
  const recordPress = e => {
    const target = e.target?.closest?.("button, a, summary, input, select, textarea, [data-keep]");
    if (target) { lastPressed = target; lastPressedAt = performance.now(); }
  };
  document.addEventListener?.("pointerdown", recordPress, { capture: true, passive: true });
  document.addEventListener?.("click", recordPress, { capture: true, passive: true });
  function clearMinHeight(host) {
    if (!host) return;
    const prev = minHeightGuards.get(host);
    if (prev) { window.removeEventListener?.("scroll", prev); minHeightGuards.delete(host); }
    host.style.minHeight = "";
  }
  function isPinned(el, root) {
    for (let n = el; n && n !== root && n !== document.body && n !== document.documentElement; n = n.parentElement) {
      const pos = getComputedStyle(n).position;
      if (pos === "fixed" || pos === "sticky") return true;
    }
    return false;
  }
  // What the line of a repeated button says: ten "Delete" are told apart by what each one deletes.
  const rowOf = x => normText((x.closest("li, tr, article, .row, .card") || x.parentElement)?.querySelector("b, h2, h3, h4, a, td")?.textContent).slice(0, 80);
  // A list that changed: its place no longer says which one it was.
  function sameOf(list, desc) {
    const x = list.length === desc.of ? list[desc.nth] : null;
    return x && (desc.of === 1 || rowOf(x) === desc.row) ? x : null;
  }
  function describeEl(host, target) {
    if (!target || !host.contains(target) || target === host) return null;
    if (target.id) return { id: target.id };
    if (target.dataset?.keep) return { keep: target.dataset.keep };
    const tag = target.tagName;
    const aria = target.getAttribute?.("aria-label");
    if (aria) {
      const list = [...host.querySelectorAll(tag)].filter(x => x.getAttribute?.("aria-label") === aria);
      return { tag, aria, nth: Math.max(0, list.indexOf(target)), of: list.length, row: list.length > 1 ? rowOf(target) : "" };
    }
    const text = normText(target.textContent);
    if (text && text.length <= 160) {
      const list = [...host.querySelectorAll(tag)].filter(x => normText(x.textContent) === text);
      return { tag, text, nth: Math.max(0, list.indexOf(target)), of: list.length, row: list.length > 1 ? rowOf(target) : "" };
    }
    const nm = target.getAttribute?.("name");
    if (nm) {
      const list = [...host.querySelectorAll(tag)].filter(x => x.getAttribute?.("name") === nm);
      return { tag, name: nm, nth: Math.max(0, list.indexOf(target)), of: list.length, row: list.length > 1 ? rowOf(target) : "" };
    }
    return null;
  }
  function findEl(host, desc) {
    if (!desc) return null;
    if (desc.id) return host.querySelector("#" + cssEsc(desc.id));
    if (desc.keep) return host.querySelector('[data-keep="' + cssEsc(desc.keep) + '"]');
    if (desc.aria) {
      const list = [...host.querySelectorAll(desc.tag)].filter(x => x.getAttribute?.("aria-label") === desc.aria);
      return sameOf(list, desc);
    }
    if (desc.text) {
      const list = [...host.querySelectorAll(desc.tag)].filter(x => normText(x.textContent) === desc.text);
      return sameOf(list, desc);
    }
    if (desc.name) {
      const list = [...host.querySelectorAll(desc.tag)].filter(x => x.getAttribute?.("name") === desc.name);
      return sameOf(list, desc);
    }
    return null;
  }
  function detailsKey(d, counts) {
    if (d.id) return "id:" + d.id;
    if (d.dataset?.keep) return "keep:" + d.dataset.keep;
    if (d.dataset?.lab) return "lab:" + d.dataset.lab;
    if (d.dataset?.unit) return "unit:" + d.dataset.unit;
    const sum = d.querySelector(":scope > summary");
    const base = "sum:" + normText(sum?.textContent);
    const n = counts.get(base) || 0;
    counts.set(base, n + 1);
    return base + "#" + n;
  }
  function scrollKey(node, counts) {
    if (node.id) return "id:" + node.id;
    if (node.dataset?.keep) return "keep:" + node.dataset.keep;
    const base = node.tagName + "|" + (typeof node.className === "string" ? node.className : "");
    const n = counts.get(base) || 0;
    counts.set(base, n + 1);
    return base + "#" + n;
  }
  function statusKey(node) {
    if (node.id) return "id:" + node.id;
    if (node.dataset?.keep) return "keep:" + node.dataset.keep;
    return "";
  }
  function syncStatusNode(prev, next) {
    if (prev.className !== next.className) prev.className = next.className;
    if (prev.hidden !== next.hidden) prev.hidden = next.hidden;
    if (prev.tabIndex !== next.tabIndex) prev.tabIndex = next.tabIndex;
    const oldKids = [...prev.children], newKids = [...next.children];
    if (!oldKids.length && !newKids.length) {
      if (prev.textContent !== next.textContent) prev.textContent = next.textContent;
      return;
    }
    const sameShape = oldKids.length === newKids.length
      && prev.childNodes.length === next.childNodes.length
      && oldKids.every((c, i) => c.tagName === newKids[i].tagName && c.className === newKids[i].className && !c.children.length && !newKids[i].children.length);
    if (sameShape) {
      for (let i = 0; i < oldKids.length; i++) {
        if (oldKids[i].textContent !== newKids[i].textContent) oldKids[i].textContent = newKids[i].textContent;
      }
      for (let i = 0; i < prev.childNodes.length; i++) {
        if (prev.childNodes[i].nodeType === 3 && next.childNodes[i].nodeType === 3 && prev.childNodes[i].nodeValue !== next.childNodes[i].nodeValue) {
          prev.childNodes[i].nodeValue = next.childNodes[i].nodeValue;
        }
      }
      return;
    }
    prev.replaceChildren(...next.childNodes);
  }
  const asPainted = new WeakMap();  // how each <details> came out of the page
  function still(host, paint) {
    if (!host || typeof paint !== "function") return typeof paint === "function" ? paint() : undefined;
    const outer = stillDepth === 0;
    const prevMinH = host.style.minHeight;
    const guard = minHeightGuards.get(host);
    if (guard) { window.removeEventListener?.("scroll", guard); minHeightGuards.delete(host); }
    const prevX = window.scrollX || 0, prevY = window.scrollY || 0;
    const prevHostH = Math.ceil(host.getBoundingClientRect().height);
    const active = document.activeElement;
    const hadFocus = !!(active && active !== host && host.contains(active));
    const anchorEl = hadFocus ? active : (lastPressed && performance.now() - lastPressedAt < 500 && host.contains(lastPressed) ? lastPressed : null);
    const anchorDesc = describeEl(host, anchorEl);
    let anchorTop = null;
    if (anchorEl && !isPinned(anchorEl, host)) {
      const r = anchorEl.getBoundingClientRect();
      if (r.bottom > 0 && r.top < window.innerHeight && (r.width > 0 || r.height > 0)) anchorTop = r.top;
    }
    let sel = null;
    if (hadFocus && (active.tagName === "INPUT" || active.tagName === "TEXTAREA")) {
      try {
        sel = { start: active.selectionStart, end: active.selectionEnd, dir: active.selectionDirection, top: active.scrollTop, left: active.scrollLeft };
      } catch {}
    }
    const savedFields = new Map(), fCounts = new Map();
    for (const f of host.querySelectorAll("input, textarea")) {
      if (f.tagName === "INPUT" && !/^(|text|search|url|tel|password)$/i.test(f.type || "")) continue;
      const base = f.id ? "id:" + f.id : f.dataset?.keep ? "keep:" + f.dataset.keep : f.tagName + "|" + (f.getAttribute?.("name") || "");
      const n = fCounts.get(base) || 0;
      fCounts.set(base, n + 1);
      if (f === active) continue;
      const k = base.startsWith("id:") || base.startsWith("keep:") ? base : base + "#" + n;
      try {
        const start = f.selectionStart, end = f.selectionEnd;
        if ((start > 0 || end > 0) || f.scrollTop > 0 || f.scrollLeft > 0) {
          savedFields.set(k, { start, end, dir: f.selectionDirection, top: f.scrollTop, left: f.scrollLeft });
        }
      } catch {}
    }
    const savedDetails = new Map(), dCounts = new Map();
    // What the person opened or closed is kept, and the one being used. The rest is as the page wants it now.
    for (const d of host.querySelectorAll("details")) {
      const k = detailsKey(d, dCounts);
      if ((asPainted.has(d) ? asPainted.get(d) !== d.open : d.open) || anchorEl && d.contains(anchorEl)) savedDetails.set(k, d.open);
    }
    const savedScrolls = new Map(), sCounts = new Map();
    for (const n of host.querySelectorAll("*")) {
      const k = scrollKey(n, sCounts);
      if (n.scrollTop > 0 || n.scrollLeft > 0) savedScrolls.set(k, { top: n.scrollTop, left: n.scrollLeft });
    }
    const oldImgs = [...host.querySelectorAll("img")], oldImgSet = new Set(oldImgs);
    const oldStatus = new Map();
    for (const st of host.querySelectorAll('[data-keep-node]')) {
      const k = statusKey(st);
      if (k) oldStatus.set(k, st);
    }
    if (prevY > 0 && prevHostH > 0) host.style.minHeight = prevHostH + "px";
    if (outer) {
      clearTimeout(enter.off);
      document.body.classList.remove("entering");
      document.body.classList.add("still");
    }
    const mySeq = outer ? ++stillSeq : stillSeq;
    stillDepth++;
    let ok = false;
    let result;
    let matchEl = null;
    try {
      result = paint();
      if (Array.isArray(result)) host.replaceChildren(...result.filter(c => c != null && c !== false));
      else if (result && typeof result === "object" && "nodeType" in result) host.replaceChildren(result);
      // Reuse <img> nodes with matching src and className when neither has own handlers.
      const newImgs = [...host.querySelectorAll("img")], newImgSet = new Set(newImgs);
      const pool = new Map();
      for (const img of oldImgs) {
        if (newImgSet.has(img) || img.onclick || img.onload || img.onerror) continue;
        const k = (img.src || img.getAttribute("src") || "") + "\0" + (img.className || "");
        let q = pool.get(k);
        if (!q) { q = []; pool.set(k, q); }
        q.push(img);
      }
      for (const img of newImgs) {
        if (oldImgSet.has(img) || img.onclick || img.onload || img.onerror) continue;
        const k = (img.src || img.getAttribute("src") || "") + "\0" + (img.className || "");
        const q = pool.get(k);
        const reused = q?.shift();
        if (!reused) continue;
        if (reused.alt !== img.alt) reused.alt = img.alt;
        if (reused.title !== img.title) reused.title = img.title;
        if (reused.style.objectPosition !== img.style.objectPosition) reused.style.objectPosition = img.style.objectPosition;
        img.replaceWith(reused);
      }
      // A line of status that asks for it stays the same node. The others may be held by the code that painted them.
      for (const st of [...host.querySelectorAll('[data-keep-node]')]) {
        const k = statusKey(st), prev = k && oldStatus.get(k);
        if (prev && prev !== st && prev.tagName === st.tagName) {
          syncStatusNode(prev, st);
          st.replaceWith(prev);
          oldStatus.delete(k);
        }
      }
      // Restore <details> state unless explicitly managed elsewhere.
      const dCounts2 = new Map();
      for (const d of host.querySelectorAll("details")) {
        const k = detailsKey(d, dCounts2);
        asPainted.set(d, d.open);
        if (d.dataset?.stillSkipOpen) continue;
        if (savedDetails.has(k)) {
          const want = savedDetails.get(k);
          if (d.open !== want) d.open = want;
        }
      }
      for (const x of host.querySelectorAll(".hint.open, .fold.open, .ac-pin")) x.dataset.still = "1";
      // Restore inner scroll positions.
      if (savedScrolls.size) {
        const sCounts2 = new Map();
        for (const n of host.querySelectorAll("*")) {
          const k = scrollKey(n, sCounts2);
          const pos = savedScrolls.get(k);
          if (pos) { n.scrollTop = pos.top; n.scrollLeft = pos.left; }
        }
      }
      // Restore focus and text selection.
      matchEl = findEl(host, anchorDesc);
      if (savedFields.size) {
        const fCounts2 = new Map();
        for (const f of host.querySelectorAll("input, textarea")) {
          if (f.tagName === "INPUT" && !/^(|text|search|url|tel|password)$/i.test(f.type || "")) continue;
          const base = f.id ? "id:" + f.id : f.dataset?.keep ? "keep:" + f.dataset.keep : f.tagName + "|" + (f.getAttribute?.("name") || "");
          const n = fCounts2.get(base) || 0;
          fCounts2.set(base, n + 1);
          const k = base.startsWith("id:") || base.startsWith("keep:") ? base : base + "#" + n;
          const fs = savedFields.get(k);
          if (!fs) continue;
          if (hadFocus && f === matchEl) continue;
          try {
            if (fs.start != null && fs.end != null && (fs.start > 0 || fs.end > 0)) f.setSelectionRange(fs.start, fs.end, fs.dir || "none");
            f.scrollTop = fs.top;
            f.scrollLeft = fs.left;
          } catch {}
        }
      }
      if (hadFocus && matchEl?.focus) {
        matchEl.focus({ preventScroll: true });
        if (sel && (matchEl.tagName === "INPUT" || matchEl.tagName === "TEXTAREA")) {
          try {
            if (sel.start != null && sel.end != null) matchEl.setSelectionRange(sel.start, sel.end, sel.dir || "none");
            matchEl.scrollTop = sel.top;
            matchEl.scrollLeft = sel.left;
          } catch {}
        }
      }
      ok = true;
    } finally {
      stillDepth--;
      if (!ok) {
        host.style.minHeight = prevMinH;
        if (outer) document.body.classList.remove("still");
      }
    }
    if (!outer) {
      host.style.minHeight = prevMinH;
      return result;
    }
    if (window.scrollY !== prevY) window.scrollTo(prevX, prevY);
    let targetY = prevY;
    if (anchorTop !== null && matchEl && !isPinned(matchEl, host)) {
      const mr = matchEl.getBoundingClientRect();
      if (mr.width > 0 || mr.height > 0) {
        const delta = mr.top - anchorTop;
        if (Math.abs(delta) > 0.5) targetY = Math.max(0, Math.round(prevY + delta));
      }
    }
    host.style.minHeight = "";
    const naturalHostH = host.offsetHeight;
    const naturalMaxScroll = Math.max(0, document.documentElement.scrollHeight - window.innerHeight);
    if (prevY > 0 && targetY > naturalMaxScroll) {
      host.style.minHeight = Math.ceil(naturalHostH + (targetY - naturalMaxScroll)) + "px";
      const onScroll = () => {
        const y = window.scrollY || 0;
        if (y <= naturalMaxScroll) {
          host.style.minHeight = "";
          window.removeEventListener("scroll", onScroll);
          minHeightGuards.delete(host);
        } else {
          host.style.minHeight = Math.ceil(naturalHostH + (y - naturalMaxScroll)) + "px";
        }
      };
      window.addEventListener("scroll", onScroll, { passive: true });
      minHeightGuards.set(host, onScroll);
    } else if (prevY === 0) {
      targetY = Math.min(targetY, naturalMaxScroll);
    }
    window.scrollTo(prevX, targetY);
    const release = () => { if (stillSeq === mySeq && stillDepth === 0) document.body.classList.remove("still"); };
    if (typeof requestAnimationFrame === "function") requestAnimationFrame(() => requestAnimationFrame(release));
    else setTimeout(release, 0);
    return result;
  }
  // A page painted from nothing starts again: no height is kept, and its folds are as it wanted them.
  still.clear = clearMinHeight;
  still.fresh = host => { for (const d of host?.querySelectorAll?.("details") || []) asPainted.set(d, d.open); };

  // ---- motion ----
  const SOFT = "cubic-bezier(.2,.8,.2,1)";
  // A new page comes in piece by piece. The content is already there: only its look moves.
  function enter(area, side = 0) {
    if (calm() || !area?.animate || document.body.classList.contains("still")) return;
    document.body.classList.add("entering");
    clearTimeout(enter.off);
    enter.off = setTimeout(() => document.body.classList.remove("entering"), 900);
    let pieces = [...area.children];
    if (pieces.length === 1) pieces = [...pieces[0].children];
    pieces.slice(0, 7).forEach((x, i) => x.animate([{ opacity: 0, transform: `translate(${side * 24}px, ${side ? 0 : 18}px)` }, { opacity: 1, transform: "none" }], { duration: 380, delay: i * 45, easing: SOFT, fill: "backwards" }));
    document.querySelector("#stage > .w")?.animate([{ opacity: 0, transform: `translateX(${side ? side * 40 : -14}px)` }, { opacity: 1, transform: "none" }], { duration: 420, easing: SOFT });
  }
  function burst() {
    if (calm()) return;
    const area = el("div", "confetti");
    area.setAttribute("aria-hidden", "true");
    const colors = ["var(--course)", "var(--ok)", "var(--warn)", "var(--info)"];
    for (let i = 0; i < 34; i++) {
      const x = el("i", ""), side = (Math.random() - .5) * innerWidth * .9, up = innerHeight * (.25 + Math.random() * .4);
      x.style.background = colors[i % 4];
      area.append(x);
      x.animate([{ transform: "translate(0,0) rotate(0)", opacity: 1 }, { transform: `translate(${side * .7}px,${-up}px) rotate(${200 + Math.random() * 300}deg)`, opacity: 1, offset: .45, easing: "ease-in" },
        { transform: `translate(${side}px,${innerHeight * .2}px) rotate(${700 + Math.random() * 500}deg)`, opacity: 0 }], { duration: 1500 + Math.random() * 700, easing: "cubic-bezier(.1,.8,.3,1)", fill: "forwards" });
    }
    // Over a dialog too: the top layer hides everything else.
    (document.querySelector("dialog[open]") || document.body).append(area);
    setTimeout(() => area.remove(), 2400);
  }
  function cheer(title, text, big = false) {
    let area = document.getElementById("toasts");
    if (!area) { area = el("div", "toasts"); area.id = "toasts"; area.setAttribute("aria-live", "polite"); document.body.append(area); }
    const x = el("div", "toast" + (big ? " big" : ""), el("span", "toast-icon", icon("check")), el("div", "toast-body", el("strong", "", title), text ? el("div", "small", text) : null));
    area.append(x);
    while (area.children.length > 3) area.firstChild.remove();
    setTimeout(() => { x.classList.add("out"); setTimeout(() => x.remove(), 400); }, 4200);
    if (big) burst();
  }
  // Drag sideways with a finger. The buttons do the same, so nobody depends on the gesture.
  function swipe(card, { left, right, no = "", yes = "" }) {
    let from = null, moved = 0;
    const marks = no || yes ? [el("span", "swipe-mark no", no), el("span", "swipe-mark yes", yes)] : [];
    for (const m of marks) { m.setAttribute("aria-hidden", "true"); card.append(m); }
    card.classList.add("swipes");
    const rest = () => { card.style.transform = ""; card.style.setProperty("--drag", 0); card.classList.remove("dragging"); from = null; moved = 0; };
    card.addEventListener("pointerdown", e => { if (e.pointerType !== "mouse" && e.isPrimary && !e.target.closest("input, textarea, select, pre.wide, .times")) from = { x: e.clientX, y: e.clientY }; });
    card.addEventListener("pointermove", e => {
      if (!from || !e.isPrimary) return;
      const x = e.clientX - from.x;
      if (!moved && (Math.abs(x) < 12 || Math.abs(x) < Math.abs(e.clientY - from.y) * 1.4)) return;
      if (!moved) { try { card.setPointerCapture(e.pointerId); } catch {} card.classList.add("dragging"); }
      moved = x;
      if (marks.length) card.style.transform = `translateX(${x}px) rotate(${x / 26}deg)`;
      card.style.setProperty("--drag", Math.max(-1, Math.min(1, x / 110)));
    });
    card.addEventListener("pointerup", () => {
      const x = moved, act = x < -80 ? left : x > 80 ? right : null;
      if (!act) return rest();
      // The finger was dragging: it must not press what is under it.
      const stop = e => { e.stopPropagation(); e.preventDefault(); };
      addEventListener("click", stop, { capture: true });
      setTimeout(() => removeEventListener("click", stop, { capture: true }), 60);
      navigator.vibrate?.(12);
      if (!marks.length || calm()) { rest(); return act(); }
      const out = card.animate([{ transform: card.style.transform, opacity: 1 }, { transform: `translateX(${Math.sign(x) * innerWidth}px) rotate(${Math.sign(x) * 18}deg)`, opacity: 0 }], { duration: 220, easing: "ease-in", fill: "forwards" });
      out.onfinish = act;
    });
    card.addEventListener("pointercancel", rest);
    return card;
  }
  // The other side of a card.
  const slide = (card, side = 1) => { if (!calm() && !document.body.classList.contains("still")) card?.animate([{ opacity: 0, transform: `translateX(${side * 46}px)` }, { opacity: 1, transform: "none" }], { duration: 300, easing: SOFT }); };
  function flip(card) {
    if (!calm() && !document.body.classList.contains("still")) card?.animate([{ transform: "perspective(1100px) rotateY(-82deg)", opacity: .3 }, { transform: "perspective(1100px) rotateY(0)", opacity: 1 }], { duration: 420, easing: SOFT });
  }
  /* Copies a text. Without https the browser has no clipboard for a page: the old way still works there. True only if it was copied. */
  async function copy(text) {
    try { if (navigator.clipboard?.writeText) { await navigator.clipboard.writeText(text); return true; } } catch {}
    const back = document.activeElement, area = document.createElement("textarea");
    area.value = text;
    area.readOnly = true;
    area.style.cssText = "position:fixed;top:0;left:0;opacity:0";
    (document.querySelector("dialog[open]") || document.body).append(area);  // behind an open window it could not be selected
    area.select();
    let done = false;
    try { done = document.execCommand("copy"); } catch {}
    area.remove();
    back?.focus?.({ preventScroll: true });
    return done;
  }
  return { pausedTimer, copy, setup, start, open, forward, finish, paint, live, limit, pace, still, enter, burst, cheer, swipe, flip, slide, calm, round, dismiss };
})();
