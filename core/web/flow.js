"use strict";
// A study session from the first tap until the learner says so, and the motion of the pages.
window.StudyFlow = (() => {
  const { el, button, icon, t, time } = StudyAcademy;
  const LIMITS = [0, 10, 25, 45], AWAY = 20 * 60000;
  const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  let app = null, run = null, node = null, tick = 0, asked = false, ran = false;

  function get(key) { try { return JSON.parse(localStorage.getItem(key)); } catch { return null; } }
  function set(key, value) { try { value == null ? localStorage.removeItem(key) : localStorage.setItem(key, JSON.stringify(value)); } catch {} }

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
    if (!run) run = { limit: limit(), seen: [], from: app.counts() };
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
  function finish(empty = false) {
    const seconds = app.elapsed(), now = app.counts(), from = run?.from || now, was = app.running();
    const figures = [[now.chapters - from.chapters, t("chapter|chapters", "capítulo|capítulos")], [now.cards - from.cards, t("card|cards", "tarjeta|tarjetas")], [now.labs - from.labs, t("exercise|exercises", "ejercicio|ejercicios")]]
      .filter(x => x[0] > 0).map(([n, w]) => [n, w.split("|")[n === 1 ? 0 : 1]]);
    if (was) app.toggle();
    const close = () => { run = null; set(key(), null); set(beat(), null); paint(); };
    // Opened by mistake, or with nothing to do: nothing to tell and nothing to save.
    if (seconds < 60 && !figures.length) {
      app.forget();
      close();
      app.home();
      return empty && cheer(t("Nothing else pending", "No queda nada pendiente"), t("Come back whenever you like.", "Vuelve cuando quieras."));
    }
    const what = el("input", ""), box = el("dialog", "switcher flow-end"), minutes = Math.max(1, Math.round(seconds / 60));
    what.id = "session-what";
    what.maxLength = 300;
    what.placeholder = t("A note for yourself (optional)", "Una nota para ti (opcional)");
    what.setAttribute("aria-label", what.placeholder);
    const head = StudyAcademy.photo(el("div", "flow-top", el("div", "", el("span", "", empty ? t("Nothing else pending", "No queda nada pendiente") : t("Well done", "Bien hecho")), el("h2", "", time(minutes)))), app.picture());
    const own = app.extra?.(), save = button("btn", () => { own?.save(); app.save(what.value.trim().slice(0, 300), minutes); close(); box.close(); app.home(); }, t("Finish", "Terminar"));
    save.id = "session-save";
    // The keyboard of a phone must not cover what was done.
    save.autofocus = true;
    const on = button("", () => box.close(), t("Keep going", "Seguir un rato"));
    box.setAttribute("aria-label", t("Your session", "Tu sesión"));
    box.append(head, figures.length ? StudyAcademy.nums(figures) : el("p", "muted", t("Time with the subject also counts.", "El rato que le dedicas también cuenta.")), what, own?.node || "", el("div", "row", save, on));
    // Closing in any other way means to go on.
    box.onclose = () => { box.remove(); if (run && was && !app.running()) app.toggle(); paint(); };
    box.onclick = e => { if (e.target === box) box.close(); };
    document.body.append(box);
    box.showModal();
    if (figures.length) burst();
  }
  // Back after a long while with the clock running: only the learner knows if that was study.
  function away() {
    if (!app || !run || !app.running() || asked) return;
    // The clock may have been started on another device, later than the last sign of life here.
    const last = get(beat()), gap = last ? Math.min(Date.now() - last, app.elapsed() * 1000) : 0;
    if (gap < AWAY) return set(beat(), Date.now());
    asked = true;
    const box = el("dialog", "switcher flow-away"), end = () => box.close();
    box.append(el("h2", "", t("You have been away for ", "Has estado fuera ") + time(Math.round(gap / 60000))), el("p", "", t("Were you still studying?", "¿Seguías estudiando?")),
      el("div", "row", button("btn", end, t("Yes, count it", "Sí, cuéntalo")), button("", () => { app.later(gap); end(); }, t("No, leave it out", "No, no lo cuentes"))));
    box.onclose = () => { asked = false; set(beat(), Date.now()); box.remove(); paint(); };
    document.body.append(box);
    box.showModal();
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
    if (!run && live()) { run = { limit: limit(), seen: [], from: app.counts(), ...get(key()) }; keep(); }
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
    if (!node.isConnected) document.body.append(node);
    if (at) node.querySelector(`[data-flow="${at}"]`)?.focus({ preventScroll: true });
    if (fresh && !calm()) node.animate([{ transform: "translateY(120%)", opacity: 0 }, { transform: "none", opacity: 1 }], { duration: 380, easing: "cubic-bezier(.2,1.2,.3,1)" });
    face();
    if (on) tick = setInterval(() => { face(); if (!document.hidden && !asked) { const last = get(beat()); if (!last || Date.now() - last < AWAY) { if (!last || Date.now() - last > 10000) set(beat(), Date.now()); } else away(); } }, 1000);
  }
  document.addEventListener("visibilitychange", () => { if (!document.hidden) away(); });

  // ---- motion ----
  const SOFT = "cubic-bezier(.2,.8,.2,1)";
  // A new page comes in piece by piece. The content is already there: only its look moves.
  function enter(area, side = 0) {
    if (calm() || !area?.animate) return;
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
  const slide = (card, side = 1) => { if (!calm()) card?.animate([{ opacity: 0, transform: `translateX(${side * 46}px)` }, { opacity: 1, transform: "none" }], { duration: 300, easing: SOFT }); };
  function flip(card) {
    if (!calm()) card?.animate([{ transform: "perspective(1100px) rotateY(-82deg)", opacity: .3 }, { transform: "perspective(1100px) rotateY(0)", opacity: 1 }], { duration: 420, easing: SOFT });
  }
  return { setup, start, open, forward, finish, paint, live, limit, pace, enter, burst, cheer, swipe, flip, slide, calm };
})();
