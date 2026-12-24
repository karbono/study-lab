# Security

[Leer en español](SECURITY.es.md)

Please report vulnerabilities in private, with **Security → Report a vulnerability** on GitHub, not in a public issue. Only the latest version of `main` is maintained.

Study Lab is made for one person or a trusted group sharing one key:

- It listens only on your computer unless you change it. Use HTTPS to reach it from elsewhere.
- Whoever has the access key can read and change everything.
- The container runs without root or extra capabilities, and your material is mounted read-only.
- A course can never bring its own commands: its checks are of closed types.
