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
  // The little formatting a model writes, as nodes: code, bold, lists and titles. Anything else stays as text.
  function rich(text) {
    const inline = line => line.split(/(`[^`\n]+`|\*\*[^*\n]+\*\*)/).filter(Boolean).map(x =>
      /^`[^`]+`$/.test(x) ? node("code", "", x.slice(1, -1)) : /^\*\*[^*]+\*\*$/.test(x) ? node("strong", "", x.slice(2, -2)) : x);
    return node("div", "ai-text", String(text).split(/^[ \t]*```.*$/m).flatMap((part, n) => {
      if (n % 2) {
        const lines = part.replace(/^\n|\s+$/g, "").split("\n"), gap = Math.min(...lines.filter(x => x.trim()).map(x => x.match(/^ */)[0].length));
        return node("pre", "", node("code", "", lines.map(x => x.slice(Number.isFinite(gap) ? gap : 0)).join("\n")));
      }
      return part.split("\n").filter(x => x.trim()).map(x => {
        const title = x.match(/^#{1,6}\s+(.*)/), item = x.match(/^\s*(?:[-*•]|(\d{1,2})[.)])\s+(.*)/);
        return title ? node("p", "", node("strong", "", inline(title[1]))) : item ? node("p", "ai-item", node("span", "", item[1] ? item[1] + "." : "•"), node("span", "", inline(item[2]))) : node("p", "", inline(x));
      });
    }));
  }
  function reply(r, mode, actions) {
    const hits = r.sources || [];
    const refs = hits.length ? node("details", "card ai-refs", node("summary", "", t("Sources", "Fuentes") + " · " + hits.length), hits.map((h, n) => r.ai && !r.small ? node("div", "ai-ref", node("b", "", "[" + (n + 1) + "]"), source(h)) : source(h))) : null;
    if (refs) refs.open = mode !== "hint" && (r.small || mode === "explain" || !r.ai);
    const label = r.ai ? r.model : guide();
    const text = node("div", "ai-reply stack",
      node("strong", "kicker", label), r.error && warning(why(r.error)),
      r.outside && warning(t("This is not from your course. Double-check it.", "Esto no sale de tu curso: compruébalo")),
      r.small && warning(tiny()), rich(r.answer || offline()),
      r.suggestions?.length ? row(...r.suggestions.map(x => node("span", "chip", x))) : null,
      r.connect && Object.assign(node("a", "", t("Connect AI", "Conecta una IA")), { href: "/portable/index.html?view=ai" }),
      actions);
    return node("div", "stack", r.small && refs, text, !r.small && refs);
  }
  // Where each service gives its key.
  const KEYS = {
    OpenAI: "https://platform.openai.com/api-keys", Anthropic: "https://console.anthropic.com/settings/keys",
    "Google Gemini": "https://aistudio.google.com/apikey", Mistral: "https://console.mistral.ai/api-keys",
    Groq: "https://console.groq.com/keys", OpenRouter: "https://openrouter.ai/settings/keys",
  };
  const pending = new WeakMap();
  function run(out, work, stoppable = true) {
    if (pending.has(out)) return Promise.resolve();
    const controller = new AbortController();
    pending.set(out, controller);
    const timer = setTimeout(() => controller.abort("timeout"), 130000);
    const stop = button(t("Stop", "Parar"), () => controller.abort("stopped"));
    out.replaceChildren(row(note(stoppable ? t("Asking…", "Consultando…") : t("Saving…", "Guardando…")), stoppable && stop));
    return work(controller.signal).catch(e => {
      out.replaceChildren(warning(why(controller.signal.reason || e.code || (e instanceof TypeError ? "offline" : "invalid"))));
    }).finally(() => { clearTimeout(timer); pending.delete(out); });
  }
  // A redraw after checking an exercise must not erase the open conversation.
  let active;
  function help(task, result, extras, actions) {
    const identity = JSON.stringify([location.pathname,location.search,document.documentElement.lang,Boolean(extras),task]);
    if (active?.identity === identity && active.panel.open) {
      active.update(result,extras,actions);
      return active.panel;
    }
    const out = node("div", "stack");
    out.setAttribute("aria-live", "polite");
    const history = [];
    const field = Object.assign(node("textarea", ""), { rows: 2, maxLength: 2000, placeholder: t("Ask a follow-up or paste commands and output", "Repregunta o pega órdenes y su salida") });
    field.setAttribute("aria-label",field.placeholder);
    const check = Object.assign(node("input", ""), { type: "checkbox" });
    const attach = node("label", "row", check, t("Attach check result", "Adjuntar resultado de la comprobación"));
    attach.hidden = !result?.();
    const buttons = row();
    async function ask(mode) {
      if (pending.has(out)) return;
      panel.refreshCheck();
      const value = field.value.trim(), checked = check.checked && result?.();
      if (mode === "review" && !value && !checked) {
        out.replaceChildren(note(t("Paste your work or attach a check result first.", "Pega lo que has hecho o adjunta una comprobación.")));
        field.focus();
        return;
      }
      for (const b of buttons.children) b.disabled = true;
      await run(out, async signal => {
        const query = mode === "review" ? "" : value;
        const r = await request({ mode, query, task: task.slice(0,1800), history, work: mode === "review" ? value : "", check: checked || "" }, signal);
        signal.throwIfAborted();
        history.push("Student: " + (value || mode), "Tutor: " + (r.answer || ""));
        history.splice(0,Math.max(0,history.length-6));
        out.replaceChildren(reply(r,mode,actions?.(r)));
        if (field.value.trim() === value) field.value = "";
        check.checked = false;
      });
      for (const b of buttons.children) b.disabled = false;
    }
    buttons.append(button(t("Give me a hint", "Dame una pista"), () => ask("hint"), true),
      button(t("Explain it", "Explícamelo"), () => ask("explain")),
      button(t("Review my work", "Revisa lo que he hecho"), () => ask("review")));
    const more = extras && node("details","",node("summary","",t("More practice","Más práctica")),
      row(button(t("Similar exercise","Ejercicio similar"),() => ask("exercise")),
        button(t("Exam question","Pregunta de examen"),() => ask("quiz"))),extras);
    const panel = node("details", "card ai-help", node("summary", "", t("Help", "Ayuda")),
      node("div", "stack", buttons, field, attach,
        note(t("Recognised secrets are hidden before sending. Remove personal data. Only the last six turns stay on this page.",
          "Ocultamos los secretos reconocibles antes de enviar. Quita los datos personales. Solo conservamos los últimos seis turnos en esta página.")), out, more));
    panel.ontoggle = () => {
      if (panel.open) active = {identity,panel,update:(next,links,save) => {
        result = next;
        actions = save;
        if (links && extras) extras.replaceWith(links);
        extras = links;
        panel.refreshCheck();
      }};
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
  function settings({input,select,box,head,kicker,icon,lang,catalog}) {
    const wrap = node("div", "ai-page", note(t("Loading…", "Cargando…")));
    const label = (title, control) => node("label", "ai-field", node("strong", "", title), control);
    const off = t("No AI", "Sin IA");
    const now = t("Currently using", "Ahora usas");
    async function load() {
      try { draw(await api()); }
      catch (e) { wrap.replaceChildren(node("div", "stack", warning(why(e.code || (e instanceof TypeError ? "offline" : "invalid"))), row(button(t("Retry", "Reintentar"), load)))); }
    }
    function draw(s, message = "") {
      const count = node("strong", "ai-count");
      const used = n => { count.textContent = n + " / " + s.limit + t(" requests today", " consultas hoy"); };
      used(s.used);
      const current = box(kicker(now),head(s.model || off),note(s.kind === "small" ? tiny() : s.url || (s.kind === "off" ? guide() : t("Connected computer","Equipo conectado"))),
        count, s.saved && note(t("Key saved", "Clave guardada") + (s.suffix ? t(", ending in …", ", termina en …") + s.suffix : "")));
      const output = node("div", "stack",message || (s.warning ? why(s.warning) : ""));
      output.setAttribute("role","status");
      const form = node("div", "stack"), choices = [["off",off],["api",t("With a key: OpenAI, Claude, Gemini…","Con una clave: OpenAI, Claude, Gemini…")],["lan",t("On your network: Ollama, LM Studio…","En tu red: Ollama, LM Studio…")],["codex",t("Codex, with your account","Codex, con tu cuenta")],["claude",t("Claude Code, with your account","Claude Code, con tu cuenta")]];
      if (s.small) choices.push(["small",t("Included small model","Modelo pequeño incluido")]);
      const local = ["Ollama","LM Studio"];
      const preset = Object.keys(s.presets).find(k => s.presets[k] === s.url);
      const kind = select(t("Connection","Conexión"),choices,s.lan || local.includes(preset) ? "lan" : s.kind,() => fields(),{id:"ai-kind"});
      const limit = input(t("Daily limit","Tope diario"),s.limit,false,{type:"number",id:"ai-limit"});
      limit.min = 1; limit.max = 10000;
      let read;
      const test = button(t("Test","Probar"),() => send("test"));
      const save = button(t("Save","Guardar"),() => send("save"),true);
      const disconnect = button(t("Disconnect","Desconectar"),() => send("disconnect"));
      disconnect.disabled = s.kind === "off";
      function fields() {
        form.replaceChildren();
        const value = kind.value;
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
          form.append(label(t("Connected computer","Equipo conectado"),machine),note(t("Use the existing session on that computer.", "Usa la sesión ya iniciada en ese equipo.")));
          for (const m of s.machines || []) machine.add(new Option(m.name || m.id,m.id));
          if (s.machine) machine.value = s.machine;
          if (!machine.length) form.append(warning(why("machine")));
        } else form.append(note(value === "small" ? tiny() : t("Search and practise using course excerpts.", "Busca y practica con los fragmentos de tu curso.")));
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
            output.replaceChildren(node("strong","",r.model+" · "+r.seconds+" s"),node("p","plain",r.answer));
          } else {
            catalog.ai = r.kind === "off" ? "offline" : r.kind === "small" ? "local" : "api";
            draw({...r,machines:s.machines},action === "save" ? t("Saved.", "Guardado.") : t("Disconnected.", "Desconectado."));
          }
        }, !["save","disconnect"].includes(action));  // what the server has already kept cannot be stopped
        controls.forEach(x => x.disabled = false);
        if (action === "test" && output.querySelector(".ai-warning")) {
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
  return {settings,help,reply,run,why,rich};
};
