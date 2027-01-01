"use strict";
// Shared by the two course readers. Model output only ever becomes text nodes.
window.StudyAI = (t, request, source) => {
  function node(tag, cls, ...children) {
    const n = document.createElement(tag);
    n.className = cls;
    n.append(...children.flat().filter(x => x != null && x !== false));
    return n;
  }
  const note = text => node("small", "small muted", text);
  const warning = text => node("p", "ai-warning", text);
  const button = (text, fn, primary = false) => Object.assign(node("button", primary ? "primary" : "", text), { type: "button", onclick: fn });
  const row = (...x) => node("div", "row", ...x);
  const offline = () => t("Offline. Reconnect to Study Lab and try again.", "Sin conexión. Vuelve a conectarte a Study Lab e inténtalo de nuevo.");
  const tiny = () => t("Small model. It often makes mistakes.", "Modelo pequeño. Se equivoca a menudo.");
  const guide = () => t("Course excerpts", "Fragmentos del curso");
  const isEs = () => t("en", "es") === "es";
  function redact(text) {
    return (window.StudyGrade?.redact?.(text) ?? String(text || ""))
      .replace(/-----BEGIN [\w ]*PRIVATE KEY-----[\s\S]*?(?:-----END[^\n-]*-----|$)/g, "[…]")
      .replace(/(\b[\w-]*(?:api[_-]?key|password|token|secret)[\w-]*["']?\s*[:=]\s*)(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|(?:bearer|basic)\s+\S+|\S+)/gi, "$1[…]")
      .replace(/(\bauthorization["']?\s*[:=]\s*["']?(?:bearer|basic)\s+)[^\s"'$<{]+/gi, "$1[…]")
      .replace(/(\b[a-z][a-z0-9+.-]*:\/\/[^\s:@\/]*:)[^\s\/]+@/gi, "$1[…]@")
      .replace(/(\s--?(?:password|passwd|pass|token|secret|api-?key)(?:[ \t]+|=))(?:"(?:\\.|[^"\\])*"|'[^']*'|\S+)/gi, "$1[…]")
      .replace(/\b(?:sk-[a-zA-Z0-9_-]{20,}|AKIA[A-Z0-9]{16}|ghp_\w{20,})/g, "[…]");
  }
  function buildPrompt(spec = {}) {
    const es = isEs();
    const mode = spec.mode || "explain";
    const headers = {
      hint: es ? "Dame una pista breve para este ejercicio sin escribir la solución completa. Dime qué mirar primero y por qué."
        : "Give me one short hint for this exercise without writing the full solution. Tell me what to check first and why.",
      explain: es ? "Explícame esto paso a paso y con claridad." : "Explain this step by step clearly.",
      review: es ? "Revisa lo que he hecho frente al enunciado. Señala el primer error o mejora y cómo comprobarlo."
        : "Review my work against the task. Point out the first mistake or improvement and how to verify it.",
      quiz: es ? "Hazme una pregunta práctica de repaso sobre este material y espera mi respuesta."
        : "Ask me one practice question on this material and wait for my answer.",
      exercise: es ? "Propón un ejercicio práctico parecido a este, con pistas por separado y sin dar la solución primero."
        : "Suggest a similar hands-on exercise, with separate hints and without giving the solution first.",
      conflict: es ? "Dos fuentes de mi curso se contradicen. Ayúdame a decidir cuál es correcta hoy, en qué contexto o versión aplica cada una y cómo comprobarlo."
        : "Two sources in my course disagree. Help me decide which one is accurate today, which context or version each applies to, and how to verify it.",
    };
    const parts = [headers[mode] || headers.explain];
    if (spec.conflict) {
      if (spec.topic) parts.push((es ? "Tema: " : "Topic: ") + redact(spec.topic).slice(0, 240));
      const fmtSide = (label, side) => {
        if (!side) return "";
        const meta = [side.title, side.kindLabel, side.date || (es ? "sin fecha" : "no date"), side.old ? (es ? "anticuado: " : "outdated: ") + side.old : ""].filter(Boolean).join(" · ");
        return (es ? `Opción ${label}` : `Option ${label}`) + (meta ? ` (${meta})` : "") + ":\n" + redact(side.text || "").slice(0, 1200);
      };
      const aText = fmtSide("A", spec.conflict.a), bText = fmtSide("B", spec.conflict.b);
      if (aText) parts.push(aText);
      if (bText) parts.push(bText);
    }
    if (spec.task && String(spec.task).trim()) parts.push((es ? "Ejercicio / Tema:\n" : "Exercise / Topic:\n") + redact(spec.task).trim().slice(0, 1500));
    if (spec.question && String(spec.question).trim()) parts.push((es ? "Mi pregunta:\n" : "My question:\n") + redact(spec.question).trim().slice(0, 1500));
    if (spec.work && String(spec.work).trim()) parts.push((es ? "Lo que he escrito / hecho:\n" : "What I wrote / did:\n") + redact(spec.work).trim().slice(0, 1800));
    if (spec.check && String(spec.check).trim()) parts.push((es ? "Resultado de la comprobación:\n" : "Check result:\n") + redact(spec.check).trim().slice(0, 1200));
    const excerpts = Array.isArray(spec.excerpts) ? spec.excerpts.filter(x => x && (x.text || x.title)).slice(0, 3) : [];
    if (excerpts.length) {
      const lines = excerpts.map((h, i) => `[${i + 1}] ${redact(h.title || (es ? "Fragmento" : "Excerpt")).slice(0, 160)}\n${redact(h.text || "").slice(0, 900)}`);
      parts.push((es ? "Fragmentos del curso:\n" : "Course excerpts:\n") + lines.join("\n\n"));
    }
    const out = parts.join("\n\n");
    return out.length > 5200 ? out.slice(0, 5190).trimEnd() + "\n[…]" : out;
  }
  function handoff(spec = {}) {
    const prompt = spec.prompt || buildPrompt(spec);
    const hasMaterial = Boolean(spec.prompt || (Array.isArray(spec.excerpts) && spec.excerpts.length) || spec.conflict);
    const hasWork = Boolean((spec.work && String(spec.work).trim()) || (spec.check && String(spec.check).trim()));
    const status = note("");
    status.setAttribute("role", "status");
    const pre = node("pre", "", prompt);
    const preview = node("details", "ai-handoff-preview", node("summary", "", t("Preview text to copy", "Ver texto que se copia")), pre);
    const label = spec.label || t("Copy for a free AI", "Copiar para una IA gratuita");
    const copyBtn = button(label, async () => {
      const ok = await StudyFlow.copy(prompt);
      if (ok) {
        copyBtn.textContent = t("Copied", "Copiado");
        status.textContent = t("Copied. Paste it into any free AI you use.", "Copiado. Pégalo en la IA gratuita que uses.");
        setTimeout(() => { copyBtn.textContent = label; }, 2400);
      } else {
        preview.open = true;
        getSelection().selectAllChildren(pre);
        status.textContent = t("Select and copy the text below.", "Selecciona y copia el texto de abajo.");
      }
    }, spec.primary !== false);
    const connectLink = spec.connect !== false ? Object.assign(node("a", "btn quiet", t("Connect an AI here", "Conectar una IA aquí")), { href: "/portable/index.html?view=ai" }) : null;
    const warningText = hasMaterial
      ? (hasWork
        ? t("Includes excerpts of your material and what you wrote. Remove any personal data or secrets first and share it only where you may.",
          "Lleva fragmentos de tu material y lo que has escrito. Quita antes cualquier dato personal o secreto y compártelo solo donde puedas.")
        : t("Includes excerpts of your material. Remove any personal data or secrets first and share it only where you may.",
          "Lleva fragmentos de tu material. Quita antes cualquier dato personal o secreto y compártelo solo donde puedas."))
      : (hasWork
        ? t("Includes your question and what you wrote. Remove any personal data or secrets first.",
          "Lleva tu pregunta y lo que has escrito. Quita antes cualquier dato personal o secreto.")
        : t("Includes your question. Remove any personal data or secrets first.",
          "Lleva tu pregunta. Quita antes cualquier dato personal o secreto."));
    return node("div", "ai-handoff stack", row(copyBtn, connectLink), status, note(warningText), preview);
  }
  function why(code) {
    const messages = {
      address: t("Check the address. Use HTTPS on the internet and avoid redirects.", "Revisa la dirección. Usa HTTPS en internet y evita las redirecciones."),
      key: t("The key was rejected. Check it or create a new one.", "Han rechazado la clave. Revísala o crea otra."),
      quota: t("Balance or service limit reached. Check your plan or try later.", "Sin saldo o has alcanzado el límite del servicio. Revisa tu plan o prueba más tarde."),
      daily: t("Daily limit reached. Try tomorrow or change it in Your AI.", "Has llegado al tope diario. Prueba mañana o cámbialo en Tu IA."),
      limit: t("Enter a whole number from 1 to 10,000.", "Elige un número entero de 1 a 10 000."),
      model: t("Model unavailable. Check its name or enter it manually.", "Modelo no disponible. Revisa el nombre o escríbelo a mano."),
      params: t("The model rejected the question. Try another chat model.", "El modelo ha rechazado la pregunta. Prueba otro modelo de conversación."),
      network: t("No connection to the service. Check the address and that it is running.", "No se puede llegar al servicio. Comprueba la dirección y que esté en marcha."),
      timeout: t("It took too long. Try a shorter question or a faster model.", "Ha tardado demasiado. Acorta la pregunta o prueba un modelo más rápido."),
      busy: t("Another question is in progress. Try again shortly.", "Hay otra consulta en curso. Vuelve a intentarlo en unos segundos."),
      machine: t("Connect a computer in Machines and choose it here.", "Conecta un equipo en Máquinas y selecciónalo aquí."),
      storage: t("Cannot save settings. Check server permissions and free space.", "No se pueden guardar los ajustes. Comprueba los permisos y el espacio del servidor."),
      space: t("The server could not save the draft. Check its free space. The chapters already saved stay.", "El servidor no ha podido guardar el borrador. Revisa su espacio libre. Los capítulos ya guardados se conservan."),
      signin: t("Sign in on a password-protected Study Lab server to change these settings.", "Inicia sesión en un servidor de Study Lab protegido con clave para cambiar estos ajustes."),
      off: t("Choose a model to test it.", "Elige un modelo para probarlo."),
      stopped: t("Stopped. The provider may still count this request.", "Consulta parada. El proveedor puede contabilizarla igualmente."),
      offline: offline(),
    };
    for (const cli of ["codex", "claude"]) {
      const login = cli === "codex" ? "codex login" : "claude auth login";
      const install = cli === "codex" ? "npm install -g @openai/codex" : "npm install -g @anthropic-ai/claude-code";
      messages["missing-" + cli] = t("Install it on that computer with ", "Instálalo en ese equipo con ") + install + t(" and run ", " y ejecuta ") + login;
      messages["login-" + cli] = t("Check the version and sign in on that computer with ", "Comprueba la versión e inicia sesión en ese equipo con ") + login;
    }
    return messages[code] || t("Unreadable response. Check the model and try again.", "No se entiende la respuesta. Revisa el modelo y vuelve a probar.");
  }
  function rich(text) {
    const inline = line => line.split(/(`[^`\n]+`|\*\*[^*\n]+\*\*)/).filter(Boolean).map(x =>
      /^`[^`]+`$/.test(x) ? node("code", "", x.slice(1, -1)) : /^\*\*[^*]+\*\*$/.test(x) ? node("strong", "", x.slice(2, -2)) : x);
    return node("div", "ai-text", window.StudyAI.fences(text).flatMap(part => {
      if (part.code) return node("pre", "", node("code", "", part.text));
      return part.text.split("\n").filter(x => x.trim()).map(x => {
        const title = x.match(/^#{1,6}\s+(.*)/), item = x.match(/^\s*(?:[-*•]|(\d{1,2})[.)])\s+(.*)/);
        return title ? node("p", "", node("strong", "", inline(title[1]))) : item ? node("p", "ai-item", node("span", "", item[1] ? item[1] + "." : "•"), node("span", "", inline(item[2]))) : node("p", "", inline(x));
      });
    }));
  }
  function reply(r, mode, actions, opts = {}) {
    const hits = r.sources || [];
    const refs = hits.length ? node("details", "card ai-refs", node("summary", "", t("Sources", "Fuentes") + " · " + hits.length), hits.map((h, n) => r.ai && !r.small ? node("div", "ai-ref", node("b", "", "[" + (n + 1) + "]"), source(h)) : source(h))) : null;

    const label = r.ai ? t("Your AI","Tu IA") : guide();
    const sugRow = r.suggestions?.length ? row(...r.suggestions.map(x => opts.onSuggest ? Object.assign(node("button", "fchip", x), { type: "button", onclick: () => opts.onSuggest(x) }) : node("span", "chip", x))) : null;
    const freeHandoff = !r.ai ? handoff({
      mode,
      question: opts.query || "",
      task: opts.task || "",
      work: opts.work || "",
      check: opts.check || "",
      excerpts: hits,
      connect: Boolean(r.connect || opts.connect !== false),
      primary: true,
    }) : null;
    const text = node("div", "ai-reply stack",
      node("strong", "kicker", label), r.error && warning(why(r.error)),
      r.outside && warning(t("This is not from your course. Double-check it.", "Esto no sale de tu curso: compruébalo")),
      r.small && warning(tiny()), rich(r.answer || offline()),
      sugRow,
      freeHandoff,
      r.ai && r.connect && Object.assign(node("a", "", t("Connect AI", "Conecta una IA")), { href: "/portable/index.html?view=ai" }),
      actions);
    return node("div", "stack", text, refs);
  }
  // Where each service gives its key.
  const KEYS = {
    OpenAI: "https://platform.openai.com/api-keys", Anthropic: "https://console.anthropic.com/settings/keys",
    "Google Gemini": "https://aistudio.google.com/apikey", Mistral: "https://console.mistral.ai/api-keys",
    Groq: "https://console.groq.com/keys", OpenRouter: "https://openrouter.ai/settings/keys",
  };
  const pending = new WeakMap();
  function run(out, work, stoppable = true, fallback = null) {
    if (pending.has(out)) return Promise.resolve();
    const controller = new AbortController();
    pending.set(out, controller);
    const timer = setTimeout(() => controller.abort("timeout"), 130000);
    const stop = button(t("Stop", "Parar"), () => controller.abort("stopped"));
    out.replaceChildren(row(note(stoppable ? t("Asking…", "Consultando…") : t("Saving…", "Guardando…")), stoppable && stop));
    return work(controller.signal).catch(e => {
      const spec = typeof fallback === "function" ? fallback() : fallback;
      out.replaceChildren(node("div", "stack", warning(why(controller.signal.reason || e.code || (e instanceof TypeError ? "offline" : "invalid"))), spec ? handoff(spec) : null));
    }).finally(() => { clearTimeout(timer); pending.delete(out); });
  }
  // A redraw after checking an exercise must not erase the open conversation.
  let active;
  function help(input, result, extras, actions, connected = false) {
    let item = typeof input === "string" ? {question:input} : input;
    const task = [item.screen,item.question || item.task || item.front].filter(Boolean).join("\n"), answer = String(item.answer || item.solution || "").trim();
    const identity = JSON.stringify([location.pathname,location.search,document.documentElement.lang,Boolean(extras),task,answer,connected]);
    if (active?.identity === identity && active.attempt===(item.attemptId ?? Boolean(item.attempt)) && active.panel.open) {
      active.update(item,result,extras,actions);
      return active.panel;
    }
    const lang = isEs() ? "es" : "en", coach = window.StudyCoach;
    const attempt = () => String(item.attempt?.() || "").trim();
    const out = node("div", "stack"), remote = node("div","stack"), refs = node("div","stack");
    out.setAttribute("aria-live","polite");
    remote.setAttribute("aria-live","polite");
    const buttons = row(), history = [];
    let index = 0, mode = answer ? "hint" : "explain";
    // The last coaching step is the reference answer. Only explicit reveal actions may show it.
    const hints = answer ? coach.steps(item,lang).slice(0,-1) : [];
    function show(text) {
      out.replaceChildren(node("div","ai-reply",rich(text)));
      if (!pending.has(remote)) remote.replaceChildren();  // a question on its way keeps its Stop button
      const center = panel.closest(".session-center");
      if (!center) out.scrollIntoView?.({block:"nearest"});
      else {
        const bounds = center.getBoundingClientRect(), reply = out.getBoundingClientRect();
        if (panel.closest(".recall-card")) {
          // Keep the controls in reach while revealing the beginning of a long reply.
          const bottom = Math.min(reply.bottom, reply.top + 64);
          center.scrollTop += Math.max(0, bottom - bounds.bottom);
        } else if (reply.top < bounds.top || reply.bottom > bounds.bottom)
          center.scrollTop += reply.top - bounds.top - 12;
      }
    }
    function hint() {
      if (index >= hints.length) return;
      mode = "hint";
      item.onHelp?.(false);
      show(hints[index++]);
      if (index === hints.length) {
        next.disabled = true;
        next.textContent = t("All hints shown","Has visto todas las pistas");
      } else next.textContent = t("Another hint","Otra pista")+" · "+(index+1)+t(" of "," de ")+hints.length;
    }
    const next = button(t("Give me a hint","Dame una pista"),hint,true);
    if (answer) {
      next.disabled = !hints.length;
      buttons.append(next,button(t("Explain it","Explícamelo"),() => {
        if (!attempt() && !confirm(t("The explanation shows the answer. Continue?","La explicación enseña la respuesta. ¿Quieres verla?"))) return;
        mode = "explain";
        item.onHelp?.(true);
        show(coach.explain(item,lang));
      }));
      if (item.attempt) buttons.append(button(t("Review my work","Revisa lo que he hecho"),() => {
        const work = attempt();
        if (work) mode = "review";
        show(coach.review(work,item,lang));
      }));
    }
    const field = Object.assign(node("textarea",""),{ rows:2,maxLength:2000,placeholder:t("Ask your question","Escribe tu pregunta") });
    field.setAttribute("aria-label",field.placeholder);
    const check = Object.assign(node("input",""),{type:"checkbox"});
    const attach = node("label","row",check,t("Attach check result","Adjuntar resultado de la comprobación"));
    function context() {
      const work = attempt();
      return {query:field.value.trim(),task:task.slice(0,1800),work:work.slice(0,2000),check:check.checked && result?.() || "",
        reference:answer.slice(0,2000),reason:answer ? window.StudyGrade.grade(work,item,lang).reason : ""};
    }
    function sources(r) {
      const hits = r.sources || [];
      refs.replaceChildren();
      if (hits.length) refs.append(node("details","ai-refs",node("summary","",t("Sources","Fuentes")+" · "+hits.length),hits.map((h,n)=>r.ai && !r.small ? node("div","ai-ref",node("b","","["+(n+1)+"]"),source(h)) : source(h))));
    }
    async function ask(kind) {
      if (pending.has(remote)) return;
      const ctx = context();
      refs.replaceChildren();
      let stopped;
      await run(remote,async signal => {
        signal.addEventListener("abort",() => { stopped = signal.reason==="stopped"; });
        const r = await request({mode:kind,...ctx,history},signal);
        signal.throwIfAborted();
        sources(r);
        if (!r.ai || r.small || !r.answer) throw Object.assign(Error(),{code:r.error || "offline"});
        history.push("Student: "+(ctx.query || kind),"Tutor: "+r.answer);
        history.splice(0,Math.max(0,history.length-6));
        remote.replaceChildren(reply({...r,sources:[]},kind,actions?.(r),{onSuggest:x => { field.value=x; ask("explain"); }}));
        if (field.value.trim()===ctx.query) field.value="";
        check.checked=false;
      });
      if (!answer && remote.querySelector(".ai-warning") && !refs.childNodes.length) {
        try { sources(await request({mode:"excerpts",query:task.slice(0,600)})); } catch {}
      }
      if (!stopped && hints.length && !out.childNodes.length && !remote.querySelector(".ai-reply")) {
        const failure = [...remote.childNodes];
        hint();
        remote.append(...failure);
      }
    }
    const copy = button(t("Copy for a free AI","Copiar para una IA gratuita"),async () => {
      if (pending.has(remote)) return;
      const ctx = context();
      let excerpts = [];
      if (!answer) try { excerpts = (await request({mode:"excerpts",query:(ctx.query || task).slice(0,600)})).sources; } catch {}
      if (pending.has(remote)) return;
      const box = handoff({...ctx,mode,question:ctx.query,excerpts});
      remote.replaceChildren(box);
      box.querySelector("button")?.click();
    });
    if (!answer) buttons.append(button(t("Find course excerpts","Buscar fragmentos del curso"),async () => {
      refs.replaceChildren();
      try {
        const r = await request({mode:"excerpts",query:task.slice(0,600)});
        sources(r);
        out.replaceChildren(note(r.sources?.length ? t("Open Sources below.","Abre Fuentes al final.") : t("No matching excerpts.","No hay fragmentos relacionados.")));
      } catch { out.replaceChildren(note(offline())); }
    }));
    const more = extras && node("details","",node("summary","",t("More practice","Más práctica")),
      connected && row(button(t("Similar exercise","Ejercicio similar"),() => ask("exercise")),button(t("Exam question","Pregunta de examen"),() => ask("quiz"))),extras);
    const panel = node("details","card ai-help",node("summary","",t("Help","Ayuda")),
      node("div","stack",buttons,out,remote,(connected || !answer) && field,(connected || !answer) && attach,
        connected && note(t("Your AI receives this exercise, your attempt and relevant excerpts. Remove personal data first.","Tu IA recibirá el ejercicio, tu intento y fragmentos del curso. Quita antes los datos personales.")),
        row(connected && button(t("Ask my AI","Preguntar a mi IA"),() => ask(mode)),copy),more,refs));
    panel.ontoggle = () => {
      if (panel.open) {
        active = {identity,panel,attempt:item.attemptId ?? Boolean(item.attempt),update:(fresh,next,links,save) => {
          item=fresh; result=next; actions=save;
          if (links && extras) extras.replaceWith(links);
          extras=links;
          panel.refreshCheck();
        }};
        if (panel.closest(".session-center")) buttons.scrollIntoView({ block: "nearest" });
      }
      panel.refreshCheck();
    };
    panel.refreshCheck = () => { attach.hidden = !result?.(); };
    return panel;
  }
  async function api(body, signal) {
    const res = await fetch("/api/ai", { cache: "no-store", signal: signal || AbortSignal.timeout(12000),
      ...(body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }) });
    const data = await res.json();
    if (!res.ok) throw Object.assign(Error(), { code: [401,403].includes(res.status) ? "signin" : data.error });
    return data;
  }
  function settings({input,select,box,head,kicker,icon,lang,catalog,params}) {
    const wrap = node("div", "ai-page", note(t("Loading…", "Cargando…")));
    const label = (title, control) => node("label", "ai-field", node("strong", "", title), control);
    const off = t("No AI", "Sin IA");
    const now = t("Currently using", "Ahora usas");
    async function load() {
      try {
        if (catalog?.updates === false) throw Object.assign(Error(), { code: "signin" });
        draw(await api());
      }
      catch (e) {
        const code = e.code || (e instanceof TypeError ? "offline" : "invalid");
        const isSignin = code === "signin";
        const extra = isSignin ? [
          note(t("Start the server with STUDY_API_TOKEN or STUDY_AUTO_KEY=1 to connect a provider here.", "Arranca el servidor con STUDY_API_TOKEN o STUDY_AUTO_KEY=1 para conectar una IA aquí.")),
          note(t("You can still use “Copy for a free AI” in Search & tutor and in every exercise without configuring anything.", "Puedes seguir usando «Copiar para una IA gratuita» en Buscar y tutor y en cada ejercicio sin configurar nada.")),
        ] : [];
        const back = isSignin ? Object.assign(node("a", "btn quiet", t("Back to academy", "Volver a la academia")), { href: "/portable/index.html" }) : null;
        wrap.replaceChildren(node("div", "stack", warning(why(code)), ...extra, row(isSignin ? null : button(t("Retry", "Reintentar"), load), back)));
      }
    }
    function draw(s, message = "") {
      const count = node("strong", "ai-count");
      const used = n => { count.textContent = n + " / " + s.limit + t(" requests today", " consultas hoy"); };
      used(s.used);
      const current = box(kicker(now),head(s.kind==="small" ? t("Included small model","Modelo pequeño incluido") : s.model || off),note(s.kind === "small" ? tiny() : s.url || (s.kind === "off" ? guide() : t("Connected computer","Equipo conectado"))),
        count, s.saved && note(t("Key saved", "Clave guardada") + (s.suffix ? t(", ending in …", ", termina en …") + s.suffix : "")));
      const output = node("div", "stack",message || (s.warning ? why(s.warning) : ""));
      output.setAttribute("role","status");
      const form = node("div", "stack"), choices = [["off",off],["api",t("With a key: OpenAI, Claude, Gemini…","Con una clave: OpenAI, Claude, Gemini…")],["lan",t("On your network: Ollama, LM Studio…","En tu red: Ollama, LM Studio…")],["codex",t("Codex, with your account","Codex, con tu cuenta")],["claude",t("Claude Code, with your account","Claude Code, con tu cuenta")]];
      if (s.small) choices.push(["small",t("Included small model","Modelo pequeño incluido")]);
      const local = ["Ollama","LM Studio"];
      const preset = Object.keys(s.presets).find(k => s.presets[k] === s.url);
      const kind = select(t("Connection","Conexión"),choices,s.lan || local.includes(preset) ? "lan" : s.kind,() => { output.replaceChildren(); fields(); },{id:"ai-kind"});
      const provider = params?.get("provider");
      if (!message && ["claude", "codex"].includes(provider)) kind.value = provider;
      const limit = input(t("Daily limit","Tope diario"),s.limit,false,{type:"number",id:"ai-limit"});
      limit.min = 1; limit.max = 10000;
      let read;
      const test = button(t("Test","Probar"),() => send("test"));
      const save = button(t("Save","Guardar"),() => send("save"),true);
      const disconnect = button(t("Disconnect","Desconectar"),() => send("disconnect"));
      disconnect.disabled = s.kind === "off";
      const clearResult = () => output.replaceChildren();
      form.addEventListener("input", clearResult);
      form.addEventListener("change", clearResult);
      limit.addEventListener("input", clearResult);
      function fields() {
        form.replaceChildren();
        const value = kind.value;
        save.disabled = false;
        test.disabled = value === "off";
        read = () => ({kind:value});
        if (["api","lan"].includes(value)) {
          const names = Object.keys(s.presets).filter(k => local.includes(k) === (value === "lan"));
          const start = names.includes(preset) ? preset : s.url && !preset ? "" : names[0];
          const url = input(t("Address","Dirección"),s.presets[start] || s.url || "",false,{id:"ai-url"});
          const model = input(t("Model name","Nombre del modelo"),url.value === s.url ? s.model : "",false,{id:"ai-model"});
          const key = input(value === "lan" ? t("Usually not needed","Normalmente no hace falta") : t("Paste your key","Pega tu clave"),"",false,{type:"password",id:"ai-key"});
          key.autocomplete = "new-password";
          const list = node("div",""), get = Object.assign(node("a","ai-get"),{target:"_blank",rel:"noopener noreferrer"});
          const where = name => { get.hidden = !KEYS[name]; if (KEYS[name]) { get.href = KEYS[name]; get.textContent = t("Get a key from ","Conseguir una clave de ") + name; } };
          where(start);
          const clear = () => {
            key.value = model.value = "";
            list.replaceChildren();
            reuse.hidden = !s.saved || url.value !== s.url;
          };
          const pick = select(t("Service","Servicio"),[...names.map(n => [n,n]),["",t("Other","Otra")]],start,k => { url.value = s.presets[k] || ""; where(k); clear(); });
          const reuse = note(t("Leave blank to keep your saved key.", "Déjala en blanco para conservar la clave guardada."));
          reuse.hidden = !s.saved || url.value !== s.url;
          url.oninput = () => { pick.value = ""; where(""); clear(); };
          read = () => ({kind:"api",lan:value === "lan",url:url.value, key:key.value, reuse:!reuse.hidden, model:model.value});
          form.append(node("div","ai-grid",label(t("Service","Servicio"),pick),label(t("Address","Dirección"),url)),
            ...(value === "lan" ? [note(t("Write the name or the IP of the computer where it runs: http://my-computer:11434/v1. “localhost” is the Study Lab server itself. With http, the question travels your network without encryption.", "Pon el nombre o la IP del equipo donde está: http://mi-equipo:11434/v1. «localhost» es el propio servidor de Study Lab. Con http, la consulta viaja por tu red sin cifrar."))] : []),
            label(t("Key","Clave"),key),get,reuse,label(t("Model","Modelo"),model),
            row(button(t("See the models","Ver los modelos"),() => send("models", models => {
              if (!models?.length) throw Object.assign(Error(),{code:"model"});
              const dropdown = select(t("Available models","Modelos disponibles"),models.map(x => [x,x]),models[0],x => { model.value = x; });
              model.value = models[0];
              list.replaceChildren(dropdown);
            })),list),note(t("It asks that address with your key. You can also type the name.", "Los pide a esa dirección con tu clave. También puedes escribir el nombre.")));
        } else if (["codex","claude"].includes(value)) {
          const machine = select(t("Computer","Equipo"),[],"",() => {});
          read = () => ({kind:value,machine:machine.value});
          const computers = s.machines || [];
          for (const m of computers) machine.add(new Option(m.name || m.id,m.id));
          const chosen = !message && params?.get("machine") || s.machine;
          if (computers.some(m => m.id === chosen)) machine.value = chosen;
          if (computers.length) form.append(label(t("Connected computer","Equipo conectado"),machine),note(t("Use the existing session on that computer.", "Usa la sesión ya iniciada en ese equipo.")));
          else {
            test.disabled = save.disabled = true;
            form.append(warning(why("machine")));
          }
          form.append(row(Object.assign(node("a", "btn", t("Go to Machines", "Ir a Máquinas")), { href: "/portable/index.html?view=target&provider=" + value })));
        } else form.append(note(value === "small" ? tiny() : t("Search and practise using course excerpts. You also have “Copy for a free AI” in the tutor and in every exercise.", "Busca y practica con los fragmentos de tu curso. También tienes «Copiar para una IA gratuita» en el tutor y en cada ejercicio.")));
      }
      async function send(action, list) {
        const body = {...read(),limit:Number(limit.value),action,lang:lang()};
        const controls = [...wrap.querySelectorAll("button,input,select")].filter(x => !x.disabled);
        controls.forEach(x => x.disabled = true);
        await run(output,async signal => {
          const r = await api(body,signal);
          if (list) { list(r.models); output.replaceChildren(); }
          else if (action === "test") {
            used(r.used);
            output.replaceChildren(node("strong","",(body.kind==="small" ? t("Included small model","Modelo pequeño incluido") : r.model)+" · "+r.seconds+" s"),node("p","plain",r.answer));
          } else {
            catalog.ai = r.kind === "off" ? "offline" : r.kind === "small" ? "local" : "api";
            draw({...r,machines:s.machines},action === "save" ? t("Saved.", "Guardado.") : t("Disconnected.", "Desconectado."));
          }
        }, !["save","disconnect"].includes(action));  // what the server has already kept cannot be stopped
        controls.forEach(x => x.disabled = false);
        if (action === "test" && output.querySelector(".ai-warning")) {
          if (output.textContent.includes(why("daily"))) {
            output.append(row(button(t("Raise daily limit", "Subir tope diario"), () => { limit.focus(); limit.select?.(); })));
          }
          try { used((await api()).used); } catch {}
        }
      }
      fields();
      const privacy = box(row(icon("spark"),head(t("What you share","Qué compartes"))),
        node("p","plain",t("Testing sends a sample question. After saving, the provider can receive your question, exercise, recent messages, any attached checks and relevant course excerpts. Charges may apply.",
          "Al probar envías una pregunta de ejemplo. Tras guardar, el proveedor puede recibir tu pregunta, el ejercicio, los mensajes recientes, las comprobaciones que adjuntes y los fragmentos necesarios del curso. Puede costar dinero.")),
        note(t("Finding better search terms can use a second request.", "Buscar términos más precisos puede consumir otra consulta.")));
      const next = [box(head(t("Choose a provider","Elige cómo conectarte")),label(t("Connection","Conexión"),kind),form,
        label(t("Daily limit","Tope diario"),limit),row(test,save,disconnect),output),node("div","stack ai-aside",current,privacy)];
      if (wrap.querySelector("#ai-kind") && window.StudyFlow?.still) window.StudyFlow.still(wrap, () => next);
      else wrap.replaceChildren(...next);
    }
    load();
    return wrap;
  }
  return {settings,help,reply,run,why,rich,handoff,buildPrompt,redact};
};
/* Splits a text into prose and blocks of code: [{ text, code }]. Shared by the tutor and the chapters.
   A block has its own lines. Search results come in one line, so a block that opens and ends there, or is cut, also counts. */
window.StudyAI.fences = text => {
  const LABEL = /^(?:bash|sh|zsh|shell|console|python|py|json|ya?ml|toml|ini|xml|html|css|js|javascript|ts|typescript|sql|go|rust|java|c|cpp|rb|ruby|php|perl|diff|patch|dockerfile|nginx|conf|cfg|text|txt|md|markdown|hcl|tf|nix|lua|r|ps1|powershell|bat|cmd|http|csv|tsv|env|makefile|graphql|awk)[ \t]+/i;
  // "python script.py", "bash -c" or "go run" are commands: there the first word is not the name of a language.
  const COMMAND = /^(?:(?:bash|sh|zsh|python|ruby|php|perl|lua|java|awk)[ \t]+(?:-|\S*[./])|go[ \t]+(?:run|build|mod|get|install|test|version|vet|fmt|work)\b|(?:diff|patch|env|nginx|cmd|rust|c|r)[ \t]+)/;
  const src = String(text || "").replace(/\r\n?/g, "\n"), out = [];
  const prose = x => { if (x.trim()) out.push({ text: x, code: false }); };
  const code = x => { const c = x.replace(/^\n+|\s+$/g, ""); if (c.trim()) out.push({ text: c, code: true }); };
  const bare = x => COMMAND.test(x.trimStart()) ? x.trimStart() : x.trimStart().replace(LABEL, "");
  let from = 0, at = 0, m;
  const rx = /```+|~~~+/g;
  while ((rx.lastIndex = at, m = rx.exec(src))) {
    const mark = m[0], start = m.index + mark.length, first = !src.slice(src.lastIndexOf("\n", m.index - 1) + 1, m.index).trim();
    const end = src.indexOf("\n", start), line = src.slice(start, end < 0 ? src.length : end), same = line.indexOf(mark);
    let body, next;
    if (same >= 0) { body = bare(line.slice(0, same)); next = start + same + mark.length; }
    else if (end >= 0 && (first ? /^[ \t]*[\w+#.-]*(?:[ \t]+(?:\{.*\}|[\w-]+=\S+))*[ \t]*$/ : /^[\w+#.-]*[ \t]*$/).test(line)) {
      const rest = src.slice(end), own = rest.match(new RegExp("\\n[ \\t]*" + mark + "[ \\t]*(?=\\n|$)")), stop = own ? own.index : rest.indexOf(mark);
      const lead = first ? m.index - 1 - src.lastIndexOf("\n", m.index - 1) : 0;  // a block inside a list is indented as a whole
      body = (stop < 0 ? rest : rest.slice(0, stop)).replace(new RegExp("\\n[ \\t]{1," + Math.max(1, lead) + "}", "g"), x => lead ? "\n" : x);
      next = stop < 0 ? src.length : end + stop + (own ? own[0].length : mark.length);
    } else if (first || LABEL.test(line)) {
      const stop = src.indexOf(mark, start);
      body = bare(stop < 0 ? src.slice(start) : src.slice(start, stop));
      next = stop < 0 ? src.length : stop + mark.length;
    } else { at = start; continue; }  // only named in a sentence
    prose(src.slice(from, m.index));
    code(body);
    from = at = next;
  }
  prose(src.slice(from));
  return out;
};
