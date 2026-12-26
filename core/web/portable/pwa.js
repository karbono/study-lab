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
    const resources = ["index.html","shell.css","style.css","living.css","session.css","app.js","places.js","machines.js","backup.js","updates.js","modules.js","icons.js","photos.js","academy.js","flow.js","living.js","session.js","survey.js","finder.js","appearance.js","pwa.js","icon.svg","favicon.ico"];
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
      const words = String(opts.query || "").toLowerCase().split(/\s+/).filter(Boolean).slice(0,20);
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
        catch { status.textContent = t("Unavailable. Check your connection and free space.", "No disponible. Comprueba la conexión y el espacio libre."); }
        finally { el.disabled = false; }
      });
      root.append(el);
      return el;
    }
    const slot = bar.querySelector("#foot-install");
    (slot || bar).append(root);
    if (!supported) {
      const blocked = row("download", t("Install", "Instalar"), async () => {});
      blocked.disabled = true;
      status.textContent = t("Requires HTTPS or localhost.", "Requiere HTTPS o localhost.");
      root.append(status);
      return;
    }
    row("download", catalog.offline ? t("Offline", "Sin conexión") : t("Install", "Instalar"), async () => {
      if (!install) {
        status.textContent = t("Use Install or Add to Home Screen in your browser menu.", "Usa Instalar o Añadir a pantalla de inicio en el menú del navegador.");
        return;
      }
      const event = install;
      install = null;
      await event.prompt();
    }).dataset.tip = t("Install the app", "Instalar la aplicación");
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
