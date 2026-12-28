"use strict";
// Practice machines: connecting them, preparing exercises on them and the hands-on exam.
window.StudyMachines = (ctx, hub) => {
  const { el, btn, box, row, p, info, detail, select, input, t, copyBox } = ctx;
  const { pill, CAPS, many } = hub;
  const ui = { list: null, key: "", command: "", bundled: false, add: "", form: {}, found: null, busy: "", note: "", bad: false, lastSlot: "", pve: null, plan: [], cat: null, open: new Set(), devices: [], gearCat: null, gearOff: false, gear: "", eq: {} };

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
    line: () => t("A line of the current script is needed. Run vm/proxmox.sh again and paste all of it.", "Hace falta una línea del script actual. Vuelve a ejecutar vm/proxmox.sh y pégala entera."),
    denied: () => t("Proxmox does not give Study Lab permission. Run the script again and paste the new line.", "Proxmox no da permiso a Study Lab. Vuelve a ejecutar el script y pega la línea nueva."),
    cpu: () => t("That system needs a newer processor. Choose version 9, Debian or Ubuntu.", "Ese sistema necesita un procesador más nuevo. Elige la versión 9, Debian o Ubuntu."),
    image: () => t("That system could not be downloaded. Check the address and that Study Lab reaches the internet.", "No se ha podido descargar ese sistema. Revisa la dirección y que Study Lab salga a internet."),
    software: () => t("Something in the software is not valid. Check the names of the packages.", "Hay algo en el software que no vale. Revisa los nombres de los paquetes."),
    install: () => t("It could not be installed. The machine says:", "No se ha podido instalar. La máquina dice:"),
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
  const why = e => (WHY[e.message.replace(/^machine-/, "")] || (() => t("It did not work: ", "No ha funcionado: ") + e.message))();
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
    Object.assign(ui, { list: j.machines, key: j.key, command: j.command, bundled: j.bundled, plan: j.plan || [], cat: j.catalogue, pve: j.proxmox ? { ...j.proxmox, isos: ui.pve?.isos } : null,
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
    if (/^(?:use|test|reset|remove):/.test(what)) return "m:" + what.split(":")[1];
    if (/^gear-(?:use|test|remove):/.test(what)) return "gear:" + what.split(":")[1];
    if (/^gear-(?:add|scan|recipe)$/.test(what)) return "gear-form";
    if (["look", "plan", "unplan", "scan", "add"].includes(what)) return "add:" + ui.add;
    return "";
  }
  const provider = ctx.params?.get("provider");
  const fromAI = !ctx.id?.() && ["codex", "claude"].includes(provider);
  const back = machine => location.assign("?view=ai&provider=" + provider + (machine ? "&machine=" + encodeURIComponent(machine) : ""));
  const here = () => ctx.page() === "target";
  const paint = () => { if (here()) ctx.refresh(); };
  // One thing at a time, with its message next to what was pressed.
  async function act(what, text, job) {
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
      for (const b of ctx.view.querySelectorAll(".machine-board button, .gear-desk button, #look-again, #plan-add, #machine-scan, #machine-connect, #machine-password-connect, #gear-scan, #gear-recipe, #gear-connect")) {
        b.disabled = true;
      }
    } else {
      paint();
    }
    try { ui.note = await job() || ""; } catch (e) { ui.note = why(e); ui.bad = true; }
    ui.busy = "";
    await Promise.all([load(), ctx.id?.() && hub.load()]).catch(() => {});
    paint();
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
  const enter = m => ({ lab: "docker compose exec -it -u study lab bash -l", vagrant: "cd vm\nvagrant ssh " + m.name })[m.source] || `ssh ${m.port === 22 ? "" : "-p " + m.port + " "}${m.user}@${m.host}`;

  // ---- machines on the learner's Proxmox ----
  const STEPS = {
    "": () => t("Starting…", "Empezando…"), download: () => t("Downloading the system…", "Descargando el sistema…"), make: () => t("Making the machine…", "Creando la máquina…"),
    install: () => t("Installing the system by itself. It takes 10 to 20 minutes…", "Instalando el sistema solo. Tarda entre 10 y 20 minutos…"), software: () => t("Installing", "Instalando"), start: () => t("Starting it…", "Encendiéndola…"),
    connect: () => t("Waiting for it to answer…", "Esperando a que responda…"), tools: () => t("Installing the tools…", "Instalando las herramientas…"), snapshot: () => t("Saving its clean state…", "Guardando su estado limpio…"),
    stop: () => t("Switching it off…", "Apagándola…"), clean: () => t("Going back to the clean state…", "Volviendo al estado limpio…"), delete: () => t("Deleting it…", "Borrándola…"),
  };
  const pveError = e => ({ changed: () => t("What answers is not what Study Lab made. Nothing was touched.", "Lo que responde no es lo que creó Study Lab. No se ha tocado nada."), login: () => WHY.denied(), full: () => t("Delete the machines made here first.", "Borra antes las máquinas creadas desde aquí."),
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
  function proxmoxForm() {
    const f = ui.form, x = ui.pve;
    if (!x?.connected) {
      const line = input(t("Paste the line here", "Pega aquí la línea"), f.line || "", true, { id: "pve-line" });
      line.autocomplete = "off"; line.spellcheck = false;
      line.oninput = () => { f.line = line.value; };
      return box(el("h3", "", WAYS[2][1]()), p(t("Copy the file vm/proxmox.sh to your Proxmox and run it there as root, once:", "Copia el fichero vm/proxmox.sh a tu Proxmox y ejecútalo allí como root, una sola vez:")), copyBox("bash proxmox.sh"),
        info(t("It makes no machine: it creates a user that can only touch the ones of Study Lab. At the end it prints one line.", "No crea ninguna máquina: prepara un usuario que solo puede tocar las de Study Lab. Al final escribe una línea.")),
        line, row(btn(t("Connect Proxmox", "Conectar Proxmox"), () => pve({ action: "connect", line: f.line || "" }), true, { id: "pve-connect", disabled: !!ui.busy })), jobNote(0));
    }
    if (x.isos === undefined && !x.error) { x.isos = []; api({ action: "isos" }, "/api/proxmox").then(j => { ui.pve.isos = j.isos; if (j.isos.length) paint(); }, () => { x.isos = undefined; }); }
    if (x.error === "line") return box(el("h3", "", WAYS[2][1]()), p(pveError("line")), row(btn(t("Paste a new line", "Pegar una línea nueva"), () => { ui.pve.connected = false; paint(); }, true)));
    return box(el("h3", "", t("New virtual machine", "Máquina virtual nueva")), x.error ? el("p", "machine-note bad", pveError(x.error)) : null,
      ...composer("proxmox", (f, body) => [info(t("With a second empty disk of 5 GB. It takes from one to several minutes and you can close this page.", "Con un segundo disco vacío de 5 GB. Tarda entre uno y varios minutos y puedes cerrar esta página.")),
        row(btn(t("Create it", "Crearla"), () => { pve({ ...body(), action: "create" }).then(() => { if (!ui.pveNote) { delete f.name; paint(); } }); }, true, { id: "pve-create", disabled: pveBusy() || x.vms.length >= x.max }),
          x.vms.length ? null : btn(t("Disconnect Proxmox", "Desconectar Proxmox"), () => pve({ action: "disconnect" }), false, { disabled: pveBusy() })), jobNote(0)]));
  }

  function machineCard(m) {
    const vm = m.vm && ui.pve?.vms?.find(v => v.id === m.vm);
    const on = !vm || vm.state === "running" || !vm.state;
    const env = hub.env(), used = env?.machine?.id === m.id, mine = ui.busy.endsWith(":" + m.id), off = !!ui.busy;
    const use = () => act("use:" + m.id, t("Saving…", "Guardando…"), async () => { await hub.api({ action: "configure", config: { mode: "machine", machine: m.id, caps: [] } }); });
    const card = box(el("div", "row", el("h3", "grow", named(m)), pill(vm?.state === "stopped" ? t("Switched off", "Apagada") : m.seen ? used ? t("In use", "En uso") : t("Connected", "Conectada") : t("Not connected", "Sin conectar"), m.seen && vm?.state !== "stopped" ? "ok" : "warn")),
      info([m.os, m.user + "@" + m.host + (m.port === 22 ? "" : ":" + m.port)].filter(Boolean).join(" · ")),
      shownCaps(m.caps),
      installed(m),
      m.seen && !m.caps.includes("root") ? info(t("Without administrator rights: exercises about users, services or disks stay on paper.", "Sin permisos de administrador: los ejercicios de usuarios, servicios o discos se quedan en papel.")) : null,
      row(fromAI && m.seen && on ? btn(t("Use it in Your AI", "Usarlo en Tu IA"), () => back(m.id), true, { disabled: off }) : null,
        env && m.seen && !used && on ? btn(t("Use it in this course", "Usarla en este curso"), use, true, { disabled: off }) : null,
        on ? btn(t("Test", "Probar"), () => act("test:" + m.id, t("Connecting…", "Conectando…"), async () => { await api({ action: "test", id: m.id }); return t("It works.", "Funciona."); }), !m.seen, { disabled: off }) : null,
        ...(vm ? vmButtons(vm) : []),
        m.reset && !m.vm ? btn(t("Back to clean", "Dejar limpia"), () => {
          if (confirm(t("Everything you did on this machine will be deleted. Continue?", "Se borrará todo lo que has hecho en esta máquina. ¿Seguir?")))
            act("reset:" + m.id, t("Cleaning…", "Limpiando…"), async () => { await api({ action: "reset", id: m.id, confirm: m.id }); return t("Clean and ready.", "Limpia y lista."); });
        }, false, { disabled: off }) : null),
      status(mine || ui.last === m.id, "m:" + m.id), vm ? jobNote(vm.id) : null,
      installPanel(m, vm),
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
    ["vm", () => t("Virtual machines", "Máquinas virtuales"), () => t("On this computer, with VirtualBox, VMware, Parallels or libvirt.", "En este ordenador, con VirtualBox, VMware, Parallels o libvirt.")],
    ["proxmox", () => t("On my Proxmox", "En mi Proxmox"), () => t("From an official image or from your own ISO, without opening Proxmox.", "Desde una imagen oficial o desde tu propia ISO, sin abrir Proxmox.")],
    ["own", () => t("One I already have", "Una que ya tengo"), () => t("Any Linux with SSH: a VM, a mini PC, a cloud server.", "Cualquier Linux con SSH: una VM, un mini PC, un servidor en la nube.")],
  ];
  let again = null;
  function addPanel() {
    const tiles = el("div", "tiles ways", WAYS.map(([k, title, text]) => {
      const b = el("button", "tile compact" + (ui.add === k ? " chosen" : ""), el("span", "tile-title", title()), el("span", "tile-text", text()));
      b.type = "button";
      b.dataset.way = k;
      b.dataset.keep = "way:" + k;
      b.setAttribute("aria-expanded", String(ui.add === k));
      b.onclick = () => { Object.assign(ui, { add: ui.add === k ? "" : k, found: null, note: "", bad: false, lastSlot: "" }); paint(); };
      return b;
    }));
    again = () => btn(t("I have run it. Look for it", "Ya la he ejecutado. Buscarla"), () => act("look", t("Looking…", "Buscando…"), async () => {
      const before = ui.list.filter(m => m.seen).length;
      await load();
      if (ui.list.filter(m => m.seen).length <= before) throw Error(t("it is not there yet. Wait a moment and try again.", "todavía no aparece. Espera un momento y vuelve a probar."));
      ui.add = "";
      return t("Connected.", "Conectada.");
    }), true, { disabled: !!ui.busy, id: "look-again" });
    const body = { "": () => null,
      lab: () => box(el("h3", "", WAYS[0][1]()), p(t("In the folder of Study Lab:", "En la carpeta de Study Lab:")), copyBox("echo COMPOSE_PROFILES=lab >> .env\ndocker compose up -d --build"),
        info(t("It has files, users, permissions, network and web. For services, disks or SELinux you need a virtual machine.", "Tiene ficheros, usuarios, permisos, red y web. Para servicios, discos o SELinux hace falta una máquina virtual.")), row(again()), status(slotKeyFor(ui.busy) === "add:lab" || ui.lastSlot === "add:lab", "add:lab")),
      vm: vagrantForm,
      proxmox: proxmoxForm, own: ownForm }[ui.add]();
    const panel = el("div", "stack", el("h2", "", ui.list.length ? t("Another machine", "Otra máquina") : t("Your first machine", "Tu primera máquina")), tiles, body);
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
    if (!ui.found) return box(...first, status(slotKeyFor(ui.busy) === "add:own" || ui.lastSlot === "add:own", "add:own"));
    const secret = field("password", t("Password of ", "Contraseña de ") + user(), "", "password");
    return box(...first, el("h3", "", t("2. Is it this one?", "2. ¿Es esta?")), info(t("Its identity is: ", "Su identidad es: ")), el("code", "wide-code", ui.found.fingerprint),
      info(t("The command below prints the same text. If it differs, do not go on.", "La orden de abajo escribe ese mismo texto. Si es distinto, no sigas.")),
      el("h3", "", t("3. Let Study Lab in", "3. Deja entrar a Study Lab")),
      box(el("strong", "", t("With a command (best)", "Con una orden (lo mejor)")), info(t("Paste it on the machine. It creates the user «study» with administrator rights and leaves the key of this app. Use machines for practice only.", "Pégala en la máquina. Crea el usuario «study» con permisos de administrador y deja la clave de esta app. Usa solo máquinas para practicar.")),
        copyBox(ui.command), row(btn(t("Done, connect", "Hecho, conectar"), () => { f.user = "study"; connect(); }, true, { id: "machine-connect", disabled: !!ui.busy }))),
      box(el("strong", "", t("Or with the password, once", "O con la contraseña, una sola vez")), info(t("It is used now to leave the key and is not stored.", "Se usa ahora para dejar la clave y no se guarda.")), secret,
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
      b.onclick = () => { ui.gear = ui.gear === g ? "" : g; ui.eq = {}; ui.eqFound = null; ui.eqPaste = ""; ui.eqAsked = false; ui.lastSlot = ""; paint(); };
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
          setTimeout(() => document.getElementById("machine-add")?.scrollIntoView?.({ block: "nearest" }), 0);
        }, true, { id: "machine-first-cta" })
        : btn(t("Practise on paper in this course", "Practicar en papel en este curso"), () => act("paper", "", () => hub.api({ action: "configure", config: { mode: "theory", caps: [] } })))))));
    const machines = [...ui.list.map(machineCard), ...(ui.pve?.vms || []).filter(v => !ui.list.some(m => m.vm === v.id)).map(vmCard)];
    if (machines.length) ctx.view.append(el("div", "machine-board", machines));
    ctx.view.append(...[addPanel(), equipment()].filter(Boolean));
    watchJob();
    if (general) return;
    const paper = env.config.mode === "theory";
    const other = detail(t("Other ways", "Otras formas"), env.machine ? row(btn(t("Practise on paper in this course", "Practicar en papel en este curso"), () => act("paper", "", () => hub.api({ action: "configure", config: { mode: "theory", caps: [] } })))) : null,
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
  async function prepare(l) {
    const r = await hub.api({ action: "prepare", lab: l.id, confirm: ctx.id() + ":" + l.id });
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
      try { await prepare(l); note.className = "machine-note"; note.textContent = onMachine ? t("Ready. Enter the machine and solve it.", "Listo. Entra en la máquina y resuélvelo.") : t("Ready. You can solve it now.", "Listo. Ya puedes resolverlo."); }
      catch (e) { note.className = "machine-note bad"; note.textContent = why(e); }
      b.disabled = false;
    }, false, { id: "prepare-" + l.id });
    return el("div", "stack", row(b), note, detail(t("What it does and how to enter", "Qué hace y cómo entrar"), el("ul", "", steps(l).map(x => el("li", "", x))), onMachine ? copyBox(enter(env.machine)) : null));
  }

  // ---- hands-on exam ----
  const PASS = 70;
  const able = () => hub.labs().filter(l => l.checks.length && l.checks.some(c => c.type !== "manual") && hub.stateOf(l).state === "ready");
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
