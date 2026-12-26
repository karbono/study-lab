# Contributing

[Leer en español](CONTRIBUTING.es.md)

Issues and pull requests are welcome, in English or Spanish.

- Never attach real courses, books, transcripts, access keys or progress files. Reproduce the problem with invented material.
- The server uses the Python standard library only. NumPy and Pillow are optional. The pages use no framework and no build step.
- Every text of the interface goes in English and Spanish. Pages are designed for a computer (1366 px and up) and have to be usable at 360 px, in dark and light mode.
- Add a test for what you change and run them all:

```sh
python3 -m unittest discover -s tests
node --test tests/*.test.js
```

By contributing you agree to publish your work under [AGPL-3.0](LICENSE).

This repository is exported from a private one where the app is developed, so a merged change may arrive in a different commit.
