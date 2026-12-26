"use strict";
// Free material: search the open catalogues, choose, and bring it to a folder. Nothing enters a course from here.
(root => {
  root.StudyFinder = ({ el, btn, row, info, input, t, lang, api, done }) => {
    const NAMES = "Internet Archive, Wikibooks, Wikiversity, GitHub, PeerTube";
    const s = {
      text: null, open: false, busy: false, error: "", found: null, asked: "",
      picks: new Map(), job: null, told: null, queries: [], autoKey: "",
    };
    const KIND = { book: () => t("Book", "Libro"), course: () => t("Course", "Curso"), docs: () => t("Documentation", "Documentación"), video: () => t("Video", "Vídeo") };
    const said = text => ({
      "Invalid search": t("Write one to six words, without personal data.", "Escribe de una a seis palabras, sin datos personales."),
      "Already working": t("Other material is still coming. Wait for it to end.", "Todavía se está trayendo otro material. Espera a que acabe."),
      "Busy": t("The server is busy. Try again in a moment.", "El servidor está ocupado. Prueba en un momento."),
      "No space": t("The server is short of space. Nothing was brought.", "Al servidor le queda poco espacio. No se ha traído nada."),
      "Nothing brought": t("None of them could be brought.", "No se ha podido traer ninguno."),
      "Could not save": t("The server could not save the material.", "El servidor no ha podido guardar el material."),
      "Choose between 1 and 10": t("Choose between one and ten.", "Elige entre uno y diez."),
    }[text] || text);
    const key = x => x.site + "|" + x.ref;
    let area = null, polling = false;

    const outside = (text, href) => { const a = el("a", "", text); a.href = href; a.target = "_blank"; a.rel = "noopener noreferrer"; return a; };
    // Addresses come from other sites. Only web pages become links.
    const safe = url => /^https:\/\//.test(url);

    async function search() {
      const text = (s.text || "").trim();
      if (!text || s.busy) return;
      Object.assign(s, { busy: true, error: "", told: null });
      paint();
      try {
        s.found = await api("find", { text, lang: lang() });
        s.asked = text;
        s.picks.clear();
      } catch (e) { s.error = said(e.message); }
      s.busy = false;
      paint("find-results");
    }
    async function bring() {
      s.error = "";
      try {
        s.job = (await api("collect", { text: s.asked, lang: lang(), picks: [...s.picks.values()].map(x => ({ site: x.site, ref: x.ref })) })).job;
        paint("find-status");
        follow();
      } catch (e) { s.error = said(e.message); paint("find-error"); }
    }
    async function follow() {
      if (polling) return;
      polling = true;
      for (let misses = 0; s.job?.state === "working";) {
        await new Promise(r => setTimeout(r, 1000));
        try {
          const j = (await api("found", {})).job;
          misses = 0;
          // The server restarted and forgot it.
          if (!j || j.key !== s.job.key) { s.job = null; s.error = t("It stopped halfway. Try again.", "Se ha quedado a medias. Inténtalo otra vez."); break; }
          s.job = j;
        } catch { if (++misses > 30) { s.job = null; s.error = t("No connection with the server.", "Sin conexión con el servidor."); } }
        paint();
      }
      polling = false;
      const j = s.job;
      s.job = null;
      if (j?.state === "done") {
        Object.assign(s, { told: j, found: null });
        s.picks.clear();
        await done(j.folder);
      } else if (j) s.error = said(j.error);
      paint("find-status");
    }

    function card(x) {
      const c = el("input", ""), many = () => s.picks.size >= 10 && !s.picks.has(key(x));
      c.type = "checkbox";
      c.checked = s.picks.has(key(x));
      c.onchange = () => {
        if (c.checked && many()) c.checked = false;
        else if (c.checked) s.picks.set(key(x), x); else s.picks.delete(key(x));
        count();
      };
      const by = [x.author && x.author !== x.where ? x.author : "", x.where, KIND[x.kind]?.(), { es: "Español", en: "English" }[x.lang], x.year].filter(Boolean).join(" · ");
      return el("li", "find", el("label", "", c, el("span", "", el("b", "", x.title), el("small", "muted", by))),
        x.note ? el("p", "small muted about", x.note) : null,
        el("p", "small", safe(x.terms) ? outside(x.licence, x.terms) : x.licence, " · ", safe(x.url) ? outside(t("See the original", "Ver el original"), x.url) : null,
          x.site === "peertube" ? el("span", "muted", " · " + t("Only its link is kept", "Solo se guarda su enlace")) : null));
    }
    let add = null;
    function count() {
      if (!add) return;
      const n = s.picks.size;
      add.disabled = !n || !!s.job;
      add.textContent = n ? t(`Bring what I chose (${n})`, `Traer lo elegido (${n})`) : t("Choose what you want", "Elige lo que quieras");
    }
    function results() {
      const r = s.found;
      if (!r) return null;
      add = btn("", bring, true, { id: "find-add" });
      const list = el("div", "stack", el("h3", "", r.results.length ? t(`${r.results.length} results for “${s.asked}”`, `${r.results.length} resultados de «${s.asked}»`) : t(`Nothing free about “${s.asked}”`, `Nada libre sobre «${s.asked}»`)),
        r.failed.length ? el("p", "note", t("No answer from ", "No han respondido: ") + r.failed.join(", ") + ".") : null,
        r.results.length ? info(t("The licence is the one stated by whoever published it. Check the original if in doubt. NC means no commercial use and ND, no changed copies.",
          "La licencia es la que declara quien lo publicó. Si dudas, mira el original. NC es sin uso comercial y ND, sin copias modificadas.")) : info(t("Try fewer words, or the subject in English.", "Prueba con menos palabras o con el tema en inglés.")),
        r.results.length ? el("ul", "finds", r.results.map(card)) : null, r.results.length ? row(add) : null);
      list.id = "find-results";
      list.tabIndex = -1;
      count();
      return list;
    }
    function status() {
      const j = s.job, d = s.told;
      if (!j && !d) return null;
      const x = j ? el("div", "note row", el("span", "job-dot"), el("span", "grow", t("Bringing the material: ", "Trayendo el material: ") + j.done + "/" + j.total + t(". You can leave this page.", ". Puedes salir de esta página.")))
        : el("div", "note", el("b", "", t("Material ready in the folder ", "Material listo en la carpeta ") + "«" + d.folder + "»"),
          el("p", "", d.brought.map(b => b.title + (b.left ? t(` (incomplete: at least ${b.left} left out)`, ` (incompleto: se han quedado fuera ${b.left} o más)`) : "")).join(" · ")),
          d.failed.length ? el("p", "", t("Could not be brought: ", "No se ha podido traer: ") + d.failed.join(", ")) : null,
          el("p", "", t("It is not in any course yet. The folder is already chosen above.", "Todavía no está en ningún curso. La carpeta ya está elegida arriba.")));
      x.id = "find-status";
      x.tabIndex = -1;
      x.setAttribute("role", "status");
      return x;
    }
    function suggestions() {
      if (!s.queries.length) return null;
      const current = (s.text || "").trim();
      return el("div", "find-suggestions",
        el("small", "muted", t("Suggested searches", "Búsquedas sugeridas")),
        el("div", "row", s.queries.map(q => {
          const b = btn(q, () => { s.text = q; search(); }, false);
          b.className = "fchip" + (current === q || s.asked === q ? " on" : "");
          b.setAttribute("aria-pressed", current === q || s.asked === q ? "true" : "false");
          b.disabled = s.busy;
          return b;
        })));
    }
    function paint(focus) {
      if (!area) return;
      const at = document.activeElement?.id, text = input(t("For example, Kubernetes", "Por ejemplo, Kubernetes"), s.text || "", false, { id: "find-text", type: "search" });
      text.maxLength = 80;
      text.oninput = () => { s.text = text.value; };
      const label = el("label", "", t("What about?", "¿Sobre qué?"));
      label.htmlFor = "find-text";
      const form = el("form", "find-form", label, text, btn(s.busy ? t("Searching…", "Buscando…") : t("Search", "Buscar"), null, false, { id: "find-go", type: "submit", disabled: s.busy }));
      form.onsubmit = e => { e.preventDefault(); search(); };
      const bad = s.error ? el("p", "note", s.error) : null;
      if (bad) { bad.id = "find-error"; bad.setAttribute("role", "alert"); }
      area.replaceChildren(...[info(t("Only what its authors let anyone use for free. These words, and nothing else, are sent to ", "Solo lo que sus autores dejan usar gratis. Se envían estas palabras, y nada más, a ") + NAMES + "."), form, suggestions(), bad, status(), results()].filter(Boolean));
      const to = document.getElementById(focus && s.error ? "find-error" : focus || at);
      if (to && area.contains(to)) { to.focus({ preventScroll: !focus }); if (focus) to.scrollIntoView({ block: "nearest" }); }
    }
    // Load suggested search terms; auto-runs search only (never collects without user approval).
    function suggest(queries, { auto = false, open = true } = {}) {
      const seen = new Set();
      const list = (Array.isArray(queries) ? queries : [])
        .map(q => typeof q === "string" ? q.trim() : "")
        .filter(q => q && !seen.has(q.toLowerCase()) && seen.add(q.toLowerCase()))
        .slice(0, 6);
      const qKey = list.join("\0");
      s.queries = list;
      if (!list.length) {
        s.autoKey = "";
        s.found = null;
        s.asked = "";
        s.picks.clear();
        s.error = "";
        s.text = "";
        paint();
        return;
      }
      if (open) s.open = true;
      const changed = qKey !== s.autoKey;
      if (changed) {
        s.text = list[0];
        s.found = null;
        s.asked = "";
        s.picks.clear();
        s.error = "";
        s.autoKey = qKey;
        if (auto && !s.busy) {
          search();
          return;
        }
      }
      paint();
    }
    // text: what to look for if nothing has been typed yet.
    function view(text, open, opts = {}) {
      if (s.text === null) s.text = text || "";
      if (open) s.open = true;
      area = el("div", "stack");
      let x;
      if (opts && opts.flat) {
        x = el("section", "card stack", el("h3", "", t("Search for free material", "Buscar material libre")), area);
        x.id = "finder";
      } else {
        x = el("details", "card", el("summary", "", t("Search for free material", "Buscar material libre")), area);
        x.id = "finder";
        x.open = s.open || !!s.job || !!s.told;
        x.ontoggle = () => { s.open = x.open; };
      }
      paint();
      // Something may be on its way since before this page was opened.
      if (!s.job && !polling) api("found", {}).then(({ job }) => { if (job?.state === "working") { s.job = job; if ("open" in x) x.open = true; paint(); follow(); } }, () => {});
      return x;
    }
    return { view, suggest };
  };
})(globalThis);
