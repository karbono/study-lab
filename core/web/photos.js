"use strict";
// Photos of the app: which one suits each course and each topic, and who made them.
// All are free to use. A course can also have its own cover, which never leaves this instance.
window.StudyPhotos = (() => {
  // id: [what must stay in view, alt in English, alt in Spanish, title, author, licence, page]
  const list = {
    redhat: ["82% 20%", "Red Hat Summit venue in San Francisco with the Red Hat logo on its front", "Sede del Red Hat Summit en San Francisco, con el logo de Red Hat en la fachada", "Red Hat Summit 2018 IMG 5874 (42513038795)", "titanium22 from TOKYO, Japan", "CC BY-SA 2.0", "https://commons.wikimedia.org/wiki/File:Red_Hat_Summit_2018_IMG_5874_(42513038795).jpg"],
    kubernetes: ["88% 40%", "Kubernetes logo on the screen of a talk", "Logo de Kubernetes en la pantalla de una charla", "Kubernetes talk at Google Cloud Summit", "Raysonho @ Open Grid Scheduler / Grid Engine", "CC0", "https://commons.wikimedia.org/wiki/File:Kubernetes_talk_at_Google_Cloud_Summit.jpg"],
    docker: ["20% 20%", "Docker stand at LinuxCon", "Estand de Docker en LinuxCon", "DockerLinuxConBooth", "Open Grid Scheduler / Grid Engine", "CC BY-SA 4.0", "https://commons.wikimedia.org/wiki/File:DockerLinuxConBooth.jpg"],
    tux: ["50% 28%", "Giant Tux, the Linux penguin, in an association office", "Tux gigante, el pingüino de Linux, en la sede de una asociación", "Le Tux de l'ALDIL lors d'Handitopie (juin 2019)", "Benoît Prieur", "CC0", "https://commons.wikimedia.org/wiki/File:Le_Tux_de_l%27ALDIL_lors_d%27Handitopie_(juin_2019).jpg"],
    openshift: ["60% 30%", "Red Hat stand at Red Hat Summit", "Estand de Red Hat en el Red Hat Summit", "Red Hat Summit 2018 IMG 5902 (29546818718)", "titanium22 from TOKYO, Japan", "CC BY-SA 2.0", "https://commons.wikimedia.org/wiki/File:Red_Hat_Summit_2018_IMG_5902_(29546818718).jpg"],
    keyboard: ["50% 50%", "IBM Model M keyboard", "Teclado IBM Model M", "IBM Model M Spanish Keyboard", "Wilfredo Rodríguez (Wilfredor)", "CC0", "https://commons.wikimedia.org/wiki/File:IBM_Model_M_Spanish_Keyboard.jpg"],
    board: ["50% 45%", "Server motherboard", "Placa base de un servidor", "Dell PowerEdge 500SC ATX motherboard front", "RichardG867", "CC BY-SA 4.0", "https://commons.wikimedia.org/wiki/File:Dell_PowerEdge_500SC_ATX_motherboard_front.jpg"],
    chip: ["50% 50%", "Intel Xeon processor", "Procesador Intel Xeon", "Intel Xeon 4323A795", "Binary Koala", "CC BY-SA 2.0", "https://commons.wikimedia.org/wiki/File:Intel_Xeon_4323A795.jpg"],
    disk: ["40% 50%", "Open hard disk with its platter and head", "Disco duro abierto, con el plato y el cabezal", "Hard disk platters and head", "Mfield , Matthew Field, http://www.photography.mattfield.com", "CC BY-SA 3.0", "https://commons.wikimedia.org/wiki/File:Hard_disk_platters_and_head.jpg"],
    drive: ["50% 35%", "Side view of an open hard disk", "Disco duro abierto visto de lado", "Conner Peripherals CP-2064 - cover removed-4674", "Raimond Spekking", "CC BY-SA 4.0", "https://commons.wikimedia.org/wiki/File:Conner_Peripherals_CP-2064_-_cover_removed-4674.jpg"],
    network: ["50% 50%", "Stack of network switches with cables", "Switches de red apilados, con sus cables", "Cisco switch stack - IMG 0691", "Jemimus", "CC BY 2.0", "https://commons.wikimedia.org/wiki/File:Cisco_switch_stack_-_IMG_0691.jpg"],
    padlock: ["50% 40%", "See-through padlock showing its pins", "Candado transparente que deja ver sus pernos", "SeeThruPadlockClosed", "Simon Speed", "CC0", "https://commons.wikimedia.org/wiki/File:SeeThruPadlockClosed.JPG"],
    crowd: ["40% 60%", "Silhouettes of people at Red Hat Summit", "Siluetas de gente en el Red Hat Summit", "Red Hat Summit 2018 (48921569417)", "titanium22 from TOKYO, Japan", "CC BY-SA 2.0", "https://commons.wikimedia.org/wiki/File:Red_Hat_Summit_2018_(48921569417).jpg"],
    containers: ["35% 45%", "Stacked shipping containers", "Contenedores de carga apilados", "Container 【 25G2 】 KCBU 100005(1) 【 Pictures taken in Japan 】", "Gazouya-japan", "CC BY-SA 4.0", "https://commons.wikimedia.org/wiki/File:Container_%E3%80%90_25G2_%E3%80%91_KCBU_100005(1)_%E3%80%90_Pictures_taken_in_Japan_%E3%80%91.jpg"],
    servers: ["50% 50%", "Lit servers in a data centre", "Servidores iluminados en un centro de datos", "BalticServers data center", "BalticServers.com", "CC BY-SA 3.0", "https://commons.wikimedia.org/wiki/File:BalticServers_data_center.jpg"],
    cables: ["50% 60%", "Cables at the back of a rack", "Cableado por detrás de un rack", "Cable Management Dell 1950", "ShakataGaNai", "CC BY-SA 3.0", "https://commons.wikimedia.org/wiki/File:Cable_Management_Dell_1950.jpg"],
    office: ["60% 45%", "Red Hat office building in Brno", "Edificio de Red Hat en Brno", "Headquarter of Red Hat Czech in Brno, Czech Republic", "Teknoraver", "CC BY-SA 4.0", "https://commons.wikimedia.org/wiki/File:Headquarter_of_Red_Hat_Czech_in_Brno,_Czech_Republic.jpg"],
    datacenter: ["50% 55%", "CERN data centre seen from above", "Centro de datos del CERN visto desde arriba", "Cern datacenter", "Hugovanmeijeren", "CC BY-SA 3.0", "https://commons.wikimedia.org/wiki/File:Cern_datacenter.jpg"],
    desk: ["30% 72%", "Notebook and pencil on a desk", "Cuaderno y lápiz sobre una mesa", "Detalle Departamento de Difusión del IIS-UNAM", "Ehécatl Cabrera", "CC BY-SA 4.0", "https://commons.wikimedia.org/wiki/File:Detalle_Departamento_de_Difusi%C3%B3n_del_IIS-UNAM.jpg"],
    library: ["50% 45%", "Library aisle between bookshelves", "Pasillo de una biblioteca entre estanterías", "SZ Futian 深圳圖書館 Shenzhen Library interior Dec-2017 IX1 stacks bookshelves 01", "FrENdwquymn", "CC BY-SA 4.0", "https://commons.wikimedia.org/wiki/File:SZ_Futian_%E6%B7%B1%E5%9C%B3%E5%9C%96%E6%9B%B8%E9%A4%A8_Shenzhen_Library_interior_Dec-2017_IX1_stacks_bookshelves_01.jpg"],
    lecture: ["50% 60%", "Lecture hall during a talk", "Aula universitaria durante una charla", "LibrePlanet 2014 27", "Lionel Allorge", "CC BY-SA 3.0", "https://commons.wikimedia.org/wiki/File:LibrePlanet_2014_27.jpg"],
    blackboard: ["50% 40%", "Hand pointing at figures on a blackboard", "Una mano señala cifras en una pizarra", "Hand on black chalk board in the gym", "Shixart1985", "CC BY 2.0", "https://commons.wikimedia.org/wiki/File:Hand_on_black_chalk_board_in_the_gym.jpg"],
    map: ["50% 45%", "World map from 1794", "Mapamundi de 1794", "1794 Samuel Dunn Wall Map of the World in Hemispheres - Geographicus - World2-dunn-1794", "Thomas Kitchin", "Public domain", "https://commons.wikimedia.org/wiki/File:1794_Samuel_Dunn_Wall_Map_of_the_World_in_Hemispheres_-_Geographicus_-_World2-dunn-1794.jpg"],
    dictionary: ["55% 55%", "Hands on an open dictionary", "Manos sobre un diccionario abierto", "Young girl touching dictionary pages", "Shixart1985", "CC BY 2.0", "https://commons.wikimedia.org/wiki/File:Young_girl_touching_dictionary_pages.jpg"],
    paint: ["35% 45%", "Watercolour set and brushes", "Acuarelas y pinceles", "New Orleans Square Caricature Artist Tools 2014", "Patrick Pelletier", "CC BY-SA 3.0", "https://commons.wikimedia.org/wiki/File:New_Orleans_Square_Caricature_Artist_Tools_2014.JPG"],
    road: ["50% 60%", "Road at dusk seen from the driver's seat", "Carretera al anochecer vista desde el asiento del conductor", "Car dashboard on highway (Unsplash)", "Arkady Lifshits overdriv3", "CC0", "https://commons.wikimedia.org/wiki/File:Car_dashboard_on_highway_(Unsplash).jpg"],
    kitchen: ["60% 55%", "Knife and chopped parsley on a board", "Cuchillo y perejil picado sobre una tabla", "Messer mit Kräutern und Schneidebrett-20090708-RM-193038", "Ermell", "CC BY-SA 4.0", "https://commons.wikimedia.org/wiki/File:Messer_mit_Kr%C3%A4utern_und_Schneidebrett-20090708-RM-193038.jpg"],
    money: ["60% 45%", "Euro coins on the European flag", "Monedas de euro sobre la bandera europea", "Euro coins (02)", "Lukasz Kobus - European Commission", "CC BY 4.0", "https://commons.wikimedia.org/wiki/File:Euro_coins_(02).jpg"],
    stethoscope: ["50% 55%", "Stethoscope", "Fonendoscopio", "2023 Stetoskop", "Jacek Halicki", "CC BY-SA 4.0", "https://commons.wikimedia.org/wiki/File:2023_Stetoskop.jpg"],
    court: ["40% 45%", "Courtroom", "Sala de un tribunal", "Courtroom in Edinburgh Sheriff Court (2892867378)", "Jonathan Riddell", "CC BY-SA 2.0", "https://commons.wikimedia.org/wiki/File:Courtroom_in_Edinburgh_Sheriff_Court_(2892867378).jpg"],
    flasks: ["60% 55%", "Flasks and test tubes with coloured liquids", "Matraces y tubos de ensayo con líquidos de colores", "Equipment and glassware", "Belikov Maxim", "CC BY 4.0", "https://commons.wikimedia.org/wiki/File:Equipment_and_glassware.jpg"],
    piano: ["50% 55%", "Piano keys", "Teclas de piano", "Closeup of the old broken piano keys", "Shixart1985", "CC BY 2.0", "https://commons.wikimedia.org/wiki/File:Closeup_of_the_old_broken_piano_keys.jpg"],
    code: ["40% 50%", "Source code on a screen", "Código fuente en una pantalla", "Colorful lines of code (Unsplash)", "Ilya Pavlov ilyapavlov", "CC0", "https://commons.wikimedia.org/wiki/File:Colorful_lines_of_code_(Unsplash).jpg"],  };
  const base = "/portable/photos/";
  // [photo, words of the title, is it about computers]. The first four are recognised at once by who studies them.
  const SUBJECTS = [
    ["openshift", /openshift|\bex(180|188|280|288|380)\b/i, true],
    ["kubernetes", /kubernetes|\bk8s\b|\bck(a|ad|s)\b|\bkcna\b/i, true],
    ["docker", /docker|\bdca\b/i, true],
    ["redhat", /red ?hat|\brhel|\brhc(sa|e|a)\b|\bex(200|294)\b/i, true],
    ["tux", /linux|\blpic\b|\blfc[as]\b|unix|ubuntu|debian|fedora|\bbash\b/i, true],
    ["containers", /contenedor|container|podman|devops|ci\/cd/i, true],
    ["padlock", /ciberseg|cyber|hacking|pentest|seguridad inform|security\+|\boscp\b|\bceh\b/i, true],
    ["network", /\bredes\b|network|\bccna\b|\bccnp\b|cisco|telecom/i, true],
    ["datacenter", /\baws\b|azure|\bgcp\b|google cloud|\bcloud\b|\bnube\b|vmware|proxmox|virtualiz|sysadmin|administraci[oó]n de sistemas/i, true],
    ["code", /program|python|javascript|typescript|\bjava\b|\brust\b|golang|\bphp\b|desarroll|developer|\bsql\b|software|\bgit\b|ansible|terraform|machine learning|inteligencia artificial/i, true],
    ["dictionary", /ingl[eé]s|english|franc[eé]s|french|alem[aá]n|german|italian|portugu|\bchin(os?|ese)\b|japon|japanese|idioma|language|gram[aá]tica|grammar|\btoefl\b|\bielts\b|vocabular/i],
    ["court", /derecho|\blaw\b|legal|jur[ií]di|constituci|oposici/i],
    ["money", /econom|contab|account|finan|fiscal|\btax|inversi|invest|marketing|empresa|business/i],
    ["stethoscope", /medic|enfermer|nurs|salud|health|anatom|farmac|primeros auxilios|first aid|psicolog|psycholog/i],
    ["flasks", /qu[ií]mic|chemis|f[ií]sica|physics|biolog|ciencia|science|laborator/i],
    ["blackboard", /matem[aá]t|\bmaths?\b|[aá]lgebra|c[aá]lculo|calculus|estad[ií]stic|statistic|geometr/i],
    ["map", /histor|geograf|geograph|\barte\b.*\bhist|literatur|filosof|philosoph/i],
    ["piano", /m[uú]sic|piano|guitar|solfeo|armon[ií]a/i],
    ["kitchen", /cocina|cook|reposter|gastronom|nutrici|nutrition/i],
    ["paint", /pintura|paint|dibuj|draw|dise[nñ]|design|\barte?\b|fotograf|photograph/i],
    ["road", /conduc|driving|carn[eé]|tr[aá]fico|autoescuela/i],
  ];
  // Topics of a computing course: [id, English, Spanish, photo, words of a chapter title]. The first match wins.
  const TOPICS = [
    ["containers", "Containers and virtual machines", "Contenedores y virtualización", "containers", /contenedor|container|virtual|docker|podman|kubernetes|cl[uú]ster|\bpods?\b|\bhelm\b|\bdeployments?\b|replicasets?|statefulsets?|daemonsets?|namespaces?/i],
    ["security", "Security", "Seguridad", "padlock", /selinux|firewall|cortafuegos|segur|secur|cifr|encrypt|\bgpg\b|\btls\b|\bssl\b|\bssh\b|certifica|auditor|hardening|secrets?\b/i],
    ["storage", "Disks and file systems", "Discos y sistemas de ficheros", "disk", /\bdiscos?\b|\bdisks?\b|\blvm\b|\braid\b|partici|partition|vol[uú]men|volume|storage|almacen|\bswap\b|sistemas? de (ficheros|archivos)|file ?system|mont(ar|aje)|\bmount|\bnfs\b|inod/i],
    ["users", "Users and permissions", "Usuarios y permisos", "crowd", /usuari|\busers?\b|grupos?\b|\bgroups?\b|permis|\bacls?\b|contrase|password|\bsudo\b|cuotas|\bquotas?\b|role based|\brbac\b|propiet|ownership/i],
    ["boot", "Boot and hardware", "Arranque y hardware", "chip", /arran|\bboot|\bgrub|kernel|n[uú]cleo|hardware|runlevel|niveles de ejecuci|\bbios\b|\buefi\b|m[oó]dulo|driver|dispositivo|\bdevices?\b/i],
    ["packages", "Software", "Programas y paquetes", "board", /paquete|package|\brpm\b|\bdnf\b|\byum\b|\bapt\b|dpkg|instalar? |instalaci|install|repositor|software|(bibliotec|librer[ií])as? compartida|shared librar/i],
    ["network", "Networking", "Redes", "network", /\bred(es)?\b(?! ?hat)|network|\bip(v[46])?\b|\bdns\b|\bdhcp\b|\bhttps?\b|\btcp|\bpuertos?\b|\bports?\b|servidor web|web server|proxy|correo|\bmail|\bntp\b|ingress|load balanc|balanceador|\bhora\b|tiempo del sistema/i],
    ["running", "Processes and services", "Procesos y servicios", "servers", /\bproces(os?|s(es)?)\b|servicio|\bservices?\b|systemd|\bcron|comandos? at\b|\bat (command|jobs?)\b|programar? tarea|schedul|\bjobs?\b|\blogs?\b|registros?\b|journal|monitor|rendimiento|performance|prioridad|autoscal|autoescal|resourcequota|limitrange|\bram\b/i],
    ["scripts", "Scripts and code", "Scripts y código", "code", /script|programaci|programming|c[oó]digo|\bcode\b|python|variable|bucle|\bloops?\b|\bgit\b|\bapis?\b|\bjson\b|\byaml\b|ci\/cd|pipeline|\bsql\b|base de datos|database/i],
    ["desktop", "Desktop and printing", "Escritorio e impresión", "office", /\bx11\b|gr[aá]fic|escritorio|desktop|accesib|impres|print|localiza|idioma del sistema/i],
    ["shell", "Command line", "Línea de comandos", "keyboard", /l[ií]nea de|command|comando|[oó]rdenes|terminal|\bshell\b|\bbash\b|ficher|archivo|\bfiles?\b|directorio|director(y|ies)|\btext|\bvim?\b|editor|tuber|\bpipes?\b|filtr|filter|flujo|stream|expresiones|regex|redirec|b[uú]squeda|buscar|\bfind\b|\bgrep\b|ayuda|\bhelp\b|enlaces|\blinks?\b/i],
  ];
  // Groups of the official EX200 list.
  const OBJECTIVES = { tools: "keyboard", sw: "board", script: "code", ops: "chip", storage: "disk", fs: "drive", deploy: "servers", net: "network", users: "crowd", sec: "padlock", containers: "containers" };

  const has = id => Object.hasOwn(list, id);
  const words = c => [c?.title, c?.id, c?.examCode].filter(Boolean).join(" ");
  const subject = c => SUBJECTS.find(x => x[1].test(words(c)));
  // The one the learner chose, a photo everybody recognises, a picture of the material or one that suits the subject.
  function cover(c) {
    const own = c?.cover;
    if (own?.photo && has(own.photo)) return { id: own.photo, focus: own.focus };
    if (own?.file && !own.found) return { file: own.file, focus: own.focus };
    const found = subject(c);
    if (found) return { id: found[0] };
    if (own?.file) return { file: own.file, focus: own.focus };
    const n = [...(c?.id || "")].reduce((x, ch) => (x * 31 + ch.charCodeAt(0)) >>> 0, 7);
    return { id: ["desk", "library", "lecture"][n % 3] };
  }
  const src = (photo, big) => photo.file || base + photo.id + (big ? "" : "-s") + ".webp";
  // Decorative unless it asks for a description. A photo that does not load leaves the colour of the course.
  function img(photo, { big = false, lang = "", cls = "" } = {}) {
    const x = document.createElement("img"), info = list[photo.id];
    x.alt = lang && info ? info[lang === "es" ? 2 : 1] : "";
    x.decoding = "async";
    if (cls) x.className = cls;
    if (big) x.fetchPriority = "high"; else x.loading = "lazy";
    x.style.objectPosition = photo.focus || info?.[0] || "50% 40%";
    x.addEventListener("error", () => {
      if (big && !photo.file && !x.dataset.small) { x.dataset.small = "1"; x.src = src(photo); } else x.remove();
    });
    x.src = src(photo, big);
    return x;
  }
  // Chapters by topic, only when most of them clearly belong to one. Otherwise the course keeps its plain list.
  function topics(units, course) {
    const about = subject(course);
    if (units.length < 4 || (about && !about[2])) return null;
    // A word of the course title that half of the chapters repeat does not tell them apart.
    const usual = (String(course?.title || "").toLowerCase().match(/[\p{L}\d]{4,}/gu) || [])
      .filter(w => units.filter(u => u.title.toLowerCase().includes(w)).length > units.length / 4);
    const own = title => usual.reduce((x, w) => x.replace(new RegExp("(?<![\\p{L}\\d])" + w + "(?![\\p{L}\\d])", "giu"), " "), title);
    const groups = new Map();
    let known = 0;
    for (const u of units) {
      const found = TOPICS.find(x => x[4].test(own(u.title))) || TOPICS.find(x => x[4].test(u.title));
      if (found) known++;
      // What comes before the first topic is the introduction.
      const [id, en, es, photo] = found || (known ? ["other", "The rest", "Lo demás", "desk"] : ["intro", "To begin with", "Para empezar", "lecture"]);
      if (!groups.has(id)) groups.set(id, { id, en, es, photo: { id: photo }, units: [] });
      groups.get(id).units.push(u);
    }
    if (known < units.length * (about ? .6 : .75) || groups.size < (about ? 2 : 3)) return null;
    // The rest goes last. Topics keep the order in which the course reaches them.
    return [...groups.values()].sort((a, b) => (a.id === "other") - (b.id === "other"));
  }
  return { list, cover, img, src, topics, subject: c => !!subject(c)?.[2], objective: id => ({ id: OBJECTIVES[id] || "servers" }) };
})();
