# Ficheros y carpetas

En Linux todo cuelga de un único árbol que empieza en /. Una ruta que empieza por / es absoluta y significa lo mismo desde cualquier sitio. Una ruta relativa parte de la carpeta actual. Mover un fichero dentro del mismo sistema de ficheros solo cambia su nombre, así que es inmediato aunque sea grande. Copiar duplica los datos, y con -a conserva también fechas, dueños y permisos.

## Ejemplo: ficheros y carpetas

Agrupa los informes de un año en su propia carpeta y comprueba el resultado.

```sh
mkdir -p reports/2026
mv report-2026-*.txt reports/2026/
ls -R reports
```

# Enlaces simbólicos

Un enlace simbólico es un fichero pequeño que guarda la ruta de otro. Los programas que abren el enlace llegan a su destino. Si el destino desaparece, el enlace se queda y no apunta a nada. Es habitual publicar versiones así: cada versión tiene su carpeta y un enlace llamado current dice cuál se usa. Cambiar de versión es sustituir el enlace, y volver atrás es igual de rápido.

## Ejemplo: enlaces simbólicos

Apunta current a la segunda versión. Sin -n, ln crearía el enlace dentro de la carpeta antigua.

```sh
ln -sfn /srv/shop/v2 /srv/shop/current
readlink /srv/shop/current
```

# Permisos de ficheros

Los permisos separan qué puede hacer el dueño, el grupo y el resto. Cada cifra suma lectura 4, escritura 2 y ejecución 1. Con 640 el dueño lee y escribe, el grupo solo lee y el resto no tiene acceso. En una carpeta, ejecutar significa poder entrar en ella. Un fichero de configuración con contraseñas nunca debe poder leerlo todo el mundo.

## Ejemplo: permisos de ficheros

Asigna un fichero a un grupo y ciérralo para el resto.

```sh
chgrp shopops shop.conf
chmod 640 shop.conf
stat -c '%a %U %G' shop.conf
```

# Usuarios y grupos

Cada proceso se ejecuta como un usuario, y ese usuario decide qué puede tocar. El usuario tiene un grupo principal y puede pertenecer a varios más. usermod -aG añade un grupo y conserva los demás. Sin -a sustituye la lista entera, un error clásico. Un cambio de grupo se aplica en las sesiones nuevas, no en las que ya están abiertas.

## Ejemplo: usuarios y grupos

Crea un grupo y un usuario que pertenezca a él.

```sh
groupadd support
useradd -m -s /bin/bash -G support marta
id marta
```

# Buscar en los registros

Un registro es un fichero de texto en el que cada línea anota un suceso con su fecha. grep se queda con las líneas que contienen un texto, y con -v las que no. El signo | pasa la salida de una orden a la siguiente. Con > el resultado se guarda en un fichero y sustituye lo que tuviera, mientras que >> añade al final. Filtrar primero y contar después responde a casi todas las preguntas.

## Ejemplo: buscar en los registros

Cuenta cuántas veces ha fallado cada servicio.

```sh
grep ERROR app.log | awk '{print $3}' | sort | uniq -c | sort -rn
```

# Tareas programadas

cron ejecuta órdenes a horas fijas. Cada línea tiene cinco campos, que son minuto, hora, día del mes, mes y día de la semana, seguidos de la orden. Un asterisco significa cualquier valor. Cada usuario tiene su propia tabla, que se edita con crontab -e. cron arranca con muy pocas variables, así que conviene escribir rutas completas y mandar la salida a un fichero.

## Ejemplo: tareas programadas

Ejecuta un script todos los días a las 02:30.

```sh
30 2 * * * /opt/backup/run.sh >> /var/log/backup.log 2>&1
```

# Puertos y web local

Un programa que ofrece algo en la red escucha en una dirección y un puerto. Si escucha en 127.0.0.1 solo acepta conexiones de su propia máquina. Si escucha en 0.0.0.0 las acepta desde cualquier red. ss -ltn enseña quién está escuchando. Cuando falla una web, primero comprueba que alguien escucha y después pregunta con curl, antes de culpar a la red.

## Ejemplo: puertos y web local

Sirve una carpeta en el puerto 8081 y pide su página.

```sh
cd /srv/web
nohup python3 -m http.server 8081 --bind 127.0.0.1 >/tmp/web.log 2>&1 &
ss -ltn
curl -i http://127.0.0.1:8081/
```

# Servicios con systemd

systemd arranca los servicios, los vigila y guarda sus registros. start enciende uno ahora y enable lo deja listo para cada arranque. Son dos cosas distintas, y enable --now hace las dos. Si un servicio no arranca, systemctl status da el resumen y journalctl -u el detalle. Tras cambiar la configuración, reload la aplica sin cortar conexiones si el servicio lo permite.

## Ejemplo: servicios con systemd

Deja un servidor web encendido, ahora y tras reiniciar.

```sh
systemctl enable --now nginx
systemctl status nginx
journalctl -u nginx -n 20
```

# Discos con LVM

LVM pone una capa entre los discos y los sistemas de ficheros. Un disco se convierte en volumen físico, uno o varios forman un grupo, y el grupo se reparte en volúmenes lógicos que después pueden crecer. Cada volumen necesita un sistema de ficheros y una carpeta donde montarlo. Sin una línea en /etc/fstab, el montaje se pierde al reiniciar. mount -a prueba ese fichero sin reiniciar.

## Ejemplo: Discos con LVM

Crea un volumen de 500 MB en el disco vacío y móntalo. Busca antes el disco vacío con lsblk y escribe su nombre en lugar de sdX.

```sh
lsblk
vgcreate practice /dev/sdX
lvcreate -n data -L 500M practice
mkfs.ext4 /dev/practice/data
mkdir -p /srv/data
echo '/dev/practice/data /srv/data ext4 defaults 0 2' >> /etc/fstab
mount -a
```
