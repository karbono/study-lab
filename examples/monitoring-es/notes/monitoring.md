# Qué scrapea Prometheus

Prometheus no adivina qué máquinas mirar. Las descubre porque un fichero de configuración le da trabajos, y cada trabajo le da destinos. Un destino es una dirección y un puerto donde algo expone medidas en texto. El trabajo academia de este ejercicio apunta a 127.0.0.1:9100, el puerto habitual de un exportador de la propia máquina. El nombre del trabajo es academia, con minúsculas, porque las consultas de los capítulos siguientes filtran por ese nombre. Si lo escribes distinto, las reglas no encontrarán la serie.

scrape_interval dice cada cuánto se pide. 30s es holgado para una práctica y no depende de una versión concreta del programa. global aplica a los trabajos que no traen el suyo. scrape_configs es una lista. El guion delante de job_name abre un elemento. La indentación es significativa: un targets al mismo nivel que job_name no pertenece al trabajo. static_configs es la forma más simple de decir los destinos, sin un descubrimiento de nube.

El fichero se llama prometheus.yml y vive en ~/study-lab/vigilancia. La comprobación lee el texto. No arranca el servicio, porque el paquete y la unidad cambian de nombre entre distribuciones y un puerto ya ocupado no dice si tu fichero está bien. Cuando el servicio exista, lo comprobarás con su propia página de destinos, buscando el trabajo academia en estado up. Hasta entonces el contrato es el fichero.

Una configuración que no parsea no scrapea. Las comillas de la dirección van juntas, y los dos puntos del puerto van dentro. 127.0.0.1:9100 sin comillas también lo aceptan muchas versiones, pero aquí se piden comillas para que la línea sea una sola y estable.

## Cómo se hace

Escribe el trabajo academia con ese destino.

```yaml
global:
  scrape_interval: 30s
scrape_configs:
  - job_name: "academia"
    static_configs:
      - targets: ["127.0.0.1:9100"]
```

## Errores típicos

Llamar al trabajo Academy o academia-node. Poner el puerto 9090, que es el de Prometheus, no el del exportador. Romper la indentación y dejar targets fuera del trabajo. Guardar el fichero en tu casa y no en vigilancia. Añadir un segundo trabajo y borrar el nombre que la prueba busca.

## Cómo comprobarlo

En ~/study-lab/vigilancia/prometheus.yml tienen que aparecer job_name: "academia" y 127.0.0.1:9100. Si más adelante Prometheus está instalado, su página de targets muestra ese trabajo. Si el proceso no arranca, el mensaje de configuración señala la línea. El fichero, por sí solo, ya se puede dar por bueno o por malo.

# Una consulta PromQL

PromQL es el lenguaje con el que preguntas series. Una serie tiene un nombre y etiquetas. up es una serie que el propio Prometheus escribe: vale 1 cuando el último scrape de ese destino funcionó y 0 cuando falló. up{job="academia"} se queda con la serie de ese trabajo. Compararla con == 0 selecciona los destinos caídos. Compararla con == 1 seleccionaría los que están bien, que es la consulta contraria y el fallo del incidente de más adelante.

Las llaves filtran etiquetas. job es una etiqueta que Prometheus añade con el nombre del trabajo. Si el trabajo no se llama academia, el filtro no devuelve nada y una alerta basada en él no suena: no porque el sistema esté sano, sino porque no hay serie. Por eso el nombre del capítulo anterior y esta consulta tienen que coincidir.

Guarda la consulta en una sola línea en ~/study-lab/vigilancia/promql.txt. La comprobación busca ese texto literal, con las comillas del valor de la etiqueta. Un espacio de más alrededor de == no siempre cambia el significado para Prometheus, pero aquí la línea pedida es exacta: up{job="academia"} == 0. No traduzcas job. No cambies las comillas dobles por simples: PromQL admite las dos, pero la comprobación compara el texto exacto.

Puedes probar la consulta en la interfaz de Prometheus cuando el servicio exista, pegándola en el cuadro de expresión. Sin servicio, la revisión es leer la línea y comprobar que el filtro y la comparación son los del enunciado. No inventes un resultado numérico: sin un scrape real no hay un número que enseñar.

## Cómo se hace

Deja esta línea sola en promql.txt.

```text
up{job="academia"} == 0
```

## Errores típicos

Escribir == 1 y alertar cuando todo va bien. Olvidar las llaves y comparar todos los up de la máquina, incluidos trabajos que no son tuyos. Poner el nombre del trabajo sin comillas. Guardar la consulta dentro del YAML del scrape, donde no se evalúa como regla.

## Cómo comprobarlo

cat ~/study-lab/vigilancia/promql.txt muestra esa línea. Cuando Prometheus responda, pégala en el cuadro de expresiones: con el exportador parado tiene que salir 0, y con el exportador en marcha la serie no cumple == 0. Consulta up{job="academia"} sin filtro. Si vale 1, es normal que == 0 no devuelva nada. Si falta la serie sin filtrar, revisa el job y los targets.

# Reglas de alerta

Una regla convierte una consulta en una alerta con nombre. Vive en un fichero que Prometheus carga aparte del scrape. El grupo se llama academia. Dentro, alert: AcademiaCaida es el nombre que verá quien reciba el aviso. El nombre no lleva espacios ni acentos, para que no cambie al copiarlo entre ficheros. expr es la consulta. for: 2m espera dos minutos antes de darla por disparada. Un scrape fallido suelto no despierta a nadie. Dos minutos es una espera corta de práctica, no una verdad universal: en producción la eliges según lo que aguante el servicio.

labels añade etiquetas a la alerta, distintas de las etiquetas de la serie. equipo: guardia dice quién la atiende. Alertmanager puede usarla para elegir el destino. Si no está, la alerta igual existe, pero el grupo no sabe a quién va. Este ejercicio la pone.

El fichero es ~/study-lab/vigilancia/reglas.yml. La comprobación busca alert: AcademiaCaida y la expresión up{job="academia"} == 0. Las dos tienen que estar. Una alerta con el nombre bueno y la expresión al revés es el incidente de otro capítulo. Aquí nace bien.

Prometheus no lee este fichero hasta que la configuración principal lo nombra en rule_files. En la práctica completa del último capítulo ese enlace existe. Aquí se corrige la regla en sí. Un YAML que no respeta la indentación hace que el grupo entero se ignore. El guion de la regla va bajo rules, no al nivel del nombre del grupo.

## Cómo se hace

Escribe el grupo academia con la alerta AcademiaCaida.

```yaml
groups:
  - name: academia
    rules:
      - alert: AcademiaCaida
        expr: up{job="academia"} == 0
        for: 2m
        labels:
          equipo: guardia
```

## Errores típicos

Nombrar la alerta Academia Caída, con espacio o acento. Dejar for en 0 y disparar al primer fallo. Poner la expresión de los destinos sanos. Olvidar el guion de la lista y que el YAML deje de ser una lista. Guardar la regla en prometheus.yml mezclada con el scrape, donde esta clave no significa lo mismo.

## Cómo comprobarlo

El fichero contiene alert: AcademiaCaida y up{job="academia"} == 0. Si Prometheus ya carga reglas, su página de reglas muestra el nombre y el estado. Si la carga falla, el registro señala el YAML. Sin el servicio, el texto basta para este ejercicio.

# Alertmanager agrupa

Alertmanager recibe alertas y decide cuándo y a quién avisar. Sin él, Prometheus tiene alertas en su memoria y nadie fuera se entera. La ruta es la decisión. receiver: guardia dice que, por defecto, las alertas van al receptor que se llama guardia. group_by agrupa por alertname, así que diez destinos con la misma alerta esperan juntos en lugar de diez avisos. group_wait: 30s es la espera inicial para que lleguen las del mismo grupo antes del primer aviso. 30s es un valor de práctica, estable, que no depende de una versión.

El receptor es una entrada de la lista receivers con name: guardia. El nombre tiene que ser el mismo que receiver. Si la ruta dice guardia y la lista dice guardia-mail, la configuración no carga. Este ejercicio no pide un correo ni un webhook reales: el nombre basta para ver que la ruta y el receptor coinciden. Inventar un destino externo sería una cuenta que no tienes. Cuando la tengas, añadirás bajo el receptor la clave que corresponda, sin cambiar el nombre.

El fichero es ~/study-lab/vigilancia/alertmanager.yml. La comprobación busca receiver: guardia y group_wait: 30s. No arranca el proceso. El paquete no se llama igual en todas partes y un puerto 9093 ocupado no valida tu YAML. Con el proceso en marcha, su página de estado enseña la configuración cargada. Si no carga, no hay agrupación: cada fallo de sintaxis deja el proceso con la configuración anterior o parado.

No pongas secretos en este fichero. Una URL con una clave no pertenece a un ejercicio. El receptor de la práctica no tiene credenciales.

## Cómo se hace

Escribe la ruta y el receptor guardia.

```yaml
route:
  receiver: guardia
  group_by: ["alertname"]
  group_wait: 30s
receivers:
  - name: guardia
```

## Errores típicos

Si agrupas solo por una etiqueta ausente, todas las alertas que carecen de ella caen en el mismo grupo. Comprueba que receiver y name coincidan y que group_wait incluya la unidad de tiempo. El receptor del ejemplo no tiene integración de envío.

## Cómo comprobarlo

alertmanager.yml contiene receiver: guardia y group_wait: 30s. Con el servicio activo, la configuración cargada repite esos dos textos. Si el proceso no arranca, lee el error de YAML antes de cambiar tiempos al azar.

# Un panel de Grafana

Grafana dibuja consultas. No guarda las medidas: se las pide a Prometheus. Un panel tiene un título y una o más consultas. El título de este ejercicio es panel-academia, un nombre estable en los dos idiomas del curso para que la comprobación no dependa de una traducción. La consulta es up{job="academia"}, sin comparar con cero: el panel enseña la serie, y la alerta es quien decide el cero. Mezclar las dos cosas en el panel no está mal en general, pero aquí se piden separadas.

El JSON mínimo que se corrige tiene title y una lista targets con expr. Grafana real envuelve eso en más claves: datasource, gridPos, tipo de gráfico. Esas claves cambian entre versiones del producto. El ejercicio no te pide un tablero importable de una versión concreta. Te pide el título y la expresión, que son lo que sobrevive a un cambio de versión. Cuando uses la interfaz, crearás el panel a mano con ese título y pegarás la expresión. El fichero es el contrato.

Vive en ~/study-lab/vigilancia/panel.json. Tiene que ser JSON válido si quieres abrirlo con una herramienta, aunque la comprobación solo busca dos textos. Unas comillas de más rompen el JSON y también pueden romper el texto buscado. title va entre comillas porque es JSON, no YAML. La expresión también. Aquí se piden comillas dobles en el valor de la etiqueta. Dentro de JSON esas comillas se escapan con una barra invertida, y la comprobación busca el fragmento up{job=\"academia\"} tal como queda al leer el fichero.

## Cómo se hace

Un objeto con el título y la consulta.

```json
{
  "title": "panel-academia",
  "targets": [{ "expr": "up{job=\"academia\"}" }]
}
```

## Errores típicos

Traducir el título y que deje de ser panel-academia. Poner == 0 en el panel y duplicar la alerta. Señalar un datasource que no existe y creer que el JSON de la práctica lo necesitaba. Guardar un export completo de otra versión y borrar el título al reordenar claves. Olvidar la expresión.

## Cómo comprobarlo

panel.json contiene "title": "panel-academia" y up{job=\"academia\"}. En Grafana, el panel con ese título enseña 1 cuando el destino responde y 0 cuando no. Si la consulta no devuelve serie, el trabajo no se llama academia o no se está scrapeando.

# Loki y las etiquetas

Loki guarda registros, no medidas. La diferencia práctica es que preguntas líneas de texto con etiquetas que pusiste al recogerlas. Esas etiquetas son el índice. Una etiqueta de más, con un valor distinto por línea, rompe el índice y el sistema se vuelve caro e inútil. Una etiqueta de menos te obliga a recorrer todo. El punto medio de esta práctica es el trabajo academia y la ruta de los ficheros.

Promtail terminó su soporte el 2 de marzo de 2026. Este YAML solo sirve para revisar instalaciones antiguas. Usa Grafana Alloy para instalaciones nuevas. Promtail, o el recolector que use la máquina, lee ficheros y les pone etiquetas antes de enviarlos. __path__ dice qué ficheros. /var/log/academia/*.log es la ruta de la práctica: el asterisco recoge los logs rotados con ese prefijo. job: "academia" alinea el nombre con el trabajo de Prometheus, para que una persona busque igual en los dos sitios. No es una obligación del producto. Es el convenio de este curso.

El fichero es ~/study-lab/vigilancia/promtail.yml. La comprobación busca job: "academia" y __path__: /var/log/academia/*.log. No arranca Loki. El servicio, el almacén y la versión cambian, y un laboratorio sin esos paquetes no puede fingir que recibió una línea. Cuando estén, empujas una línea de prueba al fichero y la buscas por la etiqueta job. Si no aparece, o no se está leyendo la ruta, o la etiqueta no se llamaba así. El usuario del recolector necesita leer los logs y escribir en /var/lib/promtail.

No pongas el texto del registro como etiqueta. El texto va en la línea. La etiqueta es job, y como mucho un servicio estable. El incidente del capítulo siguiente trata justamente una etiqueta de servicio mal puesta.

## Cómo se hace

Declara el trabajo y la ruta.

Para una instalación nueva usa este bloque en config.alloy. Dale acceso de lectura a los logs y configura una ruta de datos persistente para las posiciones de lectura.

```alloy
local.file_match "academia" {
  path_targets = [{
    __path__ = "/var/log/academia/*.log",
    job      = "academia",
    servicio = "academia",
  }]
}

loki.source.file "academia" {
  targets    = local.file_match.academia.targets
  forward_to = [loki.write.local_loki.receiver]
}

loki.write "local_loki" {
  endpoint {
    url = "http://127.0.0.1:3100/loki/api/v1/push"
  }
}
```

Para la práctica de mantenimiento de Promtail, guarda este YAML en promtail.yml.

```yaml
positions:
  filename: /var/lib/promtail/positions.yaml
clients:
  - url: http://127.0.0.1:3100/loki/api/v1/push
scrape_configs:
  - job_name: "academia"
    static_configs:
      - targets: ["localhost"]
        labels:
          job: "academia"
          __path__: /var/log/academia/*.log
```

## Errores típicos

Una ruta sin asterisco que ignora los ficheros rotados. Un job distinto de academia. Poner __path__ fuera de labels, donde este recolector no lo mira. Usar una etiqueta cuyo valor incluye el identificador de cada petición. Olvidar que el fichero de configuración no crea el directorio de logs: el directorio tiene que existir cuando el recolector arranque.

## Cómo comprobarlo

promtail.yml contiene las dos cadenas. Con el recolector en marcha, una línea escrita en un .log de esa carpeta se encuentra filtrando por job academia. Si no llega, mira la ruta y no el texto de la línea.

# Una alerta al revés

La alerta AcademiaCaida tiene que sonar cuando el destino no responde. up vale 1 si el último scrape fue bien y 0 si fue mal. La expresión up{job="academia"} == 1 es verdadera en el caso sano. Disparar entonces avisa cuando todo va bien y calla cuando se cae. Es el incidente: el nombre de la alerta dice caída y la comparación dice lo contrario.

Comprueba el valor de up con el exportador parado y después con el exportador en marcha. Corrige la comparación activa y conserva el nombre AcademiaCaida para que los paneles y las rutas que ya dependen de él sigan funcionando. Puedes documentar el fallo anterior en un comentario junto a la regla.

for y las etiquetas pueden quedarse como estaban. El incidente no pide cambiar la espera. Si la dejas en cero, la alerta correcta seguiría siendo ruidosa. Mantén 2m si ya estaba, o escríbela si rehacer el fichero entero te resulta más claro. Rehacer el fichero es más seguro que un reemplazo a medias que deja las dos expresiones.

La consulta suelta del segundo capítulo tiene que decir lo mismo que la regla. Si promql.txt dice == 0 y la regla dice == 1, no has terminado. Este ejercicio corrige la regla. Conviene que el txt no contradiga, aunque la comprobación mire reglas.yml.

## Cómo se hace

Configura la regla de los destinos caídos en reglas.yml.

```yaml
groups:
  - name: academia
    rules:
      - alert: AcademiaCaida
        expr: up{job="academia"} == 0
        for: 2m
        labels:
          equipo: guardia
```

## Errores típicos

Corregir el texto del mensaje y no la expr. Invertir también el for o el nombre. Cambiar el trabajo a otro y que la alerta buena no mire academia. Probar solo con el destino sano, ver que no suena, y creer que está mal: con == 0 y el destino sano, no sonar es lo correcto.

## Cómo comprobarlo

reglas.yml contiene alert: AcademiaCaida y == 0. Con Prometheus y el exportador parado, la regla pasa a pendiente y luego a disparada. Con el exportador en marcha, no está activa. Si se dispara en marcha, la comparación sigue al revés.

# Registros sin etiqueta

Una línea de registro sin la etiqueta que vas a usar en la búsqueda es casi invisible. Puedes guardarla y no encontrarla. El recolector de esta práctica tenía servicio: otro, un valor de un servicio que no es el de la academia. Las búsquedas por servicio academia no devuelven nada y parece que no hay registros. Los hay, con la etiqueta equivocada.

El arreglo es servicio: academia en ~/study-lab/vigilancia/etiquetas.yml. La comprobación mira el fichero, no un Loki real, por la misma razón que el resto del curso: el servicio puede no estar instalado y no se finge una búsqueda. Cuando Loki esté, la prueba de verdad es buscar {servicio="academia"} y ver la línea, y buscar {servicio="otro"} y no verla.

No aproveches para etiquetar con el número de proceso o la hora. Esos valores cambian por línea y estropean el índice. servicio es estable: todas las líneas de esta aplicación comparten el mismo. Si más adelante hay dos aplicaciones, serán dos valores fijos, no uno por petición.

El fichero de etiquetas es la pieza que el incidente te deja mal. El promtail.yml del capítulo anterior puede seguir con job academia. No hace falta romperlo. Aquí solo se corrige el valor de servicio. Reinicia el recolector después de guardar: muchos leen la configuración solo al arrancar. Una comprobación hecha contra el proceso viejo parece que el fichero no sirvió, y el fichero ya estaba bien. Mira la hora de la línea nueva y no un resultado cacheado de antes del cambio. Promtail terminó su soporte el 2 de marzo de 2026. Este YAML solo sirve para revisar instalaciones antiguas. Usa Grafana Alloy para instalaciones nuevas.

## Cómo se hace

Sustituye el valor de la etiqueta.

```yaml
positions:
  filename: /var/lib/promtail/positions.yaml
clients:
  - url: http://127.0.0.1:3100/loki/api/v1/push
scrape_configs:
  - job_name: "academia"
    static_configs:
      - targets: ["localhost"]
        labels:
          servicio: academia
          __path__: /var/log/academia/*.log
```

## Errores típicos

Comprueba que el fichero modificado sea etiquetas.yml y revisa la sección de etiquetas activas. Si escribes Academia con mayúscula y buscas en minúsculas, no verás la línea. Si quitas __path__, el recolector deja de leer los ficheros aunque el nombre del servicio sea correcto.

## Cómo comprobarlo

etiquetas.yml contiene servicio: academia. Con el recolector reiniciado, una línea nueva llega con esa etiqueta. Las líneas viejas, ya guardadas con otro, no cambian: la etiqueta se pone al recoger. Para ver el arreglo hace falta una línea nueva.

# El puesto de guardia

El puesto junta las piezas para que no se contradigan. El trabajo se llama academia en el scrape, en la consulta, en la regla, en el panel y en el recolector. La alerta se llama AcademiaCaida y su expresión es la de los destinos caídos, nunca la de los sanos. La ruta de Alertmanager entrega a guardia y espera 30s para agrupar. El panel se titula panel-academia y dibuja up de ese trabajo. El recolector lee /var/log/academia/*.log y etiqueta el servicio como academia.

Si uno de esos nombres se desvía, el puesto parece completo y no lo está. Un panel que mira job nodo no enseña lo que la alerta academia vigila. Una regla == 1 suena al revés. Un receptor distinto de guardia deja la alerta sin el destino que el curso usa. El proyecto pide escribir los cinco ficheros de acuerdo, en ~/study-lab/vigilancia: prometheus.yml, reglas.yml, alertmanager.yml, panel.json y promtail.yml.

No se pide instalar los cuatro servicios. Donde estén, el paso siguiente es apuntar cada uno a estos ficheros y reiniciarlo. Donde no estén, la aplicación no puede comprobar un scrape en vivo y no debe simularlo. El contrato de este proyecto es la coherencia de los ficheros. Arrancar es otro paso, el de la máquina que ya tiene el software, y se ve en la interfaz de cada pieza: destinos up, regla no activa mientras el exportador viva, y una línea de log encontrable por el job.

Revisa los cinco antes de dar el proyecto por hecho. Uno bueno no compensa otro que sigue con el valor del incidente.

## Cómo se hace

Escribe los cinco ficheros con los mismos nombres que en los capítulos anteriores: trabajo academia, alerta AcademiaCaida con == 0, receptor guardia, título panel-academia y ruta /var/log/academia/*.log. En prometheus.yml carga reglas.yml con rule_files y configura alerting.alertmanagers en 127.0.0.1:9093. En promtail.yml incluye job y servicio con valor academia.

```yaml
rule_files:
  - reglas.yml
alerting:
  alertmanagers:
    - static_configs:
        - targets: ["127.0.0.1:9093"]
```

## Errores típicos

Copiar el fichero del incidente sin corregir la comparación. Titular el panel en otro idioma. Llamar guardia al receptor y equipo al name. Dejar el scrape en el puerto 9090. Poner la ruta de logs sin el asterisco. Entregar cuatro ficheros y olvidar promtail.yml.

## Cómo comprobarlo

Cada fichero contiene su cadena: job_name: "academia", alert: AcademiaCaida, up{job="academia"} == 0, receiver: guardia, "title": "panel-academia" y __path__: /var/log/academia/*.log. Con los servicios reales, el destino aparece, la alerta calla mientras up es 1, y una línea de prueba se busca por job academia. Si esa búsqueda falla, la etiqueta o la ruta no son las del fichero que crees haber cargado.
