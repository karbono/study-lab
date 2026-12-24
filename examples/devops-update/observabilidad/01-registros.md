# Servicio con systemd

Un servicio es un proceso que el sistema arranca, vigila y registra. Con Podman puedes describir un contenedor como unidad y systemd lo gestiona igual que cualquier otro servicio.

## Ejemplo de servicio con systemd

Un fichero Quadlet convierte el contenedor en un servicio del sistema.

```ini
[Container]
Image=localhost/tienda:v1
PublishPort=8088:8081

[Install]
WantedBy=default.target
```

# Registros y métricas

Los registros cuentan qué pasó y las métricas cuánto y cada cuánto. Escribir en la salida estándar permite que systemd o Docker recojan los registros sin configurar ficheros. Una alerta útil avisa de lo que nota el usuario, por ejemplo respuestas 5xx.

## Ejemplo de registros y métricas

```sh
journalctl -u tienda --since "10 min ago"
docker logs --since 10m tienda
```

## Ejercicio de registros y métricas

Localiza en los registros la primera respuesta 502 y anota la hora.

Solución: journalctl -u tienda --grep 502 | head -1
