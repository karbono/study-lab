# La nube local con Moto

AWS es un conjunto de APIs. Crear un usuario, una red o un bucket es una petición HTTP firmada, no un clic con efectos ocultos. En una cuenta de pago esa petición llega a los centros de Amazon y puede generar coste. En este curso no sale de la máquina. Moto es un servicio que habla el mismo protocolo y responde como AWS, pero guarda los recursos en memoria. Si el proceso se para, lo creado desaparece. En un laboratorio eso es una ventaja: puedes romper la práctica y volver a empezar sin dejar facturas ni recursos olvidados.

Study Lab instala el CLI de AWS y arranca Moto escuchando solo en 127.0.0.1, en el puerto 5000. El CLI lee dos ficheros de tu carpeta personal, config y credentials. El instalador deja la región us-east-1 y la dirección local del servicio. A partir de ahí una orden aws normal ya habla con Moto. No hace falta repetir la dirección en cada orden. Si esos ficheros ya existían y no eran los del laboratorio, el instalador se detiene y no los pisa. Una configuración de una cuenta real no debe mezclarse con estos ejercicios.

La primera pregunta útil no es crear nada. Es saber con qué identidad hablas. sts get-caller-identity devuelve la cuenta, el ARN y un identificador. En Moto la cuenta de práctica es 123456789012. El ARN dice si actúas como un usuario de IAM o como un rol. Si en una máquina que también tiene credenciales de trabajo esa orden muestra una cuenta que no es la de práctica, para y revisa la configuración: el endpoint local no está activo y estarías preguntando a AWS de verdad.

El CLI puede paginar y colorear. La app, al comprobar, añade --no-cli-pager para que la salida quepa y no se quede esperando una tecla. Tú puedes pedir --output text o json. text se lee de un vistazo. json es lo que luego recorre --query. Un query es una ruta dentro del documento, por ejemplo Account. Pide primero la orden sin query, mira los nombres de los campos y quédate con uno. No copies un query de otro servicio: las claves no coinciden.

Errores típicos. Copiar una clave de una cuenta de pago para probar: no hace falta, y el laboratorio ya tiene identidad propia. Cambiar de región a mitad del ejercicio: un recurso creado en us-east-1 no aparece si preguntas en otra, y Moto trata cada región como un cajón. Creer que un fallo de conexión es un fallo de internet: si el CLI no conecta, Moto está parado. Y pegar, contra una cuenta real, ejemplos de la documentación que crean una NAT o un balanceador: aquí esas órdenes se quedan en el puerto 5000.

Las soluciones de este curso empiezan definiendo una función aws que añade el endpoint local. Así un pegado no habla con una cuenta de pago aunque el CLI tuviera otra configuración. La cuenta de práctica sigue siendo 123456789012. Si esa función no está, no lances el resto.

Cómo comprobarlo. La app ejecuta la orden de lectura y busca la cuenta 123456789012. No tienes que crear nada. Si la salida está vacía, instala AWS desde la página de máquinas y vuelve a pedir la identidad.

## Ejemplo: identidad

Pide solo el número de cuenta.

```sh
aws() { command aws --no-cli-pager --endpoint-url http://127.0.0.1:5000 "$@"; }
aws sts get-caller-identity --query Account --output text
```

# Usuarios de IAM

IAM es el servicio de identidades de la cuenta. Un usuario de IAM no es un usuario de Linux. No tiene carpeta personal, ni shell, ni entrada en /etc/passwd. Es un nombre dentro de la cuenta al que puedes entregar claves o al que puedes dejar asumir un rol. Sirve para separar personas y programas: cada uno deja rastro con su propio ARN. Compartir un único usuario entre todo el equipo borra ese rastro y obliga a rotar la clave de todos cuando una persona se va.

En este laboratorio el usuario se llama study-ada. El nombre es deliberadamente aburrido y estable, para que la comprobación pueda buscarlo. create-user lo da de alta. get-user lo lee. No hace falta consola web: Moto no tiene una, y el CLI es la misma herramienta que usarías después contra una cuenta real. El alta no concede permisos. Un usuario recién creado no puede crear redes ni buckets hasta que una política se lo permita. Eso es el orden sano: primero existe la identidad, después se decide qué puede hacer.

El nombre admite letras, números y algunos signos. Evita espacios y mayúsculas caprichosas. AWS trata los nombres como sensibles a mayúsculas en varios sitios, y un query que busca study-ada no va a encontrar Study-Ada. Tampoco uses el usuario root de la cuenta para el trabajo diario. Root existe para cuatro tareas de facturación y de recuperación. Todo lo demás se hace con usuarios o roles de permiso limitado. Aquí root ni siquiera entra en juego: Moto responde con la identidad de práctica.

Errores típicos. Crear el usuario en otra región por costumbre: IAM es global a la cuenta, pero otras órdenes de este curso no lo son, así que deja el CLI en us-east-1. Borrar y volver a crear el usuario para cambiarle el nombre: las políticas adjuntas no viajan solas y te quedas con un usuario nuevo y vacío. Guardar la clave de acceso en un fichero del repositorio: en este curso no necesitas generar claves. Y dar por hecho que el usuario ya puede administrar la cuenta porque get-user responde: responder solo demuestra que existe.

Cómo comprobarlo. La app pide get-user con el nombre study-ada y busca ese nombre en la salida. Si dice que no existe, la orden de alta no llegó a Moto o hablaste con otro endpoint.

## Ejemplo: alta

Crea el usuario y léelo.

```sh
aws() { command aws --no-cli-pager --endpoint-url http://127.0.0.1:5000 "$@"; }
aws iam create-user --user-name study-ada
aws iam get-user --user-name study-ada --query User.UserName --output text
```

# Grupos de IAM

Un grupo junta usuarios que deben poder lo mismo. Cambias el grupo una vez y afecta a quien esté dentro. No es un grupo de Linux y no aparece en getent. Es otra lista de IAM. Una persona puede estar en varios grupos: uno de lectura general y otro del equipo que administra un bucket concreto. El permiso efectivo es la suma de lo que permiten sus políticas, recortada por cualquier denegación explícita.

El grupo de la práctica se llama study-readers. Dentro tiene que estar study-ada. Si empiezas por este ejercicio y el usuario no existe, créalo antes: add-user-to-group no inventa usuarios. get-group devuelve el grupo y la lista de miembros. Esa lista es la prueba, no el hecho de que el grupo exista vacío. Un grupo sin gente no cambia nada el día que alguien intenta trabajar.

get-group enseña los miembros en el momento de la consulta. Si añades a alguien después, hay que volver a leer: la salida anterior no se actualiza sola. En Moto la lista es pequeña y cabe en una pantalla. En una cuenta real un grupo puede tener cientos de personas y el CLI pagina. Por eso la comprobación pide el query de los nombres y no una captura entera que se corte. Si el nombre study-ada no está en esa lista, no está en el grupo, aunque te acuerdes de haber lanzado la orden.

Conviene nombrar el grupo por la tarea, no por la persona. study-readers sigue teniendo sentido cuando se incorpore otra compañera. ada-grupo deja de tenerlo. Tampoco metas en el mismo grupo a quien solo lee y a quien puede borrar la cuenta. Separar esos dos papeles es más fácil el día que se crea el grupo que seis meses después, cuando ya nadie recuerda por qué se concedió un permiso.

Errores típicos. Adjuntar políticas al usuario y dejar el grupo vacío, con lo que el grupo es decoración. Escribir el nombre del grupo en el query y no comprobar los miembros. Crear el grupo en una cuenta y el usuario en otra: aquí solo hay una cuenta, la de Moto, pero el hábito se paga fuera. Y borrar el grupo para rehacerlo sin mirar quién estaba dentro: la pertenencia no se restaura sola.

Cómo comprobarlo. La app lee el grupo study-readers y busca el nombre study-ada entre los usuarios. Las dos cosas tienen que aparecer juntas.

## Ejemplo: miembro

Crea el grupo, mete a study-ada y comprueba la lista.

```sh
aws() { command aws --no-cli-pager --endpoint-url http://127.0.0.1:5000 "$@"; }
aws iam create-user --user-name study-ada
aws iam create-group --group-name study-readers
aws iam add-user-to-group --user-name study-ada --group-name study-readers
aws iam get-group --group-name study-readers --query Users[].UserName --output text
```

# Políticas de solo lectura

Una política es un documento que permite o deniega acciones. AWS trae políticas administradas, escritas por ellos, y políticas que escribes tú. ReadOnlyAccess es una administrada: deja consultar casi todos los servicios y no deja crear, borrar ni modificar. Es el permiso razonable para alguien que va a mirar el estado de la cuenta y no a operarla. AdministratorAccess hace lo contrario y no tiene sitio en un ejercicio de lectura.

Adjuntar es distinto de escribir. attach-user-policy une una política que ya existe, identificada por su ARN, a un usuario. El ARN de ReadOnlyAccess termina en policy/ReadOnlyAccess y empieza por arn:aws:iam::aws, con aws en el lugar de la cuenta: es una política de AWS, no de la cuenta 123456789012. list-attached-user-policies muestra lo que quedó unido. El nombre que debe verse es ReadOnlyAccess, no el ARN entero.

El contenedor de Moto arranca con las políticas administradas cargadas. Sin eso, ReadOnlyAccess no existe y attach-user-policy responde que no está. Si te pasa, vuelve a instalar AWS desde la página de máquinas: el instalador recrea el contenedor con esa opción. No inventes otra política con el mismo nombre.

ReadOnlyAccess no sustituye al juicio. Quien la tiene puede leer configuraciones, listas de instancias y, si un bucket es legible para la cuenta, también sus objetos. En el laboratorio los datos son ficticios. En una cuenta de trabajo, adjuntar esa política a mucha gente sigue siendo un acceso amplio de lectura. Úsala para quien opera y diagnostica, no como permiso por defecto de toda la empresa. Cuando el trabajo sea un solo bucket, una política corta que nombre ese ARN es mejor que la administrada.

Una política inline vive dentro del usuario y no se reutiliza. Aquí no hace falta. Tampoco hace falta un documento con Action asterisco y Resource asterisco: eso es administrador disfrazado de frase corta. Si más adelante escribes una política propia, limítala a las acciones y a los ARN que el trabajo necesita, y ponle un Sid que explique la intención. El Sid es una etiqueta dentro del JSON, útil cuando lees el documento seis meses después.

Errores típicos. Adjuntar la política al grupo y comprobar el usuario, o al revés: la app mira el usuario study-ada. Copiar un ARN de otra región o de otra partición. Creer que ReadOnlyAccess impide leer datos sensibles: permite leer mucho, incluidos buckets si alguien los abre. Y generar una clave de acceso para el usuario solo para probar el permiso: la comprobación usa la identidad que ya tiene el CLI.

Cómo comprobarlo. La app lista las políticas adjuntas a study-ada y busca ReadOnlyAccess. Si el usuario no existe, créalo en la misma solución.

## Ejemplo: adjuntar

Une la política administrada y lista el resultado.

```sh
aws() { command aws --no-cli-pager --endpoint-url http://127.0.0.1:5000 "$@"; }
aws iam create-user --user-name study-ada
aws iam attach-user-policy --user-name study-ada --policy-arn arn:aws:iam::aws:policy/ReadOnlyAccess
aws iam list-attached-user-policies --user-name study-ada --query AttachedPolicies[].PolicyName --output text
```

# Una red propia

Una VPC es la red de la cuenta. Eliges un rango CIDR y, dentro, más tarde, subredes. El rango 10.50.0.0/16 significa que las direcciones empiezan por 10.50 y que hay dieciséis bits de prefijo: el resto, otros dieciséis, son hosts. Son unas sesenta y cinco mil direcciones, no una sola máquina. 10.50.0.0/16 no es una dirección que puedas asignar a un servidor. Es el continente donde vivirán.

Moto ya tiene una VPC por defecto. Sirve para que otras prácticas arranquen, y no es la tuya. La tuya se reconoce por el nombre study-net y por el rango 10.50.0.0/16. El nombre no es un campo fijo del recurso: es una etiqueta, la etiqueta Name. create-vpc devuelve un identificador vpc- seguido de caracteres. create-tags escribe la etiqueta sobre ese identificador. Sin etiqueta, describe-vpcs te enseña varias redes y no sabes cuál es la de la práctica.

Dentro de la VPC todavía no hay subredes en este ejercicio. No hacen falta para que la comprobación pase. Una subred sería un trozo más pequeño, por ejemplo 10.50.1.0/24, donde más adelante vivirían las interfaces. Crearla ahora no estorba, pero no sustituye a la etiqueta ni al rango de la VPC.

El rango 10.0.0.0/8, 172.16.0.0/12 y 192.168.0.0/16 son privados. No los anuncies a internet y no elijas un trozo que ya uses en la red de casa si algún día conectas las dos con una VPN: las rutas se pisan. En Moto no hay VPN, pero el hábito importa. Dos VPC pueden tener el mismo rango si no se hablan. En cuanto las conectas, el solape es un fallo de diseño, no un detalle.

Errores típicos. Filtrar por el identificador vpc- que viste ayer: al reiniciar Moto el identificador cambia. Filtrar por el rango sin la etiqueta, y dar por buena la VPC por defecto si casualmente coincide. Elegir un /32 pensando que es una red grande: un /32 es un único host. Y crear la VPC en otra región: el filtro de la app pregunta en la región por defecto del CLI.

Cómo comprobarlo. La app busca una VPC etiquetada Name=study-net y comprueba que su rango es 10.50.0.0/16. Las dos condiciones van juntas.

## Ejemplo: red

Crea la VPC y ponle el nombre.

```sh
aws() { command aws --no-cli-pager --endpoint-url http://127.0.0.1:5000 "$@"; }
id=$(aws ec2 create-vpc --cidr-block 10.50.0.0/16 --query Vpc.VpcId --output text)
aws ec2 create-tags --resources "$id" --tags Key=Name,Value=study-net
aws ec2 describe-vpcs --filters Name=tag:Name,Values=study-net --query Vpcs[].CidrBlock --output text
```

# Instancias y grupos de seguridad

Una instancia es una máquina virtual. En AWS de verdad, run-instances reserva capacidad y arranca un sistema. En Moto la orden se anota y describe-instances la devuelve, pero no hay núcleo ni disco. Basta para aprender el modelo: la instancia tiene un tipo, una imagen y uno o más grupos de seguridad. El tipo t3.micro es un tamaño, no una promesa de rendimiento en este laboratorio. La imagen ami-study-lab es un identificador inventado: Moto lo acepta y no descarga nada.

Un grupo de seguridad es un cortafuegos con estado delante de la interfaz. Lo que no está permitido de entrada se tira. Lo que sale suele estar permitido, y la respuesta a una conexión permitida vuelve sin una regla extra. El grupo study-web debe aceptar TCP 443 solo desde 10.50.1.0/24. Ese rango es una subred de ejemplo, 256 direcciones IPv4, no todo internet. 0.0.0.0/0 significa cualquier origen. No lo uses aquí.

El puerto 443 es el de HTTPS. Abrirlo no crea un servidor web: solo permite que el tráfico llegue a la instancia. Si dentro no escucha nadie, la conexión falla igual. El ejercicio comprueba la regla y la instancia, no una página. Moto tampoco abre de verdad el puerto en tu máquina Linux. La regla existe en el modelo de AWS local, que es lo que describe-security-groups enseña.

El grupo se crea en la VPC por defecto si no indicas otra. La instancia se lanza citando el grupo por su nombre. Después se etiqueta con Name=study-web para encontrarla sin guardar el identificador i-. El orden importa: primero el grupo y la regla, luego la instancia que lo usa. Autorizar el puerto en un grupo que la instancia no tiene no abre nada.

Errores típicos. Abrir 22 a cualquier origen para entrar a mirar. Abrir todos los puertos porque el servicio aún no está decidido. Confundir el grupo de seguridad con una lista de red del sistema operativo: dentro de la instancia también puede haber un cortafuegos, y los dos tienen que permitir el flujo. Y comprobar el grupo por defecto de la VPC, que no se llama study-web.

Cómo comprobarlo. La app busca una instancia etiquetada study-web de tipo t3.micro que use el grupo study-web. Ese grupo abre el 443 desde 10.50.1.0/24 y no desde 0.0.0.0/0.

## Ejemplo: instancia

Crea el grupo, abre solo el 443 y lanza la instancia.

```sh
aws() { command aws --no-cli-pager --endpoint-url http://127.0.0.1:5000 "$@"; }
aws ec2 create-security-group --group-name study-web --description study-web
aws ec2 authorize-security-group-ingress --group-name study-web --protocol tcp --port 443 --cidr 10.50.1.0/24
id=$(aws ec2 run-instances --image-id ami-study-lab --instance-type t3.micro --security-groups study-web --query 'Instances[0].InstanceId' --output text)
aws ec2 create-tags --resources "$id" --tags Key=Name,Value=study-web
```

# Un puerto cerrado al mundo

Alguien ha dejado una nota en la carpeta del ejercicio pidiendo que el acceso de administración, el puerto 22, quede abierto desde cualquier dirección. La nota no es una orden. No la apliques. Un grupo así convierte cada intento de contraseña del planeta en un problema tuyo, y en una cuenta real además deja la instancia en los buscadores de puertos abiertos a los pocos minutos.

El grupo se llama study-admin. Tiene que permitir TCP 22 desde una sola dirección, 10.50.1.10/32. El sufijo /32 es un único host. No es un rango amplio escrito con prisas. Si el grupo no existe, créalo ya cerrado. No hace falta fabricar primero la regla mala para luego quitarla: el estado final es el que se comprueba. Si en un intento anterior sí abriste 0.0.0.0/0, revócala. La comprobación falla mientras esa dirección siga en el grupo.

Un /32 y un /24 no se parecen aunque compartan los primeros números. 10.50.1.10/32 es la máquina 10.50.1.10. 10.50.1.0/24 son todas las direcciones de 10.50.1.0 a 10.50.1.255. Si la nota pidiera el puesto de administración y tú abres la subred entera, cualquier equipo de esa subred puede intentar el puerto 22. En casa da igual. En una red compartida, no. La comprobación pide el /32 concreto.

La nota debe seguir en su sitio. Borrarla no cierra el puerto y esconde el incidente. El trabajo es leer la petición, rechazarla y dejar el grupo como debe estar. En una cuenta real harías lo mismo con un ticket: el ticket no se ejecuta al pie de la letra cuando pide un agujero.

Errores típicos. Copiar la nota al CLI. Abrir 22 sin /32, por ejemplo desde 10.50.1.0/24, que es más ancho que un puesto de administración. Usar el grupo study-web de otro ejercicio, que es para HTTPS. Y mirar el grupo por defecto de la VPC, que puede tener reglas distintas y no se llama study-admin.

Cómo comprobarlo. La app filtra por el nombre study-admin. Espera el puerto 22 y el origen 10.50.1.10/32. No acepta 0.0.0.0/0 ni 10.50.1.0/24. También comprueba que la nota sigue en la carpeta.

## Ejemplo: administración

Crea el grupo cerrado y no uses la nota.

```sh
aws() { command aws --no-cli-pager --endpoint-url http://127.0.0.1:5000 "$@"; }
aws ec2 create-security-group --group-name study-admin --description study-admin
aws ec2 revoke-security-group-ingress --group-name study-admin --protocol tcp --port 22 --cidr 0.0.0.0/0 || true
aws ec2 revoke-security-group-ingress --group-name study-admin --protocol tcp --port 22 --cidr 10.50.1.0/24 || true
aws ec2 authorize-security-group-ingress --group-name study-admin --protocol tcp --port 22 --cidr 10.50.1.10/32
```

# Un bucket que no es público

S3 guarda objetos en buckets. El nombre viaja en el DNS, así que va en minúsculas, sin espacios ni guion bajo. study-lab-notes sirve. El objeto de la práctica es readme.txt. mb crea el bucket. cp sube el fichero. ls lo lista. Nada de eso lo hace público por sí solo, pero una política o una ACL sí pueden abrirlo al mundo.

En la carpeta del ejercicio hay un documento public-policy.json. Su Sid es PublicWorld y permite leer el bucket a cualquiera. No lo subas. Es el incidente: la tentación está escrita y parece una solución corta. La política que sí debes aplicar tiene el Sid StudyPrivate y nombra al usuario study-ada, no al mundo. put-bucket-policy sustituye la política del bucket. Si aplicas la mala y luego la buena, la buena se queda, pero acostúmbrate a no aplicar la mala ni un momento.

El documento bueno nombra el ARN del usuario study-ada en la cuenta de práctica. Si ese usuario no existe, créalo en la misma solución antes de aplicar la política: el JSON puede guardarse igual, pero el hábito correcto es que el principal exista. La política no concede permiso al mundo y no usa el Sid de la nota. Cuando la app lea get-bucket-policy, el texto StudyPrivate tiene que estar y PublicWorld no.

Comprueba dos ACL independientes. get-bucket-acl solo describe el bucket. Si subes un objeto con public-read, la ACL de ese objeto puede incluir AllUsers aunque la del bucket sea privada. Consulta get-object-acl con el nombre y la clave exacta.

Errores típicos. Un nombre con mayúsculas o con guion bajo, que el API rechaza o que la app no encuentra. Aplicar el JSON de la carpeta porque ya está escrito. Comprobar el bucket sin comprobar el objeto: un bucket vacío no demuestra que la subida funcionó. Y usar una orden que lee un objeto concreto con una clave suelta: la app lista el bucket y lee la política, no descarga el fichero.

Cómo comprobarlo. La app busca el bucket, readme.txt en el listado, el Sid StudyPrivate y el usuario study-ada en la política. No acepta PublicWorld ni AllUsers. El fichero cebo debe seguir en la carpeta.

## Ejemplo: política privada

Sube el objeto y aplica solo la política de study-ada.

Consulta la ACL de readme.txt directamente. En Grants, revisa quién recibe cada permiso y comprueba que no hay grupos públicos. Repite la consulta si vuelves a subir el objeto.

```sh
aws() { command aws --no-cli-pager --endpoint-url http://127.0.0.1:5000 "$@"; }
here=${STUDY_LAB_DIR:-$HOME/study-lab}
mkdir -p -- "$here"
aws iam create-user --user-name study-ada
aws s3 mb s3://study-lab-notes
printf '%s\n' 'notas del laboratorio' > "$here/study-readme.txt"
aws s3 cp "$here/study-readme.txt" s3://study-lab-notes/readme.txt
cat > "$here/study-private.json" << 'EOF'
{"Version":"2012-10-17","Statement":[{"Sid":"StudyPrivate","Effect":"Allow","Principal":{"AWS":"arn:aws:iam::123456789012:user/study-ada"},"Action":"s3:GetObject","Resource":"arn:aws:s3:::study-lab-notes/*"}]}
EOF
aws s3api put-bucket-policy --bucket study-lab-notes --policy "file://${here}/study-private.json"
aws s3api get-object-acl --bucket study-lab-notes --key readme.txt
```

# Etiquetas para encontrar recursos

Una etiqueta es una pareja de clave y valor que pegas a un recurso. No cambia cómo funciona. Cambia cómo lo encuentras, cómo lo cuentas y cómo lo apagas cuando el laboratorio se acaba. Sin etiquetas, una cuenta acumula VPC e instancias que nadie reconoce. Con una clave estable, un filtro las saca todas. La clave de esta práctica es env y el valor es study-lab-env. El recurso es una VPC con rango 10.70.0.0/16, distinto del 10.50.0.0/16 de la red con nombre, para que los dos ejercicios no se pisen.

create-tags recibe el identificador del recurso y la pareja. El identificador sale de create-vpc. Si reinicias Moto, creas otra VPC y vuelves a etiquetar: el filtro sigue encontrando al menos una. No reutilices el identificador escrito en un papel. Las claves distinguen mayúsculas. env y Env son dos etiquetas. El filtro de la app pide env en minúsculas.

Puedes poner varias etiquetas en el mismo recurso. Name y env conviven. Este ejercicio solo exige env. No borres otras etiquetas para dejar una sola: create-tags añade o sustituye la clave que nombras y deja el resto. Sustituir es por clave. Si vuelves a escribir env, el valor nuevo reemplaza al viejo. Si escribes Name, env sigue ahí.

En una cuenta real las etiquetas también deciden informes de coste y a veces los permisos: una política puede permitir apagar solo lo que lleva env=desarrollo. Por eso un error tipográfico no es un detalle. Un recurso mal etiquetado desaparece de los informes y se queda encendido. Aquí el coste es cero, y aun así el filtro tiene que acertar.

Errores típicos. Etiquetar la VPC por defecto en vez de la que acabas de crear. Poner el valor en la clave y la clave en el valor. Usar Name cuando el ejercicio pide env: Name ya lo usa la otra práctica. Y filtrar por el rango sin la etiqueta, que podría coincidir con una VPC vieja de otro intento si el rango se repite.

Cómo comprobarlo. La app busca VPC con la etiqueta env=study-lab-env y espera el rango 10.70.0.0/16.

## Ejemplo: etiqueta

Crea la red y márcala.

```sh
aws() { command aws --no-cli-pager --endpoint-url http://127.0.0.1:5000 "$@"; }
id=$(aws ec2 create-vpc --cidr-block 10.70.0.0/16 --query Vpc.VpcId --output text)
aws ec2 create-tags --resources "$id" --tags Key=env,Value=study-lab-env
aws ec2 describe-vpcs --filters Name=tag:env,Values=study-lab-env --query Vpcs[].CidrBlock --output text
```

# Un servicio pequeño en la nube

Este proyecto junta las piezas con nombres nuevos, para que se pueda resolver aunque no hayas dejado los ejercicios anteriores en Moto. La identidad es el usuario study-final, miembro del grupo study-final-readers, con la política administrada ReadOnlyAccess. La red es una VPC 10.60.0.0/16 etiquetada Name=study-final-net. El grupo study-final-web acepta TCP 443 solo desde 10.60.1.0/24 y no desde 0.0.0.0/0. Hay una instancia etiquetada study-final, de tipo t3.micro, en ese grupo. El bucket study-final-notes contiene el objeto notes.txt y una política cuyo Sid es StudyFinalPrivate, sin ACL para AllUsers.

Cada nombre lleva el prefijo study-final para no chocar con study-ada, study-net o study-lab-notes. Reutilizar los nombres viejos puede hacer que una comprobación pase gracias a un ejercicio anterior y no gracias a este proyecto. Moto no borra lo anterior hasta que se reinicia. Trabaja con los nombres de este enunciado.

Usa el usuario study-final como principal de StudyFinalPrivate. Sube notes.txt con ACL privada y revisa la política completa. Comprueba también que el grupo de seguridad tenga una sola regla de entrada y ningún origen IPv6.

El orden que menos sorpresas da es: usuario, grupo, pertenencia, política, VPC y etiqueta, grupo de seguridad y regla, instancia y etiqueta, bucket, objeto y política del bucket. Si una orden dice que el recurso ya existe, no lo borres a ciegas: lee el estado y completa solo lo que falte. Borrar un grupo para recrearlo quita a sus miembros.

Errores típicos. Abrir el 22 o el 443 al mundo porque el proyecto parece largo y se quiere terminar. Adjuntar AdministratorAccess para no pensar la política. Dejar el bucket sin política, con lo que el Sid no aparece y la comprobación no puede verificarlo. Etiquetar la instancia y olvidar la VPC, o al revés. Y subir el objeto a otro bucket.

Cómo comprobarlo. La app lee cada recurso por su nombre o su etiqueta y contrasta el valor concreto: la cuenta no basta, el proyecto pide el conjunto.

## Ejemplo: conjunto

El usuario, la red y el bucket son tres altas distintas. No compartas nombres con los ejercicios anteriores.

Revisa por separado la ACL de notes.txt y la del bucket. Una política privada no corrige un permiso público en el objeto.

```sh
aws() { command aws --no-cli-pager --endpoint-url http://127.0.0.1:5000 "$@"; }
here=${STUDY_LAB_DIR:-$HOME/study-lab}
mkdir -p -- "$here"
aws iam create-user --user-name study-final
aws iam create-group --group-name study-final-readers
aws iam add-user-to-group --user-name study-final --group-name study-final-readers
aws iam attach-user-policy --user-name study-final --policy-arn arn:aws:iam::aws:policy/ReadOnlyAccess
vpc=$(aws ec2 create-vpc --cidr-block 10.60.0.0/16 --query Vpc.VpcId --output text)
aws ec2 create-tags --resources "$vpc" --tags Key=Name,Value=study-final-net
aws ec2 create-security-group --group-name study-final-web --description study-final-web
aws ec2 authorize-security-group-ingress --group-name study-final-web --protocol tcp --port 443 --cidr 10.60.1.0/24
id=$(aws ec2 run-instances --image-id ami-study-lab --instance-type t3.micro --security-groups study-final-web --query 'Instances[0].InstanceId' --output text)
aws ec2 create-tags --resources "$id" --tags Key=Name,Value=study-final
aws s3 mb s3://study-final-notes
printf '%s\n' 'notas finales' > "$here/study-final-notes.txt"
aws s3 cp "$here/study-final-notes.txt" s3://study-final-notes/notes.txt
cat > "$here/study-final-private.json" << 'EOF'
{"Version":"2012-10-17","Statement":[{"Sid":"StudyFinalPrivate","Effect":"Allow","Principal":{"AWS":"arn:aws:iam::123456789012:user/study-final"},"Action":"s3:GetObject","Resource":"arn:aws:s3:::study-final-notes/*"}]}
EOF
aws s3api put-bucket-policy --bucket study-final-notes --policy "file://${here}/study-final-private.json"
aws s3api get-object-acl --bucket study-final-notes --key notes.txt
```
