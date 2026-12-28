"use strict";
((root, grade) => {
  const language = lang => (en, es) => lang === "es" ? es : en;
  const code = s => "`" + s + "`";
  // Scope flags to their tool. A short flag can mean something entirely different elsewhere.
  const dict = {};
  function add(scope, rows) {
    for (const line of rows.trim().split("\n")) {
      const [names,en,es] = line.split(":");
      for (const tool of scope.split(" ")) for (const name of names.split(" ")) dict[tool+" "+name] = [en,es];
    }
  }
  add("", `
for:Repeat something for each item:Repite algo con cada elemento
c:Ask the command-line assistant:Pregunta al asistente de la terminal
sshd:Run or check the SSH server:Ejecuta o comprueba el servidor SSH
uptime:Check uptime and load averages:Consulta el tiempo de actividad y la carga
free:Inspect memory use:Consulta el uso de memoria
history:Inspect previous commands:Consulta las órdenes anteriores
rd.break:Stop early during boot:Detén el arranque en una fase temprana
nice:Start a process with adjusted priority:Arranca un proceso con prioridad ajustada
systemd-analyze:Inspect systemd configuration:Examina la configuración de systemd
grubby:Manage kernel boot entries:Gestiona las entradas de arranque del kernel
subscription-manager:Manage system registration:Gestiona el registro del sistema
lsmod:List loaded kernel modules:Lista los módulos del kernel cargados
showmount:Inspect NFS exports:Consulta los recursos NFS exportados
apachectl:Control Apache:Controla Apache
tty:Identify the terminal:Identifica el terminal
sudo:Run as another user, usually root:Ejecuta como otro usuario, normalmente root
pwd:Print the full path of the current directory:Muestra la ruta completa del directorio actual
cd:Change directory:Cambia de directorio
ls:List directory entries:Lista el contenido del directorio
cat:Print file contents:Muestra el contenido de los ficheros
touch:Update timestamps or create an empty file:Actualiza las fechas o crea un fichero vacío
mkdir:Create directories:Crea directorios
rmdir:Remove empty directories:Elimina directorios vacíos
rm:Remove files:Elimina ficheros
cp:Copy files:Copia ficheros
mv:Move or rename files:Mueve o renombra ficheros
ln:Create a link:Crea un enlace
chmod:Change access permissions:Cambia los permisos de acceso
chown:Change ownership:Cambia el propietario
chgrp:Change the owning group:Cambia el grupo propietario
setfacl:Edit access control lists:Modifica las listas de control de acceso
id:Show user and group identities:Muestra la identidad y los grupos del usuario
who:List logged-in users:Lista los usuarios con sesión abierta
useradd:Create an account:Crea una cuenta
usermod:Change an existing account:Modifica una cuenta existente
groupadd:Create a group:Crea un grupo
chage:Manage password expiry:Gestiona la caducidad de la contraseña
passwd:Change a password:Cambia una contraseña
visudo:Edit or validate sudo permissions:Edita o valida los permisos de sudo
su:Switch user:Cambia de usuario
head:Read the first lines:Lee las primeras líneas
tail:Read the last lines:Lee las últimas líneas
grep:Select matching lines:Selecciona líneas por patrón
awk:Process records by field:Procesa registros por campos
cut:Extract columns:Extrae columnas
sort:Order lines:Ordena líneas
uniq:Group adjacent identical lines:Agrupa líneas iguales consecutivas
wc:Count lines, words or bytes:Cuenta líneas, palabras o bytes
find:Locate files by criteria:Busca ficheros según condiciones
file:Identify file types:Identifica tipos de fichero
tar:Pack or unpack files:Agrupa o extrae ficheros
sed:Transform a stream of text:Transforma un flujo de texto
echo:Write text:Escribe texto
printf:Write formatted text:Escribe texto con formato
man:Read a manual page:Consulta una página del manual
mandb:Update the manual index:Actualiza el índice del manual
vim:Edit text:Edita texto
dnf yum apt:Manage software packages:Gestiona paquetes de software
rpm:Manage RPM packages:Gestiona paquetes RPM
flatpak:Manage packaged applications:Gestiona aplicaciones empaquetadas
ps top:Inspect processes:Consulta los procesos
pgrep:Find processes by pattern:Busca procesos por patrón
kill:Send a signal to a process:Envía una señal a un proceso
uname:Show system information:Muestra datos del sistema
date:Show or set the date and time:Consulta o ajusta la fecha y la hora
hostnamectl:Manage the host name:Gestiona el nombre del equipo
timedatectl:Manage the clock and time zone:Gestiona el reloj y la zona horaria
crontab:Manage scheduled jobs:Gestiona tareas programadas
systemctl:Manage systemd units:Gestiona unidades de systemd
journalctl:Read the system journal:Consulta el registro del sistema
logger:Write a log message:Escribe un mensaje en el registro
tuned-adm:Manage performance profiles:Gestiona perfiles de rendimiento
ssh:Open a secure remote session:Abre una sesión remota segura
ssh-keygen:Manage SSH keys:Gestiona claves SSH
ssh-copy-id:Install a public SSH key:Instala una clave pública SSH
scp:Copy files over SSH:Copia ficheros por SSH
rsync:Synchronise files:Sincroniza ficheros
ip:Inspect or change networking:Consulta o cambia la red
show:Inspect network device state:Consulta el estado del equipo de red
ss:Inspect network sockets:Consulta los sockets de red
nmcli:Manage NetworkManager connections:Gestiona conexiones de NetworkManager
firewall-cmd:Manage firewalld rules:Gestiona reglas de firewalld
curl:Transfer data using a URL:Transfiere datos mediante una URL
lsblk:List block devices:Lista dispositivos de bloques
df:Check filesystem space:Consulta el espacio del sistema de ficheros
mount:Mount a filesystem:Monta un sistema de ficheros
umount:Unmount a filesystem:Desmonta un sistema de ficheros
findmnt:Inspect mounts:Consulta los puntos de montaje
parted:Manage partitions:Gestiona particiones
mkfs.xfs:Create an XFS filesystem:Crea un sistema de ficheros XFS
mkfs.ext4:Create an ext4 filesystem:Crea un sistema de ficheros ext4
resize2fs:Resize an ext filesystem:Ajusta el tamaño de un sistema de ficheros ext
xfs_growfs:Expand a mounted XFS filesystem:Amplía un sistema de ficheros XFS montado
getfacl:Read file access control lists:Consulta las listas de control de acceso de los ficheros
which:Locate an executable on the search path:Localiza un ejecutable en la ruta de búsqueda
black:Format Python source code:Da formato al código Python
sha256sum:Compute or check a SHA-256 digest:Calcula o comprueba una suma SHA-256
lsof:List open files:Lista los ficheros abiertos
mkswap:Initialise swap space:Prepara espacio de intercambio
swapon:Enable or inspect swap:Activa o consulta el intercambio
pvcreate:Initialise physical volumes:Prepara volúmenes físicos
vgcreate:Create a volume group:Crea un grupo de volúmenes
lvcreate:Create a logical volume:Crea un volumen lógico
lvextend:Grow a logical volume:Amplía un volumen lógico
semanage:Manage persistent SELinux policy settings:Gestiona ajustes persistentes de SELinux
restorecon:Restore default SELinux labels:Restaura las etiquetas predeterminadas de SELinux
setenforce:Change SELinux enforcement until reboot:Cambia el modo de SELinux hasta el reinicio
setsebool:Change an SELinux boolean:Cambia un booleano de SELinux
getsebool:Read SELinux booleans:Consulta booleanos de SELinux
ausearch:Search audit records:Busca en el registro de auditoría
oc:Work with an OpenShift cluster:Accede a un clúster de OpenShift
kubectl:Work with a Kubernetes cluster:Accede a un clúster de Kubernetes
docker podman:Manage containers and images:Gestiona contenedores e imágenes
git:Track changes in a repository:Gestiona cambios en un repositorio
ansible:Run a task on hosts:Ejecuta una tarea en equipos
ansible-playbook:Run an Ansible playbook:Ejecuta un playbook de Ansible
terraform tofu:Manage infrastructure as code:Gestiona infraestructura como código
select:Choose columns or expressions to return:Elige las columnas o expresiones que devuelve la consulta
insert:Add rows:Añade filas
update:Change rows:Modifica filas
delete:Delete rows:Elimina filas
>:Redirect output, overwriting:Redirige la salida y sobrescribe
>>:Append output:Añade la salida al final
|:Feed output to the next command:Pasa la salida a la orden siguiente
&&:Continue only on success:Continúa solo si ha funcionado`);
  add("oc kubectl", `
get:Read resources without changing them:Consulta recursos sin modificarlos
describe:Inspect details and events:Consulta detalles y eventos
apply:Apply a manifest:Aplica un manifiesto
logs:Read container logs:Lee registros del contenedor
delete:Remove resources:Elimina recursos
create:Create a resource:Crea un recurso
-n --namespace:Limit the query to this namespace:Limita la consulta a este espacio de nombres
-o --output:Choose the output format:Elige el formato de salida
-f --filename:Read a manifest from a file:Lee un manifiesto de un fichero
-l --selector:Filter by label:Filtra por etiqueta
-A --all-namespaces:Include all namespaces:Incluye todos los espacios de nombres
configmap cm configmaps:Configuration data for applications:Datos de configuración para aplicaciones
deployments deployment deploy:Workloads managed as replicas:Aplicaciones gestionadas mediante réplicas
pod pods po:Groups of containers:Grupos de contenedores
route routes:External access to a service:Acceso externo a un servicio
yaml:Use YAML format:Usa el formato YAML`);
  add("oc.logs kubectl.logs docker.logs podman.logs","-f --follow:Follow new log entries as they arrive:Sigue las nuevas entradas del registro en tiempo real");
  add("oc.logs kubectl.logs","-p --previous:Read the previous container log:Lee el registro del contenedor anterior");
  add("docker.build podman.build","-f --file:Choose the build file:Elige el fichero de construcción");
  add("oc", "project:Read or switch the active project:Consulta o cambia el proyecto activo\n-q --short:Show just the project name:Muestra solo el nombre del proyecto");
  add("","traceroute:Trace the hops toward a destination:Sigue los saltos hasta un destino");
  add("traceroute","-n:Skip reverse name lookups:Evita la resolución inversa de nombres");
  add("docker podman", `
run:Create and start a container:Crea y arranca un contenedor
ps:List containers:Lista contenedores
images:List images:Lista imágenes
build:Build an image:Construye una imagen
exec:Run inside a container:Ejecuta dentro de un contenedor
logs:Read container output:Consulta la salida del contenedor
stop:Stop a running container:Detén un contenedor en ejecución
rm:Remove a container:Elimina un contenedor
rmi:Remove an image:Elimina una imagen
compose:Work with services defined together:Trabaja con los servicios definidos en conjunto
network:Manage container networks:Gestiona redes de contenedores
volume:Manage persistent volumes:Gestiona volúmenes persistentes
pull:Download an image:Descarga una imagen
tag:Give an image another name:Asigna otro nombre a una imagen
inspect:Read object metadata:Consulta los metadatos del objeto
cp:Copy files between the host and a container:Copia ficheros entre el equipo y un contenedor
stats:Check container resource usage:Consulta el consumo de recursos de los contenedores
save:Export an image to an archive:Exporta una imagen a un archivo
-d --detach:Run in the background:Ejecuta en segundo plano
-p --publish:Map a host port to a container port:Asocia un puerto del equipo al del contenedor
--name:Assign a container name:Asigna un nombre al contenedor
-v --volume:Mount a volume:Monta un volumen
--rm:Remove on exit:Elimina al terminar`);
  add("git", `
switch checkout:Switch branches:Cambia de rama
add:Stage changes:Prepara cambios
commit:Record staged changes:Guarda los cambios preparados
status:Inspect pending changes:Consulta cambios pendientes
log:Show history:Muestra el historial
branch:Manage branches:Gestiona ramas
clone:Copy a repository:Copia un repositorio
diff:Compare changes line by line:Compara cambios línea a línea
restore:Recover file contents or unstage changes:Recupera ficheros o retira cambios del área de preparación
fetch:Download remote history without merging it:Descarga el historial remoto sin fusionarlo
merge:Combine histories:Combina historiales
stash:Set changes aside or recover them:Aparta cambios o recupéralos
tag:Work with named revisions:Trabaja con versiones etiquetadas
remote:Manage links to other repositories:Gestiona conexiones con otros repositorios
cherry-pick:Apply a specific commit:Aplica un commit concreto
init:Initialise a repository:Inicializa un repositorio
blame:Find the last change to each line:Localiza el último cambio de cada línea
reflog:Trace recent movements of a reference:Rastrea los movimientos recientes de una referencia
clean:Deal with untracked files:Trabaja con los ficheros sin seguimiento
pull:Download and integrate remote changes:Descarga e integra cambios remotos
reset:Reset the current revision or staged files:Restablece la revisión actual o los ficheros preparados
push:Send commits to a remote:Envía commits a un repositorio remoto
-m --message:Specify the message:Indica el mensaje`);
  add("git.switch","-c --create:Create the new branch:Crea la rama nueva");
  add("git.checkout","-b:Create the new branch:Crea la rama nueva");
  add("systemctl", `
enable:Enable automatic activation:Activa el arranque automático
disable:Disable automatic activation:Desactiva el arranque automático
--now:Also perform the action immediately:Aplica también el cambio ahora
start:Start now:Arranca ahora
stop:Stop now:Para ahora
restart:Stop and start again:Reinicia la unidad
status:Show unit state:Muestra el estado de la unidad
is-active:Check whether it is running:Comprueba si está en marcha
is-enabled:Check automatic activation:Comprueba el arranque automático
set-default:Choose the default boot target:Elige el objetivo de arranque predeterminado
daemon-reload:Reread unit files:Vuelve a leer las unidades
reload:Reload service configuration:Recarga la configuración del servicio`);
  add("journalctl","-u --unit:Filter by unit:Filtra por unidad\n-p --priority:Filter by priority:Filtra por prioridad\n-b:Filter by boot:Filtra por arranque");
  add("ansible ansible-playbook","-i --inventory:Choose the host inventory:Elige el inventario de equipos\n--check:Simulate changes:Simula los cambios");
  add("ansible","-m:Select the module:Selecciona el módulo\n-a:Pass module arguments:Pasa parámetros al módulo");
  add("terraform tofu",`
validate:Check the configuration for errors:Comprueba si hay errores en la configuración
fmt:Work with the standard configuration format:Revisa el formato estándar de la configuración
destroy:Remove managed infrastructure:Elimina la infraestructura gestionada
workspace:Manage separate states:Gestiona estados separados
import:Bring an existing resource into the state:Incorpora un recurso existente al estado`);
  add("terraform tofu","init:Initialise the directory:Prepara el directorio\nplan:Preview changes:Anticipa los cambios\napply:Apply changes:Aplica cambios\nstate:Inspect or manage saved state:Consulta o gestiona el estado guardado\noutput:Read output values:Consulta valores de salida");
  add("select update delete insert","from:Specify the source table:Indica la tabla de origen\nwhere:Filter rows:Filtra filas\ncount(*):Count rows:Cuenta filas\norder:Introduce sorting:Indica la ordenación\njoin:Combine tables:Combina tablas");
  add("ln","-s:Make a symbolic link:Crea un enlace simbólico\n-f:Replace an existing destination:Sustituye el destino existente\n-n:Do not follow a destination symlink to a directory:No sigas el enlace de destino a un directorio");
  add("id","-G:List group IDs:Lista identificadores de grupo\n-n:Show names instead of numbers:Muestra nombres en lugar de números");
  add("head tail","-n:Specify the line count:Indica el número de líneas");
  add("mkdir","-p:Create missing parent directories:Crea los directorios superiores que falten");
  add("usermod useradd","-G:Specify supplementary groups:Indica grupos adicionales\n-u:Specify the user ID:Indica el identificador de usuario");
  add("usermod","-a:Append without dropping existing groups:Añade sin quitar grupos existentes");
  add("ssh","-p:Specify the remote port:Indica el puerto remoto");
  add("ip","addr a:Inspect or manage IP addresses:Consulta o gestiona direcciones IP\nroute:Inspect or manage routes:Consulta o gestiona rutas");
  add("nmcli","con connection:Manage connection profiles:Gestiona perfiles de conexión\nmod modify:Edit a profile:Modifica un perfil\nup:Activate the profile:Activa el perfil");
  add("firewall-cmd","--permanent:Save for future reloads:Guarda para futuras recargas\n--reload:Load saved rules:Carga las reglas guardadas\n--add-port:Allow a port:Permite un puerto\n--add-service:Allow a service:Permite un servicio");
  add("lvcreate lvextend","-L:Specify size:Indica el tamaño\n-l:Specify extents:Indica el número de extensiones");
  add("lvcreate","-n:Name the volume:Asigna nombre al volumen");
  add("lvextend","-r:Resize the filesystem too:Ajusta también el sistema de ficheros");
  add("setsebool","-P:Keep the change after reboot:Conserva el cambio tras reiniciar");
  add("semanage","fcontext:Manage path labelling rules:Gestiona reglas de etiquetado de rutas\nport:Manage port labels:Gestiona etiquetas de puertos\n-a:Add a rule:Añade una regla\n-t:Specify the SELinux type:Indica el tipo de SELinux");
  add("restorecon","-R:Visit subdirectories:Recorre los subdirectorios\n-v:Show changes:Muestra los cambios");
  add("dnf yum apt","install:Install packages:Instala paquetes\nremove:Remove packages:Elimina paquetes\nprovides:Find the package supplying a file:Busca el paquete que proporciona un fichero\n-y:Answer yes automatically:Responde que sí automáticamente");
  add("systemctl","reboot:Restart the machine:Reinicia el equipo\nmask:Prevent activation:Impide el arranque\nunmask:Allow activation again:Permite de nuevo el arranque\nisolate:Switch to a target now:Cambia de objetivo ahora\n--failed:List failed units:Lista unidades fallidas");
  add("ls","-l:Show details:Muestra los detalles\n-a:Include hidden files:Incluye los ficheros ocultos\n-d:Show the directory itself:Muestra el propio directorio");
  add("grep","-i:Ignore case:Ignora mayúsculas y minúsculas\n-E:Use extended regular expressions:Usa expresiones regulares extendidas\n-v:Select lines that do not match:Selecciona las líneas que no coinciden");
  add("find","-type:Match by file type:Filtra por tipo de fichero\n-perm:Match by permissions:Filtra por permisos\n-user:Match by owner:Filtra por propietario\n-name:Match by name:Filtra por nombre");
  add("tar","-c:Create an archive:Crea un archivo\n-z:Compress with gzip:Comprime con gzip\n-f:Specify the archive:Indica el archivo\n-x:Extract files:Extrae ficheros\n-t:List contents:Lista el contenido");
  add("man","-k:Search descriptions:Busca en las descripciones\n-f:Look up an exact page name:Busca el nombre exacto de una página");
  add("ansible-vault","encrypt:Protect the contents of a file:Protege el contenido de un fichero\nview:Read a protected file without editing it:Consulta un fichero protegido sin editarlo");
  add("pip pip3","install:Install Python packages:Instala paquetes de Python\nuninstall:Remove Python packages:Desinstala paquetes de Python\nfreeze:List installed versions for reproduction:Lista las versiones instaladas para reproducir el entorno\nshow:Read package metadata:Consulta los datos de un paquete");
  add("","python3:Run the Python interpreter:Ejecuta el intérprete de Python\nnc:Check a network connection:Comprueba una conexión de red");
  add("python3","-m:Run a module:Ejecuta un módulo\n-c:Run code supplied as an argument:Ejecuta código pasado como argumento\n--version:Display the interpreter version:Muestra la versión del intérprete");
  add("mount","-a:Mount entries from fstab:Monta las entradas de fstab\n-o:Specify mount options:Indica opciones de montaje");
  add("crontab","-l:List jobs:Lista tareas\n-e:Edit jobs:Edita tareas\n-u:Specify the user:Indica el usuario");
  add("ss","-l:Show listening sockets:Muestra sockets en escucha\n-n:Use numeric addresses:Usa direcciones numéricas\n-t:Include TCP:Incluye TCP\n-u:Include UDP:Incluye UDP\n-p:Show processes:Muestra procesos");
  const token = /[\p{L}\d_]+(?:[./-][\p{L}\d_]+)*/gu;
  const tokens = s => s.match(token) || [];
  const stop = new Set("this that then with from your have into what which when they will should before after about show print list only using there their first each does more than also file make how the and for use you are not can its has que por del las los una con para como este esta estos estas pero cada entre sobre desde muestra solo cuando donde hace usar qué cómo sin really very tus use each into just same sure start set write add look one two get open need now configure change".split(" "));
  const terms = s => [...new Set(tokens(s).filter(x => x.length>2 && !stop.has(x.toLowerCase())))];
  const clean = s => (Array.isArray(s)?s.join(" "):String(s??"")).replace(/\*\*|\x60/g,"").replace(/^(What it is|Qué es):\s*/i,"").trim();
  function toolIndex(words) {
    if(words[0]!=="sudo") return 0;
    let i=1;
    while(words[i]?.startsWith("-")) {
      const flag=words[i++];
      if(flag==="--") break;
      if(/^(?:-[ugChpRT]|--user|--group|--host|--prompt|--chroot|--command-timeout)$/.test(flag)) i++;
    }
    return words[i]?i:0;
  }
  function read(item,lang) {
    const a = String(item.answer || item.solution || "").trim(), q = clean(item.question || item.task || item.front || item.title || "");
    const first = a.split("\n").find(x => x.trim() && !/^\s*#/.test(x)) || a;
    const words = [];
    for (const word of grade.words(first)) {
      if (["|",";","&&","||","&"].includes(word)) break;
      words.push(word);
    }
    const head=words[toolIndex(words)]||"", tool=head.toLowerCase();
    const explicit=["command","cmd"].includes(item.kind);
    const sql=/^(?:select\s+.+\s+from|insert\s+into|update\s+\S+\s+set|delete\s+from)\b/i.test(first);
    const prose=/^\w+ (?:es|is|without|means|significa|are|son|uses|usa|returns|devuelve) /i.test(a) || !explicit && /^\w+ (?:the|your|a|an|una?) /i.test(a) ||
      !explicit && !sql && (head!==tool || /[.!?]$/.test(first) && !/ (?:-|\.|\/)/.test(first));
    const cmd=item.kind!=="text" && !prose && (dict[" "+tool] || explicit && !/^(?:Add |In |GRUB:)/.test(first));
    const part = cmd && grade.parse(first)[0];
    return {a,q,words,tool,part,t:language(lang)};
  }
  // Preparing the ground or looking at the result is not what an exercise is about, unless it asks for it.
  const PREP = /^(?:(?:dnf|yum|apt|apt-get) (?:-\S+ )*install|mkdir|cat|ls|echo|cd|rpm|systemctl (?:daemon-reload|status)|ssh|set|export)\b/;
  const usage=["Read the command’s built-in help","Consulta la ayuda de la propia orden"];
  const asksHelp=(words,at)=>words.length===at+2 && words[at+1]==="--help";
  function orders(a) {
    const out = [];
    let until = "";
    for (const line of a.split("\n")) {
      if (until) { if (line.trim()===until) until = ""; continue; }
      if (!line.trim() || /^\s*#/.test(line)) continue;
      until = /(?<!<)<<(?!<)-?\s*['"]?([a-zA-Z_]\w*)/.exec(line)?.[1] || "";
      let words = [];
      for (const {t:w,op} of [...grade.shellWords(line.replace(/^\s*\$\s+/,"")),{t:";",op:true}]) {
        if (!op || !["|",";","&&","||","&"].includes(w)) { words.push(w); continue; }
        // The frame of a loop or a group is not a command.
        while (/^(?:[{}()]|do|done|then|else|fi|if|while|!)$/.test(words[0])) words.shift();
        if (words.length && !/^\d?[<>&]/.test(words[0])) out.push(words);
        words = [];
      }
    }
    return out.map((words,n) => {
      const at = toolIndex(words), tool = (words[at] || "").toLowerCase();
      const sub = ["oc","kubectl"].includes(tool) ? grade.parse(words.slice(at).join(" "))[0]?.sub : words[at+1];
      const sql = ["select","insert","update","delete"].includes(tool);
      const action = sub && !sub.startsWith("-") && !sql && dict[tool+" "+sub];
      return {n,words,at,tool,sub,sql,action,desc:asksHelp(words,at)?usage:action || dict[" "+tool],line:words.join(" ")};
    }).filter((c,i,list) => c.desc || !list.some(x => x.desc) && !c.n);
  }
  function order(item,a,q,t) {
    const all = orders(a), asked = " "+q.toLowerCase()+" ", installs = /\binstal|package|paquete/i.test(q);
    if (!all.length) return [];
    const weigh = c => c.words.filter(w => w.length>2 && asked.includes(w.toLowerCase().replace(/^-+/,""))).length*2 + Number(asked.includes(" "+c.tool+" "))*3 - (PREP.test(c.line.replace(/^sudo /,"")) && !(installs && /install/.test(c.line)) ? 6 : 0);
    const main = all.reduce((best,c) => weigh(c)>weigh(best) ? c : best), {words,at,tool,sub,sql,action} = main;
    const start = at+1, parsed=grade.parse(words.slice(at).join(" "))[0];
    const opt = flag => parsed?.options.find(o => o.flag===flag)?.value, last = code(words.at(-1));
    const named = [...new Set(words.slice(start+Number(!!action)))].filter(w => !w.startsWith("-") && /[\p{L}\d]/u.test(w) && w.length>1 && w.length<38 && !/^(from|where)$/i.test(w) && asked.includes(w.toLowerCase())).slice(0,3).map(code).join(", ");
    const table = words.find((w,i) => i>0 && /^from$/i.test(words[i-1])), kube = ["oc","kubectl"].includes(tool);
    const does = [...new Map(all.filter(c => c.desc).map(c => [c.desc[0],t(...c.desc)])).values()];
    const out = [];
    // First, what has to happen, without naming the tool.
    if (does.length>1) out.push(t("It takes several steps:","Hacen falta varios pasos:")+"\n"+does.slice(0,4).map((x,i) => (i+1)+". "+x).join("\n")+(named?"\n"+t("The main one works on ","El principal actúa sobre ")+named+".":""));
    else if(tool==="man" && ["-k","-f","1","5"].includes(sub)) {
      if(sub==="-k") out.push(t("Search the descriptions by keyword, even if the page name is unknown.","Busca por palabra clave en las descripciones aunque no conozcas el nombre de la página."));
      if(sub==="-f") out.push(t("Look up the short descriptions of pages with that exact name.","Busca las descripciones breves de las páginas que tienen ese nombre exacto."));
      if(sub==="1" || sub==="5") out.push(t("Choose the manual section for ","Elige la sección del manual de ")+(sub==="1"?t("user commands.","órdenes de usuario."):t("file formats.","formatos de fichero.")));
    }
    else if(tool==="firewall-cmd") {
      const flags=words.map(w=>w.split("=")[0]);
      const op=flags.find(f=>/^--(?:add|remove|query)-(?:port|service|source|rich-rule)$/.test(f));
      if(op) {
        const action=op.startsWith("--add")?t("Add","Añade"):op.startsWith("--remove")?t("Remove","Quita"):t("Check","Consulta");
        const kind=op.endsWith("-port")?t("a port and protocol","un puerto y su protocolo"):op.endsWith("-service")?t("a named service","un servicio por nombre"):op.endsWith("-source")?t("a source address","una dirección de origen"):t("a rich rule","una regla enriquecida");
        out.push(action+" "+kind+(flags.includes("--permanent")?t(" in the saved firewall configuration."," en la configuración permanente del cortafuegos."):t(" in the active firewall rules."," en las reglas activas del cortafuegos.")));
      } else if(flags.includes("--reload")) out.push(t("Load the saved firewall configuration.","Carga la configuración guardada del cortafuegos."));
    }
    else if(tool==="echo" && words.includes(">>")) out.push(t("Add a line to the destination without replacing its contents.","Añade una línea al destino sin sustituir el contenido anterior."));
    else if(tool==="echo" && words.includes(">")) out.push(t("Direct the text into the destination, replacing its contents.","Dirige el texto al destino y sustituye su contenido anterior."));
    else if (kube && sub==="get") {
      const [,id] = parsed?.args || [], needs = [id && t("its name, ","su nombre, ")+code(id),opt("-n") && t("the project","el proyecto"),opt("-o") && t("the output format","el formato de salida")].filter(Boolean);
      if (words.some(w=>w==="-A" || w==="--all-namespaces")) needs.push(t("all namespaces","todos los espacios de nombres"));
      if (words.some(w=>/^--sort-by[=]?/.test(w))) needs.push(t("the field to sort by","el campo por el que ordenar"));
      out.push(t("You only read here, nothing changes. ","Aquí solo consultas, no cambias nada. ")+t("Say what kind of resource you want","Di qué tipo de recurso buscas")+needs.map((x,i) => (i===needs.length-1 ? t(" and "," y ") : ", ")+x).join("")+".");
    }
    else if (["docker","podman"].includes(tool) && sub==="image" && words[start+1]==="prune") {
      out.push(words.some(w=>w==="-a" || w==="--all") ?
        t("Include every image unused by containers, even tagged images.","Incluye todas las imágenes que no use ningún contenedor, incluso las etiquetadas.") :
        t("Limit cleanup to dangling images.","Limita la limpieza a las imágenes colgantes."));
    }
    else if (tool==="oc" && sub==="project" && words.includes("-q")) out.push(t("You need just the active project name, without the server address.","Necesitas solo el nombre del proyecto activo, sin la dirección del servidor."));
    else if (tool==="select" && table) out.push(t("Read from ","Consulta ")+code(table)+t(". Separate the fields to return from the conditions on rows.",". Separa los campos que quieres ver de las condiciones que deben cumplir las filas.")+(/count\(/i.test(a)?t(" Count matching rows."," Cuenta las filas que coinciden."):""));
    else if (tool==="systemctl" && sub==="enable" && words.includes("--now")) out.push(t("Make sure the service runs now and after reboot.","El servicio debe arrancar ahora y también al reiniciar.")+" "+last);
    else if (tool==="git" && ["switch","checkout"].includes(sub) && / -(?:c|b) /.test(a)) out.push(t("Create the branch and switch to it in one step.","Crea la rama y cambia a ella en el mismo paso.")+" "+last);
    else if (["docker","podman"].includes(tool) && sub==="run" && opt("-p")) out.push(t("For the container port mapping, put the host port first.","Para publicar el puerto del contenedor, coloca primero el puerto del equipo."));
    else if (tool==="chmod" && /^\d+$/.test(sub)) out.push(t("Separate owner, group and other permissions for ","Separa los permisos de propietario, grupo y otros en ")+last+".");
    else if (tool==="id" && words.includes("-Gn")) out.push(t("You want group names, not numeric identifiers.","Busca los nombres de tus grupos en lugar de sus identificadores numéricos."));
    else if (main.desc) out.push(t("You need a command that does this: ","Busca una orden que haga esto: ")+t(...main.desc).replace(/^./,c => c.toLowerCase())+"."+(named?" "+t("Use it with ","Úsala con ")+named+".":""));
    // Then the tool, and what its options do, without giving the letters.
    const name = words.slice(at,start).concat(action?[sub]:[]).join(" ");
    const known = w => dict[tool+"."+sub+" "+w] || dict[tool+" "+w];
    const flags = words.slice(start).filter(w => /^-/.test(w)).flatMap(w => { const f = w.split("=")[0]; return known(f) ? [f] : /^-[a-zA-Z]{2,}$/.test(f) ? [...f.slice(1)].map(c => "-"+c) : [f]; });
    const wants = [...new Set(flags.map(known).filter(Boolean).map(d => t(...d).replace(/^./,c => c.toLowerCase())))].slice(0,4);
    const how = tool==="select" && table ? t("FROM names the table and WHERE filters rows.","FROM indica la tabla y WHERE filtra las filas.")
      : tool==="chmod" && /^\d+$/.test(sub) ? t("Each digit combines read (4), write (2) and execute (1).","Cada cifra suma lectura (4), escritura (2) y ejecución (1).")
      : tool==="id" && words.includes("-Gn") ? t("Combine the group list with the option that shows names.","Combina la lista de grupos con la opción que muestra nombres.")
      : wants.length ? t("With options that do this: ","Con opciones para esto: ")+wants.join("; ")+"." : "";
    if (name!==a) out.push(t("The tool is ","La herramienta es ")+code(name)+"."+(how && " "+how));
    // Last, the command with its gaps.
    const gap = words.map((x,i) => {
      if (i<start+Number(!!action) || /^-/.test(x) && words.length>i+1 || i===start+2 && action && words.length>i+1) return x;
      if (/^(?:\d?>+|<|&>)$/.test(x) || sql && /^(from|where|by|group|order|into|values|set|join|on)$/i.test(x)) return x;
      if (x.startsWith("/") && !/[() *]/.test(x) && words.slice(start,i).some(w => !w.startsWith("-"))) return x;
      if (words.length>7 && !kube && /^[a-z][a-z.]+$/.test(x) && !words[i-1]?.startsWith("-")) return x;
      return "____";
    });
    if (!gap.includes("____") && gap.length>start) gap[gap.length-1] = "____";
    if (gap.includes("____")) out.push((all.length>1 ? t("The main part: ","La parte principal: ") : t("Fill in the gaps: ","Completa los huecos: "))+code(gap.join(" ")));
    return out;
  }
  function leakCheck(item,a) {
    const lower = s => clean(s).toLowerCase().replace(/\s+/g," ").replace(/['"]/g,"");
    const fragments=[a,...[item.alt||[]].flat()].flatMap(x=>{
      const lines=String(x).split("\n").map(line=>line.trim()).filter(line=>line && !line.startsWith("#"));
      const commands=lines.flatMap(line=>/[;&|]/.test(line) ? grade.splitCommands(line).map(grade.cmdText) : []);
      return [x,...lines,...commands].filter(line=>line===x || line.length>2 || item.solution);
    }).map(lower).filter(Boolean);
    return s=>{
      const text=lower(s);
      return fragments.some(x=>x.length>2?text.includes(x):(/[^\p{L}\d_-]/u.test(x) ? text.split(/\s+|\x60/) : text.split(/[^\p{L}\d_-]+/u)).includes(x));
    };
  }
  function safeHints(item) {
    const leaks=leakCheck(item,item.solution||item.answer||"");
    return (item.hints||[]).filter(s=>typeof s==="string" && s.trim() && !leaks(s));
  }
  function steps(item,lang) {
    const {a,q,words,tool,part,t} = read(item,lang);
    if (!a) return [];
    const hints=[], leaks=leakCheck(item,a);
    const lower=s=>clean(s).toLowerCase().replace(/\s+/g," ");
    const hint = s => {
      if (s && !leaks(s) && !hints.includes(s) && hints.length<3) hints.push(s);
    };
    const topic = clean(item.task || q).replace(/^(?:Summarise the key point of|Resume el punto clave de) /i,"");
    const keys = terms(topic).slice(0,4);
    const context = item.solution && item.title ? item.title : topic.split(/\. |[?!]|, /)[0].replace(/^(?:As root|Use )?\s*/,"");
    const cue = context.length>76 || context.length<9 ? keys.join(" · ") : context.replace(/\.$/,"");
    if (q.includes("____")) {
      const [before,after] = q.replace(/^.*?(?:Fill in|Completa):\s*/i,"").split("____"), near = (s,n) => s.trim().split(/\s+/).filter(Boolean).slice(...n).join(" ");
      const around = (...x) => "«"+x.filter(Boolean).join(" ").replace(/ (?=[.,;:)])/g,"")+"»", left = near(before,[-5]);
      const full = around(left,"____",near(after||"",[0,5])), where = lower(full).includes(lower(a)) ? around(left,"____") : full;
      const kind = /^(~?\/|\.\.?\/)/.test(a) ? t("a path","una ruta") : /^-/.test(a) ? t("an option","una opción") : /^\d+$/.test(a) ? t("a number","un número")
        : /^(?:SELECT|FROM|WHERE|GROUP BY|ORDER BY|HAVING|JOIN|LEFT JOIN|INNER JOIN|LIMIT|INSERT|UPDATE|DELETE|DISTINCT|UNION|NULL|COUNT|SUM|AVG|INDEX|COMMIT|ROLLBACK)$/.test(a) ? t("an SQL keyword","una palabra clave de SQL")
        : /^\p{Lu}{2,}$/u.test(a) ? t("an abbreviation","unas siglas") : / /.test(a) ? t("several words","varias palabras") : /[\d_.-]/.test(a) ? t("a technical name","un nombre técnico") : t("one word","una palabra");
      hint(where+" · "+t("The gap is ","El hueco es ")+kind+".");
      const len = [...a].length, first = /^[-~/.]+/.exec(a)?.[0] || "";
      if (len>2) hint(where+" · "+t(len+" characters, starting with ",len+" caracteres y empieza por ")+code([...a].slice(0,[...first].length+1).join(""))+".");
      if (hints.length) return [...hints,a];
    }
    if (/^:\d+\s/.test(a) && /\bvim\b/i.test(q)) {
      hint(t("In Vim, jump to the line number before deleting. Undo in normal mode.","En Vim, salta al número de línea antes de borrar. Deshaz el cambio en modo normal."));
      hint(t("In Vim, a colon starts a command and a repeated delete acts on a whole line.","En Vim, los dos puntos abren una orden y repetir la tecla de borrar elimina la línea entera."));
      const masked=a.replace(/\b\d*dd\b/,"____");
      if(masked!==a) hint("Vim · "+masked.split("\n").map(code).join(" → "));
      if(hints.length) return [...hints,a];
    }
    if (/^!!\s/.test(a)) {
      hint(t("In Bash, distinguish the previous command from a numbered entry.","En el historial de Bash, distingue la orden anterior de una entrada numerada."));
      hint(t("Use history to find the entry number. An exclamation mark recalls an entry.","Usa history para buscar el número de entrada. La exclamación recupera una orden."));
      if(hints.length) return [...hints,a];
    }
    if (item.solution && item.title && (item.tasks || item.hints || a.includes("\n"))) {
      // Prefer the course author's instructions for long labs and configuration files.
      const label = item.title+" · ";
      for (const line of item.hints || []) {
        if(typeof line==="string" && line.trim()) hint(label+line.replace(/undefined references/g,"references to missing variables"));
        if(hints.length===2) break;
      }
      if (!hints.length && item.tasks?.[0]) hint(label+item.tasks[0]);
      // The path through the solution in words. Its lines are the solution, so they wait for the last step.
      const path = [...new Map(orders(a).filter(c => c.desc && !PREP.test(c.line.replace(/^sudo /,"")) && !/^(?:for|test|printf|sleep|true|install|rm|mktemp|mv|curl|aws)$/.test(c.tool)).map(c => [c.desc[0],t(...c.desc)])).values()].slice(0,5);
      if (path.length) hint(label+t("The way there:","El camino:")+"\n"+path.map((x,i) => (i+1)+". "+x).join("\n"));
      for (const task of hints.length<2 && item.tasks || []) if (hints.length<3 && typeof task==="string") hint(label+t("Check this first: ","Comprueba primero esto: ")+task);
      if (hints.length) return [...hints,a];
    }
    if (part && !item.screen) {
      const suggestions=order(item,a,q,t);
      for(const s of suggestions) hint(s);
      // Two tasks on the same tool can differ only in their target.
      // Anchor the action to the subject of this question.
      const targets=terms(topic).filter(w=>w.length<=36 && !leaks(w) && !lower(hints[0]).includes(lower(w)) &&
        (/[\d./_]|^[A-Z]{2,}/.test(w) || lower(a).includes(lower(w)) && lower(w)!==tool));
      targets.sort((x,y)=>Number(/[\d./_]/.test(y))-Number(/[\d./_]/.test(x)));
      const focus=targets.slice(0,2).join(" · ") || (suggestions.length>hints.length ? cue : "");
      if(hints.length && focus && !hints[0].startsWith(t("The tool is ","La herramienta es ")) && !leaks(focus+" · "+hints[0])) hints[0]=focus+" · "+hints[0];
      if (hints.length) return [...hints,a];
    }
    {
      if (item.screen && item.why) {
        const clue = item.why.split(/(?<=[.!?])\s+(?=[A-Z])/).find(s=>!lower(s).includes(lower(a)));
        if (/\bls -i\b/.test(item.screen)) hint(t("For each file name, compare the inode number in the ls -i output.","Compara el número de inodo de cada fichero en la salida de ls -i."));
        else if (/\$\w+/.test(item.screen)) {
          const variable = item.screen.match(/\$\w+/)[0];
          hint(t("Check the quotes around ","Fíjate en las comillas que rodean ")+code(variable)+". "+(clue || ""));
        }
        else if (clue) hint((item.title ? item.title+" · " : "")+clue);
        if (hints.length) return [...hints,a];
      }
      const text = clean(a), unique = terms(text).filter(w => !keys.includes(w));
      const section = topic.includes(" · ") ? topic.split(" · ")[0]+" · " : "";
      // What the answer is made of: how each part begins, and the words that carry it.
      const parts = item.ideas?.length || item.solution ? [] : text.split(/(?<=[.!?])\s+(?=[\p{Lu}¿¡])|\n+/u).map(x => x.trim()).filter(x => x.length>12).slice(0,4);
      if (parts.length>1) hint(section+t("The answer has ","La respuesta tiene ")+parts.length+t(" parts. They begin like this:"," partes. Empiezan así:")+"\n"+parts.map(x => "- "+x.split(/\s+/).slice(0,3).join(" ")+"…").join("\n"));
      const clues = item.ideas?.map(x => [x].flat()[0]) || unique.filter(w => !parts.some(x => x.split(/\s+/).slice(0,3).join(" ").includes(w))).sort((x,y) => /[A-Z./_-]/.test(y.slice(1))-/[A-Z./_-]/.test(x.slice(1)) || y.length-x.length).slice(0,3);
      if (clues.length) hint(section+(item.ideas?.length ? t("It has to mention: ","Tiene que hablar de: ") : t("Words that belong in it: ","Palabras que tienen que salir: "))+clues.join(", ")+".");
      const sentence = text.split("\n")[0].split(/(?<=[.!?])\s+/)[0].split(/\s+(?:sh|yaml|python) /)[0];
      const candidates = terms(sentence).filter(w => !keys.includes(w));
      const mask = candidates.filter((w,i)=>i%2===0).slice(0,3);
      // A long sentence can contain the rest of the answer verbatim
      // after the last gap, including an entire sequence of keystrokes.
      const masked=sentence.replace(token,w=>mask.includes(w)?"____":w);
      const gap=masked.split(/\s+/).length>12 ? masked.split(/\s+/).slice(0,10).join(" ")+"…" : masked;
      if (gap.includes("____") && gap.length<240 && terms(gap).some(w => w!=="____")) hint(section+t("It starts like this: ","Empieza así: ")+gap);
    }
    if(!hints.length) {
      // A one-word answer can itself be the only keyword. Use the question
      // and the shape of the answer instead of repeating it.
      const focus=a.length>1 && !leaks(cue) && cue || terms(topic).filter(w=>!lower(w).includes(lower(a)) && !leaks(w)).slice(0,5).join(" · ");
      const n=[...a].length, digits=/^\d+$/.test(a);
      if(/^dns$/i.test(a)) hint((focus?focus+" · ":"")+t("Which service translates a host name into an address?","¿Qué servicio traduce el nombre de un equipo a una dirección?"));
      const shape=/^\p{Lu}{2,}$/u.test(a)?t("Acronym","Siglas"):digits?t("Number","Número"):
        /^\d+(?:\.\d+){3}$/.test(a)?t("IPv4 address","Dirección IPv4"):
        /^[/~]/.test(a)?t("Path","Ruta"):a.includes("\n")?t("Lines","Líneas"):t("Length","Longitud");
      const size=a.includes("\n")?a.split("\n").length:n;
      if(n===1) hint((focus?focus+" · ":"")+t("1 symbol","1 signo"));
      const clue=shape+" · "+size+(a.includes("\n")?"":digits?t(" digits"," cifras"):t(" characters"," caracteres"));
      if(n>1) hint((focus?focus+" · ":"")+clue);
      if(!hints.length) hint((focus?focus+" · ":"")+"□".repeat(Math.min(n,24)));
      if(!hints.length) hints.push("◇".repeat(Math.min(n,24)));
    }
    return [...hints,a];
  }
  function explain(item,lang) {
    const {a,part,t} = read(item,lang);
    if (!part) {
      const topics = item.ideas?.map(x=>[x].flat()[0]) || terms(clean(a)).slice(0,3);
      return [a,item.why || (topics.length>1 ? t("Key ideas","Ideas clave")+" · "+topics.join(", ") : "")].filter(Boolean).join("\n");
    }
    const lines = [a.includes("\n") || a.includes("\x60") ? a : code(a)], seen = new Set();
    for (const cmd of grade.parse(a)) {
      const words = grade.words(cmd.text), at=toolIndex(words), tool = (words[at] || "").toLowerCase();
      const sub=at ? grade.parse(words.slice(at).join(" "))[0]?.sub : cmd.sub;
      for (const [i,word] of words.entries()) {
        const prev = words[i-1];
        const scoped = ["kubectl","oc"].includes(tool);
        const key = tool+" "+(scoped ? prev+" " : "")+word;
        if (seen.has(key) || !word) continue;
        seen.add(key);
        const flag = word.split("=")[0], sql = /^(select|insert|delete|update)$/.test(tool);
        const known = x => dict[tool+"."+sub+" "+x] || dict[tool+" "+x];
        const def = word.toLowerCase()===tool || word==="sudo" || /^(>>?|&&|\|)$/.test(word) ? dict[" "+word.toLowerCase()] : known(sql?word.toLowerCase():flag);
        const flags = /^-[a-zA-Z]{2,}$/.test(word) && [...word.slice(1)].map(c=>known("-"+c));
        let meaning = def ? t(...def) : flags && flags.every(Boolean) ? flags.map(d=>t(...d)).join(" · ")
          : word.startsWith("-") ? t("Option for ","Opción de ")+tool
          : /^(~?\/|\.\.?\/)/.test(word) ? t("Path","Ruta")
          : !i ? t("Command or instruction","Orden o instrucción")
          : t("Name or value for ","Nombre o valor para ")+tool;
        if(asksHelp(words,at) && i>=at) meaning=i===at?t(...usage):t("List available options","Muestra las opciones disponibles");
        else if(i>0 && i<at) meaning=t("Run as another user or group","Ejecuta con otro usuario o grupo");
        else if (scoped && ["-n","--namespace"].includes(prev)) meaning = t("Project or namespace","Proyecto o espacio de nombres");
        else if (scoped && !word.startsWith("-") && /^(configmaps?|cm|routes?|deployments?|pods?|po)$/.test(prev)) meaning = t("Resource name","Nombre del recurso");
        if (tool==="chmod" && /^[0-7]{3,4}$/.test(word)) meaning = t("Owner, group and others","Propietario, grupo y otros")+" · "+[...word.slice(-3)].map(n=>(n&4?"r":"-")+(n&2?"w":"-")+(n&1?"x":"-")).join(" ");
        lines.push(code(word)+" · "+meaning);
      }
    }
    for (const op of new Set(grade.words(a))) if (["|","&&"].includes(op)) lines.push(code(op)+" · "+t(...dict[" "+op]));
    if (item.why) lines.push(item.why);
    return lines.join("\n");
  }
  function review(answer,item,lang) {
    const reference=String(item.answer||item.solution||"").trim();
    const r = grade.grade(answer,{...item,answer:reference},lang), t = language(lang);
    const next = r.verdict==="right" ? t("Try it again from memory.","Inténtalo otra vez de memoria.") :
      r.verdict==="empty" ? t("Write your answer in the exercise.","Escribe tu respuesta en el ejercicio.") :
      steps(item,lang).slice(0,-1)[0] || t("Compare your attempt with the explanation.","Compara tu intento con la explicación.");
    const reason=reference && leakCheck(item,reference)(r.reason) ? "" : r.reason;
    return [reason,next].filter(Boolean).join("\n");
  }
  root.StudyCoach = {steps,explain,review,safeHints};
  if (typeof module !== "undefined") module.exports = root.StudyCoach;
})(typeof window==="undefined"?{}:window,typeof module==="undefined"?window.StudyGrade:require("./grade.js"));
