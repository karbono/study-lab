# Cuentas que ya no se usan

Una cuenta de más es una puerta de más. Si alguien se fue del equipo y su usuario sigue pudiendo entrar, cualquier clave que aún tenga, o cualquier clave que se le pueda poner, abre una sesión. Borrar el usuario parece limpio y a veces es un error: los ficheros que le pertenecen quedan con un número sin nombre, y un trabajo programado que citaba esa cuenta deja de tener dueño claro. En un laboratorio, y en muchos servidores, el primer paso es quitarle el shell.

El usuario de esta práctica se llama studyold. En una VM limpia, la preparación lo deja con un shell normal, /bin/bash, como si todavía pudiera entrar. El arreglo es usermod -L -e 1 -s /usr/sbin/nologin. A partir de ahí el campo de shell en /etc/passwd no es un programa interactivo. Quien intente entrar recibe un no y no obtiene un prompt. La cuenta sigue existiendo, así que los ficheros que fueran suyos siguen teniendo dueño. No uses userdel en este ejercicio. nologin solo impide abrir un shell. Una clave válida aún podría permitir reenvíos SSH sin shell. Bloquea la contraseña, caduca la cuenta con usermod -L -e 1 y revisa las claves autorizadas y las sesiones abiertas. Comprueba la caducidad con sudo chage -l studyold.

Comprueba el resultado con getent passwd studyold. El último campo, separado por dos puntos, es el shell. Tiene que ser exactamente /usr/sbin/nologin, que es la ruta de Debian. /sbin/nologin a veces es un enlace a la misma cosa, pero la comprobación compara el texto guardado, no el destino del enlace. Si escribes otra ruta, no cuadra aunque apunte al mismo binario.

No toques tu propio usuario ni root. Dejar root sin shell es una forma rápida de no poder reparar la máquina. studyold es una cuenta de práctica, marcada para este ejercicio. Si el usuario no aparece, la preparación no se ha ejecutado: no inventes otra cuenta con otro nombre, porque la comprobación busca studyold.

Errores típicos. Borrar la cuenta para que deje de salir en la lista. Cambiar la contraseña y dar el trabajo por hecho: una contraseña nueva sigue siendo una contraseña. Poner un shell que no existe, con lo que el intento de entrada falla de otra manera y el texto no coincide. Y bloquear al usuario con el que estás conectado por SSH: hazlo solo sobre studyold.

Cómo comprobarlo. La app lee la cuenta y exige ese shell. No mira si hay una sesión abierta ahora mismo.

## Ejemplo: cerrar el shell

```sh
sudo usermod -L -e 1 -s /usr/sbin/nologin studyold
sudo chage -l studyold
sudo passwd -S studyold
getent passwd studyold
```

# Una cuenta de servicio

Un servicio no debería entrar por SSH. La cuenta con la que corre un proceso necesita poder leer sus ficheros y, si acaso, escribir en su carpeta de trabajo. No necesita bash, ni una contraseña, ni un sitio en el grupo de quienes administran el sistema. Si la cuenta sirve para personas y para el programa a la vez, cualquiera que entre como el programa hereda lo que las personas podían hacer.

La cuenta de la práctica se llama studyweb. El shell es /usr/sbin/nologin. El grupo studyops reúne a quien opera la aplicación: podrá leer lo que el grupo pueda leer, sin ser el usuario del proceso. useradd -m crea la carpeta personal, -s fija el shell y -G añade el grupo. Si la cuenta ya existe de un intento anterior, useradd se queja: usermod -s y usermod -aG dejan el mismo estado sin borrar nada. -aG añade el grupo y no quita los que ya tenía. Sin la a, usermod -G sustituye la lista.

Una cuenta de servicio tampoco debería ser dueña de directorios que no necesita. La carpeta personal que crea -m queda vacía y cerrada al resto con el umask habitual. No guardes ahí la configuración de la aplicación: esa vive en /srv, con el grupo studyops, y el proceso la lee por pertenencia, no porque el fichero sea de todos. Si más adelante el servicio corre con systemd, la directiva User=studyweb hace que el proceso nazca ya con esa identidad. Cambiar el usuario a mano después de arrancar es tarde.

El grupo tiene que existir antes de citarlo. groupadd lo crea. Si ya existe, groupadd falla y puedes seguir. No hace falta un UID concreto: la comprobación mira el nombre, el shell y la pertenencia, no el número. id studyweb enseña los grupos. getent passwd enseña el shell.

Errores típicos. Darle /bin/bash porque es más cómodo depurar. Meter studyweb en sudo o en wheel. Usar tu usuario personal como dueño del proceso. Crear la cuenta sin grupo y ajustar los permisos después con el modo 666 para que cualquiera lea. Y elegir un nombre distinto: la app busca studyweb y studyops.

Cómo comprobarlo. La app comprueba que el grupo existe y que studyweb tiene ese shell y es miembro del grupo.

## Ejemplo: cuenta sin entrada

```sh
getent group studyops >/dev/null || sudo groupadd studyops
id studyweb >/dev/null 2>&1 || sudo useradd -m -s /usr/sbin/nologin -G studyops studyweb
sudo usermod -s /usr/sbin/nologin -aG studyops studyweb
```

# Permisos de un fichero sensible

Un fichero de configuración de una aplicación no es un anuncio. Si el modo es 666, cualquiera en la máquina puede leerlo y, peor, reescribirlo. Reescribirlo significa cambiar el comportamiento del programa la próxima vez que arranque, sin tocar el binario. El modo se lee como tres cifras: dueño, grupo y resto. Cada cifra suma 4 si puede leer, 2 si puede escribir y 1 si puede ejecutar. 640 es dueño que lee y escribe, grupo que solo lee, resto sin nada.

El fichero de la práctica es /srv/study-app/api.env. Empieza en 666. Tiene que acabar en 640, con dueño root y grupo studyops. Así el proceso, si estuviera en ese grupo, podría leerlo, las personas de studyops también, y el resto de cuentas no. chown cambia dueño y grupo. chmod cambia el modo. Hacen falta los dos: un chmod 640 sobre un fichero cuyo grupo es otro no concede la lectura a studyops. El orden habitual es chown y después chmod.

stat -c '%a %U %G' enseña el modo y el par dueño grupo en una línea. 640 y root studyops es la respuesta que buscas. Si ves 666, el chmod no se aplicó. Si ves 640 y root root, el chown no llevó el grupo. Los números y los nombres se comprueban por separado porque un fallo no arregla el otro. No uses chmod sobre el directorio /srv entero: cambiarías permisos que no son de este ejercicio y puedes dejar de poder entrar en otras carpetas.

La carpeta /srv es un sitio habitual para datos de servicios, separada de /home. No muevas el fichero a tu carpeta personal para poder editarlo sin sudo: la comprobación mira esa ruta. Si studyops no existe, créalo antes del chown. Un chown a un grupo inexistente falla y el fichero se queda como estaba.

Errores típicos. 644, que deja el fichero legible por todo el mundo. 600, que deja fuera al grupo que opera. 666 otra vez, o 777, que además lo hace ejecutable. Cambiar solo el dueño. Y poner el fichero en otra ruta con el modo correcto: la app no la va a mirar.

Cómo comprobarlo. La app lee el modo y el par dueño:grupo. Los dos tienen que coincidir.

## Ejemplo: cerrar el fichero

```sh
getent group studyops >/dev/null || sudo groupadd studyops
sudo chown root:studyops /srv/study-app/api.env
sudo chmod 640 /srv/study-app/api.env
```

# Un script que no debe reescribir nadie

Un script que va a ejecutar otra cuenta es tan sensible como el programa que lo llama. Si el modo es 777, cualquier usuario de la máquina puede cambiar el texto. La próxima ejecución, sea manual o programada, corre lo que esa persona escribió, con los permisos de quien lo lance. No hace falta un cron real para entender el fallo: el fallo ya está en el fichero. Este ejercicio no pide crontab. En Debian el paquete puede no estar, y la comprobación no depende de él.

El script es /srv/study-app/backup.sh. Empieza en 777. Tiene que quedar en 750, dueño root, grupo studyops. 750 es lectura, escritura y ejecución para el dueño, lectura y ejecución para el grupo, nada para el resto. El grupo puede lanzarlo y no puede cambiarlo. El resto ni lo lee. Eso encaja con una copia de seguridad operada por studyops y no por toda la máquina.

Piensa en quién ejecuta y en quién escribe, que no son la misma persona. Quien escribe el script es root, o alguien de confianza que luego lo entrega a root. Quien lo ejecuta puede ser root en una tarea nocturna o una persona de studyops que lo lanza a mano. El resto de la máquina no necesita ninguna de las dos cosas. Por eso 750 y no 755. El nombre backup.sh no obliga a que de verdad copie nada: el ejercicio trata el permiso, no el contenido de la copia.

No metas datos de acceso dentro del script. Un script legible por un grupo ya es un sitio malo para una clave. Si la copia necesita un dato, que lo lea de un fichero 640, como el del capítulo anterior, no de un echo escrito en el propio script. Tampoco conviertas el arreglo en borrar el script: la tarea es dejarlo ejecutable por quien corresponde y no escribible por los demás.

Errores típicos. 755, que sigue siendo legible y ejecutable por todos. 700, que deja fuera a studyops. Quitar el bit de ejecución y luego no poder lanzarlo. Cambiar el modo y dejar el grupo en root, con lo que studyops no entra en la cuenta del grupo. Y editar el script para añadir una línea que descargue algo: no es el trabajo.

Cómo comprobarlo. La app mira el modo 750 y el dueño root:studyops. No ejecuta el script.

## Ejemplo: dejar de ser de todos

```sh
getent group studyops >/dev/null || sudo groupadd studyops
sudo chown root:studyops /srv/study-app/backup.sh
sudo chmod 750 /srv/study-app/backup.sh
```

# SSH sin contraseña y sin root

SSH es la puerta de administración. Dos ajustes cierran las entradas que más se adivinan: no aceptar contraseña, y no aceptar a root. La contraseña se puede probar una y otra vez desde fuera. La clave pública no. Root por SSH, además, concentra el daño: un acierto es el sistema entero, no una cuenta que todavía hay que escalar. En Debian los ajustes caben en un fichero dentro de /etc/ssh/sshd_config.d, y el fichero principal incluye esa carpeta. Un drop-in se lee, se borra y no mezcla tu cambio con el fichero de la distribución.

Solo en una VM desechable con consola de rescate y acceso por clave como usuario con sudo. El cambio persiste y puede dejarte fuera al recargar o reiniciar. No recargues SSH. Escribe /etc/ssh/sshd_config.d/00-study-lab.conf con PasswordAuthentication no y PermitRootLogin no.

sshd usa el primer valor global que lee para cada una de estas opciones. Los ficheros incluidos se leen en orden léxico en el punto del Include. Por eso 00 precede a 50-cloud-init.conf, pero no puede anular una directiva anterior. Exige que Include /etc/ssh/sshd_config.d/*.conf sea la primera directiva activa. Si falta o está dentro de Match, para y revisa la imagen de prácticas. No añadas un Include al final. Una línea comentada no activa nada. Si falla la validación, retira solo el fichero de la práctica antes de reiniciar la VM.

Valida la sintaxis con sudo sshd -t y consulta los valores globales con sudo sshd -T. Si hay bloques Match comprueba además cada contexto con sshd -T -C indicando usuario, host y dirección. Revisa también KbdInteractiveAuthentication, que puede permitir otras vías de acceso.

Errores típicos. Editar el fichero principal y perder el Include. Escribir yes donde pedimos no. Recargar el servicio a ciegas. PermitRootLogin prohibit-password, que sigue dejando entrar a root con clave. Y borrar el drop-in de otras personas: tu fichero lleva el nombre 00-study-lab.conf, no sustituyas el resto de la carpeta.

Valida 00-study-lab.conf con sudo sshd -t y guarda sudo sshd -T en ~/study-lab/ssh-effective.txt. Comprueba ambas opciones.

## Ejemplo: drop-in

```sh
(
set -e
sudo awk '/^[[:space:]]*(#|$)/ {next} {ok=(tolower($1)=="include" && $2=="/etc/ssh/sshd_config.d/*.conf"); exit} END {exit !ok}' /etc/ssh/sshd_config
sudo tee /etc/ssh/sshd_config.d/00-study-lab.conf >/dev/null <<'EOF'
PasswordAuthentication no
PermitRootLogin no
EOF
sudo /usr/sbin/sshd -t
mkdir -p ~/study-lab
sudo /usr/sbin/sshd -T > ~/study-lab/ssh-effective.txt
grep -Fx 'passwordauthentication no' ~/study-lab/ssh-effective.txt
grep -Fx 'permitrootlogin no' ~/study-lab/ssh-effective.txt
)
```

# Reglas de cortafuegos en un fichero

Un cortafuegos decide qué entra. En Debian 13 la herramienta habitual es nftables, no firewalld. firewalld puede no estar instalado, y la comprobación de la app que pregunta a firewalld no sirve en esta máquina. Por eso el ejercicio no carga reglas. Escribe un fichero que se pueda leer, revisar y, más adelante, aplicar a mano cuando estés seguro.

El fichero es /srv/study-fw/study.nft. Debe aceptar TCP hacia el puerto 443 desde 10.40.8.0/24 sin permitir otros orígenes. Una tabla con policy drop, sin más reglas, también tiraría SSH si alguien la cargara. Por eso la solución no ejecuta nft -f. Cargar este borrador tal cual cortaría la administración: le faltan, como mínimo, el tráfico que ya está establecido y el puerto de SSH desde el puesto de administración. El capítulo te deja el borrador de la regla web para que lo revises. Aplicarlo es otro paso, con una sesión de reserva abierta, y no forma parte de lo que la app corrige.

Cuando de verdad cargues reglas, en otra ventana y no en este ejercicio, el mínimo para no echarte es aceptar lo relacionado y lo establecido, aceptar SSH desde el puesto de administración y solo después la regla del 443. Una policy drop al final de esa cadena cierra el resto. El borrador de la práctica no trae esas líneas a propósito, para que no parezca un fichero listo para nft -f. Si lo cargas, la culpa no es de la comprobación: la comprobación solo lee el texto.

Lee el fichero antes de darlo por bueno. Una regla accept sin dirección de origen abre el puerto al mundo aunque el resto de la tabla diga drop. El orden dentro de la cadena importa cuando hay varias reglas: nft usa la primera que encaja. Aquí hay una sola, y la comprobación mira el texto, no un cortafuegos en marcha.

Errores típicos. Ejecutar nft -f y quedarte fuera. Copiar una regla con 0.0.0.0/0 porque es lo que sale en muchos ejemplos. Abrir el puerto 22 en este fichero hacia todas partes. Instalar firewalld y cambiar el cortafuegos vivo de la máquina de prácticas. Y guardar el fichero en otra ruta.

La app busca la regla del puerto 443. Revisa tú también las demás reglas activas para asegurarte de que ninguna abre el servicio a otras redes.

## Ejemplo: solo el borrador

```sh
sudo mkdir -p /srv/study-fw
sudo tee /srv/study-fw/study.nft >/dev/null << 'EOF'
table inet study {
    chain input {
        type filter hook input priority 0
        policy drop
        tcp dport 443 ip saddr 10.40.8.0/24 accept
    }
}
EOF
```

# Registros que se pueden enseñar

Los registros dicen quién intentó entrar, desde dónde y si lo consiguió. También pueden contener datos que no debes reenviar: identificadores de sesión, cookies, cuerpos de petición. Enseñar un registro en bruto a un chat o a un ticket es otra fuga. El trabajo de este ejercicio es leer un extracto, contar y redactar. No es atacar a nadie. El extracto ya está en la carpeta del ejercicio, para que no dependas del auth.log real de la máquina, que en un laboratorio puede estar vacío o lleno de otra cosa.

El fichero se llama logs/auth-sample.log. Hay tres líneas de intento fallido del usuario studyweb desde 10.40.8.15, una entrada aceptada con clave pública desde la misma dirección y una línea posterior con el marcador demo-session. El informe que escribas, logs/auth-report.txt, tiene que contener tres líneas concretas: count: 3, user: studyweb y from: 10.40.8.15. No debe contener el marcador demo-session. Así demuestras que contaste los fallos y que no copiaste el registro entero.

Tres fallos seguidos desde la misma dirección no demuestran un ataque sofisticado. Demuestran que alguien, o algo, probó una entrada y no entró. El informe se queda con el usuario, la dirección y el número. Quien tenga que investigar más puede volver al extracto, que sigue en la carpeta y no hace falta pegarlo. Si el número no es 3, vuelve a contar solo las líneas de intento fallido, no la de la clave aceptada ni la del marcador.

En un servidor real mirarías journalctl -u ssh o el fichero que use sshd, acotarías por fecha y separarías fallos de éxitos. Aquí el método es el mismo con un fichero pequeño: grep del usuario, grep de la dirección, cuenta las líneas de fallo y no arrastres la línea que no ibas a enseñar. Guarda el informe al lado del extracto, dentro de la carpeta del ejercicio.

Errores típicos. Copiar el extracto con otro nombre. Contar también la línea de la clave pública como fallo. Escribir el número tres en letra y no la línea count: 3. Incluir el marcador porque estaba en la misma franja horaria. Y borrar el extracto: la preparación es el material, el informe es la respuesta.

Cómo comprobarlo. La app busca esas tres líneas en el informe y comprueba que el marcador no está.

## Ejemplo: informe corto

```sh
cd "${STUDY_LAB_DIR:-$HOME/study-lab}"
printf '%s\n' 'count: 3' 'user: studyweb' 'from: 10.40.8.15' > logs/auth-report.txt
```

# Actualizaciones que no se olvidan

Un servidor seguro con paquetes viejos dura poco. Las correcciones de Debian llegan por apt. Acordarse a mano funciona una semana. unattended-upgrades aplica, en la configuración por defecto de Debian, las actualizaciones de seguridad sin que tengas que entrar cada día. No sustituye a leer qué se ha instalado. Sustituye al olvido.

Hacen falta dos cosas. El paquete unattended-upgrades, y el fichero /etc/apt/apt.conf.d/20auto-upgrades con dos líneas: una que actualiza las listas de paquetes y otra que permite la actualización desatendida. El paquete a veces deja ese fichero, y a veces una instalación mínima no. Escríbelo tú con tee para que el texto sea el que la comprobación busca, no el que un maintainer haya comentado. Las dos líneas llevan comillas alrededor del uno.

Después de instalar, el registro de apt dice qué versión entró. Puedes leerlo más tarde en /var/log/apt o con la historia de dpkg. No hace falta vigilarlo en este ejercicio, pero conviene saber dónde mirar el día que una actualización cambie un servicio. La comprobación no reinicia nada y no pide un reinicio de la máquina. Un paquete de seguridad a veces avisa de que el servicio se recargará: en Debian, unattended-upgrades tiene su propia lista de qué puede reiniciar, y no eres tú quien la dispara al escribir el fichero.

Hace falta red para apt-get update y para instalar. Si la máquina de prácticas no sale a la red, este ejercicio no puede completarse: dilo, no inventes un paquete local con otro nombre. No lances una actualización completa de la distribución dentro de la solución. El paquete, en Debian, se limita por defecto a seguridad. Una actualización mayor es una decisión aparte, con copia y ventana.

Errores típicos. Instalar el paquete y no escribir el fichero. Dejar las líneas comentadas con barras. Poner el cero, que desactiva el periodo. Borrar el resto de apt.conf.d. Y ejecutar el ejercicio en un contenedor sin red y dar el fallo de apt por un fallo del enunciado.

Cómo comprobarlo. La app comprueba que el paquete está instalado y que las dos líneas están en ese fichero.

## Ejemplo: dejarlo escrito

```sh
sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y unattended-upgrades
sudo tee /etc/apt/apt.conf.d/20auto-upgrades >/dev/null << 'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
EOF
```

# Un certificado de laboratorio

TLS necesita un certificado y una clave. El certificado es público: lo enseñas al cliente. La clave abre lo que el certificado promete: no se copia a un chat, ni a un repositorio, ni a un modo que cualquiera pueda leer. Un certificado firmado por ti mismo sirve para un laboratorio. El navegador avisará, y está bien que avise. No lo uses para un sitio con usuarios reales. Para eso hace falta una autoridad que los clientes ya confíen.

openssl req -x509 crea certificado y clave en un paso. -newkey rsa:2048 pide una clave de ese tamaño. -nodes evita que openssl pregunte una frase de paso: en un ejercicio automático una pregunta colgaría la orden. -days 30 deja claro que caduca pronto. -subj fija el nombre study.lab sin preguntas. La salida va a /srv/study-tls/study.crt y la clave a /srv/study-tls/study.key. El certificado queda en 644, legible. La clave queda en 600 y dueño root: solo root puede leerla. Muchos servicios arrancan como root, leen la clave y después bajan de privilegios, así que 600 les basta. Si uno la necesita sin ser root, crea un grupo solo para eso; no uses el grupo root.

Abre el certificado con openssl x509 -in /srv/study-tls/study.crt -noout -subject -dates si quieres ver el nombre y la caducidad sin volcar la clave. Esa orden lee el certificado, que es público. No la lances sobre study.key para inspeccionarlo en una pantalla compartida. El modo 600 se comprueba con stat. OpenSSL puede sobrescribir la clave sin preguntar. Usa solo las rutas reservadas de esta práctica y para si ya contienen material ajeno.

Instala openssl si no está. En Debian suele estar, y pedirlo no estorba. No descargues una imagen ni un paquete de certificados de un sitio cualquiera. No reinicies un servicio web: este ejercicio no tiene por qué haber un servidor escuchando. El fichero basta.

Errores típicos. Dejar la clave en 644. Pegar la clave en el informe del ejercicio. Un certificado de diez años que se olvida. Omitir -subj y quedarte esperando el cuestionario de openssl. Y guardar los ficheros en tu carpeta personal, donde la app no mira.

Cómo comprobarlo. La app busca la cabecera de certificado en study.crt y el modo 600 de la clave, con dueño root.

## Ejemplo: certificado corto

```sh
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y openssl
sudo mkdir -p /srv/study-tls
sudo openssl req -x509 -newkey rsa:2048 -nodes -keyout /srv/study-tls/study.key -out /srv/study-tls/study.crt -days 30 -subj '/CN=study.lab'
sudo chown root:root /srv/study-tls/study.key
sudo chmod 600 /srv/study-tls/study.key
```

# Un servidor más cerrado

Este proyecto junta lo que un servidor de prácticas debería tener antes de exponer un servicio, con nombres que puedes aplicar aunque no hayas hecho los capítulos uno a uno. La cuenta studyweb no tiene shell de entrada y pertenece a studyops. El fichero /srv/study-app/api.env queda en 640, root:studyops. El drop-in de SSH niega la contraseña y a root, y no recargas el demonio. El núcleo anota direcciones de origen imposibles: net.ipv4.conf.all.log_martians pasa a 1 ahora, con sysctl -w, y queda escrito en /etc/sysctl.d/99-study-lab.conf para el próximo arranque. Hay un certificado en /srv/study-tls con la clave en 600.

log_martians no es un cortafuegos. No tira paquetes. Pide al núcleo que apunte en el registro los paquetes cuya dirección de origen no debería haber llegado por esa interfaz. Sirve para ver ruido y errores de ruta. El valor que cuenta es el de /proc, el que está vivo. El fichero de sysctl.d es la copia para el reinicio. Escribe los dos. No hace falta cambiar accept_redirects ni otros interruptores: muchos ya vienen apagados y no demostrarían que has hecho el trabajo.

No cargues el borrador de nftables en este proyecto. No reinicies ssh. No borres studyold si existe: no es parte del enunciado. El orden tranquilo es grupo y cuenta, permisos del fichero, drop-in, sysctl y certificado. Si un paso dice que la cuenta ya existe, ajústala con usermod en vez de borrarla.

Errores típicos. Recargar SSH y perder la sesión. Poner log_martians solo en el fichero y no en el núcleo vivo, o al revés. Dejar api.env en 666 porque el capítulo de permisos ya lo hiciste en otro directorio. Un certificado con la clave legible por todos. Y abrir puertos en nft porque el proyecto se llama cerrado y parece que falta una regla.

Cómo comprobarlo. La app mira la cuenta, el fichero, el drop-in, el sysctl vivo, el fichero de sysctl y el certificado. Cada pieza por su lado.

## Ejemplo: el conjunto

Solo en una VM desechable con consola de rescate y acceso por clave como usuario con sudo. El cambio persiste y puede dejarte fuera al recargar o reiniciar. No recargues SSH. OpenSSL puede sobrescribir la clave sin preguntar. Usa solo las rutas reservadas de esta práctica y para si ya contienen material ajeno.

```sh
getent group studyops >/dev/null || sudo groupadd studyops
id studyweb >/dev/null 2>&1 || sudo useradd -m -s /usr/sbin/nologin -G studyops studyweb
sudo usermod -s /usr/sbin/nologin -aG studyops studyweb
sudo chown root:studyops /srv/study-app/api.env
sudo chmod 640 /srv/study-app/api.env
(
set -e
sudo awk '/^[[:space:]]*(#|$)/ {next} {ok=(tolower($1)=="include" && $2=="/etc/ssh/sshd_config.d/*.conf"); exit} END {exit !ok}' /etc/ssh/sshd_config
sudo tee /etc/ssh/sshd_config.d/00-study-lab.conf >/dev/null <<'EOF'
PasswordAuthentication no
PermitRootLogin no
EOF
sudo /usr/sbin/sshd -t
mkdir -p ~/study-lab
sudo /usr/sbin/sshd -T > ~/study-lab/ssh-effective.txt
grep -Fx 'passwordauthentication no' ~/study-lab/ssh-effective.txt
grep -Fx 'permitrootlogin no' ~/study-lab/ssh-effective.txt
)
sudo sysctl -w net.ipv4.conf.all.log_martians=1
printf '%s\n' 'net.ipv4.conf.all.log_martians = 1' | sudo tee /etc/sysctl.d/99-study-lab.conf >/dev/null
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y openssl
sudo mkdir -p /srv/study-tls
sudo openssl req -x509 -newkey rsa:2048 -nodes -keyout /srv/study-tls/study.key -out /srv/study-tls/study.crt -days 30 -subj '/CN=study.lab'
sudo chown root:root /srv/study-tls/study.key /srv/study-tls/study.crt
sudo chmod 600 /srv/study-tls/study.key
sudo chmod 644 /srv/study-tls/study.crt
```
