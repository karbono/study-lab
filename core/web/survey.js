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
  // What a course may have besides its explanation. null is everything. The same list as survey.py.
  const PARTS = ["summary", "examples", "videos", "exercises", "tests"];
  const FORMATS = { full: { parts: null, main: "" }, theory: { parts: ["summary", "examples"], main: "" }, practice: { parts: ["examples", "exercises", "tests"], main: "exercises" }, notes: { parts: ["summary"], main: "summary" } };
  const wanted = plan => plan?.parts || PARTS;
  const formatOf = plan => Object.keys(FORMATS).find(k => (plan?.main || "") === FORMATS[k].main && JSON.stringify(plan?.parts || null) === JSON.stringify(FORMATS[k].parts)) || "own";
  // Minutes of the chapters with only what the learner wants, as survey.effort does when the course exists.
  function needs(rows, plan) {
    const on = new Set(wanted(plan)), sum = { reading: 0, videos: 0, practice: 0, review: 0 };
    const each = rows.map(x => {
      let reading = x.reading + (on.has("examples") ? x.minutes.examples : 0);
      if (plan?.main === "summary" && x.has?.summary) reading = Math.max(3, Math.floor(reading * .25 + .5));
      const one = { reading, videos: on.has("videos") ? x.minutes.videos : 0, practice: (on.has("exercises") ? x.minutes.exercises : 0) + (on.has("examples") ? x.minutes.tries : 0), review: on.has("tests") ? x.minutes.tests : 0 };
      for (const k in sum) sum[k] += one[k];
      return one.reading + one.videos + one.practice + one.review;
    });
    return { ...sum, each, total: sum.reading + sum.videos + sum.practice + sum.review };
  }
  const DEFAULTS = { goal: "learn", target: "", date: null, hours: null, minutes: null, days: 5, level: "new", videos: null, search: "no", ai: "no", uses: [], parts: null, main: "" };
  const EXAMS = [
    { id: "ex200", label: "RHCSA (EX200)", re: /linux|red ?hat|rhel|rhcsa|ex200|alma|rocky|centos|fedora|sysadmin|sistemas/i, query: "RHCSA EX200 Red Hat Linux" },
    { id: "ex294", label: "RHCE (EX294)", re: /ansible|red ?hat|rhel|rhce|ex294|automation|automatizaci/i, query: "RHCE EX294 Ansible" },
    { id: "lpic1", label: "LPIC-1", re: /linux|lpic|debian|ubuntu|sysadmin|sistemas/i, query: "LPIC-1 Linux" },
    { id: "lpic2", label: "LPIC-2", re: /linux|lpic|sysadmin|sistemas/i, query: "LPIC-2 Linux" },
    { id: "lfcs", label: "LFCS (Linux Foundation)", re: /linux|lfcs|sysadmin|sistemas/i, query: "LFCS Linux Foundation" },
    { id: "linux-plus", label: "CompTIA Linux+", re: /linux|comptia|sysadmin|sistemas/i, query: "CompTIA Linux+" },
    { id: "cka", label: "CKA (Kubernetes Administrator)", re: /kubernetes|k8s|cka|container|contenedor/i, query: "CKA Kubernetes Administrator" },
    { id: "ckad", label: "CKAD (Kubernetes App Developer)", re: /kubernetes|k8s|ckad|container|contenedor/i, query: "CKAD Kubernetes Developer" },
    { id: "cks", label: "CKS (Kubernetes Security)", re: /kubernetes|k8s|cks|security|seguridad/i, query: "CKS Kubernetes Security" },
    { id: "kcna", label: "KCNA (Kubernetes & Cloud Native)", re: /kubernetes|k8s|kcna|cloud|nube/i, query: "KCNA Kubernetes Cloud Native" },
    { id: "ex280", label: "OpenShift Admin (EX280)", re: /openshift|ocp|ex280|kubernetes|k8s|red ?hat/i, query: "OpenShift EX280" },
    { id: "dca", label: "Docker Certified Associate (DCA)", re: /docker|container|contenedor|dca/i, query: "Docker Certified Associate" },
    { id: "terraform", label: "Terraform Associate", re: /terraform|opentofu|iac|infraestructura|cloud|devops/i, query: "Terraform Associate" },
    { id: "pca", label: "Prometheus Certified Associate (PCA)", re: /prometheus|grafana|monitor|observab/i, query: "Prometheus Certified Associate" },
    { id: "aws-clf", label: "AWS Cloud Practitioner (CLF-C02)", re: /aws|amazon|cloud|nube/i, query: "AWS Cloud Practitioner CLF-C02", pathId: "aws-architect" },
    { id: "aws-saa", label: "AWS Solutions Architect (SAA-C03)", re: /aws|amazon|cloud|nube/i, query: "AWS Solutions Architect SAA-C03", pathId: "aws-architect" },
    { id: "aws-soa", label: "AWS SysOps Administrator (SOA-C02)", re: /aws|amazon|cloud|nube|sysops/i, query: "AWS SysOps SOA-C02", pathId: "aws-architect" },
    { id: "az-900", label: "Azure Fundamentals (AZ-900)", re: /azure|microsoft|cloud|nube/i, query: "Azure AZ-900" },
    { id: "az-104", label: "Azure Administrator (AZ-104)", re: /azure|microsoft|cloud|nube/i, query: "Azure AZ-104" },
    { id: "gcp-ace", label: "GCP Associate Cloud Engineer", re: /gcp|google cloud|cloud|nube/i, query: "GCP Associate Cloud Engineer", pathId: "gcp-cloud" },
    { id: "ccna", label: "Cisco CCNA (200-301)", re: /cisco|ccna|red|redes|network|routing|switching|vlan|bgp|ospf/i, query: "Cisco CCNA 200-301" },
    { id: "ccnp", label: "Cisco CCNP ENCOR (350-401)", re: /cisco|ccnp|red|redes|network|bgp|ospf/i, query: "Cisco CCNP ENCOR 350-401" },
    { id: "net-plus", label: "CompTIA Network+", re: /red|redes|network|comptia/i, query: "CompTIA Network+" },
    { id: "fcp", label: "Fortinet FCP / NSE 4", re: /forti|firewall|cortafuegos|nse|fcp/i, query: "Fortinet NSE 4 FortiGate" },
    { id: "sec-plus", label: "CompTIA Security+", re: /seguridad|security|ciber|cyber|pentest|comptia/i, query: "CompTIA Security+" },
    { id: "oscp", label: "OSCP", re: /seguridad|security|ciber|pentest|oscp|ethical/i, query: "OSCP penetration testing" },
    { id: "pcep", label: "PCEP (Python Entry)", re: /python|programaci|coding|c[oó]digo|ia|ai/i, query: "PCEP Python certification" },
    { id: "pcap", label: "PCAP (Python Associate)", re: /python|programaci|coding|c[oó]digo|ia|ai/i, query: "PCAP Python certification" },
    { id: "dp-900", label: "Microsoft Azure Data (DP-900)", re: /sql|database|base de datos|postgres|mysql|data|datos/i, query: "Azure DP-900 SQL" },
    { id: "dp-300", label: "Microsoft Azure DBA (DP-300)", re: /sql|database|base de datos|postgres|mysql|dba/i, query: "Azure DP-300 database" },
  ];
  function examsFor(topic) {
    const q = String(topic || "").trim();
    const matched = q ? EXAMS.filter(e => e.re.test(q)) : [];
    const rest = EXAMS.filter(e => !matched.includes(e));
    return { matched, all: [...matched, ...rest] };
  }
  const examById = id => EXAMS.find(e => e.id === id) || null;
  const examByLabel = label => EXAMS.find(e => e.label.toLowerCase() === String(label || "").trim().toLowerCase()) || null;

  root.StudySurvey = ({ el, btn, row, info, box, head, icon, t, lang, catalog }) => {
    const nice = date => new Date(date + "T12:00").toLocaleDateString(lang(), { day: "numeric", month: "long", year: "numeric" });
    const time = min => min < 60 ? Math.round(min) + " min" : (Math.round(min / 6) / 10).toLocaleString(lang()) + " h";
    const approx = (min, cap = false) => {
      const es = min < 60 ? (cap ? "Unos " : "unos ") : (cap ? "Unas " : "unas ");
      return t(cap ? "About " : "about ", es) + time(min);
    };
    const today = () => StudyAcademy.iso();
    const TARGET = { exam: () => t("Which exam? For example, EX200 *", "¿Qué examen? Por ejemplo, EX200 *"), work: () => t("What do you need to do?", "¿Qué necesitas saber hacer?"),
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
    function planQuestions(plan, changed = () => {}, opts = {}) {
      const set = (k, v) => { plan[k] = v; if (k !== "target") changed(); };
      const line = el("p", "plan-line"), say = () => {
        const p = pace(plan, 0, today());
        line.textContent = p.over ? t("That date has already passed.", "Esa fecha ya ha pasado.")
          : !plan.minutes ? t("No timetable. You study when you can.", "Sin horario. Estudias cuando puedas.")
          : time(plan.minutes * plan.days) + t(" a week", " a la semana") + (p.left === 0 ? " · " + t("Today is the date.", "Hoy es la fecha.") : p.have != null ? " · " + time(p.have) + (plan.date ? t(" until ", " hasta el ") + nice(plan.date) : t(" in total", " en total")) : "");
      };
      const target = field("target", TARGET[plan.goal](), "text", plan.target, v => set("target", v), { maxLength: 120, required: plan.goal === "exam" });
      const targetInput = target.querySelector("input");
      const { matched, all } = examsFor(opts.topic || "");
      const examSel = el("select", "");
      examSel.id = "q-exam";
      examSel.setAttribute("aria-label", t("Exam", "Examen"));
      const addOpt = (parent, value, label) => { const o = el("option", "", label); o.value = value; parent.append(o); };
      addOpt(examSel, "", t("Choose an exam…", "Elige un examen…"));
      if (matched.length) {
        const g1 = el("optgroup", ""); g1.label = t("Suggested for this course", "Sugeridos para este curso");
        for (const ex of matched) addOpt(g1, ex.id, ex.label);
        examSel.append(g1);
        const others = all.filter(e => !matched.includes(e));
        if (others.length) {
          const g2 = el("optgroup", ""); g2.label = t("Other exams", "Otros exámenes");
          for (const ex of others) addOpt(g2, ex.id, ex.label);
          examSel.append(g2);
        }
      } else {
        for (const ex of all) addOpt(examSel, ex.id, ex.label);
      }
      addOpt(examSel, "other", t("Other exam (write it below)", "Otro examen (escríbelo abajo)"));
      const known = examByLabel(plan.target);
      examSel.value = known ? known.id : plan.target ? "other" : "";
      const examHint = el("small", "muted small");
      const syncExamHint = () => {
        const ex = examById(examSel.value);
        examHint.textContent = ex
          ? t("Suggested focus: ", "Enfoque sugerido: ") + ex.query
          : examSel.value === "other" ? t("Write the exam code or name below.", "Escribe el código o nombre del examen abajo.") : "";
      };
      syncExamHint();
      examSel.onchange = () => {
        const ex = examById(examSel.value);
        if (ex) {
          plan.target = ex.label;
          if (targetInput) targetInput.value = ex.label;
          opts.onExamPick?.(ex);
        } else {
          // Only an exam picked from the list is cleared. What the learner wrote stays.
          if (EXAMS.some(x => x.label === plan.target)) {
            plan.target = "";
            if (targetInput) targetInput.value = "";
          }
          if (examSel.value === "other") targetInput?.focus?.();
        }
        syncExamHint();
        changed();
      };
      const examLbl = el("label", "", t("Which exam are you preparing for?", "¿Qué examen quieres preparar?"));
      examLbl.htmlFor = "q-exam";
      const examBox = el("div", "create-field", examLbl, examSel, examHint);
      examBox.classList.toggle("hidden", plan.goal !== "exam");
      const both = (k, v) => { set(k, v); say(); };
      say();
      const days = choice("days", t("How many days a week?", "¿Cuántos días a la semana?"), numbers([1, 2, 3, 4, 5, 6, 7], ""), String(plan.days), v => both("days", Number(v)));
      days.classList.toggle("hidden", !plan.minutes);
      return [
        choice("goal", t("What is it for?", "¿Para qué lo quieres?"), [["learn", t("Learn", "Aprender")], ["exam", t("Pass an exam", "Aprobar un examen")], ["work", t("Use it at work", "Usarlo en el trabajo")], ["refresh", t("Refresh it", "Refrescarlo")]],
          plan.goal, v => {
            set("goal", v);
            target.firstChild.textContent = TARGET[v]();
            examBox.classList.toggle("hidden", v !== "exam");
            const inp = target.querySelector?.("input");
            if (inp) inp.required = v === "exam";
          }),
        examBox,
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
      diagrams: () => [t("Draw diagrams", "Dibujar esquemas"), t("Not built in yet. Ask a free AI for a text or Mermaid diagram and paste it in Notebook or while editing the chapter in review.", "Todavía no está integrado. Puedes pedir un esquema en texto o Mermaid a una IA gratuita y pegarlo en el Cuaderno o al editar el capítulo en la revisión.")],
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
      convert: () => [t("Formats that are not read", "Formatos que no se leen"), t("Save them as PDF, EPUB, Word or text.", "Guárdalos como PDF, EPUB, Word o texto.")],
      office: () => [t("Files that cannot be opened", "Archivos que no se pueden abrir"), t("They may be damaged or have a password.", "Pueden estar dañados o tener contraseña.")],
      anki: () => [t("Anki decks in the new format", "Mazos de Anki en el formato nuevo"), t("Export them again for older versions of Anki.", "Expórtalos otra vez para versiones antiguas de Anki.")],
      masked: () => [t("With passwords or keys as examples", "Con contraseñas o claves de ejemplo"), t("The values were hidden. The rest was read.", "Los valores se han tapado. El resto se ha leído.")],
      advert: () => [t("Advertising", "Publicidad"), t("Offers and social media. Left out.", "Ofertas y redes sociales. Se han dejado fuera.")],
      repeated: () => [t("Repeated", "Repetidos"), t("They say the same as another file.", "Dicen lo mismo que otro archivo.")],
      empty: () => [t("Without text", "Sin texto"), ""],
      large: () => [t("Too large", "Demasiado grandes"), t("Up to 16 MB of text per file.", "Hasta 16 MB por archivo de texto.")],
      sensitive: () => [t("Possible passwords or keys inside", "Con posibles contraseñas o claves"), t("Left out on purpose.", "Se han dejado fuera a propósito.")],
      error: () => [t("Could not be read", "No se han podido leer"), t("They may be damaged or protected.", "Pueden estar dañados o protegidos.")],
      unwanted: () => [t("Videos left out", "Vídeos descartados"), t("You asked not to use them.", "Has pedido no usarlos.")],
    };
    const GUIDE = {
      scanned: () => [
        t("Run OCR with a free tool on your computer: OCRmyPDF (ocrmypdf -l spa+eng file.pdf file-ocr.pdf), NAPS2 or PDF24.", "Pasa reconocimiento de texto (OCR) gratis en tu ordenador: OCRmyPDF (ocrmypdf -l spa+eng archivo.pdf archivo-ocr.pdf), NAPS2 o PDF24."),
        t("If you prefer no install, upload the PDF to Google Drive, open it with Google Docs and download it as .txt (avoid external sites for private material).", "Si prefieres no instalar nada, súbelo a Google Drive, ábrelo con Documentos de Google y descárgalo como .txt (evita webs externas para material privado)."),
        t("Use the button next to the file below to reload only that version.", "Usa el botón junto al archivo de abajo para volver a cargar solo esa versión."),
      ],
      partly: () => [
        t("Run OCR only on the missing pages with OCRmyPDF (ocrmypdf --skip-text -l spa+eng file.pdf file-ocr.pdf), NAPS2 or PDF24.", "Aplica OCR solo a las páginas sin texto con OCRmyPDF (ocrmypdf --skip-text -l spa+eng archivo.pdf archivo-ocr.pdf), NAPS2 o PDF24."),
        t("Reload the processed PDF next to its name below.", "Vuelve a cargar el PDF procesado junto a su nombre aquí abajo."),
      ],
      image: () => [
        t("Extract the text with a free tool: Windows PowerToys (Text Extractor) or Photos, Live Text on macOS/phone, or Google Lens.", "Extrae el texto con una herramienta gratuita: PowerToys (Extractor de texto) o Fotos en Windows, Texto en vivo en macOS/móvil, o Google Lens."),
        t("On Linux you can run: tesseract image.png output -l spa+eng (or use gImageReader).", "En Linux puedes usar: tesseract imagen.png salida -l spa+eng (o gImageReader)."),
        t("Save the text as .txt or .md and reload it next to the image below.", "Guarda el texto como .txt o .md y vuelve a cargarlo junto a la imagen aquí abajo."),
      ],
      transcript: () => [
        t("Download the .vtt or .srt subtitles if the course platform offers them.", "Descarga los subtítulos .vtt o .srt si la plataforma del curso los ofrece."),
        t("Or transcribe locally for free with Buzz, Subtitle Edit or Whisper (whisper video.mp4 --model base --output_format vtt).", "O transcribe gratis en tu ordenador con Buzz, Subtitle Edit o Whisper (whisper video.mp4 --model base --output_format vtt)."),
        ...(catalog().transcribe ? [t("This server also supports transcription: tick “Transcribe audio/video” when adding material.", "Este servidor también transcribe: marca «Transcribir audio/vídeo» al añadir material.")] : []),
        t("Reload the .vtt or .srt file next to the recording below.", "Vuelve a cargar el archivo .vtt o .srt junto a la grabación aquí abajo."),
      ],
      convert: () => [
        t("For old Word or PowerPoint files (.doc, .ppt) and spreadsheets, open them in LibreOffice and save them as .docx, .pptx or PDF.", "Para Word o PowerPoint antiguos (.doc, .ppt) y hojas de cálculo, ábrelos en LibreOffice y guárdalos como .docx, .pptx o PDF."),
        t("For MOBI, AZW3 or DJVU ebooks, convert them to EPUB with Calibre.", "Para libros MOBI, AZW3 o DJVU, conviértelos a EPUB con Calibre."),
        t("For ZIP, RAR or 7z archives, unpack them with 7-Zip or your file manager and upload the documents inside.", "Para archivos ZIP, RAR o 7z, descomprímelos con 7-Zip o tu gestor de archivos y sube los documentos de dentro."),
      ],
      office: () => [
        t("Open it with its program or with LibreOffice, remove the password if it has one, and save a new copy.", "Ábrelo con su programa o con LibreOffice, quítale la contraseña si la tiene y guarda una copia nueva."),
        t("If it still fails, export it as PDF. Then reload only that file below.", "Si sigue fallando, expórtalo como PDF. Después vuelve a cargar solo ese archivo aquí abajo."),
      ],
      anki: () => [
        t("In Anki: File → Export, choose the deck and tick “Support older Anki versions”.", "En Anki: Archivo → Exportar, elige el mazo y marca «Compatible con versiones antiguas de Anki»."),
        t("Or export it as “Notes in Plain Text (.txt)”. Then reload only that file below.", "O expórtalo como «Notas en texto plano (.txt)». Después vuelve a cargar solo ese archivo aquí abajo."),
      ],
      language: () => [
        t("You can study it in its original language by switching the course language below.", "Puedes estudiarlo en su idioma original cambiando el idioma del curso aquí abajo."),
        t("Or translate it for free with LibreTranslate, Argos Translate, Calibre (Ebook Translator), DeepL free tier or a free AI.", "O tradúcelo gratis con LibreTranslate, Argos Translate, Calibre (Ebook Translator), DeepL gratis o una IA gratuita."),
        t("Save the translated text as .md, .txt, .pdf or .epub and upload it below.", "Guarda el texto traducido como .md, .txt, .pdf o .epub y súbelo aquí abajo."),
      ],
      error: () => [
        t("If the PDF asks for a password, remove it with qpdf (qpdf --decrypt in.pdf out.pdf) or print to PDF from your browser or LibreOffice.", "Si el PDF pide contraseña, quítala con qpdf (qpdf --decrypt entrada.pdf salida.pdf) o usa «Imprimir a PDF» desde el navegador o LibreOffice."),
        t("Save the repaired copy and reload only that file below.", "Guarda la copia reparada y vuelve a cargar solo ese archivo aquí abajo."),
      ],
      large: () => [
        t("Split large PDFs into smaller parts with PDFsam Basic or qpdf (qpdf in.pdf --pages . 1-80 -- part1.pdf).", "Divide los PDF grandes en partes más pequeñas con PDFsam Basic o qpdf (qpdf entrada.pdf --pages . 1-80 -- parte1.pdf)."),
        t("Or place large books in an inbox/ folder on the server (it accepts up to 400 MB per book).", "O deja los libros grandes en una carpeta de inbox/ en el servidor (admite hasta 400 MB por libro)."),
      ],
      sensitive: () => [
        t("Replace any real password, key or token with a placeholder like YOUR_KEY.", "Sustituye cualquier contraseña, clave o token real por un marcador como TU_CLAVE."),
        t("Save the cleaned copy and reload only that file below.", "Guarda la copia limpia y vuelve a cargar solo ese archivo aquí abajo."),
      ],
      empty: () => [
        t("If it is a scanned PDF, run OCR first (OCRmyPDF, NAPS2 or PDF24).", "Si es un PDF escaneado, pásale primero OCR (OCRmyPDF, NAPS2 o PDF24)."),
        t("If it is a blank file, add content or discard it and reload the complete version below.", "Si es un archivo en blanco, añade contenido o descártalo y carga la versión completa aquí abajo."),
      ],
    };
    const FIXABLE = new Set(Object.keys(GUIDE));
    const item = (mark, cls, [title, note], extra) => el("li", "finding " + cls, el("span", "finding-ic", icon(mark)), el("div", "", el("strong", "", title), note ? info(note) : null, extra));

    function timing(report, plan, edit) {
      const n = needs(report.outline, plan), total = n.total, must = report.outline.filter(x => x.required), p = pace(plan, total, today());
      const out = [el("p", "", approx(total, true) + ": " + new Intl.ListFormat(lang(), { type: "conjunction" }).format([[n.reading, t("of theory", "de teoría")], [n.videos, t("of video", "de vídeo")], [n.practice, t("of practice", "de práctica")], [n.review, t("of review", "de repaso")]].filter(x => x[0]).map(x => time(x[0]) + " " + x[1])) + ".")];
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
        const short = must.length && must.length < report.outline.length ? needs(must, plan).total : 0;
        if (short && short <= p.have) out.push(info(t("The required chapters alone do fit: ", "Solo los capítulos obligatorios sí caben: ") + time(short) + "."));
        if (fix.length) out.push(el("div", "", info(t("What you can change:", "Qué puedes cambiar:")), row(fix)));
      } else if (p.over) {
        const fix = [btn(t("Remove the date", "Quitar la fecha"), () => edit({ date: null }))];
        if (plan.minutes && p.move) fix.push(btn(t("Move the date to ", "Mover la fecha al ") + nice(p.move), () => edit({ date: p.move })));
        out.push(el("div", "", info(t("What you can change:", "Qué puedes cambiar:")), row(fix)));
      } else if (!plan.minutes && p.minutes != null && p.minutes > 240) {
        out.push(el("div", "", info(t("What you can change:", "Qué puedes cambiar:")), row(
          btn(t("Remove the date", "Quitar la fecha"), () => edit({ date: null })),
          btn(t("Study 60 min a day", "Estudiar 60 min al día"), () => edit({ minutes: 60 })),
        )));
      } else if (!plan.minutes && !plan.date) {
        out.push(row(btn(t("Try 30 min a day", "Probar 30 min al día"), () => edit({ minutes: 30 }))));
      }
      out.push(info(t("It is an estimate from the length of the texts, the labs and your level.", "Es una estimación según el largo de los textos, los laboratorios y tu nivel.")));
      return box(head(plan.date || plan.hours ? t("Is there enough time?", "¿Da tiempo?") : t("How long will it take?", "¿Cuánto se tarda?")), out);
    }

    // ---- how the course will be ----
    const PART = {
      summary: { icon: "notebook", name: () => t("Summaries", "Resúmenes"), none: () => t("Your texts are already short", "Tus textos ya son breves") },
      examples: { icon: "examples", name: () => t("Examples", "Ejemplos"), none: () => t("Your material has none", "Tu material no trae") },
      videos: { icon: "play", name: () => t("Videos", "Vídeos"), none: () => t("Your material has none", "Tu material no trae") },
      exercises: { icon: "practice", name: () => t("Exercises", "Ejercicios"), none: () => t("Your material has none", "Tu material no trae") },
      tests: { icon: "recall", name: () => t("Questions", "Preguntas"), none: () => t("Your material has none", "Tu material no trae") },
    };
    const FORMAT = {
      full: () => [t("Complete", "Completo"), t("Everything your material has", "Todo lo que trae tu material")],
      theory: () => [t("Only theory", "Solo teoría"), t("Explanations, summaries and examples", "Explicaciones, resúmenes y ejemplos")],
      practice: () => [t("Hands on", "Práctico"), t("Exercises and questions first", "Primero ejercicios y preguntas")],
      notes: () => [t("Summaries and notes", "Resúmenes y apuntes"), t("The essential, with the whole text behind", "Lo esencial, con el texto completo detrás")],
    };
    // The same choice before the course and later in Settings. have: how many of each there are. changed gets { parts, main }.
    function formatChoice(plan, have, changed) {
      let main;
      const some = k => !have || have[k] > 0;
      const set = patch => { Object.assign(plan, patch); if (!wanted(plan).includes(plan.main)) plan.main = ""; paint(); changed({ parts: plan.parts, main: plan.main }); };
      const presets = choice("format", t("How do you want it?", "¿Cómo lo quieres?"), Object.keys(FORMATS).map(k => [k, ...FORMAT[k]()]), formatOf(plan), k => set({ ...FORMATS[k] }));
      const parts = el("div", "part-list");
      const mark = () => { for (const b of presets.querySelectorAll(".pick")) { const on = b.dataset.value === formatOf(plan); b.classList.toggle("on", on); b.setAttribute("aria-pressed", String(on)); } };
      for (const k of PARTS) {
        const box = el("input", ""), n = have?.[k];
        Object.assign(box, { type: "checkbox", id: "part-" + k, disabled: !some(k) });
        box.onchange = () => { const on = new Set(wanted(plan)); on[box.checked ? "add" : "delete"](k); const list = PARTS.filter(x => on.has(x)); set({ parts: list.length === PARTS.length ? null : list }); };
        const l = el("label", "part" + (some(k) ? "" : " none"), box, icon(PART[k].icon), el("span", "", el("strong", "", PART[k].name()), el("small", "muted", some(k) ? n ? n.toLocaleString(lang()) : "" : PART[k].none())));
        parts.append(l);
      }
      const paint = () => {
        mark();
        for (const k of PARTS) parts.querySelector("#part-" + k).checked = some(k) && wanted(plan).includes(k);
        const list = PARTS.filter(k => k !== "tests" && some(k) && wanted(plan).includes(k));  // questions are asked at the end
        const shownMain = list.includes(plan.main) ? plan.main : "";
        const next = choice("main", t("What should come first in each chapter?", "¿Qué va primero en cada capítulo?"), [["", t("The explanation", "La explicación")], ...list.map(k => [k, PART[k].name()])], shownMain, v => set({ main: v }));
        next.hidden = !list.length;
        // Only when its answers change: the button in use stays where it is.
        const said = list.join();
        if (!main) { main = next; main.dataset.said = said; }
        else if (main.dataset.said !== said) { next.dataset.said = said; main.replaceWith(next); main = next; }
        else for (const b of main.querySelectorAll(".pick")) { const on = b.dataset.value === shownMain; b.classList.toggle("on", on); b.setAttribute("aria-pressed", String(on)); }
      };
      paint();
      return el("div", "stack format-choice", presets, el("fieldset", "question", el("legend", "", t("What it includes", "Qué incluye")), parts), main);
    }
    function sampleOf(x, plan) {
      const on = new Set(wanted(plan)), code = c => el("pre", "", el("code", "", c)), out = [];
      const piece = (title, ...rest) => el("div", "sample-piece", el("h3", "", title), rest);
      if (on.has("summary") && x.summary.lines.length) out.push(["summary", piece(t("The essential", "Lo esencial"), el("ul", "", x.summary.lines.map(l => el("li", "", l.replace(/\*\*|`/g, "")))))]);
      if (x.text) out.push(["", piece(t("Explanation", "Explicación"), el("p", "sample-text", x.text.replace(/```[\s\S]*?(```|$)|\*\*|`/g, " ").replace(/\s+/g, " ").trim().slice(0, 420).replace(/\s\S*$/, "") + "…"))]);
      if (on.has("examples") && x.example) out.push(["examples", piece(t("An example", "Un ejemplo"), x.example.text ? info(x.example.text) : null, x.example.code ? code(x.example.code) : null)]);
      if (on.has("videos") && x.video) out.push(["videos", piece(t("A video", "Un vídeo"), el("p", "", x.video))]);
      if (on.has("exercises") && x.exercise) out.push(["exercises", piece(t("An exercise", "Un ejercicio"), el("p", "", el("strong", "", x.exercise.title)), x.exercise.text ? info(x.exercise.text) : null)]);
      if (on.has("tests") && x.question) out.push(["tests", piece(t("A question", "Una pregunta"), el("p", "", x.question.question), el("details", "", el("summary", "", t("See the answer", "Ver la respuesta")), el("p", "", x.question.answer)))]);
      return out.sort((a, b) => (b[0] === plan.main) - (a[0] === plan.main)).map(a => a[1]);
    }
    // The course before it exists: how long it is, what it has and how a chapter looks. Choosing changes it at once, without asking the server.
    function preview(r, plan, keep, after, add, complete) {
      const have = Object.fromEntries(PARTS.map(k => [k, r.outline.reduce((n, x) => n + x.has[k], 0)]));
      const lacks = ["videos", "exercises"].filter(k => !have[k]);
      const big = el("div", "course-long"), index = el("ol", "course-index"), example = el("div", "sample"), long = r.outline.length > 12;
      big.id = "course-long"; index.id = "course-index";
      const fold = long ? btn(t(`See all ${r.outline.length} chapters`, `Ver los ${r.outline.length} capítulos`), () => {
        const open = index.classList.toggle("open");
        fold.textContent = open ? t("See fewer", "Ver menos") : t(`See all ${r.outline.length} chapters`, `Ver los ${r.outline.length} capítulos`);
        fold.setAttribute("aria-expanded", String(open));
      }) : null;
      const cells = r.outline.map(x => {
        const min = el("span", "ci-time"), has = el("span", "ci-has");
        index.append(el("li", "", el("span", "ci-title", x.title), has, min));
        return { x, min, has };
      });
      const paint = () => {
        const n = needs(r.outline, plan), p = pace(plan, n.total, today()), on = wanted(plan);
        const fact = (value, label) => el("div", "long-fact", el("strong", "", value), el("span", "", label));
        big.replaceChildren(...[fact(String(r.chapters), r.chapters === 1 ? t("chapter", "capítulo") : t("chapters", "capítulos")), fact(time(n.total), t("in total", "en total")),
          p.finish ? fact(nice(p.finish), t("the end, at your pace", "el final, a tu ritmo")) : null].filter(Boolean));
        cells.forEach(({ x, min, has }, i) => {
          min.textContent = time(n.each[i]);
          has.replaceChildren(...PARTS.filter(k => on.includes(k) && x.has[k]).map(k => { const s = el("span", "", icon(PART[k].icon)); s.title = PART[k].name(); s.setAttribute("role", "img"); s.setAttribute("aria-label", PART[k].name()); return s; }));
        });
        if (r.sample) example.replaceChildren(...sampleOf(r.sample, plan));
        after();
      };
      paint();
      const card = box(head(t("How your course will be", "Así será tu curso")), big, formatChoice(plan, have, patch => { paint(); keep(patch); }),
        complete ? row(btn(t("Complete the course", "Completar el curso"), complete, false, { id: "preview-fill" }), info(t("Create exercises without AI or use AI to add questions, examples and explanations too.", "Crea ejercicios sin IA o usa una IA para añadir también preguntas, ejemplos y explicaciones."))) : null,
        add && lacks.length ? row(info(t("Would you like it to have ", "¿Quieres que tenga ") + new Intl.ListFormat(lang(), { type: "disjunction" }).format(lacks.map(k => PART[k].name().toLocaleLowerCase(lang()))) + t("? Add material that has them.", "? Añade material que los traiga.")), btn(t("Add material", "Añadir material"), add, false, { id: "preview-more" })) : null,
        info(t("Nothing is lost: you can change it later in Settings.", "No se pierde nada: puedes cambiarlo después en Ajustes.")));
      card.id = "course-preview";
      return [card, box(head(t("Chapters", "Capítulos")), index, fold),
        r.sample ? el("details", "card sample-card", el("summary", "", t("See a sample chapter: ", "Ver un capítulo de muestra: ") + r.sample.title), example) : null].filter(Boolean);
    }

    function report(draft, { edit, keep, next, back, add, again, reload, busy }) {
      const r = draft.report, plan = { ...DEFAULTS, ...draft.plan }, files = draft.inventory, get = k => r.alone.find(x => x.id === k);
      const whole = get("theory").n === r.chapters, full = whole && get("examples").n === r.chapters && get("practice").n === r.chapters;
      const lead = full ? t("Your sources are enough. No AI needed.", "Tus fuentes bastan. No hace falta IA.")
        : whole ? t("There is enough for a good course without AI. Some extras are missing.", "Hay suficiente para un buen curso sin IA. Le faltan algunos extras.")
        : t("There is enough to start without AI, but some parts lack an explanation.", "Se puede empezar sin IA, pero hay partes sin explicación.");
      const root = el("div", "stack");
      root.id = "report";
      const reloadControl = (fileName, labelText) => {
        if (!reload) return null;
        const status = info("");
        status.setAttribute("role", "status");
        const picker = el("input", "");
        picker.type = "file";
        picker.accept = ".pdf,.epub,.docx,.pptx,.odt,.odp,.apkg,.md,.txt,.rst,.html,.htm,.vtt,.srt,.url";
        picker.hidden = true;
        const trigger = btn(labelText || t("Reload this file", "Volver a cargar este archivo"), () => picker.click(), false, { disabled: busy });
        picker.onchange = async () => {
          const picked = picker.files?.[0];
          if (!picked) return;
          trigger.disabled = true;
          status.textContent = t("Loading…", "Cargando…");
          try {
            await reload(fileName, picked);
          } catch (err) {
            trigger.disabled = false;
            status.textContent = err?.message || t("Could not reload that file.", "No se ha podido volver a cargar ese archivo.");
          } finally {
            picker.value = "";
          }
        };
        return el("span", "reload-ctl", picker, trigger, status);
      };
      const guideBox = reasonKey => {
        const steps = GUIDE[reasonKey]?.();
        if (!steps?.length) return null;
        return el("details", "guide-steps", el("summary", "", t("How to fix it step by step", "Cómo solucionarlo paso a paso")), el("ol", "guide-list", steps.map(s => el("li", "", s))));
      };
      let when = null;
      const retime = () => { const now = timing(r, plan, edit); when?.replaceWith(now); when = now; };
      const langGap = r.missing.find(x => x.id === "language");
      if (langGap) {
        const langName = { es: t("Spanish", "español"), en: t("English", "inglés"), fr: t("French", "francés"), de: t("German", "alemán"), pt: t("Portuguese", "portugués"), it: t("Italian", "italiano") }[r.language] || r.language || t("another language", "otro idioma");
        const lTitle = t(`Material appears to be in ${langName}`, `El material parece estar en ${langName}`);
        const lNote = (r.language === "es" || r.language === "en")
          ? MISSING.language(langGap)[1]
          : t("You can add a translated copy or look for material in your course language before publishing.", "Puedes añadir una copia traducida o buscar material en el idioma del curso antes de publicar.");
        const switchBtn = back && (r.language === "es" || r.language === "en")
          ? btn(t("Switch course language", "Cambiar el idioma del curso"), () => back("answers", r.language), true, { id: "report-lang-switch", disabled: busy })
          : null;
        root.append(el("div", "note warn stack tight lang-mismatch-banner",
          el("strong", "", lTitle),
          el("p", "plain", lNote),
          row(switchBtn, add ? btn(t("Add material in course language", "Añadir material en el idioma del curso"), add, false, { disabled: busy }) : null)));
      }
      root.append(...preview(r, plan, patch => keep(patch), retime, add, draft.review && next ? () => next("fill") : null), when);
      const fixableCount = files.problems.filter(x => FIXABLE.has(x.reason)).length;
      const hasLangGap = r.missing.some(x => x.id === "language");
      const moreLabel = fixableCount
        ? t(`Your material in detail · ${fixableCount} ${fixableCount === 1 ? "file needs" : "files need"} attention`, `Tu material en detalle · ${fixableCount} ${fixableCount === 1 ? "archivo necesita" : "archivos necesitan"} atención`)
        : t("Your material in detail", "Tu material en detalle");
      const more = el("details", "card report-more", el("summary", "", moreLabel));
      more.dataset.keep = "report-more";
      if (fixableCount > 0 || hasLangGap) more.open = true;
      more.append(el("div", "summary", el("div", "summary-icon", icon(whole ? "check" : "coverage")), el("div", "summary-text", el("p", "lead", lead),
        info(chapters(r.chapters) + " · " + count(r.sources, t("source", "fuente"), t("sources", "fuentes")) + " · " + count(files.files, t("file", "archivo"), t("files", "archivos"))),
        info(t("AI used so far: none. Cost: 0 €.", "IA usada hasta ahora: ninguna. Coste: 0 €.")))));
      more.append(box(head(t("With your sources alone", "Solo con tus fuentes")), el("div", "gauges", r.alone.map(x => {
        const line = el("span", "progress", el("span"));
        line.firstChild.style.width = 100 * x.n / Math.max(1, x.total) + "%";
        return el("div", "gauge", el("span", "", ALONE[x.id]()), el("strong", "", x.n + "/" + x.total), line);
      })), r.conflicts ? info(t("Your sources disagree on ", "Tus fuentes se contradicen en ") + count(r.conflicts, t("point. You will decide in the review.", "punto. Lo decides en la revisión."), t("points. You will decide in the review.", "puntos. Lo decides en la revisión."))) : null,
        r.extra ? info(t("Your books also cover ", "Tus libros tratan además ") + count(r.extra, t("topic", "tema"), t("topics", "temas")) + t(" outside this syllabus. They stay hidden, and you can add them in the review.", " que no están en este temario. Quedan ocultos y puedes añadirlos en la revisión.")) : null));
      const engine = catalog().ai, offer = plan.ai !== "no" && (engine === "local" || engine === "api" && plan.ai === "paid");
      more.append(box(head(t("What AI would improve", "Qué mejoraría con IA")), r.ai.length ? el("ul", "findings", r.ai.map(x => item("spark", plan.uses.includes(x.id) ? "wanted" : "", AI[x.id](x.n)))) : info(t("Nothing important.", "Nada importante.")),
        info(plan.ai === "no" ? t("You chose not to use it. You can change that at any time.", "Has elegido no usarla. Puedes cambiarlo cuando quieras.")
          : t("You can complete the course in review. You approve every text.", "Puedes completar el curso en la revisión. Tú apruebas cada texto.")),
        offer && again ? row(btn(engine === "local" ? t("Write flashcards with the local AI", "Redactar fichas con la IA local") : t("Write flashcards with the configured AI", "Redactar fichas con la IA configurada"), again, false, { id: "report-ai", disabled: busy })) : null));
      const why = Object.entries(files.reasons).filter(([k]) => REASON[k]);
      const missing = [...why.map(([k, n]) => {
        const names = files.problems.filter(x => x.reason === k).map(x => x.file), [title, note] = REASON[k]();
        const fixable = FIXABLE.has(k);
        const listNode = el("details", "names", el("summary", "", t("See files", "Ver archivos") + (names.length > 5 ? " · " + names.length : "")),
          el("ul", fixable ? "problem-files" : "", names.map(fname => fixable && reload
            ? el("li", "problem-file-row", el("span", "problem-file-name", fname), reloadControl(fname))
            : el("li", "", fname))));
        if (fixable && names.length <= 5) listNode.open = true;
        return item("incident", ["unwanted", "repeated", "masked", "advert"].includes(k) ? "quiet" : "warn", [title + " · " + n, note],
          el("div", "stack tight", fixable ? guideBox(k) : null, listNode));
      }), ...r.missing.map(x => {
        let extra = null;
        if (x.id === "language") {
          const switchLang = back && (r.language === "es" || r.language === "en")
            ? btn(t("Switch course language", "Cambiar el idioma del curso"), () => back("answers", r.language), false, { disabled: busy })
            : null;
          extra = el("div", "stack tight", guideBox("language"), row(reloadControl("", t("Add a translated copy", "Añadir una copia traducida")), switchLang));
        } else if (["official", "undated"].includes(x.id)) {
          extra = row(btn(t("Open sources in review", "Ir a fuentes en la revisión"), () => next("sources"), false, { disabled: busy }));
        } else if (["theory", "single"].includes(x.id) && add) {
          extra = row(btn(t("Add more material", "Añadir más material"), add, false, { disabled: busy }));
        }
        return item("weak", x.id === "theory" ? "warn" : "quiet", MISSING[x.id](x), extra);
      })];
      more.append(box(head(t("What is missing", "Qué falta")), missing.length ? el("ul", "findings", missing) : info(t("Nothing found. Everything was read.", "Nada. Se ha leído todo."))));
      root.append(more);
      root.append(el("div", "publish-bar row", btn(t("Continue", "Seguir"), () => next(), true, { id: "report-continue", disabled: busy }),
        back ? btn(t("Change answers", "Cambiar respuestas"), () => back(), false, { id: "report-back", disabled: busy }) : null));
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
    return { planQuestions, sourceQuestions, formatChoice, report, status, nice };
  };
  Object.assign(root.StudySurvey, { PARTS, FORMATS, wanted, formatOf, needs, EXAMS, examsFor });
  root.StudySurvey.pace = pace;
  root.StudySurvey.DEFAULTS = DEFAULTS;
  if (typeof module !== "undefined") module.exports = { pace, DEFAULTS, PARTS, FORMATS, wanted, formatOf, needs, EXAMS, examsFor };
})(typeof window === "undefined" ? globalThis : window);
