"use strict";
// The questions before a course, the report about its material and the plan to finish it in time.
(root => {
  // Pure numbers, also used by the tests. need: minutes left. Dates are YYYY-MM-DD.
  function pace(plan, need, today) {
    if (!plan) return null;
    const day = 86400000, at = s => Date.UTC(...s.split("-").map((n, i) => i === 1 ? n - 1 : +n));
    const left = plan.date ? Math.round((at(plan.date) - at(today)) / day) : null;
    // Whoever studies when they can gives no pace: only what is needed can be told.
    if (!plan.minutes) {
      const have = plan.hours ? plan.hours * 60 : null;
      return { need, have, left, sessions: null, finish: null, move: null, fits: have == null ? "open" : need <= have * .85 ? "yes" : need <= have ? "tight" : "no", over: left != null && left < 0,
        limit: !!plan.hours, minutes: left == null ? null : left > 0 ? Math.ceil(need / .85 / left / 5) * 5 : Infinity, days: null };
    }
    const perWeek = plan.minutes * plan.days;
    const finish = new Date(at(today) + Math.ceil(need / perWeek * 7) * day).toISOString().slice(0, 10);
    // A date with room to spare: enough whole study days plus the same margin as below.
    const move = new Date(at(today) + Math.ceil(Math.ceil(need / .85 / plan.minutes) * 7 / plan.days) * day).toISOString().slice(0, 10);
    const sessions = left == null ? null : Math.max(0, Math.round(left * plan.days / 7));
    let have = sessions == null ? null : sessions * plan.minutes;
    if (plan.hours) have = Math.min(have ?? Infinity, plan.hours * 60);
    const fits = have == null ? "open" : need <= have * .85 ? "yes" : need <= have ? "tight" : "no";
    return { need, have, left, sessions, finish, move, fits, over: left != null && left < 0, limit: !!plan.hours && have === plan.hours * 60,
      minutes: sessions ? Math.ceil(need / .85 / sessions / 5) * 5 : null, days: left > 0 ? [1, 2, 3, 4, 5, 6, 7].find(d => Math.round(left * d / 7) * plan.minutes * .85 >= need) ?? null : null };
  }
  const DEFAULTS = { goal: "learn", target: "", date: null, hours: null, minutes: null, days: 5, level: "new", videos: null, search: "no", ai: "no", uses: [] };

  root.StudySurvey = ({ el, btn, row, info, box, head, icon, t, lang, catalog }) => {
    const nice = date => new Date(date + "T12:00").toLocaleDateString(lang(), { day: "numeric", month: "long", year: "numeric" });
    const time = min => min < 60 ? Math.round(min) + " min" : (Math.round(min / 6) / 10).toLocaleString(lang()) + " h";
    const approx = (min, cap = false) => {
      const es = min < 60 ? (cap ? "Unos " : "unos ") : (cap ? "Unas " : "unas ");
      return t(cap ? "About " : "about ", es) + time(min);
    };
    const today = () => StudyAcademy.iso();
    const TARGET = { exam: () => t("Which exam? For example, EX200", "¿Qué examen? Por ejemplo, EX200"), work: () => t("What do you need to do?", "¿Qué necesitas saber hacer?"),
      learn: () => t("What would you like to be able to do?", "¿Qué te gustaría saber hacer?"), refresh: () => t("What do you want to refresh?", "¿Qué quieres repasar?") };

    // A question with its answers as big buttons.
    function choice(id, label, options, value, set, { help, many } = {}) {
      const area = el("div", "answers"), on = k => many ? value.includes(k) : value === k;
      const paint = () => { for (const b of area.children) { b.classList.toggle("on", on(b.dataset.value)); b.setAttribute("aria-pressed", String(on(b.dataset.value))); } };
      for (const [k, name, note] of options) {
        const b = btn("", () => {
          value = many ? on(k) ? value.filter(x => x !== k) : [...value, k] : k;
          set(value);
          paint();
        });
        b.className = "pick";
        b.append(el("strong", "", name), note ? el("small", "muted", note) : "");
        b.dataset.value = k;
        area.append(b);
      }
      paint();
      const q = el("fieldset", "question", el("legend", "", label), help ? info(help) : null, area);
      q.id = "q-" + id;
      return q;
    }
    function field(id, label, type, value, set, attrs = {}) {
      const x = el("input", "");
      Object.assign(x, { type, id: "q-" + id, value: value ?? "" }, attrs);
      x.oninput = () => set(x.value);
      const l = el("label", "", label);
      l.htmlFor = x.id;
      return el("div", "create-field", l, x);
    }
    const numbers = (list, unit) => list.map(n => [String(n), n + unit]);

    // Questions about the learner. The same ones appear later in Settings.
    function planQuestions(plan, changed = () => {}) {
      const set = (k, v) => { plan[k] = v; if (k !== "target") changed(); };
      const line = el("p", "plan-line"), say = () => {
        const p = pace(plan, 0, today());
        line.textContent = p.over ? t("That date has already passed.", "Esa fecha ya ha pasado.")
          : !plan.minutes ? t("No timetable. You study when you can.", "Sin horario. Estudias cuando puedas.")
          : time(plan.minutes * plan.days) + t(" a week", " a la semana") + (p.have != null ? " · " + time(p.have) + (plan.date ? t(" until ", " hasta el ") + nice(plan.date) : t(" in total", " en total")) : "");
      };
      const target = field("target", TARGET[plan.goal](), "text", plan.target, v => set("target", v), { maxLength: 120 });
      const both = (k, v) => { set(k, v); say(); };
      say();
      const days = choice("days", t("How many days a week?", "¿Cuántos días a la semana?"), numbers([1, 2, 3, 4, 5, 6, 7], ""), String(plan.days), v => both("days", Number(v)));
      days.classList.toggle("hidden", !plan.minutes);
      return [
        choice("goal", t("What is it for?", "¿Para qué lo quieres?"), [["learn", t("Learn", "Aprender")], ["exam", t("Pass an exam", "Aprobar un examen")], ["work", t("Use it at work", "Usarlo en el trabajo")], ["refresh", t("Refresh it", "Refrescarlo")]],
          plan.goal, v => { set("goal", v); target.firstChild.textContent = TARGET[v](); }),
        target,
        choice("level", t("How much do you know already?", "¿Cuánto sabes ya?"), [["new", t("Nothing yet", "Empiezo de cero")], ["some", t("Something", "Algo sé")], ["advanced", t("Quite a lot", "Bastante")]], plan.level, v => set("level", v)),
        choice("minutes", t("How long can you study each day?", "¿Cuánto puedes estudiar cada día?"), [["", t("I don't know, when I can", "No lo sé, cuando pueda")], ...numbers([...new Set([10, 15, 30, 60, 120, plan.minutes || 30])].sort((a, b) => a - b), " min")],
          String(plan.minutes || ""), v => { both("minutes", Number(v) || null); days.classList.toggle("hidden", !v); }),
        days,
        el("div", "create-grid", field("date", t("Is there a date? (optional)", "¿Hay una fecha? (opcional)"), "date", plan.date, v => both("date", v || null), { min: today() }),
          field("hours", t("Maximum hours in total (optional)", "Límite de horas en total (opcional)"), "number", plan.hours, v => both("hours", Number(v) > 0 ? Math.min(3000, Math.round(Number(v))) : null), { min: 1, max: 3000, inputMode: "numeric" })),
        line,
      ];
    }
    // Questions about the material and the help wanted. Videos are asked about only when there are some.
    function sourceQuestions(plan, scan) {
      const n = (scan?.kinds.video || 0) + (scan?.kinds.audio || 0) + (scan?.kinds.subtitles || 0), uses = el("div", "");
      const paint = () => uses.replaceChildren(...(plan.ai === "no" ? [] : [choice("uses", t("What would you use it for?", "¿Para qué la usarías?"), [
        ["cards", t("Flashcards", "Fichas")], ["examples", t("Examples", "Ejemplos")], ["exercises", t("Exercises", "Ejercicios")], ["diagrams", t("Diagrams as images", "Esquemas en imagen")], ["search", t("Better searches", "Búsquedas más precisas")]],
        plan.uses, v => { plan.uses = v; }, { many: true })]));
      paint();
      return [
        n ? choice("videos", t("Use the videos?", "¿Uso los vídeos?"), [["yes", t("Yes", "Sí"), t("From their subtitles", "A partir de sus subtítulos")], ["no", t("No", "No"), t("Only texts", "Solo los textos")]],
          plan.videos === false ? "no" : "yes", v => { plan.videos = v === "yes"; }, { help: t("Found: ", "He encontrado: ") + n + (n === 1 ? t(" file", " archivo") : t(" files", " archivos")) + (scan.silent ? " · " + scan.silent + t(" without subtitles", " sin subtítulos") : "") }) : null,
        choice("search", t("If something is missing, suggest looking for free material?", "Si falta algo, ¿te propongo buscar material libre?"), [["no", t("No", "No"), t("Only what I add", "Solo lo que yo añada")], ["wide", t("Yes", "Sí"), t("I choose what comes in", "Yo elijo lo que entra")]],
          plan.search === "no" ? "no" : "wide", v => { plan.search = v; }, { help: t("Nothing is searched or added by itself.", "No se busca ni se añade nada por su cuenta.") }),
        choice("ai", t("May I use AI?", "¿Puedo usar IA?"), [["no", t("No", "No"), t("Only your sources", "Solo tus fuentes")], ["local", t("Only on this server", "Solo la de este servidor"), t("Free and private", "Gratis y privada")], ["paid", t("Also a paid one", "También una de pago"), t("Asking you first, every time", "Preguntándote antes, siempre")]],
          plan.ai, v => { plan.ai = v; paint(); }, { help: t("The course is always prepared without AI first. Nothing is spent or sent by answering this.", "El curso se prepara siempre primero sin IA. Responder esto no gasta ni envía nada.") }),
        uses,
      ].filter(Boolean);
    }

    // ---- the report ----
    const count = (n, one, more) => n + " " + (n === 1 ? one : more);
    const chapters = n => count(n, t("chapter", "capítulo"), t("chapters", "capítulos"));
    const ALONE = { theory: () => t("Explanation", "Explicación"), examples: () => t("Examples", "Ejemplos"), practice: () => t("Practice", "Práctica"),
      assessment: () => t("Way to check what you know", "Forma de comprobar lo aprendido"), compared: () => t("Compared between sources", "Contrastado entre fuentes") };
    const AI = {
      examples: n => [t("Add examples", "Añadir ejemplos"), t(`${chapters(n)} without any.`, `${chapters(n)} sin ninguno.`)],
      exercises: n => [t("Write exercises", "Redactar ejercicios"), t(`${chapters(n)} without practice.`, `${chapters(n)} sin práctica.`)],
      cards: n => [t("Better flashcards", "Mejores fichas"), t(`${chapters(n)} only have generic cards taken from the text.`, `${chapters(n)} solo tienen fichas genéricas sacadas del texto.`)],
      diagrams: () => [t("Draw diagrams", "Dibujar esquemas"), t("Not available yet.", "Todavía no está disponible.")],
      search: n => [t("Look for what is missing", "Buscar lo que falta"), t(`${chapters(n)} without explanation. You can also look for free material without AI, under Add material.`, `${chapters(n)} sin explicación. También puedes buscar material libre sin IA, en Añadir material.`)],
    };
    const MISSING = {
      theory: x => [t(`${chapters(x.n)} without explanation`, `${chapters(x.n)} sin explicación`), x.names.join(" · ")],
      single: x => [t(`${chapters(x.n)} from a single source`, `${chapters(x.n)} con una sola fuente`), t("They cannot be compared. Another book or course would help.", "No se pueden contrastar. Ayudaría otro libro o curso.")],
      official: () => [t("No official documentation", "No hay documentación oficial"), t("If you have it, add it. You can also mark a source as official in the review.", "Si la tienes, añádela. También puedes marcar una fuente como oficial en la revisión.")],
      undated: x => [t("Sources without a date: ", "Fuentes sin fecha: ") + x.n, t("I cannot tell if they are up to date. You can set it in the review.", "No puedo saber si están al día. Puedes ponerla en la revisión.")],
      old: x => [t("Sources more than three years old", "Fuentes de hace más de tres años"), x.names.join(" · ")],
      language: () => [t("The material is in another language", "El material está en otro idioma"), t("It is kept as it is. Study Lab does not translate it.", "Se conserva tal cual. Study Lab no lo traduce.")],
    };
    const REASON = {
      scanned: () => [t("Scanned, without text", "Escaneados, sin texto"), t("They need character recognition (OCR), which is not available yet.", "Necesitan reconocimiento de texto (OCR), que todavía no está disponible.")],
      partly: () => [t("Partly scanned", "Escaneados en parte"), t("Only the pages with text were read.", "Solo se han leído las páginas con texto.")],
      image: () => [t("Images", "Imágenes"), t("Their text is not read.", "No se lee su texto.")],
      transcript: () => [t("Videos or audio without subtitles", "Vídeos o audios sin subtítulos"), t("Add their .srt or .vtt file.", "Añade su archivo .srt o .vtt.")],
      convert: () => [t("Formats that are not read", "Formatos que no se leen"), t("Save them as PDF, EPUB or text.", "Guárdalos como PDF, EPUB o texto.")],
      masked: () => [t("With passwords or keys as examples", "Con contraseñas o claves de ejemplo"), t("The values were hidden. The rest was read.", "Los valores se han tapado. El resto se ha leído.")],
      advert: () => [t("Advertising", "Publicidad"), t("Offers and social media. Left out.", "Ofertas y redes sociales. Se han dejado fuera.")],
      repeated: () => [t("Repeated", "Repetidos"), t("They say the same as another file.", "Dicen lo mismo que otro archivo.")],
      empty: () => [t("Without text", "Sin texto"), ""],
      large: () => [t("Too large", "Demasiado grandes"), t("Up to 16 MB of text per file.", "Hasta 16 MB por archivo de texto.")],
      sensitive: () => [t("Possible passwords or keys inside", "Con posibles contraseñas o claves"), t("Left out on purpose.", "Se han dejado fuera a propósito.")],
      error: () => [t("Could not be read", "No se han podido leer"), t("They may be damaged or protected.", "Pueden estar dañados o protegidos.")],
      unwanted: () => [t("Videos left out", "Vídeos descartados"), t("You asked not to use them.", "Has pedido no usarlos.")],
    };
    const item = (mark, cls, [title, note], extra) => el("li", "finding " + cls, el("span", "finding-ic", icon(mark)), el("div", "", el("strong", "", title), note ? info(note) : null, extra));

    function timing(report, plan, edit) {
      const n = report.need, total = n.reading + n.practice + n.review, p = pace(plan, total, today());
      const out = [el("p", "", approx(total, true) + ": " + time(n.reading) + t(" of theory, ", " de teoría, ") + time(n.practice) + t(" of practice and ", " de práctica y ") + time(n.review) + t(" of review.", " de repaso."))];
      const verdict = p.over ? ["bad", t("That date has already passed.", "Esa fecha ya ha pasado.")]
        : !plan.minutes && p.fits === "open" ? p.minutes == null ? ["ok", t("No rush: ", "Sin prisa: ") + approx(total) + t(" in total, whenever you can.", " en total, cuando puedas.")]
          : p.minutes > 240 ? ["bad", t("It would take more than 4 h every day.", "Harían falta más de 4 h todos los días.")] : [p.minutes > 90 ? "warn" : "ok", t("To arrive in time: ", "Para llegar a tiempo: ") + approx(p.minutes) + t(" a day.", " al día.")]
        : p.fits === "open" ? ["ok", t("At your pace you would finish around ", "A tu ritmo acabarías hacia el ") + nice(p.finish) + "."]
        : p.fits === "yes" ? ["ok", t("Yes. You have ", "Sí. Dispones de ") + time(p.have) + t(", with room to spare.", " y te sobra margen.")]
        : p.fits === "tight" ? ["warn", t("Just about. You have ", "Muy justo. Dispones de ") + time(p.have) + t(", without room for setbacks.", ", sin margen para imprevistos.")]
        : ["bad", t("No. You have ", "No. Dispones de ") + time(p.have) + t(" and need ", " y necesitas ") + approx(total) + "."];
      const v = el("p", "verdict " + verdict[0], verdict[1]);
      v.id = "time-verdict";
      out.unshift(v);
      if (["no", "tight"].includes(p.fits) && !p.over) {
        const fix = [];
        if (!p.limit && plan.minutes && p.minutes && p.minutes > plan.minutes && p.minutes <= 240) fix.push(btn(t(`Study ${p.minutes} min a day`, `Estudiar ${p.minutes} min al día`), () => edit({ minutes: p.minutes })));
        if (!p.limit && p.days && p.days > plan.days) fix.push(btn(t(`Study ${p.days} days a week`, `Estudiar ${p.days} días a la semana`), () => edit({ days: p.days })));
        if (plan.date && !p.limit && p.move && p.move > plan.date) fix.push(btn(t("Move the date to ", "Mover la fecha al ") + nice(p.move), () => edit({ date: p.move })));
        if (p.limit) fix.push(btn(t("Remove the hour limit", "Quitar el límite de horas"), () => edit({ hours: null })));
        const e = report.essential, short = e && e.reading + e.practice + e.review;
        if (short && short <= p.have) out.push(info(t("The required chapters alone do fit: ", "Solo los capítulos obligatorios sí caben: ") + time(short) + "."));
        if (fix.length) out.push(el("div", "", info(t("What you can change:", "Qué puedes cambiar:")), row(fix)));
      }
      out.push(info(t("It is an estimate from the length of the texts, the labs and your level.", "Es una estimación según el largo de los textos, los laboratorios y tu nivel.")));
      return box(head(plan.date || plan.hours ? t("Is there enough time?", "¿Da tiempo?") : t("How long will it take?", "¿Cuánto se tarda?")), out);
    }

    function report(draft, { edit, next, back, again, busy }) {
      const r = draft.report, plan = { ...DEFAULTS, ...draft.plan }, files = draft.inventory, get = k => r.alone.find(x => x.id === k);
      const whole = get("theory").n === r.chapters, full = whole && get("examples").n === r.chapters && get("practice").n === r.chapters;
      const lead = full ? t("Your sources are enough. No AI needed.", "Tus fuentes bastan. No hace falta IA.")
        : whole ? t("There is enough for a good course without AI. Some extras are missing.", "Hay suficiente para un buen curso sin IA. Le faltan algunos extras.")
        : t("There is enough to start without AI, but some parts lack an explanation.", "Se puede empezar sin IA, pero hay partes sin explicación.");
      const root = el("div", "stack");
      root.id = "report";
      root.append(el("div", "summary", el("div", "summary-icon", icon(whole ? "check" : "coverage")), el("div", "summary-text", el("p", "lead", lead),
        info(chapters(r.chapters) + " · " + count(r.sources, t("source", "fuente"), t("sources", "fuentes")) + " · " + count(files.files, t("file", "archivo"), t("files", "archivos"))),
        info(t("AI used so far: none. Cost: 0 €.", "IA usada hasta ahora: ninguna. Coste: 0 €.")))));
      root.append(box(head(t("With your sources alone", "Solo con tus fuentes")), el("div", "gauges", r.alone.map(x => {
        const line = el("span", "progress", el("span"));
        line.firstChild.style.width = 100 * x.n / Math.max(1, x.total) + "%";
        return el("div", "gauge", el("span", "", ALONE[x.id]()), el("strong", "", x.n + "/" + x.total), line);
      })), r.conflicts ? info(t("Your sources disagree on ", "Tus fuentes se contradicen en ") + count(r.conflicts, t("point. You will decide in the review.", "punto. Lo decides en la revisión."), t("points. You will decide in the review.", "puntos. Lo decides en la revisión."))) : null,
        r.extra ? info(t("Your books also cover ", "Tus libros tratan además ") + count(r.extra, t("topic", "tema"), t("topics", "temas")) + t(" outside this syllabus. They stay hidden, and you can add them in the review.", " que no están en este temario. Quedan ocultos y puedes añadirlos en la revisión.")) : null));
      const engine = catalog().ai, offer = plan.ai !== "no" && (engine === "local" || engine === "api" && plan.ai === "paid");
      root.append(box(head(t("What AI would improve", "Qué mejoraría con IA")), r.ai.length ? el("ul", "findings", r.ai.map(x => item("spark", plan.uses.includes(x.id) ? "wanted" : "", AI[x.id](x.n)))) : info(t("Nothing important.", "Nada importante.")),
        info(plan.ai === "no" ? t("You chose not to use it. You can change that at any time.", "Has elegido no usarla. Puedes cambiarlo cuando quieras.")
          : t("In the review you can download a brief for any AI and load its answer. You approve every text.", "En la revisión puedes descargar un encargo para cualquier IA y cargar su respuesta. Tú apruebas cada texto.")),
        offer && again ? row(btn(engine === "local" ? t("Write flashcards with the local AI", "Redactar fichas con la IA local") : t("Write flashcards with the configured AI", "Redactar fichas con la IA configurada"), again, false, { id: "report-ai", disabled: busy })) : null));
      const why = Object.entries(files.reasons).filter(([k]) => REASON[k]);
      const missing = [...why.map(([k, n]) => {
        const names = files.problems.filter(x => x.reason === k).map(x => x.file), [title, note] = REASON[k]();
        return item("incident", ["unwanted", "repeated", "masked", "advert"].includes(k) ? "quiet" : "warn", [title + " · " + n, note], el("details", "names", el("summary", "", t("See files", "Ver archivos")), el("ul", "", names.map(x => el("li", "", x)))));
      }), ...r.missing.map(x => item("weak", x.id === "theory" ? "warn" : "quiet", MISSING[x.id](x)))];
      root.append(box(head(t("What is missing", "Qué falta")), missing.length ? el("ul", "findings", missing) : info(t("Nothing found. Everything was read.", "Nada. Se ha leído todo."))));
      root.append(timing(r, plan, edit));
      root.append(el("div", "publish-bar row", btn(t("Continue", "Seguir"), next, true, { id: "report-continue", disabled: busy }),
        back ? btn(t("Change answers", "Cambiar respuestas"), back, false, { id: "report-back", disabled: busy }) : null));
      return root;
    }
    // One line for Today and the academy: on time or not.
    function status(plan, need) {
      const p = plan && need > 0 && (plan.date || plan.hours) ? pace(plan, need, today()) : null;
      if (!p || p.left != null && p.left < 0) return null;
      if (!plan.minutes && p.fits === "open") return p.minutes > 240 ? ["warn", t("It would take more than 4 h a day", "Harían falta más de 4 h al día")] : p.minutes ? ["ok", t("To arrive in time: ", "Para llegar a tiempo: ") + approx(p.minutes) + t(" a day", " al día")] : null;
      return p.fits === "no" ? ["warn", t(`Behind schedule: ${time(need)} left, ${time(p.have)} available`, `Vas con retraso: quedan ${time(need)} y dispones de ${time(p.have)}`)]
        : p.fits === "tight" ? ["warn", t("Just in time", "Vas muy justo")] : ["ok", t("On time", "Vas a tiempo")];
    }
    return { planQuestions, sourceQuestions, report, status, nice };
  };
  root.StudySurvey.pace = pace;
  root.StudySurvey.DEFAULTS = DEFAULTS;
  if (typeof module !== "undefined") module.exports = { pace, DEFAULTS };
})(typeof window === "undefined" ? globalThis : window);
