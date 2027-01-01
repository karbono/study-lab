"use strict";
// Practice machines: connecting them, preparing exercises on them and the hands-on exam.
window.StudyMachines = (ctx, hub) => {
  const { el, btn, box, row, p, info, detail, select, input, t, copyBox } = ctx;
  const { pill, CAPS, many } = hub;
  const ui = { list: null, key: "", command: "", bundled: false, add: "", form: {}, found: null, busy: "", note: "", bad: false, lastSlot: "", pve: null, plan: [], cat: null, open: new Set(), devices: [], gearCat: null, gearOff: false, gear: "", eq: {} };

  // The included machine arrives with an English name.
  const named = m => m.source === "lab" && m.name === "Practice machine" ? t("Practice machine", "Máquina de prácticas") : m.name;

  const WHY = {
    duplicate: () => t("Another machine already uses this address and port.", "Otra máquina ya usa esta dirección y puerto."),
    timeout: () => t("SSH timed out. Check the address and port.", "SSH ha agotado el tiempo de espera. Revisa la dirección y el puerto."),
    private: () => t("Check the private key, its passphrase and the user. Choose an OpenSSH or PEM file.", "Revisa la clave privada, su frase y el usuario. Elige un fichero OpenSSH o PEM."),
    jump: () => t("Check that the jump host can reach the destination, has ssh-keyscan and allows forwarding to this port.", "Comprueba que el equipo de salto llega al destino, tiene ssh-keyscan y permite el reenvío a ese puerto."),
    inuse: () => t("Other machines use this connection. Remove them from the list first.", "Otras máquinas usan esta conexión. Quítalas de la lista primero."),
    exec: () => t("Ask for permission to enter the container, then try again.", "Pide permiso para entrar en el contenedor y vuelve a probar."),
    project: () => t("Enter the project and domain shown in Horizon.", "Escribe el proyecto y el dominio que aparecen en Horizon."),
    host: () => t("Check the address, the port and the user.", "Revisa la dirección, el puerto y el usuario."),
    progresschanged: () => t("Progress changed during preparation. Check the machine before retrying.", "El progreso ha cambiado durante la preparación. Comprueba la máquina antes de repetir."),
    "Direct checks are disabled on this server": () => t("Direct checks are disabled. Reload and check the selected machine and permissions.", "Las comprobaciones directas están desactivadas. Recarga y revisa la máquina seleccionada y los permisos."),
    selection: () => t("The selected equipment changed. Reload and verify the destination.", "Han cambiado los equipos seleccionados. Recarga y comprueba el destino."),
    pending: () => t("No new machine yet. Wait a moment and try again.", "Aún no aparece ninguna máquina nueva. Espera un momento y vuelve a buscarla."),
    unreachable: () => t("It does not answer. Is it on, with SSH open, and reachable from the computer where Study Lab runs?", "No responde. ¿Está encendida, con SSH abierto, y se llega a ella desde el ordenador donde está Study Lab?"),
    changed: () => t("This machine is not the one you confirmed. If you made it again, connect it once more. If not, do not go on.", "Esta máquina no es la que confirmaste. Si la has vuelto a crear, conéctala otra vez. Si no, no sigas."),
    login: () => t("SSH rejected the login. Check the username and authorised key.", "SSH ha rechazado el acceso. Revisa el usuario y la clave autorizada."),
    password: () => t("That user and password do not work. The machine may not accept passwords: use the command.", "Ese usuario y esa contraseña no valen. Puede que la máquina no acepte contraseñas: usa la orden."),
    unknown: () => t("That machine is no longer in the list.", "Esa máquina ya no está en la lista."),
    full: () => t("There are too many machines. Remove one first.", "Hay demasiadas máquinas. Quita una antes."),
    reset: () => t("It could not go back to the clean state.", "No se pudo volver al estado limpio."),
    line: () => t("That line is not valid, or it is from an old version. Run vm/proxmox.sh again and paste all of it.", "Esa línea no vale o es de una versión antigua. Vuelve a ejecutar vm/proxmox.sh y pégala entera."),
    denied: () => t("Proxmox does not give Study Lab permission. Connect it again.", "Proxmox no da permiso a Study Lab. Conéctalo otra vez."),
    address: () => t("That address is not valid. Copy the one you use to open Proxmox.", "Esa dirección no vale. Copia la que usas para abrir Proxmox."),
    wrong: () => t("Proxmox does not accept that user or that password.", "Proxmox no acepta ese usuario o esa contraseña."),
    code: () => t("This user has two-step verification. Write the code of your app.", "Este usuario tiene verificación en dos pasos. Escribe el código de tu aplicación."),
    badcode: () => t("That code is not valid, or its time is over. Write the new one.", "Ese código no vale o ha caducado. Escribe el nuevo."),
    nocode: () => t("This user enters with a security key, which cannot be used here. Create an API token in Proxmox and write it as the user.", "Este usuario entra con una llave de seguridad, que aquí no se puede usar. Crea un token de API en Proxmox y escríbelo como usuario."),
    cluster: () => t("The cluster changed. Select the original context on the host or connect the container again.", "Ha cambiado el clúster. Vuelve al contexto anterior en el equipo o conecta de nuevo el contenedor."),
    resources: () => t("Choose the same server, disk and network as your existing machines.", "Elige el mismo servidor, disco y red que usan tus máquinas."),
    account: () => t("Ask the administrator to check the Study Lab pool, user and token permissions before connecting.", "Antes de conectar, pide al administrador que revise el grupo de máquinas, el usuario y los permisos de los tokens de Study Lab."),
    role: () => t("An existing Study Lab role has different permissions. Ask the administrator to check the roles in Proxmox.", "Hay un rol de Study Lab con permisos distintos. Pide al administrador que revise los roles en Proxmox."),
    admin: () => t("That user cannot prepare Proxmox. Enter with an administrator, like root@pam.", "Ese usuario no puede preparar Proxmox. Entra con un administrador, como root@pam."),
    old: () => t("Proxmox 8.4 or newer is needed.", "Hace falta Proxmox 8.4 o posterior."),
    expired: () => t("Time is over. Enter again.", "Se ha acabado el tiempo. Entra otra vez."),
    storage: () => t("Choose a disk and a network from the list.", "Elige un disco y una red de la lista."),
    node: () => t("Choose a server from the list.", "Elige un servidor de la lista."),
    version: () => t("What answers is not that platform, or its version is too old. Check the address and the port.", "Lo que responde no es esa plataforma o es una versión muy antigua. Revisa la dirección y el puerto."),
    slave: () => t("That server is a member of a pool. Write the address of the main one.", "Ese servidor forma parte de un grupo. Escribe la dirección del principal."),
    stopped: () => t("It is switched off. Start it and try again.", "Está apagada. Enciéndela y vuelve a probar."),
    nobash: () => t("That container has no bash, so Study Lab cannot work in it. Use one with a complete system, like Debian or AlmaLinux.", "Ese contenedor no tiene bash y Study Lab no puede trabajar en él. Usa uno con un sistema completo, como Debian o AlmaLinux."),
    noaddress: () => t("Proxmox does not know its address. Is it on? Write it by hand below.", "Proxmox no sabe su dirección. ¿Está encendida? Escríbela tú aquí abajo."),
    cpu: () => t("That system needs a newer processor. Choose version 9, Debian or Ubuntu.", "Ese sistema necesita un procesador más nuevo. Elige la versión 9, Debian o Ubuntu."),
    image: () => t("That system could not be downloaded. Check the address and that Study Lab reaches the internet.", "No se ha podido descargar ese sistema. Revisa la dirección y que Study Lab salga a internet."),
    software: () => t("Something in the software is not valid. Check the names of the packages.", "Hay algo en el software que no vale. Revisa los nombres de los paquetes."),
    install: () => t("Installation failed. Check the package manager log on the machine.", "No se pudo instalar. Revisa el registro del gestor de paquetes en la máquina."),
    off: () => t("This server is set not to run anything on other machines (STUDY_ENABLE_CHECKS=0).", "Este servidor está configurado para no ejecutar nada en otras máquinas (STUDY_ENABLE_CHECKS=0)."),
    rival: () => t("Nginx and Apache want the same port. Choose one.", "Nginx y Apache quieren el mismo puerto. Elige uno."),
    noroot: () => t("Study Lab is not an administrator of that machine, so it cannot install anything.", "Study Lab no es administrador de esa máquina, así que no puede instalar nada."),
    nosystemd: () => t("That needs a virtual machine: this one has no services.", "Eso necesita una máquina virtual: esta no tiene servicios."),
    failed: () => t("Proxmox could not do it. The reason is in its list of tasks.", "Proxmox no ha podido hacerlo. El motivo está en su lista de tareas."),
    silent: () => t("The machine did not give an address in time. Check that your network has DHCP.", "La máquina no ha dado una dirección a tiempo. Comprueba que tu red tiene DHCP."),
    tools: () => t("The machine could not install its tools. Check that it reaches the internet, delete it and create it again.", "La máquina no ha podido instalar sus herramientas. Comprueba que sale a internet, bórrala y créala otra vez."),
    busy: () => t("It is busy with something else. Try again in a moment.", "Está ocupada con otra cosa. Inténtalo dentro de un momento."),
    retype: () => t("The saved password was for another identity or another user of this equipment. If you know why it changed, type it again.", "La contraseña guardada era para otra identidad u otro usuario de este equipo. Si sabes por qué ha cambiado, vuelve a escribirla."),
    store: () => t("The list of equipment on this server cannot be read, or written, so nothing was changed. Check the disk, or restore a copy.", "No se puede leer o guardar la lista de equipos de este servidor, así que no se ha cambiado nada. Revisa el disco o recupera una copia."),
    plain: () => t("That server does not encrypt the connection, and it is outside your network. The password was not sent. Use a VPN, or turn TLS on there.", "Ese servidor no cifra la conexión y está fuera de tu red. No se ha enviado la contraseña. Usa una VPN o activa TLS en él."),
    driver: () => t("The connector is missing on this server.", "Falta el conector en este servidor."),
    platform: () => t("That platform is not in the list.", "Esa plataforma no está en la lista."),
    query: () => t("That order is not allowed.", "Esa orden no está permitida."),
  };
  const why = e => WHY[e.message.replace(/^machine-/, "")]?.() || t("Check the connection and try again.", "Revisa la conexión y vuelve a intentarlo.");
  async function api(body, path = "/api/machines") {
    const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(240000) } : { cache: "no-store" });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw Object.assign(Error(j.error || `HTTP ${r.status}`), { status: r.status });
    return j;
  }
  async function load() {
    const gear = api(null, "/api/devices").then(g => g, e => ({ error: e.message }));
    const j = await api();
    const g = await gear;
    Object.assign(ui, { list: j.machines, key: j.key, command: j.command, bundled: j.bundled, plan: j.plan || [], cat: j.catalogue, platforms: j.platforms || [], guides: j.guides || {}, pve: j.proxmox ? { ...j.proxmox, isos: ["host", "port", "node"].every(k => j.proxmox[k] === ui.pve?.[k]) ? ui.pve?.isos : undefined } : null,
      devices: g.devices || [], gearCat: g.catalogue || null, gearOff: /^(?:machine-)?off$/.test(g.error || "") });
  }
  const statusNodes = new Map();
  function slot(key) {
    let x = statusNodes.get(key);
    if (!x) {
      x = el("p", "machine-note", "");
      x.dataset.keep = "st:" + key;
      x.setAttribute("role", "status");
      statusNodes.set(key, x);
    }
    return x;
  }
  function slotKeyFor(what) {
    if (!what) return "";
    if (/^(?:use|test|edit|reset|remove|inside|into):/.test(what)) return "m:" + what.split(":")[1];
    if (/^gear-(?:use|test|remove):/.test(what)) return "gear:" + what.split(":")[1];
    if (/^gear-(?:add|scan|recipe)$/.test(what)) return "gear-form";
    if (["look", "plan", "unplan", "scan", "add"].includes(what) || /^px-/.test(what)) return "add:" + ui.add;
    return "";
  }
  const provider = ctx.params?.get("provider");
  const fromAI = !ctx.id?.() && ["codex", "claude"].includes(provider);
  const back = machine => location.assign("?view=ai&provider=" + provider + (machine ? "&machine=" + encodeURIComponent(machine) : ""));
  const here = () => ctx.page() === "target";
  const paint = () => { if (here()) ctx.refresh(); };
  const scrollOptions = () => document.getElementById("machine-options")?.scrollIntoView({ block: "start" });
  // One thing at a time, with its message next to what was pressed.
  async function act(what, text, job, explain = why) {
    if (ui.busy) return;
    Object.assign(ui, { busy: what, note: text, bad: false });
    const sKey = slotKeyFor(what);
    ui.lastSlot = sKey;
    if (sKey.startsWith("m:")) ui.last = sKey.slice(2);
    const live = sKey && statusNodes.get(sKey);
    if (live?.isConnected) {
      // What another one said before is over. What Proxmox is making tells its own story.
      for (const [k, x] of statusNodes) {
        if (!x.isConnected) statusNodes.delete(k);
        else if (x !== live && !/^(?:pve|install):/.test(k)) { x.className = "machine-note"; x.textContent = ""; }
      }
      live.className = "machine-note working";
      live.textContent = text;
      for (const b of ctx.view.querySelectorAll(".machine-board button, .gear-desk button, #machine-add button, #look-again, #plan-add, #machine-scan, #machine-connect, #machine-password-connect, #gear-scan, #gear-recipe, #gear-connect")) {
        b.disabled = true;
      }
    } else {
      paint();
    }
    try { ui.note = await job() || ""; } catch (e) { ui.note = explain(e); ui.bad = true; }
    ui.busy = "";
    await Promise.all([load(), ctx.id?.() && hub.load()]).catch(() => {});
    paint();
    if (!here() || ui.bad) return;
    if (what === "px-address" || (what.startsWith("into:") && ui.lastSlot === "add:own")) scrollOptions();
    if (/^(use|inside):/.test(what)) live?.closest(".machine")?.scrollIntoView({ block: "start" });
  }
  const status = (where, key = "") => {
    const x = key ? slot(key) : el("p", "machine-note", "");
    const cls = "machine-note" + (where && ui.busy ? " working" : "") + (where && ui.bad ? " bad" : "");
    const text = where && ui.note ? ui.note : "";
    if (x.className !== cls) x.className = cls;
    if (x.textContent !== text) x.textContent = text;
    if (!key) x.setAttribute("role", "status");
    return x;
  };
  const inner = m => {
    const { kind, name, sudo } = m.inside, [space, pod, c] = name.split("/");
    return `ssh -t ${m.port === 22 ? "" : "-p " + m.port + " "}${m.user}@${m.host} ` + (sudo ? "sudo " : "") + (["kubectl", "oc", "k3s"].includes(kind) ? `${kind === "k3s" ? "k3s kubectl" : kind} exec -it -n ${space} ${pod} -c ${c} -- bash` : /docker|podman/.test(kind) ? `${kind} exec -it ${name} bash` : `${kind} exec ${name} -- bash`);
  };
  const enter = m => ({ lab: "docker compose exec -it -u study lab bash -l", vagrant: "cd vm\nvagrant ssh " + quote(m.name) })[m.source] || (m.inside ? inner(m) : "") || `ssh ${m.port === 22 ? "" : "-p " + m.port + " "}${m.user}@${m.host}`;

  // ---- machines on the learner's Proxmox ----
  const STEPS = {
    "": () => t("Starting…", "Empezando…"), download: () => t("Downloading the system…", "Descargando el sistema…"), make: () => t("Making the machine…", "Creando la máquina…"),
    install: () => t("Installing the system by itself. It takes 10 to 20 minutes…", "Instalando el sistema solo. Tarda entre 10 y 20 minutos…"), software: () => t("Installing", "Instalando"), start: () => t("Starting it…", "Encendiéndola…"),
    connect: () => t("Waiting for it to answer…", "Esperando a que responda…"), tools: () => t("Installing the tools…", "Instalando las herramientas…"), snapshot: () => t("Saving its clean state…", "Guardando su estado limpio…"),
    stop: () => t("Switching it off…", "Apagándola…"), clean: () => t("Going back to the clean state…", "Volviendo al estado limpio…"), delete: () => t("Deleting it…", "Borrándola…"),
  };
  const pveError = e => ({ changed: () => t("What answers is not what you connected. Its certificate may have been renewed. Nothing was touched.", "Lo que responde no es lo que conectaste. Puede que se haya renovado su certificado. No se ha tocado nada."), login: () => WHY.denied(), full: () => t("Delete the machines made here first.", "Borra antes las máquinas creadas desde aquí."),
    unreachable: () => t("Proxmox does not answer from the computer where Study Lab runs.", "Proxmox no responde desde el ordenador donde está Study Lab."), host: () => t("Write a name for the machine.", "Escribe un nombre para la máquina.") }[e] || (() => why(Error(e))))();
  let poll = 0;
  // Making a machine takes minutes: the server goes on by itself and this page only looks.
  function syncJobNode(vm) {
    const x = slot("pve:" + (vm || 0));
    const j = ui.pve?.job || {}, mine = j.state && !(j.machine && !j.vm) && (vm ? j.vm === vm : !j.vm || !ui.pve.vms?.some(v => v.id === j.vm));
    const running = mine && j.state === "running", bad = mine && j.state === "failed", refused = ui.pveNote && (vm || 0) === (ui.pveAbout || 0);
    const step = () => (STEPS[j.step] || STEPS[""])() + (j.item ? " " + j.item : "") + (j.step === "software" ? "…" : "");
    const cls = "machine-note" + (running ? " working" : (bad || refused) ? " bad" : "");
    const text = running ? step() : bad ? pveError(j.error) : refused ? ui.pveNote : "";
    if (x.className !== cls) x.className = cls;
    if (bad && j.detail) {
      const code = el("code", "wide-code", j.detail);
      x.replaceChildren(text, code);
    } else if (x.textContent !== text || x.children.length) {
      x.textContent = text;
    }
    return x;
  }
  function syncInstallNode(m) {
    const x = slot("install:" + m.id);
    const j = ui.pve?.job || {}, mine = j.machine === m.id && !j.vm;
    const cls = "machine-note" + (mine && j.state === "running" ? " working" : mine && j.state === "failed" ? " bad" : "");
    const text = mine ? j.state === "running" ? t("Installing ", "Instalando ") + (j.item || "") + "…" : j.state === "failed" ? pveError(j.error) : t("Installed.", "Instalado.") : "";
    if (x.className !== cls) x.className = cls;
    if (mine && j.state === "failed" && j.detail) {
      x.replaceChildren(text, el("code", "wide-code", j.detail));
    } else if (x.textContent !== text || x.children.length) {
      x.textContent = text;
    }
    return x;
  }
  function watchJob() {
    clearTimeout(poll);
    if (ui.pve?.job?.state !== "running") return;
    poll = setTimeout(async () => {
      if (!here()) return;
      const prevJob = ui.pve?.job;
      const prevVms = JSON.stringify((ui.pve?.vms || []).map(v => [v.id, v.state, v.ready]));
      const before = JSON.stringify(prevJob);
      await load().catch(() => {});
      const nextJob = ui.pve?.job;
      const nextVms = JSON.stringify((ui.pve?.vms || []).map(v => [v.id, v.state, v.ready]));
      if (nextJob?.state !== "running") {
        if (ctx.id()) await hub.load().catch(() => {});
        paint();
        return;
      }
      const sameTarget = nextJob.vm === prevJob?.vm && nextJob.machine === prevJob?.machine && prevVms === nextVms;
      if (sameTarget) {
        if (JSON.stringify(nextJob) !== before) {
          if (nextJob.machine && !nextJob.vm) {
            const m = ui.list.find(item => item.id === nextJob.machine);
            if (m) syncInstallNode(m);
          } else {
            const hasVm = nextJob.vm && ui.pve?.vms?.some(v => v.id === nextJob.vm);
            syncJobNode(hasVm ? nextJob.vm : 0);
          }
        }
        watchJob();
        return;
      }
      paint();
    }, 2500);
  }
  async function pve(body) {
    if (ui.busy) return;
    Object.assign(ui, { busy: "pve", pveNote: "", pveAbout: body.vm || 0 });
    try { ui.pve = { isos: /connect$/.test(body.action) ? undefined : ui.pve?.isos, ...await api(body, "/api/proxmox") }; } catch (e) { ui.pveNote = pveError(e.message); }
    ui.busy = "";
    if (body.action === "connect" && !ui.pveNote) ui.form.line = "";
    paint();
  }
  const pveBusy = () => !!ui.busy || ui.pve?.job?.state === "running";
  // State of the last job, next to the machine it is about.
  function jobNote(vm) {
    return syncJobNode(vm);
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
    info("Proxmox · " + ui.pve.node + " · " + v.id), v.manual && !pveBusy() ? byHand(v) : null, row(vmDelete(v)), jobNote(v.id));
  // An installer that asks: the learner answers in the console of Proxmox.
  function byHand(v) {
    const go = el("a", "btn", t("Open its console", "Abrir su consola"));
    Object.assign(go, { href: v.console, target: "_blank", rel: "noopener noreferrer" });
    return el("div", "stack", p(t("Install the system in its console. When it is ready, paste this in it and press Connect:", "Instala el sistema en su consola. Cuando esté listo, pega esto dentro y pulsa Conectar:")), copyBox(ui.command),
      info(t("If its address does not appear, install the package qemu-guest-agent in it. Windows and others without these commands can be used, but Study Lab does not check exercises there.", "Si no aparece su dirección, instala dentro el paquete qemu-guest-agent. Windows y otros sin estos comandos sirven para practicar, pero Study Lab no corrige ejercicios ahí.")),
      row(go, btn(t("Connect", "Conectar"), () => pve({ action: "start", vm: v.id }), true)));
  }

  // ---- what a machine will be: system, software and size ----
  const GROUP = { containers: () => t("Containers", "Contenedores"), web: () => t("Web", "Web"), data: () => t("Data", "Datos"), automation: () => t("Automation", "Automatización"), code: () => t("Programming", "Programación"),
    network: () => t("Network", "Red"), watch: () => t("Monitoring", "Monitorización"), apps: () => t("Applications", "Aplicaciones") };
  const blank = bare => ({ software: new Set(bare ? [] : hub.env()?.suggest || []), packages: "", image: "", port: "", own: "", system: "almalinux-10", memory: "", cores: "2", disk: "16", url: "" });
  const picks = {};
  const pickOf = k => picks[k] ||= blank();
  const nameOf = id => ui.cat.software.find(x => x.id === id)?.name || id;
  function labelled(text, x) {
    const l = el("label", "", text);
    l.htmlFor = x.id;
    return el("div", "create-field", l, x);
  }
  function text(f, key, id, label, holder, area) {
    const x = input(holder, f[key], !!area, { id, ...(area ? {} : { type: "text" }) });
    x.autocomplete = "off"; x.spellcheck = false; x.autocapitalize = "off";
    x.oninput = () => { f[key] = x.value; f.changed?.(); };
    return labelled(label, x);
  }
  function choose(f, label, options, key) {
    const x = select(label, options, f[key], v => { f[key] = v; paint(); });
    return el("div", "create-field", el("label", "", label), x);
  }
  const fold = (key, label, ...rest) => {
    const x = detail(label, ...rest);
    x.dataset.keep = "fold:" + key;
    x.dataset.stillSkipOpen = "1";
    x.open = ui.open.has(key);
    x.ontoggle = () => { ui.open[x.open ? "add" : "delete"](key); };
    return x;
  };
  function softwarePicker(key, services = true, have = []) {
    const f = pickOf(key), suggest = hub.env()?.suggest || [], able = ui.cat.software.filter(x => (services || !x.systemd) && !have.includes(x.id));
    const chip = x => {
      const b = el("button", "fchip" + (f.software.has(x.id) ? " on" : ""), x.name);
      b.type = "button";
      b.dataset.software = x.id;
      b.dataset.keep = "sw:" + key + ":" + x.id;
      b.setAttribute("aria-pressed", String(f.software.has(x.id)));
      b.onclick = () => { f.software[f.software.has(x.id) ? "delete" : "add"](x.id); if (x.rival) f.software.delete(x.rival); paint(); };
      return b;
    };
    const mine = able.filter(x => suggest.includes(x.id)), chosen = able.filter(x => f.software.has(x.id) && !suggest.includes(x.id));
    return el("div", "stack", mine.length ? el("div", "stack tight", info(t("This course uses:", "Este curso usa:")), el("div", "chip-row", mine.map(chip))) : null,
      chosen.length ? el("div", "chip-row", chosen.map(chip)) : null,
      fold(key + ":all", t("Choose software", "Elegir software") + " · " + able.length, ui.cat.groups.map(g => [g, able.filter(x => x.group === g)]).filter(([, rows]) => rows.length)
        .map(([g, rows]) => el("div", "stack tight", el("strong", "small", GROUP[g]?.() || g), el("div", "chip-row", rows.map(chip))))),
      fold(key + ":more", t("Something that is not in the list", "Algo que no está en la lista"),
        text(f, "packages", key + "-packages", t("Packages of the system", "Paquetes del sistema"), "htop jq"),
        services ? el("div", "create-grid", text(f, "image", key + "-image", t("Container image", "Imagen de contenedor"), "nginx:latest"), text(f, "port", key + "-port", t("Port to open it", "Puerto para abrirla"), "80")) : null,
        text(f, "own", key + "-own", t("Your own installation script. It runs as administrator.", "Tu propio script de instalación. Se ejecuta como administrador."), "curl -fsSL https://… | sh", true)));
  }
  const bodyOf = f => ({ software: [...f.software], packages: f.packages.trim(), image: f.image.trim(), port: +f.port || 0, own: f.own });
  const quote = x => /^[\w.:/+-]+$/.test(x) ? x : "'" + x.replace(/'/g, "'\\''") + "'";
  // The same order, for the terminal.
  function command(where, name, f) {
    const iso = f.system.startsWith("iso|") ? f.system.split("/").pop() : "", b = bodyOf(iso && !ui.pve?.isos?.find(x => "iso|" + x.id === f.system)?.alone ? blank(true) : f);
    return [b.own.trim() ? "cat script.sh | ./study" : "./study", where === "install" ? "install" : "create", quote(name || "lab1"), where === "vm" ? "--on vagrant" : "",
      where === "install" ? "" : iso ? "--iso " + quote(iso) : "--system " + quote(f.system === "url" ? f.url || "https://…" : f.system), b.software.length ? "--software " + b.software.join(",") : "", b.packages ? "--packages " + quote(b.packages) : "",
      b.image ? "--image " + quote(b.image) + (b.port ? " --port " + b.port : "") : "", where !== "install" && f.memory ? "--memory " + f.memory : "", where !== "install" && f.cores !== "2" ? "--cores " + f.cores : "",
      where === "proxmox" && f.disk !== "16" ? "--disk " + f.disk : "", b.own.trim() ? "--script -" : ""].filter(Boolean).join(" ");
  }
  function composer(where, extra) {
    const f = pickOf(where), pveHere = where === "proxmox", GB = n => t((n / 1024).toString(), (n / 1024).toString().replace(".", ",")) + " GB";
    f.name ??= "lab" + (ui.list.length + ui.plan.length + 1);
    const need = Math.max(1536, ...[...f.software].map(x => ui.cat.software.find(y => y.id === x)?.memory || 0));
    const systems = [...ui.cat.systems.filter(x => !pveHere || x.needs <= (ui.pve.cpu || 3)).map(x => [x.id, x.name]),
      ...(pveHere ? (ui.pve.isos || []).map(x => ["iso|" + x.id, t("Your ISO: ", "Tu ISO: ") + x.name]) : []), ...(pveHere ? [["url", t("Another image, by its address", "Otra imagen, por su dirección")]] : [])];
    const iso = f.system.startsWith("iso|") && ui.pve?.isos?.find(x => "iso|" + x.id === f.system);
    const line = el("div", "stack"), show = () => line.replaceChildren(copyBox(command(where, f.name.trim(), f)));
    f.changed = show;
    show();
    return [el("div", "create-grid", text(f, "name", where + "-name", t("Name", "Nombre"), "lab1"), choose(f, t("System", "Sistema"), systems, "system")),
      f.system === "url" ? text(f, "url", where + "-url", t("Address of a cloud image (qcow2)", "Dirección de una imagen cloud (qcow2)"), "https://…/system.qcow2") : null,
      iso ? info(iso.alone ? t("It installs by itself, without questions. It takes 10 to 20 minutes.", "Se instala solo, sin preguntas. Tarda entre 10 y 20 minutos.") : t("This installer asks questions: you answer them in the console of Proxmox and then you connect it.", "Este instalador hace preguntas: las respondes en la consola de Proxmox y luego la conectas.")) : null,
      iso && !iso.alone ? null : el("h4", "", t("Software", "Software")), iso && !iso.alone ? null : softwarePicker(where),
      el("div", "create-grid", choose(f, t("Memory", "Memoria"), [["", t("Recommended: ", "Recomendada: ") + GB(need)], ...[2048, 4096, 8192, 16384].map(n => [String(n), GB(n)])], "memory"),
        choose(f, t("Processors", "Procesadores"), ["1", "2", "4", "8"].map(n => [n, n]), "cores"), pveHere ? choose(f, t("Disk", "Disco"), ["16", "32", "64", "128"].map(n => [n, n + " GB"]), "disk") : null),
      // Read when it is sent: writing in a field does not paint the page again.
      ...extra(f, () => ({ ...(iso && !iso.alone ? {} : bodyOf(f)), name: f.name.trim(), system: iso ? iso.id : f.system === "url" ? f.url.trim() : f.system, memory: +f.memory || 0, cores: +f.cores, disk: +f.disk })),
      fold(where + ":line", t("The same from the terminal", "Lo mismo desde la terminal"), info(t("In the folder of Study Lab. In Windows, .\\study.cmd instead of ./study.", "En la carpeta de Study Lab. En Windows, .\\study.cmd en vez de ./study.")), line)];
  }
  // More software on a machine that is already connected.
  function installPanel(m, vm) {
    if (!m.seen || !m.caps.includes("root") || !ui.cat) return null;
    const key = "m-" + m.id, f = pickOf(key), j = ui.pve?.job || {}, mine = j.machine === m.id && !m.vm;
    f.keep ??= false;
    for (const x of ui.cat.software) if (x.systemd && !m.caps.includes("systemd") || m.software?.some(y => y.id === x.id)) f.software.delete(x.id);
    const line = el("div", "stack"), show = () => line.replaceChildren(copyBox(command("install", m.name, f)));
    f.changed = show;
    show();
    const keep = el("input", "");
    Object.assign(keep, { type: "checkbox", checked: f.keep, onchange: () => { f.keep = keep.checked; } });
    const note = syncInstallNode(m);
    return fold(key, t("Install software", "Instalar software"), softwarePicker(key, m.caps.includes("systemd"), (m.software || []).map(x => x.id)),
      vm ? el("label", "", keep, " " + t("Keep it when I go back to clean, together with everything done on it until now.", "Conservarlo al dejarla limpia, junto con todo lo que hayas hecho en ella hasta ahora.")) : null,
      m.source === "lab" ? info(t("This machine loses it when you go back to clean.", "Esta máquina lo pierde al dejarla limpia.")) : null,
      row(btn(t("Install", "Instalar"), () => { ui.open.delete(key + ":all"); pve({ ...bodyOf(f), action: "install", id: m.id, keep: f.keep }); }, true, { disabled: pveBusy() })), note,
      fold(key + ":line", t("The same from the terminal", "Lo mismo desde la terminal"), line));
  }
  // What was installed, with the address and the password of what is used from the browser.
  function installed(m) {
    const rows = m.software || [];
    if (!rows.length) return null;
    const NOTE = { new: t("the first visit creates your user", "la primera visita crea tu usuario"), secret: t("the first key is in: docker logs jenkins", "la primera clave está en: docker logs jenkins"), slow: t("it takes a few minutes to start", "tarda unos minutos en arrancar") };
    return el("div", "stack tight", el("div", "chip-row", rows.map(x => pill(x.name))), rows.filter(x => x.port && ![27017, 5000].includes(x.port)).map(x => {
      const a = el("a", "", x.name + " · " + m.host + ":" + x.port);
      Object.assign(a, { href: `http://${m.host.includes(":") ? "[" + m.host + "]" : m.host}:${x.port}`, target: "_blank", rel: "noopener noreferrer" });
      return el("div", "small", a, x.password ? el("span", "muted", " · " + x.user + " / ") : null, x.password ? el("code", "", x.password) : null, NOTE[x.note] ? el("span", "muted", " · " + NOTE[x.note]) : null);
    }));
  }
  // Entering in Proxmox: where it is, whether it is the right one, and what to use of it. The password is sent once.
  function platformError(e) {
    const code = e.message;
    if (code === "expired" || code === "changed") ui.px = null;
    if (ui.add === "proxmox") return pveError(code);
    const messages = {
      address: t("Check the server address and port.", "Revisa la dirección del servidor y el puerto."),
      wrong: t("Check the account and domain. For two-step sign-in, ask for a read-only API account or enter the VM address directly.", "Revisa el usuario y el dominio. Si usas doble factor, pide una cuenta de consulta o escribe directamente la dirección de la máquina."),
      denied: t("Ask for permission to list machines, or use the machine address directly.", "Pide permiso para ver la lista o usa directamente la dirección de la máquina."),
      failed: t("Check the platform and address. You can also enter the machine address directly.", "Revisa la plataforma y la dirección. También puedes escribir la dirección de la máquina."),
      changed: t("The identity changed. Check with the administrator before searching again.", "La identidad ha cambiado. Consúltalo con el administrador antes de volver a buscar."),
      unreachable: t("Check the address, port and access from Study Lab.", "Revisa la dirección, el puerto y el acceso desde Study Lab."),
    };
    return messages[code] || WHY[code]?.() || messages.failed;
  }
  const px = (what, text, job) => act("px-" + what, text, job, platformError);
  const pxSay = () => status(slotKeyFor(ui.busy) === "add:" + ui.add || ui.lastSlot === "add:" + ui.add, "add:" + ui.add);
  function leaveSession(f) {
    if (f?.in?.session) {
      api({ action: "leave", session: f.in.session }, "/api/proxmox").catch(() => {});
      f.in = null;
    }
  }
  function pxField(k, label, holder, more = {}) {
    const x = input(holder, ui.px[k] || "", false, { id: "px-" + k, type: more.type || "text" });
    Object.assign(x, { autocomplete: "off", spellcheck: false, autocapitalize: "off" });
    x.setAttribute("aria-label", label);
    x.oninput = () => { ui.px[k] = x.value;
      if (["user", "domain"].includes(k)) {
        ui.px.password = ui.px.code = "";
        for (const id of ["px-password", "px-code"]) {
          const field = document.getElementById(id);
          if (field) field.value = "";
        }
      }
      if (["host", "nova"].includes(k) && ui.px.found) { leaveSession(ui.px); Object.assign(ui.px, { found: null, in: null, password: "", ask: false, code: "" }); paint(); document.getElementById(x.id)?.focus(); } };
    if (more.enter) x.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); more.enter(); } };
    const l = el("label", "", label);
    l.htmlFor = x.id;
    return el("div", "create-field", l, x);
  }
  // What there is in another place, with a search box when the list is long.
  function roster(rows, what, use) {
    if (!rows.length) return [info(t("There is none.", "No hay ninguna."))];
    const list = el("div", "stack tight roster");
    const find = input(t("Search by name or address", "Busca por nombre o dirección"), "", false, { id: "roster-" + what, type: "search" });
    const matches = el("small", "muted");
    matches.setAttribute("role", "status");
    const more = btn(t("Show more", "Ver más"), () => render(limit + 40));
    let limit;
    function render(n) {
      limit = n;
      const q = find.value.trim().toLowerCase();
      const visible = rows.filter(v => [v.name, v.about, v.id, ...v.ips || []].join(" ").toLowerCase().includes(q));
      matches.textContent = visible.length ? Math.min(n, visible.length) + t(" of ", " de ") + visible.length : t("No matches. Try another name.", "Sin resultados. Prueba otro nombre.");
      more.hidden = visible.length <= n;
      list.replaceChildren(...visible.slice(0, n).map((v, i) => {
        const b = btn(t("Use this one", "Usar esta"), () => use(v), false, { disabled: !!ui.busy || !v.on });
        b.dataset.other = v.id ?? i;
        b.setAttribute("aria-label", t("Use ", "Usar ") + v.name);
        return el("div", "row", el("span", "grow", el("strong", "", v.name), v.about ? " · " + v.about : "",
          v.on ? "" : t(" · Off. Start it there first.", " · Apagada. Enciéndela allí primero.")), b);
      }));
    }
    find.oninput = () => render(40);
    render(40);
    return rows.length < 9 ? [list] : [find, matches, list, more];
  }
  const toOwn = (host, name, sorry, ips = []) => {
    Object.assign(ui, { add: "own", found: null, lastSlot: "add:own", form: { host, ips, port: "22", name } });
    return sorry || t("Check the address and press «Find it».", "Revisa la dirección y pulsa «Buscarla».");
  };
  function keyBox(prefix, submit) {
    const file = input(t("Private key", "Clave privada"), "", false, { id: prefix + "-key", type: "file" });
    const phrase = input(t("Passphrase (optional)", "Frase de la clave (opcional)"), "", false, { id: prefix + "-phrase", type: "password", autocomplete: "off" });
    file.hidden = true;
    const chooseFile = btn(t("Choose key file", "Elegir fichero de clave"), () => file.click());
    file.onchange = () => { chooseFile.textContent = file.files[0]?.name || t("Choose key file", "Elegir fichero de clave"); };
    return detail(t("With my private key", "Con mi clave privada"),
      info(t("Use a trusted installation over HTTPS or localhost. The server uses this file in memory once.", "Usa una instalación de confianza por HTTPS o en localhost. El servidor usa el fichero una vez en memoria.")),
      file, row(chooseFile, info("OpenSSH / PEM")), labelled(phrase.placeholder, phrase),
      row(btn(t("Confirm identity and use key", "Confirmar identidad y usar clave"), () => {
        const key = file.files[0], pass = phrase.value;
        if (!key) return file.click();
        file.value = phrase.value = "";
        submit(async () => {
          if (key.size > 32768 || !key.size) throw Error("private");
          return { private: await key.text(), phrase: pass };
        });
      }, false, { id: prefix + "-key-connect", disabled: !!ui.busy })));
  }
  function platformForm() {
    const rows = ui.platforms, f = ui.px?.platform ? ui.px : (ui.px = { platform: rows[0].id }), one = rows.find(x => x.id === f.platform), off = !!ui.busy;
    const hyper = f.platform === "hyperv", stack = f.platform === "openstack";
    const ask = (action, more) => api({ action, platform: f.platform, ...more }, "/api/hosts");
    const find = () => px("find", t("Looking…", "Buscando…"), async () => {
      const host = f.host, nova = f.nova;
      const found = await ask("find", { host: (host || "").trim(), nova: nova?.trim() });
      if (host === f.host && nova === f.nova) Object.assign(f, { found, in: null, password: "" });
    });
    const enterIn = read => px("enter", t("Reading the list…", "Leyendo la lista…"), async () => {
      const where = f.found, user = (f.user || one.user).trim(), password = f.password;
      f.password = "";
      const result = await ask("enter", { ...where, user, project: f.project?.trim(), domain: f.domain?.trim(), ...read ? await read() : { password } });
      if (where === f.found) f.in = result;
    });
    const pick = select(t("Platform", "Plataforma"), rows.map(x => [x.id, x.name]), f.platform, v => { ui.px = { platform: v }; ui.note = ""; paint(); }, { id: "px-platform", disabled: off });
    return box(el("h3", "", t("1. Where is it?", "1. ¿Dónde está?")),
      el("div", "create-grid", labelled(t("Platform", "Plataforma"), pick),
        pxField("host", stack ? "Keystone" : t("Address", "Dirección"), hyper ? "192.0.2.5:22" : stack ? "https://cloud.example:5000/v3" : "https://192.0.2.5:" + one.port, { enter: find }),
        stack ? pxField("nova", "Nova", "https://cloud.example:8774/v2.1", { enter: find }) : null),
      stack ? info(t("Copy both HTTPS endpoints from Horizon → API Access. Include the port and path. Use a project in your domain.", "Copia las dos direcciones HTTPS en Horizon → Acceso a la API. Incluye puerto y ruta. Usa un proyecto de tu dominio.")) : null,
      hyper ? detail(t("Enable SSH in Windows", "Activar SSH en Windows"),
        info(t("In PowerShell as administrator, run the missing steps. Check that the OpenSSH-Server-In-TCP rule allows Study Lab. Use a member of Hyper-V Administrators.", "En PowerShell como administrador, ejecuta los pasos que falten. Comprueba que la regla OpenSSH-Server-In-TCP permite el acceso desde Study Lab. Usa una cuenta del grupo Administradores de Hyper-V.")),
        copyBox("Add-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0\nStart-Service sshd\nSet-Service sshd -StartupType Automatic\nGet-NetFirewallRule -Name OpenSSH-Server-In-TCP")) : null,
      row(btn(t("Find it", "Buscarlo"), find, !f.found, { id: "px-find", disabled: off })),
      f.found && !f.in ? [el("h3", "", t("2. Check the identity", "2. Comprueba la identidad")),
        hyper ? [info(t("Compare with the SSH host key in PowerShell.", "Compara la huella de SSH en PowerShell.")), copyBox("ssh-keygen -lf C:\\ProgramData\\ssh\\ssh_host_" + (f.found.hostkey.startsWith("ecdsa") ? "ecdsa" : f.found.hostkey.split(" ")[0].slice(4)) + "_key.pub")] :
          info(t("Compare SHA-256 with the certificate shown by your browser or administrator.", "Compara la huella SHA-256 con la del certificado que te muestra el navegador o tu administrador.")),
        stack ? el("strong", "", "Keystone") : null, el("code", "wide-code", f.found.fingerprint),
        stack ? [el("strong", "", "Nova"), el("code", "wide-code", f.found.compute.fingerprint)] : null,
        el("h3", "", t("3. Enter once", "3. Entra una vez")), info(t("Study Lab only reads the list and forgets the password.", "Study Lab solo consulta la lista y olvida la contraseña.")),
        el("div", "create-grid", pxField("user", t("User", "Usuario"), hyper ? "DOMAIN\\user" : one.user), pxField("password", t("Password", "Contraseña"), "", { type: "password", enter: () => enterIn() }),
          stack ? [pxField("project", t("Project", "Proyecto"), ""), pxField("domain", t("Domain", "Dominio"), "Default")] : null),
        row(btn(t("Confirm and sign in", "Confirmar y entrar"), () => enterIn(), true, { id: "px-enter", disabled: off })),
        hyper ? keyBox("px", enterIn) : null] : null,
      f.in ? [el("h3", "", t("Which machine?", "¿Qué máquina quieres usar?")), ...roster(f.in.others, "platform", v => px("address", "", async () => toOwn(v.ips[0] || "", v.name, v.ips.length ? "" : t("No address reported. Run hostname -I inside the VM and enter its address.", "Sin dirección. Ejecuta hostname -I en la máquina y escribe su dirección."), v.ips))),
        info(t("Choose a Linux machine with SSH.", "Elige un Linux con SSH."))] : null, pxSay());
  }
  // Where each place shows the address, and with which user its systems come.
  const places = () => {
    const tips = {
      virtualbox: [t("Choose Bridged Adapter, then run in the guest", "Elige Adaptador puente y ejecuta dentro del invitado"), "hostname -I"],
      workstation: [t("Connect the Linux host and list running machines with VMware Tools, or run this in the guest.", "Conecta el equipo Linux para listar las máquinas encendidas con VMware Tools o ejecuta esto dentro del invitado."), "hostname -I"],
      kvm: [t("Connect the server, then choose «See what is inside», or run this on the server.", "Conecta el servidor y pulsa «Ver lo que tiene dentro» o ejecuta esto en el servidor."), "virsh domifaddr NAME"],
      wsl: [t("On Ubuntu in WSL, enable SSH. Use the address reachable from Study Lab and your Linux user.", "En Ubuntu dentro de WSL, activa SSH. Usa la dirección accesible desde Study Lab y tu usuario Linux."), "sudo apt install openssh-server\nsudo service ssh start\nhostname -I"],
      multipass: [t("Copy the IPv4 address. Use multipass shell NAME to paste the command from step 3.", "Copia la IPv4. Entra con multipass shell NOMBRE y pega la orden del paso 3."), "multipass list"],
      utm: [t("In Network, select Bridged. Start Linux and run", "En Red elige Puente. Arranca Linux y ejecuta"), "hostname -I"],
      orb: [t("Open the Linux machine in OrbStack, enable OpenSSH inside it and use its own address.", "Abre la máquina Linux en OrbStack, activa OpenSSH dentro y usa su dirección."), "hostname -I"],
      docker: [t("Connect the host. Choose «See what is inside» and select the container.", "Conecta el equipo que los aloja. Pulsa «Ver lo que tiene dentro» y elige el contenedor.")],
      kubernetes: [t("Connect a host where kubectl, oc or k3s kubectl works. Choose «See what is inside».", "Conecta un equipo con kubectl, oc o k3s kubectl configurado. Pulsa «Ver lo que tiene dentro».")],
      aws: [t("EC2 → Instances → Public IPv4. Use ec2-user on Amazon Linux, ubuntu on Ubuntu or admin on Debian.", "EC2 → Instancias → IPv4 pública. Usa ec2-user en Amazon Linux, ubuntu en Ubuntu o admin en Debian.")],
      azure: [t("Virtual machines → Overview → Public IP. Use the administrator name you chose at creation.", "Máquinas virtuales → Información general → IP pública. Usa el nombre de administrador que elegiste al crearla.")],
      google: [t("Compute Engine → VM instances → External IP. Open SSH in the console and run whoami to see your user.", "Compute Engine → Instancias de VM → IP externa. Abre SSH en la consola y ejecuta whoami para ver tu usuario.")],
      hetzner: [t("Servers → Networking → Public IP. Usually root.", "Servidores → Redes → IP pública. Suele ser root.")],
      digital: [t("Droplets → Public IPv4. Use root or the account created for that image.", "Droplets → IPv4 pública. Usa root o la cuenta creada para esa imagen.")],
      oracle: [t("Compute → Instances → Public IP. Use opc for Oracle Linux, ubuntu for Ubuntu.", "Compute → Instancias → IP pública. Usa opc en Oracle Linux y ubuntu en Ubuntu.")],
      ovh: [t("VPS → IP. Use the image account, often debian or ubuntu.", "VPS → IP. Usa la cuenta de la imagen, normalmente debian o ubuntu.")],
      other: [t("Any Linux with SSH. Run this in the machine to see the addresses.", "Sirve cualquier Linux con SSH. Para ver las direcciones, ejecuta esto en la máquina."), "hostname -I"],
    };
    return Object.entries(ui.guides).map(([id, name]) => [id, name || t("Other Linux", "Otro Linux"), () => tips[id]?.[0], tips[id]?.[1]]);
  };
  function placeHelp() {
    const f = ui.form, one = places().find(x => x[0] === f.place);
    return fold("own:place", t("How do I find its address and its user?", "¿Cómo sé su dirección y su usuario?"),
      select(t("Where it is", "Dónde está"), [["", t("Choose where it is", "Elige dónde está")], ...places().map(x => [x[0], x[1]])], f.place || "", v => { f.place = v; paint(); }, { id: "own-place" }),
      one ? [p(one[2]()), ["aws", "azure", "google", "hetzner", "digital", "oracle", "ovh"].includes(one[0]) ? info(t("Allow TCP 22 only from Study Lab in the cloud firewall. Use your private key in step 3.", "Permite el puerto TCP 22 solo desde Study Lab en el cortafuegos de la nube. Usa tu clave privada en el paso 3.")) : null, one[3] ? copyBox(one[3]) : null] : null);
  }
  const kindName = k => ({ oc: "OpenShift", k3s: "k3s", docker: "Docker", podman: "Podman", incus: "Incus", lxc: "LXD", pct: "LXC", kubectl: "Kubernetes", vm: t("Virtual machine", "Máquina virtual") })[k];
  function insidePanel(m) {
    const got = ui.inside?.[m.id];
    if (!got) return null;
    return el("div", "stack", el("h4", "", t("What is inside", "Lo que tiene dentro")),
      ...(got.length ? roster(got.map((x, i) => ({ ...x, id: i, about: [kindName(x.kind), x.sudo ? "sudo" : "", x.about].filter(Boolean).join(" · ") })), "in-" + m.id, v => act("into:" + m.id, t("Connecting…", "Conectando…"), async () => {
        if (v.kind === "vm") { delete ui.inside[m.id]; return toOwn(v.host, v.name, v.host ? "" : t("Run hostname -I on the guest.", "Ejecuta hostname -I en la máquina."), v.ips); }
        await api({ action: "enter", id: m.id, kind: v.kind, name: v.name, sudo: !!v.sudo, cluster: v.cluster || "" });
        delete ui.inside[m.id];
        return t("Connected. It is in the list.", "Conectado. Ya está en la lista.");
      })) : [info(t("No containers or virtual machines were found, or this user cannot see them.", "No se han encontrado contenedores ni máquinas virtuales, o este usuario no puede verlos."))]));
  }
  function proxmoxEntry(looking) {
    if (ui.px?.platform) ui.px = null;
    const f = ui.px ||= { host: ui.pve?.host ? ui.pve.host + ":" + ui.pve.port : "" }, off = !!ui.busy;
    const find = () => px("find", t("Looking…", "Buscando…"), async () => {
      leaveSession(f);
      const host = f.host, found = await api({ action: "find", host: (host || "").trim() }, "/api/proxmox");
      if (host === f.host) Object.assign(f, { found, in: null, password: "", code: "" });
    });
    const enterIn = () => px("enter", t("Entering…", "Entrando…"), async () => {
      try {
        const where = f.found, result = await api({ action: "enter", ...where, user: (f.user || "").trim(), password: f.password || "", code: f.code || "" }, "/api/proxmox");
        if (where !== f.found || f !== ui.px) {
          await api({ action: "leave", session: result.session }, "/api/proxmox");
          return;
        }
        f.in = result;
      } catch (e) {
        f.code = "";
        if (/^(bad)?code$/.test(e.message)) f.ask = true; else f.password = "";
        throw e;
      }
      Object.assign(f, { password: "", code: "", ask: false, node: f.in.nodes[0]?.name });
    });
    const out = [el("h3", "", t("1. Where is it?", "1. ¿Dónde está?")), pxField("host", t("Address of your Proxmox", "Dirección de tu Proxmox"), "https://192.0.2.5:8006", { enter: find }),
      f.found ? null : info(t("The one you write in the browser to open it.", "La que escribes en el navegador para abrirlo.")),
      row(btn(t("Find it", "Buscarlo"), find, !f.found, { id: "px-find", disabled: off }))];
    if (f.found && !f.in) out.push(el("h3", "", t("2. Is it this one?", "2. ¿Es este?")), info(t("Compare it in Proxmox: your server → System → Certificates → Fingerprint.", "Compáralo en Proxmox: tu servidor → Sistema → Certificados → Huella.")), el("code", "wide-code", f.found.fingerprint),
      el("h3", "", t("3. Enter once", "3. Entra una vez")), info(t("You only need administrator rights to prepare Proxmox. To choose a machine, sign in with read access.", "Solo necesitas ser administrador para preparar Proxmox. Para elegir una máquina, entra con permiso de lectura.")),
      el("div", "create-grid", pxField("user", t("User", "Usuario"), "root@pam"), pxField("password", t("Password", "Contraseña"), "", { type: "password", enter: enterIn }), f.ask ? pxField("code", t("Code of your app", "Código de tu aplicación"), "123456", { enter: enterIn }) : null),
      detail(t("I use an API token", "Uso un token de API"), info(t("Write its identifier as the user, like root@pam!study, and its secret as the password. To select a machine use read access. Preparing Proxmox requires administration rights.", "Escribe su identificador como usuario, por ejemplo root@pam!study, y su secreto como contraseña. Para elegir una máquina usa acceso de lectura. Preparar Proxmox requiere permisos de administración."))),
      row(btn(t("It is this one. Enter", "Es este. Entrar"), enterIn, true, { id: "px-enter", disabled: off })));
    if (f.in) {
      const node = f.in.nodes.find(n => n.name === f.node) || f.in.nodes[0];
      const pick = (k, label, options) => { if (!options.some(o => o[0] === f[k])) f[k] = options[0]?.[0]; const l = el("label", "", label); l.htmlFor = "px-" + k; return el("div", "create-field", l, select(label, options, f[k], v => { f[k] = v; if (k === "node") paint(); }, { id: "px-" + k })); };
      const others = f.in.others, use = v => px("address", t("Asking for its address…", "Preguntando su dirección…"), async () => {
        let got = { host: "", name: v.name }, sorry = "";
        try { got = await api({ action: "address", session: f.in.session, vm: v.id }, "/api/proxmox"); } catch (e) { if (!["noaddress", "denied"].includes(e.message)) throw e;
          sorry = e.message === "denied"
            ? t("Proxmox denied access to network information. Ask for read access to this guest or enter the SSH address above.", "Proxmox denegó la consulta de red. Solicita acceso de lectura a esta máquina o escribe arriba la dirección SSH.")
            : !v.on ? t("The machine appears to be off. Check its state and try again.", "La máquina parece apagada. Comprueba su estado y vuelve a intentarlo.")
            : v.kind === "qemu" ? t("No IP returned. Check that QEMU Guest Agent is enabled and running, or enter the SSH address above.", "Sin IP disponible. Comprueba que QEMU Guest Agent está habilitado y en ejecución o escribe arriba la dirección SSH.")
            : t("No IP returned. Check the container network or enter its SSH address above.", "Sin IP disponible. Comprueba la red del contenedor o escribe arriba su dirección SSH.");
         }
        return toOwn(got.host, got.name, sorry, got.ips);
      });
      if (!looking) out.push(node ? el("h3", "", t("4. Let Study Lab make machines there", "4. Deja que Study Lab cree máquinas ahí")) : p(t("No server is on.", "Ningún servidor está encendido.")),
        ...(node ? [el("div", "create-grid", f.in.nodes.length > 1 ? pick("node", t("Server", "Servidor"), f.in.nodes.map(n => [n.name, n.name])) : null,
          pick("storage", t("Disk for the machines", "Disco para las máquinas"), node.storages.map(x => [x.name, x.name + " · " + Math.round(x.free / 1e9) + t(" GB free", " GB libres")])),
          pick("bridge", t("Network", "Red"), node.bridges.map(x => [x, x])), pxField("vlan", t("VLAN (optional)", "VLAN (opcional)"), "")),
        info(t("It creates a user that can only touch the machines of Study Lab, and a folder for the images. Yours stay as they are.", "Crea un usuario que solo puede tocar las máquinas de Study Lab y una carpeta para las imágenes. Las tuyas se quedan como están.")),
        row(btn(t("Prepare and connect", "Preparar y conectar"), () => px("setup", t("Preparing Proxmox…", "Preparando Proxmox…"), async () => {
          await api({ action: "setup", session: f.in.session, node: node.name, storage: f.storage, bridge: f.bridge, vlan: +(f.vlan || 0) }, "/api/proxmox");
          ui.px = null; ui.pveAgain = ""; ui.pve = null;
          return t("Connected. Now create your first machine.", "Conectado. Ahora crea tu primera máquina.");
        }), true, { id: "px-setup", disabled: off || !node.storages.length || !node.bridges.length }))] : []));
      out.push(el("h3", "", looking ? t("4. Which one?", "4. ¿Cuál?") : t("Or use one you already have there", "O usa una que ya tienes ahí")),
        ...roster(others.map(v => ({ ...v, about: String(v.id) })), "proxmox", use), others.length ? info(t("Study Lab only reads its address. It must be a Linux with SSH.", "Study Lab solo lee su dirección. Tiene que ser un Linux con SSH.")) : null);
    }
    return out;
  }
  function proxmoxForm() {
    const f = ui.form, x = ui.pve;
    if (!x?.connected || ui.pveAgain) {
      const looking = ui.pveAgain === "look";
      const line = input(t("Paste the line here", "Pega aquí la línea"), f.line || "", true, { id: "pve-line" });
      line.autocomplete = "off"; line.spellcheck = false;
      line.oninput = () => { f.line = line.value; };
      return box(...proxmoxEntry(looking), pxSay(),
        looking ? null : fold("proxmox:line", t("I prefer not to write the password here", "Prefiero no escribir aquí la contraseña"), p(t("Copy the file vm/proxmox.sh to your Proxmox and run it there as root, once:", "Copia el fichero vm/proxmox.sh a tu Proxmox y ejecútalo allí como root, una sola vez:")), copyBox("bash proxmox.sh"),
          info(t("It does the same: it makes no machine and prepares a limited user. At the end it prints one line.", "Hace lo mismo: no crea ninguna máquina y prepara un usuario limitado. Al final escribe una línea.")),
          line, row(btn(t("Connect Proxmox", "Conectar Proxmox"), () => pve({ action: "connect", line: f.line || "" }).then(() => { if (!ui.pveNote) { ui.pveAgain = ""; ui.px = null; paint(); } }), false, { id: "pve-connect", disabled: !!ui.busy })), jobNote(0)),
        x?.connected ? row(btn(t("Cancel", "Cancelar"), () => { leaveSession(ui.px); Object.assign(ui, { pveAgain: "", px: null, note: "", lastSlot: "" }); paint(); }, false, { disabled: !!ui.busy })) : null);
    }
    const again = why => btn(why === "look" ? t("Use one I already have there", "Usar una que ya tengo ahí") : t("Connect again", "Conectar otra vez"), () => { Object.assign(ui, { pveAgain: why, px: null, note: "", lastSlot: "" }); paint(); }, why !== "look", { id: "px-" + why, disabled: pveBusy() });
    if (x.isos === undefined && !x.error) { x.isos = []; api({ action: "isos" }, "/api/proxmox").then(j => { if (x !== ui.pve && ["host", "port", "node"].some(k => x[k] !== ui.pve?.[k])) return; ui.pve.isos = j.isos; if (j.isos.length) paint(); }, () => { x.isos = undefined; }); }
    if (/^(line|changed|login|denied)$/.test(x.error)) return box(el("h3", "", WAYS[2][1]()), p(x.error === "line" ? t("This connection is from an old version.", "Esta conexión es de una versión antigua.") : pveError(x.error)), row(again("again")));
    return box(row(again("look")), el("h3", "", t("New virtual machine", "Máquina virtual nueva")), pxSay(), x.error ? el("p", "machine-note bad", pveError(x.error)) : null,
      ...composer("proxmox", (f, body) => [info(t("With a second empty disk of 5 GB. It takes from one to several minutes and you can close this page.", "Con un segundo disco vacío de 5 GB. Tarda entre uno y varios minutos y puedes cerrar esta página.")),
        row(btn(t("Create it", "Crearla"), () => { pve({ ...body(), action: "create" }).then(() => { if (!ui.pveNote) { delete f.name; paint(); } }); }, true, { id: "pve-create", disabled: pveBusy() || x.vms.length >= x.max }),
          x.vms.length ? null : btn(t("Disconnect Proxmox", "Desconectar Proxmox"), () => pve({ action: "disconnect" }), false, { disabled: pveBusy() })), jobNote(0)]));
  }

  function editPanel(f) {
    const password = input("", "", false, { id: "edit-password", type: "password", autocomplete: "off" });
    f.changed = () => {
      password.value = "";
      const file = document.getElementById("edit-key");
      if (file) { file.value = document.getElementById("edit-phrase").value = ""; file.onchange(); }
    };
    const field = (key, label) => text(f, key, "edit-" + key, label, label);
    const save = read => {
      const body = { action: "edit", id: f.previous.id, previous: f.previous, name: f.name.trim(),
        host: f.host.trim(), port: Number(f.port), user: f.user.trim() };
      const secret = password.value, { user: before, caps } = f.previous, had = !!caps?.includes("root");
      password.value = "";
      act("edit:" + body.id, t("Testing SSH…", "Probando SSH…"), async () => {
        const saved = (await api({ ...body, ...(read ? await read() : secret ? { password: secret } : {}) })).machine;
        delete ui.inside?.[body.id];
        ui.edit = null;
        if (had && saved && !saved.caps?.includes("root")) return t(`Connection saved, but ${saved.user} cannot use sudo without a password. Exercises about users, services or disks cannot be checked. To get them back, edit the connection and use the previous user, ${before}.`, `Conexión guardada, pero ${saved.user} no puede usar sudo sin contraseña. No se podrán comprobar los ejercicios de usuarios, servicios o discos. Para recuperarlos, edita la conexión y vuelve al usuario anterior, ${before}.`);
        return t("Connection saved.", "Conexión guardada.");
      });
    };
    return box(el("h3", "", t("Edit connection", "Editar conexión")),
      info(t("Changes apply to all courses using this machine. SSH must match its saved identity.", "Los cambios afectan a todos los cursos que usan esta máquina. La huella SSH debe coincidir con la guardada.")),
      el("div", "create-grid", field("name", t("Name", "Nombre")), field("host", t("IP or DNS name", "IP o nombre DNS")),
        field("port", t("SSH port", "Puerto SSH")), field("user", t("SSH user", "Usuario SSH"))),
      info(t("Leave blank to try the current key. A password or private key installs the app key once.", "Deja la contraseña en blanco para probar la clave actual. Con contraseña o clave privada se instala la clave de la app una vez.")),
      labelled(t("Password (optional)", "Contraseña (opcional)"), password), keyBox("edit", save),
      row(btn(t("Test and save", "Probar y guardar"), () => save(), true, { disabled: !!ui.busy, id: "edit-save" }),
        btn(t("Cancel", "Cancelar"), () => { ui.edit = null; ui.note = ""; paint(); }, false, { disabled: !!ui.busy })));
  }

  function machineCard(m) {
    const vm = m.vm && ui.pve?.vms?.find(v => v.id === m.vm);
    const on = !vm || vm.state === "running" || !vm.state;
    const env = hub.env(), used = env?.machine?.id === m.id, mine = ui.busy.endsWith(":" + m.id), off = !!ui.busy;
    const use = () => act("use:" + m.id, t("Saving…", "Guardando…"), async () => { await hub.api({ action: "configure", previous: env.config, config: { mode: "machine", machine: m.id, caps: [], ...(env.config.devices && { devices: env.config.devices }) } }); });
    const card = box(el("div", "row", el("h3", "grow", named(m)), pill(vm?.state === "stopped" ? t("Switched off", "Apagada") : m.seen ? used ? t("In use", "En uso") : t("Connected", "Conectada") : t("Not connected", "Sin conectar"), m.seen && vm?.state !== "stopped" ? "ok" : "warn")),
      info([m.inside ? kindName(m.inside.kind) : "", m.os, m.user + "@" + m.host + (m.port === 22 ? "" : ":" + m.port)].filter(Boolean).join(" · ")),
      shownCaps(m.caps),
      installed(m),
      m.seen && !m.caps.includes("root") ? info(t("Without administrator rights: exercises about users, services or disks stay on paper.", "Sin permisos de administrador: los ejercicios de usuarios, servicios o discos se quedan en papel.")) : null,
      row(fromAI && m.seen && on ? btn(t("Use it in Your AI", "Usarlo en Tu IA"), () => back(m.id), true, { disabled: off }) : null,
        env && m.seen && !used && on ? btn(t("Use it in this course", "Usarla en este curso"), use, true, { disabled: off }) : null,
        on ? btn(t("Test", "Probar"), () => act("test:" + m.id, t("Connecting…", "Conectando…"), async () => { await api({ action: "test", id: m.id }); return t("It works.", "Funciona."); }), !m.seen, { disabled: off }) : null,
        btn(t("Edit", "Editar"), () => {
          ui.edit = { previous: m, name: m.name, host: m.host, port: String(m.port), user: m.user };
          ui.note = "";
          paint();
          const field = document.getElementById("edit-name");
          field?.focus({ preventScroll: true });
          field?.closest(".card")?.scrollIntoView({ block: "start" });
        }, false, { disabled: off }),
        !vm ? btn(t("Remove from the list", "Quitar de la lista"), () => {
          if (confirm(named(m) + " · " + m.user + "@" + m.host + "\n" + t("Remove this connection from all courses? The VM and its disks will be kept.", "¿Quitar esta conexión de todos los cursos? Se conservarán la VM y sus discos.")))
            act("remove:" + m.id, "", async () => {
              await api({ action: "remove", id: m.id });
              if (ui.edit?.previous.id === m.id) ui.edit = null;
            });
        }, false, { disabled: off }) : null,
        !m.inside && m.seen && on ? btn(t("See what is inside", "Ver lo que tiene dentro"), () => act("inside:" + m.id, t("Looking…", "Mirando…"), async () => { const j = await api({ action: "inside", id: m.id }); (ui.inside ||= {})[m.id] = j.inside; return ""; }), false, { disabled: off }) : null,
        ...(vm ? vmButtons(vm) : []),
        m.reset && !m.vm ? btn(t("Back to clean", "Dejar limpia"), () => {
          if (confirm(t("Everything you did on this machine will be deleted. Continue?", "Se borrará todo lo que has hecho en esta máquina. ¿Seguir?")))
            act("reset:" + m.id, t("Cleaning…", "Limpiando…"), async () => { await api({ action: "reset", id: m.id, confirm: m.id }); return t("Clean and ready.", "Limpia y lista."); });
        }, false, { disabled: off }) : null),
      ui.edit?.previous.id === m.id ? editPanel(ui.edit) : null,
      status(mine || ui.last === m.id, "m:" + m.id), vm ? jobNote(vm.id) : null,
      insidePanel(m),
      m.inside && !m.caps.includes("systemd") ? info(t("It is a container: good for files, users, packages and programs. For services, disks or SELinux you need a virtual machine.", "Es un contenedor: sirve para ficheros, usuarios, paquetes y programas. Para servicios, discos o SELinux hace falta una máquina virtual.")) : null,
      installPanel(m, vm),
      detail(t("How to enter", "Cómo entrar"), info(t("Run this in a terminal of your computer, in the folder of Study Lab.", "Ejecútalo en un terminal de tu ordenador, en la carpeta de Study Lab.")), copyBox(enter(m)),
        info(t("Identity: ", "Identidad: ") + m.fingerprint),
        vm ? vmDelete(vm) : null));
    if (mine) ui.last = m.id;
    card.classList.add("machine");
    card.dataset.machine = m.id;
    return card;
  }

  const WAYS = [
    ["lab", () => t("The one from Study Lab", "La de Study Lab"), () => t("A disposable Linux next to the app. One command and it connects by itself.", "Un Linux desechable junto a la app. Una orden y se conecta sola.")],
    ["vm", () => t("A new one on this computer", "Una nueva en este ordenador"), () => t("With VirtualBox, VMware, Parallels or libvirt.", "Con VirtualBox, VMware, Parallels o libvirt.")],
    ["proxmox", () => t("On my Proxmox", "En mi Proxmox"), () => t("Create a new one, or use one you already have there.", "Crea una nueva o usa una que ya tengas ahí.")],
    ["platform", () => t("Virtualisation platform", "Plataforma de virtualización"), () => t("VMware, Nutanix, XenServer, oVirt, Hyper-V, OpenStack.", "VMware, Nutanix, XenServer, oVirt, Hyper-V, OpenStack.")],
    ["own", () => t("Any other machine", "Cualquier otra máquina"), () => t("Cloud, a mini PC, WSL… Any Linux with SSH.", "Nube, un mini PC, WSL… Cualquier Linux con SSH.")],
    ["inside", () => t("Machines on another host", "Máquinas en otro equipo"), () => t("Docker, Podman, LXC, Incus, Kubernetes, OpenShift, KVM, VirtualBox, VMware.", "Docker, Podman, LXC, Incus, Kubernetes, OpenShift, KVM, VirtualBox, VMware.")],
  ];
  let again = null;
  const narrowMachines = window.matchMedia?.("(max-width: 760px)");
  function placeOptions(panel) {
    const body = panel?.querySelector("#machine-options");
    if (!body) return;
    const chosen = panel.querySelector(".ways > .chosen");
    if (chosen && narrowMachines?.matches) chosen.after(body);
    else panel.append(body);
  }
  narrowMachines?.addEventListener?.("change", () => placeOptions(document.getElementById("machine-add")));

  function addPanel() {
    const tiles = el("div", "tiles ways", WAYS.map(([k, title, text]) => {
      const b = el("button", "tile compact" + (ui.add === k ? " chosen" : ""), el("span", "tile-title", title()), el("span", "tile-text", text()));
      b.type = "button";
      b.dataset.way = k;
      b.dataset.keep = "way:" + k;
      b.setAttribute("aria-expanded", String(ui.add === k));
      if (ui.add === k) b.setAttribute("aria-controls", "machine-options");
      b.onclick = () => {
        ui.form.password = "";
        if (ui.px) Object.assign(ui.px, { password: "", code: "" });
        Object.assign(ui, { add: ui.add === k ? "" : k, found: null, note: "", bad: false, lastSlot: "" });
        paint();
        if (ui.add) scrollOptions();
      };
      return b;
    }));
    again = () => btn(t("I have run it. Look for it", "Ya la he ejecutado. Buscarla"), () => act("look", t("Looking…", "Buscando…"), async () => {
      const before = ui.list.filter(m => m.seen).length;
      if (ui.add === "lab" && ui.bundled) await api({ action: "rediscover" });
      await load();
      if (ui.list.filter(m => m.seen).length <= before) throw Error("pending");
      ui.add = "";
      return t("Connected.", "Conectada.");
    }), true, { disabled: !!ui.busy, id: "look-again" });
    const body = { "": () => null,
      lab: () => box(el("h3", "", WAYS[0][1]()), p(t("In the folder of Study Lab:", "En la carpeta de Study Lab:")), copyBox("echo COMPOSE_PROFILES=lab >> .env\ndocker compose up -d --build"),
        info(t("It has files, users, permissions, network and web. For services, disks or SELinux you need a virtual machine.", "Tiene ficheros, usuarios, permisos, red y web. Para servicios, discos o SELinux hace falta una máquina virtual.")), row(again()), status(slotKeyFor(ui.busy) === "add:lab" || ui.lastSlot === "add:lab", "add:lab")),
      vm: vagrantForm,
      proxmox: proxmoxForm, platform: platformForm, own: ownForm, inside: insideWay }[ui.add]();
    const panel = el("div", "stack", el("h2", "", t("Where are your machines?", "¿Dónde están tus máquinas?")), tiles);
    if (body) {
      body.id = "machine-options";
      panel.append(body);
      placeOptions(panel);
    }
    panel.id = "machine-add";
    return panel;
  }
  function vagrantForm() {
    const made = x => ui.list.some(m => m.name === x.name);
    return box(el("h3", "", WAYS[1][1]()), ...ui.plan.map(x => el("div", "row", el("span", "grow", el("strong", "", x.name), " · " + (ui.cat.systems.find(y => y.id === x.system)?.name || x.system) + (x.what.length ? " · " + x.what.map(nameOf).join(", ") : "")),
      pill(made(x) ? t("Created", "Creada") : t("Waiting for vagrant up", "Falta vagrant up"), made(x) ? "ok" : "warn"),
      made(x) ? null : btn(t("Remove", "Quitar"), () => act("unplan", "", () => api({ action: "unplan", name: x.name })), false, { disabled: !!ui.busy }))),
    ui.plan.length >= 3 ? null : el("div", "stack", ...composer("vm", (f, body) => [row(btn(t("Add it", "Añadirla"), () => act("plan", "", async () => { await api({ ...body(), action: "plan" }); delete f.name; return t("Written down. Now create it with the command below.", "Apuntada. Ahora créala con la orden de abajo."); }), !ui.plan.length, { id: "plan-add", disabled: !!ui.busy }))])),
    el("h4", "", t("Create them", "Crearlas")), p(t("Install Vagrant and one of those programs. Then, in the folder of Study Lab:", "Instala Vagrant y uno de esos programas. Después, en la carpeta de Study Lab:")), copyBox("cd vm\nvagrant up\nvagrant snapshot save clean"),
    info(ui.plan.length ? t("It creates the ones above, connects them here and installs their software. ", "Crea las de arriba, las conecta aquí e instala su software. ") : t("Without choosing anything it creates one with AlmaLinux 10. ", "Si no eliges nada, crea una con AlmaLinux 10. "), ), p(t("To go back to the clean state:", "Para volver al estado limpio:")), copyBox("vagrant snapshot restore clean --no-provision"),
    row(again()), status(slotKeyFor(ui.busy) === "add:vm" || ui.lastSlot === "add:vm", "add:vm"));
  }
  function insideWay() {
    const ready = ui.list.filter(m => m.seen && !m.inside);
    return box(el("h3", "", WAYS[5][1]()), p(t("A container has no SSH: Study Lab enters through the computer that runs it.", "Un contenedor no tiene SSH: Study Lab entra a través del equipo donde corre.")),
      ready.length ? [info(t("Choose that computer:", "Elige ese equipo:")), row(...ready.map(m => { const b = btn(named(m), () => { Object.assign(ui, { add: "", last: m.id }); act("inside:" + m.id, t("Looking…", "Mirando…"), async () => { const j = await api({ action: "inside", id: m.id }); (ui.inside ||= {})[m.id] = j.inside; return ""; }); }, false, { disabled: !!ui.busy }); b.dataset.holder = m.id; return b; }))] : null,
      info(ready.length ? t("If it is not here, connect it first.", "Si no está aquí, conéctalo antes.") : t("Connect that computer first. For Kubernetes or OpenShift, one where kubectl or oc already works.", "Conecta antes ese equipo. Para Kubernetes u OpenShift, uno donde ya funcione kubectl u oc.")),
      row(btn(t("Connect that computer", "Conectar ese equipo"), () => { ui.add = "own"; paint(); scrollOptions(); }, !ready.length, { id: "inside-own" })));
  }
  function ownForm() {
    const f = ui.form, field = (k, label, holder, type = "text") => {
      const x = input(holder, f[k] || "", false, { id: "machine-" + k, type });
      x.autocomplete = "off";
      x.setAttribute("aria-label", label);
      x.oninput = () => { f[k] = x.value;
        if (ui.found && k === "user") {
          f.password = "";
          const password = document.getElementById("machine-password");
          const file = document.getElementById("machine-key");
          const phrase = document.getElementById("machine-phrase");
          if (file) { file.value = ""; file.onchange?.(); }
          if (phrase) phrase.value = "";
          const existing = document.getElementById("machine-existing");
          if (existing) existing.textContent = t("Use existing key as ", "Usar clave existente como ") + user();
          const connectButton = document.getElementById("machine-password-connect");
          if (connectButton) connectButton.textContent = t("Connect as ", "Conectar como ") + user();
          const label = t("Password of ", "Contraseña de ") + user();
          const caption = document.querySelector('label[for="machine-password"]');
          if (caption) caption.textContent = label;
          if (password) { password.value = ""; password.setAttribute("aria-label", label); }
        }
        if (ui.found && ["host", "port"].includes(k)) { ui.found = null; f.password = ""; paint(); document.getElementById(x.id)?.focus(); } };
      const l = el("label", "", label);
      l.htmlFor = x.id;
      return el("div", "create-field", l, x);
    };
    const where = () => ({ host: (f.host || "").trim(), port: +(f.port || 22), jump: f.jump || undefined });
    const user = () => (f.user || "study").trim();
    const connect = (password, read) => act("add", t("Connecting…", "Conectando…"), async () => {
      f.password = "";
      if (!ui.found) throw Error("changed");
      const { machine } = await api({ action: "add", name: (f.name || "").trim() || where().host, ...where(), user: user(), hostkey: ui.found.hostkey, ...(read ? await read() : password ? { password } : {}) });
      Object.assign(ui, { add: "", form: {}, found: null, last: machine.id });
      return t("Connected.", "Conectada.");
    });
    const first = [el("h3", "", t("1. Where is it?", "1. ¿Dónde está?")), el("div", "create-grid", field("host", t("IP or DNS name", "IP o nombre DNS"), "192.0.2.10"), field("port", t("SSH port", "Puerto SSH"), "22"),
      field("user", t("User", "Usuario"), "study"), field("name", t("Name for you", "Nombre para ti"), "lab1")),
    row(btn(t("Find it", "Buscarla"), () => act("scan", t("Looking…", "Buscando…"), async () => { const data = where(), found = await api({ action: "scan", ...data }); if (JSON.stringify(data) === JSON.stringify(where())) { f.password = ""; ui.found = found; } }), !ui.found, { id: "machine-scan", disabled: !!ui.busy }))];
    const via = ui.list.filter(m => m.seen && !m.inside && !m.jump);
    if (f.jump && !via.some(m => m.id === f.jump)) { f.jump = ""; f.password = ""; ui.found = null; }
    const jump = select(t("SSH jump", "Salto SSH"), [["", t("Direct connection", "Conexión directa")], ...via.map(m => [m.id, named(m)])], f.jump || "", v => { f.jump = v; f.password = ""; ui.found = null; paint(); }, { id: "machine-jump" });
    first.splice(2, 0, via.length ? labelled(t("Connect through", "Conectar a través de"), jump) : null,
      f.jump ? info(t("The jump host needs ssh-keyscan and permission to forward to this destination. Ask its administrator to allow this address and port for the Study Lab key.", "El equipo de salto necesita ssh-keyscan y permiso para reenviar la conexión. Pide al administrador que autorice esta dirección y puerto para la clave de Study Lab.")) : null);
    first.splice(1, 0, placeHelp(), f.ips?.length > 1 ? row(...f.ips.map(ip => btn(ip, () => { f.host = ip; f.password = ""; ui.found = null; paint(); }, ip === f.host))) : null);
    if (!ui.found) return box(...first, status(slotKeyFor(ui.busy) === "add:own" || ui.lastSlot === "add:own", "add:own"));
    const secret = field("password", t("Password of ", "Contraseña de ") + user(), "", "password");
    return box(...first, el("h3", "", t("2. Is it this one?", "2. ¿Es esta?")), info(t("Its identity is: ", "Su identidad es: ")), el("code", "wide-code", ui.found.fingerprint),
      info(t("Compare this fingerprint in the machine console. Stop if it differs.", "Comprueba esta huella en la consola de la máquina. Si es distinta, no sigas.")),
      copyBox("ssh-keygen -lf /etc/ssh/ssh_host_" + (ui.found.hostkey.startsWith("ecdsa") ? "ecdsa" : ui.found.hostkey.startsWith("ssh-rsa") ? "rsa" : "ed25519") + "_key.pub"),
      el("h3", "", t("3. Let Study Lab in", "3. Deja entrar a Study Lab")),
      row(btn(t("Use existing key as ", "Usar clave existente como ") + user(), () => connect(), true, { id: "machine-existing", disabled: !!ui.busy })),
      keyBox("machine", read => connect(null, read)),
      box(el("strong", "", t("With a command", "Con una orden")), info(t("Paste it on the machine. It creates the user «study» with administrator rights and leaves the key of this app. Use machines for practice only.", "Pégala en la máquina. Crea el usuario «study» con permisos de administrador y deja la clave de esta app. Usa solo máquinas para practicar.")),
        detail(t("Show command", "Ver la orden"), copyBox(ui.command)), row(btn(t("Connect as study", "Conectar como study"), () => { f.user = "study"; connect(); }, true, { id: "machine-connect", disabled: !!ui.busy }))),
      box(el("strong", "", t("Or with the password, once", "O con la contraseña, una sola vez")), info(t("Used once to add the public key. If root cannot sign in, use another account.", "Se usa una vez para añadir la clave pública. Si root no puede entrar, usa otra cuenta.")), secret,
        row(btn(t("Connect as ", "Conectar como ") + user(), () => f.password ? connect(f.password) : document.getElementById("machine-password").focus(), false, { id: "machine-password-connect", disabled: !!ui.busy }))),
      status(slotKeyFor(ui.busy) === "add:own" || ui.lastSlot === "add:own", "add:own"));
  }
  const GEAR_GROUP = {
    firewall: () => t("Firewalls", "Firewalls"), network: () => t("Switches and routers", "Switches y routers"),
    database: () => t("Databases", "Bases de datos"), system: () => t("Systems", "Sistemas"), cloud: () => t("Cloud", "Nube"),
  };
  const gearName = p => p.name || t("Other network gear", "Otro equipo de red");
  function equipment() {
    if (ui.gearOff) return box(el("h2", "", t("Equipment", "Equipos")), info(WHY.off()));
    if (!ui.gearCat) return null;
    const env = hub.env();
    const groups = ui.gearCat.groups.map(g => [g, ui.gearCat.platforms.filter(p => p.group === g && p.reach !== "tool")]).filter(([, rows]) => rows.length);
    const tiles = el("div", "tiles ways", groups.map(([g, rows]) => {
      const b = el("button", "tile compact" + (ui.gear === g ? " chosen" : ""), el("span", "tile-title", (GEAR_GROUP[g] || (() => g))()), el("span", "tile-text", rows.map(gearName).slice(0, 3).join(", ")));
      b.type = "button";
      b.dataset.gear = g;
      b.dataset.keep = "gear:" + g;
      b.onclick = () => {
        ui.gear = ui.gear === g ? "" : g;
        ui.eq = {}; ui.eqFound = null; ui.eqPaste = ""; ui.eqAsked = false; ui.lastSlot = "";
        paint();
        if (ui.gear) document.getElementById("gear-platform")?.closest?.(".card")?.scrollIntoView({ block: "start" });
      };
      return b;
    }));
    const cards = (ui.devices || []).map(deviceCard);
    const form = ui.gear && groups.some(([g]) => g === ui.gear) ? gearForm(groups.find(([g]) => g === ui.gear)[1]) : null;
    return el("section", "gear-desk",
      el("div", "gear-head", el("h2", "", t("Equipment", "Equipos")), info(t("The password is stored only on this server. Use a read-only account.", "La contraseña se guarda solo en este servidor. Usa una cuenta de solo lectura."))),
      el("div", "gear-split",
        el("div", "gear-list", lostBox(), cards.length ? cards : box(info(t("None yet.", "Todavía no hay ninguno.")))),
        el("div", "gear-detail", tiles, form || info(t("Choose a kind to connect one.", "Elige un tipo para conectar uno.")))));
  }
  // The course chose a device that is no longer here. Nothing else takes its place until somebody says so.
  function lostBox() {
    const env = hub.env(), lost = env?.lost || [];
    if (!lost.length) return null;
    const names = lost.map(k => { const p = ui.gearCat.platforms.find(x => x.id === k); return p ? gearName(p) : k; }).join(", ");
    return box(el("h3", "", t("The equipment of this course is missing", "Falta el equipo de este curso")),
      info(t("You chose one for ", "Elegiste uno para ") + names + t(" and it is no longer connected. Its exercises wait until you choose another one below.", " y ya no está conectado. Sus ejercicios esperan hasta que elijas otro aquí abajo.")),
      row(btn(t("Use whatever there is", "Usar lo que haya"), () => act("gear-lost", t("Saving…", "Guardando…"), async () => {
        const { configured, ...config } = hub.env().config;
        await hub.api({ action: "configure", config: { ...config, caps: config.mode === "machine" ? [] : config.caps } });
      }), false, { disabled: !!ui.busy })));
  }
  function deviceCard(d) {
    const spec = ui.gearCat.platforms.find(p => p.id === d.platform) || { name: d.platform };
    const env = hub.env(), used = env?.config?.devices?.[d.platform] === d.id, mine = ui.busy.endsWith(":" + d.id), off = !!ui.busy;
    const use = () => act("gear-use:" + d.id, t("Saving…", "Guardando…"), async () => {
      const current = hub.env();
      const { configured, ...config } = current.config;
      config.devices = { ...(config.devices || {}), [d.platform]: d.id };
      await hub.api({ action: "configure", config });
    });
    return box(el("div", "row", el("h3", "grow", d.name), pill(used ? t("In use", "En uso") : d.seen ? t("Connected", "Conectado") : t("Not connected", "Sin conectar"), d.seen ? "ok" : "warn")),
      info([gearName(spec), (d.user ? d.user + "@" : "") + d.host + ":" + d.port, d.os].filter(Boolean).join(" · ")),
      d.fingerprint ? info(t("Identity: ", "Identidad: ") + d.fingerprint) : null,
      row(env && !used && d.seen ? btn(t("Use it in this course", "Usarlo en este curso"), use, true, { disabled: off }) : null,
        btn(t("Test", "Probar"), () => act("gear-test:" + d.id, t("Connecting…", "Conectando…"), async () => { await api({ action: "test", id: d.id }, "/api/devices"); return t("It works.", "Funciona."); }), !d.seen, { disabled: off }),
        btn(t("Remove from the list", "Quitar de la lista"), () => {
          if (confirm(t("Study Lab will forget this equipment. The equipment itself is not changed.", "Study Lab olvidará este equipo. El equipo no se modifica.")))
            act("gear-remove:" + d.id, "", () => api({ action: "remove", id: d.id }, "/api/devices"));
        }, false, { disabled: off })),
      status(mine || ui.lastSlot === "gear:" + d.id, "gear:" + d.id));
  }
  function gearForm(rows) {
    const again = k => {
      const at = document.getElementById("gear-" + k)?.selectionStart;
      paint();
      const x = document.getElementById("gear-" + k);
      if (x) { x.focus(); x.setSelectionRange(at, at); }
    };
    const f = ui.eq, spec = rows.find(p => p.id === f.platform) || rows[0];
    if (!f.platform) f.platform = spec.id;
    const chosen = rows.find(p => p.id === f.platform) || spec;
    const field = (k, label, holder, type = "text") => {
      const x = input(holder, f[k] || "", false, { id: "gear-" + k, type });
      x.autocomplete = "off";
      x.setAttribute("aria-label", label);
      x.oninput = () => { f[k] = x.value;
        if (["host", "port", "user", "context"].includes(k)) {
          f.password = "";
          const password = document.getElementById("gear-password");
          if (password) password.value = "";
        }
        // The identity and the orders on the page are of the address before.
        if (k === "host" || k === "port") { const shown = ui.eqFound || ui.eqPaste || ui.eqAsked; ui.eqFound = null; ui.eqPaste = ""; ui.eqAsked = false; if (shown) again(k); }
        // What was shown to paste creates the account of before: it is asked for again.
        if (k === "user" && (ui.eqPaste || ui.eqAsked)) { ui.eqPaste = ""; ui.eqAsked = false; if (chosen.reach === "ssh") ui.eqFound = null; again(k); } };
      const l = el("label", "", label);
      l.htmlFor = x.id;
      return el("div", "create-field", l, x);
    };
    const picked = select(t("Platform", "Plataforma"), rows.map(p => [p.id, gearName(p)]), chosen.id, value => { ui.eq = { platform: value }; ui.eqFound = null; ui.eqPaste = ""; ui.eqAsked = false; paint(); }, { id: "gear-platform" });
    const wantsContext = chosen.note === "vdom" || chosen.group === "database";
    const ssh = chosen.reach === "ssh";
    const where = () => ({ host: (f.host || "").trim(), port: +(f.port || chosen.port || 22) });
    const connect = () => act("gear-add", t("Connecting…", "Conectando…"), async () => {
      const body = { action: "add", platform: chosen.id, name: (f.name || "").trim(), ...where(), user: (f.user || chosen.user || "").trim(), context: (f.context || "").trim(), password: f.password || "", old: !!f.old, ...(ssh && ui.eqFound ? { hostkey: ui.eqFound.hostkey } : {}) };
      f.password = "";
      const { device } = await api(body, "/api/devices");
      Object.assign(ui, { gear: "", eq: {}, eqFound: null, eqPaste: "" });
      return device.name + " · " + t("Connected.", "Conectado.");
    });
    // An answer about another address or another system must never be taken for this one.
    const key = () => JSON.stringify([where(), !!f.old, (f.user || "").trim()]);
    const same = asked => { if (ui.eq !== f || key() !== asked) throw Error(t("the data changed meanwhile. Look for it again.", "los datos han cambiado mientras tanto. Búscalo otra vez.")); };
    const ask = async () => {
      const asked = key();
      if (ssh && !ui.eqFound) { const found = await api({ action: "scan", ...where(), old: !!f.old }, "/api/devices"); same(asked); ui.eqFound = found; }
      if (!ui.eqAsked) { const made = await api({ action: "recipe", platform: chosen.id, user: (f.user || "").trim() }, "/api/devices"); same(asked); ui.eqPaste = made.paste || ""; ui.eqAsked = true; if (!f.user) f.user = made.user || ""; }
    };
    const body = [el("h3", "", gearName(chosen)), el("div", "create-grid", picked, field("host", t("Address", "Dirección"), "192.0.2.10"), field("port", t("Port", "Puerto"), String(chosen.port || "")), field("user", t("User", "Usuario"), chosen.user || ""), field("name", t("Name for you", "Nombre para ti"), ""), wantsContext ? field("context", chosen.group === "database" ? t("Database", "Base de datos") : t("VDOM", "VDOM"), "") : null),
      info(t("The password is stored only on this server. Use a read-only account.", "La contraseña se guarda solo en este servidor. Usa una cuenta de solo lectura.")),
      field("password", t("Password", "Contraseña"), "", "password")];
    if (chosen.note === "rights") body.push(info(t(
      "The account below has no administrator rights, so Windows may refuse some orders. If an exercise needs one of them, that check stays unverified.",
      "La cuenta de abajo no tiene permisos de administrador, así que Windows puede rechazar algunas órdenes. Si un ejercicio necesita una de ellas, esa comprobación queda sin verificar.")));
    if (chosen.note === "shell") body.push(info(t(
      "Use an existing SSH account with shell access and no administrator rights. Root can change the firewall. Some checks need extra permissions.",
      "Usa una cuenta SSH existente con acceso a la shell y sin permisos de administrador. Root puede modificar el firewall. Algunas comprobaciones requieren permisos adicionales.")));
    if (ssh) {
      const old = el("input", "");
      old.type = "checkbox"; old.id = "gear-old"; old.checked = !!f.old;
      old.onchange = () => { f.old = old.checked; ui.eqFound = null; paint(); };
      const label = el("label", "", old, " " + t("Old SSH algorithms", "Algoritmos SSH antiguos"));
      label.htmlFor = old.id;
      body.push(label, row(btn(t("Find it", "Buscarlo"), () => act("gear-scan", t("Looking…", "Buscando…"), async () => { await ask(); return ui.eqFound.fingerprint; }), !ui.eqFound, { id: "gear-scan", disabled: !!ui.busy })));
      if (ui.eqFound) body.push(el("code", "wide-code", ui.eqFound.fingerprint));
    }
    if (ui.eqPaste) body.push(copyBox(ui.eqPaste));
    if (ui.eqPaste && chosen.full) body.push(p(t("This account could also change the equipment, because this system does not show its configuration to a lesser one. Study Lab only sends orders that look. Use practice equipment, and delete the account when you finish.", "Esta cuenta también podría cambiar cosas en el equipo, porque este sistema no enseña su configuración a una con menos permisos. Study Lab solo manda órdenes de consulta. Usa un equipo de prácticas y borra la cuenta cuando termines."), "small"));
    else if (!ssh && !ui.eqAsked) body.push(row(btn(t("Show what to paste", "Ver qué pegar"), () => act("gear-recipe", "", async () => { await ask(); return ""; }), false, { id: "gear-recipe", disabled: !!ui.busy })));
    body.push(row(btn(t("Connect", "Conectar"), () => { if (ssh && !ui.eqFound) return document.getElementById("gear-scan")?.click(); connect(); }, true, { id: "gear-connect", disabled: !!ui.busy || (ssh && !ui.eqFound) })), status(ui.busy.startsWith("gear") || ui.lastSlot === "gear-form", "gear-form"));
    return box(...body);
  }
  function targetView() {
    const env = hub.env();
    const general = !ctx.id?.() && !env;
    const exit = () => btn(t("Back to Your AI", "Volver a Tu IA"), () => back());
    if (!ui.list || (!general && !env)) {
      ctx.view.append(info("…"));
      Promise.all([load(), general || env || hub.load()]).then(() => here() && ctx.show("target"), err => {
        if (!here()) return;
        const locked = err?.status === 403 || /^Login required$/i.test(err?.message || "");
        const backBtn = fromAI ? exit() : general ? btn(t("Back to academy", "Volver a la academia"), () => location.assign("index.html")) : hub.labs().length ? btn(t("Practise on paper", "Practicar en papel"), () => ctx.show("labs")) : btn(t("Back to Today", "Volver a Hoy"), () => ctx.show("plan"));
        ctx.view.replaceChildren(box(
          p(locked
            ? t("Sign in on a password-protected Study Lab server to connect machines.", "Inicia sesión en un servidor de Study Lab protegido con clave para conectar máquinas.")
            : t("Needs a connection to the server.", "Necesita conexión con el servidor.")),
          row(locked ? null : btn(t("Retry", "Reintentar"), () => ctx.show("target"), true), backBtn)));
      });
      return;
    }
    if (fromAI) ctx.view.append(row(exit()));
    const tally = { ready: 0, variant: 0, unavailable: 0 }, all = general ? [] : hub.labs();
    for (const l of all) tally[hub.stateOf(l).state]++;
    if (all.length) ctx.view.append(el("div", "summary", ctx.ring(tally.ready, all.length), el("div", "summary-text",
      el("p", "lead", env.machine ? t("You practise on ", "Practicas en ") + named(env.machine) : t("You practise on paper", "Practicas en papel")),
      info(tally.ready + t(" of ", " de ") + many(all.length, "exercise ready here|exercises ready here", "ejercicio listo aquí|ejercicios listos aquí") + (tally.variant ? " · " + tally.variant + t(" on paper", " en papel") : "")),
      info(env.machine ? t("The app prepares each exercise there and checks the result by itself.", "La app prepara ahí cada ejercicio y comprueba el resultado sola.") : t("Connect a machine and the app will prepare and check the exercises by itself.", "Conecta una máquina y la app preparará y comprobará los ejercicios sola.")),
      row(!env.machine
        ? btn(t("Connect my first machine", "Conectar mi primera máquina"), () => {
          ui.add = ui.add || "lab";
          paint();
          scrollOptions();
        }, true, { id: "machine-first-cta" })
        : btn(t("Practise on paper in this course", "Practicar en papel en este curso"), () => act("paper", "", () => hub.api({ action: "configure", previous: env.config, config: { mode: "theory", caps: [], ...(env.config.devices && { devices: env.config.devices }) } })))))));
    const machines = [...ui.list.map(machineCard), ...(ui.pve?.vms || []).filter(v => !ui.list.some(m => m.vm === v.id)).map(vmCard)];
    if (machines.length) ctx.view.append(el("div", "machine-board", machines));
    ctx.view.append(...[addPanel(), equipment()].filter(Boolean));
    watchJob();
    if (general) return;
    const paper = env.config.mode === "theory";
    const other = detail(t("Other ways", "Otras formas"), env.machine ? row(btn(t("Practise on paper in this course", "Practicar en papel en este curso"), () => act("paper", "", () => hub.api({ action: "configure", previous: env.config, config: { mode: "theory", caps: [], ...(env.config.devices && { devices: env.config.devices }) } })))) : null,
      paper && ui.list.some(m => m.seen) ? info(t("This course is set to paper. Choose a machine above to change it.", "Este curso está en papel. Elige una máquina arriba para cambiarlo.")) : null,
      hub.manual());
    // Choosing something inside paints the page again: it stays as it was left.
    other.dataset.keep = "machines-other";
    other.dataset.stillSkipOpen = "1";
    other.open = !!ui.other;
    other.ontoggle = () => { ui.other = other.open; };
    ctx.view.append(other);
  }

  // ---- preparing an exercise ----
  const STEP = {
    dir: x => t("Folder ", "Carpeta ") + x.path, file: x => t("File ", "Fichero ") + x.path, link: x => t("Link ", "Enlace ") + x.path + " → " + x.target, remove: x => t("Delete ", "Borrar ") + x.path,
    owner: x => t("Owner of ", "Dueño de ") + x.path + ": " + x.owner, user: x => (x.state === "present" ? t("Create user ", "Crear usuario ") : t("Delete practice user ", "Borrar usuario de prácticas ")) + x.name,
    group: x => t("Create group ", "Crear grupo ") + x.name, package: x => t("Install ", "Instalar ") + x.name,
    service: x => ({ started: t("Start ", "Arrancar "), stopped: t("Stop ", "Parar "), enabled: t("Enable ", "Activar "), disabled: t("Disable ", "Desactivar ") })[x.state] + x.name,
    table: x => t("Table ", "Tabla ") + x.name + " · " + x.on,
  };
  const steps = l => (l.setup || []).map(x => STEP[x.type](x));
  async function prepare(l, selection) {
    const r = await hub.api({ action: "prepare", selection, lab: l.id, confirm: ctx.id() + ":" + l.id });
    if (r.taken && r.step.type === "user") throw Error(t("the account ", "la cuenta ") + r.step.name + t(" already exists and Study Lab did not make it. If it is from an earlier try, delete it yourself and prepare again: sudo userdel -r ", " ya existe y no la ha creado Study Lab. Si es de un intento anterior, bórrala tú y vuelve a preparar: sudo userdel -r ") + r.step.name);
    if (r.taken) throw Error(t("there was already something of yours: ", "ya había algo tuyo: ") + (r.step.path || r.step.name) + t(". Study Lab does not touch what it did not make. Move it or use another machine.", ". Study Lab no toca lo que no ha creado. Muévelo o usa otra máquina."));
    if (r.unverified) throw Error(t("the equipment did not answer. It was not marked wrong.", "el equipo no ha respondido. No se ha marcado como mal."));
    if (!r.ok) throw Error(t("this step failed: ", "ha fallado este paso: ") + (r.step ? STEP[r.step.type](r.step) : "?"));
  }
  const gearSetup = l => {
    const env = hub.env();
    return (l.setup || []).some(s => s.type === "table" && (env?.devices?.[s.on] || (env?.config?.caps || []).includes(s.on)));
  };
  function prepareBox(l) {
    const env = hub.env(), note = el("p", "machine-note", "");
    note.setAttribute("role", "status");
    if ((!env?.machine && !gearSetup(l)) || !l.setup?.length) return null;
    // A table goes to its database; everything else, to the machine.
    const target = s => s.type === "table" && env.devices?.[s.on]?.name || (env.machine ? named(env.machine) : t("the equipment", "el equipo"));
    const targets = [...new Set(l.setup.map(target))], where = targets.join(t(" and ", " y ")), onMachine = env.machine && targets.includes(named(env.machine));
    const b = btn(t("Prepare it on ", "Prepararlo en ") + where, async () => {
      if (!confirm(t("This is what will change on ", "Esto es lo que cambiará en ") + where + ":\n\n" + steps(l).join("\n"))) return;
      b.disabled = true;
      note.className = "machine-note working";
      note.textContent = t("Preparing…", "Preparando…");
      try { await prepare(l, env.selection?.[l.id]); note.className = "machine-note"; note.textContent = onMachine ? t("Ready. Enter the machine and solve it.", "Listo. Entra en la máquina y resuélvelo.") : t("Ready. You can solve it now.", "Listo. Ya puedes resolverlo."); }
      catch (e) { note.className = "machine-note bad"; note.textContent = why(e); }
      b.disabled = false;
    }, false, { id: "prepare-" + l.id });
    return el("div", "stack", row(b), note, detail(t("What it does and how to enter", "Qué hace y cómo entrar"), el("ul", "", steps(l).map(x => el("li", "", x))), onMachine ? copyBox(enter(env.machine)) : null));
  }

  // ---- hands-on exam ----
  const PASS = 70;
  const able = () => hub.labs().filter(l => l.checks.length && l.checks.some(c => c.type !== "manual") && hub.stateOf(l).state === "ready");
  const liveHash = (env, l) => {
    const hash = env.selection?.[l.id];
    return typeof hash === "string" && hash ? hash : "";
  };
  // JSON drops undefined, so a missing hash must not be stored: after a reload
  // the key is gone and grading waits forever for a match that cannot return.
  const examTargets = (env, items) => Object.fromEntries(items.flatMap(l => {
    const hash = liveHash(env, l);
    return hash ? [[l.id, hash]] : [];
  }));
  const needsSavedHash = l => (l.setup || []).some(s => s?.on) ||
    (l.checks || []).some(c => c?.on && (c.type === "look" || c.type === "query" || c.type === "table"));
  const examChecks = items => JSON.stringify(items.map(l => [l.id, l.checks.filter(c => c.type !== "manual")]));
  let running = false;
  function handsOn(timer) {
    const env = hub.env(), state = ctx.state(), now = state.hands;
    const close = () => { delete state.hands; ctx.save(); ctx.show("mock"); };
    if (!env) {
      hub.load().then(x => { if (x && (now || x.machine || hub.labs().some(l => l.checks.length)) && ctx.page() === "mock") ctx.show("mock"); }).catch(() => {});
      return now ? box(info(t("Waiting for the server. The clock is still running.", "Esperando al servidor. El reloj sigue en marcha.")), row(btn(t("Close the exam", "Cerrar el examen"), () => { if (confirm(t("Leave without a mark?", "¿Dejarlo sin nota?"))) close(); }))) : null;
    }
    if (!now) {
      const list = able();
      if (!env.machine && hub.labs().some(l => l.checks.length)) {
        const noM = box(
          el("h3", "", t("Hands-on exam", "Examen práctico")),
          p(t("Without a connected machine, the mock cannot prepare or check real exercises automatically. Connect a machine or do the exercises on paper.", "Sin máquina conectada, el simulacro no puede preparar ni corregir ejercicios reales automáticamente. Conecta una máquina o haz los ejercicios en papel.")),
          row(btn(t("Connect a machine", "Conectar una máquina"), () => openAdd(), false, { id: "hands-connect" }),
            btn(t("Do exercises on paper", "Hacer ejercicios en papel"), () => ctx.show("labs"))),
        );
        noM.id = "hands-on-no-machine";
        return noM;
      }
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
        if (!items.every(l => liveHash(env, l))) {
          note.className = "machine-note bad";
          note.textContent = why(Error("selection"));
          return;
        }
        const tables = new Set(items.flatMap(l => (l.setup || []).filter(s => s.type === "table" && s.on).map(s => s.on)));
        const reads = new Set(items.flatMap(l => (l.checks || []).filter(c => (c.type === "look" || c.type === "query") && c.on && env.devices?.[c.on] && !tables.has(c.on)).map(c => c.on)));
        const place = m => named(m) + (m.host ? " (" + m.host + ":" + m.port + ")" : "");
        const destinations = [env.machine, ...[...tables].map(k => env.devices?.[k]).filter(Boolean)].map(place).join(", ");
        const consulted = [...reads].map(k => env.devices[k]).filter(Boolean).map(place).join(", ");
        const where = destinations + (consulted ? t(". These will only be read: ", ". Solo se consultarán: ") + consulted : "");
        if (!confirm(t("These exercises will be prepared on ", "Se prepararán estos ejercicios en ") + where + ". " + t("This is what will change:", "Esto es lo que cambiará:") + "\n\n" + items.map(l => l.title + (l.setup?.length ? ": " + steps(l).join(", ") : "")).join("\n"))) return;
        for (const b of card.querySelectorAll("button")) b.disabled = true;
        note.className = "machine-note working";
        try {
          const current = () => {
            if (ctx.state() !== state || state.exam || state.hands) throw Error("progresschanged");
          };
          for (const [i, l] of items.entries()) if (l.setup?.length) {
            current();
            note.textContent = t("Preparing ", "Preparando ") + (i + 1) + "/" + items.length + "…";
            await prepare(l, env.selection?.[l.id]);
          }
          current();
          state.hands = { items: items.map(l => l.id), end: Date.now() + sum * 60000, minutes: sum, machine: named(env.machine), at: env.machine.id, selection: examTargets(env, items), checks: examChecks(items), results: null };
          ctx.save(); if (ctx.page() === "mock") ctx.show("mock");
        } catch (e) { note.className = "machine-note bad"; note.textContent = why(e);
          if (!note.isConnected && e.message === "progresschanged") window.alert(note.textContent);
          for (const b of card.querySelectorAll("button")) b.disabled = false; }
      };
      const total = list.reduce((n, l) => n + l.minutes, 0);
      const card = box(el("h3", "", t("Hands-on exam", "Examen práctico")), p(t("Like a real one: the exercises are prepared on ", "Como uno de verdad: los ejercicios se preparan en ") + named(env.machine) + t(", you solve them against the clock and the machine corrects them. There are no hints.", ", los resuelves contra el reloj y la máquina los corrige. No hay pistas.")),
        row(btn(t("Short", "Corto") + " · " + Math.min(45, total) + " min", () => start(45), true, { id: "hands-short" }), total > 60 ? btn(t("Complete", "Completo") + " · " + Math.min(150, total) + " min", () => start(150), false, { id: "hands-full" }) : null), note);
      card.id = "hands-on";
      return card;
    }
    const items = now.items.map(k => hub.labs().find(l => l.id === k)).filter(Boolean);
    if (!items.length || items.length !== now.items.length || (now.checks && now.checks !== examChecks(items))) return box(
      info(t("The course changed. This exam cannot be graded.", "Ha cambiado el curso. No se puede corregir este examen.")),
      row(btn(t("Close without a score", "Cerrar sin nota"), close)));
    // Manual steps are for the learner. Score only the automatic checks,
    // with exactly one result per expected id, including after a reload.
    const assessment = results => {
      const steps = [];
      let complete = true;
      for (const l of items) {
        const checks = l.checks.filter(c => c.type !== "manual");
        if (!checks.length) complete = false;
        const rows = results[l.id]?.steps || [];
        for (const check of checks) {
          const matches = rows.filter(s => s.id === check.id);
          const verdict = matches.length === 1 ? matches[0].state : null;
          if (!["pass","fail"].includes(verdict)) complete = false;
          steps.push(verdict);
        }
      }
      return { complete, steps, good: steps.filter(s => s === "pass").length,
        lost: steps.filter(s => !["pass","fail"].includes(s)).length };
    };
    if (now.results) {
      const {complete, steps, good, lost} = assessment(now.results);
      const mark = Math.round(100 * good / Math.max(1, steps.length)), ok = mark >= PASS;
      return el("div", "stack", el("div", "summary", complete ? ctx.ring(good, steps.length) : null, el("div", "summary-text", el("p", "lead", complete ? mark + "% · " + (ok ? t("Passed", "Aprobado") : t("Not yet", "Todavía no")) : t("Incomplete checks. No score saved.", "Comprobaciones incompletas. No se ha guardado nota.")),
        info(good + t(" of ", " de ") + steps.length + t(" automatic checks. You need ", " comprobaciones automáticas. Hace falta un ") + PASS + "%." + (lost ? " " + many(lost, "could not be verified.|could not be verified.", "no se pudo comprobar.|no se pudieron comprobar.") : "")))),
      items.map(l => box(el("h3", "", l.title), now.results[l.id] ? hub.results(now.results[l.id]) : null, row(btn(t("Go to the exercise", "Ir al ejercicio"), () => { hub.open(l.id); close(); ctx.show("labs"); })))),
      row(!complete ? btn(t("Check again", "Volver a comprobar"), () => {
        now.results = null; now.late = Date.now() >= now.end; ctx.save(); ctx.show("mock");
      }, true) : null, btn(t("Close the exam", "Cerrar el examen"), close, complete, { id: "hands-close" })));
    }
    // Only the machine where it was prepared can correct it.
    const sameMachine = !!env.machine && env.machine.id === now.at;
    const same = sameMachine && items.every(l => {
      const live = liveHash(env, l);
      if (!live) return false;
      if (!now.selection) return true;
      const saved = now.selection[l.id];
      if (typeof saved === "string") return saved === live;
      // Nothing was prepared on another destination, so a dropped hash is not a change.
      return !needsSavedHash(l);
    });
    const left = () => Math.max(0, Math.ceil((now.end - Date.now()) / 1000)), clock = el("strong", ""), note = el("p", "machine-note", "");
    note.setAttribute("role", "status");
    const mark = async () => {
      if (running) return;
      running = true; finish.disabled = true;
      note.className = "machine-note working";
      try {
        const results = {};
        for (const [i, l] of items.entries()) {
          if (ctx.state().hands !== now) { running = false; return; }
          note.textContent = t("Checking ", "Comprobando ") + (i + 1) + "/" + items.length + "…";
          const saved = now.selection?.[l.id];
          const hash = typeof saved === "string" && saved ? saved : liveHash(env, l);
          results[l.id] = await hub.api({ action: "run", selection: hash, lab: l.id, confirm: ctx.id() + ":" + l.id });
        }
        const {complete, good, steps} = assessment(results);
        if (ctx.state().hands !== now) { running = false; return; }
        now.checks = examChecks(items);
        now.results = results;
        if (complete) {
          state.score = Math.round(100 * good / steps.length) + "%";
          for (const l of items) if (results[l.id].result === "passed") hub.solve(l, "checked");
        }
        ctx.save(); running = false; if (ctx.page() === "mock") ctx.show("mock");
      } catch (e) { running = false; finish.disabled = !same; note.className = "machine-note bad"; note.textContent = why(e); }
    };
    const tick = () => { const s = left(); clock.textContent = Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0"); if (!s) { clock.textContent = "0:00"; if (same && now.selection && !running && !now.late) { now.late = true; mark(); } } };
    const finish = btn(t("Grade the exam", "Corregir el examen"), () => {
      if (!same || running) return;
      if (!now.selection) {
        if (!items.every(l => liveHash(env, l))) {
          note.className = "machine-note bad";
          note.textContent = why(Error("selection"));
          return;
        }
        const targets = [env.machine, ...Object.values(env.devices || {})]
          .map(m => named(m) + " (" + m.host + ":" + m.port + ")").join("\n");
        if (!confirm(t("This older exam has no saved equipment list. Check it on these destinations?",
          "Este examen antiguo no guardó la lista de equipos. ¿Corregirlo en estos destinos?") + "\n" + targets)) return;
        now.selection = examTargets(env, items);
        ctx.save();
      } else if (!confirm(t("Finish the exam? The machine will be checked as it is now.", "¿Terminar el examen? Se comprobará la máquina tal como está ahora."))) return;
      mark();
    }, true, { id: "hands-finish", disabled: !same });
    timer(setInterval(tick, 500));
    setTimeout(tick);
    return el("div", "stack", el("div", "clock", info(t("Time left", "Tiempo restante")), clock), same ? detail(t("How to enter ", "Cómo entrar en ") + now.machine, copyBox(enter(env.machine))) : el("p", "machine-note bad", sameMachine
        ? t("The equipment or permissions for this exam changed. Restore the original selection in Machines and reload.", "Han cambiado los equipos o permisos de este examen. Recupera la selección original en Máquinas y recarga.")
        : t("This exam was prepared on ", "Este examen se preparó en ") + now.machine + t(". Choose that machine again in Machines to correct it.", ". Vuelve a elegir esa máquina en Máquinas para corregirlo.")),
      items.map((l, i) => box(el("h3", "", i + 1 + ". " + l.title), hub.rich(l.statement), l.tasks.length ? el("ol", "tasks", l.tasks.map(x => el("li", "", x))) : null)), row(finish, btn(t("Abandon", "Abandonar"), () => { if (confirm(t("Leave without a mark?", "¿Dejarlo sin nota?"))) close(); })), note);
  }
  function shownCaps(list) {
    // Only what a machine can bring. Which ones, each machine says for itself.
    const known = hub.env()?.machineCaps, keep = known && new Set(known);
    const rows = (keep ? list.filter(c => keep.has(c)) : list).filter(c => CAPS[c]);
    return rows.length ? el("div", "chip-row", rows.map(c => pill(CAPS[c]()))) : null;
  }
  async function installOne(id, softwareId, alive) {
    await api({ action: "install", id, software: [softwareId], packages: "", image: "", port: 0, own: "" }, "/api/proxmox");
    for (let i = 0; i < 200; i++) {
      await new Promise(r => setTimeout(r, 2000));
      if (alive && !alive()) return;
      const j = await api();
      const job = j.proxmox?.job;
      if (!job || job.state !== "running") {
        if (job?.state === "failed") throw Error(job.error || "install");
        if (ctx.id()) await hub.load().catch(() => {});
        return;
      }
    }
    if (ctx.id()) await hub.load().catch(() => {});
    throw Error(t("It is still installing. Look at it in Machines in a while.", "Todavía se está instalando. Míralo en Máquinas dentro de un rato."));
  }
  function openAdd() {
    ui.add = "lab";
    ui.other = true;
    if (ctx.page() !== "target") ctx.show("target");
    else paint();
  }
  async function connectGear(platform) {
    if (!ui.gearCat) await load().catch(() => {});
    const spec = (ui.gearCat?.platforms || []).find(p => p.id === platform);
    Object.assign(ui, { gear: spec?.group || ui.gear, eq: { platform }, eqFound: null, eqPaste: "", eqAsked: false, other: true });
    if (ctx.page() !== "target") ctx.show("target");
    else paint();
  }
  return { targetView, prepareBox, handsOn, named, installOne, openAdd, connectGear };
};
