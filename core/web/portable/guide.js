"use strict";
// First-run welcome guide, searchable FAQ page, and actionable downloader help.
window.StudyGuide = (() => {
  const SEEN_KEY = "study-onboarding-v1";
  const STEP_KEY = "study-onboarding-step";
  const COMPOSE_CMD = "STUDY_DOWNLOADERS=udemy,oreilly docker compose -f compose.yml -f compose.downloaders.yml up -d";

  function el(tag, cls, ...children) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    for (const c of children) {
      if (c === null || c === undefined || c === false) continue;
      node.append(typeof c === "string" || typeof c === "number" ? document.createTextNode(String(c)) : c);
    }
    return node;
  }

  function mkBtn(label, onClick, primary = false, cls = "") {
    const base = primary ? "btn primary" : cls.includes("fchip") ? "fchip" : "btn quiet";
    const extra = cls.split(/\s+/).filter(c => c && c !== "fchip" && c !== "quiet").join(" ");
    const b = el("button", (base + (extra ? " " + extra : "")).trim(), label);
    b.type = "button";
    if (onClick) b.addEventListener("click", onClick);
    return b;
  }

  function mkLink(label, href, cls = "btn quiet") {
    const a = el("a", cls, label);
    a.href = href;
    return a;
  }

  function iconEl(name) {
    const d = window.StudyIcons?.[name] || window.StudyIcons?.spark;
    if (!d) return null;
    const ns = "http://www.w3.org/2000/svg";
    const s = document.createElementNS(ns, "svg");
    s.setAttribute("class", "ic");
    s.setAttribute("viewBox", "0 0 24 24");
    s.setAttribute("aria-hidden", "true");
    const path = document.createElementNS(ns, "path");
    path.setAttribute("d", d);
    s.append(path);
    const span = el("span", "nav-ic");
    span.append(s);
    return span;
  }

  function codeBlock(text, t) {
    const status = el("span", "muted small");
    status.setAttribute("role", "status");
    const copy = mkBtn(t("Copy", "Copiar"), async () => {
      try {
        await navigator.clipboard.writeText(text);
        status.textContent = t("Copied", "Copiado");
      } catch {
        status.textContent = t("Select and copy manually", "Selecciónalo y cópialo manualmente");
      }
      setTimeout(() => { status.textContent = ""; }, 2200);
    }, false, "quiet");
    return el("div", "guide-cmd",
      el("pre", "", el("code", "", text)),
      el("div", "row", copy, status));
  }

  function seen() {
    try { return localStorage.getItem(SEEN_KEY) === "1"; } catch { return false; }
  }

  function markSeen() {
    try { localStorage.setItem(SEEN_KEY, "1"); } catch {}
  }

  function downloadersCard(catalog, t, onUpload, onFolder) {
    const enabled = catalog?.downloaders || [];
    const status = {...catalog?.downloaderStatus};
    if (document.documentElement?.dataset?.studyUdemy==="1") status.udemy = true;
    const rows = enabled.length
      ? enabled.map(name => {
          const ready = !!status[name], queued = catalog.queuedProviders?.includes(name);
          return el("li", "guide-dl-item",
            el("strong", "", name === "oreilly" ? "O’Reilly" : name.charAt(0).toUpperCase() + name.slice(1)),
            el("span", "chip " + (ready ? "ok" : "warn"),
              queued ? t("Queue enabled", "Cola activa") : ready ? t("Ready", "Preparado") : t("Connector not installed", "Sin conector")));
        })
      : [el("li", "guide-dl-item",
          el("span", "muted", t("No downloaders enabled right now.", "No hay descargadores activados ahora mismo.")))];
    return el("div", "guide-dl-box",
      el("ul", "guide-dl-list", ...rows),
      el("div", "row",
        onUpload ? mkBtn(t("Upload files / videos", "Subir vídeos / archivos"), onUpload, true) : null,
        onFolder ? mkBtn(t("Choose server folder", "Elegir carpeta del servidor"), onFolder) : null,
        mkLink(t("Open FAQ", "Abrir FAQ"), "index.html?view=faq#downloaders")));
  }

  function connectorHelp(provider, opts = {}) {
    const lang = opts.lang?.() || "es";
    const t = (en, es) => (lang === "es" ? es : en);
    const label = provider ? provider.charAt(0).toUpperCase() + provider.slice(1) : t("this platform", "esta plataforma");
    const dlg = el("dialog", "guide-modal guide-dl-modal");
    dlg.setAttribute("aria-label", t("Configure downloader connector", "Configurar conector de descarga"));
    const close = () => { dlg.close(); dlg.remove(); };
    dlg.addEventListener("cancel", e => { e.preventDefault(); close(); });
    dlg.addEventListener("click", e => { if (e.target === dlg) close(); });

    const body = el("div", "guide-modal-body stack",
      el("div", "guide-modal-head",
        el("div", "stack-sm",
          el("span", "kicker", t("Course downloaders", "Descargadores de cursos")),
          el("h2", "", t(`No connector installed for ${label}`, `No hay conector instalado para ${label}`))),
        mkBtn(t("Close", "Cerrar"), close, false, "quiet")),
      el("p", "plain",
        t("Study Lab never bundles account cookies or third-party download tools in the image. You can resolve this right now in any of these ways:",
          "Study Lab no incluye cookies de cuenta ni herramientas externas en la imagen. Puedes resolverlo ahora mismo de cualquiera de estas formas:")),
      el("div", "guide-options",
        el("div", "guide-opt",
          el("strong", "", t("1. Upload your course directly", "1. Sube tu curso directamente")),
          el("p", "muted small", t("MP4, WebM, MOV, MKV plus optional .srt/.vtt subtitles, or PDFs/EPUBs/notes.", "MP4, WebM, MOV, MKV con subtítulos .srt/.vtt opcionales, o PDF/EPUB/apuntes.")),
          el("div", "row",
            (opts.onUploadVideos || opts.onUpload) ? mkBtn(t("Upload videos", "Subir vídeos"), () => { close(); (opts.onUploadVideos || opts.onUpload)(); }, true) : null,
            opts.onUploadDocs ? mkBtn(t("Upload documents", "Subir documentos"), () => { close(); opts.onUploadDocs(); }) : null)),
        el("div", "guide-opt",
          el("strong", "", t("2. Use a server folder", "2. Usa una carpeta del servidor")),
          el("p", "muted small", t("Drop the course folder into your inbox/requests directory and pick it from the list.", "Copia la carpeta del curso en tu directorio inbox/requests y elígela en la lista.")),
          opts.onFolder ? mkBtn(t("Choose server folder", "Elegir carpeta"), () => { close(); opts.onFolder(); }) : null),
        el("div", "guide-opt",
          el("strong", "", t("3. Enable the optional downloader sidecar", "3. Activa el conector opcional")),
          el("p", "muted small", t("Place an executable adapter inside ./adapters (no symlinks) and start the sidecar with STUDY_DOWNLOADERS_DIR mounted:", "Coloca un adaptador ejecutable dentro de ./adapters (sin enlaces simbólicos) y levanta el sidecar con STUDY_DOWNLOADERS_DIR montado:")),
          codeBlock(COMPOSE_CMD, t),
          el("p", "muted small", t("See adapters/README.md in the repository for the exact contract.", "Consulta adapters/README.md en el repositorio para ver el contrato exacto.")))),
      el("div", "guide-modal-foot",
        mkLink(t("Read the full FAQ", "Ver FAQ completa"), "index.html?view=faq#downloaders"),
        mkBtn(t("Got it", "Entendido"), close, true)));

    dlg.append(body);
    document.body.append(dlg);
    dlg.showModal();
  }

  function faqItems(t) {
    return [
      {
        id: "start",
        cat: "start",
        catLabel: t("Getting started", "Primeros pasos"),
        q: t("What is Study Lab and how does it work?", "¿Qué es Study Lab y cómo funciona?"),
        k: "academia curso app empezar study lab",
        a: t("Study Lab is your personal learning academy. You bring material (notes, PDF, EPUB, Word, PowerPoint, LibreOffice, Anki decks, saved web pages, or recorded videos with subtitles), review the generated plan, publish the course, and study with daily recommendations, spaced repetition, practice labs, and timed exams.",
          "Study Lab es tu academia personal de estudio. Traes tu material (apuntes, PDF, EPUB, Word, PowerPoint, LibreOffice, mazos Anki, webs guardadas o vídeos con subtítulos), revisas el plan propuesto, publicas el curso y estudias con recomendaciones diarias, repaso espaciado, laboratorios y exámenes con reloj."),
        actions: [["index.html?view=create", t("Create course", "Crear curso")]]
      },
      {
        id: "ai-needed",
        cat: "start",
        catLabel: t("Getting started", "Primeros pasos"),
        q: t("Do I need AI to use Study Lab?", "¿Necesito IA para usar Study Lab?"),
        k: "sin ia offline gratis obligatoria",
        a: t("No. Everything works without AI: course creation, chapters, flashcards, spaced repetition, grading, labs, exams, and backups. Connecting an AI only adds optional help for explanations, summaries, and practice feedback.",
          "No. Todo funciona sin IA: creación de cursos, capítulos, tarjetas, repaso espaciado, corrección, labs, exámenes y copias de seguridad. Conectar una IA solo añade ayuda opcional para explicaciones, resúmenes y corrección asistida."),
        actions: [["index.html?view=ai", t("Configure Your AI", "Configurar Tu IA")]]
      },
      {
        id: "formats",
        cat: "start",
        catLabel: t("Getting started", "Primeros pasos"),
        q: t("What file formats and limits are supported?", "¿Qué formatos de archivo y límites admite?"),
        k: "pdf epub docx pptx odt anki mp4 mkv webm srt vtt 16mb",
        a: t("Documents: PDF, EPUB, DOCX, PPTX, ODT, ODP, TXT, Markdown, HTML, and Anki decks (400 MB per PDF, EPUB, office document or Anki deck, 16 MB per text file). Videos: MP4, WebM, MOV, and MKV with matching .srt or .vtt subtitles (video size only depends on free disk space; each subtitle file up to 16 MB).",
          "Documentos: PDF, EPUB, DOCX, PPTX, ODT, ODP, TXT, Markdown, HTML y mazos Anki (400 MB por PDF, EPUB, documento ofimático o mazo Anki, 16 MB por archivo de texto). Vídeos: MP4, WebM, MOV y MKV con subtítulos .srt o .vtt a juego (el tamaño de vídeo solo depende del espacio libre en disco; cada subtítulo hasta 16 MB)."),
      },
      {
        id: "downloaders",
        cat: "folders",
        catLabel: t("Folders & downloaders", "Carpetas y descargadores"),
        q: t("Why does it say “no connector installed” for Udemy or O'Reilly?", "¿Por qué sale «sin conector instalado» en Udemy u O'Reilly?"),
        k: "udemy oreilly learnworlds youtube github conector STUDY_DOWNLOADERS_DIR adapters",
        a: t("Study Lab never bundles account cookies, tokens, or third-party downloaders inside its Docker image. On localhost you can load tools/udemy-extension in Chrome to use your own Udemy session. When a provider is listed in STUDY_DOWNLOADERS without an executable adapter mounted in STUDY_DOWNLOADERS_DIR (default /app/adapters), requests cannot run until you mount your own adapter or use one of the two instant alternatives: upload the files directly or pick a server folder from your inbox.",
          "Study Lab nunca incluye cookies de cuenta, tokens ni descargadores de terceros dentro de la imagen Docker. En localhost puedes cargar tools/udemy-extension en Chrome para usar tu propia sesión de Udemy. Cuando un proveedor está en STUDY_DOWNLOADERS sin un adaptador ejecutable montado en STUDY_DOWNLOADERS_DIR (por defecto /app/adapters), las solicitudes no pueden ejecutarse hasta que montes tu propio adaptador o uses una de las dos alternativas inmediatas: subir los archivos directamente o elegir una carpeta del servidor."),
        cmd: COMPOSE_CMD,
        actions: [["index.html?view=create", t("Go to Create course", "Ir a Crear curso")]]
      },
      {
        id: "folders-inbox",
        cat: "folders",
        catLabel: t("Folders & downloaders", "Carpetas y descargadores"),
        q: t("How do server folders (inbox) work?", "¿Cómo funcionan las carpetas del servidor (inbox)?"),
        k: "carpeta servidor inbox requests material libros videos",
        a: t("Place each course or book inside its own subfolder in the mounted requests/inbox directory on your server. In Create course → Your material, click Refresh folders and pick it. You can combine a server folder with uploaded files, notes, and links in the same course.",
          "Coloca cada curso o libro en su propia subcarpeta dentro del directorio requests/inbox montado en el servidor. En Crear curso → Tu material, pulsa Actualizar carpetas y selecciónala. Puedes combinar una carpeta del servidor con archivos subidos, apuntes y enlaces en el mismo curso."),
      },
      {
        id: "adapter-contract",
        cat: "folders",
        catLabel: t("Folders & downloaders", "Carpetas y descargadores"),
        q: t("How do I write or mount my own downloader adapter?", "¿Cómo creo o monto mi propio adaptador de descarga?"),
        k: "adapters sidecar script executable symlink descargar",
        a: t("Put one regular executable file (no symlinks) per provider inside ./adapters (for example ./adapters/udemy or ./adapters/oreilly). Study Lab invokes it as adapters/<provider> \"<https://url>\" \"<output-dir>\" inside the separate downloaders sidecar container. Exit 0 after writing at least one regular file into <output-dir>. Full details are in adapters/README.md.",
          "Coloca un fichero regular ejecutable (sin enlaces simbólicos) por proveedor dentro de ./adapters (por ejemplo ./adapters/udemy o ./adapters/oreilly). Study Lab lo ejecuta como adapters/<provider> \"<https://url>\" \"<output-dir>\" dentro del contenedor sidecar separado. Devuelve código 0 tras escribir al menos un archivo regular en <output-dir>. Detalles completos en adapters/README.md."),
      },
      {
        id: "ai-setup",
        cat: "ai",
        catLabel: t("AI (local & cloud)", "IA (local y nube)"),
        q: t("Which AI providers can I connect?", "¿Qué proveedores de IA puedo conectar?"),
        k: "ollama lm studio vllm openai anthropic claude gemini groq openrouter local nube",
        a: t("You can connect a local server (Ollama, LM Studio, vLLM, or any OpenAI-compatible endpoint) on your machine/LAN, or a cloud provider (OpenAI, Anthropic, Gemini, Groq, OpenRouter). You can also switch providers or turn AI off at any time.",
          "Puedes conectar un servidor local (Ollama, LM Studio, vLLM o cualquier endpoint compatible con OpenAI) en tu equipo o red local, o un proveedor en la nube (OpenAI, Anthropic, Gemini, Groq, OpenRouter). También puedes cambiar de proveedor o desactivar la IA en cualquier momento."),
        actions: [["index.html?view=ai", t("Open Your AI", "Abrir Tu IA")]]
      },
      {
        id: "ai-privacy",
        cat: "ai",
        catLabel: t("AI (local & cloud)", "IA (local y nube)"),
        q: t("What does Study Lab send to the AI?", "¿Qué envía Study Lab a la IA?"),
        k: "privacidad secretos claves api key datos",
        a: t("Only the excerpt or question needed for the action you triggered. Study Lab strips common secret patterns before sending prompts, and never sends your access keys, SSH keys, or full library automatically. Local models keep everything inside your own network.",
          "Solo el fragmento o pregunta necesaria para la acción que lanzas. Study Lab filtra patrones comunes de secretos antes de enviar prompts y nunca envía tus claves de acceso, claves SSH ni tu biblioteca completa automáticamente. Con modelos locales, todo se queda dentro de tu red."),
      },
      {
        id: "machines",
        cat: "infra",
        catLabel: t("Machines, SSH & Proxmox", "Máquinas, SSH y Proxmox"),
        q: t("How do practice machines work?", "¿Cómo funcionan las máquinas de prácticas?"),
        k: "maquinas ssh docker kubernetes openshift contenedores lab",
        a: t("From More → Machines you can register SSH hosts, Docker containers, Kubernetes namespaces, OpenShift projects, or Proxmox VMs. Course labs use them to prepare scenarios and check the final state in read-only mode.",
          "Desde Más → Máquinas puedes registrar hosts SSH, contenedores Docker, namespaces de Kubernetes, proyectos de OpenShift o VMs de Proxmox. Los laboratorios del curso las usan para preparar escenarios y comprobar el estado final en solo lectura."),
        actions: [["index.html?view=target", t("Open Machines", "Abrir Máquinas")]]
      },
      {
        id: "proxmox",
        cat: "infra",
        catLabel: t("Machines, SSH & Proxmox", "Máquinas, SSH y Proxmox"),
        q: t("How does Proxmox integration work safely?", "¿Cómo funciona la integración con Proxmox de forma segura?"),
        k: "proxmox vm clone snapshot api token lab",
        a: t("Study Lab connects via a dedicated Proxmox API token (never root password) stored server-side with restricted permissions. It prefers isolated clones or snapshots for lab exercises so your main VMs stay untouched. You can test the connection right from the Machines view.",
          "Study Lab se conecta mediante un API token dedicado de Proxmox (nunca contraseña root) guardado en el servidor con permisos restringidos. Trabaja sobre clones aislados o snapshots para los ejercicios, dejando tus VMs principales intactas. Puedes probar la conexión desde la vista de Máquinas."),
      },
      {
        id: "ssh-keys",
        cat: "security",
        catLabel: t("Keys & security", "Claves y seguridad"),
        q: t("Where are access keys, tokens, and SSH keys stored?", "¿Dónde se guardan las claves de acceso, tokens y claves SSH?"),
        k: "access-key token ssh claves password permisos 0600 seguridad",
        a: t("When STUDY_AUTO_KEY=1 is enabled, Study Lab creates a private .access-key inside the progress folder with mode 0600 and never prints it in logs or serves it over HTTP. API keys, AI keys, and machine credentials are stored server-side only (never in the browser or Git).",
          "Cuando STUDY_AUTO_KEY=1 está activo, Study Lab crea un archivo privado .access-key dentro de la carpeta progress con permisos 0600 y nunca lo imprime en logs ni lo sirve por HTTP. Las claves de IA, API y credenciales de máquinas se guardan únicamente en el servidor (nunca en el navegador ni en Git)."),
      },
      {
        id: "auth-required",
        cat: "security",
        catLabel: t("Keys & security", "Claves y seguridad"),
        q: t("Why do AI, Machines, Backup, and Downloads ask me to sign in?", "¿Por qué Tu IA, Máquinas, Copia privada y Descargas piden iniciar sesión?"),
        k: "login 403 api_mode auth sesion proteger",
        a: t("Any action that touches server settings, external APIs, SSH hosts, private backups, or download queues requires an authenticated session (API_MODE=auth). This protects your server if it is ever reachable from a shared network or reverse proxy.",
          "Cualquier acción que toque ajustes del servidor, APIs externas, hosts SSH, copias privadas o colas de descarga requiere sesión autenticada (API_MODE=auth). Así se protege tu servidor aunque sea accesible desde una red compartida o un proxy inverso."),
      },
      {
        id: "telegram",
        cat: "telegram",
        catLabel: t("Telegram bots", "Bots de Telegram"),
        q: t("What do the Study Lab Telegram bots do?", "¿Qué hacen los bots de Telegram de Study Lab?"),
        k: "telegram bot studylabnews studylabnewsbot bug idea issue avisos",
        a: t("Two optional bots are available: @studylabnews announces new public releases automatically, and @studylabnewsbot lets you send /bug, /idea, or /issue commands from Telegram to file GitHub issues quickly. Neither bot ever receives your study material, progress, or keys.",
          "Hay dos bots opcionales: @studylabnews anuncia automáticamente nuevas versiones públicas, y @studylabnewsbot te permite enviar /bug, /idea o /issue desde Telegram para abrir issues en GitHub rápidamente. Ninguno recibe tu material, tu progreso ni tus claves."),
      },
      {
        id: "cloud-backup",
        cat: "cloud",
        catLabel: t("Cloud, backup & offline", "Nube, copia privada y offline"),
        q: t("How do Private copy (cloud backup) and sync work?", "¿Cómo funcionan la copia privada (nube) y la sincronización?"),
        k: "nube backup copia privada repositorio git restaurar sincronizar",
        a: t("From More → Private copy you can back up your courses, progress, and notes to a private Git repository that only you own. If you move to a new PC or server, use Recover my copy to bring everything back. Progress also syncs across your logged-in devices automatically.",
          "Desde Más → Copia privada puedes guardar tus cursos, progreso y notas en un repositorio Git privado que solo es tuyo. Si cambias de PC o servidor, usa Recuperar mi copia para traerlo todo de vuelta. El progreso también se sincroniza automáticamente entre tus dispositivos con sesión."),
        actions: [["index.html?view=backup", t("Open Private copy", "Abrir Copia privada")]]
      },
      {
        id: "offline",
        cat: "cloud",
        catLabel: t("Cloud, backup & offline", "Nube, copia privada y offline"),
        q: t("Can I study offline on my phone or laptop?", "¿Puedo estudiar sin conexión en el móvil o portátil?"),
        k: "offline sin conexion pwa instalar movil",
        a: t("Yes. Install Study Lab as an app (PWA) from your browser menu and open any course to use “Save lessons offline”. When you reconnect, your progress syncs back to the server.",
          "Sí. Instala Study Lab como app (PWA) desde el menú del navegador y abre cualquier curso para pulsar «Guardar lecciones sin conexión». Al reconectarte, tu progreso se sincroniza con el servidor."),
      },
      {
        id: "updates",
        cat: "troubleshoot",
        catLabel: t("Updates & troubleshooting", "Actualizaciones y fallos"),
        q: t("How do updates and error reports work?", "¿Cómo funcionan las actualizaciones y los avisos de fallos?"),
        k: "actualizaciones update fallos error reports logs",
        a: t("Check More → Updates to see your current version and install newer releases when available. If something breaks, More → Error reports lets you inspect what happened on your device and decide whether to report it—nothing is sent silently.",
          "En Más → Actualizaciones ves tu versión actual y puedes instalar nuevas versiones cuando estén disponibles. Si algo falla, en Más → Avisos de fallos revisas qué ocurrió en tu equipo y decides si enviarlo: nunca se manda nada en silencio."),
        actions: [
          ["index.html?view=updates", t("Updates", "Actualizaciones")],
          ["index.html?view=reports", t("Error reports", "Avisos de fallos")]
        ]
      },
      {
        id: "stuck-job",
        cat: "troubleshoot",
        catLabel: t("Updates & troubleshooting", "Actualizaciones y fallos"),
        q: t("A download request is stuck on Pending. How do I clear it?", "Una solicitud de descarga se quedó en Pendiente. ¿Cómo la limpio?"),
        k: "pendiente pending atasco cancelar solicitud descarga",
        a: t("Click Cancel request right below the download links in Create course → Your material. It removes the pending job from the queue so you can upload files directly, pick a server folder, or retry once the connector is mounted.",
          "Pulsa Cancelar solicitud justo debajo de los enlaces en Crear curso → Tu material. Elimina la tarea pendiente de la cola para que puedas subir los archivos directamente, elegir una carpeta del servidor o reintentar cuando el conector esté montado."),
      },
    ];
  }

  function faq({ lang, catalog, openGuide }) {
    const curLang = () => (typeof lang === "function" ? lang() : lang) || "es";
    const t = (en, es) => (curLang() === "es" ? es : en);
    const items = faqItems(t);
    const cats = [["all", t("All", "Todo")]];
    for (const it of items) {
      if (!cats.some(([k]) => k === it.cat)) cats.push([it.cat, it.catLabel]);
    }
    let activeCat = "all";

    const search = el("input", "faq-search");
    search.type = "search";
    search.id = "faq-search";
    search.placeholder = t("Search FAQ: Udemy, Ollama, SSH, Proxmox, Telegram, keys…", "Buscar en FAQ: Udemy, Ollama, SSH, Proxmox, Telegram, claves…");
    search.setAttribute("aria-label", t("Search FAQ", "Buscar en FAQ"));

    const chips = el("div", "faq-cats");
    const list = el("div", "faq-list stack");
    const count = el("span", "muted small");
    count.setAttribute("role", "status");

    const hashId = (location.hash || "").replace(/^#/, "");

    const renderList = () => {
      const q = search.value.trim().toLowerCase();
      const matched = items.filter(it => {
        if (activeCat !== "all" && it.cat !== activeCat) return false;
        if (!q) return true;
        return (it.q + " " + it.a + " " + (it.k || "") + " " + it.catLabel).toLowerCase().includes(q);
      });
      count.textContent = matched.length === items.length
        ? t(`${matched.length} answers`, `${matched.length} respuestas`)
        : t(`${matched.length} of ${items.length} answers`, `${matched.length} de ${items.length} respuestas`);
      if (!matched.length) {
        list.replaceChildren(el("div", "pan",
          el("p", "muted", t("No matching answers found. Try another word or browse all categories.", "No hay respuestas que coincidan. Prueba otra palabra o mira todas las categorías."))));
        return;
      }
      list.replaceChildren(...matched.map(it => {
        const d = el("details", "pan faq-item");
        d.id = it.id;
        if (hashId && it.id === hashId || q.length >= 2) d.open = true;
        const body = el("div", "faq-answer stack-sm",
          el("p", "plain", it.a),
          it.cmd ? codeBlock(it.cmd, t) : null,
          it.actions?.length ? el("div", "row", ...it.actions.map(([href, label]) => mkLink(label, href))) : null);
        d.append(el("summary", "", el("span", "faq-q", it.q), el("span", "chip faq-cat-chip", it.catLabel)), body);
        return d;
      }));
    };

    const renderChips = () => {
      chips.replaceChildren(...cats.map(([key, label]) => {
        const b = mkBtn(label, () => {
          activeCat = key;
          renderChips();
          renderList();
        }, activeCat === key, "fchip" + (activeCat === key ? " on" : ""));
        b.setAttribute("aria-pressed", String(activeCat === key));
        return b;
      }));
    };

    search.addEventListener("input", renderList);
    renderChips();
    renderList();

    const dlEnabled = catalog?.downloaders || [];
    const dlStatus = {...catalog?.downloaderStatus};
    if (document.documentElement?.dataset?.studyUdemy==="1") dlStatus.udemy = true;
    const statusBar = el("div", "pan faq-quick",
      el("div", "stack-sm",
        el("strong", "", t("Quick actions", "Accesos rápidos")),
        el("p", "muted small", dlEnabled.length
          ? t("Configured downloaders: ", "Descargadores configurados: ") + dlEnabled.map(n => `${n} (${catalog.queuedProviders?.includes(n) ? t("queue enabled", "cola activa") : dlStatus[n] ? t("ready", "listo") : t("missing", "sin conector")})`).join(" · ")
          : t("Want a short guided walkthrough of AI, folders, machines, and navigation?", "¿Quieres un repaso guiado breve de IA, carpetas, máquinas y navegación?"))),
      el("div", "row",
        openGuide ? mkBtn(t("Open welcome guide", "Abrir guía de bienvenida"), openGuide, true) : null,
        mkLink(t("Your AI", "Tu IA"), "index.html?view=ai"),
        mkLink(t("Machines", "Máquinas"), "index.html?view=target"),
        mkLink(t("Private copy", "Copia privada"), "index.html?view=backup")));

    return el("div", "faq-page stack",
      statusBar,
      el("div", "pan faq-controls stack-sm",
        el("div", "faq-search-row", search, count),
        chips),
      list);
  }

  function open(opts = {}) {
    if (document.querySelector("dialog.guide-modal")) return false;
    const lang = (typeof opts.lang === "function" ? opts.lang() : opts.lang) || "es";
    const t = (en, es) => (lang === "es" ? es : en);
    const catalog = opts.catalog || {};
    let step = 0;
    try {
      const saved = parseInt(localStorage.getItem(STEP_KEY) || "0", 10);
      if (Number.isInteger(saved) && saved >= 0 && saved < 6) step = saved;
    } catch {}
    const saveStep = () => { try { localStorage.setItem(STEP_KEY, String(step)); } catch {} };
    const clearStep = () => { try { localStorage.removeItem(STEP_KEY); } catch {} };

    const steps = [
      {
        kicker: t("Welcome", "Bienvenida"),
        icon: "academy",
        title: t("Welcome to Study Lab", "Te damos la bienvenida a Study Lab"),
        lead: t("Turn notes, books, web pages, and videos into structured courses you can actually practise and retain.", "Convierte apuntes, libros, webs y vídeos en cursos estructurados con práctica real y repaso espaciado."),
        body: () => el("ul", "guide-points",
          el("li", "", el("b", "", t("Everything is optional now:", "Todo es opcional ahora:")), " ", t("you can skip any step and configure it later from the menu.", "puedes saltar cualquier paso y configurarlo más tarde desde el menú.")),
          el("li", "", el("b", "", t("Your data stays yours:", "Tus datos son tuyos:")), " ", t("courses, progress, and keys stay on your server.", "cursos, progreso y claves viven en tu servidor.")),
          el("li", "", el("b", "", t("Works with or without AI:", "Funciona con o sin IA:")), " ", t("you can start studying right away.", "puedes empezar a estudiar al momento.")))
      },
      {
        kicker: t("Step 1 · Optional", "Paso 1 · Opcional"),
        icon: "spark",
        title: t("Set up your AI (local, cloud, or none)", "Prepara tu IA (local, nube o ninguna)"),
        lead: t("Study Lab works completely without AI. Connect one only if you want extra explanations or feedback.", "Study Lab funciona por completo sin IA. Conecta una solo si quieres explicaciones o feedback extra."),
        body: () => el("div", "stack-sm",
          el("div", "guide-cards",
            el("div", "guide-card", el("strong", "", t("Local", "Local")), el("span", "muted small", "Ollama, LM Studio, vLLM")),
            el("div", "guide-card", el("strong", "", t("Cloud", "Nube")), el("span", "muted small", "OpenAI, Anthropic, Gemini, Groq, OpenRouter")),
            el("div", "guide-card", el("strong", "", t("Without AI", "Sin IA")), el("span", "muted small", t("Works offline & keeps everything local", "Funciona sin conexión y todo local")))),
          el("div", "row",
            mkBtn(t("Configure Your AI", "Configurar Tu IA"), () => { saveStep(); markSeen(); close(false); location.assign("index.html?view=ai"); }),
            el("span", "muted small", t("Current mode: ", "Modo actual: ") + (catalog.ai || t("off", "sin IA")))))
      },
      {
        kicker: t("Step 2 · Material", "Paso 2 · Material"),
        icon: "folder",
        title: t("Prepare your folders and material", "Prepara tus carpetas y material"),
        lead: t("Bring videos with subtitles, PDFs/EPUBs, notes, or mount your own folders in the server inbox.", "Trae vídeos con subtítulos, PDF/EPUB, apuntes o monta tus carpetas en el inbox del servidor."),
        body: () => el("div", "stack-sm",
          el("ul", "guide-points",
            el("li", "", t("Upload documents or videos (MP4, WebM, MOV, MKV) with .srt/.vtt subtitles.", "Sube documentos o vídeos (MP4, WebM, MOV, MKV) con subtítulos .srt/.vtt.")),
            el("li", "", t("Put existing courses inside the server inbox/requests folder and pick them in Create course.", "Pon tus cursos en la carpeta inbox/requests del servidor y elígelos al crear un curso.")),
            catalog.queuedProviders?.length
              ? el("li", "", t("Paste the course link in Create course. Requests wait until the worker is online.", "Pega el enlace en Crear curso. La solicitud queda en cola hasta que el equipo que la procesa esté disponible."))
              : el("li", "", t("Want Udemy or O'Reilly link downloads? Mount an executable adapter in ./adapters and run the optional sidecar.", "¿Quieres descargar enlaces de Udemy u O'Reilly? Monta un adaptador ejecutable en ./adapters y levanta el sidecar opcional."))),
          downloadersCard(catalog, t,
            () => { saveStep(); markSeen(); close(false); location.assign("index.html?view=create"); },
            null))
      },
      {
        kicker: t("Step 3 · Practice", "Paso 3 · Práctica"),
        icon: "practice",
        title: t("Machines, SSH, and Proxmox (optional)", "Máquinas, SSH y Proxmox (opcional)"),
        lead: t("For technical courses, connect test machines or containers so labs can check real final state.", "Para cursos técnicos, conecta máquinas o contenedores de pruebas para que los labs comprueben el estado real."),
        body: () => el("div", "stack-sm",
          el("ul", "guide-points",
            el("li", "", t("Supports SSH, Docker, Kubernetes, OpenShift, and isolated Proxmox VM clones.", "Compatible con SSH, Docker, Kubernetes, OpenShift y clones aislados de VMs en Proxmox.")),
            el("li", "", t("Checkers only read the final state—they never run destructive actions on your hosts.", "Los comprobadores solo leen el estado final: nunca ejecutan acciones destructivas en tus equipos."))),
          el("div", "row",
            mkBtn(t("Open Machines", "Abrir Máquinas"), () => { saveStep(); markSeen(); close(false); location.assign("index.html?view=target"); })))
      },
      {
        kicker: t("Step 4 · Quick tour", "Paso 4 · Recorrido rápido"),
        icon: "chapters",
        title: t("Where everything lives", "Dónde está cada cosa"),
        lead: t("A quick map of the app so you never get lost.", "Un mapa rápido de la app para no perderte."),
        body: () => el("div", "guide-tour",
          el("div", "guide-card", el("strong", "", t("Today", "Hoy")), el("span", "muted small", t("Daily plan sized to your time.", "Plan diario adaptado a tu tiempo."))),
          el("div", "guide-card", el("strong", "", t("Topics", "Temas")), el("span", "muted small", t("Structured chapters, videos, and sources.", "Capítulos, vídeos y de dónde sale cada idea."))),
          el("div", "guide-card", el("strong", "", t("Practise", "Practicar")), el("span", "muted small", t("Labs, scenarios, exercises, and recall cards.", "Labs, escenarios, ejercicios y tarjetas."))),
          el("div", "guide-card", el("strong", "", t("Exam", "Examen")), el("span", "muted small", t("Timed mocks, coverage, and misses.", "Simulacros, cobertura y fallos."))),
          el("div", "guide-card", el("strong", "", t("More", "Más")), el("span", "muted small", t("AI, Machines, Private copy, Updates, Telegram & FAQ.", "IA, Máquinas, Copia privada, Actualizaciones, Telegram y FAQ."))))
      },
      {
        kicker: t("Ready", "Listo"),
        icon: "check",
        title: t("You are ready to start", "Ya está todo listo para empezar"),
        lead: t("You can reopen this guide anytime from More → FAQ.", "Puedes volver a abrir esta guía cuando quieras desde Más → FAQ."),
        body: () => el("div", "guide-ready row",
          mkBtn(t("Create my first course", "Crear mi primer curso"), () => { markSeen(); close(); location.assign("index.html?view=create"); }, true),
          mkBtn(t("Browse FAQ", "Ver FAQ"), () => { markSeen(); close(); location.assign("index.html?view=faq"); }))
      }
    ];

    const dlg = el("dialog", "guide-modal");
    dlg.setAttribute("aria-label", t("Welcome guide", "Guía de bienvenida"));
    const content = el("div", "guide-modal-body stack");
    const close = (resetStep = true) => { if (resetStep) clearStep(); markSeen(); dlg.close(); dlg.remove(); };
    dlg.addEventListener("cancel", e => { e.preventDefault(); close(); });
    dlg.addEventListener("click", e => { if (e.target === dlg) close(); });

    const render = (focusTitle = false) => {
      saveStep();
      const s = steps[step];
      const heading = el("h2", "", s.title);
      heading.tabIndex = -1;
      const dots = el("div", "guide-dots",
        ...steps.map((_, i) => {
          const d = el("button", "guide-dot" + (i === step ? " on" : i < step ? " done" : ""));
          d.type = "button";
          d.setAttribute("aria-label", t(`Step ${i + 1} of ${steps.length}`, `Paso ${i + 1} de ${steps.length}`));
          if (i === step) d.setAttribute("aria-current", "step");
          d.addEventListener("click", () => { step = i; render(true); });
          return d;
        }));
      const prevBtn = step > 0 ? mkBtn(t("Back", "Atrás"), () => { step--; render(true); }) : mkBtn(t("Skip guide", "Saltar guía"), close, false, "quiet");
      const nextBtn = step < steps.length - 1
        ? mkBtn(t("Next", "Siguiente"), () => { step++; render(true); }, true)
        : mkBtn(t("Start using Study Lab", "Empezar a usar Study Lab"), close, true);
      content.replaceChildren(
        el("div", "guide-modal-head",
          el("div", "guide-step-title",
            iconEl(s.icon),
            el("div", "stack-sm",
              el("span", "kicker", `${s.kicker} · ${step + 1}/${steps.length}`),
              heading)),
          mkBtn(t("Close", "Cerrar"), close, false, "quiet")),
        el("p", "guide-lead", s.lead),
        s.body(),
        el("div", "guide-modal-foot",
          dots,
          el("div", "row", prevBtn, nextBtn)));
      content.scrollTop = 0;
      if (focusTitle && typeof heading.focus === "function") heading.focus({ preventScroll: true });
    };

    dlg.append(content);
    document.body.append(dlg);
    render();
    dlg.showModal();
    return true;
  }

  function maybeAuto(opts = {}) {
    if (seen()) return false;
    if (new URLSearchParams(location.search).get("noGuide") === "1") return false;
    return open(opts);
  }

  return { open, maybeAuto, faq, connectorHelp, seen, markSeen, COMPOSE_CMD };
})();
