"use strict";
// The private copy: a Git repository of the learner with the courses, the progress and the notes.
window.StudyBackup = ({ el, btn, box, row, p, info, detail, input, t, copyBox, view, show, page, reload, catalog }) => {
  let state = null, cloud = null, url = "", busy = false, note = "", bad = false;
  let cloudUrl = "", cloudUser = "", cloudPass = "", cloudBusy = false, cloudNote = "", cloudBad = false;
  const stuck = () => ["other", "half"].includes(state.error);
  const CLOUD_WHY = {
    occupied: () => t("Choose a dedicated folder without an existing study-lab.zip.", "Elige una carpeta propia sin un study-lab.zip previo."),
    large: () => t("Some files exceed the ZIP limits. The previous copy was kept.", "Hay archivos que superan los límites del ZIP. Se conserva la copia anterior."),
    url: () => t("Use a valid HTTPS WebDAV folder URL without embedded credentials.", "Usa una URL HTTPS de carpeta WebDAV válida y sin credenciales incrustadas."),
    insecure: () => t("Use HTTPS for remote WebDAV servers. Plain HTTP is only allowed on localhost.", "Usa HTTPS para servidores WebDAV remotos. HTTP sin cifrar solo se permite en localhost."),
    login: () => t("WebDAV rejected the username or password. In Nextcloud, use an app password.", "WebDAV ha rechazado el usuario o la contraseña. En Nextcloud, usa una contraseña de aplicación."),
    unreachable: () => t("The WebDAV server does not answer. Try again later.", "El servidor WebDAV no responde. Prueba más tarde."),
    empty: () => t("No Study Lab backup file was found in that WebDAV folder.", "No se ha encontrado ninguna copia de Study Lab en esa carpeta WebDAV."),
    invalid: () => t("The backup file is not valid or is too big.", "El archivo de copia no es válido o es demasiado grande."),
    nothing: () => t("There are no courses or progress here yet.", "Todavía no hay cursos ni progreso aquí."),
    busy: () => t("A cloud copy is already running.", "Ahora mismo ya se está haciendo una copia en la nube."),
  };
  const cloudWhy = code => (CLOUD_WHY[code] || (() => t("It did not work. The reason is in the log of the server.", "No ha funcionado. El motivo está en el registro del servidor.")))();
  const WHY = {
    url: () => t("Paste the address of the repository, like https://github.com/you/my-study.", "Pega la dirección del repositorio, como https://github.com/tu-usuario/mi-estudio."),
    unreachable: () => t("That site does not answer. Try again later.", "Ese sitio no responde. Prueba más tarde."),
    changed: () => t("The site does not show the identity it had. For safety, nothing was sent.", "El sitio no muestra la identidad que tenía. Por seguridad, no se ha enviado nada."),
    login: () => t("The site does not let Study Lab in. Check that the repository exists and that you added the key there.", "El sitio no deja entrar a Study Lab. Comprueba que el repositorio existe y que añadiste ahí la clave."),
    readonly: () => t("The key can read but not write. Delete it there and add it again with write access.", "La clave puede leer, pero no escribir. Bórrala allí y añádela otra vez con permiso de escritura."),
    public: () => t("That repository is public: anyone would see your material. Make it private and try again.", "Ese repositorio es público: cualquiera vería tu material. Hazlo privado y vuelve a probar."),
    other: () => t("There is already a copy there from another Study Lab, or a newer one. Bring it here first and then go on saving.", "Ahí ya hay una copia de otro Study Lab, o una más nueva. Tráela primero y después sigue guardando."),
    half: () => t("Recovering the copy was cut short. Finish it, and saving will go on by itself.", "La recuperación de la copia se cortó. Termínala y se seguirá guardando sola."),
    content: () => t("That repository already has other things. Use an empty one, only for this.", "Ese repositorio ya tiene otras cosas. Usa uno vacío, solo para esto."),
    empty: () => t("There is no copy of Study Lab in that repository.", "En ese repositorio no hay ninguna copia de Study Lab."),
    nogit: () => t("This server does not have Git installed.", "Este servidor no tiene Git instalado."),
    unsure: () => t("It could not be checked that this repository is private. Look at it and save again to confirm it.", "No se ha podido comprobar que este repositorio es privado. Míralo y vuelve a guardar para confirmarlo."),
    nothing: () => t("There are no courses or progress here now, so the copy was left as it was.", "Ahora mismo aquí no hay cursos ni progreso, así que la copia se ha dejado como estaba."),
    busy: () => t("A copy is being made right now.", "Ahora mismo se está haciendo una copia."),
    signin: () => t("Sign-in is required for the private copy. This open server does not ask for it, so the copy is not available.", "Hace falta iniciar sesión para la copia privada. Este servidor abierto no la pide, así que la copia no está disponible."),
  };
  const why = code => (WHY[code] || (() => t("It did not work. The reason is in the log of the server.", "No ha funcionado. El motivo está en el registro del servidor.")))();
  function cause(e) {
    const msg = String(e?.message || "");
    if (e instanceof TypeError || e?.name === "TimeoutError" || e?.name === "AbortError" || /Failed to fetch|Load failed|NetworkError/i.test(msg)) return t("Needs a connection to the server.", "Necesita conexión con el servidor.");
    if (msg === "Login required") return WHY.signin();
    return why(msg);
  }
  async function api(body) {
    const r = await fetch("/api/backup", body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(900000) } : { cache: "no-store" });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw Error(j.error || "failed");
    return j;
  }
  async function cloudApi(body) {
    const r = await fetch("/api/cloud", body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(900000) } : { cache: "no-store" });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw Error(j.error || "failed");
    return j;
  }
  function cloudCause(e) {
    const msg = String(e?.message || "");
    if (e instanceof TypeError || e?.name === "TimeoutError" || e?.name === "AbortError" || /Failed to fetch|Load failed|NetworkError/i.test(msg)) return t("Needs a connection to the server.", "Necesita conexión con el servidor.");
    if (msg === "Login required") return WHY.signin();
    return cloudWhy(msg);
  }
  const cloudStatusEl = el("p", "machine-note", "");
  cloudStatusEl.id = "cloud-status";
  cloudStatusEl.setAttribute("role", "status");
  const syncCloudStatus = () => {
    const cls = "machine-note" + (cloudBusy ? " working" : cloudBad ? " bad" : "");
    if (cloudStatusEl.className !== cls) cloudStatusEl.className = cls;
    if (cloudStatusEl.textContent !== cloudNote) cloudStatusEl.textContent = cloudNote;
  };
  async function actCloud(text, body, done) {
    if (cloudBusy) return;
    cloudBusy = true; cloudNote = text; cloudBad = false;
    syncCloudStatus();
    paint();
    try {
      cloud = await cloudApi(body);
      cloudNote = done(cloud);
      if (cloud.brought?.length) await reload().catch(() => {});
    } catch (e) {
      cloudNote = cloudCause(e); cloudBad = true;
      cloud = await cloudApi().catch(() => cloud);
    }
    cloudBusy = false;
    syncCloudStatus();
    paint();
  }
  const downloadZip = async () => {
    cloudNote = t("Preparing ZIP archive…", "Preparando archivo ZIP…");
    cloudBad = false; cloudBusy = true; syncCloudStatus(); paint();
    try {
      const r = await fetch("/api/backup/export", { cache: "no-store" });
      if (!r.ok) {
        const j = await r.json().catch(() => ({}));
        throw Error(j.error || "failed");
      }
      const blob = await r.blob();
      const disp = r.headers.get("Content-Disposition") || "";
      const match = disp.match(/filename="([^"]+)"/);
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = match ? match[1] : "study-lab-backup.zip";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 30000);
      cloudNote = t("ZIP archive downloaded.", "Archivo ZIP descargado.");
    } catch (e) {
      cloudNote = cloudCause(e); cloudBad = true;
    }
    cloudBusy = false; syncCloudStatus(); paint();
  };
  function portableBox() {
    return box(
      el("h3", "", t("Portable archive (Drive, Dropbox, Mega, local)", "Archivo portátil (Drive, Dropbox, Mega, local)")),
      p(t("Download a single ZIP with your courses, progress, notes, covers and added material. Save it in Google Drive, Dropbox, Mega or any synced folder.", "Descarga un único ZIP con tus cursos, progreso, notas, portadas y material añadido. Guárdalo en Google Drive, Dropbox, Mega o cualquier carpeta sincronizada.")),
      row(btn(t("Download backup (.zip)", "Descargar copia (.zip)"), downloadZip, true, { id: "backup-export-zip", disabled: cloudBusy })),
      cloud?.sync && "on" in cloud.sync ? [
        p(t("Your sync client uploads study-lab.zip. It includes private course data.", "Tu cliente de sincronización sube study-lab.zip con datos privados de tus cursos.")),
        cloud.sync.last ? info(t("Last local ZIP: ", "Último ZIP local: ") + new Date(cloud.sync.last*1000).toLocaleString()) : null,
        cloud.sync.error ? info(cloudWhy(cloud.sync.error)) : null,
        row(btn(t("Save to folder", "Guardar en carpeta"), () => actCloud("…", {action:"sync-folder"}, () => t("ZIP saved.", "ZIP guardado.")), false, {id:"folder-save",disabled:cloudBusy}),
          btn(cloud.sync.on ? t("Pause folder sync","Pausar copia en carpeta") : t("Save every 30 minutes","Guardar cada 30 minutos"),
            () => actCloud("…", {action:"sync-folder",on:!cloud.sync.on}, s => s.sync.on ? t("Automatic copy enabled.","Copia automática activada.") : t("Paused.","En pausa.")),false,{id:"folder-toggle",disabled:cloudBusy})),
      ] : info(t("For automatic copies, set STUDY_SYNC_DIR on the server to a dedicated private folder synced by Google Drive, Dropbox or MEGA.", "Para copias automáticas, configura STUDY_SYNC_DIR en el servidor con una carpeta privada dedicada que sincronice Google Drive, Dropbox o MEGA.")),
    );
  }
  function webdavBox() {
    syncCloudStatus();
    if (!cloud) {
      return box(el("h3", "", t("Nextcloud / WebDAV", "Nextcloud / WebDAV")), info("…"));
    }
    const urlField = input("https://cloud.example.com/remote.php/dav/files/user/StudyLab", cloudUrl || cloud.url || "", false, { id: "cloud-url", type: "text" });
    urlField.setAttribute("aria-label", t("WebDAV folder URL", "URL de carpeta WebDAV"));
    urlField.autocomplete = "off";
    urlField.oninput = () => { cloudUrl = urlField.value; };
    const userField = input(t("Username", "Usuario"), cloudUser || cloud.user || "", false, { id: "cloud-user", type: "text" });
    userField.setAttribute("aria-label", t("WebDAV username", "Usuario WebDAV"));
    userField.autocomplete = "off";
    userField.oninput = () => { cloudUser = userField.value; };
    const passField = input(cloud.hasPassword ? t("App password (leave blank to keep saved)", "Contraseña de aplicación (vacía para conservar)") : t("App password", "Contraseña de aplicación"), cloudPass, false, { id: "cloud-pass", type: "password" });
    passField.setAttribute("aria-label", t("WebDAV app password", "Contraseña de aplicación WebDAV"));
    passField.autocomplete = "new-password";
    passField.oninput = () => { cloudPass = passField.value; };
    const connectBtn = btn(t("Connect WebDAV", "Conectar WebDAV"), () => actCloud(t("Checking WebDAV…", "Comprobando WebDAV…"), {
      action: "connect",
      url: urlField.value,
      user: userField.value,
      password: passField.value,
    }, () => { cloudPass = ""; return t("WebDAV connected.", "WebDAV conectado."); }), !cloud.connected, { id: "cloud-connect", disabled: cloudBusy });
    if (!cloud.connected) {
      return box(
        el("h3", "", t("Nextcloud / WebDAV", "Nextcloud / WebDAV")),
        p(t("Save the same ZIP backup automatically to Nextcloud, ownCloud, Koofr or any HTTPS WebDAV folder.", "Guarda la misma copia ZIP automáticamente en Nextcloud, ownCloud, Koofr o cualquier carpeta WebDAV con HTTPS.")),
        urlField, userField, passField,
        row(connectBtn),
        cloudStatusEl,
      );
    }
    const fine = !cloud.error;
    const toggleBtn = btn(cloud.on ? t("Pause auto-sync", "Pausar auto-guardado") : t("Enable auto-sync", "Activar auto-guardado"), () => actCloud(t("Updating…", "Actualizando…"), { action: "toggle", on: !cloud.on }, s => s.on ? t("Auto-sync enabled (every 30 min).", "Auto-guardado activado (cada 30 min).") : t("Auto-sync paused.", "Auto-guardado pausado.")), false, { id: "cloud-toggle", disabled: cloudBusy });
    const forgetBtn = btn(t("Disconnect WebDAV", "Desconectar WebDAV"), () => {
      if (confirm(t("Stop saving to this WebDAV folder? Already saved backups are not deleted.", "¿Dejar de guardar en esta carpeta WebDAV? Las copias ya guardadas no se borran."))) {
        actCloud("", { action: "forget" }, () => { cloudUrl = ""; cloudUser = ""; cloudPass = ""; return ""; });
      }
    }, false, { id: "cloud-forget", disabled: cloudBusy });
    const restoreBtn = btn(t("Recover missing from WebDAV", "Recuperar lo que falte de WebDAV"), () => {
      if (confirm(t("Bring the courses, progress and notes missing here from WebDAV? What you already have is not replaced.", "¿Traer de WebDAV los cursos, progreso y notas que falten aquí? Lo que ya tienes no se sustituye."))) {
        actCloud(t("Downloading from WebDAV…", "Descargando de WebDAV…"), { action: "restore" }, r => (r.brought.length ? t("Recovered: ", "Recuperado: ") + r.brought.join(", ") + "." : t("There was nothing missing.", "No faltaba nada.")) + (r.kept.length ? " " + t("Already here: ", "Ya estaban aquí: ") + r.kept.join(", ") + "." : ""));
      }
    }, false, { id: "cloud-restore", disabled: cloudBusy });
    return box(
      el("h3", "", t("Nextcloud / WebDAV", "Nextcloud / WebDAV")),
      el("p", "lead", fine ? (cloud.on ? t("WebDAV sync is active", "La sincronización WebDAV está activa") : t("WebDAV is connected", "WebDAV está conectado")) : t("WebDAV copy failed", "La copia WebDAV ha fallado")),
      info(cloud.url),
      cloud.last ? info(t("Last time: ", "Última vez: ") + new Date(cloud.last * 1000).toLocaleString(document.documentElement.lang) + (cloud.files ? " · " + cloud.files + t(" files", " ficheros") : "")) : null,
      fine ? null : el("p", "machine-note bad", cloudWhy(cloud.error)),
      cloud.skipped?.length ? info(t("Too big to be copied: ", "Demasiado grandes para copiarse: ") + cloud.skipped.join(", ")) : null,
      row(
        btn(t("Save to WebDAV now", "Guardar en WebDAV ahora"), () => actCloud(t("Uploading to WebDAV…", "Subiendo a WebDAV…"), { action: "save" }, () => t("Saved to WebDAV.", "Guardado en WebDAV.")), true, { id: "cloud-save", disabled: cloudBusy }),
        restoreBtn,
        toggleBtn,
      ),
      cloudStatusEl,
      detail(t("Change WebDAV settings", "Cambiar ajustes de WebDAV"), urlField, userField, passField, row(connectBtn, forgetBtn)),
    );
  }
  const statusEl = el("p", "machine-note", "");
  statusEl.id = "backup-status";
  statusEl.setAttribute("role", "status");
  const syncStatus = () => {
    const cls = "machine-note" + (busy ? " working" : bad ? " bad" : "");
    if (statusEl.className !== cls) statusEl.className = cls;
    if (statusEl.textContent !== note) statusEl.textContent = note;
  };
  const setDisabled = off => {
    for (const b of view.querySelectorAll("button")) b.disabled = !!off;
  };
  const paint = () => { if (page() === "backup") show("backup"); };
  async function act(text, body, done) {
    if (busy) return;
    busy = true; note = text; bad = false;
    syncStatus();
    setDisabled(true);
    if (!statusEl.isConnected) paint();
    try { state = await api(body); note = done(state); if (state.brought?.length) await reload().catch(() => {}); } catch (e) { note = cause(e); bad = true; state = await api().catch(() => state); }
    busy = false;
    syncStatus();
    paint();
  }
  const save = () => (state.checked || state.sure || confirm(t("Study Lab could not check that this repository is private. If anyone can read it, they will see your material and your notes. Are you sure it is private?", "Study Lab no ha podido comprobar que este repositorio es privado. Si cualquiera puede leerlo, verá tu material y tus notas. ¿Seguro que es privado?")))
    && act(t("Saving the copy…", "Guardando la copia…"), { action: "save", sure: !state.checked }, () => t("Saved in your repository.", "Guardado en tu repositorio."));
  const restore = () => {
    if (confirm(t("Bring the courses, the progress and the notes that are missing here? What you already have is not replaced.", "¿Traer los cursos, el progreso y las notas que falten aquí? Lo que ya tienes no se sustituye.")))
      act(t("Bringing the copy…", "Trayendo la copia…"), { action: "restore" }, r => (r.brought.length ? t("Recovered: ", "Recuperado: ") + r.brought.join(", ") + "." : t("There was nothing missing.", "No faltaba nada."))
        + (r.kept.length ? " " + t("Already here: ", "Ya estaban aquí: ") + r.kept.join(", ") + "." : ""));
  };
  function status() {
    syncStatus();
    return statusEl;
  }
  const off = attrs => ({ ...attrs, disabled: busy });
  function first() {
    const field = input("https://github.com/…", url, false, { id: "backup-url", type: "text" });
    field.setAttribute("aria-label", t("Address of the repository", "Dirección del repositorio"));
    field.autocomplete = "off";
    field.oninput = () => { url = field.value; };
    const site = el("a", "btn", t("Create it on GitHub", "Crearlo en GitHub"));
    Object.assign(site, { href: "https://github.com/new?visibility=private&name=my-study", target: "_blank", rel: "noopener noreferrer" });
    return [box(el("h3", "", t("1. Create a private repository", "1. Crea un repositorio privado")), p(t("On GitHub, GitLab, Codeberg or your own server. Leave it empty and private.", "En GitHub, GitLab, Codeberg o tu propio servidor. Déjalo vacío y privado.")), row(site)),
      box(el("h3", "", t("2. Paste its address", "2. Pega su dirección")), field, row(btn(t("Continue", "Continuar"), () => act(t("Looking at the repository…", "Mirando el repositorio…"), { action: "connect", url }, () => ""), true, off({ id: "backup-connect" }))), status())];
  }
  function second() {
    const where = state.settings ? el("a", "btn", t("Open that page", "Abrir esa página")) : null;
    if (where) Object.assign(where, { href: state.settings, target: "_blank", rel: "noopener noreferrer" });
    return [box(el("h3", "", t("3. Give Study Lab permission", "3. Da permiso a Study Lab")),
      p(t("In the repository, go to Settings → Deploy keys → Add deploy key. Paste this key and tick «Allow write access». It only opens that repository.", "En el repositorio, entra en Settings → Deploy keys → Add deploy key. Pega esta clave y marca «Allow write access». Solo abre ese repositorio.")),
      copyBox(state.key), row(where),
      state.checked ? null : el("p", "machine-note bad", t("Study Lab could not check that this repository is private. Look at it yourself before going on.", "Study Lab no ha podido comprobar que este repositorio es privado. Míralo tú antes de seguir.")),
      state.known ? null : info(t("Identity of the site, to compare it with the one it publishes: ", "Identidad del sitio, para compararla con la que publica: ") + state.fingerprint)),
    box(el("h3", "", t("4. Save or recover", "4. Guarda o recupera")), info(t("After the first time, the copy is updated by itself every half an hour if something changed.", "Después de la primera vez, la copia se actualiza sola cada media hora si algo ha cambiado.")),
      row(btn(t("Save my first copy", "Guardar mi primera copia"), save, !stuck(), off({ id: "backup-save" })), btn(t("Recover a copy", "Recuperar una copia"), restore, stuck(), off({ id: "backup-restore" }))), status()), forget()];
  }
  const forget = () => row(btn(t("Use another repository", "Usar otro repositorio"), () => {
    if (confirm(t("Study Lab will stop saving there. What is already saved is not deleted. Continue?", "Study Lab dejará de guardar ahí. Lo ya guardado no se borra. ¿Seguir?"))) act("", { action: "forget" }, () => "");
  }, false, off()));
  function ready() {
    const fine = !state.error;
    const settingsLink = ["login", "readonly", "public"].includes(state.error) && state.settings
      ? Object.assign(el("a", "btn quiet", t("Open repository settings", "Abrir ajustes del repositorio")), { href: state.settings, target: "_blank", rel: "noopener noreferrer" })
      : null;
    const createLink = state.error === "nothing"
      ? Object.assign(el("a", "btn quiet", t("Create a course", "Crear un curso")), { href: "/portable/index.html?view=create" })
      : null;
    return [box(el("h3", "", state.path), el("p", "lead", fine ? t("Your copy is up to date", "Tu copia está al día") : t("The copy is not being updated", "La copia no se está actualizando")),
      state.last ? info(t("Last time: ", "Última vez: ") + new Date(state.last * 1000).toLocaleString(document.documentElement.lang) + (state.files ? " · " + state.files + t(" files", " ficheros") : "")) : null,
      fine ? null : el("p", "machine-note bad", why(state.error)),
      state.skipped?.length ? info(t("Too big to be copied: ", "Demasiado grandes para copiarse: ") + state.skipped.join(", ")) : null,
      row(btn(t("Save now", "Guardar ahora"), save, !stuck(), off({ id: "backup-save" })), btn(t("Recover what is missing", "Recuperar lo que falte"), restore, stuck(), off({ id: "backup-restore" })), settingsLink, createLink), status()),
    detail(t("Key and repository", "Clave y repositorio"), copyBox(state.key), info(t("Identity of the site: ", "Identidad del sitio: ") + state.fingerprint), forget())];
  }
  return () => {
    if (!state) {
      if (catalog?.().updates === false) {
        const home = Object.assign(el("a", "btn quiet", t("Back to academy", "Volver a la academia")), { href: "/portable/index.html" });
        return [box(
          p(WHY.signin()),
          info(t("Start the server with STUDY_API_TOKEN or STUDY_AUTO_KEY=1 to use automatic private copies.", "Arranca el servidor con STUDY_API_TOKEN o STUDY_AUTO_KEY=1 para usar la copia privada automática.")),
          info(t("Meanwhile, you can export each course from Settings or your progress from Notebook.", "Mientras tanto, puedes exportar cada curso desde Ajustes o tu progreso desde Cuaderno.")),
          row(home),
        )];
      }
      api().then(async j => {
        state = j;
        cloud = await cloudApi().catch(() => ({ connected: false }));
        paint();
      }, e => {
        if (page() !== "backup") return;
        const msg = cause(e);
        const home = Object.assign(el("a", "btn quiet", t("Back to academy", "Volver a la academia")), { href: "/portable/index.html" });
        if (String(e?.message || "") === "Login required") {
          view.replaceChildren(box(
            p(msg),
            info(t("Start the server with STUDY_API_TOKEN or STUDY_AUTO_KEY=1 to use automatic private copies.", "Arranca el servidor con STUDY_API_TOKEN o STUDY_AUTO_KEY=1 para usar la copia privada automática.")),
            info(t("Meanwhile, you can export each course from Settings or your progress from Notebook.", "Mientras tanto, puedes exportar cada curso desde Ajustes o tu progreso desde Cuaderno.")),
            row(home),
          ));
        } else {
          view.replaceChildren(box(p(msg), row(btn(t("Try again", "Reintentar"), () => { state = null; paint(); }, true, { id: "backup-retry" }), home)));
        }
      });
      return [info("…")];
    }
    const homeLink = Object.assign(el("a", "btn quiet", t("Back to academy", "Volver a la academia")), { href: "/portable/index.html" });
    return [...(!state.available ? [box(p(WHY.nogit()),
      info(t("Install Git on the server (for example: apt install git or dnf install git) and try again.", "Instala Git en el servidor (por ejemplo: apt install git o dnf install git) y vuelve a probar.")),
      row(btn(t("Try again", "Reintentar"), () => { state = null; paint(); }, true, { id: "backup-retry" }), homeLink))] : !state.connected ? first() : state.on ? ready() : second()),
      portableBox(),
      webdavBox(),
      detail(t("What is saved and what is not", "Qué se guarda y qué no"),
        p(t("Saved: your courses, your progress, your notes and your covers. Each change is kept, so you can go back to an earlier day.", "Se guardan tus cursos, tu progreso, tus notas y tus portadas. Cada cambio queda registrado, así que puedes volver a un día anterior.")),
        p(t("Not saved: the access key, the machines, the drafts, the videos and the original files of your material. Keep your own copy of those.", "No se guardan la clave de acceso, las máquinas, los borradores, los vídeos ni los ficheros originales de tu material. Haz tu propia copia de esos.")),
        p(t("Keep the repository private: it contains the text of your material, which may have an owner.", "Mantén el repositorio privado: contiene el texto de tu material, que puede tener dueño.")))];
  };
};
