# Namespaces y Pods

**Qué es:** En Kubernetes, un Pod es la unidad mínima que puedes ejecutar y agrupa uno o varios contenedores que comparten dirección IP, red y volúmenes. Un Namespace es una frontera lógica que separa recursos, nombres y cuotas dentro del mismo clúster.

**Por qué:** Trabajar siempre en `default` acaba mezclando pruebas, servicios reales y configuraciones distintas. Al asignar cada práctica o equipo a su propio Namespace evitas colisiones de nombres, aplicas permisos con más precisión y limpias entornos enteros borrando una sola pieza. En k3s dispones de un clúster ligero de un solo nodo donde `kubectl` se conecta a través del archivo de configuración preparado para tu usuario, sin necesitar privilegios de root para las operaciones diarias.

**Cómo:** Conviene describir cada recurso en un archivo YAML declarativo y aplicarlo con `kubectl apply -f`. Si un manifiesto incluye primero el Namespace y después el Pod separados por `---`, el orden queda claro y puedes repetir la operación sin errores si nada ha cambiado. En los Pods de prueba con imágenes mínimas como `busybox:1.36` debes indicar una orden que permanezca viva (por ejemplo, imprimir un mensaje y dormir), porque el contenedor termina en cuanto acaba su proceso principal. También es buena costumbre etiquetar cada Pod con `app: nombre`, ya que otros objetos como los Services lo localizarán gracias a esas etiquetas.

**Errores típicos:** El fallo más frecuente es crear el Pod sin especificar `namespace` y buscarlo después en otro distinto. Otro error común consiste en olvidar el separador `---` entre dos objetos YAML, provocando que el último campo pise al anterior. Tampoco conviene depender de `kubectl run` para trabajo serio sin guardar el manifiesto: si alguien borra el Pod, no queda constancia reproducible de cómo se creó ni con qué etiquetas.

**Cómo comprobarlo:** Lista primero los namespaces y después pide los Pods filtrando por el espacio y la etiqueta esperada. Cuando `READY` marca `1/1` y `STATUS` indica `Running`, el contenedor ha arrancado sin reinicios inmediatos. Si quieres revisar detalles como eventos de descarga de imagen o asignaciones de nodo, `kubectl describe pod` te da la secuencia completa.

## Ejemplo: Namespaces y Pods

Crea un namespace y un Pod mínimo con etiqueta y comprueba que queda en ejecución.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: demo-basics
---
apiVersion: v1
kind: Pod
metadata:
  name: ping-pod
  namespace: demo-basics
  labels:
    app: ping
spec:
  containers:
    - name: ping
      image: busybox:1.36
      command: ["sh", "-c", "echo listo && sleep 3600"]
```

```sh
kubectl apply -f pod.yaml
kubectl -n demo-basics get pod -l app=ping
kubectl -n demo-basics wait --for=condition=Ready pod/ping-pod --timeout=120s
```

# Deployments y réplicas

**Qué es:** Un Deployment es un controlador de nivel superior que gestiona ReplicaSets y mantiene un número deseado de Pods idénticos en ejecución. Tú describes el estado objetivo y Kubernetes se encarga de crear, sustituir o actualizar los Pods necesarios.

**Por qué:** Con restartPolicy: Always, kubelet reinicia los contenedores que terminan. Si se elimina el Pod o se pierde el nodo, hace falta un controlador que lo sustituya. El Deployment aporta autorreparación, escalado rápido y actualizaciones progresivas sin cortar todo el tráfico de golpe. Además guarda historial de revisiones para volver atrás en segundos si una nueva versión sale defectuosa. Para cualquier servicio real, incluso con una sola copia, el Deployment es el punto de partida estándar.

**Cómo:** El corazón de un Deployment tiene tres partes que deben encajar: `spec.replicas`, `spec.selector.matchLabels` y `spec.template.metadata.labels`. El selector le dice al controlador qué Pods pertenecen a ese despliegue, y la plantilla define cómo fabricar los nuevos. Cuando modificas la imagen o el número de réplicas en el YAML y vuelves a ejecutar `kubectl apply -f`, el controlador compara el estado actual con el deseado y ejecuta los cambios de forma escalonada. En pruebas rápidas también puedes escalar con `kubectl scale`, pero conviene reflejar el cambio final en tu manifiesto para no perder trazabilidad.

**Errores típicos:** Cada par de `matchLabels` tiene que estar también en `template.metadata.labels`; si falta alguno, la API rechaza el manifiesto de inmediato. La plantilla sí puede llevar etiquetas de más. Otro error frecuente es modificar un Pod creado por un Deployment esperando que la corrección sobreviva: en cuanto el controlador lo sustituya, volverá la configuración de la plantilla. Por último, cambiar `apiVersion` a versiones antiguas o dejar `replicas: 1` cuando necesitas redundancia genera sorpresas durante un mantenimiento.

**Cómo comprobarlo:** Revisa la salida de `kubectl get deploy -n espacio`: el indicador `READY` debe mostrar `N/N` igual al número solicitado. La orden `kubectl rollout status deploy/nombre -n espacio --timeout=120s` bloquea hasta confirmar que todas las réplicas nuevas están disponibles y las antiguas retiradas. Si alguna réplica no levanta, inspecciona `kubectl get rs` y `kubectl describe deploy` antes de editar nada a ciegas.

## Ejemplo: Deployments y réplicas

Despliega tres réplicas de una imagen ligera y sigue el progreso del rollout.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-demo
  namespace: demo-workloads
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web-demo
  template:
    metadata:
      labels:
        app: web-demo
    spec:
      containers:
        - name: web
          image: nginx:alpine
          ports:
            - containerPort: 80
```

```sh
kubectl create namespace demo-workloads --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f deployment.yaml
kubectl -n demo-workloads get deploy web-demo
kubectl -n demo-workloads rollout status deploy/web-demo --timeout=120s
```

# Services y descubrimiento DNS

**Qué es:** Un Service da una dirección IP virtual fija y un nombre DNS interno a un conjunto dinámico de Pods seleccionados por etiquetas. Los Endpoints registran las direcciones IP y puertos reales de los Pods que responden detrás de ese Service.

**Por qué:** Las direcciones IP de los Pods son efímeras: cada reinicio, escalado o actualización genera IPs nuevas. Si un componente llama directamente a la IP de un Pod, dejará de funcionar en el siguiente despliegue. Con un Service de tipo `ClusterIP`, otros Pods hablan siempre con `nombre.namespace.svc.cluster.local` mientras k3s reparte las conexiones entre las réplicas disponibles.

**Cómo:** Declara `kind: Service` con `type: ClusterIP`, un bloque `spec.selector` que coincida con las etiquetas de los Pods destino y la lista `spec.ports`. El campo `port` indica el puerto que ofrece el Service a los clientes internos; `targetPort` señala el puerto donde escucha realmente el contenedor. Separar ambos te permite publicar, por ejemplo, el puerto `8080` hacia el puerto `80` de `nginx:alpine` sin tocar la configuración del servidor web.

**Errores típicos:** El fallo clásico es escribir un selector con una errata, de modo que el Service se crea sin errores pero nunca enlaza ningún Pod. También ocurre confundir `port` con `targetPort` o apuntar a un puerto distinto al que usa el proceso dentro del contenedor: la conexión se rechaza aunque los Pods estén `Running`. Por último, no olvides que `ClusterIP` solo es accesible desde dentro del clúster, no directamente desde el navegador de tu portátil sin redirección o Ingress.

**Cómo comprobarlo:** Ejecuta `kubectl get svc -n espacio` para verificar tipo y puerto expuesto, y enseguida `kubectl get endpoints -n espacio nombre-svc`. Si en la columna de direcciones aparece `<none>`, el selector no está encontrando Pods listos; si aparece la IP pero el puerto no coincide con el contenedor, corrige `targetPort`. Para validar DNS y respuesta HTTP desde dentro del clúster puedes lanzar un Pod efímero con `busybox:1.36` y consultar la URL interna con `wget`.

## Ejemplo: Services y descubrimiento DNS

Publica un Deployment web en el puerto interno 8080 y confirma que tiene Endpoints activos.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web-demo-svc
  namespace: demo-workloads
spec:
  type: ClusterIP
  selector:
    app: web-demo
  ports:
    - port: 8080
      targetPort: 80
```

```sh
kubectl create namespace demo-workloads --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f service.yaml
kubectl -n demo-workloads get svc web-demo-svc
kubectl -n demo-workloads get endpoints web-demo-svc
```

# ConfigMaps y variables de entorno

**Qué es:** Un ConfigMap es un objeto clave-valor que almacena configuración no sensible separada de la imagen del contenedor. Permite entregar ajustes como variables de entorno o montarlos como archivos dentro del sistema de ficheros del Pod.

**Por qué:** Incrustar URLs, banderas de entorno o archivos de configuración dentro de la imagen obliga a recompilarla y distribuirla para cada cambio mínimo. Además impide usar la misma imagen verificada en pruebas y producción. Al externalizar esos datos en un ConfigMap, tu equipo versiona el código y la configuración por separado y puede ajustar parámetros en segundos sin tocar el binario ni la imagen base.

**Cómo:** Define el recurso `kind: ConfigMap` con un bloque `data` cuyos valores sean siempre cadenas de texto. Desde el Deployment tienes dos formas limpias de consumirlo: `envFrom` con `configMapRef` importa todas las claves como variables de entorno, mientras que un volumen de tipo `configMap` las monta como archivos individuales (muy útil para plantillas HTML o configuraciones de nginx). Para credenciales o datos sensibles no debes usar ConfigMaps: Kubernetes ofrece el recurso `Secret` para gestionarlos aparte con controles específicos de acceso.

**Errores típicos:** Escribir un número o un booleano sin comillas dentro de `data` es YAML válido, pero la API lo rechaza: los valores de `data` tienen que ser texto. Otro descuido habitual es editar el ConfigMap esperando que un contenedor que lee variables de entorno se actualice solo: las variables de entorno se fijan al nacer el proceso, así que necesitas reiniciar el Deployment con `kubectl rollout restart`. También conviene comprobar el nombre exacto en `configMapRef`, ya que un fallo impide arrancar el Pod con estado `CreateContainerConfigError`.

**Cómo comprobarlo:** Inspecciona el objeto aplicado con `kubectl get cm -n espacio nombre -o yaml` para confirmar claves y valores. Revisa después que el Deployment referencia el nombre correcto en `get deploy -o yaml` y que el Pod alcanza `1/1 Running`. Si quieres confirmar el valor efectivo visto por la aplicación, ejecuta `kubectl exec` sobre el Pod y consulta `env` o el archivo montado.

## Ejemplo: ConfigMaps y variables de entorno

Crea un ConfigMap y cárgalo completo como variables de entorno en un worker de pruebas.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-settings
  namespace: demo-config
data:
  APP_ENV: staging
  LOG_LEVEL: info
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-worker
  namespace: demo-config
spec:
  replicas: 1
  selector:
    matchLabels:
      app: demo-worker
  template:
    metadata:
      labels:
        app: demo-worker
    spec:
      containers:
        - name: worker
          image: busybox:1.36
          envFrom:
            - configMapRef:
                name: demo-settings
          command: ["sh", "-c", "echo $APP_ENV $LOG_LEVEL && sleep 3600"]
```

```sh
kubectl create namespace demo-config --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f app.yaml
kubectl -n demo-config get cm demo-settings -o yaml
kubectl -n demo-config logs deploy/demo-worker
```

# Almacenamiento persistente con PVC

**Qué es:** Un PersistentVolume (PV) representa una pieza real de almacenamiento en el clúster, y un PersistentVolumeClaim (PVC) es la solicitud que hace una aplicación indicando tamaño y modo de acceso. El Pod monta la PVC como un volumen normal dentro de una ruta concreta.

**Por qué:** El sistema de archivos propio de un contenedor desaparece en cuanto el Pod se recrea o cambia de nodo. Para guardar datos de estado, archivos generados o informes necesitas un almacenamiento con ciclo de vida independiente del Pod. Las PVC desacoplan la petición de la aplicación del proveedor subyacente: el mismo manifiesto funciona en un nodo k3s con almacenamiento local y en un clúster más grande con discos en red.

**Cómo:** En un `PersistentVolumeClaim` defines `accessModes` (habitualmente `ReadWriteOnce` cuando un único nodo monta el volumen en lectura y escritura) y `resources.requests.storage` con el tamaño pedido, por ejemplo `100Mi`. Después declaras el volumen en `spec.volumes` usando `persistentVolumeClaim.claimName` y lo conectas a una carpeta del contenedor mediante `volumeMounts[].mountPath`. En k3s viene instalado el aprovisionador `local-path` por defecto, que crea la carpeta en disco automáticamente cuando el primer Pod necesita la PVC.

**Errores típicos:** Muchos principiantes se alarman al ver una PVC en estado `Pending` antes de lanzar el Pod: con el modo `WaitForFirstConsumer`, el volumen espera a saber en qué nodo se programará el contenedor antes de enlazarse. Otro fallo frecuente es escribir un nombre distinto entre `metadata.name` de la PVC y `claimName` en el Pod, dejando el arranque bloqueado en `Pending (FailedScheduling)`. También conviene evitar que dos Pods escriban al mismo tiempo en una PVC `ReadWriteOnce` si viven en nodos diferentes.

**Cómo comprobarlo:** Usa `kubectl get pvc -n espacio` para confirmar que `STATUS` ha pasado a `Bound` y muestra capacidad asignada. En paralelo verifica que el Pod esté `1/1 Running` y revisa `get pod -o yaml` para confirmar que `mountPath` apunta exactamente al directorio previsto. Si la PVC permanece en `Pending`, `kubectl describe pvc` muestra el evento del aprovisionador o la clase de almacenamiento que falta.

## Ejemplo: Almacenamiento persistente con PVC

Solicita un volumen de 100Mi y móntalo en `/data` dentro de un Pod sencillo.

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: demo-data
  namespace: demo-storage
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 100Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: demo-writer
  namespace: demo-storage
spec:
  containers:
    - name: writer
      image: busybox:1.36
      command: ["sh", "-c", "echo listo > /data/estado.txt && sleep 3600"]
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: demo-data
```

```sh
kubectl create namespace demo-storage --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f pvc-pod.yaml
kubectl -n demo-storage get pvc,pod
```

# Sondas de salud y límites de recursos

**Qué es:** Una sonda de preparación (`readinessProbe`) comprueba si un contenedor está listo para recibir tráfico; una de vitalidad (`livenessProbe`) comprueba si el proceso sigue sano o debe reiniciarse. Los `requests` y `limits` de CPU y memoria indican cuánto necesita el contenedor para programarse y cuál es su techo máximo.

**Por qué:** Que un contenedor esté `Running` solo significa que el proceso no ha salido, no que la aplicación responda correctamente. Sin `readinessProbe`, un Service manda peticiones a Pods que aún cargan datos o están degradados. Por su parte, sin `limits`, un fallo de memoria en un solo servicio puede saturar el nodo entero y expulsar a otras aplicaciones críticas que comparten la misma máquina.

**Cómo:** Para servicios HTTP ligeros como `nginx:alpine`, una `readinessProbe` con `httpGet` en la ruta `/` y puerto `80` resulta sencilla y fiable. Añade `initialDelaySeconds` y `periodSeconds` para evitar comprobaciones innecesariamente agresivas durante el arranque. En `resources`, fija primero valores realistas en `requests` (por ejemplo `50m` de CPU y `32Mi` de memoria) y un margen superior en `limits` (`200m` y `128Mi`). Recuerda que la CPU se estrangula al alcanzar el límite, mientras que superar el límite de memoria provoca la muerte del proceso por OOMKill.

**Errores típicos:** Poner un puerto incorrecto o una ruta que devuelve `404` en la `readinessProbe` mantiene el Pod `Running` pero `0/1` indefinidamente, dejándolo fuera de los Endpoints del Service. También es peligroso fijar límites de memoria demasiado bajos: el contenedor reinicia en bucle aunque el código esté bien. Otro error habitual consiste en copiar una `livenessProbe` que depende de bases de datos externas; un corte ajeno acabaría reiniciando en cadena todos tus servidores web.

**Cómo comprobarlo:** Revisa `kubectl get deploy -n espacio` hasta ver todas las réplicas listas (`1/1` o `N/N`). Comprueba con `get deploy -o yaml` que tanto la sonda como los bloques `requests` y `limits` aparecen tal como esperabas. Si un Pod no pasa a listo, `kubectl describe pod` lista los eventos `Unhealthy` junto al código HTTP devuelto por la sonda.

## Ejemplo: Sondas de salud y límites de recursos

Añade una sonda HTTP de preparación y límites de CPU y memoria a un servidor web.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-health
  namespace: demo-health
spec:
  replicas: 1
  selector:
    matchLabels:
      app: demo-health
  template:
    metadata:
      labels:
        app: demo-health
    spec:
      containers:
        - name: web
          image: nginx:alpine
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 128Mi
```

```sh
kubectl create namespace demo-health --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f deployment.yaml
kubectl -n demo-health rollout status deploy/demo-health --timeout=120s
```

# Depurar selectores y Endpoints

**Qué es:** Cuando un Service no entrega tráfico hacia sus Pods, el problema suele estar en la cadena entre las etiquetas de la plantilla del Deployment, el selector del Service, el `targetPort` y la preparación del contenedor.

**Por qué:** En Kubernetes casi todas las comunicaciones internas pasan por Services y sus Endpoints automáticos. Un Service puede existir perfectamente y devolver una IP virtual válida aunque no tenga ningún backend conectado detrás. Saber seguir esa cadena en dos minutos evita reiniciar despliegues sanos o buscar fallos en la red del servidor cuando la causa es una sola palabra distinta en un archivo YAML.

**Cómo:** Sigue un orden fijo de diagnóstico. Primero confirma que el Deployment y sus Pods están `Ready` (`1/1 Running`). Segundo, lista los Endpoints del Service (`kubectl get endpoints nombre-svc`). Si la columna está vacía (`<none>`), compara letra por letra `spec.selector` del Service con las etiquetas reales de los Pods mediante `kubectl get pods --show-labels`. Tercero, si sí aparecen direcciones IP pero la conexión falla, contrasta `targetPort` en el Service con `containerPort` y el puerto real donde escucha el programa. Una vez detectada la diferencia, corrige el manifiesto fuente en lugar de editar solo en caliente, y vuelve a ejecutar `kubectl apply -f`.

**Errores típicos:** El despiste más común es cambiar una etiqueta en el Deployment olvidando actualizar el Service, o escribir un `targetPort` heredado de otro proyecto (`8080` cuando nginx escucha en `80`). También ocurre que un Pod no pasa su `readinessProbe`: aunque su etiqueta coincida, Kubernetes lo excluye a propósito de los Endpoints hasta que vuelva a estar sano.

**Cómo comprobarlo:** Tras aplicar la corrección, vuelve a pedir `kubectl get endpoints -n espacio nombre-svc --no-headers`. Debes ver al menos una dirección IP seguida del puerto correcto (`:80`, sin `<none>`). Completa la comprobación revisando que el archivo YAML ya no contiene el selector erróneo para que el próximo despliegue no reintroduzca la incidencia.

## Ejemplo: Depurar selectores y Endpoints

Inspecciona un Service vacío, comprueba etiquetas de Pods y corrige selector y puerto.

Prepara el incidente en Study Lab antes de ejecutar el bloque. La preparación escribe el manifiesto defectuoso. El primer apply reproduce el fallo en el clúster de prácticas.

```sh
kubectl apply -f ~/study-lab/k8s/inc-selector/app.yaml
kubectl -n lab-inc-svc get endpoints portal-svc
kubectl -n lab-inc-svc describe svc portal-svc
kubectl -n lab-inc-svc get pods --show-labels
sed -i 's/portal-wrong/portal-web/; s/targetPort: 8080/targetPort: 80/' ~/study-lab/k8s/inc-selector/app.yaml
kubectl apply -f ~/study-lab/k8s/inc-selector/app.yaml
kubectl -n lab-inc-svc rollout status deploy/portal-web --timeout=120s
```

# Diagnosticar contenedores en CrashLoopBackOff

**Qué es:** `CrashLoopBackOff` indica que un contenedor arranca, termina con error o falla repetidamente, y Kubernetes va aumentando el tiempo de espera entre cada nuevo intento de reinicio para no saturar el nodo.

**Por qué:** No es una avería misteriosa del clúster sino una pista de que el proceso principal no puede mantenerse vivo. Un comando mal escrito, un binario ausente, un archivo de configuración roto o una variable obligatoria faltante disparan ese bucle. Tratar de borrar los Pods a mano solo provoca que el Deployment cree otros idénticos y repita exactamente el mismo fallo.

**Cómo:** Comienza siempre por las pruebas antes de cambiar nada. Ejecuta `kubectl get pods -n espacio` para ver cuántos reinicios acumula el Pod y qué contenedor falla. Después lee `kubectl describe pod nombre` prestando atención al código de salida (`Exit Code`): `127` suele señalar orden no encontrada, `1` error de la aplicación y `137` terminación por falta de memoria o señal externa. A continuación consulta `kubectl logs nombre --previous`, que enseña la salida exacta de la ejecución anterior antes del reinicio. Cuando identifiques la causa en el manifiesto del Deployment, corrige el comando o la imagen, aplica el cambio y observa el nuevo ReplicaSet reemplazando al defectuoso.

**Errores típicos:** Leer solo `kubectl logs nombre` sin `--previous` a menudo muestra una salida vacía si el contenedor se cerró nada más arrancar. Otro error es dejar un comando de un solo uso sin mantener un proceso en primer plano cuando la práctica espera un demonio o worker activo. Tampoco conviene editar únicamente un Pod en vivo porque desaparecerá en la siguiente recreación.

**Cómo comprobarlo:** Tras aplicar la corrección en el YAML, ejecuta `kubectl rollout status deploy/nombre -n espacio --timeout=120s` y espera al mensaje `successfully rolled out`. Después lista el Deployment con `get deploy --no-headers` para validar que todas las réplicas están en `N/N` y revisa que el contador `RESTARTS` deja de crecer.

## Ejemplo: Diagnosticar contenedores en CrashLoopBackOff

Lee el registro anterior de un Pod en bucle, corrige el comando en el manifiesto y verifica el rollout.

Prepara el incidente en Study Lab antes de ejecutar el bloque. La preparación escribe el manifiesto defectuoso. El primer apply reproduce el fallo en el clúster de prácticas.

```sh
kubectl apply -f ~/study-lab/k8s/inc-crash/worker.yaml
kubectl -n lab-inc-crash get pods
kubectl -n lab-inc-crash describe pod -l app=batch-worker
kubectl -n lab-inc-crash logs --previous -l app=batch-worker --pod-running-timeout=20s || kubectl -n lab-inc-crash get pods
sed -i 's/"-ec", "missing_binary && sleep 3600"/"-c", "echo worker-ready \&\& sleep 3600"/' ~/study-lab/k8s/inc-crash/worker.yaml
kubectl apply -f ~/study-lab/k8s/inc-crash/worker.yaml
kubectl -n lab-inc-crash rollout status deploy/batch-worker --timeout=120s
```

# Aplicación web con RBAC

**Qué es:** En un entorno realista, una aplicación nunca se despliega sola ni con privilegios de administrador del clúster. Este proyecto reúne un Namespace dedicado, identidad mínima con RBAC, configuración externa, sondas de salud, límites de recursos, réplicas y publicación interna mediante Service.

**Por qué:** Si un contenedor comprometido utiliza una cuenta con permisos amplios, puede listar o borrar recursos sensibles de todo el espacio. Crear una `ServiceAccount` propia y asociarla mediante un `RoleBinding` a un `Role` con solo los verbos necesarios aplica el principio de mínimo privilegio. Al combinarlo con un `ConfigMap` para el contenido web y una `readinessProbe`, consigues un despliegue reproducible, mantenible y mucho más seguro desde el primer día.

**Cómo:** Divide el manifiesto completo en piezas claras separadas por `---`: primero el `Namespace`; después la `ServiceAccount`; a continuación el `Role` (restringido a `pods` con verbos `get` y `list` en `apiGroups: [""]`) y el `RoleBinding` que une cuenta y rol. Luego añade el `ConfigMap` con `index.html`, el `Deployment` con `serviceAccountName`, dos réplicas, sonda HTTP, requests y limits, y volumen montado en solo lectura en `/usr/share/nginx/html`. Termina con el `Service` de tipo `ClusterIP` apuntando a la etiqueta de la plantilla y al puerto `80`.

**Errores típicos:** Escribir mal `apiGroup: rbac.authorization.k8s.io` en el `RoleBinding` impide crear el vínculo. Otro fallo clásico es olvidar declarar `namespace` en alguno de los objetos, dejándolo perdido en `default` y sin conectar con la aplicación. También recuerda marcar `readOnly: true` cuando montas un ConfigMap que la aplicación no debe modificar y comprobar que `serviceAccountName` apunta al nombre exacto que creaste.

**Cómo comprobarlo:** Valida cada capa por separado en el namespace del proyecto: existencia de `ServiceAccount`, `Role` y `RoleBinding`; `Deployment` en `2/2` listo; `ConfigMap` con el texto esperado; y `Endpoints` de `site-svc` mostrando direcciones activas en `:80` sin `<none>`.

## Ejemplo: Aplicación web con RBAC

Fragmento de RBAC de solo lectura para Pods dentro de un namespace dedicado.

Guarda este fragmento en manifest.yaml. Solo crea los objetos RBAC. El proyecto completo añade el volumen html, requests de 50m/32Mi y limits de 200m/128Mi.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-reader
  namespace: demo-project
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-viewer
  namespace: demo-project
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: app-reader-view
  namespace: demo-project
subjects:
  - kind: ServiceAccount
    name: app-reader
    namespace: demo-project
roleRef:
  kind: Role
  name: pod-viewer
  apiGroup: rbac.authorization.k8s.io
```

```sh
kubectl create namespace demo-project --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f manifest.yaml
kubectl -n demo-project get sa,role,rolebinding,deploy,svc,endpoints
```
