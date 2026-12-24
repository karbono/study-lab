# Permisos de ficheros

Los permisos separan qué puede hacer el propietario, el grupo y el resto. Cada cifra suma lectura 4, escritura 2 y ejecución 1. Con chmod 640 el propietario puede leer y escribir, el grupo puede leer y los demás no tienen acceso. Así el servicio lee su configuración sin poder modificarla, porque pertenece al grupo y no es el dueño.

## Ejemplo de permisos

Protege la configuración de la tienda para que solo la edite su dueño.

```sh
chmod 640 tienda.conf
stat -c '%a %U %G' tienda.conf
```

## Ejercicio de permisos

Deja tienda.conf editable por su propietario, legible por el grupo y cerrada para el resto.

Pista: suma 4, 2 y 1 por separado para cada columna.

Solución: chmod 640 tienda.conf

# Servicio con systemd

Un servicio es un proceso que el sistema arranca, vigila y registra. Una unidad de systemd describe qué usuario lo ejecuta, qué orden lanza y qué hacer si falla. Usar un usuario propio limita el daño porque el proceso no actúa como root. Activar la unidad la arranca también tras reiniciar.

## Ejemplo de servicio con systemd

La tienda web se ejecuta con su propio usuario y se reinicia si falla.

```ini
[Unit]
Description=Tienda web
After=network-online.target

[Service]
User=tienda
ExecStart=/usr/bin/python3 /usr/lib/tienda/app.py
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

```sh
systemctl enable --now tienda
systemctl status tienda
journalctl -u tienda -n 20
```

# Puertos y dirección de escucha

Un proceso escucha en una dirección y un puerto. Si escucha en 127.0.0.1 solo acepta conexiones de su propia máquina. Si escucha en 0.0.0.0 acepta conexiones por cualquier interfaz. Comprueba la dirección con ss antes de culpar a la red.

## Ejemplo de dirección de escucha

```sh
ss -ltn
curl -I localhost:8081
```
