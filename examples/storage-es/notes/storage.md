# La tabla de particiones

Una tabla de particiones dice cómo se reparte un disco. GPT es la tabla que cabe en discos grandes y guarda una copia al final. Cada fila describe un trozo: desde dónde, cuánto ocupa y qué tipo tiene. sfdisk lee un texto corto y lo aplica. La primera línea label: gpt elige la tabla. Una línea que empieza por coma deja el inicio libre y pone el tamaño y el tipo. ,64M,L pide 64 megabytes y el tipo Linux. El resto del disco no se toca si no escribes más líneas.

Este ejercicio guarda esa receta en ~/study-lab/storage/tabla.sfdisk y no la aplica a un disco. El nombre del primer trozo no es el mismo en todos los buses: en un disco sda el primero es sda1, y en un nvme0n1 es nvme0n1p1. Una comprobación que buscara un solo nombre fallaría en la otra máquina. La receta, en cambio, es la misma. Aplicarla es el paso que harás cuando sepas qué dispositivo es el vacío, con sfdisk leyendo ese fichero, y lo mirarás con lsblk. Los ejercicios siguientes usan el disco entero como volumen, precisamente para no depender de ese sufijo.

Solo en una VM desechable y con los nombres reservados para esta práctica. Antes de repetir, comprueba los dispositivos y ejecuta la reversión del intento anterior. Si hay datos ajenos, para. Una unidad sin particiones ni montajes puede contener datos. Contrasta su identidad, lsblk -f y wipefs -n. Aquí solo escribes la receta.

La receta incluye una cabecera y una entrada para la partición. Puedes documentar el tamaño elegido en un comentario. Comprueba los campos de la entrada antes de guardar el fichero.

## Cómo se hace

Escribe la receta de una partición Linux de 64 megabytes.

```text
label: gpt
,64M,L
```

## Errores típicos

Usar dos puntos en lugar de la coma, que es el formato de sfdisk y no el de fdisk interactivo. Pedir el tipo 83 en decimal cuando esta forma usa la letra L. Guardar el fichero fuera de storage. Añadir una segunda partición que la prueba no pide y que pisa la línea buscada si la reescribes mal. Aplicar la receta al disco donde está el sistema.

## Cómo comprobarlo

~/study-lab/storage/tabla.sfdisk contiene label: gpt y ,64M,L. Cuando tengas un disco vacío identificado, sfdisk de ese dispositivo con este fichero y lsblk muestran el trozo. Si lsblk no cambia, el sfdisk no era contra ese dispositivo.

# Volúmenes LVM

LVM mete una capa entre el disco y el sistema de ficheros. El disco, o un trozo, se vuelve volumen físico con pvcreate. Uno o varios físicos forman un grupo, vgcreate. Dentro del grupo creas volúmenes lógicos con lvcreate, del tamaño que pidas, sin repartir el disco a mano otra vez. El lógico datos de este ejercicio mide 64 megabytes en el grupo vgacademia. La comprobación mira el grupo, el nombre y un tamaño entre 60 y 70 megabytes, porque el redondeo a extents puede mover un poco la cifra y no debe depender de una versión.

Solo en una VM desechable y con los nombres reservados para esta práctica. Antes de repetir, comprueba los dispositivos y ejecuta la reversión del intento anterior. Si hay datos ajenos, para. Usa /srv/study-vgacademia.img de 128 MiB. losetup -f --show asocia la imagen y devuelve el dispositivo. Verifica con losetup -j la asociación antes de actuar. wipefs elimina firmas y vgremove destruye los volúmenes del grupo. No uses un disco físico.

No hace falta dar formato todavía. Este ejercicio comprueba que el volumen existe. El siguiente crea y monta otro volumen independiente. Mezclar los dos en uno es posible y más fácil de equivocar. Crea el volumen y para.

lvs --units m muestra el tamaño en megabytes. Si no aparece vgacademia/datos, el grupo tiene otro nombre o el lógico no se creó.

## Cómo se hace

Crea el grupo vgacademia sobre un fichero de bucle de 128 MB en /srv, nunca sobre un disco del sistema, y el lógico datos de 64 megabytes. La comprobación acepta de 60 a 70 por el redondeo a extents. Quita el grupo si ya existía, suelta el bucle anterior y limpia firmas viejas antes de pvcreate. No formatees todavía.

```sh
(
set -e
sudo vgremove -f vgacademia 2>/dev/null || true
sudo mkdir -p /srv
img=/srv/study-vgacademia.img
devs=$(sudo losetup -j "$img" | cut -d: -f1)
for x in $devs; do sudo losetup -d "$x"; done
test -z "$(sudo losetup -j "$img")"
test ! -L "$img"
sudo dd if=/dev/zero of="$img" bs=1M count=128 status=none
loop=$(sudo losetup -f --show "$img")
sudo wipefs -a "$loop"
sudo pvcreate -ff -y "$loop"
sudo vgcreate vgacademia "$loop"
sudo lvcreate -n datos -L 64M vgacademia
)
```

## Errores típicos

Crear el grupo con otro nombre. Pedir 64G en lugar de 64M. Usar el disco del sistema. Olvidar wipefs y que pvcreate se niegue por una firma ext4 vieja. Crear el lógico en otro grupo que ya tenías. Confiar en /dev/sdX literal en una máquina donde ese nodo no existe.

## Cómo comprobarlo

sudo lvs vgacademia/datos muestra unos 64 megabytes. La comprobación acepta de 60 a 70. Si lvs dice que no encuentra el volumen, el nombre o el grupo no son los pedidos. Confirma con losetup -j /srv/study-vgacademia.img que has usado la imagen de prácticas.

# Montar con UUID

Un sistema de ficheros es la estructura que guarda ficheros dentro de un volumen. mkfs.ext4 lo crea. -F sigue adelante aunque el dispositivo parezca un disco entero. Montar es enganchar ese sistema en una carpeta, aquí /srv/study-mnt. Mientras está montado, escribir en esa carpeta escribe en el volumen. Al desmontar, la carpeta queda vacía y los datos siguen en el volumen.

El nombre /dev/vgmnt/datos depende de que el grupo siga llamándose así. En el arranque es más estable el UUID, un identificador del sistema de ficheros que blkid imprime. La línea de /etc/fstab usa UUID= ese valor, la carpeta, el tipo ext4 y las opciones defaults,nofail. nofail hace que un disco ausente no pare el arranque de la máquina de prácticas. La comprobación de arranque mira si fstab o una unidad de montaje cita la carpeta. mount -a aplica fstab ahora, sin reiniciar.

El UUID identifica el sistema de ficheros, pero fstab no vuelve a asociar la imagen al dispositivo loop tras reiniciar. Sin ese paso y la activación del grupo, nofail permite arrancar sin el montaje. Aquí compruebas el montaje actual y su entrada en fstab. Usa /srv/study-vgmnt.img exclusivamente para vgmnt.

Escribe un fichero ok.txt con la palabra listo dentro del montaje. Eso demuestra que no montaste una carpeta vacía del disco del sistema, sino el volumen nuevo.

## Cómo se hace

Formatea el lógico, móntalo en /srv/study-mnt y déjalo en fstab por UUID. El fichero ok.txt contiene listo.

```sh
(
set -e
sudo umount /srv/study-mnt 2>/dev/null || true
sudo vgremove -f vgmnt 2>/dev/null || true
sudo mkdir -p /srv
img=/srv/study-vgmnt.img
devs=$(sudo losetup -j "$img" | cut -d: -f1)
for x in $devs; do sudo losetup -d "$x"; done
test -z "$(sudo losetup -j "$img")"
test ! -L "$img"
sudo dd if=/dev/zero of="$img" bs=1M count=128 status=none
loop=$(sudo losetup -f --show "$img")
sudo wipefs -a "$loop"
sudo pvcreate -ff -y "$loop"
sudo vgcreate vgmnt "$loop"
sudo lvcreate -n datos -L 64M vgmnt
sudo mkfs.ext4 -F /dev/vgmnt/datos
sudo mkdir -p /srv/study-mnt
uuid=$(sudo blkid -s UUID -o value /dev/vgmnt/datos)
test -n "$uuid"
sudo sed -i '\|[[:space:]]/srv/study-mnt[[:space:]]|d' /etc/fstab
echo "UUID=${uuid} /srv/study-mnt ext4 defaults,nofail 0 2" | sudo tee -a /etc/fstab
sudo mount /srv/study-mnt
mountpoint -q /srv/study-mnt
echo listo | sudo tee /srv/study-mnt/ok.txt >/dev/null
)
```

Detente si blkid no devuelve un UUID.

## Errores típicos

Poner /dev/sdX en fstab: al reiniciar el nombre puede ser otro. Olvidar mount -a y creer que fstab ya montó. Formatear el disco del sistema. Montar en una carpeta que ya tenía ficheros y taparlos. Repetir la solución y acumular líneas UUID rotas porque no borraste la anterior.

## Cómo comprobarlo

findmnt /srv/study-mnt muestra ext4. cat /srv/study-mnt/ok.txt muestra listo. grep study-mnt /etc/fstab muestra UUID= y no un /dev/sd que cambie. Si findmnt no lista la carpeta, no está montada ahora. Si al rearrancar desaparece, fstab no tiene la línea o el UUID no es el de ese volumen.

# Memoria de intercambio

La memoria de intercambio es un sitio donde el núcleo puede dejar páginas que no caben en RAM. Puede ser un volumen o un fichero. Este ejercicio usa un fichero de 64 megabytes, /srv/study-swap, para no pedir otro disco. dd lo llena de ceros. chmod 600 evita que otro usuario lo lea: una página de memoria volcada ahí puede tener datos de un proceso. mkswap escribe la firma. swapon lo activa. La línea de fstab es la ruta, none, el tipo swap y las opciones sw,nofail, para que un fichero ausente no pare el arranque.

swapon --show lista lo que está activo, con la ruta. La comprobación busca /srv/study-swap en esa lista. No basta con que la máquina ya tenga otra swap: tiene que aparecer este fichero. Un fichero creado y no activado existe y no sale en la lista.

Quita la línea vieja de fstab antes de añadir la nueva, igual que con el montaje. 64 megabytes es poco para trabajar y bastante para ver el mecanismo. No uses este fichero como la swap de una máquina con carga. Es de práctica. swapoff y borrar el fichero deshacen el ejercicio.

dd con bs=1M y count=64 tarda poco. No uses count en gigabytes. mkswap sobre un fichero que está en uso como swap falla: haz swapoff antes de repetir.

## Cómo se hace

Crea el fichero, fírmalo, actívalo y anótalo en fstab.

```sh
(
set -e
if sudo swapon --show=NAME --noheadings | grep -Fxq /srv/study-swap; then sudo swapoff /srv/study-swap; fi
sudo install -m 600 /dev/null /srv/study-swap
sudo dd if=/dev/zero of=/srv/study-swap bs=1M count=64 status=none
sudo chmod 600 /srv/study-swap
sudo mkswap /srv/study-swap
sudo swapon /srv/study-swap
sudo sed -i '\|^[[:space:]]*/srv/study-swap[[:space:]]|d' /etc/fstab
echo '/srv/study-swap none swap sw,nofail 0 0' | sudo tee -a /etc/fstab
)
```

## Errores típicos

Olvidar swapon y dejar solo el fichero. Permisos abiertos. Apuntar fstab a otra ruta. Activar el fichero y no anotarlo: tras reiniciar no vuelve. Usar el disco del sistema como swap y destruir el sistema de ficheros. Repetir mkswap sin swapoff.

## Cómo comprobarlo

swapon --show contiene /srv/study-swap. grep study-swap /etc/fstab muestra la línea swap. Si --show no lo lista, no está activo. Si el tamaño sale cerca de 64 megabytes, dd escribió lo pedido.

# RAID con mdadm

RAID1 guarda los mismos datos en dos dispositivos. Si uno falla, el otro sigue. No sustituye a una copia en otra máquina: un borrado se replica. mdadm crea el conjunto. Este ejercicio usa dos ficheros de 32 megabytes enganchados como dispositivos de bucle, para no pedir dos discos físicos. losetup -f --show elige un bucle libre y lo asocia. El conjunto se llama /dev/md/academia, nivel 1, dos dispositivos, metadatos 1.2.

--force acepta dispositivos que no son discos enteros, como los bucles. La pregunta de confirmación se responde con yes por la entrada estándar, porque una solución pegada no puede quedarse esperando. Si el conjunto ya existe, mdadm --stop lo para antes de crearlo otra vez. Parar un conjunto que no es el de la práctica sería un error: el nombre academia lo evita.

mdadm --detail /dev/md/academia muestra el nivel. La comprobación busca el texto raid1. No mira el nombre del bucle, que cambia. No hace falta dar formato para este ejercicio. El detalle basta para ver que el nivel es el pedido. Un RAID0 diría raid0 y no cumpliría.

Los ficheros de respaldo viven en /srv/study-raid. Bórralos al repetir solo si has soltado los bucles. losetup -d del dispositivo concreto, no losetup -D, que suelta todos los bucles de la máquina.

## Cómo se hace

Dos imágenes, dos bucles y un espejo llamado academia.

```sh
(
set -e
if ! sudo mdadm --version >/dev/null 2>&1; then sudo apt-get update && sudo apt-get install -y mdadm || sudo dnf install -y mdadm; fi
sudo mdadm --stop /dev/md/academia 2>/dev/null || true
sudo mkdir -p /srv/study-raid
for img in /srv/study-raid/a.img /srv/study-raid/b.img; do
  for dev in $(sudo losetup -j "$img" | cut -d: -f1); do sudo losetup -d "$dev"; done
  test -z "$(sudo losetup -j "$img")"
done
sudo dd if=/dev/zero of=/srv/study-raid/a.img bs=1M count=32 status=none
sudo dd if=/dev/zero of=/srv/study-raid/b.img bs=1M count=32 status=none
a=$(sudo losetup -f --show /srv/study-raid/a.img)
b=$(sudo losetup -f --show /srv/study-raid/b.img)
printf 'yes\n' | sudo mdadm --create /dev/md/academia --level=1 --raid-devices=2 --metadata=1.2 --force "$a" "$b"
)
```

## Errores típicos

Crear raid0. Usar un solo dispositivo. Dejar la pregunta de mdadm sin respuesta y que la solución se pare. Nombrar el conjunto de otra forma. Soltar todos los bucles de la máquina. Dar por bueno el detalle de otro conjunto que ya era raid1.

## Cómo comprobarlo

sudo mdadm --detail /dev/md/academia contiene raid1. Si dice que no existe, el create no usó ese nombre. Si el nivel es otro, --level no era 1.

# Un export NFS abierto

NFS deja que otra máquina monte una carpeta tuya. /etc/exports lista qué carpeta y para quién. Una línea con asterisco, en el sitio del cliente, ofrece la carpeta a cualquiera que llegue. En una práctica eso sobra y es el incidente: el apunte que te dejan usa el asterisco. La línea buena limita el cliente a 127.0.0.1, esta misma máquina. Las opciones rw,sync,no_subtree_check son las de un export sencillo de laboratorio: escritura, confirmación antes de responder, y sin el chequeo de subárbol que complica los renombrados.

Comprueba que /srv/study-share existe y que contiene ok.txt. Después de editar /etc/exports, aplica los cambios con exportfs -ra. Comprueba en la lista de exportaciones que solo aparece el cliente local para ese directorio. Un comentario sobre un permiso antiguo es útil para documentar el incidente y no afecta a los clientes activos.

Conserva las exportaciones de otros directorios. Modifica solo las entradas activas de /srv/study-share. En Debian el paquete suele llamarse nfs-kernel-server y en otras distribuciones nfs-utils. Busca el que incluya exportfs. Una vez aplicada la configuración, consulta los clientes efectivos para detectar permisos que no esperabas. Un segundo origen puede estar en otra línea o en la misma que el primero.

## Cómo se hace

Publica la carpeta solo hacia 127.0.0.1.

```sh
(
set -e
if ! command -v exportfs >/dev/null; then
  if command -v apt-get >/dev/null; then
    sudo apt-get update
    sudo apt-get install -y nfs-kernel-server
  elif command -v dnf >/dev/null; then
    sudo dnf install -y nfs-utils
  fi
fi
sudo mkdir -p /srv/study-share
echo listo | sudo tee /srv/study-share/ok.txt >/dev/null
sudo touch /etc/exports
sudo sed -i '\|^[[:space:]]*/srv/study-share[[:space:]]|d' /etc/exports
echo '/srv/study-share 127.0.0.1(rw,sync,no_subtree_check)' | sudo tee -a /etc/exports
sudo exportfs -ra

sudo exportfs -s
)
```

## Errores típicos

Dejar el asterisco en una segunda línea. Olvidar exportfs -ra. Exportar una carpeta que no existe. Abrir la escritura al mundo y creer que 127.0.0.1 en un comentario basta. Sustituir el fichero entero y borrar exports ajenos.

## Cómo comprobarlo

Comprueba con exportfs -s que /srv/study-share solo admite 127.0.0.1. Si aparecen otros clientes, revisa las entradas activas de ese directorio y vuelve a aplicar la configuración.

# Una sesión iSCSI

iSCSI presenta un disco a través de la red. El target ofrece el disco. El initiator se conecta y ve un dispositivo de bloques. Este ejercicio levanta los dos en la misma máquina, contra 127.0.0.1, para no depender de otro equipo. El nombre del target es iqn.2026-03.lab.academia:disco. El almacén es un fichero de 32 megabytes, /srv/study-iscsi.img, dado de alta como backstore fileio de nombre academia.

targetcli aplica esas piezas: el backstore, el target, un LUN que apunta al backstore, y un portal en 127.0.0.1:3260. generate_node_acls=1 y authentication=0 dejan entrar al initiator de la práctica sin una cuenta. demo_mode_write_protect=0 permite escribir. Es una práctica local, no un target expuesto. saveconfig guarda la configuración del target. Comprueba en configfs que el único portal sea 127.0.0.1:3260 antes de crear el LUN y permitir escritura sin autenticación. Si queda un portal IPv4 o IPv6 adicional, para.

Luego el initiator descubre y entra: iscsiadm -m discovery contra 127.0.0.1, e iscsiadm -m node con el iqn y --login. iscsiadm -m session lista las sesiones. La comprobación busca el iqn en esa lista. Si el comando falla porque no hay initiator o no hay target, no hay sesión que valga y la aplicación lo dirá. No copies una sesión inventada.

Los paquetes no se llaman igual en todas partes. Hace falta targetcli, a veces como targetcli-fb, y el initiator open-iscsi. Instálalos con el gestor de la máquina, sin fijar una versión. El portal 3260 tiene que estar libre.

## Cómo se hace

Crea el target local, descúbrelo y entra. La sesión tiene que mostrar iqn.2026-03.lab.academia:disco.

```sh
(
set -e
iqn=iqn.2026-03.lab.academia:disco
if ! command -v targetcli >/dev/null || ! command -v iscsiadm >/dev/null; then
  if command -v apt-get >/dev/null; then
    sudo apt-get update
    sudo apt-get install -y open-iscsi targetcli-fb || sudo apt-get install -y open-iscsi targetcli
  elif command -v dnf >/dev/null; then
    sudo dnf install -y targetcli iscsi-initiator-utils
  fi
fi
sudo test ! -e /srv/study-iscsi.img
sudo test ! -L /srv/study-iscsi.img
sudo dd if=/dev/zero of=/srv/study-iscsi.img bs=1M count=32 status=none
sudo targetcli /backstores/fileio create academia /srv/study-iscsi.img
sudo targetcli /iscsi create "$iqn"
np="/sys/kernel/config/target/iscsi/$iqn/tpgt_1/np"
if sudo test -d "$np/0.0.0.0:3260"; then
  sudo targetcli /iscsi/"$iqn"/tpg1/portals delete 0.0.0.0 3260
fi
sudo targetcli /iscsi/"$iqn"/tpg1/portals create 127.0.0.1 3260
test "$(sudo ls -1 "$np")" = 127.0.0.1:3260
sudo targetcli /iscsi/"$iqn"/tpg1/luns create /backstores/fileio/academia
sudo targetcli /iscsi/"$iqn"/tpg1 set attribute generate_node_acls=1 authentication=0 demo_mode_write_protect=0
sudo targetcli saveconfig
sudo iscsiadm -m discovery -t st -p 127.0.0.1
sudo iscsiadm -m node -T "$iqn" -p 127.0.0.1 --login

sudo iscsiadm -m session
)
```

Al terminar, cierra la sesión, elimina el nodo, el target y el backstore, y guarda la configuración antes de retirar la imagen.

## Errores típicos

Un iqn distinto del pedido. Olvidar el login y mirar solo el discovery. Dejar authentication en 1 sin crear la cuenta, y que el login falle. Usar un portal en una dirección que no es local. Parar iscsid y no tener quién haga el login. Dar por buena la configuración de targetcli sin una sesión.

## Cómo comprobarlo

sudo iscsiadm -m session contiene iqn.2026-03.lab.academia:disco. Si dice que no hay sesiones activas, el login no se hizo o el target no escucha. Revisa el portal y el LUN antes de cambiar el iqn.

# La instantánea que salva

Una instantánea LVM es un lógico que guarda lo que cambia en el original a partir de ese momento. Lo de antes permanece en la instantánea. Sirve para volver atrás un fichero que vas a modificar, no para sustituir una copia fuera de la máquina: si se rompe el grupo, se rompen las dos. El tamaño de la instantánea es el de los cambios, no el del origen. 16 megabytes bastan para un fichero pequeño. Si se llena, la instantánea se invalida.

El incidente es ese orden. Primero escribes bien.txt con la palabra bien en el volumen datos del grupo vgfoto. Desmontas. Creas la instantánea foto. Vuelves a montar el original y sustituyes el contenido por mal. La instantánea, montada en otra carpeta, sigue diciendo bien. Quien monta el original y lee mal no ha enseñado la instantánea. La comprobación lee /srv/study-foto/bien.txt y espera bien. También comprueba que el lógico foto existe, entre 12 y 20 megabytes.

El grupo va sobre un fichero de bucle de 64 megabytes, separado de las demás imágenes, para no pisarlos. pvcreate, vgcreate vgfoto, lvcreate datos de 32M, formato, el fichero, umount, la instantánea, el destrozo del original y el montaje de foto. umount antes de la instantánea evita crear el snapshot con el sistema montado de una forma que luego confundes al volver a montar. Se puede snapshot en caliente. Aquí el umount deja el orden a la vista.

lvcreate --size 16M --snapshot --name foto /dev/vgfoto/datos es la orden. El nombre foto es el que se comprueba.

## Cómo se hace

Después de escribir bien y desmontar, crea la instantánea, estropea el original y monta foto en /srv/study-foto.

```sh
(
set -e
sudo umount /srv/study-foto /srv/study-vivo 2>/dev/null || true
sudo lvremove -f vgfoto/foto vgfoto/datos 2>/dev/null || true
sudo vgremove -f vgfoto 2>/dev/null || true
sudo mkdir -p /srv
img=/srv/study-vgfoto.img
devs=$(sudo losetup -j "$img" | cut -d: -f1)
for x in $devs; do sudo losetup -d "$x"; done
test -z "$(sudo losetup -j "$img")"
test ! -L "$img"
sudo dd if=/dev/zero of="$img" bs=1M count=64 status=none
loop=$(sudo losetup -f --show "$img")
sudo wipefs -a "$loop"
sudo pvcreate -ff -y "$loop"
sudo vgcreate vgfoto "$loop"
sudo lvcreate -n datos -L 32M vgfoto
sudo mkfs.ext4 -F /dev/vgfoto/datos
sudo mkdir -p /srv/study-vivo
sudo mount /dev/vgfoto/datos /srv/study-vivo
echo bien | sudo tee /srv/study-vivo/bien.txt >/dev/null
sudo umount /srv/study-vivo
sudo lvcreate --size 16M --snapshot --name foto /dev/vgfoto/datos
sudo mount /dev/vgfoto/datos /srv/study-vivo
echo mal | sudo tee /srv/study-vivo/bien.txt >/dev/null
sudo umount /srv/study-vivo
sudo mkdir -p /srv/study-foto
sudo mount /dev/vgfoto/foto /srv/study-foto
)
```

## Errores típicos

Montar el original en la carpeta de la comprobación. Crear la instantánea después de escribir mal. Un tamaño diminuto que se llena al modificar. Usar el grupo vgacademia y chocar con el otro ejercicio. Leer el fichero antes de montar la instantánea y creer que ya está.

## Cómo comprobarlo

cat /srv/study-foto/bien.txt muestra bien. lvs vgfoto/foto muestra unos 16 megabytes. Si el fichero dice mal, montaste el volumen vivo. Si foto no existe, el snapshot no se creó con ese nombre.

# La copia de la noche

Una copia es un segundo sitio con los datos, que sobrevive a que borres el primero. El archivo de este proyecto es ~/study-lab/backup/noche.tar, hecho con tar desde ~/study-lab/share. tar -c crea. -f nombra el archivo. -C cambia a la carpeta para que dentro del archivo la ruta sea ok.txt y no una ruta absoluta del día. Restaurar es tar -x en otra carpeta, ~/study-lab/restore. Si ok.txt reaparece ahí con la palabra listo, el archivo de verdad contiene el fichero. Un archivo vacío o un manifiesto escrito a mano no restauran esa palabra.

El script ~/study-lab/storage/copia.sh es la orden que repetirías de noche. Tiene que contener la llamada a tar y la ruta noche.tar. Lo ejecutas una vez para dejar hecha la copia de la práctica. Un script que no se ha lanzado no crea el archivo, y la comprobación mira el archivo y el fichero restaurado, no solo el texto del script.

No hace falta cron con un usuario fijo: el nombre de la cuenta cambia y una línea de cron en el usuario equivocado no demuestra la copia. El script es lo que programarías. La prueba de que funciona es la restauración. Puedes borrar share/ok.txt después de restaurar y el restore sigue teniendo el suyo: son ficheros distintos. Si al borrar el de share desaparece el de restore, no copiaste: era el mismo fichero o un enlace.

Las carpetas son de tu study-lab. No hace falta root. Repetir el script sobrescribe el tar y vuelve a extraer. Es idempotente.

## Cómo se hace

Deja listo en share/ok.txt, archiva y restaura con el script.

```sh
mkdir -p ~/study-lab/share ~/study-lab/backup ~/study-lab/storage
printf '%s\n' listo > ~/study-lab/share/ok.txt
cat > ~/study-lab/storage/copia.sh << 'EOF'
#!/bin/sh
tar -C "$HOME/study-lab/share" -cf "$HOME/study-lab/backup/noche.tar" ok.txt
mkdir -p "$HOME/study-lab/restore"
tar -C "$HOME/study-lab/restore" -xf "$HOME/study-lab/backup/noche.tar"
EOF
sh ~/study-lab/storage/copia.sh
```

## Errores típicos

Archivar la carpeta restore dentro del propio tar y liar las rutas. Usar una ruta absoluta dentro del archivo y extraer encima de share. Escribir listo en restore a mano sin tar. Olvidar ejecutar el script. Borrar el tar después de extraer: la comprobación también mira que el archivo exista.

## Cómo comprobarlo

~/study-lab/backup/noche.tar existe. ~/study-lab/restore/ok.txt contiene listo. copia.sh menciona noche.tar. Borra restore y vuelve a extraer: la palabra tiene que volver. Si no vuelve, el archivo no la tenía.
