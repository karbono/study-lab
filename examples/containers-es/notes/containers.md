# El primer repositorio

Un repositorio Git es una carpeta con historia. Dentro vive `.git`, que no tocas a mano. Fuera están tus ficheros. git init crea esa historia en la carpeta actual. Si la carpeta ya tiene ficheros, init no los incluye: solo prepara el sitio. Hay que añadirlos y confirmarlos. Hasta el commit, el fichero está en el disco y no en la historia.

El flujo corto es siempre el mismo. Escribes el fichero. git add leeme.txt copia esa versión al índice, la zona de preparación. git commit guarda el índice como una foto con un mensaje. El mensaje de este ejercicio es exactamente note-1. No es un adorno: la comprobación busca ese texto en git log. Un mensaje distinto, aunque sea mejor escrito, no coincide.

La máquina de prácticas puede no tener un nombre de autor configurado. Sin él, el commit se niega. Pasar -c user.name=Study y -c user.email=study@study.invalid en el propio commit fija el autor de esa orden y no cambia la configuración global. Así el ejercicio no depende de un git config previo.

Trabaja dentro de ~/study-lab/tienda. Las comprobaciones de Git miran esa carpeta, no tu casa. Si haces el commit en otro sitio, el fichero puede estar bien y el log de tienda seguir vacío. mkdir -p y cd dejan el sitio claro. Apartar la carpeta al empezar hace que repetir el ejercicio no mezcle commits viejos con el nuevo.

## Cómo se hace

Crea leeme.txt con la palabra Academia, inicia el repositorio y confirma con el mensaje note-1.

```sh
mkdir -p ~/study-lab/tienda
cd ~/study-lab/tienda
printf '%s\n' Academia > leeme.txt
git init
git add leeme.txt
git -c user.name=Study -c user.email=study@study.invalid -c commit.gpgsign=false commit -m note-1
```

## Errores típicos

Hacer commit sin add: Git dice que no hay nada que confirmar, o confirma un índice vacío. Confirmar en el directorio padre y dejar tienda como una carpeta sin .git. Cambiar el mensaje. Olvidar el salto de línea no rompe este fichero, pero printf con %s y \n deja una línea limpia que contains puede buscar.

## Cómo comprobarlo

git -C ~/study-lab/tienda log --oneline tiene que mostrar note-1. git -C ~/study-lab/tienda ls-files tiene que mostrar leeme.txt. cat del fichero muestra Academia. Si log dice que no es un repositorio, el init fue en otra carpeta.

# La historia de commits

Cada commit apunta al anterior. El segundo no sustituye al primero: lo cita. git log los enseña del más nuevo al más viejo. Por eso un ejercicio que pide el mensaje note-2 sigue viendo note-1 más abajo. Borrar el primer commit para "dejar solo el segundo" reescribe la historia y no hace falta. Añade otro commit encima.

El índice es la lista de lo que entrará en el próximo commit. Un fichero nuevo no entra solo. Si creas precio.txt y haces commit sin add, ese commit repite el anterior y el fichero sigue sin seguimiento. git status lo diría, pero su texto cambia con el idioma de la máquina. No fíes una prueba a una frase en inglés o en español. Fíala al mensaje, que tú eliges, y a ls-files, que lista rutas.

Haz los dos commits en orden. Primero leeme.txt con note-1. Después precio.txt con el texto 12 y el mensaje note-2. Así log contiene los dos mensajes y se ve que sabes añadir un cambio después del primero. Un solo commit con los dos ficheros y el mensaje note-2 también dejaría note-2 en el log, pero no demostraría el segundo paso. Sigue el orden.

El contenido de precio.txt es la línea 12. La comprobación busca ese texto en el fichero, no en el mensaje. Puedes tener el commit bueno y el fichero vacío si hiciste add antes de escribir. Escribe, añade y entonces confirma.

## Cómo se hace

Dos commits en ~/study-lab/tienda. El segundo mensaje es note-2 y el fichero precio.txt contiene 12.

```sh
printf '%s\n' 12 > precio.txt
git add precio.txt
git -c user.name=Study -c user.email=study@study.invalid -c commit.gpgsign=false commit -m note-2
```

Eso supone que note-1 ya está hecho en esa carpeta. Si empiezas de cero, repite antes el commit de leeme.txt.

## Errores típicos

Un solo commit con los dos ficheros y un mensaje distinto de note-2. Añadir precio.txt vacío. Hacer el segundo commit fuera de tienda. Enmendar el primero con --amend y perder note-1: no hace falta enmendar. El segundo commit es un commit nuevo.

## Cómo comprobarlo

git -C ~/study-lab/tienda log tiene que incluir note-2 y note-1 en commits distintos. cat ~/study-lab/tienda/precio.txt tiene que mostrar 12. Si log solo tiene note-1, el segundo commit no se hizo. Si el fichero muestra otra cosa, escribiste después de añadir o no llegaste a guardar.

# Ramas

Una rama es un nombre que apunta a un commit. No es una copia de la carpeta. master o main, según la versión y la configuración, apuntan al commit en el que estás al empezar. git checkout -b taller crea el nombre taller y te coloca en él. A partir de ahí, los commits nuevos mueven taller y dejan la rama anterior donde estaba.

El nombre que pide el ejercicio es exactamente taller. git branch lista los nombres locales. La línea activa lleva un asterisco. La comprobación busca el texto taller, así que el asterisco no estorba. Un nombre traducido o con mayúscula no coincide.

Crear la rama no crea un commit. Si acabas de hacer init y aún no hay commit, checkout -b puede crear la rama igual en las versiones recientes, pero lo seguro es confirmar primero y ramificar después. Así taller apunta a un commit de verdad y no a una rama sin nacimiento. El mensaje puede ser note-1. La comprobación de este ejercicio mira la rama, no el mensaje, pero el commit evita un fallo de Git viejo.

Cambiar de rama con trabajo a medias puede negarse si los ficheros chocarían. Aquí no hay conflicto: creas la rama justo después del commit, con el árbol limpio. No hace falta guardar un stash.

## Cómo se hace

Confirma un fichero y crea la rama taller.

```sh
git checkout -b taller
git branch
```

git branch tiene que listar taller. El resto del repositorio se prepara como en el primer capítulo, dentro de ~/study-lab/tienda.

## Errores típicos

Crear la rama en otra carpeta. Llamarla taller-1 o Taller. Quedarte en master y creer que el nombre existe porque lo pensaste: si no lanzaste checkout -b o branch, no está. Borrar .git y volver a init, con lo que la rama se pierde aunque el fichero siga.

## Cómo comprobarlo

git -C ~/study-lab/tienda branch tiene que contener taller. Si la orden dice que no es un repositorio, no hay .git en esa carpeta. Si lista master o main y no taller, la rama no se creó o se creó en otro clon.

# Etiquetas

Una etiqueta es un nombre fijo para un commit. Una rama se mueve cuando confirmas. Una etiqueta ligera no. Por eso sirve para marcar la versión que quieres recordar: v1 sigue señalando el mismo commit aunque luego hagas más. git tag v1 pone esa etiqueta en el commit en el que estás. git tag sin más lista las etiquetas. La comprobación busca v1 en esa lista.

La etiqueta no es el mensaje del commit. Puedes tener el mensaje note-1 y la etiqueta v1 a la vez. No hace falta que el mensaje diga v1. Tampoco hace falta una etiqueta anotada, de las que piden otro mensaje: la ligera basta y su nombre sale igual en git tag.

Pon la etiqueta después del commit. Si la pones antes de tener commit, Git no tiene a qué apuntar. El orden es init, add, commit, tag. Si repites el ejercicio, una etiqueta v1 ya existente se niega a moverse sin -f. Como la solución puede apartar la carpeta y empezar de cero, no hace falta forzar. Forzar una etiqueta en un repositorio compartido reescribe lo que otros ya vieron. Aquí el repositorio es de práctica y nace de nuevo.

El nombre es v1, en minúscula, con el dígito. V1 no es el mismo nombre. Las etiquetas distinguen mayúsculas. Puedes tener varias etiquetas en el mismo commit: v1 y una segunda de prueba conviven. Este ejercicio solo mira v1. No borres las demás si ya estaban, y no hace falta crearlas. Una etiqueta ligera no lleva mensaje propio. Si alguien te pide anotar quién la puso y cuándo, entonces sería git tag -a, que aquí no se usa porque el nombre solo ya identifica la versión de la práctica.

## Cómo se hace

Confirma en ~/study-lab/tienda y etiqueta ese commit.

```sh
git tag v1
git tag
```

## Errores típicos

Crear una rama llamada v1 en lugar de una etiqueta. git branch listaría v1 y git tag no. Anotar un mensaje y olvidar el nombre. Etiquetar en el directorio que no es tienda. Escribir v1 en el fichero y no en Git: el fichero no es la lista de etiquetas.

## Cómo comprobarlo

git -C ~/study-lab/tienda tag tiene que imprimir v1. git -C ~/study-lab/tienda log -1 --oneline confirma que hay un commit al que esa etiqueta puede apuntar. Si tag no imprime nada, la etiqueta no está. Si imprime otra cosa, el nombre no es el pedido.

# Un secreto en el historial

Un secreto en un fichero no se arregla solo con borrarlo del disco si ya entró en un commit. git log -p muestra el parche de cada commit. El texto sigue ahí aunque el fichero de ahora ya no lo tenga. Por eso este incidente pide dos cosas: que notas.txt no contenga pista-roja, y que ningún parche del log la contenga. La forma simple de cumplir las dos es no confirmarla nunca. Escribe el fichero ya limpio y haz un solo commit.

El fichero bueno es una línea: precio 12. El fichero de partida trae además la línea pista-roja. Sustituye el fichero entero, no intentes comentar la línea. Git no entiende comentarios dentro de un txt. Luego init, add y commit con el mensaje note-clean. Si ya confirmaste la pista, aparta el repositorio de prácticas antes de empezar con uno limpio. Si expones una credencial real, revócala y sustitúyela. Cambiar el historial local no modifica las copias de otras personas.

No hace falta un segundo commit que "arregle" el primero. Ese segundo commit deja el secreto en el primero, y log -p lo enseña. --amend solo vale si el commit malo no ha salido de tu máquina y reescribes ese único commit. Es más fácil no crearlo.

La comprobación del fichero es independiente de la del log. Puedes tener el fichero limpio y el historial sucio, o al revés si alguien vuelve a escribir la línea después del commit. Las dos tienen que estar limpias a la vez.

## Cómo se hace

Deja notas.txt solo con precio 12 y confirma ese contenido con note-clean, sin haber confirmado antes la línea prohibida.

```sh
mkdir -p ~/study-lab
backup=$(mktemp -d ~/study-lab/previous.XXXXXXXX) &&
for item in tienda; do
  if [ -e "$HOME/study-lab/$item" ] || [ -L "$HOME/study-lab/$item" ]; then
    mv -- "$HOME/study-lab/$item" "$backup/"
  fi
done
mkdir -p ~/study-lab/tienda
printf '%s\n' 'precio 12' > ~/study-lab/tienda/notas.txt
cd ~/study-lab/tienda
git init
git add notas.txt
git -c user.name=Study -c user.email=study@study.invalid -c commit.gpgsign=false commit -m note-clean
```

## Errores típicos

Confirmar el fichero de partida y luego borrar la línea en un segundo commit. Dejar la palabra en un mensaje de commit: el log también lo mostraría. Sustituir la línea por otra que todavía contiene esas letras. Hacer el commit fuera de tienda, con lo que el log de la carpeta de la prueba no tiene note-clean.

## Cómo comprobarlo

cat ~/study-lab/tienda/notas.txt muestra precio 12 y no muestra pista-roja. git -C ~/study-lab/tienda log -p no contiene pista-roja y sí contiene note-clean. Si el parche la enseña, esa historia no sirve: aparta la carpeta y repite el commit limpio.

# El Dockerfile

Un Dockerfile es una receta de imagen. Cada instrucción crea una capa. FROM elige la base. Aquí la base es python:3-alpine, un Python 3 sobre una base pequeña. No se fija el parche de la versión a propósito: el ejercicio corrige el texto de la receta, no una compilación concreta. WORKDIR /app es la carpeta de trabajo dentro de la imagen. COPY leeme.txt /app/leeme.txt mete ese fichero de tu contexto en la imagen. El contexto es la carpeta desde la que construyes. Si leeme.txt no está ahí, COPY falla. CMD es lo que se ejecuta cuando el contenedor arranca, si nadie pasa otro comando.

Este ejercicio deja la receta escrita. Construir la imagen es el capítulo siguiente, porque construir pide Docker y, la primera vez, bajar la base. La receta ya se puede revisar sola. La comprobación busca dos líneas literales: FROM python:3-alpine y COPY leeme.txt /app/leeme.txt. Una base distinta o un COPY con otro destino no coinciden.

CMD no puede ser un programa que termina al instante si luego quieres ver el contenedor en marcha. python3 -c con time.sleep y un número grande mantiene el proceso vivo sin abrir un puerto y sin depender de un sleep del sistema, que en algunas imágenes mínimas no está. El proceso gasta casi nada. Parar el contenedor es docker rm -f, no matar Python a mano en el anfitrión.

Escribe el Dockerfile en ~/study-lab/tienda, junto a leeme.txt. Un Dockerfile en tu casa no es el de la práctica aunque el texto sea el bueno.

## Cómo se hace

leeme.txt contiene Academia. El Dockerfile copia esa ruta y se queda esperando con Python.

```dockerfile
FROM python:3-alpine
WORKDIR /app
COPY leeme.txt /app/leeme.txt
CMD ["python3", "-c", "import time; time.sleep(10**9)"]
```

## Errores típicos

FROM con una etiqueta de versión larga que el enunciado no pide. COPY de un fichero que no se llama leeme.txt. CMD con un print que termina: la imagen se construye y el contenedor se sale al momento. Guardar la receta como dockerfile en minúsculas: en Linux el nombre importa, y la herramienta busca Dockerfile si no le dices otra cosa. Este ejercicio usa el nombre Dockerfile.

## Cómo comprobarlo

El fichero ~/study-lab/tienda/Dockerfile contiene las dos líneas, tal cual. cat y una búsqueda de FROM python:3-alpine y de COPY leeme.txt /app/leeme.txt bastan. No hace falta docker build para dar por buena la receta. El arranque se comprueba en el capítulo siguiente.

# Un contenedor en marcha

Una imagen es la receta ya construida. Un contenedor es un proceso de esa imagen, con su propio sistema de ficheros de trabajo. docker build -t academia-nota . construye en la carpeta del Dockerfile y pone el nombre academia-nota a la imagen. docker run -d --name academy-nota --network none academia-nota crea el contenedor llamado academy-nota, lo deja detrás y no le da red. -d no significa que el programa interno viva para siempre: significa que el cliente de Docker no se queda enganchado. Si CMD termina, el contenedor se para igual.

El nombre academy-nota es el que mira la comprobación, tanto en docker ps como al inspeccionar el contenedor. Un nombre parecido no cuenta. Si ya existe de un intento anterior, run se niega. docker rm -f academy-nota antes de run deja el sitio libre. Borrar el contenedor no borra la imagen. Puedes volver a run sin construir otra vez, salvo que hayas cambiado el Dockerfile: entonces hay que construir de nuevo.

--network none evita publicar puertos. Este ejercicio no sirve una web. Solo necesita un proceso en marcha. time.sleep dentro de Python cumple eso. docker ps lista los que están corriendo. Uno parado sale en docker ps -a y no cumple el estado running.

Construir pide que el demonio Docker responda y, si la base no está en la máquina, que pueda bajarla. Si Docker no está, la aplicación lo dirá: no hay un sustituto que finja el contenedor. No des el ejercicio por hecho porque el Dockerfile existe. El capítulo anterior ya cubría la receta.

## Cómo se hace

Construye y arranca academy-nota desde ~/study-lab/tienda.

```sh
cd ~/study-lab/tienda
docker build -t academia-nota .
docker rm -f academy-nota >/dev/null 2>&1 || true
docker run -d --name academy-nota --network none academia-nota
```

## Errores típicos

run sin -d y creer que la terminal bloqueada es el fallo. Un CMD que imprime y sale, con lo que ps no lo muestra. Construir en una carpeta sin Dockerfile. Confundir la imagen academia-nota con el contenedor academy-nota. Comprueba con docker inspect que NetworkMode sea none.

## Cómo comprobarlo

docker ps --format '{{.Names}}' tiene que incluir academy-nota. docker inspect -f '{{.State.Running}}' academy-nota tiene que decir true. Si dice false, el proceso terminó: mira CMD. Si ps no conoce el nombre, run no llegó a crear ese contenedor.

# Compose con el nombre mal

Compose describe servicios en un fichero y los levanta juntos. El nombre del proyecto sale en docker compose ls. Aquí el proyecto se llama academia porque el fichero dice name: academia. Sin esa clave, Compose usa el nombre de la carpeta, que cambia según dónde lo copies. Fijarlo en el fichero deja la comprobación estable.

El incidente incluye un fichero compose.yaml que asigna academy-old al contenedor del servicio web. Cambia el nombre activo por academy-web. Puedes explicar el cambio en un comentario. Comprueba después qué nombre usa Docker al levantar el proyecto.

La imagen es python:3-alpine y el comando es el mismo sleep largo de Python, para que el contenedor siga en marcha. docker compose up -d lee el fichero y arranca. -d devuelve la terminal. Si el proyecto ya estaba creado con el nombre viejo, bajarlo antes evita dos contenedores. docker compose down identifica los recursos por proyecto y servicio. Si mantienes name: academia y el servicio web, puede retirar el contenedor anterior incluso tras cambiar container_name. Comprueba antes que el proyecto sea el de prácticas.

El fichero se llama compose.yaml y vive en ~/study-lab/tienda. Pasar -f con la ruta evita depender de la carpeta actual. Aun así, el contexto de build, si lo hubiera, sería relativo al fichero. Este incidente no construye: usa la imagen pública y un comando.

## Cómo se hace

Sustituye el nombre del contenedor y levanta el proyecto academia.

```yaml
name: academia
services:
  web:
    image: python:3-alpine
    container_name: academy-web
    command: ["python3", "-c", "import time; time.sleep(10**9)"]
```

Después: docker compose -f ~/study-lab/tienda/compose.yaml up -d

## Errores típicos

Un error frecuente es cambiar el nombre del servicio en lugar del contenedor. Otro es olvidar el nombre del proyecto y dejar que Compose lo deduzca de la carpeta. Si el terminal se queda mostrando registros, comprueba si has elegido ejecutar el proyecto en segundo plano.

## Cómo comprobarlo

Comprueba que docker compose ls muestra academia y que docker compose ps muestra academy-web en marcha. Si no aparece, revisa el directorio desde el que ejecutaste la orden y los registros del servicio web. Antes de volver a levantar el servicio, usa docker compose config para comprobar los nombres que Compose ha obtenido del YAML.

# Publicar la versión

Publicar junta las tres piezas. El código está en Git, con un commit cuyo mensaje es publish-1 y una etiqueta v1. Hay un remoto local, un repositorio desnudo en ~/study-lab/bare.git, y el clon de tienda lo tiene como origin. git push -u origin HEAD copia la rama actual allí. No hace falta un servidor en la red: un path local es un remoto de verdad. git remote -v muestra origin y esa ruta. La comprobación busca la palabra origin.

La imagen y el contenedor también forman parte de la publicación. El Dockerfile es el del capítulo de la receta. compose.yaml declara el proyecto academia y el contenedor academy-pub, para no chocar con academy-web de otro ejercicio. Construyes la imagen academia-pub y dejas ese contenedor en marcha, sin red, con el sleep de Python. Quitar antes un contenedor del mismo nombre hace que repetir la solución no falle a medias.

El orden que no se pisa es: ficheros, commit, etiqueta, remoto, push, build, run. El push necesita el commit. La etiqueta necesita el commit. El build necesita el Dockerfile y leeme.txt. El run necesita la imagen. Si adelantas el push, Git dirá que no hay nada que enviar o que no hay rama.

Conserva el trabajo anterior. Mueve la carpeta tienda y el remoto bare.git a una carpeta de reserva antes de empezar otra vez. Así puedes revisar después los commits de cada intento.

## Cómo se hace

Dentro de ~/study-lab/tienda: leeme.txt, Dockerfile y compose.yaml con container_name academy-pub. Commit publish-1, etiqueta v1, remoto origin hacia ~/study-lab/bare.git y push. Luego docker build -t academia-pub . y docker run -d --name academy-pub --network none academia-pub.

```sh
git init --bare ~/study-lab/bare.git
git remote add origin ~/study-lab/bare.git
git push -u origin HEAD
```

Esas tres órdenes van después del commit, en la carpeta tienda.

## Errores típicos

Etiquetar antes de confirmar. Añadir el remoto y no hacer push: remote -v igual muestra origin, así que la prueba del remoto puede pasar y la del trabajo en equipo no. Este ejercicio pide el push en la solución para que la publicación sea real; la comprobación automática mira la etiqueta, el mensaje, el remoto y el contenedor. Un container_name que sigue siendo academy-web mezcla dos ejercicios. Construir con un contexto vacío, sin leeme.txt, y ver fallar COPY.

## Cómo comprobarlo

git -C ~/study-lab/tienda log muestra publish-1. git tag muestra v1. git remote -v muestra origin. docker inspect del contenedor academy-pub dice que está en marcha. El Dockerfile contiene FROM python:3-alpine. Si el push dice rejected o no such remote, el bare no existe o el remote se añadió en otra carpeta.
