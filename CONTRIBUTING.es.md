# Contribuir

[Read in English](CONTRIBUTING.md)

Los avisos (issues) y los cambios propuestos (pull requests) son bienvenidos, en español o en inglés.

- No adjuntes nunca cursos reales, libros, transcripciones, claves de acceso ni ficheros de progreso. Reproduce el problema con material inventado.
- El servidor usa solo la biblioteca estándar de Python. NumPy y Pillow son opcionales. Las páginas no usan ningún framework ni necesitan compilarse.
- Cada texto de la interfaz va en español y en inglés. Las páginas se diseñan para ordenador (desde 1366 px) y tienen que poder usarse a 360 px, en oscuro y en claro.
- Añade una prueba para lo que cambies y pásalas todas:

```sh
python3 -m unittest discover -s tests
node --test tests/*.test.js
```

Al contribuir aceptas publicar tu trabajo con la licencia [AGPL-3.0](LICENSE).

Este repositorio se exporta desde uno privado en el que se desarrolla la app, así que un cambio aceptado puede llegar en otro commit.
