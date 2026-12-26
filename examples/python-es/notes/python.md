# Valores y variables

Una variable es un nombre ligado a un valor. En Python no reservas una caja de un tipo fijo: escribes precio = 12 y el nombre precio queda apuntando a ese entero. Si después escribes precio = "12", el mismo nombre pasa a apuntar a un texto. El entero anterior sigue en memoria solo mientras algo lo use. Conviene pensar en ligaduras, no en cajones, porque esa imagen explica por qué un nombre puede cambiar de tipo sin una declaración previa.

El nombre forma parte de lo que leerás dentro de una semana. precio_final dice lo que guarda. Un par de letras no dice nada. Usa minúsculas y guiones bajos, empieza por una letra y no reutilices palabras del lenguaje como if, for o class. Python distingue mayúsculas: Total y total son dos nombres. Ese despiste aparece en cuanto el programa pasa de una línea.

La entrada estándar llega como texto. input lee una línea y devuelve una cadena, aunque quien teclea haya escrito un número. Si vas a calcular, convierte con int. Si la cadena no es un número entero, la conversión aborta el programa. En el primer ejercicio la entrada es un nombre, así que no hace falta convertirla. Sí conviene quitar el salto y los espacios de los bordes con strip: un espacio final no se ve y cambia la salida.

print escribe el valor y añade un salto de línea. Dos llamadas producen dos líneas. Una sola llamada con los valores separados por coma inserta un espacio entre ellos. Aquí la salida tiene que coincidir carácter a carácter, sin contar espacios al final de la línea. No añadas una frase de cortesía: el enunciado no la pide y la prueba la contaría como un fallo.

## Cómo se hace

Guarda el nombre, mide cuántos caracteres tiene y escribe las dos cosas en dos líneas. Con la entrada Ana, la salida es Ana y después 3.

```python
import sys
nombre = sys.stdin.readline().strip()
print(nombre)
print(len(nombre))
```

## Errores típicos

Concatenar un número con un texto sin convertirlo rompe la línea: str resuelve el número, y una coma dentro de print también. Usar un nombre distinto del que creíste haber escrito falla en silencio hasta que imprimes ese nombre. Dejar la línea sin strip arrastra un espacio que la prueba no perdona. Probar a mano con otro nombre y dar el ejercicio por hecho también falla: la comprobación usa Ana.

## Cómo comprobarlo

Prepara la entrada y compara la salida. echo Ana | python3 eco.py tiene que escribir Ana, un salto, 3 y otro salto. Si el programa imprime una pregunta, esa pregunta se mezcla con la respuesta. El enunciado solo pide la respuesta. Si no coincide, vuelve a imprimir la cadena entre corchetes en una prueba tuya: así ves el espacio que el ojo se salta.

# Texto y números

Un texto y un número no se suman. "3" es un carácter. 3 es un entero. Multiplicar un texto por un entero repite el texto, así que "3" * 2 vale "33" y no 6. Esa diferencia explica muchos resultados que parecen imposibles. Antes de operar, mira el tipo o convierte con una función cuyo nombre dice lo que hace: int, float o str.

Las operaciones enteras que más vas a usar son el producto, la suma, la división entera // y el resto %. La división con una sola barra produce un número con decimales aunque los dos operandos sean enteros. Para un área o un perímetro no la necesitas. El resto sirve para saber si un número es par: si n % 2 vale 0, lo es. La precedencia hace el producto antes que la suma. Un par de paréntesis deja tu intención a la vista y no cuesta nada.

Las conversiones fallan con un mensaje claro cuando el texto no es un entero: "3.5" no cabe en int, y una línea vacía tampoco. float aceptaría el decimal, pero entonces la salida deja de ser un entero y la prueba, que espera dígitos justos, no coincide. Elige el tipo que el enunciado pide y no otro "por si acaso".

Puedes escribir un número dentro de una frase con una f-string: f"área {ancho * alto}". En estos ejercicios no hace falta, porque la salida son solo números. Reservar la frase para cuando alguien la vaya a leer evita pelearte con espacios.

## Cómo se hace

Lee dos enteros, el alto y el ancho. La primera línea de salida es el área. La segunda es el perímetro, la suma de los cuatro lados.

```python
import sys
alto = int(sys.stdin.readline())
ancho = int(sys.stdin.readline())
print(alto * ancho)
print(2 * (alto + ancho))
```

Con 3 y 4 el área es 12 y el perímetro es 14.

## Errores típicos

Olvidar int y multiplicar cadenas. Cambiar el orden de alto y ancho no cambia el área ni el perímetro, pero en otros cálculos sí cambia el resultado: lee en el orden en que llegan los datos. Usar / en lugar de un producto entero imprime 12.0 y no 12. Contar el perímetro como alto + ancho olvida que un rectángulo tiene cuatro lados.

## Cómo comprobarlo

printf '3\n4\n' | python3 rect.py tiene que escribir 12 y 14 en dos líneas. Prueba también 1 y 1: área 1, perímetro 4. Si el perímetro sale 2, te has dejado la mitad de los lados. No des el ejercicio por bueno con una sola pareja de números si la fórmula te huele rara.

# Decisiones

if elige un camino. La condición es una comparación que vale verdadero o falso. elif prueba otro caso solo si los anteriores fallaron. else recoge todo lo que no entró antes. El orden importa: la primera condición verdadera gana y el resto no se mira. Por eso el caso más específico va delante del caso general.

Una condición mal puesta en la frontera es el fallo más común. Si la regla dice "mayor que 10", el 10 no entra. Cae en el otro camino. Escribir >= cuando el enunciado dice > cambia justo ese valor y ninguno más. Prueba siempre el número de la frontera, el de justo debajo y el de justo encima. Con uno solo puedes tener el programa mal y no verlo.

Python trata algunos valores como falsos en un if sin comparación: 0, la cadena vacía, la lista vacía y None. Un if valor: con un 0 no entra, aunque 0 sea un dato válido. Compara con un número cuando la regla habla de números. No fíes la decisión a la verdad implícita hasta que sepas qué valores llegan.

El signo = asigna. El signo == compara. Confundirlos es un error de sintaxis en un if, así que el programa ni arranca. El mensaje señala la línea. Léelo antes de cambiar cosas al azar.

## Cómo se hace

Lee un entero. Si es mayor que 10, escribe above. En cualquier otro caso, escribe below. El 10 pertenece al segundo caso.

```python
import sys
valor = int(sys.stdin.readline())
if valor > 10:
    print("above")
else:
    print("below")
```

## Errores típicos

Poner el igual en la comparación cuando la regla no lo pide. Imprimir dentro de los dos caminos y además después del if, con lo que salen dos líneas. Traducir above a una frase larga: la prueba espera esa palabra y ninguna otra. Olvidar los dos puntos o indentar la segunda línea al mismo nivel que if, que en Python es otro bloque.

## Cómo comprobarlo

La prueba llama al programa dos veces. Con 12 tiene que salir above. Con 10 tiene que salir below. Prueba tú también el 11 y el 9. Si el 10 sale above, la condición es >= y no >. Si ambas salidas son iguales, el if no está decidiendo nada.

# Bucles

Un bucle repite un bloque mientras tenga sentido. for recorre una serie conocida. range(n) produce n enteros desde 0 hasta n-1, así que un range(3) da tres vueltas y no cuatro. while repite mientras una condición siga siendo verdadera. Si olvidas cambiar algo dentro del while, no termina. En este ejercicio el número de vueltas viene en la primera línea, así que for encaja mejor: no tienes que acordarte de contar.

El acumulador es un nombre que empieza en 0 fuera del bucle y suma dentro. Si lo creas dentro, cada vuelta lo pone a cero y te quedas con el último número. Si lo inicializas con el primer dato y además lo sumas, lo cuentas dos veces. Decide el valor inicial antes de entrar y no lo toques salvo para acumular.

No hace falta guardar todos los números en una lista para sumarlos. Puedes leer uno, sumarlo y olvidarlo. Eso gasta memoria constante y el programa sigue siendo claro. La lista tendrá sentido cuando necesites el dato más de una vez, como ordenarlo o quitar repetidos.

Una vuelta de más o de menos se ve con un caso pequeño. Si n es 1, el programa lee un solo número y lo escribe. Si n es 0, no lee ninguno y la suma es 0. Esos dos casos caben en la cabeza y cazan el error de range.

## Cómo se hace

La primera línea dice cuántos enteros vienen. Suma los que siguen e imprime solo el total.

```python
import sys
n = int(sys.stdin.readline())
total = 0
for _ in range(n):
    total += int(sys.stdin.readline())
print(total)
```

Con 3, 10, 20 y 5 el total es 35.

## Errores típicos

range(n+1) lee una línea de más y se queda esperando o convierte una línea vacía. Poner total = 0 dentro del for deja solo el último sumando. Imprimir el total en cada vuelta produce varias líneas y la prueba espera una. Usar input() mezclado con readline sin un criterio también funciona, pero no mezcles los dos en el mismo programa sin saber que ambos consumen la entrada.

## Cómo comprobarlo

printf '3\n10\n20\n5\n' | python3 suma.py imprime 35. Prueba después un solo número: 1 y luego 7 tienen que imprimir 7. Si imprime 0, el acumulador no se está sumando. Si el programa no termina, el bucle no depende de n.

# Listas

Una lista guarda varios valores en orden. Se escribe entre corchetes y se le añade un elemento con append. El primer índice es 0. len dice cuántos hay. in pregunta si un valor ya está, comparando con ==. sorted devuelve una lista nueva ordenada y no modifica la tuya. sort la ordena en su sitio y devuelve None: si imprimes el resultado de sort, imprimes None.

El orden en que llegan los datos no tiene por qué ser el orden de la salida. Si el enunciado pide los valores distintos ordenados, guarda uno de cada y ordénalos al final. Mirar si el valor ya está antes de append evita el repetido. Hacerlo después obliga a recorrer la lista otra vez. Las dos formas valen; la primera es más corta.

Una línea vacía no es una palabra. Si conviertes la línea entera con int, una línea en blanco aborta el programa. strip deja la cadena vacía y puedes saltártela con if palabra. Lo mismo sirve para una línea que solo tiene espacios. El incidente de este capítulo parte de un programa que convierte cada línea en entero: con palabras y con líneas vacías se cae. Hay que cambiar la idea, no envolver el fallo en silencio.

Recorrer la entrada con for linea in sys.stdin lee hasta que se acaba, sin pedir antes cuántas líneas son. Eso encaja cuando el final de la entrada es el final de los datos. No añadas una palabra extra al terminar.

## Cómo se hace

Lee palabras, una por línea. Quédate con una de cada, sálta las líneas vacías y escríbelas ordenadas, una por línea.

```python
import sys
vistos = []
for linea in sys.stdin:
    palabra = linea.strip()
    if palabra and palabra not in vistos:
        vistos.append(palabra)
for palabra in sorted(vistos):
    print(palabra)
```

Con pera, una línea vacía, manzana y otra pera, la salida es manzana y después pera.

## Errores típicos

Ordenar antes de terminar de leer deja el orden a medias. Imprimir dentro del primer bucle respeta el orden de llegada, no el alfabético. Usar sort y creer que devuelve la lista imprime None. Convertir con int porque el programa roto lo hacía mantiene el incidente: las palabras no son enteros.

## Cómo comprobarlo

La entrada de la prueba incluye una línea vacía y una palabra repetida. Si el programa aborta, sigue habiendo un int de más. Si salen dos pera, no estás mirando los ya vistos. Si manzana no va primero, no has ordenado. Compara la salida completa, no solo la primera línea.

# Diccionarios

Un diccionario liga una clave con un valor. Aquí la clave es la palabra y el valor es cuántas veces ha salido. Se escribe con llaves. colores["rojo"] = 1 guarda ese par. Leer una clave que no está lanza KeyError y el programa se para. get(clave, 0) devuelve 0 cuando la clave es nueva, así que puedes sumar uno sin preguntar antes.

Contar es un bucle con un diccionario. Partes la entrada con split, que separa por espacios y saltos de línea y tira los huecos. Cada palabra suma uno a su cuenta. No hace falta una lista intermedia. Si la misma palabra llega con mayúsculas distintas, son claves distintas: Sol y sol no se juntan. La prueba usa minúsculas. No cambies el texto por tu cuenta.

La salida tiene que ser estable. El orden de un diccionario es el orden en que llegaron las claves, y la prueba no quiere ese orden: quiere las claves ordenadas. Recorre sorted(cuentas) y, para cada clave, imprime la palabra, un espacio y el número. print(palabra, cuentas[palabra]) pone ese espacio solo.

Un diccionario no admite claves repetidas. La segunda asignación a la misma clave sustituye el valor. Por eso sirve para contar: no acumulas entradas, actualizas un número. Si guardaras una lista de apariciones, gastarías más y tendrías que medirla al final. El número basta.

## Cómo se hace

Lee todo el texto, cuenta cada palabra e imprime las cuentas en orden alfabético de la palabra.

```python
import sys
cuentas = {}
for palabra in sys.stdin.read().split():
    cuentas[palabra] = cuentas.get(palabra, 0) + 1
for palabra in sorted(cuentas):
    print(palabra, cuentas[palabra])
```

Con sol mar sol la salida es mar 1 y después sol 2.

## Errores típicos

cuentas[palabra] += 1 sin haber creado la clave aborta en la primera palabra. Ordenar los valores en lugar de las claves desordena las palabras. Imprimir un diccionario entero añade llaves y comas que la prueba no espera. Olvidar que split ya separa las palabras y volver a cortar por líneas cuenta la línea entera como una sola clave.

## Cómo comprobarlo

printf 'sol mar sol\n' | python3 cuentas.py imprime dos líneas, mar antes que sol, con los números 1 y 2. Añade a mano una tercera palabra y mira que su cuenta sea 1. Si una palabra sale dos veces, estás imprimiendo dentro del bucle de conteo y otra vez al final.

# Funciones

Una función es un nombre para un cálculo que quieres repetir o aislar. def media(numeros): empieza la definición. Lo que va indentado debajo es el cuerpo. return devuelve el resultado a quien llamó. print solo lo muestra. Si imprimes dentro y además devuelves, la salida tendrá líneas de más. En este ejercicio la función devuelve y el programa imprime una sola vez, fuera.

Los parámetros son nombres locales. numeros dentro de media no choca con otro numeros de fuera si los tratas como el dato que te pasaron. No hace falta una variable global. Pasar la lista es suficiente. Modificar la lista dentro de la función se vería fuera, porque la lista es el mismo objeto. Aquí no hace falta modificarla: solo lees.

La media entera de este ejercicio es la suma dividida entre cuántos hay, con división entera. sum(numeros) // len(numeros) lo dice en una línea. La barra simple daría un decimal. El enunciado quiere el entero que se queda al truncar hacia abajo, no un redondeo al par más cercano. Con 2, 4 y 5 la media entera es 3, no 4 ni 3.67. La prueba usa 2, 4 y 6, cuya media es 4 tanto si truncas como si redondeas. Prueba tú el otro caso o no sabrás qué hiciste.

Una lista vacía no tiene media: len vale 0 y la división aborta. El enunciado no manda ese caso. Aun así, no llames a la función con una lista vacía en una prueba tuya sin esperar el fallo. Más adelante se puede devolver un aviso. Hoy el contrato es un entero.

## Cómo se hace

Lee enteros separados por espacios o líneas, calcula su media entera con una función e imprime solo ese número.

```python
import sys

def media(numeros):
    return sum(numeros) // len(numeros)

numeros = [int(trozo) for trozo in sys.stdin.read().split()]
print(media(numeros))
```

## Errores típicos

Imprimir dentro de media y volver a imprimir fuera. Usar / y obtener 4.0. Redondear con round, que en el caso .5 no va hacia arriba siempre. Olvidar el return y quedarte con None, que no se puede sumar. Partir mal la entrada y convertir una línea vacía: split ya se salta los huecos, no hace falta filtrar otra vez si partes así.

## Cómo comprobarlo

printf '2\n4\n6\n' | python3 media.py imprime 4. Luego prueba 2, 4 y 5: tiene que imprimir 3. Si imprime 4 en ese segundo caso, estás redondeando. Si imprime 4.0, estás usando la división con decimales. La prueba automática solo ve el primer caso, así que el segundo lo compruebas tú.

# Ficheros de texto

Un fichero de texto es una secuencia de líneas que vive fuera del programa. open(ruta, encoding="utf-8") lo abre. Leer dentro de with cierra el fichero aunque haya un fallo a medias. Cada línea llega con su salto al final, salvo que hagas strip. split sin argumentos separa por espacios y quita los saltos, que es lo que quieres para leer campos.

La ruta puede ser relativa. Relativa a qué depende de la carpeta en la que se lanzó el programa, y eso no siempre es tu casa. Un programa que va a corregirse en la máquina del alumno debe encontrar el fichero tanto si el directorio actual es study-lab como si no. Prueba la ruta tal cual y, si no existe, pruébala dentro de ~/study-lab. Así el mismo programa sirve en tu terminal y en la corrección.

No todas las líneas son datos. Este incidente trae un fichero con líneas ok y un número, una palabra que no vale y líneas en blanco. El programa roto hace int del segundo campo sin mirar. Una línea corta no tiene segundo campo y una palabra no es un entero: en los dos casos se cae. La versión buena exige dos campos, el primero igual a ok y el segundo un entero. Lo demás se salta. Un try alrededor de int cubre el caso de un ok seguido de texto.

Sumar mientras lees evita una lista. El total empieza en 0. Cada línea válida suma. Al acabar, imprimes un solo número. No escribas un resumen por línea: la prueba espera el total.

## Cómo se hace

El programa recibe la ruta en el primer argumento. Suma los enteros de las líneas que empiezan por ok y tienen un entero. El fichero de la prueba suma 3, 4 y 1.

```python
import os
import sys

def ruta(nombre):
    if os.path.isfile(nombre):
        return nombre
    return os.path.join(os.path.expanduser("~"), "study-lab", nombre)

total = 0
with open(ruta(sys.argv[1]), encoding="utf-8") as fichero:
    for linea in fichero:
        trozos = linea.split()
        if len(trozos) == 2 and trozos[0] == "ok":
            try:
                total += int(trozos[1])
            except ValueError:
                continue
print(total)
```

## Errores típicos

Abrir la ruta del argumento sin buscarla en study-lab y fallar según desde dónde se lance. Contar la línea mala como cero usando una excepción demasiado amplia que esconde un fallo de verdad, como no poder abrir el fichero. Ese fallo sí tiene que verse. Exigir que todas las líneas sean válidas mantiene el incidente. Olvidar encoding no rompe este fichero, que es ASCII, pero acostumbra mal en cuanto hay un acento.

## Cómo comprobarlo

Coloca el fichero en ~/study-lab/notas/marzo.txt y lanza python3 informe.py notas/marzo.txt. La salida es 8. Si es 7, te has dejado una línea ok. Si el programa aborta, sigue habiendo un int sin protección o un índice que no existe. Borra a mano una línea ok y comprueba que el total baja en esa cantidad.

# Un programa completo

Un programa completo junta lectura, filtro, acumulación y una salida estable. El fichero de la bitácora tiene tres campos separados por espacios: un nombre, un tipo y una cantidad entera. Solo interesan las líneas cuyo tipo es alta y cuya cantidad es un entero mayor que cero cuando se suma por nombre. Una línea corta, una cantidad que no es un número o un tipo distinto se saltan. No son errores del fichero: son líneas que la regla no cuenta.

Agrupar por nombre es el diccionario del capítulo anterior. La clave es el nombre y el valor es la suma de sus cantidades válidas. Dos líneas del mismo nombre se acumulan. Un nombre que solo tiene ceros o que solo tiene tipo baja no debe salir. Por eso, al imprimir, descartas las sumas que no son mayores que cero. El orden es el alfabético del nombre, no el de llegada. sorted sobre las claves lo fija.

Conviene escribir la regla en una sola función o en un bucle tan plano que puedas señalar cada salto con el dedo. Primero partes la línea. Si no hay tres campos, sigues. Si el tipo no es alta, sigues. Si la cantidad no es un entero, sigues. Si lo es, sumas. Imprimir va después, cuando el diccionario ya está cerrado. Mezclar impresión y lectura hace que un nombre salga antes de haber visto su segunda línea.

La salida es una línea por nombre que se queda, con el nombre, un espacio y la suma. Sin cabecera, sin totales generales y sin líneas vacías. Quien corrige compara ese texto. Una coma o una palabra de más es un fallo aunque los números estén bien.

## Cómo se hace

Lee la ruta como en el capítulo anterior. Aplica el filtro y escribe las sumas.

```python
import os
import sys

def ruta(nombre):
    if os.path.isfile(nombre):
        return nombre
    return os.path.join(os.path.expanduser("~"), "study-lab", nombre)

totales = {}
with open(ruta(sys.argv[1]), encoding="utf-8") as fichero:
    for linea in fichero:
        trozos = linea.split()
        if len(trozos) != 3:
            continue
        nombre, tipo, cantidad = trozos
        if tipo != "alta":
            continue
        try:
            numero = int(cantidad)
        except ValueError:
            continue
        totales[nombre] = totales.get(nombre, 0) + numero
for nombre in sorted(totales):
    if totales[nombre] > 0:
        print(nombre, totales[nombre])
```

En la bitácora de la prueba, ana suma 5 y nora suma 4. luis es baja. Una línea corta se ignora. Un alta de cero no crea salida por sí solo.

## Errores típicos

Contar el tipo baja. Imprimir un nombre cuya suma es 0. Tropezar con una línea de dos campos y abortar en el desempaquetado: el if de la longitud tiene que ir antes. Ordenar al final la lista de líneas en lugar de las claves mezcla nombres repetidos. Escribir el total de todos los nombres en una línea extra hace fallar la comparación aunque las dos líneas buenas estén.

## Cómo comprobarlo

python3 bitacora.py bitacora/dia.txt tiene que escribir ana 5 y nora 4, en ese orden y nada más. Cambia a mano la cantidad de nora y mira que su número cambie y el de ana no. Quita la única línea válida de un nombre y ese nombre tiene que desaparecer. Si el programa imprime luis, el filtro del tipo no está aplicado.
