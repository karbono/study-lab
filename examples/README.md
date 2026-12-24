# Ejemplos / Examples

## Linux con las manos · Linux, hands on

**ES** · Un curso pequeño y original: 9 capítulos y 9 ejercicios que la app prepara y corrige en una [máquina de prácticas](../README.es.md#practica-en-máquinas-de-verdad). Entra en **Crear curso**, elige **Ejemplo · linux-es**, sigue los pasos y publica. Siete funcionan en la máquina que trae Study Lab. Los de servicios y discos piden una máquina virtual.

**EN** · A small original course: 9 chapters and 9 exercises that the app prepares and corrects on a [practice machine](../README.md#practise-on-real-machines). Open **Create course**, choose **Example · linux-en**, follow the steps and publish. Seven work on the machine that comes with Study Lab. Services and disks ask for a virtual machine.

`setup` leaves the starting point and `checks` says how it must end. Copy `linux-en/course.json` to write your own.

## Fuentes que se contradicen / Sources that disagree

Material inventado sobre Linux, Docker y CI/CD. No contiene cursos reales ni datos privados.
Synthetic material. No real courses or private data.

### Probarlo en cinco pasos

No hay que copiar nada: la app trae las dos carpetas como **Ejemplo · devops** y **Ejemplo · devops-update**.

1. **+ Crear curso**, carpeta **Ejemplo · devops**, **Siguiente**. Pon `devops` como nombre corto, responde y pulsa **Analizar el material**. Lee el informe y sigue. Tres fuentes quedan en siete capítulos. La app no deja publicar todavía: dos fuentes se contradicen sobre `chmod 640` y a un objetivo le falta práctica.
2. En **Mejorar la redacción con IA**, pulsa **Usar la respuesta incluida con el material**. Es una respuesta de ejemplo ya escrita (`examples/devops/proposal.json`). Resuelve la contradicción, lee cada texto y apruébalo. Publica.
3. Abre un capítulo y recorre Teoría, Ejemplos, Práctica y Fuentes.
4. Practica sin Docker ni root en una máquina Linux con Python, `curl` y `ss`:

   ```sh
   python3 examples/sandbox/lab.py init        # tienda rota a propósito: devuelve 502
   python3 examples/sandbox/lab.py restart     # después de corregir ~/study-lab/tienda/app.conf
   python3 examples/sandbox/lab.py deploy v2   # proyecto: despliegue correcto
   python3 examples/sandbox/lab.py deploy v3   # versión rota: vuelve sola a v2
   python3 examples/sandbox/lab.py stop
   ```

   En **Entorno de prácticas** elige SSH, con un alias `study-…` y el hostname de esa máquina. En **Labs** abre INC-502, copia el comprobador, ejecútalo allí y pega la salida.
5. **+ Añadir material**, carpeta **Ejemplo · devops-update**. Aparece un capítulo nuevo y otro gana una alternativa. Lo que ya habías completado sigue igual.

`course.json` declara títulos, fuentes, objetivos y laboratorios. Cada comprobación es un tipo cerrado (fichero, permisos, puerto, servicio, HTTP local, contenedor). Un curso nunca puede traer comandos propios para comprobar.

### Try it

The app lists both folders as **Example · …**. Create the course from `devops`, answer the questions, read the report, use the AI answer included with the material, settle the contradiction, approve each text and publish. Set up the environment as SSH, start the sandbox, solve INC-502 and paste the checker output. Finally add `devops-update` as new material. Finished chapters stay finished.
