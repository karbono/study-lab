"use strict";
// Practice machines: connecting them, preparing exercises on them and the hands-on exam.
window.StudyMachines = (ctx, hub) => {
  const { el, btn, box, row, p, info, detail, select, input, t, copyBox } = ctx;
  const { pill, CAPS, many } = hub;
  const ui = { list: null, key: "", command: "", bundled: false, add: "", form: {}, found: null, busy: "", note: "", bad: false, pve: null };

  // The included machine arrives with an English name.
  const named = m => m.source === "lab" && m.name === "Practice machine" ? t("Practice machine", "Máquina de prácticas") : m.name;

  const WHY = {
    host: () => t("Check the address, the port and the user.", "Revisa la dirección, el puerto y el usuario."),
    unreachable: () => t("It does not answer. Is it on, with SSH open, and reachable from the computer where Study Lab runs?", "No responde. ¿Está encendida, con SSH abierto, y se llega a ella desde el ordenador donde está Study Lab?"),
    changed: () => t("This machine is not the one you confirmed. If you made it again, connect it once more. If not, do not go on.", "Esta máquina no es la que confirmaste. Si la has vuelto a crear, conéctala otra vez. Si no, no sigas."),
    login: () => t("It answers, but does not let Study Lab in. Leave the key there with the command or with the password.", "Responde, pero no deja entrar a Study Lab. Deja ahí la clave con la orden o con la contraseña."),
    password: () => t("That user and password do not work. The machine may not accept passwords: use the command.", "Ese usuario y esa contraseña no valen. Puede que la máquina no acepte contraseñas: usa la orden."),
    unknown: () => t("That machine is no longer in the list.", "Esa máquina ya no está en la lista."),
    full: () => t("There are too many machines. Remove one first.", "Hay demasiadas máquinas. Quita una antes."),
    reset: () => t("It could not go back to the clean state.", "No se pudo volver al estado limpio."),
    line: () => t("That is not the line the script printed. Copy it whole.", "Esa no es la línea que ha escrito el script. Cópiala entera."),
    denied: () => t("Proxmox does not give Study Lab permission. Run the script again and paste the new line.", "Proxmox no da permiso a Study Lab. Vuelve a ejecutar el script y pega la línea nueva."),
    template: () => t("The template is not there. Run the script again and paste the new line.", "No está la plantilla. Vuelve a ejecutar el script y pega la línea nueva."),
    failed: () => t("Proxmox could not do it. The reason is in its list of tasks.", "Proxmox no ha podido hacerlo. El motivo está en su lista de tareas."),
    silent: () => t("The machine did not give an address in time. Check that your network has DHCP.", "La máquina no ha dado una dirección a tiempo. Comprueba que tu red tiene DHCP."),
    tools: () => t("The machine could not install its tools. Check that it reaches the internet, delete it and create it again.", "La máquina no ha podido instalar sus herramientas. Comprueba que sale a internet, bórrala y créala otra vez."),
    busy: () => t("It is busy with something else. Try again in a moment.", "Está ocupada con otra cosa. Inténtalo dentro de un momento."),
  };
  const why = e => (WHY[e.message.replace(/^machine-/, "")] || (() => t("It did not work: ", "No ha funcionado: ") + e.message))();
  async function api(body, path = "/api/machines") {
    const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(240000) } : { cache: "no-store" });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw Error(j.error || `HTTP ${r.status}`);
    return j;
  }
  async function load() {
    const j = await api();
    Object.assign(ui, { list: j.machines, key: j.key, command: j.command, bundled: j.bundled, pve: j.proxmox || null });
  }
  const here = () => ctx.page() === "target";
  const paint = () => { if (here()) ctx.refresh(); };
  // One thing at a time, with its message next to what was pressed.
  async function act(what, text, job) {
    if (ui.busy) return;
    Object.assign(ui, { busy: what, note: text, bad: false });
    paint();
    try { ui.note = await job() || ""; } catch (e) { ui.note = why(e); ui.bad = true; }
    ui.busy = "";
    await Promise.all([load(), hub.load()]).catch(() => {});
    paint();
  }
  const status = where => {
    const x = el("p", "machine-note" + (ui.bad ? " bad" : ""), where && ui.note ? ui.note : "");
    x.setAttribute("role", "status");
    if (where && ui.busy) x.classList.add("working");
    return x;
  };
  const enter = m => ({ lab: "docker compose exec -it -u study lab bash -l", vagrant: "cd vm\nvagrant ssh " + m.name })[m.source] || `ssh ${m.port === 22 ? "" : "-p " + m.port + " "}${m.user}@${m.host}`;

  // ---- machines on the learner's Proxmox ----
  const STEPS = {
    "": () => t("Starting…", "Empezando…"), clone: () => t("Copying the template…", "Copiando la plantilla…"), configure: () => t("Configuring it…", "Configurándola…"), start: () => t("Starting it…", "Encendiéndola…"),
    connect: () => t("Waiting for it to answer…", "Esperando a que responda…"), tools: () => t("Installing the tools…", "Instalando las herramientas…"), snapshot: () => t("Saving its clean state…", "Guardando su estado limpio…"),
    stop: () => t("Switching it off…", "Apagándola…"), clean: () => t("Going back to the clean state…", "Volviendo al estado limpio…"), delete: () => t("Deleting it…", "Borrándola…"),
  };
  const pveError = e => ({ changed: () => t("What answers is not what Study Lab made. Nothing was touched.", "Lo que responde no es lo que creó Study Lab. No se ha tocado nada."), login: () => WHY.denied(), full: () => t("Delete the machines made here first.", "Borra antes las máquinas creadas desde aquí."),
    unreachable: () => t("Proxmox does not answer from the computer where Study Lab runs.", "Proxmox no responde desde el ordenador donde está Study Lab."), host: () => t("Write a name for the machine.", "Escribe un nombre para la máquina.") }[e] || (() => why(Error(e))))();
  let poll = 0;
  // Making a machine takes minutes: the server goes on by itself and this page only looks.
  function watchJob() {
    clearTimeout(poll);
    if (ui.pve?.job?.state !== "running") return;
    poll = setTimeout(async () => {
      if (!here()) return;
      const before = JSON.stringify(ui.pve.job);
      await load().catch(() => {});
      if (ui.pve?.job?.state !== "running") await hub.load().catch(() => {});
      if (JSON.stringify(ui.pve?.job) !== before) paint(); else watchJob();
    }, 2500);
  }
  async function pve(body) {
    if (ui.busy) return;
    Object.assign(ui, { busy: "pve", pveNote: "", pveAbout: body.vm || 0 });
    try { ui.pve = await api(body, "/api/proxmox"); } catch (e) { ui.pveNote = pveError(e.message); }
    ui.busy = "";
    if (body.action === "connect" && !ui.pveNote) ui.form.line = "";
    paint();
  }
  const pveBusy = () => !!ui.busy || ui.pve?.job?.state === "running";
  // State of the last job, next to the machine it is about.
  function jobNote(vm) {
    const j = ui.pve?.job || {}, mine = j.state && (vm ? j.vm === vm : !j.vm || !ui.pve.vms?.some(v => v.id === j.vm));
    const running = mine && j.state === "running", bad = mine && j.state === "failed", refused = ui.pveNote && (vm || 0) === (ui.pveAbout || 0);
    const x = el("p", "machine-note" + (running ? " working" : bad ? " bad" : ""), running ? STEPS[j.step || ""]() : bad ? pveError(j.error) : refused ? ui.pveNote : "");
    if (refused) x.classList.add("bad");
    x.setAttribute("role", "status");
    return x;
  }
  function vmButtons(v) {
    const ask = (action, text) => { if (!text || confirm(text)) pve({ action, vm: v.id, confirm: v.id }); }, off = pveBusy();
    return [v.state === "running" ? btn(t("Switch off", "Apagar"), () => ask("stop"), false, { disabled: off }) : v.state === "stopped" ? btn(t("Switch on", "Encender"), () => ask("start"), true, { disabled: off }) : null,
      v.ready && v.state !== "gone" ? btn(t("Back to clean", "Dejar limpia"), () => ask("reset", t("Everything you did on this machine will be deleted. Continue?", "Se borrará todo lo que has hecho en esta máquina. ¿Seguir?")), false, { disabled: off }) : null];
  }
  const vmDelete = v => btn(v.state === "gone" ? t("Remove from the list", "Quitar de la lista") : t("Delete the machine", "Borrar la máquina"), () => {
    if (confirm(v.name + ": " + t("the virtual machine and its disks will be deleted from Proxmox. This cannot be undone. Continue?", "se borrarán de Proxmox la máquina virtual y sus discos. No se puede deshacer. ¿Seguir?"))) pve({ action: "delete", vm: v.id, confirm: v.id });
  }, false, { disabled: pveBusy() });
  // A VM that is being made, or that could not be finished, has no machine yet.
  const vmCard = v => box(el("div", "row", el("h3", "grow", v.name), pill(v.state === "gone" ? t("No longer in Proxmox", "Ya no está en Proxmox") : ui.pve.job?.state === "running" && ui.pve.job.vm === v.id ? t("In progress", "En marcha") : t("Unfinished", "Sin terminar"), "warn")),
    info("Proxmox · " + ui.pve.node + " · " + v.id), row(vmDelete(v)), jobNote(v.id));
  function proxmoxForm() {
    const f = ui.form, x = ui.pve;
    if (!x?.connected) {
      const line = input(t("Paste the line here", "Pega aquí la línea"), f.line || "", true, { id: "pve-line" });
      line.autocomplete = "off"; line.spellcheck = false;
      line.oninput = () => { f.line = line.value; };
      return box(el("h3", "", WAYS[2][1]()), p(t("Copy the file vm/proxmox.sh to your Proxmox and run it there as root, once:", "Copia el fichero vm/proxmox.sh a tu Proxmox y ejecútalo allí como root, una sola vez:")), copyBox("bash proxmox.sh"),
        info(t("It leaves an official AlmaLinux template and a user that can only touch the machines of Study Lab. At the end it prints one line.", "Deja una plantilla oficial de AlmaLinux y un usuario que solo puede tocar las máquinas de Study Lab. Al final escribe una línea.")),
        line, row(btn(t("Connect Proxmox", "Conectar Proxmox"), () => pve({ action: "connect", line: f.line || "" }), true, { id: "pve-connect", disabled: !!ui.busy })), jobNote(0));
    }
    const name = input("lab1", f.vmName ?? "lab" + (x.vms.length + 1), false, { id: "pve-name", type: "text" });
    name.setAttribute("aria-label", t("Name", "Nombre"));
    name.oninput = () => { f.vmName = name.value; };
    const label = el("label", "", t("Name", "Nombre"));
    label.htmlFor = "pve-name";
    const size = select(t("Memory", "Memoria"), [["1536", "1,5 GB"], ["2048", "2 GB"], ["4096", "4 GB"]].map(([k, v]) => [k, t(v.replace(",", "."), v)]), f.memory || "1536", v => { f.memory = v; });
    return box(el("h3", "", t("New virtual machine", "Máquina virtual nueva")), x.error ? el("p", "machine-note bad", pveError(x.error)) : null,
      el("div", "create-grid", el("div", "create-field", label, name), el("div", "create-field", el("label", "", t("Memory", "Memoria")), size)),
      info(t("AlmaLinux with a second empty disk of 5 GB. It takes about five minutes and you can close this page.", "AlmaLinux con un segundo disco vacío de 5 GB. Tarda unos cinco minutos y puedes cerrar esta página.")),
      row(btn(t("Create it", "Crearla"), () => { const n = name.value.trim(); delete f.vmName; pve({ action: "create", name: n, memory: +(f.memory || 1536), cores: 1 }); }, true, { id: "pve-create", disabled: pveBusy() || x.vms.length >= x.max }),
        x.vms.length ? null : btn(t("Disconnect Proxmox", "Desconectar Proxmox"), () => pve({ action: "disconnect" }), false, { disabled: pveBusy() })), jobNote(0));
  }

  function machineCard(m) {
    const vm = m.vm && ui.pve?.vms?.find(v => v.id === m.vm);
    const on = !vm || vm.state === "running" || !vm.state;
    const env = hub.env(), used = env?.machine?.id === m.id, mine = ui.busy.endsWith(":" + m.id), off = !!ui.busy;
    const use = () => act("use:" + m.id, t("Saving…", "Guardando…"), async () => { await hub.api({ action: "configure", config: { mode: "machine", machine: m.id, caps: [] } }); });
    const card = box(el("div", "row", el("h3", "grow", named(m)), pill(vm?.state === "stopped" ? t("Switched off", "Apagada") : m.seen ? used ? t("In use", "En uso") : t("Connected", "Conectada") : t("Not connected", "Sin conectar"), m.seen && vm?.state !== "stopped" ? "ok" : "warn")),
      info([m.os, m.user + "@" + m.host + (m.port === 22 ? "" : ":" + m.port)].filter(Boolean).join(" · ")),
      m.caps.length ? el("div", "chip-row", m.caps.map(c => pill(CAPS[c]()))) : null,
      m.seen && !m.caps.includes("root") ? info(t("Without administrator rights: exercises about users, services or disks stay on paper.", "Sin permisos de administrador: los ejercicios de usuarios, servicios o discos se quedan en papel.")) : null,
      row(m.seen && !used && on ? btn(t("Use it in this course", "Usarla en este curso"), use, true, { disabled: off }) : null,
        on ? btn(t("Test", "Probar"), () => act("test:" + m.id, t("Connecting…", "Conectando…"), async () => { await api({ action: "test", id: m.id }); return t("It works.", "Funciona."); }), !m.seen, { disabled: off }) : null,
        ...(vm ? vmButtons(vm) : []),
        m.reset && !m.vm ? btn(t("Back to clean", "Dejar limpia"), () => {
          if (confirm(t("Everything you did on this machine will be deleted. Continue?", "Se borrará todo lo que has hecho en esta máquina. ¿Seguir?")))
            act("reset:" + m.id, t("Cleaning…", "Limpiando…"), async () => { await api({ action: "reset", id: m.id, confirm: m.id }); return t("Clean and ready.", "Limpia y lista."); });
        }, false, { disabled: off }) : null),
      status(mine || ui.last === m.id), vm ? jobNote(vm.id) : null,
      detail(t("How to enter", "Cómo entrar"), info(t("Run this in a terminal of your computer, in the folder of Study Lab.", "Ejecútalo en un terminal de tu ordenador, en la carpeta de Study Lab.")), copyBox(enter(m)),
        info(t("Identity: ", "Identidad: ") + m.fingerprint),
        vm ? vmDelete(vm) : btn(t("Remove from the list", "Quitar de la lista"), () => {
          if (confirm(t("Study Lab will forget this machine. The machine itself is not deleted.", "Study Lab olvidará esta máquina. La máquina no se borra.")))
            act("remove:" + m.id, "", () => api({ action: "remove", id: m.id }));
        }, false, { disabled: off })));
    if (mine) ui.last = m.id;
    card.classList.add("machine");
    card.dataset.machine = m.id;
    return card;
  }

  const WAYS = [
    ["lab", () => t("The one from Study Lab", "La de Study Lab"), () => t("A disposable Linux next to the app. One command and it connects by itself.", "Un Linux desechable junto a la app. Una orden y se conecta sola.")],
    ["vm", () => t("Virtual machines", "Máquinas virtuales"), () => t("Complete ones, with disks, services and reboots, on your computer.", "Completas, con discos, servicios y reinicios, en tu ordenador.")],
    ["proxmox", () => t("On my Proxmox", "En mi Proxmox"), () => t("Created, started and cleaned from here, without opening Proxmox.", "Se crean, se encienden y se limpian desde aquí, sin abrir Proxmox.")],
    ["own", () => t("One I already have", "Una que ya tengo"), () => t("Any Linux with SSH: a VM, a mini PC, a cloud server.", "Cualquier Linux con SSH: una VM, un mini PC, un servidor en la nube.")],
  ];
  function addPanel() {
    const tiles = el("div", "tiles ways", WAYS.map(([k, title, text]) => {
      const b = el("button", "tile compact" + (ui.add === k ? " chosen" : ""), el("span", "tile-title", title()), el("span", "tile-text", text()));
      b.type = "button";
      b.dataset.way = k;
      b.setAttribute("aria-expanded", String(ui.add === k));
      b.onclick = () => { Object.assign(ui, { add: ui.add === k ? "" : k, found: null, note: "", bad: false }); paint(); };
      return b;
    }));
    const again = btn(t("I have run it. Look for it", "Ya la he ejecutado. Buscarla"), () => act("look", t("Looking…", "Buscando…"), async () => {
      const before = ui.list.filter(m => m.seen).length;
      await load();
      if (ui.list.filter(m => m.seen).length <= before) throw Error(t("it is not there yet. Wait a moment and try again.", "todavía no aparece. Espera un momento y vuelve a probar."));
      ui.add = "";
      return t("Connected.", "Conectada.");
    }), true, { disabled: !!ui.busy, id: "look-again" });
    const body = { "": () => null,
      lab: () => box(el("h3", "", WAYS[0][1]()), p(t("In the folder of Study Lab:", "En la carpeta de Study Lab:")), copyBox("echo COMPOSE_PROFILES=lab >> .env\ndocker compose up -d --build"),
        info(t("It has files, users, permissions, network and web. For services, disks or SELinux you need a virtual machine.", "Tiene ficheros, usuarios, permisos, red y web. Para servicios, discos o SELinux hace falta una máquina virtual.")), row(again), status(true)),
      vm: () => box(el("h3", "", WAYS[1][1]()), p(t("Install Vagrant and VirtualBox. Then, in the folder of Study Lab:", "Instala Vagrant y VirtualBox. Después, en la carpeta de Study Lab:")), copyBox("cd vm\nvagrant up\nvagrant snapshot save clean"),
        p(t("It creates the machine, connects it here and saves its clean state. To go back to it:", "Crea la máquina, la conecta aquí y guarda su estado limpio. Para volver a él:")), copyBox("vagrant snapshot restore clean --no-provision"),
        info(t("The first time it downloads the system, so it takes several minutes. There are more options in vm/README.md.", "La primera vez descarga el sistema y tarda varios minutos. Hay más opciones en vm/README.md.")), row(again), status(true)),
      proxmox: proxmoxForm, own: ownForm }[ui.add]();
    return el("div", "stack", el("h2", "", ui.list.length ? t("Connect another", "Conectar otra") : t("Connect a machine", "Conecta una máquina")), tiles, body);
  }
  function ownForm() {
    const f = ui.form, field = (k, label, holder, type = "text") => {
      const x = input(holder, f[k] || "", false, { id: "machine-" + k, type });
      x.autocomplete = "off";
      x.setAttribute("aria-label", label);
      x.oninput = () => { f[k] = x.value; if (["host", "port"].includes(k)) ui.found = null; };
      const l = el("label", "", label);
      l.htmlFor = x.id;
      return el("div", "create-field", l, x);
    };
    const where = () => ({ host: (f.host || "").trim(), port: +(f.port || 22) });
    const user = () => (f.user || "study").trim();
    const connect = password => act("add", t("Connecting…", "Conectando…"), async () => {
      f.password = "";
      const { machine } = await api({ action: "add", name: (f.name || "").trim() || where().host, ...where(), user: user(), hostkey: ui.found.hostkey, ...(password ? { password } : {}) });
      Object.assign(ui, { add: "", form: {}, found: null, last: machine.id });
      return t("Connected.", "Conectada.");
    });
    const first = [el("h3", "", t("1. Where is it?", "1. ¿Dónde está?")), el("div", "create-grid", field("host", t("Address", "Dirección"), "192.0.2.10"), field("port", t("SSH port", "Puerto SSH"), "22"),
      field("user", t("User", "Usuario"), "study"), field("name", t("Name for you", "Nombre para ti"), "lab1")),
    row(btn(t("Find it", "Buscarla"), () => act("scan", t("Looking…", "Buscando…"), async () => { ui.found = await api({ action: "scan", ...where() }); }), !ui.found, { id: "machine-scan", disabled: !!ui.busy }))];
    if (!ui.found) return box(...first, status(true));
    const secret = field("password", t("Password of ", "Contraseña de ") + user(), "", "password");
    return box(...first, el("h3", "", t("2. Is it this one?", "2. ¿Es esta?")), info(t("Its identity is: ", "Su identidad es: ")), el("code", "wide-code", ui.found.fingerprint),
      info(t("The command below prints the same text. If it differs, do not go on.", "La orden de abajo escribe ese mismo texto. Si es distinto, no sigas.")),
      el("h3", "", t("3. Let Study Lab in", "3. Deja entrar a Study Lab")),
      box(el("strong", "", t("With a command (best)", "Con una orden (lo mejor)")), info(t("Paste it on the machine. It creates the user «study» with administrator rights and leaves the key of this app. Use machines for practice only.", "Pégala en la máquina. Crea el usuario «study» con permisos de administrador y deja la clave de esta app. Usa solo máquinas para practicar.")),
        copyBox(ui.command), row(btn(t("Done, connect", "Hecho, conectar"), () => { f.user = "study"; connect(); }, true, { id: "machine-connect", disabled: !!ui.busy }))),
      box(el("strong", "", t("Or with the password, once", "O con la contraseña, una sola vez")), info(t("It is used now to leave the key and is not stored.", "Se usa ahora para dejar la clave y no se guarda.")), secret,
        row(btn(t("Connect as ", "Conectar como ") + user(), () => f.password ? connect(f.password) : document.getElementById("machine-password").focus(), false, { id: "machine-password-connect", disabled: !!ui.busy }))),
      status(true));
  }
  function targetView() {
    const env = hub.env();
    if (!ui.list || !env) {
      ctx.view.append(info("…"));
      Promise.all([load(), env || hub.load()]).then(() => here() && ctx.show("target"), () => here() && ctx.view.replaceChildren(info(t("Needs a connection to the server.", "Necesita conexión con el servidor."))));
      return;
    }
    const tally = { ready: 0, variant: 0, unavailable: 0 }, all = hub.labs();
    for (const l of all) tally[hub.stateOf(l).state]++;
    if (all.length) ctx.view.append(el("div", "summary", ctx.ring(tally.ready, all.length), el("div", "summary-text",
      el("p", "lead", env.machine ? t("You practise on ", "Practicas en ") + named(env.machine) : t("You practise on paper", "Practicas en papel")),
      info(tally.ready + t(" of ", " de ") + many(all.length, "exercise ready here|exercises ready here", "ejercicio listo aquí|ejercicios listos aquí") + (tally.variant ? " · " + tally.variant + t(" on paper", " en papel") : "")),
      info(env.machine ? t("The app prepares each exercise there and checks the result by itself.", "La app prepara ahí cada ejercicio y comprueba el resultado sola.") : t("Connect a machine and the app will prepare and check the exercises by itself.", "Conecta una máquina y la app preparará y comprobará los ejercicios sola.")))));
    ctx.view.append(...ui.list.map(machineCard), ...(ui.pve?.vms || []).filter(v => !ui.list.some(m => m.vm === v.id)).map(vmCard), addPanel());
    watchJob();
    const paper = env.config.mode === "theory";
    ctx.view.append(detail(t("Other ways", "Otras formas"), env.machine ? row(btn(t("Practise on paper in this course", "Practicar en papel en este curso"), () => act("paper", "", () => hub.api({ action: "configure", config: { mode: "theory", caps: [] } })))) : null,
      paper && ui.list.some(m => m.seen) ? info(t("This course is set to paper. Choose a machine above to change it.", "Este curso está en papel. Elige una máquina arriba para cambiarlo.")) : null,
      hub.manual()));
  }

  // ---- preparing an exercise ----
  const STEP = {
    dir: x => t("Folder ", "Carpeta ") + x.path, file: x => t("File ", "Fichero ") + x.path, link: x => t("Link ", "Enlace ") + x.path + " → " + x.target, remove: x => t("Delete ", "Borrar ") + x.path,
    owner: x => t("Owner of ", "Dueño de ") + x.path + ": " + x.owner, user: x => (x.state === "present" ? t("Create user ", "Crear usuario ") : t("Delete practice user ", "Borrar usuario de prácticas ")) + x.name,
    group: x => t("Create group ", "Crear grupo ") + x.name, package: x => t("Install ", "Instalar ") + x.name,
    service: x => ({ started: t("Start ", "Arrancar "), stopped: t("Stop ", "Parar "), enabled: t("Enable ", "Activar "), disabled: t("Disable ", "Desactivar ") })[x.state] + x.name,
  };
  const steps = l => (l.setup || []).map(x => STEP[x.type](x));
  async function prepare(l) {
    const r = await hub.api({ action: "prepare", lab: l.id, confirm: ctx.id() + ":" + l.id });
    if (r.taken) throw Error(t("there was already something of yours in ", "ya había algo tuyo en ") + r.step.path + t(". Study Lab does not touch what it did not make. Move it or use another machine.", ". Study Lab no toca lo que no ha creado. Muévelo o usa otra máquina."));
    if (!r.ok) throw Error(t("this step failed: ", "ha fallado este paso: ") + (r.step ? STEP[r.step.type](r.step) : "?"));
  }
  function prepareBox(l) {
    const env = hub.env(), note = el("p", "machine-note", "");
    note.setAttribute("role", "status");
    if (!env?.machine || !l.setup?.length) return null;
    const b = btn(t("Prepare it on ", "Prepararlo en ") + named(env.machine), async () => {
      if (!confirm(t("This is what will change on ", "Esto es lo que cambiará en ") + named(env.machine) + ":\n\n" + steps(l).join("\n"))) return;
      b.disabled = true;
      note.className = "machine-note working";
      note.textContent = t("Preparing…", "Preparando…");
      try { await prepare(l); note.className = "machine-note"; note.textContent = t("Ready. Enter the machine and solve it.", "Listo. Entra en la máquina y resuélvelo."); }
      catch (e) { note.className = "machine-note bad"; note.textContent = why(e); }
      b.disabled = false;
    }, false, { id: "prepare-" + l.id });
    return el("div", "stack", row(b), note, detail(t("What it does and how to enter", "Qué hace y cómo entrar"), el("ul", "", steps(l).map(x => el("li", "", x))), copyBox(enter(env.machine))));
  }

  // ---- hands-on exam ----
  const PASS = 70;
  const able = () => hub.labs().filter(l => l.checks.length && l.checks.some(c => c.type !== "manual") && hub.stateOf(l).state === "ready");
  let running = false;
  function handsOn(timer) {
    const env = hub.env(), state = ctx.state(), now = state.hands;
    const close = () => { delete state.hands; ctx.save(); ctx.show("mock"); };
    if (!env) {
      hub.load().then(x => { if (x && (now || x.machine) && ctx.page() === "mock") ctx.show("mock"); }).catch(() => {});
      return now ? box(info(t("Waiting for the server. The clock is still running.", "Esperando al servidor. El reloj sigue en marcha.")), row(btn(t("Close the exam", "Cerrar el examen"), () => { if (confirm(t("Leave without a mark?", "¿Dejarlo sin nota?"))) close(); }))) : null;
    }
    if (!now) {
      const list = able();
      if (!env.machine || list.length < 2) return null;
      const pick = minutes => {
        const out = [], pool = [...list].sort((a, b) => (+!!hub.done(a) - +!!hub.done(b)) || Math.random() - .5);
        let sum = 0;
        for (const l of pool) if (!out.length || sum + l.minutes <= minutes) { out.push(l); sum += l.minutes; }
        return [out, sum];
      };
      const note = el("p", "machine-note", "");
      note.setAttribute("role", "status");
      const start = async minutes => {
        const [items, sum] = pick(minutes);
        if (!confirm(t("These exercises will be prepared on ", "Se prepararán estos ejercicios en ") + named(env.machine) + ". " + t("This is what will change:", "Esto es lo que cambiará:") + "\n\n" + items.map(l => l.title + (l.setup?.length ? ": " + steps(l).join(", ") : "")).join("\n"))) return;
        for (const b of card.querySelectorAll("button")) b.disabled = true;
        note.className = "machine-note working";
        try {
          for (const [i, l] of items.entries()) if (l.setup?.length) { note.textContent = t("Preparing ", "Preparando ") + (i + 1) + "/" + items.length + "…"; await prepare(l); }
          state.hands = { items: items.map(l => l.id), end: Date.now() + sum * 60000, minutes: sum, machine: named(env.machine), at: env.machine.id, results: null };
          ctx.save(); if (ctx.page() === "mock") ctx.show("mock");
        } catch (e) { note.className = "machine-note bad"; note.textContent = why(e); for (const b of card.querySelectorAll("button")) b.disabled = false; }
      };
      const total = list.reduce((n, l) => n + l.minutes, 0);
      const card = box(el("h3", "", t("Hands-on exam", "Examen práctico")), p(t("Like a real one: the exercises are prepared on ", "Como uno de verdad: los ejercicios se preparan en ") + named(env.machine) + t(", you solve them against the clock and the machine corrects them. There are no hints.", ", los resuelves contra el reloj y la máquina los corrige. No hay pistas.")),
        row(btn(t("Short", "Corto") + " · " + Math.min(45, total) + " min", () => start(45), true, { id: "hands-short" }), total > 60 ? btn(t("Complete", "Completo") + " · " + Math.min(150, total) + " min", () => start(150), false, { id: "hands-full" }) : null), note);
      card.id = "hands-on";
      return card;
    }
    const items = now.items.map(k => hub.labs().find(l => l.id === k)).filter(Boolean);
    if (now.results) {
      const steps = Object.values(now.results).flatMap(r => r.steps), good = steps.filter(s => s.state === "pass").length, lost = steps.filter(s => s.state === "unverified").length;
      const mark = Math.round(100 * good / Math.max(1, steps.length)), ok = mark >= PASS;
      return el("div", "stack", el("div", "summary", ctx.ring(good, steps.length), el("div", "summary-text", el("p", "lead", mark + "% · " + (ok ? t("Passed", "Aprobado") : t("Not yet", "Todavía no"))),
        info(good + t(" of ", " de ") + steps.length + t(" checks. You need ", " comprobaciones. Hace falta un ") + PASS + "%." + (lost ? " " + many(lost, "could not be verified.|could not be verified.", "no se pudo comprobar.|no se pudieron comprobar.") : "")))),
      items.map(l => box(el("h3", "", l.title), now.results[l.id] ? hub.results(now.results[l.id]) : null, row(btn(t("Go to the exercise", "Ir al ejercicio"), () => { hub.open(l.id); close(); ctx.show("labs"); })))),
      row(btn(t("Close the exam", "Cerrar el examen"), close, true, { id: "hands-close" })));
    }
    // Only the machine where it was prepared can correct it.
    const same = !!env.machine && env.machine.id === now.at;
    const left = () => Math.max(0, Math.ceil((now.end - Date.now()) / 1000)), clock = el("strong", ""), note = el("p", "machine-note", "");
    note.setAttribute("role", "status");
    const mark = async () => {
      if (running) return;
      running = true; finish.disabled = true;
      note.className = "machine-note working";
      try {
        const results = {};
        for (const [i, l] of items.entries()) { note.textContent = t("Checking ", "Comprobando ") + (i + 1) + "/" + items.length + "…"; results[l.id] = await hub.api({ action: "run", lab: l.id, confirm: ctx.id() + ":" + l.id }); }
        const all = Object.values(results).flatMap(r => r.steps);
        now.results = results;
        state.score = Math.round(100 * all.filter(s => s.state === "pass").length / Math.max(1, all.length)) + "%";
        for (const l of items) if (results[l.id].result === "passed") hub.solve(l, "checked");
        ctx.save(); running = false; if (ctx.page() === "mock") ctx.show("mock");
      } catch (e) { running = false; finish.disabled = !same; note.className = "machine-note bad"; note.textContent = why(e); }
    };
    const tick = () => { const s = left(); clock.textContent = Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0"); if (!s) { clock.textContent = "0:00"; if (same && !running && !now.late) { now.late = true; mark(); } } };
    const finish = btn(t("Finish and correct", "Terminar y corregir"), () => { if (confirm(t("Finish the exam? The machine will be checked as it is now.", "¿Terminar el examen? Se comprobará la máquina tal como está ahora."))) mark(); }, true, { id: "hands-finish", disabled: !same });
    timer(setInterval(tick, 500));
    setTimeout(tick);
    return el("div", "stack", el("div", "clock", info(t("Time left", "Tiempo restante")), clock), same ? detail(t("How to enter ", "Cómo entrar en ") + now.machine, copyBox(enter(env.machine))) : el("p", "machine-note bad", t("This exam was prepared on ", "Este examen se preparó en ") + now.machine + t(". Choose that machine again in Machines to correct it.", ". Vuelve a elegir esa máquina en Máquinas para corregirlo.")),
      items.map((l, i) => box(el("h3", "", i + 1 + ". " + l.title), hub.rich(l.statement), l.tasks.length ? el("ol", "tasks", l.tasks.map(x => el("li", "", x))) : null)), row(finish, btn(t("Abandon", "Abandonar"), () => { if (confirm(t("Leave without a mark?", "¿Dejarlo sin nota?"))) close(); })), note);
  }
  return { targetView, prepareBox, handsOn, named };
};
