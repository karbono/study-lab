"use strict";
// New versions: what they bring, and installing them without leaving the page.
window.StudyUpdates = ({ el, btn, box, row, p, info, t, copyBox, show, page, catalog }) => {
  let state = null, note = "", bad = false, waiting = false;
  const lang = () => t("en", "es");
  const WHY = {
    unreadable: () => t("The update response was incomplete or invalid. Try again.", "La respuesta de Actualizaciones llegó incompleta o no es válida. Vuelve a intentarlo."),
    offline: () => t("The place where versions are published does not answer. Try again later.", "El sitio donde se publican las versiones no responde. Prueba más tarde."),
    signature: () => t("What arrived is not signed by the author of Study Lab. Nothing was installed.", "Lo que ha llegado no está firmado por el autor de Study Lab. No se ha instalado nada."),
    broken: () => t("The new version did not pass its check. Yours goes on as it was.", "La versión nueva no ha pasado la comprobación. La tuya sigue como estaba."),
    runtime: () => t("This version has to be installed from the computer where Study Lab runs.", "Esta versión hay que instalarla desde el ordenador donde está Study Lab."),
    space: () => t("There is not enough free space.", "No hay espacio libre suficiente."),
    busy: () => t("A machine or a course is being prepared. Wait for it to end.", "Se está preparando una máquina o un curso. Espera a que termine."),
    latest: () => t("You already have the latest version.", "Ya tienes la última versión."),
    manual: () => t("This Study Lab was not started with its launcher, so it is updated by hand.", "Este Study Lab no se ha arrancado con su lanzador, así que se actualiza a mano."),
    login: () => t("Sign-in is required to look for updates. This open server does not ask for it, so updates are not available.", "Hace falta iniciar sesión para buscar actualizaciones. Este servidor abierto no la pide, así que las actualizaciones no están disponibles."),
  };
  const STEP = { download: () => t("Downloading and checking the signature…", "Descargando y comprobando la firma…"), try: () => t("Trying the new version apart…", "Probando la versión nueva aparte…"),
    save: () => t("Keeping a copy of your progress…", "Guardando una copia de tu progreso…"), restart: () => t("Starting again…", "Arrancando otra vez…") };
  const why = code => (WHY[code] || (() => t("It did not work. The reason is in the log of the server.", "No ha funcionado. El motivo está en el registro del servidor.")))();
  function cause(e) {
    const msg = String(e?.message || "");
    if (e instanceof TypeError || e?.name === "TimeoutError" || e?.name === "AbortError" || /Failed to fetch|Load failed|NetworkError/i.test(msg)) return why("offline");
    if (msg === "Login required") return why("login");
    return why(msg);
  }
  async function api(action) {
    const r = await fetch("/api/update", action ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action }), signal: AbortSignal.timeout(60000) } : { cache: "no-store", signal: AbortSignal.timeout(8000) });
    const j = await r.json().catch(() => null);
    if (!r.ok) throw Error(j?.error || "failed");
    // An answer without its version says nothing about the update.
    if (!j?.version) throw Error("unreadable");
    // Cached release notes reach the renderer on checks and polls too.
    const lines = value => Array.isArray(value) && value.every(item => typeof item === "string");
    for (const language of ["es", "en"]) {
      const news = j.latest?.notes?.[language];
      if (news != null && !lines(news)) throw Error("unreadable");
      const notes = j.privateVersion ? j.privateNotes?.[language] : null;
      if (notes != null && !lines(notes) && !(Array.isArray(notes) &&
          notes.every(section => typeof section?.title === "string" && lines(section.items))))
        throw Error("unreadable");
    }
    return j;
  }
  const statusEl = el("p", "machine-note", "");
  statusEl.id = "update-status";
  statusEl.setAttribute("role", "status");
  const syncStatus = () => {
    const cls = "machine-note" + (waiting ? " working" : bad ? " bad" : "");
    if (statusEl.className !== cls) statusEl.className = cls;
    if (statusEl.textContent !== note) statusEl.textContent = note;
  };
  const setDisabled = off => {
    if (page() !== "updates") return;
    for (const b of document.querySelectorAll("#view button")) b.disabled = !!off;
  };
  const paint = () => { if (page() === "updates") show("updates"); };
  const pause = ms => new Promise(done => setTimeout(done, ms));
  // The server goes away for a moment. The page waits for it and comes back with the new files.
  async function follow(from) {
    waiting = true;
    syncStatus();
    setDisabled(true);
    if (!statusEl.isConnected) paint();
    const deadline = Date.now() + 150 * 1500;
    let delay = 1500;
    for (let n = 0; n < 150; n++) {
      syncStatus();
      if (Date.now() + delay > deadline) break;
      await pause(delay);
      let now;
      try { now = await api(); } catch (e) {
        if (e.message === "Login required") { waiting = false; location.reload(); return; }
        delay = Math.min(delay * 2, 15000);
        note = STEP.restart();
        continue;
      }
      delay = 1500;
      state = now;
      if (now.version !== from) { waiting = false; location.reload(); return; }
      if (now.error) { note = why(now.error); bad = true; break; }
      if (now.failed && !now.step) { note = why("broken"); bad = true; break; }
      note = (STEP[now.step] || STEP.restart)();
    }
    if (!bad) {
      note = t("It is taking longer than usual and there is no answer. It may still be working: reload the page in a while.", "Está tardando más de lo normal y no hay respuesta. Puede que siga trabajando: recarga la página dentro de un rato.");
      bad = true;
      state = {};
    }
    waiting = false;
    syncStatus();
    paint();
  }
  async function go(action) {
    if (waiting) return;
    note = action === "check" ? t("Looking…", "Buscando…") : STEP.download(); bad = false; waiting = true;
    syncStatus();
    setDisabled(true);
    if (!statusEl.isConnected) paint();
    const from = state.version;
    try {
      state = await api(action);
      if (action !== "check") return void follow(from);
      note = state.latest ? "" : why("latest");
    } catch (e) { note = cause(e); bad = true; }
    waiting = false;
    syncStatus();
    paint();
  }
  const day = text => /^\d{4}-\d\d-\d\d$/.test(text || "") ? new Date(text + "T12:00").toLocaleDateString(lang(), { day: "numeric", month: "long", year: "numeric" }) : "";
  function status() {
    syncStatus();
    return statusEl;
  }
  function draw() {
    if (!state) {
      if (catalog?.().updates === false) {
        state = { loginBlocked: true }; note = why("login"); bad = false;
        return [box(status(),
          info(t("Start the server with STUDY_API_TOKEN or STUDY_AUTO_KEY=1 to check updates from this page.", "Arranca el servidor con STUDY_API_TOKEN o STUDY_AUTO_KEY=1 para buscar actualizaciones desde esta página.")),
          p(t("Or update manually from the Study Lab folder:", "O actualiza a mano desde la carpeta de Study Lab:")),
          copyBox("git pull\ndocker compose up -d --build"),
          row(Object.assign(el("a", "btn quiet", t("Back to academy", "Volver a la academia")), { href: "/portable/index.html" })))];
      }
      api().then(j => { state = j; if (j.step) follow(j.version); else paint(); }).catch(e => {
        state = { loginBlocked: String(e?.message || "") === "Login required" };
        note = cause(e); bad = true; paint();
      });
      return [info(t("Loading…", "Cargando…"))];
    }
    if (!state.version) {
      const home = Object.assign(el("a", "btn quiet", t("Back to academy", "Volver a la academia")), { href: "/portable/index.html" });
      if (state.loginBlocked) {
        return [box(status(),
          info(t("Start the server with STUDY_API_TOKEN or STUDY_AUTO_KEY=1 to check updates from this page.", "Arranca el servidor con STUDY_API_TOKEN o STUDY_AUTO_KEY=1 para buscar actualizaciones desde esta página.")),
          p(t("Or update manually from the Study Lab folder:", "O actualiza a mano desde la carpeta de Study Lab:")),
          copyBox("git pull\ndocker compose up -d --build"),
          row(home))];
      }
      return [box(status(),
        p(t("You can also update manually from the Study Lab folder:", "También puedes actualizar a mano desde la carpeta de Study Lab:")),
        copyBox("git pull\ndocker compose up -d --build"),
        row(btn(t("Try again", "Reintentar"), () => { state = null; note = ""; bad = false; paint(); }, true, { id: "update-retry" }), home))];
    }
    const x = state.latest, off = { disabled: waiting }, privNews = state.privateVersion ? (state.privateNotes?.[lang()] || []) : [];
    const privList = privNews.length
      ? (typeof privNews[0] === "string"
        ? el("div", "stack", el("h4", "", t("What is included in this build", "Novedades de esta revisión")), el("ul", "", privNews.map(n => el("li", "", n))))
        : el("div", "stack", el("h4", "", t("What is included in this build", "Novedades de esta revisión")),
          ...privNews.map(sec => el("div", "stack", el("strong", "", sec.title), el("ul", "", (sec.items || []).map(n => el("li", "", n)))))))
      : null;
    const now = box(el("h3", "", t("Your version: ", "Tu versión: ") + (state.privateVersion || state.version)),
      state.privateVersion ? info(t("Private build based on ", "Revisión privada basada en ") + state.version) : null,
      privList,
      p(x ? t("There is a newer one.", "Hay una más nueva.") : state.enabled ? t("It is the latest one that is known.", "Es la última que se conoce.") : t("The daily look is off on this server.", "La búsqueda diaria está apagada en este servidor.")),
      info(state.official ? t("Study Lab looks once a day on GitHub, without sending anything about you or your courses.", "Study Lab mira una vez al día en GitHub, sin enviar nada tuyo ni de tus cursos.") : t("Study Lab looks once a day in the place set by whoever installed it.", "Study Lab mira una vez al día en el sitio que puso quien lo instaló.")),
      row(btn(t("Look now", "Buscar ahora"), () => go("check"), !x, off),
        state.previous ? btn(t("Return to ", "Volver a la ") + state.previous, () => { if (confirm(t("Return to the version before? Your courses and progress stay as they are now.", "¿Volver a la versión anterior? Tus cursos y tu progreso se quedan como están ahora."))) go("back"); }, false, off) : null), x ? null : status());
    if (!x) return [now];
    const byHand = x.rebuild || !state.automatic, news = x.notes?.[lang()] || [];
    return [box(el("h3", "", t("Version ", "Versión ") + x.version), info(day(x.date)), news.length ? el("ul", "", news.map(n => el("li", "", n))) : null,
      byHand ? el("div", "stack", p(why(x.rebuild ? "runtime" : "manual") + " " + t("In its folder:", "En su carpeta:")), copyBox("git pull\ndocker compose up -d --build"))
        : el("div", "stack", p(t("It is checked and tried before it is used. If it does not start, yours comes back by itself. Your courses, progress and keys are not touched.", "Se comprueba y se prueba antes de usarla. Si no arranca, vuelve sola la tuya. Tus cursos, tu progreso y tus claves no se tocan.")),
          row(btn(t("Update now", "Actualizar ahora"), () => go("install"), true, { ...off, id: "update-now" }))), status()), now];
  }
  return draw;
};
