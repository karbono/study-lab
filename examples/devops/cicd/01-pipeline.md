# Pipeline de integración y despliegue

Un pipeline repite los mismos pasos en cada cambio: probar, construir y desplegar. Si las pruebas fallan se detiene, así un error no llega a producción. Que el pipeline termine en verde solo demuestra que sus pasos no fallaron, no que la web responda.

## Ejemplo de pipeline

```yaml
on: push
jobs:
  entrega:
    runs-on: ubuntu-latest
    steps:
      - run: python -m unittest
      - run: docker build -t tienda:v2 .
      - run: ./deploy.sh v2
```

# Despliegue con vuelta atrás

Un despliegue seguro conserva la versión anterior hasta comprobar la nueva. Después de activar la versión se hace una petición real. Si no responde bien se vuelve a la anterior automáticamente. A esa petición se la llama smoke test.

## Ejemplo de despliegue con vuelta atrás

```sh
docker-compose pull
docker-compose up -d
curl -fsS localhost:8088 || ./rollback.sh
```

# Imagen y contenedor

Una imagen es una plantilla inmutable con la aplicación y sus dependencias. Etiquetar cada imagen con el commit permite saber qué código está en marcha.

## Ejemplo de imagen y contenedor

```sh
docker build -t tienda:v1 .
docker run -d --name tienda -p 8088:8081 tienda:v1
```
