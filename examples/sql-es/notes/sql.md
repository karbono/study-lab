# Tablas y filas

Una tabla guarda filas con las mismas columnas. Cada columna tiene un nombre y un tipo. En estos ejercicios el esquema se llama study_lab y ya existe cuando empiezas: la preparación lo crea en la base postgres. No hace falta crear la base ni el esquema. Tú añades o corriges filas. Una fila es un hecho: un día, un cliente y unos euros, por ejemplo. Si el hecho no está, ninguna consulta posterior puede inventarlo.

INSERT añade filas. Nombra las columnas y pasa los valores en el mismo orden. Las fechas van entre comillas y en forma año-mes-día, que ordena bien y no depende del idioma de la sesión. El texto también va entre comillas simples. Un número va sin comillas. Si te saltas una columna que admite nulo, esa celda queda vacía. Aquí las columnas importan todas, así que nómbralas.

La preparación ya ha dejado algunas ventas. Tu trabajo en el primer ejercicio es añadir la que falta, no volver a crear la tabla. Crear otra tabla con el mismo nombre chocaría con la que ya está. INSERT suma. Si lo lanzas dos veces, tendrás dos filas iguales y la comprobación, que espera una sola nora, fallará. Mira antes cuántas hay.

La conexión de la máquina de prácticas es la del administrador local: sudo -u postgres psql -d postgres. -v ON_ERROR_STOP=1 hace que un fallo pare el lote en lugar de seguir con las órdenes siguientes, que ya no tendrían sentido. Un here-doc con comillas evita que el shell toque los signos de la consulta.

## Cómo se hace

La tabla ventas tiene dia, cliente y euros. Falta nora, el día 2026-03-04, con 9 euros.

```sql
insert into study_lab.ventas (dia, cliente, euros)
values ('2026-03-04', 'nora', 9);
```

## Errores típicos

Poner la fecha en otro orden y que el tipo date la rechace. Olvidar las comillas del texto. Insertar en public.ventas porque no escribiste el esquema: esa tabla no es la de la práctica. Ejecutar el INSERT dos veces. Usar comillas dobles para el texto: en PostgreSQL las dobles citan un identificador, no una cadena.

## Cómo comprobarlo

select euros from study_lab.ventas where cliente = 'nora'; tiene que devolver una fila y el número 9. Si no devuelve nada, el INSERT no llegó a study_lab.ventas. Si devuelve dos filas, lo lanzaste dos veces: borra una con un DELETE que filtre también por el día, y vuelve a contar.

# Filtrar con WHERE

WHERE se queda con las filas que cumplen una condición y tira el resto de esa consulta, no de la tabla. La tabla sigue igual. Eso importa: filtrar no es borrar. Si quieres guardar el filtro, inserta el resultado en otra tabla que la preparación ha dejado vacía. Así la comprobación lee esa tabla y no tiene que adivinar qué consulta escribiste.

La comparación de números es la de siempre: mayor, menor, igual. Los textos se comparan con cuidado: 'Ana' y 'ana' son distintos. Los datos de la práctica van en minúsculas. No los conviertas a otro caso si el enunciado no lo pide. Una condición compuesta usa AND u OR. AND exige las dos cosas. OR exige una. Los paréntesis evitan que mezcles un cliente y un importe con un orden raro.

Copiar filas con INSERT ... SELECT es el puente entre consultar y guardar. La SELECT elige columnas y filas. El INSERT dice dónde caen. Las columnas de destino y las de la SELECT tienen que ser el mismo número y tipos compatibles. Un entero cabe en una columna entera. Un texto no.

Cuenta después de copiar. count(*) devuelve un solo número, el de filas, no el de valores distintos. Si esperas dos ventas por encima de 10 y count dice 5, el filtro no se aplicó o la tabla de destino ya tenía restos. La preparación la deja vacía, pero un segundo intento no. Vacía el destino antes de repetir, o el conteo suma lo viejo y lo nuevo.

## Cómo se hace

Copia a study_lab.altas las ventas cuyo importe es mayor que 10. El 10 no entra. nora, con 9, tampoco. La venta de Eva es de 10.

```sql
insert into study_lab.altas (dia, cliente, euros)
select dia, cliente, euros
from study_lab.ventas
where euros > 10;
```

## Errores típicos

Usar >= y colar una venta de exactamente 10. Filtrar en un SELECT que miras en pantalla y olvidarte del INSERT: la tabla altas sigue vacía y la prueba no ve tu consulta. Copiar todas las columnas en otro orden, de modo que el día cae en la columna del cliente. Volver a lanzar el INSERT sin vaciar altas.

## Cómo comprobarlo

select count(*) from study_lab.altas; tiene que valer 2. select cliente from study_lab.altas where dia = '2026-03-02'; tiene que devolver ana, que ese día vendió 18. Si el conteo es 3, entró la venta de 9 o la de un límite que no era mayor que 10.

# Orden y límite

ORDER BY ordena la respuesta, no la tabla guardada. Sin ORDER BY, PostgreSQL puede devolver las filas en cualquier orden. Para quedarte con la venta mayor, ordena por euros de mayor a menor y corta con LIMIT 1. Si dos ventas empatan, el empate se deshace con una segunda clave. Aquí se pide el cliente en orden alfabético cuando el importe coincide, así que la orden es euros desc, cliente asc. En los datos de la prueba el máximo es único: ana con 18. Aun así deja la segunda clave escrita. El día en que haya un empate, el resultado no dependerá del azar.

LIMIT sin ORDER BY corta una fila cualquiera. Es el error de quien prueba en una tabla pequeña, ve la fila que esperaba y cree que está garantizada. La comprobación lee la tabla destino, no tu pantalla. Si metes la fila equivocada, el número no coincide aunque tu SELECT suelta se viera bien en otro orden.

DESC se escribe en la columna a la que se aplica. Si lo pones solo al final, afecta a la última clave. euros desc, cliente asc pone el importe grande primero y, a igualdad, el nombre que va antes en el alfabeto. ASC se puede omitir porque es el defecto, pero escrito se lee mejor.

La tabla primero está vacía y espera cliente y euros. No hace falta copiar el día. Menos columnas, menos sitios donde equivocar el orden.

## Cómo se hace

Guarda en study_lab.primero la venta de mayor importe.

```sql
insert into study_lab.primero (cliente, euros)
select cliente, euros
from study_lab.ventas
order by euros desc, cliente asc
limit 1;
```

## Errores típicos

Ordenar al revés y guardar la venta de 8. Olvidar LIMIT y copiar todas las filas: la comprobación que espera un solo cliente deja de ser un único valor. Ordenar por el texto del cliente y creer que el mayor importe va el primero. Insertar el 18 a mano, sin leer la tabla: el día que cambien los datos, el ejercicio ya no enseña a ordenar.

## Cómo comprobarlo

select cliente, euros from study_lab.primero; tiene que mostrar ana y 18, una sola fila. Si está luis, ordenaste al revés o limitaste antes de ordenar. Si hay varias filas, faltó el límite.

# Sumas y cuentas

Una función de agregación aplasta varias filas en un valor. sum suma. count cuenta. avg hace la media. min y max eligen un extremo. Sin GROUP BY, la agregación se aplica a todas las filas que pasaron el WHERE. Con GROUP BY, se aplica una vez por cada valor distinto de las columnas agrupadas. Cada cliente tiene su total. Cada grupo produce una fila.

La regla de oro: si una columna está en la SELECT y no está dentro de una agregación, tiene que estar en el GROUP BY. cliente, sum(euros) se agrupa por cliente. Si olvidas el grupo, PostgreSQL rechaza la consulta. No es un capricho: sin grupo no sabría qué cliente escribir al lado de una suma de todos.

WHERE filtra filas antes de agrupar. HAVING filtra grupos después. Si quisieras solo clientes con más de 20 euros en total, el HAVING iría sobre sum(euros). En este ejercicio se piden todos los clientes, así que no hay HAVING. Meter la condición del total en el WHERE no funciona: WHERE no puede ver la suma, porque la suma aún no existe.

La tabla totales espera cliente y total. El alias de la suma puede llamarse total para que el INSERT por columnas sea obvio. El alias no crea la columna de destino: la columna ya existe. El alias solo nombra la expresión en la SELECT.

Los importes de la práctica son enteros. sum de enteros es un entero. ana tiene 12 y 18, así que su total es 30. luis tiene 8. nora tiene 9. Tres clientes, tres filas.

## Cómo se hace

Llena study_lab.totales con una fila por cliente.

```sql
insert into study_lab.totales (cliente, total)
select cliente, sum(euros)
from study_lab.ventas
group by cliente;
```

## Errores típicos

Agrupar por día y obtener varios totales por cliente. Sumar en la calculadora y hacer tres INSERT a mano: funciona hoy y no enseña el grupo. Olvidar a un cliente porque un WHERE se quedó de un intento anterior. Contar filas con sum en lugar de count y obtener el importe donde se pedía un número de ventas.

## Cómo comprobarlo

select total from study_lab.totales where cliente = 'ana'; vale 30. select count(*) from study_lab.totales; vale 3. Si ana vale 12, solo entró una de sus ventas. Si el conteo es 1, no agrupaste y la suma es la de toda la tabla, o el INSERT no se repitió por grupo.

# Unir dos tablas

Una tabla de clientes dice en qué ciudad vive cada uno. Una tabla de ventas dice cuánto compró cada uno. Ninguna de las dos, sola, responde cuánto se vendió en madrid. Hace falta unirlas por la columna que significa lo mismo en las dos: el nombre del cliente. En clientes se llama nombre. En ventas se llama cliente. El JOIN no adivina ese emparejamiento: lo escribes en el ON.

Un INNER JOIN se queda con las parejas que coinciden. Un cliente sin ventas desaparece. Una venta cuyo cliente no está en la otra tabla también. En la práctica todos los nombres coinciden, así que no pierdes filas. Aun así mira los nombres: un espacio o una mayúscula distinta parte la unión y esa persona suma cero sin avisar.

Después de unir, cada venta va acompañada de la ciudad. Si ana tiene dos ventas, su ciudad aparece dos veces, una por venta. Eso es lo correcto antes de sumar. Agrupas por ciudad, o por cliente y ciudad si quieres una fila por persona. Sumar sin agrupar devolvería un solo número para todo el cruce.

La tabla por_ciudad espera ciudad y total. madrid junta las ventas de ana y de nora. sevilla junta las de luis. El ejercicio pide las dos, así que no filtres la ciudad en el WHERE. Si lo haces, la otra fila no estará y una de las comprobaciones fallará.

## Cómo se hace

Ana vive en madrid y tiene 12 y 18. Nora vive en madrid y tiene 7. Luis vive en sevilla y tiene 8.

```sql
insert into study_lab.por_ciudad (ciudad, total)
select c.ciudad, sum(v.euros)
from study_lab.clientes as c
join study_lab.ventas as v on v.cliente = c.nombre
group by c.ciudad;
```

## Errores típicos

Unir por una condición que siempre es verdadera, como 1 = 1, y multiplicar filas. Sumar las ventas antes de unir y perder la ciudad. Escribir el nombre de la columna igual en las dos tablas cuando no se llaman igual: nombre y cliente no coinciden por arte. Filtrar madrid y dejar sevilla fuera.

## Cómo comprobarlo

select total from study_lab.por_ciudad where ciudad = 'madrid'; vale 37. La de sevilla vale 8. Si madrid vale 30, faltó nora: la unión no la encontró o el WHERE la quitó. Si hay una sola fila, agrupaste de menos o filtraste de más.

# Filas que sobran

Borrar es definitivo en la tabla. DELETE sin WHERE vacía la tabla entera. Por eso el WHERE se escribe antes de lanzar, y se prueba con un SELECT que usa el mismo filtro. Si el SELECT devuelve las filas que quieres quitar, el DELETE con ese WHERE quita esas. Si devuelve de más, paras.

Este incidente tiene dos problemas distintos. Hay un importe negativo, que no es una venta: es un dato roto. Y hay dos filas idénticas de ana con 20 euros, cuando la venta fue una. Hay que quitar el negativo y una sola de las dos filas de ana. Si quitas las dos, ana desaparece y la suma baja de más.

Dos filas idénticas no se distinguen por sus columnas. PostgreSQL sí las distingue por ctid, la dirección física de la fila en la página. Sirve para este arreglo puntual. No la uses como clave de una aplicación: cambia cuando la tabla se reescribe. Aquí es la herramienta corta para borrar una de dos gemelas. LIMIT 1 dentro de la subconsulta se queda con una.

El orden de los dos DELETE importa poco si cada uno filtra bien. Primero una gemela, después todo importe negativo. Al revés también deja la suma correcta, porque la gemela no es negativa. La suma que tiene que quedar es 35: una ana de 20 y luis de 15. El conteo es 2.

## Cómo se hace

Quita una fila repetida de ana y todas las que tienen euros negativos.

```sql
delete from study_lab.cargos
where ctid = (
  select ctid from study_lab.cargos
  where cliente = 'ana' and euros = 20
    and (select count(*) from study_lab.cargos where cliente = 'ana' and euros = 20) > 1
  limit 1
);
delete from study_lab.cargos where euros < 0;
```

## Errores típicos

DELETE sin WHERE. Borrar las dos filas de ana porque el WHERE no limita a una. Borrar a luis por confundir el importe. Actualizar el negativo a cero en lugar de quitarlo: la fila sigue y el conteo no cuadra. Usar la suma como única pista y cambiar números a mano hasta que dé 35, dejando un cliente que no tocaba.

## Cómo comprobarlo

select sum(euros) from study_lab.cargos; vale 35. select count(*) from study_lab.cargos; vale 2. Si la suma es 15, borraste las dos ana. Si es 55, no borraste ninguna gemela y solo quitaste el negativo. Si no borraste nada, la suma es 50.

# El valor nulo

NULL no es cero, ni una cadena vacía, ni la palabra null entre comillas. Es la marca de que el dato no está. Cualquier comparación con = NULL da un resultado desconocido, no verdadero. Por eso WHERE estado = NULL no encuentra filas. La forma que sí funciona es WHERE estado IS NULL. IS NOT NULL es la contraria.

En este ejercicio el estado duda de luis no es un estado real: es una duda, y hay que dejar la celda vacía. ana sigue en listo. Un UPDATE cambia columnas de las filas que cumplen el WHERE. Sin WHERE, pondrías NULL en toda la tabla y ana dejaría de estar listo. El WHERE por cliente evita eso. Como los nombres no se repiten, una fila cambia.

Puedes asignar NULL con SET estado = NULL. No hace falta una función. Después, count de las filas con estado nulo tiene que ser 1, y count de las que siguen en listo tiene que ser 1. Esas dos lecturas juntos pillan el fallo de haber vaciado a todo el mundo.

NULL se salta en sum: una suma ignora los nulos y, si todas las celdas son nulas, devuelve NULL y no cero. Por eso un total que "sale vacío" a veces es un dato ausente y no un cero. coalesce(estado, 'sin estado') sustituye el nulo solo en la consulta, sin guardar nada. Aquí no hace falta: la comprobación mira el nulo, no un texto de reemplazo.

## Cómo se hace

Deja el estado de luis en nulo.

```sql
update study_lab.pedidos
set estado = null
where cliente = 'luis';
```

## Errores típicos

Escribir SET estado = 'NULL' y guardar la palabra, que no es un nulo. Filtrar con = NULL y creer que el UPDATE no era necesario porque "no se ve". Quitar el WHERE. Borrar la fila en lugar de vaciar la columna: el conteo de nulos sigue en cero porque la fila ya no está.

## Cómo comprobarlo

select count(*) from study_lab.pedidos where estado is null; vale 1. select count(*) from study_lab.pedidos where estado = 'listo'; vale 1. Si el primer conteo es 0, el estado de luis es un texto o no llegaste a actualizar. Si el segundo es 0, también vaciaste a ana.

# Datos mal medidos

Un dato puede estar en la tabla y seguir estando mal. Aquí el identificador 4 guardó el importe en céntimos: 1800 donde tenía que haber 18 euros. Las otras filas ya están en euros. Corregir es un UPDATE de esa fila, dividiendo entre 100. En una columna entera, la división entera de 1800 entre 100 es 18. No redondea hacia arriba. Con estos números no hay resto, así que entero y decimal coinciden. Si algún día el resto no fuera cero, tendrías que decidir el redondeo antes de dividir.

El WHERE por id es más seguro que el WHERE por el importe 1800. El id señala una fila. El importe podría repetirse. Aquí no se repite, pero el hábito bueno es filtrar por la clave. No actualices todas las filas "por si alguna está en céntimos": ana y luis ya están en euros y pasarían a valer 0.

Después de corregir, la suma de la tabla es la prueba global: 10 de ana, 12 de luis y 18 de nora suman 40. Una suma de 1822 dice que el 1800 sigue ahí. Una suma de 22 dice que dividiste de más o borraste una fila. Lee la fila 4 suelta, no solo la suma. Las dos miradas cazan errores distintos.

No hace falta recrear la tabla. UPDATE cambia la celda y deja el resto quieto. Un DELETE seguido de un INSERT con el número bueno también dejaría la suma bien, pero cambia la identidad de la fila y es más fácil equivocar el resto de columnas. Prefiere el UPDATE.

## Cómo se hace

Pasa la fila 4 de céntimos a euros.

```sql
update study_lab.precios
set euros = euros / 100
where id = 4;
```

## Errores típicos

Dividir todas las filas. Multiplicar en lugar de dividir. Filtrar por el nombre y acertar esta vez por casualidad. Sustituir 1800 por 18 escrito a mano sin la división: el resultado coincide y no sabrías repetirlo si el céntimo fuera otro. Olvidar que una segunda ejecución vuelve a dividir: 18 pasaría a 0. No lances el UPDATE dos veces.

## Cómo comprobarlo

select euros from study_lab.precios where id = 4; vale 18. select sum(euros) from study_lab.precios; vale 40. Si la fila 4 vale 1800, no actualizaste. Si vale 0, dividiste dos veces. Si dividiste toda la tabla una vez, la fila 4 vale 18, las demás quedan a cero y la suma es 18.

# Informe de clientes

El informe junta lo que ya practicaste: unir clientes y ventas, agrupar, y quedarte solo con los grupos que cumplen una regla. La regla de este proyecto es una fila por cliente de madrid cuyo total sea mayor que 20. ana tiene 12 y 18, vive en madrid y suma 30: entra. nora vive en madrid y suma 15: no entra. luis suma 8 y vive en sevilla: no entra por las dos razones. Tiene que quedar una fila.

HAVING es el filtro de los grupos. La ciudad y la suma ya existen cuando HAVING se evalúa, porque el GROUP BY ya pasó. Puedes escribir having c.ciudad = 'madrid' and sum(v.euros) > 20. Poner la ciudad en el WHERE también es válido, porque la ciudad está en la fila antes de agrupar, y dejar el total para el HAVING. Las dos formas dan el mismo resultado si no te equivocas de fase. No pongas sum en el WHERE: PostgreSQL lo rechaza.

La tabla informe espera cliente, ciudad y total. El INSERT nombra las columnas de destino y la SELECT debe producir los valores en ese mismo orden. PostgreSQL los asigna por posición. Un alias total aclara la suma, pero no cambia dónde se guarda.

Trabaja por pasos cuando dudes. Primero un SELECT suelto del cruce, sin INSERT, y mira las filas. Luego añade el GROUP BY y mira los totales. Luego el HAVING y mira que solo quede ana. Cuando esa lectura sea la buena, conviértela en INSERT. Si el INSERT se lanza dos veces, vacía informe y repite. Una fila duplicada de ana hace fallar el conteo aunque el total de cada una sea 30.

## Cómo se hace

Llena study_lab.informe con los clientes de madrid que superan 20 euros.

```sql
insert into study_lab.informe (cliente, ciudad, total)
select c.nombre, c.ciudad, sum(v.euros)
from study_lab.clientes as c
join study_lab.ventas as v on v.cliente = c.nombre
group by c.nombre, c.ciudad
having c.ciudad = 'madrid' and sum(v.euros) > 20;
```

## Errores típicos

Incluir a nora porque miraste la ciudad y no el total. Incluir a luis porque miraste el total de otra persona. Agrupar solo por ciudad y obtener una fila madrid con 45, que no cabe en una columna de cliente. Olvidar el JOIN y no poder ver la ciudad. Insertar dos veces.

## Cómo comprobarlo

select total from study_lab.informe where cliente = 'ana'; vale 30. select count(*) from study_lab.informe; vale 1. Si el conteo es 2, entró nora o duplicaste a ana. Si es 0, el HAVING está al revés o la unión no encontró los nombres. Si el total de ana es 12, no sumaste sus dos ventas.
