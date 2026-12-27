import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, rmSync } from "node:fs";
import { resolve } from "node:path";
import { tmpdir } from "node:os";
import { setTimeout as sleep } from "node:timers/promises";
const { launch } = await import(process.env.E2E_BROWSER);
const port = 8356, base = "http://127.0.0.1:" + port;
const folder = mkdtempSync(resolve(tmpdir(), "fill-"));
const server = spawn("python3", ["-B", "-c", `
import server, json, time, pathlib, os
server.catalog.init()
def fake(conf, payload):
    time.sleep(1.5)
    prompt = json.loads(payload["messages"][-1]["content"])
    chapter = json.loads(prompt.splitlines()[-1])
    return json.dumps(dict(units=[dict(id=chapter["id"],cards=[dict(question="¿Dónde se guarda el valor?",answer="En una variable.",source="[1]")])]))
server.provider.request = fake
httpd = server.ThreadingHTTPServer(("127.0.0.1", ${port}), server.Handler)
(pathlib.Path(os.environ["STUDY_BASE"])/"ready").touch()
httpd.serve_forever()
`], { cwd: "core", env: { PATH: process.env.PATH, STUDY_BASE: folder, STUDY_API_TOKEN: "fixture-only-password", STUDY_LANGUAGE: "es" }, stdio: "inherit" });
let b;
try {
  b = await launch();
  const ctx = await b.newContext({ viewport: { width: 1366, height: 900 }, serviceWorkers: "block", permissions: ["clipboard-read", "clipboard-write"] });
  const p = await ctx.newPage();
  const errors = [];
  p.on("pageerror", e => { errors.push(e.message); console.error(e); });
  await p.route("**/*", r => r.request().url().startsWith(base) ? r.continue() : r.abort());
  p.setDefaultTimeout(5000);
  const ready = resolve(folder, "ready");
  for (let i = 0; i < 100 && !existsSync(ready) && server.exitCode === null; i++) await sleep(100);
  assert.ok(existsSync(ready), "Local fixture server failed to start");
  await p.addInitScript(() => {
    localStorage.setItem("study-language","es");
    localStorage.setItem("study-theme",new URLSearchParams(location.search).get("fixtureTheme") || "dark");
  });
  const post = async (path, data) => {
    const response = await p.request.post(base + "/api/" + path, { data });
    assert.ok(response.ok(), await response.text());
    return response.json();
  };
  await post("login", { token: "fixture-only-password" });
  const draft = { id: "calculo", title: "Primeros pasos con Python", lang: "es",
    notes: "# Variables\n\nUna variable almacena el resultado de una operación para volver a usarlo en un programa. Se puede imprimir el valor obtenido al final del cálculo.\n\n```python\nx = 2\ny = x + 3\nprint(y)\n```" };
  await post("import/draft",draft);
  for (const width of [1366,390]) for (const theme of ["light","dark"]) {
    await p.setViewportSize({ width, height: width === 390 ? 844 : 900 });
    await p.goto(base + "/portable/index.html?view=create&mode=own&fixtureTheme=" + theme);
    await p.locator("#saved-drafts button").first().click();
    await p.click("#course-fill > summary");
    await p.waitForSelector("#fill-answer");
    await p.locator("#course-fill").evaluate(n => n.scrollIntoView({ block: "start" }));
    await sleep(500);
    assert.equal(await p.evaluate(() => document.documentElement.dataset.theme),theme);
    assert.ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    if (process.env.SHOTS) await p.screenshot({path: resolve(process.env.SHOTS, width + "-" + theme + ".png")});
  }
  await p.getByRole("button", { name: "Seguir después" }).click();
  await p.getByRole("button", { name: "Guardado", exact: true }).waitFor();
  await p.reload();
  await p.locator("#saved-drafts button").first().click();
  await p.click("#see-report");
  await p.click("#preview-fill");
  await p.click("#course-fill .ai-handoff button");
  const prompt = await p.evaluate(() => navigator.clipboard.readText());
  const chapter = JSON.parse(prompt.trim().split("\n").at(-1));
  assert.match(chapter.excerpts["[1]"], /variable/);
  const answer = { units: [{ id: chapter.id, labs: [{ title: "Calcula el total", statement: "Suma tres al valor de x.", solution: "1. Asigna dos a x.\n2. Suma tres e imprime el resultado.", check: "El resultado debe ser cinco.", sources: ["[1]"] }], cards: [{ question: "¿Qué guarda una variable?", answer: "Un valor.", source: "[1]" }] }] };
  await p.fill("#fill-answer", JSON.stringify(answer));
  await p.click("#fill-read");
  const approve = p.getByRole("button", { name: /Aprobar lo escrito/ });
  await approve.waitFor();
  assert.ok(await p.isDisabled("#create-publish-btn"));
  await p.getByText("Leer ejemplos, práctica y tarjetas").click();
  assert.ok(await p.getByText(/Calcula el total/).first().isVisible());
  await approve.click();
  await p.click("#create-publish-btn");
  await p.waitForSelector("#create-publish-btn", { state: "detached" });
  await p.goto(base + "/portable/index.html?course=calculo&view=labs");
  await p.locator(".lab-card summary").first().click();
  await p.getByText("Escrito con IA",{exact:true}).first().waitFor();
  await p.getByText("El resultado debe ser cinco.").first().waitFor();
  await p.getByRole("button",{name:"Crear ejercicios"}).click();
  await p.waitForSelector("#course-fill[open]");
  await post("ai", {action:"save", kind:"api", url:base+"/fake", model:"fixture", limit:4});
  await post("import/draft", { ...draft, id: "papel", title: "En papel", plan: { parts: ["exercises","tests"] },
    notes: draft.notes + "\n\n# Funciones\n\nLas funciones agrupan varias instrucciones bajo un nombre para reutilizarlas tantas veces como se necesiten." });
  await p.goto(base + "/portable/index.html?view=create&mode=own");
  await p.locator("#saved-drafts button").first().click();
  await p.click("#course-fill > summary");
  await p.click("#fill-paper");
  await p.getByText("Ejercicios añadidos · 2").waitFor();
  await p.uncheck("#fill-labs");
  await p.getByText(/Consultas · 2.*Quedan hoy · 4/).waitFor();
  await p.click("#fill-start");
  await p.click("#fill-stop");
  await p.getByRole("button", { name: "Seguir con tu IA" }).waitFor();
  await p.getByText(/Consultas · 1.*Quedan hoy · 3/).waitFor();
  await p.click("#fill-start");
  await p.getByText(/No quedan capítulos/).waitFor();
  assert.ok(await p.isDisabled("#create-publish-btn"));
  assert.deepEqual(errors,[]);
  console.log("OK");
} finally {
  if (b) await b.close();
  server.kill();
  if (server.exitCode === null && !server.signalCode) await new Promise(r => server.once("exit", r));
  rmSync(folder, { recursive: true, force: true });
}
