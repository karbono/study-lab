# Vecinos OSPF con FRRouting

OSPF elige un vecino y, cuando las bases de datos de enlaces coinciden, el estado pasa a Full. Si se queda en Init, el saludo solo llega en un sentido. 2-Way puede ser normal: en una red con varios routers, los que no son DR ni BDR se quedan así entre ellos. Es un problema cuando no pasa de ahí el vecino que debería llegar a Full.

## Ejemplo

Comprueba en qué estado está cada vecino del proceso.

```
R1#show ip ospf neighbor
```

# Resumen BGP con FRRouting

El resumen de BGP cabe en una pantalla: identifica al router, lista los vecinos y dice cuántos prefijos ha recibido cada uno. Sirve para ver si una sesión está establecida sin volcar toda la tabla.

## Ejemplo

Pide el resumen de las sesiones BGP del router.

```
R1#show ip bgp summary
BGP router identifier 192.0.2.1, local AS number 65001
```

# Rutas guardadas en PostgreSQL

La práctica guarda las rutas en el espacio study_lab, nunca en el esquema público. Cada fila tiene un destino, un siguiente salto y un booleano que dice si esa ruta está en uso.

## Ejemplo

Lee el destino de las rutas que siguen activas.

```
postgres=# select destino from study_lab.rutas where activa
```

# Avisos de red en PostgreSQL

Los avisos llevan un nivel entero. Los de nivel 1 son ruido de la práctica. Lo que hay que contar son los que quedan por encima.

## Ejemplo

Cuenta los avisos cuyo nivel supera uno.

```
postgres=# select count(*) from study_lab.avisos where nivel > 1
```

# Estado de un FortiGate

El estado del sistema dice la versión y el número de serie sin cambiar ninguna política. Con una cuenta de solo lectura basta.

## Ejemplo

Pide el estado del sistema del cortafuegos.

```
FGT #get system status
```

# VLANs de un switch Cisco

El resumen de VLAN lista el número, el nombre y si está activa. La VLAN default sale en la primera línea de una configuración de laboratorio que no la ha borrado.

## Ejemplo

Mira el resumen de VLAN del switch.

```
SW1#show vlan brief
```
