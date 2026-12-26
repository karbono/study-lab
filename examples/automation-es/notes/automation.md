# Inventario local y primer playbook de Ansible

**Qué es:** Ansible es una herramienta de automatización sin agentes que lee un inventario de máquinas y aplica playbooks declarativos escritos en YAML. Cada tarea invoca un módulo concreto (crear una carpeta, copiar un archivo, asegurar un paquete o gestionar un servicio) pensado para dejar el sistema en un estado exacto y comprobable.

**Por qué:** Ejecutar comandos sueltos a mano funciona una vez, pero resulta frágil cuando debes repetir exactamente los mismos pasos en diez servidores o semanas después tras un incidente. Los playbooks documentan los cambios como código versionable y garantizan idempotencia: si un directorio o un archivo ya tiene el contenido y los permisos declarados, Ansible informa `ok` y no altera nada al volver a ejecutarse.

**Cómo:** Empieza siempre definiendo un archivo `inventory.ini` explícito. Cuando practicas sobre tu propia máquina sin SSH, añade `ansible_connection=local` y `ansible_python_interpreter=/usr/bin/python3` para evitar avisos o intentos de elegir un intérprete equivocado. Dentro del playbook declara el nombre descriptivo del play, el grupo `hosts`, si necesitas recopilar hechos del sistema (`gather_facts`) y la lista ordenada de `tasks`. Usa `ansible.builtin.file` para directorios y `ansible.builtin.copy` para archivos pequeños, siempre indicando `mode` entre comillas, por ejemplo `"0644"`: así Ansible lo lee como permisos en octal y no como un número decimal.

**Errores típicos:** El fallo más frecuente es escribir `mode: 644` sin comillas, provocando que YAML lo convierta en un entero decimal inesperado y aplique permisos erróneos. También ocurre depender de comandos ad hoc que no quedan guardados ni son fáciles de revisar, o usar rutas relativas que cambian según la carpeta desde la que lances `ansible-playbook`: apoyarte en `{{ playbook_dir }}` elimina por completo esa dependencia.

**Cómo comprobarlo:** Ejecuta primero una prueba rápida de alcance con `ansible -i inventory.ini all -m ping` para confirmar que Ansible lee el inventario y encuentra Python. Después lanza `ansible-playbook -i inventory.ini site.yml` dos veces seguidas: en la primera verás tareas marcadas como `changed`, y en la segunda todas deberían terminar en `ok` con `changed=0` y `failed=0`.

## Ejemplo: Inventario local y primer playbook de Ansible

Inventario local y playbook idempotente que crea un directorio y un archivo de control.

```sh
mkdir -p ~/study-lab/automation/intro
cat <<'EOF' > ~/study-lab/automation/intro/inventory.ini
[local]
localhost ansible_connection=local ansible_python_interpreter=/usr/bin/python3
EOF
cat <<'EOF' > ~/study-lab/automation/intro/site.yml
---
- name: Prepare welcome file
  hosts: local
  gather_facts: false
  tasks:
    - name: Ensure output folder exists
      ansible.builtin.file:
        path: "{{ playbook_dir }}/out"
        state: directory
        mode: "0755"
    - name: Write welcome marker
      ansible.builtin.copy:
        dest: "{{ playbook_dir }}/out/welcome.txt"
        content: "managed-by-ansible\n"
        mode: "0644"
EOF
ansible-playbook -i ~/study-lab/automation/intro/inventory.ini ~/study-lab/automation/intro/site.yml
```

# Variables y plantillas Jinja2 en Ansible

**Qué es:** Las variables permiten extraer valores cambiantes fuera de las tareas, mientras que Jinja2 es el motor de plantillas integrado en Ansible para generar archivos de configuración coherentes a partir de una base común rellenada con esos datos.

**Por qué:** Si escribes puertos, nombres de entorno, usuarios y rutas directamente dentro de cada tarea, mantener dos entornos distintos exige duplicar playbooks enteros y acaba provocando incoherencias sutiles. Al separar la lógica (`render.yml`), la estructura del archivo (`app.conf.j2`) y los datos (`vars.yml`), basta cambiar un único valor en un fichero pequeño para regenerar el destino exacto sin errores de copia y pega.

**Cómo:** Guarda los valores específicos del entorno en `vars.yml` y cárgalos dentro del play mediante `vars_files`. Escribe la plantilla con extensión `.j2` usando llaves dobles `{{ nombre_variable }}` allí donde quieras insertar un dato, y añade filtros o condicionales sencillos solo cuando realmente aporten claridad. Después invoca el módulo `ansible.builtin.template` indicando `src`, `dest` y `mode` entre comillas. Cuando el archivo final vaya dentro de un subdirectorio nuevo, asegúrate de crearlo antes con `ansible.builtin.file` y `state: directory` en el mismo play para que la ejecución sea limpia desde cero.

**Errores típicos:** Escribir una variable con errata dentro de la plantilla provoca que Ansible detenga la ejecución por variable indefinida, protegiéndote de desplegar configuraciones rotas o vacías. Otro descuido habitual consiste en usar `copy` en lugar de `template`: con `copy`, el archivo final contendrá literalmente `{{ app_name }}` en vez del valor esperado. También conviene evitar comentarios `#` ambiguos o sangrías mezcladas con tabuladores dentro del YAML.

**Cómo comprobarlo:** Ejecuta `ansible-playbook` con `--check --diff` antes de aplicar cambios reales para revisar línea a línea qué texto se escribiría en disco. Una vez aplicado el playbook, comprueba el archivo destino leyendo su contenido con `cat` y valida sus permisos exactos mediante `stat -c '%a %n'`. Si vuelves a lanzarlo sin cambiar `vars.yml`, el resumen debe marcar `changed=0`.

## Ejemplo: Variables y plantillas Jinja2 en Ansible

Separación limpia de variables, plantilla y playbook de renderizado.

```sh
mkdir -p ~/study-lab/automation/templates
cat <<'EOF' > ~/study-lab/automation/templates/inventory.ini
[local]
localhost ansible_connection=local ansible_python_interpreter=/usr/bin/python3
EOF
cat <<'EOF' > ~/study-lab/automation/templates/vars.yml
---
app_name: catalog
app_port: 8091
app_env: production
EOF
cat <<'EOF' > ~/study-lab/automation/templates/app.conf.j2
name={{ app_name }}
port={{ app_port }}
env={{ app_env }}
EOF
cat <<'EOF' > ~/study-lab/automation/templates/render.yml
---
- name: Render app configuration
  hosts: local
  gather_facts: false
  vars_files:
    - vars.yml
  tasks:
    - name: Create dist folder
      ansible.builtin.file:
        path: "{{ playbook_dir }}/dist"
        state: directory
        mode: "0755"
    - name: Render configuration file
      ansible.builtin.template:
        src: app.conf.j2
        dest: "{{ playbook_dir }}/dist/app.conf"
        mode: "0640"
EOF
ansible-playbook -i ~/study-lab/automation/templates/inventory.ini ~/study-lab/automation/templates/render.yml
```

# Handlers y servicios con systemd

**Qué es:** Un handler en Ansible es una tarea especial que permanece en espera y solo se ejecuta si otra tarea la notifica mediante `notify` y además produjo un cambio real (`changed`). En servicios gestionados por `systemd`, este mecanismo evita recargas o reinicios innecesarios cuando la unidad no se ha modificado.

**Por qué:** Reiniciar un demonio en cada pasada del playbook corta conexiones activas y genera ruido operativo sin motivo. Al contrario, si modificas un archivo `.service` en `/etc/systemd/system/` y olvidas ejecutar `daemon_reload`, `systemd` seguirá usando la definición vieja guardada en memoria y puede fallar al arrancar o ignorar tus ajustes nuevos. Los handlers resuelven ambos extremos de forma limpia, automática y declarativa.

**Cómo:** Cuando una tarea instala o actualiza archivos del sistema bajo `/etc/systemd/system/` o `/srv/`, activa `become: true` en el play para elevar privilegios de forma explícita. Añade `notify: Nombre del handler` en la tarea que escribe la unidad `.service`. Define ese handler usando `ansible.builtin.systemd_service` con `daemon_reload: true` y `state: restarted`. Si necesitas que la recarga ocurra antes de otra tarea posterior del mismo play (por ejemplo, justo antes de asegurar `state: started` y `enabled: true` en un servicio recién creado), intercala `ansible.builtin.meta: flush_handlers`.

**Errores típicos:** El error más frecuente es que el texto escrito en `notify` no coincida carácter por carácter con el `name` del handler: Ansible no siempre avisa pronto y la notificación nunca dispara. Otro tropiezo clásico es intentar arrancar el servicio antes de ejecutar `daemon_reload` cuando la unidad es nueva. Tampoco olvides que `started` no implica `enabled`: sin `enabled: true`, el servicio se perderá tras el próximo reinicio del servidor.

**Cómo comprobarlo:** Tras ejecutar el playbook dos veces, la segunda pasada debe mantener el servicio activo sin reiniciarlo (`changed=0`). Verifica en el sistema con `systemctl is-active nombre`, `systemctl is-enabled nombre` y una petición local con `curl` hacia el puerto configurado para confirmar la respuesta HTTP real.

## Ejemplo: Handlers y servicios con systemd

Instalación de una unidad systemd con notificación y volcado ordenado de handlers.

```sh
mkdir -p ~/study-lab/automation/service
cat <<'EOF' > ~/study-lab/automation/service/inventory.ini
[local]
localhost ansible_connection=local ansible_python_interpreter=/usr/bin/python3
EOF
cat <<'EOF' > ~/study-lab/automation/service/deploy.yml
---
- name: Deploy study-worker systemd service
  hosts: local
  become: true
  gather_facts: false
  tasks:
    - name: Ensure web folder exists
      ansible.builtin.file:
        path: /srv/auto-web
        state: directory
        mode: "0755"
    - name: Write index page
      ansible.builtin.copy:
        dest: /srv/auto-web/index.html
        content: "automation-ok\n"
        mode: "0644"
    - name: Install systemd unit
      ansible.builtin.copy:
        dest: /etc/systemd/system/study-worker.service
        mode: "0644"
        content: |
          [Unit]
          Description=Study Lab HTTP worker
          After=network.target

          [Service]
          Type=simple
          DynamicUser=yes
          ExecStart=/usr/bin/python3 -m http.server 8092 --bind 127.0.0.1 --directory /srv/auto-web
          Restart=on-failure

          [Install]
          WantedBy=multi-user.target
      notify: Reload and restart worker
    - name: Apply unit reload before starting
      ansible.builtin.meta: flush_handlers
    - name: Ensure worker is running and enabled
      ansible.builtin.systemd_service:
        name: study-worker
        state: started
        enabled: true
  handlers:
    - name: Reload and restart worker
      ansible.builtin.systemd_service:
        name: study-worker
        daemon_reload: true
        state: restarted
EOF
ansible-playbook -i ~/study-lab/automation/service/inventory.ini ~/study-lab/automation/service/deploy.yml
```

# Estructura de roles reutilizables

**Qué es:** Un rol de Ansible empaqueta tareas, plantillas, variables por defecto, handlers y archivos estáticos dentro de una estructura de carpetas convencional para reutilizar una misma pieza de configuración entre distintos proyectos, equipos y entornos.

**Por qué:** Un playbook monolítico de cientos de líneas resulta pesado de leer, difícil de depurar y arriesgado de compartir. Cuando encapsulas cada responsabilidad concreta —por ejemplo, una tarjeta de bienvenida, un servicio web o una configuración base— dentro de un rol pequeño y cohesionado, cualquier playbook puede invocarlo cambiando solo un par de variables sin duplicar ni copiar la lógica interna.

**Cómo:** Dentro de `roles/nombre_rol/`, Ansible espera carpetas con nombres exactos: `tasks/main.yml` almacena la secuencia de pasos; `defaults/main.yml` define valores seguros por defecto con la precedencia más baja; `templates/` guarda plantillas Jinja2 `.j2`; y `handlers/main.yml` agrupa notificaciones cuando hacen falta. En el playbook principal basta declarar `roles: [nombre_rol]` y sobrescribir las variables deseadas en el bloque `vars:` del play. Si trabajas con rutas relativas dentro de las tareas del rol, mantén explícita la referencia a `{{ playbook_dir }}` para que el destino quede claro sin depender de desde dónde ejecutes la orden.

**Errores típicos:** Colocar valores iniciales dentro de `vars/main.yml` en lugar de `defaults/main.yml` rompe la reutilización, porque `vars/` posee una precedencia mucho mayor y dificulta que quien consume el rol personalice sus valores desde el inventario o el playbook. Otro descuido habitual es escribir mal el nombre de la carpeta `roles/` o colocarla fuera del directorio del playbook sin configurarla en `ansible.cfg`. También conviene no mezclar datos de producción dentro de las plantillas del propio rol.

**Cómo comprobarlo:** Ejecuta `ansible-playbook -i inventory.ini site.yml` y comprueba en la salida que el encabezado de cada tarea muestra el prefijo del rol (`motd_card : ...`). Revisa luego el archivo generado en `out/` y confirma que aparece el valor sobrescrito desde `site.yml` y no el valor por defecto. Una segunda ejecución debe acabar igualmente con `changed=0` y `failed=0`.

## Ejemplo: Estructura de roles reutilizables

Esquema mínimo de un rol con valor por defecto y llamada desde el playbook.

```sh
mkdir -p ~/study-lab/automation/roles-lab/roles/motd_card/{defaults,tasks,templates}
cat <<'EOF' > ~/study-lab/automation/roles-lab/inventory.ini
[local]
localhost ansible_connection=local ansible_python_interpreter=/usr/bin/python3
EOF
cat <<'EOF' > ~/study-lab/automation/roles-lab/roles/motd_card/defaults/main.yml
---
team_name: default-team
EOF
cat <<'EOF' > ~/study-lab/automation/roles-lab/roles/motd_card/templates/banner.txt.j2
Managed team: {{ team_name }}
EOF
cat <<'EOF' > ~/study-lab/automation/roles-lab/roles/motd_card/tasks/main.yml
---
- name: Ensure out directory exists
  ansible.builtin.file:
    path: "{{ playbook_dir }}/out"
    state: directory
    mode: "0755"
- name: Render banner
  ansible.builtin.template:
    src: banner.txt.j2
    dest: "{{ playbook_dir }}/out/banner.txt"
    mode: "0644"
EOF
cat <<'EOF' > ~/study-lab/automation/roles-lab/site.yml
---
- name: Apply motd_card role
  hosts: local
  gather_facts: false
  vars:
    team_name: ops-core
  roles:
    - motd_card
EOF
ansible-playbook -i ~/study-lab/automation/roles-lab/inventory.ini ~/study-lab/automation/roles-lab/site.yml
```

# Depurar un playbook defectuoso

**Qué es:** Depurar un playbook consiste en revisar los posibles fallos en un orden disciplinado antes de modificar tareas al azar: primero sintaxis YAML, después variables y rutas de destino, y por último permisos e idempotencia.

**Por qué:** En automatización, un defecto pequeño como una variable con errata o un permiso demasiado abierto (`0666`) multiplica su impacto: puede detener un despliegue a mitad de camino o distribuir una configuración insegura en varias máquinas simultáneamente. Localizar la causa raíz apoyándote en las herramientas integradas de Ansible ahorra tiempo y evita dejar parches manuales que se perderán en la siguiente ejecución.

**Cómo:** Empieza siempre con `ansible-playbook --syntax-check playbook.yml` para descartar indentaciones incorrectas o dos puntos mal colocados. A continuación ejecuta una simulación en seco con `--check --diff` para detectar variables indefinidas, directorios padre inexistentes y el cambio exacto que sufriría cada archivo. Si el origen no queda claro, añade `-v` o `-vv` para ver los argumentos concretos enviados a cada módulo y la respuesta devuelta. En paralelo revisa todos los campos `mode` sobre archivos de configuración o entorno: los archivos internos rara vez deberían quedar con permisos de escritura para todo el mundo.

**Errores típicos:** Saltarse la tarea que crea la carpeta padre antes de copiar o renderizar un archivo provoca errores claros de destino ausente. Corregir a mano el archivo generado en el servidor sin arreglar el playbook solo esconde el problema hasta el próximo despliegue automático. Otro error común es añadir `ignore_errors: true` para silenciar una tarea rota en lugar de arreglar la causa real.

**Cómo comprobarlo:** Tras corregir el playbook, repite `--syntax-check` y ejecuta el playbook real sin `--check`. Verifica que todas las tareas finalizan con `failed=0`, revisa el contenido real de cada archivo generado y comprueba sus permisos exactos mediante `stat -c '%a %n'`. Si lo lanzas de nuevo, el resultado debe quedar en `changed=0`.

## Ejemplo: Depurar un playbook defectuoso

Secuencia recomendada de validación antes y después de arreglar un playbook.

```sh
cd ~/study-lab/automation/inc-playbook
ansible-playbook -i inventory.ini fix.yml --syntax-check
ansible-playbook -i inventory.ini fix.yml --check --diff
cat <<'EOF' > ~/study-lab/automation/inc-playbook/fix.yml
---
- name: Fix environment output
  hosts: local
  gather_facts: false
  vars:
    target_dir: "{{ playbook_dir }}/out"
  tasks:
    - name: Ensure output directory exists
      ansible.builtin.file:
        path: "{{ target_dir }}"
        state: directory
        mode: "0755"
    - name: Write app env
      ansible.builtin.copy:
        dest: "{{ target_dir }}/app.env"
        content: "APP_MODE=strict\n"
        mode: "0600"
    - name: Write status
      ansible.builtin.copy:
        dest: "{{ target_dir }}/status.txt"
        content: "ready\n"
        mode: "0644"
EOF
ansible-playbook -i ~/study-lab/automation/inc-playbook/inventory.ini ~/study-lab/automation/inc-playbook/fix.yml
```

# Recursos locales y estado con OpenTofu

**Qué es:** OpenTofu es una herramienta declarativa de infraestructura como código compatible con el ecosistema Terraform. Lee archivos `.tf` escritos en HCL, compara la configuración deseada con su archivo de estado (`terraform.tfstate`) y calcula un plan detallado antes de aplicar cambios reales.

**Por qué:** A diferencia de un script imperativo que solo sabe crear cosas y se pierde al segundo intento, OpenTofu recuerda exactamente qué recursos gestiona. Si editas un atributo, calcula qué pieza cambia; si borras un bloque de configuración, sabe qué recurso debe eliminar. Practicar primero con el recurso integrado `terraform_data` y el proveedor `hashicorp/local` te permite dominar el ciclo completo (`init`, `plan`, `apply`, `state`, `output`) en segundos y sin depender de cuentas en la nube ni generar costes.

**Cómo:** Declara el bloque `terraform { required_providers { ... } }` indicando el proveedor que necesitas. Usa `terraform_data` para modelar datos o etiquetas de versión gestionadas directamente en el estado, `local_file` para materializar un archivo en disco y `output` para exponer valores útiles tras aplicar. Ejecuta primero `tofu init -input=false` para preparar los complementos locales. Revisa después `tofu plan` para anticipar cada acción y termina con `tofu apply -auto-approve -input=false` una vez confirmado el plan.

**Errores típicos:** Olvidar `tofu init` en una carpeta nueva impide ejecutar cualquier plan o consulta de estado. Editar `terraform.tfstate` a mano en vez de cambiar los archivos `.tf` corrompe el mapa entre el código y los recursos reales. Además, escribir rutas relativas sin `${path.module}` puede crear archivos en lugares inesperados si ejecutas `tofu` desde otro directorio.

**Cómo comprobarlo:** Ejecuta `tofu state list` para confirmar las direcciones exactas de los recursos registrados en el estado y `tofu output nombre_salida` para leer los valores expuestos. Comprueba también que el archivo físico existe en la carpeta esperada y contiene exactamente el texto declarado.

## Ejemplo: Recursos locales y estado con OpenTofu

Configuración básica sin nube con `terraform_data`, `local_file` y salida.

```hcl
terraform {
  required_providers {
    local = {
      source = "hashicorp/local"
    }
  }
}

resource "terraform_data" "release" {
  input = "v1.0"
}

resource "local_file" "manifest" {
  filename = "${path.module}/generated/release.txt"
  content  = "release=${terraform_data.release.output}\n"
}

output "release_version" {
  value = terraform_data.release.output
}
```

```sh
tofu init -input=false
tofu plan
tofu apply -auto-approve -input=false
tofu state list
tofu output release_version
```

# Módulos locales y bucles for_each en OpenTofu

**Qué es:** Un módulo en OpenTofu es una carpeta con archivos `.tf` que encapsula un conjunto reutilizable de recursos detrás de variables de entrada y salidas explícitas. El metaargumento `for_each` instancia un mismo bloque o módulo una vez por cada elemento de un conjunto o mapa.

**Por qué:** Copiar y pegar el mismo bloque de recurso para cada servicio o entorno provoca divergencias inmediatas en cuanto cambia una regla común. Los módulos centralizan la plantilla en un único lugar mantenido con cuidado, mientras que `for_each` genera instancias identificadas por nombre estable (`module.svc["api"]`, `module.svc["worker"]`) en lugar de por una posición numérica frágil.

**Cómo:** Crea una subcarpeta como `modules/service_cfg/main.tf` con bloques `variable` para el nombre del servicio y la ruta de salida, más el recurso `local_file` encargado de escribir cada archivo. Desde el `main.tf` raíz llama a `module "svc"` indicando `source = "./modules/service_cfg"` y `for_each = toset(["api", "worker"])`. Usa `each.value` para pasar el identificador actual y expón `output "services"` con `sort(keys(module.svc))` para listar de forma determinista las instancias creadas.

**Errores típicos:** Crea el módulo ~/study-lab/automation/tofu-modules/modules/service_cfg/main.tf que reciba service_name y escriba out/<service_name>.conf con service=<service_name>. Pasa out_dir desde la raíz del proyecto, no desde el directorio del módulo. Las claves de module.svc proceden de for_each. Una salida del módulo permite consultar el nombre de cada servicio.

**Cómo comprobarlo:** Después de `tofu init` y `tofu apply`, lanza `tofu state list` y verifica que aparecen ambas claves (`module.svc["api"]` y `module.svc["worker"]`). Revisa también `tofu output services` y el contenido de cada archivo generado dentro de `out/`. Si ejecutas `tofu plan` de nuevo, debe indicar que no hay cambios pendientes. Si necesitas añadir un tercer servicio en el futuro, basta incluirlo en el conjunto de `for_each` y observar en el plan que únicamente se crea esa nueva instancia mientras `api` y `worker` quedan intactas.

## Ejemplo: Módulos locales y bucles for_each en OpenTofu

Instanciación múltiple de un módulo local mediante `toset` y `for_each`.

```sh
mkdir -p ~/study-lab/automation/tofu-modules/modules/service_cfg
cat <<'EOF' > ~/study-lab/automation/tofu-modules/modules/service_cfg/main.tf
variable "service_name" {
  type = string
}

variable "out_dir" {
  type = string
}

resource "local_file" "cfg" {
  filename = "${var.out_dir}/${var.service_name}.conf"
  content  = "service=${var.service_name}\n"
}

output "service_name" {
  value = var.service_name
}
EOF
cat <<'EOF' > ~/study-lab/automation/tofu-modules/main.tf
terraform {
  required_providers {
    local = {
      source = "hashicorp/local"
    }
  }
}

module "svc" {
  source       = "./modules/service_cfg"
  for_each     = toset(["api", "worker"])
  service_name = each.value
  out_dir      = "${path.module}/out"
}

output "services" {
  value = sort(keys(module.svc))
}
EOF
cd ~/study-lab/automation/tofu-modules
tofu init -input=false
tofu apply -auto-approve -input=false
tofu output services
```

# Corregir errores de configuración y deriva en OpenTofu

**Qué es:** Un error de configuración aparece antes de aplicar cambios (por ejemplo, al referenciar una variable inexistente o pasar un tipo incorrecto). La deriva ocurre cuando alguien altera o borra un recurso fuera de OpenTofu y el estado real deja de coincidir con el código declarado en los archivos `.tf`.

**Por qué:** Cuando un equipo aplica arreglos manuales en caliente o mezcla cambios ad hoc con infraestructura declarativa, el siguiente despliegue puede revertir cambios útiles o quedarse bloqueado a mitad de camino. Validar temprano antes de aplicar y reconciliar siempre mediante `plan` y `apply` mantiene el repositorio como única fuente de verdad.

**Cómo:** Tras ejecutar tofu init, lanza `tofu validate` dentro de la carpeta del proyecto: detecta referencias rotas, bloques mal formados y argumentos desconocidos en menos de un segundo sin tocar ningún recurso. Si señala una referencia errónea como `var.env_name_typo`, compárala con el bloque `variable` declarado en `main.tf` y corrígela directamente en el código. A continuación ejecuta `tofu plan` para ver qué diferencias existen entre el estado actual y el deseado, incluso cuando alguien borró el archivo en disco. Por último aplica el plan con `tofu apply -auto-approve -input=false` para devolver el entorno al estado declarado.

**Errores típicos:** Pasar valores por línea de comandos para tapar un error de nombre en el `.tf` solo pospone el fallo para quien tome el proyecto después. Tampoco conviene borrar el archivo `terraform.tfstate` para «empezar de cero» en un entorno real, porque OpenTofu perdería la pista de todo lo que ya creó y podría intentar duplicar recursos existentes. Igualmente arriesgado es aplicar con `-auto-approve` en producción sin leer antes el resumen completo del plan, especialmente cuando aparecen reemplazos o destrucciones inesperadas.

**Cómo comprobarlo:** Usa `tofu state show terraform_data.env_state` para inspeccionar el atributo exacto guardado en estado, revisa `tofu output active_env` y confirma con `cat out/env.conf` que el archivo en disco coincide con la variable declarada. Si después ejecutas `tofu plan` de nuevo y devuelve cero cambios pendientes, el código y el estado vuelven a estar completamente alineados.

## Ejemplo: Corregir errores de configuración y deriva en OpenTofu

Detección de una referencia rota, corrección y reconciliación del estado.

```sh
cd ~/study-lab/automation/inc-drift
tofu init -input=false
tofu validate || echo var.env_name_typo
sed -i 's/var.env_name_typo/var.env_name/' main.tf
tofu validate
tofu apply -auto-approve -input=false
echo env=test > out/env.conf
tofu plan -input=false
tofu apply -auto-approve -input=false
tofu state show terraform_data.env_state
```

# OpenTofu y Ansible juntos

**Qué es:** En flujos reales de automatización, OpenTofu y Ansible se reparten responsabilidades complementarias: OpenTofu declara la infraestructura y exporta inventario y parámetros derivados del estado; Ansible consume esos artefactos para configurar el software, archivos y servicios dentro de cada máquina.

**Por qué:** Intentar aprovisionar infraestructura compleja únicamente con playbooks obliga a reinventar el control de estado y el cálculo previo de planes. Al revés, gestionar plantillas, permisos y servicios internos dentro de HCL resulta incómodo y difícil de leer. Encadenar ambas herramientas aprovecha lo mejor de cada una: estado reproducible en un lado y configuración idempotente en el otro. De este modo puedes cambiar la versión de una aplicación o añadir un host en un único archivo declarativo y dejar que ambos pasos actualicen todo el entorno de manera ordenada.

**Cómo:** Separa el proyecto en carpetas claras: `infra/` contiene OpenTofu, `generated/` guarda los artefactos producidos automáticamente (`inventory.ini` y `vars.yml`), `playbooks/` contiene el playbook de Ansible y `deployed/` recoge el resultado final. OpenTofu declara `terraform_data.stack` con la versión objetivo (`portal-v2`), escribe el inventario y las variables mediante `local_file`, y expone `output "stack_release"`. Después Ansible ejecuta `configure.yml` usando ese inventario generado, carga `vars.yml` con `vars_files` y materializa `deployed/release.conf` con permisos `0640`.

**Errores típicos:** Escribir rutas relativas dependientes del directorio actual del terminal provoca fallos al lanzar el playbook desde `infra/` o desde la carpeta superior. Apoyarte en `${path.module}` dentro de OpenTofu y en `{{ playbook_dir }}` dentro de Ansible hace que ambos lados funcionen desde cualquier sitio. Evita también editar a mano los archivos dentro de `generated/`, ya que la siguiente pasada de `tofu apply` los sobrescribirá automáticamente. Por último, recuerda ejecutar siempre `tofu apply` antes de `ansible-playbook` cuando cambies una variable compartida para que el inventario y `vars.yml` reflejen el nuevo estado.

**Cómo comprobarlo:** Revisa primero las salidas de OpenTofu (`state list` y `output stack_release`), confirma que existen `generated/inventory.ini` y `deployed/release.conf`, y comprueba tanto contenido (`release=portal-v2`, `port=8093`) como permisos (`640`) en el archivo final. Una segunda pasada completa de `tofu plan` y `ansible-playbook` debe terminar sin cambios pendientes en ninguna de las dos herramientas.

## Ejemplo: OpenTofu y Ansible juntos

Estructura del proyecto combinado y secuencia completa de ejecución.

```sh
mkdir -p ~/study-lab/automation/project/{infra,playbooks}
cat <<'EOF' > ~/study-lab/automation/project/infra/main.tf
terraform {
  required_providers {
    local = {
      source = "hashicorp/local"
    }
  }
}

resource "terraform_data" "stack" {
  input = "portal-v2"
}

resource "local_file" "inventory" {
  filename = "${path.module}/../generated/inventory.ini"
  content  = "[local]\nlocalhost ansible_connection=local ansible_python_interpreter=/usr/bin/python3\n"
}

resource "local_file" "vars" {
  filename = "${path.module}/../generated/vars.yml"
  content  = "release: ${terraform_data.stack.output}\nservice_port: 8093\n"
}

output "stack_release" {
  value = terraform_data.stack.output
}
EOF
cd ~/study-lab/automation/project/infra
tofu init -input=false
tofu apply -auto-approve -input=false
cat <<'EOF' > ~/study-lab/automation/project/playbooks/configure.yml
---
- name: Configure release output
  hosts: local
  gather_facts: false
  vars_files:
    - "{{ playbook_dir }}/../generated/vars.yml"
  tasks:
    - name: Create deployed folder
      ansible.builtin.file:
        path: "{{ playbook_dir }}/../deployed"
        state: directory
        mode: "0755"
    - name: Write release configuration
      ansible.builtin.copy:
        dest: "{{ playbook_dir }}/../deployed/release.conf"
        content: "release={{ release }}\nport={{ service_port }}\n"
        mode: "0640"
EOF
ansible-playbook -i ~/study-lab/automation/project/generated/inventory.ini ~/study-lab/automation/project/playbooks/configure.yml
```
