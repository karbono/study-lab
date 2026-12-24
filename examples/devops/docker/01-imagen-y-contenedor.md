# Imagen y contenedor

Una imagen es una plantilla inmutable con la aplicación y sus dependencias. Un contenedor es un proceso aislado que se crea a partir de esa imagen. Recrear el contenedor es normal, por eso todo lo que deba sobrevivir vive fuera de él. Fijar la versión de la imagen permite volver atrás.

## Ejemplo de imagen y contenedor

Empaqueta la tienda con un usuario sin privilegios y una comprobación de salud.

```dockerfile
FROM python:3.13-slim
RUN useradd --system tienda
COPY app.py /app/app.py
USER tienda
HEALTHCHECK CMD python -c "import urllib.request as u; u.urlopen('http://localhost:8081/')"
CMD ["python", "/app/app.py"]
```

```sh
docker build -t tienda:v1 .
docker run -d --name tienda -p 8088:8081 tienda:v1
```

# Persistencia de datos

El sistema de ficheros del contenedor desaparece al borrarlo. Un volumen guarda los datos aparte y se vuelve a montar en el contenedor nuevo. Prueba la persistencia recreando el contenedor, porque reiniciarlo no demuestra nada.

## Ejemplo de persistencia de datos

```sh
docker volume create pedidos
docker run -d --name tienda -v pedidos:/data tienda:v1
```

# Permisos de ficheros

Dentro del contenedor también se aplican permisos. Con chmod 640 el propietario puede leer y escribir, el grupo puede leer y escribir y los demás no tienen acceso.

# Dirección de escucha y puertos publicados

Publicar un puerto conecta el host con la dirección del contenedor. La aplicación debe escuchar en 0.0.0.0 dentro del contenedor, porque 127.0.0.1 es el propio contenedor y nadie llega desde fuera. El síntoma típico es un proxy que devuelve 502 aunque el proceso siga vivo.

## Incidente: 502 con el pipeline en verde

El despliegue termina en verde pero la web devuelve 502. El proceso de la aplicación sigue vivo. Encuentra la causa y corrígela sin cambiar el proxy.

Pista: compara la dirección en la que escucha la aplicación con la dirección a la que llama el proxy.

Solución: La aplicación escucha en 127.0.0.1. Cambia la dirección a 0.0.0.0, reinicia y añade una comprobación HTTP al final del despliegue.
