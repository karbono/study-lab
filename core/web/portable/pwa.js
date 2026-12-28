"use strict";
window.StudyPWA = (() => {
  const base = "/portable/";
  const shell = "study-shell-v1";
  const shelf = "study-material-v1";
  const key = id => base + "saved/" + encodeURIComponent(id);
  const supported = window.isSecureContext && "serviceWorker" in navigator && "caches" in window;
  const portable = location.pathname.startsWith(base);
  const selected = new URLSearchParams(location.search).get("course");
  let install;
  let memory;
  window.addEventListener("beforeinstallprompt", event => {
    event.preventDefault();
    install = event;
  });
  window.addEventListener("appinstalled", () => { install = null; });
  if (portable && supported) {
    navigator.serviceWorker.register(base+"sw.js", {scope:base, updateViaCache:"none"}).catch(() => {});
  }

  async function save(id, catalog) {
    const reg = await navigator.serviceWorker.register(base+"sw.js", {scope:base});
    if (reg.scope !== new URL(base, location.origin).href) throw Error();
    await navigator.serviceWorker.ready;
    const r = await fetch("/api/offline?course="+encodeURIComponent(id), {cache:"no-store"});
    if (!r.ok) throw Error();
    const snapshot = await r.json();
    if (snapshot.meta?.id !== id || !Array.isArray(snapshot.chunks) || !snapshot.overview) throw Error();
    snapshot.brand = catalog.brand;
    snapshot.lang = catalog.lang;
    const resources = ["index.html","shell.css","style.css","living.css","session.css","app.js","places.js","takeaway.js","machines.js","report.js","backup.js","updates.js","ai.js","modules.js","icons.js","photos.js","grade.js","coach.js","academy.js","flow.js","living.js","session.js","survey.js","finder.js","appearance.js","pwa.js","icon.svg","favicon.ico"];
    if (snapshot.required?.some(file => !resources.includes(file))) throw Error();
    // Small photos for every page and the large one of this cover. Without them the page still works, on plain colour.
    const cover = StudyPhotos.cover(snapshot.meta);
    const pictures = [...Object.keys(StudyPhotos.list).map(x => `photos/${x}-s.webp`), StudyPhotos.src(cover, true).slice(base.length), "fonts/archivo.woff2", "fonts/mono.woff2"];
    const cache = await caches.open(shell);
    await cache.addAll(resources.map(name => new Request(base+name, {cache:"reload",redirect:"error"})));
    await Promise.all(pictures.map(name => cache.add(new Request(base+name, {redirect:"error"})).catch(() => {})));
    const store = await caches.open(shelf);
    await store.put(key(id), new Response(JSON.stringify(snapshot), {headers:{"Content-Type":"application/json"}}));
    memory = snapshot;
  }
  async function clear(id) {
    memory = null;
    if (!supported) return;
    if (id) {
      const store = await caches.open(shelf);
      await store.delete(key(id));
      const cache = await caches.open(shell);
      for (const request of await cache.keys()) if (new URL(request.url).pathname.startsWith(base+"covers/"+encodeURIComponent(id)+"/")) await cache.delete(request);
      if ((await store.keys()).length) return;
    }
    await Promise.all([caches.delete(shell), caches.delete(shelf)]);
  }
  async function catalog() {
    if (!supported) return null;
    const store = await caches.open(shelf);
    const courses = [];
    let brand, lang;
    for (const request of await store.keys()) {
      const item = await (await store.match(request)).json();
      courses.push(item.meta);
      brand = item.brand;
      lang = item.lang;
    }
    if (!courses.length || (selected && !courses.some(c => c.id === selected))) return null;
    return {courses, brand, lang, ai:"offline", offline:true};
  }
  async function request(id, action, opts={}) {
    if (!supported || !id) throw Error("No saved course");
    if (memory?.meta?.id !== id) {
      const saved = await caches.match(key(id), {cacheName:shelf});
      if (!saved) {
        if (action === "sheets" || action === "scenarios") return [];
        throw Error("No saved course");
      }
      memory = await saved.json();
    }
    if (["overview","scenarios","sheets"].includes(action)) return memory[action];
    if (action === "source") return {sources:memory.chunks.filter(c => c.id === opts.source).slice(0,1)};
    if (action === "search" || action === "tutor") {
      const words = String(opts.query || opts.task || "").toLowerCase().split(/\s+/).filter(Boolean).slice(0,20);
      const sources = memory.chunks.map(c => {
        const text = (c.title+" "+c.text).toLowerCase();
        return {c,score:words.filter(w => text.includes(w)).length};
      }).filter(x => x.score).sort((a,b) => b.score-a.score).slice(0,12).map(x => x.c);
      return {sources, ai:false};
    }
    throw Error("Requires network");
  }
  function mount({id, catalog, lang, bar, color}) {
    if (!bar) return;
    const t = (en,es) => lang === "es" ? es : en;
    const course = catalog.courses.find(c => c.id === id);
    // One app for every course. Courses installed on their own keep working from their old address.
    const path = base+"manifest.webmanifest";
    let manifest = document.querySelector('link[rel="manifest"]');
    if (!manifest || manifest.getAttribute("href") !== path) {
      manifest?.remove();
      manifest = document.createElement("link");
      manifest.rel = "manifest";
      manifest.crossOrigin = "use-credentials";
      manifest.href = path;
      document.head.append(manifest);
    }
    let theme = document.querySelector('meta[name="theme-color"]');
    if (!theme) {
      theme = document.createElement("meta");
      theme.name = "theme-color";
      document.head.append(theme);
    }
    theme.content = color || course?.appearance?.color || "#143039";
    bar.querySelector("#study-install")?.remove();
    const root = document.createElement("div");
    root.id = "study-install";
    root.className = "foot-install";
    const status = document.createElement("p");
    status.className = "foot-note";
    status.setAttribute("role", "status");
    function row(iconName, label, fn) {
      const el = document.createElement("button");
      el.type = "button";
      el.className = "foot-row";
      const mark = document.createElement("span");
      mark.className = "nav-ic";
      mark.setAttribute("aria-hidden", "true");
      const drawn = window.StudyAcademy?.icon?.(iconName);
      if (drawn) mark.append(drawn);
      const text = document.createElement("span");
      text.className = "nav-label";
      text.textContent = label;
      el.append(mark, text);
      el.addEventListener("click", async () => {
        el.disabled = true;
        try { await fn(); }
        catch {
          status.textContent = navigator.onLine === false
            ? t("You are offline right now. Reconnect briefly to save lessons on this device.", "Estás sin conexión ahora mismo. Conéctate un momento para guardar las lecciones en este dispositivo.")
            : t("Unavailable. Check your connection and free space.", "No disponible. Comprueba la conexión y el espacio libre.");
        }
        finally { el.disabled = false; }
      });
      root.append(el);
      return el;
    }
    // Only the browsers made like Chrome open their own window from a button. The rest need their menu, or cannot do it.
    function howTo() {
      const agent = navigator.userAgent, phone = /Android|iPhone|iPad/.test(agent) || /Macintosh/.test(agent) && navigator.maxTouchPoints > 1;
      if (matchMedia("(display-mode: standalone)").matches || navigator.standalone) return t("It is already installed: you are using it.", "Ya está instalada: la estás usando.");
      if (/Android/.test(agent) && /Firefox|SamsungBrowser/.test(agent)) return t("Open the menu of the browser and choose “Install” or “Add to Home screen”.", "Abre el menú del navegador y elige «Instalar» o «Añadir a la pantalla de inicio».");
      if (/Firefox/.test(agent)) return t("Firefox cannot install apps on a computer. Open this same address in Chrome, Edge or Brave and press Install there. In Firefox everything else works the same: you can keep it as a bookmark.", "Firefox no puede instalar aplicaciones en un ordenador. Abre esta misma dirección en Chrome, Edge o Brave y pulsa allí Instalar. En Firefox todo lo demás funciona igual: puedes guardarla en marcadores.");
      if (phone && /iPhone|iPad|Macintosh/.test(agent)) return t("In Safari, press Share and then “Add to Home Screen”.", "En Safari, pulsa Compartir y después «Añadir a pantalla de inicio».");
      if (/Safari/.test(agent) && !/Chrome|Chromium|Edg/.test(agent)) return t("In Safari, open the File menu and choose “Add to Dock”.", "En Safari, abre el menú Archivo y elige «Añadir al Dock».");
      return t("If it is not installed yet, look for the Install icon at the end of the address bar, or for “Install” in the menu of the browser. If neither is there, it is already installed or this browser does not allow it.", "Si todavía no está instalada, busca el icono de instalar al final de la barra de direcciones, o «Instalar» en el menú del navegador. Si no aparece ninguno, ya está instalada o este navegador no lo permite.");
    }
    const slot = bar.querySelector("#foot-install");
    (slot || bar).append(root);
    if (!supported) {
      const copyUrl = row("copy", t("Copy current address", "Copiar dirección actual"), async () => {
        if (await StudyFlow.copy(location.href)) {
          status.textContent = t("Address copied. Open it in Chrome, Edge or Brave over https:// to install.", "Dirección copiada. Ábrela en Chrome, Edge o Brave con https:// para instalarla.");
        } else {
          status.textContent = location.href;
        }
      });
      copyUrl.id = "copy-install-url";
      status.textContent = window.isSecureContext
        ? t("Everything still works here and you can bookmark it. To install it as an app, open Study Lab in Chrome, Edge or Brave.", "Todo funciona igual aquí y puedes guardarlo en marcadores. Para instalarlo como app, abre Study Lab en Chrome, Edge o Brave.")
        : t("Everything still works here. To install it or save lessons offline, open it with an address that starts with https://", "Todo funciona igual aquí. Para instalarlo o guardar lecciones sin conexión, ábrelo con una dirección que empiece por https://");
      root.append(status);
      return;
    }
    row("download", catalog.offline ? t("Offline", "Sin conexión") : t("Install", "Instalar"), async () => {
      if (!install) {
        status.textContent = howTo();
        status.scrollIntoView({ block: "nearest" });
        return;
      }
      const event = install;
      install = null;
      await event.prompt();
    }).dataset.tip = t("Its own window and icon. Works in Chrome, Edge and Brave", "Con su propia ventana e icono. Funciona en Chrome, Edge y Brave");
    if (!install && /Firefox/.test(navigator.userAgent) && !/Android/.test(navigator.userAgent)) status.textContent = t("It is installed from Chrome, Edge or Brave.", "Se instala desde Chrome, Edge o Brave.");
    if (id && !course?.native && portable) {
      const note = document.createElement("p");
      note.className = "foot-note";
      note.textContent = t("Private devices only. Anyone using this browser could read saved lessons without logging in. No videos or online services.", "Solo dispositivos privados. Quien use este navegador podrá leer las lecciones guardadas sin iniciar sesión. No incluye vídeos ni servicios online.");
      root.append(note);
      const download = row("archive", t("Save lessons offline", "Guardar lecciones sin conexión"), async () => {
        if (!confirm(note.textContent)) return;
        await save(id, catalog);
        await refresh();
        status.textContent = t("Course saved locally.", "Curso guardado en el dispositivo.");
      });
      download.id = "save-offline";
      const remove = row("close", t("Remove offline lessons", "Quitar lecciones sin conexión"), async () => {
        await clear(id);
        await refresh();
        status.textContent = t("Lessons removed. Notes and progress are untouched.", "Lecciones eliminadas. Se conservan tus notas y progreso.");
      });
      remove.id = "remove-offline";
      remove.hidden = true;
      async function refresh() {
        remove.hidden = !await caches.match(key(id), { cacheName: shelf });
        const label = remove.hidden ? t("Save lessons offline", "Guardar lecciones sin conexión") : t("Update offline lessons", "Actualizar lecciones sin conexión");
        download.querySelector(".nav-label").textContent = label;
      }
      refresh().catch(() => {});
    }
    root.append(status);
  }
  return {mount, clear, catalog, request};
})();
